from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    nail_duration = fields.Integer(
        "Thời lượng dịch vụ (phút)",
        help="Used by salon appointments to compute the end time of a booking.",
    )
