"""v169: تقارير الوكيل على الإيميل — نصوص نقية + العامل (مرسِل مزيَّف، أوقات متعددة، تنبيه بدون تكرار). الـSQL الحقيقي بـtest_db84.test_156."""
import importlib.util, json, os, unittest

H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT
_spec = importlib.util.spec_from_file_location("wa", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(wa)
from service import rs_mail as M
RID = "11111111-2222-4333-8444-555555555555"
ITEM_BAD = {"delegate_id": "aaaaaaaa-1111-4111-8111-111111111111", "label": "علي <b>", "stat": {"spend_today": 5.2, "results": 12, "spend_total": 9, "campaigns": 3, "act": [1], "currency": "USD"},
            "reviews": {"1": {"state": "rejected", "since": "2099-01-01T00:00:00Z"}}, "spend_out": True}
ITEM_OK = {"delegate_id": "bbbbbbbb-1111-4111-8111-111111111111", "label": "سارة", "stat": {"spend_today": 1, "results": 2, "spend_total": 2, "campaigns": 1, "act": [], "currency": "USD"}}


class Deps:
    def __init__(self, rows=None, items=None, codes=None): self.calls = []; self.rows = rows or []; self.items = items or []; self.codes = codes or []
    def psql(self, sql, v=None):
        self.calls.append((sql, dict(v or {})))
        if sql == wa.RS_MAIL_CODE_SQL: return json.dumps(self.codes)
        if sql == wa.RS_MAIL_ROWS_SQL: return json.dumps(self.rows)
        if sql == wa.RS_MAIL_ITEMS_SQL: return json.dumps(self.items)
        return ""
    def of(self, sql): return [v for q, v in self.calls if q == sql]


def row(**k):
    r = {"rid": RID, "name": "مهند", "email": "m@x.co", "hours": [10, 14, 17, 20, 22], "sent_day": "2026-12-25", "sent_slots": [], "alerts": True, "alert_keys": [], "last_alert": None,
         "now": 2000000.0, "today": "2026-12-25", "hour": 10, "hhmm": "10:05"}
    r.update(k); return r


class T(unittest.TestCase):
    def setUp(self): self.m = wa.mailer; self.old = self.m.configured; self.m.configured = lambda path=None: True; self.out = []; self.sent = []; wa._RS_MAIL_WARNED.clear()
    def tearDown(self): self.m.configured = self.old
    def send(self, to, subj, body): self.sent.append((to, subj, body))

    def test_01_slots_and_due_logic(self):
        self.assertEqual(M.SLOTS, (10, 14, 17, 20, 22))
        self.assertEqual(M.due_slot([10, 14, 17, 20, 22], 10, []), (10, [10]))
        self.assertEqual(M.due_slot([10, 14], 14, [10]), (14, [14]))
        self.assertEqual(M.due_slot([10, 14], 14, [10, 14]), (None, []))
        self.assertEqual(M.due_slot([10], 15, []), (None, [10]))                          # فات أكثر من 3 ساعات: ما نرسل تقرير قديم، بس نعلّمه
        self.assertEqual(M.due_slot([10, 14, 17], 18, []), (17, [10, 14, 17]))            # بعد التفعيل المتأخر: تقرير واحد (الأحدث) مو ثلاثة

    def test_02_report_text_content_and_alert_keys(self):
        t = M.report_text("مهند", [ITEM_BAD, ITEM_OK], bagh_hhmm="10:00")
        for w in ("تقرير مهند", "المعلنون: 2", "يحتاج متابعة (1)", "علي <b>", "وصل سقف الصرف", "مرفوضة 1", "سارة", "صرف اليوم: 6.2$", "حسابي"): self.assertIn(w, t)
        st = M.alert_state([ITEM_BAD, ITEM_OK, {**ITEM_OK, "revoked": True, "spend_out": True}])
        self.assertEqual(sorted(k.split("|")[1] for k in st), ["rej:1", "spend_out"]); self.assertTrue(all(k.startswith("aaaaaaaa") for k in st))
        self.assertNotIn("خامل", M.alert_text("م", list(st.values())))

    def test_03_worker_sends_report_marks_slot_and_alerts_once(self):
        d = Deps(rows=[row()], items=[ITEM_BAD, ITEM_OK])
        self.assertTrue(wa.process_rs_mail(d, self.out.append, self.send))
        subs = [s[1] for s in self.sent]; self.assertEqual(len(subs), 2); self.assertTrue(subs[0].startswith("📊")); self.assertTrue(subs[1].startswith("⚠️"))
        self.assertEqual(d.of(wa.RS_MAIL_SENT_SQL), [{"rid": RID, "today": "2026-12-25", "slots": "{10}"}])
        st = d.of(wa.RS_MAIL_ALERT_SQL)[0]; self.assertEqual(st["sent"], "1"); self.assertEqual(len(json.loads(st["st"])), 2)
        # الدورة الجاية: نفس الأسباب موجودة بالحالة + الوقت انعلّم = ما يرسل شي
        keys = list(json.loads(st["st"]).keys()); self.sent.clear()
        d2 = Deps(rows=[row(sent_slots=[10], alert_keys=keys, last_alert=1999999.0)], items=[ITEM_BAD, ITEM_OK]); wa.process_rs_mail(d2, self.out.append, self.send)
        self.assertEqual(self.sent, []); self.assertEqual(d2.of(wa.RS_MAIL_ALERT_SQL), [])

    def test_04_alert_throttle_and_resolved_cleared(self):
        d = Deps(rows=[row(sent_slots=[10], last_alert=2000000.0 - 600)], items=[ITEM_BAD]); wa.process_rs_mail(d, self.out.append, self.send)
        self.assertEqual(self.sent, []); self.assertEqual(d.of(wa.RS_MAIL_ALERT_SQL), [])      # أقل من نص ساعة: ما يرسل ولا يعلّم (يرسل لاحقاً)
        d = Deps(rows=[row(sent_slots=[10], alert_keys=["x|spend_out"])], items=[ITEM_OK]); wa.process_rs_mail(d, self.out.append, self.send)
        self.assertEqual(self.sent, []); self.assertEqual(d.of(wa.RS_MAIL_ALERT_SQL)[0]["sent"], "0")      # انحل = ينمسح من الحالة بدون إيميل

    def test_05_failed_send_does_not_mark_and_alerts_off(self):
        def boom(to, s, b): raise RuntimeError("smtp down")
        d = Deps(rows=[row(alerts=False)], items=[ITEM_OK]); wa.process_rs_mail(d, self.out.append, boom)
        self.assertEqual(d.of(wa.RS_MAIL_SENT_SQL), []); self.assertTrue(any("report send failed" in o for o in self.out))
        d = Deps(rows=[row(alerts=False, sent_slots=[10])], items=[ITEM_BAD]); wa.process_rs_mail(d, self.out.append, self.send)
        self.assertEqual(self.sent, []); self.assertEqual([c for c in d.calls if c[0] == wa.RS_MAIL_ITEMS_SQL], [])      # لا تقرير ولا تنبيه = ما نقرأ المعلنين أصلاً

    def test_06_code_mail_sent_then_cleared_and_bad_rows_skipped(self):
        d = Deps(codes=[{"rid": RID, "email": "m@x.co", "code": "123456"}, {"rid": "bad", "email": "x@x.co", "code": "123456"}, {"rid": RID, "email": "y@x.co", "code": "12"}])
        wa.process_rs_mail(d, self.out.append, self.send)
        self.assertEqual([(s[0], "123456" in s[2]) for s in self.sent], [("m@x.co", True)]); self.assertEqual(d.of(wa.RS_MAIL_CODE_DONE_SQL), [{"rid": RID}])

    def test_07_unconfigured_mail_is_noop(self):
        self.m.configured = lambda path=None: False; d = Deps(rows=[row()]); self.assertFalse(wa.process_rs_mail(d, self.out.append, self.send)); self.assertEqual(d.calls, [])


if __name__ == "__main__":
    unittest.main()
