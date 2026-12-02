# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields
from odoo.tests.common import new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestMigrationDashboard(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.v18 = cls._get_version("18.0")
        cls.dev = new_test_user(cls.env, login="dash_dev", groups="base.group_user")
        cls.reviewer = new_test_user(
            cls.env, login="dash_reviewer", groups="base.group_user"
        )
        cls.merger = new_test_user(
            cls.env, login="dash_merger", groups="base.group_user"
        )
        for user in (cls.dev, cls.reviewer, cls.merger):
            cls.env["github.user"].create(
                {"name": user.name, "login": user.login, "user_id": user.id}
            )
        cls.project = cls._create_migration_project("Customer")
        cls.other_project = cls._create_migration_project("Other customer")
        cls.project.internal_second_reviewer_ids = cls.merger

        cls.mod_wip = cls._create_module("mod_wip", "pending")
        cls.mod_todo = cls._create_module("mod_todo")
        cls.task = cls.env["project.task"].create(
            {
                "name": "Migrate modules",
                "project_id": cls.project.id,
                "user_ids": [(6, 0, cls.dev.ids)],
                "reviewer_ids": [(6, 0, (cls.reviewer | cls.merger).ids)],
                "module_partner_ids": [
                    (6, 0, cls._create_module_partners(cls.project).ids)
                ],
            }
        )
        cls.pr_review = cls._create_pr("waiting_review")
        cls.pr_fix = cls._create_pr("need_fix", days=20)
        cls.pr_approved = cls._create_pr("approved")

    @classmethod
    def _get_version(cls, name):
        version = cls.env["odoo.version"].search([("name", "=", name)])
        return version or cls.env["odoo.version"].create({"name": name})

    @classmethod
    def _create_migration_project(cls, name):
        partner = cls.env["res.partner"].create(
            {"name": name, "target_odoo_version_id": cls.v18.id}
        )
        project = cls.env["project.project"].create(
            {"name": f"Migration {name}", "partner_id": partner.id}
        )
        partner.migration_project_id = project
        return project

    @classmethod
    def _create_module(cls, name, target_state=None):
        module = cls.env["module.information"].create({"name": name})
        if target_state:
            cls.env["module.version"].create(
                {
                    "module_id": module.id,
                    "version_id": cls.v18.id,
                    "state": target_state,
                }
            )
        return module

    @classmethod
    def _create_module_partners(cls, project):
        version = cls._get_version("16.0")
        return cls.env["module.partner"].create(
            [
                {
                    "partner_id": project.partner_id.id,
                    "module_id": module.id,
                    "version_id": version.id,
                }
                for module in (cls.mod_wip, cls.mod_todo)
            ]
        )

    @classmethod
    def _create_pr(cls, state, days=1):
        return cls.env["pull.request"].create(
            {
                "title": f"[18.0][MIG] mod_wip {state}",
                "url": "https://github.com/OCA/test/pull/1",
                "author": cls.dev.login,
                "state": state,
                "version_id": cls.v18.id,
                "module_ids": [(6, 0, cls.mod_wip.ids)],
                "task_id": cls.task.id,
                "date_updated": fields.Datetime.subtract(
                    fields.Datetime.now(), days=days
                ),
            }
        )

    def _get_data(self, user, project=None):
        return self.env["res.users"].get_migration_dashboard_data(
            user_id=user.id, project_id=project.id if project else False
        )

    def _get_section(self, data, key):
        return next(s for s in data["sections"] if s["key"] == key)

    def test_author_section(self):
        data = self._get_data(self.dev)
        section = self._get_section(data, "author")
        self.assertEqual(section["count"], 3)
        self.assertEqual(len(section["groups"]), 1)
        items = section["groups"][0]["items"]
        # PR to fix comes first and is stale
        self.assertEqual(items[0]["id"], self.pr_fix.id)
        self.assertTrue(items[0]["stale"])
        self.assertFalse(items[1]["stale"])
        self.assertEqual(items[0]["modules"], ["mod_wip"])
        self.assertEqual(items[0]["task"]["id"], self.task.id)
        self.assertEqual(items[0]["author"]["id"], self.dev.id)
        self.assertFalse(self._get_section(data, "first_review")["count"])

    def test_first_review_section(self):
        data = self._get_data(self.reviewer)
        section = self._get_section(data, "first_review")
        self.assertEqual(section["pr_ids"], self.pr_review.ids)
        self.assertFalse(self._get_section(data, "author")["count"])

    def test_second_review_section(self):
        data = self._get_data(self.merger)
        section = self._get_section(data, "second_review")
        self.assertEqual(section["pr_ids"], self.pr_approved.ids)

    def test_modules_section(self):
        data = self._get_data(self.dev)
        self.assertEqual(data["modules"]["count"], 1)
        group = data["modules"]["groups"][0]
        self.assertEqual(group["task"]["id"], self.task.id)
        self.assertEqual(group["items"][0]["name"], "mod_todo")
        self.assertEqual(group["items"][0]["status"], "planned")
        self.assertFalse(self._get_data(self.reviewer)["modules"]["count"])

    def test_project_filter(self):
        data = self._get_data(self.dev, self.other_project)
        self.assertFalse(self._get_section(data, "author")["count"])
        self.assertFalse(data["modules"]["count"])
        project_ids = [p["id"] for p in data["projects"]]
        self.assertIn(self.project.id, project_ids)
        self.assertIn(self.other_project.id, project_ids)

    def test_default_user_and_users(self):
        data = self.env["res.users"].with_user(self.dev).get_migration_dashboard_data()
        self.assertEqual(data["user"]["id"], self.dev.id)
        user_ids = [u["id"] for u in data["users"]]
        for user in (self.dev, self.reviewer, self.merger):
            self.assertIn(user.id, user_ids)

    def test_action_open_migration_dashboard(self):
        action = self.project.action_open_migration_dashboard()
        self.assertEqual(
            action["tag"], "module_info_migration_dashboard.migration_dashboard"
        )
        self.assertEqual(action["params"]["project_id"], self.project.id)
