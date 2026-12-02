import {Component} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";

export class MigrationPrBarField extends Component {
    static template = "module_info_migration.MigrationPrBarField";
    static props = {...standardFieldProps};

    get total() {
        return this.props.record.data[this.props.name] || 0;
    }

    get segments() {
        const data = this.props.record.data;
        return [
            {
                key: "merged",
                label: _t("Merged"),
                color: "success",
                count: data.migration_pr_merged_count,
            },
            {
                key: "approved",
                label: _t("Approved"),
                color: "info",
                count: data.migration_pr_approved_count,
            },
            {
                key: "review",
                label: _t("In review"),
                color: "primary",
                count: data.migration_pr_review_count,
            },
            {
                key: "need_fix",
                label: _t("To fix"),
                color: "warning",
                count: data.migration_pr_need_fix_count,
            },
        ];
    }

    get mergedCount() {
        return this.props.record.data.migration_pr_merged_count;
    }

    get tooltip() {
        return this.segments
            .filter((segment) => segment.count)
            .map((segment) => `${segment.label}: ${segment.count}`)
            .join("\n");
    }

    segmentStyle(segment) {
        return `width: ${(100 * segment.count) / this.total}%`;
    }
}

export const migrationPrBarField = {
    component: MigrationPrBarField,
    displayName: _t("Migration PR Progress"),
    supportedTypes: ["integer"],
    fieldDependencies: [
        {name: "migration_pr_merged_count", type: "integer"},
        {name: "migration_pr_approved_count", type: "integer"},
        {name: "migration_pr_review_count", type: "integer"},
        {name: "migration_pr_need_fix_count", type: "integer"},
    ],
};

registry.category("fields").add("migration_pr_bar", migrationPrBarField);
