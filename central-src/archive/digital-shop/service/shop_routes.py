# -*- coding: utf-8 -*-
"""مسارات «المحل الرقمي» (v73): الصفحة العامة /m/<slug> (بلا دخول، مخزّنة مؤقتاً قصيراً لحماية القاعدة)، ولوحة صاحب المحل /shops/*، ورفع الصور، وإدارة الأدمن.
كل دالة تستقبل المعالج h (BaseHTTPRequestHandler من app.py) والـstore؛ الأذونات والحدود كلها بالقاعدة (web.shop_*)."""
import datetime, json, re, secrets, sys, threading, time, urllib.parse

from . import launch, lp_render, pages, qr, security as sec, shop_pages, shop_render, shop_store_pages

UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
UUID_RE = re.compile(UUID)
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{3,38}[a-z0-9]")
REF_RE = re.compile("logo|" + UUID + "(:[2-4])?")
ORDER_RE = re.compile(r"/m/([a-z0-9][a-z0-9-]{3,38}[a-z0-9])/order")
SIZE_RE = re.compile(r"[^\x00-\x1f\x7f]{1,20}")
MAX_SHOP_IMG = 420_000
PUBLIC_TTL = 20
_cache, _lock = {}, threading.Lock()
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def log(msg): sys.stderr.write(msg + "\n"); sys.stderr.flush()


def _cached(key, loader, ttl=PUBLIC_TTL, cap=200):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl: return hit[1]
    v = loader()
    with _lock:
        if len(_cache) >= cap: _cache.clear()
        _cache[key] = (now, v)
    return v


def clear_cache():
    with _lock: _cache.clear()


def base_url(cfg): return str(cfg.get("base_url") or "https://app.mohammedai.tech").rstrip("/")


def baghdad_hour(): return (datetime.datetime.utcnow() + datetime.timedelta(hours=3)).hour


def _digits(v):
    d = re.sub(r"[^0-9]", "", str(v or "").translate(launch.AR_DIGITS))
    return int(d) if d and len(d) <= 10 else None


def _tags(v, n, w):
    """«S, M، L» → ['S','M','L'] (≤n عنصر، كل عنصر ≤w حرف). التنظيف النهائي والحدود بالقاعدة."""
    out = []
    for x in re.split(r"[,،\n]", str(v or "")):
        x = " ".join(x.split())[:w]
        if x and x not in out: out.append(x)
    return out[:n]


def _msg_code(e):
    m = str(e)
    return ("limit" if "limit_reached" in m else "bad" if ("bad_content" in m or "invalid input" in m or "out of range" in m or "violates check" in m) else "empty" if "empty_shop" in m else "adminoff" if "admin_off" in m
            else "nf" if "not_found" in m else "err")


# ---------- عامة ----------
def pub_get(h, store, cfg, path):
    parts = [p for p in path.split("/") if p]
    if len(parts) < 2 or parts[0] != "m" or not SLUG_RE.fullmatch(parts[1]): return h.send(404, shop_render.not_found_page())
    slug = parts[1]; ex = {"Cache-Control": "public, max-age=%d" % PUBLIC_TTL}
    try:
        if len(parts) == 2:
            shop = _cached(("s", slug), lambda: store.shop_public(slug) or False)
            if not shop: return h.send(404, shop_render.not_found_page(), extra={"Cache-Control": "no-store"})
            host = urllib.parse.urlsplit(base_url(cfg)).hostname or ""
            return h.send(200, shop_render.render_shop(shop, "/m/%s/img/" % slug, host=host, prod_base="/m/%s/p/" % slug), extra=ex)
        if len(parts) == 4 and parts[2] == "p" and UUID_RE.fullmatch(parts[3]):
            shop = _cached(("s", slug), lambda: store.shop_public(slug) or False)
            item = next((i for i in (shop or {}).get("items") or [] if i["item_id"] == parts[3]), None)
            if not shop or not shop.get("orders_on") or not item: return h.send(404, shop_render.not_found_page(), extra={"Cache-Control": "no-store"})
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query, max_num_fields=20)
            params = {k: qs[k][0][:120] for k in lp_render.SRC_KEYS if qs.get(k)}
            host = urllib.parse.urlsplit(base_url(cfg)).hostname or ""
            return h.send(200, shop_store_pages.product_page(shop, item, "/m/%s/img/" % slug, "/m/%s" % slug, "/m/%s/order" % slug, launch.IQ_PROVINCES, secrets.token_hex(16), params, host=host), extra={"Cache-Control": "no-store"})
        if len(parts) == 3 and parts[2] == "qr.svg":
            if not _cached(("s", slug), lambda: store.shop_public(slug) or False): return h.send(404, "", "text/plain", extra={"Cache-Control": "no-store"})
            return h.send(200, qr.svg("%s/m/%s" % (base_url(cfg), slug)), "image/svg+xml", extra={"Cache-Control": "public, max-age=3600"})
        if len(parts) == 4 and parts[2] == "img" and REF_RE.fullmatch(parts[3]):
            im = _cached(("i", slug, parts[3]), lambda: store.shop_public_image(slug, parts[3]) or False, ttl=60, cap=60)
            if not im: return h.send(404, "", "text/plain", extra={"Cache-Control": "no-store"})
            return h.send(200, im[1], im[0], extra={"Cache-Control": "public, max-age=300"})
    except Exception as e: log("shop_public_error %s" % type(e).__name__); return h.send(503, shop_render.not_found_page(), extra={"Cache-Control": "no-store"})
    return h.send(404, shop_render.not_found_page())


ORDER_ERR = {"bad_order": "تأكد من الاسم ورقم الهاتف (07XXXXXXXXX) والمحافظة، واختيار القياس واللون إذا مطلوب.", "item_unavailable": "هذا المنتج ما عاد متوفر.",
             "shop_not_live": "الطلبات غير متاحة حالياً لهذا المحل.", "rate_limited": "طلبات كثيرة بوقت قصير. انتظر شوي وحاول من جديد."}


def order_post(h, store, cfg, path, f):
    """طلب شراء من زائر مجهول (بدون جلسة/CSRF): حماية = honeypot + حدود القاعدة (محل/هاتف/IP) + جسم ≤16KB + منتج واحد + معرّف تكرار."""
    m = ORDER_RE.fullmatch(path); slug = m.group(1); nostore = {"Cache-Control": "no-store"}
    try:
        shop = _cached(("s", slug), lambda: store.shop_public(slug) or False)
        if not shop or not shop.get("orders_on"): return h.send(404, shop_render.not_found_page(), extra=nostore)
        g = lambda k, n=200: " ".join(str(f.get(k, "") or "").split())[:n]
        shop_url = "/m/%s" % slug
        if g("website", 20): return h.send(200, shop_store_pages.thanks_page(shop, shop_url, "—"), extra=nostore)      # honeypot: بوت، لا طلب
        item_id = g("item", 40); item = next((i for i in shop.get("items") or [] if i["item_id"] == item_id), None) if UUID_RE.fullmatch(item_id) else None
        if not item: return h.send(404, shop_render.not_found_page(), extra=nostore)
        ph = launch.wa_local(g("phone", 20)) or ""; size = g("size", 20); color = g("color", 20); gov = g("gov", 40)
        qty = _digits(f.get("qty")) or 1; ref = g("ref", 40); ref = ref if re.fullmatch("[0-9a-f]{32}", ref) else None
        source = {k: g(k, 120) for k in lp_render.SRC_KEYS if g(k, 120)}
        vals = {"name": g("name", 80), "phone": g("phone", 20), "gov": gov, "district": g("district", 80), "notes": g("notes", 300), "qty": qty, "size": size, "color": color}
        host = urllib.parse.urlsplit(base_url(cfg)).hostname or ""
        again = lambda msg: h.send(400, shop_store_pages.product_page(shop, item, "/m/%s/img/" % slug, shop_url, "/m/%s/order" % slug, launch.IQ_PROVINCES, ref or secrets.token_hex(16), source, vals, msg, host=host), extra=nostore)
        if len(vals["name"]) < 2 or not ph or gov not in launch.IQ_PROVINCES or not 1 <= qty <= shop_store_pages.QTY_MAX or (size and not SIZE_RE.fullmatch(size)) or (color and not SIZE_RE.fullmatch(color)):
            return again(ORDER_ERR["bad_order"])
        try:
            r = store.shop_order_create(slug, item_id, vals["name"], ph, gov, vals["district"], vals["notes"], qty, size, color, source, sec.ip_hash(h.client_ip()), ref)
        except Exception as e:
            msg = str(e); code = next((k for k in ORDER_ERR if k in msg), "")
            if not code: log("shop_order_error %s" % type(e).__name__); return h.send(503, shop_store_pages.error_page("خطأ مؤقت. حاول بعد قليل."), extra=nostore)
            log("shop_order_rejected %s" % code)
            return again(ORDER_ERR[code]) if code in ("bad_order", "rate_limited") else h.send(409, shop_store_pages.error_page(ORDER_ERR[code]), extra=nostore)
        oid = str((r or {}).get("order_id") or ""); variant = " · ".join(x for x in (("القياس " + size) if size else "", ("اللون " + color) if color else "") if x)
        return h.send(200, shop_store_pages.thanks_page(shop, shop_url, oid.replace("-", "")[:8].upper(), item.get("name", ""), variant, qty), extra=nostore)
    except Exception as e: log("shop_order_post_error %s" % type(e).__name__); return h.send(503, shop_store_pages.error_page("خطأ مؤقت. حاول بعد قليل."), extra=nostore)


# ---------- صاحب المحل ----------
def _who(h):
    who = h.session()
    if not who: h.send(302, "", location="/login"); return None
    return who


def owner_get(h, store, cfg, path):
    who = _who(h)
    if not who: return
    uid = who["user_id"]; q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query, max_num_fields=8); m = (q.get("m") or [""])[0][:12]
    parts = [p for p in path.split("/") if p]; csrf, ck = h.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
    try:
        if path == "/shops": return h.send(200, shop_pages.shops_list_page(csrf, store.shop_list(uid), m, base_url(cfg)), cookies=ck)
        if len(parts) >= 2 and parts[0] == "shops" and UUID_RE.fullmatch(parts[1]):
            s = store.shop_get(uid, parts[1])
            if not s: return h.send(404, pages.message_page("غير موجود", "هذا المحل غير موجود."))
            if len(parts) == 2:
                ei = next((i for i in s.get("items") or [] if i["item_id"] == (q.get("item") or [""])[0]), None)
                eo = next((o for o in s.get("offers") or [] if o["offer_id"] == (q.get("offer") or [""])[0]), None)
                return h.send(200, shop_pages.shop_panel_page(csrf, s, base_url(cfg), m, ei, eo), cookies=ck)
            if len(parts) == 5 and parts[2] == "preview" and parts[3] == "p" and UUID_RE.fullmatch(parts[4]):
                item = next((i for i in s.get("items") or [] if i["item_id"] == parts[4]), None)
                if not item: return h.send(404, pages.message_page("غير موجود", "هذا المنتج غير موجود."))
                return h.send(200, shop_store_pages.product_page(dict(s, v=0), item, "/shops/%s/img/" % parts[1], "/shops/%s/preview" % parts[1], "#", launch.IQ_PROVINCES, "0" * 32, preview=True, banner="معاينة: هيج يبين المنتج للزبون (الطلب معطّل هنا)"))
            if len(parts) == 3 and parts[2] == "preview":
                shop = dict(s, hour=baghdad_hour(), v=0)
                return h.send(200, shop_render.render_shop(shop, "/shops/%s/img/" % parts[1], preview=True, prod_base="/shops/%s/preview/p/" % parts[1], banner="معاينة: هيج تبين صفحتك للزبون" + ("" if s.get("status") == "live" else " (مو منشورة بعد)"), today=s.get("today")))
            if len(parts) == 3 and parts[2] == "qr":
                url = "%s/m/%s" % (base_url(cfg), s["slug"])
                return h.send(200, shop_pages.qr_print_page(s["name"], url, qr.svg(url, border=1), s.get("color") or "#3b2417"))
            if len(parts) == 4 and parts[2] == "img" and REF_RE.fullmatch(parts[3]):
                im = store.shop_image_get(uid, parts[1], parts[3])
                if not im: return h.send(404, "", "text/plain")
                return h.send(200, im[1], im[0])
    except Exception as e: log("shop_get_error %s" % type(e).__name__); return h.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
    return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))


def owner_post(h, store, cfg, path, f):
    who = _who(h)
    if not who: return
    uid = who["user_id"]; parts = [p for p in path.split("/") if p]; ajax = h.headers.get("X-Shop") == "1"
    js = lambda code, d: h.send(code, json.dumps(d, ensure_ascii=False), "application/json; charset=utf-8")
    back = lambda sid, m, extra="": h.send(302, "", location="/shops/%s?m=%s%s" % (sid, m, extra))
    g = lambda k, n=200: str(f.get(k, "") or "").strip()[:n]
    try:
        if path == "/shops/new":
            try: r = store.shop_save(uid, None, g("hint", 20), {"name": g("name", 60), "biz_type": g("biz_type", 12) or "restaurant", "city": g("city", 40)})
            except Exception as e: code = _msg_code(e); log("shop_new_error %s" % code); return h.send(302, "", location="/shops?m=%s" % code)
            return back(r["shop_id"], "saved")
        if len(parts) >= 3 and parts[0] == "shops" and UUID_RE.fullmatch(parts[1]):
            sid, act = parts[1], "/".join(parts[2:])
            try:
                if act == "save":
                    ph = g("phone", 20); phone = (launch.wa_local(ph) or "x") if ph else ""
                    store.shop_save(uid, sid, "", {"name": g("name", 60), "biz_type": g("biz_type", 12), "tagline": g("tagline", 80), "city": g("city", 40), "color": g("color", 7) or "#3b2417", "phone": phone,
                                                    "open_h": g("open_h", 2), "close_h": g("close_h", 2), **({"orders_on": g("orders_on", 5)} if g("orders_on", 5) in ("true", "false") else {})})
                    return back(sid, "saved")
                if act == "section": store.shop_section_save(uid, sid, None, g("name", 40)); return back(sid, "saved")
                if act == "section/del":
                    if UUID_RE.fullmatch(g("section_id", 40)): store.shop_section_del(uid, sid, g("section_id", 40))
                    return back(sid, "del")
                if act == "item":
                    iid = g("item_id", 40); iid = iid if UUID_RE.fullmatch(iid) else None; sec_id = g("section_id", 40); sec_id = sec_id if UUID_RE.fullmatch(sec_id) else None
                    rid = store.shop_item_save(uid, sid, iid, sec_id, g("name", 60), _digits(f.get("price")), g("descr", 120), True, _digits(f.get("old_price")), g("details", 600), _tags(f.get("sizes"), 12, 12), _tags(f.get("colors"), 12, 20))
                    return js(200, {"ok": True, "item_id": str(rid)}) if ajax else back(sid, "saved")
                if act == "item/set":
                    if UUID_RE.fullmatch(g("item_id", 40)): store.shop_item_set(uid, sid, g("item_id", 40), g("available", 1) == "1")
                    return back(sid, "saved")
                if act == "item/del":
                    if UUID_RE.fullmatch(g("item_id", 40)): store.shop_item_del(uid, sid, g("item_id", 40))
                    return back(sid, "del")
                if act == "offer":
                    oid = g("offer_id", 40); oid = oid if UUID_RE.fullmatch(oid) else None
                    d1, d2 = g("starts_on", 10), g("ends_on", 10)
                    store.shop_offer_save(uid, sid, oid, g("title", 60), g("detail", 160), _digits(f.get("price")), _digits(f.get("old_price")), d1 if DATE_RE.fullmatch(d1) else None, d2 if DATE_RE.fullmatch(d2) else None)
                    return back(sid, "saved", "#offer-form")
                if act == "offer/set":
                    if UUID_RE.fullmatch(g("offer_id", 40)): store.shop_offer_set(uid, sid, g("offer_id", 40), g("active", 1) == "1", g("delete", 1) == "1")
                    return back(sid, "del" if g("delete", 1) == "1" else "saved", "#offer-form")
                if act == "publish":
                    live = g("live", 1) == "1"; store.shop_publish(uid, sid, live); clear_cache()
                    return back(sid, "published" if live else "stopped")
            except Exception as e:
                code = _msg_code(e); log("shop_post_error %s %s" % (act, code))
                anchor = "#offer-form" if act.startswith("offer") else "#item-form" if act.startswith("item") else ""
                return js(400, {"error": code}) if ajax else back(sid, code, anchor)
    except Exception as e: log("shop_post_error %s" % type(e).__name__); return h.send(302, "", location="/shops?m=err")
    return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))


def image_upload(h, store, path, max_body=MAX_SHOP_IMG):
    """رفع صورة (logo أو صنف): جسم خام + هيدر X-CSRF، تُصغَّر بالمتصفح."""
    js = lambda code, d: h.send(code, json.dumps(d, ensure_ascii=False), "application/json; charset=utf-8")
    who = h.session()
    if not who: return js(401, {"error": "login"})
    parts = [p for p in path.split("/") if p]
    if len(parts) != 3 or not UUID_RE.fullmatch(parts[1]): return js(404, {"error": "nf"})
    if not sec.csrf_ok(h.cookies().get("csrf"), h.headers.get("X-CSRF")): return js(403, {"error": "csrf"})
    try: n = int(h.headers.get("Content-Length") or 0)
    except ValueError: n = 0
    mime = (h.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    ref = (urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query, max_num_fields=4).get("ref") or [""])[0]
    if n <= 0 or n > max_body: return js(413, {"error": "size"})
    if mime not in ("image/jpeg", "image/png", "image/webp") or not REF_RE.fullmatch(ref): return js(415, {"error": "type"})
    data = h.rfile.read(n)
    try: store.shop_image_put(who["user_id"], parts[1], ref, mime, data)
    except Exception as e:
        m = str(e); code = "bad_image" if "bad_image" in m else "limit" if "limit_reached" in m else "nf" if "not_found" in m else "failed"; log("shop_image_error %s" % code)
        return js(400 if code in ("bad_image", "limit") else 404 if code == "nf" else 500, {"error": code})
    clear_cache()
    return js(200, {"ok": True})


# ---------- الأدمن ----------
def admin_get(h, store, cfg):
    who = _who(h)
    if not who: return
    try: rows = store.shop_admin_list(who["user_id"])
    except Exception as e: log("admin_shops_error %s" % type(e).__name__); return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
    csrf, ck = h.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
    return h.send(200, shop_pages.admin_shops_page(csrf, rows or [], base_url(cfg)), cookies=ck)


def admin_post(h, store, f):
    who = _who(h)
    if not who: return
    sid = str(f.get("shop_id", ""))
    if UUID_RE.fullmatch(sid):
        try: store.shop_admin_off(who["user_id"], sid, str(f.get("off", "")) == "1"); clear_cache()
        except Exception as e: log("admin_shops_off_error %s" % type(e).__name__)
    return h.send(302, "", location="/admin/shops")
