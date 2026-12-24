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

    def test_04_agency_bc_balance_read_once_per_bc_and_fail_safe(self):
        """v159: رصيد الوكالة الحقيقي (Business Center، bc_id من owner_bc_id) يُقرأ مرة لكل BC؛ فشل القراءة = يبقى رصيد الحساب فقط."""
        wa.read_balance = lambda deps, ctx, acct: {"balance": 0.0, "currency": "USD", "status": "STATUS_ENABLE", "bc_id": "7722624777302753286" if acct.endswith("856") or acct.endswith("999") else ""}
        reads = []; o = wa.read_bc_by_id
        wa.read_bc_by_id = lambda deps, ctx, acct, bc: reads.append(bc) or {"balance": 18.64, "currency": "USD"}
        try:
            d = D([tg(), tg("7610438789115854999")]); self.assertTrue(wa.process_rs_bal(d, lambda m: None))
            self.assertEqual(reads, ["7722624777302753286"])      # حسابين بنفس الـBC = قراءة وحدة
            self.assertEqual(len(d.saved), 2)
            for _o, _a, b in d.saved: self.assertEqual((b["balance"], b["bc_id"], b["bc_balance"], b["bc_currency"]), (0.0, "7722624777302753286", 18.64, "USD"))
            wa.process_rs_bal.last = 0.0
            def boom(deps, ctx, acct, bc): raise RuntimeError("no access")
            wa.read_bc_by_id = boom; d2 = D([tg()]); self.assertTrue(wa.process_rs_bal(d2, lambda m: None))
            self.assertNotIn("bc_balance", d2.saved[0][2]); self.assertEqual(d2.saved[0][2]["balance"], 0.0)      # فشل BC ما يكسر حفظ رصيد الحساب
            wa.process_rs_bal.last = 0.0; wa.read_bc_by_id = lambda deps, ctx, acct, bc: {"balance": None, "currency": ""}
            d3 = D([tg()]); wa.process_rs_bal(d3, lambda m: None); self.assertNotIn("bc_balance", d3.saved[0][2])      # BC ما رجّع رقم ← ما نخمّن
        finally: wa.read_bc_by_id = o

    def test_03_never_writes_to_tiktok(self):
        calls = []; wa.read_balance = lambda deps, ctx, acct: calls.append(acct) or {"balance": 1.0, "currency": "USD", "status": ""}
        d = D([tg()]); wa.process_rs_bal(d, lambda m: None); self.assertEqual(calls, ["7610438789115854856"])


class TWallet(unittest.TestCase):
    def test_02_agency_bc_balance_counted_once_per_bc(self):
        """v159: حسابين بنفس الـBC = رصيد الوكالة مرة وحدة بالمجموع (مو مضاعف)؛ وحساب بلا BC يبقى برصيده."""
        bc = {"balance": 0.0, "currency": "USD", "bc_id": "7722624777302753286", "bc_balance": 18.64, "bc_currency": "USD"}
        rows = [{"account": "1111111", "agency": "امريكي", "bal": dict(bc)}, {"account": "2222222", "agency": "امريكي", "bal": dict(bc)}, {"account": "3333333", "agency": "سعودية", "bal": {"balance": 7.0, "currency": "USD"}}]
        h = rp.wallet_page("csrf", {"name": "وكيل"}, rows, {})
        self.assertIn("18.64 USD", h); self.assertNotIn("37.28", h); self.assertIn("رصيد الوكالة", h); self.assertIn("25.64 USD", h)      # 18.64 + 7
        self.assertEqual(rp.eff_bal(bc)[0], 18.64); self.assertEqual(rp.eff_bal({"balance": 3, "currency": "usd"}), (3.0, "usd", None)); self.assertEqual(rp.eff_bal(None)[0], None)
        self.assertIn("رصيد الوكالة", rp._bal_txt(rows[0])); self.assertEqual(rp._bal_txt({"bal": None}), "غير متاح")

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


class TCamps(unittest.TestCase):
    """v158: حملات الوكيل المباشرة من تيك توك (قراءة فقط): نخزّن حملات الوكيل بس وبأرقامها."""
    RID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"; AID = "bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee"
    class DD:
        def __init__(self, tgs): self.tgs, self.saved = tgs, []
        def psql(self, sql, v=None):
            if sql == wa.RS_CAMP_TARGETS_SQL: return json.dumps(self.tgs)
            if sql == wa.RS_CAMP_SAVE_SQL: self.saved.append((v["r"], v["a"], json.loads(v["c"]))); return "1"
            return ""
    def setUp(self):
        wa.process_rs_camps.last = 0.0; self.o = (wa.read_ctx, wa.read_campaigns); self.reads = []
        wa.read_ctx = lambda deps, tid: "ctx"
        def rc(deps, ctx, acct, cur, **k):
            self.reads.append((acct, k)); return {"metrics": True, "currency": "USD", "updated": "2026-12-24T16:30:00Z", "items": [
                {"id": "1885472898567362", "name": "حملة مهند", "code": "on", "label": "نشطة", "spend": 12.5, "spend_today": 3.0, "impressions": 100, "clicks": 5, "results": 4, "results_kind": "messages", "cpr": 3.12, "review": "review", "review_label": "قيد المراجعة"},
                {"id": "1885400000000001", "name": "حملة معلن غيره", "code": "on", "label": "نشطة", "spend": 99, "results": 9}]}
        wa.read_campaigns = rc
    def tearDown(self): wa.read_ctx, wa.read_campaigns = self.o
    def tg(self, **k): return {"reseller_id": self.RID, "owner_user_id": UID, "tenant_id": TID, "ad_account": "7610438789115854856", "currency": "USD", "cids": ["1885472898567362", "1885499999999999"], "acts": {"1885472898567362": self.AID}, **k}

    def test_01_saves_only_the_resellers_campaigns_with_numbers_and_reads_once_per_account(self):
        d = self.DD([self.tg(), self.tg(reseller_id="cccccccc-bbbb-cccc-dddd-eeeeeeeeeeee", cids=["1885472898567362"])]); self.assertTrue(wa.process_rs_camps(d, lambda m: None))
        self.assertEqual(len(self.reads), 1); self.assertTrue(self.reads[0][1].get("today") and self.reads[0][1].get("review"))      # قراءة وحدة للحساب + حالة المراجعة
        self.assertEqual(len(d.saved), 2); r, a, rows = d.saved[0]; self.assertEqual((r, a, len(rows)), (self.RID, "7610438789115854856", 1))      # ما نحفظ حملة المعلن ولا الحملة اللي ما انقرأت
        x = rows[0]; self.assertEqual((x["id"], x["aid"], x["spend"], x["results"], x["results_kind"], x["review"], x["cpr"]), ("1885472898567362", self.AID, 12.5, 4, "messages", "review", 3.12))

    def test_02_failure_and_bad_targets_change_nothing_and_every_5_minutes(self):
        d = self.DD([self.tg(reseller_id="x"), self.tg(ad_account="bad"), self.tg(cids=[])]); self.assertFalse(wa.process_rs_camps(d, lambda m: None)); self.assertEqual(d.saved, [])
        wa.process_rs_camps.last = 0.0; wa.read_campaigns = lambda *a, **k: {"metrics": False, "items": []}; d2 = self.DD([self.tg()]); self.assertFalse(wa.process_rs_camps(d2, lambda m: None)); self.assertEqual(d2.saved, [])
        wa.process_rs_camps.last = 0.0
        def boom(*a, **k): raise RuntimeError("tiktok down")
        wa.read_campaigns = boom; d3 = self.DD([self.tg()]); self.assertFalse(wa.process_rs_camps(d3, lambda m: None)); self.assertEqual(d3.saved, [])
        d4 = self.DD([self.tg()]); self.assertFalse(wa.process_rs_camps(d4, lambda m: None)); self.assertEqual(d4.saved, [])      # قبل 5 دقايق ما يعيد
