import hashlib, hmac, http.client, json, re, threading, time, unittest, urllib.parse
from http.server import ThreadingHTTPServer
from tests.test_service import FakeStore, Client
from web_portal.service import app, security as sec

PID = "11111111-2222-3333-4444-555555555555"; OID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"; OTHER = "99999999-2222-3333-4444-555555555555"
KEY = "a1" * 32
JPEG = b"\xff\xd8\xff" + b"\x00" * 300
CFG = {"app_id": "7688235455380193301", "base_url": "https://app.example.test", "pages_enabled": "1", "pages_public_url": "https://pages.example.test", "pages_order_key": KEY}


class LpStore(FakeStore):
    def __init__(self):
        super().__init__(); self.auto = False; self.pg = {}; self.imgs = {}; self.admins = set(); self.orders = []; self.order_err = None; self.saved = []; self.decisions = []; self.status_set = []; self.listing = []
    def lp_auto(self): self._chk(); return self.auto
    def lp_save(self, uid, page, hint, content):
        self._chk(); self.saved.append((uid, page, hint, content))
        if len(content["title"]) < 2 or not content["price"].isdigit() or content["phone"] == "x": raise RuntimeError("bad_content")
        pid = page or PID; self.pg[pid] = {"page_id": pid, "slug": "dress-abc123", "status": "draft", "owner": uid, "content": {**content, "price": int(content["price"]), "tpl": int(content["tpl"]), "govs": content["govs"] or ["بغداد"], "ask_district": content["ask_district"] == "true", "ask_notes": content["ask_notes"] == "true"}, "images": [], "reject_reason": None, "live": False}
        return {"page_id": pid, "slug": "dress-abc123", "status": "draft"}
    def lp_get(self, uid, page):
        p = self.pg.get(page); return None if not p or p["owner"] != uid else {**p, "images": [{"idx": i, "mime": "image/jpeg", "size": 303} for i in sorted(self.imgs.get(page, {}))]}
    def lp_list(self, uid): return self.listing
    def lp_image_put(self, uid, page, idx, mime, data):
        if not self.lp_get(uid, page): raise RuntimeError("not_found")
        if data[:3] != b"\xff\xd8\xff": raise RuntimeError("bad_image")
        self.imgs.setdefault(page, {})[idx] = (mime, data); return True
    def lp_image_del(self, uid, page, idx): self.imgs.get(page, {}).pop(int(idx), None); return True
    def lp_image_get(self, uid, page, idx): return self.imgs.get(page, {}).get(int(idx)) if self.lp_get(uid, page) else None
    def lp_submit(self, uid, page):
        p = self.lp_get(uid, page)
        if not p: raise RuntimeError("not_found")
        if not p["images"]: raise RuntimeError("no_image")
        return p["status"] in ("draft", "rejected", "disabled")
    def lp_disable(self, uid, page, delete=False): return bool(self.lp_get(uid, page))
    def _adm(self, uid):
        if uid not in self.admins: raise RuntimeError("forbidden")
    def lp_admin_list(self, uid): self._adm(uid); return [{"page_id": PID, "slug": "dress-abc123", "status": "pending", "title": "<b>فستان</b>", "email": "c@x.co", "images": 2, "orders": 0}]
    def lp_admin_get(self, uid, page):
        self._adm(uid); p = self.pg.get(page); return None if not p else {**p, "email": "c@x.co", "images": [{"idx": 1, "mime": "image/jpeg", "size": 303}]}
    def lp_admin_image_get(self, uid, page, idx): self._adm(uid); return self.imgs.get(page, {}).get(int(idx))
    def lp_admin_decide(self, uid, page, action, reason=""):
        self._adm(uid)
        if action == "reject" and len(reason.strip()) < 3: raise RuntimeError("bad_reason")
        self.decisions.append((page, action, reason)); return True
    def order_create_public(self, *a):
        if self.order_err: raise RuntimeError(self.order_err)
        self.orders.append(a); return {"ok": True, "order_id": OID, "dup": len(self.orders) > 1 and self.orders[-1] == self.orders[-2]}
    def order_list(self, uid, status="", source="", limit=100):
        self.last_list = (status, source)
        return {"counts": {"new": 2, "confirmed": 1}, "sources": {"tiktok": 2, "direct": 1}, "rows": [{"order_id": OID, "title": "فستان <i>x</i>", "slug": "dress-abc123", "name": "علي <b>", "phone": "07701234567", "gov": "بغداد", "district": "الكرادة", "notes": "<script>1</script>", "qty": 2, "price": 25000, "src": "tiktok", "campaign": "c1", "status": "new", "created_at": "2026-12-01T10:00:00+00:00"}]}
    def order_set_status(self, uid, order, status): self.status_set.append((order, status)); return True
    def order_delete(self, uid, order): self.deleted = getattr(self, "deleted", []) + [order]; return True
    def plan_info(self, uid): return getattr(self, "plan", {})
    def order_new_count(self, uid): self.badge_calls = getattr(self, "badge_calls", 0) + 1; return getattr(self, "new_n", 0)
    def order_export(self, uid, status="", source=""):
        self.last_export = (status, source); return getattr(self, "export_rows", None) or self.order_list(uid, status, source)["rows"]


class T(unittest.TestCase):
    def start(self, cfg=CFG):
        self.st = LpStore(); self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=cfg)); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.port = self.srv.server_address[1]; self.cl = Client(self.port)
        self.uid = self.st.add_user("Client@Acme.com", sec.hash_password("correct-horse-9")); self.login()
    def setUp(self): self.start()
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()
    def login(self, cl=None):
        cl = cl or self.cl; t = cl.csrf(); return cl.req("POST", "/login", {"csrf": t, "email": "client@acme.com", "password": "correct-horse-9"})
    def csrf(self, path="/pages/new"): return self.cl.csrf(path)
    FORM = {"title": "فستان صيفي", "business": "متجر ندى", "price": "٢٥٬٠٠٠".replace("٬", ","), "old_price": "35000", "desc": "قماش ممتاز", "b1": "توصيل سريع", "b2": "", "b3": "دفع عند الاستلام", "delivery": "التوصيل لكل المحافظات", "phone": "+964 770 123 4567", "cta": "اطلب الآن", "tpl": "2", "govs": ["بغداد", "البصرة"], "ask_district": "1"}

    def raw(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10); h = dict(headers or {}); h["Cookie"] = "; ".join("%s=%s" % kv for kv in self.cl.jar.items())
        try: c.request(method, path, body, h)
        except (BrokenPipeError, ConnectionResetError): pass      # الخادم يرد 413 ويقطع قبل ما نخلص إرسال جسم كبير (سباق توقيت)؛ الرد يبقى مقروء
        r = c.getresponse(); b = r.read(); return r.status, b, dict((k.lower(), v) for k, v in r.getheaders())

    def test_01_disabled_without_flag_and_login_required(self):
        self.srv.shutdown(); self.srv.server_close(); self.start({k: v for k, v in CFG.items() if k != "pages_enabled"})
        for p in ("/pages", "/pages/new", "/orders"): s, b, _ = self.cl.req("GET", p); self.assertEqual(s, 200); self.assertIn("قيد التحديث", b)
        self.assertEqual(self.raw("POST", "/internal/order", b"{}", {"X-Ts": "1", "X-Sig": "x"})[0], 503)
        cl2 = Client(self.port)
        for p in ("/pages", "/pages/new", "/orders", "/admin/pages", "/pages/%s" % PID): self.assertEqual(cl2.req("GET", p)[0:1] + (cl2.req("GET", p)[2]["location"],), (302, "/login"))
        self.assertEqual(cl2.req("POST", "/pages/save", {"title": "x"})[0], 403)                                                                     # CSRF

    def test_02_list_new_edit_render_escape_and_menu(self):
        self.st.listing = [{"page_id": PID, "slug": "dress-abc123", "status": "published", "title": "<b>فستان</b>", "live": True, "new_orders": 2, "orders": 5, "reject_reason": None}, {"page_id": OTHER, "slug": "x-zzzzzz", "status": "rejected", "title": "ب", "live": False, "reject_reason": "<i>سبب</i>"}]
        s, b, h = self.cl.req("GET", "/pages"); self.assertEqual(s, 200); self.assertNotIn("<b>فستان", b); self.assertIn("&lt;b&gt;فستان", b); self.assertIn("https://pages.example.test/dress-abc123", b); self.assertIn("&lt;i&gt;سبب", b)
        self.assertIn("إرسال للمراجعة", b); self.assertIn("/pages/new", b); self.assertIn("img-src 'self' blob:", h["content-security-policy"]); self.assertIn("/orders", b); self.assertIn("📄 صفحات الهبوط", b)
        s, b, _ = self.cl.req("GET", "/pages/new"); self.assertEqual(s, 200); self.assertNotIn("lp-up", b); self.assertEqual(b.count('name="govs"'), 18); self.assertIn('name="hint"', b)
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "rejected", "owner": self.uid, "content": {"title": 'x"><script>', "business": "م", "price": 5, "govs": ["بغداد"], "bullets": [], "tpl": 3, "ask_district": False, "ask_notes": True}, "images": [], "reject_reason": "صورة غير واضحة", "live": False}
        s, b, _ = self.cl.req("GET", "/pages/" + PID); self.assertEqual(s, 200); self.assertNotIn("<script>", b.split("</head>")[1].replace("<script src", "")); self.assertIn("&quot;&gt;&lt;script&gt;", b); self.assertIn("سبب الرفض", b); self.assertIn("lp-up", b); self.assertIn("/static/lp.js", b)
        self.assertEqual(b.count(" checked"), 1 + 1 + 1)                                                                                              # بغداد + قالب 3 + ask_notes
        self.assertEqual(self.cl.req("GET", "/pages/" + OTHER)[0], 404); self.assertEqual(self.cl.req("GET", "/pages/not-a-uuid")[0], 404)
        s, b, _ = self.cl.req("GET", "/static/lp.js"); self.assertEqual(s, 200); self.assertIn("X-CSRF", b)

    def test_02b_auto_publish_wording_vs_review_wording_and_safe_fallback(self):
        self.st.listing = [{"page_id": PID, "slug": "dress-abc123", "status": "draft", "title": "ف", "live": False, "new_orders": 0, "orders": 0, "reject_reason": None}]
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "draft", "owner": self.uid, "content": {"title": "ف", "business": "م", "price": 5, "govs": ["بغداد"], "bullets": [], "tpl": 1}, "images": [], "reject_reason": None, "live": False}
        self.st.imgs[PID] = {1: ("image/jpeg", JPEG)}; t = self.csrf()
        b = self.cl.req("GET", "/pages")[1]; self.assertIn("إرسال للمراجعة", b); self.assertIn("نراجعها وننشرها", b); self.assertNotIn("نشر الصفحة", b)
        b = self.cl.req("GET", "/pages/" + PID)[1]; self.assertIn("إرسال للمراجعة", b); self.assertEqual(self.cl.req("POST", "/pages/%s/submit" % PID, {"csrf": t})[2]["location"], "/pages/%s?m=submitted" % PID)
        self.st.auto = True
        b = self.cl.req("GET", "/pages")[1]; self.assertIn("نشر الصفحة", b); self.assertNotIn("إرسال للمراجعة", b); self.assertIn("تنتشر مباشرة", b)
        b = self.cl.req("GET", "/pages/" + PID)[1]; self.assertIn("نشر الصفحة", b); self.assertNotIn("إرسال للمراجعة", b)
        self.assertEqual(self.cl.req("POST", "/pages/%s/submit" % PID, {"csrf": t})[2]["location"], "/pages/%s?m=published" % PID)
        s, b, _ = self.cl.req("GET", "/pages/%s?m=published" % PID); self.assertIn("جاري نشرها", b)
        def boom(): raise RuntimeError("db")
        self.st.lp_auto = boom; b = self.cl.req("GET", "/pages")[1]; self.assertIn("إرسال للمراجعة", b)                                      # تعذّر قراءة الوضع: نص المراجعة (الأحوط)

    def test_03_save_maps_form_normalizes_and_validates(self):
        t = self.csrf(); s, b, h = self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t, "hint": "dress"}); self.assertEqual((s, h["location"]), (302, "/pages/%s?m=saved" % PID))
        uid, page, hint, c = self.st.saved[-1]; self.assertEqual((page, hint), (None, "dress"))
        self.assertEqual((c["price"], c["old_price"], c["tpl"], c["phone"], c["bullets"], c["govs"], c["ask_district"], c["ask_notes"]), ("25000", "35000", "2", "07701234567", ["توصيل سريع", "دفع عند الاستلام"], ["بغداد", "البصرة"], "true", "false"))
        self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t, "page_id": PID, "price": "١٢٠٠٠"}); self.assertEqual((self.st.saved[-1][1], self.st.saved[-1][3]["price"]), (PID, "12000"))     # أرقام عربية + تعديل
        self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t, "page_id": "bad"}); self.assertIsNone(self.st.saved[-1][1])                       # معرّف غير صالح = جديدة
        s, b, _ = self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t, "title": "ا", "desc": "وصف <b>x</b>"}); self.assertEqual(s, 400); self.assertIn("تحقق من الحقول", b); self.assertIn("&lt;b&gt;x&lt;/b&gt;", b); self.assertNotIn("<b>x</b>", b)
        s, b, _ = self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t, "phone": "0201234567"}); self.assertEqual(s, 400)                       # هاتف سيئ يوصل للقاعدة كعلامة فيرفضه
        self.assertEqual(self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": "bad"})[0], 403)

    def test_04_image_upload_raw_csrf_type_size_and_errors(self):
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "draft", "owner": self.uid, "content": {"title": "ف", "business": "م", "price": 5, "govs": ["بغداد"], "bullets": [], "tpl": 1}, "images": [], "reject_reason": None, "live": False}
        t = self.csrf(); H = {"Content-Type": "image/jpeg", "X-CSRF": t}; U = "/pages/%s/image?idx=1" % PID
        s, b, _ = self.raw("POST", U, JPEG, H); self.assertEqual((s, json.loads(b)), (200, {"ok": True})); self.assertEqual(self.st.imgs[PID][1], ("image/jpeg", JPEG))
        self.assertEqual(self.raw("POST", U, JPEG, {"Content-Type": "image/jpeg"})[0], 403); self.assertEqual(self.raw("POST", U, JPEG, {**H, "X-CSRF": "x" * 40})[0], 403)
        self.assertEqual(self.raw("POST", U, JPEG, {**H, "Content-Type": "image/svg+xml"})[0], 415); self.assertEqual(self.raw("POST", U, JPEG, {**H, "Content-Type": "text/html"})[0], 415)
        self.assertEqual(self.raw("POST", "/pages/%s/image?idx=9" % PID, JPEG, H)[0], 415); self.assertEqual(self.raw("POST", "/pages/%s/image" % PID, JPEG, H)[0], 415)
        self.assertEqual(self.raw("POST", U, b"x" * 1_100_001, H)[0], 413); self.assertEqual(self.raw("POST", U, b"", H)[0], 413)
        self.assertEqual(self.raw("POST", U, b"GIF8" + b"0" * 300, H)[0], 400)                                                                      # القاعدة ترفض (magic)
        self.assertEqual(self.raw("POST", "/pages/%s/image?idx=1" % OTHER, JPEG, H)[0], 404)
        cl2 = Client(self.port); c2 = cl2.csrf(); c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", U, JPEG, {"Content-Type": "image/jpeg", "X-CSRF": c2, "Cookie": "csrf=" + c2}); self.assertEqual(c.getresponse().status, 401)   # بدون جلسة
        s, b, h = self.raw("GET", "/pages/%s/img/1" % PID); self.assertEqual((s, b, h["content-type"]), (200, JPEG, "image/jpeg")); self.assertEqual(self.raw("GET", "/pages/%s/img/2" % PID)[0], 404); self.assertEqual(self.raw("GET", "/pages/%s/img/1" % OTHER)[0], 404)

    def test_05_preview_uses_shared_renderer_and_never_posts_orders(self):
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "draft", "owner": self.uid, "content": {"title": "<b>فستان</b>", "business": "م", "desc": "", "price": 25000, "old_price": 35000, "govs": ["بغداد"], "bullets": ["x"], "tpl": 2, "cta": "اطلب", "delivery": "", "phone": "", "ask_district": True, "ask_notes": True}, "images": [], "reject_reason": None, "live": False}
        s, b, _ = self.cl.req("GET", "/pages/%s/preview" % PID); self.assertEqual(s, 200); self.assertIn("أضف صورة", b)
        self.st.imgs[PID] = {1: ("image/jpeg", JPEG)}; s, b, h = self.cl.req("GET", "/pages/%s/preview" % PID)
        self.assertEqual(s, 200); self.assertIn('action="#"', b); self.assertIn("/pages/%s/img/1" % PID, b); self.assertIn("معاينة فقط", b); self.assertNotIn("<b>فستان</b>", b); self.assertIn("&lt;b&gt;فستان", b); self.assertIn("-29%", b)
        self.assertEqual(self.cl.req("GET", "/pages/%s/preview" % OTHER)[0], 404)

    def test_06_submit_disable_delete_and_orders_status(self):
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "draft", "owner": self.uid, "content": {}, "images": [], "reject_reason": None, "live": False}; t = self.csrf()
        s, _, h = self.cl.req("POST", "/pages/%s/submit" % PID, {"csrf": t}); self.assertEqual(h["location"], "/pages/%s?m=noimg" % PID)
        self.st.imgs[PID] = {1: ("image/jpeg", JPEG)}; self.assertEqual(self.cl.req("POST", "/pages/%s/submit" % PID, {"csrf": t})[2]["location"], "/pages/%s?m=submitted" % PID)
        self.assertEqual(self.cl.req("POST", "/pages/%s/disable" % PID, {"csrf": t})[2]["location"], "/pages/%s?m=disabled" % PID); self.assertEqual(self.cl.req("POST", "/pages/%s/disable" % OTHER, {"csrf": t})[2]["location"], "/pages/%s?m=nf" % OTHER)
        self.cl.req("POST", "/pages/%s/image/del" % PID, {"csrf": t, "idx": "1"}); self.assertNotIn(1, self.st.imgs[PID]); self.cl.req("POST", "/pages/%s/image/del" % PID, {"csrf": t, "idx": "7"})
        self.assertEqual(self.cl.req("POST", "/pages/%s/submit" % PID, {"csrf": "bad"})[0], 403)
        s, b, _ = self.cl.req("GET", "/orders?status=new&source=tiktok"); self.assertEqual((s, self.st.last_list), (200, ("new", "tiktok")))
        for raw in ("<script>1</script>", "<i>x</i>", "علي <b>"): self.assertNotIn(raw, b)
        self.assertIn("https://wa.me/9647701234567", b); self.assertIn("50,000", b); self.assertIn("تيك توك", b); self.assertIn("الكرادة", b); self.assertIn("جديد (2)", b)
        self.cl.req("GET", "/orders?status=evil&source=<x>"); self.assertEqual(self.st.last_list, ("", ""))
        self.cl.req("POST", "/orders/status", {"csrf": t, "order_id": OID, "status": "confirmed"}); self.cl.req("POST", "/orders/status", {"csrf": t, "order_id": OID, "status": "weird"}); self.cl.req("POST", "/orders/status", {"csrf": t, "order_id": "no", "status": "new"})
        self.assertEqual(self.st.status_set, [(OID, "confirmed")])
        self.assertIn("/orders/delete", b); self.assertIn("تأكيد الحذف النهائي", b)      # v105
        self.cl.req("POST", "/orders/delete", {"csrf": t, "order_id": OID}); self.assertFalse(getattr(self.st, "deleted", []))                      # بلا confirm ما يحذف
        self.cl.req("POST", "/orders/delete", {"csrf": t, "order_id": "no", "confirm": "1"}); self.assertFalse(getattr(self.st, "deleted", []))   # معرّف غير صالح
        s2, b2, h2 = self.cl.req("POST", "/orders/delete", {"csrf": t, "order_id": OID, "confirm": "1"}); self.assertEqual((s2, h2["location"]), (302, "/orders?m=deleted")); self.assertEqual(self.st.deleted, [OID])
        self.assertEqual(self.cl.req("POST", "/orders/delete", {"order_id": OID, "confirm": "1"})[0], 403)      # بلا CSRF

    def test_13_plans_locks_in_ui_menu_pages_whatsapp_launch_and_unknown_means_open(self):
        P1 = {"tier": "p1", "pages": 0, "snapchat": True, "instagram": False, "chat": False, "wa": False}; P2 = {"tier": "p2", "pages": 3, "snapchat": False, "instagram": True, "chat": True, "wa": True}
        self.st.plan = P1; s, b, _ = self.cl.req("GET", "/pages"); self.assertEqual(s, 200); self.assertIn("🟡 Starter", b); self.assertIn("مو ضمن باقتك", b); self.assertNotIn("+ صفحة جديدة", b)
        s, _, h = self.cl.req("GET", "/pages/new"); self.assertEqual((s, h["location"]), (302, "/pages?m=plan")); self.assertIn("متوفرة بباقة Power وTitan", self.cl.req("GET", "/pages?m=plan")[1])
        t = self.csrf("/pages"); self.st.lp_save = lambda *a: (_ for _ in ()).throw(RuntimeError("plan_pages"))
        s, _, h = self.cl.req("POST", "/pages/save", {**self.FORM, "csrf": t}); self.assertEqual((s, h["location"]), (302, "/pages?m=plan"))
        s, b, _ = self.cl.req("GET", "/whatsapp"); self.assertEqual(s, 200); self.assertIn("باقة Power وباقة Titan", b); self.assertNotIn("/whatsapp/code", b)
        self.st.plan = P2; s, b, _ = self.cl.req("GET", "/pages"); self.assertIn("🔵 Power", b); self.assertIn("+ صفحة جديدة", b); self.assertNotIn("مو ضمن باقتك", b)
        self.st.extra_accts = [{"platform": "snapchat", "external_id": "5a1b2c3d-1111-4222-8333-444455556666", "name": "SnapAcc", "currency": "USD", "enabled": True}, {"platform": "tiktok", "external_id": "7593807340588253185", "name": "TT", "currency": "IQD", "enabled": True}]
        s, b, _ = self.cl.req("GET", "/launch"); self.assertEqual(s, 200); self.assertIn("غير مشمول بباقتك", b); self.assertNotIn("/launch?p=snapchat", b); self.assertIn("/launch?p=tiktok", b)
        s, b, _ = self.cl.req("GET", "/launch?p=snapchat"); self.assertEqual(s, 200); self.assertIn("على أي منصة تريد تعلن؟", b)                              # ما يفتح حسابات سناب
        self.st.plan = {"tier": "p3", "pages": 15, "snapchat": True, "instagram": True, "chat": True, "wa": True}; s, b, _ = self.cl.req("GET", "/launch"); self.assertNotIn("غير مشمول بباقتك", b); self.assertIn("🟣 Titan", b)
        self.st.plan = {}; s, b, _ = self.cl.req("GET", "/launch"); self.assertNotIn("غير مشمول بباقتك", b); self.assertNotIn("Starter", b.split("<body")[1].split("class=\"menu\"")[0])                    # مجهول/بدون باقة = بدون قفل
        self.st.plan_info = lambda uid: (_ for _ in ()).throw(RuntimeError("db")); self.assertEqual(self.cl.req("GET", "/pages")[0], 200)                    # فشل القراءة ما يكسر الموقع

    def test_13b_plan_errors_are_mapped_and_instagram_hidden_for_plan1(self):
        with open(app.__file__, encoding="utf-8") as fh: src = fh.read()
        for k in ('"plan_platform"', '"plan_instagram"', "07811317191"): self.assertIn(k, src)
        self.st.extra_accts = [{"platform": "meta", "external_id": "act_1419858500253406", "name": "FB", "currency": "USD", "enabled": True}]; self.st.pages_list = [{"id": "109876543210", "name": "ص", "ig": True}]; self.st.launch_on = True
        self.st.plan = {"tier": "p2", "pages": 3, "snapchat": False, "instagram": True, "chat": True, "wa": True}; b = self.cl.req("GET", "/account/meta/act_1419858500253406")[1]; self.assertIn('id="pl-both"', b); self.assertIn('id="pl-ig"', b)
        self.st.plan = {"tier": "p1", "pages": 0, "snapchat": True, "instagram": False, "chat": False, "wa": False}; b = self.cl.req("GET", "/account/meta/act_1419858500253406")[1]
        self.assertIn('id="pl-both" value="both" disabled', b); self.assertIn('id="pl-ig" value="ig" disabled', b); self.assertIn('id="pl-fb"', b); self.assertIn("غير مشمول بباقتك", b)      # v64: ظاهر ومعطّل بسبب الباقة

    def test_14_plans_page_prices_whatsapp_links_current_plan_and_lock_links(self):
        import urllib.parse as up
        s, _, h = Client(self.port).req("GET", "/plans"); self.assertIn(s, (302, 303)); self.assertIn("login", h["location"])                                # بدون دخول
        self.st.plan = {}; s, b, _ = self.cl.req("GET", "/plans"); self.assertEqual(s, 200)
        for need in ("15$", "20$", "25$", "🟡 Starter", "🔵 Power", "🟣 Titan", "اشترك هنا", "حارس الصرف", "💎 الباقات"): self.assertIn(need, b)
        self.assertNotIn("باقتك الحالية", b); self.assertEqual(b.count(">اشترك هنا</a>"), 3)
        links = [x for x in re.findall(r'href="(https://wa\.me/9647811317191\?text=[^"]+)"', b) if "أريد الاشتراك" in up.unquote(x)]; self.assertEqual(len(links), 3)      # (زر الدعم العائم له رابط ثاني)
        for i, (lk, price) in enumerate(zip(links, (15, 20, 25)), 1):
            txt = up.unquote(up.urlparse(lk.replace("&amp;", "&")).query.split("=", 1)[1]); self.assertIn("بباقة %s (%d$ شهرياً)" % (("Starter", "Power", "Titan")[i - 1], price), txt); self.assertIn("client@acme.com", txt)
        self.assertIn("%40", links[0]); self.assertNotIn("client@acme.com", links[0])                                                                         # الإيميل مرمّز
        self.st.plan = {"tier": "p2", "pages": 3, "snapchat": False, "instagram": True, "chat": True, "wa": True}; b = self.cl.req("GET", "/plans")[1]
        self.assertEqual(b.count("باقتك الحالية"), 1); self.assertEqual(b.count(">اشترك هنا</a>"), 2); self.assertEqual(b.count("تجديد الاشتراك"), 1); self.assertIn("plan cur", b)
        self.assertIn("✅ إنستغرام", b); self.assertIn("❌ سناب شات", b); self.assertIn("❌ إنستغرام", b); self.assertIn("3 صفحات هبوط", b); self.assertIn("15 صفحة هبوط", b)       # مزايا كل باقة مطابقة لهجرة 107
        self.st.plan = {"tier": "p1", "pages": 0, "snapchat": True, "instagram": False, "chat": False, "wa": False}
        for path in ("/pages", "/whatsapp", "/launch", "/"):
            if path == "/launch": self.st.extra_accts = [{"platform": "snapchat", "external_id": "5a1b2c3d-1111-4222-8333-444455556666", "name": "S", "currency": "USD", "enabled": True}]
            body = self.cl.req("GET", path)[1]; self.assertIn('href="/plans"', body, path)                                                                        # رابط القائمة بكل صفحة
        self.st.plan = {"tier": "p2", "pages": 3, "snapchat": False, "instagram": True, "chat": True, "wa": True}; self.assertIn('href="/plans"', self.cl.req("GET", "/launch")[1])   # بطاقة سناب المقفولة تروح للباقات
        self.assertIn('href="/plans"', self.cl.req("GET", "/pages?m=plan")[1]); self.assertNotIn("07811317191", self.cl.req("GET", "/pages?m=plan")[1].split("<body")[1].split('class="menu"')[0])

    def test_06a_stuck_publish_shows_temporary_failure_not_forever_spinner(self):
        self.st.listing = [{"page_id": PID, "slug": "dress-abc123", "status": "approved", "title": "ف", "live": False, "new_orders": 0, "orders": 0, "reject_reason": None, "publish_failing": False}]
        b = self.cl.req("GET", "/pages")[1]; self.assertIn("جاري النشر", b); self.assertNotIn("تعذّر النشر", b)
        self.st.listing[0]["publish_failing"] = True; b = self.cl.req("GET", "/pages")[1]; self.assertIn("تعذّر النشر مؤقتاً", b); self.assertNotIn("جاري النشر…</span>", b)

    def test_06b_orders_badge_counts_exactly_and_hides_at_zero(self):
        for n, want in ((0, None), (1, "1"), (5, "5"), (100, "100"), (2048, "2048")):
            self.st.new_n = n; s, b, _ = self.cl.req("GET", "/pages"); self.assertEqual(s, 200)
            m = re.findall(r'<span class="nb"[^>]*>(\d+)</span>', b)
            if want is None: self.assertEqual(m, [], n)
            else: self.assertEqual(m, [want, want], n)                       # على زر القائمة وعلى رابط «الطلبات»
        self.st.new_n = 3; self.assertIn('aria-label="3 طلب جديد"', self.cl.req("GET", "/orders")[1])
        self.st.fail_badge = True
        orig = self.st.order_new_count
        def boom(uid): raise RuntimeError("db")
        self.st.order_new_count = boom; s, b, _ = self.cl.req("GET", "/pages"); self.assertEqual(s, 200); self.assertNotIn('class="nb"', b)   # فشل العدّاد ما يكسر الصفحة

    def test_06c_orders_page_select_copy_and_csv(self):
        self.st.export_rows = None
        s, b, _ = self.cl.req("GET", "/orders"); self.assertEqual(s, 200)
        for need in ('id="o-all"', 'id="o-copy"', 'class="o-sel"', 'data-tsv="', "/static/ord.js", "/orders.csv", "تنزيل Excel", "تحديد الكل"): self.assertIn(need, b)
        self.assertNotIn("<script>1</script>", b); self.assertNotIn("علي <b>", b)
        self.assertIn("/orders.csv?status=new&amp;source=tiktok", self.cl.req("GET", "/orders?status=new&source=tiktok")[1])
        s, b, h = self.cl.req("GET", "/static/ord.js"); self.assertEqual(s, 200); self.assertIn("javascript", h["content-type"]); self.assertIn("clipboard", b); self.assertIn("o-all", b)
        self.assertEqual(self.cl.req("GET", "/orders", None)[0], 200)
        s, raw, h = self.raw("GET", "/orders.csv?status=new&source=tiktok")
        self.assertEqual(s, 200); self.assertTrue(h["content-type"].startswith("text/csv")); self.assertIn("attachment", h["content-disposition"]); self.assertIn(".csv", h["content-disposition"]); self.assertEqual(self.st.last_export, ("new", "tiktok"))
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf")); t = raw.decode("utf-8-sig"); self.assertIn("المحافظة", t.splitlines()[0]); import csv, io; r2 = list(csv.reader(io.StringIO(t))); self.assertEqual(r2[1][3], '="07701234567"'); self.assertEqual((r2[1][8], r2[1][0]), ("50000", "2026-12-01 13:00")); self.assertEqual(len(r2[0]), len(r2[1]))   # بغداد UTC+3
        self.raw("GET", "/orders.csv?status=evil&source=<x>"); self.assertEqual(self.st.last_export, ("", ""))
        self.assertEqual(self.raw("GET", "/orders.csv")[0], 200)
        s, _, h = Client(self.port).req("GET", "/orders.csv"); self.assertIn(s, (302, 303)); self.assertIn("login", h["location"])        # بدون تسجيل دخول

    def test_06d_export_cells_are_formula_safe_and_single_line(self):
        from web_portal.service import lp_pages
        evil = {"order_id": OID, "title": "=HYPERLINK(\"http://x\")", "name": "+cmd|' /C calc'!A0", "phone": "07701234567", "gov": "بغداد", "district": "-1+1", "notes": "سطر1\nسطر2\tتاب\r", "qty": 2, "price": 1000, "src": "tiktok", "campaign": "@SUM(1)", "status": "new", "created_at": "2026-12-01T22:30:00+00:00"}
        c = lp_pages.order_cells(evil)
        for cell in c: self.assertNotRegex(cell, r"^[=+\-@]"); self.assertNotIn("\n", cell); self.assertNotIn("\t", cell); self.assertNotIn("\r", cell)
        self.assertEqual(c[0], "2026-12-02 01:30"); self.assertEqual(c[3], "'07701234567"); self.assertEqual(c[7:9], ["2", "2000"])
        t = lp_pages.orders_csv([evil]).lstrip("\ufeff")
        import csv, io
        rows = list(csv.reader(io.StringIO(t))); self.assertEqual(len(rows), 2); self.assertEqual(rows[1][3], '="07701234567"'); self.assertEqual(len(rows[1]), len(lp_pages.ORD_COLS))
        for cell in rows[1]:
            if not cell.startswith('="'): self.assertNotRegex(cell, r"^[=+\-@]")
        self.assertEqual(lp_pages.orders_csv([]).lstrip("\ufeff").count("\n"), 1)
        self.assertEqual(lp_pages.bgd("bad"), "bad"); self.assertEqual(lp_pages.bgd(None), "")

    def test_07_admin_review_pages(self):
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "pending", "owner": "u-other", "content": {"title": "<i>x</i>", "business": "م", "desc": "d", "price": 5, "govs": ["بغداد"], "bullets": [], "tpl": 1, "cta": "c", "delivery": "", "phone": "", "ask_district": True, "ask_notes": True}, "images": [], "reject_reason": None, "live": False}
        self.st.imgs[PID] = {1: ("image/jpeg", JPEG)}
        for p in ("/admin/pages", "/admin/pages/" + PID, "/admin/pages/%s/preview" % PID, "/admin/pages/%s/img/1" % PID): self.assertEqual(self.cl.req("GET", p)[0], 404)       # غير المدير = نفس 404
        t = self.csrf(); self.assertEqual(self.cl.req("POST", "/admin/pages/decide", {"csrf": t, "page_id": PID, "action": "approve"})[0], 404)
        self.st.admins.add(self.uid)
        s, b, _ = self.cl.req("GET", "/admin/pages"); self.assertEqual(s, 200); self.assertIn("&lt;b&gt;فستان", b); self.assertNotIn("<b>فستان</b>", b)
        s, b, _ = self.cl.req("GET", "/admin/pages/" + PID); self.assertEqual(s, 200); self.assertIn("&lt;i&gt;x&lt;/i&gt;", b); self.assertIn("approve", b); self.assertIn("/admin/pages/%s/preview" % PID, b)
        s, b, _ = self.cl.req("GET", "/admin/pages/%s/preview" % PID); self.assertEqual(s, 200); self.assertIn("معاينة الأدمن", b); self.assertIn("/admin/pages/%s/img/1" % PID, b); self.assertEqual(self.raw("GET", "/admin/pages/%s/img/1" % PID)[1], JPEG)
        self.assertEqual(self.cl.req("GET", "/admin/pages/" + OTHER)[0], 404)
        self.assertEqual(self.cl.req("POST", "/admin/pages/decide", {"csrf": t, "page_id": PID, "action": "approve"})[2]["location"], "/admin/pages"); self.assertEqual(self.st.decisions[-1], (PID, "approve", ""))
        self.assertIn("m=bad", self.cl.req("POST", "/admin/pages/decide", {"csrf": t, "page_id": PID, "action": "reject", "reason": "x"})[2]["location"])
        self.cl.req("POST", "/admin/pages/decide", {"csrf": t, "page_id": PID, "action": "reject", "reason": "المحتوى غير واضح"}); self.assertEqual(self.st.decisions[-1], (PID, "reject", "المحتوى غير واضح"))
        for bad in ({"page_id": "x", "action": "approve"}, {"page_id": PID, "action": "nuke"}): self.assertEqual(self.cl.req("POST", "/admin/pages/decide", {"csrf": t, **bad})[0], 400)
        self.assertEqual(self.cl.req("POST", "/admin/pages/decide", {"csrf": "bad", "page_id": PID, "action": "approve"})[0], 403)

    ACCT = {"platform": "tiktok", "external_id": "7593807340588253185", "name": "acct", "currency": "IQD", "enabled": True}

    def test_10_launch_preview_tags_only_our_page_urls(self):
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; tok = self.cl.csrf("/account/tiktok/" + self.ACCT["external_id"])
        base = {"csrf": tok, "platform": "tiktok", "account": self.ACCT["external_id"], "objective": "traffic", "codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "name": "dress"}
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "url": "https://pages.example.test/dress-abc123"}); self.assertEqual(s, 200)
        a = list(self.st.actions.values())[-1]; self.assertEqual(a["params"]["landing_url"], "https://pages.example.test/dress-abc123?utm_source=tiktok&utm_campaign=dress")
        self.st.actions.clear(); s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "url": "https://example.com/x"}); self.assertEqual(s, 200); self.assertEqual(list(self.st.actions.values())[-1]["params"]["landing_url"], "https://example.com/x")
        s, b, _ = self.cl.req("GET", "/account/tiktok/" + self.ACCT["external_id"]); self.assertIn("صفحات الهبوط", b)

    def sign(self, body, ts=None, key=KEY):
        ts = ts or int(time.time()); return {"X-Ts": str(ts), "X-Sig": hmac.new(key.encode(), str(ts).encode() + b"." + body, hashlib.sha256).hexdigest(), "Content-Type": "application/json"}

    def order_body(self, **k):
        d = {"slug": "dress-abc123", "name": "علي", "phone": "07701234567", "gov": "بغداد", "district": "الكرادة", "notes": "", "qty": 2, "source": {"utm_source": "tiktok"}, "ip_hash": "a" * 32, "ref_id": "b" * 32}; d.update(k); return json.dumps(d, ensure_ascii=False).encode("utf-8")

    def test_08_internal_order_hmac_mapping_and_error_codes(self):
        cl2 = http.client.HTTPConnection("127.0.0.1", self.port); b = self.order_body()
        def post(body, hdr):
            c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", "/internal/order", body, hdr); r = c.getresponse(); return r.status, json.loads(r.read() or b"{}")     # بدون جلسة ولا CSRF
        self.assertEqual(post(b, self.sign(b)), (200, {"ok": True, "dup": False})); a = self.st.orders[-1]
        self.assertEqual((a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[9]), ("dress-abc123", "علي", "07701234567", "بغداد", "الكرادة", "", 2, {"utm_source": "tiktok"}, "b" * 32))
        self.assertEqual(post(b, self.sign(b))[1]["dup"], True)                                                                                      # نفس الطلب مرة ثانية: القاعدة تقرّره مكرر
        self.assertEqual(post(b, self.sign(b, key="b2" * 32))[0], 401); self.assertEqual(post(b, self.sign(b, ts=int(time.time()) - 900))[0], 401); self.assertEqual(post(b, {"Content-Type": "application/json"})[0], 401)
        self.assertEqual(post(b + b" ", self.sign(b))[0], 401)                                                                                       # الجسم تغيّر بعد التوقيع
        for bad in (b"not json", self.order_body(qty="2"), self.order_body(qty=True)): self.assertEqual(post(bad, self.sign(bad))[0], 400)
        big = b"x" * 9000; self.assertEqual(post(big, self.sign(big))[0], 413)
        n = len(self.st.orders)
        for err, code in (("page_not_live", 404), ("rate_limited", 429), ("bad_order", 400), ("db exploded", 500)):
            self.st.order_err = err; self.assertEqual(post(b, self.sign(b))[0], code)
        self.assertEqual(len(self.st.orders), n)
        self.srv.shutdown(); self.srv.server_close(); self.start({**CFG, "pages_order_key": ""}); b2 = self.order_body(); c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", "/internal/order", b2, self.sign(b2)); self.assertEqual(c.getresponse().status, 503)

    def test_09_sec_hmac_ok_matches_relay_signature(self):
        import importlib.util, os
        spec = importlib.util.spec_from_file_location("relay", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pages_relay", "relay.py")); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
        R.cfg["secret"] = "S3cretSecretValue1234567890abcd"; ok = R.keys()[1]; body = b'{"a": 1}'; ts = 1000
        self.assertTrue(sec.hmac_ok(ok, ts, body, R.sign(ok, ts, body), now=1100)); self.assertFalse(sec.hmac_ok(R.keys()[0], ts, body, R.sign(ok, ts, body), now=1100)); self.assertFalse(sec.hmac_ok(ok, ts, body, R.sign(ok, ts, body), now=1400)); self.assertFalse(sec.hmac_ok("", ts, body, "x"))


    PXR = "cccccccc-2222-3333-4444-555555555555"

    def test_12_pixel_section_lists_own_tiktok_accounts_escaped_and_hidden_without_accounts(self):
        s, b, _ = self.cl.req("GET", "/pages/new"); self.assertEqual(s, 200); self.assertIn('name="tt_pixel"', b); self.assertNotIn("px-load", b)             # بدون حساب تيك توك مفعّل (111 قصير): الإدخال اليدوي فقط
        self.st.extra_accts = [{"platform": "tiktok", "external_id": "7687919237667176469", "name": "<script>alert(1)</script>", "currency": "USD", "enabled": True},
                               {"platform": "tiktok", "external_id": "7600000000000000001", "name": "معطّل", "currency": "USD", "enabled": False},
                               {"platform": "meta", "external_id": "act_1234567", "name": "fb", "currency": "USD", "enabled": True}]
        s, b, h = self.cl.req("GET", "/pages/new"); self.assertIn("px-load", b); self.assertIn("7687919237667176469", b); self.assertNotIn("7600000000000000001", b); self.assertNotIn("act_1234567", b)
        self.assertNotIn("<script>alert(1)</script>", b); self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", b); self.assertIn('src="/static/lppx.js"', b); self.assertIn("script-src 'self'", h["content-security-policy"])
        s, js, _ = self.cl.req("GET", "/static/lppx.js"); self.assertEqual(s, 200); self.assertIn("/pixels/search?acct=", js); self.assertNotIn("innerHTML", js); self.assertNotIn("eval(", js)

    def test_13_pixels_search_route_requires_session_valid_account_and_returns_read_id(self):
        self.assertEqual(Client(self.port).req("GET", "/pixels/search?acct=7687919237667176469")[0], 401)
        for q in ("", "?acct=abc", "?acct=1", "?acct=act_123456", "?acct=1;drop"): self.assertEqual(self.cl.req("GET", "/pixels/search" + q)[0], 400)
        s, b, _ = self.cl.req("GET", "/pixels/search?acct=7687919237667176469"); self.assertEqual((s, json.loads(b)["id"]), (200, self.PXR)); self.assertEqual(self.st.read_calls[-1][1:3], ("pixels", "7687919237667176469"))
        self.st.read_err = "account_invalid"; s, b, _ = self.cl.req("GET", "/pixels/search?acct=7687919237667176469"); self.assertEqual(s, 400); self.assertIn("مو مربوط", json.loads(b)["error"])
        self.st.read_err = "rate_limited"; self.assertEqual(self.cl.req("GET", "/pixels/search?acct=7687919237667176469")[0], 429)

    def test_14_read_status_pixels_returns_sanitized_json_only(self):
        self.st.reads = {(self.uid, self.PXR): {"status": "done", "message": None, "result": {"acct": "7687919237667176469", "items": [
            {"id": "7687919237667176469", "name": "<b>بكسل</b>", "code": "CABCDEFGH1234567XYZ9", "events": ["ON_WEB_ORDER", 5, "BUTTON"]},
            {"id": "123", "name": "قصير", "code": "CABCDEFGH1234567XYZ9"}, {"id": "7687919237667176470", "name": "بلا كود", "code": ""}, {"id": "7687919237667176471", "name": "سيء", "code": "abc<script>"}, "x", {"id": "7687919237667176472", "name": "ثاني", "code": "ZZZZZZZZ"}]}}}
        s, b, h = self.cl.req("GET", "/read/status?id=" + self.PXR); j = json.loads(b); self.assertEqual(s, 200); self.assertIn("application/json", h["content-type"])
        self.assertEqual([(x["id"][-2:], x["code"]) for x in j["items"]], [("69", "CABCDEFGH1234567XYZ9"), ("70", ""), ("71", ""), ("72", "ZZZZZZZZ")]);      # v86: بلا كود/كود سيء يبقى بالقائمة بكود فاضي (JS صفحة الهبوط يتجاهله)
        self.assertEqual(j["items"][0]["events"], ["ON_WEB_ORDER", "BUTTON"]); self.assertEqual(j["items"][0]["name"], "<b>بكسل</b>")      # JSON خام: JS يرسمها textContent
        self.assertNotIn("html", j); self.st.reads[(self.uid, self.PXR)] = {"status": "failed", "message": "تعذّرت القراءة", "result": None}
        j = json.loads(self.cl.req("GET", "/read/status?id=" + self.PXR)[1]); self.assertEqual((j["status"], j["items"]), ("failed", [])); self.assertIn("تعذّرت", j["message"])

    def test_15_save_normalizes_pixel_code_and_bad_code_returns_the_form_with_value_and_accounts(self):
        t = self.csrf(); f = dict(self.FORM, csrf=t, tt_pixel=" cabcdefgh 1234567xyz9 ")
        s, b, h = self.cl.req("POST", "/pages/save", f); self.assertEqual(s, 302); self.assertEqual(self.st.saved[-1][3]["tt_pixel"], "CABCDEFGH1234567XYZ9")
        f2 = {k: v for k, v in f.items() if k != "tt_pixel"}; self.cl.req("POST", "/pages/save", f2); self.assertNotIn("tt_pixel", self.st.saved[-1][3])             # فاضي = الحقل ما ينرسل أصلاً
        self.st.extra_accts = [{"platform": "tiktok", "external_id": "7687919237667176469", "name": "ح", "currency": "USD", "enabled": True}]
        orig = self.st.lp_save
        def bad(uid, page, hint, content):
            if content.get("tt_pixel") == "BAD<>": raise RuntimeError("bad_content")
            return orig(uid, page, hint, content)
        self.st.lp_save = bad; s, b, _ = self.cl.req("POST", "/pages/save", dict(f, tt_pixel="BAD<>")); self.assertEqual(s, 400); self.assertIn("px-load", b); self.assertIn('value="BAD&lt;&gt;"', b)

    def test_16_preview_never_injects_the_pixel_script_so_owner_previews_dont_fire_events(self):
        self.st.pg[PID] = {"page_id": PID, "slug": "dress-abc123", "status": "draft", "owner": self.uid, "content": {"title": "ف", "business": "م", "price": 5, "govs": ["بغداد"], "bullets": [], "tpl": 1, "ask_district": True, "ask_notes": True, "tt_pixel": "CABCDEFGH1234567XYZ9", "desc": "", "delivery": "", "cta": "اطلب"}, "images": [], "reject_reason": None, "live": False}
        self.st.imgs[PID] = {1: ("image/jpeg", JPEG)}; s, b, _ = self.cl.req("GET", "/pages/%s/preview" % PID); self.assertEqual(s, 200); self.assertNotIn("_px.js", b); self.assertNotIn("data-code", b)
        s, b, _ = self.cl.req("GET", "/pages/" + PID); self.assertIn("CABCDEFGH1234567XYZ9", b)                                                                       # لكن المنشئ يعرض الكود المحفوظ


if __name__ == "__main__": unittest.main()



class TagTests(unittest.TestCase):
    B = "https://pages.example.test"

    def test_lp_tag_url(self):
        t = app.lp_tag_url
        self.assertEqual(t(self.B + "/dress-abc123", self.B, "tiktok", "فستان صيفي"), self.B + "/dress-abc123?utm_source=tiktok&utm_campaign=%D9%81%D8%B3%D8%AA%D8%A7%D9%86-%D8%B5%D9%8A%D9%81%D9%8A")
        self.assertEqual(t(self.B + "/dress-abc123", self.B + "/", "meta", ""), self.B + "/dress-abc123?utm_source=facebook"); self.assertEqual(t(self.B + "/dress-abc123", self.B, "snapchat", "x"), self.B + "/dress-abc123?utm_source=snapchat&utm_campaign=x")
        self.assertEqual(t(self.B + "/d-abc123?utm_source=ig&utm_campaign=mine&fbclid=1", self.B, "meta", "n"), self.B + "/d-abc123?utm_source=ig&utm_campaign=mine&fbclid=1")                      # ما نبدّل اللي موجود
        for other in ("https://example.com/x", "https://pages.example.test.evil.com/x", "http://pages.example.test/x", "", None): self.assertEqual(t(other, self.B, "tiktok", "n"), str(other or ""))
        self.assertEqual(t(self.B + "/d-abc123", "", "tiktok", "n"), self.B + "/d-abc123"); self.assertNotIn("<", t(self.B + "/d-abc123", self.B, "tiktok", '<script>"x"'))
        self.assertEqual(t(self.B + "/d-abc123", self.B, "weird", "n").count("utm_source=tiktok"), 1)

class TAutoText(unittest.TestCase):
    def test_hints_follow_publish_mode(self):
        from service import lp_pages as LP
        on = LP.lp_edit_page("c", None, "", None, True); off = LP.lp_edit_page("c", None, "", None, False)
        self.assertIn("ترفع صورة وتنشر الصفحة تلقائياً", on); self.assertNotIn("تنشر الصفحة تلقائياً", off)
        pg = {"page_id": "11111111-1111-1111-1111-111111111111", "status": "draft", "slug": "a-111111", "content": {"title": "x", "price": 1000, "business": "b", "govs": ["بغداد"]}, "images": []}
        self.assertIn("أول ما ترفع صورة تنشر الصفحة تلقائياً", LP.lp_edit_page("c", pg, "", None, True)); self.assertNotIn("أول ما ترفع صورة", LP.lp_edit_page("c", pg, "", None, False))
        items = [{"title": "فستان", "email": "a@x.co", "status": "draft", "images": 1, "orders": 0, "page_id": "p1"}]
        self.assertIn("نشر مباشر: العميل ينشر صفحته بنفسه بدون موافقتك", LP.admin_pages_page(items, "c", True)); self.assertIn("المعلّقة أولاً", LP.admin_pages_page(items, "c", False))


if __name__ == "__main__": unittest.main()
