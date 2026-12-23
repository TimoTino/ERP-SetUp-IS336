import json
import os
from datetime import date, timedelta
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..models.forecast import HISTORY_DAYS, cap_outliers, weekday_mean


@tagged("post_install", "-at_install")
class TestAssistant(TransactionCase):
    def test_weekday_mean_keeps_closed_days_at_zero(self):
        start = date(2026, 1, 5)  # Monday
        series = [(start + timedelta(days=i), 0.0 if i % 7 == 6 else 2.0) for i in range(HISTORY_DAYS)]
        out = weekday_mean(series, [start + timedelta(days=HISTORY_DAYS + i) for i in range(7)])
        self.assertEqual(out, [2.0] * 6 + [0.0])

    def test_steady_demand_has_no_holdout_error(self):
        start = date(2026, 1, 5)
        series = [(start + timedelta(days=i), 1.0) for i in range(HISTORY_DAYS)]
        _method, error = self.env["nail.supply.forecast"]._evaluate(series)
        self.assertAlmostEqual(error, 0.0, places=6)

    def test_forecast_only_drafts_rfq(self):
        forecast = self.env["nail.supply.forecast"]
        forecast.action_recompute()
        lines = forecast.search([])
        self.assertTrue(lines)
        line = lines.filtered("vendor_id")[:1]
        line.write({"state": "order", "suggested_qty": 3})
        line.action_create_rfq()
        self.assertEqual(line.purchase_id.state, "draft")
        self.assertEqual(line.purchase_id.order_line.product_qty, 3)

    def test_reminder_is_not_duplicated(self):
        session = self.env["pos.session"].create({"config_id": self.env["pos.config"].search([], limit=1).id})
        self.env["nail.automation"].remind_open_session()
        self.env["nail.automation"].remind_open_session()
        self.assertEqual(self.env["mail.activity"].search_count(
            [("res_model", "=", "pos.session"), ("res_id", "=", session.id)]), 1)

    def test_outlier_day_is_capped(self):
        start = date(2026, 1, 5)
        series = [(start + timedelta(days=i), 50.0 if i == 10 else 1.0) for i in range(HISTORY_DAYS)]
        self.assertEqual(cap_outliers(series)[10][1], 3.0)

    def _line_for_ai(self):
        forecast = self.env["nail.supply.forecast"]
        forecast.action_recompute()
        line = forecast.search([]).filtered("vendor_id")[:1]
        line.write({"days_left": 30, "base_state": "order", "base_qty": 4, "base_vendor_id": line.vendor_id.id})
        return line

    def _answer(self, line, **kw):
        return json.dumps({"de_xuat": [dict({"vat_tu_id": line.product_id.id, "can_dat": True, "so_luong": 4,
                                             "nha_cung_cap_id": line.vendor_id.id, "ly_do": "x",
                                             "confidence": 0.9}, **kw)]})

    def test_ai_accepted_then_override_is_counted(self):
        line = self._line_for_ai()
        line._apply_answer(self._answer(line), [])
        self.assertEqual((line.state, line.suggested_qty, line.source), ("order", 4, "ai"))
        before = self.env["nail.supply.forecast"]._override_counts()
        line.action_create_rfq()
        line.purchase_id.button_cancel()
        self.assertEqual(self.env["nail.supply.forecast"]._override_counts()["rejected"], before["rejected"] + 1)

    def test_ai_low_confidence_or_warning_is_held_back(self):
        line = self._line_for_ai()
        line._apply_answer(self._answer(line, confidence=0.5), [])
        self.assertEqual(line.state, "check")
        line._apply_answer(self._answer(line), ["thiếu BOM"])
        self.assertEqual((line.state, line.confidence), ("check", 60))

    def test_ai_unknown_vendor_and_bad_json(self):
        line = self._line_for_ai()
        line._apply_answer(self._answer(line, nha_cung_cap_id=-1), [])
        self.assertEqual(line.state, "check")
        with self.assertRaises(UserError):
            line._apply_answer("not json", [])

    def test_missing_key_creates_nothing(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": ""}), self.assertRaises(UserError):
            self.env["nail.supply.forecast"]._ask_llm({})

    def test_no_customer_data_is_sent(self):
        line = self._line_for_ai()
        sent = json.dumps(line._payload([]), ensure_ascii=False)
        self.assertNotIn("555-", sent)
        self.assertNotIn("partner_name", sent)

    def test_ai_cannot_change_numbers_without_a_note(self):
        line = self._line_for_ai()
        line._apply_answer(self._answer(line, so_luong=9), [])
        self.assertEqual((line.state, line.suggested_qty, line.note_effect), ("check", 4, False))
        line._apply_answer(self._answer(line, so_luong=9, ghi_chu_ids=[-1]), [])
        self.assertEqual(line.suggested_qty, 4)

    def test_ai_change_from_note_is_shown_and_held(self):
        line = self._line_for_ai()
        note = self.env["nail.supply.note"].create({"name": "Tuần sau đông khách"})
        line._apply_answer(self._answer(line, so_luong=6, ghi_chu_ids=[note.id]), [], note)
        self.assertEqual((line.state, line.suggested_qty, line.base_qty), ("check", 6, 4))
        self.assertIn("Tuần sau đông khách", line.note_effect)
        line._apply_answer(self._answer(line, can_dat=False, ghi_chu_ids=[note.id]), [], note)
        self.assertEqual((line.state, line.suggested_qty), ("check", 4))

    def test_only_current_notes_are_sent_without_numbers(self):
        notes = self.env["nail.supply.note"]
        notes.search([]).active = False
        notes.create({"name": "cũ", "valid_until": date(2020, 1, 1)})
        notes.create({"name": "gọi 405-555-0101"})
        current = notes._current()
        self.assertEqual(len(current), 1)
        sent = self._line_for_ai()._payload([], current)
        self.assertEqual(sent["ghi_chu_chu_tiem"][0]["noi_dung"], "gọi [số]")
