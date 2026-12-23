from odoo import _, api, fields, models
from odoo.exceptions import UserError

PAID_STATES = ("paid", "done", "invoiced")
FROZEN_FIELDS = ("nail_employee_id", "nail_commission_rate", "nail_commission_amount", "price_subtotal")


class PosOrder(models.Model):
    _inherit = "pos.order"

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        # BP-01.b: record the commission of each service line when the order is paid
        self.sudo().lines._nail_record_commission()
        return res


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    # Rate and amount are copied at payment time: changing a product rate later keeps old periods unchanged
    nail_commission_rate = fields.Float("Tỷ lệ hoa hồng (%)", digits=(5, 2), copy=False, readonly=True,
                                        aggregator="avg")
    nail_commission_amount = fields.Monetary("Tiền hoa hồng", currency_field="currency_id", copy=False,
                                             readonly=True)
    nail_commission_date = fields.Datetime("Ngày bán", related="order_id.date_order", store=True, index=True)
    nail_commission_line_id = fields.Many2one("nail.commission.line", "Dòng kỳ hoa hồng", copy=False,
                                              readonly=True, index=True, ondelete="set null")
    nail_commission_period_id = fields.Many2one(related="nail_commission_line_id.period_id", store=True,
                                                index=True, string="Kỳ hoa hồng")

    def _nail_record_commission(self):
        for line in self:
            if line.nail_commission_period_id.state in ("approved", "paid"):
                continue
            original = line.refunded_orderline_id
            if original and original.nail_employee_id:
                # A refund is taken back from the technician (and at the rate) of the original line
                employee = original.nail_employee_id
                rate = original.nail_commission_rate or line.product_id.nail_commission_rate
            else:
                employee = line.nail_employee_id
                rate = line.product_id.nail_commission_rate
            if not employee:
                continue
            line.write({
                "nail_employee_id": employee.id,
                "nail_commission_rate": rate,
                "nail_commission_amount": line.currency_id.round(line.price_subtotal * rate / 100.0),
            })

    @api.model
    def _nail_backfill_commission(self):
        """Lines sold before this version: record them with the current product rate."""
        lines = self.search([("order_id.state", "in", PAID_STATES), ("nail_employee_id", "!=", False),
                             ("nail_commission_rate", "=", 0), ("nail_commission_line_id", "=", False)])
        lines._nail_record_commission()
        return len(lines)

    def write(self, vals):
        changed = [name for name in FROZEN_FIELDS if name in vals]
        if changed:
            for line in self.filtered(lambda l: l.nail_commission_period_id.state in ("approved", "paid")):
                for name in changed:
                    old = line[name].id if name == "nail_employee_id" else line[name]
                    if (old or False) != (vals[name] or False):
                        raise UserError(_("Dòng %s thuộc kỳ hoa hồng đã duyệt nên không sửa được.",
                                          line.full_product_name or line.product_id.display_name))
        return super().write(vals)
