from odoo import fields, models
from odoo.tools import SQL


class NailSupplyConsumption(models.Model):
    _name = "nail.supply.consumption"
    _description = "Tiêu hao vật tư theo dịch vụ"
    _auto = False
    _order = "date desc, id desc"

    date = fields.Datetime("Ngày", readonly=True)
    service_id = fields.Many2one("product.template", "Dịch vụ", readonly=True)
    product_id = fields.Many2one("product.product", "Vật tư", readonly=True)
    uom_id = fields.Many2one("uom.uom", "Đơn vị", readonly=True)
    quantity = fields.Float("Số lượng dùng", readonly=True, digits=(16, 4))
    value = fields.Float("Giá trị vật tư (USD)", readonly=True, digits=(16, 2))

    @property
    def _table_query(self):
        # hàng trả từ khách được tính số âm
        return SQL("""
            SELECT m.id, m.date, b.product_tmpl_id AS service_id, m.product_id, t.uom_id,
                   m.quantity * mu.factor / pu.factor * m.sign AS quantity,
                   m.quantity * mu.factor / pu.factor * m.sign
                       * COALESCE((p.standard_price ->> %(company)s)::numeric, 0) AS value
              FROM (SELECT sm.id, sm.date, sm.product_id, sm.quantity, sm.product_uom, sm.bom_line_id,
                           CASE WHEN dest.usage = 'customer' THEN 1 ELSE -1 END AS sign
                      FROM stock_move sm
                      JOIN stock_location src ON src.id = sm.location_id
                      JOIN stock_location dest ON dest.id = sm.location_dest_id
                     WHERE sm.state = 'done' AND sm.company_id = %(company_id)s
                       AND (dest.usage = 'customer' OR src.usage = 'customer')) m
              JOIN mrp_bom_line bl ON bl.id = m.bom_line_id
              JOIN mrp_bom b ON b.id = bl.bom_id AND b.type = 'phantom'
              JOIN product_product p ON p.id = m.product_id
              JOIN product_template t ON t.id = p.product_tmpl_id
              JOIN uom_uom mu ON mu.id = m.product_uom
              JOIN uom_uom pu ON pu.id = t.uom_id
        """, company=str(self.env.company.id), company_id=self.env.company.id)
