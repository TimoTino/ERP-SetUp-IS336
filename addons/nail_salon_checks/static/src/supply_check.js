import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { ask } from "@point_of_sale/app/utils/make_awaitable_dialog";

// Cùng định dạng với nail_lines_signature() phía server
function linesSignature(lines) {
    const qty = {};
    for (const [productId, q] of lines) {
        qty[productId] = (qty[productId] || 0) + q;
    }
    return Object.keys(qty)
        .map(Number)
        .sort((a, b) => a - b)
        .map((id) => `${id}:${parseFloat(qty[id].toFixed(4))}`)
        .join(";");
}

patch(PosStore.prototype, {
    async pay() {
        const order = this.getOrder();
        if (order && order.canPay() && !(await this.nailCheckSupplies(order))) {
            return;
        }
        return await super.pay(...arguments);
    },

    async nailCheckSupplies(order) {
        const allLines = order.getOrderlines();
        const lines = allLines.filter((line) => line.qty > 0).map((line) => [line.product_id.id, line.qty]);
        if (!lines.length || lines.length !== allLines.length) {
            return true;
        }
        const signature = linesSignature(lines);
        if (order.nail_checked_sig === signature) {
            return true;
        }
        let result;
        try {
            result = await this.data.call("pos.order", "nail_check_supplies", [lines]);
        } catch {
            return true;  // mất mạng thì không chặn bán, chủ tiệm kiểm kho sau
        }

        if (result.no_bom.length) {
            const confirmed = await ask(this.dialog, {
                title: _t("Dịch vụ chưa có BOM (BP-02)"),
                body: _t(
                    "Dịch vụ sau chưa có định mức vật tư nên Odoo không kiểm tra được tồn và sẽ không trừ kho: %s.\n" +
                        "Nhân viên kiểm tra vật tư thực tế tại kệ. Đủ vật tư thì xác nhận bán.",
                    result.no_bom.join(", ")
                ),
                confirmLabel: _t("Đã kiểm tra, vẫn bán"),
                cancelLabel: _t("Quay lại"),
            });
            if (!confirmed) {
                return false;
            }
            order.nail_nobom_confirmed = true;
        }

        if (result.shortages.length) {
            const detail = result.shortages
                .map((s) => `• ${s.name}: cần ${s.need} ${s.uom}, còn ${s.available} ${s.uom}`)
                .join("\n");
            const cashier = this.getCashier ? this.getCashier() : null;
            if (cashier && cashier._role === "manager") {
                const override = await ask(this.dialog, {
                    title: _t("Không đủ vật tư theo BOM (BP-02)"),
                    body: _t(
                        "%s\n\nChủ tiệm xác nhận vẫn bán? Tồn kho sẽ âm và cần kiểm kê lại (BP-09).",
                        detail
                    ),
                    confirmLabel: _t("Vẫn bán (chủ tiệm)"),
                    cancelLabel: _t("Quay lại"),
                });
                if (!override) {
                    return false;
                }
                order.nail_stock_override = true;
                order.nail_override_by = cashier.name;
            } else {
                this.dialog.add(AlertDialog, {
                    title: _t("Không đủ vật tư theo BOM (BP-02)"),
                    body: _t(
                        "%s\n\nKhông thể thanh toán khi vật tư không đủ. Nhờ chủ tiệm đăng nhập POS để xác nhận, " +
                            "hoặc nhập thêm hàng / kiểm kê điều chỉnh tồn.",
                        detail
                    ),
                });
                return false;
            }
        }
        order.nail_checked_sig = signature;
        return true;
    },
});
