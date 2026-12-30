# -*- coding: utf-8 -*-
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import wa, UID

TID = "11111111-2222-3333-4444-555555555555"; DID = "22222222-2222-3333-4444-555555555555"

def item(i, code, spend, today=0.0, name=None):
    return {"id": i, "name": name or "حملة " + i[-3:], "code": code, "spend": spend, "spend_today": today, "impressions": 1000, "results": 5}

class D:
    def __init__(self, targets, save="ok"): self.targets, self.save, self.msgs, self.saved = targets, save, [], []
    def psql(self, sql, v=None):
        if sql == wa.DG_STAT_SQL: return json.dumps(self.targets)
        if sql == wa.DG_STAT_SAVE_SQL: self.saved.append((v["out"], json.loads(v["stat"]))); return self.save
        if sql == wa.DG_BILL_MSG_SQL: self.msgs.append(v); return ""
        if "job_contexts" in sql: return "CTX|true"
        return ""

def target(allow=100, cur="USD", cids=("1850000000000001", "1850000000000002")):
    return {"delegate_id": DID, "owner_user_id": UID, "tenant_id": TID, "ad_account": "7610438789115854856", "label": "سالم", "allowance": allow, "out": False, "currency": cur, "cids": list(cids)}

class TSpend(unittest.TestCase):
    def setUp(self):
        wa.process_dg_spend.last = 0.0; wa.process_dg_spend.warned = {}
        self.o = (wa.read_campaigns, wa.read_ctx, wa.set_platform_status); self.paused = []
        wa.read_ctx = lambda deps, tid: "ctx"; wa.set_platform_status = lambda deps, ctx, plat, acct, cid, st: self.paused.append((cid, st)) or ("", "")
    def tearDown(self): wa.read_campaigns, wa.read_ctx, wa.set_platform_status = self.o
    def rc(self, items, cur="USD", metrics=True): wa.read_campaigns = lambda deps, ctx, acct, c, now=None, today=False: {"items": items, "currency": cur, "updated": "2026-12-22T10:00:00Z", "metrics": metrics}

    def test_01_under_limit_saves_stats_and_pauses_nothing(self):
        self.rc([item("1850000000000001", "on", 30, 10), item("1850000000000002", "off", 20, 0), item("999999999", "on", 500, 50)])      # حملة ثالثة مو للمعلن ← ما تنحسب
        d = D([target()]); wa.process_dg_spend(d, lambda m: None)
        out, st = d.saved[0]; self.assertEqual((out, st["spend_total"], st["spend_today"], st["campaigns"], st["active"], st["impressions"], st["results"]), ("false", 50.0, 10.0, 2, 1, 2000, 10))
        self.assertEqual((self.paused, d.msgs), ([], []))

    def test_02_reaching_allowance_pauses_live_campaigns_and_alerts_once(self):
        self.rc([item("1850000000000001", "on", 70), item("1850000000000002", "on", 30), item("999999999", "on", 5)])
        d = D([target()], save="new_out"); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual(d.saved[0][0], "true"); self.assertEqual(sorted(self.paused), [("1850000000000001", "PAUSED"), ("1850000000000002", "PAUSED")])        # فقط حملاته
        self.assertEqual(len(d.msgs), 1); self.assertIn("وصل سقف الصرف", d.msgs[0]["body"]); self.assertIn("انوقفت 2", d.msgs[0]["body"])
        wa.process_dg_spend.last = 0.0; d2 = D([target()], save="still_out"); self.paused.clear(); wa.process_dg_spend(d2, lambda m: None)
        self.assertEqual((len(self.paused), d2.msgs), (2, []))                                                                                                  # يعيد الإيقاف بالدورة الجاية بدون رسالة مكررة

    def test_03_pause_failure_is_reported_not_faked(self):
        self.rc([item("1850000000000001", "on", 120)])
        def boom(*a): raise RuntimeError("tiktok down")
        wa.set_platform_status = boom; d = D([target(cids=("1850000000000001",))], save="new_out"); wa.process_dg_spend(d, lambda m: None)
        self.assertIn("ما كدرت أوقف", d.msgs[0]["body"]); self.assertEqual(len(d.msgs), 1)
        wa.process_dg_spend.last = 0.0; d2 = D([target(cids=("1850000000000001",))], save="still_out"); wa.process_dg_spend(d2, lambda m: None); self.assertEqual(d2.msgs, [])      # تنبيه الفشل مرة بالساعة

    def test_04_read_failure_changes_nothing(self):
        self.rc([item("1850000000000001", "on", 500)], metrics=False); d = D([target()]); wa.process_dg_spend(d, lambda m: None); self.assertEqual((d.saved, self.paused, d.msgs), ([], [], []))
        wa.process_dg_spend.last = 0.0
        def boom(*a, **k): raise RuntimeError("x")
        wa.read_campaigns = boom; d = D([target()]); wa.process_dg_spend(d, lambda m: None); self.assertEqual((d.saved, self.paused), ([], []))

    def test_05_unconvertible_currency_never_auto_stops_but_owner_is_told_once(self):
        self.rc([item("1850000000000001", "on", 900000)], cur="EUR"); d = D([target(cur="EUR", cids=("1850000000000001",))]); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual((d.saved[0][0], self.paused, len(d.msgs)), ("false", [], 1)); self.assertIn("EUR", d.msgs[0]["body"])

    def test_05b_iqd_account_converted_at_1555_stops_at_allowance(self):
        self.rc([item("1850000000000001", "on", 100000)], cur="IQD"); d = D([target(cur="IQD", cids=("1850000000000001",))]); wa.process_dg_spend(d, lambda m: None)      # 100000 IQD = 64.31$ < 100$
        self.assertEqual((d.saved[0][0], self.paused, d.msgs), ("false", [], []))
        wa.process_dg_spend.last = 0.0; self.rc([item("1850000000000001", "on", 155500)], cur="IQD"); d = D([target(cur="IQD", cids=("1850000000000001",))], save="new_out"); wa.process_dg_spend(d, lambda m: None)      # 155500 IQD = 100$
        self.assertEqual((d.saved[0][0], self.paused), ("true", [("1850000000000001", "PAUSED")])); self.assertIn("وصل سقف الصرف", d.msgs[0]["body"])

    def test_06_throttled_five_minutes_and_bad_targets_skipped(self):
        d = D([target(), {"delegate_id": "bad"}, {**target(), "cids": []}]); self.rc([item("1850000000000001", "on", 1)]); self.assertFalse(wa.process_dg_spend(d, lambda m: None)); self.assertEqual(len(d.saved), 1)
        self.assertFalse(wa.process_dg_spend(D([target()]), lambda m: None))

if __name__ == "__main__": unittest.main()
