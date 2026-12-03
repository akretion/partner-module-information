# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class ProjectProject(models.Model):
    _inherit = "project.project"

    def action_open_migration_dashboard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "module_info_migration_dashboard.migration_dashboard",
            "name": self.env._("My Work - %s", self.display_name),
            "params": {"project_id": self.id},
        }
