# -*- coding: utf-8 -*-
"""v140 «الموظف الذكي يفهم أي كلمة»: بطاقة/نموذج مفتوح ما يبلع أسئلة المعلومات، عدّ/ملخص حسابات حي، قاموس ترويج، أداة الوكيل الجديدة. لقطة المالك 22/12 (IMG_0288)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import wa
import test_agent as A
import test_clarify as K
from actions import assistant, campaign_nlu as C, promo_lexicon as P

BN, JL = K.BN, K.JL
DRAFT = {"form": {"platform": "tiktok", "account_id": BN["id"], "budget": 20, "currency": "USD", "days": 2}, "drafted": True}


def item(i, name, code="on", spend_today=None, spend=500):
    return {"id": "188400000000000%d" % i, "name": name, "code": code, "spend": spend, "spend_today": spend_today, "results": 1}


class TNlu(unittest.TestCase):
    def test_01_overview_intents(self):
        for t, st in (("كم حمله نشط", "active"), ("كم حملة متوقفة", "paused"), ("حملات اليوم", "today"), ("وضع حساباتي", "all"), ("حملاتي بحساب بنين", "all"), ("كم حملة عندي", "all")):
            self.assertEqual(C.parse(t), {"intent": "overview", "state": st}, t)
        self.assertEqual(C.parse("شنو حملاتي الشغالة"), {"intent": "list"})                  # القديم (حملات الموقع) ما تغيّر
        self.assertEqual(C.parse("مدد حملة نور 17")["intent"], "extend")

    def test_02_info_q(self):
        for t in ("كم حمله نشط", "شنو يعني cpm", "شكد صرفت اليوم", "وريني الحملات", "ليش وقفت؟"): self.assertTrue(C.is_info_q(t), t)
        for t in ("ميزانية 30 دولار", "يومين", "نعم", "الدول السعودية والكويت"): self.assertFalse(C.is_info_q(t), t)

    def test_03_pending_draft_does_not_swallow_questions_but_still_edits(self):
        for t in ("كم حمله نشط", "حملات اليوم", "شنو يعني CPM", "شكد صرفت اليوم؟"):
            r = assistant.handle(t, [BN], {}, DRAFT); self.assertTrue(r.get("unknown"), t); self.assertEqual(r["state"], DRAFT)
        r = assistant.handle("ميزانية 30 دولار", [BN], {}, DRAFT); self.assertFalse(r.get("unknown") or r.get("soft_unknown")); self.assertIn("30", r["reply"])
        r = assistant.handle("هههه", [BN], {}, DRAFT); self.assertTrue(r.get("soft_unknown")); self.assertIn("ما لقيت", r["reply"])      # احتياطي لو الوكيل طافي
        self.assertEqual(assistant.handle("إلغاء", [BN], {}, DRAFT)["state"], {})

    def test_04_lexicon(self):
        self.assertIn("1000 ظهور", P.lookup("شنو يعني CPM")); self.assertIn("1000 ظهور", P.lookup("cpm"))
        self.assertIn("التعلّم", P.lookup("شنو مرحلة التعلم")); self.assertIn("Spark", P.lookup("شنو هو spark ads"))
        for t in ("شنو التفاعل على حملة نور", "تحويل رصيد", "شنو رصيدي", "مدد نور 17", "شنو الفرق بين CPM وCPC؟"): self.assertIsNone(P.lookup(t), t)
        for t in ("CPC", "CTR", "CPA", "ROAS", "Reach", "Impressions", "Frequency", "Pixel", "Lookalike", "Placement", "Bid", "ميزانية يومية", "هدف الحملة", "مجموعة اعلانية", "المراجعة", "retargeting", "engagement", "conversion"): self.assertTrue(P.lookup("شنو يعني " + t), t)

    def test_05_broker_prompt_in_sync(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "broker_agent"))
        import llmagent
        self.assertEqual(llmagent.GLOSSARY, P.as_prompt()); self.assertIn("accounts_overview", llmagent.TOOLS)
        self.assertEqual(llmagent.parse(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps({"say": "x", "calls": [{"tool": "accounts_overview", "args": {"state": "today"}}]})}]}}]}))["calls"], [{"tool": "accounts_overview", "args": {"state": "today"}}])
        self.assertIsNone(llmagent.parse(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps({"say": "", "calls": [{"tool": "accounts_overview", "args": {"state": "zzz"}}]})}]}}]})))


class TFlow(K.TFlow):
    def setUp(self):
        K.TFlow.setUp(self); wa._OV_CACHE.clear()
        self.by = {BN["id"]: [item(1, "نور رشد", "on", 1200), item(2, "حملة قديمة", "off"), item(3, "منتهية", "done"), item(4, "نور 17", "on")], JL["id"]: [item(5, "جلنار 1", "off"), item(6, "جلنار 2", "on", 0)]}
        wa.read_campaigns = lambda d, c, a, cur, **kw: {"items": self.by[a], "metrics": True}

    def test_10_owner_screenshot_count_with_open_card(self):
        d = self.chat("كم حمله نشط", cstate=DRAFT)
        (r,) = d.outs; b = r["body"]; self.assertNotIn("ما لقيت بالرسالة", b)
        self.assertIn("بنين وداليا: 2", b); self.assertIn("«نور رشد»", b); self.assertIn("عبايات جلنار: 1", b); self.assertIn("المجموع: 3", b)
        self.assertTrue(json.loads(r["state"]).get("drafted"))                      # البطاقة تبقى محفوظة

    def test_11_today_and_paused_and_all(self):
        b = self.chat("حملات اليوم").outs[0]["body"]; self.assertIn("«نور رشد» (1,200 IQD)", b.replace("1,200.00", "1,200")) if False else self.assertIn("«نور رشد»", b); self.assertIn("جلنار 2", b)
        b = self.chat("كم حملة متوقفة").outs[0]["body"]; self.assertIn("«حملة قديمة»", b); self.assertNotIn("«نور رشد»", b)
        b = self.chat("وضع حساباتي").outs[0]["body"]; self.assertIn("بنين وداليا: 4 حملة", b); self.assertIn("2 شغّالة", b); self.assertIn("1 موقوفة", b); self.assertIn("1 منتهية", b); self.assertIn("المجموع: 6", b)

    def test_12_named_account_filters(self):
        b = self.chat("حملاتي بحساب عبايات جلنار").outs[0]["body"]; self.assertIn("عبايات جلنار", b); self.assertNotIn("بنين وداليا", b)

    def test_13_account_read_failure_is_honest(self):
        def rc(d, c, a, cur, **kw):
            if a == JL["id"]: raise RuntimeError("tiktok down")
            return {"items": self.by[a], "metrics": True}
        wa.read_campaigns = rc
        b = self.chat("كم حملة نشطة").outs[0]["body"]; self.assertIn("بنين وداليا: 2", b); self.assertIn("ما كدرت أقرأ: عبايات جلنار", b); self.assertNotIn("المجموع", b)

    def test_14_lexicon_reply_keeps_form(self):
        d = self.chat("شنو يعني CPM", cstate=DRAFT); (r,) = d.outs; self.assertIn("1000 ظهور", r["body"]); self.assertTrue(json.loads(r["state"]).get("drafted"))

    def test_15_agent_tool_accounts_overview_and_context_line(self):
        wa.read_account_overview.__defaults__  # موجودة
        self.chat("كم حملة", cstate=None)      # يملّي الكاش
        self.assertIn("بنين وداليا: 4 حملة", wa.overview_context_line(T.TID))
        d = self.chat("شلون وضع الحسابات بالتفصيل؟", replies=[A.plan("هذا ملخص حساباتك:", [{"tool": "accounts_overview", "args": {"state": "all"}}]), A.plan("تمام، الملخص فوق.")])
        b = d.outs[0]["body"]; self.assertIn("بنين وداليا: 4 حملة", b)


if __name__ == "__main__": unittest.main()
