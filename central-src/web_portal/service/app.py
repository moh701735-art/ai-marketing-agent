# -*- coding: utf-8 -*-
"""بوابة الزبائن (نسخة 1: دخول بدعوة + لوحة قراءة فقط). خادم HTTP صغير بدون مكتبات خارجية عدا psycopg.
متغيرات البيئة: WEB_DB_DSN (إلزامي)، WEB_PORT (8090)، WEB_COOKIE_SECURE (1). يشتغل خلف Caddy فقط (HTTPS يُنهى هناك)."""
import hashlib, hmac, html, json, os, re, secrets, sys, time, urllib.parse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import dash_ui, delegate as dgm, dg_pages, emp_img, errdiag, growth_routes, launch, lp_pages, lp_render, objectives, guard_ui, pages, pwd_routes, rs_pages, security as sec, wa_pages

MAX_BODY = 16384
LP_ID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"; LP_IMG_RE = re.compile("/pages/(" + LP_ID + ")/image"); LP_ID_RE = re.compile(LP_ID)
MAX_IMG = 1_100_000


def lp_tag_url(url, base, platform, name=""):
    """رابط يشير لصفحة هبوط من صفحاتنا (نفس دومين pages_public_url) ← نضيف مصدر الحملة تلقائياً: utm_source (tiktok/facebook/snapchat) + utm_campaign. روابط غيرها تبقى كما هي.
    ما نمسّ أي utm_source/utm_campaign موجود أصلاً (اللي يكتبه العميل أو ماكرو المنصة يغلب)."""
    u, b = str(url or "").strip(), str(base or "").strip().rstrip("/")
    if not b or not (u == b or u.startswith(b + "/")): return u
    sp = urllib.parse.urlsplit(u); q = urllib.parse.parse_qsl(sp.query, keep_blank_values=True); have = {k for k, _ in q}
    src = {"meta": "facebook", "snapchat": "snapchat"}.get(platform, "tiktok")
    camp = re.sub(r"[^\w\u0600-\u06FF-]+", "-", str(name or "").strip(), flags=re.U).strip("-")[:60]
    if "utm_source" not in have: q.append(("utm_source", src))
    if "utm_campaign" not in have and camp: q.append(("utm_campaign", camp))
    return urllib.parse.urlunsplit((sp.scheme, sp.netloc, sp.path, urllib.parse.urlencode(q, quote_via=urllib.parse.quote), ""))
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
BAD_INVITE = {
    "used": ("الرابط انستعمل", "هذا الرابط انستعمل قبل. إذا نسيت كلمة السر اطلب دعوة جديدة."),
    "expired": ("الرابط انتهت صلاحيته", "اطلب دعوة جديدة من الإدارة."),
    "disabled": ("الحساب موقوف", "تواصل مع الإدارة."),
}


def log(msg):
    sys.stderr.write(msg + "\n"); sys.stderr.flush()   # بدون رموز ولا كلمات سر: فقط مرجع الهاش (أول 8 خانات) والحالة
SESSION_HOURS = 72
SEEN = {}                      # session_hash -> آخر touch (ذاكرة العملية)
KIND_AR = {"mobile": "موبايل", "desktop": "لابتوب"}
try: MENU_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "menu.js"), encoding="utf-8").read()
except OSError: MENU_JS = ""
try: FB_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fb.js"), encoding="utf-8").read()
except OSError: FB_JS = ""
try: ACCT_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "acct.js"), encoding="utf-8").read()
except OSError: ACCT_JS = ""
try: ORD_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "ord.js"), encoding="utf-8").read()
except OSError: ORD_JS = ""
try: LP_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "lp.js"), encoding="utf-8").read()
except OSError: LP_JS = ""
try: LPPX_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "lppx.js"), encoding="utf-8").read()
except OSError: LPPX_JS = ""
try: VIDEOS_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "videos.js"), encoding="utf-8").read()      # v89: تشغيل فيديوهات الشرح عند الضغط
except OSError: VIDEOS_JS = ""
try: WEBPX_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "webpx.js"), encoding="utf-8").read()      # v86: بكسل/حدث تحويلات موقع ويب بنموذج تيك توك
except OSError: WEBPX_JS = ""
try: GROWTH_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "growth.js"), encoding="utf-8").read()
except OSError: GROWTH_JS = ""
try: CHAT_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "chat.js"), encoding="utf-8").read()
except OSError: CHAT_JS = ""      # بدون الملف: المحادثة تشتغل بالنموذج العادي (بدون رد فوري)
try: PWA_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "pwa.js"), encoding="utf-8").read()
except OSError: PWA_JS = ""
try: SW_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "sw.js"), encoding="utf-8").read()
except OSError: SW_JS = ""
try: PUSH_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "push.js"), encoding="utf-8").read()      # v139
except OSError: PUSH_JS = ""
PUSH_EP_RE = re.compile(r"https://([a-z0-9-]+\.)*(googleapis\.com|push\.apple\.com|push\.services\.mozilla\.com|notify\.windows\.com)/[\x21-\x7e]{1,500}")      # نفس قيد قاعدة البيانات والعامل
import base64 as _b64
try: from .pwa_assets import ICONS_B64
except Exception: ICONS_B64 = {}
MANIFEST = json.dumps({"name": "المنصة الإعلانية الذكية", "short_name": "الإعلانات", "description": "ارفع وتابع حملاتك الإعلانية على تيك توك وفيسبوك وإنستغرام وسناب شات من مكان واحد.", "lang": "ar", "dir": "rtl",
                       "start_url": "/", "scope": "/", "display": "standalone", "orientation": "portrait", "background_color": "#111B45", "theme_color": "#111B45",
                       "icons": [{"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                                 {"src": "/icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, ensure_ascii=False)
OFFLINE_HTML = ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex\"><title>لا يوجد اتصال</title>"
                "<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#111B45;color:#fff;font-family:system-ui,sans-serif;text-align:center;padding:24px}"
                "h1{font-size:1.4rem}p{opacity:.8}a{display:inline-block;margin-top:14px;padding:12px 24px;border-radius:12px;background:linear-gradient(90deg,#E83EAA,#7438C8);color:#fff;text-decoration:none}</style></head>"
                "<body><div><h1>📡 لا يوجد اتصال بالإنترنت</h1><p>تأكد من الشبكة وحاول من جديد.</p><a href=\"/\">إعادة المحاولة</a></div></body></html>")
JSC = {"Cache-Control": "public, max-age=300"}      # p361: ستاتيك JS يتخزّن 5 دقايق (قبل: no-store وكل تنقل يعيد تحميله)
GUIDE_VIDEO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fb-guide.mp4")      # v133: فيديو شرح ربط فيسبوك (عام بلا دخول؛ لا أسرار فيه)


def parse_range(header, size):
    """Range: bytes=a-b / a- / -n (مدى واحد). يرجع (start, end) شاملة، أو None إذا الترويسة غائبة/غير مفهومة (نخدم الملف كامل)، أو "bad" إذا خارج الحجم (416)."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", str(header or "").strip())
    if not m or (m.group(1) == "" and m.group(2) == ""): return None
    a, b = m.group(1), m.group(2)
    if a == "":
        n = int(b)
        return "bad" if n == 0 or size == 0 else (max(0, size - n), size - 1)
    st = int(a); en = int(b) if b else size - 1
    if st >= size or en < st: return "bad"
    return (st, min(en, size - 1))


HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; img-src 'self' blob:; media-src 'self'; connect-src 'self'; frame-src https://www.youtube-nocookie.com; manifest-src 'self'; worker-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store", "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000",
}


def agent_pro_on(flag, who):
    """v119: علم «موظف الترويج الذكي» (AGENT_PRO): فاضي/0 = طافي للجميع (الواجهة القديمة)، «*» = للجميع، وإلا قائمة إيميلات مفصولة بفاصلة. أي شك = طافي."""
    f = str(flag or "").strip().lower()
    if not f or f in ("0", "off", "false"): return False
    if f in ("*", "all", "1"): return True
    em = str((who or {}).get("email") or "").strip().lower() if isinstance(who, dict) else ""
    return bool(em) and em in {x.strip() for x in f.split(",") if x.strip()}


def make_handler(store, cookie_secure=True, cfg=None):
    cfg = cfg or {}
    pages.OBJ_ENABLED = objectives.parse_enabled(cfg.get("obj_enabled"))        # أهداف مخفية فعّلتها الإدارة (قيمة إعداد ثابتة، تُضبط عند بدء الخدمة)
    flags = "; Path=/; HttpOnly; SameSite=Lax" + ("; Secure" if cookie_secure else "")
    pages.FB_LOGIN_ON = bool(sec.META_ID_RE.fullmatch(cfg.get("meta_app_id") or "") and str(cfg.get("fb_login_redirect") or "").startswith("https://"))      # v100: زر «المتابعة بفيسبوك» يظهر فقط إذا مفعّل

    class H(BaseHTTPRequestHandler):
        server_version = "portal"
        cookie_flags = flags; growth_js = GROWTH_JS      # v84a: للمسارات المستقلة (growth_routes)
        sys_version = ""
        timeout = 10

        def log_message(self, *a): pass

        # ---- أدوات ----
        def cookies(self):
            c = SimpleCookie()
            try: c.load(self.headers.get("Cookie", ""))
            except Exception: pass
            return {k: v.value for k, v in c.items()}

        def dg_rewrite(self, html):
            """v122: صفحات رفع الحملة المشتركة تُعرض للوكيل: نحوّل مساراتها لمسارات /d (نفس الصفحة، لكن كل شي يمر بجلسة الوكيل وسقفه)."""
            if getattr(self, "_rsrw", False):      # v155: الوكيل يرفع من وكالاته: نفس الصفحات لكن مساراتها /ag (الحساب بمسار الإرسال، مو من النموذج)
                ac = getattr(self, "_rsacct", "")
                for a, b in (('action="/launch/preview"', 'action="/ag/launch/preview/%s"' % ac), ('action="/launch/confirm"', 'action="/ag/launch/confirm"'), ('href="/"', 'href="/ag"'), ('href="/campaigns"', 'href="/ag/campaigns"'), ('href="/launch"', 'href="/ag/launch"')):
                    html = html.replace(a, b)
                return re.sub(r'href="/account/tiktok/[0-9]{5,25}[^"]*"', 'href="/ag/launch"', html)
            for a, b in (('action="/launch/preview"', 'action="/d/launch/preview"'), ('action="/launch/confirm"', 'action="/d/launch/confirm"'), ('href="/"', 'href="/d"'), ('href="/campaigns"', 'href="/d"'), ('href="/launch"', 'href="/d/launch"')):
                html = html.replace(a, b)
            return re.sub(r'href="/account/tiktok/[0-9]{5,25}[^"]*"', 'href="/d/launch"', html)

        def send(self, code, body="", ctype="text/html; charset=utf-8", cookies=(), location=None, extra=None):
            if getattr(self, "_dgrw", False) and isinstance(body, str) and ctype.startswith("text/html"): body = self.dg_rewrite(body)
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            ex = extra or {}
            for k, v in HEADERS.items():
                if k not in ex: self.send_header(k, v)      # extra يغلب الافتراضي (مثلاً Cache-Control للصفحة العامة)
            self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data)))
            if location: self.send_header("Location", location)
            for k, v in ex.items(): self.send_header(k, v)
            for ck in cookies: self.send_header("Set-Cookie", ck)
            self.end_headers(); self.wfile.write(data)

        def send_guide_video(self):
            """v133: mp4 الشرح مع دعم Range (آيفون/سفاري ما يشغّل بدونه). يقرأ الملف عند الطلب."""
            try:
                with open(GUIDE_VIDEO, "rb") as f: data = f.read()
            except OSError: return self.send(404, "", "text/plain")
            size = len(data); rg = parse_range(self.headers.get("Range"), size)
            base = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=86400"}
            if rg == "bad": return self.send(416, "", "text/plain", extra=dict(base, **{"Content-Range": "bytes */%d" % size}))
            if rg: return self.send(206, data[rg[0]:rg[1] + 1], "video/mp4", extra=dict(base, **{"Content-Range": "bytes %d-%d/%d" % (rg[0], rg[1], size)}))
            return self.send(200, data, "video/mp4", extra=base)

        def csrf_cookie(self):
            """رمز CSRF: نفس القيمة بالكوكي وبالحقل المخفي. يُنشأ إن غاب."""
            v = self.cookies().get("csrf")
            if sec.valid_token(v): pages.CTX.csrf = v; return v, []
            v = sec.new_token(); pages.CTX.csrf = v; return v, ["csrf=%s%s" % (v, flags)]

        def form(self):
            try: n = int(self.headers.get("Content-Length", "0"))
            except ValueError: return None
            if n < 0 or n > MAX_BODY: return None
            raw = self.rfile.read(n).decode("utf-8", "replace")
            q = urllib.parse.parse_qs(raw, keep_blank_values=True, max_num_fields=450)
            d = {k: v[0] for k, v in q.items()}; d["countries"] = q.get("countries", []); d["interest_pick"] = q.get("interest_pick", []); d["h"] = q.get("h", []); d["provinces"] = q.get("provinces", []); d["govs"] = q.get("govs", []); d["regions"] = q.get("regions", []); d["interests"] = q.get("interests", []); d["accts"] = q.get("accts", [])      # الدول والاهتمامات والمحافظات المختارة متعددة القيم
            return d

        def device(self):
            """هوية الجهاز لحد الأجهزة (v123): النوع من User-Agent، التسمية للعرض فقط (من قوائم ثابتة)، والكوكي الطويل `dv` (نصنع واحد إذا ما موجود)."""
            ua = str(self.headers.get("User-Agent") or "")[:300]
            kind = "mobile" if re.search(r"Mobi|Android|iPhone|iPad|iPod|Tablet|Silk|Kindle", ua) else "desktop"
            osn = next((n for pat, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux")) if pat in ua), "جهاز")
            br = next((n for pat, n in (("Edg", "Edge"), ("OPR", "Opera"), ("Firefox|FxiOS", "Firefox"), ("Chrome|CriOS", "Chrome"), ("Safari", "Safari")) if re.search(pat, ua)), "")
            dv = self.cookies().get("dv")
            if not sec.valid_token(dv): dv = sec.new_token()
            return kind, sec.token_hash(dv), (osn + (" · " + br if br else "")), "dv=%s%s; Max-Age=%d" % (dv, flags, 365 * 86400)

        def open_session(self, uid, sid):
            """ينشئ جلسة الموقع مع فحص حد الأجهزة. ← (نتيجة القاعدة {ok,...}, كوكي الجهاز). أي خطأ = استثناء (المستدعي يرجّع 503)."""
            kind, dev, label, dvck = self.device()
            return store.session_create_dev(uid, sec.token_hash(sid), SESSION_HOURS, kind, dev, label) or {}, dvck

        def device_blocked(self, csrf, r):
            k = KIND_AR.get(r.get("kind"), "")
            seen = pages._ago(r.get("seen")); lab = str(r.get("label") or "")
            return self.send(403, pages.login_page(csrf, "هذا الحساب مفتوح بالفعل من جهاز %s آخر (%s). كل اشتراك يشتغل على موبايل واحد ولابتوب واحد فقط. اطلب من صاحب الحساب يطلع من الجهاز الثاني، أو افتح «نسيت كلمة السر» لفك الحجز فوراً، أو ينفك لحاله بعد 24 ساعة بلا استعمال." % (k, " · ".join(x for x in (lab, "آخر استعمال " + seen if seen else "") if x))))

        def session(self):
            sid = self.cookies().get("sid")
            if not sec.valid_token(sid): return None
            sh = sec.token_hash(sid)
            try: w = store.session_get(sh)
            except Exception: return None
            if w and time.monotonic() - SEEN.get(sh, -1e9) > 600:      # v123: آخر استعمال للجلسة (يفك حجز الجهاز بعد 24 ساعة خمول)؛ كتابة وحدة كل 10 دقايق بالأكثر
                try: store.session_touch(sh); SEEN[sh] = time.monotonic()
                except Exception: pass
                if len(SEEN) > 5000: SEEN.clear()
            if w and str(cfg.get("pages_enabled") or "") == "1":      # شعار «الطلبات» بالقائمة: عدد الطلبات الجديدة (يتعطل بهدوء لو فشلت القراءة)
                try: w = {**w, "new_orders": int(store.order_new_count(w["user_id"]) or 0)}
                except Exception: pass
            if w:                                  # v56: باقة المستخدم (الحدود تنفذ بالقاعدة؛ هذا للعرض/القفل فقط). فشل القراءة = بدون قفل بالواجهة (الحارس بالقاعدة يبقى)
                try: w = {**w, "plan": store.plan_info(w["user_id"]) or {}}
                except Exception: pass
                try: w = {**w, "sub": store.sub_info(w["user_id"]) or {}}      # v166: حالة الاشتراك لقائمة «حسابي» (فشل القراءة = ما نعرض شي)
                except Exception: pass
            if w: pages.CTX.who = w            # قائمة الموقع (ثلاث خطوط) تظهر لكل صفحة بعد الدخول
            return w


        def bad_invite(self, h):
            try: state = store.invite_state(h)
            except Exception: state = "error"
            log("invite_miss ref=%s state=%s" % (h[:8], state)); time.sleep(0.5)
            title, text = BAD_INVITE.get(state, ("الرابط غير صالح", "الرابط غلط أو ناقص (انسخه كامل من الإدارة). اطلب دعوة جديدة."))
            return self.send(404, pages.message_page(title, text))

        def link_routes(self, path):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]; app_id = cfg.get("app_id") or ""; base = (cfg.get("base_url") or "").rstrip("/")
            enabled = bool(app_id and base and sec.APP_ID_RE.fullmatch(app_id))
            if path == "/link":
                csrf, ck = self.csrf_cookie()
                try: last = store.link_status(uid); dash = store.dashboard(uid)
                except Exception as e:
                    log("link_error %s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:200])); return self.send(503, pages.link_page(csrf, None, False, enabled, "خطأ مؤقت، حاول بعد قليل."), cookies=ck)
                lp = (last or {}).get("platform") if (last or {}).get("platform") in ("tiktok", "meta", "snapchat") else "tiktok"
                en = {"tiktok": enabled, "meta": bool(base and sec.META_ID_RE.fullmatch(cfg.get("meta_app_id") or "")), "snapchat": bool(base and sec.SNAP_ID_RE.fullmatch(cfg.get("snap_client_id") or ""))}
                linked = bool(lp == "tiktok" and dash and any(a.get("platform") == "tiktok" for a in (dash.get("accounts") or [])))
                busy = bool(last and last.get("status") in ("pending", "processing"))
                note = "عندك حسابات تيك توك مربوطة. لربط وكالة ثانية سجّل بحساب تيك توك مختلف (مو نفس حساب الوكالة الأولى)." if linked else ""      # v102: الربط الإضافي مسموح
                return self.send(200, pages.link_page(csrf, last, not busy, en[lp], note), cookies=ck)           # زر إعادة المحاولة يتبع منصة آخر طلب (فيسبوك/سناب مو دائماً تيك توك)
            snap_id, meta_id = cfg.get("snap_client_id") or "", cfg.get("meta_app_id") or ""
            on = {"tiktok": enabled, "snapchat": bool(base and sec.SNAP_ID_RE.fullmatch(snap_id)), "meta": bool(base and sec.META_ID_RE.fullmatch(meta_id))}
            START = {"/link/tiktok": "tiktok", "/link/snapchat": "snapchat", "/link/facebook": "meta"}; CALLBACK = {"/tiktok/callback": "tiktok", "/snap/callback": "snapchat", "/facebook/callback": "meta"}
            plat = START.get(path) or CALLBACK.get(path)
            if not plat or not on.get(plat): return self.send(503, pages.message_page("غير مفعّل", "الربط من الموقع غير مفعّل بعد."))
            if path in START:
                state = sec.new_state()
                try: store.link_state_new(uid, sec.token_hash(state), plat)
                except Exception as e:
                    log("link_state_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if plat == "tiktok":
                    redirect = cfg.get("redirect_uri") or (base + "/tiktok/callback")   # مع الجسر: الرابط المسجّل عند تيك توك (agent…/tiktok-code)
                    url = "https://business-api.tiktok.com/portal/auth?" + urllib.parse.urlencode({"app_id": app_id, "state": state, "redirect_uri": redirect}, quote_via=urllib.parse.quote)
                elif plat == "snapchat":
                    redirect = cfg.get("snap_redirect") or (base + "/snap/callback")
                    url = "https://accounts.snapchat.com/login/oauth2/authorize?" + urllib.parse.urlencode({"response_type": "code", "client_id": snap_id, "redirect_uri": redirect, "scope": "snapchat-marketing-api", "state": state}, quote_via=urllib.parse.quote)
                else:
                    redirect = cfg.get("meta_redirect") or (base + "/facebook/callback")
                    url = "https://www.facebook.com/v21.0/dialog/oauth?" + urllib.parse.urlencode({"client_id": meta_id, "redirect_uri": redirect, "state": state, "response_type": "code",
                          "scope": "ads_management,ads_read,business_management,pages_show_list,pages_read_engagement"}, quote_via=urllib.parse.quote)
                return self.send(302, "", location=url)
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=12)
            if (qs.get("error") or [""])[0]:                                   # العميل رفض/ألغى عند المنصة
                log("link_callback_denied %s" % plat); return self.send(400, pages.message_page("ما اكتمل الربط", "ما وافقت على الربط عند المنصة (أو انلغى). تقدر ترجع وتحاول من جديد."))
            code = (qs.get("auth_code") or qs.get("code") or [""])[0]; state = (qs.get("state") or [""])[0]
            if not sec.valid_state(state) or not sec.AUTH_CODE_RE.fullmatch(code):
                log("link_callback_bad state=%s code=%s" % (bool(sec.valid_state(state)), bool(sec.AUTH_CODE_RE.fullmatch(code))))
                return self.send(400, pages.message_page("ما اكتمل الربط", "ما وصل رمز تفويض صالح من المنصة (أو الرابط انتهى). ارجع وابدأ الربط من جديد."))
            try: store.link_begin(uid, sec.token_hash(state), code, plat)
            except Exception as e:
                msg = str(e)
                log("link_begin_error %s" % ("state" if "state_invalid" in msg else "busy" if "request_in_progress" in msg else type(e).__name__))
                if "request_in_progress" in msg: return self.send(302, "", location="/link")
                if "state_invalid" in msg and self.recent_link(uid, plat): return self.send(302, "", location="/link")      # رجوع ثاني من المنصة لنفس المحاولة (إعادة تحميل/الرجوع): نوديه لصفحة الحالة الفعلية بدل خطأ مضلّل
                return self.send(400, pages.message_page("ما اكتمل الربط", "انتهت صلاحية المحاولة أو انستعملت. ارجع وابدأ الربط من جديد."))
            return self.send(302, "", location="/link")

        SHARE_ERR = {"bad_account": "رقم الحساب الإعلاني غير صحيح (أرقام فقط، 5 إلى 25 خانة، مثل 1234567890123456).", "bad_pages": "أرقام الصفحات غير صحيحة (أرقام فقط، حتى 5 صفحات، افصل بينها بفاصلة).",
                     "share_in_progress": "عندك طلب ربط قيد المعالجة. انتظر ينتهي أو الغِه.", "rate_limited": "طلبات كثيرة بالساعة. انتظر شوي.", "user_inactive": "الحساب غير فعّال (أو انتهت التجربة)."}

        def share_page(self, note="", code=200):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            if not (cfg.get("fb_share") and cfg.get("fb_agency_label")): return self.send(503, pages.message_page("غير مفعّل", "الربط بالمشاركة غير مفعّل بعد. تواصل مع الإدارة."))
            try: last = store.share_status(who["user_id"])
            except Exception as e:
                log("share_status_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); step = int((qs.get("s") or ["0"])[0]) if re.fullmatch(r"[0-9]{1,2}", (qs.get("s") or ["0"])[0]) else 0; mode = (qs.get("b") or [""])[0]
            pg = (qs.get("page") or [""])[0]; pg = pg if re.fullmatch(r"[0-9]{5,25}", pg) else ""      # v80: رقم صفحة معبّى مسبقاً من بطاقة الخطأ
            csrf, ck = self.csrf_cookie()
            return self.send(code, pages.fb_share_page(csrf, last, cfg.get("fb_agency_label"), cfg.get("fb_agency_profile"), note, cfg.get("fb_agency_email"), cfg.get("fb_help_video"), cfg.get("fb_agency_business"), step, mode, pg, cfg.get("fb_partners_url")), cookies=ck)

        def share_post(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            if not (cfg.get("fb_share") and cfg.get("fb_agency_label")): return self.send(503, pages.message_page("غير مفعّل", "الربط بالمشاركة غير مفعّل بعد."))
            raw_a = str(f.get("account", "")).strip(); acct = launch.fb_account_input(raw_a); pgs = launch.fb_page_inputs(f.get("pages", ""))
            if not acct: return self.share_page("ما قدرت أقرأ رقم الحساب الإعلاني. الصق رقمه (أرقام فقط) أو الصق رابط مدير الإعلانات كما هو (فيه act=رقم).", 400)
            try: store.share_begin(who["user_id"], acct, pgs)
            except Exception as e:
                m = str(e); k = next((k for k in self.SHARE_ERR if k in m), "")
                log("share_begin_error %s" % (k or type(e).__name__))
                return self.share_page(self.SHARE_ERR.get(k, "تعذّر إرسال الطلب. حاول بعد شوي."), 400 if k else 503)
            return self.send(302, "", location="/link/facebook-share")

        def share_cancel_post(self):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try: store.share_cancel(who["user_id"])
            except Exception as e: log("share_cancel_error %s" % type(e).__name__)
            return self.send(302, "", location="/link/facebook-share")

        def share_recheck_post(self):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try: store.share_recheck(who["user_id"])
            except Exception as e: log("share_recheck_error %s" % type(e).__name__)
            return self.send(302, "", location="/link/facebook-share")

        def recent_link(self, uid, plat, minutes=15):
            """True لو آخر طلب ربط لنفس المنصة انعمل قبل أقل من 15 دقيقة (يعني العودة الثانية من المنصة بعد ما الأولى انحسبت)."""
            import datetime
            try:
                last = store.link_status(uid)
                if not isinstance(last, dict) or last.get("platform") != plat: return False
                t = datetime.datetime.fromisoformat(str(last.get("created_at")).replace("Z", "+00:00"))
                return 0 <= (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() < minutes * 60
            except Exception: return False

        def link_buttons(self):
            """أزرار الربط للوحة: المسار لو المنصة مفعّلة بالإعدادات، وإلا None (اللوحة تكتب «قريباً»)."""
            base = (cfg.get("base_url") or "").rstrip("/")
            return {"tiktok": "/link" if (cfg.get("app_id") and base and sec.APP_ID_RE.fullmatch(cfg.get("app_id") or "")) else None,
                    "snapchat": "/link/snapchat" if (base and sec.SNAP_ID_RE.fullmatch(cfg.get("snap_client_id") or "")) else None,
                    "meta": "/link/facebook" if (base and sec.META_ID_RE.fullmatch(cfg.get("meta_app_id") or "")) else None,
                    "meta_share": "/link/facebook-share" if (cfg.get("fb_share") and cfg.get("fb_agency_label")) else None}

        # ---- GET ----
        def do_GET(self):
            pages.CTX.__dict__.clear(); path = urllib.parse.urlsplit(self.path).path; pages.CTX.path = path; self._dgrw = False; self._rsrw = False
            if path == "/ag" or path.startswith("/ag/"): return self.rs_get(path)      # v147: «وكيل» (بغداد/دبي…) يدير معلنيه
            if path == "/tiktok/callback" and self.rs_callback(): return      # v153: رجوع تيك توك لوكيل يربط وكالة (جلسة ag)؛ غيره يكمل لمسار المالك
            if path == "/d" or path.startswith("/d/"): return self.dg_get(path)      # v122: «الوكيل» (جلسته غير جلسة المالك)
            if path == "/healthz":
                try: ok = store.ping()
                except Exception: ok = False
                return self.send(200 if ok else 503, "ok" if ok else "db", "text/plain")
            if path == "/manifest.webmanifest": return self.send(200, MANIFEST, "application/manifest+json; charset=utf-8")      # v71: PWA (عامة بلا دخول)
            if path == "/sw.js": return self.send(200 if SW_JS else 404, SW_JS, "application/javascript; charset=utf-8", extra={"Service-Worker-Allowed": "/"})
            if path == "/offline": return self.send(200, OFFLINE_HTML)
            if path == "/static/push.js": return self.send(200 if PUSH_JS else 404, PUSH_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/push/key": return self.push_key()
            if path == "/static/pwa.js": return self.send(200 if PWA_JS else 404, PWA_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path.startswith("/icons/") and path[7:] in ICONS_B64: return self.send(200, _b64.b64decode(ICONS_B64[path[7:]]), "image/png")
            if path == "/static/fb-guide.mp4": return self.send_guide_video()
            if path == "/static/emp.webp": return self.send(200, emp_img.EMP_WEBP, "image/webp", extra={"Cache-Control": "public, max-age=86400"})      # v119
            if path == "/static/emp-full.webp": return self.send(200, emp_img.EMP_FULL_WEBP, "image/webp", extra={"Cache-Control": "public, max-age=86400"})      # v119
            if path == "/static/emp-hero.webp": return self.send(200, emp_img.EMP_HERO_WEBP, "image/webp", extra={"Cache-Control": "public, max-age=86400"})      # v126
            if path == "/static/chat.js": return self.send(200 if CHAT_JS else 404, CHAT_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/ord.js": return self.send(200 if ORD_JS else 404, ORD_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/lp.js": return self.send(200 if LP_JS else 404, LP_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/lppx.js": return self.send(200 if LPPX_JS else 404, LPPX_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/videos.js": return self.send(200 if VIDEOS_JS else 404, VIDEOS_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/webpx.js": return self.send(200 if WEBPX_JS else 404, WEBPX_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path in ("/forgot", "/forgot/reset"): return pwd_routes.get(self, store, path)      # v74: نسيت كلمة السر (عامة بلا دخول)
            if path.startswith("/ref/"): return growth_routes.ref_get(self, store, path)      # v84b: رابط دعوة (عام)
            if path == "/static/growth.js": return growth_routes.get(self, store, cfg, path)      # v84a: الفحص المجاني (مطفي افتراضياً)
            if path == "/static/menu.js": return self.send(200 if MENU_JS else 404, MENU_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/fb.js": return self.send(200 if FB_JS else 404, FB_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/static/acct.js": return self.send(200 if ACCT_JS else 404, ACCT_JS, "application/javascript; charset=utf-8", extra=JSC)
            if path == "/read/status": return self.read_status()
            if path == "/interests/search": return self.interests_search()
            if path == "/videos/search": return self.videos_search()
            if path == "/pixels/search": return self.pixels_search()
            if path == "/assistant/poll": return self.assistant_poll()
            if path == "/login":
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.login_page(csrf, rev=self.rev_of()), cookies=ck)
            if path == "/signup":
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.signup_page(csrf, rev=self.rev_of()), cookies=ck)
            if path == "/signup/wait": return self.signup_wait()
            if path in ("/auth/facebook", "/auth/facebook/callback"): return self.fb_login(path)
            if path in ("/about", "/privacy", "/terms", "/data-deletion"): return self.send(200, pages.legal_page(path[1:]))      # عامة بلا دخول (مطلوبة بإعدادات تطبيق فيسبوك)
            if path == "/invite":
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                if "code" not in qs: return self.send(200, pages.invite_code_page())
                n = sec.norm_invite(qs["code"][0])
                if not n:
                    log("invite_miss ref=- state=malformed len=%d" % len(qs["code"][0])); time.sleep(0.5)
                    return self.send(400, pages.invite_code_page("الرمز لازم يكون 12 حرف/رقم (مثل 7k3m-q9xp-4tn2). تأكد منه وأعد الكتابة."))
                return self.send(302, "", location="/invite/" + n)
            if path.startswith("/invite/"):
                tok = path[len("/invite/"):]; h = sec.invite_hash(tok)
                if h is None:
                    log("invite_miss ref=- state=malformed len=%d" % len(tok)); time.sleep(0.5)
                    return self.send(404, pages.invite_code_page("الرابط ناقص أو غلط. اكتب رمز الدعوة (12 خانة) هنا بدل الرابط."))
                try: info = store.invite_peek(h)
                except Exception: return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if not info: return self.bad_invite(h)
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.invite_page(csrf, tok, info.get("email"), ""), cookies=ck)
            w0 = self.session()
            if w0 and w0.get("trial_expired"):                       # التجربة انتهت: كل الصفحات تقفل ما عدا الخروج (POST) وصفحة الاشتراك
                csrf, ck = self.csrf_cookie(); return self.send(403, pages.trial_expired_page(csrf, w0.get("name")), cookies=ck)
            if path == "/link/facebook-share": return self.share_page()
            if path in ("/link", "/link/tiktok", "/tiktok/callback", "/link/snapchat", "/snap/callback", "/link/facebook", "/facebook/callback"):
                return self.link_routes(path)
            if path.startswith("/account/") or path.startswith("/action/"): return self.web_pages(path)
            if path == "/campaigns": return self.campaigns_view()
            if path == "/email-reports": return self.mail_view()
            if path == "/agents": return self.agents_view()
            if path == "/resellers": return self.resellers_view()      # v147: لوحة المالك للوكلاء
            if path == "/plans": return self.plans_view()
            if path in ("/pages", "/pages/new", "/orders", "/orders.csv") or path.startswith("/pages/"): return self.lp_get(path)
            if path == "/referrals": return growth_routes.ref_page_get(self, store, cfg)      # v84b: صفحة دعوة الأصدقاء (بعد الدخول)
            if path == "/admin/growth": return growth_routes.admin_get(self, store)      # v84a: مركز النمو (أدمن)
            if path == "/admin/pages" or path.startswith("/admin/pages/"): return self.lp_admin_get(path)
            if path == "/topup" or path.startswith("/topup/"): return self.topup_view(path)
            if path == "/launch": return self.launch_hub()
            if path == "/launch/dual": return self.launch_dual_form()      # v136b: حملة مزدوجة (ميتا + تيك توك) بخطوة وحدة
            if path == "/admin": return self.admin_view()
            if path == "/":
                who = self.session()
                if not who:
                    csrf, ck = self.csrf_cookie(); gx, gck = growth_routes.landing_extra(self, store)      # v84a: زر الفحص المجاني (فاضي لو مطفي)
                    return self.send(200, pages.welcome_page(csrf, rev=self.rev_of(), extra=gx), cookies=ck + gck)      # v65: بوابة الضيف بزرّين
                csrf, ck = self.csrf_cookie()
                try: dash = store.dashboard(who["user_id"])
                except Exception as e:
                    dash = None; note = "تعذّر جلب البيانات حالياً، حاول بعد قليل."; log("dashboard_error %s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:200]))
                else: note = "" if dash else "حسابك غير متاح حالياً."
                accts, camps, status = (dash.get("accounts") or [], dash.get("campaigns") or [], dash.get("status")) if dash else ([], [], None)
                who = {**who, "status": status}; pages.CTX.who = who; pages.CTX.csrf = csrf
                pages.CTX.bal = self.menu_bal(who["user_id"])
                fbs = (pages.CTX.bal or {}).get("fb") if any(isinstance(a, dict) and a.get("platform") == "meta" and a.get("enabled") for a in accts) else None      # بطاقة فيسبوك فقط لمن عنده حساب ميتا مفعّل
                try: report = store.latest_report(who["user_id"])
                except Exception as e: log("latest_report_error %s" % type(e).__name__); report = None
                try: perf = dash_ui.perf_summary(store.my_campaigns(who["user_id"]))      # v127: صرف/نتائج حقيقية من سجل الحارس (DB فقط)، أي فشل = ما نعرض البطاقة
                except Exception as e: log("perf_error %s" % type(e).__name__); perf = None
                return self.send(200, pages.dashboard_page(csrf, who, accts, camps, note, self.chat_of(who["user_id"]), self.link_buttons(), self.rev_of(who["user_id"]), report, growth=growth_routes.dash_card(self, store, cfg, who["user_id"]), perf=perf, fbs=fbs), cookies=ck)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        # ---- POST ----
        def do_POST(self):
            pages.CTX.__dict__.clear(); path = urllib.parse.urlsplit(self.path).path; pages.CTX.path = path; self._dgrw = False; self._rsrw = False
            if path == "/internal/order": return self.internal_order()
            mimg = LP_IMG_RE.fullmatch(path)
            if mimg: return self.lp_image_upload(mimg.group(1))
            f = self.form()
            if f is None: return self.send(413, "too large", "text/plain")
            if not sec.csrf_ok(self.cookies().get("csrf"), f.get("csrf")):
                if self.headers.get("X-Chat") == "1": return self.send(403, json.dumps({"error": "انتهت الجلسة. حدّث الصفحة وحاول من جديد."}, ensure_ascii=False), "application/json; charset=utf-8")
                return self.send(403, pages.message_page("انتهت الجلسة", "حدّث الصفحة وحاول من جديد."))
            if path == "/growth/ev": return growth_routes.post(self, store, cfg, path, f)      # v84a (CSRF مطبّق أعلاه)
            if path == "/admin/growth/set": return growth_routes.admin_post(self, store, f)
            if path == "/admin/growth/ref": return growth_routes.admin_ref_post(self, store, f)
            if path == "/login": return self.login(f)
            if path == "/logout":
                sid = self.cookies().get("sid")
                if sec.valid_token(sid):
                    try: store.session_delete(sec.token_hash(sid))
                    except Exception: pass
                return self.send(302, "", location="/login", cookies=["sid=; Max-Age=0" + flags])
            if path in ("/forgot", "/forgot/verify", "/forgot/reset"): return pwd_routes.post(self, store, path, f)
            if path == "/signup": return self.signup(f)
            if path == "/assistant/send": return self.assistant_send(f)
            if path == "/push/sub": return self.push_sub(f)
            if path == "/link/facebook-share": return self.share_post(f)
            if path == "/link/facebook-share/cancel": return self.share_cancel_post()
            if path == "/link/facebook-share/recheck": return self.share_recheck_post()
            if path == "/launch/preview": return self.launch_preview(f)
            if path == "/launch/dual/preview": return self.launch_dual_preview(f)
            if path == "/launch/dual/confirm": return self.launch_dual_confirm(f)
            if path == "/launch/confirm": return self.launch_confirm(f)
            if path == "/launch/plain": return self.launch_plain(f)
            if path == "/campaign/status": return self.campaign_status(f)
            if path in ("/admin/note", "/admin/note/off"): return self.admin_note(path, f)
            if path == "/admin/message": return self.admin_message(f)
            if path == "/admin/topup": return self.admin_topup(f)
            if path == "/admin/sub": return self.admin_sub(f)
            if path == "/email-reports/save": return self.mail_post(f)
            if path.startswith("/ag/"): return self.rs_post(path, f)      # v147
            if path.startswith("/resellers/"): return self.resellers_post(path, f)      # v147
            if path.startswith("/d/"): return self.dg_post(path, f)      # v122: «الوكيل» (واجهة العميل)
            if path.startswith("/agents/"): return self.agents_post(path, f)      # v122: لوحة المالك
            if path in ("/pages/save", "/orders/status", "/orders/delete") or (path.startswith("/pages/") and path.count("/") in (3, 4)): return self.lp_post(path, f)
            if path == "/admin/pages/decide": return self.lp_admin_decide(f)
            if path.startswith("/invite/"): return self.invite(path[len("/invite/"):], f)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        # ---- رفع حملات تيك توك من الموقع (هجرة 84) ----
        ACT_ERR = {"launch_disabled": (403, "الرفع من الموقع غير مفعّل لحسابك."), "chat_disabled": (403, "المحادثة غير مفعّلة لحسابك (أو انتهت تجربتك)."), "account_invalid": (400, "الحساب أو عملته تغيّرت. ارجع للوحة وحاول من جديد."),
                   "plan_platform": (403, "هذي المنصة مو ضمن باقتك الحالية. للترقية افتح «الباقات» من القائمة."),
                   "plan_instagram": (403, "الإنستغرام مو ضمن باقتك الحالية (فيسبوك فقط). للترقية افتح «الباقات» من القائمة."),
                   "trial_limit": (403, "وصلت الحد الأقصى: حسابك المجاني يسمح بأول 3 حملات وانرفعت كلها. للمزيد اشترك أو تواصل مع الدعم واتساب 07738222489."),
                   "rate_limited": (429, "وصلت حد الأمان بسرعة الرفع (60 حملة بالدقيقة). انتظر ثواني وكمّل."), "action_in_progress": (409, "حسابك المجاني يرفع حملة وحدة بنفس الوقت. انتظر تخلص الأولى وبعدين ارفع ثانية."),
                   "daily_cap": (403, "وصلت سقف الصرف اليومي للموقع (مجموع ميزانيات آخر 24 ساعة). ينفتح لك تدريجياً بعد 24 ساعة على رفعاتك، أو كلّم الدعم لرفع السقف."), "action_invalid": (400, "انتهت صلاحية المراجعة أو انستعملت. ارجع وراجع الحملة من جديد."),
                   "user_inactive": (403, "الحساب غير فعّال."), "dg_inactive": (403, "هذا الرابط ملغى أو منتهي. اطلب رابطاً جديداً من صاحب الحساب."), "dg_role": (403, "صلاحيتك مشاهدة فقط: ما تقدر ترفع حملات."),
                   "dg_account": (403, "هذا الحساب مو ضمن صلاحيتك."), "rs_inactive": (403, "حساب الوكيل غير فعّال."), "rs_account": (403, "هذه الوكالة مو من وكالاتك."), "rs_bal_unknown": (403, "رصيد هذي الوكالة غير معروف حالياً (القراءة قديمة أو بعملة مختلفة). انتظر دقايق وحدّث وحاول من جديد."), "rs_balance": (403, "رصيد الوكالة ما يكفي لهذي الحملة (مجموع ميزانياتها أكبر من المتاح). قلّل الميزانية أو اشحن الوكالة."), "rs_daily": (429, "وصلت حد الرفع اليومي للوكيل (50 حملة)."), "dg_allowance": (403, "رصيد الرفع المخصص لك ما يكفي لهذي الحملة. لو رصيدك يومي انتظر لباجر (يتجدد)، وإلا كلّم صاحب الحساب حتى يزيد رصيدك."), "dg_spent_out": (403, "رصيدك خلص (وصل الصرف السقف) وحملاتك انوقفت. لو رصيدك يومي يتجدد باجر، وإلا كلّم صاحب الحساب يزيد رصيدك."), "dg_daily_limit": (403, "وصلت الحد اليومي لعدد الحملات اللي حدده لك صاحب الحساب. جرّب باجر أو كلّمه يزيد الحد."), "bad_message": (400, "الرسالة فاضية أو طويلة (الحد 3000 حرف).")}

        def act_error(self, e):
            msg = str(e)
            if "trial_limit" in msg: log("action_error trial_limit"); return self.send(403, pages.limit_page())
            for k, (code, text) in self.ACT_ERR.items():
                if k in msg: log("action_error %s" % k); return self.send(code, pages.message_page("ما تم", text))
            log("action_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))

        def launch_on(self, uid):
            """هل نموذج الرفع شغال؟ ويضبط سبب الإغلاق لصفحات الحساب (preparing = الحساب يتجهّز تلقائياً بعد الربط، off = مطفّى صراحةً)."""
            st = getattr(store, "launch_state", None)
            try: s = st(uid) if st else ("ok" if store.launch_enabled(uid) else "off")
            except Exception as e: log("launch_state_error %s" % type(e).__name__); raise
            pages.CTX.launch_why = s
            return s == "ok"

        def tt_preflight_of(self, uid, acct_id):
            """v112: حالة فحص تيك توك المسبق (disabled/not_ready/expired/auth/noperm/limit/ok) أو None. أي فشل قراءة = None (ما نمنع بسبب فحص مساعد)."""
            try: r = store.tt_preflight(uid, acct_id); return (r or {}).get("state") if isinstance(r, dict) else None
            except Exception as e: log("tt_preflight_error %s" % type(e).__name__); return None

        def meta_health_of(self, uid, acct_id):
            """v80b: حالة الفحص الاستباقي لحساب فيسبوك (أو None). أي فشل بالقراءة = None (ما نمنع ولا نعطّل صفحة بسبب فحص مساعد)."""
            try: return store.meta_health(uid, acct_id)
            except Exception as e: log("meta_health_error %s" % type(e).__name__); return None

        def tiktok_account(self, who, acct_id, platform="tiktok"):
            dash = store.dashboard(who["user_id"])
            for a in (dash or {}).get("accounts") or []:
                if a.get("platform") == platform and str(a.get("external_id")) == acct_id and a.get("enabled"): return a
            return None

        def menu_bal(self, uid):
            """أرصدة قائمة الموقع (فيسبوك/تيك توك/سناب شات) بقراءة وحدة بالطابور (تنعاد 5 دقايق). أي فشل = «غير متاح» والموقع يشتغل."""
            try:
                r = store.read_request(uid, "menubal", "all", 300); rid = str((r or {}).get("read_id") or ""); g = store.read_get(uid, rid) if re.fullmatch(r"[0-9a-f-]{36}", rid) else None
                if isinstance(g, dict) and g.get("status") == "done": return {"read_id": "", "res": self.menu_res(g.get("result")), "fb": self.fb_res(g.get("result"))}
                if isinstance(g, dict) and g.get("status") == "failed": return {"read_id": "", "res": {}, "fb": {"unavailable": True}}
                return {"read_id": rid, "res": None, "fb": {"pending": True}}
            except Exception as e:
                log("menu_bal_error %s" % ("rate" if "rate_limited" in str(e) else type(e).__name__)); return {"read_id": "", "res": {}, "fb": {"unavailable": True}}

        @staticmethod
        def fb_res(res):
            """أرقام فيسبوك الحية للوحة من نتيجة قراءة menubal (حقل fbstats من العامل): أرقام مفحوصة فقط. غير صالح = «غير متاح» (ما نخترع صفر)."""
            f = res.get("fbstats") if isinstance(res, dict) else None
            if not isinstance(f, dict): return {"unavailable": True}
            out = {"n": 0}
            for k in ("today", "d7"):
                v = f.get(k); out[k] = None
                if isinstance(v, dict):
                    try:
                        sp, ms = round(float(v["spend"]), 2), int(v["msgs"])
                        co = round(float(v["cost"]), 2) if v.get("cost") is not None else None
                        if sp >= 0 and ms >= 0: out[k] = {"spend": sp, "msgs": ms, "cost": co}
                    except (KeyError, TypeError, ValueError): out[k] = None
            if out["today"] is None and out["d7"] is None: return {"unavailable": True}
            return out

        @staticmethod
        def menu_res(res):
            out = {}
            for k in ("tiktok", "meta", "snap"):
                v = (res or {}).get(k) if isinstance(res, dict) else None
                t = str(v.get("text") or "") if isinstance(v, dict) else ""
                out[k] = t[:120] or "غير متاح"
            return out

        @staticmethod
        def bal_text(res):
            if not isinstance(res, dict): return ""
            if res.get("kind") == "meta":
                parts = ([res["status"]] if res.get("status") else []) + (["مستحق " + pages.fmt_money(res["due"], res.get("currency"))] if res.get("due") is not None else []) + (["صرف كلي " + pages.fmt_money(res["spent"], res.get("currency"))] if res.get("spent") is not None else [])
                return " · ".join(parts)
            if res.get("balance") is None: return ""
            t = pages.fmt_money(res.get("balance"), res.get("currency"))
            return t + ((" · مجمّد " + pages.fmt_money(res["frozen"], res.get("currency"))) if res.get("kind") == "bc" and res.get("frozen") else "")

        def chat_of(self, uid):
            """المحادثة لو الميزة مفعّلة (وإلا None فما يظهر الزر). أي فشل = ما يظهر الزر (الموقع يشتغل بدونه)."""
            try:
                if not store.chat_enabled(uid): return None
                ch = store.chat_list(uid, 30)
                if isinstance(ch, dict) and agent_pro_on((cfg or {}).get("agent_pro"), getattr(pages.CTX, "who", None)): ch["pro"] = True      # v119: واجهة موظف الترويج لمن فُعّل له فقط
                return ch
            except Exception as e:
                log("chat_list_error %s" % type(e).__name__); return None

        def rev_of(self, uid=None):
            """ملخص الآراء المعتمدة (+ تقييم المستخدم نفسه). أي فشل = None (الصفحة تنعرض بلا قسم الآراء)."""
            out = {}
            try: out["summary"] = store.review_summary()
            except Exception as e: log("review_read_error %s" % type(e).__name__)
            try: out["videos"] = store.videos_list()           # v89: فيديوهات الشرح (فشلها ما يكسر الصفحة)
            except Exception as e: log("videos_read_error %s" % type(e).__name__)
            return out or None

        def client_ip(self):
            xff = self.headers.get("X-Forwarded-For", "")           # Caddy يضع IP الزائر (آخر قيمة)؛ بدونه نستعمل عنوان الاتصال
            return (xff.split(",")[-1].strip() if xff else self.client_address[0])[:64]

        SIGNUP_ERR = {"bad_phone": (400, "اكتب رقم هاتف عراقي صحيح (مثل 07701234567)."), "email_taken": (409, "هذا الإيميل مسجّل من قبل. سجّل دخولك."), "signup_rate_limited": (429, "سجّلت أكثر من مرة بوقت قصير. حاول بعد ساعة أو تواصل مع الدعم."),
                      "signup_busy": (429, "الضغط عالي هسه. حاول بعد شوي."), "signup_closed": (503, "التسجيل المجاني مغلق مؤقتاً (امتلأت الأماكن). تواصل مع الدعم عبر واتساب."),
                      "bad_name": (400, "الاسم غير صالح (2 إلى 60 حرف)."), "bad_email": (400, "الإيميل غير صالح.")}

        def signup(self, f):
            csrf = self.cookies().get("csrf")
            name = " ".join(str(f.get("name", "")).split())[:60]; email = str(f.get("email", "")).strip().lower()[:120]
            pwd, conf = str(f.get("password", ""))[:sec.MAX_PWD], str(f.get("confirm", ""))[:sec.MAX_PWD]
            if str(f.get("hp_field", "")).strip(): log("signup_honeypot"); return self.send(200, pages.signup_wait_page())          # روبوت: نتصرف كأنه نجح ولا ننشئ شي
            phone_raw = str(f.get("phone", "")); phone = launch.wa_local(phone_raw[:30]) or ""
            again = lambda m, code=400: self.send(code, pages.signup_page(csrf, m, name, email, None, phone or " ".join(phone_raw.split())[:20]))
            if len(name) < 2: return again("اكتب اسمك (حرفين فأكثر).")
            if not EMAIL_RE.fullmatch(email): return again("الإيميل غير صالح.")
            if not phone: return again("اكتب رقم هاتف عراقي صحيح (مثل 07701234567).")
            problem = sec.password_problem(pwd, conf)
            if problem: return again(problem)
            tok = sec.new_token()
            try: store.signup_create(name, email, sec.hash_password(pwd), sec.ip_hash(self.client_ip()), sec.token_hash(tok), phone)
            except Exception as e:
                msg = str(e)
                for k, (code, why) in self.SIGNUP_ERR.items():
                    if k in msg: log("signup_refused %s" % k); return again(why, code)
                log("signup_error %s" % type(e).__name__); return again("خطأ مؤقت. حاول بعد قليل.", 503)
            rck = growth_routes.ref_attach(self, store, sec.token_hash(tok), sec.ip_hash(self.client_ip()))      # v84b: يربط الإحالة بصمت (ما يعطل التسجيل)
            growth_routes.signup_note(self, store, sec.token_hash(tok))      # v84c: يصنّف مصدر التسجيل للقياس (بعد ربط الإحالة)
            log("signup_requested"); return self.send(302, "", location="/signup/wait", cookies=["sg=%s%s; Max-Age=1800" % (tok, flags)] + rck)

        def signup_wait(self):
            tok = self.cookies().get("sg"); clear = "sg=; Max-Age=0" + flags
            if not sec.valid_token(tok): return self.send(302, "", location="/signup")
            try: st = store.signup_state(sec.token_hash(tok))
            except Exception: return self.send(200, pages.signup_wait_page())
            s = st.get("status")
            if s in ("pending", "processing"): return self.send(200, pages.signup_wait_page())
            if s == "failed": return self.send(200, pages.signup_wait_page(True, st.get("msg")), cookies=[clear])
            uid = st.get("user_id")
            if s == "done" and uid:
                sid = sec.new_token()
                try:
                    r, dvck = self.open_session(uid, sid)
                    if r.get("ok") is False: return self.send(302, "", location="/login", cookies=[clear])
                    store.login_ok(uid)
                except Exception: return self.send(200, pages.signup_wait_page())
                return self.send(302, "", location="/", cookies=["sid=%s%s; Max-Age=%d" % (sid, flags, SESSION_HOURS * 3600), dvck, clear])
            return self.send(302, "", location="/signup", cookies=[clear])

        def fb_login(self, path):
            """v100: «المتابعة بفيسبوك» لدخول/تسجيل الموقع (public_profile + email فقط؛ لا ربط حسابات إعلانية). البوابة بلا أسرار: تخزّن الرمز وعامل الربط يبدّله ويحسم الهوية (web.fb_auth_resolve)."""
            aid, red = cfg.get("meta_app_id") or "", cfg.get("fb_login_redirect") or ""
            if not (sec.META_ID_RE.fullmatch(aid) and red.startswith("https://")): return self.send(503, pages.message_page("غير مفعّل", "الدخول بفيسبوك غير مفعّل بعد. سجّل بالإيميل وكلمة السر."))
            if path == "/auth/facebook":
                state = sec.new_state()
                url = "https://www.facebook.com/v21.0/dialog/oauth?" + urllib.parse.urlencode({"client_id": aid, "redirect_uri": red, "state": state, "response_type": "code", "scope": "public_profile,email"}, quote_via=urllib.parse.quote)
                return self.send(302, "", location=url, cookies=["fbs=%s%s; Max-Age=600" % (state, flags)])
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=12)
            clear_s = "fbs=; Max-Age=0" + flags
            if (qs.get("error") or [""])[0]: log("fb_login_denied"); return self.send(400, pages.message_page("ما اكتمل الدخول", "ما وافقت على الدخول عند فيسبوك (أو انلغى). تقدر ترجع وتحاول، أو سجّل بالإيميل."), cookies=[clear_s])
            code = (qs.get("code") or [""])[0]; state = (qs.get("state") or [""])[0]; want = self.cookies().get("fbs") or ""
            if not (sec.valid_state(state) and sec.AUTH_CODE_RE.fullmatch(code) and want and hmac.compare_digest(want, state)):
                log("fb_login_bad_state"); return self.send(400, pages.message_page("ما اكتمل الدخول", "انتهت المحاولة أو الرابط مو صحيح. ارجع واضغط «المتابعة بفيسبوك» من جديد."), cookies=[clear_s])
            tok = sec.new_token()
            try: store.fb_auth_begin(sec.token_hash(tok), code, sec.ip_hash(self.client_ip()))
            except Exception as e:
                msg = str(e)
                for k, (st_code, why) in self.SIGNUP_ERR.items():
                    if k in msg: log("fb_login_refused %s" % k); return self.send(st_code, pages.message_page("ما اكتمل الدخول", why), cookies=[clear_s])
                log("fb_login_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."), cookies=[clear_s])
            log("fb_login_requested"); return self.send(302, "", location="/signup/wait", cookies=["sg=%s%s; Max-Age=600" % (tok, flags), clear_s])

        def assistant_send(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            text = str(f.get("text", ""))[:3000]; js = self.headers.get("X-Chat") == "1"
            try: sent = store.chat_send(who["user_id"], text)
            except Exception as e:
                msg = str(e)
                if js:
                    for k, (code, why) in self.ACT_ERR.items():
                        if k in msg: return self.send(code, json.dumps({"error": why}, ensure_ascii=False), "application/json; charset=utf-8")
                    if "chat_busy" in msg: return self.send(409, json.dumps({"error": "لسا أرد على رسالتك السابقة. انتظر شوي."}, ensure_ascii=False), "application/json; charset=utf-8")
                    log("chat_send_error %s" % type(e).__name__); return self.send(503, json.dumps({"error": "خطأ مؤقت. حاول بعد قليل."}, ensure_ascii=False), "application/json; charset=utf-8")
                if "chat_busy" in msg or "rate_limited" in msg: log("chat_send %s" % ("busy" if "chat_busy" in msg else "rate_limited")); return self.send(302, "", location="/#assistant")
                return self.act_error(e)
            if js: return self.send(200, json.dumps({"id": int((sent or {}).get("msg_id") or 0)}), "application/json; charset=utf-8")
            return self.send(302, "", location="/#assistant")

        def push_key(self):
            who = self.session(); j = lambda c, o: self.send(c, json.dumps(o), "application/json; charset=utf-8")
            if not who: return j(401, {})
            try: k = store.push_key()
            except Exception as e: log("push_key_error %s" % type(e).__name__); return j(503, {})
            return j(200, {"key": k}) if k else j(404, {})

        def push_sub(self, f):
            """v139: يسجّل اشتراك Web Push لجهاز المستخدم الحالي فقط. التحقق: endpoint على نطاقات خدمات الدفع، ومفاتيح بالطول الصحيح (تتكرر بقاعدة البيانات)."""
            who = self.session(); j = lambda c, o: self.send(c, json.dumps(o, ensure_ascii=False), "application/json; charset=utf-8")
            if not who: return j(401, {})
            ep, k, a = str(f.get("endpoint", ""))[:600], str(f.get("p256dh", ""))[:120], str(f.get("auth", ""))[:40]
            if not (PUSH_EP_RE.fullmatch(ep) and re.fullmatch(r"[A-Za-z0-9_-]{80,100}", k) and re.fullmatch(r"[A-Za-z0-9_-]{20,30}", a)): return j(400, {"error": "bad_subscription"})
            try: store.push_subscribe(who["user_id"], ep, k, a, str(self.headers.get("User-Agent") or "")[:200])
            except Exception as e: log("push_sub_error %s" % type(e).__name__); return j(503, {"error": "temp"})
            return j(200, {"ok": True})

        def assistant_poll(self):
            who = self.session()
            if not who: return self.send(401, "{}", "application/json; charset=utf-8")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); a = (q.get("after") or ["0"])[0]
            after = int(a) if a.isdigit() and len(a) < 15 else 0
            csrf, ck = self.csrf_cookie()
            chat = self.chat_of(who["user_id"])
            if chat is None: return self.send(404, "{}", "application/json; charset=utf-8")
            items = [{"id": int(m.get("msg_id") or 0), "html": pages.chat_bubble(m, csrf)} for m in chat.get("messages") or [] if int(m.get("msg_id") or 0) > after]
            unread = max(0, int(chat.get("unread") or 0))
            if (q.get("seen") or [""])[0] == "1":         # المستخدم فاتح المحادثة: كل شي صار مقروء (تعديل صفه فقط)
                try: store.chat_seen(who["user_id"]); unread = 0
                except Exception as e: log("chat_seen_error %s" % type(e).__name__)
            return self.send(200, json.dumps({"pending": bool(chat.get("pending")), "items": items, "unread": unread}, ensure_ascii=False), "application/json; charset=utf-8", cookies=ck)

        def camps_state(self, uid, acct_id, refresh=False, kind="campaigns", ttl=None):
            """يطلب/يعيد قراءة حية للحساب (حملات: تنعاد خلال دقيقتين وزر تحديث يفرض جديدة؛ صفحات الهبوط: 10 دقايق). أي فشل = None (الصفحة تشتغل بدونها)."""
            try:
                r = store.read_request(uid, kind, acct_id, 0 if (refresh and kind != "snaptarget") else ttl if ttl is not None else {"pages": 600, "snaptarget": 86400, "snapmedia": 300}.get(kind, 120)); rid = str((r or {}).get("read_id") or "")
                g = store.read_get(uid, rid) if re.fullmatch(r"[0-9a-f-]{36}", rid) else None
                return {**g, "read_id": rid} if isinstance(g, dict) else None
            except Exception as e:
                log("read_error %s" % ("rate" if "rate_limited" in str(e) else type(e).__name__)); return None

        def interests_search(self):
            """بحث اهتمامات تيك توك (JSON): يطلب قراءة بالطابور وترجع read_id يتابعه JS عبر /read/status. النتائج تنعاد لنفس الكلمة 24 ساعة."""
            who = self.session(); dgd = None if who else self.dg_session()
            if dgd and dgd.get("role") == "admin": who = {"user_id": dgd["owner_user_id"]}
            else: dgd = None
            if not who: return self.send(401, "{}", "application/json; charset=utf-8")
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); kind = "meta_interests" if (qs.get("p") or [""])[0] == "meta" else "interests"      # v53: بحث فيسبوك (meta) أو تيك توك
            q = " ".join((qs.get("q") or [""])[0].split())[:40]
            if len(q) < 2: return self.send(400, json.dumps({"error": "اكتب كلمتين أو أكثر من حرفين."}, ensure_ascii=False), "application/json; charset=utf-8")
            try:
                if not store.launch_enabled(who["user_id"]): return self.send(403, json.dumps({"error": "الرفع من الموقع غير مفعّل لحسابك."}, ensure_ascii=False), "application/json; charset=utf-8")
                r = store.dg_read_request(dgd["delegate_id"], "interests", q, 86400) if dgd and kind == "interests" else (None if dgd else store.read_request(who["user_id"], kind, q, 86400))
                if dgd and kind != "interests": return self.send(403, json.dumps({"error": "غير متاح."}, ensure_ascii=False), "application/json; charset=utf-8")
            except Exception as e:
                m = str(e); log("interests_search_error %s" % ("rate" if "rate_limited" in m else type(e).__name__))
                return self.send(429 if "rate_limited" in m else 503, json.dumps({"error": "طلبات كثيرة، انتظر شوي." if "rate_limited" in m else "خطأ مؤقت، حاول بعد قليل."}, ensure_ascii=False), "application/json; charset=utf-8")
            return self.send(200, json.dumps({"id": str((r or {}).get("read_id") or "")}), "application/json; charset=utf-8")

        def videos_search(self):
            """v67: فيديوهات صفحة العميل لاختيار الفيديو بدل لصق رابط (JSON). يطلب قراءة بالطابور (meta.list_page_videos) ويتابعها JS عبر /read/status."""
            who = self.session()
            if not who: return self.send(401, "{}", "application/json; charset=utf-8")
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); page = (qs.get("page") or [""])[0].strip()
            J = "application/json; charset=utf-8"
            if not re.fullmatch(r"[0-9]{5,25}", page): return self.send(400, json.dumps({"error": "اختار الصفحة أول."}, ensure_ascii=False), J)
            try:
                if not store.launch_enabled(who["user_id"]): return self.send(403, json.dumps({"error": "الرفع من الموقع غير مفعّل لحسابك."}, ensure_ascii=False), J)
                r = store.read_request(who["user_id"], "page_videos", page, 600)
            except Exception as e:
                m = str(e); log("videos_search_error %s" % ("rate" if "rate_limited" in m else "page" if "page_invalid" in m else type(e).__name__))
                if "page_invalid" in m: return self.send(400, json.dumps({"error": "هذي الصفحة مو مربوطة بحسابك."}, ensure_ascii=False), J)
                return self.send(429 if "rate_limited" in m else 503, json.dumps({"error": "طلبات كثيرة، انتظر شوي." if "rate_limited" in m else "خطأ مؤقت، حاول بعد قليل."}, ensure_ascii=False), J)
            return self.send(200, json.dumps({"id": str((r or {}).get("read_id") or "")}), J)

        def pixels_search(self):
            """v79c: بكسلات حساب تيك توك للعميل لاختيارها ببناء صفحة الهبوط (JSON). قراءة بالطابور (tiktok.read_pixels)، الحساب لازم يكون من حساباته المفعّلة (تتحقق منه القاعدة)."""
            who = self.session(); J = "application/json; charset=utf-8"; dgd = None if who else self.dg_session()
            if dgd and dgd.get("role") == "admin": who = {"user_id": dgd["owner_user_id"]}
            else: dgd = None
            if not who: return self.send(401, "{}", J)
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); acct = (qs.get("acct") or [""])[0].strip()
            if not re.fullmatch(r"[0-9]{5,25}", acct): return self.send(400, json.dumps({"error": "اختار حساب تيك توك أول."}, ensure_ascii=False), J)
            try: r = store.dg_read_request(dgd["delegate_id"], "pixels", acct, 300) if dgd else store.read_request(who["user_id"], "pixels", acct, 300)
            except Exception as e:
                m = str(e); log("pixels_search_error %s" % ("rate" if "rate_limited" in m else "acct" if "account_invalid" in m else type(e).__name__))
                if "account_invalid" in m: return self.send(400, json.dumps({"error": "هذا الحساب مو مربوط بحسابك."}, ensure_ascii=False), J)
                return self.send(429 if "rate_limited" in m else 503, json.dumps({"error": "طلبات كثيرة، انتظر شوي." if "rate_limited" in m else "خطأ مؤقت، حاول بعد قليل."}, ensure_ascii=False), J)
            return self.send(200, json.dumps({"id": str((r or {}).get("read_id") or "")}), J)

        def read_status(self):
            who = self.session(); dgd = None if who else self.dg_session()
            if not who and not dgd: return self.send(401, "{}", "application/json; charset=utf-8")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); rid = (q.get("id") or [""])[0]
            if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", rid): return self.send(400, "{}", "application/json; charset=utf-8")
            try: g = store.dg_read_get(dgd["delegate_id"], rid) if dgd else store.read_get(who["user_id"], rid)
            except Exception as e: log("read_status_error %s" % type(e).__name__); return self.send(503, "{}", "application/json; charset=utf-8")
            if not isinstance(g, dict): return self.send(404, "{}", "application/json; charset=utf-8")
            res = g.get("result"); cur = str(res.get("currency") or "") if isinstance(res, dict) else ""
            a = (q.get("a") or [""])[0]; a = a if re.fullmatch(r"[0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", a) else ""
            if g.get("kind") == "menubal":
                return self.send(200, json.dumps({"status": g.get("status"), "res": self.menu_res(res), "message": str(g.get("message") or "")[:200]}, ensure_ascii=False), "application/json; charset=utf-8")
            if g.get("kind") in ("balance", "bcbalance"):
                return self.send(200, json.dumps({"status": g.get("status"), "text": self.bal_text(res) or "غير متاح", "message": str(g.get("message") or "")[:200]}, ensure_ascii=False), "application/json; charset=utf-8")
            if g.get("kind") in ("interests", "meta_interests"):        # JSON بلا HTML: JS يرسمها بـtextContent
                items = [{"id": str(x.get("id")), "name": str(x.get("name") or "")[:80], **({"size": int(x["size"])} if isinstance(x.get("size"), (int, float)) and not isinstance(x.get("size"), bool) and x["size"] > 0 else {})}
                         for x in ((res or {}).get("items") or []) if isinstance(x, dict) and re.fullmatch(r"[0-9]{3,25}", str(x.get("id")))][:60] if isinstance(res, dict) else []
                return self.send(200, json.dumps({"status": g.get("status"), "items": items, "market": str((res or {}).get("market") or "")[:80] if isinstance(res, dict) else "", "message": str(g.get("message") or "")[:200]}, ensure_ascii=False), "application/json; charset=utf-8")
            if g.get("kind") == "page_videos":      # JSON بلا HTML: JS يرسمها بـtextContent؛ الرابط يتحقق منه الخادم بنفس قاعدة رابط المنشور
                items = [{"id": str(x.get("id")), "url": str(x.get("url") or "")[:300], "title": str(x.get("title") or "")[:60], "created": str(x.get("created") or "")[:10]}
                         for x in ((res or {}).get("items") or []) if isinstance(x, dict) and re.fullmatch(r"[0-9]{5,25}", str(x.get("id"))) and launch.POST_RE.fullmatch(str(x.get("url") or ""))][:10] if isinstance(res, dict) else []
                return self.send(200, json.dumps({"status": g.get("status"), "items": items, "message": str(g.get("message") or "")[:200]}, ensure_ascii=False), "application/json; charset=utf-8")
            if g.get("kind") == "pixels":      # JSON بلا HTML: JS يرسمها بـtextContent؛ الكود يتحقق منه الخادم بنفس قاعدة القاعدة (حروف كبيرة وأرقام 8–32)
                items = [{"id": str(x.get("id")), "name": str(x.get("name") or "")[:60], "code": (str(x.get("code") or "") if re.fullmatch(r"[A-Z0-9]{8,32}", str(x.get("code") or "")) else ""), "events": [str(e)[:40] for e in (x.get("events") or []) if isinstance(e, str)][:20]}
                         for x in ((res or {}).get("items") or []) if isinstance(x, dict) and re.fullmatch(r"[0-9]{5,25}", str(x.get("id")))][:60] if isinstance(res, dict) else []      # v86: البكسل بلا كود عام يبقى بالقائمة (تحويلات موقع ويب تحتاج الرقم فقط)؛ صفحة الهبوط (lppx.js) تتجاهل اللي بلا كود
                return self.send(200, json.dumps({"status": g.get("status"), "items": items, "message": str(g.get("message") or "")[:200]}, ensure_ascii=False), "application/json; charset=utf-8")
            if g.get("kind") in ("snaptarget", "snapmedia"):      # حقول نموذج سناب (HTML جاهز: اختيارات من قراءة سناب فقط)
                fld = pages.snap_target_field if g.get("kind") == "snaptarget" else pages.snap_media_field
                return self.send(200, json.dumps({"status": g.get("status"), "html": fld({**g, "read_id": rid}, a)}, ensure_ascii=False), "application/json; charset=utf-8")
            html = pages.pages_field({**g, "read_id": rid}, a) if g.get("kind") == "pages" else pages.campaigns_card({**g, "read_id": rid}, cur, a)
            return self.send(200, json.dumps({"status": g.get("status"), "html": html}, ensure_ascii=False), "application/json; charset=utf-8")

        def opts_of(self, uid):
            try: o = store.targeting_options(uid)
            except Exception as e:
                log("targeting_options_error %s" % type(e).__name__); o = None
            return o if isinstance(o, dict) else {"countries": ["IQ"], "audiences": []}

        def web_pages(self, path):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]
            m = re.fullmatch(r"/account/meta/(act_[0-9]{5,25})", path)
            if m:
                try:
                    acct = self.tiktok_account(who, m.group(1), "meta")
                    if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
                    enabled = self.launch_on(uid); recent = store.actions_recent(uid, m.group(1), 8) if enabled else []
                    pgs = store.fb_pages(uid) if enabled else []
                except Exception as e:
                    log("account_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.meta_account_page(csrf, who, acct, enabled, recent, "", self.pre_obj("meta"), self.chat_of(uid) if enabled else None, pgs, self.opts_of(uid).get("countries"), health=self.meta_health_of(uid, m.group(1))), cookies=ck)
            m = re.fullmatch(r"/account/snapchat/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path)
            if m:
                try:
                    acct = self.tiktok_account(who, m.group(1), "snapchat")
                    if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
                    enabled = self.launch_on(uid); recent = store.actions_recent(uid, m.group(1), 8) if enabled else []
                except Exception as e:
                    log("account_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                refresh = "refresh=1" in urllib.parse.urlsplit(self.path).query
                tgt = self.camps_state(uid, m.group(1), False, "snaptarget") if enabled else None; med = self.camps_state(uid, m.group(1), refresh, "snapmedia") if enabled else None
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.snap_account_page(csrf, who, acct, enabled, recent, "", self.pre_obj("snapchat"), self.chat_of(uid) if enabled else None, tgt, med), cookies=ck)
            m = re.fullmatch(r"/account/tiktok/([0-9]{5,25})", path)
            if m:
                try:
                    acct = self.tiktok_account(who, m.group(1))
                    if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
                    enabled = self.launch_on(uid); recent = store.actions_recent(uid, m.group(1), 8) if enabled else []
                except Exception as e:
                    log("account_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                refresh = "refresh=1" in urllib.parse.urlsplit(self.path).query
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.account_page(csrf, who, acct, enabled, recent, "", self.pre_obj("tiktok"), ({**self.opts_of(uid), "wa_numbers": self.wa_eligible(uid, m.group(1))}) if enabled else None, self.chat_of(uid) if enabled else None, self.camps_state(uid, m.group(1), refresh), m.group(1), self.camps_state(uid, m.group(1), False, "pages") if enabled else None), cookies=ck)
            m = re.fullmatch(r"/action/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path)
            if m:
                try: a = store.action_get(uid, m.group(1))
                except Exception as e:
                    log("action_get_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if not a: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذي الرفعة."))
                csrf, ck = self.csrf_cookie(); return self.send(200, pages.action_page(a, csrf, who), cookies=ck)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        def launch_preview(self, f, dg=None):
            if dg:      # v122: الوكيل (أدمن): الحساب والمنصة من جلسته مو من النموذج؛ التنفيذ باسم المالك لكن بسقف الوكيل (web.dg_action_create)
                who = {"user_id": dg["owner_user_id"], "plan": {}, "dg": True, "label": dg["label"], "role": dg["role"]}; f = {**f, "account": dg["ad_account"], "platform": "tiktok"}
            else: who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]; acct_id = str(f.get("account", "")); meta = f.get("platform") == "meta"; snap = f.get("platform") == "snapchat"
            if f.get("url") and cfg.get("pages_public_url"): f["url"] = lp_tag_url(f.get("url"), cfg.get("pages_public_url"), f.get("platform"), f.get("name"))      # صفحة هبوط من صفحاتنا: نوسم مصدر الحملة
            if not re.fullmatch(launch.UUID_RE.pattern if snap else r"act_[0-9]{5,25}" if meta else r"[0-9]{5,25}", acct_id): return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
            try:
                acct = self.tiktok_account(who, acct_id, "snapchat" if snap else "meta" if meta else "tiktok")
                if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
                if not store.launch_enabled(uid): return self.send(403, pages.message_page("غير مفعّل", "الرفع من الموقع غير مفعّل لحسابك بعد."))
            except Exception as e: return self.act_error(e)
            _pl = "snapchat" if snap else "meta" if meta else "tiktok"
            if self.platform_flags_of(uid).get(_pl) is False: return self.send(403, pages.blocked_page(_pl))      # v129: دفاع بالعمق (لو دخل بالرابط مباشرة)
            if not meta and not snap:      # v112: فحص مسبق قبل بناء الخطة: السبب بالعربي قبل التأكيد بدل فشل بعده
                msg = pages.TT_PREFLIGHT_MSG.get(self.tt_preflight_of(uid, acct_id))
                if msg: return self.send(400, pages.message_page("حسابك غير جاهز للرفع", msg))
            opts = self.opts_of(uid)
            if dg: opts = {**opts, "dg": True}      # v153.6: «مستمر» للمعلن يحجز 30 يوم (مو 90)
            if not meta and not snap: opts = {**opts, "wa_numbers": self.wa_eligible(uid, acct_id)}      # يرجع نموذج الخطأ بنفس قائمة الأرقام
            if meta:
                try: opts = {**opts, "pages": store.fb_pages(uid)}
                except Exception as e: log("fb_pages_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "تعذّر قراءة صفحاتك. حاول بعد قليل."))
            if meta:      # v80b: الفحص الاستباقي أكّد (قبل أقل من 24 ساعة) إن الحساب غير مشارك/صلاحيته ناقصة: نوقف قبل الرفع برسالة الحل (بدل خطأ #200 بعد ما العميل يعبّي كل شي). غير محسوم/قديم = يمر.
                hb = self.meta_health_of(uid, acct_id)
                if pages.meta_health_bad(hb):
                    csrf, ck = self.csrf_cookie(); return self.send(400, pages.meta_account_page(csrf, who, acct, True, [], pages.META_HEALTH_MSG[hb["state"]], f, None, opts.get("pages"), opts.get("countries"), health=hb), cookies=ck)
            tgt = med = None
            if snap:      # القوائم (محافظات/اهتمامات/فيديوات) من قراءات سناب المخزنة لهذا المستخدم فقط، مو من النموذج
                tgt = self.camps_state(uid, acct_id, False, "snaptarget"); med = self.camps_state(uid, acct_id, False, "snapmedia", 3600)
                ok = lambda st: isinstance(st, dict) and st.get("status") == "done" and isinstance(st.get("result"), dict)
                tr, mr = (tgt["result"] if ok(tgt) else {}), (med["result"] if ok(med) else {})
                opts = {**opts, "snap_regions": tr.get("regions") or [], "snap_interests": tr.get("interests") or [], "snap_media": mr.get("items") or []}
                wait = "" if ok(med) else "قائمة الفيديو لسا ما جهزت من سناب. انتظر ثواني، حدّث الصفحة، وحاول من جديد."
                if not wait and (f.get("regions") or f.get("interests")) and not ok(tgt): wait = "قوائم المحافظات والاهتمامات لسا ما جهزت من سناب. حدّث الصفحة وحاول من جديد."
                if wait:
                    csrf, ck = self.csrf_cookie(); return self.send(400, pages.snap_account_page(csrf, who, acct, True, [], wait, f, None, tgt, med), cookies=ck)
            ids = [str(x).strip() for x in (f.get("interest_pick") or []) if str(x).strip()][:60]
            if ids and meta and all(re.fullmatch(r"[0-9]{4,25}", i) for i in ids):      # v53: اهتمامات فيسبوك من بحث المستخدم نفسه فقط (24 ساعة)
                try: opts = {**opts, "meta_picked": store.meta_interest_valid(uid, ids)}
                except Exception as e: log("meta_interest_valid_error %s" % type(e).__name__); opts = {**opts, "meta_picked": []}
            elif ids and all(re.fullmatch(r"[0-9]{1,20}", i) for i in ids):
                try: opts = {**opts, "picked": store.interest_valid(uid, ids)}
                except Exception as e: log("interest_valid_error %s" % type(e).__name__); opts = {**opts, "picked": []}
            acct_in = {"id": acct_id, "name": acct.get("name"), "currency": acct.get("currency")}
            plat = "snapchat" if snap else "meta" if meta else "tiktok"
            oc = ou = None; oerr = ""
            if str(f.get("objective") or "").strip():                    # الهدف الموحد: غير مدعوم/مخفي/مجهول ← رفض واضح قبل أي بناء (بدون fallback)
                oc, ou, oerr = objectives.resolve(plat, f.get("objective"), objectives.parse_enabled(cfg.get("obj_enabled")))
                if oerr: log("objective_unsupported plat=%s obj=%s" % (plat, re.sub(r"[^a-z_]", "", str(f.get("objective")).lower())[:20]))
                elif oc: f = {**f, "objective": oc["key"]}               # مفتاح المنصة الداخلي اللي يقبله بناة الخطط
            if meta and (who.get("plan") or {}).get("instagram") is False: f = {**f, "placement": "fb"}      # باقة 1: فيسبوك فقط (قفل الحارس بالقاعدة)
            pick_err = ""
            wp = str(f.get("wa_pick") or "").strip()
            if wp and plat == "tiktok" and not oerr and str(f.get("objective") or "") == "whatsapp":      # v62: رقم من «أرقام واتساب»: نتحقق بالقاعدة (ملكية/ربط فعلي/تفعيل/نفس الحساب) وما نصدّق النموذج
                try: r = store.wa_pick(uid, wp, acct_id) if LP_ID_RE.fullmatch(wp) else {"ok": False, "reason": "not_found"}
                except Exception as e: log("wa_pick_error %s" % type(e).__name__); r = {"ok": False, "reason": "error"}
                if r.get("ok") and re.fullmatch(r"07[3-9][0-9]{8}", str(r.get("phone_local") or "")): f = {**f, "whatsapp": r["phone_local"]}
                else: pick_err = wa_pages.PICK_ERR.get(str(r.get("reason")), wa_pages.PICK_ERR["error"])      # ما نرجع لرقم ثاني بصمت ولا نرفع بدون الرقم المختار
            if plat == "tiktok" and not oerr and str(f.get("objective") or "") == "web":      # v86: البكسل/الحدث لازم من قراءة بكسلات المستخدم نفسه (القاعدة)، مو من نص النموذج
                px = str(f.get("pixel_id") or "").strip()
                try: opts = {**opts, "pixel": store.pixel_get(uid, acct_id, px) if re.fullmatch(r"[0-9]{5,25}", px) else None}
                except Exception as e: log("pixel_get_error %s" % type(e).__name__); opts = {**opts, "pixel": None}
            if oerr: plan, err = None, oerr
            elif pick_err: plan, err = None, pick_err
            else: plan, err = launch.build_snap_plan(f, acct_in, opts) if snap else launch.build_meta_plan(f, acct_in, opts) if meta else launch.build_plan(f, acct_in, opts)
            if plan and ou: objectives.apply_to_plan(plan, plat, ou)
            if err:
                self._dual_err = err
                csrf, ck = self.csrf_cookie()
                return self.send(400, pages.snap_account_page(csrf, who, acct, True, [], err, f, None, tgt, med) if snap else pages.meta_account_page(csrf, who, acct, True, [], err, f, None, opts.get("pages"), opts.get("countries")) if meta else pages.account_page(csrf, who, acct, True, [], err, f, opts, dg=bool(dg)), cookies=ck)
            token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
            try: r = (store.rs_action_create(dg["_rs"], acct_id, plan["params"], plan["card"], plan["usd"], plan["currency"], idem, sec.token_hash(token)) if dg.get("_rs") else store.dg_action_create(dg["delegate_id"], acct_id, plan["params"], plan["card"], plan["usd"], plan["currency"], idem, sec.token_hash(token))) if dg else store.action_create(uid, acct_id, plan["params"], plan["card"], plan["usd"], plan["currency"], idem, sec.token_hash(token), plan.get("kind", "tiktok_launch"))
            except Exception as e: return self.act_error(e)
            o = plan.get("obj")
            if o:                                                                # تسجيل الهدف الموحد على المسودة: غير حرج (فشله ما يمنع المراجعة)
                try: store.action_tag_objective(uid, r["action_id"], o["unified"], o["platform_objective"], o["optimization"], o["event"])
                except Exception as e: log("obj_tag_error %s" % type(e).__name__)
            self._dual_out = {"action_id": r["action_id"], "token": token, "plan": plan}      # v136b: تقرأه الحملة المزدوجة بعد التقاط الرد
            csrf, ck = self.csrf_cookie()
            return self.send(200, pages.preview_page(csrf, acct, plan, r["action_id"], token), cookies=ck)

        def admin_view(self):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try: ov = store.admin_overview(who["user_id"])
            except Exception as e: log("admin_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not ov: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))      # غير المدير: نفس رد الصفحة غير الموجودة
            try: usage = store.objective_usage(who["user_id"]) or []
            except Exception as e: log("obj_usage_error %s" % type(e).__name__); usage = []
            try: rv = store.review_overview(who["user_id"]); notes = store.assistant_notes(who["user_id"]) or []
            except Exception as e: log("admin_review_error %s" % type(e).__name__); rv, notes = None, []
            try: subs = store.admin_subs(who["user_id"])
            except Exception as e: log("admin_subs_error %s" % type(e).__name__); subs = None
            try: links = store.admin_links(who["user_id"])
            except Exception as e: log("admin_links_error %s" % type(e).__name__); links = None
            try: wan = store.wa_admin_overview(who["user_id"])
            except Exception as e: log("admin_wa_error %s" % type(e).__name__); wan = None
            try: gev = store.guard_events_admin(who["user_id"], 40)
            except Exception as e: log("admin_guard_events_error %s" % type(e).__name__); gev = None
            try: tops = store.topup_pending(who["user_id"]) or []
            except Exception as e: log("admin_topups_error %s" % type(e).__name__); tops = []
            csrf, ck = self.csrf_cookie(); qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=8)
            sent = (qs.get("sent") or [""])[0]; flt = {"q": (qs.get("q") or [""])[0][:60], "plan": (qs.get("plan") or [""])[0][:5], "st": (qs.get("st") or [""])[0][:12], "lk": (qs.get("lk") or [""])[0][:9]}
            return self.send(200, pages.admin_page(ov, usage=usage, review=rv, notes=notes, csrf=csrf, subs=subs, links=links, alerts=dg_pages.admin_topups_block(csrf, tops), extra=[("📲 واتساب", wa_pages.wa_admin_block(wan)), ("🛡️ سجل الحارس الذكي", guard_ui.admin_block(gev))], flt=flt, subm=(qs.get("m") or [""])[0][:6], sent=sent if sent in ("ok", "bad", "err") else "", biz_id=str(cfg.get("fb_agency_business") or ""), obj_enabled=objectives.parse_enabled(cfg.get("obj_enabled")), fb_business_set=bool(re.fullmatch(r"[0-9]{5,25}", str(cfg.get("fb_agency_business") or "")))), cookies=ck)

        def admin_note(self, path, f):
            """«تعليم الموظف»: المدير يضيف/يعطّل ملاحظة (نصيحة بصياغته). الأذونات بالقاعدة (is_admin)، وللمدير فقط."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try:
                if path == "/admin/note":
                    t, b, g = str(f.get("title", "")).strip()[:80], str(f.get("body", "")).strip()[:600], str(f.get("tags", "")).strip()[:120]
                    if not t or not b: return self.send(400, pages.message_page("ناقص", "اكتب العنوان والنص."))
                    store.assistant_note_add(who["user_id"], t, b, g)
                else:
                    nid = str(f.get("id", "")).strip()
                    if not nid.isdigit(): return self.send(400, pages.message_page("ما تم", "طلب غير صالح."))
                    store.assistant_note_set(who["user_id"], nid, str(f.get("to", "")) == "1")
            except Exception as e:
                msg = str(e); log("admin_note_error %s" % type(e).__name__)
                if "forbidden" in msg: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return self.send(302, "", location="/admin#notes")

        def admin_sub(self, f):
            """v56c: المالك يجدد/يوقف/يفعّل/يغيّر باقة مستخدم (الأمر ينكتب بالطابور والعامل ينفّذه). الصلاحية بالقاعدة (is_admin)."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            email = str(f.get("email", "")).strip()[:120]; kind = str(f.get("kind", "")); arg = str(f.get("arg", "")).strip()[:6]
            if not email or kind not in ("renew", "suspend", "resume", "set_plan"): return self.send(302, "", location="/admin?m=bad#subs")
            try: r = store.admin_cmd(who["user_id"], email, kind, arg) or {}; m = "dup" if r.get("dup") else "ok"
            except Exception as e:
                msg = str(e); log("admin_sub_error %s" % ("forbidden" if "forbidden" in msg else type(e).__name__))
                if "forbidden" in msg: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                m = "nf" if "user_not_found" in msg else "adm" if "cannot_suspend_admin" in msg else "rate" if "rate_limited" in msg else "bad" if "bad_command" in msg else "err"
            return self.send(302, "", location="/admin?m=%s#subs" % m)

        def admin_topup(self, f):
            """v142: المدير يوافق/يرفض طلب شحن محفظة (التحقق من is_admin بالقاعدة)."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            rid = str(f.get("req", "")); act = str(f.get("action", ""))
            if not re.fullmatch(r"[0-9]{1,12}", rid) or act not in ("approve", "reject"): return self.send(302, "", location="/admin?m=bad#topups")
            try: ok = store.topup_decide(who["user_id"], rid, act == "approve")
            except Exception as e:
                if "forbidden" in str(e): return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                log("topup_decide_error %s" % type(e).__name__); return self.send(302, "", location="/admin?m=err#topups")
            return self.send(302, "", location="/admin?m=%s#topups" % ("ok" if ok else "none"))

        def admin_message(self, f):
            """v53c: المالك يرسل تذكير لعميل بمحادثة الموظف الذكي (قالب جاهز أو نص خاص). الصلاحية بالقاعدة (is_admin)."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            email = str(f.get("email", "")).strip()[:120]; body = str(f.get("body", "")).strip()[:1500]
            if not body:
                tp = pages.admin_templates(cfg.get("fb_agency_business")).get(str(f.get("template", "")))
                body = tp[1] if tp else ""
            if not email or len(body) < 5: return self.send(302, "", location="/admin?sent=bad#msg")
            try: store.admin_message(who["user_id"], email, body)
            except Exception as e:
                msg = str(e); log("admin_message_error %s" % ("forbidden" if "forbidden" in msg else type(e).__name__))
                if "forbidden" in msg: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                return self.send(302, "", location="/admin?sent=%s#msg" % ("bad" if ("bad_message" in msg or "user_not_found" in msg) else "err"))
            return self.send(302, "", location="/admin?sent=ok#msg")

        # ---- «الوكيل» (v122): رابط وصول مقيّد بحساب إعلاني واحد. الجلسة كوكي `dg` (غير `sid` تبع المالك)؛ الحساب والسقف يُفرضان بالقاعدة ----
        DG_HOURS = 720
        DG_MSG = {"pwd_ok": "تم حفظ كلمة السر. من الحين الرابط يطلبها.", "act_hidden": "تم المسح من قائمة العمليات."}
        DG_ERR = {"bad_cid": "الحملة ما انلقت بحساب هذا الرابط. حدّث الصفحة وحاول من جديد.", "bad_req": "طلب غير صالح."}

        def dg_session(self):
            """جلسة الوكيل من الكوكي `dg` ← {delegate_id, owner_user_id, ad_account, label, role, allowance, spent, has_pwd} أو None. تضبط قائمة الصفحة للوكيل (مو للمالك)."""
            t = self.cookies().get("dg")
            if not sec.valid_token(t): return None
            try: d = store.dg_session_get(sec.token_hash(t))
            except Exception as e: log("dg_session_error %s" % type(e).__name__); return None
            if not isinstance(d, dict) or not d.get("delegate_id"): return None
            d = {**d, "dg": True, "_tok": t}; pages.CTX.who = {"dg": True, "label": d.get("label"), "role": d.get("role")}
            return d

        def dg_read(self, d, kind, key, refresh=False, ttl=120):
            """قراءة حية لحساب الوكيل فقط (الحساب يُفرض بالقاعدة). التحديث اليدوي ما يتجاوز 45 ثانية حتى ما يستهلك حد قراءات المالك. أي فشل = None."""
            try:
                if d.get("_rs"):      # v155: قراءة حساب من حسابات الوكيل (القاعدة تفرض الانتماء)
                    r = store.rs_read_request(d["_rs"], kind, key, 45 if refresh else ttl); rid = str((r or {}).get("read_id") or "")
                    g = store.rs_read_get(d["_rs"], rid) if re.fullmatch(r"[0-9a-f-]{36}", rid) else None
                    return {**g, "read_id": rid} if isinstance(g, dict) else None
                r = store.dg_read_request(d["delegate_id"], kind, key, 45 if refresh else ttl); rid = str((r or {}).get("read_id") or "")
                g = store.dg_read_get(d["delegate_id"], rid) if re.fullmatch(r"[0-9a-f-]{36}", rid) else None
                return {**g, "read_id": rid} if isinstance(g, dict) else None
            except Exception as e:
                log("dg_read_error %s" % ("rate" if "rate_limited" in str(e) else type(e).__name__)); return None

        def dg_start(self, did):
            sid = sec.new_token()
            try: ok = store.dg_session_create(did, sec.token_hash(sid), self.DG_HOURS)
            except Exception as e: log("dg_start_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not ok: return self.send(403, dg_pages.invalid_page("revoked"))
            return self.send(302, "", location="/d", cookies=["dg=%s%s; Max-Age=%d" % (sid, flags, self.DG_HOURS * 3600)])

        def dg_open(self, tok):
            try: info = store.dg_lookup(sec.token_hash(tok))
            except Exception as e: log("dg_lookup_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not info: log("dg_miss"); time.sleep(0.4); return self.send(404, dg_pages.invalid_page())
            if info.get("state") != "ok": return self.send(403, dg_pages.invalid_page(info.get("state")))
            if info.get("has_pwd"):
                csrf, ck = self.csrf_cookie(); return self.send(200, dg_pages.pwd_page(csrf, tok, info.get("label")), cookies=ck)
            return self.dg_start(info["delegate_id"])

        def dg_get(self, path):
            m = re.fullmatch(r"/d/([A-Za-z0-9_-]{43})", path)
            if m: return self.dg_open(m.group(1))
            d = self.dg_session()
            if not d: return self.send(401, dg_pages.invalid_page())
            csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=6)
            if path == "/d":
                note = self.DG_ERR.get((q.get("e") or [""])[0], ""); ok = self.DG_MSG.get((q.get("m") or [""])[0], "")
                st = self.dg_read(d, "campaigns", d["ad_account"], "refresh" in q)
                try: acts = store.dg_actions(d["delegate_id"], 8)
                except Exception as e: log("dg_actions_error %s" % type(e).__name__); acts = []
                return self.send(200, dg_pages.home_page(csrf, d, st, acts, note, ok, (q.get("f") or ["all"])[0]), cookies=ck)
            m = re.fullmatch(r"/d/action/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path)
            if m:
                try: a = store.dg_action_get(d["delegate_id"], m.group(1))
                except Exception as e: log("dg_action_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if not a: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذي العملية."))
                return self.send(200, dg_pages.action_page(a), cookies=ck)
            if path == "/d/launch": return self.dg_launch_page(d, csrf, ck)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        def dg_launch_page(self, d, csrf, ck):
            if d.get("role") != "admin": return self.send(403, pages.message_page("غير مسموح", "صلاحيتك مشاهدة فقط: ما تقدر ترفع حملات."))
            ow = {"user_id": d["owner_user_id"], "plan": {}}; aid = d["ad_account"]
            try:
                acct = self.tiktok_account(ow, aid)
                if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب غير متاح حالياً."))
                enabled = self.launch_on(ow["user_id"])
            except Exception as e: log("dg_launch_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            opts = ({**self.opts_of(ow["user_id"]), "wa_numbers": self.wa_eligible(ow["user_id"], aid)}) if enabled else None
            html = pages.account_page(csrf, {"dg": True, "label": d.get("label")}, acct, enabled, [], "", self.pre_obj("tiktok"), opts, None, None, aid, self.dg_read(d, "pages", aid, False, 600) if enabled else None, dg=True)
            left = max(0.0, float(d.get("allowance") or 0) - float(d.get("spent") or 0))
            md = dgm.mode_of(d)
            ban = ("<div class=\"c\"><p>🚀 رصيدك للرفع: <b>مفتوح</b> (بلا سقف)</p></div>" if md == "open" else
                   "<div class=\"c\"><p>🚀 رصيدك اليومي للرفع: <b>%s$</b> من %s$ (يتجدد كل يوم)</p></div>" % (pages.esc("%g" % round(left, 2)), pages.esc("%g" % float(d.get("allowance") or 0))) if md == "daily" else
                   "<div class=\"c\"><p>🚀 رصيدك للرفع: <b>%s$</b> من %s$ (مجموع ميزانيات حملاتك)</p></div>" % (pages.esc("%g" % round(left, 2)), pages.esc("%g" % float(d.get("allowance") or 0))))
            self._dgrw = True
            return self.send(200, html.replace("<div class=\"w\">", "<div class=\"w\">" + ban, 1), cookies=ck)

        def dg_post(self, path, f):
            if path == "/d/login":
                tok = str(f.get("t", "")); pwd = str(f.get("password", ""))[:sec.MAX_PWD]
                if not re.fullmatch(r"[A-Za-z0-9_-]{43}", tok): return self.send(400, dg_pages.invalid_page())
                try: info = store.dg_lookup(sec.token_hash(tok))
                except Exception: return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if not info: time.sleep(0.4); return self.send(404, dg_pages.invalid_page())
                if info.get("state") != "ok": return self.send(403, dg_pages.invalid_page(info.get("state")))
                if info.get("has_pwd") and not sec.verify_password(pwd, info.get("pwd")):
                    try: store.dg_login_fail(info["delegate_id"])
                    except Exception: pass
                    time.sleep(0.4); csrf, ck = self.csrf_cookie(); return self.send(401, dg_pages.pwd_page(csrf, tok, info.get("label"), "كلمة السر غلط."), cookies=ck)
                return self.dg_start(info["delegate_id"])
            d = self.dg_session()
            if path == "/d/logout":
                t = self.cookies().get("dg")
                if sec.valid_token(t):
                    try: store.dg_session_delete(sec.token_hash(t))
                    except Exception: pass
                return self.send(302, "", location="/d/gone", cookies=["dg=; Max-Age=0" + flags])
            if not d: return self.send(401, dg_pages.invalid_page())
            did = d["delegate_id"]
            if path == "/d/pwd":
                err = sec.password_problem(str(f.get("pwd", "")), str(f.get("pwd2", "")))
                if err:
                    csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf
                    return self.send(400, dg_pages.home_page(csrf, d, self.dg_read(d, "campaigns", d["ad_account"]), [], err), cookies=ck)
                try: store.dg_set_pwd(sec.token_hash(d["_tok"]), sec.hash_password(str(f.get("pwd", ""))))
                except Exception as e: log("dg_pwd_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                return self.send(302, "", location="/d?m=pwd_ok")
            if path == "/d/status":
                cid, to = str(f.get("cid", "")), str(f.get("to", ""))
                if not re.fullmatch(r"[0-9]{5,25}", cid) or to not in ("pause", "resume"): return self.send(302, "", location="/d?e=bad_req")
                st = self.dg_read(d, "campaigns", d["ad_account"])      # الحملة لازم تكون بالقراءة الحية لنفس الحساب (الاسم والعملة منها، مو من النموذج)
                items = (st.get("result") or {}).get("items") if isinstance(st, dict) and st.get("status") == "done" and isinstance(st.get("result"), dict) else None
                it = next((x for x in dgm.visible(items)[0] if str(x.get("id")) == cid), None)      # المخفية (متوقفة > 48 ساعة) ما تُشغَّل حتى بطلب مباشر
                if not it: return self.send(302, "", location="/d?e=bad_cid")
                token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
                try: r = store.dg_status(did, cid, "PAUSED" if to == "pause" else "ACTIVE", str(it.get("name") or ""), str((st.get("result") or {}).get("currency") or "USD"), idem, sec.token_hash(token))
                except Exception as e: return self.act_error(e)
                log("dg_status_%s %s" % (to, str(r.get("action_id"))[:8])); return self.send(302, "", location="/d/action/" + str(r["action_id"]))
            if path == "/d/actions/hide":      # v153.4: مسح (إخفاء) عمليات منتهية من واجهة المعلن فقط؛ السجل الأصلي يبقى
                aid, all_ = str(f.get("aid", "")), str(f.get("all", "")) == "1"
                if not all_ and not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid): return self.send(302, "", location="/d?e=bad_req")
                try: store.dg_action_hide(did, aid if not all_ else "00000000-0000-0000-0000-000000000000", all_)
                except Exception as e: return self.act_error(e)
                log("dg_actions_hide %s" % ("all" if all_ else aid[:8])); return self.send(302, "", location="/d?m=act_hidden")
            if path == "/d/launch/preview":
                if d.get("role") != "admin": return self.send(403, pages.message_page("غير مسموح", "صلاحيتك مشاهدة فقط: ما تقدر ترفع حملات."))
                self._dgrw = True; return self.launch_preview(f, dg=d)
            if path == "/d/launch/confirm":
                aid, token = str(f.get("action_id", "")), str(f.get("token", ""))
                if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid) or not re.fullmatch(r"[0-9a-f]{32}", token): return self.send(400, pages.message_page("ما تم", "طلب غير صالح. ارجع وراجع الحملة من جديد."))
                try: store.dg_action_confirm(did, aid, sec.token_hash(token))
                except Exception as e: return self.act_error(e)
                log("dg_launch_confirmed %s" % aid[:8]); return self.send(302, "", location="/d/action/" + aid)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        # ---- لوحة المالك «الوكيل» (v122) ----
        AG_MSG = {"revoked": "تم إيقاف المعلن.", "deleted": "تم مسح المعلن نهائياً.", "updated": "تم الحفظ.", "pwdclear": "انمسحت كلمة سر المعلن.", "renewed": "تم تجديد المعلن وخصم الرسم من رصيدك.", "exempt": "هذا المعلن بدون رسم، ما يحتاج تجديد.", "topup": "وصل طلب الشحن. بعد ما نستلم المبلغ ونوافق ينضاف لرصيدك.", "none": "ما لقيت المعلن."}
        AG_ERR = {"bad": "تأكد من البيانات: الاسم، الحساب، الرصيد (أرقام)، الأيام (0–365)، وعدد الحملات اليومي (1–50).", "dg_limit": "وصلت الحد (30 معلن فعّال). امسح معلناً قديماً أول.", "account_invalid": "هذا الحساب مو من حساباتك المفعّلة.", "wallet_low": "رصيد محفظتك ما يكفي لرسم المعلن. اشحن الرصيد أول (أسفل الصفحة).", "topup_invalid": "المبلغ لازم بين 1 و1000 دولار.", "topup_limit": "عندك 3 طلبات شحن بالانتظار. انتظر الموافقة عليها أول."}

        def agents_accounts(self, uid):
            try: dash = store.dashboard(uid) or {}
            except Exception as e: log("agents_dash_error %s" % type(e).__name__); return []
            return [a for a in (dash.get("accounts") or []) if isinstance(a, dict) and a.get("platform") == "tiktok" and a.get("enabled")]

        def agent_url(self, tok):
            base = (cfg.get("base_url") or "").rstrip("/") or ("https://" + str(self.headers.get("Host") or "").split(",")[0].strip())
            return "%s/d/%s" % (base, tok)

        def agents_view(self, note="", ok="", fresh=None, code=200):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4)
            try: items = store.dg_list(who["user_id"])
            except Exception as e: log("dg_list_error %s" % type(e).__name__); items, note = [], note or "تعذّر جلب الوكلاء حالياً."
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            try: wallet = store.wallet_info(who["user_id"]) or {}
            except Exception as e: log("wallet_info_error %s" % type(e).__name__); wallet = {}
            return self.send(code, dg_pages.agents_page(csrf, items, self.agents_accounts(who["user_id"]), note or self.AG_ERR.get((q.get("e") or [""])[0], ""), ok or self.AG_MSG.get((q.get("m") or [""])[0], ""), fresh, wallet), cookies=ck)

        def agents_post(self, path, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]; did = str(f.get("id", ""))
            idok = bool(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", did))
            try:
                if path == "/agents/topup":
                    amt = dgm.parse_money(f.get("amount") or "", 1, 1000)
                    if amt is None: return self.agents_view(note=self.AG_ERR["topup_invalid"], code=400)
                    store.topup_request(uid, amt, dgm.clean_label(f.get("note"), 200)); return self.send(302, "", location="/agents?m=topup")
                if path == "/agents/create":
                    label = dgm.clean_label(f.get("label")); acct = str(f.get("account", "")); role = str(f.get("role", "")); allow = dgm.parse_money(f.get("allow") or "0", 0, 100000); days = dgm.parse_days(f.get("days"), 0); daily = dgm.parse_daily(f.get("daily"), 3)
                    if not label or not re.fullmatch(r"[0-9]{5,25}", acct) or role not in dgm.ROLES or allow is None or days is None or daily is None: return self.agents_view(note=self.AG_ERR["bad"], code=400)
                    tok = sec.new_token(); store.dg_create(uid, label, acct, role, allow if role == "admin" else 0, days, sec.token_hash(tok), daily)
                    log("dg_created role=%s" % role); return self.agents_view(ok="تم إنشاء الوكيل.", fresh={"label": label, "url": self.agent_url(tok)})
                if not idok: return self.send(302, "", location="/agents?m=none")
                if path == "/agents/update":
                    role = str(f.get("role", "")); allow = dgm.parse_money(f.get("allow") or "0", 0, 100000); ds = str(f.get("days", "")).strip(); days = None if ds == "" else dgm.parse_days(ds, None)
                    dl = str(f.get("daily", "")).strip(); daily = None if dl == "" else dgm.parse_daily(dl, None)
                    if role not in dgm.ROLES or allow is None or (ds != "" and days is None) or (dl != "" and daily is None): return self.agents_view(note=self.AG_ERR["bad"], code=400)
                    return self.send(302, "", location="/agents?m=" + ("updated" if store.dg_update(uid, did, role, allow, days, daily) else "none"))
                if path == "/agents/delete": return self.send(302, "", location="/agents?m=" + ("deleted" if store.dg_delete(uid, did) else "none"))
                if path == "/agents/renew":
                    r = store.dg_renew(uid, did)
                    return self.send(302, "", location="/agents?m=" + ("none" if not r else "exempt" if r.get("exempt") else "renewed"))
                if path == "/agents/revoke": return self.send(302, "", location="/agents?m=" + ("revoked" if store.dg_revoke(uid, did) else "none"))
                if path == "/agents/pwdclear": return self.send(302, "", location="/agents?m=" + ("pwdclear" if store.dg_pwd_clear(uid, did) else "none"))
                if path == "/agents/rotate":
                    tok = sec.new_token()
                    if not store.dg_rotate(uid, did, sec.token_hash(tok)): return self.send(302, "", location="/agents?m=none")
                    lab = next((x.get("label") for x in store.dg_list(uid) if str(x.get("delegate_id")) == did), "الوكيل")
                    return self.agents_view(ok="تم إصدار رابط جديد (القديم بطل).", fresh={"label": lab, "url": self.agent_url(tok)})
            except Exception as e:
                m = str(e); log("agents_error %s" % type(e).__name__)
                for k in ("dg_limit", "account_invalid", "wallet_low", "topup_invalid", "topup_limit"):
                    if k in m: return self.agents_view(note=self.AG_ERR[k], code=400)
                return self.agents_view(note="خطأ مؤقت، حاول بعد قليل.", code=503)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        # ===== v147: «وكيل» (بغداد/دبي…) يدير معلنيه؛ المالك يخصّص له الحسابات. جلسته (كوكي ag) غير جلسة المالك والمعلن =====
        RS_HOURS = 720
        RS_ERR = {"phone": "رقم الهاتف غير صحيح (7–15 رقم، مثال 07701234567 أو +9647701234567).", "bad": "تأكد من البيانات: الاسم، الحساب، الصرف (أرقام)، وعدد الحملات اليومي (1–50).", "rs_limit": "وصلت أقصى عدد معلنين مسموح لك.", "rs_account": "هذا الحساب الإعلاني مو ضمن حساباتك المخصّصة.",
                  "rs_invalid": "القيم خارج المسموح (الصرف فوق السقف المحدد لك أو أرقام غير صحيحة).", "account_invalid": "الحساب الإعلاني غير صالح أو غير مفعّل.", "wallet_low": "رصيد صاحب الحساب ما يكفي لرسم المعلن الجديد. كلّمه يشحن.",
                  "rs_inactive": "حساب الوكيل غير فعّال.", "agency_exists": "عندك وكالة بنفس الاسم. اختار اسم ثاني.", "agency_limit": "وصلت أقصى عدد وكالات مسموح لك.", "request_in_progress": "عندك ربط وكالة قيد المعالجة. انتظر ينتهي.",
                  "agency_busy": "ما تقدر تشيل الوكالة وعليها معلنين شغّالين. أوقف/امسح معلنيها أول.", "no_app": "ربط تيك توك غير مفعّل بعد. كلّم الإدارة.", "link_denied": "ما وافقت على الربط عند تيك توك (أو انلغى). حاول من جديد.", "link_bad": "ما وصل رمز تفويض صالح من تيك توك (أو الرابط انتهى). ابدأ من جديد.", "tmp": "خطأ مؤقت، حاول بعد قليل.", "r_limit": "وصلت الحد الأقصى للوكلاء (20).", "mail_bad": "الإيميل أو الرمز غير صحيح.", "mail_wait": "انتظر دقيقتين قبل طلب رمز جديد.", "mail_limit": "وصلت حد الطلبات اليوم (5). حاول باجر.", "mail_expired": "انتهى الرمز. اطلب رمز جديد.", "mail_locked": "غلطت أكثر من مرة. اطلب رمز جديد.", "mail_none": "ما لقيت طلب تأكيد فعّال. اطلب رمز جديد."}
        RS_MSG = {"phone": "تم حفظ الرقم.", "revoked": "تم إيقاف المعلن.", "deleted": "تم مسح المعلن نهائياً.", "updated": "تم الحفظ.", "pwdclear": "انمسحت كلمة سر المعلن.", "pwd_ok": "تم حفظ كلمة السر.", "none": "ما لقيت المعلن (يمكن انمسح).", "linking": "استلمنا تفويض تيك توك. جاري ربط الحسابات (دقيقة تقريباً)، حدّث الصفحة.", "agency_removed": "انشالت الوكالة من موقعك.", "mail_sent": "انرسل رمز التأكيد إلى إيميلك (خلال دقيقة).", "mail_ok": "تم تأكيد الإيميل. التقارير شغّالة.", "mail_saved": "انحفظت إعدادات التقارير."}

        def rs_session(self):
            t = self.cookies().get("ag")
            if not sec.valid_token(t): return None
            try: r = store.rs_session_get(sec.token_hash(t))
            except Exception as e: log("rs_session_error %s" % type(e).__name__); return None
            if not isinstance(r, dict) or not r.get("reseller_id"): return None
            pages.CTX.who = {"rs": True, "label": r.get("name")}
            return {**r, "_tok": t}

        def rs_camps(self, rs):
            """v158: حملات الوكيل المباشرة (أرقام مخزّنة من العامل)؛ أي خطأ = بدون القسم (ما نكسر الصفحة)."""
            try: return store.rs_camps(rs["reseller_id"]) or []
            except Exception as e: log("rs_camps_error %s" % type(e).__name__); return []

        def rs_start(self, rid):
            sid = sec.new_token()
            try: ok = store.rs_session_create(rid, sec.token_hash(sid), self.RS_HOURS)
            except Exception as e: log("rs_start_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not ok: return self.send(403, dg_pages.invalid_page("revoked"))
            return self.send(302, "", location="/ag", cookies=["ag=%s%s; Max-Age=%d" % (sid, flags, self.RS_HOURS * 3600)])

        def rs_open(self, tok):
            try: info = store.rs_lookup(sec.token_hash(tok))
            except Exception as e: log("rs_lookup_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not info: log("rs_miss"); time.sleep(0.4); return self.send(404, dg_pages.invalid_page())
            if info.get("state") != "ok": return self.send(403, dg_pages.invalid_page(info.get("state")))
            if info.get("has_pwd"):
                csrf, ck = self.csrf_cookie(); return self.send(200, rs_pages.pwd_page(csrf, tok, info.get("name")), cookies=ck)
            return self.rs_start(info["reseller_id"])

        def tiktok_auth_url(self, state):
            app_id = cfg.get("app_id") or ""; base = (cfg.get("base_url") or "").rstrip("/")
            if not (app_id and base and sec.APP_ID_RE.fullmatch(app_id)): return None
            redirect = cfg.get("redirect_uri") or (base + "/tiktok/callback")
            return "https://business-api.tiktok.com/portal/auth?" + urllib.parse.urlencode({"app_id": app_id, "state": state, "redirect_uri": redirect}, quote_via=urllib.parse.quote)

        def rs_callback(self):
            """v153: True لو عالجنا الطلب (جلسة وكيل + state لهذا الوكيل أو رفض/خطأ بلا جلسة مالك)، False لو يكمل مسار المالك."""
            rs = self.rs_session()
            if not rs: return False
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=12)
            owner = bool(self.session())
            if (qs.get("error") or [""])[0]:
                if owner: return False
                log("rs_link_denied"); self.send(302, "", location="/ag/agencies?e=link_denied"); return True
            code = (qs.get("auth_code") or qs.get("code") or [""])[0]; state = (qs.get("state") or [""])[0]
            if not sec.valid_state(state) or not sec.AUTH_CODE_RE.fullmatch(code):
                if owner: return False
                self.send(302, "", location="/ag/agencies?e=link_bad"); return True
            try: store.rs_link_begin(rs["reseller_id"], sec.token_hash(state), code)
            except Exception as e:
                msg = str(e)
                if "state_invalid" in msg and owner: return False
                log("rs_link_begin_error %s" % ("state" if "state_invalid" in msg else "busy" if "request_in_progress" in msg else type(e).__name__))
                if "request_in_progress" in msg or "state_invalid" in msg: self.send(302, "", location="/ag/agencies")      # رجوع ثاني لنفس المحاولة: نوديه لحالتها الفعلية
                else: self.send(302, "", location="/ag/agencies?e=tmp")
                return True
            self.send(302, "", location="/ag/agencies?m=linking"); return True

        def rs_launch_pick(self, rs, csrf, ck):
            try: rows = store.rs_wallet(rs["reseller_id"]) or []
            except Exception as e: log("rs_launch_pick_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return self.send(200, rs_pages.launch_pick_page(csrf, rs, rows, self.rs_names(rs)), cookies=ck)

        def rs_launch_page(self, rs, aid, csrf, ck):
            """v155: صفحة رفع حملة للوكيل على وكالة من وكالاته (نفس صفحة المعلن، بدون رصيد معلن؛ السقف رصيد الوكالة)."""
            if aid not in [str(a) for a in (rs.get("accounts") or [])]: return self.send(404, pages.message_page("غير موجود", "هذه الوكالة مو من وكالاتك."))
            ow = {"user_id": rs["owner_user_id"], "plan": {}}
            d = {"_rs": rs["reseller_id"], "owner_user_id": rs["owner_user_id"], "ad_account": aid, "label": rs.get("name") or "وكيل", "role": "admin", "delegate_id": None}
            try:
                acct = self.tiktok_account(ow, aid)
                if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب غير متاح حالياً."))
                enabled = self.launch_on(ow["user_id"])
            except Exception as e: log("rs_launch_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            opts = ({**self.opts_of(ow["user_id"]), "wa_numbers": self.wa_eligible(ow["user_id"], aid), "dg": True}) if enabled else None
            html = pages.account_page(csrf, {"dg": True, "label": rs.get("name")}, acct, enabled, [], "", self.pre_obj("tiktok"), opts, None, None, aid, self.dg_read(d, "pages", aid, False, 600) if enabled else None, dg=True)
            try: row = next((r for r in (store.rs_wallet(rs["reseller_id"]) or []) if str(r.get("account")) == aid), {})
            except Exception: row = {}
            ev, ec, _bc = rs_pages.eff_bal(row.get("bal"))
            bt = ("%g %s" % (round(ev, 2), ec)) if ev is not None and ev > 0 else ""      # v157: 0 = رصيد الحساب نفسه (الرصيد الفعلي عند الـBC) فلا نعرضه
            ban = "<div class=\"c\"><p>🏢 الوكالة: <b>%s</b>%s · الميزانية ما تتقيّد برصيدك؛ الصرف الفعلي من رصيد الوكالة وينوقف لما يخلص.</p></div>" % (pages.esc(row.get("agency") or acct.get("name") or aid), (" · رصيد الحساب: <b>%s</b>" % pages.esc(bt)) if bt else "")
            self._dgrw = True; self._rsrw = True; self._rsacct = aid
            return self.send(200, html.replace("<div class=\"w\">", "<div class=\"w\">" + ban, 1), cookies=ck)

        def rs_view(self, rs, x, kind, csrf, ck, q):
            """v167: عرض واجهة المعلن للوكيل (GET فقط، بلا أي إرسال): kind = view | view/launch | log."""
            rid = rs["reseller_id"]; did = str(x.get("delegate_id"))
            try: rows = store.rs_dg_activity(rid, did, 100)
            except Exception as e: log("rs_view_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if rows is None: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذا المعلن عندك."))
            if kind == "log": return self.send(200, rs_pages.activity_page(rs, x, rows), cookies=ck)
            d = {**x, "_rs": rid, "owner_user_id": rs["owner_user_id"], "dg": True}; ban = rs_pages.view_banner(x)
            if kind == "view":
                st = self.dg_read(d, "campaigns", d["ad_account"], "refresh" in q)
                html = dg_pages.home_page(csrf, d, st, [r for r in rows if not r.get("hidden")][:8], "", "", (q.get("f") or ["all"])[0][:8])
            else:
                if d.get("role") != "admin": return self.send(200, rs_pages.view_html(dg_pages.page("رفع حملة", "<div class=\"c\"><p>هذا المعلن «مشاهد»: صلاحيته مشاهدة فقط، ما عنده صفحة رفع حملات.</p></div>"), did).replace("<div class=\"w\">", "<div class=\"w\">" + ban, 1), cookies=ck)
                ow = {"user_id": rs["owner_user_id"], "plan": {}}; aid = d["ad_account"]
                try:
                    acct = self.tiktok_account(ow, aid)
                    if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب غير متاح حالياً."))
                    enabled = self.launch_on(ow["user_id"])
                    opts = ({**self.opts_of(ow["user_id"]), "wa_numbers": self.wa_eligible(ow["user_id"], aid)}) if enabled else None
                    html = pages.account_page(csrf, {"dg": True, "label": d.get("label")}, acct, enabled, [], "", self.pre_obj("tiktok"), opts, None, None, aid, self.dg_read(d, "pages", aid, False, 600) if enabled else None, dg=True)
                except Exception as e: log("rs_view_launch_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            html = rs_pages.view_html(html, did)
            return self.send(200, html.replace("<div class=\"w\">", "<div class=\"w\">" + ban, 1) if "<div class=\"w\">" in html else html.replace("<body>", "<body>" + ban, 1), cookies=ck)

        def rs_names(self, rs):
            return {str(a.get("external_id")): str(a.get("name") or "") for a in self.agents_accounts(rs["owner_user_id"])}

        def rs_item(self, rs, did):
            return next((x for x in store.rs_dg_list(rs["reseller_id"]) if str(x.get("delegate_id")) == did), None)

        @staticmethod
        def rs_int(t, lo, hi, default):
            v = str(t or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
            if v == "": return default
            return int(v) if re.fullmatch(r"[0-9]{1,6}", v) and lo <= int(v) <= hi else None

        def rs_url(self, tok):
            base = (cfg.get("base_url") or "").rstrip("/") or ("https://" + str(self.headers.get("Host") or "").split(",")[0].strip())
            return "%s/ag/%s" % (base, tok)

        def rs_get(self, path):
            m = re.fullmatch(r"/ag/([A-Za-z0-9_-]{43})", path)
            if m: return self.rs_open(m.group(1))
            rs = self.rs_session()
            if not rs: return self.send(401, dg_pages.invalid_page())
            csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=6)
            note = self.RS_ERR.get((q.get("e") or [""])[0], ""); ok = self.RS_MSG.get((q.get("m") or [""])[0], "")
            try:
                if path == "/ag":
                    return self.send(200, rs_pages.home_page(csrf, rs, store.rs_dg_list(rs["reseller_id"]), note, ok, (q.get("f") or ["all"])[0][:6], (q.get("q") or [""])[0], None, self.rs_camps(rs)), cookies=ck)
                if path == "/ag/contacts": return self.send(200, rs_pages.contacts_page(csrf, rs, store.rs_dg_list(rs["reseller_id"]) or [], note, ok), cookies=ck)
                if path == "/ag/add": return self.send(200, rs_pages.add_page(csrf, rs, self.rs_names(rs), note), cookies=ck)
                if path == "/ag/launch": return self.rs_launch_pick(rs, csrf, ck)
                m = re.fullmatch(r"/ag/launch/([0-9]{5,25})", path)
                if m: return self.rs_launch_page(rs, m.group(1), csrf, ck)
                if path == "/ag/campaigns": return self.send(200, rs_pages.campaigns_page(csrf, rs, store.rs_actions(rs["reseller_id"], 60) or [], self.rs_names(rs), note, ok, self.rs_camps(rs)), cookies=ck)
                m = re.fullmatch(r"/ag/action/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path)
                if m:
                    a = store.rs_action_get(rs["reseller_id"], m.group(1))
                    if not a: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذي العملية."))
                    return self.send(200, dg_pages.action_page(a).replace('href="/d"', 'href="/ag/campaigns"'), cookies=ck)
                if path == "/ag/wallet": return self.send(302, "", location="/ag/agencies")
                if path == "/ag/agencies":
                    advs = []
                    try: rows = store.rs_wallet(rs["reseller_id"]); info = store.rs_agency_info(rs["reseller_id"])
                    except Exception as e: log("rs_wallet_error %s" % type(e).__name__); rows, info, note = [], {}, note or "تعذّر جلب الوكالات حالياً."
                    else:
                        try: advs = store.rs_dg_list(rs["reseller_id"]) or []
                        except Exception: advs = []
                    return self.send(200, rs_pages.wallet_page(csrf, rs, rows, self.rs_names(rs), info, note, ok, advs), cookies=ck)
                if path == "/ag/me":
                    try: mail = store.rs_mail_get(rs["reseller_id"])
                    except Exception as e: log("rs_mail_get_error %s" % type(e).__name__); mail = None
                    return self.send(200, rs_pages.me_page(csrf, rs, ok, note, mail), cookies=ck)
                m = re.fullmatch(r"/ag/a/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path)
                if m:
                    x = self.rs_item(rs, m.group(1))
                    if not x: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذا المعلن عندك."))
                    return self.send(200, rs_pages.advertiser_page(csrf, rs, x, note, ok), cookies=ck)
                m = re.fullmatch(r"/ag/a/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/(view|view/launch|log)", path)
                if m:      # v167: «الدخول إلى المعلن» (مراقبة المدير): واجهة المعلن كما يشوفها (مشاهدة فقط) + سجل نشاطه الكامل. معلن هذا الوكيل فقط.
                    x = self.rs_item(rs, m.group(1))
                    if not x: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذا المعلن عندك."))
                    return self.rs_view(rs, x, m.group(2), csrf, ck, q)
            except Exception as e:
                log("rs_get_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        def rs_post(self, path, f):
            if path == "/ag/login":
                tok = str(f.get("t", "")); pwd = str(f.get("password", ""))[:sec.MAX_PWD]
                if not re.fullmatch(r"[A-Za-z0-9_-]{43}", tok): return self.send(400, dg_pages.invalid_page())
                try: info = store.rs_lookup(sec.token_hash(tok))
                except Exception: return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
                if not info: time.sleep(0.4); return self.send(404, dg_pages.invalid_page())
                if info.get("state") != "ok": return self.send(403, dg_pages.invalid_page(info.get("state")))
                if info.get("has_pwd") and not sec.verify_password(pwd, info.get("pwd")):
                    try: store.rs_login_fail(info["reseller_id"])
                    except Exception: pass
                    time.sleep(0.4); csrf, ck = self.csrf_cookie(); return self.send(401, rs_pages.pwd_page(csrf, tok, info.get("name"), "كلمة السر غلط."), cookies=ck)
                return self.rs_start(info["reseller_id"])
            if path == "/ag/logout":
                t = self.cookies().get("ag")
                if sec.valid_token(t):
                    try: store.rs_session_delete(sec.token_hash(t))
                    except Exception: pass
                return self.send(302, "", location="/ag/gone", cookies=["ag=; Max-Age=0" + flags])
            rs = self.rs_session()
            if not rs: return self.send(401, dg_pages.invalid_page())
            rid = rs["reseller_id"]; did = str(f.get("id", "")); idok = bool(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", did))
            try:
                m = re.fullmatch(r"/ag/launch/preview/([0-9]{5,25})", path)
                if m:      # v155: رفع مباشر من وكالة للوكيل؛ الحساب لازم من حساباته (يتحقق هنا وبالقاعدة)
                    if m.group(1) not in [str(a) for a in (rs.get("accounts") or [])]: return self.send(404, pages.message_page("غير موجود", "هذه الوكالة مو من وكالاتك."))
                    self._dgrw = True; self._rsrw = True; self._rsacct = m.group(1)
                    return self.launch_preview(f, dg={"_rs": rid, "owner_user_id": rs["owner_user_id"], "ad_account": m.group(1), "label": rs.get("name") or "وكيل", "role": "admin", "delegate_id": None})
                if path == "/ag/launch/confirm":
                    aid, token = str(f.get("action_id", "")), str(f.get("token", ""))
                    if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid) or not re.fullmatch(r"[0-9a-f]{32}", token): return self.send(400, pages.message_page("ما تم", "طلب غير صالح. ارجع وراجع الحملة من جديد."))
                    try: store.rs_action_confirm(rid, aid, sec.token_hash(token))
                    except Exception as e: return self.act_error(e)
                    log("rs_launch_confirmed %s" % aid[:8]); return self.send(302, "", location="/ag/action/" + aid)
                if path in ("/ag/camp/status", "/ag/camp/hide"):      # v160: إيقاف/تشغيل/مسح (إيقاف ثم إخفاء) حملة الوكيل المباشرة؛ الاسم من القراءة المخزّنة مو من النموذج
                    cid = str(f.get("cid", "")); hide = path == "/ag/camp/hide"; to = "pause" if hide else str(f.get("to", ""))
                    if not re.fullmatch(r"[0-9]{5,25}", cid) or to not in ("pause", "resume"): return self.send(302, "", location="/ag/campaigns?e=bad_req")
                    it = next((c for c in rs_pages._dc_rows(self.rs_camps(rs)) if str(c.get("id")) == cid), None)
                    if not it: return self.send(404, pages.message_page("غير موجود", "هذي الحملة مو من حملاتك المباشرة."))
                    token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
                    try: r = store.rs_camp_status(rid, cid, "PAUSED" if to == "pause" else "ACTIVE", str(it.get("name") or ""), idem, sec.token_hash(token), hide)
                    except Exception as e: return self.act_error(e)
                    log("rs_camp_%s %s" % ("hide" if hide else to, str(r.get("action_id"))[:8])); return self.send(302, "", location="/ag/action/" + str(r["action_id"]))
                if path == "/ag/create":
                    label = dgm.clean_label(f.get("label")); acct = str(f.get("account", "")); role = str(f.get("role", "")); allow = dgm.parse_money(f.get("allow") or "0", 0, 100000); daily = dgm.parse_daily(f.get("daily"), None)
                    if not label or not re.fullmatch(r"[0-9]{5,25}", acct) or role not in dgm.ROLES or allow is None or daily is None:
                        csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; return self.send(400, rs_pages.add_page(csrf, rs, self.rs_names(rs), self.RS_ERR["bad"]), cookies=ck)
                    phone = dgm.clean_phone(f.get("phone"))
                    if phone is None:
                        csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; return self.send(400, rs_pages.add_page(csrf, rs, self.rs_names(rs), self.RS_ERR["phone"]), cookies=ck)
                    mode = dgm.parse_mode(f.get("mode"))      # v156: كلي/يومي/مفتوح
                    if mode is None:
                        csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; return self.send(400, rs_pages.add_page(csrf, rs, self.rs_names(rs), self.RS_ERR["bad"]), cookies=ck)
                    tok = sec.new_token(); made = store.rs_dg_create(rid, label, acct, role, allow if role == "admin" else 0, sec.token_hash(tok), daily)
                    if mode != "total" and role == "admin":
                        try: store.rs_dg_mode(rid, str((made or {}).get("delegate_id") or ""), mode)
                        except Exception as e: log("rs_dg_mode_error %s" % type(e).__name__)
                    if phone:
                        try: store.rs_dg_phone(rid, str((made or {}).get("delegate_id") or ""), phone)
                        except Exception as e: log("rs_dg_phone_error %s" % type(e).__name__)
                    log("rs_dg_created role=%s" % role); csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf
                    return self.send(200, rs_pages.home_page(csrf, rs, store.rs_dg_list(rid), ok="تم إنشاء المعلن.", fresh={"label": label, "url": self.agent_url(tok)}), cookies=ck)
                if path == "/ag/agency/start":
                    ag = " ".join(dgm.clean_label(f.get("agency"), 40).replace("|", " ").split())
                    if not ag: return self.send(302, "", location="/ag/agencies?e=bad")
                    state = sec.new_state(); url = self.tiktok_auth_url(state)
                    if not url: return self.send(302, "", location="/ag/agencies?e=no_app")
                    store.rs_link_state_new(rid, sec.token_hash(state), ag); return self.send(200, rs_pages.go_page(url, ag))
                if path == "/ag/agency/remove":
                    ag = dgm.clean_label(f.get("agency"), 40); n = store.rs_agency_remove(rid, ag) if ag else 0
                    return self.send(302, "", location="/ag/agencies?m=agency_removed" if n else "/ag/agencies?e=bad")
                if path == "/ag/mail/req":      # v169: رمز تأكيد لإيميل التقارير (الرمز يُخزَّن مهروساً، والعامل يرسله)
                    code = "%06d" % secrets.randbelow(1000000)
                    r = store.rs_mail_request(rid, str(f.get("email", ""))[:120], code, sec.token_hash(code))
                    return self.send(302, "", location="/ag/me?" + {"sent": "m=mail_sent", "same": "m=mail_saved"}.get(r, "e=mail_" + r))
                if path == "/ag/mail/verify":
                    code = re.sub(r"\D", "", str(f.get("code", "")))[:6]
                    if len(code) != 6: return self.send(302, "", location="/ag/me?e=mail_bad")
                    r = store.rs_mail_verify(rid, sec.token_hash(code)); return self.send(302, "", location="/ag/me?" + ("m=mail_ok" if r == "ok" else "e=mail_" + r))
                if path == "/ag/mail/prefs":
                    hrs = sorted(set(int(h) for h in (f.get("h") or []) if str(h).isdigit() and int(h) in (10, 14, 17, 20, 22)))
                    return self.send(302, "", location="/ag/me?" + ("m=mail_saved" if store.rs_mail_prefs(rid, f.get("on") == "1", hrs, f.get("al") == "1") else "e=mail_none"))
                if path == "/ag/pwd":
                    err = sec.password_problem(str(f.get("pwd", "")), str(f.get("pwd2", "")))
                    if err: return self.send(302, "", location="/ag?e=bad")
                    store.rs_set_pwd(sec.token_hash(rs["_tok"]), sec.hash_password(str(f.get("pwd", "")))); return self.send(302, "", location="/ag?m=pwd_ok")
                if not idok: return self.send(302, "", location="/ag?m=none")
                if path == "/ag/update":
                    role = str(f.get("role", "")); allow = dgm.parse_money(f.get("allow") or "0", 0, 100000); dl = str(f.get("daily", "")).strip(); daily = None if dl == "" else dgm.parse_daily(dl, None)
                    if role not in dgm.ROLES or allow is None or (dl != "" and daily is None): return self.send(302, "", location="/ag/a/%s?e=bad" % did)
                    mode = dgm.parse_mode(f.get("mode"), None)
                    if f.get("mode") is not None and mode is None: return self.send(302, "", location="/ag/a/%s?e=bad" % did)
                    ok_u = store.rs_dg_update(rid, did, role, allow, daily)
                    if ok_u and mode and role == "admin": store.rs_dg_mode(rid, did, mode)      # v156
                    return self.send(302, "", location="/ag/a/%s?m=%s" % (did, "updated" if ok_u else "none"))
                if path == "/ag/phone":
                    phone = dgm.clean_phone(f.get("phone")); back = "/ag/contacts" if str(f.get("back", "")) == "c" else "/ag/a/%s" % did
                    if phone is None: return self.send(302, "", location=back + "?e=phone")
                    return self.send(302, "", location=back + "?m=" + ("phone" if store.rs_dg_phone(rid, did, phone) else "none"))
                if path == "/ag/delete": return self.send(302, "", location="/ag?m=" + ("deleted" if store.rs_dg_delete(rid, did) else "none"))
                if path == "/ag/revoke": return self.send(302, "", location="/ag?m=" + ("revoked" if store.rs_dg_revoke(rid, did) else "none"))
                if path == "/ag/pwdclear": return self.send(302, "", location="/ag/a/%s?m=%s" % (did, "pwdclear" if store.rs_dg_pwd_clear(rid, did) else "none"))
                if path == "/ag/rotate":
                    tok = sec.new_token()
                    if not store.rs_dg_rotate(rid, did, sec.token_hash(tok)): return self.send(302, "", location="/ag?m=none")
                    x = self.rs_item(rs, did) or {}; csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf
                    return self.send(200, rs_pages.advertiser_page(csrf, rs, x, ok="تم إصدار رابط جديد (القديم بطل).", fresh={"label": x.get("label") or "المعلن", "url": self.agent_url(tok)}), cookies=ck)
            except Exception as e:
                m = str(e); log("rs_post_error %s" % type(e).__name__)
                for k in ("agency_exists", "agency_limit", "request_in_progress", "agency_busy"):
                    if k in m and path.startswith("/ag/agency/"): return self.send(302, "", location="/ag/agencies?e=" + k)
                for k in ("rs_limit", "rs_account", "rs_invalid", "account_invalid", "wallet_low", "rs_inactive"):
                    if k in m:
                        csrf, ck = self.csrf_cookie(); pages.CTX.csrf = csrf; return self.send(400, rs_pages.add_page(csrf, rs, self.rs_names(rs), self.RS_ERR[k]), cookies=ck)
                return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        # ---- المالك: لوحة الوكلاء ----
        RV_MSG = {"revoked": "تم إيقاف الوكيل.", "updated": "تم الحفظ.", "pwdclear": "انمسحت كلمة سر الوكيل.", "none": "ما لقيت الوكيل.", "agency": "انحفظت أسماء الوكالات.", "adopted": "انربطت الوكالة بالوكيل.", "adopt_none": "ما انربط شي (الحسابات مربوطة بوكيل ثاني بتفويضه أو فوق حد الوكالة)."}

        @staticmethod
        def rs_admin(who):
            """v159: المدير فقط يشوف/ينشئ/يدير الوكلاء. أي خطأ بالقراءة = رفض (آمن افتراضياً)."""
            try: return bool(store.is_admin_user(who["user_id"]))
            except Exception as e: log("rs_admin_error %s" % type(e).__name__); return False

        def resellers_view(self, note="", ok="", fresh=None, code=200):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            if not self.rs_admin(who): return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))      # v159: إدارة الوكلاء للمدير فقط (نفس رد الصفحة غير الموجودة)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4)
            try: items = store.rs_list(who["user_id"])
            except Exception as e: log("rs_list_error %s" % type(e).__name__); items, note = [], note or "تعذّر جلب الوكلاء حالياً."
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            try: agmap = store.rs_agency_map(who["user_id"])
            except Exception as e: log("rs_agency_map_error %s" % type(e).__name__); agmap = {}
            note = note or {"adopt_bad": "اكتب اسم الوكالة وعلّم حساب واحد على الأقل.", "adopt_limit": "وصل الوكيل أقصى عدد وكالات (عدّل الحد من «حدود الوكالات»)."}.get((q.get("e") or [""])[0], "")
            return self.send(code, rs_pages.owner_page(csrf, items, self.agents_accounts(who["user_id"]), note, ok or self.RV_MSG.get((q.get("m") or [""])[0], ""), fresh, agmap), cookies=ck)

        def resellers_post(self, path, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            if not self.rs_admin(who): return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))      # v159
            uid = who["user_id"]; rid = str(f.get("id", "")); idok = bool(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", rid))
            try:
                if path in ("/resellers/create", "/resellers/update"):
                    name = dgm.clean_label(f.get("name")); city = dgm.clean_label(f.get("city"), 40); mx = self.rs_int(f.get("mx"), 1, 500, 50); mxa = dgm.parse_money(f.get("mxa") or "0", 0, 100000)
                    accts = sorted({a for a in (f.get("accts") or []) if re.fullmatch(r"[0-9]{5,25}", str(a))})
                    if not name or mx is None or mxa is None: return self.resellers_view(note=self.RS_ERR["bad"], code=400)
                    if path == "/resellers/create":
                        tok = sec.new_token(); store.rs_create(uid, name, city, sec.token_hash(tok), accts, mx, mxa); log("rs_created")
                        return self.resellers_view(ok="تم إنشاء الوكيل.", fresh={"label": name, "url": self.rs_url(tok)})
                    if not idok: return self.send(302, "", location="/resellers?m=none")
                    return self.send(302, "", location="/resellers?m=" + ("updated" if store.rs_update(uid, rid, name, city, accts, mx, mxa) else "none"))
                if not idok: return self.send(302, "", location="/resellers?m=none")
                if path == "/resellers/revoke": return self.send(302, "", location="/resellers?m=" + ("revoked" if store.rs_revoke(uid, rid) else "none"))
                if path == "/resellers/adopt":
                    ag = " ".join(dgm.clean_label(f.get("agency"), 40).replace("|", " ").split())
                    mine = {str(a.get("external_id")) for a in self.agents_accounts(uid)}
                    accs = sorted(k[3:] for k, v in f.items() if k.startswith("ad_") and v and k[3:] in mine)
                    if not ag or not accs: return self.send(302, "", location="/resellers?e=adopt_bad")
                    try: n = store.rs_adopt(uid, rid, ag, accs)
                    except Exception as e: return self.send(302, "", location="/resellers?e=" + ("adopt_limit" if "agency_limit" in str(e) else "adopt_bad"))
                    return self.send(302, "", location="/resellers?m=" + ("adopted" if n else "adopt_none"))
                if path == "/resellers/limits":
                    ma = self.rs_int(f.get("ma"), 1, 30, None); mc = self.rs_int(f.get("mc"), 1, 100000, None)
                    if ma is None or mc is None: return self.send(302, "", location="/resellers?m=none")
                    return self.send(302, "", location="/resellers?m=" + ("updated" if store.rs_set_limits(uid, rid, ma, mc) else "none"))
                if path == "/resellers/agency":
                    mp = {k[3:]: dgm.clean_label(v, 40) for k, v in f.items() if k.startswith("ag_") and re.fullmatch(r"[0-9]{5,25}", k[3:]) and isinstance(v, str)}
                    store.rs_set_agency(uid, rid, mp); return self.send(302, "", location="/resellers?m=agency")
                if path == "/resellers/pwdclear": return self.send(302, "", location="/resellers?m=" + ("pwdclear" if store.rs_pwd_clear(uid, rid) else "none"))
                if path == "/resellers/rotate":
                    tok = sec.new_token()
                    if not store.rs_rotate(uid, rid, sec.token_hash(tok)): return self.send(302, "", location="/resellers?m=none")
                    lab = next((x.get("name") for x in store.rs_list(uid) if str(x.get("reseller_id")) == rid), "الوكيل")
                    return self.resellers_view(ok="تم إصدار رابط جديد (القديم بطل).", fresh={"label": lab, "url": self.rs_url(tok)})
            except Exception as e:
                m = str(e); log("resellers_error %s" % type(e).__name__)
                for k in ("rs_limit", "account_invalid", "rs_invalid"):
                    if k in m: return self.resellers_view(note=self.RS_ERR.get(k, self.RS_ERR["bad"]) if k != "rs_limit" else self.RS_ERR["r_limit"], code=400)
                return self.resellers_view(note="خطأ مؤقت، حاول بعد قليل.", code=503)
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        def pre_obj(self, plat):
            """?obj=<هدف> من صفحة «ابدأ حملة»: يسبق اختيار هدف متاح فقط (غير المتاح ما يُحدَّد مسبقاً)."""
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=6).get("obj") or [""]
            c, u, err = objectives.resolve(plat, q[0][:20], objectives.parse_enabled(cfg.get("obj_enabled")))
            return {"objective": c["key"]} if c else None

        def launch_hub(self):
            """«ابدأ حملة» بخطوات مرتبة: ١ المنصة ← ٢ الحساب ← ٣ نموذج الحملة (صفحة الحساب). حساب واحد بالمنصة = نقفز للنموذج مباشرة."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try: dash = store.dashboard(who["user_id"]) or {}
            except Exception as e: log("launch_hub_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            accts = [a for a in (dash.get("accounts") or []) if isinstance(a, dict)]
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            plat = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4).get("p") or [""])[0]
            if plat == "snapchat" and (who.get("plan") or {}).get("snapchat") is False: plat = ""      # باقة 2: سناب غير مشمول (القفل الحقيقي بالقاعدة)
            flags = self.platform_flags_of(who["user_id"])      # v129: منصة مغلقة لهذا العميل = نوضح السبب من البداية (كل منصة بمسارها، ما حد يأثر على الثاني)
            if plat in objectives.PLATFORMS and flags.get(plat) is False: plat = ""
            if plat in objectives.PLATFORMS:
                acc = pages.launch_accounts_by_platform(accts)[plat]
                if not acc: return self.send(302, "", location={"tiktok": "/link/tiktok", "meta": "/link/facebook", "snapchat": "/link/snapchat"}[plat])
                if len(acc) == 1: return self.send(302, "", location=pages._LAUNCH_PATH[plat] % acc[0]["external_id"])
                return self.send(200, pages.launch_accounts_page(plat, accts), cookies=ck)
            return self.send(200, pages.launch_platforms_page(accts, flags), cookies=ck)

        def platform_flags_of(self, uid):
            """v129: {tiktok,meta,snapchat: bool}؛ أي فشل/غياب = {} (ما نمنع شي، الفحص الحقيقي يبقى عند الـBroker)."""
            try: r = store.platform_flags(uid)
            except Exception as e: log("platform_flags_error %s" % type(e).__name__); return {}
            return r if isinstance(r, dict) else {}

        def wa_eligible(self, uid, acct):
            """«أرقام واتساب» انحذفت من الموقع: ما في قائمة أرقام بنموذج الحملة (يبقى إدخال الرقم يدوياً)."""
            return []

        def plans_view(self):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            return self.send(200, pages.plans_page((who.get("plan") or {}).get("tier") or "", who.get("email") or ""), cookies=ck)

        def topup_view(self, path):
            """تعبئة الرصيد (واجهة معطّلة «قيد التحديث» لحد ما تنربط بوابة الدفع): ما في أي كتابة ولا قراءة من القاعدة ولا بيانات بطاقة."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            plat = path[len("/topup/"):] if path.startswith("/topup/") else None
            if plat is not None and plat not in ("tiktok", "meta", "snapchat"): return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            return self.send(200, pages.topup_page(plat), cookies=ck)

        WA_MSG = {"ok": ("", "تم."), "sent": ("", "جاري إرسال الرمز لواتساب. اكتبه هنا أول ما يوصل."), "bad": ("الرمز غلط أو انتهت صلاحيته. أعد إرسال رمز جديد.", ""), "rate": ("طلبات كثيرة. انتظر دقيقة وحاول.", ""),
                  "nv": ("وثّق رقمك أول.", ""), "plan": ("تقارير واتساب متوفرة بباقة Power وTitan. للترقية افتح «الباقات» من القائمة.", ""), "err": ("تعذّر حالياً. حاول بعد قليل.", ""), "off": ("", "انوقف التقرير اليومي."), "on": ("", "انفعّل التقرير اليومي."), "gone": ("", "انحذف رقمك من حسابك وتوقف التقرير اليومي. لإضافته من جديد كلّم الدعم.")}

        MAIL_MSG = {"on": ("", "انفعّلت التقارير على إيميلك."), "off": ("", "انوقفت التقارير على الإيميل."), "err": ("تعذّر حالياً. حاول بعد قليل.", "")}
        def mail_view(self):
            """«التقارير على الإيميل» (v121): مجانية لكل الباقات؛ الإرسال من عامل المضيف (SMTP)."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("m") or [""]; note, ok = self.MAIL_MSG.get(q[0], ("", ""))
            st = None
            try: st = store.mail_state(who["user_id"])
            except Exception as e: log("mail_state_error %s" % type(e).__name__); note = "تعذّر قراءة حالتك. حاول بعد قليل."
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            return self.send(200, pages.mail_page(csrf, st, note, ok), cookies=ck)

        def mail_post(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            res = "err"; hour = str(f.get("hour", "9")).strip()
            try:
                if hour.isdigit() and 6 <= int(hour) <= 22:
                    on = str(f.get("enabled", "")) == "1"
                    if store.mail_set(who["user_id"], on, int(hour)): res = "on" if on else "off"
            except Exception as e: log("mail_post_error %s" % type(e).__name__)
            return self.send(302, "", location="/email-reports?m=" + res)

        def lp_on(self): return str(cfg.get("pages_enabled") or "") == "1"

        def lp_auto(self):
            try: return bool(store.lp_auto())
            except Exception as e: log("lp_auto_error %s" % type(e).__name__); return False      # تعذّر القراءة: نعرض نص «مراجعة» (الأحوط)

        def lp_who(self):
            who = self.session()
            if not who: self.send(302, "", location="/login"); return None
            if not self.lp_on(): self.send(200, lp_pages.disabled_page()); return None
            return who

        def tt_accts(self, uid):
            """حسابات تيك توك المفعّلة للمستخدم [(رقم، اسم)] لقائمة البكسل بمنشئ الصفحات؛ أي فشل = قائمة فاضية (الإدخال اليدوي يبقى)."""
            try: dash = store.dashboard(uid)
            except Exception as e: log("tt_accts_error %s" % type(e).__name__); return []
            return [(str(a.get("external_id")), str(a.get("name") or "")[:40]) for a in ((dash or {}).get("accounts") or []) if isinstance(a, dict) and a.get("platform") == "tiktok" and a.get("enabled") and re.fullmatch(r"[0-9]{5,25}", str(a.get("external_id")))][:60]

        def lp_preview_html(self, pg, img_base, banner):
            if not pg.get("images"): return pages.message_page("المعاينة", "أضف صورة وحدة على الأقل لتظهر المعاينة.")
            return lp_render.render_page(pg["slug"], {"content": pg["content"], "images": pg["images"], "v": 0}, {}, "", host="", img_base=img_base, action="#", banner=banner)

        def lp_get(self, path):
            who = self.lp_who()
            if not who: return
            uid = who["user_id"]; q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=8); m = (q.get("m") or [""])[0]; parts = [p for p in path.split("/") if p]
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            try:
                if path == "/pages": return self.send(200, lp_pages.lp_list_page(csrf, store.lp_list(uid), cfg.get("pages_public_url") or "", m, self.lp_auto(), (who.get("plan") or {}).get("pages") == 0), cookies=ck)
                if path == "/pages/new" and (who.get("plan") or {}).get("pages") == 0: return self.send(302, "", location="/pages?m=plan")
                if path == "/pages/new": return self.send(200, lp_pages.lp_edit_page(csrf, None, m, None, self.lp_auto(), self.tt_accts(uid)), cookies=ck)
                if path in ("/orders", "/orders.csv"):
                    st, sr = (q.get("status") or [""])[0], (q.get("source") or [""])[0]
                    st = st if st in lp_pages.ORD_STAT else ""; sr = sr if re.fullmatch(r"[a-z0-9_]{1,30}", sr) else ""
                    if path == "/orders.csv":
                        import datetime
                        data = lp_pages.orders_csv(store.order_export(uid, st, sr)).encode("utf-8")
                        return self.send(200, data, "text/csv; charset=utf-8", extra={"Content-Disposition": "attachment; filename=\"orders-%s.csv\"" % datetime.date.today().strftime("%Y%m%d")})
                    return self.send(200, lp_pages.orders_page(csrf, store.order_list(uid, st, sr, 100), st, sr, m), cookies=ck)
                if len(parts) >= 2 and parts[0] == "pages" and LP_ID_RE.fullmatch(parts[1]):
                    pg = store.lp_get(uid, parts[1])
                    if not pg: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                    if len(parts) == 2: return self.send(200, lp_pages.lp_edit_page(csrf, pg, m, None, self.lp_auto(), self.tt_accts(uid)), cookies=ck)
                    if len(parts) == 3 and parts[2] == "preview":
                        return self.send(200, self.lp_preview_html(pg, "/pages/%s/img/" % parts[1], "<div style=\"background:#fde68a;color:#111;padding:8px;text-align:center;font-size:.9rem\">معاينة فقط: النموذج لا يرسل طلبات</div>"))
                    if len(parts) == 4 and parts[2] == "img" and parts[3].isdigit():
                        im = store.lp_image_get(uid, parts[1], parts[3])
                        if not im: return self.send(404, "", "text/plain")
                        return self.send(200, im[1], im[0])
            except Exception as e: log("lp_get_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        @staticmethod
        def lp_content(f):
            digits = lambda v: re.sub(r"[^0-9]", "", str(v or "").translate(launch.AR_DIGITS))
            ph = str(f.get("phone", "")).strip()
            c = {"title": str(f.get("title", "")), "business": str(f.get("business", "")), "desc": str(f.get("desc", "")), "delivery": str(f.get("delivery", "")), "cta": str(f.get("cta", "")),
                 "price": digits(f.get("price")), "old_price": digits(f.get("old_price")), "tpl": str(f.get("tpl", "1")), "phone": (launch.wa_local(ph) or "x") if ph else "",
                 "bullets": [str(f.get("b%d" % i, "")) for i in range(1, 6) if str(f.get("b%d" % i, "")).strip()], "govs": [str(g) for g in (f.get("govs") or [])],
                 "ask_district": "true" if f.get("ask_district") == "1" else "false", "ask_notes": "true" if f.get("ask_notes") == "1" else "false"}
            px = re.sub(r"\s+", "", str(f.get("tt_pixel", ""))).upper()      # v79c: كود بكسل تيك توك (القاعدة ترفض أي شكل غير حروف كبيرة وأرقام 8–32)
            if px: c["tt_pixel"] = px
            return c

        def lp_post(self, path, f):
            who = self.lp_who()
            if not who: return
            uid = who["user_id"]; parts = [p for p in path.split("/") if p]
            def back(m, pid=""): return self.send(302, "", location=("/pages/%s?m=%s" % (pid, m)) if pid else "/pages?m=" + m)
            try:
                if path == "/pages/save":
                    pid = str(f.get("page_id", "")); pid = pid if LP_ID_RE.fullmatch(pid) else None
                    try: r = store.lp_save(uid, pid, str(f.get("hint", ""))[:20], self.lp_content(f))
                    except Exception as e:
                        msg = str(e); log("lp_save_error %s" % ("bad" if "bad_content" in msg else "plan" if "plan_pages" in msg else "limit" if "limit_reached" in msg else type(e).__name__))
                        if "bad_content" in msg or "invalid input syntax" in msg:
                            pg = store.lp_get(uid, pid) if pid else None
                            return self.send(400, lp_pages.lp_edit_page(self.csrf_cookie()[0], pg, "bad", {k: v for k, v in f.items() if isinstance(v, str)} | {"bullets": [str(f.get("b%d" % i, "")) for i in range(1, 6)], "govs": f.get("govs") or [], "ask_district": f.get("ask_district") == "1", "ask_notes": f.get("ask_notes") == "1"}, self.lp_auto(), self.tt_accts(uid)))
                        lm = "plan" if "plan_pages" in msg else "limit" if "limit_reached" in msg else ""
                        return back(lm or ("nf" if "not_found" in msg else "err"), pid or "") if pid else back(lm or "err")
                    return back("saved", r["page_id"])
                if path == "/orders/delete":      # v105: حذف نهائي، لصاحب الطلب فقط (الدالة تتحقق user_id)
                    oid = str(f.get("order_id", ""))
                    ok = bool(LP_ID_RE.fullmatch(oid) and str(f.get("confirm", "")) == "1" and store.order_delete(uid, oid))
                    return self.send(302, "", location="/orders?m=" + ("deleted" if ok else "delfail"))
                if path == "/orders/status":
                    oid, stt = str(f.get("order_id", "")), str(f.get("status", ""))
                    if LP_ID_RE.fullmatch(oid) and stt in lp_pages.ORD_STAT: store.order_set_status(uid, oid, stt)
                    return self.send(302, "", location="/orders?m=status")
                if len(parts) == 3 and parts[0] == "pages" and LP_ID_RE.fullmatch(parts[1]):
                    pid, act = parts[1], parts[2]
                    if act == "submit":
                        try: ok = store.lp_submit(uid, pid)
                        except Exception as e: return back("noimg" if "no_image" in str(e) else "bad" if "bad_content" in str(e) else "err", pid)
                        return back(("published" if self.lp_auto() else "submitted") if ok else "state", pid)
                    if act == "disable": return back("disabled" if store.lp_disable(uid, pid, False) else "nf", pid)
                if len(parts) == 4 and parts[0] == "pages" and parts[2:] == ["image", "del"] and LP_ID_RE.fullmatch(parts[1]):
                    idx = str(f.get("idx", ""))
                    if idx in ("1", "2", "3", "4"): store.lp_image_del(uid, parts[1], idx)
                    return back("saved", parts[1])
            except Exception as e: log("lp_post_error %s" % type(e).__name__); return back("err")
            return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))

        def lp_image_upload(self, pid):
            js = lambda code, d: self.send(code, json.dumps(d, ensure_ascii=False), "application/json; charset=utf-8")
            who = self.session()
            if not who: return js(401, {"error": "login"})
            if not self.lp_on(): return js(404, {"error": "off"})
            if not sec.csrf_ok(self.cookies().get("csrf"), self.headers.get("X-CSRF")): return js(403, {"error": "csrf"})
            try: n = int(self.headers.get("Content-Length") or 0)
            except ValueError: n = 0
            mime = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            idx = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4).get("idx") or [""])[0]
            if n <= 0 or n > MAX_IMG: return js(413, {"error": "size"})
            if mime not in ("image/jpeg", "image/png", "image/webp") or idx not in ("1", "2", "3", "4"): return js(415, {"error": "type"})
            data = self.rfile.read(n)
            try: store.lp_image_put(who["user_id"], pid, int(idx), mime, data)
            except Exception as e:
                msg = str(e); log("lp_image_error %s" % ("bad" if "bad_image" in msg else "nf" if "not_found" in msg else type(e).__name__))
                return js(400 if "bad_image" in msg else 404 if "not_found" in msg else 500, {"error": "bad_image" if "bad_image" in msg else "failed"})
            return js(200, {"ok": True})

        def lp_admin_get(self, path):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            parts = [p for p in path.split("/") if p]; csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            m = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4).get("m") or [""])[0]
            nf = lambda: self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
            try:
                if path == "/admin/pages":
                    items = store.lp_admin_list(who["user_id"]); return self.send(200, lp_pages.admin_pages_page(items, csrf, self.lp_auto()), cookies=ck)
                if len(parts) >= 3 and LP_ID_RE.fullmatch(parts[2]):
                    pg = store.lp_admin_get(who["user_id"], parts[2])
                    if not pg: return nf()
                    if len(parts) == 3: return self.send(200, lp_pages.admin_page_view(pg, csrf, cfg.get("pages_public_url") or "", m), cookies=ck)
                    if len(parts) == 4 and parts[3] == "preview": return self.send(200, self.lp_preview_html(pg, "/admin/pages/%s/img/" % parts[2], "<div style=\"background:#fde68a;color:#111;padding:8px;text-align:center\">معاينة الأدمن: النموذج لا يرسل</div>"))
                    if len(parts) == 5 and parts[3] == "img" and parts[4].isdigit():
                        im = store.lp_admin_image_get(who["user_id"], parts[2], parts[4])
                        return self.send(200, im[1], im[0]) if im else self.send(404, "", "text/plain")
            except Exception as e:
                if "forbidden" in str(e): return nf()               # غير المدير: نفس رد الصفحة غير الموجودة
                log("lp_admin_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            return nf()

        def lp_admin_decide(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            pid, act = str(f.get("page_id", "")), str(f.get("action", ""))
            if not LP_ID_RE.fullmatch(pid) or act not in ("approve", "reject", "disable"): return self.send(400, pages.message_page("طلب غير صالح", "تحقق من البيانات."))
            try: ok = store.lp_admin_decide(who["user_id"], pid, act, str(f.get("reason", ""))[:200])
            except Exception as e:
                msg = str(e)
                if "forbidden" in msg: return self.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
                log("lp_decide_error %s" % ("reason" if "bad_reason" in msg else type(e).__name__)); return self.send(302, "", location="/admin/pages/%s?m=%s" % (pid, "bad" if "bad_reason" in msg else "err"))
            return self.send(302, "", location="/admin/pages" if ok else "/admin/pages/%s?m=state" % pid)

        def internal_order(self):
            js = lambda code, d: self.send(code, json.dumps(d), "application/json")
            key = str(cfg.get("pages_order_key") or "")
            if not key or not self.lp_on(): return js(503, {"error": "off"})
            try: n = int(self.headers.get("Content-Length") or 0)
            except ValueError: n = 0
            if n <= 0 or n > 8192: return js(413, {"error": "size"})
            raw = self.rfile.read(n)
            if not sec.hmac_ok(key, self.headers.get("X-Ts"), raw, self.headers.get("X-Sig")): log("order_sig_bad"); return js(401, {"error": "sig"})
            try:
                d = json.loads(raw.decode("utf-8")); q = d.get("qty")
                if not isinstance(d, dict) or not isinstance(q, int) or isinstance(q, bool): return js(400, {"error": "bad_order"})
                r = store.order_create_public(str(d.get("slug", "")), str(d.get("name", "")), str(d.get("phone", "")), str(d.get("gov", "")), str(d.get("district", "")), str(d.get("notes", "")), q,
                                              d.get("source") if isinstance(d.get("source"), dict) else {}, str(d.get("ip_hash", ""))[:64], str(d.get("ref_id", "")) or None)
            except (ValueError, UnicodeDecodeError): return js(400, {"error": "bad_order"})
            except Exception as e:
                msg = str(e); tag = "page_not_live" if "page_not_live" in msg else "rate_limited" if "rate_limited" in msg else "bad_order" if "bad_order" in msg else ""
                log("order_error %s" % (tag or type(e).__name__)); return js({"page_not_live": 404, "rate_limited": 429, "bad_order": 400}.get(tag, 500), {"error": tag or "failed"})
            return js(200, {"ok": True, "dup": bool((r or {}).get("dup"))})

        def campaigns_view(self):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            try: items = store.my_campaigns(who["user_id"]); note = ""
            except Exception as e: log("my_campaigns_error %s" % type(e).__name__); items, note = [], "تعذّر جلب حملاتك حالياً. حاول بعد قليل."
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            return self.send(200, pages.campaigns_page(csrf, who, items, note), cookies=ck)

        def campaign_status(self, f):
            """إيقاف (فوري) أو تشغيل (بتأكيد) لحملة رفعها المستخدم من الموقع. الحملة تُحدَّد برقم الرفعة (src) وتؤخذ بياناتها من قاعدة البيانات، مو من النموذج."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            src, to = str(f.get("src", "")), str(f.get("to", ""))
            if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", src) or to not in ("pause", "resume"):
                return self.send(400, pages.message_page("ما تم", "طلب غير صالح."))
            token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
            try: r = store.campaign_status_create(who["user_id"], src, "PAUSED" if to == "pause" else "ACTIVE", idem, sec.token_hash(token))
            except Exception as e: return self.act_error(e)
            log("campaign_status_%s %s" % (to, str(r.get("action_id"))[:8]))
            if to == "pause": return self.send(302, "", location="/action/" + str(r["action_id"]))
            csrf, ck = self.csrf_cookie()
            return self.send(200, pages.status_confirm_page(csrf, r.get("name"), r.get("platform"), r["action_id"], token), cookies=ck)

        def launch_plain(self, f):
            """v107: رفعة تيك توك فشلت بسبب الإضافات التفاعلية ← العميل يوافق صراحةً على رفعها كفيديو عادي: مسودة جديدة (allow_plain_video=True) ببطاقة مراجعة وتأكيد؛ ما ينرفع شي بدون تأكيده."""
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]; aid = str(f.get("action_id", ""))
            if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid): return self.send(400, pages.message_page("ما تم", "طلب غير صالح."))
            try:
                src = store.action_replay_src(uid, aid)
                if not src: return self.send(404, pages.message_page("غير موجود", "ما لقيت هذي الرفعة."))
                d = errdiag.diagnose(src.get("message"), src.get("result"), src.get("kind"))
                if not d.get("plain_ok"): return self.send(400, pages.message_page("ما تم", "هذي الرفعة ما فشلت بسبب الإضافات التفاعلية."))
                acct_id = str(src.get("ad_account") or ""); acct = self.tiktok_account(who, acct_id, "tiktok") if re.fullmatch(r"[0-9]{5,25}", acct_id) else None
                if not acct: return self.send(404, pages.message_page("غير موجود", "هذا الحساب مو من حساباتك."))
                if not store.launch_enabled(uid): return self.send(403, pages.message_page("غير مفعّل", "الرفع من الموقع غير مفعّل لحسابك بعد."))
            except Exception as e: return self.act_error(e)
            acct_in = {"id": acct_id, "name": acct.get("name"), "currency": acct.get("currency")}
            plan, err = launch.rebuild_plan("tiktok_launch", src.get("params"), acct_in, self.opts_of(uid), {"allow_plain_video": True})
            if err: return self.send(400, pages.message_page("ما تم", err))
            token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
            try: r = store.action_create(uid, acct_id, plan["params"], plan["card"], plan["usd"], plan["currency"], idem, sec.token_hash(token), plan.get("kind", "tiktok_launch"))
            except Exception as e: return self.act_error(e)
            log("launch_plain_draft %s" % str(r.get("action_id"))[:8])
            csrf, ck = self.csrf_cookie()
            return self.send(200, pages.preview_page(csrf, acct, plan, r["action_id"], token), cookies=ck)

        def _capture_preview(self, f):
            """v136b: يشغّل launch_preview نفسه (كل فحوصاته) لمنصة وحدة ويلتقط الرد بدل إرساله. يرجع (ok, out|None, error_text)."""
            got = []; real = self.send; self._dual_out = None; self._dual_err = ""
            self.send = lambda status, body="", *a, **k: got.append((status, body))
            try: self.launch_preview(dict(f))
            except Exception as e: log("dual_preview_error %s" % type(e).__name__); return False, None, "خطأ مؤقت. حاول بعد قليل."
            finally: self.__dict__.pop("send", None)
            st, body = got[0] if got else (500, "")
            if st == 200 and self._dual_out: return True, self._dual_out, ""
            if self._dual_err: return False, None, str(self._dual_err)[:300]
            mm = re.search(r"<h1[^>]*>(.*?)</h1>.*?<p[^>]*>(.*?)</p>", str(body), re.S)
            txt = re.sub(r"<[^>]+>", "", (mm.group(1) + ": " + mm.group(2)) if mm else "")
            return False, None, (html.unescape(txt).strip()[:300] or "تعذّر تجهيز هذي الحملة.")

        def launch_dual_form(self, v=None, err=""):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            uid = who["user_id"]
            try: dash = store.dashboard(uid) or {}
            except Exception as e: log("launch_dual_error %s" % type(e).__name__); return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            by = pages.launch_accounts_by_platform([a for a in (dash.get("accounts") or []) if isinstance(a, dict)])
            flags = self.platform_flags_of(uid)
            for pl, link in (("meta", "/link/facebook"), ("tiktok", "/link/tiktok")):
                if flags.get(pl) is False: return self.send(403, pages.blocked_page(pl))
                if not by[pl]: return self.send(400, pages.message_page("ناقص ربط", "الحملة المزدوجة تحتاج حساب فيسبوك وحساب تيك توك مربوطين. اربط الناقص من هنا: %s" % link))
            try: pgs = store.fb_pages(uid)
            except Exception as e: log("fb_pages_error %s" % type(e).__name__); pgs = []
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            return self.send(200 if not err else 400, pages.dual_form_page(csrf, by["meta"], by["tiktok"], pgs, v, err), cookies=ck)

        def launch_dual_preview(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            base = {k: str(f.get(k, ""))[:600] for k in ("name", "whatsapp", "days", "post", "page_id", "placement", "meta_account", "meta_budget", "meta_currency", "tt_account", "tt_budget", "tt_currency", "codes")}
            nm = launch.clean_text(base["name"], 90) or "حملة موقع"
            fm = {"platform": "meta", "objective": "whatsapp", "account": base["meta_account"], "post": base["post"], "page_id": base["page_id"], "placement": base["placement"] or "both", "budget": base["meta_budget"], "currency": base["meta_currency"], "days": base["days"], "name": nm + " - ميتا", "whatsapp": base["whatsapp"]}
            ft = {"platform": "tiktok", "objective": "whatsapp", "account": base["tt_account"], "codes": base["codes"], "vsrc": "code", "budget": base["tt_budget"], "currency": base["tt_currency"], "days": base["days"], "name": nm + " - تيك توك", "whatsapp": base["whatsapp"]}
            items = []
            for plat, ff, title, label in (("meta", fm, "ميتا: فيسبوك + إنستغرام", "ميتا"), ("tiktok", ft, "تيك توك", "تيك توك")):
                ok, out, er = self._capture_preview(ff)
                items.append({"plat": plat, "title": title, "label": label, "ok": ok, "error": er, **(out or {})})
            if not any(i["ok"] for i in items): return self.launch_dual_form(base, "؛ ".join("%s: %s" % (i["label"], i["error"]) for i in items))
            csrf, ck = self.csrf_cookie(); pages.CTX.who = who; pages.CTX.csrf = csrf
            log("dual_preview ok=%s" % ",".join(i["plat"] for i in items if i["ok"]))
            return self.send(200, pages.dual_preview_page(csrf, items), cookies=ck)

        def launch_dual_confirm(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            res = []
            for plat, title, ak, tk in (("meta", "ميتا: فيسبوك + إنستغرام", "a1", "t1"), ("tiktok", "تيك توك", "a2", "t2")):
                aid, token = str(f.get(ak, "")), str(f.get(tk, ""))
                if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid) or not re.fullmatch(r"[0-9a-f]{32}", token):
                    res.append({"plat": plat, "title": title, "ok": False, "error": "طلب غير صالح.", "action_id": ""}); continue
                try: store.action_confirm(who["user_id"], aid, sec.token_hash(token)); res.append({"plat": plat, "title": title, "ok": True, "action_id": aid, "error": ""}); log("dual_confirmed %s %s" % (plat, aid[:8]))
                except Exception as e:
                    msg = str(e); txt = next((t for k, (c, t) in self.ACT_ERR.items() if k in msg), "انتهت المراجعة أو صار خطأ مؤقت.")
                    log("dual_confirm_error %s %s" % (plat, type(e).__name__)); res.append({"plat": plat, "title": title, "ok": False, "error": txt, "action_id": aid})
            return self.send(200, pages.dual_done_page(res))

        def launch_confirm(self, f):
            who = self.session()
            if not who: return self.send(302, "", location="/login")
            aid, token = str(f.get("action_id", "")), str(f.get("token", ""))
            if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", aid) or not re.fullmatch(r"[0-9a-f]{32}", token):
                return self.send(400, pages.message_page("ما تم", "طلب غير صالح. ارجع وراجع الحملة من جديد."))
            try: store.action_confirm(who["user_id"], aid, sec.token_hash(token))
            except Exception as e: return self.act_error(e)
            log("launch_confirmed %s" % aid[:8]); return self.send(302, "", location="/action/" + aid)

        def login(self, f):
            email, pwd = str(f.get("email", ""))[:120], str(f.get("password", ""))[:sec.MAX_PWD]
            csrf = self.cookies().get("csrf")
            bad = lambda: self.send(401, pages.login_page(csrf, "البريد أو كلمة السر غلط، أو الحساب مقفل مؤقتاً."))
            try: info = store.login_lookup(email)
            except Exception: return self.send(503, pages.login_page(csrf, "خطأ مؤقت، حاول بعد قليل."))
            if not info or not info.get("active") or info.get("locked") or not info.get("pwd"):
                sec.dummy_verify(pwd); return bad()
            if not sec.verify_password(pwd, info["pwd"]):
                try: store.login_fail(info["user_id"])
                except Exception: pass
                time.sleep(0.3); return bad()
            sid = sec.new_token()
            try:
                r, dvck = self.open_session(info["user_id"], sid)
                if r.get("ok") is False: log("device_limit_block %s" % r.get("kind")); return self.device_blocked(csrf, r)      # كلمة السر صحيحة هنا: ما نكشف شي لمن ما يعرفها
                store.login_ok(info["user_id"])
            except Exception: return self.send(503, pages.login_page(csrf, "خطأ مؤقت، حاول بعد قليل."))
            return self.send(302, "", location="/", cookies=["sid=%s%s; Max-Age=%d" % (sid, flags, SESSION_HOURS * 3600), dvck])

        def invite(self, tok, f):
            csrf = self.cookies().get("csrf")
            h = sec.invite_hash(tok)
            if h is None: return self.send(404, pages.message_page("الرابط غير صالح", "الرابط ناقص أو غلط. اطلب دعوة جديدة."))
            try: info = store.invite_peek(h)
            except Exception: return self.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
            if not info: return self.bad_invite(h)
            pwd, conf = str(f.get("password", "")), str(f.get("confirm", ""))
            problem = sec.password_problem(pwd, conf)
            if problem: return self.send(400, pages.invite_page(csrf, tok, info.get("email"), problem))
            try: store.invite_accept(h, sec.hash_password(pwd))
            except Exception: return self.send(400, pages.message_page("ما انحفظ", "الدعوة انتهت أو انستعملت. اطلب دعوة جديدة."))
            return self.send(200, pages.login_page(csrf, "", "انحفظت كلمة السر. سجّل دخولك الآن."))

    return H


def main():
    dsn = os.environ.get("WEB_DB_DSN", "")
    if not dsn: sys.exit("WEB_DB_DSN missing")
    from .store import Store
    port = int(os.environ.get("WEB_PORT", "8090"))
    cfg = {"fb_login_redirect": os.environ.get("META_LOGIN_REDIRECT", ""), "app_id": os.environ.get("TIKTOK_APP_ID", ""), "base_url": os.environ.get("WEB_BASE_URL", ""), "redirect_uri": os.environ.get("TIKTOK_REDIRECT", ""),
           "obj_enabled": os.environ.get("OBJ_ENABLED", ""), "wa_enabled": os.environ.get("WA_ENABLED", ""), "pages_enabled": os.environ.get("PAGES_ENABLED", ""), "pages_public_url": os.environ.get("PAGES_PUBLIC_URL", ""), "pages_order_key": os.environ.get("PAGES_ORDER_KEY", ""), "snap_client_id": os.environ.get("SNAP_CLIENT_ID", ""), "snap_redirect": os.environ.get("SNAP_REDIRECT", ""), "meta_app_id": os.environ.get("META_APP_ID", ""), "meta_redirect": os.environ.get("META_REDIRECT", ""), "fb_share": os.environ.get("FB_SHARE", "") == "1", "fb_agency_label": os.environ.get("FB_AGENCY_LABEL", ""), "fb_agency_profile": os.environ.get("FB_AGENCY_PROFILE", ""), "fb_agency_email": os.environ.get("FB_AGENCY_EMAIL", ""), "fb_help_video": os.environ.get("FB_HELP_VIDEO", ""), "fb_agency_business": os.environ.get("FB_AGENCY_BUSINESS_ID", ""), "fb_partners_url": os.environ.get("FB_PARTNERS_URL", ""), "agent_pro": os.environ.get("AGENT_PRO", "")}
    srv = ThreadingHTTPServer(("0.0.0.0", port), make_handler(Store(dsn), os.environ.get("WEB_COOKIE_SECURE", "1") != "0", cfg))
    srv.daemon_threads = True
    srv.serve_forever()


if __name__ == "__main__":
    main()
