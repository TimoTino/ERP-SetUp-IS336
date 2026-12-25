import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

PAID_STATES = ("paid", "done", "invoiced")
TIERS = [("vip", "VIP"), ("vip_plus", "VIP+")]
# Visits (days with a paid sale) needed for each tier, and the discount on every service
VISITS = {"vip": 10, "vip_plus": 20}
DISCOUNT = {"vip": 5.0, "vip_plus": 10.0}


class ResPartner(models.Model):
    _inherit = "res.partner"

    nail_visit_count = fields.Integer("Số lần đến tiệm", compute="_compute_nail_visits", store=True)
    nail_member_tier = fields.Selection(TIERS, "Hạng thành viên", copy=False, index=True)
    nail_upgrade_to = fields.Selection(TIERS, "Đủ điều kiện lên", compute="_compute_nail_upgrade",
                                       store=True, index=True)

    @api.depends("pos_order_ids.state", "pos_order_ids.amount_total", "pos_order_ids.date_order")
    def _compute_nail_visits(self):
        tz = pytz.timezone(self.env.company.resource_calendar_id.tz or "UTC")
        for partner in self:
            orders = partner.sudo().pos_order_ids.filtered(
                lambda o: o.state in PAID_STATES and o.amount_total > 0)
            partner.nail_visit_count = len({pytz.utc.localize(o.date_order).astimezone(tz).date() for o in orders})

    @api.depends("nail_visit_count", "nail_member_tier")
    def _compute_nail_upgrade(self):
        for partner in self:
            visits, tier = partner.nail_visit_count, partner.nail_member_tier
            if visits >= VISITS["vip_plus"] and tier != "vip_plus":
                partner.nail_upgrade_to = "vip_plus"
            elif visits >= VISITS["vip"] and not tier:
                partner.nail_upgrade_to = "vip"
            else:
                partner.nail_upgrade_to = False

    def _nail_check_owner(self):
        if not (self.env.su or self.env.user.has_group("point_of_sale.group_pos_manager")):
            raise AccessError(_("Chỉ chủ tiệm (quản lý POS) được đổi hạng thành viên."))

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get("nail_member_tier") for vals in vals_list):
            self._nail_check_owner()
        return super().create(vals_list)

    def write(self, vals):
        if "nail_member_tier" in vals:
            self._nail_check_owner()
        return super().write(vals)

    def action_nail_upgrade(self):
        self._nail_check_owner()
        for partner in self:
            tier = partner.nail_upgrade_to
            if not tier:
                raise UserError(_("%s chưa đủ điều kiện nâng hạng.", partner.name))
            partner.nail_member_tier = tier
            partner.message_post(body=_(
                "Nâng hạng %(tier)s (giảm %(discount)s%% mỗi dịch vụ) sau khi gọi điện xác nhận, "
                "khách đã đến %(visits)s lần.",
                tier=dict(TIERS)[tier], discount=int(DISCOUNT[tier]), visits=partner.nail_visit_count))

    def action_nail_cancel_membership(self):
        self._nail_check_owner()
        self.write({"nail_member_tier": False})

    def _nail_member_discount(self, list_price, price):
        """Line discount (%) so the member pays list price minus the tier discount.
        Not added to a promotion: when the price list is already cheaper, nothing is added."""
        self.ensure_one()
        rate = DISCOUNT.get(self.nail_member_tier)
        if not rate or price <= 0:
            return 0.0
        return max(0.0, round((1 - list_price * (1 - rate / 100) / price) * 100, 2))

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ["nail_member_tier"]
