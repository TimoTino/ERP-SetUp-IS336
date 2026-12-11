import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { SelectionPopup } from "@point_of_sale/app/components/popups/selection_popup/selection_popup";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { PosStore } from "@point_of_sale/app/services/pos_store";

function nailTechnicians(pos) {
    return pos.models["hr.employee"]
        .getAll()
        .filter((emp) => (emp.job_title || "").toLowerCase().includes("thợ"));
}

function needsTechnician(pos, line) {
    const tip = pos.config.tip_product_id;
    return !(tip && line.product_id.id === tip.id) && line.qty > 0;
}

// BP-01 step 4: pick the technician of the selected service line
patch(ControlButtons.prototype, {
    get nailSelectedLine() {
        return this.currentOrder?.getSelectedOrderline();
    },
    async clickNailTechnician() {
        const line = this.nailSelectedLine;
        if (!line) {
            this.notification.add(_t("Chọn một dòng dịch vụ trước khi chọn thợ."), { type: "warning" });
            return;
        }
        const technicians = nailTechnicians(this.pos);
        if (!technicians.length) {
            this.notification.add(_t("Chưa có nhân viên nào có chức danh “Thợ”."), { type: "warning" });
            return;
        }
        const list = technicians.map((emp) => ({
            id: emp.id,
            label: emp.name,
            isSelected: line.nail_employee_id?.id === emp.id,
            item: emp,
        }));
        const employee = await makeAwaitable(this.dialog, SelectionPopup, {
            list,
            title: _t("Thợ thực hiện: %s", line.getFullProductName ? line.getFullProductName() : line.full_product_name),
        });
        if (employee) {
            line.nail_employee_id = employee;
        }
    },
});

// BP-01-E01: every service line needs a technician. Checked when the cashier presses Payment,
// before any money is taken (runs before the supply check of nail_salon_checks).
patch(PosStore.prototype, {
    async pay() {
        const order = this.getOrder();
        const missing = order
            ? order.getOrderlines().filter((line) => needsTechnician(this, line) && !line.nail_employee_id)
            : [];
        if (missing.length) {
            this.dialog.add(AlertDialog, {
                title: _t("Chưa chọn thợ (BP-01-E01)"),
                body: _t(
                    "Các dòng sau chưa có thợ thực hiện: %s.\nChọn dòng rồi bấm nút “Thợ” để gán thợ.",
                    missing.map((l) => l.full_product_name || l.product_id.display_name).join(", ")
                ),
            });
            return;
        }
        return await super.pay(...arguments);
    },
});
