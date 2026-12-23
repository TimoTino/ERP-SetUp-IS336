from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .pos_order import PAID_STATES


class NailCommissionPeriod(models.Model):
    _name = "nail.commission.period"
    _description = "Kỳ hoa hồng thợ (BP-05)"
    _order = "date_from desc, id desc"

    name = fields.Char("Tên kỳ", compute="_compute_name", store=True)
    date_from = fields.Date("Từ ngày", required=True,
                            default=lambda self: fields.Date.context_today(self) - timedelta(days=7))
    date_to = fields.Date("Đến ngày", required=True,
                          default=lambda self: fields.Date.context_today(self) - timedelta(days=1))
    state = fields.Selection([("draft", "Nháp"), ("approved", "Đã duyệt"), ("paid", "Đã chi")],
                             "Trạng thái", default="draft", required=True, readonly=True, copy=False)
    line_ids = fields.One2many("nail.commission.line", "period_id", "Theo thợ")
    detail_ids = fields.One2many("pos.order.line", "nail_commission_period_id", "Chi tiết dịch vụ")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    base_total = fields.Monetary("Doanh số", compute="_compute_totals", store=True)
    amount_total = fields.Monetary("Tổng hoa hồng phải chi", compute="_compute_totals", store=True)
    missing_rate_text = fields.Char("Dịch vụ thiếu tỷ lệ", compute="_compute_missing_rate")
    approved_by = fields.Many2one("res.users", "Người duyệt", readonly=True, copy=False)
    paid_date = fields.Date("Ngày chi", readonly=True, copy=False)

    @api.depends("date_from", "date_to")
    def _compute_name(self):
        for period in self:
            if period.date_from and period.date_to:
                period.name = "Hoa hồng %s – %s" % (period.date_from.strftime("%d/%m/%Y"),
                                                    period.date_to.strftime("%d/%m/%Y"))
            else:
                period.name = "Kỳ hoa hồng"

    @api.depends("line_ids.base_amount", "line_ids.total_amount")
    def _compute_totals(self):
        for period in self:
            period.base_total = sum(period.line_ids.mapped("base_amount"))
            period.amount_total = sum(period.line_ids.mapped("total_amount"))

    @api.depends("detail_ids.nail_commission_rate")
    def _compute_missing_rate(self):
        for period in self:
            names = period.detail_ids.filtered(lambda l: not l.nail_commission_rate).mapped("product_id.display_name")
            period.missing_rate_text = ", ".join(sorted(set(names))) or False

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for period in self:
            if period.date_from > period.date_to:
                raise ValidationError(_("'Từ ngày' phải trước hoặc bằng 'Đến ngày'."))

    def _day_range_domain(self, date_from, date_to):
        """Local calendar days -> UTC bounds of the sale date."""
        tz = pytz.timezone(self.env.user.tz or "UTC")

        def utc(day):
            return tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)

        return ["&", ("nail_commission_date", ">=", utc(date_from)),
                ("nail_commission_date", "<", utc(date_to + timedelta(days=1)))]

    def _sale_domain(self):
        """Paid service lines of this period, plus lines a closed period missed (sold after it was approved)."""
        self.ensure_one()
        ranges = [self._day_range_domain(self.date_from, self.date_to)]
        for closed in self.search([("state", "in", ("approved", "paid")), ("id", "!=", self.id),
                                   ("date_to", "<=", self.date_to)]):
            ranges.append(self._day_range_domain(closed.date_from, closed.date_to))
        dates = ["|"] * (len(ranges) - 1) + [leaf for r in ranges for leaf in r]
        return [("order_id.state", "in", PAID_STATES), ("nail_employee_id", "!=", False),
                "|", ("nail_commission_line_id", "=", False), ("nail_commission_period_id", "=", self.id)] + dates

    def action_compute(self):
        self._check_manager()
        for period in self:
            if period.state != "draft":
                raise UserError(_("Chỉ tính lại được kỳ ở trạng thái Nháp."))
            lines = self.env["pos.order.line"].sudo().search(period._sale_domain())
            (period.detail_ids.sudo() - lines).write({"nail_commission_line_id": False})
            # BP-05-E02: a rate entered after the sale is applied on recompute
            lines.filtered(lambda l: not l.nail_commission_rate)._nail_record_commission()
            by_employee = {summary.employee_id.id: summary for summary in period.line_ids}
            for employee in lines.nail_employee_id:
                summary = by_employee.get(employee.id) or self.env["nail.commission.line"].create(
                    {"period_id": period.id, "employee_id": employee.id})
                lines.filtered(lambda l: l.nail_employee_id == employee).write(
                    {"nail_commission_line_id": summary.id})
            period.line_ids.filtered(lambda s: not s.detail_ids and not s.adjustment).unlink()
        return True

    def action_approve(self):
        self._check_manager()
        for period in self:
            if period.state != "draft":
                continue
            if not period.line_ids:
                raise UserError(_("Kỳ chưa có số liệu, hãy bấm Tính trước."))
            if period.missing_rate_text:
                raise UserError(_("Còn dịch vụ chưa có tỷ lệ hoa hồng: %s. Nhập tỷ lệ rồi bấm Tính lại.",
                                  period.missing_rate_text))
            stale = period.detail_ids.filtered(
                lambda l: l.nail_employee_id != l.nail_commission_line_id.employee_id
                or l.order_id.state not in PAID_STATES)
            pending = self.env["pos.order.line"].search_count(
                period._sale_domain() + [("nail_commission_line_id", "=", False)])
            if stale or pending:
                raise UserError(_("Đơn bán đã thay đổi sau lần tính gần nhất, hãy bấm Tính lại rồi duyệt."))
            period.write({"state": "approved", "approved_by": self.env.user.id})
        return True

    def action_mark_paid(self):
        self._check_manager()
        self.filtered(lambda p: p.state == "approved").write(
            {"state": "paid", "paid_date": fields.Date.context_today(self)})
        return True

    def action_reset_draft(self):
        self._check_manager()
        if self.filtered(lambda p: p.state == "paid"):
            raise UserError(_("Kỳ đã chi hoa hồng, không mở lại được."))
        self.write({"state": "draft", "approved_by": False})
        return True

    def action_view_details(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("nail_commission.action_commission_detail")
        action["domain"] = [("nail_commission_period_id", "=", self.id)]
        action["context"] = {"search_default_group_employee": 1}
        action["views"] = [(view_id, mode) for view_id, mode in reversed(action["views"])]
        action["view_mode"] = "list,pivot"
        return action

    def _check_manager(self):
        if not (self.env.su or self.env.user.has_group("point_of_sale.group_pos_manager")):
            raise UserError(_("Chỉ chủ tiệm (quản lý POS) được thực hiện thao tác này."))

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if self.filtered(lambda p: p.state != "draft"):
            raise UserError(_("Chỉ xóa được kỳ hoa hồng ở trạng thái Nháp."))


class NailCommissionLine(models.Model):
    _name = "nail.commission.line"
    _description = "Hoa hồng của một thợ trong kỳ"
    _order = "period_id desc, employee_id"
    _rec_name = "employee_id"

    period_id = fields.Many2one("nail.commission.period", required=True, ondelete="cascade", index=True)
    employee_id = fields.Many2one("hr.employee", "Thợ", required=True, readonly=True)
    detail_ids = fields.One2many("pos.order.line", "nail_commission_line_id", "Dịch vụ")
    currency_id = fields.Many2one(related="period_id.currency_id")
    service_count = fields.Float("Số lượt", compute="_compute_amounts", store=True, digits=(12, 0))
    base_amount = fields.Monetary("Doanh số", compute="_compute_amounts", store=True)
    commission_amount = fields.Monetary("Hoa hồng", compute="_compute_amounts", store=True)
    adjustment = fields.Monetary("Điều chỉnh (+/-)")
    adjustment_note = fields.Char("Lý do điều chỉnh")
    total_amount = fields.Monetary("Phải chi", compute="_compute_amounts", store=True)

    _unique_employee = models.Constraint("unique(period_id, employee_id)",
                                         "Mỗi thợ chỉ có một dòng trong một kỳ.")

    @api.depends("detail_ids.qty", "detail_ids.price_subtotal", "detail_ids.nail_commission_amount", "adjustment")
    def _compute_amounts(self):
        for line in self:
            line.service_count = sum(line.detail_ids.mapped("qty"))
            line.base_amount = sum(line.detail_ids.mapped("price_subtotal"))
            line.commission_amount = sum(line.detail_ids.mapped("nail_commission_amount"))
            line.total_amount = line.commission_amount + line.adjustment

    @api.constrains("adjustment", "adjustment_note")
    def _check_adjustment_note(self):
        for line in self:
            if line.adjustment and not (line.adjustment_note or "").strip():
                raise ValidationError(_("Hãy ghi lý do khi điều chỉnh hoa hồng."))

    def write(self, vals):
        if {"adjustment", "adjustment_note"} & set(vals) and any(s.period_id.state != "draft" for s in self):
            raise UserError(_("Chỉ điều chỉnh được kỳ ở trạng thái Nháp."))
        return super().write(vals)
