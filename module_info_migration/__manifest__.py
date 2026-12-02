{
    "name": "Module Info Migration",
    "version": "18.0.1.0.0",
    "license": "AGPL-3",
    "author": "Akretion, Odoo Community Association (OCA)",
    "website": "https://github.com/akretion/partner-module-information",
    "category": "Tools",
    "depends": [
        "module_info_partner",
        "module_info_import_odoo_repository",
        "module_info_pull_request",
        "module_info_pull_request_task_link",
        "project",
        "project_task_stage_state",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/res_partner.xml",
        "views/module_partner.xml",
        "views/module_information.xml",
        "views/missing_pull_request_view.xml",
        "views/project_task_view.xml",
        "views/project_project_view.xml",
        "wizard/module_task_creator.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "module_info_migration/static/src/**/*",
        ],
    },
    "installable": True,
}
