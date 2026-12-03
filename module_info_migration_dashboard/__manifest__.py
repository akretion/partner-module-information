# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Module Info Migration Dashboard",
    "summary": "My work on migration projects: my PR, PR to review, to merge "
    "and modules to migrate",
    "version": "18.0.1.0.0",
    "development_status": "Alpha",
    "category": "Project",
    "website": "https://github.com/akretion/partner-module-information",
    "author": "Akretion, Odoo Community Association (OCA)",
    "maintainers": ["Kev-Roche"],
    "license": "AGPL-3",
    "depends": [
        "module_info_pull_request_migration",
    ],
    "data": [
        "views/migration_dashboard.xml",
        "views/project_project.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "module_info_migration_dashboard/static/src/migration_dashboard/*",
        ],
    },
    "installable": True,
}
