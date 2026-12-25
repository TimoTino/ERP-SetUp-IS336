from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestConsumption(TransactionCase):

    def test_kit_move_is_counted_for_its_service(self):
        supply = self.env["product.product"].create({"name": "Sơn thử", "is_storable": True, "standard_price": 10.0})
        service = self.env["product.product"].create({"name": "Dịch vụ thử", "type": "consu"})
        bom = self.env["mrp.bom"].create({
            "product_tmpl_id": service.product_tmpl_id.id, "type": "phantom",
            "bom_line_ids": [(0, 0, {"product_id": supply.id, "product_qty": 0.5})]})
        shelf = self.env.ref("stock.stock_location_stock")
        customers = self.env.ref("stock.stock_location_customers")
        move = self.env["stock.move"].create({
            "product_id": supply.id, "product_uom_qty": 2.0, "product_uom": supply.uom_id.id,
            "location_id": shelf.id, "location_dest_id": customers.id, "bom_line_id": bom.bom_line_ids.id})
        move._action_confirm(merge=False)
        move.quantity = 2.0
        move.picked = True
        move._action_done()
        self.env.flush_all()
        row = self.env["nail.supply.consumption"].search([("product_id", "=", supply.id)])
        self.assertEqual(row.service_id, service.product_tmpl_id)
        self.assertAlmostEqual(row.quantity, 2.0)
        self.assertAlmostEqual(row.value, 20.0)
