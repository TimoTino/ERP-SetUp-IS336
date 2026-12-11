from odoo import api, fields, models


class PosOrder(models.Model):
    _inherit = "pos.order"

    nail_appointment_id = fields.Many2one("calendar.event", "Lịch hẹn", index=True, copy=False, readonly=True)


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    # BP-01 step 4: technician of each service line (basis for BP-05 commission and BP-08.b history)
    nail_employee_id = fields.Many2one("hr.employee", "Thợ thực hiện", index=True)
    nail_order_date = fields.Datetime(related="order_id.date_order", string="Ngày")
    nail_partner_id = fields.Many2one(related="order_id.partner_id", string="Khách hàng", store=True, index=True)
    nail_order_state = fields.Selection(related="order_id.state", string="Trạng thái đơn")

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ["nail_employee_id"]
