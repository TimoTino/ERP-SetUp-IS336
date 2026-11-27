from datetime import timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

ACTIVE_STATES = ("booked", "checked_in")
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
NO_SHOW_GRACE_MINUTES = 30


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    is_salon_appointment = fields.Boolean("Lịch hẹn tiệm", index=True)
    customer_id = fields.Many2one("res.partner", "Khách hàng", index=True)
    customer_phone = fields.Char(related="customer_id.phone", string="SĐT khách")
    service_ids = fields.Many2many(
        "product.product", "calendar_event_nail_service_rel", "event_id", "product_id",
        string="Dịch vụ", domain="[('categ_id.complete_name', '=like', 'Dịch vụ%')]",
    )
    guest_count = fields.Integer("Số khách", default=1)
    staff_id = fields.Many2one("hr.employee", "Thợ nail", index=True)
    salon_state = fields.Selection(
        [("booked", "Đã đặt"), ("checked_in", "Đã check-in"),
         ("cancelled", "Đã hủy"), ("no_show", "Không đến")],
        "Trạng thái lịch hẹn", default="booked", tracking=True, index=True,
    )
    checkin_time = fields.Datetime("Thời gian check-in", readonly=True, copy=False)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get("default_is_salon_appointment") and "alarm_ids" in fields_list:
            reminder = self.env.ref("calendar.alarm_mail_1", raise_if_not_found=False)  # email 3h before
            if reminder:
                res["alarm_ids"] = [(6, 0, reminder.ids)]
        return res

    @api.onchange("service_ids")
    def _onchange_nail_services(self):
        for event in self:
            minutes = sum(event.service_ids.mapped("nail_duration"))
            if minutes:
                event.duration = minutes / 60.0

    @api.onchange("customer_id", "service_ids")
    def _onchange_nail_title(self):
        for event in self.filtered("is_salon_appointment"):
            if event.customer_id:
                services = ", ".join(event.service_ids.mapped("name")) or _("Lịch hẹn")
                event.name = f"{services} – {event.customer_id.name}"
                event.partner_ids = [(4, event.customer_id.id)]

    def _nail_tz(self):
        return pytz.timezone(self.env.company.resource_calendar_id.tz or "UTC")

    @staticmethod
    def _nail_local(dt, tz):
        return pytz.utc.localize(dt).astimezone(tz)

    def _nail_technicians(self):
        return self.env["hr.employee"].search([]).filtered(
            lambda e: "thợ" in (e.job_title or "").lower())

    def _check_nail_opening_hours(self):
        self.ensure_one()
        cal = self.env.company.resource_calendar_id
        if not cal:
            return
        tz = self._nail_tz()
        start, stop = self._nail_local(self.start, tz), self._nail_local(self.stop, tz)
        slots = cal.attendance_ids.filtered(
            lambda a: int(a.dayofweek) == start.weekday() and a.day_period != "lunch"
            and not a.display_type)
        if not slots:
            raise ValidationError(_("BP-07-E01: Tiệm nghỉ vào %(day)s (%(date)s). Vui lòng chọn ngày khác.",
                                    day=WEEKDAYS[start.weekday()], date=start.strftime("%d/%m/%Y")))
        open_h, close_h = min(slots.mapped("hour_from")), max(slots.mapped("hour_to"))
        midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
        start_h = (start - midnight).total_seconds() / 3600
        stop_h = (stop - midnight).total_seconds() / 3600
        if start_h < open_h or stop_h > close_h:
            raise ValidationError(_(
                "BP-07-E01: Khung giờ %(start)s–%(stop)s nằm ngoài giờ mở cửa (%(open)02d:00–%(close)02d:00). "
                "Vui lòng chọn lại giờ.", start=start.strftime("%H:%M"), stop=stop.strftime("%H:%M"),
                open=int(open_h), close=int(close_h)))

    @api.constrains("start", "stop", "staff_id", "salon_state", "guest_count",
                    "is_salon_appointment", "customer_id")
    def _check_nail_slot(self):
        for event in self.filtered(lambda e: e.is_salon_appointment and not e.allday
                                   and e.salon_state in ACTIVE_STATES):
            if not event.customer_id:
                raise ValidationError(_("Lịch hẹn tiệm phải có khách hàng (BP-08.a)."))
            if event.guest_count < 1:
                raise ValidationError(_("Số khách phải từ 1 trở lên."))
            event._check_nail_opening_hours()
            overlapping = self.search([
                ("id", "!=", event.id), ("is_salon_appointment", "=", True),
                ("salon_state", "in", ACTIVE_STATES),
                ("start", "<", event.stop), ("stop", ">", event.start)])
            if event.staff_id:
                clash = overlapping.filtered(lambda o: o.staff_id == event.staff_id)[:1]
                if clash:
                    tz = self._nail_tz()
                    raise ValidationError(_(
                        "BP-07-E02: %(staff)s đã có lịch \"%(other)s\" lúc %(start)s–%(stop)s. "
                        "Vui lòng chọn thợ khác hoặc đổi giờ.", staff=event.staff_id.name, other=clash.name,
                        start=self._nail_local(clash.start, tz).strftime("%H:%M"),
                        stop=self._nail_local(clash.stop, tz).strftime("%H:%M")))
            capacity = len(self._nail_technicians())
            booked = sum(overlapping.mapped("guest_count")) + event.guest_count
            if capacity and booked > capacity:
                raise ValidationError(_(
                    "BP-07-E01: Khung giờ này đã kín (%(booked)s khách cho %(capacity)s thợ). "
                    "Vui lòng chọn giờ khác.", booked=booked, capacity=capacity))

    # Steps 15-17 / E04-E05
    def action_salon_checkin(self):
        self.write({"salon_state": "checked_in", "checkin_time": fields.Datetime.now()})

    def action_salon_cancel(self):
        self.write({"salon_state": "cancelled"})

    def action_salon_no_show(self):
        self.write({"salon_state": "no_show"})

    def action_salon_reset(self):
        self.write({"salon_state": "booked", "checkin_time": False})

    @api.model
    def _cron_mark_salon_no_show(self):
        limit = fields.Datetime.now() - timedelta(minutes=NO_SHOW_GRACE_MINUTES)
        late = self.search([("is_salon_appointment", "=", True),
                            ("salon_state", "=", "booked"), ("start", "<", limit)])
        late.action_salon_no_show()
        return len(late)
