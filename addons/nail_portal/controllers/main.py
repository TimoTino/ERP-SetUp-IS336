from collections import OrderedDict

import pytz

from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

PAID_STATES = ("paid", "done", "invoiced")
STATE_LABELS = {
    "booked": ("Đã đặt", "text-bg-primary"),
    "checked_in": ("Đã check-in", "text-bg-success"),
    "cancelled": ("Đã hủy", "text-bg-secondary"),
    "no_show": ("Không đến", "text-bg-warning"),
}


def _salon_tz():
    return pytz.timezone(request.env.company.sudo().resource_calendar_id.tz or "UTC")


def _local(dt):
    return pytz.utc.localize(dt).astimezone(_salon_tz()) if dt else False


def _service_products():
    """Services sold at the counter: products under the 'Dịch vụ' category."""
    return request.env["product.product"].sudo().search([
        ("categ_id.complete_name", "=like", "Dịch vụ%"),
        ("sale_ok", "=", True), ("active", "=", True),
    ], order="categ_id, list_price, name")


def _web_discounts(products):
    """{product id: (discounted price, percent off)} from the counter's price list.
    The POS charges from the same price list, so the website never shows another price."""
    config = request.env["pos.config"].sudo().search(
        [("company_id", "=", request.env.company.id), ("use_pricelist", "=", True)], limit=1)
    pricelist = config.pricelist_id
    if not pricelist:
        return {}
    discounts = {}
    for product in products:
        price = pricelist._get_product_price(product, 1.0)
        if pricelist.currency_id.compare_amounts(price, product.list_price) < 0:
            discounts[product.id] = (price, round((1 - price / product.list_price) * 100))
    return discounts


class NailWebsite(http.Controller):

    @http.route("/dich-vu", type="http", auth="public", website=True, sitemap=True)
    def services(self, **kw):
        groups = OrderedDict()
        products = _service_products()
        for product in products:
            group = product.categ_id.name if product.categ_id.parent_id else product.categ_id.complete_name
            groups.setdefault(group, request.env["product.product"])
            groups[group] |= product
        return request.render("nail_portal.services_page", {
            "service_groups": groups,
            "discounts": _web_discounts(products),
            "currency": request.env.company.currency_id,
        })


class NailCustomerPortal(CustomerPortal):

    def _nail_partner(self):
        return request.env.user.partner_id.commercial_partner_id

    def _nail_appointment_domain(self):
        return [("is_salon_appointment", "=", True),
                ("customer_id", "child_of", self._nail_partner().id)]

    def _nail_service_domain(self):
        return [("nail_partner_id", "child_of", self._nail_partner().id),
                ("order_id.state", "in", PAID_STATES)]

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        # Customers have no ACL on calendar.event / pos.order.line: read with sudo,
        # always limited to the logged-in customer's own records by the domains above.
        if "nail_appointment_count" in counters:
            values["nail_appointment_count"] = request.env["calendar.event"].sudo().search_count(
                self._nail_appointment_domain())
        if "nail_service_count" in counters:
            values["nail_service_count"] = request.env["pos.order.line"].sudo().search_count(
                self._nail_service_domain())
        return values

    @http.route(["/my/appointments", "/my/appointments/page/<int:page>"],
                type="http", auth="user", website=True)
    def portal_my_appointments(self, page=1, filterby="upcoming", **kw):
        Event = request.env["calendar.event"].sudo()
        now = request.env.cr.now()
        filters = {
            "upcoming": {"label": "Sắp tới", "domain": [("stop", ">=", now)]},
            "past": {"label": "Đã qua", "domain": [("stop", "<", now)]},
            "all": {"label": "Tất cả", "domain": []},
        }
        filterby = filterby if filterby in filters else "upcoming"
        domain = self._nail_appointment_domain() + filters[filterby]["domain"]
        order = "start asc" if filterby == "upcoming" else "start desc"
        total = Event.search_count(domain)
        pager = portal_pager(url="/my/appointments", url_args={"filterby": filterby},
                             total=total, page=page, step=self._items_per_page)
        events = Event.search(domain, order=order, limit=self._items_per_page, offset=pager["offset"])
        values = self._prepare_portal_layout_values()
        values.update({
            "page_name": "nail_appointments",
            "appointments": [{
                "event": e,
                "start": _local(e.start),
                "stop": _local(e.stop),
                "state": STATE_LABELS.get(e.salon_state, (e.salon_state, "text-bg-light")),
            } for e in events],
            "pager": pager,
            "default_url": "/my/appointments",
            "searchbar_filters": filters,
            "filterby": filterby,
            "shop_phone": request.env.company.phone,
        })
        return request.render("nail_portal.portal_my_appointments", values)

    @http.route(["/my/services", "/my/services/page/<int:page>"],
                type="http", auth="user", website=True)
    def portal_my_services(self, page=1, **kw):
        Line = request.env["pos.order.line"].sudo()
        domain = self._nail_service_domain()
        total = Line.search_count(domain)
        pager = portal_pager(url="/my/services", total=total, page=page, step=self._items_per_page)
        lines = Line.search(domain, order="id desc",
                            limit=self._items_per_page, offset=pager["offset"])
        values = self._prepare_portal_layout_values()
        values.update({
            "page_name": "nail_services",
            "service_lines": [{"line": l, "date": _local(l.order_id.date_order)} for l in lines],
            "pager": pager,
            "default_url": "/my/services",
        })
        return request.render("nail_portal.portal_my_services", values)
