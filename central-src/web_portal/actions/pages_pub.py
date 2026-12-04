"""عامل نشر صفحات الهبوط (v55): يشتغل على المضيف (postgres + السر). ثلاث مهام بكل دورة:
1) صفحات «approved» ← يرسلها (محتوى + صور) للخدمة العامة بالسيرفر الثاني (PUT موقّع) ثم يعلّمها published.
2) صفحات «disabled/rejected» اللي لسا حيّة ← يحذفها من الخدمة العامة (DELETE موقّع) ويلغي published_at.
3) إشعار «طلب جديد» داخل الموقع (رسالة الموظف الذكي) لصاحب الصفحة، ويعلّم الطلبات notified.
السر PAGES_SECRET بملف pages.env (600) فقط. المفتاح المشتق للنشر (pages-publish-v1) غير مفتاح الطلبات (الحاوية تملك مفتاح الطلبات فقط)."""
import base64, hashlib, hmac, json, os, re, time, urllib.error, urllib.request

ENV_PATH = os.environ.get("WEB_PAGES_ENV", "/opt/central/web_portal/pages.env")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{3,38}[a-z0-9]")
SRC_AR = {"tiktok": "تيك توك", "facebook": "فيسبوك", "instagram": "إنستغرام", "snapchat": "سناب شات", "direct": "مباشر"}
MAX_TRIES = 10            # بعدها نخفّف المحاولة (ما نوقف نهائياً): مرة كل RETRY_MIN دقائق
RETRY_MIN = 5


def load(path=None):
    d = {}
    try:
        with open(path or ENV_PATH, encoding="utf-8") as f:
            for l in f.read().splitlines():
                if "=" in l and not l.startswith("#"): k, v = l.split("=", 1); d[k.strip()] = v.strip()
    except OSError: pass
    return d


def configured(path=None):
    c = load(path); return bool(re.fullmatch(r"[A-Za-z0-9]{24,100}", c.get("PAGES_SECRET", "")) and re.fullmatch(r"https://[a-z0-9.-]+(:[0-9]{2,5})?", c.get("PAGES_RELAY_URL", "").rstrip("/")))


def derive(secret, label): return hmac.new(secret.encode(), label.encode(), hashlib.sha256).hexdigest()
def sign(key_hex, ts, body): return hmac.new(key_hex.encode(), str(ts).encode() + b"." + (body or b""), hashlib.sha256).hexdigest()


def _scrub(v, n=200, secret=""):
    s = re.sub(r"\s+", " ", str(v))
    if secret: s = s.replace(secret, "***")
    return s[:n]


def call(method, slug, body=None, path=None, urlopen=None):
    """طلب موقّع للخدمة العامة. يرجّع (status, نص). الأخطاء الشبكية ترفع RuntimeError بنص بلا سر."""
    c = load(path); secret = c.get("PAGES_SECRET", ""); base = c.get("PAGES_RELAY_URL", "").rstrip("/")
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""; ts = int(time.time())
    req = urllib.request.Request("%s/internal/pages/%s" % (base, slug), data=raw if method == "PUT" else (b"" if method == "DELETE" else None), method=method,
                                 headers={"Content-Type": "application/json", "X-Ts": str(ts), "X-Sig": sign(derive(secret, "pages-publish-v1"), ts, raw)})
    try:
        with (urlopen or urllib.request.urlopen)(req, timeout=90) as r: return r.status, r.read(200).decode("utf-8", "replace")
    except urllib.error.HTTPError as e: return e.code, e.read(200).decode("utf-8", "replace")
    except Exception as e: raise RuntimeError("relay unreachable: %s" % type(e).__name__)


PUB_CLAIM_SQL = ("SELECT jsonb_build_object('page_id', l.page_id, 'slug', l.slug, 'upd', l.updated_at, 'content', l.content, "
                 "'images', coalesce((SELECT jsonb_agg(jsonb_build_object('idx', i.idx, 'mime', i.mime, 'b64', encode(i.data, 'base64')) ORDER BY i.idx) FROM web.landing_images i WHERE i.page_id = l.page_id), '[]'::jsonb))::text "
                 "FROM web.landing_pages l WHERE l.status = 'approved' AND l.deleted_at IS NULL AND (l.publish_tries < %d OR l.publish_try_at IS NULL OR l.publish_try_at < now() - interval '%d minutes') ORDER BY coalesce(l.publish_try_at, 'epoch'::timestamptz), l.updated_at LIMIT 1;" % (MAX_TRIES, RETRY_MIN))
PUB_DONE_SQL = "UPDATE web.landing_pages SET status = 'published', published_at = now(), publish_tries = 0, publish_try_at = NULL, publish_error = NULL WHERE page_id = :'pid'::uuid AND status = 'approved' AND updated_at = :'upd'::timestamptz;"
PUB_FAIL_SQL = "UPDATE web.landing_pages SET publish_tries = publish_tries + 1, publish_try_at = now(), publish_error = left(:'err', 200) WHERE page_id = :'pid'::uuid AND status = 'approved';"
UNPUB_CLAIM_SQL = "SELECT coalesce(jsonb_agg(jsonb_build_object('page_id', page_id, 'slug', slug)), '[]'::jsonb)::text FROM (SELECT page_id, slug FROM web.landing_pages WHERE published_at IS NOT NULL AND status IN ('disabled', 'rejected') ORDER BY updated_at LIMIT 5) q;"
UNPUB_DONE_SQL = "UPDATE web.landing_pages SET published_at = NULL WHERE page_id = :'pid'::uuid AND status IN ('disabled', 'rejected');"
ORD_SWEEP_SQL = "UPDATE web.orders SET notified_at = now() WHERE notified_at IS NULL AND created_at <= now() - interval '2 days';"
ORD_CLAIM_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('uid', o.user_id, 'n', count(*), 'title', min(coalesce(l.content->>'title', o.item_name)), "
                 "'src', string_agg(DISTINCT coalesce(nullif(o.source->>'utm_source', ''), 'direct'), ','), 'ids', jsonb_agg(o.order_id)) AS x "
                 "FROM web.orders o LEFT JOIN web.landing_pages l ON l.page_id = o.page_id JOIN web.users u ON u.user_id = o.user_id AND u.status = 'active' "
                 "WHERE o.notified_at IS NULL GROUP BY o.user_id ORDER BY min(o.created_at) LIMIT 50) q;")
ORD_SEND_SQL = ("BEGIN; INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', :'payload'::jsonb FROM web.users u "
                "WHERE u.user_id = :'uid'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id); "
                "UPDATE web.orders SET notified_at = now() WHERE order_id IN (SELECT jsonb_array_elements_text(:'ids'::jsonb)::uuid) AND notified_at IS NULL; COMMIT;")


def order_text(n, title, src):
    srcs = "، ".join(SRC_AR.get(s, s) for s in str(src or "").split(",") if s)[:80]
    return "📦 %s على صفحة «%s»%s. افتح «الطلبات» من القائمة لتأكيدها والتواصل مع الزبون." % ("طلب جديد" if n == 1 else "%d طلبات جديدة" % n, str(title or "")[:60], (" · المصدر: " + srcs) if srcs else "")


_WARNED = []


def process(deps, out=print, request=None):
    """دورة وحدة. يرجّع True لو سوّى شي."""
    if not configured():
        if not _WARNED: _WARNED.append(1); out("pages: PAGES_SECRET/PAGES_RELAY_URL غير مضبوطين بـ%s — النشر معطّل (شغّل install-pages)" % ENV_PATH)
        return False
    request = request or call; secret = load().get("PAGES_SECRET", ""); busy = False
    S = lambda v, n=160: _scrub(v, n, secret)
    try: rows = json.loads(deps.psql(UNPUB_CLAIM_SQL) or "[]")
    except Exception as e: out("pages unpub read failed: %s" % S(e)); rows = []
    for r in rows:
        pid, slug = str(r.get("page_id") or ""), str(r.get("slug") or "")
        if not UUID_RE.fullmatch(pid) or not SLUG_RE.fullmatch(slug): continue
        try:
            st, _ = request("DELETE", slug)
            if st in (200, 404): deps.psql(UNPUB_DONE_SQL, {"pid": pid}); busy = True
            else: out("pages unpublish %s http %s" % (slug, st))
        except Exception as e: out("pages unpublish failed %s: %s" % (slug, S(e)))
    for _ in range(3):
        try: row = deps.psql(PUB_CLAIM_SQL)
        except Exception as e: out("pages claim failed: %s" % S(e)); break
        if not row: break
        try: j = json.loads(row.splitlines()[0])
        except Exception: break
        pid, slug = str(j.get("page_id") or ""), str(j.get("slug") or "")
        if not UUID_RE.fullmatch(pid) or not SLUG_RE.fullmatch(slug): break
        imgs = [{"idx": i.get("idx"), "mime": i.get("mime"), "b64": re.sub(r"\s", "", str(i.get("b64") or ""))} for i in (j.get("images") or [])]
        why = ""
        try: st, _ = request("PUT", slug, {"content": j.get("content"), "images": imgs})
        except Exception as e: st = 0; why = S(e, 120); out("pages publish failed %s: %s" % (slug, why))
        try:
            if st == 200: deps.psql(PUB_DONE_SQL, {"pid": pid, "upd": str(j.get("upd") or "")}); busy = True
            else:
                if st: out("pages publish %s http %s" % (slug, st)); why = "http %s" % st + (" (توقيع/سر غير متطابق مع الخدمة العامة؟)" if st in (401, 403) else "")
                deps.psql(PUB_FAIL_SQL, {"pid": pid, "err": why or "unknown"})
        except Exception as e: out("pages mark failed %s: %s" % (slug, S(e)))
        if st != 200: break
    try: deps.psql(ORD_SWEEP_SQL); rows = json.loads(deps.psql(ORD_CLAIM_SQL) or "[]")
    except Exception as e: out("pages orders read failed: %s" % S(e)); return busy
    for r in rows:
        uid = str(r.get("uid") or ""); ids = [i for i in (r.get("ids") or []) if UUID_RE.fullmatch(str(i))][:500]
        if not UUID_RE.fullmatch(uid) or not ids: continue
        try: deps.psql(ORD_SEND_SQL, {"uid": uid, "body": order_text(len(ids), r.get("title"), r.get("src")), "payload": json.dumps({"kind": "order", "orders": len(ids)}), "ids": json.dumps(ids)}); busy = True
        except Exception as e: out("pages order notify failed %s: %s" % (uid[:8], S(e)))
    return busy
