# -*- coding: utf-8 -*-
"""v122 «الوكيل»: وحدة service/delegate.py (حكم الحملات + تنظيف الإدخال) + تطابق عتباتها مع الموظف الذكي actions/review.py."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from web_portal.service import delegate as D
from web_portal.actions import review as R


class T(unittest.TestCase):
    def test_thresholds_match_review(self):
        for k in ("FX", "GOOD_COST", "OK_COST", "MIN_SPEND", "ZERO_SPEND"): self.assertEqual(getattr(D, k), getattr(R, k), k)

    def test_verdicts(self):
        v = lambda **k: D.verdict(k, "USD")
        self.assertEqual(v(code="on", spend=10, results=40, results_kind="messages"), "strong")      # 0.25$ للرسالة
        self.assertEqual(v(code="on", spend=10, results=20, results_kind="messages"), "ok")          # 0.50
        self.assertEqual(v(code="on", spend=10, results=10, results_kind="messages"), "weak")        # 1.00
        self.assertEqual(v(code="on", spend=0.8, results=0, results_kind="messages"), "weak")
        self.assertEqual(v(code="on", spend=0.3, results=0, results_kind="messages"), "learning")
        self.assertEqual(v(code="on", spend=0.3), "learning"); self.assertEqual(v(code="on"), "nodata")
        self.assertEqual(v(code="off", spend=5, results=9), "paused"); self.assertEqual(v(code="done", spend=5), "paused")
        self.assertEqual(v(code="on", spend=3, results=5, results_kind="clicks"), "strong")
        self.assertEqual(D.verdict({"code": "on", "spend": 1555 * 10, "results": 40, "results_kind": "messages"}, "IQD"), "strong")   # دينار ← دولار

    def test_summarize(self):
        s = D.summarize([{"id": "1", "code": "on", "spend": 8, "results": 40, "results_kind": "messages"}, {"id": "2", "code": "on", "spend": 3, "results": 0, "results_kind": "messages"}, "junk", {"id": "3", "code": "off", "spend": 1}], "USD")
        self.assertEqual((s["counts"]["strong"], s["counts"]["weak"], s["counts"]["paused"], s["spend_usd"]), (1, 1, 1, 12.0))
        self.assertEqual((s["best"]["id"], s["worst"]["id"]), ("1", "2")); self.assertEqual(D.summarize(None, "USD")["rows"], [])

    def test_visible_hides_old_inactive_only(self):
        import datetime
        now = datetime.datetime(2026, 12, 15, 12, 0, tzinfo=datetime.timezone.utc); iso = lambda h: (now - datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        items = [{"id": "1", "code": "on", "modified": iso(500)}, {"id": "2", "code": "off", "modified": iso(47)}, {"id": "3", "code": "off", "modified": iso(49)}, {"id": "4", "code": "wait", "modified": iso(900)},
                 {"id": "5", "code": "off"}, {"id": "6", "code": "done", "modified": iso(100)}, {"id": "7", "code": "warn", "modified": iso(72)}, {"id": "8", "code": "off", "modified": "garbage"}, "junk"]
        keep, hid = D.visible(items, now); self.assertEqual([x["id"] for x in keep], ["1", "2", "4", "5", "8"]); self.assertEqual(hid, 3)      # on/wait دايماً؛ بلا تاريخ مقروء تبقى
        self.assertEqual(D.visible(None, now), ([], 0)); self.assertEqual(D.HIDE_HOURS, 48)

    def test_input_parsing(self):
        self.assertEqual(D.parse_money("٢٠"), 20.0); self.assertEqual(D.parse_money("$20.5"), 20.5); self.assertEqual(D.parse_money("1,000"), 1000.0)
        for bad in ("-1", "abc", "1.234", "", "1e3", "200000"): self.assertIsNone(D.parse_money(bad), bad)
        self.assertEqual(D.parse_days("", 0), 0); self.assertEqual(D.parse_days("٣٠"), 30); self.assertIsNone(D.parse_days("366")); self.assertIsNone(D.parse_days("x"))
        self.assertEqual(D.clean_label("  خالد <b>\x00\n"), "خالد  b"); self.assertEqual(len(D.clean_label("x" * 200)), 60); self.assertEqual(D.clean_label(None), "")


if __name__ == "__main__":
    unittest.main()
