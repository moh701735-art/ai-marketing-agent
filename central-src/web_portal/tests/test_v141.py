# -*- coding: utf-8 -*-
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import wa, act, FD, MW_PLAN, TID
ACCT, CID = "act_1419858500253406", "52604562625691"


class T(unittest.TestCase):
    def setUp(self):
        self._c, self._r = wa._call, wa.read_ctx
        wa.read_ctx = lambda d, t: "ctx"; wa.META_ST_CACHE.clear(); self.calls = []; self.body = {"data": [{"id": CID, "effective_status": "ACTIVE"}]}; self.err = None
        def fake(deps, ctx, op, acct, params):
            self.calls.append((op, acct, dict(params)))
            if self.err: raise RuntimeError(self.err)
            return self.body
        wa._call = fake

    def tearDown(self): wa._call, wa.read_ctx = self._c, self._r

    def item(self, fresh=True, spend=None, keep=True, age=1):
        a = act("11111111-0000-0000-0000-000000000009", "meta_launch", MW_PLAN["params"], ACCT, "USD", CID, age_h=age, g_spend=spend, g_results=None); a["g_fresh"] = fresh
        r = wa.collect_review_items(FD(), TID, [a], time.time(), keep_paused=keep); return r[0] if r else None

    def test_01_active_no_spend_row_is_zero_not_unknown(self):
        it = self.item(); self.assertEqual(it["v"], "learning"); self.assertEqual(it["spend_usd"], 0.0)
        self.assertEqual(wa.campaign_nlu.lifecycle(it), "active"); self.assertEqual(self.calls[0][0], "meta.read_campaigns"); self.assertNotIn("campaign_id", self.calls[0][2])

    def test_02_guard_not_fresh_stays_unknown(self):
        it = self.item(fresh=False); self.assertEqual(it["v"], "nodata"); self.assertEqual(wa.campaign_nlu.lifecycle(it), "unknown")

    def test_03_status_read_failure_stays_unknown(self):
        self.err = "boom"; it = self.item(); self.assertEqual(it["v"], "nodata"); self.assertIsNone(it["spend_usd"])

    def test_04_paused_on_platform(self):
        self.body = {"data": [{"id": CID, "effective_status": "PAUSED"}]}
        it = self.item(); self.assertEqual(it["v"], "paused"); self.assertEqual(wa.campaign_nlu.lifecycle(it), "paused")
        self.assertIsNone(self.item(keep=False))                                                        # التقرير الساعي ما يعرض الموقوفة

    def test_05_real_spend_untouched_and_status_still_shown(self):
        it = self.item(fresh=False, spend=3.0, age=30); self.assertEqual(it["spend_usd"], 3.0); self.assertEqual(it["ts_code"], "on")

    def test_06_issue_states(self):
        self.body = {"data": [{"id": CID, "effective_status": "DISAPPROVED"}]}; it = self.item(); self.assertEqual(wa.campaign_nlu.lifecycle(it), "review")

    def test_07_campaign_missing_from_listing_stays_unknown(self):
        self.body = {"data": [{"id": "999999999999", "effective_status": "ACTIVE"}]}; it = self.item(); self.assertEqual(it["v"], "nodata")

    def test_08_cache_one_read_per_account(self):
        wa.META_ST_CACHE.clear(); self.item(); self.item(); self.assertEqual(len(self.calls), 1)

    def test_09_sql_exposes_fresh_flag(self):
        self.assertIn("'g_fresh'", wa.REVIEW_ACTIONS_SQL); self.assertIn("read_fails = 0", wa.REVIEW_ACTIONS_SQL)

    def test_10_pagination_capped(self):
        pages = [{"data": [{"id": "11111111%d" % i, "effective_status": "ACTIVE"}], "paging": {"next": "x", "cursors": {"after": "c%d" % i}}} for i in range(10)]
        it = iter(pages); self.body = None
        def fake(deps, ctx, op, acct, params): self.calls.append(params); return next(it)
        wa._call = fake; wa.META_ST_CACHE.clear(); self.item(); self.assertLessEqual(len(self.calls), 3)


if __name__ == "__main__": unittest.main()
