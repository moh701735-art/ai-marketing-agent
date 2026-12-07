# -*- coding: utf-8 -*-
"""مسارات الفحص الإعلاني المجاني (v84a): /check (عام) و/check/<token> (صاحب التحليل) و/r/<token> (رابط عام آمن) و/growth/ev (قياس) و/admin/growth. كل الحدود والأذونات بالقاعدة (web.growth_*)؛ هنا جلسة/CSRF/عرض فقط.
الميزة كلها خلف growth_cfg (مطفية افتراضياً): مطفية ← 404 عادي وما يتغير أي شي بالصفحات القديمة."""
import hashlib, json, re, secrets, sys, threading, time, urllib.parse

from . import growth_analyze as ga, growth_digest as gd, growth_pages as gp, pages, security as sec

TOK = re.compile(r"[A-Za-z0-9_-]{32,64}")
CLIENT_EV = {"share_click", "copy_click", "png_click", "cta_signup", "cta_plans"}
_cache, _lock = [0.0, {}], threading.Lock()


def log(m): sys.stderr.write(m + "\n"); sys.stderr.flush()


def base_url(cfg): return str((cfg or {}).get("base_url") or "https://app.mohammedai.tech").rstrip("/")


def share_of(tok): return hashlib.sha256(("gshare:" + tok).encode()).hexdigest()[:48]      # رمز الرابط العام يُشتق من رمز المالك باتجاه واحد (ما يكشفه)


def flags(store, ttl=10):
    """الإعدادات العامة (كاش 10 ث). أي فشل = كل شي مطفي."""
    now = time.time()
    with _lock:
        if now - _cache[0] < ttl: return _cache[1]
    try: v = store.growth_cfg_public() or {}
    except Exception as e: log("growth_cfg_error %s" % type(e).__name__); v = {}
    with _lock: _cache[0], _cache[1] = now, v
    return v


def clear_cache():
    with _lock: _cache[0], _cache[1] = 0.0, {}


def _gv(h):
    v = h.cookies().get("gv"); return (v, []) if isinstance(v, str) and re.fullmatch("[0-9a-f]{32}", v) else (None, [])


def _gv_new(h):
    v, _ = _gv(h)
    if v: return v, []
    v = secrets.token_hex(16); return v, ["gv=%s; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax%s" % (v, "; Secure" if "Secure" in h.cookie_flags else "")]


def track(h, store, ev, src=None, gv=None):
    gv = gv or _gv(h)[0]
    if not gv: return
    try: store.growth_event(ev, gv, src)
    except Exception as e: log("growth_event_error %s" % type(e).__name__)


def landing_extra(h, store):
    """للصفحة الرئيسية للضيف: (html إضافي، كوكيز). فارغ لو الفحص مطفي ← الصفحة القديمة كما هي بايت بايت."""
    if not flags(store).get("analyzer_on"): return "", []
    gv, ck = _gv_new(h); track(h, store, "landing_view", gv=gv); return gp.landing_cta(), ck


def _off(h): return h.send(404, pages.message_page("غير متاح", "الفحص المجاني غير متاح حالياً."), extra={"Cache-Control": "no-store"})


def get(h, store, cfg, path):
    c = flags(store)
    if path == "/static/growth.js": return h.send(200 if h.growth_js else 404, h.growth_js, "application/javascript; charset=utf-8")
    base = base_url(cfg)
    if path == "/check":
        if not c.get("analyzer_on"): return _off(h)
        csrf, ck = h.csrf_cookie(); gv, gck = _gv_new(h); track(h, store, "check_view", gv=gv)
        return h.send(200, gp.form_page(csrf), cookies=ck + gck)
    if path == "/check/plans":
        if not c.get("analyzer_on"): return _off(h)
        return h.send(200, gp.plans_public())
    m = re.fullmatch(r"/check/(" + TOK.pattern + ")", path)
    if m:
        if not c.get("analyzer_on") or not sec.valid_token(m.group(1)): return _off(h)
        tok = m.group(1)
        try: r = store.growth_get(sec.token_hash(tok), "owner")
        except Exception as e: log("growth_get_error %s" % type(e).__name__); return h.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
        if not r: return h.send(404, gp.not_found(), extra={"Cache-Control": "no-store"})
        csrf, ck = h.csrf_cookie(); return h.send(200, gp.report_page(r, tok, share_of(tok), base, csrf), cookies=ck)
    m = re.fullmatch(r"/r/(" + TOK.pattern + r")(\.png)?", path)
    if m:
        tok, png = m.group(1), bool(m.group(2)); sh = sec.token_hash(tok)
        if not (c.get("analyzer_on") and c.get("reports_on")): return h.send(404, gp.not_found(), extra={"Cache-Control": "no-store"})
        try:
            if png:
                im = store.growth_png(sh)
                if not im: return h.send(404, "", "text/plain", extra={"Cache-Control": "no-store"})
                return h.send(200, im[1], im[0], extra={"Cache-Control": "public, max-age=300"})
            r = store.growth_get(sh, "share")
        except Exception as e: log("growth_share_error %s" % type(e).__name__); return h.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
        if not r: return h.send(404, gp.not_found(), extra={"Cache-Control": "no-store"})
        gv, gck = _gv_new(h); track(h, store, "report_view", gv=gv); csrf, ck = h.csrf_cookie()
        return h.send(200, gp.public_page(r, tok, base, csrf), cookies=ck + gck, extra={"X-Robots-Tag": "noindex, nofollow"})
    return h.send(404, gp.not_found())


def post(h, store, cfg, path, f):
    c = flags(store)
    if path == "/growth/ev":
        ev = str(f.get("ev", ""))
        if c.get("analyzer_on") and ev in CLIENT_EV: track(h, store, ev)
        return h.send(204, "", "text/plain")
    if not c.get("analyzer_on"): return _off(h)
    if path == "/check":
        csrf, ck = h.csrf_cookie(); gv, gck = _gv_new(h); track(h, store, "check_start", gv=gv)
        if str(f.get("hp_field", "")).strip(): return h.send(200, gp.form_page(csrf), cookies=ck + gck)             # honeypot: بوت، ما نسجّل شي
        inp, err = ga.parse_form(f)
        if err: return h.send(400, gp.form_page(csrf, gp.err_text(err), {k: str(f.get(k, ""))[:20] for k in ("platform", "objective", "currency", "spend", "days") + ga.COUNT_KEYS}), cookies=ck + gck)
        tok = sec.new_token(); share = share_of(tok)
        try: store.growth_submit(sec.token_hash(tok), sec.token_hash(share), sec.ip_hash(h.client_ip()), gv, inp["platform"], inp["objective"], inp, ga.analyze(inp, True), ga.analyze(inp, False))
        except Exception as e:
            code = next((k for k in ("rate_limited", "growth_busy", "growth_off") if k in str(e)), "")
            if not code: log("growth_submit_error %s" % type(e).__name__); return h.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return h.send(429 if code != "growth_off" else 404, gp.form_page(csrf, gp.err_text(code)), cookies=ck + gck)
        return h.send(302, "", location="/check/" + tok, cookies=gck)
    m = re.fullmatch(r"/check/(" + TOK.pattern + r")/share", path)
    if m and sec.valid_token(m.group(1)):
        tok = m.group(1); sh = sec.token_hash(tok)
        try:
            r = store.growth_get(sh, "owner")
            if r:
                show = str(f.get("show", "")) == "1"; store.growth_share_set(sh, show, ga.analyze(r["input"], show))
        except Exception as e: log("growth_share_set_error %s" % type(e).__name__)
        return h.send(302, "", location="/check/" + tok)
    return h.send(404, gp.not_found())


# ---------- الإحالات (v84b) ----------
REF_RE = re.compile(r"/ref/([a-z0-9]{8})")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def ref_get(h, store, path):
    """رابط الدعوة /ref/<code>: كوكي rf (30 يوم) ثم /signup. دائماً نفس التحويل (ما نكشف الصالح من غيره)، وما يتعطل الرابط لو الإحالات مطفية."""
    ck = []
    m = REF_RE.fullmatch(path)
    if m and flags(store).get("referrals_on"):
        gv, gck = _gv_new(h); ck += gck
        try:
            if store.growth_ref_click(m.group(1), gv): ck.append("rf=%s; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax%s" % (m.group(1), "; Secure" if "Secure" in h.cookie_flags else ""))
        except Exception as e: log("growth_ref_click_error %s" % type(e).__name__)
    return h.send(302, "", location="/signup", cookies=ck)


def ref_attach(h, store, token_hash, ip_hash):
    """بعد نجاح التسجيل: يربط الكوكي rf بالتسجيل بصمت (أي فشل ما يمس التسجيل). يرجع كوكيز (مسح rf)."""
    code = h.cookies().get("rf")
    if not (isinstance(code, str) and re.fullmatch("[a-z0-9]{8}", code)): return []
    try:
        if flags(store).get("referrals_on"): store.growth_ref_attach(token_hash, code, _gv(h)[0] or "", ip_hash)
    except Exception as e: log("growth_ref_attach_error %s" % type(e).__name__)
    return ["rf=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"]


def ref_page_get(h, store, cfg):
    who = _who(h)
    if not who: return
    try: d = store.growth_ref_dash(who["user_id"]); code = store.growth_ref_code(who["user_id"]) if d is not None else None
    except Exception as e: log("growth_ref_dash_error %s" % type(e).__name__); d, code = None, None
    csrf, ck = h.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
    if d is None: return h.send(404, pages.message_page("غير متاح", "نظام الإحالات غير متاح حالياً."), cookies=ck)
    if code and not d.get("code"): d = {**d, "code": code}
    return h.send(200, gp.referrals_page(d, "%s/ref/%s" % (base_url(cfg), d["code"]) if d.get("code") else ""), cookies=ck)


def signup_note(h, store, token_hash):
    """بعد نجاح التسجيل: يصنّف مصدره للقياس (بلا بيانات شخصية). أي فشل ما يمس التسجيل."""
    try: store.growth_signup_note(token_hash, _gv(h)[0] or "")
    except Exception as e: log("growth_signup_note_error %s" % type(e).__name__)


def dash_card(h, store, cfg, uid):
    """بطاقات النمو بلوحة التحكم: ملخص اليوم (فقط والميزة شغّالة وفي بيانات حديثة) + بطاقة الدعوة. فاضية لو الاثنين مطفيين."""
    f = flags(store); out = gp.check_card() if f.get("analyzer_on") else ""
    if f.get("digest_on"):
        try:
            src = store.growth_digest_src(uid) or {}; d = gd.build(src.get("now"), src.get("prev"), int(time.time() // 86400))
            if d: out += gp.digest_card(d)
        except Exception as e: log("growth_digest_error %s" % type(e).__name__)
    if f.get("referrals_on"): out += gp.ref_card()
    return out


def admin_ref_post(h, store, f):
    who = _who(h)
    if not who: return
    rid, act = str(f.get("reward_id", "")), str(f.get("action", "")); m = "ok"
    if not UUID_RE.fullmatch(rid) or act not in ("approve", "reject", "done"): m = "bad"
    else:
        try: store.growth_ref_decide(who["user_id"], rid, act)
        except Exception as e:
            s = str(e)
            if "forbidden" in s: return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
            m = "state" if ("bad_state" in s or "not_found" in s) else "err"
            if m == "err": log("growth_ref_decide_error %s" % type(e).__name__)
    return h.send(302, "", location="/admin/growth?m=" + m + "#refs")


# ---------- أدمن ----------
def _who(h):
    who = h.session()
    if not who: h.send(302, "", location="/login"); return None
    return who


def admin_get(h, store):
    who = _who(h)
    if not who: return
    try: ov = store.growth_admin_get(who["user_id"])
    except Exception as e: log("growth_admin_error %s" % type(e).__name__); ov = None
    if not ov: return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
    try: ov["ref"] = store.growth_ref_admin(who["user_id"])
    except Exception as e: log("growth_ref_admin_error %s" % type(e).__name__); ov["ref"] = None
    qd = (urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query).get("d") or ["30"])[0]; days = int(qd) if qd in ("7", "30", "90") else 30
    try: ov["stats"] = store.growth_stats(who["user_id"], days)
    except Exception as e: log("growth_stats_error %s" % type(e).__name__); ov["stats"] = None
    csrf, ck = h.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query); m = (qs.get("m") or [""])[0][:8]
    return h.send(200, gp.admin_page(csrf, ov, m), cookies=ck)


def admin_post(h, store, f):
    who = _who(h)
    if not who: return
    key, val = str(f.get("key", ""))[:30], str(f.get("val", ""))[:20]; m = "ok"
    try: store.growth_admin_set(who["user_id"], key, val); clear_cache()
    except Exception as e:
        s = str(e)
        if "forbidden" in s: return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
        m = "bad" if ("bad_value" in s or "bad_key" in s) else "err"
        if m == "err": log("growth_admin_set_error %s" % type(e).__name__)
    return h.send(302, "", location="/admin/growth?m=" + m)
