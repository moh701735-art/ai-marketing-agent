# -*- coding: utf-8 -*-
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import wa, UID

TID = "11111111-2222-3333-4444-555555555555"; DID = "22222222-2222-3333-4444-555555555555"; C1 = "1850000000000001"; C2 = "1850000000000002"

class D:
    def __init__(self, targets): self.targets, self.msgs, self.saved = targets, [], []
    def psql(self, sql, v=None):
        if sql == wa.DG_REV_SQL: return json.dumps(self.targets)
        if sql == wa.DG_REV_SAVE_SQL: self.saved.append(json.loads(v["rv"])); return ""
        if sql == wa.DG_BILL_MSG_SQL: self.msgs.append(v); return ""
        return ""

def tgt(launches, reviews=None): return {"delegate_id": DID, "owner_user_id": UID, "tenant_id": TID, "ad_account": "7610438789115854856", "label": "سالم", "reviews": reviews or {}, "launches": launches}
def L(cid, age=60, name="حملة"): return {"cid": cid, "name": name, "usd": 40, "age_s": age}

class TRev(unittest.TestCase):
    def setUp(self):
        wa.process_dg_review.last = 0.0; self.o = (wa._call, wa.read_ctx); wa.read_ctx = lambda d, t: "ctx"; self.calls = []
    def tearDown(self): wa._call, wa.read_ctx = self.o
    def groups(self, lst): wa._call = lambda deps, ctx, op, acct, p: self.calls.append((op, p)) or {"list": lst}

    def test_01_state_mapping(self):
        f = wa.adg_state
        self.assertEqual([f(x)[0] for x in ("ADGROUP_STATUS_AUDIT", "ADGROUP_STATUS_AUDIT_DENY", "ADGROUP_STATUS_DELIVERY_OK", "ADGROUP_STATUS_NOT_START", "ADGROUP_STATUS_TIME_DONE", "ADGROUP_STATUS_CAMPAIGN_DISABLE", "ADGROUP_STATUS_BALANCE_EXCEED", "ADGROUP_STATUS_DELETE", "WEIRD")],
                         ["review", "rejected", "active", "scheduled", "ended", "paused", "approved", "gone", "unknown"])

    def test_02_review_then_active_notifies_owner_once(self):
        self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT"}]); d = D([tgt([L(C1)])]); self.assertTrue(wa.process_dg_review(d, lambda m: None))
        self.assertEqual((d.saved[0][C1]["state"], d.msgs), ("review", []))
        wa.process_dg_review.last = 0.0; self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_DELIVERY_OK"}]); d2 = D([tgt([L(C1)], d.saved[0])]); wa.process_dg_review(d2, lambda m: None)
        self.assertEqual(d2.saved[0][C1]["state"], "active"); self.assertEqual(len(d2.msgs), 1); self.assertIn("انقبلت", d2.msgs[0]["body"])
        wa.process_dg_review.last = 0.0; d3 = D([tgt([L(C1)], d2.saved[0])]); wa.process_dg_review(d3, lambda m: None); self.assertEqual((d3.saved, d3.msgs, len(self.calls)), ([], [], 2))      # مستقرة ← ما نقرأ ولا نكرر

    def test_03_rejected_with_and_without_reason(self):
        self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT_DENY", "reject_reason": "ادعاءات طبية مضللة"}]); d = D([tgt([L(C1)], {C1: {"state": "review"}})]); wa.process_dg_review(d, lambda m: None)
        self.assertEqual((d.saved[0][C1]["state"], d.saved[0][C1]["reason"]), ("rejected", "ادعاءات طبية مضللة")); self.assertIn("ادعاءات طبية", d.msgs[0]["body"])
        wa.process_dg_review.last = 0.0; self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT_DENY"}]); d2 = D([tgt([L(C1)], {C1: {"state": "review"}})]); wa.process_dg_review(d2, lambda m: None)
        self.assertIsNone(d2.saved[0][C1]["reason"]); self.assertIn("ما رجّع السبب", d2.msgs[0]["body"])                                          # ما نخترع سبب
        self.assertIsNone(wa.adg_reason({"secondary_status": "ADGROUP_STATUS_AUDIT_DENY"})); self.assertIsNone(wa.adg_reason({"audit_status": "AUDIT_DENY"}))

    def test_04_new_launch_not_visible_yet_is_submitted_and_old_baseline_is_silent(self):
        self.groups([]); d = D([tgt([L(C1, 30)])]); wa.process_dg_review(d, lambda m: None); self.assertEqual((d.saved[0][C1]["state"], d.msgs), ("submitted", []))
        wa.process_dg_review.last = 0.0; self.groups([{"campaign_id": C2, "secondary_status": "ADGROUP_STATUS_DELIVERY_OK"}]); d2 = D([tgt([L(C2, 86400 * 3)])]); wa.process_dg_review(d2, lambda m: None)
        self.assertEqual((d2.saved[0][C2]["state"], d2.msgs), ("active", []))                                                                          # حملة قديمة: نسجّل بدون إزعاج

    def test_05_read_failure_changes_nothing_and_throttle(self):
        def boom(*a, **k): raise RuntimeError("x")
        wa._call = boom; d = D([tgt([L(C1)])]); self.assertFalse(wa.process_dg_review(d, lambda m: None)); self.assertEqual((d.saved, d.msgs), ([], []))
        self.assertFalse(wa.process_dg_review(D([tgt([L(C1)])]), lambda m: None))                                                                      # throttle

    def test_06_bad_targets_skipped(self):
        self.groups([]); d = D([{"delegate_id": "bad"}, tgt([{"cid": "x", "age_s": 1}])]); self.assertFalse(wa.process_dg_review(d, lambda m: None)); self.assertEqual(self.calls, [])

class TRC(unittest.TestCase):
    """v146: read_campaigns(review=True) يضيف حالة الموافقة الحقيقية لكل حملة."""
    def test_01_review_attached_and_failure_is_silent(self):
        rec = []
        def call(deps, ctx, op, acct, p):
            rec.append(op)
            if op == "tiktok.read_adgroups": return {"list": [{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT"}, {"campaign_id": C2, "secondary_status": "ADGROUP_STATUS_AUDIT_DENY", "reject_reason": "منتج مقيّد"}]}
            if op == "tiktok.read_campaigns": return {"list": [{"campaign_id": C1, "campaign_name": "a", "operation_status": "ENABLE", "secondary_status": "CAMPAIGN_STATUS_DELIVERY_OK"}, {"campaign_id": C2, "campaign_name": "b", "operation_status": "ENABLE"}, {"campaign_id": "1850000000000003", "campaign_name": "c", "operation_status": "ENABLE"}], "page_info": {"total_page": 1}}
            return {"list": []}
        o = wa._call; wa._call = call
        try:
            r = wa.read_campaigns(None, "ctx", "7610438789115854856", "USD", review=True); by = {x["id"]: x for x in r["items"]}
            self.assertEqual((by[C1]["review"], by[C2]["review"], by[C2]["review_reason"], "review" in by["1850000000000003"]), ("review", "rejected", "منتج مقيّد", False))
            self.assertIn("tiktok.read_adgroups", rec); rec.clear()
            r = wa.read_campaigns(None, "ctx", "7610438789115854856", "USD"); self.assertNotIn("tiktok.read_adgroups", rec); self.assertFalse(any("review" in x for x in r["items"]))      # الحارس 5 دقايق ما يدفع كلفة إضافية
            def boom(deps, ctx, op, acct, p):
                if op == "tiktok.read_adgroups": raise RuntimeError("x")
                return call(deps, ctx, op, acct, p)
            wa._call = boom; r = wa.read_campaigns(None, "ctx", "7610438789115854856", "USD", review=True); self.assertEqual(r["total"], 3)
        finally: wa._call = o

if __name__ == "__main__": unittest.main()
