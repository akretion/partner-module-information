# Copyright 2025 Akretion (https://www.akretion.com).
# @author Sébastien BEAU <sebastien.beau@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from markupsafe import Markup

from odoo import fields, models

PR_MERGED_STATES = ("done",)
PR_APPROVED_STATES = ("approved", "approved_internal")
PR_REVIEW_STATES = ("need_reviewer", "waiting_review")
PR_NEED_FIX_STATES = ("need_fix",)
PR_BLOCKED_DELAY_DAYS = 14


class PullRequest(models.Model):
    _inherit = "pull.request"

    missing_pr_ids = fields.One2many("missing.pull.request", "pr_id", "Missing Pr")

    def _filter_migration_blocked(self):
        limit = fields.Datetime.subtract(
            fields.Datetime.now(), days=PR_BLOCKED_DELAY_DAYS
        )
        return self.filtered(
            lambda s: (
                s.state in PR_REVIEW_STATES + PR_NEED_FIX_STATES
                and s.date_updated
                and s.date_updated <= limit
            )
        )

    def write(self, vals):
        merged = self.browse()
        if vals.get("state") in PR_MERGED_STATES:
            merged = self.filtered(lambda s: s.state not in PR_MERGED_STATES)
        res = super().write(vals)
        merged._notify_migration_tasks()
        return res

    def _notify_migration_tasks(self):
        for pull in self.filtered("task_id.module_partner_ids"):
            body = Markup("%s <a href='%s' target='_blank'>%s</a>") % (
                self.env._("Migration PR merged:"),
                pull.url,
                pull.title,
            )
            pull.task_id.message_post(body=body, subtype_xmlid="mail.mt_note")
