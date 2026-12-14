"""تقارير + تنبيهات الإيميل (v121): عامل الإرسال بمرسِل مزيَّف. الـSQL الحقيقي يُختبر بـPostgres في test_db84.test_132."""
import importlib.util, json, os, unittest

H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT
_spec = importlib.util.spec_from_file_location("wa", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(wa)
U1, U2, U3 = ("%08x-2222-4333-8444-555555555555" % i for i in (1, 2, 3))


class Deps:
    def __init__(self, daily=None, alerts=None): self.calls = []; self.daily = daily or []; self.alerts = alerts or []
    def psql(self, sql, v=None):
        self.calls.append((sql, dict(v or {})))
        if sql == wa.MAIL_DAILY_SQL: return json.dumps(self.daily)
        if sql == wa.MAIL_ALERT_CLAIM_SQL: return json.dumps(self.alerts)
        return ""
    def marks(self, sql, key): return [v[key] for q, v in self.calls if q == sql]


class T(unittest.TestCase):
    def setUp(self): self.m = wa.mailer; self.old = self.m.configured; self.m.configured = lambda path=None: True; self.out = []; self.sent = []; wa._MAIL_WARNED.clear()
    def tearDown(self): self.m.configured = self.old
    def send(self, to, subj, body): self.sent.append((to, subj, body))

    def test_daily_sends_once_marks_after_success_only_skips_empty_and_bad_uid(self):
        daily = [{"uid": U1, "email": "a@x.co", "name": "علي <x>", "body": "🟢 حملة أ: ناجحة\n🔴 حملة ب: ضعيفة"}, {"uid": U2, "email": "b@x.co", "name": "", "body": "   "},
                 {"uid": U3, "email": "c@x.co", "name": "ج", "body": "تقرير"}, {"uid": "bad", "email": "d@x.co", "name": "", "body": "x"}]
        d = Deps(daily=daily)
        def send(to, subj, body):
            if to == "c@x.co": raise RuntimeError("smtp down")
            self.send(to, subj, body)
        self.assertTrue(wa.process_mail_reports(d, self.out.append, send))
        self.assertEqual([x[0] for x in self.sent], ["a@x.co"]); self.assertEqual(self.sent[0][1], wa.MAIL_DAILY_SUBJECT); self.assertIn("حملة أ", self.sent[0][2]); self.assertIn("علي <x>", self.sent[0][2]); self.assertIn("«التقارير على الإيميل»", self.sent[0][2])
        self.assertEqual(d.marks(wa.MAIL_DAILY_MARK_SQL, "uid"), [U1])                       # علامة اليوم للناجح فقط (الفاشل يُعاد، الفاضي والتالف ينتخطى)
        self.assertTrue(any("c@x.co" not in o and "mail daily send failed" in o for o in self.out))

    def test_alerts_mark_success_count_failures_and_skip_bad_rows(self):
        al = [{"mid": 11, "uid": U1, "email": "a@x.co", "kind": "stop", "body": "⏸ توقفت حملتك «عبايه» تلقائياً.\nالسبب: صرف 0.50$ بدون نتائج."}, {"mid": 12, "uid": U2, "email": "b@x.co", "kind": "alert", "body": "⚠️ ارتفع سعر النتيجة"},
              {"mid": "x", "uid": U3, "email": "c@x.co", "kind": "stop", "body": "bad mid"}, {"mid": 14, "uid": "bad", "email": "c@x.co", "kind": "stop", "body": "bad uid"}, {"mid": 15, "uid": U3, "email": "c@x.co", "kind": "alert", "body": "   "}]
        d = Deps(alerts=al)
        def send(to, subj, body):
            if to == "b@x.co": raise RuntimeError("blocked")
            self.send(to, subj, body)
        self.assertTrue(wa.process_mail_reports(d, self.out.append, send))
        self.assertEqual([x[0] for x in self.sent], ["a@x.co"]); self.assertEqual(self.sent[0][1], wa.MAIL_ALERT_SUBJECT); self.assertIn("عبايه", self.sent[0][2]); self.assertNotIn("http", self.sent[0][2])
        self.assertEqual(d.marks(wa.MAIL_ALERT_DONE_SQL, "mid"), ["11"]); self.assertEqual(d.marks(wa.MAIL_ALERT_FAIL_SQL, "mid"), ["12"])          # نجاح ← علامة، فشل ← عدّاد محاولات فقط

    def test_unconfigured_mail_sends_nothing_touches_no_db_and_warns_once(self):
        self.m.configured = lambda path=None: False; d = Deps(daily=[{"uid": U1, "email": "a@x.co", "name": "", "body": "x"}])
        self.assertFalse(wa.process_mail_reports(d, self.out.append, self.send)); self.assertFalse(wa.process_mail_reports(d, self.out.append, self.send))
        self.assertEqual((self.sent, d.calls), ([], [])); self.assertEqual(len([o for o in self.out if "install-mail" in o]), 1)

    def test_texts_are_capped_plain_and_fit_mailer_limit(self):
        t = wa.mail_daily_text("n", "x" * 9000); self.assertLessEqual(len(t), 5000); self.assertNotIn("http", t)
        a = wa.mail_alert_text("stop", "y" * 9000); self.assertLessEqual(len(a), 5000); self.assertTrue(a.endswith("«التقارير على الإيميل»."))
        cfg = {"SMTP_FROM": "n@example.com"}; self.m.build("u@x.co", wa.MAIL_DAILY_SUBJECT, t, cfg); self.m.build("u@x.co", wa.MAIL_ALERT_SUBJECT, a, cfg)      # يعدّي فحص الطول بالمرسِل

    def test_worker_sql_rules(self):
        for need in ("p.enabled", "p.send_hour", "Asia/Baghdad", "< 23", "p.last_sent_on", "interval '3 hours'", "u.status = 'active'", "payload->>'kind' = 'report'"): self.assertIn(need, wa.MAIL_DAILY_SQL, need)
        for need in ("IN ('stop', 'alert')", "m.mail_sent_at IS NULL", "m.mail_tries < 3", "interval '2 hours'", "p.enabled", "u.status = 'active'"): self.assertIn(need, wa.MAIL_ALERT_CLAIM_SQL, need)
        self.assertNotIn("plan_allows", wa.MAIL_DAILY_SQL + wa.MAIL_ALERT_CLAIM_SQL)                                                   # مجاني لكل الباقات
        self.assertNotIn("wa_prefs", wa.MAIL_DAILY_SQL + wa.MAIL_ALERT_CLAIM_SQL)                                                      # مستقل عن واتساب


if __name__ == "__main__": unittest.main()
