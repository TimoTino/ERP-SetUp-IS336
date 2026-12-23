from datetime import timedelta

from odoo import api, fields, models


class NailSupplyNote(models.Model):
    """What the owner knows and the history does not: a holiday week, a vendor out of stock..."""
    _name = "nail.supply.note"
    _description = "Owner note for the AI"
    _order = "id desc"

    name = fields.Char(string="Ghi chú", required=True,
                       help="Ví dụ: 'Tuần sau đông khách dịp lễ'. Nội dung được gửi tới dịch vụ AI: "
                            "không ghi tên hay số điện thoại khách.")
    valid_until = fields.Date(string="Áp dụng đến hết ngày",
                              default=lambda self: fields.Date.context_today(self) + timedelta(days=14))
    active = fields.Boolean(default=True)

    @api.model
    def _current(self):
        today = fields.Date.context_today(self)
        return self.search(["|", ("valid_until", "=", False), ("valid_until", ">=", today)])
