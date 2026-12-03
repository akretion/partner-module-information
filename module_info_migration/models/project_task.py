from odoo import api, fields, models

from .module_partner import DONE_MIGRATION_STATUS
from .pull_request import (
    PR_APPROVED_STATES,
    PR_MERGED_STATES,
    PR_NEED_FIX_STATES,
    PR_REVIEW_STATES,
)


class ProjectTask(models.Model):
    _inherit = "project.task"

    module_partner_ids = fields.Many2many(
        "module.partner", string="Modules", domain="[('partner_id', '=', partner_id)]"
    )
    is_migration_project = fields.Boolean(
        related="project_id.is_migration_project",
    )
    module_count = fields.Integer(
        string="Modules",
        compute="_compute_module_count",
        store=True,
    )
    module_done_count = fields.Integer(
        string="Migrated Modules",
        compute="_compute_module_count",
        store=True,
        tracking=True,
    )
    migration_health = fields.Selection(
        selection=[
            ("ongoing", "In Progress"),
            ("review", "In Review"),
            ("to_fix", "To Fix"),
            ("blocked", "Blocked"),
            ("done", "Migrated"),
        ],
        compute="_compute_migration_health",
        store=True,
        tracking=True,
    )
    migration_pr_count = fields.Integer(
        string="Pull Requests",
        compute="_compute_migration_pr_count",
    )
    migration_pr_merged_count = fields.Integer(
        string="Merged Migration PR",
        compute="_compute_migration_pr_count",
    )
    migration_pr_approved_count = fields.Integer(
        string="Approved Migration PR",
        compute="_compute_migration_pr_count",
    )
    migration_pr_review_count = fields.Integer(
        string="Migration PR in Review",
        compute="_compute_migration_pr_count",
    )
    migration_pr_need_fix_count = fields.Integer(
        string="Migration PR to Fix",
        compute="_compute_migration_pr_count",
    )
    missing_pr_todo_count = fields.Integer(
        string="Missing PR to process",
        compute="_compute_migration_pr_count",
    )

    @api.depends("module_partner_ids.migration_status")
    def _compute_module_count(self):
        for task in self:
            modules = task.module_partner_ids
            task.module_count = len(modules)
            task.module_done_count = len(
                modules.filtered(lambda s: s.migration_status in DONE_MIGRATION_STATUS)
            )

    @api.depends(
        "module_partner_ids.migration_status",
        "pr_ids.state",
        "pr_ids.date_updated",
    )
    def _compute_migration_health(self):
        for task in self:
            modules = task.module_partner_ids
            pulls = task.pr_ids
            if not modules:
                task.migration_health = False
            elif all(
                s in DONE_MIGRATION_STATUS for s in modules.mapped("migration_status")
            ):
                task.migration_health = "done"
            elif pulls._filter_migration_blocked():
                task.migration_health = "blocked"
            elif pulls.filtered(lambda s: s.state in PR_NEED_FIX_STATES):
                task.migration_health = "to_fix"
            elif pulls.filtered(lambda s: s.state in PR_REVIEW_STATES):
                task.migration_health = "review"
            else:
                task.migration_health = "ongoing"

    @api.depends("module_partner_ids", "pr_ids.state")
    def _compute_migration_pr_count(self):
        for task in self:
            modules = task.module_partner_ids
            pulls = task.pr_ids
            task.migration_pr_count = len(pulls)
            task.migration_pr_merged_count = len(
                pulls.filtered(lambda s: s.state in PR_MERGED_STATES)
            )
            task.migration_pr_approved_count = len(
                pulls.filtered(lambda s: s.state in PR_APPROVED_STATES)
            )
            task.migration_pr_review_count = len(
                pulls.filtered(lambda s: s.state in PR_REVIEW_STATES)
            )
            task.migration_pr_need_fix_count = len(
                pulls.filtered(lambda s: s.state in PR_NEED_FIX_STATES)
            )
            task.missing_pr_todo_count = sum(modules.mapped("missing_pr_todo_count"))

    @api.model
    def _cron_recompute_migration_health(self):
        # A PR becomes blocked without any update, recompute it every day
        tasks = self.search(
            [("pr_ids", "!=", False), ("migration_health", "not in", (False, "done"))]
        )
        self.env.add_to_compute(self._fields["migration_health"], tasks)
        tasks._recompute_recordset(["migration_health"])

    def action_open_migration_modules(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Modules - %s", self.name),
            "res_model": "module.partner",
            "view_mode": "list,form",
            "domain": [("task_ids", "in", self.ids)],
            "context": {
                "create": False,
                "search_default_migration": 1,
                "search_default_hide_obsolete": 1,
            },
        }

    def action_open_migration_pr(self):
        self.ensure_one()
        return self.module_partner_ids._get_migration_action(
            "pull.request", self.pr_ids, self.env._("Pull Requests")
        )

    def action_open_missing_pr(self):
        self.ensure_one()
        return self.module_partner_ids.action_open_missing_pr()
