from odoo import fields, models


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    nail_order_state = fields.Selection(string="Trạng thái đơn", related="order_id.state", store=True)
