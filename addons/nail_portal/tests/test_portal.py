from datetime import datetime

from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestNailPortal(HttpCase):
    """Public website pages render, and a portal customer sees only their own appointments.
    Runs inside the test transaction: nothing (users, partners, events) is kept."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.portal_user = new_test_user(cls.env, login="nail_portal_test", groups="base.group_portal",
                                        name="Khách Portal Test")
        cls.portal_user.partner_id.phone = "+1 405-555-0999"
        other = cls.env["res.partner"].create({"name": "Khách Khác Test", "phone": "+1 405-555-0998"})
        Event = cls.env["calendar.event"]
        # 'cancelled' skips the opening-hours / capacity checks, which are tested in nail_appointment
        cls.mine = Event.create({
            "name": "Mine", "is_salon_appointment": True, "customer_id": cls.portal_user.partner_id.id,
            "start": datetime(2030, 1, 7, 3), "stop": datetime(2030, 1, 7, 4), "salon_state": "cancelled"})
        cls.theirs = Event.create({
            "name": "Theirs", "is_salon_appointment": True, "customer_id": other.id,
            "start": datetime(2030, 1, 8, 3), "stop": datetime(2030, 1, 8, 4), "salon_state": "cancelled"})

    def test_public_pages(self):
        home = self.url_open("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Cổng khách hàng", home.text)
        services = self.url_open("/dich-vu")
        self.assertEqual(services.status_code, 200)
        self.assertIn("Bảng giá", services.text)

    def test_discount_on_price_list(self):
        service = self.env["product.product"].search(
            [("categ_id.complete_name", "=like", "Dịch vụ%"), ("list_price", ">", 0)], limit=1)
        config = self.env["pos.config"].search([("use_pricelist", "=", True)], limit=1)
        if not (service and config.pricelist_id):
            self.skipTest("needs scripts/discount_config.py")
        self.assertNotIn("-37%", self.url_open("/dich-vu").text)
        self.env["product.pricelist.item"].create({
            "pricelist_id": config.pricelist_id.id, "applied_on": "1_product",
            "product_tmpl_id": service.product_tmpl_id.id,
            "compute_price": "percentage", "percent_price": 37})
        self.assertIn("-37%", self.url_open("/dich-vu").text)
        self.assertAlmostEqual(
            config.pricelist_id._get_product_price(service, 1.0), service.list_price * 0.63, 2)

    def test_portal_requires_login(self):
        res = self.url_open("/my/appointments")
        self.assertIn("/web/login", res.url)

    def test_portal_own_records_only(self):
        self.authenticate("nail_portal_test", "nail_portal_test")
        self.assertEqual(self.url_open("/my").status_code, 200)
        res = self.url_open("/my/appointments?filterby=all")
        self.assertEqual(res.status_code, 200)
        self.assertIn("07/01/2030", res.text)
        self.assertNotIn("08/01/2030", res.text)
        self.assertEqual(self.url_open("/my/services").status_code, 200)
