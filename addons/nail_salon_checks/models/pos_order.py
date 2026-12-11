from collections import defaultdict

from odoo import _, api, fields, models

ACTIVITY_SUMMARY = "Dịch vụ chưa có BOM (BP-02)"


def is_service(product):
    return (product.categ_id.complete_name or "").startswith("Dịch vụ")


class PosOrder(models.Model):
    _inherit = "pos.order"

    # Set by the POS when the owner sells although supplies are short / staff confirm a service without BOM
    nail_stock_override = fields.Boolean("Bán khi thiếu vật tư (chủ tiệm xác nhận)", copy=False)
    nail_nobom_confirmed = fields.Boolean("Nhân viên xác nhận dịch vụ chưa có BOM", copy=False)
    nail_override_by = fields.Char("Người xác nhận bán khi thiếu vật tư", copy=False)
    # Services and quantities at the time of the last supply check ("product_id:qty;..."),
    # so the POS does not ask again when the order is unchanged since check-in
    nail_checked_sig = fields.Char("Dịch vụ đã kiểm tra vật tư", copy=False)

    @api.model
    def nail_lines_signature(self, lines):
        qty = defaultdict(float)
        for product_id, q in lines or []:
            if q and q > 0:
                qty[int(product_id)] += q
        return ";".join(f"{pid}:{round(q, 4):g}" for pid, q in sorted(qty.items()))

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        self._nail_log_stock_override()
        self._nail_warn_missing_bom()
        return res

    # ------------------------------------------------------------------
    # BP-02: supply check used at appointment check-in (nail_pos) and by the POS
    # when the cashier presses Payment (before any money is taken)
    # ------------------------------------------------------------------
    @api.model
    def nail_check_supplies(self, lines):
        """lines: [[product_id, qty], ...] -> {'shortages': [...], 'no_bom': [names]}"""
        self = self.sudo()  # read-only check; POS cashiers have no access to BOMs
        qty_by_product = defaultdict(float)
        for product_id, qty in lines or []:
            if qty and qty > 0:
                qty_by_product[int(product_id)] += qty
        products = self.env["product.product"].browse(list(qty_by_product)).exists()
        services = products.filtered(is_service)
        boms = self.env["mrp.bom"]._bom_find(services, company_id=self.env.company.id, bom_type="phantom")
        need = defaultdict(float)
        no_bom = self.env["product.product"]
        for service in services:
            bom = boms.get(service)
            if not bom:
                no_bom |= service
                continue
            _boms, bom_lines = bom.explode(service, qty_by_product[service.id])
            for bom_line, data in bom_lines:
                component = bom_line.product_id
                if not component.is_storable:
                    continue
                need[component] += bom_line.product_uom_id._compute_quantity(data["qty"], component.uom_id)
        shortages = []
        for component, qty in need.items():
            available = component.qty_available
            if qty > available + 1e-6:
                shortages.append({
                    "name": component.display_name,
                    "need": round(qty, 4),
                    "available": round(available, 4),
                    "uom": component.uom_id.name,
                })
        return {"shortages": shortages, "no_bom": no_bom.mapped("display_name")}

    def _nail_services_without_bom(self):
        self.ensure_one()
        tip = self.config_id.tip_product_id
        products = self.lines.product_id.filtered(lambda p: p != tip and is_service(p))
        if not products:
            return products
        boms = self.env["mrp.bom"]._bom_find(products, company_id=self.company_id.id, bom_type="phantom")
        return products.filtered(lambda p: not boms.get(p))

    def _nail_log_stock_override(self):
        for order in self.filtered("nail_stock_override"):
            who = order.nail_override_by or order.user_id.name
            order.sudo().message_post(body=_(
                "BP-02: Đơn được bán khi vật tư theo BOM không đủ, %(who)s (chủ tiệm) đã xác nhận. "
                "Tồn kho có thể âm, cần kiểm kê lại (BP-09).", who=who))

    # BP-02 exception: the sale goes through after staff confirmation; the owner is told to fix the BOM
    def _nail_warn_missing_bom(self):
        todo = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        owner = self.env.ref("base.user_admin", raise_if_not_found=False) or self.env.user
        for order in self:
            missing = order._nail_services_without_bom()
            if not missing:
                continue
            names = ", ".join(missing.mapped("display_name"))
            who = order.employee_id.name if "employee_id" in order._fields and order.employee_id else order.user_id.name
            confirmed = _(" Nhân viên %(who)s đã kiểm tra vật tư thực tế và xác nhận bán.", who=who) if order.nail_nobom_confirmed else ""
            order.sudo().message_post(body=_(
                "BP-02: Dịch vụ chưa có BOM nên không trừ vật tư: %(names)s.%(confirmed)s "
                "Chủ tiệm cần tạo BOM và điều chỉnh tồn kho thủ công.", names=names, confirmed=confirmed))
            for template in missing.product_tmpl_id:
                open_acts = template.sudo().activity_ids.filtered(lambda a: a.summary == ACTIVITY_SUMMARY)
                if open_acts:
                    continue
                template.sudo().activity_schedule(
                    activity_type_id=todo.id if todo else False,
                    summary=ACTIVITY_SUMMARY,
                    note=_("Đơn %(order)s bán dịch vụ này nhưng chưa có định mức (BOM kit), "
                           "vật tư chưa được trừ. Tạo BOM cho dịch vụ và điều chỉnh tồn kho thủ công.",
                           order=order.name),
                    user_id=owner.id,
                )
