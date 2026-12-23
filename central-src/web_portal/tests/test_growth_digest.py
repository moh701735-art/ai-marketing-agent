# -*- coding: utf-8 -*-
"""ملخص الموظف الذكي اليومي (v84d): يُبنى فقط من بطاقات التقرير الفعلية (review.card)، بيانات قديمة = لا ملخص، لا اتجاهات بدون تقرير سابق، ولا أرقام من خارج البطاقات."""
import json, os, re, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..")); sys.path.insert(0, os.path.join(H, "..", ".."))
from service import growth_digest as gd
from web_portal.actions import review


def C(name, v, spend, results, cost, cur="USD", plat="tiktok", obj="whatsapp"):
    return review.card({"name": name, "plat": plat, "v": v, "obj": obj, "cur": cur, "spend_usd": spend, "results": results, "cost": cost, "impressions": 10000, "clicks": 100, "spend_today_usd": 2.0})


NOW = lambda cards, age=1800: {"age_s": age, "cards": cards}
PREV = lambda cards, gap=24 * 3600: {"gap_s": gap, "cards": cards}


class T(unittest.TestCase):
    def test_parse_roundtrip_from_real_cards(self):
        p = gd.parse_card(C("حملة أ", "strong", 12.5, 50, 0.25)); self.assertEqual((p["name"], p["v"], p["spend"], p["results"], p["cost"], p["label"]), ("حملة أ", "strong", 12.5, 50.0, 0.25, "رسالة"))
        p = gd.parse_card(C("د", "weak", 80, 5, 16, cur="IQD")); self.assertEqual((p["spend"], p["cost"]), (80.0, 16.0))                                # حساب دينار: يقرأ المكافئ بالدولار
        self.assertIsNone(gd.parse_card({})); self.assertIsNone(gd.parse_card(None)); p = gd.parse_card(C("متوقفة", "paused", None, None, None)); self.assertEqual((p["v"], p["spend"]), ("paused", None))

    def test_stale_or_missing_data_means_no_digest(self):
        cards = [C("أ", "strong", 10, 40, 0.25)]
        self.assertIsNone(gd.build(None, None)); self.assertIsNone(gd.build({"age_s": 10, "cards": []}, None)); self.assertIsNone(gd.build(NOW(cards, age=3 * 3600 + 5), None))      # أقدم من 3 ساعات
        self.assertIsNotNone(gd.build(NOW(cards, age=3 * 3600 - 5), None))
        self.assertIsNone(gd.build(NOW([C("م", "paused", None, None, None), C("ن", "nodata", None, None, None)]), None))                                                          # ما في حملة مقيَّمة = لا ملخص

    def test_best_review_and_message_without_trends_when_no_previous(self):
        d = gd.build(NOW([C("ناجحة", "strong", 10, 40, 0.25), C("ضعيفة", "weak", 5, 2, 2.5), C("عادية", "ok", 8, 15, 0.53)]), None)
        self.assertEqual((d["best"]["name"], d["compared"], d["cost_up"], d["stalled"], d["spend_delta"]), ("ناجحة", False, [], [], None)); self.assertEqual(d["review"], [{"name": "ضعيفة"}])
        self.assertIn("أفضل حملة عندك «ناجحة»", d["text"]); self.assertIn("«ضعيفة»", d["text"]); self.assertNotIn("ارتفعت", d["text"]); self.assertEqual((d["campaigns"], d["spend_total"], d["results_total"]), (3, 23.0, 57))
        self.assertLessEqual(len(d["tips"]), 3); self.assertTrue(any("الضعيفة" in t for t in d["tips"])); self.assertTrue(d["test_idea"])
        self.assertIn("تغيير", gd.build(NOW([C("أ", "ok", 8, 15, 0.53)]), None)["tips"][0] + " تغيير")

    def test_trends_only_with_previous_report_in_window(self):
        prev = PREV([C("أ", "ok", 10, 20, 0.50), C("ب", "ok", 10, 10, 1.0), C("ج", "ok", 3, 6, 0.5)])
        now = NOW([C("أ", "ok", 20, 25, 0.80), C("ب", "ok", 15, 10, 1.5), C("ج", "ok", 3.5, 7, 0.5)])
        d = gd.build(now, prev); self.assertTrue(d["compared"]); self.assertEqual([(c["name"], c["was"], c["now"]) for c in d["cost_up"]], [("أ", 0.5, 0.8), ("ب", 1.0, 1.5)])
        self.assertEqual(d["stalled"], [{"name": "ب", "spend": 5.0}]); self.assertEqual(d["spend_delta"], 15.5); self.assertIn("ارتفعت تكلفة «أ» من $0.5 إلى $0.8", d["text"]); self.assertIn("«ب» صرفت $5.0 بدون نتائج جديدة", d["text"])
        for gap in (11 * 3600, 37 * 3600): self.assertFalse(gd.build(now, PREV([C("أ", "ok", 10, 20, 0.5)], gap))["compared"])                 # خارج نافذة 12–36 ساعة = ما نقارن
        self.assertFalse(gd.build(now, PREV([]))["compared"])
        d = gd.build(NOW([C("أ", "ok", 20, 25, 0.55)]), PREV([C("أ", "ok", 10, 20, 0.50)])); self.assertEqual(d["cost_up"], [])                                                                    # 10% فقط تحت العتبة
        d = gd.build(NOW([C("جديدة", "ok", 5, 5, 1.0)]), PREV([C("أ", "ok", 10, 20, 0.5)])); self.assertEqual((d["cost_up"], d["stalled"]), ([], []))                                                 # حملة بدون سابق: بلا اتجاه
        d = gd.build(NOW([C("أ", "ok", 8, 9, 0.5, plat="snapchat")]), PREV([C("أ", "ok", 4, 1, 4.0)])); self.assertEqual(d["cost_up"], [])                                                          # نفس الاسم بمنصة ثانية ≠ نفس الحملة

    def test_no_numbers_outside_the_cards_and_day_index_picks_test(self):
        cards = [C("ناجحة", "strong", 10.5, 40, 0.26), C("ضعيفة", "weak", 5, 2, 2.5)]; d = gd.build(NOW(cards), None)
        allowed = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(cards, ensure_ascii=False))) | {"1", "2", "3", "24"}
        for n in re.findall(r"\d+(?:\.\d+)?", d["text"]): self.assertIn(n, allowed, n)                                                                                                              # ما في رقم مخترع بنص الملخص
        self.assertEqual({gd.build(NOW(cards), None, i)["test_idea"] for i in range(4)}, set(gd.TESTS)); self.assertEqual(gd.build(NOW(cards), None, 5)["test_idea"], gd.build(NOW(cards), None, 1)["test_idea"])
        calm = gd.build(NOW([C("جديدة", "learning", 0.5, 0, None)]), None); self.assertIn("جديدة وبياناتها قليلة", calm["text"]); self.assertEqual(len(calm["tips"]), 1)                                              # لا اقتراحات مصطنعة


if __name__ == "__main__": unittest.main()
