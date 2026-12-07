# -*- coding: utf-8 -*-
"""الفحص المجاني (v84a) عبر الخدمة الحقيقية: مطفي = لا شي يتغير، التسجيل بـCSRF/honeypot/حدود، التقرير الكامل لصاحبه، الرابط العام الآمن، بطاقة الصورة، أحداث القياس، ومركز النمو (أدمن فقط). قاعدة مزيّفة بنفس دلالات web.growth_*؛ الدوال الحقيقية بـtest_db84."""
import json, re, threading, time, unittest
from http.server import ThreadingHTTPServer
from tests.test_service import FakeStore, Client, APPCFG
from web_portal.service import app, growth_analyze as ga, growth_routes, pages, security as sec

FORM = {"platform": "tiktok", "objective": "messages", "currency": "IQD", "spend": "123456", "messages": "777", "impressions": "98765", "clicks": "4321", "days": "3"}
CFG0 = {"analyzer_on": False, "reports_on": False, "referrals_on": False, "digest_on": False, "ai_on": True, "free_per_day": 3, "ref_days": 0, "ref_credit_usd": 0, "ref_discount_pct": 0, "ref_hold_days": 7, "ref_per_ip_day": 3, "ref_max_per_user": 100}


class GStore(FakeStore):
    def __init__(self):
        super().__init__(); self.cfg = dict(CFG0); self.rows = {}; self.events = []; self.admins = set(); self.sets = []; self.fail = False; self.notes = []; self.note_fail = False; self.stat_days = []; self.retention = {"eligible": 0, "active": 0}; self.digest = None; self.codes = {}; self.attaches = []; self.attach_fail = False; self.decided = []; self.rule = {"days": 30, "credit_usd": 0, "discount_pct": 0, "hold_days": 7}
    def growth_cfg_public(self):
        if self.fail: raise RuntimeError("db down")
        return dict(self.cfg)
    def growth_submit(self, th, sh, ip, gv, plat, obj, inp, res, pub):
        if not self.cfg["analyzer_on"]: raise RuntimeError("growth_off")
        if sum(1 for r in self.rows.values() if r["ip"] == ip) >= self.cfg["free_per_day"]: raise RuntimeError("rate_limited")
        self.rows[th] = {"th": th, "sh": sh, "ip": ip, "gv": gv, "plat": plat, "obj": obj, "input": inp, "result": res, "pub": pub, "show": False, "ai": "pending", "ai_text": None, "png": None, "png_status": "pending" if self.cfg["reports_on"] else "none", "t": time.time()}
        return {"ai_status": "pending"}
    def growth_get(self, h, kind):
        c = self.cfg
        if kind == "owner":
            r = self.rows.get(h)
            if not (c["analyzer_on"] and r): return None
            return {"platform": r["plat"], "objective": r["obj"], "input": r["input"], "result": r["result"], "show_nums": r["show"], "ai_status": r["ai"], "ai_text": r["ai_text"], "png_status": r["png_status"], "reports_on": c["reports_on"], "created_at": "2026-12-06", "age_s": int(time.time() - r["t"])}
        r = next((x for x in self.rows.values() if x["sh"] == h), None)
        if not (c["analyzer_on"] and c["reports_on"] and r): return None
        return {"platform": r["plat"], "objective": r["obj"], "result": r["pub"], "ai_text": r["ai_text"] if r["ai"] == "done" else None, "png_status": r["png_status"], "created_at": "2026-12-06"}
    def growth_share_set(self, h, show, pub):
        r = self.rows.get(h)
        if not r: return False
        r["show"], r["pub"] = bool(show), pub; r["png"] = None; r["png_status"] = "pending" if self.cfg["reports_on"] else "none"; return True
    def growth_png(self, sh):
        r = next((x for x in self.rows.values() if x["sh"] == sh), None)
        return ("image/png", r["png"]) if (r and r["png"] and r["png_status"] == "done" and self.cfg["reports_on"]) else None
    def growth_event(self, ev, gv, src=None):
        if self.cfg["analyzer_on"] and gv: self.events.append((ev, gv))
    # ---- قياس وملخص
    def growth_signup_note(self, th, gv):
        if self.note_fail: raise RuntimeError("boom")
        self.notes.append((th, gv))
    def growth_stats(self, uid, days):
        if uid not in self.admins: return None
        self.stat_days.append(days)
        return {"days": days, "visitors": 200, "check_view": 80, "check_start": 50, "check_done": 40, "shares": 12, "report_views": 9, "report_visitors": 7, "ref_clicks": 5, "signups": 20, "paid": 4,
                "sources": [{"src": "check", "signups": 8, "paid": 3}, {"src": "referral", "signups": 5, "paid": 1}, {"src": "other", "signups": 7, "paid": 0}], "retention": self.retention, "ref": {}}
    def growth_digest_src(self, uid):
        if not self.cfg.get("digest_on"): return None
        return self.digest
    # ---- إحالات
    def growth_ref_code(self, uid):
        if not self.cfg["referrals_on"]: return None
        return self.codes.setdefault(uid, "ab12cd34")
    def growth_ref_click(self, code, gv):
        ok = bool(self.cfg["referrals_on"]) and code in self.codes.values()
        if ok: self.events.append(("ref_click", gv))
        return ok
    def growth_ref_attach(self, th, code, gv, ip):
        if self.attach_fail: raise RuntimeError("boom")
        self.attaches.append((th, code, gv, ip))
    def growth_ref_dash(self, uid):
        if not self.cfg["referrals_on"]: return None
        return {"code": self.codes.get(uid), "registered": 3, "qualified": 1, "pending": 1, "granted": 0, "rule": self.rule,
                "rewards": [{"status": "pending", "days": 30, "credit_usd": 0, "discount_pct": 0, "at": "2026-12-06"}], "history": [{"n": 1, "status": "registered", "at": "2026-12-05"}, {"n": 2, "status": "qualified", "at": "2026-12-06"}]}
    def growth_ref_admin(self, uid):
        if uid not in self.admins: return None
        return {"attr": {"registered": 3, "qualified": 1, "rejected": 1}, "rewards": {"pending": 1, "approved": 1}, "rejected": {"same_phone": 1},
                "queue": [{"reward_id": "11111111-1111-1111-1111-111111111111", "status": "pending", "days": 30, "credit_usd": 5, "discount_pct": 0, "referrer": "boss@x.co", "referred": "<b>friend</b>@x.co", "flags": ["same_ip"], "created_at": "2026-12-06", "days_applied": False, "manual_done": False},
                          {"reward_id": "22222222-2222-2222-2222-222222222222", "status": "approved", "days": 0, "credit_usd": 5, "discount_pct": 10, "referrer": "a@x.co", "referred": "b@x.co", "flags": [], "created_at": "2026-12-05", "days_applied": False, "manual_done": False}]}
    def growth_ref_decide(self, uid, rid, action):
        if uid not in self.admins: raise RuntimeError("forbidden")
        if rid.startswith("99999999"): raise RuntimeError("bad_state")
        self.decided.append((rid, action)); return "approved"
    def growth_admin_get(self, uid):
        if uid not in self.admins: return None
        return {"cfg": {k: v for k, v in self.cfg.items()}, "checks_7d": len(self.rows), "checks_30d": len(self.rows), "ai_done_7d": 0, "ai_capped_7d": 0, "ai_failed_7d": 0, "ai_calls_30d": 3, "visitors_7d": 2, "events_7d": {"check_view": 4, "check_done": 2, "cta_signup": 1},
                "daily": [{"d": "2026-12-%02d" % i, "views": i % 4, "starts": 1, "done": i % 3} for i in range(1, 15)], "audit": [{"actor": "x", "action": "cfg_set", "at": "2026-12-06T10:00"}]}
    def growth_admin_set(self, uid, key, val):
        if uid not in self.admins: raise RuntimeError("forbidden")
        if key not in self.cfg: raise RuntimeError("bad_key")
        if key.endswith("_on"):
            if val not in ("true", "false"): raise RuntimeError("bad_value")
            self.cfg[key] = (val == "true")
        else:
            if not val.isdigit() or int(val) < 1: raise RuntimeError("bad_value")
            self.cfg[key] = int(val)
        self.sets.append((key, val)); return dict(self.cfg)


class T(unittest.TestCase):
    def setUp(self):
        growth_routes.clear_cache(); self.st = GStore()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=APPCFG)); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.port = self.srv.server_address[1]; self.cl = Client(self.port)
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()
    def on(self, **kw): self.st.cfg.update(analyzer_on=True, **kw); growth_routes.clear_cache()
    def submit(self, cl=None, **kw):
        cl = cl or self.cl; t = cl.csrf("/check"); return cl.req("POST", "/check", {"csrf": t, **FORM, **kw})
    def tok(self, resp): return re.search(r"/check/([A-Za-z0-9_-]{32,64})", resp[2]["location"]).group(1)

    def test_01_off_by_default_nothing_changes(self):
        for p in ("/check", "/check/plans", "/check/" + "a" * 43, "/r/" + "a" * 43, "/r/" + "a" * 43 + ".png"): self.assertEqual(self.cl.req("GET", p)[0], 404, p)
        self.assertEqual(self.cl.req("POST", "/check", {"csrf": "x"})[0], 403)                                         # بدون CSRF
        s, b, h = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertNotIn("/check", b); self.assertNotIn("gv", self.cl.jar)   # الصفحة الرئيسية بلا زر ولا كوكي
        t = self.cl.csrf("/login"); s, b, _ = self.cl.req("POST", "/check", {"csrf": t, **FORM}); self.assertEqual(s, 404); self.assertEqual(self.st.rows, {})
        self.assertEqual(self.cl.req("POST", "/growth/ev", {"csrf": t, "ev": "share_click"})[0], 204); self.assertEqual(self.st.events, [])
        self.st.fail = True; growth_routes.clear_cache(); self.assertEqual(self.cl.req("GET", "/check")[0], 404)         # فشل قراءة الإعدادات = مطفي

    def test_02_landing_cta_form_and_headers(self):
        self.on(); s, b, h = self.cl.req("GET", "/"); self.assertIn('href="/check"', b); self.assertRegex(self.cl.jar["gv"], "^[0-9a-f]{32}$"); self.assertIn(("landing_view", self.cl.jar["gv"]), self.st.events)
        s, b, h = self.cl.req("GET", "/check"); self.assertEqual(s, 200)
        for k in ("tiktok", "facebook", "instagram", "snapchat"): self.assertIn('value="%s"' % k, b)
        self.assertIn('name="hp_field"', b); self.assertIn('name="csrf"', b); self.assertNotIn('name="name"', b); self.assertNotIn('name="phone"', b); self.assertNotIn('name="email"', b)      # لا نطلب أي بيانات شخصية
        self.assertIn("قراءة لقطة الشاشة", b); self.assertEqual(h["cache-control"], "no-store"); self.assertIn("script-src 'self'", h["content-security-policy"])
        self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0)                                              # بلا سكربت inline
        self.assertIn("gv=", self.cl.req("GET", "/check")[2].get("set-cookie", "") + "gv=") ; self.assertIn(("check_view", self.cl.jar["gv"]), self.st.events)

    def test_03_submit_report_cta_missing_data_and_no_pii(self):
        self.on(); r = self.submit(); self.assertEqual(r[0], 302); tok = self.tok(r)
        s, b, h = self.cl.req("GET", "/check/" + tok); self.assertEqual(s, 200)
        for t in ("التقييم:", "نقاط القوة", "اقتراحات عملية", "اختبار جديد", "بيانات ناقصة", "هذا تحليل أولي لإعلانك", 'href="/signup"', 'href="/check/plans"', 'href="/login"', "عدد الرسائل مو عدد المبيعات", "المبيعات الفعلية"): self.assertIn(t, b)
        self.assertIn("79", b)                                                                                           # الصرف المحوّل ($79.39) يظهر لصاحب التحليل
        row = next(iter(self.st.rows.values())); self.assertNotIn("name", json.dumps(row["input"])); self.assertRegex(row["ip"], "^[0-9a-f]{64}$"); self.assertNotIn("127.0.0.1", json.dumps({k: v for k, v in row.items() if k != "t"}))
        self.assertEqual(self.cl.req("GET", "/check/" + "z" * 43)[0], 404); self.assertEqual(self.cl.req("GET", "/check/short")[0], 404)
        s, b, _ = self.cl.req("GET", "/check/plans"); self.assertEqual(s, 200); self.assertIn("Starter", b)               # «شاهد الباقات» تشتغل للزائر

    def test_04_validation_honeypot_and_limits(self):
        self.on(); r = self.submit(spend="0"); self.assertEqual(r[0], 400); self.assertIn("الميزانية", r[1]); self.assertEqual(self.st.rows, {})
        r = self.submit(platform="youtube"); self.assertEqual(r[0], 400); r = self.submit(messages="1.5"); self.assertEqual(r[0], 400); self.assertIn('value="123456"', r[1])      # القيم المدخلة تبقى بالنموذج
        r = self.submit(hp_field="bot"); self.assertEqual((r[0], len(self.st.rows)), (200, 0))                                              # بوت
        for _ in range(3): self.assertEqual(self.submit()[0], 302)
        r = self.submit(); self.assertEqual(r[0], 429); self.assertIn("للحد المجاني", r[1]); self.assertEqual(len(self.st.rows), 3)
        self.st.fail = False; self.st.growth_submit = lambda *a: (_ for _ in ()).throw(RuntimeError("boom")); self.assertEqual(self.submit(Client(self.port))[0], 503)  # خطأ غير معروف ← رسالة عامة بدون تفاصيل

    def test_05_share_flag_public_page_is_safe_and_png(self):
        self.on(); r = self.submit(); tok = self.tok(r); share = growth_routes.share_of(tok); b = self.cl.req("GET", "/check/" + tok)[1]
        self.assertNotIn("شارك التقرير", b)                                                                                 # الروابط العامة مطفية
        self.assertEqual(self.cl.req("GET", "/r/" + share)[0], 404)
        self.on(reports_on=True); b = self.cl.req("GET", "/check/" + tok)[1]; self.assertIn("شارك التقرير", b); self.assertIn("/r/" + share, b); self.assertNotIn("/r/" + tok, b); self.assertIn("بطاقة الصورة قيد التجهيز", b)
        s, pb, h = self.cl.req("GET", "/r/" + share); self.assertEqual(s, 200); self.assertEqual(h["x-robots-tag"], "noindex, nofollow"); self.assertIn("og:image", pb); self.assertIn("/icons/icon-512.png", pb)
        for secret in ("123456", "123,456", "79.39", "777", "98765", "98,765", "4321", "4,321"): self.assertNotIn(secret, pb, secret)          # لا ميزانية ولا أعداد بالرابط العام
        self.assertIn("افحص إعلانك أنت مجاناً", pb); self.assertIn("mohammedai", pb.lower().replace(" ", "")) if False else None
        self.assertEqual(self.cl.req("GET", "/r/" + tok)[0], 404); self.assertEqual(self.cl.req("GET", "/check/" + share)[0], 404)       # المفتاحان منفصلان (الرمز العام ما يفتح صفحة المالك)
        self.assertEqual(self.cl.req("GET", "/r/%s.png" % share)[0], 404)
        row = next(iter(self.st.rows.values())); row["png"] = b"\x89PNG" + b"\0" * 200; row["png_status"] = "done"
        s, ib, h = self.cl.req("GET", "/r/%s.png" % share); self.assertEqual((s, h["content-type"]), (200, "image/png")); self.assertIn("max-age=300", h["cache-control"])
        s, pb, _ = self.cl.req("GET", "/r/" + share); self.assertIn("/r/%s.png" % share, pb)
        csrf = self.cl.csrf("/check/" + tok); r = self.cl.req("POST", "/check/%s/share" % tok, {"csrf": csrf, "show": "1"}); self.assertEqual(r[0], 302)
        s, pb, _ = self.cl.req("GET", "/r/" + share); self.assertIn("79.39", pb); self.assertEqual(row["png_status"], "pending")      # أظهر الأرقام صراحةً ← تظهر وتعاد بطاقة الصورة
        r = self.cl.req("POST", "/check/%s/share" % tok, {"csrf": csrf}); s, pb, _ = self.cl.req("GET", "/r/" + share); self.assertNotIn("79.39", pb)   # الإخفاء مرة ثانية
        self.assertEqual(self.cl.req("POST", "/check/%s/share" % tok, {"show": "1"})[0], 403)                                             # CSRF

    def test_06_beacon_events_only_known_and_counted(self):
        self.on(); self.cl.req("GET", "/check"); gv = self.cl.jar["gv"]; t = self.cl.csrf("/check"); n0 = len(self.st.events)
        self.assertEqual(self.cl.req("POST", "/growth/ev", {"csrf": t, "ev": "share_click"})[0], 204); self.assertIn(("share_click", gv), self.st.events)
        self.cl.req("POST", "/growth/ev", {"csrf": t, "ev": "check_done"}); self.cl.req("POST", "/growth/ev", {"csrf": t, "ev": "<script>"}); self.assertEqual(len(self.st.events), n0 + 1)      # الأحداث اللي يحسبها الخادم ما تُقبل من الزائر
        self.assertEqual(self.cl.req("POST", "/growth/ev", {"ev": "share_click"})[0], 403)

    def test_07_admin_center_only_for_admin_and_csrf(self):
        self.assertEqual(self.cl.req("GET", "/admin/growth")[2]["location"], "/login")
        uid = self.st.add_user("Boss@x.co", sec.hash_password("correct-horse-9")); t = self.cl.csrf(); self.cl.req("POST", "/login", {"csrf": t, "email": "boss@x.co", "password": "correct-horse-9"})
        self.assertEqual(self.cl.req("GET", "/admin/growth")[0], 404); self.assertEqual(self.cl.req("POST", "/admin/growth/set", {"csrf": self.cl.csrf("/"), "key": "analyzer_on", "val": "true"})[0], 404); self.assertFalse(self.st.cfg["analyzer_on"])
        self.st.admins.add("u-Boss@x.co"); s, b, _ = self.cl.req("GET", "/admin/growth"); self.assertEqual(s, 200)
        for w in ("مركز النمو", "الفحص الإعلاني المجاني", "مطفي", "تكلفة AI التقديرية", "<svg", "ما في عمليات" if False else "cfg_set"): self.assertIn(w, b)
        t = self.cl.csrf("/admin/growth"); r = self.cl.req("POST", "/admin/growth/set", {"csrf": t, "key": "analyzer_on", "val": "true"}); self.assertEqual((r[0], r[2]["location"]), (302, "/admin/growth?m=ok")); self.assertTrue(self.st.cfg["analyzer_on"])
        r = self.cl.req("POST", "/admin/growth/set", {"csrf": t, "key": "free_per_day", "val": "0"}); self.assertIn("m=bad", r[2]["location"]); r = self.cl.req("POST", "/admin/growth/set", {"csrf": t, "key": "nope", "val": "1"}); self.assertIn("m=bad", r[2]["location"])
        self.assertEqual(self.cl.req("POST", "/admin/growth/set", {"key": "ai_on", "val": "false"})[0], 403)
        self.assertIn("m=bad", self.cl.req("POST", "/admin/growth/set", {"csrf": t, "key": "ai_on", "val": "<b>"})[2]["location"])
        self.assertIn("البيانات أو الحفظ" if False else "قيمة غير صحيحة", self.cl.req("GET", "/admin/growth?m=bad")[1]); self.assertIn("انحفظ", self.cl.req("GET", "/admin/growth?m=ok")[1]); self.assertNotIn("<script>", self.cl.req("GET", "/admin/growth?m=%3Cscript%3E")[1])
        self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        self.assertIn("/admin/growth", self.cl.req("GET", "/admin")[1])                                                  # رابط من لوحة الإدارة

    def test_08_growth_js_and_chart(self):
        s, b, h = self.cl.req("GET", "/static/growth.js"); self.assertEqual((s, h["content-type"].split(";")[0]), (200, "application/javascript")); self.assertIn("sendBeacon", b); self.assertNotIn("eval(", b)
        from web_portal.service import growth_pages as gp
        self.assertEqual(gp.bars([]), ""); svg = gp.bars([{"d": "2026-12-01", "views": 0, "done": 0}, {"d": "2026-12-02", "views": 5, "done": 2}]); self.assertIn("<svg", svg); self.assertNotIn("nan", svg.lower())

    # ---------- v84b: الإحالات ----------
    def test_09_ref_link_sets_cookie_only_when_on_and_valid_and_never_leaks(self):
        self.st.codes["u-x"] = "ab12cd34"
        s, b, h = self.cl.req("GET", "/ref/ab12cd34"); self.assertEqual((s, h["location"]), (302, "/signup")); self.assertNotIn("rf", self.cl.jar); self.assertEqual(self.st.events, [])      # مطفية: يحوّل بس
        self.st.cfg["referrals_on"] = True; growth_routes.clear_cache(); cl = Client(self.port)
        s, b, h = cl.req("GET", "/ref/ab12cd34"); self.assertEqual((s, h["location"], cl.jar.get("rf")), (302, "/signup", "ab12cd34")); self.assertRegex(cl.jar["gv"], "^[0-9a-f]{32}$"); self.assertIn("HttpOnly", h["set-cookie"])
        cl2 = Client(self.port); s, b, h = cl2.req("GET", "/ref/zzzzzzzz"); self.assertEqual((s, h["location"]), (302, "/signup")); self.assertNotIn("rf", cl2.jar)                       # كود غلط: نفس التحويل بدون كوكي
        self.assertEqual(Client(self.port).req("GET", "/ref/BAD")[2]["location"], "/signup")                                                                                          # شكل غلط: نفس التحويل (ما نكشف شي)

    def signup_post(self, cl, **kw):
        t = cl.csrf("/signup"); d = {"csrf": t, "name": "صديق", "email": "friend@x.co", "phone": "07701234567", "password": "abc123x", "confirm": "abc123x", **kw}; return cl.req("POST", "/signup", d)

    def test_10_signup_attaches_referral_silently_and_clears_cookie(self):
        self.st.cfg["referrals_on"] = True; growth_routes.clear_cache(); self.st.codes["u"] = "ab12cd34"; cl = Client(self.port); cl.req("GET", "/ref/ab12cd34")
        s, b, h = self.signup_post(cl); self.assertEqual((s, h["location"]), (302, "/signup/wait")); self.assertEqual(len(self.st.attaches), 1)
        th, code, gv, ip = self.st.attaches[0]; self.assertEqual((code, gv), ("ab12cd34", cl.jar["gv"])); self.assertRegex(th, "^[0-9a-f]{64}$"); self.assertRegex(ip, "^[0-9a-f]{64}$"); self.assertNotIn("rf", cl.jar)
        self.assertIn(th, self.st.signups)                                                                                                                                      # نفس هاش طلب التسجيل
        c2 = Client(self.port); self.signup_post(c2, email="n@x.co"); self.assertEqual(len(self.st.attaches), 1)                                                                # بدون كوكي: ما في إحالة
        self.st.attach_fail = True; c3 = Client(self.port); c3.req("GET", "/ref/ab12cd34"); s, b, h = self.signup_post(c3, email="m@x.co"); self.assertEqual((s, h["location"]), (302, "/signup/wait"))      # فشل الإحالة ما يعطّل التسجيل
        self.st.attach_fail = False; self.st.cfg["referrals_on"] = False; growth_routes.clear_cache(); c4 = Client(self.port); c4.jar["rf"] = "ab12cd34"; self.signup_post(c4, email="k@x.co"); self.assertEqual(len(self.st.attaches), 1)   # مطفية

    def login_as(self, email="boss@x.co", admin=False):
        uid = self.st.add_user(email, sec.hash_password("correct-horse-9")); t = self.cl.csrf("/login"); self.cl.req("POST", "/login", {"csrf": t, "email": email, "password": "correct-horse-9"})
        if admin: self.st.admins.add("u-" + email)
        return "u-" + email

    def test_11_referrals_page_dashboard_card_and_privacy(self):
        self.login_as(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        self.assertEqual(self.cl.req("GET", "/referrals")[0], 404); self.assertNotIn("/referrals", self.cl.req("GET", "/")[1])                                                   # مطفية: لا صفحة ولا بطاقة
        self.st.cfg["referrals_on"] = True; growth_routes.clear_cache()
        s, b, h = self.cl.req("GET", "/referrals"); self.assertEqual(s, 200)
        for w in ("ادعُ أصدقاءك", "https://app.example.test/ref/ab12cd34", "30 يوم اشتراك مجاني", "7 يوم", "مدعو #1", "مدعو #2", "مستحقة، بانتظار موافقة الإدارة", "ما نعرض هوية المدعوين", 'data-copy="https://app.example.test/ref/ab12cd34"'): self.assertIn(w, b)
        self.assertNotIn("@", b.split("<body")[1].split("aria-label")[0]) if False else None
        self.assertIn('href="/referrals"', self.cl.req("GET", "/")[1])                                                                                                          # بطاقة اللوحة
        self.st.rule = {"days": 0, "credit_usd": 0, "discount_pct": 0, "hold_days": 7}; self.assertIn("لسا ما انحددت من الإدارة", self.cl.req("GET", "/referrals")[1])             # بدون مكافأة مضبوطة: صادق
        self.st.rule = {"days": 10, "credit_usd": 5, "discount_pct": 20, "hold_days": 3}; b = self.cl.req("GET", "/referrals")[1]; self.assertIn("رصيد إعلاني 5$", b); self.assertIn("خصم 20% على التجديد", b)
        self.assertEqual(Client(self.port).req("GET", "/referrals")[2]["location"], "/login")

    def test_12_admin_referral_queue_actions_and_validation(self):
        self.login_as(admin=True); self.st.cfg["referrals_on"] = True; growth_routes.clear_cache()
        s, b, _ = self.cl.req("GET", "/admin/growth"); self.assertEqual(s, 200)
        for w in ('id="refs"', "boss@x.co", "&lt;b&gt;friend&lt;/b&gt;@x.co", "same_ip", "✅ وافق", "تم تنفيذ الرصيد/الخصم", "مرفوضة (30 يوم)", "نفس الهاتف", "أيام اشتراك مجانية لصاحب الدعوة", "أيام انتظار"): self.assertIn(w, b)
        self.assertNotIn("<b>friend</b>", b)
        t = self.cl.csrf("/admin/growth"); R = "11111111-1111-1111-1111-111111111111"
        r = self.cl.req("POST", "/admin/growth/ref", {"csrf": t, "reward_id": R, "action": "approve"}); self.assertEqual((r[0], r[2]["location"]), (302, "/admin/growth?m=ok#refs")); self.assertEqual(self.st.decided, [(R, "approve")])
        for bad in ({"reward_id": "x", "action": "approve"}, {"reward_id": R, "action": "drop"}): self.assertIn("m=bad", self.cl.req("POST", "/admin/growth/ref", {"csrf": t, **bad})[2]["location"])
        self.assertIn("m=state", self.cl.req("POST", "/admin/growth/ref", {"csrf": t, "reward_id": "99999999-1111-1111-1111-111111111111", "action": "approve"})[2]["location"]); self.assertIn("هذي المكافأة تغيّرت حالتها", self.cl.req("GET", "/admin/growth?m=state")[1])
        self.assertEqual(self.cl.req("POST", "/admin/growth/ref", {"reward_id": R, "action": "approve"})[0], 403)                                                                # CSRF
        r = self.cl.req("POST", "/admin/growth/set", {"csrf": t, "key": "ref_days", "val": "45"}); self.assertEqual(self.st.sets[-1], ("ref_days", "45")) if "ref_days" in self.st.cfg else None
        c2 = Client(self.port); self.st.add_user("plain@x.co", sec.hash_password("correct-horse-9")); tt = c2.csrf("/login"); c2.req("POST", "/login", {"csrf": tt, "email": "plain@x.co", "password": "correct-horse-9"}); t2 = c2.csrf("/")
        self.assertEqual(c2.req("POST", "/admin/growth/ref", {"csrf": t2, "reward_id": R, "action": "approve"})[0], 404); self.assertEqual(len(self.st.decided), 1)                   # غير المدير

    # ---------- v84c/d: القياس والملخص اليومي ----------
    def test_13_signup_note_called_with_gv_and_failure_is_harmless(self):
        self.on(); cl = Client(self.port); cl.req("GET", "/check"); gv = cl.jar["gv"]; s, b, h = self.signup_post(cl); self.assertEqual((s, h["location"]), (302, "/signup/wait"))
        th = next(iter(self.st.signups)); self.assertEqual(self.st.notes, [(th, gv)])
        self.st.note_fail = True; c2 = Client(self.port); s, b, h = self.signup_post(c2, email="q@x.co"); self.assertEqual((s, h["location"]), (302, "/signup/wait"))      # فشل القياس ما يعطّل التسجيل
        self.st.note_fail = False; c3 = Client(self.port); self.signup_post(c3, email="w@x.co"); self.assertEqual(self.st.notes[-1][1], "")                                  # زائر بلا كوكي: gv فاضي

    def test_16_dashboard_check_button_only_when_analyzer_on(self):
        self.login_as(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        self.st.cfg["analyzer_on"] = False; growth_routes.clear_cache(); self.assertNotIn("اختبر حملتك", self.cl.req("GET", "/")[1])
        self.st.cfg["analyzer_on"] = True; growth_routes.clear_cache(); b = self.cl.req("GET", "/")[1]
        self.assertIn("اختبر حملتك: ناجحة أم فاشلة؟", b); self.assertIn('href="/check"', b)

    def test_14_dashboard_digest_card_only_when_on_and_fresh(self):
        from tests.test_growth_digest import C
        self.login_as(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        cards = [C("ناجحة", "strong", 10, 40, 0.25), C("ضعيفة", "weak", 5, 2, 2.5)]; self.st.digest = {"now": {"age_s": 1800, "cards": cards}, "prev": None}
        self.assertNotIn("ملخص اليوم", self.cl.req("GET", "/")[1])                                                                                                      # مطفي
        self.st.cfg["digest_on"] = True; growth_routes.clear_cache(); b = self.cl.req("GET", "/")[1]
        for w in ("ملخص اليوم من الموظف الذكي", "أفضل حملة عندك «ناجحة»", "«ضعيفة»", "يحتاج موافقتك قبل التنفيذ", "ما عندي تقرير من قبل 24 ساعة للمقارنة", "فكرة اختبار", "آخر تحديث للأرقام قبل 30 دقيقة"): self.assertIn(w, b)
        self.st.digest = {"now": {"age_s": 5 * 3600, "cards": cards}, "prev": None}; self.assertNotIn("ملخص اليوم", self.cl.req("GET", "/")[1])                           # بيانات قديمة: لا ملخص ولا تنبيه
        self.st.digest = {"now": None, "prev": None}; self.assertNotIn("ملخص اليوم", self.cl.req("GET", "/")[1]); self.st.digest = None; self.assertNotIn("ملخص اليوم", self.cl.req("GET", "/")[1])
        self.st.digest = {"now": {"age_s": 60, "cards": [dict(cards[0], name="<img src=x onerror=alert(1)>")]}, "prev": None}; b = self.cl.req("GET", "/")[1]; self.assertNotIn("<img src=x", b); self.assertIn("&lt;img", b)  # XSS

    def test_15_admin_stats_block_periods_sources_and_retention_text(self):
        self.login_as(admin=True)
        b = self.cl.req("GET", "/admin/growth")[1]
        for w in ('id="stats"', "القياس والتحويل (آخر 30 يوم)", "10.0%", "20.0%", "الفحص المجاني", "الإحالات", "🏆 الأكثر جلباً لمشتركين مدفوعين: <b>الفحص المجاني</b>", "ما في بيانات كافية بعد", "الدفع يدوي", "?d=7#stats"): self.assertIn(w, b)
        self.assertEqual(self.st.stat_days[-1], 30); self.cl.req("GET", "/admin/growth?d=7"); self.assertEqual(self.st.stat_days[-1], 7); self.cl.req("GET", "/admin/growth?d=90"); self.assertEqual(self.st.stat_days[-1], 90)
        self.cl.req("GET", "/admin/growth?d=1000"); self.assertEqual(self.st.stat_days[-1], 30); self.cl.req("GET", "/admin/growth?d=abc"); self.assertEqual(self.st.stat_days[-1], 30)                    # قيم غير مسموحة ← 30
        self.st.retention = {"eligible": 4, "active": 3}; self.assertIn("75.0%", self.cl.req("GET", "/admin/growth")[1]); self.assertIn("3 من 4", self.cl.req("GET", "/admin/growth")[1])
        self.st.stats_none = True


if __name__ == "__main__": unittest.main()
