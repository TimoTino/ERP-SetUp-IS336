from datetime import date, datetime

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestNailCommission(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = "Asia/Ho_Chi_Minh"
        cls.tech_a = cls.env["hr.employee"].create({"name": "Test Tech A"})
        cls.tech_b = cls.env["hr.employee"].create({"name": "Test Tech B"})
        cls.nail = cls._service("Test Manicure", 20.0, 50)
        cls.wax = cls._service("Test Wax", 30.0, 40)
        cls.no_rate = cls._service("Test No Rate", 10.0, 0)
        cls.config = cls.env["pos.config"].create({"name": "Test commission"})
        cls.config.open_ui()
        cls.session = cls.config.current_session_id
        cls.method = cls.config.payment_method_ids[:1]

    @classmethod
    def _service(cls, name, price, rate):
        return cls.env["product.product"].create({
            "name": name, "list_price": price, "type": "service", "available_in_pos": True,
            "taxes_id": [Command.clear()], "nail_commission_rate": rate})

    def _sell(self, lines, when=datetime(2020, 3, 2, 5, 0)):
        """lines: [(product, qty, technician, refunded_line or None)]"""
        total = sum(p.lst_price * q for p, q, _t, _r in lines)
        order = self.env["pos.order"].create({
            "session_id": self.session.id, "date_order": when,
            "amount_tax": 0.0, "amount_total": total, "amount_paid": 0.0, "amount_return": 0.0,
            "lines": [Command.create({
                "product_id": p.id, "qty": q, "price_unit": p.lst_price,
                "price_subtotal": p.lst_price * q, "price_subtotal_incl": p.lst_price * q,
                "nail_employee_id": t.id, "refunded_orderline_id": r.id if r else False,
            }) for p, q, t, r in lines]})
        order.add_payment({"pos_order_id": order.id, "amount": total, "payment_method_id": self.method.id})
        order.action_pos_order_paid()
        return order

    def _period(self, date_from=date(2020, 3, 1), date_to=date(2020, 3, 7)):
        period = self.env["nail.commission.period"].create({"date_from": date_from, "date_to": date_to})
        period.action_compute()
        return period

    def _totals(self, period):
        return {line.employee_id: line.total_amount for line in period.line_ids}

    def test_recorded_at_payment_and_rate_change_keeps_history(self):
        order = self._sell([(self.nail, 1, self.tech_a, None), (self.wax, 2, self.tech_b, None)])
        self.assertEqual(order.lines.mapped("nail_commission_amount"), [10.0, 24.0])
        self.nail.nail_commission_rate = 10
        self.assertEqual(self._totals(self._period()), {self.tech_a: 10.0, self.tech_b: 24.0})

    def test_refund_goes_back_to_original_technician_and_rate(self):
        sale = self._sell([(self.nail, 1, self.tech_a, None)])
        self.nail.nail_commission_rate = 10
        refund = self._sell([(self.nail, -1, self.tech_b, sale.lines)])
        self.assertEqual(refund.lines.nail_employee_id, self.tech_a)
        self.assertEqual(refund.lines.nail_commission_amount, -10.0)
        self.assertEqual(self._totals(self._period()), {self.tech_a: 0.0})

    def test_date_range_uses_local_days(self):
        self._sell([(self.nail, 1, self.tech_a, None)], when=datetime(2020, 3, 7, 16, 0))  # 23:00 on 7/3
        self._sell([(self.nail, 1, self.tech_a, None)], when=datetime(2020, 3, 7, 18, 0))  # 01:00 on 8/3
        self.assertEqual(self._totals(self._period()), {self.tech_a: 10.0})

    def test_no_line_is_paid_twice_and_approved_period_is_locked(self):
        order = self._sell([(self.nail, 1, self.tech_a, None)])
        period = self._period()
        period.action_approve()
        self.assertFalse(self._period().line_ids)
        with self.assertRaises(UserError):
            order.lines.nail_employee_id = self.tech_b
        with self.assertRaises(UserError):
            period.line_ids.write({"adjustment": 5, "adjustment_note": "test"})
        with self.assertRaises(UserError):
            period.action_compute()
        period.action_mark_paid()
        self.assertEqual(period.state, "paid")
        with self.assertRaises(UserError):
            period.action_reset_draft()
        with self.assertRaises(UserError):
            period.unlink()

    def test_sale_missed_by_a_closed_period_goes_to_the_next(self):
        self._sell([(self.nail, 1, self.tech_a, None)])
        self._period().action_approve()
        self._sell([(self.wax, 1, self.tech_a, None)], when=datetime(2020, 3, 7, 5, 0))
        self.assertEqual(self._totals(self._period(date(2020, 3, 8), date(2020, 3, 14))), {self.tech_a: 12.0})

    def test_wrong_technician_and_adjustment(self):
        order = self._sell([(self.nail, 1, self.tech_a, None)])
        period = self._period()
        order.lines.nail_employee_id = self.tech_b
        with self.assertRaises(UserError):
            period.action_approve()
        period.action_compute()
        self.assertEqual(self._totals(period), {self.tech_b: 10.0})
        period.line_ids.write({"adjustment": -2, "adjustment_note": "test"})
        period.action_compute()
        self.assertEqual(period.amount_total, 8.0)

    def test_missing_rate_blocks_approval(self):
        self._sell([(self.no_rate, 1, self.tech_a, None)])
        period = self._period()
        self.assertTrue(period.missing_rate_text)
        with self.assertRaises(UserError):
            period.action_approve()
        self.no_rate.nail_commission_rate = 30
        period.action_compute()
        self.assertEqual(self._totals(period), {self.tech_a: 3.0})
        period.action_approve()

    def test_cashier_cannot_approve(self):
        self._sell([(self.nail, 1, self.tech_a, None)])
        period = self._period()
        cashier = self.env["res.users"].create({
            "name": "Test cashier", "login": "test_commission_cashier",
            "group_ids": [Command.set([self.env.ref("point_of_sale.group_pos_user").id])]})
        with self.assertRaises(Exception):
            period.with_user(cashier).action_approve()
