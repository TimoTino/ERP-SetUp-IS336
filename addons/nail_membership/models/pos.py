from odoo import api, fields, models


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    # The part of the line discount that came from the member card (so the POS can update it)
    nail_member_discount = fields.Float("Giảm thành viên (%)", digits="Discount")

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ["nail_member_discount"]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    nail_is_service = fields.Boolean(compute="_compute_nail_is_service")

    @api.depends("categ_id.complete_name")
    def _compute_nail_is_service(self):
        for product in self:
            product.nail_is_service = (product.categ_id.complete_name or "").startswith("Dịch vụ")

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ["nail_is_service"]
