/* Copyright 2026 Akretion (https://www.akretion.com).
 * @author Kévin Roche <kevin.roche@akretion.com>
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {Component, onWillStart, useState} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {user} from "@web/core/user";
import {useService} from "@web/core/utils/hooks";

export class MigrationDashboard extends Component {
    static template = "module_info_migration_dashboard.MigrationDashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.currentUserId = user.userId;
        this.sectionInfo = {
            author: {
                label: _t("My pull requests"),
                hint: _t("Fix, finish or follow"),
                icon: "fa-code-fork",
            },
            first_review: {
                label: _t("To review"),
                hint: _t("Waiting for your review"),
                icon: "fa-eye",
            },
            second_review: {
                label: _t("To merge"),
                hint: _t("Approved, to check and merge"),
                icon: "fa-check-circle",
            },
        };
        const params = this.props.action.params || {};
        this.state = useState({
            data: false,
            userId: params.user_id || false,
            projectId: params.project_id || false,
        });
        onWillStart(() => this.load());
    }

    async load() {
        const data = await this.orm.call(
            "res.users",
            "get_migration_dashboard_data",
            [],
            {user_id: this.state.userId, project_id: this.state.projectId}
        );
        this.state.data = data;
        this.state.userId = data.user.id;
    }

    get isMe() {
        return this.state.userId === this.currentUserId;
    }

    get totalCount() {
        const data = this.state.data;
        return (
            data.sections.reduce((sum, section) => sum + section.count, 0) +
            data.modules.count
        );
    }

    onUserChange(ev) {
        this.state.userId = parseInt(ev.target.value, 10);
        this.load();
    }

    onProjectChange(ev) {
        this.state.projectId = parseInt(ev.target.value, 10) || false;
        this.load();
    }

    showMe() {
        this.state.userId = this.currentUserId;
        this.load();
    }

    prBadgeClass(state) {
        return (
            {
                need_fix: "text-bg-warning",
                cancel: "text-bg-danger",
                waiting_review: "text-bg-primary",
                need_reviewer: "text-bg-primary",
                approved_internal: "text-bg-success",
                approved: "text-bg-success",
            }[state] || "text-bg-secondary"
        );
    }

    statusBadgeClass(status) {
        return (
            {
                todo: "text-bg-danger",
                port_commits: "text-bg-warning",
            }[status] || "text-bg-secondary"
        );
    }

    avatarUrl(userId) {
        return `/web/image/res.users/${userId}/avatar_128`;
    }

    openRecord(resModel, resId) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            res_id: resId,
            views: [[false, "form"]],
        });
    }

    openPullRequests(prIds, title) {
        if (!prIds.length) {
            return;
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "pull.request",
            domain: [["id", "in", prIds]],
            views: [
                [false, "list"],
                [false, "form"],
            ],
        });
    }

    openUrl(url) {
        if (url) {
            window.open(url, "_blank");
        }
    }
}

registry
    .category("actions")
    .add("module_info_migration_dashboard.migration_dashboard", MigrationDashboard);
