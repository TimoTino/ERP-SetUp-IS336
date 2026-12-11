from odoo import _, api, fields, models
from odoo.exceptions import UserError


class NailCheckinSupplyWizard(models.TransientModel):
    """BP-02 at check-in: supplies short (owner decides) or service without BOM (staff check the shelf)."""
    _name = "nail.checkin.supply.wizard"
    _description = "Kiểm tra vật tư khi check-in (BP-02)"

    event_id = fields.Many2one("calendar.event", required=True, ondelete="cascade")
    shortage_text = fields.Text("Vật tư không đủ", readonly=True)
    nobom_text = fields.Char("Dịch vụ chưa có BOM", readonly=True)
    nobom_checked = fields.Boolean("Nhân viên đã kiểm tra vật tư thực tế tại kệ và đủ để làm")
    is_owner = fields.Boolean(compute="_compute_is_owner")

    @api.depends_context("uid")
    def _compute_is_owner(self):
        owner = self.env.user.has_group("point_of_sale.group_pos_manager")
        for wizard in self:
            wizard.is_owner = owner

    def action_confirm(self):
        self.ensure_one()
        if self.shortage_text and not self.is_owner:
            raise UserError(_("Vật tư không đủ: chỉ chủ tiệm (quản lý POS) được xác nhận vẫn bán."))
        if self.nobom_text and not self.nobom_checked:
            raise UserError(_("Dịch vụ chưa có BOM: nhân viên kiểm tra vật tư thực tế tại kệ rồi đánh dấu ô xác nhận."))
        messages = self.event_id._nail_prepare_pos_order(
            stock_override=bool(self.shortage_text), nobom_confirmed=bool(self.nobom_text))
        return self.event_id._nail_notify(_("Check-in"), messages)

    def action_skip(self):
        self.ensure_one()
        return self.event_id._nail_notify(_("Check-in"), [
            _("⚠ Khách đã check-in nhưng chưa tạo đơn POS (thiếu vật tư hoặc không bán dịch vụ chưa có BOM). "
              "Bổ sung vật tư (BP-03) hoặc đổi dịch vụ rồi bấm 'Tạo đơn POS' trên lịch hẹn.")])
