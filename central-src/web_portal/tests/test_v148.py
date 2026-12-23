# -*- coding: utf-8 -*-
"""v148: سجل الحارس (للمدير فقط): العامل يسجّل بالانتقالات فقط، وفشل التسجيل ما يغيّر قرارات الحارس."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v144 as t144, test_v145 as t145
from test_review_worker import wa


class SD(t144.D):
    def __init__(self, *a, fail=False, **k): super().__init__(*a, **k); self.ev, self.fail = [], fail
    def psql(self, sql, v=None):
        if sql == wa.DG_GEV_SQL:
            if self.fail: raise RuntimeError("db down")
            self.ev.append((v["ev"], v["d"])); return ""
        return super().psql(sql, v)


class RD(t145.D):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.ev = []
    def psql(self, sql, v=None):
        if sql == wa.DG_GEV_SQL: self.ev.append((v["ev"], v["d"])); return ""
        return super().psql(sql, v)


class TSpendLog(t144.TSpend):
    def test_01_new_out_logs_one_paused_event_with_names_and_not_repeated(self):
        self.rc([t144.item("1850000000000001", "on", 70, name="حملة أ"), t144.item("1850000000000002", "on", 30, name="حملة ب")])
        d = SD([t144.target()], save="new_out"); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual([e[0] for e in d.ev], ["guard_paused"]); self.assertIn("انوقفت 2", d.ev[0][1]); self.assertIn("حملة أ", d.ev[0][1]); self.assertIn("100", d.ev[0][1])
        wa.process_dg_spend.last = 0.0; self.paused.clear(); d2 = SD([t144.target()], save="still_out"); wa.process_dg_spend(d2, lambda m: None); self.assertEqual(d2.ev, [])        # يعيد الإيقاف بدون تسجيل مكرر

    def test_02_pause_failure_logged_once_per_hour(self):
        self.rc([t144.item("1850000000000001", "on", 120)])
        def boom(*a): raise RuntimeError("tiktok down")
        wa.set_platform_status = boom; d = SD([t144.target(cids=("1850000000000001",))], save="new_out"); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual([e[0] for e in d.ev], ["guard_paused", "guard_pause_failed"]); self.assertIn("ما كدرت أوقف", d.ev[1][1])
        wa.process_dg_spend.last = 0.0; d2 = SD([t144.target(cids=("1850000000000001",))], save="still_out"); wa.process_dg_spend(d2, lambda m: None); self.assertEqual(d2.ev, [])

    def test_03_cleared_and_under_limit(self):
        self.rc([t144.item("1850000000000001", "on", 10)]); d = SD([t144.target()], save="cleared"); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual([e[0] for e in d.ev], ["spend_cleared"])
        wa.process_dg_spend.last = 0.0; d2 = SD([t144.target()], save="ok"); wa.process_dg_spend(d2, lambda m: None); self.assertEqual(d2.ev, [])

    def test_04_logging_failure_never_blocks_the_guard(self):
        self.rc([t144.item("1850000000000001", "on", 70), t144.item("1850000000000002", "on", 60)])
        d = SD([t144.target()], save="new_out", fail=True); wa.process_dg_spend(d, lambda m: None)
        self.assertEqual(len(self.paused), 2); self.assertEqual(len(d.msgs), 1)                                                                   # الإيقاف والتبليغ يشتغلون رغم فشل التسجيل


class TReviewLog(t145.TRev):
    def test_01_review_ok_rejected_events(self):
        C1 = t145.C1
        self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT"}]); d = RD([t145.tgt([t145.L(C1, name="حملة س")])]); wa.process_dg_review(d, lambda m: None)
        self.assertEqual([e[0] for e in d.ev], ["camp_review"]); self.assertIn("حملة س", d.ev[0][1])
        wa.process_dg_review.last = 0.0; self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_DELIVERY_OK"}]); d2 = RD([t145.tgt([t145.L(C1)], d.saved[0])]); wa.process_dg_review(d2, lambda m: None)
        self.assertEqual([e[0] for e in d2.ev], ["camp_ok"])
        wa.process_dg_review.last = 0.0; d3 = RD([t145.tgt([t145.L(C1)], d2.saved[0])]); wa.process_dg_review(d3, lambda m: None); self.assertEqual(d3.ev, [])      # مستقرة ← بدون تكرار

    def test_02_rejected_reason_verbatim_or_not_returned(self):
        C1 = t145.C1
        self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT_DENY", "reject_reason": "ادعاءات طبية مضللة"}]); d = RD([t145.tgt([t145.L(C1)], {C1: {"state": "review"}})]); wa.process_dg_review(d, lambda m: None)
        self.assertEqual(d.ev[0][0], "camp_rejected"); self.assertIn("السبب: ادعاءات طبية مضللة", d.ev[0][1])
        wa.process_dg_review.last = 0.0; self.groups([{"campaign_id": C1, "secondary_status": "ADGROUP_STATUS_AUDIT_DENY"}]); d2 = RD([t145.tgt([t145.L(C1)], {C1: {"state": "review"}})]); wa.process_dg_review(d2, lambda m: None)
        self.assertIn("ما رجّع السبب", d2.ev[0][1])                                                                                               # ما نخترع سبب


class TAdminLayout(unittest.TestCase):
    def test_admin_page_is_folded_with_stats_and_alerts_open(self):
        from service import pages
        ov = {"totals": {"signups_7d": 3}, "fb_waiting": [], "users": [{"name": "علي", "email": "a@x.co", "phone": "07701234567", "status": "READY", "last_login_at": None}]}
        h = pages.admin_page(ov, csrf="c", alerts="<div class=\"c\">ALERT_X</div>", extra=[("📲 واتساب", "<p>WA_X</p>"), ("🛡️ سجل", "")], sent="ok")
        self.assertIn('class="ast"', h); self.assertIn("ALERT_X", h); self.assertNotIn("<details class=\"fold\"><summary><span>🛡️ سجل", h)      # قسم فاضي ما ينعرض
        self.assertIn("<details class=\"fold\"><summary><span>👥 المستخدمون — إيميلات وأرقام", h); self.assertIn("a@x.co", h); self.assertIn("07701234567", h)
        self.assertIn("<details class=\"fold\" open><summary><span>📨 أرسل تذكير", h)                                                             # بعد الإرسال ينفتح
        self.assertLess(h.index("ALERT_X"), h.index("<details class=\"fold\"><summary><span>👥"))                                                    # التنبيهات فوق الأقسام
        self.assertIn("WA_X", pages.admin_page(ov, extra="<p>WA_X</p>"))                                                                        # توافق مع extra نصي


class TStoreCasts(unittest.TestCase):
    def test_reseller_numeric_params_are_cast_explicitly(self):
        """float (بايثون) ما يتحول ضمنياً لـnumeric بقاعدة البيانات ← «function does not exist»: لازم cast صريح بكل دوال rs_ اللي تاخذ مبلغ/عدد."""
        import re
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "service", "store.py"), encoding="utf-8").read()
        for fn, need in (("rs_create", "%s::int, %s::numeric)"), ("rs_update", "%s::int, %s::numeric)"), ("rs_dg_create", "%s::numeric, %s, %s::int)"), ("rs_dg_update", "%s::numeric, %s::int)"), ("rs_session_create", "%s::int)")):
            m = re.search(r"SELECT web\.%s\(([^\"]*)\"" % fn, src); self.assertIsNotNone(m, fn); self.assertIn(need, m.group(0), fn)


if __name__ == "__main__": unittest.main()
