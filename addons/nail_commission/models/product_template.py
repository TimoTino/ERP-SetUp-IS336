from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    nail_commission_rate = fields.Float(
        string="Tỷ lệ hoa hồng (%)", digits=(5, 2), default=0.0,
        help="Phần trăm giá dịch vụ (trước tip) trả cho thợ làm dịch vụ này (BP-05).")

    @api.constrains("nail_commission_rate")
    def _check_nail_commission_rate(self):
        for t in self:
            if not 0 <= t.nail_commission_rate <= 100:
                raise ValidationError("Tỷ lệ hoa hồng phải nằm trong khoảng 0–100%.")
