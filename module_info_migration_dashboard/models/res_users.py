# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.osv import expression

from odoo.addons.project.models.project_task import CLOSED_STATES

# Order of the PR in a section: what needs an action first
PR_STATE_PRIORITY = {
    "need_fix": 0,
    "cancel": 1,
    "draft": 2,
    "waiting_review": 3,
    "need_reviewer": 4,
    "approved_internal": 5,
    "approved": 6,
}
PR_STALE_DAYS = 14
TODO_MODULE_STATUS = ("todo", "planned", "port_commits")


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model
    def get_migration_dashboard_data(self, user_id=False, project_id=False):
        user = self.browse(user_id) if user_id else self.env.user
        project = self.env["project.project"].browse(project_id)
        sections = [
            self._get_migration_dashboard_section(
                "author",
                user._get_pull_requests_authored_domain(),
                project,
            ),
            self._get_migration_dashboard_section(
                "first_review",
                user._get_pull_requests_for_first_review_domain(),
                project,
            ),
            self._get_migration_dashboard_section(
                "second_review",
                user._get_pull_requests_for_second_review_domain(),
                project,
            ),
        ]
        return {
            "user": {"id": user.id, "name": user.name},
            "project_id": project.id,
            "users": self._get_migration_dashboard_users(user, project),
            "projects": [
                {"id": p.id, "name": p.display_name}
                for p in self.env["project.project"].search(
                    [("is_migration_project", "=", True)], order="name"
                )
            ],
            "sections": sections,
            "modules": self._get_migration_dashboard_modules(user, project),
        }

    @api.model
    def _get_migration_project_domain(self, project, field="project_id"):
        if project:
            return [(field, "=", project.id)]
        return [(f"{field}.is_migration_project", "=", True)]

    @api.model
    def _get_migration_dashboard_users(self, user, project):
        tasks = self.env["project.task"].search(
            self._get_migration_project_domain(project)
            + [("state", "not in", list(CLOSED_STATES))]
        )
        projects = project or self.env["project.project"].search(
            [("is_migration_project", "=", True)]
        )
        users = (
            tasks.user_ids
            | tasks.reviewer_ids
            | projects.internal_second_reviewer_ids
            | user
        ).filtered(lambda s: not s.share)
        return [{"id": u.id, "name": u.name} for u in users.sorted("name")]

    @api.model
    def _get_migration_dashboard_section(self, key, domain, project):
        pulls = self.env["pull.request"].search(
            expression.AND([domain, self._get_migration_project_domain(project)])
        )
        pulls = pulls._filter_on_project_target_odoo_version().sorted(
            lambda s: (
                PR_STATE_PRIORITY.get(s.state, 99),
                s.date_updated or fields.Datetime.now(),
            )
        )
        groups = {}
        for pull in pulls:
            group = groups.setdefault(
                pull.project_id.id,
                {
                    "project": {
                        "id": pull.project_id.id,
                        "name": pull.project_id.display_name,
                    },
                    "items": [],
                },
            )
            group["items"].append(self._get_migration_dashboard_pr_values(pull))
        return {
            "key": key,
            "count": len(pulls),
            "pr_ids": pulls.ids,
            "groups": sorted(groups.values(), key=lambda g: g["project"]["name"]),
        }

    @api.model
    def _get_migration_dashboard_pr_values(self, pull):
        states = dict(
            self.env["pull.request"]._fields["state"]._description_selection(self.env)
        )
        days = (
            (fields.Datetime.now() - pull.date_updated).days if pull.date_updated else 0
        )
        author = pull.author_user_id
        return {
            "id": pull.id,
            "title": pull.title,
            "url": pull.url,
            "state": pull.state,
            "state_label": states.get(pull.state, ""),
            "days": days,
            "stale": days >= PR_STALE_DAYS,
            "modules": pull.module_ids.mapped("name"),
            "task": pull.task_id and {"id": pull.task_id.id, "name": pull.task_id.name},
            "author": {"id": author.id, "name": author.name}
            if author
            else {"id": False, "name": pull.author or ""},
            "waiting_reviewers": [
                reviewer.name or reviewer.login
                for reviewer in pull.all_waiting_reviewer_ids
            ],
        }

    @api.model
    def _get_migration_dashboard_modules(self, user, project):
        module_partners = self.env["module.partner"].search(
            [
                ("migration_status", "in", TODO_MODULE_STATUS),
                ("task_ids.user_ids", "in", user.ids),
                ("task_ids.state", "not in", list(CLOSED_STATES)),
            ]
            + self._get_migration_project_domain(project, "task_ids.project_id")
        )
        statuses = dict(
            self.env["module.partner"]
            ._fields["migration_status"]
            ._description_selection(self.env)
        )
        groups = {}
        for module_partner in module_partners:
            tasks = module_partner.task_ids.filtered(
                lambda s: (
                    user in s.user_ids
                    and s.state not in CLOSED_STATES
                    and s.project_id.is_migration_project
                    and (not project or s.project_id == project)
                )
            )
            for task in tasks[:1]:
                group = groups.setdefault(
                    task.id,
                    {
                        "project": {
                            "id": task.project_id.id,
                            "name": task.project_id.display_name,
                        },
                        "task": {"id": task.id, "name": task.name},
                        "items": [],
                    },
                )
                group["items"].append(
                    {
                        "id": module_partner.id,
                        "name": module_partner.module_id.name,
                        "repo": module_partner.repo_id.name or "",
                        "status": module_partner.migration_status,
                        "status_label": statuses.get(
                            module_partner.migration_status, ""
                        ),
                    }
                )
        return {
            "count": sum(len(g["items"]) for g in groups.values()),
            "groups": sorted(
                groups.values(),
                key=lambda g: (g["project"]["name"], g["task"]["name"]),
            ),
        }
