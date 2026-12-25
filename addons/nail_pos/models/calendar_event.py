from odoo import _, fields, models
from odoo.exceptions import UserError


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    nail_pos_order_ids = fields.One2many("pos.order", "nail_appointment_id", "Đơn POS")
    nail_pos_order_count = fields.Integer(compute="_compute_nail_pos_order_count")

    def _compute_nail_pos_order_count(self):
        for event in self:
            event.nail_pos_order_count = len(event.nail_pos_order_ids)

    # BP-07 check-in -> BP-02 supply check -> draft POS order for BP-01.
    # The check-in itself is always recorded (the customer is here); only the POS order waits.
    def action_salon_checkin(self):
        res = super().action_salon_checkin()
        events = self.filtered("is_salon_appointment")
        if len(events) == 1:
            return events._nail_start_pos_order()
        messages = []
        for event in events:
            messages += event._nail_prepare_pos_order(check=True)
        return self._nail_notify(_("Check-in"), messages) if messages else res

    def action_nail_create_pos_order(self):
        self.ensure_one()
        return self._nail_start_pos_order(raise_if_no_session=True)

    def _nail_start_pos_order(self, raise_if_no_session=False):
        """Check BOM supplies; open the confirmation wizard when something is short or has no BOM."""
        self.ensure_one()
        blocker = self._nail_pos_blocker(raise_if_no_session)
        if blocker:
            return self._nail_notify(_("Check-in"), [blocker])
        check = self._nail_supply_check()
        if check["shortages"] or check["no_bom"]:
            wizard = self.env["nail.checkin.supply.wizard"].create({
                "event_id": self.id,
                "shortage_text": "\n".join(
                    f"• {s['name']}: cần {s['need']} {s['uom']}, còn {s['available']} {s['uom']}"
                    for s in check["shortages"]),
                "nobom_text": ", ".join(check["no_bom"]),
            })
            return {
                "type": "ir.actions.act_window",
                "name": _("Kiểm tra vật tư (BP-02)"),
                "res_model": "nail.checkin.supply.wizard",
                "res_id": wizard.id,
                "view_mode": "form",
                "target": "new",
            }
        return self._nail_notify(_("Check-in"), self._nail_prepare_pos_order())

    def _nail_notify(self, title, messages):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": title,
                "message": "\n".join(messages),
                "sticky": True,
                "type": "warning" if any(m.startswith("⚠") for m in messages) else "success",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def _nail_order_lines(self):
        qty = self.guest_count or 1
        return [[s.id, qty] for s in self.service_ids]

    def _nail_line_extra_vals(self, service, price):
        """Extra values of a check-in order line (hook: member discount)."""
        return {}

    def _nail_supply_check(self):
        return self.env["pos.order"].nail_check_supplies(self._nail_order_lines())

    def _nail_pos_blocker(self, raise_if_no_session=False):
        """Reason why no POS order can be prepared now, or False."""
        if self.nail_pos_order_ids.filtered(lambda o: o.state == "draft"):
            return _("Lịch hẹn đã có đơn POS nháp.")
        if not self.env["pos.session"].search_count([("state", "=", "opened")], limit=1):
            if raise_if_no_session:
                raise UserError(_("Chưa có phiên POS nào đang mở. Thu ngân mở phiên POS rồi bấm lại 'Tạo đơn POS'."))
            return _("⚠ Đã check-in nhưng chưa có phiên POS đang mở: mở phiên POS rồi bấm 'Tạo đơn POS' trên lịch hẹn.")
        if not self.service_ids:
            return _("⚠ Lịch hẹn chưa có dịch vụ nên chưa tạo đơn POS.")
        return False

    def action_nail_open_pos_orders(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("point_of_sale.action_pos_pos_form")
        action["domain"] = [("nail_appointment_id", "=", self.id)]
        action["context"] = {}
        if self.nail_pos_order_count == 1:
            action.update(view_mode="form", views=[(False, "form")], res_id=self.nail_pos_order_ids.id)
        return action

    def _nail_prepare_pos_order(self, stock_override=False, nobom_confirmed=False, check=False):
        """Create a draft POS order (customer, services, technician) in the open POS session.

        stock_override / nobom_confirmed: decisions taken in the check-in wizard (BP-02).
        check=True (several check-ins at once): skip the order when supplies are short or a service has no BOM.
        """
        self.ensure_one()
        blocker = self._nail_pos_blocker()
        if blocker:
            return [blocker]
        if check:
            res = self._nail_supply_check()
            if res["shortages"] or res["no_bom"]:
                return [_("⚠ %s: thiếu vật tư hoặc dịch vụ chưa có BOM, mở lịch hẹn và bấm 'Tạo đơn POS'.") % self.name]
        session = self.env["pos.session"].search([("state", "=", "opened")], limit=1)
        config = session.config_id
        qty = self.guest_count or 1
        line_vals = []
        for service in self.service_ids:
            taxes = service.taxes_id.filtered(lambda t: t.company_id == config.company_id)
            price = config.pricelist_id._get_product_price(service, qty) if config.pricelist_id else service.lst_price
            line_vals.append((0, 0, {
                "product_id": service.id,
                "full_product_name": service.display_name,
                "qty": qty,
                "price_unit": price,
                "tax_ids": [(6, 0, taxes.ids)],
                "nail_employee_id": self.staff_id.id,
                **self._nail_line_extra_vals(service, price),
                "price_subtotal": 0.0,
                "price_subtotal_incl": 0.0,
            }))
        order = self.env["pos.order"].sudo().create({
            "session_id": session.id,
            "partner_id": self.customer_id.id,
            "pricelist_id": config.pricelist_id.id,
            "fiscal_position_id": config.default_fiscal_position_id.id,
            "nail_appointment_id": self.id,
            "nail_stock_override": stock_override,
            "nail_override_by": self.env.user.name if stock_override else False,
            "nail_nobom_confirmed": nobom_confirmed,
            "nail_checked_sig": self.env["pos.order"].nail_lines_signature(self._nail_order_lines()),
            "amount_tax": 0.0, "amount_total": 0.0, "amount_paid": 0.0, "amount_return": 0.0,
            "lines": line_vals,
        })
        for line in order.lines:
            line._onchange_amount_line_all()
        order._compute_prices()
        # Tell open POS screens to fetch the new draft order
        config.notify_synchronisation(session.id, 0, {"pos.order": order.ids, "pos.order.line": order.lines.ids})
        messages = [_("Đã tạo đơn POS nháp %(name)s cho %(customer)s trong phiên %(session)s.",
                      name=order.pos_reference or order.name, customer=self.customer_id.name, session=session.name)]
        if not self.staff_id:
            messages.append(_("⚠ Lịch hẹn chưa có thợ: thu ngân chọn thợ cho từng dòng trên POS."))
        return messages
