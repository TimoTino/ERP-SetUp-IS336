from odoo import models


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    def _nail_line_extra_vals(self, service, price):
        discount = self.customer_id._nail_member_discount(service.lst_price, price) if self.customer_id else 0.0
        return dict(super()._nail_line_extra_vals(service, price),
                    discount=discount, nail_member_discount=discount)
