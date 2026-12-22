# -*- coding: utf-8 -*-
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import wa, UID

class D:
    def __init__(self, ev=None, fail=False): self.ev, self.fail, self.msgs = ev, fail, []
    def psql(self, sql, v=None):
        if sql == wa.DG_BILL_SQL:
            if self.fail: raise RuntimeError("db down")
            return json.dumps(self.ev if self.ev is not None else [])
        if "INSERT INTO web.chat_messages" in sql: self.msgs.append(v); return ""
        return ""

class TBill(unittest.TestCase):
    def test_01_renewed_and_low_messages_go_to_owner_once_per_event(self):
        wa.process_dg_billing.last = 0.0
        d = D([{"user_id": UID, "tenant_id": UID, "label": "علي", "kind": "renewed", "fee": 1}, {"user_id": UID, "tenant_id": UID, "label": "نور", "kind": "low", "fee": 1}, {"user_id": "bad", "kind": "low"}])
        self.assertTrue(wa.process_dg_billing(d, lambda m: None))
        self.assertEqual(len(d.msgs), 2); self.assertIn("تم تجديد المعلن «علي»", d.msgs[0]["body"]); self.assertIn("ما يكفي", d.msgs[1]["body"]); self.assertEqual(d.msgs[0]["u"], UID)

    def test_02_throttled_hourly_and_db_failure_is_quiet(self):
        wa.process_dg_billing.last = 0.0; d = D([]); self.assertFalse(wa.process_dg_billing(d, lambda m: None))
        self.assertFalse(wa.process_dg_billing(D([{"user_id": UID, "label": "x", "kind": "low", "fee": 1}]), lambda m: None))      # بنفس الساعة ما يعيد
        wa.process_dg_billing.last = 0.0; self.assertFalse(wa.process_dg_billing(D(fail=True), lambda m: None))

if __name__ == "__main__": unittest.main()
