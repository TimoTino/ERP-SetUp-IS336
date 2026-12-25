import re

from odoo import _, api, models
from odoo.exceptions import ValidationError


def phone_key(phone):
    digits = re.sub(r"\D", "", phone or "")
    return digits if len(digits) >= 7 else ""


def same_phone(a, b):
    """Số có và không có +1 được coi là trùng"""
    return bool(a and b) and (a.endswith(b) or b.endswith(a))


class ResPartner(models.Model):
    _inherit = "res.partner"

    @api.constrains("phone", "active")
    def _check_nail_duplicate_phone(self):
        for partner in self.filtered(lambda p: p.active and p.phone and not p.employee_ids):
            key = phone_key(partner.phone)
            if not key:
                continue
            candidates = self.with_context(active_test=True).search([
                ("id", "!=", partner.id),
                ("phone", "ilike", key[-4:]),
            ])
            family = partner.commercial_partner_id | partner.commercial_partner_id.child_ids
            clash = candidates.filtered(
                lambda c: c not in family and not c.employee_ids and same_phone(phone_key(c.phone), key))[:1]
            if clash:
                raise ValidationError(_(
                    "BP-08: Số điện thoại %(phone)s đã thuộc khách \"%(name)s\". "
                    "Hãy chọn khách có sẵn thay vì tạo mới.", phone=partner.phone, name=clash.display_name))

    @api.model
    def _get_view(self, view_id=None, view_type="form", **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == "form":
            for node in arch.xpath("//field[@name='phone'][not(ancestor::field)]"):
                node.set("required", "not is_company")
        return arch, view
