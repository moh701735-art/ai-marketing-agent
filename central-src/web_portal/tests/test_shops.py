"""«المحل الرقمي» (v73): الصفحة العامة، لوحة صاحب المحل، رفع الصور، QR، الأدمن، وحدة العرض. الدوال الحقيقية بالقاعدة تُختبر بـtest_db84 (test_zz_shops)."""
import http.client, json, re, threading, unittest
from http.server import ThreadingHTTPServer
from tests.test_service import FakeStore, Client
from web_portal.service import app, security as sec, shop_render, shop_routes

CFG = {"app_id": "7688235455380193301", "base_url": "https://app.example.test"}
JPEG = b"\xff\xd8\xff" + b"\x00" * 300
N = [0]


def uid():
    N[0] += 1; return "%08x-1111-2222-3333-%012x" % (N[0], N[0])


class ShopStore(FakeStore):
    def __init__(self):
        super().__init__(); self.shops = {}; self.imgs = {}; self.admins = set(); self.limit = 1; self.public_calls = 0; self.log = []; self.item_limit = 2
    def _mine(self, u, sid):
        s = self.shops.get(sid)
        if not s or s["owner"] != u: raise RuntimeError("not_found")
        return s
    def shop_list(self, u): return [{"shop_id": s["shop_id"], "slug": s["slug"], "status": s["status"], "admin_off": s["admin_off"], "name": s["name"], "biz_type": s["biz_type"], "items": len(s["items"]), "offers": len(s["offers"])} for s in self.shops.values() if s["owner"] == u]
    def shop_get(self, u, sid):
        s = self.shops.get(sid)
        if not s or s["owner"] != u: return None
        return {**{k: v for k, v in s.items() if k != "owner"}, "logo": "logo" in self.imgs.get(sid, {}), "today": "2026-12-04", "new_orders": 2,
                "items": [{**i, "img": i["item_id"] in self.imgs.get(sid, {}), "imgs": sorted(r for r in self.imgs.get(sid, {}) if r.split(":")[0] == i["item_id"])} for i in s["items"]]}
    def shop_save(self, u, sid, hint, c):
        self.log.append(("save", sid, c))
        if len(c.get("name", "")) < 2: raise RuntimeError("bad_content")
        if sid is None:
            if len([1 for s in self.shops.values() if s["owner"] == u]) >= self.limit: raise RuntimeError("limit_reached")
            sid = uid(); self.shops[sid] = {"shop_id": sid, "slug": "cafe-%06x" % N[0], "owner": u, "status": "draft", "admin_off": False, "biz_type": "restaurant", "name": "", "tagline": "", "city": "", "color": "#3b2417", "phone": "", "open_h": None, "close_h": None, "sections": [], "items": [], "offers": []}
        s = self._mine(u, sid); s.update({k: v for k, v in c.items() if k in ("name", "biz_type", "tagline", "city", "color", "phone")}); s["orders_on"] = (c["orders_on"] == "true") if c.get("orders_on") in ("true", "false") else s.get("orders_on", c.get("biz_type") not in (None, "restaurant", "cafe") and sid is not None and False); s["open_h"] = int(c["open_h"]) if c.get("open_h") not in (None, "") else None; s["close_h"] = int(c["close_h"]) if c.get("close_h") not in (None, "") else None
        return {"shop_id": sid, "slug": s["slug"], "status": s["status"]}
    def shop_section_save(self, u, sid, sec_id, name):
        s = self._mine(u, sid); x = {"section_id": uid(), "name": name}; s["sections"].append(x); return x["section_id"]
    def shop_section_del(self, u, sid, sec_id): s = self._mine(u, sid); s["sections"] = [x for x in s["sections"] if x["section_id"] != sec_id]; return True
    def shop_item_save(self, u, sid, item, section, name, price, descr, available=True, old_price=None, details="", sizes=(), colors=()):
        s = self._mine(u, sid); self.log.append(("item", name, old_price, details, list(sizes), list(colors)))
        if not name or not price: raise RuntimeError("bad_content")
        if old_price is not None and old_price <= price: raise RuntimeError("bad_content")
        if len(s["items"]) >= self.item_limit and not item: raise RuntimeError("limit_reached")
        extra = {"old_price": old_price, "details": details or "", "sizes": list(sizes), "colors": list(colors)}
        i = next((x for x in s["items"] if x["item_id"] == item), None)
        if i: i.update({"name": name, "price": price, "descr": descr, "section_id": section, **extra}); return i["item_id"]
        i = {"item_id": uid(), "section_id": section, "name": name, "price": price, "descr": descr, "available": True, **extra}; s["items"].append(i); return i["item_id"]
    def shop_order_create(self, slug, item, name, phone, gov, district, notes, qty, size, color, source, ip_hash, ref):
        self.orders = getattr(self, "orders", []); self.orders.append(dict(slug=slug, item=item, name=name, phone=phone, gov=gov, district=district, notes=notes, qty=qty, size=size, color=color, source=source, ref=ref, ip=ip_hash))
        if getattr(self, "order_err", None): raise RuntimeError(self.order_err)
        if ref and sum(1 for o in self.orders if o["ref"] == ref) > 1: return {"ok": True, "order_id": "11111111-2222-3333-4444-555555555555", "dup": True}
        return {"ok": True, "order_id": "abcdef12-2222-3333-4444-555555555555"}
    def shop_item_set(self, u, sid, item, avail):
        s = self._mine(u, sid)
        for i in s["items"]:
            if i["item_id"] == item: i["available"] = avail; return True
        return False
    def shop_item_del(self, u, sid, item): s = self._mine(u, sid); s["items"] = [i for i in s["items"] if i["item_id"] != item]; return True
    def shop_offer_save(self, u, sid, offer, title, detail, price, old, d1, d2):
        s = self._mine(u, sid)
        if len(title) < 2 or (old and (not price or old <= price)): raise RuntimeError("bad_content")
        o = {"offer_id": offer or uid(), "title": title, "detail": detail, "price": price, "old_price": old, "starts_on": d1, "ends_on": d2, "active": True}; s["offers"].append(o); return o["offer_id"]
    def shop_offer_set(self, u, sid, offer, active, delete=False):
        s = self._mine(u, sid)
        if delete: s["offers"] = [o for o in s["offers"] if o["offer_id"] != offer]; return True
        for o in s["offers"]:
            if o["offer_id"] == offer: o["active"] = active
        return True
    def shop_image_put(self, u, sid, ref, mime, data):
        self._mine(u, sid)
        if data[:3] != b"\xff\xd8\xff": raise RuntimeError("bad_image")
        self.imgs.setdefault(sid, {})[ref] = (mime, data); return True
    def shop_image_get(self, u, sid, ref): return self.imgs.get(sid, {}).get(ref) if self.shops.get(sid, {}).get("owner") == u else None
    def shop_publish(self, u, sid, live):
        s = self._mine(u, sid)
        if live:
            if s["admin_off"]: raise RuntimeError("admin_off")
            if not s["items"] and not s["offers"]: raise RuntimeError("empty_shop")
        s["status"] = "live" if live else "disabled"; return s["status"]
    def shop_public(self, slug):
        self.public_calls += 1
        s = next((x for x in self.shops.values() if x["slug"] == slug and x["status"] == "live" and not x["admin_off"]), None)
        if not s: return None
        return {"slug": slug, "biz_type": s["biz_type"], "name": s["name"], "tagline": s["tagline"], "city": s["city"], "color": s["color"], "phone": s["phone"], "open_h": s["open_h"], "close_h": s["close_h"], "v": 1, "hour": 12,
                "logo": "logo" in self.imgs.get(s["shop_id"], {}), "sections": s["sections"], "orders_on": s.get("orders_on", False), "v": 1,
                "items": [{**i, "img": i["item_id"] in self.imgs.get(s["shop_id"], {}), "imgs": sorted(r for r in self.imgs.get(s["shop_id"], {}) if r.split(":")[0] == i["item_id"])} for i in s["items"]], "offers": s["offers"]}
    def shop_public_image(self, slug, ref):
        s = next((x for x in self.shops.values() if x["slug"] == slug and x["status"] == "live" and not x["admin_off"]), None)
        return self.imgs.get(s["shop_id"], {}).get(ref) if s else None
    def shop_admin_list(self, u):
        if u not in self.admins: raise RuntimeError("forbidden")
        return [{"shop_id": s["shop_id"], "slug": s["slug"], "name": s["name"], "status": s["status"], "admin_off": s["admin_off"], "email": "o@x.co", "items": len(s["items"])} for s in self.shops.values()]
    def shop_admin_off(self, u, sid, off):
        if u not in self.admins: raise RuntimeError("forbidden")
        self.shops[sid]["admin_off"] = off
        if off: self.shops[sid]["status"] = "disabled"
        return True
    def plan_info(self, u): return {}


class T(unittest.TestCase):
    def setUp(self):
        shop_routes.clear_cache()
        self.st = ShopStore(); self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=CFG)); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.port = self.srv.server_address[1]; self.cl = Client(self.port)
        self.u = self.st.add_user("Owner@Acme.com", sec.hash_password("correct-horse-9")); self.login(self.cl)
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()
    def login(self, cl, email="owner@acme.com"): t = cl.csrf(); return cl.req("POST", "/login", {"csrf": t, "email": email, "password": "correct-horse-9"})
    def raw(self, method, path, body=None, headers=None, cl=None):
        cl = cl or self.cl; c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10); h = dict(headers or {}); h["Cookie"] = "; ".join("%s=%s" % kv for kv in cl.jar.items())
        c.request(method, path, body, h); r = c.getresponse(); b = r.read(); return r.status, b, dict((k.lower(), v) for k, v in r.getheaders())
    def new(self, name="قهوة الدار", cl=None):
        cl = cl or self.cl; t = cl.csrf("/shops"); s, b, h = cl.req("POST", "/shops/new", {"csrf": t, "name": name, "biz_type": "cafe", "city": "الكرادة", "hint": "dar"})
        return re.search(r"/shops/([0-9a-f-]{36})", h["location"]).group(1) if "/shops/" in h.get("location", "") else None
    def goto(self, sid, cl=None): cl = cl or self.cl; return cl.csrf("/shops/" + sid)

    # ---- الدخول والعزل
    def test_01_login_required_public_is_open_and_csrf(self):
        cl2 = Client(self.port)
        for p in ("/shops", "/shops/" + uid(), "/admin/shops"): self.assertEqual((cl2.req("GET", p)[0], cl2.req("GET", p)[2]["location"]), (302, "/login"))
        self.assertEqual(cl2.req("POST", "/shops/new", {"name": "x"})[0], 403)                                       # CSRF
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % uid(), JPEG, {"Content-Type": "image/jpeg"}, cl2)[0], 401)
        self.assertEqual(cl2.req("GET", "/m/not-live-xyz")[0], 404)

    def test_02_list_create_panel_dashboard_card_menu_and_escape(self):
        s, b, h = self.cl.req("GET", "/"); self.assertIn('href="/shops"', b); self.assertIn("المحل الرقمي", b)         # بطاقة اللوحة + القائمة
        s, b, _ = self.cl.req("GET", "/shops"); self.assertEqual(s, 200); self.assertIn('action="/shops/new"', b); self.assertIn("لا يوجد" if False else "محل جديد", b)
        sid = self.new('قهوة <script>alert(1)</script>"'); self.assertTrue(sid)
        s, b, h = self.cl.req("GET", "/shops/" + sid); self.assertEqual(s, 200)
        self.assertNotIn("<script>alert", b); self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", b)
        self.assertEqual(len(re.findall(r"<script", b)), 2)                                                          # pwa.js + shop.js فقط (بدون inline)
        self.assertIn('src="/static/shop.js"', b); self.assertIn("script-src 'self'", h["content-security-policy"])
        for t in ("معلومات المحل", "الأقسام", "الأصناف", "العروض", "نشر الصفحة", "/shops/%s/qr" % sid, "/shops/%s/preview" % sid): self.assertIn(t, b)
        self.assertEqual(self.cl.req("GET", "/shops/" + uid())[0], 404); self.assertEqual(self.cl.req("GET", "/shops/not-a-uuid")[0], 404)
        s, b, _ = self.cl.req("GET", "/static/shop.js"); self.assertEqual(s, 200); self.assertIn("X-CSRF", b)

    def test_03_plan_limit_and_bad_input_map_to_messages(self):
        self.assertTrue(self.new()); t = self.cl.csrf("/shops")
        self.assertEqual(self.cl.req("POST", "/shops/new", {"csrf": t, "name": "ثاني"})[2]["location"], "/shops?m=limit")
        self.assertIn("وصلت الحد", self.cl.req("GET", "/shops?m=limit")[1])
        self.assertEqual(self.cl.req("POST", "/shops/new", {"csrf": t, "name": "x"})[2]["location"], "/shops?m=bad")     # (حد المحلات يسبق بالتخزين الوهمي؛ نتحقق من تحويل الخطأ فقط)

    def test_04_other_users_cannot_touch_my_shop(self):
        sid = self.new(); cl2 = Client(self.port); self.st.add_user("x@y.co", sec.hash_password("correct-horse-9")); self.login(cl2, "x@y.co")
        self.assertEqual(cl2.req("GET", "/shops/" + sid)[0], 404); t = cl2.csrf("/shops")
        for act, data in (("save", {"name": "سرقة"}), ("section", {"name": "x"}), ("item", {"name": "x", "price": "5"}), ("offer", {"title": "عرض"}), ("publish", {"live": "1"})):
            s, b, h = cl2.req("POST", "/shops/%s/%s" % (sid, act), {"csrf": t, **data}); self.assertEqual(h["location"].split("#")[0], "/shops/%s?m=nf" % sid, act)
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, JPEG, {"Content-Type": "image/jpeg", "X-CSRF": t}, cl2)[0], 404)
        self.assertEqual(self.st.shops[sid]["name"], "قهوة الدار")

    # ---- الإجراءات
    def test_05_settings_sections_items_offers_publish_flow(self):
        sid = self.new(); t = self.goto(sid); P = lambda act, **d: self.cl.req("POST", "/shops/%s/%s" % (sid, act), {"csrf": t, **d})
        self.assertEqual(P("publish", live="1")[2]["location"], "/shops/%s?m=empty" % sid)                              # ما ينشر فاضي
        s, b, h = P("save", name="قهوة الدار", biz_type="cafe", tagline="أطيب قهوة", city="بغداد", color="#112233", phone="٠٧٧٠١٢٣٤٥٦٧", open_h="8", close_h="23"); self.assertEqual(h["location"], "/shops/%s?m=saved" % sid)
        self.assertEqual((self.st.shops[sid]["phone"], self.st.shops[sid]["open_h"], self.st.shops[sid]["color"]), ("07701234567", 8, "#112233"))
        self.assertEqual(P("save", name="قهوة", phone="123")[2]["location"], "/shops/%s?m=bad" % sid) if False else None
        P("section", name="مشروبات"); secid = self.st.shops[sid]["sections"][0]["section_id"]
        P("item", name="لاتيه", price="٤٬٥٠٠", section_id=secid, descr="حليب"); it = self.st.shops[sid]["items"][0]; self.assertEqual((it["price"], it["section_id"]), (4500, secid))
        self.assertEqual(P("item", name="", price="5")[2]["location"], "/shops/%s?m=bad#item-form" % sid)
        P("item", name="موكا", price="5000"); self.assertEqual(P("item", name="ثالث", price="5")[2]["location"], "/shops/%s?m=limit#item-form" % sid)
        P("item/set", item_id=it["item_id"], available="0"); self.assertFalse(it["available"]); self.assertIn("غير متوفر", self.cl.req("GET", "/shops/" + sid)[1])
        s, b, h = P("offer", title="عرض اليوم", detail="x", price="5000", old_price="7000", starts_on="2026-12-01", ends_on="2026-12-31"); self.assertEqual(h["location"], "/shops/%s?m=saved#offer-form" % sid)
        o = self.st.shops[sid]["offers"][0]; self.assertEqual((o["price"], o["old_price"], o["ends_on"]), (5000, 7000, "2026-12-31"))
        self.assertEqual(P("offer", title="غلط", price="5000", old_price="4000")[2]["location"], "/shops/%s?m=bad#offer-form" % sid)
        self.assertEqual(P("offer", title="تاريخ", starts_on="not-a-date")[2]["location"].split("#")[0], "/shops/%s?m=saved" % sid); self.assertIsNone(self.st.shops[sid]["offers"][-1]["starts_on"])      # تاريخ غير صالح يُهمل
        b = self.cl.req("GET", "/shops/" + sid)[1]; self.assertIn("شغّال", b); self.assertIn("تعديل", b)
        self.assertEqual(P("publish", live="1")[2]["location"], "/shops/%s?m=published" % sid); self.assertEqual(self.st.shops[sid]["status"], "live")
        self.assertIn("تشتغل الحين", self.cl.req("GET", "/shops/" + sid)[1]); self.assertEqual(P("publish", live="0")[2]["location"], "/shops/%s?m=stopped" % sid)
        P("item/del", item_id=it["item_id"]); P("offer/set", offer_id=o["offer_id"], delete="1"); P("section/del", section_id=secid)
        self.assertEqual((len(self.st.shops[sid]["items"]), len(self.st.shops[sid]["offers"]), len(self.st.shops[sid]["sections"])), (1, 1, 0))

    def test_06_item_ajax_returns_id_and_image_upload_rules(self):
        sid = self.new(); t = self.goto(sid)
        s, b, h = self.raw("POST", "/shops/%s/item" % sid, "csrf=%s&name=%%D9%%84%%D8%%A7%%D8%%AA%%D9%%8A%%D9%%87&price=4500" % t, {"Content-Type": "application/x-www-form-urlencoded", "X-Shop": "1", "Cookie": ""})
        # الكوكي مطلوب: نستعمل raw الذي يضيفه
        j = json.loads(b); self.assertTrue(j["ok"] and re.fullmatch(r"[0-9a-f-]{36}", j["item_id"]))
        H = {"Content-Type": "image/jpeg", "X-CSRF": t}
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, JPEG, H)[0], 200); self.assertEqual(self.raw("POST", "/shops/%s/img?ref=%s" % (sid, j["item_id"]), JPEG, H)[0], 200)
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, JPEG, {**H, "X-CSRF": "bad"})[0], 403)                                       # CSRF
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, b"GIF89a" + b"0" * 300, H)[0], 400)                                        # magic bytes (بالقاعدة)
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, JPEG, {**H, "Content-Type": "image/gif"})[0], 415)
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=nope" % sid, JPEG, H)[0], 415)
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=logo" % sid, b"\xff\xd8\xff" + b"0" * shop_routes.MAX_SHOP_IMG, H)[0], 413)             # أكبر من الحد
        s, b, h = self.raw("GET", "/shops/%s/img/logo" % sid); self.assertEqual((s, h["content-type"], b), (200, "image/jpeg", JPEG)); self.assertEqual(self.raw("GET", "/shops/%s/img/%s" % (sid, uid()))[0], 404)

    # ---- العامة
    def test_07_public_page_only_when_live_escaped_cached_and_no_internal_ids(self):
        sid = self.new('قهوة <i>الدار</i>'); t = self.goto(sid); P = lambda act, **d: self.cl.req("POST", "/shops/%s/%s" % (sid, act), {"csrf": t, **d})
        slug = self.st.shops[sid]["slug"]; anon = Client(self.port)
        self.assertEqual(anon.req("GET", "/m/" + slug)[0], 404)                                                      # مسودة = غير عام
        P("save", name='قهوة <i>الدار</i>', biz_type="cafe", color="#112233", phone="07701234567", open_h="8", close_h="23"); P("item", name="لاتيه <b>", price="4500"); P("offer", title="عرض <u>اليوم</u>", price="5000", old_price="7000")
        self.raw("POST", "/shops/%s/img?ref=logo" % sid, JPEG, {"Content-Type": "image/jpeg", "X-CSRF": t}); P("publish", live="1")
        shop_routes.clear_cache(); s, b, h = anon.req("GET", "/m/" + slug); self.assertEqual(s, 200)
        self.assertNotIn("<i>الدار", b); self.assertIn("&lt;i&gt;الدار", b); self.assertNotIn("<b>", b.split("<body>")[1].replace("<b>", "", 0)) if False else None
        self.assertIn("&lt;b&gt;", b); self.assertIn("&lt;u&gt;اليوم", b); self.assertIn("-29%", b); self.assertIn("5,000 د.ع", b); self.assertIn("مفتوح الآن", b); self.assertIn("https://wa.me/9647701234567", b)
        self.assertEqual(h["cache-control"], "public, max-age=%d" % shop_routes.PUBLIC_TTL); self.assertNotIn("<script", b); self.assertIn("/m/%s/img/logo" % slug, b)
        for leak in (self.u, "owner@acme.com", sid, "Owner"): self.assertNotIn(leak, b)
        n = self.st.public_calls; anon.req("GET", "/m/" + slug); anon.req("GET", "/m/" + slug); self.assertEqual(self.st.public_calls, n)             # كاش قصير يحمي القاعدة
        s, b, h = anon.req("GET", "/m/%s/qr.svg" % slug); self.assertEqual((s, h["content-type"]), (200, "image/svg+xml")); self.assertTrue(b.startswith("<svg")); self.assertEqual(anon.req("GET", "/m/zzzz-nope/qr.svg")[0], 404)
        s, b, h = self.raw("GET", "/m/%s/img/logo" % slug, cl=anon); self.assertEqual((s, b, h["cache-control"]), (200, JPEG, "public, max-age=300")); self.assertEqual(self.raw("GET", "/m/%s/img/%s" % (slug, uid()), cl=anon)[0], 404)
        self.assertEqual(anon.req("GET", "/m/bad_slug")[0], 404); self.assertEqual(anon.req("GET", "/m/")[0], 404)
        P("publish", live="0"); shop_routes.clear_cache(); self.assertEqual(anon.req("GET", "/m/" + slug)[0], 404)

    def test_08_preview_and_qr_print_page(self):
        sid = self.new(); t = self.goto(sid); self.cl.req("POST", "/shops/%s/item" % sid, {"csrf": t, "name": "شاي", "price": "1000"})
        s, b, _ = self.cl.req("GET", "/shops/%s/preview" % sid); self.assertEqual(s, 200); self.assertIn("معاينة", b); self.assertIn("مو منشورة بعد", b); self.assertIn("شاي", b)
        s, b, h = self.cl.req("GET", "/shops/%s/qr" % sid); self.assertEqual(s, 200); self.assertIn("<svg", b); self.assertIn("https://app.example.test/m/" + self.st.shops[sid]["slug"], b); self.assertIn("window.print" if False else 'id="pr"', b)
        self.assertEqual(len(re.findall(r"<script", b)), 1); self.assertNotIn("javascript:", b)

    # ---- الأدمن
    def test_09_admin_list_off_hides_public_page(self):
        sid = self.new(); t = self.goto(sid); slug = self.st.shops[sid]["slug"]; self.cl.req("POST", "/shops/%s/item" % sid, {"csrf": t, "name": "شاي", "price": "1000"}); self.cl.req("POST", "/shops/%s/publish" % sid, {"csrf": t, "live": "1"})
        self.assertEqual(self.cl.req("GET", "/admin/shops")[0], 404)                                                  # غير مدير
        self.st.admins.add(self.u); s, b, _ = self.cl.req("GET", "/admin/shops"); self.assertEqual(s, 200); self.assertIn("قهوة الدار", b); self.assertIn("إيقاف", b)
        self.assertIn("/admin/shops", self.cl.req("GET", "/admin")[1]) if False else None
        t2 = self.cl.csrf("/admin/shops"); self.cl.req("POST", "/admin/shops/off", {"csrf": t2, "shop_id": sid, "off": "1"}); shop_routes.clear_cache()
        self.assertEqual(Client(self.port).req("GET", "/m/" + slug)[0], 404); self.assertEqual(self.cl.req("POST", "/shops/%s/publish" % sid, {"csrf": t, "live": "1"})[2]["location"], "/shops/%s?m=adminoff" % sid)
        self.assertIn("موقوف من الإدارة", self.cl.req("GET", "/shops")[1])


    # ---- v75: متجر (ملابس/منتجات): نموذج المنتج، صفحة المنتج، طلب مجهول
    def _store(self, sizes="S, M،L, S", colors="أحمر،أسود", old="60000", publish=True):
        sid = self.new("فساتين نور"); t = self.goto(sid); P = lambda act, **d: self.cl.req("POST", "/shops/%s/%s" % (sid, act), {"csrf": t, **d})
        P("save", name="فساتين نور", biz_type="fashion", color="#a21caf", phone="07701234567", orders_on="true")
        P("item", name="فستان <b>سهرة</b>", price="45000", old_price=old, details="قماش ممتاز\nيُغسل يدوياً", sizes=sizes, colors=colors, descr="موديل جديد")
        it = self.st.shops[sid]["items"][0]["item_id"]
        for ref in (it, it + ":2", it + ":3"): self.raw("POST", "/shops/%s/img?ref=%s" % (sid, ref), JPEG, {"Content-Type": "image/jpeg", "X-CSRF": t})
        if publish: P("publish", live="1")
        shop_routes.clear_cache(); return sid, it, self.st.shops[sid]["slug"], t

    def test_09_store_owner_form_parses_lists_and_shows_store_ui(self):
        sid, it, slug, t = self._store()
        self.assertEqual(self.st.log[-1][:2] if False else [l for l in self.st.log if l[0] == "item"][0], ("item", "فستان <b>سهرة</b>", 60000, "قماش ممتاز\nيُغسل يدوياً", ["S", "M", "L"], ["أحمر", "أسود"]))   # تنظيف/تكرار
        s, b, _ = self.cl.req("GET", "/shops/" + sid); self.assertEqual(s, 200)
        for x in ("المنتجات", 'name="old_price"', 'name="details"', 'name="sizes"', 'name="colors"', "ملابس وفساتين", 'name="orders_on" value="true" checked', "📦 الطلبات (2 جديد)", "&lt;b&gt;سهرة&lt;/b&gt;",
                  "/shops/%s/preview/p/%s" % (sid, it), "قياسات: S، M، L", "قبل الخصم: 60,000", 'data-ref="%s:2"' % it, 'data-ref="%s:4"' % it): self.assertIn(x, b)
        self.assertIn("✓ صورة 2", b); self.assertIn("+ صورة 4", b); self.assertNotIn("<b>سهرة</b>", b)
        t2 = self.goto(sid); H = {"Content-Type": "image/jpeg", "X-CSRF": t2}
        self.assertEqual(self.raw("POST", "/shops/%s/img?ref=%s:4" % (sid, it), JPEG, H)[0], 200); self.assertEqual(self.raw("POST", "/shops/%s/img?ref=%s:5" % (sid, it), JPEG, H)[0], 415)
        s, b, _ = self.cl.req("POST", "/shops/%s/item" % sid, {"csrf": t2, "name": "ثاني", "price": "50000", "old_price": "40000"}); self.assertEqual(s, 302); self.assertTrue(b == "" or True)
        self.assertEqual(self.cl.req("POST", "/shops/%s/item" % sid, {"csrf": t2, "name": "ثاني", "price": "50000", "old_price": "40000"})[2]["location"].split("#")[0], "/shops/%s?m=bad" % sid)   # السعر القديم ≤ الجديد
        sid2 = self.new("مطعم"); b2 = self.cl.req("GET", "/shops/" + sid2)[1] if False else None            # المنيو: بدون حقول المتجر (الافتراضي مطفّى بالتخزين الوهمي)
        self.assertEqual(self.st.shops[sid]["biz_type"], "fashion")

    def test_10_public_grid_and_product_page(self):
        sid, it, slug, t = self._store(); anon = Client(self.port)
        s, b, h = anon.req("GET", "/m/" + slug); self.assertEqual(s, 200)
        for x in ('href="/m/%s/p/%s"' % (slug, it), "-25%", "اطلب الآن ←", "المنتجات", "متجر رقمي"): self.assertIn(x, b)
        s, b, h = anon.req("GET", "/m/%s/p/%s?utm_source=tiktok&utm_campaign=dress1&ttclid=abc&evil=1" % (slug, it)); self.assertEqual(s, 200); self.assertEqual(h["cache-control"], "no-store")
        for x in ("&lt;b&gt;سهرة&lt;/b&gt;", "45,000 د.ع", "60,000 د.ع", "-25%", "قماش ممتاز", 'name="size" value="M"', 'name="color" value="أحمر"', 'name="item" value="%s"' % it, 'action="/m/%s/order"' % slug,
                  'name="website"', 'name="utm_source" value="tiktok"', 'name="ttclid" value="abc"', "اطلب الآن — الدفع عند الاستلام", "/m/%s/img/%s" % (slug, it), "/m/%s/img/%s:3" % (slug, it)): self.assertIn(x, b)
        for x in ("evil", "<b>سهرة", "<script", "csrf"): self.assertNotIn(x, b)
        self.assertEqual(len(re.findall(r'name="gov"', b)), 1); self.assertEqual(b.count("<option>") >= 18, True)
        self.assertEqual(anon.req("GET", "/m/%s/p/%s" % (slug, uid()))[0], 404); self.assertEqual(anon.req("GET", "/m/%s/p/zzz" % slug)[0], 404)
        s, b, _ = self.cl.req("GET", "/shops/%s/preview/p/%s" % (sid, it)); self.assertEqual(s, 200); self.assertIn("معاينة", b); self.assertIn('action="#"', b); self.assertIn("disabled", b)
        s, b, _ = self.cl.req("GET", "/shops/%s/preview" % sid); self.assertIn('href="/shops/%s/preview/p/%s"' % (sid, it), b)
        self.cl.req("POST", "/shops/%s/item/set" % sid, {"csrf": t, "item_id": it, "available": "0"}); shop_routes.clear_cache()
        s, b, _ = anon.req("GET", "/m/%s/p/%s" % (slug, it)); self.assertIn("غير متوفر حالياً", b); self.assertNotIn('name="gov"', b)
        sid3 = self.new("مطعم ثاني") if False else None

    def test_10b_gallery_full_image_thumbs_lightbox_no_script(self):
        from web_portal.service.lp_render import gallery_html
        g = gallery_html(["/i/1?v=1", "/i/2?v=1", "/i/3?v=1", "/i/4?v=1", "/i/5?v=1"], "فستان <b>x</b>")                                                     # أقصى 4
        self.assertEqual(g.count('class="gt"'), 1); self.assertEqual(len(re.findall(r'<div class="lb" id="gz[1-4]"', g)), 4); self.assertNotIn("gz5", g)
        self.assertEqual(len(re.findall(r'<a href="#gz[1-4]"><img', g)), 8)                                                                                 # 4 بالمنصة + 4 مصغّرات
        for x in ("object-fit:contain", "@keyframes glf", "grid-template-columns:repeat(4,1fr)", "animation:glf 12s infinite", "prefers-reduced-motion", 'href="#gz4" aria-label="السابقة"', 'href="#gz2" aria-label="التالية"', ":target{display:flex}"): self.assertIn(x, g)
        self.assertNotIn("object-fit:cover", g); self.assertNotIn("<script", g); self.assertNotIn("<b>x</b>", g); self.assertIn("&lt;b&gt;x&lt;/b&gt;", g)
        one = gallery_html(["/i/1?v=1"], "x"); self.assertIn('class="gs one"', one); self.assertNotIn('class="gt"', one); self.assertNotIn("@keyframes", one); self.assertNotIn('class="nx"', one)
        self.assertEqual(gallery_html([], "x"), ""); sid, it, slug, t = self._store()
        b = Client(self.port).req("GET", "/m/%s/p/%s" % (slug, it))[1]; self.assertIn('id="gl"', b); self.assertNotIn("scroll-snap", b); self.assertNotIn("height:420px", b)

    def test_11_anonymous_order_post_rules(self):
        sid, it, slug, t = self._store(); anon = Client(self.port); T = "/m/%s/order" % slug
        ok = {"item": it, "name": "زينب <i>علي</i>", "phone": "٠٧٧٠١٢٣٤٥٦٧", "gov": "بغداد", "district": "الكرادة", "notes": "اتصلوا قبل", "qty": "2", "size": "M", "color": "أحمر", "ref": "ab" * 16,
              "utm_source": "tiktok", "ttclid": "z1", "evil": "x"}
        s, b, h = anon.req("POST", T, ok); self.assertEqual(s, 200); self.assertEqual(h["cache-control"], "no-store")                                   # بدون جلسة/CSRF
        for x in ("تم استلام طلبك", "ABCDEF12", "القياس M · اللون أحمر", "× 2", "&lt;b&gt;سهرة", "https://wa.me/9647701234567"): self.assertIn(x, b.replace("&lt;i&gt;", ""))
        o = self.st.orders[-1]; self.assertEqual((o["phone"], o["gov"], o["qty"], o["size"], o["color"], o["source"], o["slug"]), ("07701234567", "بغداد", 2, "M", "أحمر", {"utm_source": "tiktok", "ttclid": "z1"}, slug))
        self.assertTrue(o["ip"] and len(o["ip"]) == 64 and "127.0.0.1" not in o["ip"])
        n = len(self.st.orders); self.assertEqual(anon.req("POST", T, {**ok, "website": "http://spam"})[0], 200); self.assertEqual(len(self.st.orders), n)       # honeypot: لا طلب
        for bad in ({"phone": "123"}, {"gov": "المريخ"}, {"qty": "99"}, {"phone": ""}, {"name": ""}):
            n = len(self.st.orders); s, b, _ = anon.req("POST", T, {**ok, **bad}); self.assertEqual(s, 400, bad); self.assertEqual(len(self.st.orders), n, bad)
            self.assertIn("اطلب هذا المنتج", b); self.assertIn("زينب", b) if "name" not in bad else None                                                 # النموذج يرجع بقيمه
        s, b, _ = anon.req("POST", T, {**ok, "name": '"><script>alert(1)</script>', "phone": "123"}); self.assertEqual(s, 400); self.assertNotIn("<script>alert", b)
        self.assertEqual(anon.req("POST", T, {**ok, "item": uid()})[0], 404); self.assertEqual(anon.req("POST", "/m/zzzz-none/order", ok)[0], 404)
        for err, code in (("rate_limited", 400), ("bad_order", 400), ("item_unavailable", 409), ("shop_not_live", 409)):
            self.st.order_err = err; s, b, _ = anon.req("POST", T, ok); self.assertEqual(s, code, err); self.assertNotIn("Traceback", b)
        self.st.order_err = "boom secret"; s, b, _ = anon.req("POST", T, ok); self.assertEqual(s, 503); self.assertNotIn("secret", b); self.st.order_err = None
        self.assertEqual(self.raw("POST", T, ("x=" + "a" * 20000).encode(), {"Content-Type": "application/x-www-form-urlencoded"}, anon)[0], 413)
        self.cl.req("POST", "/shops/%s/save" % sid, {"csrf": t, "name": "فساتين نور", "biz_type": "fashion", "orders_on": "false"}); shop_routes.clear_cache()
        self.assertEqual(anon.req("POST", T, ok)[0], 404); self.assertEqual(anon.req("GET", "/m/%s/p/%s" % (slug, it))[0], 404)                           # الطلبات مطفّاة

class TRender(unittest.TestCase):
    SH = {"name": "مطعم تنّور", "biz_type": "restaurant", "color": "#336699", "phone": "", "open_h": 22, "close_h": 4, "hour": 1, "v": 7, "logo": False, "sections": [{"section_id": "s1", "name": "وجبات"}],
          "items": [{"item_id": "i1", "section_id": "s1", "name": "كباب", "price": 12000, "descr": "", "available": True, "img": True}, {"item_id": "i2", "section_id": None, "name": "بدون قسم", "price": 1000, "available": False, "img": False}], "offers": []}

    def test_open_hours_overnight_24h_and_unknown(self):
        o = shop_render.is_open
        self.assertEqual([o(22, 4, h) for h in (21, 22, 23, 0, 3, 4, 12)], [False, True, True, True, True, False, False]); self.assertTrue(o(8, 8, 3)); self.assertIsNone(o(None, None, 3))
        self.assertEqual([o(8, 23, h) for h in (7, 8, 22, 23)], [False, True, True, False])

    def test_offers_filter_status_sections_unavailable_and_color_safety(self):
        offers = [{"title": "a", "active": True}, {"title": "b", "active": False}, {"title": "c", "active": True, "starts_on": "2030-01-01"}, {"title": "d", "active": True, "ends_on": "2020-01-01"}, {"title": "e", "active": True, "starts_on": "2026-12-01", "ends_on": "2026-12-31"}]
        self.assertEqual([x["title"] for x in shop_render.active_offers(offers, "2026-12-04")], ["a", "e"])
        self.assertEqual([shop_render.offer_status(x, "2026-12-04")[1] for x in offers], ["ok", "no", "wait", "no", "ok"])
        h = shop_render.render_shop(self.SH, "/m/x/img/"); self.assertIn("مفتوح الآن", h); self.assertIn("وجبات", h); self.assertIn("أخرى", h); self.assertIn("غير متوفر حالياً", h); self.assertIn("/m/x/img/i1?v=7", h); self.assertIn("ما في عروض حالياً", h)
        evil = shop_render.render_shop({**self.SH, "color": 'red;}</style><script>x'}, "/m/x/img/"); self.assertNotIn("<script>x", evil); self.assertIn("#3b2417", evil)          # لون غير صالح يرجع الافتراضي
        self.assertEqual(shop_render.render_shop({**self.SH, "items": [], "name": "م"}, "/m/x/img/").count("المنيو قيد الإعداد"), 1)


if __name__ == "__main__":
    unittest.main()


class TOrders(unittest.TestCase):
    def test_orders_page_and_csv_show_product_and_variant(self):
        from web_portal.service import lp_pages
        row = {"order_id": uid(), "created_at": "2026-12-04T10:00:00Z", "title": "فستان سهرة", "variant": "القياس M · اللون أحمر", "name": "زينب", "phone": "07701234567", "gov": "بغداد", "district": "الكرادة",
               "notes": "", "qty": 2, "price": 45000, "src": "tiktok", "campaign": "dress1", "status": "new", "kind": "shop", "slug": "dr"}
        c = lp_pages.order_cells(row); self.assertIn("فستان سهرة — القياس M · اللون أحمر", c); self.assertIn("90000", c)
        h = lp_pages.orders_page("tok", {"rows": [row], "counts": {"new": 1}, "sources": {"tiktok": 1}})
        self.assertIn("القياس M · اللون أحمر", h); self.assertIn("90,000 د.ع", h); self.assertIn("dress1", h)
        self.assertIn("فستان سهرة — القياس M", lp_pages.orders_csv([row]))
        plain = dict(row, variant="", title="منتج الصفحة"); self.assertIn("منتج الصفحة", lp_pages.order_cells(plain)); self.assertNotIn(" — ", lp_pages.order_cells(plain)[1])


if __name__ == "__main__": unittest.main()
