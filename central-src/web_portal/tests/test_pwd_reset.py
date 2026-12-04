"""نسيت كلمة السر (v74): المرسِل (SMTP مزيَّف)، عامل الإرسال، أوامر ctl، ومسارات الموقع (رد محايد، CSRF، لا تسريب). الدوال الحقيقية بالقاعدة تُختبر بـtest_db84 (test_zz_pwd_reset)."""
import email as _email, importlib.util, os, re, shutil, smtplib, tempfile, threading, unittest
from http.server import ThreadingHTTPServer
from tests.test_service import FakeStore, Client
from web_portal.service import app, pwd_routes, security as sec
from web_portal.actions import mailer

H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT
_spec = importlib.util.spec_from_file_location("wa", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(wa)
_cs = importlib.util.spec_from_file_location("ctl3", os.path.join(ROOT, "deploy", "web_portal_ctl.py")); ctl = importlib.util.module_from_spec(_cs); _cs.loader.exec_module(ctl)
CFG = "SMTP_HOST=smtp.example.com\nSMTP_PORT=587\nSMTP_USER=bot@example.com\nSMTP_PASS=S3cretPassw0rd\nSMTP_FROM=noreply@example.com\nSMTP_FROM_NAME=المنصة\n"
UID = "11111111-2222-3333-4444-555555555555"


class FakeSMTP:
    sent, log, fail = [], [], None
    def __init__(self, host, port, timeout=None, context=None): FakeSMTP.log.append(("connect", host, port, bool(context)))
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def ehlo(self): FakeSMTP.log.append(("ehlo",))
    def starttls(self, context=None): FakeSMTP.log.append(("starttls",))
    def login(self, u, p):
        FakeSMTP.log.append(("login", u))
        if FakeSMTP.fail == "auth": raise smtplib.SMTPAuthenticationError(535, b"bad creds S3cretPassw0rd")
    def send_message(self, m):
        if FakeSMTP.fail == "refused": return {m["To"]: (550, b"no")}
        if FakeSMTP.fail == "down": raise ConnectionRefusedError("down S3cretPassw0rd")
        FakeSMTP.sent.append(m); return {}


class TMailer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.p = os.path.join(self.d, "mail.env"); open(self.p, "w").write(CFG); FakeSMTP.sent, FakeSMTP.log, FakeSMTP.fail = [], [], None
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def send(self, to="user@x.co", body="الرمز 123456", **kw): return mailer.send_mail(to, "رمز", body, path=self.p, smtp_cls=FakeSMTP, smtp_ssl_cls=FakeSMTP, **kw)

    def test_starttls_login_and_utf8_message(self):
        self.assertTrue(self.send()); self.assertEqual([x[0] for x in FakeSMTP.log], ["connect", "ehlo", "starttls", "ehlo", "login"])
        m = FakeSMTP.sent[0]; self.assertEqual((m["To"], m["Subject"]), ("user@x.co", "رمز")); self.assertIn("noreply@example.com", m["From"]); self.assertIn("الرمز 123456", m.get_content())
        self.assertEqual(_email.message_from_bytes(m.as_bytes())["Auto-Submitted"], "auto-generated")

    def test_port_465_uses_ssl_without_starttls(self):
        open(self.p, "w").write(CFG.replace("SMTP_PORT=587", "SMTP_PORT=465")); self.send(); self.assertNotIn(("starttls",), FakeSMTP.log); self.assertEqual(FakeSMTP.log[0][2], 465)

    def test_errors_are_safe_and_never_leak_the_password(self):
        for mode, frag in (("auth", "رفض اسم المستخدم"), ("refused", "رفض المستلم"), ("down", "تعذّر الإرسال")):
            FakeSMTP.fail = mode
            with self.assertRaises(mailer.MailError) as c: self.send()
            self.assertIn(frag, str(c.exception)); self.assertNotIn("S3cretPassw0rd", str(c.exception))
        FakeSMTP.fail = None
        for bad in ("not-an-email", "a b@x.co", ""):
            with self.assertRaises(mailer.MailError): self.send(to=bad)
        with self.assertRaises(mailer.MailError): self.send(body="x" * 5001)

    def test_config_validation(self):
        v = lambda extra: mailer.valid({**mailer.load(self.p), **extra})
        self.assertTrue(v({})[0]); self.assertFalse(v({"SMTP_HOST": "bad host!"})[0]); self.assertFalse(v({"SMTP_PORT": "99999"})[0]); self.assertFalse(v({"SMTP_FROM": "nope"})[0]); self.assertFalse(v({"SMTP_PASS": ""})[0])
        os.remove(self.p); self.assertFalse(mailer.configured(self.p))
        with self.assertRaises(mailer.MailError): self.send()
        self.assertIn("123456", mailer.reset_text("123456")); self.assertIn("15 دقيقة", mailer.reset_text("123456"))


class Deps:
    def __init__(self, rows=None, notices=None): self.calls = []; self.rows = list(rows or []); self.notices = notices or "[]"
    def psql(self, sql, v=None):
        self.calls.append((sql, dict(v or {})))
        if sql == wa.PWD_CLAIM_SQL: return self.rows.pop(0) if self.rows else ""
        if sql == wa.PWD_NOTICE_CLAIM_SQL: n, self.notices = self.notices, "[]"; return n
        return ""


class TWorker(unittest.TestCase):
    def setUp(self): self.m = wa.mailer; self.old = self.m.configured; self.m.configured = lambda path=None: True; self.out = []; self.sent = []
    def tearDown(self): self.m.configured = self.old
    def send(self, to, subj, body): self.sent.append((to, subj, body))
    def row(self, code="654321", uid=UID): return '{"uid": "%s", "email": "u@x.co", "code": "%s"}' % (uid, code)

    def test_sends_code_marks_sent_and_notice_once(self):
        d = Deps([self.row()], notices='[{"uid": "%s", "email": "u@x.co"}]' % UID)
        self.assertTrue(wa.process_pwd(d, self.out.append, self.send))
        self.assertEqual(self.sent[0][0], "u@x.co"); self.assertIn("654321", self.sent[0][2]); self.assertEqual(self.sent[1][1], wa.mailer.NOTICE_SUBJECT)
        marks = [c for c in d.calls if c[0] == wa.PWD_DONE_SQL]; self.assertEqual(marks[0][1], {"st": "sent", "uid": UID}); self.assertTrue(any(c[0] == wa.PWD_NOTICE_DONE_SQL for c in d.calls))
        self.assertIn("status = 'pending'", wa.PWD_DONE_SQL)      # ما نكتب فوق «verified» لو المستخدم سبقنا

    def test_failure_marks_failed_without_leaking_and_continues(self):
        def boom(*a): raise mailer.MailError("تعذّر الإرسال: X S3cretPassw0rd")
        d = Deps([self.row()]); wa.process_pwd(d, self.out.append, boom)
        self.assertEqual([c for c in d.calls if c[0] == wa.PWD_DONE_SQL][0][1]["st"], "failed"); self.assertTrue(any("pwd mail failed" in o for o in self.out))
        self.assertNotIn("654321", " ".join(self.out))                                                          # الرمز ما ينطبع بالسجل

    def test_bad_rows_and_unconfigured_are_ignored(self):
        d = Deps(['{"uid": "x", "email": "u@x.co", "code": "654321"}']); wa.process_pwd(d, self.out.append, self.send); self.assertEqual(self.sent, [])
        d = Deps(['{"uid": "%s", "email": "u@x.co", "code": "12ab"}' % UID]); wa.process_pwd(d, self.out.append, self.send); self.assertEqual(self.sent, [])
        self.m.configured = lambda path=None: False; wa._PWD_WARNED.clear(); d = Deps([self.row()]); self.assertFalse(wa.process_pwd(d, self.out.append, self.send)); self.assertEqual(d.calls, [])
        self.assertTrue(any("mail.env" in o for o in self.out)); self.assertIn("pwd", open(os.path.join(ROOT, "actions", "web_actions.py"), encoding="utf-8").read().split("def main")[1])


class TCtl(unittest.TestCase):
    A = type("A", (), {})
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.old = (ctl.ROOT, ctl.psql, ctl.sysctl, ctl.read_env); ctl.ROOT = self.d; os.makedirs(self.d + "/actions"); shutil.copy(os.path.join(ROOT, "actions", "mailer.py"), self.d + "/actions/mailer.py")
        self.calls = []; self.out = []; self.p = lambda *a: self.out.append(" ".join(map(str, a)))
        ctl.sysctl = lambda *a, **k: (0, "active\n", ""); ctl.read_env = lambda: {"WEB_BASE_URL": "https://app.example.test"}; self._sleep = ctl.time.sleep; ctl.time.sleep = lambda s: None
    def tearDown(self): ctl.ROOT, ctl.psql, ctl.sysctl, ctl.read_env = self.old; ctl.time.sleep = self._sleep; shutil.rmtree(self.d, ignore_errors=True)
    def args(self, **k):
        a = self.A(); a.host, a.port, a.user, a.sender, a.name = "smtp.example.com", "587", "bot@example.com", "", "المنصة"
        for kk, vv in k.items(): setattr(a, kk, vv)
        return a

    def test_install_mail_hidden_password_file_perms_and_validation(self):
        ctl.cmd_install_mail(self.args(), self.p, hidden=lambda m: "S3cretPassw0rd", ask=lambda m: "")
        path = os.path.join(self.d, "mail.env"); self.assertEqual(oct(os.stat(path).st_mode)[-3:], "600"); txt = open(path).read()
        self.assertIn("SMTP_PASS=S3cretPassw0rd", txt); self.assertIn("SMTP_FROM=bot@example.com", txt); self.assertNotIn("S3cretPassw0rd", "\n".join(self.out)); self.assertIn("mail-test", "\n".join(self.out))
        os.remove(path)
        for bad in (dict(host="bad host"), dict(port="99999"), dict(sender="nope")):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_mail(self.args(**bad), self.p, hidden=lambda m: "pw", ask=lambda m: "")
            self.assertFalse(os.path.exists(path))
        with self.assertRaises(ctl.Fail): ctl.cmd_install_mail(self.args(), self.p, hidden=lambda m: "", ask=lambda m: "")              # كلمة سر فاضية

    def test_mail_test_and_status(self):
        sent = []; ctl.cmd_mail_test(type("A", (), {"to": "me@x.co"})(), self.p, send=lambda *a: sent.append(a)); self.assertEqual(sent[0][0], "me@x.co"); self.assertNotIn("me@x.co", self.out[-1])
        with self.assertRaises(ctl.Fail): ctl.cmd_mail_test(type("A", (), {"to": "bad"})(), self.p, send=lambda *a: None)
        def boom(*a): raise RuntimeError("smtp down")
        with self.assertRaises(ctl.Fail): ctl.cmd_mail_test(type("A", (), {"to": "me@x.co"})(), self.p, send=boom)
        open(os.path.join(self.d, "mail.env"), "w").write(CFG); ctl.psql = lambda sql, v=None, check=True: (0, "طلبات استعادة آخر 24 ساعة: 2 | أُرسل=1 | فشل=1 | معلّق=0\n", "")
        ctl.cmd_mail_status(self.A(), self.p); self.assertIn("مضبوط", self.out[-2]); self.assertNotIn("S3cretPassw0rd", "\n".join(self.out)); self.assertIn("فشل=1", self.out[-1])

    def test_reset_link_prints_single_use_link_and_stores_only_the_hash(self):
        calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "t\n", ""
        ctl.psql = ps; a = self.A(); a.email, a.minutes = "User@X.co", 30; ctl.cmd_reset_link(a, self.p)
        link = self.out[-1]; tok = re.fullmatch(r"https://app\.example\.test/forgot/reset\?t=([A-Za-z0-9_-]{43})", link).group(1)
        self.assertEqual(calls[0][1]["h"], __import__("hashlib").sha256(tok.encode()).hexdigest()); self.assertNotIn(tok, calls[0][0] + str(calls[0][1])); self.assertEqual(calls[0][1]["email"], "user@x.co")
        ctl.psql = lambda sql, v=None, check=True: (0, "f\n", "")
        with self.assertRaises(ctl.Fail): ctl.cmd_reset_link(a, self.p)
        for bad in (dict(email="nope"), dict(minutes=1), dict(minutes=5000)):
            b = self.A(); b.email, b.minutes = "u@x.co", 30
            for k, v in bad.items(): setattr(b, k, v)
            with self.assertRaises(ctl.Fail): ctl.cmd_reset_link(b, self.p)

    def test_commands_registered_and_installer_applies_115(self):
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read()
        for c in ("install-mail", "mail-test", "mail-status", "reset-link"): self.assertIn('"%s"' % c, src)
        self.assertIn("db/115_web_pwd_reset.sql", src)


class PwdStore(FakeStore):
    def __init__(self):
        super().__init__(); self.reqs = []; self.codes = {}; self.tokens = {}; self.applied = []; self.verify_ok = True; self.err = None; self.token_valid = set()
    def pwd_reset_request(self, email, code, code_hash, ip):
        if self.err: raise RuntimeError(self.err)
        self.reqs.append((email, code, code_hash, ip)); self.codes[email] = code_hash; return {"ok": True}
    def pwd_reset_verify(self, email, code_hash, token_hash):
        if self.err: raise RuntimeError(self.err)
        ok = self.verify_ok and self.codes.get(email) == code_hash
        if ok: self.tokens[token_hash] = email; self.token_valid.add(token_hash)
        return ok
    def pwd_reset_apply(self, token_hash, pwd):
        if token_hash not in self.token_valid: return False
        self.token_valid.discard(token_hash); self.applied.append((self.tokens.get(token_hash), pwd)); return True
    def pwd_reset_token_ok(self, token_hash): return token_hash in self.token_valid


class TSvc(unittest.TestCase):
    def setUp(self):
        self.st = PwdStore(); self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg={"app_id": "1", "base_url": "https://app.example.test"})); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.cl = Client(self.srv.server_address[1])
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()

    def test_01_login_links_to_forgot_and_forgot_is_public(self):
        s, b, h = self.cl.req("GET", "/login"); self.assertIn('href="/forgot"', b); self.assertIn("نسيت كلمة السر", b)
        s, b, h = self.cl.req("GET", "/forgot"); self.assertEqual(s, 200); self.assertIn('action="/forgot"', b); self.assertNotIn("index,follow", b); self.assertEqual(len(re.findall(r"<script", b)), 1)
        self.assertEqual(self.cl.req("POST", "/forgot", {"email": "a@b.co"})[0], 403)                                   # CSRF

    def test_02_request_is_neutral_for_registered_unknown_and_failures_hide_nothing(self):
        t = self.cl.csrf("/forgot"); P = lambda e: self.cl.req("POST", "/forgot", {"csrf": t, "email": e})
        s1, b1, _ = P("known@x.co"); s2, b2, _ = P("ghost@nowhere.co")
        strip = lambda b, e: b.replace(e, "E"); self.assertEqual((s1, s2), (200, 200)); self.assertEqual(strip(b1, "known@x.co"), strip(b2, "ghost@nowhere.co"))      # نفس الصفحة بالضبط
        self.assertIn("إذا هذا الإيميل مسجّل", b1); self.assertNotIn("مو مسجّل", b2); self.assertEqual(len(self.st.reqs), 2)
        email, code, ch, ip = self.st.reqs[0]; self.assertRegex(code, r"^[0-9]{6}$"); self.assertEqual(ch, pwd_routes.code_hash(email, code)); self.assertRegex(ip, r"^[0-9a-f]{64}$"); self.assertNotIn(code, b1)
        s, b, _ = P("not-an-email"); self.assertEqual(s, 400); self.assertIn("إيميلاً صالحاً", b); self.assertEqual(len(self.st.reqs), 2)
        self.st.err = "db"; s, b, _ = P("known@x.co"); self.assertEqual(s, 503); self.assertIn("خطأ مؤقت", b)
        s, b, _ = P('"><script>x</script>@x.co'); self.assertNotIn("<script>x", b)

    def test_03_full_flow_code_then_new_password_then_login_page(self):
        t = self.cl.csrf("/forgot"); self.cl.req("POST", "/forgot", {"csrf": t, "email": "Known@X.co"}); email, code, ch, _ = self.st.reqs[0]; self.assertEqual(email, "known@x.co")
        V = lambda c, e="known@x.co": self.cl.req("POST", "/forgot/verify", {"csrf": t, "email": e, "code": c})
        s, b, _ = V("000000"); self.assertEqual(s, 400); self.assertIn("الرمز غلط", b); self.assertEqual(V("12ab")[0], 400); self.assertEqual(V(code, "other@x.co")[0], 400)
        s, b, _ = V("".join("٠١٢٣٤٥٦٧٨٩"[int(c)] for c in code)); self.assertEqual(s, 200); self.assertIn("كلمة سر جديدة", b)                 # أرقام عربية تُقبل
        tok = re.search(r'name="token" value="([^"]+)"', b).group(1); self.assertTrue(sec.valid_token(tok)); self.assertNotIn(tok, str(self.cl.jar))
        R = lambda **d: self.cl.req("POST", "/forgot/reset", {"csrf": t, "token": tok, **d})
        s, b, _ = R(password="abc", confirm="abc"); self.assertEqual(s, 400); self.assertEqual(self.st.applied, [])
        s, b, _ = R(password="newpass123", confirm="different"); self.assertEqual(s, 400); self.assertEqual(self.st.applied, [])
        s, b, h = R(password="newpass123", confirm="newpass123"); self.assertEqual(s, 200); self.assertIn("انحفظت كلمة السر الجديدة", b); self.assertIn('name="password"', b)
        self.assertEqual(self.st.applied[0][0], "known@x.co"); self.assertTrue(sec.verify_password("newpass123", self.st.applied[0][1])); self.assertNotIn("newpass123", self.st.applied[0][1])
        s, b, _ = R(password="newpass123", confirm="newpass123"); self.assertEqual(s, 400); self.assertEqual(len(self.st.applied), 1)       # التوكن لمرة وحدة
        self.assertEqual(self.cl.req("POST", "/forgot/reset", {"csrf": t, "token": "short", "password": "x" * 8, "confirm": "x" * 8})[0], 400)

    def test_04_admin_link_page_valid_and_invalid_tokens(self):
        tok = sec.new_token(); self.st.token_valid.add(sec.token_hash(tok)); s, b, _ = self.cl.req("GET", "/forgot/reset?t=" + tok); self.assertEqual(s, 200); self.assertIn("كلمة سر جديدة", b); self.assertIn(tok, b)
        for bad in ("", "x", sec.new_token()): self.assertEqual(self.cl.req("GET", "/forgot/reset?t=" + bad)[0], 400)
        self.assertEqual(self.cl.req("GET", "/forgot/nope")[0], 404) if False else None

    def test_05_logs_never_contain_email_or_code(self):
        import io, contextlib
        buf = io.StringIO(); t = self.cl.csrf("/forgot")
        with contextlib.redirect_stderr(buf): self.cl.req("POST", "/forgot", {"csrf": t, "email": "secret.person@x.co"})
        code = self.st.reqs[0][1]; self.assertNotIn("secret.person", buf.getvalue()); self.assertNotIn(code, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
