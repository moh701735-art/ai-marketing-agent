# -*- coding: utf-8 -*-
"""v152: رصيد حسابات الوكلاء (عامل قراءة فقط) + صفحة «الرصيد» (مجموع كل وكالة)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_review_worker import wa, UID
from test_v147 import rp

TID = "11111111-2222-3333-4444-555555555555"


class D:
    def __init__(self, targets): self.targets, self.saved = targets, []
    def psql(self, sql, v=None):
        if sql == wa.RS_BAL_TARGETS_SQL: return json.dumps(self.targets)
        if sql == wa.RS_BAL_SAVE_SQL: self.saved.append((v["o"], v["a"], json.loads(v["b"]))); return "1"
        return ""


def tg(acct="7610438789115854856", tid=TID, owner=UID): return {"owner_user_id": owner, "tenant_id": tid, "ad_account": acct}


class TBal(unittest.TestCase):
    def setUp(self):
        wa.process_rs_bal.last = 0.0; self.o = (wa.read_ctx, wa.read_balance)
        wa.read_ctx = lambda deps, tid: "ctx"
        wa.read_balance = lambda deps, ctx, acct: {"balance": 12.5 if acct.endswith("856") else None, "currency": "usd", "status": "STATUS_ENABLE"}
    def tearDown(self): wa.read_ctx, wa.read_balance = self.o

    def test_01_saves_only_numbers_that_were_read_and_skips_bad_targets(self):
        d = D([tg(), tg("1234567"), tg("bad"), tg(tid="x"), tg(owner="nope")]); self.assertTrue(wa.process_rs_bal(d, lambda m: None))
        self.assertEqual(len(d.saved), 1); o, a, b = d.saved[0]; self.assertEqual((o, a, b["balance"], b["currency"]), (UID, "7610438789115854856", 12.5, "usd"))      # None ما ينحفظ

    def test_02_every_10_minutes_and_failure_safe(self):
        d = D([tg()]); wa.process_rs_bal(d, lambda m: None); d2 = D([tg()]); self.assertFalse(wa.process_rs_bal(d2, lambda m: None)); self.assertEqual(d2.saved, [])   # قبل 10 دقايق ما يعيد
        wa.process_rs_bal.last = 0.0
        def boom(deps, tid): raise RuntimeError("not ready")
        wa.read_ctx = boom; d3 = D([tg()]); self.assertFalse(wa.process_rs_bal(d3, lambda m: None)); self.assertEqual(d3.saved, [])                                  # ctx غير جاهز ← ما نخزّن شي

    def test_03_never_writes_to_tiktok(self):
        calls = []; wa.read_balance = lambda deps, ctx, acct: calls.append(acct) or {"balance": 1.0, "currency": "USD", "status": ""}
        d = D([tg()]); wa.process_rs_bal(d, lambda m: None); self.assertEqual(calls, ["7610438789115854856"])


class TWallet(unittest.TestCase):
    def test_01_groups_sums_per_currency_and_escapes(self):
        rows = [{"account": "1111111", "agency": "نور", "bal": {"balance": 50, "currency": "USD"}}, {"account": "2222222", "agency": "نور", "bal": {"balance": 25.5, "currency": "USD"}},
                {"account": "3333333", "agency": "<b>خالد</b>", "bal": {"balance": 90, "currency": "USD"}}, {"account": "4444444", "agency": None, "bal": None}, {"account": "5555555", "agency": "سلمى", "bal": {"balance": 7, "currency": "IQD"}}]
        h = rp.wallet_page("csrf", {"name": "وكيل"}, rows, {"1111111": "<acc>"})
        self.assertIn("75.5 USD", h); self.assertIn("&lt;b&gt;خالد&lt;/b&gt;", h); self.assertNotIn("<b>خالد</b>", h); self.assertIn("&lt;acc&gt;", h)
        self.assertIn("165.5 USD", h); self.assertIn("7 IQD", h)                                                  # المجموع الكلي لكل عملة بشكل منفصل (ما نجمع عملتين)
        self.assertIn("حسابات خصّصتها الإدارة", h); self.assertIn("<b>غير متاح</b>", h); self.assertIn("0 وكالة", h)
        self.assertIn("مجموع رصيد كل الوكالات", h)

    def test_02_empty(self): self.assertIn("ما عندك وكالات", rp.wallet_page("csrf", {"name": "x"}, [], {}))


if __name__ == "__main__": unittest.main()
