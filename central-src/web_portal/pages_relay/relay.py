"""خدمة صفحات الهبوط العامة (v55): تشتغل على السيرفر الثاني خلف Reverse Proxy (https://pages.<دومين>/<slug>).
- تعرض صفحات منتج (HTML يُولَّد بالخادم، كل النصوص escape، CSP صارم بدون سكربتات) من ملفات على volume.
- تستقبل نشر/حذف الصفحات من عامل المركزي (PUT/DELETE /internal/pages/<slug>) بتوقيع HMAC.
- تستقبل طلبات الزبائن (POST /<slug>/order) وتمرّرها للمركزي (POST /internal/order بتوقيع HMAC)؛ لو المركزي ما رد تخزّن الطلب بطابور وتعيد المحاولة.
سر واحد PAGES_SECRET ← مفتاحان: نشر (publish) وطلب (order) بفصل نطاق، ما يتشاركان.
"""
import base64, hashlib, hmac, html, json, os, re, secrets, shutil, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

DATA = os.environ.get("PAGES_DATA", "/data")
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{3,38}[a-z0-9]")
PHONE_RE = re.compile(r"07[3-9][0-9]{8}")
GOVS = ("بغداد", "البصرة", "نينوى", "أربيل", "السليمانية", "دهوك", "كركوك", "الأنبار", "ديالى", "صلاح الدين", "بابل", "كربلاء", "النجف", "القادسية", "ذي قار", "ميسان", "المثنى", "واسط")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MAX_PUBLIC, MAX_INTERNAL, MAX_IMG = 8192, 6_700_000, 1_048_576
HEADERS = {"Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
           "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "strict-origin-when-cross-origin"}
cfg = {"secret": os.environ.get("PAGES_SECRET", ""), "central": os.environ.get("PAGES_CENTRAL_URL", "").rstrip("/"), "host": os.environ.get("PAGES_HOST", "")}
_hits = {}; _hits_lock = threading.Lock()


# ---------- توقيع ----------
def derive(secret, label): return hmac.new(secret.encode(), label.encode(), hashlib.sha256).hexdigest()
def sign(key_hex, ts, body): return hmac.new(key_hex.encode(), str(ts).encode() + b"." + (body or b""), hashlib.sha256).hexdigest()


def verify(key_hex, ts, body, sig, now=None, skew=300):
    try: t = int(ts)
    except (TypeError, ValueError): return False
    if abs((now if now is not None else time.time()) - t) > skew: return False
    return hmac.compare_digest(sign(key_hex, t, body), str(sig or ""))


def keys(): return derive(cfg["secret"], "pages-publish-v1"), derive(cfg["secret"], "pages-order-v1")


# ---------- تخزين ----------
def page_dir(slug): return os.path.join(DATA, "pages", slug)
def load_page(slug):
    if not SLUG_RE.fullmatch(slug or ""): return None
    try:
        with open(os.path.join(page_dir(slug), "page.json"), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return None


def magic_ok(mime, d):
    return {"image/jpeg": d[:3] == b"\xff\xd8\xff", "image/png": d[:8] == b"\x89PNG\r\n\x1a\n", "image/webp": d[:4] == b"RIFF" and d[8:12] == b"WEBP"}.get(mime, False)


def clean_content(c):
    """تحقق خفيف (المركزي هو المرجع، هذا دفاع إضافي): يرجّع قاموس نظيف أو يرفع ValueError."""
    if not isinstance(c, dict): raise ValueError("content")
    def s(k, lo, hi, d=""):
        v = str(c.get(k, d) or "").strip()
        if CTRL.search(v) or not lo <= len(v) <= hi: raise ValueError(k)
        return v
    price = c.get("price"); old = c.get("old_price")
    if not isinstance(price, int) or isinstance(price, bool) or not 1 <= price <= 999_999_999: raise ValueError("price")
    if old is not None and (not isinstance(old, int) or isinstance(old, bool) or old <= price or old > 999_999_999): raise ValueError("old_price")
    tpl = c.get("tpl", 1)
    if tpl not in (1, 2, 3): raise ValueError("tpl")
    bul = c.get("bullets") or []
    if not isinstance(bul, list) or len(bul) > 5 or any(not isinstance(b, str) or len(b) > 100 or CTRL.search(b) for b in bul): raise ValueError("bullets")
    govs = c.get("govs") or []
    if not isinstance(govs, list) or not govs or any(g not in GOVS for g in govs): raise ValueError("govs")
    phone = str(c.get("phone") or "").strip()
    if phone and not PHONE_RE.fullmatch(phone): raise ValueError("phone")
    if c.get("tt_pixel") not in (None, "") and not isinstance(c.get("tt_pixel"), str): raise ValueError("tt_pixel")
    px = str(c.get("tt_pixel") or "").strip()      # v79c: كود بكسل تيك توك (حروف كبيرة وأرقام 8–32) أو فاضي؛ أي شي ثاني = رفض
    if px and not re.fullmatch(r"[A-Z0-9]{8,32}", px): raise ValueError("tt_pixel")
    out = {"title": s("title", 2, 80), "desc": s("desc", 0, 600), "business": s("business", 2, 60), "cta": s("cta", 2, 30, "اطلب الآن"), "delivery": s("delivery", 0, 120), "phone": phone,
           "price": price, "old_price": old, "tpl": tpl, "bullets": [b.strip() for b in bul if b.strip()], "govs": list(dict.fromkeys(govs)),
           "ask_district": bool(c.get("ask_district", True)), "ask_notes": bool(c.get("ask_notes", True))}
    if px: out["tt_pixel"] = px
    return out


def store_page(slug, content, images):
    if not SLUG_RE.fullmatch(slug or ""): raise ValueError("slug")
    c = clean_content(content)
    if not isinstance(images, list) or not 1 <= len(images) <= 4: raise ValueError("images")
    seen, meta, blobs = set(), [], []
    for im in images:
        idx, mime = im.get("idx"), im.get("mime")
        if idx not in (1, 2, 3, 4) or idx in seen or mime not in ("image/jpeg", "image/png", "image/webp"): raise ValueError("image")
        seen.add(idx)
        try: d = base64.b64decode(str(im.get("b64") or ""), validate=True)
        except Exception: raise ValueError("image")
        if not 100 <= len(d) <= MAX_IMG or not magic_ok(mime, d): raise ValueError("image")
        meta.append({"idx": idx, "mime": mime, "size": len(d)}); blobs.append((idx, d))
    meta.sort(key=lambda m: m["idx"])
    root = os.path.join(DATA, "pages"); os.makedirs(root, exist_ok=True)
    tmp = os.path.join(root, ".%s.tmp-%s" % (slug, secrets.token_hex(4))); os.makedirs(tmp)
    try:
        for idx, d in blobs:
            with open(os.path.join(tmp, "img%d" % idx), "wb") as f: f.write(d)
        with open(os.path.join(tmp, "page.json"), "w", encoding="utf-8") as f: json.dump({"slug": slug, "content": c, "images": meta, "v": int(time.time())}, f, ensure_ascii=False)
        final, old = page_dir(slug), page_dir(slug) + ".old-" + secrets.token_hex(3)
        if os.path.exists(final): os.rename(final, old)
        os.rename(tmp, final); shutil.rmtree(old, ignore_errors=True)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True); raise


def delete_page(slug):
    if not SLUG_RE.fullmatch(slug or ""): return False
    d = page_dir(slug)
    if not os.path.isdir(d): return False
    shutil.rmtree(d, ignore_errors=True); return True


# ---------- عرض (المصدر المشترك: service/lp_render.py) ----------
try: from lp_render import E, SRC_KEYS, THEMES, money, render_page, simple_page, px_tag, PX_JS, PX_CSP, PX_RE      # داخل حاوية الخدمة العامة الملفان جنب بعض
except ImportError:
    import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "service"))
    from lp_render import E, SRC_KEYS, THEMES, money, render_page, simple_page, px_tag, PX_JS, PX_CSP, PX_RE


PRIVACY = simple_page("سياسة الخصوصية", "نجمع اسمك ورقم هاتفك وعنوانك فقط لتوصيل طلبك وللتواصل معك بشأنه، ونسلّمها لصاحب المتجر الذي طلبت منه. لا نبيع بياناتك. لطلب حذف بياناتك تواصل مع صاحب المتجر.")


# ---------- طلبات ----------
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def norm_phone(v):
    d = re.sub(r"[\s\-()]", "", str(v or "").translate(AR_DIGITS))
    if d.startswith("+964"): d = "0" + d[4:]
    elif d.startswith("00964"): d = "0" + d[5:]
    elif d.startswith("964"): d = "0" + d[3:]
    elif re.fullmatch(r"7[3-9][0-9]{8}", d): d = "0" + d
    return d


def parse_order(form, page):
    """يرجّع (payload, error). form: dict[str,str]."""
    c = page["content"]; g = lambda k: str(form.get(k, "") or "").strip()
    name, phone, gov = g("name"), norm_phone(g("phone")), g("gov"); dist = g("district")[:80]; notes = g("notes")[:300]
    if CTRL.search(name + dist + notes) or not 2 <= len(name) <= 80: return None, "اكتب اسمك الكامل."
    if not PHONE_RE.fullmatch(phone): return None, "رقم الهاتف غير صحيح، اكتبه بصيغة 07XXXXXXXXX."
    if gov not in c["govs"]: return None, "اختر المحافظة من القائمة."
    try: qty = int(g("qty") or 1)
    except ValueError: qty = 0
    if not 1 <= qty <= 20: return None, "الكمية غير صحيحة."
    src = {k: g(k)[:120] for k in SRC_KEYS + ("ref",) if g(k) and not CTRL.search(g(k))}
    return {"name": name, "phone": phone, "gov": gov, "district": dist, "notes": notes, "qty": qty, "source": src}, ""


def rate_ok(ip, now=None):
    now = now if now is not None else time.time()
    with _hits_lock:
        h = [t for t in _hits.get(ip, []) if now - t < 3600]
        if len([t for t in h if now - t < 600]) >= 8 or len(h) >= 30: _hits[ip] = h; return False
        h.append(now); _hits[ip] = h
        if len(_hits) > 5000: _hits.clear()
    return True


def post_central(payload, timeout=10):
    """يرسل الطلب للمركزي. يرجّع ('ok'|'reject'|'retry', نص)."""
    if not cfg["central"] or not cfg["secret"]: return "retry", "not_configured"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8"); ts = int(time.time())
    req = urllib.request.Request(cfg["central"] + "/internal/order", data=body, method="POST", headers={"Content-Type": "application/json", "X-Ts": str(ts), "X-Sig": sign(keys()[1], ts, body)})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return ("ok", "") if r.status == 200 else ("retry", "http_%d" % r.status)
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode("utf-8")).get("error", "")
        except Exception: err = ""
        return ("reject", err or "http_%d" % e.code) if e.code in (400, 404, 422, 429) else ("retry", "http_%d" % e.code)
    except Exception as e: return "retry", type(e).__name__


def queue_dir(): return os.path.join(DATA, "queue")


def enqueue(payload):
    os.makedirs(queue_dir(), exist_ok=True)
    path = os.path.join(queue_dir(), "%d-%s.json" % (time.time(), payload["ref_id"])); tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)


def drain_queue(max_age=3 * 86400):
    """يعيد محاولة الطلبات المخزّنة. يرجّع عدد اللي انرسل."""
    n = 0
    try: names = sorted(f for f in os.listdir(queue_dir()) if f.endswith(".json"))
    except OSError: return 0
    for f in names:
        p = os.path.join(queue_dir(), f)
        try:
            with open(p, encoding="utf-8") as f: payload = json.load(f)
        except (OSError, ValueError): os.remove(p); continue
        if time.time() - os.path.getmtime(p) > max_age: os.remove(p); continue
        st, _ = post_central(payload)
        if st == "retry": break
        os.remove(p); n += st == "ok"
    return n


def queue_loop():
    while True:
        try: drain_queue()
        except Exception: pass
        time.sleep(30)


def client_ip(h):
    xff = (h.headers.get("X-Forwarded-For") or "").split(",")[-1].strip()
    return xff or h.client_address[0]


# ---------- HTTP ----------
class H(BaseHTTPRequestHandler):
    timeout = 30
    server_version = "pages"
    def log_message(self, *a): pass

    def send(self, code, body, ctype="text/html; charset=utf-8", extra=None, csp=None):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        for k, v in HEADERS.items(): self.send_header(k, csp if (csp and k == "Content-Security-Policy") else v)
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n < 0 or n > limit: return None
        return self.rfile.read(n) if n else b""

    def nf(self): self.send(404, simple_page("الصفحة غير موجودة", "الرابط غير صحيح أو الصفحة غير متاحة حالياً."), extra={"Cache-Control": "no-store"})

    def do_GET(self):
        u = urlsplit(self.path); parts = [p for p in u.path.split("/") if p]
        if u.path == "/healthz": return self.send(200, "ok", "text/plain")
        if u.path == "/privacy": return self.send(200, PRIVACY, extra={"Cache-Control": "public, max-age=3600"})
        if u.path == "/_px.js": return self.send(200, PX_JS, "application/javascript; charset=utf-8", {"Cache-Control": "public, max-age=3600"})      # ملف البكسل من نفس الموقع (بدون سكربت inline)
        if len(parts) == 1:
            page = load_page(parts[0])
            if not page: return self.nf()
            q = {k: v[0] for k, v in parse_qs(u.query[:2000], max_num_fields=20).items()} if u.query else {}
            ref = urlsplit(self.headers.get("Referer") or "").hostname or ""
            pxc = (page.get("content") or {}).get("tt_pixel") if PX_RE.fullmatch(str((page.get("content") or {}).get("tt_pixel") or "")) else None
            return self.send(200, render_page(parts[0], page, q, ref, cfg["host"], px=bool(pxc)), extra={"Cache-Control": "no-store"}, csp=PX_CSP if pxc else None)
        if len(parts) == 3 and parts[1] == "img" and parts[2].isdigit():
            page = load_page(parts[0]); m = next((x for x in (page or {}).get("images", []) if x["idx"] == int(parts[2])), None)
            if not m: return self.nf()
            try:
                with open(os.path.join(page_dir(parts[0]), "img%d" % m["idx"]), "rb") as f: data = f.read()
            except OSError: return self.nf()
            return self.send(200, data, m["mime"], {"Cache-Control": "public, max-age=86400"})
        self.nf()

    def do_POST(self):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        if len(parts) != 2 or parts[1] != "order" or not SLUG_RE.fullmatch(parts[0]): return self.nf()
        raw = self.body(MAX_PUBLIC)
        if raw is None: return self.send(413, simple_page("طلب كبير", "حاول مرة ثانية."))
        page = load_page(parts[0])
        if not page: return self.nf()
        form = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace"), max_num_fields=30).items()}
        if form.get("website"): return self.send(200, simple_page("تم استلام طلبك ✅", "شكراً لك."))                                                                # honeypot: بوت، نتجاهل بهدوء
        ip = client_ip(self)
        if not rate_ok(ip): return self.send(429, simple_page("محاولات كثيرة", "انتظر شوي وجرّب مرة ثانية."))
        payload, err = parse_order(form, page)
        if err: return self.send(400, simple_page("تحقق من بياناتك", E(err) + '<br><a href="/%s">رجوع</a>' % parts[0]))
        payload.update({"slug": parts[0], "qty": payload["qty"], "ip_hash": hashlib.sha256(("pg:" + ip).encode()).hexdigest()[:32], "ref_id": secrets.token_hex(16)})
        st, why = post_central(payload)
        if st == "reject":
            msg = {"page_not_live": "الصفحة غير متاحة حالياً.", "rate_limited": "عدد الطلبات كبير الآن، جرّب بعد قليل.", "bad_order": "تحقق من بياناتك وجرّب مرة ثانية."}.get(why, "تعذّر إرسال الطلب، جرّب بعد قليل.")
            return self.send(400, simple_page("تعذّر إرسال الطلب", E(msg)))
        if st == "retry": enqueue(payload)
        pxc = str((page.get("content") or {}).get("tt_pixel") or "")      # v79c: حدث «طلب» لتيك توك بعد نجاح الطلب فقط (يُرسل مرة وحدة مع event_id = رقم الطلب؛ بدون أي بيانات شخصية)
        tag = px_tag(pxc, "order", payload["ref_id"], cid=parts[0], val=int((page.get("content") or {}).get("price") or 0) * int(payload.get("qty") or 1)) if PX_RE.fullmatch(pxc) else ""      # القيمة من السعر المخزّن × الكمية المتحقق منها (مو من الفورم)
        self.send(200, simple_page("تم استلام طلبك ✅", "سنتواصل معك قريباً لتأكيد الطلب والتوصيل. شكراً لثقتك.", extra=tag), csp=PX_CSP if tag else None)

    def internal(self, method):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        if len(parts) != 3 or parts[:2] != ["internal", "pages"]: return None
        raw = self.body(MAX_INTERNAL)
        if raw is None: self.send(413, "too large", "text/plain"); return True
        if not cfg["secret"] or not verify(keys()[0], self.headers.get("X-Ts"), raw, self.headers.get("X-Sig")): self.send(401, "unauthorized", "text/plain"); return True
        slug = parts[2]
        if method == "DELETE": self.send(200 if delete_page(slug) else 404, "ok", "text/plain"); return True
        try:
            d = json.loads(raw.decode("utf-8")); store_page(slug, d.get("content"), d.get("images"))
        except (ValueError, TypeError, AttributeError) as e: self.send(400, "bad:" + str(e)[:40], "text/plain"); return True
        self.send(200, "ok", "text/plain"); return True

    def do_PUT(self):
        if self.internal("PUT") is None: self.nf()

    def do_DELETE(self):
        if self.internal("DELETE") is None: self.nf()


def main():
    os.makedirs(DATA, exist_ok=True)
    if not cfg["secret"]: raise SystemExit("PAGES_SECRET missing")
    threading.Thread(target=queue_loop, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PAGES_PORT", "3100"))), H); srv.daemon_threads = True
    print("pages-relay started", flush=True); srv.serve_forever()


if __name__ == "__main__":
    main()
