# Copyright 2026 Akretion (https://www.akretion.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields

from odoo.addons.base.tests.common import BaseCommon


class TestMigrationProgress(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.v16 = cls.env.ref("module_info_partner.odoo_version_16")
        cls.v18 = cls._get_version("18.0")
        cls.partner = cls.env["res.partner"].create(
            {"name": "Migrated Customer", "target_odoo_version_id": cls.v18.id}
        )
        cls.project = cls.env["project.project"].create(
            {"name": "Migration 18", "partner_id": cls.partner.id}
        )
        cls.partner.migration_project_id = cls.project

        cls.mod_done = cls._create_module("mod_done", "done")
        cls.mod_wip = cls._create_module("mod_wip", "pending")
        cls.mod_todo = cls._create_module("mod_todo")
        cls.mod_obsolete = cls._create_module("mod_obsolete")
        cls.mod_obsolete.obsolete_version_id = cls.v18

        cls.mp_done, cls.mp_wip, cls.mp_todo, cls.mp_obsolete = (
            cls._create_module_partner(module)
            for module in (cls.mod_done, cls.mod_wip, cls.mod_todo, cls.mod_obsolete)
        )
        cls.task = cls.env["project.task"].create(
            {
                "name": "Migrate modules",
                "project_id": cls.project.id,
                "module_partner_ids": [
                    (6, 0, (cls.mp_done | cls.mp_wip | cls.mp_obsolete).ids)
                ],
            }
        )

    @classmethod
    def _get_version(cls, name):
        version = cls.env["odoo.version"].search([("name", "=", name)])
        return version or cls.env["odoo.version"].create({"name": name})

    @classmethod
    def _create_module(cls, name, target_state=None):
        module = cls.env["module.information"].create({"name": name})
        vals_list = [
            {"module_id": module.id, "version_id": cls.v16.id, "state": "done"}
        ]
        if target_state:
            vals_list.append(
                {
                    "module_id": module.id,
                    "version_id": cls.v18.id,
                    "state": target_state,
                }
            )
        cls.env["module.version"].create(vals_list)
        return module

    @classmethod
    def _create_module_partner(cls, module):
        return cls.env["module.partner"].create(
            {
                "partner_id": cls.partner.id,
                "module_id": module.id,
                "version_id": cls.v16.id,
            }
        )

    def test_migration_status(self):
        self.assertEqual(self.mp_done.migration_status, "done")
        self.assertEqual(self.mp_wip.migration_status, "ongoing_pr")
        self.assertEqual(self.mp_todo.migration_status, "todo")
        self.assertEqual(self.mp_obsolete.migration_status, "obsolete")

    def test_task_module_count(self):
        self.assertTrue(self.task.is_migration_project)
        self.assertEqual(self.task.module_count, 3)
        self.assertEqual(self.task.module_done_count, 2)

    def test_project_module_count(self):
        self.assertEqual(self.project.migration_module_count, 4)
        self.assertEqual(self.project.migration_module_done_count, 1)

    def test_migration_pr(self):
        pull = self.env["pull.request"].create(
            {
                "title": "[18.0][MIG] mod_wip",
                "module_ids": [(6, 0, self.mod_wip.ids)],
                "version_id": self.v18.id,
                "state": "need_fix",
                "task_id": self.task.id,
            }
        )
        self.assertEqual(self.mp_wip.migration_pr_ids, pull)
        self.assertEqual(self.mp_wip.migration_pr_state, "need_fix")
        self.assertFalse(self.mp_todo.migration_pr_ids)
        self.assertEqual(self.task.migration_pr_count, 1)
        self.assertEqual(self.task.migration_pr_merged_count, 0)
        pull.state = "done"
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_pr_merged_count, 1)
        action = self.task.action_open_migration_pr()
        self.assertEqual(action["res_model"], "pull.request")
        self.assertEqual(action["domain"], [("id", "in", pull.ids)])

    def test_missing_pr(self):
        pull = self.env["pull.request"].create(
            {
                "title": "[16.0][FIX] mod_done",
                "module_ids": [(6, 0, self.mod_done.ids)],
                "version_id": self.v16.id,
            }
        )
        missing = self.env["missing.pull.request"].create(
            {"pr_id": pull.id, "target_version_id": self.v18.id}
        )
        self.env.invalidate_all()
        self.assertEqual(self.mp_done.missing_pr_ids, missing)
        self.assertEqual(self.mp_done.missing_pr_todo_count, 1)
        self.assertEqual(self.task.missing_pr_todo_count, 1)
        action = self.task.action_open_missing_pr()
        self.assertEqual(action["domain"], [("id", "in", missing.ids)])
        self.assertTrue(action["context"]["search_default_to_process"])

        missing.set_ignore()
        self.env.invalidate_all()
        self.assertEqual(self.mp_done.missing_pr_todo_count, 0)
        self.assertEqual(self.task.missing_pr_todo_count, 0)

    def test_open_modules_actions(self):
        action = self.task.action_open_migration_modules()
        self.assertEqual(action["res_model"], "module.partner")
        self.assertEqual(action["domain"], [("task_ids", "in", self.task.ids)])
        self.assertTrue(action["context"]["search_default_migration"])

        action = self.project.action_open_migration_modules()
        self.assertEqual(action["domain"], [("partner_id", "=", self.partner.id)])
        self.assertEqual(self.env["module.partner"].search_count(action["domain"]), 4)

    def _create_migration_pr(self, state, days=0):
        return self.env["pull.request"].create(
            {
                "title": "[18.0][MIG] mod_wip",
                "url": "https://github.com/OCA/test/pull/1",
                "module_ids": [(6, 0, self.mod_wip.ids)],
                "version_id": self.v18.id,
                "state": state,
                "task_id": self.task.id,
                "date_updated": fields.Datetime.subtract(
                    fields.Datetime.now(), days=days
                ),
            }
        )

    def test_pr_count_from_task(self):
        self._create_migration_pr("waiting_review")
        # PR of a task module but linked to no task
        self.env["pull.request"].create(
            {
                "title": "[18.0][MIG] mod_wip (old)",
                "module_ids": [(6, 0, self.mod_wip.ids)],
                "version_id": self.v18.id,
                "state": "cancel",
            }
        )
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_pr_count, 1)
        self.assertEqual(len(self.mp_wip.migration_pr_ids), 2)

    def test_migration_health_ongoing(self):
        self.assertEqual(self.task.migration_health, "ongoing")
        self.assertEqual(self.task.module_done_count, 2)

    def test_migration_health_review(self):
        self._create_migration_pr("waiting_review")
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_health, "review")
        self.assertEqual(self.task.migration_pr_review_count, 1)

    def test_migration_health_need_fix(self):
        self._create_migration_pr("need_fix")
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_health, "to_fix")
        self.assertEqual(self.task.migration_pr_need_fix_count, 1)

    def test_migration_health_blocked(self):
        self._create_migration_pr("waiting_review", days=15)
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_health, "blocked")

    def test_migration_health_need_fix_recent(self):
        self._create_migration_pr("need_fix", days=10)
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_health, "to_fix")

    def test_cron_recompute_migration_health(self):
        pull = self._create_migration_pr("need_fix")
        self.env.invalidate_all()
        self.assertEqual(self.task.migration_health, "to_fix")
        # simulate a PR without any update since the last computation
        self.env.cr.execute(
            "UPDATE pull_request SET date_updated = %s WHERE id = %s",
            (fields.Datetime.subtract(fields.Datetime.now(), days=15), pull.id),
        )
        self.env.invalidate_all()
        self.env["project.task"]._cron_recompute_migration_health()
        self.assertEqual(self.task.migration_health, "blocked")

    def test_migration_health_done(self):
        self.env["module.version"].search(
            [("module_id", "=", self.mod_wip.id), ("version_id", "=", self.v18.id)]
        ).state = "done"
        self.env.invalidate_all()
        self.assertEqual(self.task.module_done_count, 3)
        self.assertEqual(self.task.migration_health, "done")

    def test_merged_pr_message(self):
        pull = self._create_migration_pr("approved")
        pull.write({"state": "done"})
        message = self.task.message_ids.filtered(
            lambda s: "Migration PR merged" in (s.body or "")
        )
        self.assertEqual(len(message), 1)
        self.assertIn("mod_wip", message.body)

    def test_migration_kanban_on_project(self):
        action = self.project.action_view_tasks()
        kanban = self.env.ref("module_info_migration.view_task_kanban_migration")
        self.assertIn((kanban.id, "kanban"), action["views"])
