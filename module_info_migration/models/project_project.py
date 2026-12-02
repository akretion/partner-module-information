# Copyright 2025 Akretion (https://www.akretion.com).
# @author Sébastien BEAU <sebastien.beau@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    is_migration_project = fields.Boolean(
        compute="_compute_is_migration_project",
        store=True,
    )
    migration_module_count = fields.Integer(
        related="partner_id.module_nbr",
        string="Modules",
    )
    migration_module_done_count = fields.Integer(
        related="partner_id.migrated_module_nbr",
        string="Migrated Modules",
    )

    @api.depends("partner_id.migration_project_id")
    def _compute_is_migration_project(self):
        for record in self:
            record.is_migration_project = (
                record == record.partner_id.migration_project_id
            )

    def action_open_migration_modules(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Migration - %s", self.partner_id.name),
            "res_model": "module.partner",
            "view_mode": "list,form",
            "domain": [("partner_id", "=", self.partner_id.id)],
            "context": {
                "create": False,
                "search_default_group_by_task": 1,
                "search_default_hide_obsolete": 1,
            },
        }

    def action_view_tasks(self):
        action = super().action_view_tasks()
        if len(self) == 1 and self.is_migration_project:
            kanban = self.env.ref("module_info_migration.view_task_kanban_migration")
            action["views"] = [
                (kanban.id, view_type) if view_type == "kanban" else (view, view_type)
                for view, view_type in action["views"]
            ]
        return action
