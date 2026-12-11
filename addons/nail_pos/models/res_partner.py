from odoo import fields, models

PAID_STATES = ("paid", "done", "invoiced")


class ResPartner(models.Model):
    _inherit = "res.partner"

    nail_service_count = fields.Integer("Lượt dịch vụ", compute="_compute_nail_service_count")

    def _compute_nail_service_count(self):
        data = self.env["pos.order.line"]._read_group(
            [("nail_partner_id", "in", self.ids), ("order_id.state", "in", PAID_STATES)],
            ["nail_partner_id"], ["__count"])
        counts = {partner.id: count for partner, count in data}
        for partner in self:
            partner.nail_service_count = counts.get(partner.id, 0)

    # BP-08.b: service history of the customer, with the technician of each service
    def action_nail_service_history(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("nail_pos.action_nail_service_history")
        action["domain"] = [("nail_partner_id", "=", self.id), ("order_id.state", "in", PAID_STATES)]
        action["context"] = {"search_default_group_date": 0}
        action["display_name"] = f"Lịch sử dịch vụ – {self.name}"
        return action
