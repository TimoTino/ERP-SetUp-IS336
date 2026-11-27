from odoo import _, models

ACTIVITY_SUMMARY = "Dịch vụ chưa có BOM (BP-02)"


class PosOrder(models.Model):
    _inherit = "pos.order"

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        self._nail_warn_missing_bom()
        return res

    def _nail_services_without_bom(self):
        self.ensure_one()
        tip = self.config_id.tip_product_id
        products = self.lines.product_id.filtered(
            lambda p: p != tip and (p.categ_id.complete_name or "").startswith("Dịch vụ"))
        if not products:
            return products
        boms = self.env["mrp.bom"]._bom_find(products, company_id=self.company_id.id, bom_type="phantom")
        return products.filtered(lambda p: not boms.get(p))

    # BP-02 exception: the sale goes through, but the owner is told to adjust stock by hand
    def _nail_warn_missing_bom(self):
        todo = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        owner = self.env.ref("base.user_admin", raise_if_not_found=False) or self.env.user
        for order in self:
            missing = order._nail_services_without_bom()
            if not missing:
                continue
            names = ", ".join(missing.mapped("display_name"))
            order.sudo().message_post(body=_(
                "BP-02: Dịch vụ chưa có BOM nên không trừ vật tư: %(names)s. "
                "Chủ tiệm cần điều chỉnh tồn kho thủ công.", names=names))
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
