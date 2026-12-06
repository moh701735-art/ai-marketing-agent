import base64, importlib.util, json, os, shutil, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("relay", os.path.join(ROOT, "pages_relay", "relay.py")); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
JPEG = b"\xff\xd8\xff" + b"\x00" * 300; PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 300; WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 300
SECRET = "S3cretSecretValue1234567890abcd"


def content(**k):
    d = {"title": "فستان صيفي", "desc": "قماش ممتاز", "business": "متجر ندى", "cta": "اطلب الآن", "delivery": "التوصيل لكل المحافظات", "phone": "07701234567", "price": 25000, "old_price": 35000, "tpl": 1,
         "bullets": ["توصيل سريع", "دفع عند الاستلام"], "govs": ["بغداد", "البصرة"], "ask_district": True, "ask_notes": True}
    d.update(k); return d


def b64(d): return base64.b64encode(d).decode()


class Central(BaseHTTPRequestHandler):
    log = []; mode = "ok"
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n)
        Central.log.append((self.path, body, self.headers.get("X-Ts"), self.headers.get("X-Sig")))
        code, out = {"ok": (200, b'{"ok": true}'), "bad": (400, b'{"error": "bad_order"}'), "dead": (404, b'{"error": "page_not_live"}'), "rate": (429, b'{"error": "rate_limited"}'), "boom": (500, b"x")}[Central.mode]
        self.send_response(code); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); R.DATA = cls.d; R.cfg.update(secret=SECRET, central="http://127.0.0.1:1", host="pages.example.com")
        cls.srv = R.ThreadingHTTPServer(("127.0.0.1", 0), R.H); cls.srv.daemon_threads = True; cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.cen = HTTPServer(("127.0.0.1", 0), Central); cls.cport = cls.cen.server_address[1]; threading.Thread(target=cls.cen.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close(); cls.cen.shutdown(); cls.cen.server_close(); shutil.rmtree(cls.d, ignore_errors=True)
    def setUp(self): Central.log.clear(); Central.mode = "ok"; R._hits.clear(); R.cfg["central"] = "http://127.0.0.1:%d" % self.cport; shutil.rmtree(R.queue_dir(), ignore_errors=True)

    def call(self, method, path, body=None, headers=None):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=body, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e: return e.code, e.read(), dict(e.headers)

    def signed(self, method, slug, payload=None, ts=None, key=None, raw=None):
        body = raw if raw is not None else (json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""); ts = ts or int(time.time())
        return self.call(method, "/internal/pages/" + slug, body, {"X-Ts": str(ts), "X-Sig": R.sign(key or R.keys()[0], ts, body), "Content-Type": "application/json"})

    def publish(self, slug="dress-abc123", c=None, images=None):
        return self.signed("PUT", slug, {"content": c or content(), "images": images if images is not None else [{"idx": 1, "mime": "image/jpeg", "b64": b64(JPEG)}, {"idx": 2, "mime": "image/png", "b64": b64(PNG)}]})

    def test_01_sign_verify_and_domain_separation(self):
        pk, ok = R.keys(); self.assertNotEqual(pk, ok); b = b"{}"; s = R.sign(pk, 1000, b)
        self.assertTrue(R.verify(pk, 1000, b, s, now=1100)); self.assertFalse(R.verify(pk, 1000, b, s, now=1400)); self.assertFalse(R.verify(ok, 1000, b, s, now=1000)); self.assertFalse(R.verify(pk, 1000, b"{ }", s, now=1000))
        self.assertFalse(R.verify(pk, "x", b, s)); self.assertFalse(R.verify(pk, 1000, b, "", now=1000))

    def test_02_publish_auth_validation_and_delete(self):
        self.assertEqual(self.call("PUT", "/internal/pages/dress-abc123", b"{}", {"X-Ts": str(int(time.time())), "X-Sig": "bad"})[0], 401)
        self.assertEqual(self.signed("PUT", "dress-abc123", {"content": content(), "images": []}, key=R.keys()[1])[0], 401)                                  # مفتاح الطلب ما ينشر
        self.assertEqual(self.signed("PUT", "dress-abc123", {"content": content(), "images": []}, ts=int(time.time()) - 900)[0], 401)
        for imgs in ([], [{"idx": 1, "mime": "image/jpeg", "b64": b64(PNG)}], [{"idx": 1, "mime": "image/svg+xml", "b64": b64(JPEG)}], [{"idx": 1, "mime": "image/jpeg", "b64": "!!!"}],
                     [{"idx": 1, "mime": "image/jpeg", "b64": b64(JPEG)}, {"idx": 1, "mime": "image/jpeg", "b64": b64(JPEG)}], [{"idx": 5, "mime": "image/jpeg", "b64": b64(JPEG)}],
                     [{"idx": i, "mime": "image/jpeg", "b64": b64(JPEG)} for i in (1, 2, 3, 4)] + [{"idx": 1, "mime": "image/jpeg", "b64": b64(JPEG)}], [{"idx": 1, "mime": "image/jpeg", "b64": b64(b"\xff\xd8\xff" + b"0" * 1048577)}]):
            self.assertEqual(self.publish(images=imgs)[0], 400)
        for bad in (content(title="a"), content(price="25"), content(price=0), content(old_price=10), content(tpl=9), content(govs=["لندن"]), content(govs=[]), content(phone="123"), content(bullets=["x"] * 6)):
            self.assertEqual(self.publish(c=bad)[0], 400)
        self.assertEqual(self.signed("PUT", "../etc/passwd", {"content": content(), "images": []})[0], 404)                                                   # slug سيئ
        self.assertEqual(self.signed("PUT", "BAD_slug!", {"content": content(), "images": []})[0], 400)
        self.assertEqual(self.publish()[0], 200); self.assertEqual(self.call("GET", "/dress-abc123")[0], 200)
        self.assertEqual(self.signed("DELETE", "dress-abc123")[0], 200); self.assertEqual(self.call("GET", "/dress-abc123")[0], 404); self.assertEqual(self.signed("DELETE", "dress-abc123")[0], 404)

    def test_03_page_render_escapes_csp_images_and_source_capture(self):
        c = content(title='<script>alert(1)</script>"x', desc="a<b>&c\nسطر", business="<img src=x onerror=1>", bullets=["<i>x</i>"], delivery="د<>")
        self.assertEqual(self.publish(c=c)[0], 200)
        st, body, h = self.call("GET", "/dress-abc123?utm_source=tiktok&utm_campaign=%22%3E%3Cx%3E&ttclid=T1&evil=1", headers={"Referer": "https://www.tiktok.com/some/path?x=1"})
        t = body.decode(); self.assertEqual(st, 200)
        for raw in ("<script>alert", "<img src=x", "<i>x</i>", "<b>&c"): self.assertNotIn(raw, t)
        self.assertIn("&lt;script&gt;", t); self.assertIn("-29%", t); self.assertIn("25,000", t); self.assertIn("35,000", t)
        self.assertIn('name="utm_source" value="tiktok"', t); self.assertIn('name="ttclid" value="T1"', t); self.assertNotIn("evil", t); self.assertIn('name="ref" value="www.tiktok.com"', t); self.assertIn('value="&quot;&gt;&lt;x&gt;"', t)
        csp = h["Content-Security-Policy"]; self.assertIn("img-src 'self'", csp); self.assertNotIn("script-src", csp); self.assertIn("default-src 'none'", csp); self.assertEqual(h["X-Content-Type-Options"], "nosniff"); self.assertNotIn("<script", t.lower().replace("&lt;script", ""))
        self.assertIn("<option value=\"بغداد\">", t); self.assertNotIn("النجف", t); self.assertIn('noindex', t); self.assertIn('property="og:image"', t); self.assertIn("pages.example.com", t); self.assertIn("wa.me/9647701234567", t)
        st, img, h2 = self.call("GET", "/dress-abc123/img/1"); self.assertEqual((st, h2["Content-Type"], img), (200, "image/jpeg", JPEG)); self.assertEqual(self.call("GET", "/dress-abc123/img/2")[2]["Content-Type"], "image/png")
        self.assertEqual(self.call("GET", "/dress-abc123/img/4")[0], 404); self.assertEqual(self.call("GET", "/dress-abc123/img/x")[0], 404); self.assertEqual(self.call("GET", "/nope-123456")[0], 404); self.assertEqual(self.call("GET", "/")[0], 404)
        self.assertEqual(self.call("GET", "/privacy")[0], 200); self.assertEqual(self.call("GET", "/healthz")[1], b"ok")
        for i, accent in ((1, "#e11d48"), (2, "#22c55e"), (3, "#ea580c")):
            self.publish(c=content(tpl=i)); self.assertIn(accent, self.call("GET", "/dress-abc123")[1].decode())
        self.publish(c=content(ask_district=False, ask_notes=False, phone="", old_price=None)); t2 = self.call("GET", "/dress-abc123")[1].decode(); self.assertNotIn('name="district"', t2); self.assertNotIn('name="notes"', t2); self.assertNotIn("wa.me", t2); self.assertNotIn("<s ", t2)

    def order(self, **k):
        f = {"name": "علي أحمد", "phone": "07701234567", "gov": "بغداد", "district": "الكرادة", "notes": "بعد الظهر", "qty": "2", "utm_source": "tiktok", "utm_campaign": "dress", "ref": "tiktok.com"}; f.update(k)
        from urllib.parse import urlencode
        return self.call("POST", "/dress-abc123/order", urlencode(f).encode(), {"Content-Type": "application/x-www-form-urlencoded", "X-Forwarded-For": "1.2.3.4"})

    def test_04_order_forwarded_signed_normalized_and_validated(self):
        self.publish(); st, body, _ = self.order(phone="٠٧٧٠١٢٣٤٥٦٧٨".replace("٨", ""))
        self.assertEqual(st, 200); self.assertIn("تم استلام طلبك", body.decode()); path, raw, ts, sig = Central.log[-1]; self.assertEqual(path, "/internal/order"); self.assertTrue(R.verify(R.keys()[1], ts, raw, sig))
        p = json.loads(raw); self.assertEqual((p["slug"], p["name"], p["phone"], p["gov"], p["qty"], p["district"]), ("dress-abc123", "علي أحمد", "07701234567", "بغداد", 2, "الكرادة")); self.assertEqual(p["source"], {"utm_source": "tiktok", "utm_campaign": "dress", "ref": "tiktok.com"})
        self.assertRegex(p["ref_id"], r"^[0-9a-f]{32}$"); self.assertRegex(p["ip_hash"], r"^[0-9a-f]{32}$"); self.assertNotIn("1.2.3.4", raw.decode())                  # IP ما يطلع خام
        self.order(phone="+964 770 123 4567"); self.assertEqual(json.loads(Central.log[-1][1])["phone"], "07701234567"); self.order(phone="7701234567"); self.assertEqual(json.loads(Central.log[-1][1])["phone"], "07701234567")
        n = len(Central.log); R._hits.clear()
        for kw in (dict(name="ا"), dict(phone="12345"), dict(phone="0201234567"), dict(gov="النجف"), dict(gov=""), dict(qty="0"), dict(qty="x"), dict(qty="99")):
            self.assertEqual(self.order(**kw)[0], 400)
        self.assertEqual(len(Central.log), n); R._hits.clear()                                                                                                       # الغلط ما يوصل المركزي
        self.assertEqual(self.order(website="http://spam")[0], 200); self.assertEqual(len(Central.log), n)                                                          # honeypot: نجاح شكلي بدون تمرير
        self.assertEqual(self.call("POST", "/nope-123456/order", b"a=1")[0], 404)

    def test_05_central_rejects_down_and_queue_retry_once(self):
        self.publish()
        for mode, code in (("bad", 400), ("dead", 400), ("rate", 400)): Central.mode = mode; self.assertEqual(self.order()[0], code)
        self.assertFalse(os.path.isdir(R.queue_dir()) and os.listdir(R.queue_dir()))                                                                              # الرفض ما ينحفظ
        Central.mode = "boom"; n = len(Central.log); st, body, _ = self.order(); self.assertEqual(st, 200); self.assertIn("تم استلام", body.decode()); self.assertEqual(len(os.listdir(R.queue_dir())), 1)
        self.assertEqual(R.drain_queue(), 0); self.assertEqual(len(os.listdir(R.queue_dir())), 1)                                                                   # لسا خربان: يبقى بالطابور
        Central.mode = "ok"; self.assertEqual(R.drain_queue(), 1); self.assertEqual(os.listdir(R.queue_dir()), [])
        refs = [json.loads(x[1])["ref_id"] for x in Central.log[n:]]; self.assertEqual(len(set(refs[-2:])), 1)                                                      # نفس ref_id بإعادة المحاولة (المركزي يمنع التكرار)
        R.cfg["central"] = "http://127.0.0.1:1"; self.assertEqual(self.order()[0], 200); self.assertEqual(len(os.listdir(R.queue_dir())), 1)                         # المركزي مطفي ← طابور
        R.cfg["central"] = "http://127.0.0.1:%d" % self.cport; old = time.time() - 4 * 86400; p = os.path.join(R.queue_dir(), os.listdir(R.queue_dir())[0]); os.utime(p, (old, old)); R.drain_queue(); self.assertEqual(os.listdir(R.queue_dir()), [])   # أقدم من 3 أيام يُحذف

    def test_06_rate_limit_per_ip(self):
        self.publish(); R._hits.clear(); codes = [self.order()[0] for _ in range(10)]; self.assertEqual(codes[:8], [200] * 8); self.assertEqual(codes[8:], [429, 429])
        self.assertTrue(R.rate_ok("9.9.9.9", now=1000)); self.assertEqual(R.norm_phone("٠٧٧٠١٢٣٤٥٦٧"), "07701234567")


    # ---- v79c: بكسل تيك توك بصفحة الهبوط (اختياري، بدون بكسل = نفس السلوك القديم حرفياً)
    PX = "CABCDEFGH1234567XYZ9"

    def test_09_pixel_page_extends_csp_only_for_pixel_pages_and_injects_same_origin_script(self):
        self.assertEqual(self.publish(slug="plain-abc123")[0], 200); st, body, h = self.call("GET", "/plain-abc123"); t = body.decode()
        self.assertEqual(h["Content-Security-Policy"], R.HEADERS["Content-Security-Policy"]); self.assertNotIn("<script", t); self.assertNotIn("tiktok", h["Content-Security-Policy"])        # بدون بكسل: لا سكربت ولا تغيير CSP
        self.assertEqual(self.publish(slug="px-abc123", c=content(tt_pixel=self.PX))[0], 200); st, body, h = self.call("GET", "/px-abc123"); t = body.decode()
        self.assertEqual(st, 200); self.assertEqual(h["Content-Security-Policy"], R.PX_CSP)
        self.assertIn("script-src 'self' https://analytics.tiktok.com", h["Content-Security-Policy"]); self.assertIn("default-src 'none'", h["Content-Security-Policy"]); self.assertNotIn("unsafe-inline'; script", h["Content-Security-Policy"])
        self.assertIn('<script src="/_px.js" data-code="%s" data-evt="view" data-cid="px-abc123" data-val="25000" data-cur="IQD" defer></script>' % self.PX, t); self.assertEqual(t.count("<script"), 1); self.assertNotIn("PlaceAnOrder", t)       # سكربت واحد من نفس الموقع، بدون inline
        st, js, h = self.call("GET", "/_px.js"); self.assertEqual(st, 200); self.assertIn("javascript", h["Content-Type"]); j = js.decode()
        self.assertIn("analytics.tiktok.com/i18n/pixel/events.js", j); self.assertIn("PlaceAnOrder", j); self.assertIn("ViewContent", j)
        for call in (".identify(", "q.identify", "phone_number", "email", "address", "first_name"): self.assertNotIn(call, j)       # ما نستدعي identify ولا نرسل بيانات شخصية (identify بالقائمة فقط كاسم دالة قياسي)
        self.assertEqual(self.call("GET", "/_px.js", headers={"Referer": "x"})[0], 200)

    def test_10_order_success_fires_order_event_once_with_event_id_and_no_pii(self):
        self.publish(slug="dress-abc123", c=content(tt_pixel=self.PX)); st, body, h = self.order(); t = body.decode()
        self.assertEqual(st, 200); self.assertIn("تم استلام طلبك", t); self.assertEqual(h["Content-Security-Policy"], R.PX_CSP)
        m = __import__("re").search(r'<script src="/_px.js" data-code="([A-Z0-9]+)" data-evt="order" data-oid="([0-9a-f]{32})" data-cid="dress-abc123" data-val="50000" data-cur="IQD" defer></script>', t); self.assertTrue(m, t[-400:]); self.assertEqual(m.group(1), self.PX)
        sent = json.loads(Central.log[0][1].decode()); self.assertEqual(sent["ref_id"], m.group(2))                       # event_id = رقم الطلب نفسه (تيك توك يمنع التكرار)
        for pii in ("علي", "07701234567", "الكرادة", "بغداد"): self.assertNotIn(pii, t)                                   # لا اسم ولا هاتف ولا عنوان بالصفحة/الوسم
        self.assertEqual(t.count("<script"), 1)
        Central.log.clear(); Central.mode = "boom"; st, body, _ = self.order(); self.assertIn('data-evt="order"', body.decode())            # الطلب انحفظ بالطابور = نجاح للزبون
        Central.mode = "bad"; st, body, h = self.order(); self.assertEqual(st, 400); self.assertNotIn("<script", body.decode()); self.assertNotEqual(h["Content-Security-Policy"], R.PX_CSP)       # فشل = لا حدث
        Central.mode = "ok"; self.publish(slug="dress-abc123"); st, body, h = self.order(); self.assertNotIn("<script", body.decode()); self.assertEqual(h["Content-Security-Policy"], R.HEADERS["Content-Security-Policy"])
        self.publish(slug="dress-abc123", c=content(tt_pixel=self.PX)); R._hits.clear(); st, body, _ = self.order(website="bot"); self.assertNotIn("<script", body.decode())     # honeypot = بدون حدث

    def test_11_pixel_validation_rejects_anything_but_code_and_never_trusts_markup(self):
        for bad in ("abcd1234", "SHORT", "A" * 33, 'ABC12345"><script>', "ABC 12345X", "ABCDEFGH<b>", 12345678, ["ABCDEFGH12"]):
            self.assertEqual(self.publish(c=content(tt_pixel=bad))[0], 400, bad)
        self.assertEqual(self.publish(c=content(tt_pixel=""))[0], 200); self.assertNotIn("tt_pixel", R.load_page("dress-abc123")["content"])        # فاضي = بدون الحقل
        self.assertEqual(self.publish(c=content(tt_pixel=self.PX))[0], 200); self.assertEqual(R.load_page("dress-abc123")["content"]["tt_pixel"], self.PX)
        self.assertEqual(R.px_tag('X"><script>alert(1)</script>'), ""); self.assertEqual(R.px_tag("abcdefgh"), "")
        self.assertIn("event_id", R.PX_JS); self.assertNotIn("innerHTML", R.PX_JS); self.assertNotIn("document.write", R.PX_JS); self.assertNotIn("eval(", R.PX_JS)


    def test_12_pixel_events_carry_content_id_and_value_from_stored_price_not_from_form(self):
        j = R.PX_JS; self.assertIn("content_id", j); self.assertIn("contents", j); self.assertIn("ev.value = val", j); self.assertIn("ev.currency = cur", j); self.assertIn("data-cid", j)
        self.publish(slug="dress-abc123", c=content(tt_pixel=self.PX, price=10000)); R._hits.clear()
        st, body, _ = self.order(qty="3", price="1", val="1", data_val="1"); t = body.decode(); self.assertEqual(st, 200); self.assertIn('data-val="30000" data-cur="IQD"', t)      # السعر المخزّن × الكمية، مو من الفورم
        self.assertEqual(R.px_tag(self.PX, "view", cid="BAD cid!", val="x"), '<script src="/_px.js" data-code="%s" data-evt="view" defer></script>' % self.PX)
        self.assertEqual(R.px_tag(self.PX, "view", cid="shop-7ab497", val=0).count("data-val"), 0); self.assertEqual(R.px_tag(self.PX, "order", "ab", cid="shop-7ab497", val=-5).count("data-val"), 0)
        self.assertIn('data-cid="shop-7ab497"', R.px_tag(self.PX, "view", cid="shop-7ab497", val=5)); self.assertNotIn("<", R.px_tag(self.PX, "order", 'x"><b>', cid="shop-7ab497", val=5).split(">", 1)[1].split("</script")[0])


if __name__ == "__main__": unittest.main()
