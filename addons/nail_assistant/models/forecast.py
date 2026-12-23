"""Statistical demand forecast for salon supplies (no external service).

Two simple models are fitted on the daily consumption history; the one with the smaller error on the
last 14 days (hold-out) is used. The system only drafts RFQs: the owner reviews and confirms them.
"""
import math
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

HISTORY_DAYS = 56
HOLDOUT_DAYS = 14
COVER_DAYS = 14          # stock to cover after the goods arrive
SAFETY_DAYS = 3
MIN_CONFIDENCE = 0.6     # below this the line is flagged and left out of automatic drafting
ORIGIN = "Dự báo vật tư"


def weekday_mean(series, days):
    """Average consumption per weekday; closed days are naturally zero."""
    total, count = defaultdict(float), defaultdict(int)
    for day, qty in series:
        total[day.weekday()] += qty
        count[day.weekday()] += 1
    return [total[d.weekday()] / count[d.weekday()] if count[d.weekday()] else 0.0 for d in days]


def weekday_trend(series, days):
    """Weekday average scaled by a linear (least squares) trend of the weekly totals."""
    weeks = [sum(q for _d, q in series[i:i + 7]) for i in range(len(series) % 7, len(series), 7)]
    n = len(weeks)
    base = weekday_mean(series, days)
    mean = sum(weeks) / n if n else 0.0
    if n < 3 or not mean:
        return base
    xm = (n - 1) / 2
    slope = sum((x - xm) * (y - mean) for x, y in enumerate(weeks)) / sum((x - xm) ** 2 for x in range(n))
    start = series[0][0]
    out = []
    for value, day in zip(base, days):
        week = (day - start).days / 7 - 0.5
        factor = (mean + slope * (week - xm)) / mean
        out.append(value * min(max(factor, 0.5), 1.5))  # keep the extrapolation bounded
    return out


MODELS = {"weekday": weekday_mean, "trend": weekday_trend}


def cap_outliers(series):
    """Data cleaning: a day above 3 times the median working day (test sale, data-entry error) is capped."""
    used = sorted(q for _d, q in series if q > 0)
    if not used:
        return series
    limit = 3 * used[len(used) // 2]
    return [(d, min(q, limit)) for d, q in series]


class NailSupplyForecast(models.Model):
    _name = "nail.supply.forecast"
    _description = "Supply demand forecast"
    _order = "days_left, product_id"
    _rec_name = "product_id"

    product_id = fields.Many2one("product.product", string="Vật tư", required=True, readonly=True, ondelete="cascade")
    uom_id = fields.Many2one(related="product_id.uom_id", string="Đơn vị")
    data_to = fields.Date(string="Dữ liệu đến ngày", readonly=True)
    on_hand = fields.Float(string="Tồn hiện tại", readonly=True)
    incoming = fields.Float(string="Đang về", readonly=True)
    daily_demand = fields.Float(string="Dùng TB/ngày", readonly=True, digits=(16, 3))
    days_left = fields.Integer(string="Còn dùng (ngày)", readonly=True, help="999 = đủ dùng hơn 90 ngày")
    method = fields.Selection([("weekday", "Trung bình theo thứ"), ("trend", "Theo thứ + xu hướng")],
                              string="Mô hình", readonly=True)
    error_rate = fields.Float(string="Sai số 14 ngày (%)", readonly=True, digits=(16, 1))
    confidence = fields.Float(string="Độ tin cậy (%)", readonly=True, digits=(16, 0))
    vendor_id = fields.Many2one("res.partner", string="Nhà cung cấp đề xuất", readonly=True)
    lead_days = fields.Integer(string="Ngày giao", readonly=True)
    suggested_qty = fields.Float(string="Số lượng đề xuất", readonly=True)
    state = fields.Selection([("order", "Nên đặt"), ("check", "Cần kiểm tra kỹ"), ("ok", "Chưa cần đặt")],
                             string="Kết luận", readonly=True)
    reason = fields.Char(string="Lý do", readonly=True)
    purchase_id = fields.Many2one("purchase.order", string="Đơn mua nháp", readonly=True)

    @api.model
    def _history(self, products):
        """Daily consumption (stock moves to customers) over the last HISTORY_DAYS days that have data."""
        domain = [("state", "=", "done"), ("location_dest_id.usage", "=", "customer"),
                  ("product_id", "in", products.ids)]
        last = self.env["stock.move"].search(domain, order="date desc", limit=1)
        if not last:
            return None, {}
        to_day = fields.Datetime.context_timestamp(self, last.date).date()
        from_day = to_day - timedelta(days=HISTORY_DAYS - 1)
        used = defaultdict(lambda: defaultdict(float))
        for move in self.env["stock.move"].search(domain + [("date", ">=", from_day - timedelta(days=1))]):
            day = fields.Datetime.context_timestamp(self, move.date).date()
            if from_day <= day <= to_day:
                used[move.product_id.id][day] += move.product_uom._compute_quantity(
                    move.quantity, move.product_id.uom_id)
        days = [from_day + timedelta(days=i) for i in range(HISTORY_DAYS)]
        return to_day, {p.id: [(d, used[p.id].get(d, 0.0)) for d in days] for p in products}

    @api.model
    def _evaluate(self, series):
        """Pick the model with the smallest hold-out error. Returns (method, relative error)."""
        train, test = series[:-HOLDOUT_DAYS], series[-HOLDOUT_DAYS:]
        actual = sum(q for _d, q in test)
        scores = {}
        for name, model in MODELS.items():
            predicted = model(train, [d for d, _q in test])
            # weekly totals: what matters for purchasing is the quantity per period, not the exact day
            error = sum(abs(sum(predicted[i:i + 7]) - sum(q for _d, q in test[i:i + 7]))
                        for i in range(0, HOLDOUT_DAYS, 7))
            scores[name] = error / actual if actual else 1.0
        best = min(scores, key=scores.get)
        return best, scores[best]

    @api.model
    def action_recompute(self):
        products = self.env["stock.warehouse.orderpoint"].search([]).product_id
        to_day, history = self._history(products)
        if not to_day:
            raise UserError("Chưa có dữ liệu xuất kho để dự báo.")
        self.search([]).unlink()
        today = fields.Date.context_today(self)
        for product in products:
            series = cap_outliers(history[product.id])
            method, error = self._evaluate(series)
            future = [today + timedelta(days=i) for i in range(90)]
            demand = MODELS[method](series, future)
            on_hand, incoming = product.qty_available, product.incoming_qty
            remaining, days_left = on_hand + incoming, 999
            for i, qty in enumerate(demand):
                remaining -= qty
                if remaining < 0:
                    days_left = i
                    break
            used_days = sum(1 for _d, q in series if q)
            confidence = max(0.0, min(0.95, 1.0 - error)) * min(1.0, used_days / 20)
            daily = sum(demand[:28]) / 28

            sellers = product.seller_ids.filtered(lambda s: s.partner_id.active)
            in_time = sellers.filtered(lambda s: s.delay <= days_left)
            seller = (min(in_time, key=lambda s: (s.price, s.delay)) if in_time
                      else min(sellers, key=lambda s: (s.delay, s.price)) if sellers else False)
            lead = seller.delay if seller else 0
            need = sum(demand[:lead + COVER_DAYS]) - on_hand - incoming
            should = bool(daily) and days_left <= lead + SAFETY_DAYS and need > 0
            qty = math.ceil(need) if should else 0
            if should and seller and seller.min_qty > qty:
                qty = seller.min_qty
            if not should:
                state, reason = "ok", "Còn đủ dùng so với thời gian giao hàng."
            elif not seller:
                state, reason = "check", "Sắp hết nhưng chưa khai báo nhà cung cấp."
            elif confidence < MIN_CONFIDENCE:
                state, reason = "check", "Sắp hết, nhưng dự báo sai số cao: kiểm tra kệ trước khi đặt."
            else:
                state = "order"
                reason = "Còn khoảng %d ngày, nhà cung cấp giao %d ngày; đặt đủ dùng thêm %d ngày." % (
                    days_left, lead, COVER_DAYS)
            self.create({
                "product_id": product.id, "data_to": to_day, "on_hand": on_hand, "incoming": incoming,
                "daily_demand": daily, "days_left": days_left, "method": method,
                "error_rate": error * 100, "confidence": confidence * 100,
                "vendor_id": seller.partner_id.id if seller else False, "lead_days": lead,
                "suggested_qty": qty, "state": state, "reason": reason,
            })
        return self.env["ir.actions.actions"]._for_xml_id("nail_assistant.action_forecast")

    def action_create_rfq(self):
        """Draft one RFQ per vendor for the selected lines. Never confirms anything."""
        lines = self.filtered(lambda f: f.state != "ok" and f.vendor_id and f.suggested_qty > 0
                              and not f.purchase_id)
        open_products = self.env["purchase.order.line"].search([
            ("order_id.origin", "=", ORIGIN), ("order_id.state", "in", ["draft", "sent"])]).product_id
        lines = lines.filtered(lambda f: f.product_id not in open_products)
        if not lines:
            raise UserError("Không có dòng nào cần tạo đơn (đã đủ hàng, thiếu nhà cung cấp, "
                            "hoặc đã có đơn nháp đang chờ duyệt).")
        orders = self.env["purchase.order"]
        for vendor in lines.vendor_id:
            group = lines.filtered(lambda f: f.vendor_id == vendor)
            order = self.env["purchase.order"].create({
                "partner_id": vendor.id, "origin": ORIGIN,
                "order_line": [fields.Command.create({
                    "product_id": f.product_id.id, "product_qty": f.suggested_qty,
                    "product_uom_id": f.product_id.uom_id.id,
                    "nail_suggested_qty": f.suggested_qty}) for f in group],
            })
            order.message_post(body="Đơn nháp do hệ thống dự báo đề xuất. Chủ tiệm kiểm tra, sửa nếu cần rồi mới "
                                    "xác nhận. " + "; ".join(
                                        "%s: %s (tin cậy %d%%)" % (f.product_id.name, f.reason, f.confidence)
                                        for f in group))
            group.purchase_id = order
            orders |= order
        action = self.env["ir.actions.actions"]._for_xml_id("purchase.purchase_rfq")
        action["domain"] = [("id", "in", orders.ids)]
        return action
