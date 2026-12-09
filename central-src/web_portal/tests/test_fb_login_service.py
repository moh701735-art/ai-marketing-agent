import os, re, sys, threading, unittest, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from http.server import ThreadingHTTPServer
from web_portal.service import app, pages, security as sec
from web_portal.tests.test_service import FakeStore, Client

BASE = {"app_id": "7688235455380193301", "base_url": "https://app.example.test"}
ON = {**BASE, "meta_app_id": "1960985577901430", "fb_login_redirect": "https://app.example.test/auth/facebook/callback"}
CODE = "AQDcodeSECRETvalue1234567890"


class FS(FakeStore):
    def fb_auth_begin(self, th, code, ip):
        self._chk(); self.fb = getattr(self, "fb", {})
        if getattr(self, "fb_err", None): raise RuntimeError(self.fb_err)
        self.fb[th] = {"code": code, "ip": ip, "state": None}
    def signup_state(self, th):
        fb = getattr(self, "fb", {})
        return fb[th]["state"] if th in fb and fb[th]["state"] else super().signup_state(th)


class T(unittest.TestCase):
    def srv(self, cfg):
        self.st = FS(); self.s = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=cfg)); self.s.daemon_threads = True
        threading.Thread(target=self.s.serve_forever, daemon=True).start(); self.cl = Client(self.s.server_address[1]); return self
    def tearDown(self):
        if hasattr(self, "s"): self.s.shutdown(); self.s.server_close()
        pages.FB_LOGIN_ON = False

    def test_off_by_default_no_button_and_route_is_503(self):
        self.srv(BASE)
        for p in ("/login", "/signup", "/"): self.assertNotIn("/auth/facebook", self.cl.req("GET", p)[1], p)
        s, b, _ = self.cl.req("GET", "/auth/facebook"); self.assertEqual(s, 503); self.assertIn("غير مفعّل", b)
        self.assertEqual(self.cl.req("GET", "/auth/facebook/callback?code=%s&state=x" % CODE)[0], 503)

    def test_enabled_buttons_on_login_signup_welcome_and_start_redirect(self):
        self.srv(ON)
        for p in ("/login", "/signup", "/"): s, b, _ = self.cl.req("GET", p); self.assertEqual(s, 200, p); self.assertIn('href="/auth/facebook"', b, p); self.assertIn("المتابعة بفيسبوك", b); self.assertIn('width="26" height="26"', b)      # الأيقونة بحجم ثابت (ما تتمدد)
        s, b, h = self.cl.req("GET", "/auth/facebook"); self.assertEqual(s, 302)
        u = urllib.parse.urlsplit(h["location"]); q = urllib.parse.parse_qs(u.query)
        self.assertEqual((u.netloc, u.path), ("www.facebook.com", "/v21.0/dialog/oauth")); self.assertEqual(q["client_id"], [ON["meta_app_id"]]); self.assertEqual(q["redirect_uri"], [ON["fb_login_redirect"]]); self.assertEqual(q["scope"], ["public_profile,email"]); self.assertEqual(q["response_type"], ["code"])
        self.assertEqual(self.cl.jar["fbs"], q["state"][0]); self.assertTrue(sec.valid_state(q["state"][0]))
        self.assertNotIn("ads_management", h["location"])      # دخول فقط، بلا صلاحيات إعلانات

    def start(self):
        s, b, h = self.cl.req("GET", "/auth/facebook"); return urllib.parse.parse_qs(urllib.parse.urlsplit(h["location"]).query)["state"][0]

    def test_callback_stores_code_then_waits_then_logs_in(self):
        self.srv(ON); state = self.start()
        s, b, h = self.cl.req("GET", "/auth/facebook/callback?code=%s&state=%s" % (CODE, state), headers={"X-Forwarded-For": "1.2.3.4"}); self.assertEqual((s, h["location"]), (302, "/signup/wait")); self.assertIn("sg", self.cl.jar); self.assertNotIn("fbs", self.cl.jar)
        (th, rec), = self.st.fb.items(); self.assertEqual(th, sec.token_hash(self.cl.jar["sg"])); self.assertEqual((rec["code"], rec["ip"]), (CODE, sec.ip_hash("1.2.3.4")))
        self.st.signups = {th: {"status": "pending", "user_id": None}}; s, b, _ = self.cl.req("GET", "/signup/wait"); self.assertEqual(s, 200); self.assertIn("جاري تجهيز", b)
        self.st.add_user("fb@x.co", sec.hash_password("abc123x")); self.st.fb[th]["state"] = {"status": "done", "user_id": "u-fb@x.co"}
        s, b, h = self.cl.req("GET", "/signup/wait"); self.assertEqual((s, h["location"]), (302, "/")); self.assertIn("sid", self.cl.jar); self.assertEqual(self.cl.req("GET", "/")[0], 200)

    def test_state_mismatch_missing_cookie_denied_and_bad_code_never_store(self):
        self.srv(ON); state = self.start()
        for q in ("code=%s&state=%s" % (CODE, "x" * 70), "code=%s" % CODE, "state=%s" % state, "code=%%3Cscript%%3E&state=%s" % state, "error=access_denied&state=%s" % state):
            s, b, _ = self.cl.req("GET", "/auth/facebook/callback?" + q); self.assertEqual(s, 400, q); self.assertNotIn("<script>", b)
        c2 = Client(self.s.server_address[1]); s, _, _ = c2.req("GET", "/auth/facebook/callback?code=%s&state=%s" % (CODE, state)); self.assertEqual(s, 400)      # بلا كوكي state = رفض
        self.assertFalse(getattr(self.st, "fb", {}))

    def test_rate_limit_and_db_down_are_mapped_without_leaking(self):
        self.srv(ON); state = self.start(); self.st.fb_err = "signup_rate_limited"
        s, b, _ = self.cl.req("GET", "/auth/facebook/callback?code=%s&state=%s" % (CODE, state)); self.assertEqual(s, 429); self.assertNotIn(CODE, b)
        state = self.start(); self.st.fb_err = "boom"; s, b, _ = self.cl.req("GET", "/auth/facebook/callback?code=%s&state=%s" % (CODE, state)); self.assertEqual(s, 503); self.assertNotIn("boom", b)

    def test_failed_reason_is_shown_in_arabic_and_unknown_is_generic(self):
        self.srv(ON); state = self.start(); self.cl.req("GET", "/auth/facebook/callback?code=%s&state=%s" % (CODE, state)); th = sec.token_hash(self.cl.jar["sg"])
        self.st.fb[th]["state"] = {"status": "failed", "msg": "no_email"}; s, b, _ = self.cl.req("GET", "/signup/wait"); self.assertEqual(s, 200); self.assertIn("ما رجّع إيميل", b)
        self.st.fb[th]["state"] = {"status": "failed", "msg": "<b>x</b>"}; self.cl.jar["sg"] = self.cl.jar.get("sg", "") or "x"
        s, b, _ = self.cl.req("GET", "/signup/wait"); self.assertNotIn("<b>x</b>", b)

    def test_requires_valid_meta_id_and_https_redirect(self):
        self.srv({**ON, "meta_app_id": "abc"}); self.assertNotIn("/auth/facebook", self.cl.req("GET", "/login")[1]); self.assertEqual(self.cl.req("GET", "/auth/facebook")[0], 503)
        self.s.shutdown(); self.srv({**ON, "fb_login_redirect": "http://app.example.test/x"}); self.assertNotIn("/auth/facebook", self.cl.req("GET", "/login")[1])

if __name__ == "__main__": unittest.main()
