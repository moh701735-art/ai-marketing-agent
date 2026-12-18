# -*- coding: utf-8 -*-
"""حارس تيك توك (v112): يشتغل بعامل web-actions على المضيف. كل ساعة، لكل اتصال تيك توك (active/expired) عنده حساب مفعّل:
  1) يحدد صحته: auth (التوكن منتهي) | noperm (تيك توك رفض صلاحية الحساب) | disabled (الميزة مطفية) | not_ready | limit | ok | error، ويخزّنها بـweb.tt_health.
  2) أول تحوّل لحالة سيئة (auth/noperm/disabled لعميل الموقع) ← تنبيه واحد للمالك + رسالة للعميل بالموقع بالحل (يتكرر كل 24 ساعة طالما سيئة) + إشعار «رجع» عند الاستعادة.
  3) منع الإطفاء الصامت: عميل موقع features.tiktok=false وعنده اتصال active وحساب مفعّل ← يرجّعها true (مع سجل بـweb.feature_audit). ما نرجّعها لو الاتصال منتهي.
  4) عزل المنصات: عميل موقع «يحتاج مراجعة» وكل فحوصه الفاشلة تخص فيسبوك فقط وتيك توك سليم ← نطفّي فيسبوك مؤقتاً (features.meta=false) حتى يرجع تيك توك يرفع، مع تنبيه
     للمالك والعميل، ونشغّل فحص الجاهزية. ما نرجّع فيسبوك تلقائياً (علاجه عند العميل/المالك). ما نلمس private.guard_ready ولا نفعّل أي عميل بتجاوزه.
قراءة فقط من تيك توك (tiktok.read_advertiser). كل التغييرات بسيطة وقابلة للتراجع."""
import json, os, re, subprocess, time

EVERY = 3600
ALERT_AGAIN = 24 * 3600
FAST_EVERY = 120
BAD = ("auth", "noperm", "disabled")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
META_RX = re.compile(r"\(#\d+\)|act_\d{5,}|facebook|graph\.|ads_management|ads_read|\bmeta\b|page_id|pages_", re.I)
TT_RX = re.compile(r"advertiser|tiktok|bad_request|business-api", re.I)
META_CODES = ("R06", "R07", "R08", "R09", "R11", "R12")

ROWS_SQL = ("SELECT coalesce(jsonb_agg(q.x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('tid', t.tenant_id, 'slug', t.slug, 'name', coalesce(t.display_name, t.slug), 'status', t.status::text, "
            "'web', coalesce((t.features->>'web_only')::boolean, false), 'tt', coalesce(t.features->>'tiktok', 'true'), 'meta', coalesce(t.features->>'meta', ''), "
            "'cid', c.connection_id, 'cst', c.status::text, 'acct', (SELECT a.external_id FROM core.ad_accounts a WHERE a.connection_id = c.connection_id AND a.platform::text = 'tiktok' AND a.enabled AND a.unlinked_at IS NULL ORDER BY a.external_id LIMIT 1), "
            "'prev', h.state, 'alerted_age', extract(epoch FROM now() - h.alerted_at)::bigint) AS x "
            "FROM core.platform_connections c JOIN core.tenants t ON t.tenant_id = c.tenant_id LEFT JOIN web.tt_health h ON h.tenant_id = c.tenant_id AND h.connection_id = c.connection_id "
            "AND h.ad_account = (SELECT a2.external_id FROM core.ad_accounts a2 WHERE a2.connection_id = c.connection_id AND a2.platform::text = 'tiktok' AND a2.enabled AND a2.unlinked_at IS NULL ORDER BY a2.external_id LIMIT 1) "
            "WHERE c.platform::text = 'tiktok' AND c.status::text IN ('active', 'expired') AND t.slug <> 'isolation-canary' "
            "AND EXISTS (SELECT 1 FROM core.ad_accounts a WHERE a.connection_id = c.connection_id AND a.enabled AND a.unlinked_at IS NULL) ORDER BY t.slug LIMIT 300) q;")
UPSERT_SQL = ("INSERT INTO web.tt_health (tenant_id, connection_id, ad_account, state, detail, checked_at, changed_at, alerted_at) VALUES (:'tid'::uuid, :'cid'::uuid, :'acct', :'st', :'det', now(), now(), CASE WHEN :'al' = '1' THEN now() END) "
              "ON CONFLICT (tenant_id, connection_id, ad_account) DO UPDATE SET state = EXCLUDED.state, detail = EXCLUDED.detail, checked_at = now(), "
              "changed_at = CASE WHEN web.tt_health.state = EXCLUDED.state THEN web.tt_health.changed_at ELSE now() END, "
              "alerted_at = CASE WHEN :'al' = '1' THEN now() WHEN EXCLUDED.state IN ('ok', 'limit') THEN NULL ELSE web.tt_health.alerted_at END;")
# حالة على مستوى الاتصال كله (انتهاء التوكن): نكتبها لكل حسابات الاتصال حتى الفحص المسبق بالموقع يمنع أي حساب منها
FANOUT_SQL = ("INSERT INTO web.tt_health (tenant_id, connection_id, ad_account, state, detail, checked_at, changed_at) SELECT :'tid'::uuid, :'cid'::uuid, a.external_id, 'auth', :'det', now(), now() FROM core.ad_accounts a "
              "WHERE a.connection_id = :'cid'::uuid AND a.platform::text = 'tiktok' AND a.enabled AND a.unlinked_at IS NULL AND a.external_id <> :'acct' "
              "ON CONFLICT (tenant_id, connection_id, ad_account) DO UPDATE SET state = 'auth', detail = EXCLUDED.detail, checked_at = now(), changed_at = CASE WHEN web.tt_health.state = 'auth' THEN web.tt_health.changed_at ELSE now() END;")
CLEAR_SQL = "UPDATE web.tt_health SET state = 'ok', checked_at = now(), changed_at = now(), alerted_at = NULL WHERE connection_id = :'cid'::uuid AND ad_account <> :'acct' AND state = 'auth';"
FEATURE_SQL = ("UPDATE core.tenants SET features = coalesce(features, '{}'::jsonb) || jsonb_build_object(:'feat'::text, :'val'::boolean) WHERE tenant_id = :'tid'::uuid;\n"
               "INSERT INTO web.feature_audit (tenant_id, feature, old_val, new_val, source) VALUES (:'tid'::uuid, :'feat', :'old', :'val', :'src');")
FAILS_SQL = ("SELECT coalesce(jsonb_agg(jsonb_build_object('code', d.check_code, 'st', coalesce(c.status::text, 'MISSING'), 'ev', left(coalesce(c.evidence::text, ''), 300))), '[]'::jsonb)::text "
             "FROM core.readiness_check_defs d LEFT JOIN core.readiness_checks c ON c.tenant_id = :'tid'::uuid AND c.check_code = d.check_code "
             "WHERE (d.applies_when = 'always' OR coalesce((SELECT t.features->>d.applies_when FROM core.tenants t WHERE t.tenant_id = :'tid'::uuid), '') = 'true') "
             "AND (c.status::text IS DISTINCT FROM 'pass' OR c.expires_at < now());")
USERS_SQL = "SELECT coalesce(jsonb_agg(user_id), '[]'::jsonb)::text FROM web.users WHERE tenant_id = :'tid'::uuid AND status = 'active';"
OWNER_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', '{\"kind\": \"alert\"}'::jsonb "
             "FROM web.users u WHERE u.tenant_slug = :'slug' AND u.status = 'active' AND web.chat_enabled(u.user_id);")


def classify_error(msg):
    m = str(msg or "").lower()
    if "platform_not_enabled" in m: return "disabled"
    if "tenant_not_ready" in m or "not_ready" in m or "مو جاهز" in m: return "not_ready"
    if "auth_expired" in m or "expired" in m or "invalid_token" in m or "access token" in m: return "auth"
    if "no permission" in m or "permission" in m or "forbidden" in m: return "noperm"
    return "error"


def adv_state(status):
    s = str(status or "").upper()
    if s in ("STATUS_LIMIT", "STATUS_NOT_APPROVED", "STATUS_CONFIRM_FAIL") or "LIMIT" in s: return "limit"
    return "ok"


def decide_isolation(fails):
    """fails: [{code, st, ev}]. True فقط لو كل الفحوص الفاشلة/المنتهية فيها دليل صريح أنها من فيسبوك (وما فيها أي دليل تيك توك) وفيها فحص ميتا معروف."""
    if not fails: return False
    codes = set()
    for f in fails:
        ev = str(f.get("ev") or ""); code = str(f.get("code") or "")
        if code not in META_CODES or str(f.get("st")) == "MISSING" or not META_RX.search(ev) or TT_RX.search(ev): return False
        codes.add(code)
    return bool(codes)


MSG = {
    "auth": ("🔌 ربط تيك توك انتهى لعميل «%s» (التوكن ما يشتغل). الحل: يضغط «ربط تيك توك» بالموقع ويفوّض بنفس حساب الوكالة ويختار كل حساباته (التجديد يتم تلقائياً بلا فسخ)، أو شغّل relink-tiktok-token.",
             "🔌 ربط حسابك على تيك توك انتهى، وبدونه ما نقدر نرفع حملات. الحل: من لوحة التحكم اضغط «ربط تيك توك» وفوّض بنفس حساب تيك توك (الوكالة) واختر كل حساباتك. ما تحتاج تفسخ شي؛ التجديد يتم تلقائياً."),
    "noperm": ("🔒 تيك توك رفض صلاحية بعض حسابات «%s» بالتوكن الحالي. الحل: تجديد الربط (relink-tiktok-token) واختيار كل الحسابات.",
               "🔒 تيك توك رفض صلاحية بعض حساباتك الإعلانية بالربط الحالي. الحل: اضغط «ربط تيك توك» وفوّض بنفس حساب الوكالة واختر كل حساباتك."),
    "disabled": ("⚙️ تيك توك مطفّى بالنظام لعميل «%s» رغم وجود ربط. أعدناه تلقائياً لو الاتصال سليم، وإلا افحصه.", None),
}


class Guardian:
    def __init__(self, deps, probe, post_client, kick=None, out=print, now=time.time):
        self.deps, self.probe, self.post_client, self.kick, self.out, self.now = deps, probe, post_client, kick, out, now
        self.last = 0.0; self.last_fast = 0.0

    def owner(self, body):
        try: self.deps.psql(OWNER_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "body": body[:900]})
        except Exception as e: self.out("tt-guard owner alert failed: %s" % type(e).__name__)

    def client(self, tid, body):
        try: self.post_client(tid, body)
        except Exception as e: self.out("tt-guard client post failed: %s" % type(e).__name__)

    def set_feature(self, r, feat, new, src):
        old = r.get("tt") if feat == "tiktok" else r.get("meta")
        self.deps.psql(FEATURE_SQL, {"tid": r["tid"], "feat": feat, "val": "true" if new else "false", "old": str(old or ""), "src": src})

    def state_for(self, r):
        """-> (state, detail, probed). لا نفحص تيك توك لو الاتصال منتهي/الميزة مطفية/الحساب مو READY (ما نقدر أصلاً)."""
        if r.get("cst") == "expired": return "auth", "connection expired"
        if r.get("tt") == "false":
            if r.get("web") and r.get("cst") == "active" and r.get("acct"):
                self.set_feature(r, "tiktok", True, "tt-guardian-reconcile"); r["tt"] = "true"; self.out("tt-guard re-enabled tiktok for %s" % r.get("slug"))
                self.owner("✅ أعدت تفعيل تيك توك لعميل «%s» تلقائياً (كان مطفّى رغم وجود ربط سليم). سُجّل بـweb.feature_audit." % r.get("name"))
            else: return "disabled", "features.tiktok=false"
        if r.get("status") != "READY": return "not_ready", "tenant %s" % r.get("status")
        try: return adv_state(self.probe(r["tid"], r["acct"])), ""
        except Exception as e:
            st = classify_error(e)
            return st, str(e)[:200]

    def handle(self, r):
        st, det = self.state_for(r); prev = r.get("prev"); age = r.get("alerted_age")
        bad = st in BAD and (r.get("web") or st != "disabled")
        alert = bad and (prev != st or age is None or age > ALERT_AGAIN)
        self.deps.psql(UPSERT_SQL, {"tid": r["tid"], "cid": r["cid"], "acct": r["acct"], "st": st, "det": det[:300], "al": "1" if alert else "0"})
        if st == "auth": self.deps.psql(FANOUT_SQL, {"tid": r["tid"], "cid": r["cid"], "acct": r["acct"], "det": det[:300]})
        elif st in ("ok", "limit") and prev == "auth": self.deps.psql(CLEAR_SQL, {"cid": r["cid"], "acct": r["acct"]})
        if alert and st in MSG:
            o, c = MSG[st]; self.owner(o % r.get("name"))
            if c and r.get("web"): self.client(r["tid"], c)
            self.out("tt-guard %s -> %s (%s)" % (prev, st, r.get("slug")))
        elif prev in BAD and st in ("ok", "limit"):
            self.owner("✅ رجع ربط تيك توك لعميل «%s» وصار سليماً." % r.get("name"))
            if r.get("web"): self.client(r["tid"], "✅ ربط تيك توك رجع يشتغل. تقدر ترفع حملاتك.")
        if st == "not_ready" and r.get("status") == "NEEDS_REVIEW" and r.get("web") and r.get("meta") == "true" and r.get("tt") != "false" and r.get("cst") == "active" and r.get("acct"): self.isolate(r)
        return st

    def isolate(self, r):
        try: fails = json.loads(self.deps.psql(FAILS_SQL, {"tid": r["tid"]}) or "[]")
        except Exception as e: self.out("tt-guard fails read failed: %s" % type(e).__name__); return False
        if not decide_isolation(fails): return False
        self.set_feature(r, "meta", False, "tt-guardian-isolate")
        self.owner("🛡️ عزلت فيسبوك مؤقتاً عن عميل «%s» لأن فحوص فيسبوك فقط هي الفاشلة (%s)، حتى يرجع تيك توك يشتغل عنده. لإرجاع فيسبوك بعد إصلاح صلاحية حسابه الإعلاني: features.meta=true ثم run-readiness ×2." % (r.get("name"), ",".join(sorted({f["code"] for f in fails}))))
        self.client(r["tid"], "🛡️ فيسبوك موقوف مؤقتاً عن حسابك لأن صلاحية حسابك الإعلاني فيه ناقصة (مشاركة «إدارة الحملات/تحكم كامل»). تيك توك يشتغل بشكل طبيعي. بعد ما تصلح الصلاحية نرجّع فيسبوك.")
        if self.kick:
            try: self.kick()
            except Exception as e: self.out("tt-guard kick failed: %s" % type(e).__name__)
        self.out("tt-guard isolated meta for %s" % r.get("slug")); return True

    def fast(self):
        """تمريرة سريعة (كل FAST_EVERY ث): عميل موقع NEEDS_REVIEW وفيسبوك هو الفاشل فقط ← نعزله فوراً بدل انتظار الساعة (نفس شروط isolate الصارمة؛ ما نلمس guard)."""
        if self.now() - self.last_fast < FAST_EVERY: return False
        self.last_fast = self.now()
        try: rows = json.loads(self.deps.psql(ROWS_SQL) or "[]")
        except Exception as e: self.out("tt-guard fast select failed: %s" % type(e).__name__); return False
        for r in rows:
            if not (UUID_RE.fullmatch(str(r.get("tid") or "")) and UUID_RE.fullmatch(str(r.get("cid") or "")) and re.fullmatch(r"[0-9]{5,25}", str(r.get("acct") or ""))): continue
            if r.get("status") == "NEEDS_REVIEW" and r.get("web") and r.get("meta") == "true" and r.get("tt") != "false" and r.get("cst") == "active":
                try: self.isolate(r)
                except Exception as e: self.out("tt-guard fast %s failed: %s" % (r.get("slug"), type(e).__name__))
        return False

    def run(self, force=False):
        if not force and self.now() - self.last < EVERY: return self.fast()
        self.last = self.now()
        try: rows = json.loads(self.deps.psql(ROWS_SQL) or "[]")
        except Exception as e: self.out("tt-guard select failed: %s" % type(e).__name__); return False
        n = 0
        for r in rows:
            if not (UUID_RE.fullmatch(str(r.get("tid") or "")) and UUID_RE.fullmatch(str(r.get("cid") or "")) and re.fullmatch(r"[0-9]{5,25}", str(r.get("acct") or ""))): continue
            try: self.handle(r); n += 1
            except Exception as e: self.out("tt-guard %s failed: %s" % (r.get("slug"), type(e).__name__))
        self.out("tt-guard checked %d connections" % n); return True


def kick_readiness(root, out=print):
    """يشغّل فحص الجاهزية بالخلفية (مرة كل دقيقة كحد أقصى)."""
    script = os.path.join(root, "deploy", "run-readiness.sh"); lock = os.environ.get("WEB_READINESS_LOCK", "/tmp/web-readiness.kick")
    if not os.path.exists(script): return False
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 60: return False
    open(lock, "w").close(); subprocess.Popen(["bash", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); return True
