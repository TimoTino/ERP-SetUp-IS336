from odoo import api, fields, models


class NailAutomation(models.AbstractModel):
    _name = "nail.automation"
    _description = "Salon automation helpers"

    @api.model
    def _todo(self, record, summary, note):
        """One open To-Do per record and summary."""
        owner = self.env.ref("base.user_admin")
        if self.env["mail.activity"].search_count([
                ("res_model", "=", record._name), ("res_id", "=", record.id), ("summary", "=", summary)]):
            return
        record.sudo().activity_schedule("mail.mail_activity_data_todo", user_id=owner.id,
                                        summary=summary, note=note)

    @api.model
    def check_low_stock(self, products):
        rules = self.env["stock.warehouse.orderpoint"].sudo().search([("product_id", "in", products.ids)])
        for product in rules.product_id:
            minimum = sum(rules.filtered(lambda r: r.product_id == product).mapped("product_min_qty"))
            if product.sudo().qty_available < minimum:
                self._todo(product.product_tmpl_id, "Vật tư dưới mức tối thiểu",
                           "%s còn %g, mức tối thiểu %g." % (product.name, product.sudo().qty_available, minimum))

    @api.model
    def remind_open_session(self):
        for session in self.env["pos.session"].search([("state", "!=", "closed")]):
            self._todo(session, "Nhắc chốt ngày", "Phiên %s chưa đóng." % session.name)
