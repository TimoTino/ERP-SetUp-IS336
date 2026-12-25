from datetime import datetime, timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestNailMembership(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create({"name": "Member Test", "phone": "+1 405-555-0997"})
        cls.service = cls.env["product.product"].create({
            "name": "Test Member Service", "list_price": 100.0, "type": "service", "available_in_pos": True,
            "taxes_id": [Command.clear()]})
        cls.config = cls.env["pos.config"].create({"name": "Test membership"})
        cls.config.open_ui()
        cls.method = cls.config.payment_method_ids[:1]
        cls.days = 0

    def _visit(self, times, same_day=False):
        for _i in range(times):
            if not same_day:
                type(self).days += 1
            order = self.env["pos.order"].create({
                "session_id": self.config.current_session_id.id, "partner_id": self.customer.id,
                "date_order": datetime(2020, 1, 1, 5) + timedelta(days=self.days),
                "amount_tax": 0.0, "amount_total": 100.0, "amount_paid": 0.0, "amount_return": 0.0,
                "lines": [Command.create({"product_id": self.service.id, "qty": 1, "price_unit": 100.0,
                                          "price_subtotal": 100.0, "price_subtotal_incl": 100.0})]})
            order.add_payment({"pos_order_id": order.id, "amount": 100.0, "payment_method_id": self.method.id})
            order.action_pos_order_paid()

    def test_eligibility_and_upgrade(self):
        self._visit(9)
        self._visit(3, same_day=True)
        self.assertEqual(self.customer.nail_visit_count, 9)
        self.assertFalse(self.customer.nail_upgrade_to)
        with self.assertRaises(UserError):
            self.customer.action_nail_upgrade()
        self._visit(1)
        self.assertEqual(self.customer.nail_upgrade_to, "vip")
        self.assertFalse(self.customer.nail_member_tier)  # nothing changes until the owner upgrades
        self.customer.action_nail_upgrade()
        self.assertEqual(self.customer.nail_member_tier, "vip")
        self.assertFalse(self.customer.nail_upgrade_to)
        self._visit(10)
        self.assertEqual(self.customer.nail_upgrade_to, "vip_plus")
        self.customer.action_nail_upgrade()
        self.assertEqual(self.customer.nail_member_tier, "vip_plus")

    def test_discount_is_not_added_to_a_promotion(self):
        self.customer.nail_member_tier = "vip_plus"
        self.assertEqual(self.customer._nail_member_discount(100.0, 100.0), 10.0)
        self.assertEqual(self.customer._nail_member_discount(100.0, 80.0), 0.0)
        self.assertAlmostEqual(95.0 * (1 - self.customer._nail_member_discount(100.0, 95.0) / 100), 90.0, 2)
        event = self.env["calendar.event"].new({"customer_id": self.customer.id})
        self.assertEqual(event._nail_line_extra_vals(self.service, 100.0)["discount"], 10.0)

    def test_cashier_cannot_change_tier(self):
        cashier = self.env["res.users"].create({
            "name": "Test cashier", "login": "test_member_cashier",
            "group_ids": [Command.set([self.env.ref("point_of_sale.group_pos_user").id,
                                       self.env.ref("base.group_partner_manager").id])]})
        self._visit(10)
        with self.assertRaises(AccessError):
            self.customer.with_user(cashier).action_nail_upgrade()
        with self.assertRaises(AccessError):
            self.customer.with_user(cashier).write({"nail_member_tier": "vip"})
