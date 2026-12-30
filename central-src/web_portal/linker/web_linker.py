#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عامل ربط تيك توك لبوابة الويب (مثبّت كـ ops/web-linker.py، يشتغل على السيرفر نفسه كخدمة systemd؛ مو مكشوف للإنترنت).
يقرأ طلبات web.link_requests (رمز تفويض لمرة وحدة كتبه الموقع)، يبدّل الرمز بتوكن عند تيك توك، ويستعمل دوال الربط المجرّبة بـops/link-tiktok-agency.py (do_link: حفظ التوكن
بالخزنة + الاتصال + الحسابات + تفعيل تيك توك). الموقع ما يمسك توكن ولا مفتاح. التوكن ما ينطبع ولا ينكتب بأي مكان غير الخزنة.
قواعد الأمان: (1) ما يربط حساب مربوط أصلاً عند أي زبون (حماية الاستيلاء)، (2) ما يربط حساب عملته مختلفة عن عملة الزبون، (3) ربط وكالة إضافية لزبون عنده تيك توك مسموح، لكن تفويض يتقاطع مع حساباته المربوطة (نفس الوكالة) يُرفض (إعادة التفويض تبطل التوكنات القديمة)،
(4) فشل أي خطوة = طلب failed برسالة واضحة، بدون أي تغيير جزئي (do_link يلغي التوكن لو فشلت الكتابة)."""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.environ.get("WEB_LINKER_ROOT", "/opt/central")
API = os.environ.get("TIKTOK_API", "https://business-api.tiktok.com/open_api/v1.3").rstrip("/")
ENV_FILE = os.path.join(ROOT, "web_portal", "linker.env")
SWEEP_SQL = ("UPDATE web.link_requests SET status = 'failed', message = 'انتهت مهلة المعالجة، ارجع وابدأ الربط من جديد', auth_code = NULL, updated_at = now() WHERE status = 'processing' AND updated_at < now() - interval '5 minutes';\n"
             "UPDATE web.link_requests SET status = 'expired', message = 'انتهت المحاولة قبل ما تنعالج، ارجع وابدأ من جديد', auth_code = NULL, updated_at = now() WHERE status = 'pending' AND created_at < now() - interval '15 minutes';")
CLAIM_SQL = ("UPDATE web.link_requests r SET status = 'processing', updated_at = now() WHERE r.req_id = (SELECT q.req_id FROM web.link_requests q WHERE q.status = 'pending' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) "
             "RETURNING r.req_id::text || '|' || r.tenant_id::text || '|' || coalesce(r.auth_code, '') || '|' || (SELECT t.slug || '|' || coalesce(t.currency, '') FROM core.tenants t WHERE t.tenant_id = r.tenant_id) || '|' || r.platform || '|' || coalesce(r.reseller_id::text, '') || '|' || coalesce(r.agency, '') || '|' || r.user_id::text;")
RS_ROOM_SQL = ("SELECT (r.max_agency_accounts - (SELECT count(*) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id AND a.agency = :'ag'))::text || '|' || "
               "(SELECT count(DISTINCT agency) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id AND a.agency IS NOT NULL AND a.agency <> :'ag')::text || '|' || r.max_agencies::text "
               "FROM web.resellers r WHERE r.reseller_id = :'rs'::uuid AND r.owner_user_id = :'uid'::uuid AND r.revoked_at IS NULL;")
RS_ASSIGN_SQL = "SELECT web.rs_link_assign(:'uid'::uuid, :'rs'::uuid, :'ag', string_to_array(:'accs', ','), :'only'::boolean);"
RS_TAKE_SQL = "SELECT web.rs_link_take(:'uid'::uuid, :'rs'::uuid, string_to_array(:'accs', ','));"
RS_OTHER_SQL = "SELECT ad_account FROM web.reseller_linked WHERE owner_user_id = :'uid'::uuid AND reseller_id <> :'rs'::uuid;"
RS_LINKED_SQL = "SELECT ad_account FROM web.reseller_linked WHERE owner_user_id = :'uid'::uuid AND reseller_id = :'rs'::uuid;"
FINISH_SQL = "UPDATE web.link_requests SET status = :'st', message = :'msg', result = :'res'::jsonb, auth_code = NULL, updated_at = now() WHERE req_id = :'rid'::uuid;"
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,48}"); UUID_RE = re.compile(r"[0-9a-f-]{36}"); CODE_RE = re.compile(r"[A-Za-z0-9._~+/=-]{8,1500}")


class Stop(Exception):
    pass


class NotShared(Stop):
    """الحساب ما انقرأ بتوكن الإدارة = غالباً الدعوة ما انقبلت بعد (v40): الطلب ينتظر ويُعاد فحصه تلقائياً بدل ما يفشل."""


def scrub(text, *secrets_):
    text = str(text)
    for s in secrets_:
        if s and len(s) > 5: text = text.replace(s, "***")
    return re.sub(r"(?i)(token|secret|auth_code)[\"'=: ]+[A-Za-z0-9._~+/-]{12,}", r"\1=***", text)[:200]


def http(url, body=None, token=None, timeout=30):
    headers = {"Content-Type": "application/json"}
    if token: headers["Access-Token"] = token
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"code": e.code, "message": "http %s" % e.code}
    except Exception as e:
        return {"code": -1, "message": type(e).__name__}


NET_MSG = "ما قدرنا نوصل لتيك توك هالمرة (اتصال مؤقت). ما انربط شي ولا انصرف شي. انتظر دقيقة وارجع اضغط «ربط تيك توك» من جديد."
NO_ACCOUNTS_MSG = "تيك توك ما رجّع أي حساب إعلاني. بصفحة تيك توك علّم على حسابك الإعلاني وفعّل كل الصلاحيات ثم تأكيد. إذا القائمة فاضية فحسابك ما عنده حساب إعلاني: أنشئ واحد من ads.tiktok.com أو ادخل بحساب ثاني."


def exchange(app_id, secret, code, call=http, sleep=time.sleep):
    r = call(API + "/oauth2/access_token/", {"app_id": app_id, "secret": secret, "auth_code": code})
    if r.get("code") == -1:      # v82: خطأ اتصال من سيرفرنا (مو رفض من تيك توك): نعيد مرة وحدة، وإذا استمر نقول بوضوح إنه اتصال
        sleep(2); r = call(API + "/oauth2/access_token/", {"app_id": app_id, "secret": secret, "auth_code": code})
        if r.get("code") == -1: raise Stop(NET_MSG)
    d = r.get("data") or {}
    if r.get("code") != 0 or not d.get("access_token"):
        raise Stop("تيك توك رفض الرمز (code=%s): %s. الرمز يُستعمل مرة وحدة وينتهي بسرعة؛ ارجع وابدأ الربط من جديد." % (r.get("code"), scrub(r.get("message", ""), secret, code)[:100]))
    return d["access_token"], [str(x) for x in d.get("advertiser_ids", []) if re.fullmatch(r"[0-9]{5,24}", str(x))]


def account_info(token, ids, call=http):
    """{id: (name, currency)} للحسابات اللي يقدر التوكن يقرأها فعلاً (نفس شكل ops/link-tiktok-agency.py)."""
    out = {}
    for i in range(0, len(ids), 50):
        q = urllib.parse.urlencode({"advertiser_ids": json.dumps(ids[i:i + 50]), "fields": json.dumps(["advertiser_id", "name", "currency"])})
        r = call(API + "/advertiser/info/?" + q, None, token)
        if r.get("code") != 0: continue
        for a in (r.get("data") or {}).get("list", []) or []:
            out[str(a.get("advertiser_id"))] = (str(a.get("name") or "")[:80], str(a.get("currency") or "").upper()[:3])
    return out


SNAP_TOKEN_URL = os.environ.get("SNAP_TOKEN_URL", "https://accounts.snapchat.com/login/oauth2/access_token")
SNAP_API = os.environ.get("SNAP_API", "https://adsapi.snapchat.com/v1").rstrip("/")


def http_form(url, data, timeout=30):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
    except Exception:
        return -1, {}


def http_get(url, token, timeout=30):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
    except Exception:
        return -1, {}


def snap_exchange(cfg, code, call=http_form):
    """يبدّل رمز التفويض بتوكن سناب (access ~30 دقيقة + refresh). يرجّع قاموس التوكن بنفس شكل أداة الربط اليدوية {a,r,e,c,s}."""
    cid, sec = cfg.get("SNAP_CLIENT_ID", ""), cfg.get("SNAP_CLIENT_SECRET", "")
    st, j = call(SNAP_TOKEN_URL, {"grant_type": "authorization_code", "code": code, "redirect_uri": cfg.get("SNAP_REDIRECT", ""), "client_id": cid, "client_secret": sec})
    if st != 200 or not j.get("access_token") or not j.get("refresh_token"):
        raise Stop("سناب رفض الرمز (%s). الرمز يُستعمل مرة وحدة وينتهي بسرعة؛ ارجع وابدأ الربط من جديد." % scrub((j or {}).get("error_description") or (j or {}).get("error") or st))
    return {"a": j["access_token"], "r": j["refresh_token"], "e": time.time() + int(j.get("expires_in") or 1800), "c": cid, "s": sec}


def snap_accounts(tok, call=http_get):
    """(snap_user_id, [{id,name,cur,st,org}]) من منظمات الحساب."""
    st, me = call(SNAP_API + "/me", tok)
    uid = str(((me or {}).get("me") or {}).get("id") or "")
    if st != 200 or not uid: raise Stop("تعذّر قراءة حساب سناب. ارجع وابدأ من جديد.")
    st, og = call(SNAP_API + "/me/organizations?with_ad_accounts=true", tok)
    if st != 200: raise Stop("تعذّر قراءة منظمات سناب. تأكد إن الحساب Organization Admin.")
    out = []
    for o in (og.get("organizations") or []):
        org = (o or {}).get("organization") or {}; oid, oname = str(org.get("id") or ""), str(org.get("name") or "")
        lst = org.get("ad_accounts")
        if lst is None and oid:
            s2, aj = call(SNAP_API + "/organizations/%s/adaccounts" % urllib.parse.quote(oid), tok)
            lst = [(x or {}).get("adaccount") or {} for x in (aj.get("adaccounts") or [])] if s2 == 200 else []
        for a in (lst or []):
            if a.get("id") and re.fullmatch(r"[0-9a-fA-F-]{20,40}", str(a["id"])):
                out.append({"id": str(a["id"]), "name": str(a.get("name") or "")[:80], "cur": str(a.get("currency") or "").upper()[:3], "st": str(a.get("status") or "")[:20], "org": oname[:60]})
    return uid, out


GRAPH = os.environ.get("META_GRAPH", "https://graph.facebook.com/v21.0").rstrip("/")
META_NEED = ("ads_management", "ads_read", "business_management", "pages_show_list", "pages_read_engagement")
META_MIN_DAYS = 30


def graph_get(path, params, timeout=30):
    """GET على Graph (التوكن/السر يمرّون كباراميتر بالطلب فقط؛ ما ينطبعون). يرجّع (status, json)."""
    url = GRAPH + path + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
    except Exception:
        return -1, {}


def graph_post(path, params, timeout=30):
    """POST على Graph (التوكن بجسم الطلب مو بالرابط؛ ما ينطبع). يرجّع (status, json)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(GRAPH + path, data=urllib.parse.urlencode(params).encode("utf-8"), method="POST"), timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
    except Exception:
        return -1, {}


# ---------- v80: فحص صلاحية «إنشاء حملة» قبل الرفع (validate_only: ميتا تتحقق وما تنشئ شي) ----------
PERM_MSG_RE = re.compile(r"ads_management|NOT grant|has not granted|permissions? error|لا تملك|صلاحية", re.I)
ACCT_MSG_RE = re.compile(r"unsettled|disabled|payment|funding|billing|account.{0,20}(closed|restricted)", re.I)
PROBE_TRANSIENT = (1, 2, 4, 17, 32, 341, 368, 613, 80004)
PROBE_TOKEN = (102, 104, 190)


def classify_probe(st, j):
    """نتيجة فحص الإنشاء -> (state, detail). state: ok | perm | account | token | created | unknown.
    perm = صلاحية الحساب الإعلاني ناقصة (#200 وأخواته) فقط؛ أي شي غامض = unknown (ما نمنع عميل بسببه أبداً)."""
    j = j if isinstance(j, dict) else {}
    er = j.get("error") if isinstance(j.get("error"), dict) else None
    if st == 200 and not er:
        if j.get("success") is True: return "ok", "validate_only ok"
        if j.get("id"): return "created", "ميتا أنشأت حملة فعلياً (id=%s): validate_only ما انحترم" % str(j.get("id"))[:30]
        return "unknown", "http 200 بشكل غير متوقع"
    if not er: return "unknown", "http %s" % st
    code, sub, msg = er.get("code"), er.get("error_subcode"), str(er.get("message") or "")
    det = "code=%s sub=%s msg=%s" % (code, sub, msg[:160])
    if code in PROBE_TOKEN: return "token", det
    if code in PROBE_TRANSIENT or st >= 500 or st == 429 or st < 0: return "unknown", det
    if str(sub) == "1885316" or ACCT_MSG_RE.search(msg): return "account", det
    if code in (200, 10, 294) or PERM_MSG_RE.search(msg): return "perm", det
    return "unknown", det


def meta_probe(acct, tok, post=graph_post):
    """قراءة/تحقق فقط: يطلب من ميتا تتحقق (validate_only) من إنشاء حملة PAUSED بالحساب. ما ينشئ شي. يرجّع (state, detail)."""
    if not ACCT_RE.fullmatch(str(acct or "")) or len(str(tok or "")) < 20: return "unknown", "مدخلات غير صالحة"
    base = {"name": "zz-permission-check", "objective": "OUTCOME_TRAFFIC", "status": "PAUSED", "special_ad_categories": "[\"NONE\"]", "execution_options": "[\"validate_only\"]", "access_token": tok}
    st, j = post("/%s/campaigns" % acct, base)
    er = (j or {}).get("error") if isinstance(j, dict) else None
    if isinstance(er, dict) and er.get("code") == 100 and ("is_adset_budget_sharing_enabled" in str(er.get("message") or "") or str(er.get("error_subcode")) == "4834011"):
        st, j = post("/%s/campaigns" % acct, {**base, "is_adset_budget_sharing_enabled": "false"})
    state, det = classify_probe(st, j)
    return state, scrub(det, tok)


def meta_check(acct, tok, level=2, get=graph_get, post=graph_post):
    """فحص بمرحلتين لحساب فيسبوك: (1) قراءة الحساب (GET) = هل مشارك معنا أصلاً؟ (2، لو level>=2) validate_only = هل نقدر ننشئ؟
    يرجّع (state, detail): ok | noaccess (الحساب غير مشارك/غير مرئي) | perm (مقروء بس الإنشاء مرفوض) | account | token | created | unknown."""
    if not ACCT_RE.fullmatch(str(acct or "")) or len(str(tok or "")) < 20: return "unknown", "مدخلات غير صالحة"
    st, j = get("/" + acct, {"fields": "id,account_status", "access_token": tok})
    j = j if isinstance(j, dict) else {}
    if st == 200 and str(j.get("id") or "") in (acct, acct[4:]):
        if str(j.get("account_status") or "") not in ("1", ""): return "account", "account_status=%s" % str(j.get("account_status"))[:6]
        if level < 2: return "ok", "readable (create not verified)"
        return meta_probe(acct, tok, post)
    er = j.get("error") if isinstance(j.get("error"), dict) else {}
    code, sub, msg = er.get("code"), er.get("error_subcode"), str(er.get("message") or "")
    det = scrub("graph http=%s code=%s sub=%s msg=%s" % (st, code, sub, msg[:140]), tok)
    if code in PROBE_TOKEN: return "token", det
    if code in PROBE_TRANSIENT or st >= 500 or st == 429 or st < 0: return "unknown", det
    if code in (200, 10, 294) or (code == 100 and str(sub) == "33") or st == 403 or PERM_MSG_RE.search(msg): return "noaccess", det
    return "unknown", det


HEALTH_EVERY = 6 * 3600
HEALTH_BAD = ("noaccess", "perm")
HEALTH_SELECT_SQL = ("SELECT coalesce(jsonb_agg(q.x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('acct', a.external_id, 'tid', a.tenant_id, 'slug', t.slug, 'name', coalesce(t.display_name, t.slug), 'prev', h.state) AS x "
                     "FROM core.ad_accounts a JOIN core.platform_connections c ON c.connection_id = a.connection_id AND c.status = 'active' JOIN core.tenants t ON t.tenant_id = a.tenant_id "
                     "LEFT JOIN web.meta_health h ON h.ad_account = a.external_id "
                     "WHERE a.platform = 'meta' AND a.enabled AND a.unlinked_at IS NULL AND c.external_user_id = :'eu' AND a.external_id ~ '^act_[0-9]{5,25}$' ORDER BY h.checked_at NULLS FIRST LIMIT 200) q;")
HEALTH_UPSERT_SQL = ("INSERT INTO web.meta_health (ad_account, tenant_id, state, detail, checked_at, changed_at) VALUES (:'acct', :'tid'::uuid, :'st', :'det', now(), now()) "
                     "ON CONFLICT (ad_account) DO UPDATE SET tenant_id = EXCLUDED.tenant_id, state = EXCLUDED.state, detail = EXCLUDED.detail, checked_at = now(), "
                     "changed_at = CASE WHEN web.meta_health.state = EXCLUDED.state THEN web.meta_health.changed_at ELSE now() END;")
HEALTH_FIX_AR = "افتح إعدادات الأعمال بفيسبوك ← المستخدمون ← الشركاء ← إضافة، وشارك الحساب الإعلاني (والصفحة) مع رقم الشريك المكتوب بصفحة «ربط فيسبوك»، بصلاحية «إدارة الحملات (تحكم كامل)»."


def process_health(deps, cfg, out=print, get=graph_get, post=graph_post, sleep=time.sleep):
    """فحص دوري لحسابات فيسبوك المربوطة بالمشاركة (توكن الوكالة فقط). META_PROBE: 0 مطفّي (الافتراضي)، 1 قراءة الحساب، 2 قراءة + validate_only.
    يكتب الحالة بـweb.meta_health. لما حساب يتحول لحالة سيئة (noaccess/perm) يوصل تنبيه للعميل بالموقع وللمالك مرة وحدة. إذا ميتا أنشأت حملة فعلياً (created) نوقف الفحص كله فوراً."""
    try: level = int(cfg.get("META_PROBE") or 0)
    except ValueError: level = 0
    if level < 1: return 0
    tok, uid = agency_creds(cfg)
    try: rows = json.loads(deps.psql(HEALTH_SELECT_SQL, {"eu": "fb_" + uid}).strip() or "[]")
    except Exception as e: out("health select failed: %s" % type(e).__name__); return 0
    n = 0
    for r in rows:
        acct, tid, slug = str(r.get("acct") or ""), str(r.get("tid") or ""), str(r.get("slug") or "")
        if not (ACCT_RE.fullmatch(acct) and UUID_RE.fullmatch(tid)): continue
        state, det = meta_check(acct, tok, level, get, post); det = scrub(det, tok, cfg.get("FB_AGENCY_TOKEN"))
        if state == "created":
            out("health STOPPED: validate_only created a real campaign on %s" % acct[-6:])
            try: deps.psql(SHARE_ALERT_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "body": "🚨 فحص صلاحية فيسبوك أنشأ حملة فعلية بالحساب %s (validate_only ما انحترم). أوقفت الفحص الدوري؛ احذف الحملة zz-permission-check وشغّل ops/web-portal.py fb-perm-level --level 1." % acct})
            except Exception: pass
            return n
        if state == "token" and n == 0: out("health: agency token problem %s" % det[:100])
        deps.psql(HEALTH_UPSERT_SQL, {"acct": acct, "tid": tid, "st": state, "det": det[:300]}); n += 1
        if state in HEALTH_BAD and r.get("prev") not in HEALTH_BAD:
            why = "الحساب الإعلاني %s مو مشارك معنا (أو الصلاحية ناقصة)" % acct[4:]
            try:
                deps.psql(SHARE_ALERT_SQL, {"slug": slug, "body": "⚠️ حسابك الإعلاني بفيسبوك (%s) ما نقدر نرفع عليه حملات هسه: %s. %s بعدها نرجع نتأكد تلقائياً." % (acct[4:], "مو مشارك معنا" if state == "noaccess" else "الصلاحية ناقصة", HEALTH_FIX_AR)})
                deps.psql(SHARE_ALERT_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "body": "⚠️ «%s»: %s (%s). نبّهنا العميل بالموقع." % (scrub(r.get("name") or slug, tok)[:60], why, state)})
            except Exception as e: out("health alert failed: %s" % type(e).__name__)
            out("health %s -> %s (%s)" % (acct[-6:], state, slug))
        if sleep: sleep(0.3)
    return n


def meta_exchange(cfg, code, call=graph_get, now=time.time):
    """رمز التفويض → توكن قصير → توكن طويل (60 يوم) → تحقق (debug_token): صالح، ينتهي بعد 30 يوم أو أكثر، وفيه الصلاحيات الخمس. يرجّع (token, user_id, expires_at, scopes)."""
    aid, sec = cfg.get("META_APP_ID", ""), cfg.get("META_APP_SECRET", "")
    st, j = call("/oauth/access_token", {"client_id": aid, "redirect_uri": cfg.get("META_REDIRECT", ""), "client_secret": sec, "code": code})
    short = (j or {}).get("access_token")
    if st != 200 or not short: raise Stop("فيسبوك رفض الرمز (%s). الرمز يُستعمل مرة وحدة وينتهي بسرعة؛ ارجع وابدأ الربط من جديد." % scrub(((j or {}).get("error") or {}).get("message") or st))
    st, j = call("/oauth/access_token", {"grant_type": "fb_exchange_token", "client_id": aid, "client_secret": sec, "fb_exchange_token": short})
    tok = (j or {}).get("access_token")
    if st != 200 or not tok: raise Stop("تعذّر تحويل التوكن لتوكن طويل (%s)." % scrub(((j or {}).get("error") or {}).get("message") or st, short))
    st, d = call("/debug_token", {"input_token": tok, "access_token": "%s|%s" % (aid, sec)})
    d = (d or {}).get("data") or {}
    if st != 200 or not d.get("is_valid"): raise Stop("فيسبوك ما أكّد صلاحية التوكن. ارجع وابدأ من جديد.")
    exp = int(d.get("expires_at") or 0)
    if exp and exp < now() + META_MIN_DAYS * 86400: raise Stop("التوكن قصير العمر (ينتهي بأقل من %d يوم). ارجع وابدأ الربط من جديد." % META_MIN_DAYS)
    scopes = set(d.get("scopes") or []); miss = [s for s in META_NEED if s not in scopes]
    if miss: raise Stop("ناقصة صلاحيات بالموافقة: %s. ارجع وابدأ الربط وفعّل كل الصلاحيات واختر كل الحسابات والصفحات." % "، ".join(miss))
    uid = str(d.get("user_id") or "")
    if not re.fullmatch(r"[0-9]{5,25}", uid): raise Stop("ما قدرنا نحدد حساب فيسبوك.")
    return tok, uid, exp, sorted(scopes)


def _ig_id(p):
    """حساب إنستغرام المربوط بالصفحة: instagram_business_account أولاً، ثم connected_instagram_account (يُرجَع لما يكون الربط من إعدادات الصفحة مو من Business)."""
    for k in ("instagram_business_account", "connected_instagram_account"):
        v = p.get(k) if isinstance(p, dict) else None
        i = str((v or {}).get("id") or "") if isinstance(v, dict) else ""
        if i: return i
    return ""


def _ig_fallback(call, tok, pid):
    """v66: لما الصفحة ما رجّعت إنستغرام بحقولها: نجرب حساب إنستغرام المدعوم بالصفحة (page_backed) ثم المربوط بها. الفشل = فاضي بدون كسر الربط."""
    for edge in ("instagram_accounts", "page_backed_instagram_accounts"):
        try:
            sd, d = call("/%s/%s" % (pid, edge), {"fields": "id", "limit": 1, "access_token": tok})
            rows = (d or {}).get("data") if sd == 200 and isinstance(d, dict) else None
            i = str(((rows or [None])[0] or {}).get("id") or "") if rows else ""
            if re.fullmatch(r"[0-9]{5,25}", i): return i
        except Exception: pass
    return ""


def _paged(call, path, params, tok, cap=150):
    out, after = [], None
    for _ in range(10):
        q = {**params, "access_token": tok, "limit": 100}
        if after: q["after"] = after
        st, j = call(path, q)
        if st != 200: break
        out += [x for x in (j.get("data") or []) if isinstance(x, dict)]
        after = (((j.get("paging") or {}).get("cursors") or {}).get("after")) if (j.get("paging") or {}).get("next") else None
        if not after or len(out) >= cap: break
    return out[:cap]


def meta_assets(tok, call=graph_get):
    """(حسابات إعلانية [{id,name,cur,status}]، صفحات [{id,name,ig}]) من me/adaccounts + حسابات البزنس (owned/client) + me/accounts."""
    from concurrent.futures import ThreadPoolExecutor
    af = "id,name,currency,account_status"; seen = {}
    with ThreadPoolExecutor(max_workers=8) as ex:      # نداءات Graph بالتوازي (قبل: واحد ورا الثاني؛ مع 20 بزنس كانت تاخذ نص دقيقة): الترتيب النهائي نفسه
        f_main = ex.submit(_paged, call, "/me/adaccounts", {"fields": af}, tok)
        f_pages = ex.submit(_paged, call, "/me/accounts", {"fields": "id,name,instagram_business_account{id},connected_instagram_account{id}"}, tok, 100)
        bids = [str(b.get("id") or "") for b in _paged(call, "/me/businesses", {"fields": "id"}, tok, cap=50)]
        futs = [ex.submit(_paged, call, "/%s/%s" % (bid, kind), {"fields": af}, tok) for bid in bids if re.fullmatch(r"[0-9]{5,25}", bid) for kind in ("owned_ad_accounts", "client_ad_accounts")]
        rows = f_main.result()
        for f in futs: rows += f.result()
        page_rows = f_pages.result()
    for a in rows:
        i = str(a.get("id") or "")
        if re.fullmatch(r"act_[0-9]{5,25}", i) and i not in seen:
            seen[i] = {"id": i, "name": str(a.get("name") or "")[:80], "cur": str(a.get("currency") or "").upper()[:3], "status": str(a.get("account_status") or "")}
    pages = []
    for p in page_rows:
        pid = str(p.get("id") or "")
        if re.fullmatch(r"[0-9]{5,25}", pid): pages.append({"id": pid, "name": str(p.get("name") or "")[:80], "ig": _ig_id(p)})
    return list(seen.values()), pages


def pick_currency(deps, tid, cur, counts, commit=True):
    """زبون تجربة (features.trial) بدون أي حساب مربوط (حسابات فيسبوك لا تُحسب: عملتها مستقلة): عملة الزبون (placeholder) تتحدد من أول ربط = العملة الأكثر (USD/IQD). غير هيك ما نغيّر شي."""
    try: row = deps.psql("SELECT coalesce((features->>'trial')::boolean, false) AND NOT EXISTS (SELECT 1 FROM core.ad_accounts a WHERE a.tenant_id = :'tid'::uuid AND a.unlinked_at IS NULL AND a.platform::text <> 'meta') FROM core.tenants WHERE tenant_id = :'tid'::uuid;", {"tid": tid}).strip()
    except Exception: return cur
    if row.splitlines()[:1] != ["t"]: return cur
    best = sorted(((counts.get(c, 0), c == cur, c) for c in ("IQD", "USD")), reverse=True)[0]
    if best[0] == 0: return cur
    if best[2] != cur and commit: deps.psql("UPDATE core.tenants SET currency = :'c' WHERE tenant_id = :'tid'::uuid AND coalesce((features->>'trial')::boolean, false);", {"c": best[2], "tid": tid})
    return best[2]


class Live:
    """الاعتماد على أدوات الربط الحالية (نفس الدوال اللي تستعملها أنت يدوياً)."""
    def __init__(self):
        import importlib.util
        def load(name, f):
            spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "ops", f)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
        self.lt = load("lt", "link-tiktok-agency.py"); self.lw = load("lw", "link-web.py"); self.at = self.lw.at; self.db = self.lw.DB
        if not hasattr(self.lt, "do_link"): raise SystemExit("link-tiktok-agency.py has no do_link (unexpected version)")

    def psql(self, sql, v=None): return self.at.psql(self.db, sql, v or {}, tx=False)

    def kick_readiness(self, out=print):
        """بعد ربط ناجح: نشغّل فحص الجاهزية فوراً (بالخلفية، مرة كل دقيقة كحد أقصى) بدل انتظار الفحص الدوري، حتى يقدر العميل يرفع خلال دقائق. فشلها ما يأثر على الربط."""
        import subprocess
        script = os.path.join(ROOT, "deploy", "run-readiness.sh"); lock = os.environ.get("WEB_READINESS_LOCK", "/tmp/web-readiness.kick")
        if not os.path.exists(script): out("readiness kick skipped: no script"); return False
        try:
            if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 60:
                wait = max(5, int(60 - (time.time() - os.path.getmtime(lock))) + 3)
                if getattr(self, "_kick_timer", None) is None:      # ربط ثاني خلال فترة الانتظار: نؤجّل فحصاً واحداً بعدها بدل ما ينتظر الفحص الدوري (ساعة)
                    import threading
                    def later():
                        self._kick_timer = None
                        self.kick_readiness(out)
                    t = threading.Timer(wait, later); t.daemon = True; self._kick_timer = t; t.start()
                    out("readiness kick deferred %ds" % wait)
                else: out("readiness kick skipped: cooldown (deferred already)")
                return False
            open(lock, "w").write(str(int(time.time())))
            subprocess.Popen(["bash", script], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); out("readiness kick started"); return True
        except Exception as e: out("readiness kick failed: %s" % type(e).__name__); return False

    def do_link(self, slug, tid, token, chosen, info):
        import contextlib, io
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf): self.lt.do_link(self.db, slug, tid, token, chosen, info)
        except SystemExit as e: raise Stop("فشل حفظ الربط (%s). ما انربط شي." % scrub(str(e) or buf.getvalue(), token)[:120])
        except Exception as e: raise Stop("فشل حفظ الربط (%s). ما انربط شي." % type(e).__name__)


    def refresh_tiktok(self, tid, refs, token):
        """v112: نسخة توكن جديدة بنفس مرجع الخزنة لكل اتصال (الحسابات ما تتغير) + الاتصال المنتهي يرجع active. الفشل = Stop بلا تغيير حالة."""
        try:
            self.at.vault([{"tenant_id": tid, "kind": "tiktok_token", "secret_ref": ref, "value": token} for _cid, ref in refs])
            for cid, _ref in refs:
                self.at.psql(self.db, "UPDATE core.platform_connections SET status = 'active', last_verified_at = now(), alerted_at = NULL WHERE connection_id::text = :'cid' AND tenant_id = :'tid' AND status = 'expired'", {"cid": cid, "tid": tid}, tx=False)
        except Exception as e: raise Stop("فشل حفظ التوكن الجديد (%s). ما تغيّر شي." % type(e).__name__)

    def save_snap(self, slug, tid, tok, chosen, uid):
        """نفس تسلسل ops/link-snapchat-web.py: توكن بالخزنة (kind snap_oauth) ثم اتصال oauth_user + الحسابات + features.snapchat=true بـtransaction واحدة."""
        ref = "snap-" + os.urandom(12).hex()
        try: self.at.vault([{"tenant_id": tid, "kind": "snap_oauth", "secret_ref": ref, "value": json.dumps(tok)}])
        except Exception as e: raise Stop("فشل حفظ التوكن بالخزنة (%s). ما انربط شي." % type(e).__name__)
        vars_ = {"tid": tid, "user": "snap_" + uid[:60], "ref": ref}
        stmts = ["BEGIN;", "INSERT INTO core.platform_connections (tenant_id, platform, auth_mode, external_user_id, secret_ref) VALUES (:'tid', 'snapchat', 'oauth_user', :'user', :'ref') "
                 "ON CONFLICT (tenant_id, platform, external_user_id) DO UPDATE SET secret_ref = EXCLUDED.secret_ref, status = 'active';"]
        for i, a in enumerate(chosen):
            vars_.update({"acct%d" % i: a["id"], "aname%d" % i: a["name"] or ("Snap " + a["id"][:8]), "cur%d" % i: a["cur"] if re.fullmatch(r"[A-Z]{3}", a["cur"]) else ""})
            stmts.append("INSERT INTO core.ad_accounts (tenant_id, platform, external_id, name, connection_id, currency) SELECT :'tid', 'snapchat', :'acct%d', :'aname%d', connection_id, nullif(:'cur%d','')::char(3) "
                         "FROM core.platform_connections WHERE secret_ref = :'ref' ON CONFLICT (tenant_id, platform, external_id) DO UPDATE SET connection_id = EXCLUDED.connection_id, name = EXCLUDED.name, currency = EXCLUDED.currency, enabled = true, unlinked_at = NULL;" % (i, i, i))
        stmts += ["UPDATE core.tenants SET features = features || '{\"snapchat\": true}'::jsonb WHERE tenant_id = :'tid';", "COMMIT;"]
        try: self.at.psql(self.db, "\n".join(stmts), vars_, tx=False)
        except Exception as e: raise Stop("فشل تسجيل الربط بالقاعدة (%s). التوكن انحفظ بالخزنة بدون استعمال." % type(e).__name__)


    def save_meta(self, slug, tid, tok, uid, chosen, pages):
        """نفس تسلسل ops/link-meta-web.py: توكن بالخزنة (kind meta_user_token) + اتصال + الحسابات + الصفحات + features.meta=true بـtransaction واحدة."""
        ref = "meta-" + os.urandom(12).hex()
        try: self.at.vault([{"tenant_id": tid, "kind": "meta_user_token", "secret_ref": ref, "value": tok}])
        except Exception as e: raise Stop("فشل حفظ التوكن بالخزنة (%s). ما انربط شي." % type(e).__name__)
        vars_ = {"tid": tid, "user": "fb_" + uid[:60], "ref": ref}
        stmts = ["BEGIN;", "INSERT INTO core.platform_connections (tenant_id, platform, auth_mode, external_user_id, secret_ref) VALUES (:'tid', 'meta', 'system_user', :'user', :'ref') "
                 "ON CONFLICT (tenant_id, platform, external_user_id) DO UPDATE SET secret_ref = EXCLUDED.secret_ref, status = 'active';"]
        for i, a in enumerate(chosen):
            vars_.update({"acct%d" % i: a["id"], "aname%d" % i: a["name"] or a["id"], "cur%d" % i: a["cur"]})
            stmts.append("INSERT INTO core.ad_accounts (tenant_id, platform, external_id, name, connection_id, currency) SELECT :'tid', 'meta', :'acct%d', :'aname%d', connection_id, :'cur%d'::char(3) "
                         "FROM core.platform_connections WHERE secret_ref = :'ref' ON CONFLICT (tenant_id, platform, external_id) DO UPDATE SET connection_id = EXCLUDED.connection_id, name = EXCLUDED.name, currency = EXCLUDED.currency, enabled = true, unlinked_at = NULL;" % (i, i, i))
        for i, p in enumerate(pages):
            vars_.update({"pg%d" % i: p["id"], "pgn%d" % i: p["name"] or p["id"], "ig%d" % i: p["ig"]})
            stmts.append("INSERT INTO core.pages (tenant_id, page_id, name, connection_id, ig_business_id) SELECT :'tid', :'pg%d', :'pgn%d', connection_id, nullif(:'ig%d', '') FROM core.platform_connections WHERE secret_ref = :'ref' "
                         "ON CONFLICT (tenant_id, page_id) DO UPDATE SET connection_id = EXCLUDED.connection_id, name = EXCLUDED.name, ig_business_id = EXCLUDED.ig_business_id, unlinked_at = NULL;" % (i, i, i))
            stmts.append("INSERT INTO web.page_ig (tenant_id, page_id, ig) VALUES (:'tid', :'pg%d', nullif(:'ig%d', '') IS NOT NULL) ON CONFLICT (tenant_id, page_id) DO UPDATE SET ig = EXCLUDED.ig, updated_at = now();" % (i, i))      # v53: علم إنستغرام لقائمة الرفع
        stmts += ["UPDATE core.tenants SET features = features || '{\"meta\": true}'::jsonb WHERE tenant_id = :'tid';", "COMMIT;"]
        try: self.at.psql(self.db, "\n".join(stmts), vars_, tx=False)
        except Exception as e: raise Stop("فشل تسجيل الربط بالقاعدة (%s). التوكن انحفظ بالخزنة بدون استعمال." % type(e).__name__)


def load_cfg(env=None):
    d = {}
    if os.path.exists(ENV_FILE):
        for l in open(ENV_FILE, encoding="utf-8").read().splitlines():
            if "=" in l and not l.startswith("#"): k, v = l.split("=", 1); d[k] = v
    d.update({k: v for k, v in (env or {}).items() if v})
    if not re.fullmatch(r"[0-9]{5,25}", d.get("TIKTOK_APP_ID", "")) or len(d.get("TIKTOK_APP_SECRET", "")) < 8: raise SystemExit("linker.env needs TIKTOK_APP_ID and TIKTOK_APP_SECRET")
    return d


LINK_FAIL_RECENT_SQL = "SELECT count(*) FROM web.link_requests WHERE tenant_id = :'tid'::uuid AND status = 'failed' AND updated_at > now() - interval '2 hours';"
LINK_FAIL_ALERT_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', "
                       ":'body' || coalesce((SELECT ' — ' || coalesce(w.tenant_name, '') || ' · ' || coalesce(w.email, '') FROM web.users w WHERE w.tenant_id = :'tid'::uuid LIMIT 1), ''), "
                       "'{\"kind\": \"alert\"}'::jsonb FROM web.users u WHERE u.tenant_slug = :'slug' AND u.status = 'active' AND web.chat_enabled(u.user_id);")


def alert_link_failed(deps, tid, msg, out=print, platform="تيك توك"):
    """v82: عميل جديد فشل ربطه ← تنبيه المالك بالموقع (مرة وحدة لكل عميل كل ساعتين، حتى ما يضيع عميل بصمت وما يتكرر الإزعاج)."""
    try:
        n = int((deps.psql(LINK_FAIL_RECENT_SQL, {"tid": tid}).strip().splitlines() or ["0"])[0] or 0)
        if n > 1: return
        deps.psql(LINK_FAIL_ALERT_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "tid": tid, "body": "⚠️ فشل ربط %s لعميل: %s" % (platform, str(msg)[:180])})
    except Exception as e: out("link alert failed: %s" % type(e).__name__)


PLATFORMS = ("tiktok", "meta", "snapchat")
# v91: عميل الموقع يُجهَّز بـfeatures.tiktok=true؛ لو ربط فيسبوك/سناب فقط يفشل R05 («no tiktok ad account linked») ويعلق TESTING. بعد كل ربط ناجح: المنصة اللي ما عندها أي حساب مربوط تُطفّأ (false) والمنصة المربوطة الحين تُفعّل (true)؛ لعملاء الموقع فقط (web_only)، ولا نرفع منصة ثانية لها حسابات (حتى ما نلغي تعطيلاً يدوياً مقصوداً). ما نلمس الجاهزية ولا guard_ready.
SYNC_PLATFORMS_SQL = ("UPDATE core.tenants t SET features = coalesce(t.features, '{}'::jsonb) "
                      "|| (SELECT coalesce(jsonb_object_agg(p, false), '{}'::jsonb) FROM unnest(ARRAY['tiktok','meta','snapchat']) AS p "
                      "WHERE NOT EXISTS (SELECT 1 FROM core.ad_accounts a WHERE a.tenant_id = t.tenant_id AND a.platform::text = p AND a.unlinked_at IS NULL)) "
                      "|| CASE WHEN :'plat' IN ('tiktok', 'meta', 'snapchat') THEN jsonb_build_object(:'plat'::text, true) ELSE '{}'::jsonb END "
                      "WHERE t.tenant_id = :'tid'::uuid AND coalesce((t.features->>'web_only')::boolean, false);")


def sync_platforms(deps, tid, platform, out=print):
    """v91: يضبط features المنصات بعد ربط ناجح (انظر SYNC_PLATFORMS_SQL). أي فشل = تجاهل (ما يكسر الربط)."""
    if not (tid and UUID_RE.fullmatch(str(tid))): return False
    try: deps.psql(SYNC_PLATFORMS_SQL, {"tid": str(tid), "plat": str(platform or "") if str(platform or "") in PLATFORMS else ""}); return True
    except Exception as e: out("platform sync error: %s" % type(e).__name__); return False


def kick(deps, out=print, tid=None, platform=None):
    """تشغيل فحص الجاهزية بعد الربط (إن وُجدت الدالة بالـdeps). أي فشل = تجاهل. v91: قبل الفحص نزامن features المنصات (لو معروف tid)."""
    if tid: sync_platforms(deps, tid, platform, out)
    f = getattr(deps, "kick_readiness", None)
    if f:
        try: f(out)
        except Exception as e: out("readiness kick error: %s" % type(e).__name__)


REFRESH_MAP_SQL = ("SELECT a.external_id || '|' || c.connection_id::text || '|' || c.secret_ref || '|' || c.status::text FROM core.ad_accounts a JOIN core.platform_connections c ON c.connection_id = a.connection_id "
                   "WHERE a.tenant_id = :'tid'::uuid AND a.platform::text = 'tiktok' AND a.unlinked_at IS NULL AND a.enabled AND c.platform::text = 'tiktok' AND c.status IN ('active', 'expired') ORDER BY a.external_id;")


def done_quiet(done):
    """v153: refresh_existing ينادي done() بنهايته؛ للوكيل نبي رسالة وحدة بعد إعادة التخصيص، فنبلع النداء الأول."""
    return lambda *a, **k: None


def refresh_existing(deps, tid, slug, token, granted, info_fn, out, done):
    """v112: العميل فوّض نفس وكالته من جديد (حساباته مربوطة أصلاً) = تجديد توكن اتصاله، مو رفض. شروط الأمان (نفس p218): كل الحسابات المفعّلة بالاتصالات المتأثرة لازم يغطيها التفويض
    الجديد وينقرأ بالتوكن الجديد، وإلا نرفض بلا أي كتابة (التوكن الجديد ما يضيّق صلاحية حسابات كانت شغّالة). بعد النجاح: نسخة توكن جديدة بنفس مرجع الخزنة + الاتصال active + تيك توك مفعّل."""
    rows = [l.split("|") for l in deps.psql(REFRESH_MAP_SQL, {"tid": tid}).splitlines() if l.count("|") >= 3]
    if not rows: raise Stop("ما لقيت اتصال تيك توك مربوط لتجديده. حاول من جديد أو راسل الدعم.")
    gset = set(granted); touched = {r[1] for r in rows if r[0] in gset}
    accts = sorted({r[0] for r in rows if r[1] in touched})
    missing = [a for a in accts if a not in gset]
    if missing: raise Stop("التفويض الجديد ما يشمل %d من حساباتك المربوطة. أعد التفويض واختر كل حساباتك (مثل المرة الأولى)؛ ما غيّرت شي." % len(missing))
    info = info_fn(token, accts); unreadable = [a for a in accts if a not in info]
    if unreadable: raise Stop("التوكن الجديد ما يقدر يقرأ %d من حساباتك. فعّل كل الصلاحيات بالتفويض وأعد المحاولة؛ ما غيّرت شي." % len(unreadable))
    refs = sorted({(r[1], r[2]) for r in rows if r[1] in touched})
    deps.refresh_tiktok(tid, refs, token)
    res = {"refreshed": len(accts), "connections": len(refs), "renewed": True}
    done("done", "تم تجديد ربط تيك توك لـ%d حساب (نفس الحسابات، بلا حسابات جديدة). جاري تجهيز حسابك تلقائياً: يصير جاهزاً للرفع خلال دقائق (حدّث اللوحة)." % len(accts), res)
    out("renewed tiktok slug=%s accounts=%d connections=%d" % (slug, len(accts), len(refs)))
    return True



def add_new_agency_accounts(deps, rs, tid, slug, token, granted, info_fn, out):
    """v161: تجديد تفويض وكالة وكيل: الحسابات الممنوحة اللي ما انربطت بأي مكان (USD/IQD، قابلة للقراءة) تنربط وتنخصّص لنفس الوكيل بنفس اسم الوكالة، ضمن حد الغرفة. ما يمسّ حسابات مربوطة عند أحد. يرجّع عدد المضاف."""
    taken = set(deps.psql("SELECT external_id FROM core.ad_accounts WHERE platform = 'tiktok' AND unlinked_at IS NULL;").split())
    cand = sorted(a for a in granted if a not in taken)
    if not cand: return 0
    info = info_fn(token, cand)
    chosen = [a for a in cand if a in info and info[a][1] in ("USD", "IQD")]
    try: room = int(deps.psql(RS_ROOM_SQL, {"uid": rs["uid"], "rs": rs["id"], "ag": rs["ag"]}).strip().splitlines()[0].split("|")[0])
    except Exception: return 0
    chosen = chosen[:max(room, 0)]
    if not chosen: return 0
    deps.do_link(slug, tid, token, chosen, info)
    try: deps.psql(RS_ASSIGN_SQL, {"uid": rs["uid"], "rs": rs["id"], "ag": rs["ag"], "accs": ",".join(chosen), "only": "false"})
    except Exception as e: raise Stop("انربطت الحسابات الجديدة لكن ما انخصّصت لموقعك (%s). راسل الإدارة." % type(e).__name__)
    out("renew-added slug=%s accounts=%d" % (slug, len(chosen)))
    return len(chosen)


def process_one(deps, cfg, out=print, exch=exchange, info_fn=account_info, snap_ex=snap_exchange, snap_list=snap_accounts, meta_ex=meta_exchange, meta_list=meta_assets):
    """يعالج طلباً واحداً. يرجّع True لو كان فيه طلب (حتى لو فشل)، False لو ما كو شي."""
    raw = deps.psql(CLAIM_SQL).strip()
    if not raw: return False
    row = raw.splitlines()[0]   # psql قد يضيف سطر «UPDATE 1» بعد الصف
    parts = row.split("|")
    if len(parts) < 5: out("claim: bad row shape"); return True
    rid, tid, code, slug, cur = parts[0], parts[1], parts[2], parts[3], parts[4]
    platform = parts[5] if len(parts) > 5 else "tiktok"
    rs_id = parts[6] if len(parts) > 8 and UUID_RE.fullmatch(parts[6]) else ""; rs_agency = parts[7] if rs_id else ""; rs_owner = parts[8] if rs_id else ""      # v153: طلب وكيل (ربط وكالة)
    def done(status, msg, res=None):
        deps.psql(FINISH_SQL, {"st": status, "msg": msg, "res": json.dumps(res or {}, ensure_ascii=False), "rid": rid})
        if status == "done": kick(deps, out, tid, platform)
    if platform == "snapchat": return process_snap(deps, cfg, rid, tid, code, slug, cur, out, done, snap_ex, snap_list)
    if platform == "meta": return process_meta(deps, cfg, rid, tid, code, slug, cur, out, done, meta_ex, meta_list)
    if platform != "tiktok":
        done("failed", "ربط هذي المنصة من الموقع لسا غير مفعّل بالعامل. ما انربط شي."); out("failed req=%s: platform %s unsupported" % (rid[:8], platform[:12])); return True
    token = None
    try:
        if not (UUID_RE.fullmatch(rid) and UUID_RE.fullmatch(tid) and SLUG_RE.fullmatch(slug) and CODE_RE.fullmatch(code)): raise Stop("طلب غير صالح.")
        already = deps.psql("SELECT count(*) FROM core.ad_accounts WHERE tenant_id = :'tid'::uuid AND platform = 'tiktok' AND unlinked_at IS NULL;", {"tid": tid}).strip()
        token, granted = exch(cfg["TIKTOK_APP_ID"], cfg["TIKTOK_APP_SECRET"], code)
        if not granted: raise Stop(NO_ACCOUNTS_MSG)
        rs = {"id": rs_id, "ag": rs_agency, "uid": rs_owner} if rs_id and platform == "tiktok" else None
        if rs and not UUID_RE.fullmatch(rs["uid"]): raise Stop("طلب غير صالح.")
        if already != "0":      # v102: ربط وكالة إضافية مسموح؛ إذا التفويض يشمل حسابات مربوطة عنده أصلاً = نفس الوكالة/إعادة تفويض (تبطل التوكن القديم) فنرفض بلا كتابة
            mine = set(deps.psql("SELECT a.external_id FROM core.ad_accounts a WHERE a.tenant_id = :'tid'::uuid AND a.platform = 'tiktok' AND a.unlinked_at IS NULL;", {"tid": tid}).split())
            if mine & set(granted):
                if rs:      # v153: وكيل يعيد تفويض وكالة: مسموح فقط لو الحسابات المتقاطعة أصلها هذا الوكيل (ما يجدّد اتصال المالك/غيره بتوكنه)
                    own = set(deps.psql(RS_LINKED_SQL, {"uid": rs["uid"], "rs": rs["id"]}).split())
                    other = set(deps.psql(RS_OTHER_SQL, {"uid": rs["uid"], "rs": rs["id"]}).split())      # v171: المرفوض فقط لو الحساب عند وكيل ثاني؛ المربوط عند المالك/الإدارة بلا وكيل = مسموح ويستلمه هذا الوكيل
                    taken_from = (mine & set(granted)) & other      # v172: عند وكيل ثاني لنفس المالك = تنتقل للوكيل الجديد (بقرار المالك) بعد ما التجديد ينجح
                    refresh_existing(deps, tid, slug, token, granted, info_fn, out, done_quiet(done))
                    if taken_from: deps.psql(RS_TAKE_SQL, {"uid": rs["uid"], "rs": rs["id"], "accs": ",".join(sorted(taken_from))}); out("take slug=%s accounts=%d" % (slug, len(taken_from)))
                    back = deps.psql(RS_ASSIGN_SQL, {"uid": rs["uid"], "rs": rs["id"], "ag": rs["ag"], "accs": ",".join(sorted(granted)), "only": "true" if (mine & set(granted)) <= own else "false"}).strip().splitlines()[:1]
                    added = add_new_agency_accounts(deps, rs, tid, slug, token, granted, info_fn, out)      # v161: الحسابات الجديدة بالوكالة (اللي ما انربطت قبل) تنضاف بنفس التفويض
                    done("done", "تم تجديد ربط الوكالة. رجّعنا %s حساب لموقعك%s. جاري تجهيز الحساب تلقائياً." % (back[0] if back else "0", (" وضفنا %d حساب جديد" % added) if added else ""), {"renewed": True, "added": added}); return True
                return refresh_existing(deps, tid, slug, token, granted, info_fn, out, done)      # v112: نفس الوكالة = تجديد توكن الاتصال الموجود (بدل الرفض/الفسخ اللي يكسر الربط)
        info = info_fn(token, granted)
        readable = [a for a in granted if a in info]
        taken = set(deps.psql("SELECT external_id FROM core.ad_accounts WHERE platform = 'tiktok' AND unlinked_at IS NULL;").split())
        skipped_taken = [a for a in readable if a in taken]
        if skipped_taken: out("taken slug=%s ids=%s" % (slug, ",".join(skipped_taken[:60])))      # للمالك فقط (سجل الخدمة): أرقام الحسابات المرفوضة لأنها عند عميل ثاني؛ ما تنعرض للعميل
        cand = [a for a in readable if a not in taken]
        skipped_over = []
        if rs:      # v153: وكيل: USD وIQD معاً (بدون فلتر عملة الزبون)، وحد الوكالة (حسابات/عدد وكالات) من القاعدة
            cur = ""
            chosen = sorted(a for a in cand if info[a][1] in ("USD", "IQD"))
            room_row = deps.psql(RS_ROOM_SQL, {"uid": rs["uid"], "rs": rs["id"], "ag": rs["ag"]}).strip().splitlines()[:1]
            try: room, n_ag, max_ag = [int(x) for x in room_row[0].split("|")]
            except Exception: raise Stop("الوكيل غير فعّال أو الطلب غير صالح.")
            if n_ag >= max_ag: raise Stop("وصلت أقصى عدد وكالات (%d). شيل وكالة قبل لا تضيف جديدة." % max_ag)
            if room <= 0: raise Stop("هذي الوكالة وصلت أقصى عدد حسابات.")
            skipped_over = chosen[room:]; chosen = chosen[:room]
        else:
            cur = pick_currency(deps, tid, cur, __import__("collections").Counter(info[a][1] for a in cand))
            chosen = [a for a in cand if info[a][1] == cur] if cur else []
        skipped_cur = [a for a in cand if a not in chosen and a not in skipped_over]
        if not chosen:
            why = []
            if len(readable) < len(granted): why.append("%d حساب ما قدرنا نقرأه (فعّل كل الصلاحيات)" % (len(granted) - len(readable)))
            if skipped_taken: why.append("%d حساب مربوط بحساب ثاني (اطلب من الدعم)" % len(skipped_taken))
            if skipped_cur: why.append("%d حساب عملته غير %s (اربط حساباً بنفس العملة)" % (len(skipped_cur), cur) if cur else "%d حساب عملته غير الدولار/الدينار" % len(skipped_cur))
            raise Stop("ما انربط ولا حساب (%s)." % "، ".join(why or ["لا حسابات صالحة"]))
        deps.do_link(slug, tid, token, chosen, info)
        if rs:
            try: deps.psql(RS_ASSIGN_SQL, {"uid": rs["uid"], "rs": rs["id"], "ag": rs["ag"], "accs": ",".join(chosen), "only": "false"})
            except Exception as e: raise Stop("انربطت الحسابات لكن ما انخصّصت لموقعك (%s). راسل الإدارة وانطيهم رقم المرجع %s." % (type(e).__name__, rid[:8]))
        res = {"linked": [{"id": a, "name": info[a][0], "currency": info[a][1]} for a in chosen], "skipped_taken": len(skipped_taken), "skipped_currency": len(skipped_cur), "skipped_unreadable": len(granted) - len(readable), "skipped_over": len(skipped_over)}
        note = "انربط %d حساب." % len(chosen) + (" (تخطّيت %d لأنها مربوطة بحساب ثاني)" % len(skipped_taken) if skipped_taken else "") + (" (تخطّيت %d لاختلاف العملة)" % len(skipped_cur) if skipped_cur else "") + (" (تخطّيت %d فوق حد الوكالة)" % len(skipped_over) if skipped_over else "")
        done("done", note + " جاري تجهيز حسابك تلقائياً: يصير جاهزاً للرفع خلال دقائق (حدّث اللوحة).", res)
        out("linked req=%s tenant=%s accounts=%d" % (rid[:8], slug, len(chosen)))
    except Stop as e:
        m = scrub(e, token, code, cfg.get("TIKTOK_APP_SECRET")); done("failed", m); out("failed req=%s: %s" % (rid[:8], m)); alert_link_failed(deps, tid, m, out)
    except Exception as e:
        done("failed", "خطأ غير متوقع (%s)، ما انربط شي. حاول من جديد بعد شوي؛ إذا تكرر دز رقم المرجع %s للدعم." % (type(e).__name__, rid[:8])); out("error req=%s: %s" % (rid[:8], type(e).__name__)); alert_link_failed(deps, tid, "خطأ غير متوقع (%s)" % type(e).__name__, out)
    return True


def process_snap(deps, cfg, rid, tid, code, slug, cur, out, done, ex, lst):
    tok = None
    try:
        if not (UUID_RE.fullmatch(rid) and UUID_RE.fullmatch(tid) and SLUG_RE.fullmatch(slug) and CODE_RE.fullmatch(code)): raise Stop("طلب غير صالح.")
        if not (cfg.get("SNAP_CLIENT_ID") and cfg.get("SNAP_CLIENT_SECRET") and cfg.get("SNAP_REDIRECT")): raise Stop("ربط سناب شات غير مفعّل بالعامل بعد.")
        tok = ex(cfg, code)
        uid, accts = lst(tok["a"])
        if not accts: raise Stop("ما لقينا أي حساب إعلاني بحساب سناب هذا. لازم تكون Organization Admin والحسابات تابعة للمنظمة.")
        taken = set(deps.psql("SELECT external_id FROM core.ad_accounts WHERE platform = 'snapchat' AND unlinked_at IS NULL AND tenant_id <> :'tid'::uuid;", {"tid": tid}).split())
        ok_cur = [a for a in accts if a["cur"] in ("USD", "IQD")]
        cand = [a for a in ok_cur if a["id"] not in taken]
        cur = pick_currency(deps, tid, cur, __import__("collections").Counter(a["cur"] for a in cand))
        chosen = [a for a in cand if a["cur"] == cur] if cur else []
        skipped_taken = len([a for a in ok_cur if a["id"] in taken]); skipped_cur = len(cand) - len(chosen); unsupported = len(accts) - len(ok_cur)
        if not chosen:
            why = []
            if skipped_taken: why.append("%d حساب مربوط بحساب ثاني" % skipped_taken)
            if skipped_cur: why.append("%d حساب عملته غير %s" % (skipped_cur, cur or "المطلوبة"))
            if unsupported: why.append("%d حساب بعملة غير مدعومة" % unsupported)
            raise Stop("ما انربط ولا حساب (%s)." % "، ".join(why or ["لا حسابات صالحة"]))
        deps.save_snap(slug, tid, tok, chosen, uid)
        res = {"linked": [{"id": a["id"], "name": a["name"], "currency": a["cur"]} for a in chosen], "skipped_taken": skipped_taken, "skipped_currency": skipped_cur, "skipped_unsupported": unsupported}
        note = "انربط %d حساب سناب." % len(chosen) + (" (تخطّيت %d لأنها مربوطة بحساب ثاني)" % skipped_taken if skipped_taken else "") + (" (تخطّيت %d لاختلاف العملة)" % skipped_cur if skipped_cur else "")
        done("done", note + " جاري تجهيز حسابك تلقائياً: يصير جاهزاً للرفع خلال دقائق (حدّث اللوحة).", res); out("linked snap req=%s tenant=%s accounts=%d" % (rid[:8], slug, len(chosen)))
    except Stop as e:
        m = scrub(e, (tok or {}).get("a"), (tok or {}).get("r"), code, cfg.get("SNAP_CLIENT_SECRET")); done("failed", m); out("failed snap req=%s: %s" % (rid[:8], m))
    except Exception as e:
        done("failed", "خطأ غير متوقع، ما انربط شي. حاول من جديد."); out("error snap req=%s: %s" % (rid[:8], type(e).__name__))
    return True


def process_meta(deps, cfg, rid, tid, code, slug, cur, out, done, ex, lst):
    tok = None
    try:
        if not (UUID_RE.fullmatch(rid) and UUID_RE.fullmatch(tid) and SLUG_RE.fullmatch(slug) and CODE_RE.fullmatch(code)): raise Stop("طلب غير صالح.")
        if not (cfg.get("META_APP_ID") and cfg.get("META_APP_SECRET") and cfg.get("META_REDIRECT")): raise Stop("ربط فيسبوك غير مفعّل بالعامل بعد.")
        tok, uid, exp, scopes = ex(cfg, code)
        accts, pages = lst(tok)
        if not accts: raise Stop("ما لقينا أي حساب إعلاني بحساب فيسبوك هذا. ارجع وبالموافقة اختر الحسابات الإعلانية (وكل البزنس اللي تريده).")
        taken = set(deps.psql("SELECT external_id FROM core.ad_accounts WHERE platform = 'meta' AND unlinked_at IS NULL AND tenant_id <> :'tid'::uuid;", {"tid": tid}).split())
        ok_cur = [a for a in accts if a["cur"] in ("USD", "IQD")]
        active = [a for a in ok_cur if a["status"] == "1"]
        cand = [a for a in active if a["id"] not in taken]
        chosen = cand                                                  # فيسبوك: عملة الحساب نفسه (USD/IQD) تكفي، بدون مطابقة عملة الزبون ولا تغييرها (فيسبوك دولار غالباً وتيك توك دولار/دينار)
        sk_taken = len([a for a in active if a["id"] in taken]); sk_cur = 0; sk_inactive = len(ok_cur) - len(active); sk_unsup = len(accts) - len(ok_cur)
        if not chosen:
            why = []
            if sk_taken: why.append("%d حساب مربوط بحساب ثاني" % sk_taken)
            if sk_cur: why.append("%d حساب عملته غير %s" % (sk_cur, cur or "المطلوبة"))
            if sk_inactive: why.append("%d حساب غير نشط (غالباً الدفع/الفاتورة بميتا)" % sk_inactive)
            if sk_unsup: why.append("%d حساب بعملة غير مدعومة" % sk_unsup)
            hint = (" عملة حسابك بالموقع (%s) لازم تطابق عملة الحساب الإعلاني؛ للحسابات بعملة ثانية تواصل مع الدعم." % cur if sk_cur and cur else "") + (" الحساب غير النشط يحتاج تحديث طريقة الدفع بإدارة الأعمال بميتا." if sk_inactive else "") + (" سجّل بحساب فيسبوك ثاني أو اطلب من الدعم نقل الحساب." if sk_taken else "")
            raise Stop("ما انربط ولا حساب (%s).%s" % ("، ".join(why or ["لا حسابات صالحة"]), hint))
        deps.save_meta(slug, tid, tok, uid, chosen, pages)
        import datetime
        until = datetime.datetime.fromtimestamp(exp, datetime.timezone.utc).strftime("%Y-%m-%d") if exp else ""
        res = {"linked": [{"id": a["id"], "name": a["name"], "currency": a["cur"]} for a in chosen], "pages": len(pages), "expires": until, "skipped_taken": sk_taken, "skipped_currency": sk_cur, "skipped_inactive": sk_inactive, "skipped_unsupported": sk_unsup}
        note = "انربط %d حساب إعلاني و%d صفحة بفيسبوك." % (len(chosen), len(pages)) + (" (تخطّيت %d غير نشط)" % sk_inactive if sk_inactive else "") + (" (تخطّيت %d لأنها مربوطة بحساب ثاني)" % sk_taken if sk_taken else "") + (" (تخطّيت %d لاختلاف العملة)" % sk_cur if sk_cur else "")
        done("done", note + (" الربط يصلح لحد %s (جدّده قبلها بنفس الزر)." % until if until else "") + " جاري تجهيز حسابك تلقائياً: يصير جاهزاً للرفع خلال دقائق (حدّث اللوحة).", res)
        out("linked meta req=%s tenant=%s accounts=%d pages=%d" % (rid[:8], slug, len(chosen), len(pages)))
    except Stop as e:
        m = scrub(e, tok, code, cfg.get("META_APP_SECRET")); done("failed", m); out("failed meta req=%s: %s" % (rid[:8], m))
    except Exception as e:
        done("failed", "خطأ غير متوقع، ما انربط شي. حاول من جديد."); out("error meta req=%s: %s" % (rid[:8], type(e).__name__))
    return True


# ---------- ربط فيسبوك بالمشاركة (هجرة 93) ----------
# العميل يشارك حسابه الإعلاني/صفحته مع حساب فيسبوك الإدارة (مسؤول) ويكتب الأرقام بالموقع؛ نتحقق بتوكن الإدارة (FB_AGENCY_TOKEN بـlinker.env 600، ما ينكتب بالقاعدة ولا ينطبع)، المالك يوافق، ثم نربط بخزنة العميل نفسها.
SHARE_SWEEP_SQL = ("UPDATE web.fb_shares SET status = 'failed', message = 'انقطعت المعالجة. أرسل الطلب من جديد.', updated_at = now() WHERE status IN ('checking','linking') AND updated_at < now() - interval '5 minutes';\n"
                   "UPDATE web.fb_shares SET status = 'expired', message = 'انتهى الطلب بدون موافقة (أكثر من 7 أيام). أرسله من جديد.', updated_at = now() WHERE status IN ('pending','awaiting') AND created_at < now() - interval '7 days';")
_SHARE_ROW = ("RETURNING jsonb_build_object('share_id', s.share_id, 'tenant_id', s.tenant_id, 'account_id', s.account_id, 'page_ids', to_jsonb(s.page_ids), 'age_s', extract(epoch FROM now() - s.created_at)::bigint, 'invite', coalesce(s.result @> '{\"invite\": true}'::jsonb, false), 'alerted', coalesce(s.result @> '{\"alerted\": true}'::jsonb, false), "
              "'slug', (SELECT t.slug FROM core.tenants t WHERE t.tenant_id = s.tenant_id), 'currency', (SELECT coalesce(t.currency, '') FROM core.tenants t WHERE t.tenant_id = s.tenant_id), "
              "'name', (SELECT coalesce(t.display_name, t.slug) FROM core.tenants t WHERE t.tenant_id = s.tenant_id), "
              "'auto', coalesce((SELECT (t.features->>'fb_share_auto')::boolean FROM core.tenants t WHERE t.tenant_id = s.tenant_id), true))::text;")      # v38: موافقة تلقائية لكل العملاء (ما في موافقة إدارة)؛ تُطفّأ فقط بـfb_share_auto=false
SHARE_CLAIM_LINK_SQL = ("UPDATE web.fb_shares s SET status = 'linking', updated_at = now() WHERE s.share_id = (SELECT q.share_id FROM web.fb_shares q WHERE q.status = 'approved' ORDER BY q.updated_at LIMIT 1 FOR UPDATE SKIP LOCKED) " + _SHARE_ROW)
SHARE_CLAIM_CHECK_SQL = ("UPDATE web.fb_shares s SET status = 'checking', updated_at = now() WHERE s.share_id = (SELECT q.share_id FROM web.fb_shares q WHERE q.status = 'pending' OR (q.status = 'awaiting' AND q.result @> '{\"invite\": true}'::jsonb AND q.updated_at < now() - interval '2 minutes') "
                         "ORDER BY (q.status = 'pending') DESC, q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) " + _SHARE_ROW)      # v40: الطلب المنتظر قبول الدعوة يُعاد فحصه كل دقيقتين (حتى 24 ساعة) لين ينقبل
SHARE_FINISH_SQL = "UPDATE web.fb_shares SET status = :'st', message = :'msg', result = nullif(:'res', '')::jsonb, updated_at = now() WHERE share_id = :'sid'::uuid;"
SHARE_ALERT_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', '{\"kind\": \"alert\"}'::jsonb "
                   "FROM web.users u WHERE u.tenant_slug = :'slug' AND u.status = 'active' AND web.chat_enabled(u.user_id);")
ACCT_RE = re.compile(r"act_[0-9]{5,25}"); PAGE_RE = re.compile(r"[0-9]{5,25}")


def agency_creds(cfg, now=time.time):
    tok, uid = str(cfg.get("FB_AGENCY_TOKEN") or ""), str(cfg.get("FB_AGENCY_UID") or "")
    if len(tok) < 20 or not re.fullmatch(r"[0-9]{5,25}", uid): raise Stop("الربط بالمشاركة متوقف مؤقتاً عندنا. حاول بعد شوي.")
    try: exp = int(cfg.get("FB_AGENCY_EXPIRES") or 0)
    except ValueError: exp = 0
    if exp and exp < now(): raise Stop("الربط بفيسبوك متوقف مؤقتاً عندنا للتجديد (وصلنا إشعار). حاول بعد شوي.")
    return tok, uid


ACCT_TASKS = "['MANAGE','ADVERTISE','ANALYZE','DRAFT']"
PAGE_TASKS = "['MANAGE','CREATE_CONTENT','MODERATE','ADVERTISE','ANALYZE']"


def assign_agency_user(call, post, tok, acct, page_ids=()):
    """v131: الحساب/الصفحة مشاركين مع بزنس الوكالة كشريك، لكن ميتا ترفض إنشاء الحملات إلا لو شخص التوكن معيّن عليهم.
    نعيّنه تلقائياً بدل ما يسويها المالك يدوياً لكل عميل. best-effort: ما يفشّل الربط أبداً. يرجّع (حالة، ملاحظة): ok | skip | fail."""
    try:
        bids = [str(b.get("id") or "") for b in _paged(call, "/me/businesses", {"fields": "id"}, tok, cap=50)]
        bids = [b for b in bids if re.fullmatch(r"[0-9]{5,25}", b)]
        mine = {}
        for b in _paged(call, "/me/business_users", {"fields": "id,business"}, tok, cap=100):
            bz = str(((b.get("business") or {}) if isinstance(b.get("business"), dict) else {}).get("id") or "")
            if bz and re.fullmatch(r"[0-9]{5,25}", str(b.get("id") or "")): mine[bz] = str(b.get("id"))
        for bid in bids:
            if bid not in mine: continue
            rows = _paged(call, "/%s/client_ad_accounts" % bid, {"fields": "id"}, tok) + _paged(call, "/%s/owned_ad_accounts" % bid, {"fields": "id"}, tok)
            if acct not in {str(r.get("id") or "") for r in rows}: continue
            st, j = post("/%s/assigned_users" % acct, {"user": mine[bid], "tasks": ACCT_TASKS, "business": bid, "access_token": tok})
            if st != 200 or not (isinstance(j, dict) and j.get("success")): return "fail", "تعيين الوكالة على الحساب ما نجح (http %s)" % st
            bad = 0
            for pid in list(page_ids)[:5]:
                if not PAGE_RE.fullmatch(str(pid)): continue
                sp, jp = post("/%s/assigned_users" % pid, {"user": mine[bid], "tasks": PAGE_TASKS, "business": bid, "access_token": tok})
                if sp != 200 or not (isinstance(jp, dict) and jp.get("success")): bad += 1
            return "ok", ("تعيين الوكالة على الحساب تم" + ((" (الصفحات: %d ما تعيّنت)" % bad) if bad else " وعلى الصفحات"))
        return "skip", "الحساب مو ضمن شراكات الوكالة"
    except Exception as e:
        return "fail", "تعيين الوكالة تعذّر (%s)" % type(e).__name__


def share_check(deps, cfg, row, call=graph_get, now=time.time, post=graph_post):
    """يتحقق من الطلب بتوكن الإدارة: الحساب مقروء (يعني مشارك فعلاً)، نشط، عملته USD/IQD ومطابقة لعميلك، مو مربوط بعميل ثاني؛ والصفحات المقروءة فقط. يرجّع (حساب، صفحات، ملاحظات)."""
    tok, uid = agency_creds(cfg, now)
    acct = str(row.get("account_id") or ""); tid = str(row.get("tenant_id") or ""); cur_t = str(row.get("currency") or "")
    if not (ACCT_RE.fullmatch(acct) and UUID_RE.fullmatch(tid)): raise Stop("طلب غير صالح.")
    st, j = call("/" + acct, {"fields": "id,name,currency,account_status", "access_token": tok})
    if st != 200 or not isinstance(j, dict) or str(j.get("id") or "") not in (acct, acct[4:]):
        e = NotShared("ما لقيت هذا الحساب مشارك مع الإدارة. تأكد إنك شاركته (مسؤول) مع حساب الإدارة المكتوب أعلاه، وإن رقم الحساب صح، وانتظر دقيقة وجرّب من جديد."); er = (j or {}).get("error") if isinstance(j, dict) else None
        e.detail = "graph http=%s code=%s sub=%s msg=%s" % (st, (er or {}).get("code"), (er or {}).get("error_subcode"), scrub((er or {}).get("message") or "", tok)[:120]); raise e
    cur = str(j.get("currency") or "").upper()[:3]; name = scrub(j.get("name") or acct, tok)[:80]
    if cur not in ("USD", "IQD"): raise Stop("عملة هذا الحساب (%s) غير مدعومة (USD أو IQD فقط)." % (cur or "؟"))
    if str(j.get("account_status") or "") != "1": raise Stop("هذا الحساب الإعلاني غير نشط (غالباً الدفع/الفاتورة بميتا). عدّل طريقة الدفع بإدارة الأعمال وجرّب من جديد.")
    assign_note = ""
    if str(cfg.get("FB_AUTO_ASSIGN") or "1") != "0":      # v131: تعيين شخص الوكالة تلقائياً (يوقفه FB_AUTO_ASSIGN=0)
        ast, anote = assign_agency_user(call, post, tok, acct, [str(x) for x in (row.get("page_ids") or [])])
        assign_note = anote if ast == "fail" else ""
    try: lvl = int(cfg.get("META_PROBE") or 0)
    except ValueError: lvl = 0
    if lvl >= 2:      # v80b: مقروء لكن هل نقدر ننشئ؟ (validate_only). نقص صلاحية صريح = الطلب ينتظر (مو done) برسالة بالخطوات؛ بدون هالفحص ينجح الربط ويفشل الرفع بعدين. غير محسوم ما يمنع.
        ps, pd = meta_probe(acct, tok, post)
        if ps == "perm":
            e = NotShared("الحساب مشارك معنا لكن بصلاحية ناقصة. غيّرها لـ«إدارة الحملات (تحكم كامل)» من إعدادات الأعمال ← الشركاء ثم أرسل الطلب من جديد."); e.detail = "probe " + pd; e.perm = True; raise e
    taken = set(deps.psql("SELECT external_id FROM core.ad_accounts WHERE platform = 'meta' AND unlinked_at IS NULL AND tenant_id <> :'tid'::uuid;", {"tid": tid}).split())
    if acct in taken: raise Stop("هذا الحساب مربوط أصلاً بحساب ثاني. إذا هو حسابك تواصل مع الإدارة.")
    ptaken = set(deps.psql("SELECT page_id FROM core.pages WHERE unlinked_at IS NULL AND tenant_id <> :'tid'::uuid;", {"tid": tid}).split())
    pages, notes = [], ([assign_note] if assign_note else [])
    for pid in (row.get("page_ids") or [])[:5]:
        pid = str(pid)
        if not PAGE_RE.fullmatch(pid): continue
        if pid in ptaken: notes.append("الصفحة %s مربوطة بحساب ثاني" % pid[-6:]); continue
        sp, p = call("/" + pid, {"fields": "id,name,instagram_business_account{id},connected_instagram_account{id}", "access_token": tok})
        if sp != 200 or not isinstance(p, dict) or str(p.get("id") or "") != pid: notes.append("الصفحة %s ما انقرت (شاركها مع الإدارة كمسؤول)" % pid[-6:]); continue
        pages.append({"id": pid, "name": scrub(p.get("name") or pid, tok)[:80], "ig": _ig_id(p)})
    # v39: صفحات الحساب الإعلاني تنكتشف تلقائياً (promote_pages = الصفحات اللي تقدر تروّج منها هذا الحساب)، فالعميل يكتب رقم الحساب فقط. فشل الاكتشاف ما يفشّل الربط.
    try:
        sd, d = call("/" + acct + "/promote_pages", {"fields": "id,name,instagram_business_account{id},connected_instagram_account{id}", "limit": 25, "access_token": tok})
        have = {p["id"] for p in pages}
        for p in ((d or {}).get("data") or []) if sd == 200 and isinstance(d, dict) else []:
            pid = str((p or {}).get("id") or "")
            if len(pages) >= 5 or not PAGE_RE.fullmatch(pid) or pid in have: continue
            if pid in ptaken: notes.append("الصفحة %s مربوطة بحساب ثاني" % pid[-6:]); continue
            pages.append({"id": pid, "name": scrub((p or {}).get("name") or pid, tok)[:80], "ig": _ig_id(p or {})}); have.add(pid)
    except Exception: pass
    for pg in pages:      # v66: صفحة بدون إنستغرام مكتشف: محاولة احتياط (page_backed)
        if not pg.get("ig"): pg["ig"] = _ig_fallback(call, tok, pg["id"])
    return {"id": acct, "name": name, "cur": cur}, pages, notes, tok, uid


def process_share(deps, cfg, out=print, call=graph_get, now=time.time, post=graph_post):
    """يعالج طلب ربط بالمشاركة واحد: موافق عليه ← يربط، وإلا pending ← يتحقق وينتظر الموافقة (أو يوافق تلقائياً افتراضياً؛ يحتاج موافقتك فقط لو features.fb_share_auto=false). يرجّع True لو لقى شي."""
    deps.psql(SHARE_SWEEP_SQL)
    link = True; raw = deps.psql(SHARE_CLAIM_LINK_SQL).strip()
    if not raw: link = False; raw = deps.psql(SHARE_CLAIM_CHECK_SQL).strip()
    if not raw: return False
    try: row = json.loads(raw.splitlines()[0])
    except Exception: out("share claim parse failed"); return True
    sid = str(row.get("share_id") or "")
    if not UUID_RE.fullmatch(sid): out("bad share id"); return True
    tok = ""

    def fin(st, msg, res=None):
        deps.psql(SHARE_FINISH_SQL, {"st": st, "msg": msg[:400], "sid": sid, "res": json.dumps(res, ensure_ascii=False) if res is not None else ""})
        if st == "done": kick(deps, out, str(row.get("tenant_id") or ""), "meta")
    try:
        acct, pages, notes, tok, uid = share_check(deps, cfg, row, call, now, post)
        pend = {"account": acct, "pages": [{"id": p["id"], "name": p["name"]} for p in pages], "notes": notes}
        if not link:
            if row.get("auto"): fin("approved", "تم التحقق: %s (%s). موافقة تلقائية." % (acct["name"], acct["cur"]), pend); out("share %s checked auto" % sid[:8])
            else:
                fin("awaiting", "تم التحقق: الحساب «%s» (%s) وصلنا. بانتظار موافقة الإدارة (يتم عادةً خلال ساعات)." % (acct["name"], acct["cur"]), pend)
                try: deps.psql(SHARE_ALERT_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "body": "🔗 طلب ربط فيسبوك بالمشاركة من «%s»: حساب %s (%s)%s. للموافقة: python3 ops/web-portal.py fb-approve --id %s | للرفض: fb-reject --id %s" % (scrub(row.get("name") or row.get("slug"), tok)[:60], acct["name"], acct["cur"], (" + %d صفحة" % len(pages)) if pages else "", sid[:8], sid[:8])})
                except Exception as e: out("share alert failed: %s" % type(e).__name__)
                out("share %s checked, awaiting approval" % sid[:8])
            return True
        deps.save_meta(str(row["slug"]), str(row["tenant_id"]), tok, uid, [acct], pages)
        msg = "انربط الحساب «%s» (%s) و%d صفحة بفيسبوك. جاري تجهيز الحساب تلقائياً: يصير جاهزاً للرفع خلال دقائق." % (acct["name"], acct["cur"], len(pages)) + ((" (" + "، ".join(notes) + ")") if notes else "") + ("" if pages else " ما حددت صفحة: لازم صفحة حتى ترفع حملات فيسبوك.")
        fin("done", msg, {**pend, "linked_at": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}); out("share %s linked tenant=%s" % (sid[:8], str(row.get("slug"))))
    except NotShared as e:
        det = scrub(getattr(e, "detail", ""), tok, cfg.get("FB_AGENCY_TOKEN"))
        if link or int(row.get("age_s") or 0) > 24 * 3600:
            fin("expired" if not link else "failed", ("انتهى الانتظار (24 ساعة) بدون ما نقدر نقرا الحساب. تأكد إنك شاركته (مسؤول) مع حسابنا وأرسل الطلب من جديد." if not link else scrub(e, tok, cfg.get("FB_AGENCY_TOKEN")))); out("share %s not shared (%s) %s" % (sid[:8], "expired" if not link else "link", det)); return True
        fin("awaiting", (scrub(e, tok, cfg.get("FB_AGENCY_TOKEN")) + " نعيد الفحص تلقائياً كل دقيقتين.") if getattr(e, "perm", False) else "بانتظار مشاركتك الحساب معنا: الحساب لسا ما ظهر عندنا. افتح إعدادات الأعمال بفيسبوك ← المستخدمون ← الشركاء ← إضافة، اكتب رقم الشريك المكتوب بالصفحة، وشارك الحساب الإعلاني (والصفحة) بصلاحية تحكم كامل واحفظ. أول ما يظهر عندنا ينربط تلقائياً (نعيد الفحص كل دقيقتين).", {"invite": True, "alerted": bool(row.get("alerted")) or int(row.get("age_s") or 0) >= 600, "account": {"id": str(row.get("account_id") or ""), "name": "", "cur": ""}})
        out("share %s waiting for invite acceptance %s" % (sid[:8], det))
        if not row.get("alerted") and int(row.get("age_s") or 0) >= 600:      # تنبيه المالك مرة وحدة، بعد 10 دقايق انتظار (العميل غالباً يشارك الحين، ما نزعجك فوراً)
            try: deps.psql(SHARE_ALERT_SQL, {"slug": os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"), "body": "🔗 «%s» أرسل ربط فيسبوك (حساب %s) والحساب لسا ما ظهر عندنا. ما في دعوة تنقبل عندك: ميتا ما تطلب قبول، والعميل لازم يكمل المشاركة مع بزنسنا (رقم الشريك) بصلاحية تحكم كامل. أول ما تظهر ينربط لحاله؛ إذا طالت كلّمه بواتساب." % (scrub(row.get("name") or row.get("slug") or "عميل", tok)[:60], str(row.get("account_id") or ""))})
            except Exception as ex: out("share invite alert failed: %s" % type(ex).__name__)
    except Stop as e:
        m = scrub(e, tok, cfg.get("FB_AGENCY_TOKEN")); fin("failed", m); out("share %s failed: %s %s" % (sid[:8], m[:100], scrub(getattr(e, "detail", ""), tok, cfg.get("FB_AGENCY_TOKEN"))))
    except Exception as e:
        fin("failed", "خطأ غير متوقع (%s). ما انربط شي، حاول من جديد." % type(e).__name__); out("share %s error: %s" % (sid[:8], type(e).__name__))
    return True


FUNNEL_EVERY = 120
FUNNEL_SQL = ("""WITH b AS (SELECT w.user_id, w.tenant_id, coalesce(w.tenant_name, '') AS tname, w.email, coalesce(w.phone, '') AS phone, w.status, w.last_login_at, w.created_at,
  (SELECT count(*) FROM core.ad_accounts a WHERE a.tenant_id = w.tenant_id AND a.unlinked_at IS NULL AND a.enabled) AS accts,
  (SELECT count(*) FROM web.link_requests l WHERE l.user_id = w.user_id) AS links,
  (SELECT l.status FROM web.link_requests l WHERE l.user_id = w.user_id ORDER BY l.created_at DESC LIMIT 1) AS lstatus,
  (SELECT l.updated_at FROM web.link_requests l WHERE l.user_id = w.user_id ORDER BY l.created_at DESC LIMIT 1) AS lupd,
  (SELECT left(l.req_id::text, 8) FROM web.link_requests l WHERE l.user_id = w.user_id ORDER BY l.created_at DESC LIMIT 1) AS lreq,
  (SELECT CASE WHEN l.message ILIKE '%ما رجّع أي حساب%' OR l.message ILIKE '%ما وصلنا أي حساب%' THEN 'no_accounts_granted' WHEN l.message ILIKE '%اتصال%' OR l.message ILIKE '%URLError%' THEN 'network' WHEN l.message ILIKE '%رفض الرمز%' THEN 'code_rejected'
        WHEN l.message ILIKE '%مربوط بحساب ثاني%' THEN 'taken_by_other_tenant' WHEN l.message ILIKE '%عملته غير%' THEN 'currency_mismatch' WHEN l.message ILIKE '%مربوط أصلاً%' THEN 'already_linked' WHEN l.message ILIKE '%ما قدرنا نقرأه%' THEN 'unreadable' ELSE 'other' END
   FROM web.link_requests l WHERE l.user_id = w.user_id ORDER BY l.created_at DESC LIMIT 1) AS cls,
  coalesce((SELECT t.status::text FROM core.tenants t WHERE t.tenant_id = w.tenant_id), '?') AS tstatus
  FROM web.users w WHERE NOT w.is_admin AND w.status IN ('invited', 'active') AND w.created_at > now() - interval '7 days')
SELECT jsonb_build_object('uid', user_id, 'name', tname, 'email', email, 'phone', phone, 'stage', stage, 'age', round(extract(epoch FROM now() - created_at) / 60)::int, 'cls', coalesce(cls, ''), 'req', coalesce(lreq, ''))::text
FROM (SELECT b.*, CASE WHEN status = 'invited' AND created_at < now() - interval '30 minutes' THEN 'invite_not_accepted'
                       WHEN status = 'active' AND last_login_at IS NULL AND created_at < now() - interval '30 minutes' THEN 'never_logged_in'
                       WHEN status <> 'active' THEN NULL
                       WHEN accts = 0 AND links = 0 AND created_at < now() - interval '20 minutes' THEN 'no_link_attempt'
                       WHEN accts = 0 AND lstatus = 'failed' AND lupd < now() - interval '2 minutes' THEN 'link_failed'
                       WHEN accts > 0 AND tstatus <> 'READY' AND lstatus = 'done' AND lupd < now() - interval '10 minutes' THEN 'linked_not_ready' END AS stage FROM b) q
WHERE stage IS NOT NULL ORDER BY created_at DESC LIMIT 20;""")
FUNNEL_SIGNUP_SQL = "SELECT count(*) FROM web.signup_requests WHERE status IN ('pending', 'processing') AND created_at < now() - interval '5 minutes' AND created_at > now() - interval '1 day';"
FUNNEL_NUDGE_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', jsonb_build_object('kind', 'alert', 'funnel', :'key') "
                    "FROM web.users u WHERE u.user_id = :'uid'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id) "
                    "AND NOT EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.payload->>'funnel' = :'key');")
FUNNEL_OWNER_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', jsonb_build_object('kind', 'alert', 'funnel', :'key') "
                    "FROM web.users u WHERE u.tenant_slug = :'slug' AND u.status = 'active' AND web.chat_enabled(u.user_id) "
                    "AND NOT EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.payload->>'funnel' = :'key');")
SUPPORT_PHONE = "07738222489"
FUNNEL_FAIL_TXT = {
    "no_accounts_granted": "ربطك ما كمل لأن تيك توك ما رجّع أي حساب إعلاني. اضغط «ربط تيك توك» من جديد وعلّم على حسابك الإعلاني بصفحة تيك توك. إذا القائمة فاضية فحسابك ما عنده حساب إعلاني: أنشئ واحد من ads.tiktok.com ثم اربطه.",
    "network": "صار انقطاع اتصال مؤقت وقت الربط، وما انصرف شي. اضغط «ربط تيك توك» من جديد وكمّل بدون تأخير.",
    "code_rejected": "رمز الربط انتهى بسرعة. اضغط «ربط تيك توك» من جديد وكمّل الخطوات بدون تأخير.",
    "taken_by_other_tenant": "حسابك الإعلاني مربوط بحساب ثاني عندنا. اكتب لنا هنا ونرتّبه لك.",
    "currency_mismatch": "عملة هذا الحساب تختلف عن عملة حسابك عندنا. اربط حساباً بنفس العملة أو اكتب لنا ونساعدك.",
}


def funnel_user_text(stage, cls, name):
    """رسالة المساعد التلقائي للعميل حسب مرحلته (None = ما نراسل العميل بهالمرحلة)."""
    who = ("أهلاً %s 👋 " % name) if name else "أهلاً 👋 "
    if stage == "no_link_attempt": return who + "باقي خطوة وحدة وتبدأ: اربط حسابك الإعلاني. اضغط «ربط تيك توك» من لوحتك، وبصفحة تيك توك علّم على حسابك الإعلاني وفعّل كل الصلاحيات ثم تأكيد. الربط ياخذ دقيقة وبعده يتجهّز حسابك لحاله. إذا وقفت بأي خطوة اكتب لنا هنا أو واتساب الدعم %s." % SUPPORT_PHONE
    if stage == "link_failed": return who + FUNNEL_FAIL_TXT.get(cls, "ما كمل ربط حسابك. اكتب لنا هنا ونكمله وياك، أو واتساب الدعم %s." % SUPPORT_PHONE)
    if stage == "linked_not_ready": return who + "حسابك انربط ونكمل فحص الأمان قبل الرفع. إذا طوّل أكثر من 15 دقيقة اكتب لنا هنا أو واتساب الدعم %s." % SUPPORT_PHONE
    return None


FUNNEL_OWNER_MAX_AGE = 1440      # تنبيه المالك فقط للعملاء الجدد (أول 24 ساعة)؛ القدامى الواقفين يطلعون بـonboarding-report بدل ما تنفجر عليك التنبيهات
FUNNEL_OWNER_AFTER = {"no_link_attempt": 60, "linked_not_ready": 15, "invite_not_accepted": 30, "never_logged_in": 30}
FUNNEL_STAGE_AR = {"no_link_attempt": "دخل وما حاول يربط حساب إعلاني", "linked_not_ready": "انربط حسابه وما صار جاهز (فحص الجاهزية)", "invite_not_accepted": "الدعوة ما انقبلت", "never_logged_in": "سجّل وما دخل أبداً", "link_failed": "فشل ربط حسابه"}


def funnel_owner_text(r):
    ph = str(r.get("phone") or ""); wa = ("https://wa.me/964%s" % ph[1:]) if re.fullmatch(r"07[0-9]{9}", ph) else ""
    why = FUNNEL_STAGE_AR.get(r.get("stage"), r.get("stage"))
    return "🧭 العميل «%s» (%s) واقف عند: %s منذ %d دقيقة.%s%s" % (scrub(r.get("name") or "-")[:40], scrub(r.get("email") or "")[:60], why, int(r.get("age") or 0), (" واتساب: " + wa) if wa else "", " للتفاصيل: python3 ops/web-portal.py onboarding-report --email %s" % scrub(r.get("email") or "")[:60])


def process_funnel(deps, out=print, now=time.time):
    """v83: المساعد التلقائي لدخول العملاء: كل عميل جديد واقف بمرحلة (ما ربط/فشل ربطه/انربط وما صار جاهز) نراسله بالخطوة الباقية بالموقع، والمالك يوصله سبب وقوفه. مرة وحدة لكل (عميل، مرحلة) بدون هجرة (المفتاح بـpayload.funnel). ما يغيّر حالة أي حساب ولا يتجاوز فحص الأمان."""
    admin = os.environ.get("FB_SHARE_ADMIN_SLUG", "mohm"); n = 0
    for line in deps.psql(FUNNEL_SQL).splitlines():
        if not line.startswith("{"): continue
        try: r = json.loads(line)
        except ValueError: continue
        stage = str(r.get("stage") or ""); uid = str(r.get("uid") or "")
        if not UUID_RE.fullmatch(uid) or stage not in FUNNEL_STAGE_AR: continue
        key = "%s:%s:%s" % (uid, stage, r.get("req") or "")
        body = funnel_user_text(stage, str(r.get("cls") or ""), scrub(r.get("name") or "")[:40])
        try:
            if body: deps.psql(FUNNEL_NUDGE_SQL, {"uid": uid, "body": body, "key": key}); n += 1
            if stage in FUNNEL_OWNER_AFTER and FUNNEL_OWNER_AFTER[stage] <= int(r.get("age") or 0) <= FUNNEL_OWNER_MAX_AGE: deps.psql(FUNNEL_OWNER_SQL, {"slug": admin, "body": funnel_owner_text(r), "key": "o:" + key}); n += 1
        except Exception as e: out("funnel send failed: %s" % type(e).__name__)
    try:
        stuck = int((deps.psql(FUNNEL_SIGNUP_SQL).strip().splitlines() or ["0"])[0] or 0)
        if stuck: deps.psql(FUNNEL_OWNER_SQL, {"slug": admin, "body": "⚠️ %d طلب تسجيل عالق أكثر من 5 دقايق (غالباً web-actions متوقف): systemctl status web-actions" % stuck, "key": "o:signup:%d" % int(now() // 3600)}); n += 1
    except Exception as e: out("funnel signup check failed: %s" % type(e).__name__)
    return n


FB_LOGIN_CLAIM_SQL = "SELECT f.token_hash || '|' || f.code FROM web.fb_auth_claim() f;"
FB_LOGIN_FAIL_SQL = "SELECT web.fb_auth_fail(:'tk', :'msg');"
FB_LOGIN_RESOLVE_SQL = "SELECT web.fb_auth_resolve(:'tk', :'fb', :'nm', :'em');"


def process_fb_login(deps, cfg, out=print, call=graph_get):
    """v100: «المتابعة بفيسبوك» لدخول الموقع. يبدّل الرمز بتوكن، يقرأ /me (id، الاسم، الإيميل) ثم يرمي التوكن (ما يُخزَّن). الحسم بالقاعدة (web.fb_auth_resolve): موجود ← دخول، جديد ← طلب تسجيل يكمّله عامل التجهيز. أي فشل = رمز سبب قصير فقط."""
    raw = deps.psql(FB_LOGIN_CLAIM_SQL).strip()
    if not raw: return False
    tk, _, code = raw.splitlines()[0].partition("|")
    if not re.fullmatch(r"[0-9a-f]{64}", tk): out("fb login bad claim"); return True
    try:
        aid, sec, red = cfg.get("META_APP_ID", ""), cfg.get("META_APP_SECRET", ""), cfg.get("META_LOGIN_REDIRECT", "")
        if not (aid and sec and red): raise Stop("not_configured")
        st, j = call("/oauth/access_token", {"client_id": aid, "redirect_uri": red, "client_secret": sec, "code": code})
        tok = (j or {}).get("access_token") if isinstance(j, dict) else None
        if st != 200 or not tok: raise Stop("code_rejected")
        st, me = call("/me", {"fields": "id,name,email", "access_token": tok})
        fid = str((me or {}).get("id") or "") if isinstance(me, dict) else ""
        if st != 200 or not re.fullmatch(r"[0-9]{5,25}", fid): raise Stop("me_failed")
        res = deps.psql(FB_LOGIN_RESOLVE_SQL, {"tk": tk, "fb": fid, "nm": str(me.get("name") or "")[:120], "em": str(me.get("email") or "")[:120]}).strip()
        out("fb login %s -> %s" % (tk[:8], res[:20]))
    except Stop as e:
        try: deps.psql(FB_LOGIN_FAIL_SQL, {"tk": tk, "msg": str(e)[:40]})
        except Exception: pass
        out("fb login %s failed: %s" % (tk[:8], str(e)[:40]))
    except Exception as e:
        try: deps.psql(FB_LOGIN_FAIL_SQL, {"tk": tk, "msg": "error"})
        except Exception: pass
        out("fb login %s error: %s" % (tk[:8], type(e).__name__))
    return True


# p361c: استعلام واحد يقول لو في أي طلب ينتظر (ربط/مشاركة/دخول فيسبوك)؛ لو لا نتخطى 4 docker exec بكل دورة. أي فشل = نشغّل الكل.
PENDING_SQL = ("SELECT (EXISTS (SELECT 1 FROM web.link_requests WHERE status = 'pending') OR EXISTS (SELECT 1 FROM web.fb_shares WHERE status IN ('approved', 'pending') "
               "OR (status = 'awaiting' AND result @> '{\"invite\": true}'::jsonb AND updated_at < now() - interval '2 minutes')) "
               "OR EXISTS (SELECT 1 FROM web.fb_auth WHERE status IN ('pending', 'processing')))::int;")


def has_pending(deps):
    try: return str(deps.psql(PENDING_SQL) or "").strip() != "0"
    except Exception: return True


def main():
    cfg = load_cfg(os.environ); deps = Live(); last_sweep = 0; warm = time.monotonic(); last_health = 0; last_funnel = 0; started = time.time()
    print("web-linker started", flush=True)
    while True:
        try:
            if time.time() - last_sweep > 60: deps.psql(SWEEP_SQL); last_sweep = time.time()
            busy = False
            if has_pending(deps):
                busy = process_one(deps, cfg, out=lambda m: print(m, flush=True))
                if not busy: busy = process_share(deps, cfg, out=lambda m: print(m, flush=True))
                if not busy: busy = process_fb_login(deps, cfg, out=lambda m: print(m, flush=True))
            if time.time() - last_funnel > FUNNEL_EVERY and time.time() - started > 90:      # v83: المساعد التلقائي لدخول العملاء (كل دقيقتين)
                last_funnel = time.time()
                try: process_funnel(deps, out=lambda m: print(m, flush=True))
                except Exception as e: print("funnel error: %s" % type(e).__name__, flush=True)
            if time.time() - last_health > HEALTH_EVERY and time.time() - started > 60:      # v80b: فحص صلاحية الرفع كل 6 ساعات (يشتغل فقط لو META_PROBE>=1 بـlinker.env)
                last_health = time.time()
                try: process_health(deps, cfg, out=lambda m: print(m, flush=True))
                except Stop as e: print("health skipped: %s" % scrub(e)[:80], flush=True)
        except Exception as e:
            print("loop error: %s" % type(e).__name__, flush=True); busy = False
        if busy: warm = time.monotonic()
        if not busy: time.sleep(1 if time.monotonic() - warm < 60 else 4)      # سريع (1ث) لدقيقة بعد أي نشاط، وبعدها كل 4ث لتخفيف حمل المعالج (كل فحص = docker exec)


if __name__ == "__main__":
    main()
