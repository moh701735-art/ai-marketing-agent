#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عامل رفع الحملات لبوابة الويب (مثبّت كـ ops/web-actions.py، خدمة systemd على السيرفر نفسه؛ مو مكشوف للإنترنت).
يأخذ الإجراءات المؤكَّدة (web.actions.status='confirmed') ويرفعها عبر Broker بنفس عملية تيك توك المستعملة ببوتات تليجرام (tiktok.launch_spark) —
نفس المصادقة (HMAC n8n-runtime داخل صورة Broker، ما يطلع المفتاح لأي حاوية ثانية) ونفس فحوصات Broker (قفل العراق، السقوف، idempotency).
أمان إضافي: فحص ثاني للمعاملات قبل الإرسال (service/launch.py)، العميل لازم READY وما يكون web_launch=false وقت التنفيذ، مفتاح idempotency ثابت
لكل إجراء، وما في إعادة محاولة تلقائية أبداً (لو انقطع التنفيذ نخبرك تتأكد من تيك توك بدل ما نرفع مرتين). النتيجة صادقة: تمت ≠ تصرف."""
import hashlib, json, os, re, secrets, subprocess, sys, threading, time

ROOT = os.environ.get("WEB_ACTIONS_ROOT", "/opt/central")
sys.path.insert(0, os.path.join(ROOT, "web_portal"))
ALLOWED_OPS = {"tiktok.read_pixels": "tiktok", "meta.list_page_videos": "meta", "meta.list_page_posts": "meta", "meta.page_media": "meta", "tiktok.read_bc_balance": "tiktok", "meta.read_account": "meta", "tiktok.read_advertiser": "tiktok", "tiktok.launch_spark": "tiktok", "tiktok.pause_by_name": "tiktok", "meta.launch_whatsapp": "meta", "llm.assist": "llm", "llm.agent": "llm", "tiktok.read_campaigns": "tiktok", "tiktok.read_report": "tiktok", "tiktok.read_instant_pages": "tiktok", "tiktok.recommend_interests": "tiktok", "meta.read_insights": "meta", "meta.suggest_interests": "meta", "meta.read_campaigns": "meta", "meta.get_object": "meta", "meta.set_status": "meta", "snapchat.launch_draft": "snapchat", "snapchat.t_regions": "snapchat", "snapchat.t_interests": "snapchat", "snapchat.media_list": "snapchat", "snapchat.set_status": "snapchat", "snapchat.stats": "snapchat", "tiktok.set_campaign_status": "tiktok", "tiktok.read_message_event_set": "tiktok", "tiktok.read_adgroups": "tiktok", "tiktok.extend_adgroup": "tiktok"}   # العملية → المنصة (قائمة بيضاء بالكود فقط)
from service import errdiag, launch, objectives, prevalidate   # noqa: E402  (وحدات نقية بدون شبكة)
from actions import agent, assistant, campaign_nlu, mailer, pages_pub, proactive, promo_lexicon, review, tt_guardian, wa_gateway, wa_numbers   # noqa: E402

PG = os.environ.get("PG_CONTAINER", "central-stg-pg")
NET = os.environ.get("BROKER_NETWORK", "central-stg_backend")
IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
HOST = os.environ.get("BROKER_HOST", "central-stg-broker")
SECRETS = os.environ.get("SA_SECRETS", os.path.join(ROOT, "deploy", ".secrets", "broker_secrets.json"))
CALL_TIMEOUT = int(os.environ.get("WEB_ACTIONS_CALL_TIMEOUT", "240"))
ACTION_WORKERS = max(1, min(16, int(os.environ.get("WEB_ACTIONS_WORKERS", "8") or 8)))      # v113: عدد خيوط الرفع المتوازية
BROKER_SEM = threading.BoundedSemaphore(max(1, min(32, int(os.environ.get("WEB_ACTIONS_BROKER_CONC", "12") or 12))))      # سقف تزامن نداءات Broker (حماية QPS تيك توك)
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

SWEEP_SQL = ("UPDATE web.actions SET status = 'expired', updated_at = now() WHERE status = 'draft' AND expires_at < now() - interval '5 minutes';\n"
             "UPDATE web.actions SET status = 'failed', updated_at = now(), message = 'ما انبدأ التنفيذ (العامل كان متوقف). ما انرفع شي؛ ارفع من جديد.' WHERE status = 'confirmed' AND updated_at < now() - interval '15 minutes';\n"
             "UPDATE web.actions SET status = 'failed', updated_at = now(), message = 'التنفيذ انقطع قبل ما نعرف النتيجة. ممكن الحملة انرفعت: افتح تيك توك Ads Manager وتأكد قبل ما ترفع ثانية.' WHERE status = 'processing' AND updated_at < now() - interval '15 minutes';")
CLAIM_SQL = ("UPDATE web.actions a SET status = 'processing', updated_at = now() WHERE a.action_id = (SELECT q.action_id FROM web.actions q WHERE q.status = 'confirmed' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) "
             "RETURNING jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'tenant_id', a.tenant_id, 'ad_account', a.ad_account, 'currency', a.currency, 'usd', a.usd_total, 'idem', a.idem, 'params', a.params)::text;")
FINISH_SQL = "UPDATE web.actions SET status = :'st', message = :'msg', result = :'res'::jsonb, updated_at = now() WHERE action_id = :'aid'::uuid AND status = 'processing';"
CTX_SQL = ("SELECT (SELECT ctx FROM api.job_contexts_for_status(ARRAY['READY'], 200) j WHERE j.tenant_id = '{t}' LIMIT 1) || '|' || "
           "coalesce((SELECT features->>'web_launch' FROM core.tenants WHERE tenant_id = '{t}'), '');")

# مشغّل Broker: يشتغل داخل صورة Broker (المفتاح من ملف الأسرار المركّب للقراءة فقط، ما يطلع للمضيف).
PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
body = json.dumps({"ctx": job["ctx"], "platform": job["platform"], "op": job["op"], "ad_account": job["acct"], "params": job["params"], "idempotency_key": job["idem"]}).encode()
ts, n = int(time.time()), secrets.token_hex(12)
sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
try: print(json.dumps(json.loads(urllib.request.urlopen(req, timeout=__TO__).read()), ensure_ascii=False))
except urllib.error.HTTPError as e: print(e.read().decode("utf-8", "replace") or json.dumps({"ok": False, "error": {"message": "http %s" % e.code}}))
except Exception as e: print(json.dumps({"ok": False, "error": {"message": str(e)[:200]}}))
'''.replace("__TO__", str(CALL_TIMEOUT - 20))
KNOWN = ("campaign_id", "adgroup_id", "adset_id", "creative_id", "ad_id", "status", "readback", "interests_note", "interests_dropped", "activation_error", "budget_note", "currency", "page_title", "created_before_failure", "stage", "adsquad_id", "creative", "start_time", "end_time")
SENSITIVE = re.compile(r"(?i)token|secret|key|password|auth|signature|ctx")


def scrub(v, n=300):
    s = str(v)
    s = re.sub(r"(?i)(access[_-]?token|secret|password|authorization)[\"'=: ]+[A-Za-z0-9._~+/-]{10,}", r"\1=***", s)
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", s)[:n]


def clean_data(d):
    """نتيجة Broker بدون أي حقل حساس، قيم قصيرة، 4KB كحد أقصى."""
    out = {}
    if not isinstance(d, dict): return out
    for k, v in list(d.items())[:40]:
        if not re.fullmatch(r"[A-Za-z0-9_]{1,40}", str(k)) or SENSITIVE.search(str(k)): continue
        out[str(k)] = json.loads(json.dumps(v, ensure_ascii=False, default=str)[:600]) if isinstance(v, (dict, list)) and len(json.dumps(v, ensure_ascii=False, default=str)) <= 600 else scrub(v, 200)
    return json.loads(json.dumps(out, ensure_ascii=False)[:4000]) if len(json.dumps(out, ensure_ascii=False)) <= 4000 else {k: out[k] for k in out if k in KNOWN}


def read_obj_enabled():
    """OBJ_ENABLED من web.env (أهداف مخفية فعّلتها الإدارة) حتى يتطابق الموظف الذكي مع واجهة الموقع. أي خطأ ← فارغ (المخفي يبقى مخفياً)."""
    for base in (os.path.join(ROOT, "web_portal"), ROOT):
        try:
            for l in open(os.path.join(base, "web.env"), encoding="utf-8").read().splitlines():
                if l.startswith("OBJ_ENABLED="): return l.split("=", 1)[1].strip()[:200]
        except Exception: continue
    return ""


def verify_readback(data, expected=None):
    """تحقق صادق من القراءة الراجعة: (verified, نص). بدون قراءة من المنصة ما نقول «تم وتحقّقنا». expected = خلية الكتالوج للهدف (platform_objective)."""
    rb = data.get("readback") if isinstance(data, dict) else None
    if isinstance(rb, dict) and rb:
        exp = str((expected or {}).get("platform_objective") or ""); got = str(rb.get("objective") or "")
        if exp.startswith("OUTCOME_") and got and got != exp:
            return False, "⚠️ الهدف المقروء من المنصة (%s) يختلف عن المتوقع (%s). راجع الحملة بـAds Manager." % (scrub(got, 40), exp)
        return True, ""
    if rb or (isinstance(data, dict) and str(data.get("status") or "").strip()): return True, ""
    return False, "تم إرسال الطلب ولكن لم نتمكن من التحقق من الحملة من المنصة. افتحها بـAds Manager وتأكد."


def interpret(resp, snap=False, expected=None):
    """يحوّل رد Broker إلى (status, message, result) بصدق: ok=true → done لكن نص يوضح أن الصرف/التفعيل الفعلي يُقرأ من تيك توك. snap=True: سناب (مسودة متوقفة دائماً، ما في تفعيل من الموقع)."""
    if not isinstance(resp, dict): return "failed", "رد غير مفهوم من Broker. تأكد من تيك توك قبل ما ترفع ثانية.", {}
    data = clean_data(resp.get("data"))
    if resp.get("ok"):
        ids = ["%s %s" % (lab, scrub(data[k], 40)) for k, lab in (("campaign_id", "حملة"), ("smart_campaign_id", "حملة سمارت"), ("adgroup_id", "مجموعة"), ("adset_id", "مجموعة"), ("adsquad_id", "مجموعة"), ("ad_id", "إعلان")) if data.get(k)]
        if not data.get("campaign_id"):
            return "failed", "Broker قال تم بدون رقم حملة. تأكد من %s قبل ما ترفع ثانية." % ("Snap Ads Manager" if snap else "تيك توك"), data
        vok, vtxt = verify_readback(data, expected); data["verified"] = bool(vok)
        if snap:
            msg = "سناب قبل الإنشاء (%s). كلها متوقفة (PAUSED): سناب ما عنده تفعيل من الموقع، فعّلها بنفسك من Snap Ads Manager بعد ما تراجع الإعلان. ما في صرف قبل التفعيل." % "، ".join(ids)
            if not data.get("ad_id"): msg += " ⚠️ الإعلان (الفيديو) ما انبنى: الحملة والمجموعة موجودين بدون إعلان، أكمله من Snap Ads Manager."
            return "done", msg + ((" " + vtxt) if vtxt else ""), data
        msg = "تيك توك قبل الإنشاء (%s)." % "، ".join(ids)
        if data.get("ad_source") == "video_fallback": msg += " ملاحظة: الفيديو عليه إضافات تفاعلية (ملصقات/هاشتاغات) وتيك توك ما يقبلها مع هدف الرسائل، فرفعناه كفيديو عادي بدل المنشور (بدون لايكات وتعليقات المنشور الأصلي)."
        if data.get("skipped_codes"): msg += " ⚠️ تجاهلنا الكود رقم %s لأن منشوره عليه إضافات تفاعلية (تيك توك ما يقبلها بحملات الرسائل)؛ انرفعت باقي الأكواد. انشر نسخة نظيفة منه إذا تريده." % "، ".join(scrub(x, 4) for x in (data["skipped_codes"] if isinstance(data["skipped_codes"], list) else [data["skipped_codes"]])[:8])
        if data.get("activation_error"): msg += " لكن التفعيل ما تم: " + scrub(data["activation_error"], 200)
        elif str(data.get("status") or "").upper() == "PAUSED": msg += " بس الحملة بقت متوقفة (ما تفعّلت). فعّلها من Ads Manager إذا تريد."
        return "done", msg + ((" " + vtxt) if vtxt else ""), data
    e = resp.get("error") or {}
    msg = "رفض: %s%s" % (scrub(e.get("message") or "فشل غير معروف"), (" [%s]" % scrub(e.get("class"), 40)) if e.get("class") else "")
    made = data.get("created_before_failure") or {k: data[k] for k in ("campaign_id", "adgroup_id", "adset_id", "adsquad_id", "ad_id") if data.get(k)}
    if made: msg += " — انخلق جزء من الحملة قبل الفشل (%s). افتحها بـ%s وتأكد (ما نحذف شي تلقائياً)." % (scrub(json.dumps(made, ensure_ascii=False), 160), "Snap Ads Manager" if snap else "تيك توك Ads Manager")
    return "failed", msg, data


# p363: جلسة psql دائمة. قبل: كل استعلام = عملية docker exec جديدة (~13 عملية/ث ← load 20+ على نواتين). هسه كل خيط يفتح جلسة وحدة ويعيد استعمالها.
# كل خطأ/إغلاق/مهلة = نقتل الجلسة ونرمي RuntimeError مثل الطريقة القديمة (بدون إعادة محاولة: ما نكرر أي كتابة). WA_PERSIST=0 يرجّع الطريقة القديمة.
PERSIST = os.environ.get("WA_PERSIST", "1") != "0"
_META_LINE = re.compile(r"(?m)^\s*\\")


class PSession:
    MAX_QUERIES = 1000; MAX_AGE = 3600

    def __init__(self, cmd, popen=subprocess.Popen):
        import collections, queue
        self.p = popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)
        self.q = queue.Queue(); self.err = collections.deque(maxlen=20); self.n = 0; self.t0 = time.monotonic()
        threading.Thread(target=self._pump_out, daemon=True).start(); threading.Thread(target=self._pump_err, daemon=True).start()

    def _pump_out(self):
        try:
            for line in self.p.stdout: self.q.put(line)
        except Exception: pass
        self.q.put(None)

    def _pump_err(self):
        try:
            for line in self.p.stderr: self.err.append(line.strip())
        except Exception: pass

    def alive(self): return self.p.poll() is None and self.n < self.MAX_QUERIES and time.monotonic() - self.t0 < self.MAX_AGE

    def close(self):
        try: self.p.kill()
        except Exception: pass
        try: self.p.wait(timeout=5)
        except Exception: pass

    def run(self, sql, timeout=60):
        import queue
        tok = "__END_%s__" % secrets.token_hex(8)
        try: self.p.stdin.write(sql.rstrip() + "\n;\n\\echo " + tok + "\n"); self.p.stdin.flush()
        except Exception: self.close(); raise RuntimeError("psql: session write failed")
        out = []; deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0: self.close(); raise RuntimeError("psql: timeout")
            try: line = self.q.get(timeout=min(left, 1.0))
            except queue.Empty: continue
            if line is None: self.close(); raise RuntimeError("psql: " + scrub(" ".join(self.err), 200))
            if line.strip() == tok: break
            out.append(line)
        self.n += 1
        return "".join(out).strip()


class Deps:
    sweep_every = 120
    """كل أثر جانبي هنا (تُستبدل بالاختبارات)."""
    def sh(self, cmd, input=None, timeout=60):
        r = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=timeout); return r.returncode, r.stdout, r.stderr

    _tl = threading.local()

    def _session(self):
        ss = getattr(self._tl, "s", None)
        if ss is not None and not ss.alive():
            ss.close(); ss = None
        if ss is None:
            ss = self._tl.s = PSession(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1"])
        return ss

    def psql(self, sql, v=None):
        if PERSIST and not v and not _META_LINE.search(sql):
            try: return self._session().run(sql)
            except RuntimeError: self._tl.s = None; raise
        cmd = ["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1"]
        for k, val in (v or {}).items(): cmd += ["-v", "%s=%s" % (k, val)]
        rc, o, e = self.sh(cmd + ["-f", "-"], input=sql); 
        if rc: raise RuntimeError("psql: " + scrub(e, 200))
        return o.strip()

    def broker(self, job):
        if ALLOWED_OPS.get(job.get("op")) != job.get("platform"): raise RuntimeError("op not allowed")
        with BROKER_SEM:
            rc, o, e = self.sh(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY], input=json.dumps(job), timeout=CALL_TIMEOUT)
        if rc or not o.strip(): raise RuntimeError("broker call failed: " + scrub(e or o, 200))
        return json.loads(o.strip().splitlines()[-1])


def finish(deps, aid, st, msg, res):
    deps.psql(FINISH_SQL, {"st": st, "msg": msg, "res": json.dumps(res, ensure_ascii=False), "aid": aid})


def smart_campaign_id(res):
    """رقم حملة سمارت+ (النصف الثاني بالرفع الهجين) لو الـBroker رجّعه. أسماء الحقول غير مثبّتة حياً، نقرأ المرجّح منها فقط؛ غيابه = نقول للمستخدم صراحة (ما نخترع)."""
    if not isinstance(res, dict): return ""
    for k in ("smart_campaign_id", "sp_campaign_id", "smart_plus_campaign_id"):
        v = str(res.get(k) or "")
        if re.fullmatch(r"[0-9]{4,25}", v): return v
    s = res.get("smart") or res.get("smart_plus")
    if isinstance(s, dict):
        v = str(s.get("campaign_id") or "")
        if re.fullmatch(r"[0-9]{4,25}", v): return v
    return ""


def register_guard(deps, ctx, j, meta, res, msg, out=print):
    """يسجّل الحملة بالحارس. لو الرفع هجين (سمارت): نسجّل حملة سمارت+ أيضاً لو رجع رقمها، وإلا ننبّه صراحة."""
    msg, res = _register_guard_one(deps, ctx, j, meta, res, msg, out)
    if meta or not (j.get("params") or {}).get("smart"): return msg, res
    sid = smart_campaign_id(res)
    if not sid or sid == str(res.get("campaign_id")): return msg + " ⚠️ حملة سمارت: ما رجع لي رقمها، فما تسجّلت بالحارس. راقبها يدوياً من تيك توك Ads Manager.", {**res, "smart_guard": "unknown"}
    try: usd2 = round(float(j.get("usd")) / 2, 2)
    except Exception: usd2 = j.get("usd")
    m2, r2 = _register_guard_one(deps, ctx, {**j, "usd": usd2}, False, {"campaign_id": sid, "status": res.get("status")}, "", out, " (سمارت)")
    return msg + " | حملة سمارت %s: %s" % (sid[-6:], m2.strip()), {**res, "smart_guard": r2.get("guard")}


def _register_guard_one(deps, ctx, j, meta, res, msg, out=print, suffix=""):
    """بعد رفعة ناجحة: يسجّل الحملة بنظامنا ويضعها بالحارس (تيك توك). أي فشل = رسالة صريحة (ما في نجاح وهمي) وما نلغي شي. يرجع (msg, res)."""
    cid = str(res.get("campaign_id") or ""); p = j["params"]
    if not re.fullmatch(r"[0-9]{4,25}", cid): return msg + " ⚠️ ما قدرت أسجّلها بالنظام (ما رجع رقم حملة واضح): راقبها يدوياً.", {**res, "guard": "none"}
    name = scrub(((p.get("name") if meta else p.get("campaign_name")) or "حملة موقع") + suffix, 120)
    obj = (p.get("objective_key") or "whatsapp") if meta else p.get("objective")
    try: deps.psql(RECORD_SQL, {"ctx": ctx, "platform": "meta" if meta else "tiktok", "acct": j["ad_account"], "ext": cid, "name": name, "obj": obj, "usd": str(j["usd"])})
    except Exception as e:
        out("record failed %s" % scrub(e, 120)); return msg + " ⚠️ بس ما انسجلت عندنا بالنظام (%s): ما في مراقبة ولا إيقاف تلقائي، راقبها يدوياً." % scrub(e, 80), {**res, "guard": "not_recorded"}
    if not p.get("guard"): return msg + " وتسجّلت بالنظام (الحارس الذكي مطفأ: ما في إيقاف تلقائي، راقبها بنفسك).", {**res, "guard": "off"}
    if meta: return msg + " وتسجّلت بالنظام: حارس الصرف يراقبها كل 5 دقايق (تنبيه 0.30$ ثم 0.40$ لسعر الرسالة، وإيقاف تلقائي عند 0.50$ أو صرف 0.50$ بلا نتائج) ويبلّغك بالموقع.", {**res, "guard": "recorded"}
    if res.get("activation_error") or str(res.get("status") or "").upper() in ("PAUSED", "DISABLE", "DISABLED"):
        return msg + " وتسجّلت بالنظام، لكن ما انفعّلت فما حطيتها بالحارس.", {**res, "guard": "recorded_not_active"}
    try: deps.psql(WATCH_SQL, {"ctx": ctx, "ext": cid})
    except Exception as e:
        out("watch failed %s" % scrub(e, 120)); return msg + " ⚠️ تسجّلت لكن الحارس ما اشتغل (%s): راقبها يدوياً." % scrub(e, 80), {**res, "guard": "recorded_no_watch"}
    return msg + " وتسجّلت بالحارس: تنبيه عند سعر رسالة 0.30$ ثم 0.40$، وإيقاف تلقائي عند صرف 0.50$ بدون أي نتيجة.", {**res, "guard": "watching"}


def read_infos(deps, ctx, j):
    """v107: يقرأ معلومات كل كود Spark (tiktok.read_video_info، قراءة فقط). أي فشل قراءة = (كود، None، رسالة) ولا يرمي."""
    p = j.get("params") or {}; infos = []
    for code in [c for c in (p.get("spark_codes") or []) if isinstance(c, str)][:5]:
        try: infos.append((code, _call(deps, ctx, "tiktok.read_video_info", str(j.get("ad_account") or ""), {"auth_code": code}), ""))
        except Exception as e: infos.append((code, None, str(e)))
    return infos


def precheck_tiktok(deps, ctx, j, infos=None):
    """v107: فحوص prevalidate.video_check من ردود read_video_info. ما يرمي: أي فشل قراءة = unknown (الرفع يكمل وردّ تيك توك الحرفي يظهر لو رفض)."""
    infos = read_infos(deps, ctx, j) if infos is None else infos
    return prevalidate.video_check(j.get("params") or {}, infos) if infos else []


_SWEEP = {"t": -1e9}


def _sweep(deps):
    every = getattr(deps, "sweep_every", 0)      # p361: بالإنتاج 30 ث؛ الاختبارات (بلا الحقل) كل مرة
    if every and time.monotonic() - _SWEEP["t"] < every: return
    deps.psql(SWEEP_SQL); _SWEEP["t"] = time.monotonic()


def process_one(deps, out=print):
    """يعالج إجراء مؤكَّد واحد. يرجع True لو لقى شي يشتغل عليه."""
    _sweep(deps)
    row = deps.psql(CLAIM_SQL)
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: out("claim parse failed"); return True
    aid = str(j.get("action_id") or "")
    if not UUID_RE.fullmatch(aid): out("bad action id"); return True
    tid = str(j.get("tenant_id") or "")
    if not UUID_RE.fullmatch(tid): finish(deps, aid, "failed", "بيانات الإجراء تالفة. ما انرفع شي.", {}); return True
    if j.get("kind") == "campaign_status": return process_status(deps, j, out)
    meta = j.get("kind") == "meta_launch"; snap = j.get("kind") == "snap_launch"
    if j.get("kind") not in ("tiktok_launch", "meta_launch", "snap_launch"): finish(deps, aid, "failed", "نوع الإجراء غير معروف. ما انرفع شي.", {}); return True
    bad = (launch.validate_snap_params if snap else launch.validate_meta_params if meta else launch.validate_params)(j.get("params"), j.get("usd"), j.get("currency"))
    if snap and not bad and (j.get("params") or {}).get("account_id") != j.get("ad_account"): bad = "account_id"
    if bad or not re.fullmatch(launch.UUID_RE.pattern if snap else r"act_[0-9]{5,25}" if meta else r"[0-9]{5,25}", str(j.get("ad_account") or "")) or not re.fullmatch(r"wa-[0-9a-f]{30}", str(j.get("idem") or "")):
        finish(deps, aid, "failed", "فحص الأمان رفض الطلب (%s). ما انرفع شي." % (bad or "حقل"), {}); out("rejected %s %s" % (aid[:8], bad)); return True
    try: ctx_raw = deps.psql(CTX_SQL.format(t=tid))
    except Exception as e: finish(deps, aid, "failed", "ما قدرت أجهّز سياق التنفيذ (%s). ما انرفع شي." % scrub(e, 100), {}); return True
    ctx, sep, flag = ctx_raw.rpartition("|")
    if not sep: ctx, flag = "", ""
    if not ctx.strip() or flag == "false":      # مفعّل تلقائياً للعميل READY؛ يوقفه فقط web_launch=false
        finish(deps, aid, "failed", "الحساب مو جاهز أو الرفع من الموقع انوقف وقت التنفيذ. ما انرفع شي.", {}); out("not ready %s" % aid[:8]); return True
    skipped = []; infos = []
    if j.get("kind") == "tiktok_launch":      # v107: فحص مسبق (قراءة فقط) قبل أي نداء كتابة: تفويض Spark + الإضافات التفاعلية. الفشل هنا = لا حملة يتيمة ولا صرف، والبطاقة تعرض الحل
        skipped = []
        try:
            infos = read_infos(deps, ctx.strip(), j)
            clean, skipped = prevalidate.split_codes(j.get("params"), infos)      # v124: كود بإضافات يُتجاهل ونرفع الباقي (نفس الميزانية الكلية)
            if skipped: j["params"] = {**j["params"], "spark_codes": clean}; infos = [x for x in infos if x[0] in clean]
            pc = precheck_tiktok(deps, ctx.strip(), j, infos)
        except Exception as e: pc = []; skipped = []; out("precheck skipped %s" % type(e).__name__)
        if prevalidate.blocking(pc):
            finish(deps, aid, "failed", prevalidate.failure_text(pc)[:900], {"precheck": pc, "addons": any(c["name"] == "الإضافات التفاعلية" for c in prevalidate.blocking(pc))}); out("precheck blocked %s" % aid[:8]); return True
    out("launching %s account=%s usd=%s" % (aid[:8], j["ad_account"], j["usd"]))
    try: resp = deps.broker({"ctx": ctx.strip(), "host": HOST, "acct": "" if snap else j["ad_account"], "params": {k: v for k, v in j["params"].items() if k != "guard"}, "idem": j["idem"], "platform": "snapchat" if snap else "meta" if meta else "tiktok", "op": "snapchat.launch_draft" if snap else "meta.launch_whatsapp" if meta else "tiktok.launch_spark"})
    except subprocess.TimeoutExpired: finish(deps, aid, "failed", "انتهت مهلة الانتظار قبل ما نعرف النتيجة. ممكن الحملة انرفعت: تأكد من %s قبل ما ترفع ثانية." % ("Snap Ads Manager" if snap else "تيك توك Ads Manager"), {}); return True
    except Exception as e: finish(deps, aid, "failed", "تعذّر الاتصال بـBroker (%s). تأكد من %s قبل ما ترفع ثانية." % (scrub(e, 100), "Snap Ads Manager" if snap else "تيك توك"), {}); return True
    st, msg, res = interpret(resp, snap, objectives.cell("snapchat" if snap else "meta" if meta else "tiktok", (objectives.LEGACY["snapchat" if snap else "meta" if meta else "tiktok"].get((j.get("params") or {}).get("objective")) or "")))
    if st == "done" and not snap:      # سناب: كلها متوقفة، ما في صرف ولا حارس (الحارس لتيك توك/ميتا فقط)
        try: msg, res = register_guard(deps, ctx.strip(), j, meta, res, msg, out)
        except Exception as e: msg += " ⚠️ تعذّر تسجيلها بالحارس (%s): راقبها يدوياً." % scrub(e, 80)
    if st == "failed" and infos and re.search(r"interactive[\s_-]*add[\s_-]*on", json.dumps(resp, ensure_ascii=False, default=str), re.I):      # v124.1: ثبّت الإشارة الحقيقية لاحقاً بدون أسئلة
        res = {**res, "code_signals": [{"n": n, "sig": prevalidate.signal_summary(inf)} for n, (_, inf, _) in enumerate(infos, 1)]}
    if skipped and st == "done": msg += " ⚠️ " + prevalidate.skip_note(skipped, len((j.get("params") or {}).get("spark_codes") or [])); res = {**res, "skipped_codes": skipped}
    finish(deps, aid, st, msg, res); out("%s %s" % (st, aid[:8]))
    if st == "done":
        try: replace_old(deps, aid, out)      # «بدّل الحملة»: القديمة تنوقّف فقط بعد نجاح الجديدة
        except Exception as e: out("replace_old failed: %s" % scrub(e, 100))
    return True


# ---- إيقاف/تشغيل حملة من «حملاتي» (v38). المنصة/الحساب/رقم الحملة تجي من رفعة المستخدم نفسه (قاعدة البيانات)، والعامل يفحصها ثانية. الإيقاف أمر PAUSED فقط؛ التشغيل ACTIVE بتأكيد المستخدم.
STATUS_CID = {"tiktok": r"[0-9]{5,25}", "meta": r"[0-9]{5,25}", "snapchat": r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"}
STATUS_ACCT = {"tiktok": r"[0-9]{5,25}", "meta": r"act_[0-9]{5,25}", "snapchat": r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"}
GUARD_SYNC_SQL = ("UPDATE web.camp_guard SET stopped = :'stopped'::boolean, stop_reason = nullif(:'why', ''), last_level = 0, stop_fails = 0, read_fails = 0, read_notified = false, updated_at = now() "
                  "WHERE tenant_id = :'t'::uuid AND platform = :'p' AND campaign_id = :'c';")


def set_platform_status(deps, ctx, plat, acct, cid, status):
    """ينفّذ الأمر بالمنصة ويرجع (نص الحالة الفعلية أو '', ملاحظة). أي فشل يرفع استثناء (ما في نجاح وهمي)."""
    on = status == "ACTIVE"
    if plat == "tiktok":
        _call(deps, ctx, "tiktok.set_campaign_status", acct, {"campaign_ids": [cid], "operation_status": "ENABLE" if on else "DISABLE"})
        try:
            rc = read_campaigns(deps, ctx, acct, "")
            it = next((x for x in rc.get("items") or [] if x.get("id") == cid), None)
            if it: return it.get("label") or "", ""
        except Exception: pass
        return "", "ما كدرت أقرأ الحالة بعد الأمر، تأكد منها بتيك توك."
    if plat == "meta":
        _call(deps, ctx, "meta.set_status", acct, {"oid": cid, "status": status})
        try:
            eff = str(_call(deps, ctx, "meta.get_object", acct, {"oid": cid, "fields": "effective_status"}).get("effective_status") or "")
            if eff: return scrub(eff, 30), ""
        except Exception: pass
        return "", "ما كدرت أقرأ الحالة بعد الأمر، تأكد منها بفيسبوك."
    body = _call(deps, ctx, "snapchat.set_status", "", {"account_id": acct, "campaign_id": cid, "status": status})
    return scrub(body.get("status") or status, 30), ("" if body.get("verified") in (True, "true") else "سناب قبل الأمر، تأكد من الحالة من Snap Ads Manager.")


def process_status(deps, j, out=print):
    aid = str(j.get("action_id") or ""); tid = str(j.get("tenant_id") or ""); p = j.get("params") if isinstance(j.get("params"), dict) else {}
    plat, cid, st, acct = str(p.get("platform") or ""), str(p.get("campaign_id") or ""), str(p.get("status") or ""), str(j.get("ad_account") or "")
    nm = scrub(p.get("name") or "الحملة", 60)
    if plat not in STATUS_CID or st not in ("PAUSED", "ACTIVE") or not re.fullmatch(STATUS_CID[plat], cid) or not re.fullmatch(STATUS_ACCT[plat], acct) or not UUID_RE.fullmatch(tid) or not re.fullmatch(r"wa-[0-9a-f]{30}", str(j.get("idem") or "")):
        finish(deps, aid, "failed", "فحص الأمان رفض الأمر. ما تغيّر شي.", {}); out("status rejected %s" % aid[:8]); return True
    try: ctx_raw = deps.psql(CTX_SQL.format(t=tid))
    except Exception as e: finish(deps, aid, "failed", "ما قدرت أجهّز سياق التنفيذ (%s). ما تغيّر شي." % scrub(e, 100), {}); return True
    ctx, sep, flag = ctx_raw.rpartition("|")
    if not sep or not ctx.strip(): finish(deps, aid, "failed", "حسابك مو جاهز حالياً (يتجهّز تلقائياً). جرّب بعد شوي، أو أوقف الحملة من المنصة مباشرة إذا مستعجل.", {}); return True
    if st == "ACTIVE" and flag == "false": finish(deps, aid, "failed", "تشغيل الحملات من الموقع موقوف لحسابك. ما تغيّر شي.", {}); return True
    lab = "إيقاف" if st == "PAUSED" else "تشغيل"
    out("status %s %s %s" % (lab, plat, cid[-6:]))
    try: real, note = set_platform_status(deps, ctx.strip(), plat, acct, cid, st)
    except subprocess.TimeoutExpired: finish(deps, aid, "failed", "انتهت مهلة الانتظار قبل ما نعرف النتيجة. تأكد من حالة الحملة من المنصة.", {"campaign_id": cid}); return True
    except Exception as e: finish(deps, aid, "failed", "ما كدرت أنفّذ %s «%s»: %s. تأكد من حالتها من المنصة." % (lab, nm, scrub(e, 140)), {"campaign_id": cid}); return True
    gon = True
    try: gon = str(deps.psql(GUARD_ON_SQL, {"t": tid, "c": cid}) or "").strip() not in ("", "0")
    except Exception: gon = True      # لو فشل الفحص نبقي السلوك القديم (أأمن للصرف)
    try:
        if plat in ("meta", "snapchat"): deps.psql(GUARD_SYNC_SQL, {"stopped": "true" if st == "PAUSED" else "false", "why": "أوقفتها أنت" if st == "PAUSED" else "", "t": tid, "p": plat, "c": cid})
        elif st == "ACTIVE" and gon: deps.psql(WATCH_SQL, {"ctx": ctx.strip(), "ext": cid})
    except Exception as e: note = (note + " " if note else "") + "⚠️ تعذّر تحديث الحارس (%s): راقبها يدوياً." % scrub(e, 60)
    msg = ("تم %s حملة «%s»%s." % (lab, nm, (" — الحالة عند المنصة: " + real) if real else "")) + ((" " + note) if note else "")
    if st == "ACTIVE": msg += " الحملة تصرف الحين من رصيدك" + (" وحارس الصرف يراقبها." if gon else " (الحارس الذكي مطفأ لهذي الحملة).")
    finish(deps, aid, "done", msg, {"campaign_id": cid, "status": real or st}); out("status done %s" % aid[:8]); return True


# ---------- الموظف الذكي (محادثة الموقع) ----------
CHAT_SWEEP_SQL = ("UPDATE web.chat_messages SET status = 'failed' WHERE role = 'user' AND status IN ('pending','processing') AND created_at < now() - interval '10 minutes';")
CHAT_CLAIM_SQL = ("UPDATE web.chat_messages m SET status = 'processing' WHERE m.msg_id = (SELECT q.msg_id FROM web.chat_messages q WHERE q.role = 'user' AND q.status = 'pending' ORDER BY q.msg_id LIMIT 1 FOR UPDATE SKIP LOCKED) "
                  "RETURNING jsonb_build_object('msg_id', m.msg_id, 'user_id', m.user_id, 'tenant_id', m.tenant_id, 'text', m.body)::text;")
CHAT_CTX_SQL = ("SELECT jsonb_build_object('enabled', web.chat_enabled('{u}'::uuid), 'launch', web.launch_enabled('{u}'::uuid), "
                "'accounts', coalesce((SELECT jsonb_agg(jsonb_build_object('id', a.external_id, 'name', a.name, 'currency', a.currency, 'platform', a.platform::text)) FROM api.list_ad_accounts(web.user_ctx('{u}'::uuid)) a WHERE a.platform::text IN ('tiktok','meta') AND a.enabled), '[]'::jsonb), "
                "'opts', web.targeting_options('{u}'::uuid), 'state', (SELECT s.state FROM web.chat_state s WHERE s.user_id = '{u}'::uuid), "
                "'assist', coalesce((SELECT t.features->>'web_assist' FROM core.tenants t JOIN web.users w ON w.tenant_id = t.tenant_id WHERE w.user_id = '{u}'::uuid), '') <> 'false')::text;")
# آخر 8 رسائل قبل الحالية (للذاكرة): المستخدم/المساعد، النص مقصوص
CHAT_HIST_SQL = ("SELECT coalesce(jsonb_agg(x ORDER BY mid), '[]'::jsonb)::text FROM (SELECT m.msg_id AS mid, jsonb_build_object('r', CASE m.role WHEN 'user' THEN 'u' ELSE 'a' END, 't', left(m.body, 500)) AS x "
                 "FROM web.chat_messages m WHERE m.user_id = '{u}'::uuid AND m.msg_id < {mid} ORDER BY m.msg_id DESC LIMIT 8) s;")
CHAT_REPLY_SQL = ("BEGIN;\n"
                  "INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES (:'u'::uuid, :'t'::uuid, 'assistant', :'body', nullif(:'payload', '')::jsonb);\n"
                  "UPDATE web.chat_messages SET status = :'st' WHERE msg_id = :'mid'::bigint;\n"
                  "DELETE FROM web.chat_state WHERE user_id = :'u'::uuid AND :'state' = '';\n"
                  "INSERT INTO web.chat_state (user_id, state) SELECT :'u'::uuid, nullif(:'state', '')::jsonb WHERE :'state' <> '' ON CONFLICT (user_id) DO UPDATE SET state = EXCLUDED.state, updated_at = now();\n"
                  "COMMIT;")      # nullif: ''::jsonb ثابت يفشل بالتخطيط حتى لو WHERE خطأ (خطأ حي: invalid input syntax for type json)
# تسجيل الحملة بالحارس: نفس تسلسل بوتات تليجرام (api.record_campaign ثم api.start_watch بنفس قيم الحارس الموحّدة p201: تنبيه 0.30$ و0.40$، إيقاف 0.50$ بدون نتائج).
RECORD_SQL = "SELECT api.record_campaign(:'ctx', :'platform', :'acct', :'ext', :'name', :'obj', :'usd'::numeric);"
WATCH_SQL = "SELECT count(*) FROM api.start_watch(:'ctx', 'tiktok', :'ext', '{0.3,0.4}'::numeric[], 0.5);"
CREATE_SQL = "SELECT web.action_create(:'u'::uuid, :'acct', :'kind', :'params'::jsonb, :'card'::jsonb, :'usd'::numeric, :'cur', :'idem', :'hash');"
ACT_ERR = {"trial_limit": "وصلت الحد الأقصى: حسابك المجاني يسمح بحملة واحدة وانرفعت. للمزيد اشترك أو تواصل مع الدعم واتساب 07738222489.", "launch_disabled": "الرفع من الموقع غير مفعّل لحسابك.", "account_invalid": "الحساب أو عملته تغيّرت. جرّب من جديد.", "rate_limited": "طلبات كثيرة بالساعة، انتظر شوي.",
           "action_in_progress": "عندك رفعة قيد التنفيذ. انتظر تخلص وبعدين ارفع ثانية."}


def format_pause(resp, name):
    """يحوّل رد tiktok.pause_by_name لنص صادق (نفس منطق بوتات تليجرام)."""
    nm = scrub(name, 80)
    if not isinstance(resp, dict) or resp.get("ok") is not True:
        e = (resp or {}).get("error") if isinstance(resp, dict) else None
        return "⛔ ما كدرت أطفي الحملة «%s»: %s\nما تغيّر شي، تأكد من حالتها بتيك توك." % (nm, scrub((e or {}).get("message") or (e or {}).get("class") or "خطأ غير معروف", 160))
    d = resp.get("data") or {}; ac = lambda x: "…" + str(x)[-6:]
    L = lambda a: "\n".join("• %s (حساب %s)" % (scrub(x.get("name"), 60), ac(x.get("account"))) for x in (a or [])[:15] if isinstance(x, dict))
    f = d.get("accounts_failed") or {}; note = ("\n⚠️ ما كدرت أقرأ %d حساب." % len(f)) if f else ""
    if d.get("mode") == "ambiguous": return "🤔 لقيت أكثر من حملة شغالة تحتوي «%s»:\n%s\nاكتب الاسم بالضبط وأطفيها. ما طفيت شي.%s" % (nm, L(d.get("ambiguous")), note)
    if d.get("mode") == "not_found":
        sim = [scrub(x, 40) for x in (d.get("similar") or [])[:5]]
        return "ما لقيت حملة باسم «%s».%s\nما طفيت شي.%s" % (nm, ("\nأقرب أسماء: " + "، ".join("«%s»" % s for s in sim)) if sim else "", note)
    ok, bad, was = d.get("paused") or [], d.get("failed") or [], d.get("already_paused") or []
    t = ""
    if ok:
        t += "⏸️ أنا طفيت الحملة «%s»%s:\n%s" % (nm, (" (%d حملات)" % len(ok)) if len(ok) > 1 else "", L(ok))
        un = [x for x in ok if isinstance(x, dict) and x.get("verified") is not True]
        if un: t += "\n⚠️ %d منها ما كدرت أتأكد من حالتها بتيك توك، راجعها." % len(un)
    if bad: t += ("\n" if t else "") + "⛔ ما كدرت أطفي:\n" + "\n".join("• %s (حساب %s): %s" % (scrub(x.get("name"), 60), ac(x.get("account")), scrub(x.get("why") or "فشل", 80)) for x in bad[:15] if isinstance(x, dict))
    if was: t += ("\n" if t else "") + ("وموقوفة أصلاً:\n" if (ok or bad) else "الحملة «%s» موقوفة أصلاً:\n" % nm) + L(was)
    return (t or "ما صار أي إيقاف للحملة «%s»." % nm) + note


TRIAL_NO_LAUNCH = ("حسابك لسا يتجهّز للرفع: اربط حسابك الإعلاني (تيك توك أو فيسبوك أو سناب) من اللوحة، وبعدها يصير جاهزاً تلقائياً خلال دقائق وتقدر ترفع وتطفّي حملاتك من هنا. "
                   "بالوقت هذا اسألني أي سؤال.")
ASSIST_SERVICE_SLUG = os.environ.get("WEB_ASSIST_TENANT", "mohm")      # عملاء التجربة (بلا تليجرام/رفع): نداء الذكاء الاصطناعي يمر بسياق هذا الزبون الخدمي، ومحصور بعملية llm.assist فقط


def service_ctx(deps):
    tid = deps.psql("SELECT tenant_id FROM core.tenants WHERE slug = :'slug';", {"slug": ASSIST_SERVICE_SLUG})
    if not UUID_RE.fullmatch(tid or ""): raise RuntimeError("assist service tenant not found")
    return scrub_ctx(deps, tid)


# ---- تسجيل ذاتي (هجرة 86): العامل ينشئ زبون web_only + مستخدم بتجربة 3 أيام. ما يفعّل web_launch ولا تليجرام. أي فشل = الطلب يصير failed بدون أثر (transaction واحدة).
SIGNUP_SWEEP_SQL = "UPDATE web.signup_requests SET status = 'failed', message = 'انقطع التجهيز', updated_at = now() WHERE status = 'processing' AND updated_at < now() - interval '10 minutes';"
SIGNUP_CLAIM_SQL = ("UPDATE web.signup_requests r SET status = 'processing', updated_at = now() WHERE r.req_id = (SELECT q.req_id FROM web.signup_requests q WHERE q.status = 'pending' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) "
                    "RETURNING jsonb_build_object('req_id', r.req_id)::text;")
SIGNUP_FAIL_SQL = "UPDATE web.signup_requests SET status = 'failed', message = :'msg', updated_at = now() WHERE req_id = :'rid'::uuid AND status = 'processing';"
# v103: عملاء الموقع الجدد يشوفون كل دول Broker (23) بنماذج تيك توك؛ عملاء البوت يبقون عراق فقط (قفل p207 افتراضي)
WEB_COUNTRIES_JSON = '["IQ", "SA", "KW", "AE", "QA", "BH", "OM", "JO", "EG", "LB", "TR", "SY", "YE", "LY", "MA", "DZ", "TN", "SD", "PS", "MR", "SO", "DJ", "KM"]'
PROVISION_SQL = ("SELECT gen_random_uuid()::text AS tid \\gset\n"
                 "SELECT 't-' || substr(md5(random()::text || clock_timestamp()::text), 1, 10) AS slug \\gset\n"
                 "BEGIN;\n"
                 "SELECT 1 / (SELECT count(*) FROM web.signup_requests WHERE req_id = :'rid'::uuid AND status = 'processing');\n"      # الطلب لازم يكون محجوز (processing) وإلا خطأ فوري (قسمة على صفر) = rollback بدون أثر
                 "INSERT INTO core.tenants (tenant_id, slug, display_name, status, timezone, currency, features) SELECT :'tid', :'slug', r.name, 'CONFIGURATION_REQUIRED', 'Asia/Baghdad', 'USD', "
                 "'{\"web_only\": true, \"telegram\": false, \"tiktok\": true, \"schedule\": true, \"trial\": true, \"web_chat\": true, \"allowed_countries\": " + WEB_COUNTRIES_JSON + "}'::jsonb FROM web.signup_requests r WHERE r.req_id = :'rid'::uuid AND r.status = 'processing';\n"
                 "INSERT INTO core.config_versions (tenant_id, version, config, author, reason) VALUES (:'tid', 1, jsonb_build_object('lang', 'ar'), 'web-signup', 'initial');\n"
                 "UPDATE core.tenants SET active_config_version = 1, status = 'TESTING' WHERE tenant_id = :'tid';\n"
                 "SELECT api_admin.set_subscription(:'tid'::uuid, 'standard', 'active', now() + interval '365 days', 3, '{}'::jsonb);\n"
                 "INSERT INTO web.users (tenant_id, email, tenant_slug, tenant_name, pwd, status, trial_ends_at, phone, free, fb_id) SELECT :'tid', r.email, :'slug', r.name, r.pwd, 'active', NULL, r.phone, true, r.fb_id FROM web.signup_requests r WHERE r.req_id = :'rid'::uuid AND r.status = 'processing' RETURNING user_id AS uid \\gset\n"
                 "UPDATE web.signup_requests SET status = 'done', user_id = :'uid'::uuid, updated_at = now() WHERE req_id = :'rid'::uuid;\n"
                 "COMMIT;\n")


def process_signup(deps, out=print):
    """يجهّز طلب تسجيل واحد. يرجع True لو لقى شي."""
    deps.psql(SIGNUP_SWEEP_SQL)
    row = deps.psql(SIGNUP_CLAIM_SQL)
    if not row: return False
    try: rid = str(json.loads(row.splitlines()[0]).get("req_id") or "")
    except Exception: out("signup claim parse failed"); return True
    if not UUID_RE.fullmatch(rid): out("bad signup id"); return True
    try: deps.psql(PROVISION_SQL, {"rid": rid}); out("signup provisioned %s" % rid[:8])
    except Exception as e:
        out("signup failed %s: %s" % (rid[:8], scrub(e, 160)))
        try: deps.psql(SIGNUP_FAIL_SQL, {"rid": rid, "msg": scrub(e, 200)})
        except Exception as e2: out("signup fail-mark failed: %s" % scrub(e2, 120))
    return True


# ---- تنبيهات الحارس داخل الموقع (هجرة 88): الحارس (n8n wf_monitor كل 10 دقايق) يكتب حالته بـcore.campaigns؛ نقرأها لحملات انرفعت من الموقع فقط (web.actions done) ونكتب رسالة من «الموظف الذكي».
# قراءة قاعدة بيانات فقط: ما فيها أي نداء Broker ولا تعديل لحملة. ما ننبّه إلا مرة وحدة لكل (حملة، حالة/مستوى) بجدول web.camp_notified (إعادة تشغيل العامل ما تكرر الرسائل).
NOTIFY_SQL = ("WITH tl AS MATERIALIZED (SELECT DISTINCT a.tenant_id, a.result->>'campaign_id' AS cid FROM web.actions a WHERE a.kind = 'tiktok_launch' AND a.status = 'done' AND a.created_at > now() - interval '30 days') SELECT coalesce(jsonb_agg(e), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('tenant_id', c.tenant_id, 'cid', c.external_id, 'name', left(coalesce(c.name, ''), 80), 'state', c.rule_state::text, "
              "'level', coalesce(c.rule_last_level, 0), 'stop', c.rule_stop, 'alerts', c.rule_alerts, 'stop_sent', coalesce(n.stop_sent, false), 'level_sent', coalesce(n.level_sent, 0)) AS e "
              "FROM core.campaigns c LEFT JOIN web.camp_notified n ON n.tenant_id = c.tenant_id AND n.campaign_id = c.external_id "
              "WHERE c.platform::text = 'tiktok' AND c.external_id ~ '^[0-9]{4,25}$' "
              "AND ((c.rule_state::text = 'stopped' AND NOT coalesce(n.stop_sent, false)) OR (c.rule_state::text = 'watching' AND coalesce(c.rule_last_level, 0) > coalesce(n.level_sent, 0))) "
              "AND EXISTS (SELECT 1 FROM tl WHERE tl.tenant_id = c.tenant_id AND tl.cid = c.external_id) "
              "ORDER BY c.tenant_id, c.external_id LIMIT 200) s;")
NOTIFY_SEND_SQL = ("WITH ins AS (INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) "
                   "SELECT u.user_id, u.tenant_id, 'assistant', :'body', :'payload'::jsonb FROM web.users u WHERE u.tenant_id = :'t'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id) RETURNING 1) "
                   "INSERT INTO web.camp_notified (tenant_id, campaign_id, stop_sent, level_sent) "
                   "SELECT :'t'::uuid, x->>'cid', (x->>'stop')::boolean, (x->>'level')::numeric FROM jsonb_array_elements(:'marks'::jsonb) x WHERE EXISTS (SELECT 1 FROM ins) "
                   "ON CONFLICT (tenant_id, campaign_id) DO UPDATE SET stop_sent = web.camp_notified.stop_sent OR EXCLUDED.stop_sent, level_sent = greatest(web.camp_notified.level_sent, EXCLUDED.level_sent), updated_at = now();")


# حملة انعاد تفعيلها (الحارس رجّع الحالة watching والمستوى 0): نصفّر ما انرسل حتى الإيقاف/التنبيه الجاي ينرسل من جديد.
NOTIFY_RESET_SQL = ("UPDATE web.camp_notified n SET stop_sent = false, level_sent = 0, updated_at = now() FROM core.campaigns c WHERE c.tenant_id = n.tenant_id AND c.external_id = n.campaign_id AND c.platform::text = 'tiktok' "
                    "AND c.rule_state::text = 'watching' AND (n.stop_sent OR coalesce(c.rule_last_level, 0) < n.level_sent);")


def _usd(v):
    try: x = float(v)
    except Exception: return "؟"
    return ("%.2f" % x).rstrip("0").rstrip(".") if x == x else "؟"


def notify_events(rows):
    """يحوّل صفوف الحارس إلى أحداث لكل tenant: stop (الحارس أوقفها) أو alert (وصلت حد تنبيه). ما نخترع سبب: الحارس هو الوحيد اللي يكتب rule_state='stopped'."""
    by = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not UUID_RE.fullmatch(str(r.get("tenant_id") or "")) or not re.fullmatch(r"[0-9]{4,25}", str(r.get("cid") or "")): continue
        try: lvl = float(r.get("level") or 0); sent = float(r.get("level_sent") or 0)
        except Exception: continue
        if r.get("state") == "stopped" and not r.get("stop_sent"): kind = "stop"
        elif r.get("state") == "watching" and lvl > sent: kind = "alert"
        else: continue
        by.setdefault(r["tenant_id"], []).append({"kind": kind, "cid": str(r["cid"]), "name": scrub(r.get("name") or "حملة", 60), "level": lvl, "stop": r.get("stop"), "alerts": r.get("alerts")})
    return by


def notify_text(evs):
    """نص رسالة واحدة للمستخدم (≤2800 حرف): الإيقاف أول، وبعدها التنبيهات. صادق: يذكر اللي حصل فقط وما يعد بتشغيل تلقائي."""
    stops = [e for e in evs if e["kind"] == "stop"]; alerts = [e for e in evs if e["kind"] == "alert"]; L = []
    for e in stops[:8]:
        L.append("⏸ الحارس أوقف حملة «%s» تلقائياً (وصلت حد الإيقاف %s$). هي متوقفة الحين بتيك توك. ما أشغّلها ثانية تلقائياً؛ إذا تريدها شغّالة فعّلها من Ads Manager (رقم الحملة …%s)." % (e["name"], _usd(e.get("stop") or e["level"]), e["cid"][-6:]))
    for e in alerts[:8]:
        L.append("⚠️ حملة «%s»: سعر النتيجة (الرسالة) وصل حد التنبيه %s$ (الإيقاف التلقائي عند %s$). تابعها (رقم الحملة …%s)." % (e["name"], _usd(e["level"]), _usd(e.get("stop") or 0.5), e["cid"][-6:]))
    more = len(evs) - min(len(stops), 8) - min(len(alerts), 8)
    if more > 0: L.append("… و%d حملة ثانية." % more)
    return "\n\n".join(L)[:2800]


def process_notify(deps, out=print):
    """يرسل تنبيهات الحارس للمستخدمين. يرجع True لو أرسل شي."""
    try: deps.psql(NOTIFY_RESET_SQL)
    except Exception as e: out("notify reset failed: %s" % scrub(e, 160))
    try: rows = json.loads(deps.psql(NOTIFY_SQL) or "[]")
    except Exception as e: out("notify read failed: %s" % scrub(e, 160)); return False
    sent = False
    for tid, evs in notify_events(rows).items():
        marks = [{"cid": e["cid"], "stop": e["kind"] == "stop", "level": 0 if e["kind"] == "stop" else e["level"]} for e in evs]
        kind = "stop" if any(e["kind"] == "stop" for e in evs) else "alert"
        try: deps.psql(NOTIFY_SEND_SQL, {"t": tid, "body": notify_text(evs), "payload": json.dumps({"kind": kind, "campaigns": [e["cid"] for e in evs][:20]}, ensure_ascii=False), "marks": json.dumps(marks)}); sent = True; out("notify %s %d" % (tid[:8], len(evs)))
        except Exception as e: out("notify send failed %s: %s" % (tid[:8], scrub(e, 160)))
    return sent


# ---- قراءات حية لصفحة الحساب (هجرة 91): حملات الحساب كما بـAds Manager. عمليات قراءة فقط (tiktok.read_campaigns + tiktok.read_report)، ما في أي كتابة.
READ_SWEEP_SQL = ("UPDATE web.reads SET status = 'failed', message = 'انقطعت القراءة. حدّث الصفحة وحاول من جديد.', updated_at = now() WHERE status = 'processing' AND updated_at < now() - interval '3 minutes';\n"
                  "UPDATE web.reads SET status = 'failed', message = 'ما اشتغلت القراءة (العامل كان متوقف). حاول من جديد.', updated_at = now() WHERE status = 'pending' AND created_at < now() - interval '5 minutes';")
READ_CLAIM_SQL = ("UPDATE web.reads r SET status = 'processing', updated_at = now() WHERE r.read_id = (SELECT q.read_id FROM web.reads q WHERE q.status = 'pending' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) "
                  "RETURNING jsonb_build_object('read_id', r.read_id, 'user_id', r.user_id, 'tenant_id', r.tenant_id, 'kind', r.kind, 'key', r.key, "
                  "'currency', (SELECT a.currency FROM core.ad_accounts a WHERE r.kind IN ('campaigns','pages') AND a.tenant_id = r.tenant_id AND a.platform::text = 'tiktok' AND a.external_id = r.key LIMIT 1), "
                  "'acct', (SELECT a.external_id FROM core.ad_accounts a WHERE r.kind IN ('interests','meta_interests','page_videos') AND a.tenant_id = r.tenant_id AND a.platform::text = CASE WHEN r.kind IN ('meta_interests','page_videos') THEN 'meta' ELSE 'tiktok' END AND a.enabled AND a.unlinked_at IS NULL "
                  "ORDER BY (r.kind = 'page_videos' AND EXISTS (SELECT 1 FROM core.pages p WHERE p.tenant_id = r.tenant_id AND p.page_id::text = r.key AND p.unlinked_at IS NULL AND p.connection_id = a.connection_id)) DESC, a.external_id LIMIT 1))::text;")
READ_FINISH_SQL = "UPDATE web.reads SET status = :'st', message = :'msg', result = nullif(:'res', '')::jsonb, updated_at = now() WHERE read_id = :'rid'::uuid AND status = 'processing';"
OFF_RE = re.compile(r"DISABLE|PAUSE|DELETE|BUDGET_EXCEED|TIME_DONE|NOT_START|NOT_ENOUGH|AUDIT|BALANCE|REJECT|DENY", re.I)


def tt_body(resp):
    """جسم رد تيك توك من غلاف Broker: resp.data.data (أو resp.data إذا ما في تعشيش)."""
    d = resp.get("data") if isinstance(resp, dict) else None
    if isinstance(d, dict) and isinstance(d.get("data"), dict): d = d["data"]
    return d if isinstance(d, dict) else {}


def tt_status(op, sec):
    """(رمز، نص عربي) لحالة الحملة. نعتمد operation_status وsecondary_status من تيك توك بدون تخمين."""
    s = "%s %s" % (op or "", sec or "")
    if "DELETE" in s.upper(): return "gone", "محذوفة"
    if "TIME_DONE" in s.upper(): return "done", "انتهت"
    if "BUDGET_EXCEED" in s.upper(): return "warn", "الميزانية خلصت"
    if "NOT_START" in s.upper(): return "wait", "لسا ما بدت"
    if re.search(r"AUDIT|REJECT|DENY", s, re.I): return "warn", "قيد المراجعة/مرفوضة"
    if "BALANCE" in s.upper() or "NOT_ENOUGH" in s.upper(): return "warn", "الرصيد ما يكفي"
    if re.search(r"DISABLE|PAUSE", s, re.I): return "off", "متوقفة"
    if str(op or "").upper() == "ENABLE": return "on", "شغّالة"
    return "wait", scrub(sec or op or "غير معروفة", 30)


def _num(v):
    try: return float(v)
    except Exception: return None


def read_ctx(deps, tid):
    """ctx من نوع job للعميل READY (للقراءة ما نشترط web_launch)."""
    raw = deps.psql(CTX_SQL.format(t=tid)); ctx, sep, _flag = raw.rpartition("|")
    if not sep or not ctx.strip(): raise RuntimeError("حسابك لسا مو جاهز للقراءة (يتجهّز بالفحص الدوري خلال ساعة).")
    return ctx.strip()


def _call(deps, ctx, op, acct, params):
    resp = deps.broker({"ctx": ctx, "host": HOST, "acct": acct, "params": params, "idem": "wr-" + secrets.token_hex(15), "platform": "meta" if op.startswith("meta.") else "snapchat" if op.startswith("snapchat.") else "tiktok", "op": op})
    if not isinstance(resp, dict) or resp.get("ok") is not True:
        e = (resp or {}).get("error") if isinstance(resp, dict) else None
        if isinstance((e or {}).get("class"), str) and e["class"] == "unknown_op": raise RuntimeError("هالعملية غير مفعّلة بالنظام بعد (بلّغ الدعم)")      # v81: «operation not in allowlist» من الـBroker: رسالة مفهومة بدل النص التقني
        raise RuntimeError(scrub((e or {}).get("message") or (e or {}).get("class") or "رد غير مفهوم من Broker", 160))
    return tt_body(resp)


def iso_time(v):
    """وقت من تيك توك (modify_time: 'YYYY-MM-DD HH:MM:SS' بتوقيت UTC أو ISO أو ثواني) ← 'YYYY-MM-DDTHH:MM:SSZ' أو None. ما نخمّن: أي صيغة غريبة = None."""
    import datetime
    try:
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 1e9: return datetime.datetime.fromtimestamp(float(v), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:\.\d+)?Z?", str(v or "").strip())
        return "%sT%sZ" % (m.group(1), m.group(2)) if m else None
    except Exception: return None


def read_campaigns(deps, ctx, acct, currency, now=None, today=False, review=False):
    """يقرأ كل حملات الحساب من تيك توك (حالة + ميزانية) ثم الصرف والنتائج من بداية الحملة. الأرقام اللي ما رجعت = None (ما نخترع)."""
    import datetime
    items, page = [], 1
    while page <= 5:
        body = _call(deps, ctx, "tiktok.read_campaigns", acct, {"page": page, "page_size": 100})
        lst = [x for x in (body.get("list") or []) if isinstance(x, dict)]; items += lst
        tp = (body.get("page_info") or {}).get("total_page") or 1
        if len(lst) < 100 or page >= int(tp or 1): break
        page += 1
    day = (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%d"); rep, metrics_ok = {}, False
    for metrics in (["spend", "impressions", "clicks", "result", "conversion"], ["spend", "impressions", "clicks", "result"], ["spend"]):      # conversion = رسائل واتساب لحملات LEAD_GENERATION (result يطلع 0 لها)
        try: body = _call(deps, ctx, "tiktok.read_report", acct, {"report_type": "BASIC", "data_level": "AUCTION_CAMPAIGN", "dimensions": ["campaign_id"], "metrics": metrics, "query_lifetime": "true", "start_date": day, "end_date": day, "page_size": 1000})
        except Exception: continue
        for x in body.get("list") or []:
            if not isinstance(x, dict): continue
            cid = str((x.get("dimensions") or {}).get("campaign_id") or ""); m = x.get("metrics") or {}
            if cid: rep[cid] = {k: _num(m.get(k)) for k in ("spend", "impressions", "clicks", "result", "conversion")}
        metrics_ok = True; break
    tdy = {}
    if today and metrics_ok:                                                                                  # صرف اليوم (ببغداد = UTC+3) للبطاقات؛ فشلها ما يكسر شي (يبقى «غير متوفر»)
        bg = ((now or datetime.datetime.now(datetime.timezone.utc)) + datetime.timedelta(hours=3)).strftime("%Y-%m-%d")
        try:
            body = _call(deps, ctx, "tiktok.read_report", acct, {"report_type": "BASIC", "data_level": "AUCTION_CAMPAIGN", "dimensions": ["campaign_id"], "metrics": ["spend"], "start_date": bg, "end_date": bg, "page_size": 1000})
            for x in body.get("list") or []:
                if isinstance(x, dict):
                    k = str((x.get("dimensions") or {}).get("campaign_id") or ""); sv = _num((x.get("metrics") or {}).get("spend"))
                    if k and sv is not None: tdy[k] = sv
        except Exception: tdy = {}
    out, gone_ids = [], []
    for c in items:
        cid = str(c.get("campaign_id") or "")
        if not re.fullmatch(r"[0-9]{4,25}", cid): continue
        code, label = tt_status(c.get("operation_status"), c.get("secondary_status"))
        if code == "gone": gone_ids.append(cid); continue
        m = rep.get(cid) or {}; sp, rs = m.get("spend"), m.get("result"); kind = "results"
        if str(c.get("objective_type") or "") == "LEAD_GENERATION" and m.get("conversion") is not None and not rs: rs, kind = m.get("conversion"), "messages"      # محادثات واتساب: result=0 عند تيك توك والرسائل بـconversion
        out.append({"id": cid, "name": scrub(c.get("campaign_name") or "بدون اسم", 80), "code": code, "label": label, "objective": scrub(c.get("objective_type") or "", 30),
                    "spend": sp, "results": rs, "results_kind": kind, "modified": iso_time(c.get("modify_time")), "impressions": m.get("impressions"), "clicks": m.get("clicks"), "cpr": (round(sp / rs, 2) if sp is not None and rs and rs > 0 else None), "spend_today": tdy.get(cid)})
    if review and out:                                                                                         # v146: حالة الموافقة الحقيقية (مراجعة/نشطة/مرفوضة) من مجموعة الإعلان؛ فشلها ما يكسر القراءة
        try:
            gb = {}
            for g in _call(deps, ctx, "tiktok.read_adgroups", acct, {"campaign_ids": [x["id"] for x in out[:100]], "page_size": 1000}).get("list") or []:
                if isinstance(g, dict) and re.fullmatch(r"[0-9]{4,25}", str(g.get("campaign_id") or "")): gb.setdefault(str(g["campaign_id"]), []).append(g)
            for x in out:
                st = [(adg_state(g.get("secondary_status")), g) for g in gb.get(x["id"], [])]
                if st:
                    (state, lab), g = next((y for y in st if y[0][0] == "rejected"), None) or next((y for y in st if y[0][0] == "review"), None) or st[0]
                    x["review"] = state; x["review_label"] = lab
                    if state == "rejected": x["review_reason"] = adg_reason(g)
        except Exception: pass
    rank = {"on": 0, "warn": 1, "wait": 2, "off": 3, "done": 4}
    out.sort(key=lambda x: (rank.get(x["code"], 5), -(x["spend"] or 0)))
    cnt = lambda k: len([x for x in out if x["code"] == k])
    return {"updated": (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"), "currency": str(currency or "")[:3], "total": len(out), "on": cnt("on"), "off": cnt("off") + cnt("done"),
            "other": len(out) - cnt("on") - cnt("off") - cnt("done"), "metrics": metrics_ok, "truncated": len(out) > 100, "items": out[:100], "gone": gone_ids}


_OV_CACHE, OV_TTL, OV_MAX_ACCTS = {}, 90.0, 12


def read_account_overview(deps, rctx, tid, a, now=time.time):
    """v140: ملخص حساب تيك توك كامل (كل الحملات مو بس اللي من الموقع) من القراءة الحية. كاش 90 ثانية. الفشل = {'err'} (ما نخترع أرقام)."""
    key = (str(tid), str(a.get("id"))); hit = _OV_CACHE.get(key)
    if hit and now() - hit[0] < OV_TTL: return hit[1]
    row = {"id": str(a.get("id")), "name": scrub(a.get("name") or a.get("id"), 40), "cur": str(a.get("currency") or "")[:3]}
    try:
        r = read_campaigns(deps, rctx, a["id"], a.get("currency"), now=None, today=True)
    except Exception as e:
        row["err"] = scrub(e, 80); return row      # الفشل ما ينخزّن بالكاش
    live = [x for x in r.get("items", []) if x.get("code") != "gone"]
    sel = {"active": [], "paused": [], "ended": [], "today": [], "other": []}
    for x in live:
        c = x.get("code")
        (sel["active"] if c == "on" else sel["paused"] if c == "off" else sel["ended"] if c == "done" else sel["other"]).append(x)
        if c == "on" or (x.get("spend_today") or 0) > 0: sel["today"].append(x)
    ts = sum(float(x.get("spend_today") or 0) for x in live)
    row.update({"total": len(live), "truncated": bool(r.get("truncated")), "metrics": bool(r.get("metrics")), "today_spend": ts if r.get("metrics") else None,
                "n": {k: len(v) for k, v in sel.items()}, "names": {k: [(x["name"], x.get("spend_today")) for x in v] for k, v in sel.items()}})
    _OV_CACHE[key] = (now(), row)
    if len(_OV_CACHE) > 400:
        for k in sorted(_OV_CACHE, key=lambda k_: _OV_CACHE[k_][0])[:100]: _OV_CACHE.pop(k, None)
    return row


def account_overview(deps, ctx, tid, text="", now=time.time):
    """حسابات تيك توك المفعّلة (ويحصرها باللي ذكرها العميل بالاسم لو ذكر) ← (rows, notes)."""
    from concurrent.futures import ThreadPoolExecutor
    accts = [a for a in (ctx.get("accounts") or []) if isinstance(a, dict) and a.get("platform", "tiktok") not in ("meta", "snapchat") and re.fullmatch(r"[0-9]{5,25}", str(a.get("id") or ""))]
    nt = campaign_nlu.norm(text); named = [a for a in accts if len(campaign_nlu.norm(a.get("name"))) >= 3 and campaign_nlu.norm(a.get("name")) in nt]
    notes = []
    if named: accts = named
    if len(accts) > OV_MAX_ACCTS: notes.append("قريت أول %d حساب من %d." % (OV_MAX_ACCTS, len(accts))); accts = accts[:OV_MAX_ACCTS]
    if any(a.get("platform") in ("meta", "snapchat") for a in (ctx.get("accounts") or [])) and not named: notes.append("فيسبوك/سناب: أقرأ فقط الحملات المرفوعة من الموقع (اكتب «كل حملاتي»).")
    if not accts: return [], notes
    rctx = read_ctx(deps, tid)
    with ThreadPoolExecutor(max_workers=4) as ex: rows = list(ex.map(lambda a_: read_account_overview(deps, rctx, tid, a_, now=now), accts))
    return rows, notes


def format_overview(rows, notes, state="all"):
    """نص حتمي (كله من الكود) لملخص الحسابات. state ∈ all|active|paused|ended|today."""
    if not rows: return "ما لقيت حساب تيك توك مفعّل بحسابك. اربطه من اللوحة وارجع." + ((" " + " ".join(notes)) if notes else "")
    ttl = {"all": "📊 حملاتك بكل حساب (مباشرة من تيك توك)", "active": "🟢 الحملات النشطة", "paused": "⏸ الحملات الموقوفة", "ended": "🏁 الحملات المنتهية", "today": "📅 حملات اليوم (شغّالة أو صرفت اليوم)"}.get(state, "📊 حملاتك")
    out, tot, bad = [ttl + ":"], 0, []
    for r in rows:
        if r.get("err"): bad.append(r["name"]); continue
        n = r["n"]
        if state == "all":
            parts = ["🟢 %d شغّالة" % n["active"], "⏸ %d موقوفة" % n["paused"], "🏁 %d منتهية" % n["ended"]] + (["⚠️ %d تحتاج انتباه/قيد المراجعة" % n["other"]] if n["other"] else [])
            out.append("• %s: %d حملة — %s" % (r["name"], r["total"], " · ".join(parts)) + ((" — صرف اليوم " + _fmt_money(r["today_spend"], r["cur"])) if r.get("today_spend") else ""))
            tot += r["total"]; continue
        lst = r["names"][state]
        tot += len(lst)
        if not lst: continue
        shown = ["«%s»%s" % (nm, (" (%s)" % _fmt_money(sp, r["cur"])) if state == "today" and sp else "") for nm, sp in lst[:12]]
        out.append("• %s: %d — %s%s" % (r["name"], len(lst), "، ".join(shown), (" … و%d أخرى" % (len(lst) - 12)) if len(lst) > 12 else ""))
    if len(out) == 1: out.append("ما لقيت حملات بهالحالة بحساباتك.")
    elif len(rows) > 1 and not bad: out.append("المجموع: %d حملة." % tot)
    if bad: out.append("⚠️ ما كدرت أقرأ: " + "، ".join(bad) + " (جرّب بعد شوي).")
    return "\n".join(out + notes)[:2900]


def overview_context_line(tid, now=time.time):
    """سطر قصير لسياق الوكيل من الكاش الحي فقط (بدون قراءة جديدة)."""
    parts = []
    for (t, _a), (ts, r) in list(_OV_CACHE.items()):
        if t == str(tid) and now() - ts < 600 and r.get("n"): parts.append("%s: %d حملة (%d شغّالة، %d موقوفة)" % (r["name"], r["total"], r["n"]["active"], r["n"]["paused"]))
    return ("ملخص حسابات تيك توك الحي: " + " | ".join(parts[:8])) if parts else ""


def _find_adv(d, depth=0):
    """يدوّر على dict فيه بيانات المعلن (advertiser_id/balance/status) داخل رد تيك توك (قائمة أو تعشيش)."""
    if depth > 4: return None
    if isinstance(d, dict):
        if "advertiser_id" in d or "balance" in d or "status" in d: return d
        for v in d.values():
            r = _find_adv(v, depth + 1)
            if r: return r
    if isinstance(d, list):
        for v in d[:5]:
            r = _find_adv(v, depth + 1)
            if r: return r
    return None


def read_balance(deps, ctx, acct):
    """رصيد حساب تيك توك الإعلاني (قراءة فقط). الرقم اللي ما رجع = None (ما نخمّن)."""
    body = _call(deps, ctx, "tiktok.read_advertiser", acct, {})
    info = _find_adv(body) or {}
    bc = str(info.get("owner_bc_id") or ""); bc = bc if re.fullmatch(r"[0-9]{5,25}", bc) else ""
    return {"balance": _num(info.get("balance")), "currency": scrub(info.get("currency") or "", 5)[:3].upper(), "status": scrub(info.get("status") or "", 30), "bc_id": bc}


# ---- حارس الصرف لحملات الموقع على فيسبوك (v38، هجرة 100): نفس قواعد حارس تيك توك (p201): سعر الرسالة ≥0.30$ تنبيه، ≥0.40$ تنبيه ثاني، ≥0.50$ أو صرف ≥0.50$ بلا نتائج ← إيقاف (PAUSED فقط).
# الحارس ما يعيد التشغيل أبداً، ما يغيّر ميزانية ولا استهداف. الإيقاف عبر meta.set_status بـstatus=PAUSED فقط (بالكود)، ثم قراءة راجعة. فشل القراءة/الإيقاف = رسالة صريحة (ما في صمت).
GUARD_ALERTS = (0.30, 0.40); GUARD_STOP = 0.50; GUARD_MSG_ACTION = "onsite_conversion.messaging_conversation_started_7d"
GUARD_OPTIONAL_SINCE = "2026-12-17 12:45:00+00"      # p362: الحارس اختياري؛ الحملات قبل هذا الوقت تبقى محروسة
GUARD_ON_SQL = ("SELECT count(*) FROM web.actions a WHERE a.tenant_id = :'t'::uuid AND a.status = 'done' AND a.result->>'campaign_id' = :'c' "
                "AND a.kind IN ('tiktok_launch', 'meta_launch', 'snap_launch') AND (a.params->>'guard' = 'true' OR a.created_at < '" + GUARD_OPTIONAL_SINCE + "');")
GUARD_SEED_SQL = ("INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, name, objective, currency) "
                  "SELECT a.tenant_id, 'meta', a.ad_account, a.result->>'campaign_id', left(coalesce(a.params->>'name', ''), 80), coalesce(a.params->>'objective_key', 'whatsapp'), a.currency FROM web.actions a "
                  "WHERE a.kind = 'meta_launch' AND a.status = 'done' AND (a.params->>'guard' = 'true' OR a.created_at < '" + GUARD_OPTIONAL_SINCE + "') AND a.result->>'campaign_id' ~ '^[0-9]{5,25}$' AND a.created_at > now() - interval '30 days' ON CONFLICT DO NOTHING;\n"
                  "INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, name, objective, currency) "
                  "SELECT a.tenant_id, 'snapchat', a.ad_account, a.result->>'campaign_id', left(coalesce(a.params->>'name', ''), 80), CASE a.params->>'objective' WHEN 'vid' THEN 'engagement' ELSE 'traffic' END, a.currency FROM web.actions a "
                  "WHERE a.kind = 'snap_launch' AND a.status = 'done' AND (a.params->>'guard' = 'true' OR a.created_at < '" + GUARD_OPTIONAL_SINCE + "') AND a.result->>'campaign_id' ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' AND a.created_at > now() - interval '30 days' ON CONFLICT DO NOTHING;")
GUARD_LIST_SQL = ("SELECT jsonb_build_object('plat', platform, 'tenant_id', tenant_id, 'acct', ad_account, 'cid', campaign_id, 'name', name, 'obj', objective, 'cur', currency, 'level', last_level, 'stop_fails', stop_fails, 'read_fails', read_fails, 'read_notified', read_notified)::text "
                  "FROM web.camp_guard WHERE platform IN ('meta','snapchat') AND NOT stopped AND created_at > now() - interval '30 days' ORDER BY coalesce(checked_at, 'epoch'::timestamptz), campaign_id LIMIT 300;")
GUARD_UPD_SQL = ("UPDATE web.camp_guard SET last_level = :'lvl'::int, stopped = :'stopped'::boolean, stop_reason = nullif(:'why', ''), stop_fails = :'sf'::int, read_fails = :'rf'::int, read_notified = :'rn'::boolean, "
                 "last_spend_usd = nullif(:'sp', '')::numeric, last_results = nullif(:'rs', '')::numeric, checked_at = now(), updated_at = now() WHERE tenant_id = :'t'::uuid AND platform = :'p' AND campaign_id = :'c';")
GUARD_MSG_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', :'payload'::jsonb FROM web.users u WHERE u.tenant_id = :'t'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id);")
GUARD_OBJ_LABEL = {"whatsapp": "رسائل", "traffic": "نقرات", "engagement": "تفاعلات", "awareness": "—"}
GUARD_SNAP_LABEL = {"traffic": "سحبات", "engagement": "مشاهدات فيديو"}


def guard_usd(spend, cur):
    try: x = float(spend)
    except Exception: return None
    return round(x / 1555.0, 2) if cur == "IQD" else round(x, 2)


def guard_results(obj, row):
    """نتائج الحملة حسب الهدف من صف insights: رسائل (واتساب)، نقرات رابط (زيارات)، تفاعل (post_engagement). الوعي = None (ما في مقياس نتائج)."""
    acts = {str(a.get("action_type")): a.get("value") for a in (row.get("actions") or []) if isinstance(a, dict)}
    num = lambda v: (float(v) if v not in (None, "") else 0.0)
    try:
        if obj == "whatsapp": return num(acts.get(GUARD_MSG_ACTION))
        if obj == "traffic": return num(row.get("inline_link_clicks") if row.get("inline_link_clicks") not in (None, "") else acts.get("link_click"))
        if obj == "engagement": return num(acts.get("post_engagement"))
    except Exception: return None
    return None


def guard_decide(obj, spend_usd, results, level):
    """قرار الحارس (دالة صافية): يرجع {'act': None|'alert'|'stop', 'level', 'why', 'cost'}.
    رسائل: سعر الرسالة ≥0.50$ إيقاف، ≥0.40$ مستوى 2 تنبيه، ≥0.30$ مستوى 1 تنبيه؛ صرف ≥0.50$ بلا نتائج إيقاف. زيارات/تفاعل: فقط الصرف ≥0.50$ بلا نتائج. وعي: ما في إيقاف (ما في مقياس نتائج)."""
    if spend_usd is None: return {"act": None, "level": level, "why": "", "cost": None}
    cost = round(spend_usd / results, 2) if results else None
    if results is not None and results == 0 and spend_usd >= GUARD_STOP and obj != "awareness":
        return {"act": "stop", "level": level, "cost": None, "why": "صرفت %s$ بدون أي %s (الحد %s$)" % (_usd(spend_usd), {"whatsapp": "رسالة", "traffic": "نقرة", "engagement": "تفاعل"}.get(obj, "نتيجة"), _usd(GUARD_STOP))}
    if obj == "whatsapp" and cost is not None:
        if cost >= GUARD_STOP: return {"act": "stop", "level": level, "cost": cost, "why": "سعر الرسالة وصل %s$ (الحد %s$)" % (_usd(cost), _usd(GUARD_STOP))}
        lvl = 2 if cost >= GUARD_ALERTS[1] else 1 if cost >= GUARD_ALERTS[0] else 0
        if lvl > level: return {"act": "alert", "level": lvl, "cost": cost, "why": "سعر الرسالة وصل %s$ (التنبيه عند %s$، الإيقاف عند %s$)" % (_usd(cost), _usd(GUARD_ALERTS[lvl - 1]), _usd(GUARD_STOP))}
    return {"act": None, "level": level, "why": "", "cost": cost}


def guard_text(kind, c, d, spend_usd, results, extra=""):
    """رسالة الموظف الذكي: اسم الحملة، السبب، الصرف، النتائج، سعر النتيجة. صادقة: ما تدّعي إيقاف ما صار."""
    nm = scrub(c.get("name") or "حملة", 60); snap = c.get("plat") == "snapchat"; plat = "سناب شات" if snap else "فيسبوك/إنستغرام"
    lab = (GUARD_SNAP_LABEL if snap else GUARD_OBJ_LABEL).get(c.get("obj"), "نتائج"); own = "من صفحة «حملاتي» أو Snap Ads Manager" if snap else "من صفحة «حملاتي» أو من Ads Manager"; tail = "حساب …%s · حملة …%s" % (str(c.get("acct"))[-6:], str(c.get("cid"))[-6:])
    nums = "الصرف: %s$ · النتائج: %s (%s) · سعر النتيجة: %s" % (_usd(spend_usd), _usd(results) if results is not None else "؟", lab, ("%s$" % _usd(d.get("cost"))) if d.get("cost") else "—")
    if kind == "stop": return "⏸ توقفت حملتك «%s» (%s) تلقائياً.\nالسبب: %s.\n%s\n%s\nما أشغّلها ثانية تلقائياً؛ إذا تريدها شغّالة فعّلها بنفسك %s." % (nm, plat, d.get("why"), nums, tail, own)
    if kind == "alert": return "⚠️ حملتك «%s» (%s): %s.\n%s\n%s\nأتابعها، وإذا وصلت %s$ أوقفها تلقائياً." % (nm, plat, d.get("why"), nums, tail, _usd(GUARD_STOP))
    if kind == "stop_failed": return "⛔ حملتك «%s» (%s) وصلت حد الإيقاف (%s) لكن ما كدرت أطفيها%s.\n%s\nأطفيها بنفسك حالاً %s.\n%s" % (nm, plat, d.get("why"), (": " + extra) if extra else "", nums, own, tail)
    return "ℹ️ ما كدرت أقرأ نتائج حملتك «%s» (%s)%s. أنا أراقبها وأحاول من جديد؛ راقبها من المنصة بالوقت هذا.\n%s" % (nm, plat, (": " + extra) if extra else "", tail)


def _guard_rows(body):
    d = body.get("data") if isinstance(body, dict) else None
    return [x for x in (d if isinstance(d, list) else []) if isinstance(x, dict)]


DG_BILL_SQL = "SELECT web.dg_autorenew()::text;"
DG_BILL_MSG_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', :'payload'::jsonb FROM web.users u WHERE u.user_id = :'u'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id);")


def process_dg_billing(deps, out=print, now=time.time, every=3600):
    """v142: تجديد رسوم «المعلنين» تلقائياً من محفظة صاحب الحساب (كل ساعة). الرسالة للمالك: تم التجديد، أو الرصيد ما يكفي (مرة وحدة لكل دورة). يرجع True لو سوّى شي."""
    if now() - process_dg_billing.last < every: return False
    process_dg_billing.last = now()
    try: evs = json.loads(deps.psql(DG_BILL_SQL).strip() or "[]")
    except Exception as e: out("dg billing failed: %s" % scrub(e, 120)); return False
    did = False
    for e in evs if isinstance(evs, list) else []:
        if not (isinstance(e, dict) and UUID_RE.fullmatch(str(e.get("user_id") or ""))): continue
        lab = scrub(e.get("label"), 60); fee = "%g" % float(e.get("fee") or 0)
        body = ("🤝 تم تجديد المعلن «%s» شهر جديد وانخصم %s$ من محفظتك." % (lab, fee)) if e.get("kind") == "renewed" else ("⚠️ رصيد محفظتك ما يكفي لتجديد المعلن «%s» (%s$). اشحن الرصيد من صفحة «معلن على الحسابات الإعلانية» وإلا ينوقف." % (lab, fee))
        try: deps.psql(DG_BILL_MSG_SQL, {"u": str(e["user_id"]), "body": body, "payload": json.dumps({"kind": "alert"}, ensure_ascii=False)}); did = True
        except Exception as x: out("dg billing msg failed: %s" % scrub(x, 100))
    return did


process_dg_billing.last = 0.0


DG_GEV_SQL = "SELECT web.guard_event(:'id'::uuid, :'ev', :'d');"


def guard_event(deps, did, ev, detail, out=print):
    """v148: سجل الحارس للمدير فقط (web.guard_events). تسجيل فقط: فشله ما يغيّر قرار الحارس ولا يوقف الدورة."""
    try: deps.psql(DG_GEV_SQL, {"id": did, "ev": ev, "d": scrub(detail, 280)})
    except Exception as e: out("guard event failed: %s" % scrub(e, 100))


RS_BAL_TARGETS_SQL = "SELECT web.rs_bal_targets()::text;"
RS_BAL_SAVE_SQL = "SELECT web.rs_bal_save(:'o'::uuid, :'a', :'b'::jsonb);"


def read_bc_by_id(deps, ctx, acct, bc):
    """v159: رصيد Business Center معيّن (bc_id مأخوذ من owner_bc_id للحساب نفسه، مو من إعدادات العميل). قراءة فقط؛ الحقل غير المرجّع = None (ما نخمّن)."""
    if not (re.fullmatch(r"[0-9]{5,25}", str(bc)) and re.fullmatch(r"[0-9]{5,25}", str(acct))): raise RuntimeError("bc/account invalid")
    body = _call(deps, ctx, "tiktok.read_bc_balance", acct, {"bc_id": bc})
    info = body if isinstance(body, dict) else {}
    if not any(k in info for k in ("valid_account_balance", "account_balance", "cash_balance", "balance")): info = _find_adv({"x": body}) or info
    for k in ("valid_account_balance", "account_balance", "cash_balance", "balance"):
        if k in info and _num(info[k]) is not None: return {"balance": _num(info[k]), "currency": scrub(info.get("currency") or "", 5)[:3].upper()}
    return {"balance": None, "currency": ""}


def process_rs_bal(deps, out=print, now=time.time, every=600):
    """v152: رصيد حسابات الوكلاء (قراءة فقط من تيك توك): كل 10 دقايق يقرأ رصيد كل حساب مخصّص لوكيل ويخزّنه لصفحة «الرصيد» (مجموع كل وكالة). الرقم اللي ما رجع ما نخزّنه (يبقى آخر رقم معروف)، وما في أي كتابة لتيك توك."""
    if now() - process_rs_bal.last < every: return False
    process_rs_bal.last = now()
    try: tg = json.loads(deps.psql(RS_BAL_TARGETS_SQL).strip() or "[]")
    except Exception as e: out("rs bal targets failed: %s" % scrub(e, 120)); return False
    ctxs, jobs = {}, []
    for t in tg if isinstance(tg, list) else []:
        o, tid, acct = str(t.get("owner_user_id") or ""), str(t.get("tenant_id") or ""), str(t.get("ad_account") or "")
        if not (UUID_RE.fullmatch(o) and UUID_RE.fullmatch(tid) and re.fullmatch(r"[0-9]{5,25}", acct)): continue
        if tid not in ctxs:
            try: ctxs[tid] = read_ctx(deps, tid)
            except Exception as e: ctxs[tid] = None; out("rs bal ctx failed %s: %s" % (tid[:8], scrub(e, 100)))
        if ctxs[tid]: jobs.append((o, ctxs[tid], acct))
    if not jobs: return False
    from concurrent.futures import ThreadPoolExecutor
    def one(j):
        try: return read_balance(deps, j[1], j[2])
        except Exception as e: out("rs bal read failed %s: %s" % (j[2][-6:], scrub(e, 100))); return None
    with ThreadPoolExecutor(max_workers=4) as ex: res = list(ex.map(one, jobs))
    saved = 0; iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now())); bcs = {}
    for j, r in zip(jobs, res):      # v159: رصيد الوكالة الحقيقي عند الـBusiness Center (حساب تيك توك نفسه يقرأ 0): قراءة واحدة لكل (عميل، BC)؛ فشلها = نبقى على رصيد الحساب
        bc = str((r or {}).get("bc_id") or "") if isinstance(r, dict) else ""
        if not bc or (j[1], bc) in bcs: continue
        try: bcs[(j[1], bc)] = read_bc_by_id(deps, j[1], j[2], bc)
        except Exception as e: bcs[(j[1], bc)] = None; out("rs bc read failed %s: %s" % (bc[-6:], scrub(e, 100)))
    for j, r in zip(jobs, res):
        if not isinstance(r, dict) or r.get("balance") is None: continue
        v = {"balance": round(float(r["balance"]), 2), "currency": str(r.get("currency") or "USD")[:3], "status": str(r.get("status") or "")[:30], "at": iso}
        b = bcs.get((j[1], str(r.get("bc_id") or "")))
        if b and b.get("balance") is not None: v.update({"bc_id": str(r["bc_id"]), "bc_balance": round(float(b["balance"]), 2), "bc_currency": str(b.get("currency") or v["currency"])[:3]})
        try: deps.psql(RS_BAL_SAVE_SQL, {"o": j[0], "a": j[2], "b": json.dumps(v, ensure_ascii=False)}); saved += 1
        except Exception as e: out("rs bal save failed %s: %s" % (j[2][-6:], scrub(e, 100)))
    return saved > 0


process_rs_bal.last = 0.0


RS_CAMP_TARGETS_SQL = "SELECT web.rs_camp_targets()::text;"
RS_CAMP_SAVE_SQL = "SELECT web.rs_camp_save(:'r'::uuid, :'a', :'c'::jsonb);"


def process_rs_camps(deps, out=print, now=time.time, every=300):
    """v158: حملات الوكيل المباشرة (اللي رفعها من «ارفع حملة»): كل 5 دقايق يقرأ من تيك توك (قراءة فقط) حالة الموافقة والصرف والظهور ونتائج/رسائل واتساب لكل حملة ويخزّنها للوكيل صاحبها. قراءة واحدة لكل (عميل، حساب). فشل القراءة = ما نغيّر المخزّن؛ ما في أي كتابة لتيك توك."""
    if now() - process_rs_camps.last < every: return False
    process_rs_camps.last = now()
    try: tg = json.loads(deps.psql(RS_CAMP_TARGETS_SQL).strip() or "[]")
    except Exception as e: out("rs camps targets failed: %s" % scrub(e, 120)); return False
    cache, saved = {}, 0
    for t in tg if isinstance(tg, list) else []:
        try:
            rid, tid, acct = str(t.get("reseller_id") or ""), str(t.get("tenant_id") or ""), str(t.get("ad_account") or "")
            cids = [str(c) for c in (t.get("cids") or []) if re.fullmatch(r"[0-9]{5,25}", str(c))]; acts = t.get("acts") if isinstance(t.get("acts"), dict) else {}
            if not (UUID_RE.fullmatch(rid) and UUID_RE.fullmatch(tid) and re.fullmatch(r"[0-9]{5,25}", acct) and cids): continue
            key = (tid, acct)
            if key not in cache:
                try: cache[key] = read_campaigns(deps, read_ctx(deps, tid), acct, t.get("currency"), today=True, review=True)
                except Exception as e: cache[key] = None; out("rs camps read failed %s: %s" % (acct[-6:], scrub(e, 100)))
            rc = cache[key]
            if not rc or not rc.get("metrics"): continue
            by = {x.get("id"): x for x in rc.get("items") or [] if isinstance(x, dict)}
            rows = []
            for cid in cids:
                x = by.get(cid)
                if not x: continue
                rows.append({"id": cid, "aid": str(acts.get(cid) or "") if UUID_RE.fullmatch(str(acts.get(cid) or "")) else "", "name": scrub(x.get("name"), 80), "code": str(x.get("code") or "")[:10], "label": scrub(x.get("label") or "", 40),
                             "review": str(x.get("review") or "")[:12], "review_label": scrub(x.get("review_label") or "", 40), "review_reason": scrub(x.get("review_reason") or "", 200),
                             "spend": x.get("spend"), "spend_today": x.get("spend_today"), "impressions": x.get("impressions"), "clicks": x.get("clicks"), "results": x.get("results"),
                             "results_kind": "messages" if x.get("results_kind") == "messages" else "results", "cpr": x.get("cpr"), "currency": str(rc.get("currency") or "")[:3], "at": rc.get("updated")})
            if not rows: continue
            deps.psql(RS_CAMP_SAVE_SQL, {"r": rid, "a": acct, "c": json.dumps(rows, ensure_ascii=False)}); saved += 1
        except Exception as e: out("rs camps item failed: %s" % scrub(e, 120))
    return saved > 0


process_rs_camps.last = 0.0


DG_STAT_SQL = "SELECT web.dg_stat_targets()::text;"
DG_STAT_SAVE_SQL = "SELECT web.dg_stat_save(:'id'::uuid, :'stat'::jsonb, :'out'::boolean);"


def process_dg_spend(deps, out=print, now=time.time, every=300):
    """v144: حارس صرف «المعلنين»: كل 5 دقايق يقرأ صرف الحملات اللي رفعها كل معلن (أدمن) من تيك توك، يحفظ الأرقام للبطاقات، ولو الصرف الكلي >= رصيده
    يوقف حملاته الشغّالة ويبلّغ المالك. أي قراءة فاشلة = ما نغيّر شي (ما نوقف ولا نفتح بالتخمين). الإيقاف يتكرر كل دورة لحد ما تنوقف فعلاً."""
    if now() - process_dg_spend.last < every: return False
    process_dg_spend.last = now()
    try: tg = json.loads(deps.psql(DG_STAT_SQL).strip() or "[]")
    except Exception as e: out("dg spend targets failed: %s" % scrub(e, 120)); return False
    cache, acted = {}, False
    for t in tg if isinstance(tg, list) else []:
        try:
            did = str(t.get("delegate_id") or ""); tid = str(t.get("tenant_id") or ""); acct = str(t.get("ad_account") or "")
            cids = [c for c in (t.get("cids") or []) if re.fullmatch(r"[0-9]{5,25}", str(c))]
            if not (UUID_RE.fullmatch(did) and UUID_RE.fullmatch(tid) and UUID_RE.fullmatch(str(t.get("owner_user_id") or "")) and re.fullmatch(r"[0-9]{5,25}", acct) and cids): continue
            key = (tid, acct)
            if key not in cache:
                try: cache[key] = read_campaigns(deps, read_ctx(deps, tid), acct, t.get("currency"), today=True)
                except Exception as e: cache[key] = None; out("dg spend read failed %s: %s" % (did[:8], scrub(e, 100)))
            rc = cache[key]
            if not rc or not rc.get("metrics"): continue
            mine = [x for x in rc.get("items") or [] if x.get("id") in cids]
            if not mine: continue
            tot = round(sum(float(x.get("spend") or 0) for x in mine), 2)
            stat = {"spend_total": tot, "spend_today": round(sum(float(x.get("spend_today") or 0) for x in mine), 2), "campaigns": len(mine), "active": len([x for x in mine if x.get("code") == "on"]), "act": [x["id"] for x in mine if x.get("code") == "on"][:200],
                    "impressions": int(sum(float(x.get("impressions") or 0) for x in mine)), "results": int(sum(float(x.get("results") or 0) for x in mine)), "currency": str(rc.get("currency") or "USD")[:3],
                    "at": rc.get("updated")}
            allow = float(t.get("allowance") or 0); cur = stat["currency"]; conv = cur in ("USD", "IQD")      # v170: الدينار يتحوّل بنفس سعر الرفع (1555)؛ عملة ثانية ما نخمّن لها سعر
            dly = bool(t.get("daily_mode")); basis = guard_usd(stat["spend_today"] if dly else tot, cur) if conv else 0.0      # v156: يومي = نقارن صرف اليوم الفعلي؛ مفتوح (سقف 100000) = ما نوقف
            is_out = conv and 0 < allow < 100000 and basis >= allow
            st = (deps.psql(DG_STAT_SAVE_SQL, {"id": did, "stat": json.dumps(stat, ensure_ascii=False), "out": "true" if is_out else "false"}) or "").strip().splitlines()[-1:] or ["ok"]
            st = st[0]; lab = scrub(t.get("label"), 60); owner = str(t["owner_user_id"]); acted = acted or st != "ok"
            if not conv and now() - process_dg_spend.warned.get("c" + did, 0) > 86400:
                process_dg_spend.warned["c" + did] = now()
                try: deps.psql(DG_BILL_MSG_SQL, {"u": owner, "body": "ℹ️ حساب المعلن «%s» بعملة %s، فالإيقاف التلقائي عند سقف الصرف (بالدولار) مو مفعّل له. تابع صرفه من بطاقته أو من تيك توك." % (lab, stat["currency"]), "payload": json.dumps({"kind": "alert"}, ensure_ascii=False)}); acted = True
                except Exception as x: out("dg spend note failed: %s" % scrub(x, 100))
            if st == "cleared": guard_event(deps, did, "spend_cleared", "رجع الصرف تحت السقف%s (%s$ من %s$)." % (" اليومي" if dly else "", "%g" % basis, "%g" % allow), out)
            if not is_out: continue
            bad, paused, pnames = [], 0, []
            live = [x for x in mine if x.get("code") in ("on", "warn", "wait")]
            if live:
                raw = deps.psql(CTX_SQL.format(t=tid)); ctx, sep, _f = raw.rpartition("|")
                for x in live:
                    try:
                        if not sep or not ctx.strip(): raise RuntimeError("ctx")
                        set_platform_status(deps, ctx.strip(), "tiktok", acct, str(x["id"]), "PAUSED"); paused += 1; pnames.append(scrub(x.get("name"), 30) or str(x["id"])[-6:])
                    except Exception as e: bad.append(scrub(x.get("name"), 40)); out("dg spend pause failed %s: %s" % (str(x.get("id"))[-6:], scrub(e, 100)))
            if st == "new_out":
                guard_event(deps, did, "guard_paused", "وصل سقف الصرف%s (%s$ من %s$). %s" % (" اليومي" if dly else "", "%g" % basis, "%g" % allow, ("انوقفت %d حملة: %s" % (paused, "، ".join(pnames[:3]))) if paused else "ما كان عنده حملات شغّالة تنوقف."), out)
            warn_due = bool(bad) and now() - process_dg_spend.warned.get(did, 0) > 3600                      # فشل الإيقاف: تنبيه مرة بالساعة (مو كل 5 دقايق)
            if st == "new_out" or warn_due:
                if warn_due: guard_event(deps, did, "guard_pause_failed", "ما كدرت أوقف: %s (الصرف %s$ من %s$)" % ("، ".join(bad[:3]), "%g" % basis, "%g" % allow), out)
                if bad: process_dg_spend.warned[did] = now()
                body = "🛑 المعلن «%s» وصل سقف الصرف%s (%s$ من %s$). %s%s" % (lab, " اليومي" if dly else "", "%g" % basis, "%g" % allow, ("انوقفت %d حملة من حملاته. " % paused) if paused else "",
                        ("⚠️ ما كدرت أوقف: %s. أوقفها يدوياً من تيك توك." % "، ".join(bad)) if bad else ("ما يقدر يرفع أو يشغّل لحد باجر (رصيده يتجدد)." if dly else "ما يقدر يرفع أو يشغّل لحد ما ترفع رصيده."))
                try: deps.psql(DG_BILL_MSG_SQL, {"u": owner, "body": body, "payload": json.dumps({"kind": "alert"}, ensure_ascii=False)}); acted = True
                except Exception as x: out("dg spend msg failed: %s" % scrub(x, 100))
        except Exception as e: out("dg spend item failed: %s" % scrub(e, 120))
    return acted


process_dg_spend.last = 0.0
process_dg_spend.warned = {}


DG_REV_SQL = "SELECT web.dg_review_targets()::text;"
DG_REV_SAVE_SQL = "SELECT web.dg_review_save(:'id'::uuid, :'rv'::jsonb);"
REV_FINAL = ("active", "scheduled", "paused", "ended", "approved", "gone")
REV_KEY_RE = re.compile(r"reject|deny|(audit|review).*(reason|info|msg|message|detail)|(reason|info|msg|message|detail).*(audit|review)", re.I)


def adg_state(sec):
    """(حالة، نص عربي) من secondary_status لمجموعة الإعلان بتيك توك. بدون تخمين: أي شي غريب = unknown + النص الأصلي."""
    u = str(sec or "").upper()
    if "DELETE" in u: return "gone", "محذوفة"
    if re.search(r"DENY|REJECT", u): return "rejected", "مرفوضة"
    if "AUDIT" in u: return "review", "قيد المراجعة"
    if "TIME_DONE" in u: return "ended", "انتهت مدتها"
    if "NOT_START" in u: return "scheduled", "مقبولة وتبدأ بموعدها"
    if re.search(r"BALANCE|NOT_ENOUGH|EXCEED", u): return "approved", "مقبولة لكن الرصيد/الميزانية ما تكفي"
    if "DELIVERY_OK" in u: return "active", "نشطة وتعمل"
    if re.search(r"DISABLE|PAUSE", u): return "paused", "مقبولة لكنها متوقفة"
    return "unknown", scrub(sec or "غير معروفة", 30)


def adg_reason(g):
    """سبب الرفض لو تيك توك رجّعه ضمن حقول مجموعة الإعلان؛ غير هيك None (ما نخترع سبب)."""
    if not isinstance(g, dict): return None
    for k, v in g.items():
        if REV_KEY_RE.search(str(k)):
            t = ", ".join(str(x) for x in v if isinstance(x, (str, int))) if isinstance(v, list) else v if isinstance(v, str) else None
            t = scrub(t, 200) if t else None
            if t and not re.fullmatch(r"[A-Z_0-9 ]+_(DENY|REJECT|AUDIT)[A-Z_0-9]*", t.upper()): return t
    return None


def _rev_need(r, age):
    st = (r or {}).get("state")
    return st is None or st in ("submitted", "review", "unknown") or (st == "rejected" and age < 86400)


def process_dg_review(deps, out=print, now=time.time, every=45):
    """v145: بطاقة «حالة حملاتي» للمعلن: كل دقيقتين نقرأ حالة مجموعة الإعلان (مراجعة/نشطة/مرفوضة) للحملات اللي ما استقرت حالتها، نحفظها، ونبلّغ المالك عند الانتقال لنتيجة (نشطة/مرفوضة). فشل القراءة = ما نغيّر شي."""
    import datetime
    if now() - process_dg_review.last < every: return False
    process_dg_review.last = now()
    try: tg = json.loads(deps.psql(DG_REV_SQL).strip() or "[]")
    except Exception as e: out("dg review targets failed: %s" % scrub(e, 120)); return False
    acted = False; stamp = datetime.datetime.fromtimestamp(now(), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for t in tg if isinstance(tg, list) else []:
        try:
            did = str(t.get("delegate_id") or ""); tid = str(t.get("tenant_id") or ""); acct = str(t.get("ad_account") or ""); owner = str(t.get("owner_user_id") or "")
            if not (UUID_RE.fullmatch(did) and UUID_RE.fullmatch(tid) and UUID_RE.fullmatch(owner) and re.fullmatch(r"[0-9]{5,25}", acct)): continue
            rv = t.get("reviews") if isinstance(t.get("reviews"), dict) else {}
            ls = [l for l in (t.get("launches") or []) if isinstance(l, dict) and re.fullmatch(r"[0-9]{5,25}", str(l.get("cid") or ""))]
            pend = [l for l in ls if _rev_need(rv.get(str(l["cid"])), int(l.get("age_s") or 0))]
            if not pend: continue
            groups = {}
            try:
                body = _call(deps, read_ctx(deps, tid), "tiktok.read_adgroups", acct, {"campaign_ids": [str(l["cid"]) for l in pend[:15]], "page_size": 100})
                for g in body.get("list") or []:
                    if isinstance(g, dict) and re.fullmatch(r"[0-9]{5,25}", str(g.get("campaign_id") or "")): groups.setdefault(str(g["campaign_id"]), []).append(g)
            except Exception as e: out("dg review read failed %s: %s" % (did[:8], scrub(e, 100))); continue
            new = {str(l["cid"]): rv[str(l["cid"])] for l in ls if isinstance(rv.get(str(l["cid"])), dict)}; changed = False; lab = scrub(t.get("label"), 60)
            for l in pend:
                cid = str(l["cid"]); age = int(l.get("age_s") or 0); prev = new.get(cid); gs = groups.get(cid) or []
                if not gs:
                    if prev is None: new[cid] = {"state": "submitted", "label": "انرفعت وبانتظار تيك توك", "name": scrub(l.get("name"), 80), "usd": l.get("usd"), "since": stamp}; changed = True
                    continue
                sts = [(adg_state(g.get("secondary_status")), g) for g in gs]
                pick = next((x for x in sts if x[0][0] == "rejected"), None) or next((x for x in sts if x[0][0] == "review"), None) or sts[0]
                (state, label), g = pick; reason = adg_reason(g) if state == "rejected" else None
                if prev and prev.get("state") == state and prev.get("reason") == reason: continue
                new[cid] = {"state": state, "label": label, "name": scrub(l.get("name"), 80), "usd": l.get("usd"), "since": stamp, "reason": reason, "raw": scrub(g.get("secondary_status"), 40)}; changed = True
                guard_event(deps, did, {"review": "camp_review", "rejected": "camp_rejected", "active": "camp_ok", "scheduled": "camp_ok", "approved": "camp_ok"}.get(state, "camp_state"),
                            "«%s»: %s%s" % (scrub(l.get("name"), 60) or cid[-6:], label, (" — السبب: %s" % reason) if state == "rejected" and reason else (" — تيك توك ما رجّع السبب." if state == "rejected" else "")), out)
                moved = (prev and prev.get("state") in ("submitted", "review") or (prev is None and age < 21600)) and state in ("active", "scheduled", "rejected")
                if moved:
                    nm = scrub(l.get("name"), 60) or cid[-6:]
                    body_m = ("✅ حملة «%s» للمعلن «%s» انقبلت من تيك توك: %s." % (nm, lab, label)) if state != "rejected" else ("🚫 حملة «%s» للمعلن «%s» انرفضت من تيك توك.%s" % (nm, lab, (" السبب: %s" % reason) if reason else " تيك توك ما رجّع السبب بالـAPI؛ شوفه من إدارة الإعلانات."))
                    try: deps.psql(DG_BILL_MSG_SQL, {"u": owner, "body": body_m, "payload": json.dumps({"kind": "alert"}, ensure_ascii=False)})
                    except Exception as x: out("dg review msg failed: %s" % scrub(x, 100))
            keep = {str(l["cid"]) for l in ls}; new = {k: v for k, v in new.items() if k in keep}
            if changed:
                deps.psql(DG_REV_SAVE_SQL, {"id": did, "rv": json.dumps(new, ensure_ascii=False)}); acted = True
        except Exception as e: out("dg review item failed: %s" % scrub(e, 120))
    return acted


process_dg_review.last = 0.0


def process_guard(deps, out=print, now=time.time, every=300):
    """دورة حارس فيسبوك (كل 5 دقايق): يزرع حملات الموقع، يقرأ insights لكل حساب، يقرر، يوقف، يبلّغ. يرجع True لو سوّى شي."""
    if now() - process_guard.last < every: return False
    process_guard.last = now()
    try: deps.psql(GUARD_SEED_SQL)
    except Exception as e: out("guard seed failed: %s" % scrub(e, 120)); return False
    try: rows = [json.loads(x) for x in deps.psql(GUARD_LIST_SQL).splitlines() if x.strip()]
    except Exception as e: out("guard list failed: %s" % scrub(e, 120)); return False
    by = {}; snap_n = 0
    for r in rows:
        plat = r.get("plat") if r.get("plat") in ("meta", "snapchat") else "meta"; r["plat"] = plat
        if not UUID_RE.fullmatch(str(r.get("tenant_id") or "")): continue
        if plat == "meta" and not (re.fullmatch(r"act_[0-9]{5,25}", str(r.get("acct") or "")) and re.fullmatch(r"[0-9]{5,25}", str(r.get("cid") or ""))): continue
        if plat == "snapchat":
            if not (UUID_RE.fullmatch(str(r.get("acct") or "")) and UUID_RE.fullmatch(str(r.get("cid") or ""))) or snap_n >= SNAP_PER_CYCLE: continue
            snap_n += 1
        by.setdefault((r["tenant_id"], plat, r["acct"]), []).append(r)
    did = False
    for (tid, plat, acct), cs in by.items():
        err = ""; ins = {}; ctx = ""
        try:
            ctx = read_ctx(deps, tid)
            if plat == "meta":
                body = _call(deps, ctx, "meta.read_insights", acct, {"fields": "campaign_id,campaign_name,spend,actions,inline_link_clicks", "date_preset": "last_30d", "level": "campaign", "limit": 500})
                ins = {str(x.get("campaign_id")): x for x in _guard_rows(body)}
        except Exception as e: err = scrub(e, 120)
        for c in cs:
            row, cerr = ins.get(c["cid"]), err
            if plat == "snapchat" and not err:
                try: row = snap_row(_call(deps, ctx, "snapchat.stats", "", {"oid": c["cid"], "granularity": "TOTAL", "fields": "impressions,swipes,spend,video_views"}))
                except Exception as e: cerr = scrub(e, 120)
            try: did = _guard_one(deps, ctx if not cerr else "", c, row, cerr, out) or did
            except Exception as e: out("guard error %s: %s" % (c["cid"][-6:], scrub(e, 120)))
    return did


process_guard.last = 0.0
SNAP_PER_CYCLE = 40      # أقصى عدد حملات سناب تنقرأ بالدورة الواحدة (كل قراءة نداء Broker)


def snap_row(body):
    """صف الحارس من رد snapchat.stats (TOTAL): spend بالميكرو → وحدة العملة، results حسب الهدف. ما رجع صرف = None (ما في صرف بعد)."""
    st = None
    if isinstance(body, dict):
        for key, it in (("total_stats", "total_stat"), ("timeseries_stats", "timeseries_stat")):
            for x in body.get(key) or []:
                v = (x or {}).get(it) or {}
                if isinstance(v.get("stats"), dict): st = v["stats"]
                elif isinstance(v.get("timeseries"), list):
                    acc = {}
                    for t in v["timeseries"]:
                        for k, val in ((t or {}).get("stats") or {}).items():
                            try: acc[k] = acc.get(k, 0) + float(val)
                            except Exception: pass
                    st = acc or None
                if st: break
            if st: break
    if not st: return None
    try: spend = float(st.get("spend") or 0) / 1_000_000.0
    except Exception: return None
    num = lambda k: float(st.get(k) or 0)
    return {"spend": spend, "swipes": num("swipes"), "video_views": num("video_views")}


def _guard_one(deps, ctx, c, row, err, out):
    tid, cid = c["tenant_id"], c["cid"]; plat = c.get("plat") if c.get("plat") in ("meta", "snapchat") else "meta"; lvl = int(c.get("level") or 0); sf = int(c.get("stop_fails") or 0); rf = int(c.get("read_fails") or 0); rn = bool(c.get("read_notified"))
    def save(level, stopped, why="", sp=None, rs=None, sfn=None, rfn=None, rnn=None):
        deps.psql(GUARD_UPD_SQL, {"lvl": str(level), "stopped": "true" if stopped else "false", "why": why, "sf": str(sf if sfn is None else sfn), "rf": str(rf if rfn is None else rfn), "rn": "true" if (rn if rnn is None else rnn) else "false",
                                  "sp": "" if sp is None else str(sp), "rs": "" if rs is None else str(rs), "t": tid, "c": cid, "p": plat})
    def say(kind, d, sp, rs, extra=""):
        deps.psql(GUARD_MSG_SQL, {"t": tid, "body": guard_text(kind, c, d, sp, rs, extra), "payload": json.dumps({"kind": "stop" if kind in ("stop", "stop_failed") else "alert", "campaigns": [cid]}, ensure_ascii=False)})
    if row is None:       # ما رجع صف: إما ما في صرف بعد (طبيعي بأول دقايق) أو فشلت القراءة
        if err:
            rf += 1
            if rf >= 3 and not rn: say("unreadable", {}, None, None, err); save(lvl, False, rfn=rf, rnn=True); return True
            save(lvl, False, rfn=rf); return False
        save(lvl, False, rfn=0); return False
    if plat == "snapchat": sp = guard_usd(row.get("spend"), c.get("cur")); rs = row.get("video_views") if c.get("obj") == "engagement" else row.get("swipes")
    else: sp = guard_usd(row.get("spend"), c.get("cur")); rs = guard_results(c.get("obj"), row)
    d = guard_decide(c.get("obj"), sp, rs, lvl)
    if d["act"] == "stop":
        ok, why = guard_pause(deps, ctx, c)
        if ok: say("stop", d, sp, rs); save(lvl, True, d["why"], sp, rs, sfn=0, rfn=0); out("guard stopped %s (%s)" % (cid[-6:], d["why"][:40])); return True
        sf += 1
        if sf in (1, 5): say("stop_failed", d, sp, rs, why)
        save(lvl, False, "", sp, rs, sfn=sf, rfn=0); out("guard pause failed %s: %s" % (cid[-6:], why[:60])); return True
    if d["act"] == "alert": say("alert", d, sp, rs); save(d["level"], False, "", sp, rs, rfn=0); out("guard alert %s level %d" % (cid[-6:], d["level"])); return True
    save(lvl, False, "", sp, rs, rfn=0); return False


def guard_pause(deps, ctx, c):
    """يوقف حملة فيسبوك (PAUSED فقط) ثم يقرأ حالتها. يرجع (نجح، سبب الفشل). ما نثق برد الإيقاف وحده: نقرأ effective_status."""
    cid, acct = c["cid"], c["acct"]
    if c.get("plat") == "snapchat":
        try: _call(deps, ctx, "snapchat.set_status", "", {"account_id": acct, "campaign_id": cid, "status": "PAUSED"})
        except Exception as e: return False, scrub(e, 100)
        return True, ""
    try: _call(deps, ctx, "meta.set_status", acct, {"oid": cid, "status": "PAUSED"})
    except Exception as e: return False, scrub(e, 100)
    try:
        st = str(_call(deps, ctx, "meta.get_object", acct, {"oid": cid, "fields": "effective_status"}).get("effective_status") or "")
        if st and st != "PAUSED" and "PAUSED" not in st: return False, "الحالة بعد الإيقاف: " + scrub(st, 30)
    except Exception: pass         # فشل القراءة الراجعة ما يلغي نجاح الإيقاف (رد set_status نفسه نجح)
    return True, ""


# ---- تعبئة اسم/عملة حسابات تيك توك الناقصة (v38): حساب بلا عملة ما ينرفع عليه («عملة غير مدعومة»). قراءة tiktok.read_advertiser ثم تحديث الحقول الفاضية فقط (ما نغيّر قيمة موجودة).
BACKFILL_SQL = ("SELECT jsonb_build_object('tenant_id', a.tenant_id, 'acct', a.external_id)::text FROM core.ad_accounts a JOIN web.users u ON u.tenant_id = a.tenant_id "
                "WHERE a.platform::text = 'tiktok' AND a.unlinked_at IS NULL AND a.enabled AND a.external_id ~ '^[0-9]{5,25}$' AND (coalesce(a.currency, '') = '' OR coalesce(a.name, '') IN ('', a.external_id)) "
                "GROUP BY a.tenant_id, a.external_id ORDER BY a.external_id LIMIT 20;")
BACKFILL_UPD_SQL = ("UPDATE core.ad_accounts SET name = CASE WHEN coalesce(name, '') IN ('', external_id) AND :'n' <> '' THEN :'n' ELSE name END, "
                    "currency = CASE WHEN coalesce(currency, '') = '' AND :'c' IN ('USD','IQD') THEN :'c' ELSE currency END "
                    "WHERE tenant_id = :'t'::uuid AND platform::text = 'tiktok' AND external_id = :'a' AND unlinked_at IS NULL;")
_BACKFILL_TRIED = {}


def read_adv_meta(deps, ctx, acct):
    """(اسم، عملة) المعلن من tiktok.read_advertiser (قراءة فقط). الناقص = ''."""
    info = _find_adv(_call(deps, ctx, "tiktok.read_advertiser", acct, {})) or {}
    return scrub(info.get("name") or info.get("advertiser_name") or "", 80).strip(), scrub(info.get("currency") or "", 5)[:3].upper()


def process_backfill(deps, out=print, now=time.time, retry=600):
    """يعبّي اسم/عملة حساب ناقص واحد بكل دورة (كل حساب نجرّبه مرة كل 10 دقايق). يرجع True لو لقى شي."""
    rows = [r for r in deps.psql(BACKFILL_SQL).splitlines() if r.strip()]
    for raw in rows:
        try: j = json.loads(raw)
        except Exception: continue
        tid, acct = str(j.get("tenant_id") or ""), str(j.get("acct") or "")
        if not (UUID_RE.fullmatch(tid) and re.fullmatch(r"[0-9]{5,25}", acct)) or now() - _BACKFILL_TRIED.get(acct, 0) < retry: continue
        _BACKFILL_TRIED[acct] = now()
        try:
            n, c = read_adv_meta(deps, read_ctx(deps, tid), acct)
            if not n and c not in ("USD", "IQD"): out("backfill %s: nothing readable" % acct[-6:]); return True
            deps.psql(BACKFILL_UPD_SQL, {"n": n, "c": c, "t": tid, "a": acct}); out("backfill %s name=%s cur=%s" % (acct[-6:], bool(n), c or "-"))
        except Exception as e: out("backfill failed %s: %s" % (acct[-6:], scrub(e, 120)))
        return True
    return False


BC_SQL = ("SELECT coalesce((SELECT btrim(f.bc_id::text) FROM api.fund_settings(:'ctx') f LIMIT 1), '') || '|' || coalesce((SELECT a.external_id FROM core.ad_accounts a WHERE a.tenant_id = :'tid'::uuid AND a.platform::text = 'tiktok' "
          "AND a.enabled AND a.unlinked_at IS NULL ORDER BY a.external_id LIMIT 1), '');")


def read_bc_balance(deps, ctx, tid):
    """رصيد الـBusiness Center (الوكالة): نفس مصدر أمر /bcbalance (bc_id من api.fund_settings)، قراءة فقط. الحقول غير المرجّعة = None؛ أسماء المفاتيح تنسجل (بدون قيم) للتشخيص."""
    raw = (deps.psql(BC_SQL, {"ctx": ctx, "tid": tid}) or "").strip().splitlines()
    bc, _, acct = (raw[0] if raw else "|").partition("|")
    if not re.fullmatch(r"[0-9]{5,25}", bc): raise RuntimeError("الـBusiness Center مو مضبوط لحسابك.")
    if not re.fullmatch(r"[0-9]{5,25}", acct): raise RuntimeError("ما في حساب تيك توك مفعّل للقراءة.")
    body = _call(deps, ctx, "tiktok.read_bc_balance", acct, {"bc_id": bc})
    info = body if isinstance(body, dict) else {}
    if not any(k in info for k in ("valid_account_balance", "account_balance", "cash_balance", "balance")): info = _find_adv({"x": body}) or info
    pick = lambda *ks: next((_num(info[k]) for k in ks if k in info and _num(info[k]) is not None), None)
    return {"kind": "bc", "balance": pick("valid_account_balance", "account_balance", "cash_balance", "balance"), "frozen": pick("frozen_balance"), "currency": scrub(info.get("currency") or "", 5)[:3].upper(), "keys": sorted(str(k)[:30] for k in list(info)[:20])}


MENU_ACCTS_SQL = ("SELECT a.platform::text || '|' || a.external_id || '|' || coalesce(a.currency, '') FROM core.ad_accounts a WHERE a.tenant_id = :'tid'::uuid AND a.enabled AND a.unlinked_at IS NULL ORDER BY a.platform::text, a.external_id;")


def _fmt_money(v, cur):
    return ("{:,.0f} {}" if cur == "IQD" else "{:,.2f} {}").format(v, cur).strip()


def read_menu_balances(deps, ctx, tid):
    """أرصدة قائمة الموقع بثلاث حقول (فيسبوك/تيك توك/سناب شات). تيك توك: رصيد الـBusiness Center إذا مضبوط وإلا مجموع أرصدة الحسابات (أول 6)؛ فيسبوك: «المستحق» بالدولار (أول 6)؛ سناب: عدد الحسابات فقط (رصيده غير مقروء بعد). كل شي نصوص جاهزة، والمفقود «غير متاح» (ما نخمّن)."""
    from concurrent.futures import ThreadPoolExecutor
    rows = [l.split("|") for l in (deps.psql(MENU_ACCTS_SQL, {"tid": tid}) or "").splitlines() if l.count("|") == 2]
    tt = [r[1] for r in rows if r[0] == "tiktok" and re.fullmatch(r"[0-9]{5,25}", r[1])]; fb = [r[1] for r in rows if r[0] == "meta" and re.fullmatch(r"act_[0-9]{5,25}", r[1])]; sn = [r for r in rows if r[0] == "snapchat"]
    def safe(f, *a):
        try: return f(*a)
        except Exception as e: return e
    out = {}
    # تيك توك
    if not tt: out["tiktok"] = {"n": 0, "text": "غير مربوط"}
    else:
        bc = safe(read_bc_balance, deps, ctx, tid)
        if isinstance(bc, dict):
            out["tiktok"] = {"n": len(tt), "text": (_fmt_money(bc["balance"], bc["currency"]) + " (رصيد الوكالة)") if bc.get("balance") is not None else "غير متاح", "src": "bc"}
        elif isinstance(bc, RuntimeError) and "مو مضبوط" in str(bc):
            with ThreadPoolExecutor(max_workers=4) as ex: res = list(ex.map(lambda a: safe(read_balance, deps, ctx, a), tt[:6]))
            sums = {}
            for r in res:
                if isinstance(r, dict) and r.get("balance") is not None and r.get("currency"): sums[r["currency"]] = sums.get(r["currency"], 0) + r["balance"]
            t = " · ".join(_fmt_money(v, c) for c, v in sorted(sums.items()))
            out["tiktok"] = {"n": len(tt), "text": (t + (" (من أول 6 حسابات)" if len(tt) > 6 else "")) if t else "غير متاح", "src": "accounts"}
        else: out["tiktok"] = {"n": len(tt), "text": "غير متاح", "src": "bc"}
    # فيسبوك
    if not fb: out["meta"] = {"n": 0, "text": "غير مربوط"}
    else:
        with ThreadPoolExecutor(max_workers=4) as ex: res = list(ex.map(lambda a: safe(read_balance_meta, deps, ctx, a), fb[:6]))
        ok = [r for r in res if isinstance(r, dict)]; due = [r["due"] for r in ok if r.get("due") is not None]; bad = len([r for r in ok if str(r.get("status") or "").startswith("غير مسدّد")])
        parts = (["مستحق " + _fmt_money(sum(due), "USD")] if due else []) + (["%d غير مسدّد" % bad] if bad else [])
        out["meta"] = {"n": len(fb), "text": (" · ".join(parts) if parts else ("الرصيد من Ads Manager" if ok else "غير متاح")) + (" (من أول 6)" if len(fb) > 6 else ""), "src": "accounts"}
        cur_of = {r[1]: r[2] for r in rows if r[0] == "meta"}
        out["fbstats"] = safe(read_fb_stats, deps, ctx, [(a, cur_of.get(a, "")) for a in fb[:6]])      # صرف/رسائل/سعر الرسالة لبطاقة اللوحة؛ أي فشل = استثناء (البوابة تعرضه «غير متاح»)
        if isinstance(out["fbstats"], Exception): out["fbstats"] = None
    out["snap"] = {"n": len(sn), "text": ("%d حساب · الرصيد غير متاح بعد" % len(sn)) if sn else "غير مربوط"}
    return out


META_ACCT_STATUS = {1: "نشط", 2: "معطّل", 3: "غير مسدّد (مشكلة دفع)", 7: "قيد المراجعة", 9: "فترة سماح", 100: "إغلاق مؤقت", 101: "مغلق"}


def read_balance_meta(deps, ctx, acct):
    """حساب فيسبوك (قراءة فقط عبر meta.read_account): «balance» = المستحق (مو رصيد مسبق) و«amount_spent» = الصرف الكلي، بأصغر وحدة. نحوّلها للدولار فقط (÷100)؛ عملة ثانية = None لأن وحدتها غير مؤكدة (ما نعرض رقماً ممكن يكون غلط 100 مرة)."""
    body = _call(deps, ctx, "meta.read_account", acct, {"fields": "name,currency,account_status,balance,amount_spent"})
    info = body if isinstance(body, dict) and ("currency" in body or "balance" in body or "account_status" in body) else (_find_adv({"x": body}) or {})
    cur = scrub(info.get("currency") or "", 5)[:3].upper(); st = _num(info.get("account_status"))
    def major(v):
        v = _num(v)
        return round(v / 100.0, 2) if v is not None and cur == "USD" else None
    return {"kind": "meta", "due": major(info.get("balance")), "spent": major(info.get("amount_spent")), "currency": cur, "status": META_ACCT_STATUS.get(int(st)) if st is not None and int(st) in META_ACCT_STATUS else (("حالة %d" % int(st)) if st is not None else "")}


FB_STATS_PERIODS = (("today", "today"), ("d7", "last_7d"))


def read_fb_stats(deps, ctx, accts):
    """أرقام فيسبوك (قراءة فقط عبر meta.read_insights) لكل حسابات العميل: الصرف بالدولار + عدد الرسائل (محادثات واتساب/ماسنجر المبدوءة) + سعر الرسالة، لـ«اليوم» و«آخر 7 أيام». accts = [(act_id, currency)]؛ عملة غير USD/IQD تُتجاهل (ما نخمّن التحويل). فترة ما انقرأت أي حساب منها = None (غير متاح)، ما نعرض صفر مخترع. ما فيها أي كتابة."""
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(a, cur, key, preset) for a, cur in accts if cur in ("USD", "IQD") for key, preset in FB_STATS_PERIODS]
    def one(j):
        a, cur, key, preset = j
        try:
            body = _call(deps, ctx, "meta.read_insights", a, {"fields": "spend,actions", "date_preset": preset, "level": "account", "limit": 50})
            sp = ms = 0.0
            for row in _guard_rows(body):
                sp += float(row.get("spend") or 0)
                ms += float(next((x.get("value") for x in (row.get("actions") or []) if isinstance(x, dict) and x.get("action_type") == GUARD_MSG_ACTION), 0) or 0)
            return key, guard_usd(sp, cur), ms, ""
        except Exception as e: return key, None, 0.0, scrub(e, 80)
    with ThreadPoolExecutor(max_workers=4) as ex: res = list(ex.map(one, jobs))
    out = {"n": len(accts), "errors": sorted({r[3] for r in res if r[3]})[:3]}
    for key, _ in FB_STATS_PERIODS:
        ok = [r for r in res if r[0] == key and r[1] is not None]
        if not ok: out[key] = None; continue
        sp = round(sum(r[1] for r in ok), 2); ms = int(sum(r[2] for r in ok))
        out[key] = {"spend": sp, "msgs": ms, "cost": (round(sp / ms, 2) if ms > 0 else None), "accounts": len(ok)}
    return out


def read_pages(deps, ctx, acct):
    """صفحات الهبوط (Instant Pages) المنشورة بالحساب: أسماء فقط (الـBroker يختار الصفحة بالاسم عبر page_name). شكل رد تيك توك غير مثبّت حياً، فنقرأ أول حقل اسم موجود، وما نخترع: لو ما طلع اسم نرجّع قائمة فاضية مع مفاتيح الحقول (للتشخيص)."""
    last = None; body = {}
    for params in ({"page": 1, "page_size": 100}, {}):
        try: body = _call(deps, ctx, "tiktok.read_instant_pages", acct, params); last = None; break
        except Exception as e: last = e
    if last is not None: raise last
    names, keys = [], set()
    for x in (body.get("list") or body.get("pages") or body.get("page_list") or []):
        if not isinstance(x, dict): continue
        keys |= set(str(k)[:30] for k in list(x)[:20])
        st = str(x.get("status") or x.get("page_status") or "")
        if st and not re.search(r"PUBLISH|ACTIVE|ENABLE|NORMAL", st, re.I): continue
        nm = next((str(x[k]).strip() for k in ("page_name", "title", "name", "page_title") if x.get(k) and str(x.get(k)).strip()), "")
        nm = scrub(nm, 80).strip()
        if nm and nm not in names: names.append(nm)
    return {"pages": names[:60], "raw_keys": sorted(keys)[:20], "total": len(names)}


def _norm_ar(t):
    t = str(t or "").lower().translate(AR_NORM)
    return re.sub(r"[ً-ٟـ]", "", t).strip()


AR_NORM = str.maketrans({"ة": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي", "ٱ": "ا"})


# كلمات عراقية/مكتوبة بالحروف العربية للمنتجات الشائعة ما موجودة بقاموس الأسواق (تضاف هنا بدون لمس القاموس المولَّد). مفتاح السوق → كلمات إضافية.
EXTRA_WORDS = {"mkp": ["كوزمتيك", "كوزمتك", "كوزماتيك", "كوزمتكس", "كوسمتك", "ميكاب", "ميك اب", "بيوتي", "مكياجات"], "bty": ["سكن كير", "سكنكير", "كريمات", "كريم", "ترطيب"], "prf": ["برفيوم", "برفان", "ريحه", "بخور"],
               "clo": ["فاشن", "فاشون", "تيشيرت", "بناطيل", "فساتين", "فستان"], "wom": ["عبايه", "عبايات", "عباءه", "عباءات", "حجاب", "ازياء"], "mob": ["موبايل", "هاتف", "تلفون", "تلفونات", "ايفون", "سامسونك"], "hair": ["شعر", "كيراتين", "شامبو", "صبغه"]}


def expand_seeds(q):
    """اسم المنتج → (اسم السوق، كلمات بحث إنكليزية لتيك توك). نطابق كلمات السوق (w) بعد توحيد العربي؛ لو ما تطابق نبحث بالكلمة نفسها (تنفع الإنكليزية). أقوى سوقين فقط."""
    from actions import markets
    nq = _norm_ar(q); scored = []
    for key, m in markets.MARKETS.items():
        best = 0
        for w in list(m["w"]) + EXTRA_WORDS.get(key, []):
            nw = _norm_ar(w)
            if nw and (nw == nq or (len(nw) >= 3 and nw in nq) or (len(nq) >= 3 and nq in nw)): best = max(best, len(nw) + (5 if nw == nq else 0))
        if best: scored.append((best, key))
    if not scored and len(nq) >= 4:      # تشابه إملائي (كتابة مختلفة لنفس الكلمة)
        import difflib
        words = {_norm_ar(w): key for key, m in markets.MARKETS.items() for w in list(m["w"]) + EXTRA_WORDS.get(key, []) if len(_norm_ar(w)) >= 4}
        near = difflib.get_close_matches(nq, list(words), n=1, cutoff=0.8)
        if near: scored.append((len(near[0]), words[near[0]]))
    scored.sort(reverse=True); seeds, labels = [], []
    for _, key in scored[:2]:
        m = markets.MARKETS[key]; labels.append(m["l"])
        for sd in m["d"][:3] + m["r"][:2] + m["n"][:2] + m["a"][:1]:
            if sd not in seeds: seeds.append(sd)
    if not re.search(r"[\u0600-\u06FF]", q) and q.lower() not in seeds: seeds.insert(0, q.lower())      # كلمة إنكليزية: نبدأ بها
    if not seeds: seeds = [q.lower()]
    return " + ".join(labels), seeds[:12]


def read_interests(deps, ctx, acct, q, workers=4):
    """بحث اهتمامات تيك توك (tiktok.recommend_interests، قراءة فقط): اسم المنتج يتوسّع لكلمات بحث إنكليزية من قاموس الأسواق (مثل كوزمتيك ← makeup, lipstick, skincare…) وتنجمع النتائج (حتى 60) بترتيب الأقرب أول.
    نرجّع فقط اللي رجّعه تيك توك بحالة EFFECTIVE (أو بدون حالة) بمعرّفه، بدون اختراع أو ترجمة. فشل كلمة وحدة ما يوقف الباقي؛ فشل الكل = خطأ صريح."""
    from concurrent.futures import ThreadPoolExecutor
    label, seeds = expand_seeds(q)

    def one(sd):
        try: return _call(deps, ctx, "tiktok.recommend_interests", acct, {"keywords": [sd], "language": "en", "limit": 12}), None
        except Exception as e: return {}, e
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex: outs = list(ex.map(one, seeds))      # الترتيب محفوظ
    items, seen, errs = [], set(), [e for _, e in outs if e is not None]
    for body, _ in outs:
        for x in (body.get("recommended_keywords") or []):
            if not isinstance(x, dict): continue
            i = str(x.get("keyword_id") or ""); st = str(x.get("status") or "")
            if not re.fullmatch(r"[0-9]{3,25}", i) or i in seen or (st and st != "EFFECTIVE"): continue
            nm = scrub(x.get("keyword") or "", 60).strip()
            if nm: seen.add(i); items.append({"id": i, "name": nm})
    if not items and errs and len(errs) == len(outs): raise errs[0]
    return {"query": q[:40], "market": label, "seeds": seeds, "items": items[:60], "total": len(items)}


def _ikey(x):
    return re.sub(r"[^0-9a-z\u0600-\u06FF]", "", str(x or "").lower())


def lookup_interests(deps, ctx, acct, names, workers=4):
    """v106: الموظف الذكي يترجم أسماء الاهتمامات (من رسالة العميل) لمعرّفات تيك توك: بحث tiktok.recommend_interests لكل اسم (قراءة فقط) ونقبل المطابق الحرفي فقط (بعد توحيد الحروف/المسافات)
    وبحالة EFFECTIVE. اللي ما تطابق = missing (ما نخمّن). فشل كل النداءات = خطأ صريح."""
    from concurrent.futures import ThreadPoolExecutor
    names = [str(x) for x in names][:20]

    def one(nm):
        lang = "ar" if re.search(r"[\u0600-\u06FF]", nm) else "en"
        try: return _call(deps, ctx, "tiktok.recommend_interests", acct, {"keywords": [nm], "language": lang, "limit": 12}), None
        except Exception as e: return {}, e
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex: outs = list(ex.map(one, names))
    found, missing, seen = [], [], set()
    for nm, (body, err) in zip(names, outs):
        hit = None
        for x in (body.get("recommended_keywords") or []):
            if not isinstance(x, dict): continue
            i = str(x.get("keyword_id") or ""); st = str(x.get("status") or "")
            if not re.fullmatch(r"[0-9]{3,25}", i) or (st and st != "EFFECTIVE"): continue
            kn = scrub(x.get("keyword") or "", 60).strip()
            if kn and _ikey(kn) == _ikey(nm): hit = {"id": i, "name": kn}; break
        if hit and hit["id"] not in seen: seen.add(hit["id"]); found.append(hit)
        elif not hit: missing.append(nm)
    if not found and outs and all(e is not None for _, e in outs): raise outs[0][1]
    return {"found": found, "missing": missing}


def read_meta_interests(deps, ctx, acct, q):
    """بحث اهتمامات فيسبوك (meta.suggest_interests، قراءة فقط): Broker يوسّع الكلمة (Gemini) ويبحث adinterest ويرجّع حتى 30 {id,name,size}. نسوي نداء ثاني بكلمات السوق (قاموس
    تيك توك نفسه: كوزمتيك → makeup, skin care…) لنزيد الخيارات، وندمج بلا تكرار. ما نرجّع إلا معرفات رقمية رجعها فيسبوك، وفشل أحد النداءين ما يوقف الثاني."""
    label, seeds = expand_seeds(q)
    queries = [q]
    extra = ", ".join(sd for sd in seeds[:3] if sd and sd.lower() != q.lower())[:110]
    if extra: queries.append(extra)
    items, seen, errs = [], set(), []
    for pr in queries:
        try: body = _call(deps, ctx, "meta.suggest_interests", acct, {"product": pr})
        except Exception as e: errs.append(e); continue
        lst = body.get("items") if isinstance(body.get("items"), list) else (body.get("data") or {}).get("items") if isinstance(body.get("data"), dict) else []
        for x in (lst or []):
            if not isinstance(x, dict): continue
            i = str(x.get("id") or "")
            if not re.fullmatch(r"[0-9]{4,25}", i) or i in seen: continue
            nm = scrub(x.get("name") or "", 80).strip()
            if not nm: continue
            sz = x.get("size"); sz = int(sz) if isinstance(sz, (int, float)) and not isinstance(sz, bool) and sz > 0 else 0
            seen.add(i); items.append({"id": i, "name": nm, "size": sz})
    if not items and errs and len(errs) == len(queries): raise errs[0]
    return {"query": q[:40], "market": label, "items": items[:60], "total": len(items)}


def _has_video(post):
    """v81: المنشور فيه فيديو/ريل؟ (مرفق media_type=video أو type فيه video، حتى بالمرفقات الفرعية)."""
    att = post.get("attachments") if isinstance(post.get("attachments"), dict) else {}
    stack = [x for x in (att.get("data") or []) if isinstance(x, dict)]
    while stack:
        x = stack.pop()
        if str(x.get("media_type") or "").lower() == "video" or "video" in str(x.get("type") or "").lower(): return True
        sub = x.get("subattachments") if isinstance(x.get("subattachments"), dict) else {}
        stack += [y for y in (sub.get("data") or []) if isinstance(y, dict)]
    return False


def read_page_videos(deps, ctx, acct, page_id):
    """v67/v81: فيديوهات الصفحة للاختيار (قراءة فقط): قائمة /videos (meta.list_page_videos) + منشورات الصفحة اللي فيها فيديو/ريل (meta.list_page_posts؛ الريلز غالباً ما تطلع بـ/videos). ندمج القائمتين ونشيل المكرر. فشل واحدة ما يلغي الثانية؛ فشل الاثنين = خطأ بنص الأولى. الرابط من permalink_url؛ منشور صورة/رابط غريب ما ينعرض."""
    items, seen_ids, seen_urls, errs = [], set(), set(), []

    def add(i, u, desc, created):
        if i in seen_ids or u in seen_urls: return
        t = scrub(desc or "", 90).strip(); t = " ".join(t.split())[:60]
        seen_ids.add(i); seen_urls.add(u); items.append({"id": i, "url": u[:300], "title": t, "created": str(created or "")[:10]})
    try:
        body = _call(deps, ctx, "meta.page_media", acct, {"oid": page_id, "kind": "videos", "fields": "id,description,created_time,permalink_url", "limit": 10})
        lst = body.get("data") if isinstance(body.get("data"), list) else (body.get("items") if isinstance(body.get("items"), list) else [])
        for x in lst:
            if not isinstance(x, dict): continue
            i = str(x.get("id") or "")
            if not re.fullmatch(r"[0-9]{5,25}", i): continue
            u = str(x.get("permalink_url") or "").strip()
            if u.startswith("/"): u = "https://www.facebook.com" + u
            if not launch.POST_RE.fullmatch(u): u = "https://www.facebook.com/%s/videos/%s/" % (page_id, i)
            add(i, u, x.get("description"), x.get("created_time"))
    except Exception as e: errs.append(e)
    try:
        body = _call(deps, ctx, "meta.page_media", acct, {"oid": page_id, "kind": "posts", "fields": "id,permalink_url,message,created_time,attachments", "limit": 25})
        lst = body.get("data") if isinstance(body.get("data"), list) else (body.get("items") if isinstance(body.get("items"), list) else [])
        for x in lst:
            if not isinstance(x, dict) or not _has_video(x): continue
            pid = str(x.get("id") or ""); i = re.sub(r"\D", "", pid.split("_")[-1])
            u = str(x.get("permalink_url") or "").strip()
            if u.startswith("/"): u = "https://www.facebook.com" + u
            if not re.fullmatch(r"[0-9]{5,25}", i) or not launch.POST_RE.fullmatch(u) or launch.PHOTO_POST_RE.search(u): continue
            add(i, u, x.get("message"), x.get("created_time"))
    except Exception as e: errs.append(e)
    if not items and errs: raise errs[0]      # p335: بلا نتائج ومعها خطأ (مثلاً ميتا ما أعطت توكن صفحة) ← نعرض السبب الحقيقي بدل «ماطلع شي»
    items.sort(key=lambda it: it["created"], reverse=True)
    return {"page": page_id, "items": items[:10], "total": len(items[:10])}


PIXEL_CODE_RE = re.compile(r"[A-Z0-9]{8,32}")      # كود بكسل تيك توك العام (نفس قاعدة web.lp_clean بهجرة 117)
PIXEL_EV_KEYS = ("optimization_event", "event_type", "event_name", "event_custom_name", "external_action")


def read_pixels(deps, ctx, acct):
    """v79c: بكسلات حساب تيك توك للعميل (tiktok.read_pixels، قراءة فقط). page_size <= 20 (حد تيك توك الحي)، حتى 3 صفحات. نخزّن فقط ما نحتاجه: رقم البكسل + اسم + كود البكسل العام + أسماء أحداثه (كما رجعت، بدون تخمين)."""
    items, seen, page, total_pages = [], set(), 1, 1
    while page <= min(3, total_pages):
        body = _call(deps, ctx, "tiktok.read_pixels", acct, {"page": page, "page_size": 20})
        lst = body.get("pixels") if isinstance(body.get("pixels"), list) else (body.get("list") if isinstance(body.get("list"), list) else [])
        pi = body.get("page_info") if isinstance(body.get("page_info"), dict) else {}
        try: total_pages = max(1, min(3, int(pi.get("total_page") or 1)))
        except (TypeError, ValueError): total_pages = 1
        for x in lst:
            if not isinstance(x, dict): continue
            pid = str(x.get("pixel_id") or "")
            if not re.fullmatch(r"[0-9]{5,25}", pid) or pid in seen: continue
            code = str(x.get("pixel_code") or "").strip().upper()
            evs, zero_n, made_n = [], [], []   # p356: حدث event_id=0 = غير منشأ فعلياً بالبكسل (تيك توك يرفضه كتحسين)
            for e in (x.get("events") or [])[:40]:
                if not isinstance(e, dict): continue
                zero = e.get("event_id") is not None and str(e.get("event_id")).strip() == "0"
                for k in PIXEL_EV_KEYS:
                    v = str(e.get(k) or "").strip()
                    if re.fullmatch(r"[A-Za-z0-9_]{2,40}", v):
                        if v not in evs: evs.append(v)
                        (zero_n if zero else made_n).append(v)
            unmade = [n for n in dict.fromkeys(zero_n) if n not in made_n]
            seen.add(pid)
            items.append({"id": pid, "name": " ".join(scrub(x.get("pixel_name") or x.get("name") or "", 90).split())[:60], "code": code if PIXEL_CODE_RE.fullmatch(code) else "",
                          "mode": scrub(x.get("pixel_setup_mode") or "", 30)[:20], "active": scrub(x.get("activity_status") or x.get("status") or "", 30)[:20], "events": evs[:20], "unmade": unmade[:20]})
        if not lst or len(lst) < 20: break
        page += 1
    return {"acct": acct, "items": items[:60], "total": len(items)}


# ---- سناب (هجرة 99): قوائم الاستهداف (محافظات العراق + فئات الاهتمام) ومكتبة فيديوات الحساب. قراءة فقط؛ كل الأسماء/المعرّفات من رد سناب نفسه.
SNAP_GOV = (("baghdad", "بغداد"), ("basra", "البصرة"), ("basrah", "البصرة"), ("ninev", "نينوى"), ("ninaw", "نينوى"), ("nainaw", "نينوى"), ("mosul", "نينوى"), ("erbil", "أربيل"), ("arbil", "أربيل"), ("irbil", "أربيل"), ("sulaym", "السليمانية"), ("sulaim", "السليمانية"),
            ("dohuk", "دهوك"), ("duhok", "دهوك"), ("dahuk", "دهوك"), ("kirkuk", "كركوك"), ("tamim", "كركوك"), ("anbar", "الأنبار"), ("babil", "بابل"), ("babylon", "بابل"), ("karbala", "كربلاء"), ("najaf", "النجف"), ("diyala", "ديالى"), ("wasit", "واسط"), ("maysan", "ميسان"),
            ("misan", "ميسان"), ("dhiqar", "ذي قار"), ("thiqar", "ذي قار"), ("muthanna", "المثنى"), ("qadis", "القادسية"), ("diwaniy", "القادسية"), ("salah", "صلاح الدين"), ("saladin", "صلاح الدين"), ("halabja", "حلبجة"))


def ar_gov(name):
    k = re.sub(r"[^a-z]", "", str(name or "").lower())
    for en, ar in SNAP_GOV:
        if en in k: return ar
    return scrub(name, 40)


def _snap_list(body, key):
    v = body.get(key) if isinstance(body, dict) else None
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def read_snap_target(deps, ctx):
    """محافظات العراق (snapchat.t_regions) + فئات الاهتمام (snapchat.t_interests، scls للعراق). فشل المحافظات = خطأ صريح؛ فشل الاهتمامات = قائمة فاضية مع ملاحظة (الحملة تنرفع بدون اهتمامات)."""
    body = _call(deps, ctx, "snapchat.t_regions", "", {"oid": "iq"}); regions, seen = [], set()
    for x in _snap_list(body, "targeting_dimensions"):
        r = x.get("region") if isinstance(x.get("region"), dict) else {}; i = str(r.get("id") or "")
        if re.fullmatch(r"[0-9]{1,12}", i) and i not in seen: seen.add(i); regions.append({"id": i, "name": ar_gov(r.get("name") or i)})
    if not regions: raise RuntimeError("سناب ما رجّع محافظات العراق.")
    interests, note = [], ""
    try:
        body = _call(deps, ctx, "snapchat.t_interests", "", {"oid": "scls", "country_code": "iq"}); seen = set()
        for x in _snap_list(body, "targeting_dimensions"):
            r = x.get("scls") if isinstance(x.get("scls"), dict) else {}; i = str(r.get("id") or "")
            if re.fullmatch(r"SLC_[0-9]{1,6}", i) and i not in seen:
                nm = scrub(r.get("name") or "", 60).strip()
                if nm: seen.add(i); interests.append({"id": i, "name": nm})
    except Exception as e: note = "ما قدرت أقرأ الاهتمامات: " + scrub(e, 100)
    return {"regions": regions[:60], "interests": interests[:400], "note": note}


def read_snap_media(deps, ctx, acct):
    """فيديوات مكتبة حساب سناب (snapchat.media_list): الجاهزة (READY) فقط، الأحدث أول (حتى 50)."""
    body = _call(deps, ctx, "snapchat.media_list", "", {"oid": acct, "limit": 100}); items = []
    for x in _snap_list(body, "media"):
        m = x.get("media") if isinstance(x.get("media"), dict) else x; i = str(m.get("id") or "")
        if not launch.UUID_RE.fullmatch(i): continue
        if str(m.get("type") or "VIDEO").upper() != "VIDEO": continue
        if str(m.get("media_status") or "READY").upper() != "READY": continue
        items.append({"id": i, "name": scrub(m.get("name") or "", 60).strip() or ("فيديو " + i[:8]), "created": scrub(m.get("created_at") or "", 25)})
    items.sort(key=lambda it: it["created"], reverse=True)
    return {"items": items[:50], "total": len(items)}


def process_wa_checks(deps, out=print):
    """فحص أرقام واتساب المطلوبة من صفحة «أرقام واتساب» (v62). قراءة فقط؛ الميزة مطفية افتراضياً فما في صفوف تنفحص."""
    return wa_numbers.process(deps, out, lambda tid: read_ctx(deps, tid), lambda ctx, op, acct, params: _call(deps, ctx, op, acct, params))


def process_reads(deps, out=print):
    """يعالج قراءة وحدة. يرجع True لو لقى شي."""
    deps.psql(READ_SWEEP_SQL)
    row = deps.psql(READ_CLAIM_SQL)
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: out("read claim parse failed"); return True
    rid, tid, kind, key = str(j.get("read_id") or ""), str(j.get("tenant_id") or ""), str(j.get("kind") or ""), str(j.get("key") or "")
    if not (UUID_RE.fullmatch(rid) and UUID_RE.fullmatch(tid)): out("bad read ids"); return True

    def fin(st, msg, res=None):
        try: deps.psql(READ_FINISH_SQL, {"st": st, "msg": msg[:300], "rid": rid, "res": json.dumps(res, ensure_ascii=False) if res is not None else ""})
        except Exception as e: out("read finish failed: %s" % scrub(e, 160))
    try:
        ctx = read_ctx(deps, tid)
        if kind == "campaigns" and re.fullmatch(r"[0-9]{5,25}", key):
            res = read_campaigns(deps, ctx, key, j.get("currency"), today=True, review=True); fin("done", "", res); out("read campaigns %s n=%d" % (rid[:8], res["total"]))
        elif kind == "interests" and re.fullmatch(r"[0-9]{5,25}", str(j.get("acct") or "")) and 2 <= len(key) <= 40:
            res = read_interests(deps, ctx, str(j["acct"]), key); fin("done", "", res); out("read interests %s n=%d" % (rid[:8], res["total"]))
        elif kind == "meta_interests" and re.fullmatch(r"act_[0-9]{5,25}", str(j.get("acct") or "")) and 2 <= len(key) <= 40:
            res = read_meta_interests(deps, ctx, str(j["acct"]), key); fin("done", "", res); out("read meta interests %s n=%d" % (rid[:8], res["total"]))
        elif kind == "page_videos" and re.fullmatch(r"[0-9]{5,25}", key) and re.fullmatch(r"act_[0-9]{5,25}", str(j.get("acct") or "")):
            res = read_page_videos(deps, ctx, str(j["acct"]), key); fin("done", "", res); out("read page videos %s n=%d" % (rid[:8], res["total"]))
        elif kind == "pixels" and re.fullmatch(r"[0-9]{5,25}", key):
            res = read_pixels(deps, ctx, key); fin("done", "", res); out("read pixels %s n=%d" % (rid[:8], res["total"]))
        elif kind == "snaptarget" and launch.UUID_RE.fullmatch(key):
            res = read_snap_target(deps, ctx); fin("done", "", res); out("read snaptarget %s regions=%d interests=%d" % (rid[:8], len(res["regions"]), len(res["interests"])))
        elif kind == "snapmedia" and launch.UUID_RE.fullmatch(key):
            res = read_snap_media(deps, ctx, key); fin("done", "", res); out("read snapmedia %s n=%d" % (rid[:8], res["total"]))
        elif kind == "menubal" and key == "all":
            res = read_menu_balances(deps, ctx, tid); fin("done", "", res); out("read menubal %s tt=%s fb=%s" % (rid[:8], res["tiktok"]["text"][:20], res["meta"]["text"][:20]))
        elif kind == "bcbalance" and key == "bc":
            res = read_bc_balance(deps, ctx, tid); fin("done", "", res); out("read bc balance %s ok=%s keys=%s" % (rid[:8], res["balance"] is not None, ",".join(res["keys"])[:100]))
        elif kind == "balance" and re.fullmatch(r"act_[0-9]{5,25}", key):
            res = read_balance_meta(deps, ctx, key); fin("done", "", res); out("read balance meta %s ok=%s" % (rid[:8], res["due"] is not None or bool(res["status"])))
        elif kind == "balance" and re.fullmatch(r"[0-9]{5,25}", key):
            res = read_balance(deps, ctx, key); fin("done", "", res); out("read balance %s ok=%s" % (rid[:8], res["balance"] is not None))
        elif kind == "pages" and re.fullmatch(r"[0-9]{5,25}", key):
            res = read_pages(deps, ctx, key); fin("done", "", res); out("read pages %s n=%d keys=%s" % (rid[:8], res["total"], ",".join(res["raw_keys"])[:80]))
        else: fin("failed", "نوع القراءة غير مدعوم بعد.")
    except subprocess.TimeoutExpired: fin("failed", "انتهت مهلة الانتظار من تيك توك. حاول بعد شوي.")
    except Exception as e: fin("failed", scrub(e, 200)); out("read failed %s: %s" % (rid[:8], scrub(e, 120)))
    return True


ASSIST_DOWN = "\n\n(الذكاء الاصطناعي مو متاح حالياً. حاول بعد شوي، وبقية الأوامر شغالة.)"


def redact_text(s):
    """قبل ما أي نص يطلع للذكاء الاصطناعي: نخفي أكواد Spark/توكنات والروابط والأرقام والإيميلات. القيم الأصلية تبقى عندنا فقط."""
    s = str(s or "").translate(assistant.AR)
    s = re.sub(r"https?://\S+", "<رابط>", s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<إيميل>", s)
    s = re.sub(r"\S+", lambda m: "<كود>" if assistant._looks_like_code(m.group(0)) else m.group(0), s)
    s = re.sub(r"(?:\+?964|0)?7[3-9][0-9]{8}", "<رقم>", s)
    s = re.sub(r"\d{9,}", "<رقم>", s)
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", s).strip()


def assist_context(ctx):
    """حقائق بسيطة عن العميل (من نظامنا) للذكاء الاصطناعي: أسماء الحسابات وعملاتها وقواعد الموقع. ما فيها أرقام حسابات ولا أسرار."""
    nm = lambda a: "%s (%s)" % (redact_text(a.get("name") or "بدون اسم")[:40], str(a.get("currency") or "؟")[:4])
    acc = ctx.get("accounts") or []; tt = [a for a in acc if a.get("platform") != "meta"]; fb = [a for a in acc if a.get("platform") == "meta"]
    L = []
    if tt: L.append("حسابات تيك توك (%d): %s" % (len(tt), "، ".join(nm(a) for a in tt[:45])))
    if fb: L.append("حسابات فيسبوك (%d): %s" % (len(fb), "، ".join(nm(a) for a in fb[:10])))
    aud = [redact_text(a.get("name"))[:30] for a in ((ctx.get("opts") or {}).get("audiences") or [])[:20] if isinstance(a, dict) and a.get("name")]
    if aud: L.append("جماهير محفوظة: " + "، ".join(aud))
    if ctx.get("camps_line"): L.append(redact_text(str(ctx["camps_line"]))[:400])
    L.append("قواعد الموقع: رفع تيك توك (محادثات واتساب / زيارات / عملاء محتملين / مبيعات) وفيسبوك (رسائل واتساب / زيارات / وعي / تفاعل). الميزانية إجمالية، الدولار = 1555 دينار، الحد 300$ بالرفعة. كل رفع يمر على بطاقة مراجعة وزر تأكيد. إيقاف الحملات بالاسم لتيك توك فقط.")
    return "\n".join(L)[:1800]


def ask_assist(deps, uid, tid, mid, text, ctx):
    """يرجع (نص، ok). النص من الذكاء الاصطناعي فقط للعرض؛ ما يدخل بأي مبلغ ولا مسودة رفع."""
    try: hist = json.loads(deps.psql(CHAT_HIST_SQL.format(u=uid, mid=int(mid))) or "[]")
    except Exception: hist = []
    h = []
    for x in hist[-8:] if isinstance(hist, list) else []:
        if isinstance(x, dict) and x.get("r") in ("u", "a"):
            tx = redact_text(x.get("t"))[:500]
            if tx: h.append({"r": x["r"], "t": tx})
    params = {"text": redact_text(text)[:800] or "."}
    c = assist_context(ctx)
    try: extra = json.loads(deps.psql(ASSIST_EXTRA_SQL, {"u": uid}) or "{}")
    except Exception: extra = {}
    try: mem = review.memory_line(json.loads(deps.psql(MEMORY_SQL, {"u": uid}) or "{}"))      # جدول ذاكرة العميل ممكن ما ينوجد قبل install: فشلها ما يمس الباقي
    except Exception: mem = ""
    c = review.compose_context(c, str(extra.get("digest") or ""), review.pick_notes(extra.get("notes"), text), mem)      # + ملخص آخر مراجعة + نصائح المالك الأقرب للسؤال (ضمن حد 1800)
    if c: params["context"] = c
    if h: params["history"] = h
    try: resp = deps.broker({"ctx": scrub_ctx(deps, tid) if ctx.get("launch", True) else service_ctx(deps), "host": HOST, "acct": "", "params": params, "idem": "wl-" + secrets.token_hex(15), "platform": "llm", "op": "llm.assist"})
    except Exception as e: return "ما قدرت أوصل للذكاء الاصطناعي (%s)." % scrub(e, 60), False
    if isinstance(resp, dict) and resp.get("ok") is True and isinstance((resp.get("data") or {}).get("reply"), str) and resp["data"]["reply"].strip():
        return resp["data"]["reply"].strip()[:2800], True
    e = (resp or {}).get("error") if isinstance(resp, dict) else None
    return "الذكاء الاصطناعي ما جاوب (%s)." % scrub((e or {}).get("class") or "خطأ", 40), False


# ---- تقرير واتساب اليومي (هجرة 105، v54): رمز التحقق + الملخص اليومي بموافقة العميل. الإرسال من هنا فقط (الموقع ما يتكلم مع البوابة).
WA_CODE_CLAIM_SQL = ("SELECT jsonb_build_object('uid', c.user_id, 'phone', u.phone, 'code', c.code)::text FROM web.wa_codes c JOIN web.users u ON u.user_id = c.user_id AND u.status = 'active' "
                     "WHERE c.status = 'pending' AND c.code IS NOT NULL AND c.expires_at > now() ORDER BY c.updated_at LIMIT 1;")
WA_CODE_DONE_SQL = "UPDATE web.wa_codes SET status = :'st', code = NULL, updated_at = now() WHERE user_id = :'uid'::uuid;"
WA_CODE_SWEEP_SQL = "UPDATE web.wa_codes SET code = NULL, status = CASE WHEN status = 'pending' THEN 'failed' ELSE status END WHERE code IS NOT NULL AND expires_at <= now();"
# المؤهلون: مفعّل + رقم موثّق + ما انرسل له اليوم (بتوقيت بغداد) + وصلت ساعته (حتى 23:00) + عنده تقرير للموظف الذكي خلال آخر 3 ساعات
WA_DAILY_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('uid', u.user_id, 'phone', u.phone, 'name', coalesce(u.tenant_name, ''), "
                "'body', (SELECT string_agg(r.body, E'\\n\\n' ORDER BY r.msg_id) FROM (SELECT body, msg_id FROM web.chat_messages WHERE user_id = u.user_id AND role = 'assistant' AND payload->>'kind' = 'report' AND created_at > now() - interval '3 hours' ORDER BY msg_id DESC LIMIT 3) r)) AS x "
                "FROM web.wa_prefs p JOIN web.users u ON u.user_id = p.user_id AND u.status = 'active' "
                "WHERE p.enabled AND p.verified_at IS NOT NULL AND web.plan_allows(u.user_id, 'wa') AND coalesce(p.last_sent_on, date '2000-01-01') < (now() AT TIME ZONE 'Asia/Baghdad')::date "
                "AND extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad') >= p.send_hour AND extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad') < 23 "
                "AND EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.role = 'assistant' AND m.payload->>'kind' = 'report' AND m.created_at > now() - interval '3 hours') LIMIT 20) q;")
# تنبيهات فورية (v56): رسائل الموظف «إيقاف/تحذير» (kind=stop|alert) تنرسل واتساب لمن فعّل واتساب بباقة 2/3. آخر ساعتين فقط، 3 محاولات كحد أقصى (بدون تكرار بلا نهاية)
WA_ALERT_CLAIM_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('mid', m.msg_id, 'uid', u.user_id, 'phone', u.phone, 'body', m.body, 'kind', m.payload->>'kind') AS x "
                      "FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active' JOIN web.wa_prefs p ON p.user_id = u.user_id AND p.enabled AND p.verified_at IS NOT NULL "
                      "WHERE m.role = 'assistant' AND m.payload->>'kind' IN ('stop', 'alert') AND m.wa_sent_at IS NULL AND m.wa_tries < 3 AND m.created_at > now() - interval '2 hours' "
                      "AND web.plan_allows(u.user_id, 'wa') ORDER BY m.msg_id LIMIT 10) q;")
WA_ALERT_DONE_SQL = "UPDATE web.chat_messages SET wa_sent_at = now() WHERE msg_id = :'mid'::bigint AND wa_sent_at IS NULL;"
WA_ALERT_FAIL_SQL = "UPDATE web.chat_messages SET wa_tries = wa_tries + 1 WHERE msg_id = :'mid'::bigint AND wa_sent_at IS NULL;"
WA_DAILY_MARK_SQL = "UPDATE web.wa_prefs SET last_sent_on = (now() AT TIME ZONE 'Asia/Baghdad')::date, updated_at = now() WHERE user_id = :'uid'::uuid;"


def wa_daily_text(name, body):
    """نص الواتساب: عنوان + آخر تقرير للموظف الذكي (مقصوص) + طريقة الإيقاف. بدون روابط."""
    b = re.sub(r"[ \t]+\n", "\n", str(body or "")).strip()[:2600]
    return "📊 تقرير حملاتك من الموظف الذكي%s\n\n%s\n\n— لإيقاف هذي الرسائل: الموقع ← «تقارير واتساب»." % ((" · " + scrub(name, 40)) if name else "", b)


def wa_alert_text(kind, body):
    """تنبيه واتساب فوري: نص رسالة الموظف الذكي نفسها (إيقاف/تحذير) مقصوص، بدون روابط."""
    b = re.sub(r"[ \t]+\n", "\n", str(body or "")).strip()[:900]
    return "%s\n\n— الموقع · لإيقاف التنبيهات: «تقارير واتساب»." % b


def process_wa(deps, out=print, send=None):
    """أول: رموز التحقق المعلّقة. ثاني: التقرير اليومي. ما في إعادة محاولة تلقائية للتقرير اليومي (علامة اليوم تنكتب بعد النجاح فقط). يرجع True لو أرسل شي."""
    send = send or wa_gateway.send_text; busy = False
    if not wa_gateway.configured(): return False
    wcfg = wa_gateway.load(); toks = [t for t in (wcfg.get("WHAPI_TOKEN", ""), wcfg.get("WA_CLOUD_TOKEN", ""), wcfg.get("WAHA_API_KEY", "")) if t]
    def scrub(v, n=300):                                                                                              # دفاع إضافي: أسرار البوابات (Whapi/Cloud/WAHA) ما تطلع بأي سجل
        t = globals()["scrub"](v, n)
        for k in toks: t = t.replace(k, "***")
        return t
    try: deps.psql(WA_CODE_SWEEP_SQL)
    except Exception as e: out("wa sweep failed: %s" % scrub(e, 120))
    for _ in range(5):
        try: row = deps.psql(WA_CODE_CLAIM_SQL)
        except Exception as e: out("wa code claim failed: %s" % scrub(e, 120)); break
        if not row: break
        try: j = json.loads(row.splitlines()[0])
        except Exception: break
        uid = str(j.get("uid") or "")
        if not UUID_RE.fullmatch(uid): break
        try: send(j.get("phone"), "رمز التحقق من الموقع: %s\nصالح 10 دقايق. لا تشاركه مع أحد." % j.get("code")); st = "sent"; busy = True
        except Exception as e: st = "failed"; out("wa code send failed %s: %s" % (uid[:8], scrub(e, 140)))
        try: deps.psql(WA_CODE_DONE_SQL, {"st": st, "uid": uid})
        except Exception as e: out("wa code mark failed: %s" % scrub(e, 120))
    try: rows = json.loads(deps.psql(WA_DAILY_SQL) or "[]")
    except Exception as e: out("wa daily read failed: %s" % scrub(e, 140)); return busy
    for r in rows:
        uid = str(r.get("uid") or "")
        if not UUID_RE.fullmatch(uid) or not str(r.get("body") or "").strip(): continue
        try: send(r.get("phone"), wa_daily_text(r.get("name"), r.get("body")))
        except Exception as e: out("wa daily send failed %s: %s" % (uid[:8], scrub(e, 140))); continue
        busy = True
        try: deps.psql(WA_DAILY_MARK_SQL, {"uid": uid})
        except Exception as e: out("wa daily mark failed %s: %s" % (uid[:8], scrub(e, 120)))
    try: alerts = json.loads(deps.psql(WA_ALERT_CLAIM_SQL) or "[]")
    except Exception as e: out("wa alert read failed: %s" % scrub(e, 140)); return busy
    for r in alerts:
        uid, mid = str(r.get("uid") or ""), str(r.get("mid") or "")
        if not UUID_RE.fullmatch(uid) or not mid.isdigit() or not str(r.get("body") or "").strip(): continue
        try: send(r.get("phone"), wa_alert_text(r.get("kind"), r.get("body")))
        except Exception as e:
            out("wa alert send failed %s: %s" % (uid[:8], scrub(e, 140)))
            try: deps.psql(WA_ALERT_FAIL_SQL, {"mid": mid})
            except Exception: pass
            continue
        busy = True
        try: deps.psql(WA_ALERT_DONE_SQL, {"mid": mid})
        except Exception as e: out("wa alert mark failed %s: %s" % (mid, scrub(e, 120)))
    return busy


# ---- تقارير + تنبيهات على إيميل الحساب (هجرة 132، v121): مجانية، opt-in (web.mail_prefs.enabled). نفس منطق process_wa لكن بالإيميل، بدون شرط باقة.
MAIL_DAILY_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('uid', u.user_id, 'email', u.email, 'name', coalesce(u.tenant_name, ''), "
                  "'body', (SELECT string_agg(r.body, E'\\n\\n' ORDER BY r.msg_id) FROM (SELECT body, msg_id FROM web.chat_messages WHERE user_id = u.user_id AND role = 'assistant' AND payload->>'kind' = 'report' AND created_at > now() - interval '3 hours' ORDER BY msg_id DESC LIMIT 3) r)) AS x "
                  "FROM web.mail_prefs p JOIN web.users u ON u.user_id = p.user_id AND u.status = 'active' "
                  "WHERE p.enabled AND coalesce(p.last_sent_on, date '2000-01-01') < (now() AT TIME ZONE 'Asia/Baghdad')::date "
                  "AND extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad') >= p.send_hour AND extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad') < 23 "
                  "AND EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.role = 'assistant' AND m.payload->>'kind' = 'report' AND m.created_at > now() - interval '3 hours') LIMIT 20) q;")
MAIL_ALERT_CLAIM_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('mid', m.msg_id, 'uid', u.user_id, 'email', u.email, 'body', m.body, 'kind', m.payload->>'kind') AS x "
                        "FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active' JOIN web.mail_prefs p ON p.user_id = u.user_id AND p.enabled "
                        "WHERE m.role = 'assistant' AND m.payload->>'kind' IN ('stop', 'alert') AND m.mail_sent_at IS NULL AND m.mail_tries < 3 AND m.created_at > now() - interval '2 hours' "
                        "ORDER BY m.msg_id LIMIT 10) q;")
MAIL_ALERT_DONE_SQL = "UPDATE web.chat_messages SET mail_sent_at = now() WHERE msg_id = :'mid'::bigint AND mail_sent_at IS NULL;"
MAIL_ALERT_FAIL_SQL = "UPDATE web.chat_messages SET mail_tries = mail_tries + 1 WHERE msg_id = :'mid'::bigint AND mail_sent_at IS NULL;"
MAIL_DAILY_MARK_SQL = "UPDATE web.mail_prefs SET last_sent_on = (now() AT TIME ZONE 'Asia/Baghdad')::date, updated_at = now() WHERE user_id = :'uid'::uuid;"
MAIL_DAILY_SUBJECT = "📊 تقرير حملاتك من الموظف الذكي"
MAIL_ALERT_SUBJECT = "⚠️ تنبيه من الموظف الذكي"
MAIL_FOOT = "\n\n— لإيقاف هذي الرسائل: الموقع ← «التقارير على الإيميل»."
_MAIL_WARNED = []


def mail_daily_text(name, body):
    """نص إيميل التقرير اليومي: عنوان + آخر تقارير الموظف الذكي (مقصوصة) + طريقة الإيقاف. نص عادي بلا روابط."""
    b = re.sub(r"[ \t]+\n", "\n", str(body or "")).strip()[:3800]
    return "📊 تقرير حملاتك من الموظف الذكي%s\n\n%s%s" % ((" · " + scrub(name, 40)) if name else "", b, MAIL_FOOT)


def mail_alert_text(kind, body):
    """نص إيميل التنبيه الفوري (إيقاف/تحذير): نص رسالة الموظف نفسها مقصوصة + طريقة الإيقاف."""
    return re.sub(r"[ \t]+\n", "\n", str(body or "")).strip()[:1500] + MAIL_FOOT


def process_mail_reports(deps, out=print, send=None):
    """يرسل التقرير اليومي (مرة باليوم بعد ساعة العميل) والتنبيهات الفورية على إيميل الحساب لمن فعّل. علامة اليوم تنكتب بعد النجاح فقط؛ بدون إعادة محاولة تلقائية للتقرير. يرجع True لو أرسل شي."""
    send = send or mailer.send_mail; busy = False
    if not mailer.configured():
        if not _MAIL_WARNED: _MAIL_WARNED.append(1); out("mail-reports: إعدادات الإيميل غير مكتملة (mail.env) — تقارير الإيميل معطّلة (شغّل install-mail)")
        return False
    try: rows = json.loads(deps.psql(MAIL_DAILY_SQL) or "[]")
    except Exception as e: out("mail daily read failed: %s" % scrub(e, 140)); return busy
    for r in rows:
        uid = str(r.get("uid") or "")
        if not UUID_RE.fullmatch(uid) or not str(r.get("body") or "").strip(): continue
        try: send(r.get("email"), MAIL_DAILY_SUBJECT, mail_daily_text(r.get("name"), r.get("body")))
        except Exception as e: out("mail daily send failed %s: %s" % (uid[:8], scrub(e, 140))); continue
        busy = True
        try: deps.psql(MAIL_DAILY_MARK_SQL, {"uid": uid})
        except Exception as e: out("mail daily mark failed %s: %s" % (uid[:8], scrub(e, 120)))
    try: alerts = json.loads(deps.psql(MAIL_ALERT_CLAIM_SQL) or "[]")
    except Exception as e: out("mail alert read failed: %s" % scrub(e, 140)); return busy
    for r in alerts:
        uid, mid = str(r.get("uid") or ""), str(r.get("mid") or "")
        if not UUID_RE.fullmatch(uid) or not mid.isdigit() or not str(r.get("body") or "").strip(): continue
        try: send(r.get("email"), MAIL_ALERT_SUBJECT, mail_alert_text(r.get("kind"), r.get("body")))
        except Exception as e:
            out("mail alert send failed %s: %s" % (uid[:8], scrub(e, 140)))
            try: deps.psql(MAIL_ALERT_FAIL_SQL, {"mid": mid})
            except Exception: pass
            continue
        busy = True
        try: deps.psql(MAIL_ALERT_DONE_SQL, {"mid": mid})
        except Exception as e: out("mail alert mark failed %s: %s" % (mid, scrub(e, 120)))
    return busy


# ---- تقارير الوكيل على الإيميل (هجرة 156، v169): رمز تأكيد، تقرير بعدة أوقات باليوم (بتوقيت بغداد)، وتنبيه فوري. مرسِل واحد (mail.env).
RS_MAIL_CODE_SQL = ("SELECT coalesce(jsonb_agg(jsonb_build_object('rid', reseller_id, 'email', email, 'code', code)), '[]'::jsonb)::text FROM (SELECT reseller_id, email, code FROM web.rs_mail "
                    "WHERE code IS NOT NULL AND code_expires > now() ORDER BY req_at LIMIT 5) q;")
RS_MAIL_CODE_DONE_SQL = "UPDATE web.rs_mail SET code = NULL WHERE reseller_id = :'rid'::uuid;"
RS_MAIL_ROWS_SQL = ("SELECT coalesce(jsonb_agg(jsonb_build_object('rid', m.reseller_id, 'name', r.name, 'email', m.email, 'hours', m.hours, 'sent_day', m.sent_day, 'sent_slots', m.sent_slots, 'alerts', m.alerts, "
                    "'alert_keys', (SELECT coalesce(jsonb_agg(k), '[]'::jsonb) FROM jsonb_object_keys(m.alert_state) k), 'last_alert', extract(epoch FROM m.last_alert_at), 'now', extract(epoch FROM now()), "
                    "'today', (now() AT TIME ZONE 'Asia/Baghdad')::date, 'hour', extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad')::int, 'hhmm', to_char(now() AT TIME ZONE 'Asia/Baghdad', 'HH24:MI'))), '[]'::jsonb)::text "
                    "FROM web.rs_mail m JOIN web.resellers r ON r.reseller_id = m.reseller_id AND r.revoked_at IS NULL JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active' "
                    "WHERE m.verified_at IS NOT NULL AND m.enabled;")
RS_MAIL_ITEMS_SQL = "SELECT coalesce(web.rs_dg_list(:'rid'::uuid), '[]'::jsonb)::text;"
RS_MAIL_SENT_SQL = ("UPDATE web.rs_mail SET sent_slots = (CASE WHEN sent_day = :'today'::date THEN sent_slots ELSE '{}'::int[] END) || :'slots'::int[], sent_day = :'today'::date, updated_at = now() "
                    "WHERE reseller_id = :'rid'::uuid;")
RS_MAIL_ALERT_SQL = "UPDATE web.rs_mail SET alert_state = :'st'::jsonb, last_alert_at = CASE WHEN :'sent' = '1' THEN now() ELSE last_alert_at END WHERE reseller_id = :'rid'::uuid;"
_RS_MAIL_WARNED = []


def process_rs_mail(deps, out=print, send=None):
    send = send or mailer.send_mail; busy = False
    if not mailer.configured():
        if not _RS_MAIL_WARNED: _RS_MAIL_WARNED.append(1); out("rs-mail: إعدادات الإيميل غير مكتملة (mail.env) — تقارير الوكيل معطّلة")
        return False
    try:
        from service import rs_mail as M
        codes = json.loads(deps.psql(RS_MAIL_CODE_SQL) or "[]")
    except Exception as e: out("rs mail code read failed: %s" % scrub(e, 140)); return False
    for r in codes:
        rid = str(r.get("rid") or "")
        if not UUID_RE.fullmatch(rid) or not re.fullmatch(r"[0-9]{6}", str(r.get("code") or "")): continue
        try: send(r.get("email"), "رمز تأكيد إيميل التقارير", M.code_text(r["code"]))
        except Exception as e: out("rs mail code send failed %s: %s" % (rid[:8], scrub(e, 140)))
        busy = True
        try: deps.psql(RS_MAIL_CODE_DONE_SQL, {"rid": rid})      # نمسح الرمز العادي بعد المحاولة (نجحت أو فشلت)؛ الفشل = يطلب رمز جديد
        except Exception as e: out("rs mail code clear failed %s: %s" % (rid[:8], scrub(e, 120)))
    try: rows = json.loads(deps.psql(RS_MAIL_ROWS_SQL) or "[]")
    except Exception as e: out("rs mail rows failed: %s" % scrub(e, 140)); return busy
    for r in rows:
        rid = str(r.get("rid") or "")
        if not UUID_RE.fullmatch(rid): continue
        sent_slots = r.get("sent_slots") or [] if str(r.get("sent_day") or "") == str(r.get("today") or "") else []
        slot, due = M.due_slot(r.get("hours"), int(r.get("hour") or 0), sent_slots)
        want_alert = bool(r.get("alerts"))
        if not slot and not due and not want_alert: continue
        try: items = json.loads(deps.psql(RS_MAIL_ITEMS_SQL, {"rid": rid}) or "[]")
        except Exception as e: out("rs mail items failed %s: %s" % (rid[:8], scrub(e, 120))); continue
        if slot:
            try: send(r.get("email"), "📊 تقرير الوكيل · %s" % scrub(r.get("name"), 30), M.report_text(r.get("name"), items, bagh_hhmm=r.get("hhmm") or ""))
            except Exception as e: out("rs mail report send failed %s: %s" % (rid[:8], scrub(e, 140))); due = []      # ما نعلّم مرسل لو فشل؛ يعيد بالدورة الجاية (داخل نافذة 3 ساعات)
            else: busy = True
        if due:
            try: deps.psql(RS_MAIL_SENT_SQL, {"rid": rid, "today": r.get("today"), "slots": "{%s}" % ",".join(str(int(h)) for h in due)})
            except Exception as e: out("rs mail mark failed %s: %s" % (rid[:8], scrub(e, 120)))
        if want_alert:
            cur = M.alert_state(items); old = set(r.get("alert_keys") or []); new = [v for k, v in cur.items() if k not in old]; sent_a = False
            if new and (r.get("last_alert") is None or float(r.get("now") or 0) - float(r.get("last_alert") or 0) >= 1800):
                try: send(r.get("email"), "⚠️ تنبيه الوكيل · %s" % scrub(r.get("name"), 30), M.alert_text(r.get("name"), new)); sent_a = True; busy = True
                except Exception as e: out("rs mail alert send failed %s: %s" % (rid[:8], scrub(e, 140)))
            if (new and sent_a) or (not new and old != set(cur)):
                try: deps.psql(RS_MAIL_ALERT_SQL, {"rid": rid, "st": json.dumps({k: 1 for k in cur}), "sent": "1" if sent_a else "0"})
                except Exception as e: out("rs mail alert mark failed %s: %s" % (rid[:8], scrub(e, 120)))
    return busy


# ---- «نسيت كلمة السر» (هجرة 115، v74): الموقع يكتب طلب الرمز؛ هذا العامل يرسل الإيميل (المرسِل actions/mailer.py، mail.env). فشل الإرسال لا يُكشف للمستخدم (رد محايد) ويُسجَّل بدون أسرار.
PWD_SWEEP_SQL = "UPDATE web.pwd_resets SET code = NULL, status = CASE WHEN status = 'pending' THEN 'failed' ELSE status END WHERE code IS NOT NULL AND expires_at <= now();"
PWD_CLAIM_SQL = ("SELECT jsonb_build_object('uid', r.user_id, 'email', u.email, 'code', r.code)::text FROM web.pwd_resets r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active' "
                 "WHERE r.status = 'pending' AND r.code IS NOT NULL AND r.expires_at > now() ORDER BY r.updated_at LIMIT 1;")
PWD_DONE_SQL = "UPDATE web.pwd_resets SET status = CASE WHEN :'st' = 'sent' THEN 'sent' ELSE 'failed' END, code = NULL, updated_at = now() WHERE user_id = :'uid'::uuid AND status = 'pending';"
PWD_NOTICE_CLAIM_SQL = ("SELECT coalesce(jsonb_agg(jsonb_build_object('uid', r.user_id, 'email', u.email)), '[]'::jsonb)::text FROM (SELECT user_id FROM web.pwd_resets WHERE status = 'done' ORDER BY updated_at LIMIT 5) r "
                        "JOIN web.users u ON u.user_id = r.user_id;")
PWD_NOTICE_DONE_SQL = "DELETE FROM web.pwd_resets WHERE user_id = :'uid'::uuid AND status = 'done';"
_PWD_WARNED = []


def process_pwd(deps, out=print, send=None):
    """يرسل رموز الاستعادة المعلّقة (واحد بكل دورة سريعة)، ثم إشعار «تم تغيير كلمة السر». يرجع True لو أرسل شي."""
    send = send or mailer.send_mail; busy = False
    if not mailer.configured():
        if not _PWD_WARNED: _PWD_WARNED.append(1); out("pwd: إعدادات الإيميل غير مكتملة (mail.env) — استعادة كلمة السر معطّلة (شغّل install-mail)")
        return False
    try: deps.psql(PWD_SWEEP_SQL)
    except Exception as e: out("pwd sweep failed: %s" % scrub(e, 120))
    for _ in range(5):
        try: row = deps.psql(PWD_CLAIM_SQL)
        except Exception as e: out("pwd claim failed: %s" % scrub(e, 120)); break
        if not row: break
        try: j = json.loads(row.splitlines()[0])
        except Exception: break
        uid = str(j.get("uid") or "")
        if not UUID_RE.fullmatch(uid) or not re.fullmatch(r"[0-9]{6}", str(j.get("code") or "")): break
        try: send(j.get("email"), mailer.RESET_SUBJECT, mailer.reset_text(j["code"])); st = "sent"; busy = True
        except Exception as e: st = "failed"; out("pwd mail failed %s: %s" % (uid[:8], scrub(e, 140)))
        try: deps.psql(PWD_DONE_SQL, {"st": st, "uid": uid})
        except Exception as e: out("pwd mark failed: %s" % scrub(e, 120)); break
    try: rows = json.loads(deps.psql(PWD_NOTICE_CLAIM_SQL) or "[]")
    except Exception as e: out("pwd notice read failed: %s" % scrub(e, 120)); return busy
    for r in rows:
        uid = str(r.get("uid") or "")
        if not UUID_RE.fullmatch(uid): continue
        try: send(r.get("email"), mailer.NOTICE_SUBJECT, mailer.NOTICE_TEXT); busy = True
        except Exception as e: out("pwd notice mail failed %s: %s" % (uid[:8], scrub(e, 140)))
        try: deps.psql(PWD_NOTICE_DONE_SQL, {"uid": uid})      # الإشعار مرة وحدة (حتى لو فشل ما نكرره)
        except Exception as e: out("pwd notice mark failed: %s" % scrub(e, 120))
    return busy


# ---- إدارة الاشتراكات من /admin (هجرة 108، v56c): الموقع يكتب أمراً، وهذا العامل ينفّذه (set_subscription + features + حالة المستخدم). الأوامر لا تُنفَّذ مرتين (claim ثم done/failed).
ADMIN_CMD_SWEEP_SQL = "UPDATE web.admin_cmds SET status = 'failed', message = 'انقطع التنفيذ (أعد المحاولة)', done_at = now() WHERE status = 'processing' AND created_at < now() - interval '10 minutes';"
ADMIN_CMD_CLAIM_SQL = ("UPDATE web.admin_cmds c SET status = 'processing' WHERE c.cmd_id = (SELECT q.cmd_id FROM web.admin_cmds q WHERE q.status = 'pending' ORDER BY q.cmd_id LIMIT 1 FOR UPDATE SKIP LOCKED) "
                       "RETURNING (SELECT jsonb_build_object('cmd_id', c.cmd_id, 'kind', c.kind, 'arg', c.arg, 'uid', c.user_id, 'tid', u.tenant_id, 'email', c.email) FROM web.users u WHERE u.user_id = c.user_id)::text;")
ADMIN_CMD_DONE_SQL = "UPDATE web.admin_cmds SET status = :'st', message = left(:'msg', 200), done_at = now() WHERE cmd_id = :'cid'::bigint;"
# تجديد 30 يوم من (نهاية الاشتراك الحالية أو الآن، الأبعد) + نفس خطوات ctl extend (يلغي التجربة، يفتح الرفع/المحادثة) + الباقة اختيارياً. يرجّع: التاريخ الجديد|set_subscription|users|features
ADMIN_RENEW_SQL = ("WITH n AS (SELECT greatest(coalesce(max(sub_ends_at), now()), now()) + interval '30 days' AS e FROM web.users WHERE tenant_id = :'tid'::uuid), "
                   "s AS (SELECT api_admin.set_subscription(:'tid'::uuid, 'standard', 'active', n.e, 3, '{}'::jsonb) FROM n), "
                   "u AS (UPDATE web.users SET trial_ends_at = NULL, free = false, sub_ends_at = (SELECT e FROM n) WHERE tenant_id = :'tid'::uuid RETURNING 1), "
                   "f AS (UPDATE core.tenants SET features = ((coalesce(features, '{}'::jsonb) - 'trial') || jsonb_build_object('web_chat', true, 'web_launch', true)) "
                   "|| CASE WHEN :'pt' IN ('p1', 'p2', 'p3') THEN jsonb_build_object('plan_tier', :'pt'::text) ELSE '{}'::jsonb END WHERE tenant_id = :'tid'::uuid RETURNING 1) "
                   "SELECT to_char((SELECT e FROM n) AT TIME ZONE 'Asia/Baghdad', 'YYYY-MM-DD') || '|' || (SELECT count(*) FROM s) || '|' || (SELECT count(*) FROM u) || '|' || (SELECT count(*) FROM f);")
ADMIN_PLAN_SQL = ("UPDATE core.tenants SET features = CASE WHEN :'pt' = 'none' THEN coalesce(features, '{}'::jsonb) - 'plan_tier' ELSE coalesce(features, '{}'::jsonb) || jsonb_build_object('plan_tier', :'pt'::text) END "
                  "WHERE tenant_id = :'tid'::uuid RETURNING 1;")
ADMIN_SUSPEND_SQL = ("WITH u AS (UPDATE web.users SET status = 'disabled' WHERE user_id = :'uid'::uuid AND NOT is_admin AND status <> 'disabled' RETURNING user_id), "
                     "d AS (DELETE FROM web.sessions WHERE user_id IN (SELECT user_id FROM u) RETURNING 1) SELECT count(*) FROM u;")
ADMIN_RESUME_SQL = "UPDATE web.users SET status = 'active' WHERE user_id = :'uid'::uuid AND status = 'disabled' RETURNING 1;"
# v76: حساب «تجربة» (free أو features.trial) ← تغيير الباقة يحوّله لمشترك 30 يوم (نفس التجديد)؛ المشترك الساري يتغيّر له الباقة فقط
ADMIN_TRIAL_SQL = ("SELECT (EXISTS (SELECT 1 FROM web.users WHERE tenant_id = :'tid'::uuid AND (free OR trial_ends_at IS NOT NULL)) "
                   "OR coalesce((SELECT features->>'trial' = 'true' FROM core.tenants WHERE tenant_id = :'tid'::uuid), false))::int;")
PLAN_TIER_OF = {"1": "p1", "2": "p2", "3": "p3", "none": "none", "": ""}


def process_admin_cmds(deps, out=print):
    """أمر واحد بكل دورة. يرجّع True لو سوّى شي. الفشل ينكتب برسالة قصيرة للأدمن (بدون أسرار)."""
    try: deps.psql(ADMIN_CMD_SWEEP_SQL)
    except Exception as e: out("admin cmd sweep failed: %s" % scrub(e, 120))
    try: row = deps.psql(ADMIN_CMD_CLAIM_SQL)
    except Exception as e: out("admin cmd claim failed: %s" % scrub(e, 120)); return False
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: return False
    cid, kind, arg, uid, tid = str(j.get("cmd_id") or ""), str(j.get("kind") or ""), str(j.get("arg") or ""), str(j.get("uid") or ""), str(j.get("tid") or "")
    if not cid.isdigit(): return False
    st, msg = "failed", "أمر غير صالح"
    try:
        if not UUID_RE.fullmatch(uid) or not UUID_RE.fullmatch(tid) or arg not in PLAN_TIER_OF: raise ValueError("bad ids")
        if kind == "renew":
            r = (deps.psql(ADMIN_RENEW_SQL, {"tid": tid, "pt": PLAN_TIER_OF[arg]}) or "").splitlines()[-1:] or [""]
            end, s_n, u_n, f_n = (r[0].split("|") + ["", "", "", ""])[:4]
            if s_n == "1" and u_n.isdigit() and int(u_n) >= 1 and f_n == "1": st, msg = "done", "تجدد الاشتراك حتى %s" % end
            else: msg = "ما اكتمل التجديد (اشتراك=%s مستخدم=%s ميزات=%s)" % (s_n or "؟", u_n or "؟", f_n or "؟")
        elif kind == "set_plan" and arg != "none" and (deps.psql(ADMIN_TRIAL_SQL, {"tid": tid}) or "").strip().splitlines()[-1:] == ["1"]:
            r = (deps.psql(ADMIN_RENEW_SQL, {"tid": tid, "pt": PLAN_TIER_OF[arg]}) or "").splitlines()[-1:] or [""]
            end, s_n, u_n, f_n = (r[0].split("|") + ["", "", "", ""])[:4]
            if s_n == "1" and u_n.isdigit() and int(u_n) >= 1 and f_n == "1": st, msg = "done", "انحوّل لمشترك 30 يوم بباقة %s حتى %s" % (arg, end)
            else: msg = "ما اكتمل التحويل (اشتراك=%s مستخدم=%s ميزات=%s)" % (s_n or "؟", u_n or "؟", f_n or "؟")
        elif kind == "set_plan":
            n = (deps.psql(ADMIN_PLAN_SQL, {"tid": tid, "pt": PLAN_TIER_OF[arg]}) or "").strip()
            st, msg = ("done", "انضبطت الباقة: %s" % ("بدون باقة (كامل)" if arg == "none" else arg)) if n == "1" else ("failed", "ما لقيت العميل")
        elif kind == "suspend":
            n = (deps.psql(ADMIN_SUSPEND_SQL, {"uid": uid}) or "").strip()
            st, msg = ("done", "انوقف الحساب (ما يقدر يدخل ولا يرفع)") if n == "1" else ("failed", "ما انوقف (مدير أو موقوف أصلاً)")
        elif kind == "resume":
            n = (deps.psql(ADMIN_RESUME_SQL, {"uid": uid}) or "").strip()
            st, msg = ("done", "انفعّل الحساب") if n == "1" else ("failed", "الحساب مو موقوف")
    except Exception as e: out("admin cmd %s %s failed: %s" % (cid, kind, scrub(e, 140))); st, msg = "failed", "فشل التنفيذ: %s" % scrub(e, 80)
    try: deps.psql(ADMIN_CMD_DONE_SQL, {"st": st, "msg": msg, "cid": cid})
    except Exception as e: out("admin cmd mark failed %s: %s" % (cid, scrub(e, 120)))
    return True


def _spawn(fn): threading.Thread(target=fn, daemon=True).start()


def _camp_list(acts, accts=None):
    seen, out = set(), []
    an = {str(x.get("id")): str(x.get("name") or "") for x in (accts or []) if isinstance(x, dict)}      # v125: اسم الحساب الإعلاني لتمييز الحملات المتطابقة الاسم
    for a in acts:
        cid = str(a.get("cid") or "")
        if not cid or cid in seen: continue
        seen.add(cid); p = a.get("params") if isinstance(a.get("params"), dict) else {}
        out.append({"name": scrub(p.get("campaign_name") or p.get("name") or "حملة", 60), "act": a, "acct": scrub(an.get(str(a.get("ad_account") or "")) or "", 40), "src": str(a.get("action_id") or "")})
    return out


def campaign_headline(it, compact=False):
    """v116: ملخص حتمي لحملة (كله من الكود). سطر 1: «🟢 حملة نشطة · «جوان» · رُفعت 13/12 20:15». سطر 2: صرف · نتائج · سعر النتيجة · الوقت المتبقي. compact = سطر واحد للقوائم."""
    cur = it.get("cur") or "USD"; life = campaign_nlu.lifecycle(it); em, w = campaign_nlu.STATE_AR.get(life, campaign_nlu.STATE_AR["unknown"])
    sp = review.money2(it.get("spend_usd"), cur, it.get("spend_raw")) if it.get("spend_usd") is not None else "الصرف غير معروف"
    rs = it.get("results"); lab = review.RES_LABEL.get(it.get("obj"), "نتيجة")
    res = ("%s %s" % (review._num(rs), lab)) if rs is not None else "النتائج غير معروفة"
    parts = ["صرف " + sp, res]
    if it.get("cost") is not None: parts.append("سعر ال%s %s" % (lab, review.money2(it.get("cost"), cur)))
    if life == "active": parts.append(campaign_nlu.remaining_text(it.get("age_h"), it.get("days"))[0])
    when = campaign_nlu.fmt_when(it.get("created_ts")); name = it.get("name") or "حملة"
    if compact: return "%s «%s» (%s)%s · %s" % (em, name, w, (" · رُفعت " + when) if when else "", " · ".join(parts))
    return "%s حملة %s · «%s»%s\n%s" % (em, w, name, (" · رُفعت " + when) if when else "", " · ".join(parts))


def campaign_chat(deps, ctx, uid, tid, text, cur_state, can_launch, reply, spawn, out=print, now=time.time, sleep=time.sleep, pick=None):
    """v116 «الموظف برو ماكس»: أسئلة الحملات بالاسم (حالة/قائمة/إيقاف/تمديد/تشغيل). يرجّع True إذا عالج الرسالة، False = يكمل للمنطق العادي. الأرقام من الكود فقط."""
    intent = campaign_nlu.parse(text)
    if intent and intent["intent"] == "overview":      # v140: «كم حمله نشط»، «حملات اليوم»، «حملاتي بحساب X» ← قراءة حية لكل حسابات تيك توك (بخيط مستقل لأن القراءة تاخذ ثواني)
        def do_ov():
            try: rows, notes = account_overview(deps, ctx, tid, text); txt = format_overview(rows, notes, intent.get("state") or "all")
            except Exception as e: out("overview failed: %s" % scrub(e, 100)); txt = "ما كدرت أقرأ حملات حساباتك الحين (%s). جرّب بعد شوي." % scrub(e, 80)
            reply(txt, None, cur_state)
        spawn(do_ov); return True
    try: acts = [json.loads(x) for x in deps.psql(REVIEW_ACTIONS_SQL, {"u": uid}).splitlines() if x.strip()]
    except Exception as e:
        out("campaign_chat actions failed: %s" % scrub(e, 100)); return False
    camps = _camp_list(acts, ctx.get("accounts"))
    if not intent:
        if (cur_state or {}).get("form") or not camps: return False
        hit = campaign_nlu.bare_name(text, [{"name": c["name"]} for c in camps])
        if not hit: return False
        intent = {"intent": "status"}
    kind = intent["intent"]; has_word = bool(re.search(r"حمل[ةه]", campaign_nlu.norm(text)))
    names = [{"name": c["name"], "c": c} for c in camps]
    ms = campaign_nlu.match(text, names, strict=(kind == "pause"))
    anon = not campaign_nlu.toks(text)
    if kind == "list" or (kind == "status" and not ms and anon and camps):
        ms, lst = [], True
    else: lst = False
    if not ms and not lst:
        if not has_word: return False                                                    # ما ذكر حملة ولا طابق اسم ← مو سؤال حملات (يكمل للمنطق العادي)
        if not camps: reply("ما عندك حملات مرفوعة من الموقع بآخر 14 يوم أقدر أقرأها.", None, cur_state); return True
        reply("ما لقيت حملة بهذا الاسم. حملاتك الأخيرة: %s." % "، ".join("«%s»" % c["name"] for c in camps[:6]), None, cur_state); return True
    if len(ms) > 1:
        nc = agent.narrow([m["c"] for m in ms], [text])      # v125: «بحساب X» يحسم الأسماء المتطابقة
        ms = [m for m in ms if m["c"] in nc]
    if len(ms) > 1:      # v137: «الأحدث/آخر وحدة» أو رقم من القائمة المعروضة يحسم بدل ما نسأل مرة ثانية
        ch = campaign_nlu.choose([m["c"] for m in ms], text if pick is None else "", pick)
        if ch: ms = [m for m in ms if m["c"] is ch]
    if len(ms) > 1:
        reply(agent.ask_many([m["c"] for m in ms]), None, cur_state); return True
    chosen = [ms[0]["c"]] if ms else camps[:20]
    if kind in ("pause", "resume", "extend") and not ms: return False
    one = chosen[0] if ms else None
    if kind == "pause":
        if not can_launch: reply(TRIAL_NO_LAUNCH, None, None); return True
        a = one["act"]
        if a.get("last_status") == "PAUSED": reply("حملة «%s» موقوفة أصلاً." % one["name"], None, cur_state); return True
        if not UUID_RE.fullmatch(str(a.get("action_id") or "")): reply("ما كدرت أرجع لرفعة هذي الحملة. أوقفها من «حملاتي».", None, cur_state); return True
        try: pa = _pause_source(deps, uid, str(a["action_id"]))
        except Exception as e: reply("ما كدرت أطفيها (%s). جرّب من «حملاتي»." % scrub(e, 80), None, cur_state); return True
        reply("جاري إيقاف «%s»…" % one["name"], None, cur_state)

        def go():
            st = _await_action(deps, pa, sleep=sleep)
            _post(deps, uid, tid, ("⏸ طفّيت حملة «%s» (تأكدنا من المنصة)." % one["name"]) if st.get("status") == "done" else "⚠️ إيقاف «%s» لسا ما تأكد (%s). افتح «حملاتي» وتأكد." % (one["name"], scrub(st.get("message") or "قيد التنفيذ", 80)), kind="report")
        spawn(go); return True
    if kind == "resume":
        reply("تشغيل حملة موقوفة يصرف من رصيدك، فيحتاج منك ضغطة تأكيد: افتح «حملاتي» واضغط ▶ تشغيل على حملة «%s»." % one["name"], None, cur_state); return True
    if kind == "extend":
        if not can_launch: reply(TRIAL_NO_LAUNCH, None, None); return True
        hrs = ext_hours({}, [text])
        if one["act"].get("last_status") == "PAUSED": reply("حملة «%s» موقوفة؛ التمديد ما يشغّلها. شغّلها من «حملاتي» أولاً." % one["name"], None, cur_state); return True
        if not hrs: reply("كم تريد أمدّد «%s»؟ اكتب المدة (مثلاً: يوم، 3 أيام، 12 ساعة) وبحد أقصى 7 أيام." % one["name"], None, cur_state); return True
        reply("جاري تمديد «%s» %d ساعة… أتأكد من تيك توك وأرجع لك بالنتيجة." % (one["name"], hrs), None, cur_state); _spawn_extend(deps, uid, tid, one, hrs, spawn); return True
    acts_sel = [c["act"] for c in chosen]
    try: items = collect_review_items(deps, tid, acts_sel, now(), keep_paused=True)
    except Exception as e: out("campaign_chat collect failed: %s" % scrub(e, 100)); items = []
    err = getattr(deps, "last_review_err", "")
    if not items:
        reply(("ما كدرت أقرأ حسابك بتيك توك هسه (%s). حاول بعد شوي." % err) if err else "حملة «%s» ما انلقت بحساب المنصة (محذوفة أو منقولة)." % (one["name"] if one else "—"), None, cur_state); return True
    if lst:
        nz = campaign_nlu.norm(text); life = {it_["name"]: campaign_nlu.lifecycle(it_) for it_ in items}
        want = None
        if re.search(r"موقوف|متوقف|موقفه", nz): want = ("paused", "stopped")
        elif re.search(r"منتهي|خلصت|منتهيه", nz): want = ("ended", "budget")
        elif re.search(r"معلق|مراجع|لسا ما بدت|بانتظار", nz): want = ("review", "waiting")
        show_all = bool(re.search(r"\bكل\b|الكل|جميع|كامل", nz)) and not want
        order = sorted(items, key=lambda c: (review.V_ORDER.get(c["v"], 9), -(c.get("spend_usd") or 0)))
        sel = [c for c in order if (want and campaign_nlu.lifecycle(c) in want) or (show_all) or (not want and not show_all and campaign_nlu.lifecycle(c) == "active")]
        hidden = [c for c in order if c not in sel]
        title = {None: "🟢 حملاتك النشطة (شغّالة وتصرف الحين)"}.get(None) if not want and not show_all else ("📋 كل حملاتك (آخر 14 يوم)" if show_all else "📋 الحملات اللي طلبتها")
        if not sel:
            msg = "ما عندك حملات نشطة هسه." if not want and not show_all else "ما لقيت حملات بهالحالة."
            if hidden: msg += " (عندك %d حملة غير نشطة: موقوفة/منتهية/معلّقة؛ اكتب «كل حملاتي» تشوفها)" % len(hidden)
            reply(msg, {"kind": "report"}, cur_state); return True
        body = "%s: %d\n\n" % (title, len(sel)) + "\n".join("• " + campaign_headline(c, compact=True) for c in sel[:12])
        if len(sel) > 12: body += "\n… و%d أخرى (افتح «حملاتي»)." % (len(sel) - 12)
        if hidden and not show_all: body += "\n\nغير النشطة (%d) ما انعرضت: اكتب «كل حملاتي» أو «الموقوفة» أو «المنتهية» تشوفها." % len(hidden)
        reply(body[:2900], {"kind": "report"}, cur_state); return True
    it = items[0]; head = campaign_headline(it); k = review.card(it); k["headline"] = head
    if campaign_nlu.lifecycle(it) == "active": k["rows"] = (k.get("rows") or [])[:6] + [("المدة المتبقية", campaign_nlu.remaining_text(it.get("age_h"), it.get("days"))[0])]
    body = head
    reply(body[:2900], {"kind": "report", "rcard": k}, cur_state); return True



AGENT_FAILS_SQL = ("SELECT coalesce(jsonb_agg(x), '[]'::jsonb)::text FROM (SELECT jsonb_build_object('m', left(a.message, 300), 'r', a.result, 'k', a.kind, 't', extract(epoch from a.created_at)::bigint) AS x FROM web.actions a "
                   "WHERE a.user_id = :'u'::uuid AND a.status = 'failed' AND a.kind IN ('tiktok_launch', 'meta_launch', 'snap_launch') AND a.created_at > now() - interval '3 days' ORDER BY a.created_at DESC LIMIT 3) q;")
AGENT_PREFLIGHT_SQL = "SELECT coalesce(web.tt_preflight(:'u'::uuid, :'a')::text, '{}');"
AGENT_CONN_AR = {"ok": "سليم ✅", "disabled": "تيك توك مو مفعّل لحسابك بالنظام", "not_ready": "الحساب قيد المراجعة الأمنية (فحص دوري) — ما يحتاج إعادة ربط", "expired": "انتهى الربط — يحتاج تجديد (لوحة التحكم ← 🔄 جدّد الربط)",
                 "auth": "انتهى الربط — يحتاج تجديد (لوحة التحكم ← 🔄 جدّد الربط)", "noperm": "تيك توك رفض صلاحية بعض حساباتك — جدّد الربط واختر كل حساباتك", "limit": "الحساب الإعلاني عليه حد/تنبيه من تيك توك (الرفع ممكن)"}


def _agent_failures(deps, uid):
    try: rows = json.loads(deps.psql(AGENT_FAILS_SQL, {"u": uid}) or "[]")
    except Exception: return []
    out = []
    for x in rows if isinstance(rows, list) else []:
        if isinstance(x, dict): out.append({"when": campaign_nlu.fmt_when(x.get("t")), "line": errdiag.one_line(x.get("m"), x.get("r"), x.get("k")), "msg": scrub(x.get("m") or "", 160)})
    return out


def _agent_conn(deps, uid, ctx):
    acc = next((a for a in (ctx.get("accounts") or []) if a.get("platform") != "meta"), None)
    if not acc: return None
    try: st = (json.loads(deps.psql(AGENT_PREFLIGHT_SQL, {"u": uid, "a": str(acc.get("id") or "")}) or "{}") or {}).get("state")
    except Exception: return None
    return st if st in AGENT_CONN_AR else None


AGENT_OFF = {"until": 0.0}      # Broker بدون llm.agent (قبل p307) أو رافضها: ما نكرر نداءً فاشلاً بكل رسالة (5 دقايق)


def agent_chat(deps, ctx, uid, tid, mid, text, cur_state, can_launch, reply, spawn, out=print, now=time.time, sleep=time.sleep, pick=None):
    """v118: الوكيل. True = عالج الرسالة (ردّ). False = ما كدر (Broker ما فيه llm.agent/خطأ) فيرجع المنادي للمساعد القديم. الأرقام/التنفيذ من الكود فقط."""
    if now() < AGENT_OFF["until"]: return False
    try: hist = json.loads(deps.psql(CHAT_HIST_SQL.format(u=uid, mid=int(mid))) or "[]")
    except Exception: hist = []
    h = []
    for x in hist[-10:] if isinstance(hist, list) else []:
        if isinstance(x, dict) and x.get("r") in ("u", "a"):
            tx = redact_text(x.get("t"))[:550]
            if tx: h.append({"r": x["r"], "t": tx})
    try: acts = [json.loads(x) for x in deps.psql(REVIEW_ACTIONS_SQL, {"u": uid}).splitlines() if x.strip()]
    except Exception as e:
        out("agent actions failed: %s" % scrub(e, 100)); return False
    camps = _camp_list(acts, ctx.get("accounts"))[:25]
    try: items = collect_review_items(deps, tid, [c["act"] for c in camps], now(), keep_paused=True) if camps else []
    except Exception as e: out("agent collect failed: %s" % scrub(e, 100)); items = []
    by_src = {it_.get("src"): it_ for it_ in items}      # v125: بالرفعة مو بالاسم (أسماء متطابقة بحسابات مختلفة)
    live = [c for c in camps if c["src"] in by_src]
    utexts = [text] + [x["t"] for x in reversed(h) if x.get("r") == "u"][:3]
    is_active = lambda c_: c_["src"] in by_src and campaign_nlu.lifecycle(by_src[c_["src"]]) == "active"
    try: extra = json.loads(deps.psql(ASSIST_EXTRA_SQL, {"u": uid}) or "{}")
    except Exception: extra = {}
    try: mem = review.memory_line(json.loads(deps.psql(MEMORY_SQL, {"u": uid}) or "{}"))
    except Exception: mem = ""
    base = review.compose_context(assist_context(ctx), str(extra.get("digest") or ""), review.pick_notes(extra.get("notes"), text), mem)
    fails = _agent_failures(deps, uid); cst = _agent_conn(deps, uid, ctx)
    when = time.strftime("%Y-%m-%d %H:%M", time.gmtime(now() + 3 * 3600))
    form = ("حملة قيد التجهيز عند العميل: " + assistant.form_status(cur_state, ctx.get("accounts") or [])) if cur_state and cur_state.get("form") else ""
    ac_ = lambda c_: (" · حساب: %s" % c_["acct"]) if c_.get("acct") else ""
    clines = [campaign_headline(by_src[c["src"]], compact=True) + ac_(c) for c in live] + ["📋 «%s»%s (رُفعت، لكن حالتها الحية غير مقروءة)" % (c["name"], ac_(c)) for c in camps if c["src"] not in by_src]
    base = "\n".join(x for x in (base, overview_context_line(tid, now)) if x)      # v140: ملخص حسابات تيك توك من الكاش الحي (بدون قراءة جديدة)
    cx = agent.build_context(base, "الآن (بغداد): " + when, clines, ["%s %s" % (f["when"], f["line"]) for f in fails], ("حالة ربط تيك توك: " + AGENT_CONN_AR[cst]) if cst else "", form)
    params = {"text": redact_text(text)[:1500] or ".", "context": cx}
    if h: params["history"] = h
    bctx = scrub_ctx(deps, tid) if ctx.get("launch", True) else service_ctx(deps)

    def call(p):
        try: return deps.broker({"ctx": bctx, "host": HOST, "acct": "", "params": p, "idem": "wg-" + secrets.token_hex(15), "platform": "llm", "op": "llm.agent"})
        except Exception as e: return {"ok": False, "error": {"class": "unreachable", "message": scrub(e, 60)}}
    plan, why = agent.plan_from(call(params))
    if not plan:
        out("agent unavailable: %s" % why)
        if why in ("unknown_op", "invalid_params", "unauthorized", "forbidden"): AGENT_OFF["until"] = now() + 300
        return False
    reads, mut, ask = agent.pick(plan["calls"])
    keep = lambda body, payload=None, st="done": reply(body, payload, cur_state, st)      # ردود الوكيل ما تمسح حملة قيد التجهيز

    blocks, payload, facts = [], None, []
    for c in reads:
        t, a = c["tool"], c["args"]
        if t == "list_campaigns":
            st = a.get("state") if a.get("state") in agent.LIST_STATES else "active"
            order = sorted(items, key=lambda c_: (review.V_ORDER.get(c_["v"], 9), -(c_.get("spend_usd") or 0)))
            want = {"active": ("active",), "paused": ("paused", "stopped"), "ended": ("ended", "budget"), "waiting": ("review", "waiting")}.get(st)
            sel = [x for x in order if st == "all" or campaign_nlu.lifecycle(x) in want]; hidden = len(order) - len(sel)
            ttl = {"active": "🟢 حملاتك النشطة", "paused": "⏸ الموقوفة", "ended": "🏁 المنتهية", "waiting": "⏳ المعلّقة", "all": "📋 كل حملاتك (آخر 14 يوم)"}[st]
            if not sel: b = "ما عندك حملات بهالحالة." + ((" (عندك %d حملة غير نشطة؛ قل «كل حملاتي»)" % hidden) if hidden and st == "active" else "")
            else:
                b = "%s: %d\n\n" % (ttl, len(sel)) + "\n".join("• " + campaign_headline(x, compact=True) for x in sel[:12]) + (("\n… و%d أخرى (افتح «حملاتي»)." % (len(sel) - 12)) if len(sel) > 12 else "")
                if hidden and st == "active": b += "\n\nغير النشطة (%d) ما انعرضت: قل «كل حملاتي»." % hidden
            blocks.append(b); facts.append("list_campaigns(%s): %d" % (st, len(sel)))
        elif t == "campaign_status":
            kind, cm = agent.resolve(a.get("name"), live, text, texts=utexts, prefer=is_active, pick=pick)
            if kind == "many": keep(agent.ask_many(cm), None); return True
            if kind == "none": blocks.append("ما لقيت حملة بهذا الاسم. حملاتك: " + ("، ".join("«%s»" % c_["name"] for c_ in live[:8]) or "لا توجد")); continue
            it = by_src[cm["src"]]; k = review.card(it); k["headline"] = campaign_headline(it)
            if campaign_nlu.lifecycle(it) == "active": k["rows"] = (k.get("rows") or [])[:6] + [("المدة المتبقية", campaign_nlu.remaining_text(it.get("age_h"), it.get("days"))[0])]
            blocks.append(campaign_headline(it)); payload = payload or {"kind": "report", "rcard": k}; facts.append("campaign_status: " + cm["name"])
        elif t == "report":
            tot = sum(float(x.get("spend_usd") or 0) for x in items); td = [x.get("spend_today_usd") for x in items if x.get("spend_today_usd") is not None]
            ac = [x for x in items if campaign_nlu.lifecycle(x) == "active"]
            b = "📊 ملخص حملاتك (من الكود): %d حملة، منها %d نشطة. إجمالي الصرف آخر 14 يوم %s$%s." % (len(items), len(ac), review._num(round(tot, 2)), (" وصرف اليوم %s$" % review._num(round(sum(td), 2))) if td else "")
            if a.get("range") in ("yesterday", "week"): b += " (تفصيل «أمس/الأسبوع» غير مفصول بالنظام؛ هذا إجمالي آخر 14 يوم)"
            blocks.append(b); facts.append("report")
        elif t == "accounts_overview":      # v140: كل حملات حسابات تيك توك (مو بس المرفوعة من الموقع)، تنسيق حتمي من الكود
            try: rows_, notes_ = account_overview(deps, ctx, tid, text); blocks.append(format_overview(rows_, notes_, a.get("state") if a.get("state") in ("all", "active", "paused", "ended", "today") else "all")); facts.append("accounts_overview: %d حساب" % len(rows_))
            except Exception as e: blocks.append("ما كدرت أقرأ حملات حساباتك الحين (%s)." % scrub(e, 80))
        elif t == "why_failed":
            if not fails: blocks.append("ما في رفعة فاشلة بآخر 3 أيام ✅")
            else: blocks.append("آخر رفعات فشلت:\n" + "\n".join("• %s — %s" % (f["when"], f["line"]) for f in fails)); facts.append("why_failed: %d" % len(fails))
        elif t == "connection_status":
            blocks.append("🔌 ربط تيك توك: " + (AGENT_CONN_AR[cst] if cst else "ما كدرت أفحصه هسه (ما عندك حساب تيك توك مربوط أو الفحص ما رد).")); facts.append("connection: %s" % cst)
        elif t == "howto":
            ht = agent.howto_text(a.get("topic")); blocks.append(ht or "ما عندي دليل جاهز لهذا الموضوع؛ اسألني بكلمات ثانية."); facts.append("howto")
    pending = None; ext_job = None
    if ask and not blocks and not mut: keep(str(ask["args"].get("question") or plan["say"])[:600] or plan["say"], None); return True
    if mut:
        t, a = mut["tool"], mut["args"]
        if not can_launch: keep(TRIAL_NO_LAUNCH, None); return True
        if t == "launch_campaign":
            try: r = assistant.handle(str(a.get("text") or text), ctx.get("accounts") or [], {**(ctx.get("opts") or {}), "obj_enabled": read_obj_enabled()}, cur_state)
            except Exception as e: out("agent launch parse error %s" % type(e).__name__); keep("ما قدرت أحوّل طلبك لحملة. اكتب التفاصيل (الحساب، الهدف، الميزانية، الأيام).", None); return True
            if r.get("launch"): create_draft(deps, uid, r, reply, out); return True
            reply(r.get("reply") or assistant.HELP, None, r.get("state") or cur_state); return True
        kind, cm = agent.resolve(a.get("name"), live or camps, text, strict=(t == "pause_campaign"), texts=utexts, prefer=is_active, pick=pick)
        if kind == "many": keep(agent.ask_many(cm), None); return True
        if kind == "none": keep("ما لقيت حملة بهذا الاسم. حملاتك: " + ("، ".join("«%s»" % c_["name"] for c_ in (live or camps)[:8]) or "لا توجد"), None); return True
        if t == "extend_campaign":
            hrs = ext_hours(a, utexts)
            if hrs and cm.get("src") in by_src and campaign_nlu.lifecycle(by_src[cm["src"]]) == "paused": blocks.append("حملة «%s» موقوفة؛ التمديد ما يشغّلها. شغّلها من «حملاتي» أولاً." % cm["name"])
            elif not hrs: blocks.append("كم تريد أمدّد «%s»؟ اكتب المدة (مثلاً: يوم، 3 أيام، 12 ساعة) وبحد أقصى 7 أيام." % cm["name"])
            else: ext_job = (cm, hrs); blocks.append("جاري تمديد «%s» %d ساعة… أتأكد من تيك توك وأرجع لك بالنتيجة." % (cm["name"], hrs))
        elif t == "resume_campaign":
            blocks.append("تشغيل حملة موقوفة يصرف من رصيدك فيحتاج ضغطة تأكيد منك: افتح «حملاتي» واضغط ▶ تشغيل على حملة «%s»." % cm["name"])
        elif t == "pause_campaign":
            a_ = cm["act"]
            if a_.get("last_status") == "PAUSED": blocks.append("حملة «%s» موقوفة أصلاً." % cm["name"])
            elif not UUID_RE.fullmatch(str(a_.get("action_id") or "")): blocks.append("ما كدرت أرجع لرفعة هذي الحملة؛ أوقفها من «حملاتي».")
            else:
                try: pending = (cm, _pause_source(deps, uid, str(a_["action_id"])))
                except Exception as e: blocks.append("ما كدرت أطفيها (%s). جرّب من «حملاتي»." % scrub(e, 80))
                else: blocks.append("جاري إيقاف «%s»…" % cm["name"])
    final = ""
    if blocks and (reads or mut):
        p2 = {**params, "results": agent.results_text(["تم تنفيذ الأدوات بالكود: " + "; ".join(facts or ["action"])] + [b[:900] for b in blocks])}
        plan2, _w = agent.plan_from(call(p2)); final = (plan2 or {}).get("say") or ""
    lead = final or plan["say"]
    lead = assistant.sanitize_assist(lead) or ""
    if ext_job: lead = ""      # لا ادّعاء نجاح قبل نتيجة تيك توك الفعلية (تجي برسالة منفصلة)
    body = ("\n\n".join(blocks) + (("\n\n" + lead) if lead and not (pending and not final) else ""))[:2900] if blocks else (lead or assistant.HELP)
    if not blocks and not lead: return False
    reply(body, payload, cur_state)
    if pending:
        cm, pa = pending

        def go():
            st_ = _await_action(deps, pa, sleep=sleep)
            _post(deps, uid, tid, ("⏸ طفّيت حملة «%s» (تأكدنا من المنصة)." % cm["name"]) if st_.get("status") == "done" else "⚠️ إيقاف «%s» لسا ما تأكد (%s). افتح «حملاتي» وتأكد." % (cm["name"], scrub(st_.get("message") or "قيد التنفيذ", 80)), kind="report")
        spawn(go)
    if ext_job: _spawn_extend(deps, uid, tid, ext_job[0], ext_job[1], spawn)
    return True


def create_draft(deps, uid, r, reply, out=print):
    """مسودة رفع من نتيجة assistant.handle (r['launch']) + بطاقة التأكيد. تُستعمل من المحادثة العادية ومن الوكيل (v118): المبالغ/الدول يحسبها الكود فقط."""
    pl, acct = r["launch"]["plan"], r["launch"]["account"]
    token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
    try:
        res = json.loads(deps.psql(CREATE_SQL, {"u": uid, "acct": acct, "kind": pl.get("kind", "tiktok_launch"), "params": json.dumps(pl["params"], ensure_ascii=False), "card": json.dumps(pl["card"], ensure_ascii=False), "usd": str(pl["usd"]), "cur": pl["currency"], "idem": idem, "hash": hashlib.sha256(token.encode()).hexdigest()}) or "{}")
        aid = str(res.get("action_id") or "")
        if not UUID_RE.fullmatch(aid): raise RuntimeError("no action id")
    except Exception as e:
        msg = str(e); why = next((v for k, v in ACT_ERR.items() if k in msg), "ما قدرت أجهّز المسودة. حاول بعد شوي.")
        reply("⚠️ " + why, state=r.get("state") if r.get("state") else None); return
    reply(r["reply"], {"confirm": {"action_id": aid, "token": token}, "card": pl["card"]}, r.get("state") or None); out("assistant draft %s" % aid[:8])      # v106: الحالة تبقى بعد البطاقة حتى التعديلات («ميزانية 30») تنطبق


def process_chat(deps, out=print, spawn=_spawn):
    """يعالج رسالة محادثة واحدة. يرجع True لو لقى شي."""
    deps.psql(CHAT_SWEEP_SQL)
    row = deps.psql(CHAT_CLAIM_SQL)
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: out("chat claim parse failed"); return True
    uid, tid, mid = str(j.get("user_id") or ""), str(j.get("tenant_id") or ""), str(j.get("msg_id") or "")
    if not (UUID_RE.fullmatch(uid) and UUID_RE.fullmatch(tid) and mid.isdigit()): out("bad chat ids"); return True

    def reply(body, payload=None, state=None, st="done"):
        try: deps.psql(CHAT_REPLY_SQL, {"u": uid, "t": tid, "mid": mid, "st": st, "body": body[:2900], "payload": json.dumps(payload, ensure_ascii=False) if payload else "", "state": json.dumps(state, ensure_ascii=False) if state else ""})
        except Exception as e: out("reply write failed: %s" % scrub(e, 160))
    try: ctx = json.loads(deps.psql(CHAT_CTX_SQL.format(u=uid)) or "{}")
    except Exception as e: reply("ما قدرت أجهّز سياق المحادثة (%s). حاول بعد شوي." % scrub(e, 80), st="failed"); return True
    if not ctx.get("enabled"): reply("المحادثة غير مفعّلة لحسابك (أو انتهت تجربتك).", st="failed"); return True
    can_launch = bool(ctx.get("launch", ctx.get("enabled")))
    try: props = json.loads(deps.psql(PROPOSALS_OPEN_SQL, {"u": uid}) or "[]")
    except Exception: props = []
    cur_state = ctx.get("state") if isinstance(ctx.get("state"), dict) else None
    rv = review.parse_reply(j.get("text"), props, in_form=bool((cur_state or {}).get("form"))) if props else None
    if rv:      # رد على اقتراح الموظف (نعم/طفّي/بدّل/كرّر/لا): قبل فهم الرسالة كأمر جديد
        if rv["act"] in ("accept", "change", "repeat") and not can_launch: reply(TRIAL_NO_LAUNCH, None, None); return True
        keep = lambda body, payload=None, state=None, st="done": reply(body, payload, state if state is not None else cur_state, st)      # v69: ردود الاقتراحات ما تمسح حملة قيد التجهيز
        try: return handle_proposal(deps, ctx, uid, tid, rv, props, keep, spawn, out)
        except Exception as e: out("proposal error %s" % type(e).__name__); reply("صار خطأ بتنفيذ ردّك. جرّب من جديد أو اكتب الأمر كامل.", st="failed"); return True
    if proactive.is_optout(j.get("text")) or proactive.is_optin(j.get("text")):      # v138: «لا تراسلني» / «فعّل المبادرة» (تفقّد الخمول فقط؛ تنبيه الرصيد يبقى)
        on = proactive.is_optin(j.get("text")); reply(proactive.OPTIN_REPLY if on else proactive.OPTOUT_REPLY, {"sub": "optin" if on else "optout"}, cur_state); return True
    if proactive.is_balance_q(j.get("text")):      # v138: «شكد رصيدي؟» ← قراءة حقيقية (بخيط مستقل)، بدون ما نمسح حملة قيد التجهيز
        def do_bal():
            try: txt = format_balances(read_menu_balances(deps, read_ctx(deps, tid), tid))
            except Exception as e: out("balance chat failed: %s" % scrub(e, 100)); txt = "ما كدرت أقرأ رصيدك الحين (%s). جرّب بعد شوي أو شوف الأرصدة من لوحة الموقع." % scrub(e, 80)
            reply(txt, None, cur_state)
        spawn(do_bal); return True
    dfn = promo_lexicon.lookup(j.get("text"))      # v140: «شنو يعني CPM؟» ← تعريف حتمي من القاموس المركزي (بدون ما نمسح حملة قيد التجهيز)
    if dfn: reply(dfn, None, cur_state); return True
    clar = None      # v137: رد قصير على سؤال توضيح من الموظف («بحساب بنين وداليا»، «اخر وحده»، «2»، «يومين») يكمّل الأمر الأصلي
    try: clar = agent.clarify(json.loads(deps.psql(CHAT_HIST_SQL.format(u=uid, mid=int(mid))) or "[]"), j.get("text"))
    except Exception: clar = None
    eff_text, eff_pick = (clar["text"], clar["pick"]) if clar else (j.get("text"), None)
    try:      # v116: أسئلة/أوامر الحملات بالاسم (حالة/قائمة/إيقاف/تمديد/تشغيل) قبل منطق رفع حملة جديدة
        if campaign_chat(deps, ctx, uid, tid, eff_text, cur_state, can_launch, reply, spawn, out, pick=eff_pick): return True
    except Exception as e: out("campaign_chat error %s" % type(e).__name__)
    def _ilk(acct, names): return lookup_interests(deps, read_ctx(deps, tid), acct, names)      # كسول: يُستدعى فقط لما العميل يكتب اهتمامات
    if clar and ctx.get("assist"): r = {"unknown": True, "reply": assistant.HELP}      # v137b: الرد يكمّل سؤال توضيح على حملة ← للوكيل مباشرة، النموذج المفتوح ما ياخذ «يومين» كمدة حملته
    else:
        try: r = assistant.handle(j.get("text"), ctx.get("accounts") or [], {**(ctx.get("opts") or {}), "obj_enabled": read_obj_enabled(), "interest_lookup": _ilk}, ctx.get("state"))
        except Exception as e: out("assistant error %s" % type(e).__name__); reply("صار خطأ بفهم الرسالة. اكتبها من جديد أو اكتب «إلغاء».", st="failed"); return True
    if (r.get("launch") or r.get("pause")) and not can_launch:
        reply(TRIAL_NO_LAUNCH, None, None); return True
    if r.get("launch"):
        create_draft(deps, uid, r, reply, out); return True
    if r.get("pause"):
        pz = r["pause"]; idem = "wc-" + secrets.token_hex(15)
        reply(r["reply"], None, None)

        def do_pause():      # بخيط مستقل: فحص عشرات الحسابات يأخذ وقت وما لازم يوقّف الرد على بقية الرسائل
            try: resp = deps.broker({"ctx": scrub_ctx(deps, tid), "host": HOST, "acct": "", "params": {"name": pz["name"], "accounts": pz["accounts"]}, "idem": idem, "platform": "tiktok", "op": "tiktok.pause_by_name"})
            except subprocess.TimeoutExpired: resp = {"ok": False, "error": {"message": "انتهت مهلة الانتظار"}}
            except Exception as e: resp = {"ok": False, "error": {"message": "تعذّر الاتصال بـBroker: " + scrub(e, 80)}}
            try: deps.psql(CHAT_REPLY_SQL, {"u": uid, "t": tid, "mid": "0", "st": "done", "body": format_pause(resp, pz["name"])[:2900], "payload": "", "state": ""})
            except Exception as e: out("pause reply write failed: %s" % scrub(e, 160))
        spawn(do_pause)
        return True
    if (r.get("unknown") or r.get("soft_unknown")) and ctx.get("assist"):      # v137: حملة قيد التجهيز + رسالة ما فهمها النموذج ← للوكيل الذكي بدل «ما فهمت» الجافة
        try:      # v116: حملات العميل الأخيرة (أسماء فقط) تدخل سياق الذكاء الاصطناعي حتى يجاوب عن حملاته بدل شرح عام
            cl = _camp_list([json.loads(x) for x in deps.psql(REVIEW_ACTIONS_SQL, {"u": uid}).splitlines() if x.strip()])
            if cl: ctx["camps_line"] = "حملاتك الأخيرة من الموقع: " + "، ".join("«%s»" % c["name"] for c in cl[:10]) + ". إذا سأل عن حملة منها اطلب منه يكتب اسمها مع «شلون» أو «شكد صرفت» حتى أعرض له أرقامها الحقيقية؛ لا تخترع أرقام."
        except Exception: pass
        def do_assist():      # بخيط مستقل: الذكاء الاصطناعي ياخذ ثواني وما لازم يوقّف بقية الرسائل
            try:
                if agent_chat(deps, ctx, uid, tid, mid, eff_text, cur_state, can_launch, reply, spawn, out, pick=eff_pick): return      # v118: الوكيل (يرجع False إذا Broker ما فيه llm.agent/فشل ← المساعد القديم)
            except Exception as e: out("agent error %s" % type(e).__name__)
            txt, ok = ask_assist(deps, uid, tid, mid, j.get("text"), ctx)
            if ok:
                txt = assistant.sanitize_assist(txt) or ("ما فهمت سؤالك بالضبط. اكتبه بكلمات ثانية" + ((". وحملتك قيد التجهيز باقية محفوظة: " + assistant.form_status(cur_state, ctx.get("accounts") or [])) if cur_state and cur_state.get("form") else "."))
            reply(txt if ok else (r["reply"] if r.get("soft_unknown") else assistant.HELP + ASSIST_DOWN), None, cur_state)      # v69: جواب الذكاء الاصطناعي ما يمسح حالة الحملة الجارية
        spawn(do_assist); return True
    reply(r.get("reply") or assistant.HELP, None, r.get("state") or None); return True


# ---- v51: مراجعة الحملات الساعية + اقتراحات الموظف الذكي (طفّي/بدّل الجمهور/كرّر) بموافقة العميل. الأحكام بقواعد ثابتة (actions/review.py)، والتنفيذ بنفس مسارات الأمان ----
REVIEW_EVERY_MIN = 55
ACT_KINDS = "('tiktok_launch','meta_launch','snap_launch')"
REVIEW_DUE_SQL = ("SELECT jsonb_build_object('user_id', u.user_id, 'tenant_id', u.tenant_id)::text FROM web.users u LEFT JOIN web.review_state s ON s.user_id = u.user_id "
                  "WHERE u.status = 'active' AND (u.trial_ends_at IS NULL OR u.trial_ends_at > now()) AND web.chat_enabled(u.user_id) "
                  "AND EXISTS (SELECT 1 FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN " + ACT_KINDS + " AND a.status = 'done' AND a.created_at > now() - interval '14 days' AND a.result->>'campaign_id' IS NOT NULL) "
                  "AND (s.last_review_at IS NULL OR s.last_review_at < now() - interval '%d minutes') ORDER BY coalesce(s.last_review_at, 'epoch'::timestamptz) LIMIT 1;" % REVIEW_EVERY_MIN)
REVIEW_MARK_SQL = "INSERT INTO web.review_state (user_id, last_review_at) VALUES (:'u'::uuid, now()) ON CONFLICT (user_id) DO UPDATE SET last_review_at = now();"
REVIEW_ACTIONS_SQL = ("SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'ad_account', a.ad_account, 'currency', a.currency, 'params', a.params, 'cid', a.result->>'campaign_id', 'created', extract(epoch from a.created_at)::bigint, "
                      "'g_spend', g.last_spend_usd, 'g_results', g.last_results, 'g_fresh', coalesce(g.checked_at > now() - interval '30 minutes' AND g.read_fails = 0 AND g.last_spend_usd IS NULL, false), 'g_stopped', coalesce(g.stopped, false), 'g_why', g.stop_reason, "
                      "'last_status', (SELECT p.params->>'status' FROM web.actions p WHERE p.user_id = a.user_id AND p.kind = 'campaign_status' AND p.status = 'done' AND p.params->>'campaign_id' = a.result->>'campaign_id' ORDER BY p.created_at DESC LIMIT 1), "
                      "'seq', (SELECT x.seq FROM web.proposals x WHERE x.user_id = a.user_id AND x.campaign_id = a.result->>'campaign_id' AND x.status = 'open' LIMIT 1), "
                      "'recent', EXISTS (SELECT 1 FROM web.proposals y WHERE y.user_id = a.user_id AND y.campaign_id = a.result->>'campaign_id' AND y.status IN ('declined','accepted','done') AND y.updated_at > now() - interval '12 hours'), "
                      "'variants', (SELECT x.variants FROM web.proposals x WHERE x.user_id = a.user_id AND x.campaign_id = a.result->>'campaign_id' AND x.status = 'open' LIMIT 1))::text "
                      "FROM web.actions a LEFT JOIN web.camp_guard g ON g.tenant_id = a.tenant_id AND g.campaign_id = a.result->>'campaign_id' AND g.platform = CASE a.kind WHEN 'meta_launch' THEN 'meta' ELSE 'snapchat' END "
                      "WHERE a.user_id = :'u'::uuid AND a.kind IN " + ACT_KINDS + " AND a.status = 'done' AND a.created_at > now() - interval '14 days' AND a.result->>'campaign_id' IS NOT NULL ORDER BY a.created_at DESC LIMIT 60;")
PROPOSAL_NEW_SQL = ("INSERT INTO web.proposals (user_id, tenant_id, seq, kind, platform, ad_account, campaign_id, source_action, variants, verdict) "
                    "SELECT :'u'::uuid, :'t'::uuid, (SELECT coalesce(max(seq), 0) + 1 FROM web.proposals WHERE user_id = :'u'::uuid AND status = 'open'), :'kind', :'plat', :'acct', :'cid', :'src'::uuid, :'vars'::jsonb, :'verdict' "
                    "WHERE EXISTS (SELECT 1 FROM web.actions WHERE action_id = :'src'::uuid AND user_id = :'u'::uuid AND status = 'done') ON CONFLICT DO NOTHING RETURNING seq;")
PROPOSAL_EXPIRE_SQL = "UPDATE web.proposals SET status = 'expired', updated_at = now() WHERE status = 'open' AND expires_at < now();"
PROPOSALS_OPEN_SQL = ("SELECT coalesce(jsonb_agg(jsonb_build_object('proposal_id', proposal_id, 'seq', seq, 'kind', kind, 'platform', platform, 'cid', campaign_id, 'src', source_action, 'ad_account', ad_account, 'variants', variants) ORDER BY seq), '[]'::jsonb)::text "
                      "FROM web.proposals WHERE user_id = :'u'::uuid AND status = 'open' AND expires_at > now();")
PROPOSAL_SET_SQL = "UPDATE web.proposals SET status = :'st', message = nullif(:'msg', ''), updated_at = now() WHERE proposal_id = :'p'::uuid AND user_id = :'u'::uuid AND status IN ('open','accepted');"
SRC_ACTION_SQL = ("SELECT jsonb_build_object('kind', kind, 'params', params, 'ad_account', ad_account, 'currency', currency, 'cid', result->>'campaign_id', "
                  "'name', coalesce(params->>'campaign_name', params->>'name', ''))::text FROM web.actions WHERE action_id = :'a'::uuid AND user_id = :'u'::uuid AND status = 'done' AND kind IN " + ACT_KINDS + ";")
REPLACE_SET_SQL = "UPDATE web.actions SET replaces_campaign = :'cid' WHERE action_id = :'a'::uuid AND user_id = :'u'::uuid AND status = 'draft';"
REPLACES_SQL = ("SELECT jsonb_build_object('user_id', a.user_id, 'tenant_id', a.tenant_id, 'cid', a.replaces_campaign, 'src', (SELECT p.source_action FROM web.proposals p WHERE p.user_id = a.user_id AND p.campaign_id = a.replaces_campaign ORDER BY p.created_at DESC LIMIT 1), "
                "'name', coalesce(a.params->>'campaign_name', a.params->>'name', ''))::text FROM web.actions a WHERE a.action_id = :'a'::uuid AND a.status = 'done' AND a.replaces_campaign IS NOT NULL;")
STATUS_CREATE_SQL = "SELECT web.campaign_status_create(:'u'::uuid, :'src'::uuid, 'PAUSED', :'idem', :'hash');"
ACTION_STATE_SQL = "SELECT jsonb_build_object('status', status, 'message', coalesce(message, ''))::text FROM web.actions WHERE action_id = :'a'::uuid;"
REVIEW_MSG_SQL = ("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', :'body', :'payload'::jsonb FROM web.users u "
                  "WHERE u.user_id = :'u'::uuid AND u.status = 'active' AND web.chat_enabled(u.user_id);")
REVIEW_DIGEST_SQL = "UPDATE web.review_state SET last_digest = :'d' WHERE user_id = :'u'::uuid;"
ASSIST_EXTRA_SQL = ("SELECT jsonb_build_object('digest', coalesce((SELECT last_digest FROM web.review_state WHERE user_id = :'u'::uuid), ''), "
                    "'notes', coalesce((SELECT jsonb_agg(jsonb_build_object('title', title, 'body', body, 'tags', tags)) FROM (SELECT title, body, tags FROM web.assistant_notes WHERE active ORDER BY note_id DESC LIMIT 60) x), '[]'::jsonb))::text;")
MEMORY_SQL = ("SELECT coalesce((SELECT jsonb_build_object('note', m.note, 'facts', m.facts) FROM web.client_memory m "
              "WHERE m.tenant_id = (SELECT u.tenant_id FROM web.users u WHERE u.user_id = :'u'::uuid)), '{}'::jsonb)::text;")      # ذاكرة عميل المستخدم فقط (tenant من المستخدم نفسه، مو من الطلب)
TT_RUNNING = {"on": True, "warn": True, "wait": True, "off": False, "done": False}


def _act_obj(kind, p):
    p = p if isinstance(p, dict) else {}
    return (p.get("objective_key") or "whatsapp") if kind == "meta_launch" else (p.get("objective") or "traffic")


META_ST_CACHE, META_ST_TTL = {}, 60
META_CODE = {"ACTIVE": ("on", ""), "PAUSED": ("off", ""), "CAMPAIGN_PAUSED": ("off", ""), "ADSET_PAUSED": ("off", ""), "ARCHIVED": ("off", ""), "DELETED": ("off", ""),
             "PENDING_REVIEW": ("warn", "قيد المراجعة"), "IN_PROCESS": ("warn", "قيد المراجعة"), "PENDING_BILLING_INFO": ("warn", "مشكلة دفع"), "DISAPPROVED": ("warn", "مرفوضة"), "WITH_ISSUES": ("warn", "فيها مشكلة")}


def meta_status_map(deps, ctx, tid, acct, now=time.time):
    """v141: حالة حملات حساب فيسبوك الحية (effective_status) بقراءة وحدة (meta.read_campaigns، قراءة فقط) مع كاش 60ث ← {campaign_id: status}. الفشل يرمي (المستدعي يعتبرها غير معروفة)."""
    key = (tid, acct); hit = META_ST_CACHE.get(key)
    if hit and now() - hit[0] < META_ST_TTL: return hit[1]
    m, after = {}, None
    for _ in range(3):
        prm = {"fields": "id,effective_status", "limit": 200}
        if after: prm["after"] = after
        body = _call(deps, ctx, "meta.read_campaigns", acct, prm)
        for x in _guard_rows(body):
            if re.fullmatch(r"[0-9]{5,25}", str(x.get("id") or "")): m[str(x["id"])] = str(x.get("effective_status") or "")
        pg = body.get("paging") if isinstance(body, dict) else None
        after = (((pg or {}).get("cursors") or {}).get("after") if isinstance(pg, dict) and pg.get("next") else None)
        if not after: break
    if len(META_ST_CACHE) > 200: META_ST_CACHE.clear()
    META_ST_CACHE[key] = (now(), m)
    return m


def collect_review_items(deps, tid, acts, now_ts, keep_paused=False):
    """حملات المستخدم (من إجراءات الرفع الناجحة) مع الصرف والنتائج: تيك توك من قراءة الحساب، فيسبوك/سناب من حالة الحارس المخزّنة (تتحدّث كل 5 دقايق). ما نخترع رقم: غير المقروء = nodata."""
    items, tt, tt_gone, ctx, mt = [], {}, {}, "", {}
    for a in acts:
        kind = a.get("kind"); plat = {"meta_launch": "meta", "snap_launch": "snapchat"}.get(kind, "tiktok"); p = a.get("params") if isinstance(a.get("params"), dict) else {}
        cid = str(a.get("cid") or ""); obj = _act_obj(kind, p); age = max(0.0, (now_ts - float(a.get("created") or now_ts)) / 3600.0)
        paused_by_user = a.get("last_status") == "PAUSED"
        if paused_by_user and not keep_paused: continue                              # أوقفها العميل من الموقع: ما تظهر بالتقرير (v116: تظهر فقط بسؤال الحالة)
        base = {"days": p.get("days"), "created_ts": a.get("created"), "src": str(a.get("action_id") or ""), "paused_by_user": paused_by_user, "cur": str(a.get("currency") or "USD"), "plat": plat, "name": scrub(p.get("campaign_name") or p.get("name") or "حملة", 60), "obj": obj, "age_h": age, "cid": cid, "action": a, "kind": kind, "acct": str(a.get("ad_account") or "")}
        sp = rs = None; running = None; stopped_by = None
        if plat == "tiktok":
            acct = str(a.get("ad_account") or "")
            if acct not in tt:
                try:
                    ctx = ctx or read_ctx(deps, tid); r0 = read_campaigns(deps, ctx, acct, a.get("currency"), today=True); tt[acct] = {x["id"]: x for x in r0.get("items", [])}; tt_gone[acct] = set(r0.get("gone") or [])
                except Exception as e: tt[acct] = None; deps.last_review_err = scrub(e, 80)
            m = (tt.get(acct) or {}).get(cid) if tt.get(acct) is not None else None
            if tt.get(acct) is not None and m is None and cid in tt_gone.get(acct, ()): continue     # انحذفت من تيك توك: ما تنعرض بالتقرير
            if m is not None:
                sp = review.usd(m.get("spend"), a.get("currency")); rs = m.get("results"); running = TT_RUNNING.get(m.get("code"))
                base.update({"spend_raw": m.get("spend"), "spend_today_raw": m.get("spend_today"), "spend_today_usd": review.usd(m.get("spend_today"), a.get("currency")) if m.get("spend_today") is not None else None})
                base.update({"impressions": m.get("impressions"), "clicks": m.get("clicks"), "ts_label": m.get("label"), "ts_code": m.get("code")})
                if sp is None: base["why_nodata"] = "تيك توك ما رجّع لها صرف بعد (غالباً ما صرفت)"
            elif tt.get(acct) is not None: continue                                                     # ما انلقت بحساب تيك توك (محذوفة/منقولة): مو نشطة، ما نعمل لها بطاقة
            else: continue                                                                               # فشلت قراءة الحساب: ما نسوي بطاقة لكل حملة؛ التقرير يذكر العطل بسطر وحد (last_review_err)
        else:
            try: sp = float(a["g_spend"]) if a.get("g_spend") is not None else None; rs = float(a["g_results"]) if a.get("g_results") is not None else None
            except Exception: sp = rs = None
            if a.get("g_stopped"): stopped_by = scrub(a.get("g_why") or "أوقفها الحارس", 100)
            if plat == "meta" and not stopped_by:          # v141: حالة حية من فيسبوك (قراءة فقط). ما انقرأت ← تبقى «غير معروفة» (ما نخمّن)
                acct = str(a.get("ad_account") or "")
                if acct not in mt:
                    try: ctx = ctx or read_ctx(deps, tid); mt[acct] = meta_status_map(deps, ctx, tid, acct)
                    except Exception: mt[acct] = None
                code, lab = META_CODE.get((mt.get(acct) or {}).get(cid) or "", ("", ""))
                if code:
                    running = TT_RUNNING.get(code); base.update({"ts_code": code, "ts_label": lab})
                    if running is True and sp is None and a.get("g_fresh"): sp, rs = 0.0, (rs if rs is not None else 0.0)      # الحارس قرأ حساب فيسبوك قبل شوية وما رجع صف صرف + الحملة فعلاً ACTIVE ← ما صرفت بعد (صفر حقيقي مو تخمين)
        ev = review.evaluate({"obj": obj, "spend_usd": sp, "results": rs, "age_h": age, "running": running, "stopped_by": stopped_by})
        base.update(ev); base.update({"spend_usd": sp, "results": rs})
        if paused_by_user: base["v"] = "paused"
        if not keep_paused and (base["v"] in ("paused",) or (base["v"] == "stopped" and age > 48)): continue
        items.append(base)
    return items


def process_review(deps, out=print, now=time.time):
    """تقرير ساعي لكل مستخدم عنده حملات شغّالة (كل ~55 دقيقة): حكم كل حملة + اقتراحات مرقّمة. يرجع True لو أرسل شي."""
    try: deps.psql(PROPOSAL_EXPIRE_SQL); row = deps.psql(REVIEW_DUE_SQL)
    except Exception as e: out("review due failed: %s" % scrub(e, 100)); return False
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: return False
    uid, tid = str(j.get("user_id") or ""), str(j.get("tenant_id") or "")
    if not (UUID_RE.fullmatch(uid) and UUID_RE.fullmatch(tid)): return False
    try: deps.psql(REVIEW_MARK_SQL, {"u": uid})                                    # نسجّل أول: بدون عاصفة إعادة محاولة لو فشل شي
    except Exception as e: out("review mark failed: %s" % scrub(e, 100)); return False
    try: acts = [json.loads(x) for x in deps.psql(REVIEW_ACTIONS_SQL, {"u": uid}).splitlines() if x.strip()]
    except Exception as e: out("review actions failed: %s" % scrub(e, 100)); return True
    deps.last_review_err = ""
    items = collect_review_items(deps, tid, acts, now())
    if not items:
        if deps.last_review_err:                                                                            # ما نسكت عن عطل القراءة: سطر وحد
            try: deps.psql(REVIEW_MSG_SQL, {"u": uid, "body": "ℹ️ ما كدرت أقرأ بعض حسابات تيك توك الحين (%s). أحاول بالساعة الجاية." % deps.last_review_err, "payload": json.dumps({"kind": "report"}, ensure_ascii=False)})
            except Exception as e: out("review send failed: %s" % scrub(e, 100))
        return True
    for it in items:
        a = it["action"]; it["seq"] = a.get("seq") if it["v"] in ("weak", "strong") else None
        if it["v"] not in ("weak", "strong") or it["seq"] or a.get("recent") or not UUID_RE.fullmatch(str(a.get("action_id") or "")): continue
        kind = "relaunch" if it["v"] == "weak" else "repeat"; vs = review.make_variants(it["kind"], it["obj"], a.get("params")) if kind == "relaunch" else []
        try:
            r = deps.psql(PROPOSAL_NEW_SQL, {"u": uid, "t": tid, "kind": kind, "plat": it["plat"], "acct": str(a.get("ad_account")), "cid": it["cid"], "src": str(a["action_id"]), "vars": json.dumps(vs, ensure_ascii=False), "verdict": it["v"]})
            if r.strip().isdigit(): it["seq"] = int(r.strip()); a["variants"] = vs
        except Exception as e: out("proposal insert failed: %s" % scrub(e, 100))
    for it in items:
        vs = it["action"].get("variants"); it["variants"] = [x.get("label") for x in vs if isinstance(x, dict) and x.get("label")] if isinstance(vs, list) else []
    msgs = review.build_cards(items)                                                                                  # [(نص احتياطي, payload فيه rcard)]
    try: deps.psql(REVIEW_DIGEST_SQL, {"u": uid, "d": review.digest(items)})
    except Exception as e: out("review digest failed: %s" % scrub(e, 80))
    if deps.last_review_err: msgs[0] = ((msgs[0][0] + "\nℹ️ ما كدرت أقرأ بعض حسابات تيك توك الحين (%s). أحاول بالساعة الجاية." % deps.last_review_err)[:2900], msgs[0][1])
    for m, pl in msgs:
        try: deps.psql(REVIEW_MSG_SQL, {"u": uid, "body": m, "payload": json.dumps(pl, ensure_ascii=False)})
        except Exception as e: out("review send failed: %s" % scrub(e, 100)); break
    out("review sent %s (%d campaigns)" % (uid[:8], len(items))); return True


def format_balances(m):
    """نص رد «شكد رصيدي؟» من read_menu_balances (نصوص جاهزة؛ المفقود «غير متاح»)."""
    g = lambda k: (m.get(k) or {}).get("text") or "غير متاح"
    return "💰 أرصدتك الحين:\n• تيك توك: %s\n• فيسبوك: %s\n• سناب شات: %s" % (g("tiktok"), g("meta"), g("snap"))


# ---- v138: الموظف الذكي يبادر: تنبيه رصيد تيك توك المنخفض + تفقّد العميل الخامل (5 ساعات، مرة باليوم، 9ص–10م بغداد). الحالة من web.chat_messages (payload.sub) بدون جداول جديدة ----
PROACT_SQL = ("SELECT jsonb_build_object('user_id', u.user_id, 'tenant_id', u.tenant_id, "
              "'activity', extract(epoch from greatest(coalesce((SELECT max(m.created_at) FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.role = 'user'), 'epoch'::timestamptz), coalesce(u.last_login_at, 'epoch'::timestamptz), "
              "coalesce((SELECT max(s.last_seen_at) FROM web.sessions s WHERE s.user_id = u.user_id), 'epoch'::timestamptz), u.created_at))::bigint, "
              "'checkin', extract(epoch from coalesce((SELECT max(m.created_at) FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.payload->>'sub' = 'checkin'), 'epoch'::timestamptz))::bigint, "
              "'lowbal', extract(epoch from coalesce((SELECT max(m.created_at) FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.payload->>'sub' = 'lowbal'), 'epoch'::timestamptz))::bigint, "
              "'optout', coalesce((SELECT m.payload->>'sub' FROM web.chat_messages m WHERE m.user_id = u.user_id AND m.payload->>'sub' IN ('optout','optin') ORDER BY m.msg_id DESC LIMIT 1), '') = 'optout', "
              "'hour', extract(hour from now() AT TIME ZONE 'Asia/Baghdad')::int, 'day', extract(doy from now() AT TIME ZONE 'Asia/Baghdad')::int)::text "
              "FROM web.users u WHERE u.status = 'active' AND (u.trial_ends_at IS NULL OR u.trial_ends_at > now()) AND web.chat_enabled(u.user_id) "
              "AND coalesce(u.last_login_at, u.created_at) > now() - interval '30 days' ORDER BY u.user_id;")
_PROACT_TRIED, _PROACT_BAL = {}, {}      # بالذاكرة: آخر محاولة لكل (مستخدم، نوع) حتى ما نعيد المحاولة كل دقيقة لو الإرسال ما انكتب


def tiktok_balances(deps, ctx, tid):
    """أرصدة تيك توك رقمية [{label, balance, currency}]: رصيد الـBC إذا مضبوط وإلا لكل حساب (أول 6). قراءة فقط؛ الفاشل يُتجاهل."""
    try:
        bc = read_bc_balance(deps, ctx, tid)
        if bc.get("balance") is not None: return [{"label": "رصيد الوكالة", "balance": bc["balance"], "currency": bc.get("currency") or ""}]
        return []
    except RuntimeError: pass
    rows = [l.split("|") for l in (deps.psql(MENU_ACCTS_SQL, {"tid": tid}) or "").splitlines() if l.count("|") == 2]
    res = []
    for r in [r for r in rows if r[0] == "tiktok" and re.fullmatch(r"[0-9]{5,25}", r[1])][:6]:
        try: b = read_balance(deps, ctx, r[1])
        except Exception: continue
        if isinstance(b, dict) and b.get("balance") is not None: res.append({"label": "حساب %s" % r[1][-6:], "balance": b["balance"], "currency": b.get("currency") or r[2]})
    return res


def process_proactive(deps, out=print, now=time.time):
    """مبادرات الموظف: مستخدم واحد لكل استدعاء (دوري). تفقّد الخمول أولاً (رخيص: DB فقط)، بعده فحص رصيد تيك توك (مرة بالساعة لكل مستخدم). يرجع True لو أرسل شي."""
    try: rows = [json.loads(x) for x in (deps.psql(PROACT_SQL) or "").splitlines() if x.strip()]
    except Exception as e: out("proact list failed: %s" % scrub(e, 100)); return False
    t = now()
    def send(uid, body, sub):
        _PROACT_TRIED[(uid, sub)] = t
        deps.psql(REVIEW_MSG_SQL, {"u": uid, "body": body, "payload": json.dumps({"kind": "alert", "sub": sub}, ensure_ascii=False)}); return True
    for j in rows:
        uid, tid = str(j.get("user_id") or ""), str(j.get("tenant_id") or "")
        if not (UUID_RE.fullmatch(uid) and UUID_RE.fullmatch(tid)): continue
        if t - _PROACT_TRIED.get((uid, "checkin"), 0) > 3600 and proactive.checkin_due(t, j.get("activity"), max(j.get("checkin") or 0, _PROACT_TRIED.get((uid, "checkin"), 0)), j.get("hour", 0), j.get("optout")):
            try: send(uid, proactive.checkin_text(uid, j.get("day") or 0), "checkin"); out("proact checkin %s" % uid[:8]); return True
            except Exception as e: out("proact checkin failed: %s" % scrub(e, 100)); return False
        if t - _PROACT_BAL.get(uid, 0) < proactive.BAL_CHECK_GAP_S or t - max(j.get("lowbal") or 0, _PROACT_TRIED.get((uid, "lowbal"), 0)) < proactive.LOWBAL_GAP_H * 3600: continue
        _PROACT_BAL[uid] = t
        try: items = proactive.low_items(tiktok_balances(deps, read_ctx(deps, tid), tid))
        except Exception as e: out("proact balance read failed: %s" % scrub(e, 100)); return False      # غير جاهز/مو مربوط: بدون ضجيج
        if items:
            try: send(uid, proactive.lowbal_text(items), "lowbal"); out("proact lowbal %s" % uid[:8]); return True
            except Exception as e: out("proact lowbal failed: %s" % scrub(e, 100)); return False
        return False
    return False


# ---- v139: إشعارات الهاتف (Web Push): كل رسالة تنبيه/إيقاف جديدة من الموظف الذكي (payload.kind alert|stop) تنرسل لأجهزة المستخدم المشتركة إذا لسه ما قراها. مفتاح VAPID ينولد أول مرة ويُخزَّن بـweb.push_cfg (الخاص ما يوصل للبوابة) ----
PUSH_CFG_SQL = "SELECT coalesce(jsonb_object_agg(k, v), '{}'::jsonb)::text FROM web.push_cfg;"
PUSH_CFG_SET_SQL = "INSERT INTO web.push_cfg (k, v) VALUES ('vapid_priv', :'priv'), ('vapid_pub', :'pub') ON CONFLICT (k) DO NOTHING;"
PUSH_NEXT_SQL = ("SELECT jsonb_build_object('user_id', u.user_id, 'msg_id', m.msg_id, 'body', left(m.body, 400), 'sub', coalesce(m.payload->>'sub', ''), 'kind', m.payload->>'kind', "
                 "'subs', (SELECT jsonb_agg(jsonb_build_object('id', s.sub_id, 'endpoint', s.endpoint, 'p256dh', s.p256dh, 'auth', s.auth)) FROM web.push_subs s WHERE s.user_id = u.user_id))::text "
                 "FROM web.users u JOIN LATERAL (SELECT x.msg_id, x.body, x.payload FROM web.chat_messages x WHERE x.user_id = u.user_id AND x.role = 'assistant' AND x.msg_id > greatest(u.push_sent, u.chat_seen) "
                 "AND x.payload->>'kind' IN ('alert', 'stop') ORDER BY x.msg_id LIMIT 1) m ON true "
                 "WHERE u.status = 'active' AND EXISTS (SELECT 1 FROM web.push_subs s WHERE s.user_id = u.user_id) ORDER BY u.user_id LIMIT 1;")
PUSH_MARK_SQL = "UPDATE web.users SET push_sent = greatest(push_sent, :'m'::bigint) WHERE user_id = :'u'::uuid;"
PUSH_DEL_SQL = "DELETE FROM web.push_subs WHERE sub_id = :'s'::bigint;"
PUSH_TITLES = {"checkin": "الموظف الذكي يسلّم عليك 👋", "lowbal": "⚠️ تنبيه رصيد"}
_PUSH = {"cfg": None}


def push_vapid(deps, wp):
    """مفتاح VAPID (priv, pub): من الكاش/القاعدة، وإذا ما موجود ننشئه مرة وحدة (INSERT ... DO NOTHING ثم إعادة قراءة = أول كاتب يفوز)."""
    if _PUSH["cfg"]: return _PUSH["cfg"]
    c = json.loads(deps.psql(PUSH_CFG_SQL) or "{}")
    if not (c.get("vapid_priv") and c.get("vapid_pub")):
        pr, pu = wp.new_vapid(); deps.psql(PUSH_CFG_SET_SQL, {"priv": pr, "pub": pu}); c = json.loads(deps.psql(PUSH_CFG_SQL) or "{}")
    if c.get("vapid_priv") and c.get("vapid_pub"): _PUSH["cfg"] = (c["vapid_priv"], c["vapid_pub"])
    return _PUSH["cfg"]


def process_push(deps, out=print, now=time.time):
    """رسالة واحدة لكل استدعاء. يرجع True لو عالج شي. أي فشل شبكة ما يوقف العامل، والرسالة تُعلَّم مرسلة (بدون عاصفة إعادة)."""
    try: from actions import webpush as wp
    except Exception as e:
        if not _PUSH.get("warned"): _PUSH["warned"] = True; out("push disabled: %s" % type(e).__name__)
        return False
    try:
        keys = push_vapid(deps, wp)
        if not keys: return False
        row = deps.psql(PUSH_NEXT_SQL)
    except Exception as e: out("push next failed: %s" % scrub(e, 100)); return False
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: return False
    uid = str(j.get("user_id") or ""); mid = str(j.get("msg_id") or "")
    if not (UUID_RE.fullmatch(uid) and mid.isdigit()): return False
    body = " ".join(str(j.get("body") or "").split())[:160]
    title = PUSH_TITLES.get(j.get("sub")) or ("🛑 الموظف الذكي" if j.get("kind") == "stop" else "الموظف الذكي")
    sent = gone = 0
    for sub in (j.get("subs") or [])[:5]:
        try: st, dead = wp.send(sub, {"title": title, "body": body, "url": "/#assistant", "tag": j.get("sub") or j.get("kind") or "msg"}, keys[0], keys[1])
        except Exception as e: out("push send error %s" % type(e).__name__); continue
        if 200 <= st < 300: sent += 1
        elif dead and str(sub.get("id") or "").isdigit():
            gone += 1
            try: deps.psql(PUSH_DEL_SQL, {"s": str(sub["id"])})
            except Exception as e: out("push del failed: %s" % scrub(e, 80))
        else: out("push http %s" % st)
    try: deps.psql(PUSH_MARK_SQL, {"u": uid, "m": mid})
    except Exception as e: out("push mark failed: %s" % scrub(e, 100))
    out("push %s msg %s sent=%d gone=%d" % (uid[:8], mid, sent, gone)); return True


def _post(deps, uid, tid, body, kind="alert"):
    deps.psql(CHAT_REPLY_SQL, {"u": uid, "t": tid, "mid": "0", "st": "done", "body": body[:2900], "payload": json.dumps({"kind": kind}) if kind else "", "state": ""})


def _await_action(deps, aid, tries=40, gap=3.0, sleep=time.sleep):
    for _ in range(tries):
        try: st = json.loads(deps.psql(ACTION_STATE_SQL, {"a": aid}) or "{}")
        except Exception: st = {}
        if st.get("status") in ("done", "failed", "expired"): return st
        sleep(gap)
    return {"status": "processing", "message": ""}


def _pause_source(deps, uid, src):
    """يطلب إيقاف الحملة اللي رفعتها رفعة src (مسار «حملاتي»: إيقاف فوري، بدون تأكيد). يرجّع action_id."""
    res = json.loads(deps.psql(STATUS_CREATE_SQL, {"u": uid, "src": src, "idem": "wa-" + secrets.token_hex(15), "hash": hashlib.sha256(secrets.token_bytes(16)).hexdigest()}) or "{}")
    aid = str(res.get("action_id") or "")
    if not UUID_RE.fullmatch(aid): raise RuntimeError("no action id")
    return aid


# ---- v125: تمديد مدة حملة تيك توك (نهاية مجموعة الإعلان فقط). ميزانية إجمالية: الصرف ما يتجاوز المبلغ الأصلي. كل رقم من قراءة المنصة قبل وبعد الكتابة، وأي فشل يُعرض كفشل.
EXT_MAX_H, EXT_MAX_AHEAD_D = 168, 14
EXT_DONE = ("TIME_DONE", "BUDGET_EXCEED", "DELETE", "NOT_DELIVERY")


def _utc(v):
    import datetime
    try: return datetime.datetime.strptime(str(v or "").strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    except Exception: return None


def _bg(d):
    import datetime
    return (d + datetime.timedelta(hours=3)).strftime("%d/%m %H:%M")


def ext_hours(a, texts):
    """الساعات المطلوبة: وسيط الوكيل (hours/days) ← نص الرسالة/المحادثة. None = ما انذكرت مدة. الحد 1..168 ساعة."""
    for k, m in (("hours", 1), ("days", 24)):
        try: v = float((a or {}).get(k)) * m
        except Exception: continue
        if 1 <= v <= EXT_MAX_H: return int(round(v))
    for t in texts or ():
        h = campaign_nlu.parse_hours(t)
        if h: return h
    return None


def extend_campaign(deps, tid, c, hours, now=None):
    """-> (تم: bool, نص للعميل). يمدّد نهاية مجموعة إعلان الحملة c (من _camp_list) بعدد ساعات. ما يغيّر ميزانية ولا يشغّل حملة موقوفة."""
    import datetime
    a = c["act"]; p = a.get("params") if isinstance(a.get("params"), dict) else {}; cid = str(a.get("cid") or ""); acct = str(a.get("ad_account") or ""); nm = c["name"]
    if a.get("kind") not in (None, "tiktok_launch"): return False, "تمديد المدة متاح هسه لحملات تيك توك فقط. حملة «%s» ما أكدر أمدّدها من هنا." % nm
    if not (re.fullmatch(r"[0-9]{5,25}", cid) and re.fullmatch(r"[0-9]{5,25}", acct)): return False, "ما كدرت أرجع لرفعة هذي الحملة. مدّدها من تيك توك مباشرة."
    if str(p.get("budget_mode") or "total") != "total": return False, "حملة «%s» ميزانيتها يومية، وتمديدها يزيد الصرف؛ ما أسويه تلقائياً. ارفع نسخة جديدة منها أو مدّدها من تيك توك." % nm
    if not hours or not (1 <= int(hours) <= EXT_MAX_H): return False, "كم تريد أمدّد «%s»؟ اكتب المدة (مثلاً: يوم، 3 أيام، 12 ساعة) وبحد أقصى 7 أيام." % nm
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        ctx = read_ctx(deps, tid)
        gs = [g for g in (_call(deps, ctx, "tiktok.read_adgroups", acct, {"campaign_ids": [cid], "page_size": 10}).get("list") or []) if isinstance(g, dict)]
    except Exception as e: return False, "ما كدرت أقرأ جدولة «%s» من تيك توك (%s). ما تغيّر شي." % (nm, scrub(e, 100))
    if len(gs) != 1 or not re.fullmatch(r"[0-9]{5,25}", str(gs[0].get("adgroup_id") or "")): return False, "حملة «%s» فيها %d مجموعات إعلان؛ أمدّد حملة بمجموعة وحدة بس. مدّدها من تيك توك." % (nm, len(gs))
    g = gs[0]; gid = str(g["adgroup_id"]); end = _utc(g.get("schedule_end_time")); sec = str(g.get("secondary_status") or "")
    if g.get("schedule_type") != "SCHEDULE_START_END" or not end: return False, "حملة «%s» بلا وقت نهاية محدد (تشتغل مفتوحة)، ما تحتاج تمديد." % nm
    if "DELETE" in sec: return False, "حملة «%s» محذوفة من تيك توك." % nm
    new = max(end, now) + datetime.timedelta(hours=int(hours)); new = new.replace(second=0, microsecond=0)
    if new > now + datetime.timedelta(days=EXT_MAX_AHEAD_D): return False, "التمديد يتجاوز حد الأمان (%d يوم من اليوم). اطلب مدة أقصر." % EXT_MAX_AHEAD_D
    ns = new.strftime("%Y-%m-%d %H:%M:%S")
    idem = "wa-" + hashlib.sha256(("ext|%s|%s" % (gid, ns)).encode()).hexdigest()[:30]
    try:
        resp = deps.broker({"ctx": ctx, "host": HOST, "acct": acct, "params": {"adgroup_id": gid, "schedule_type": "SCHEDULE_START_END", "schedule_end_time": ns}, "idem": idem, "platform": "tiktok", "op": "tiktok.extend_adgroup"})
        if not isinstance(resp, dict) or resp.get("ok") is not True:
            e = (resp or {}).get("error") if isinstance(resp, dict) else None
            if isinstance(e, dict) and e.get("class") == "unknown_op": return False, "تمديد المدة لسا ما انفعّل بالنظام (يحتاج تحديث Broker). ما تغيّر شي بحملة «%s»." % nm
            return False, "تيك توك رفض تمديد «%s»: %s. ما تغيّر شي." % (nm, scrub((e or {}).get("message") or (e or {}).get("class") or "رد غير مفهوم", 140))
    except subprocess.TimeoutExpired: return False, "انتهت مهلة تمديد «%s» قبل ما نعرف النتيجة. افتح تيك توك وتأكد من نهاية الحملة." % nm
    except Exception as e: return False, "تعذّر الاتصال بـBroker (%s). تأكد من نهاية «%s» بتيك توك." % (scrub(e, 100), nm)
    try:
        g2 = next((x for x in (_call(deps, ctx, "tiktok.read_adgroups", acct, {"campaign_ids": [cid], "page_size": 10}).get("list") or []) if isinstance(x, dict) and str(x.get("adgroup_id")) == gid), None)
        e2 = _utc((g2 or {}).get("schedule_end_time"))
    except Exception: e2 = None
    if e2 != new: return False, "⚠️ أرسلت التمديد لحملة «%s» بس ما قدرت أتأكد منه من تيك توك (النهاية المقروءة: %s). افتح تيك توك وتأكد قبل ما تعتمد عليه." % (nm, _bg(e2) + " بغداد" if e2 else "غير معروفة")
    note = "" if "BUDGET" not in sec else " ⚠️ ميزانيتها الإجمالية كانت خلصت، فالتمديد وحده ما يرجّع الصرف."
    dur = ("%d ساعة" % hours) if hours < 24 or hours % 24 else {1: "يوم", 2: "يومين"}.get(hours // 24, "%d أيام" % (hours // 24))
    return True, "✅ مدّدت «%s» %s — صارت تنتهي %s بتوقيت بغداد (تأكدنا من تيك توك). الميزانية الإجمالية نفسها، ما تغيّرت.%s" % (nm, dur, _bg(new), note)


def _spawn_extend(deps, uid, tid, c, hours, spawn):
    def go():
        try: ok, msg = extend_campaign(deps, tid, c, hours)
        except Exception as e: ok, msg = False, "ما كدرت أنفّذ التمديد (%s). ما تغيّر شي." % scrub(e, 100)
        _post(deps, uid, tid, msg, kind="report")
    spawn(go)


def replace_old(deps, aid, out=print, spawn=None, sleep=time.sleep):
    """بعد نجاح رفعة فيها replaces_campaign: نوقّف القديمة ونخبر العميل بنتيجة حقيقية (وإذا فشل الإيقاف نقول يوقفها بنفسه)."""
    spawn = spawn or _spawn
    row = deps.psql(REPLACES_SQL, {"a": aid})
    if not row: return
    j = json.loads(row.splitlines()[0]); uid, tid, src = str(j.get("user_id") or ""), str(j.get("tenant_id") or ""), str(j.get("src") or "")
    nm = scrub(j.get("name") or "الحملة القديمة", 60)
    if not (UUID_RE.fullmatch(uid) and UUID_RE.fullmatch(tid)): return
    if not UUID_RE.fullmatch(src):
        _post(deps, uid, tid, "✅ انرفعت الحملة الجديدة. ما لقيت الحملة القديمة بسجلاتي: أوقفها بنفسك من «حملاتي».", "alert"); return
    def go():
        try: pa = _pause_source(deps, uid, src)
        except Exception as e: _post(deps, uid, tid, "✅ انرفعت الحملة الجديدة، بس ما كدرت أوقف القديمة (%s). أوقفها بنفسك من «حملاتي» حتى ما تصرف الاثنين." % scrub(e, 80), "alert"); return
        st = _await_action(deps, pa, sleep=sleep)
        if st.get("status") == "done": _post(deps, uid, tid, "✅ انرفعت الحملة الجديدة، وطفّيت القديمة «%s». تتابعها بتقرير الساعة." % nm, "alert")
        elif st.get("status") in ("failed", "expired"): _post(deps, uid, tid, "✅ انرفعت الجديدة، بس إيقاف القديمة «%s» فشل: %s أوقفها بنفسك من «حملاتي»." % (nm, scrub(st.get("message") or "", 120)), "alert")
        else: _post(deps, uid, tid, "✅ انرفعت الجديدة، وإيقاف القديمة «%s» قيد التنفيذ. تأكد منها بـ«حملاتي»." % nm, "alert")
    spawn(go)


def handle_proposal(deps, ctx, uid, tid, rv, props, reply, spawn, out=print, sleep=time.sleep):
    """رد العميل على اقتراح: لا (نترك)، طفّي (فوري)، بدّل/كرّر (مسودة ببطاقة مراجعة وزر تأكيد: ما نرفع بدون ضغطته). يرجّع True (الرسالة انعالجت)."""
    act = rv["act"]; opened = "، ".join(str(p["seq"]) for p in props)
    if act == "ask": reply("أي اقتراح تقصد؟ المفتوح عندي: %s. اكتب مثل «بدّل %s أ» أو «كرر %s» أو «طفّي %s»." % (opened, props[0]["seq"], props[0]["seq"], props[0]["seq"]), None, None); return True
    p = next((x for x in props if int(x["seq"]) == rv["seq"]), None)
    if not p: reply("ما لقيت اقتراح بهذا الرقم. المفتوح: %s." % opened, None, None); return True
    pid = str(p["proposal_id"]); setp = lambda st, msg="": deps.psql(PROPOSAL_SET_SQL, {"st": st, "msg": msg, "p": pid, "u": uid})
    if act == "decline": setp("declined"); reply("تمام، خليتها مثل ما هي. أتابعها وأخبرك بتقرير الساعة الجاية.", None, None); return True
    if not UUID_RE.fullmatch(str(p.get("src") or "")): reply("ما كدرت أرجع لرفعة هذي الحملة.", None, None); return True
    try: src = json.loads(deps.psql(SRC_ACTION_SQL, {"a": str(p["src"]), "u": uid}) or "{}")
    except Exception: src = {}
    if not src.get("kind"): setp("failed", "src"); reply("ما لقيت بيانات رفعة هذي الحملة. اطلب مني حملة جديدة.", None, None); return True
    nm = scrub(src.get("name") or "الحملة", 60)
    if act == "pause":
        try: pa = _pause_source(deps, uid, str(p["src"]))
        except Exception as e: reply("ما كدرت أطفيها (%s). جرّب من «حملاتي»." % scrub(e, 80), None, None); return True
        setp("accepted"); reply("جاري إيقاف «%s»…" % nm, None, None)

        def go():
            st = _await_action(deps, pa, sleep=sleep); setp("done" if st.get("status") == "done" else "failed", st.get("message") or "")
            _post(deps, uid, tid, ("⏸ طفّيت «%s». تريد أرفعها من جديد بجمهور غير؟ اكتب «بدّل %s»." % (nm, p["seq"])) if st.get("status") == "done" else "⚠️ إيقاف «%s» لسا ما تأكد (%s). تأكد من «حملاتي»." % (nm, scrub(st.get("message") or "قيد التنفيذ", 100)), "alert")
        spawn(go); return True
    variants = p.get("variants") if isinstance(p.get("variants"), list) else []
    replace = (p.get("kind") == "relaunch") and act != "repeat"; delta = {}; vlabel = ""
    if replace and variants:
        k = rv.get("variant") if rv.get("variant") is not None else 0
        if not (0 <= int(k) < len(variants)): reply("اختار أ أو ب أو ج حسب الاقتراحات (عندي %d خيار)." % len(variants), None, None); return True
        delta = variants[int(k)].get("delta") or {}; vlabel = variants[int(k)].get("label") or ""
    acct = next(({"id": a.get("external_id") or a.get("id"), "name": a.get("name"), "currency": a.get("currency")} for a in (ctx.get("accounts") or []) if str(a.get("external_id") or a.get("id")) == str(src.get("ad_account"))), {"id": src.get("ad_account"), "name": src.get("ad_account"), "currency": src.get("currency")})
    plan, err = launch.rebuild_plan(src["kind"], src.get("params"), acct, dict(ctx.get("opts") or {}), delta)
    if err: setp("failed", err); reply("⚠️ ما كدرت أجهّز الحملة الجديدة: " + err, None, None); return True
    token = secrets.token_hex(16); idem = "wa-" + secrets.token_hex(15)
    try:
        res = json.loads(deps.psql(CREATE_SQL, {"u": uid, "acct": str(src["ad_account"]), "kind": plan.get("kind", "tiktok_launch"), "params": json.dumps(plan["params"], ensure_ascii=False), "card": json.dumps(plan["card"], ensure_ascii=False),
                                               "usd": str(plan["usd"]), "cur": plan["currency"], "idem": idem, "hash": hashlib.sha256(token.encode()).hexdigest()}) or "{}")
        new = str(res.get("action_id") or "")
        if not UUID_RE.fullmatch(new): raise RuntimeError("no action id")
        if replace and src.get("cid"): deps.psql(REPLACE_SET_SQL, {"cid": str(src["cid"]), "a": new, "u": uid})
    except Exception as e:
        msg = str(e); why = next((v for k, v in ACT_ERR.items() if k in msg), "ما قدرت أجهّز المسودة. حاول بعد شوي."); setp("failed", why); reply("⚠️ " + why, None, None); return True
    setp("accepted")
    txt = ("جهّزت لك «%s» من جديد%s.\nراجع البطاقة واضغط «تأكيد وارفع»؛ %s" % (nm, (" بجمهور: " + vlabel) if vlabel else " بنفس الإعدادات",
           ("وأول ما تنرفع وتنجح أطفّي القديمة تلقائياً (وإذا فشلت الجديدة تبقى القديمة شغّالة)." if replace else "القديمة تبقى شغّالة.")))
    reply(txt, {"confirm": {"action_id": new, "token": token}, "card": plan["card"]}, None); out("proposal draft %s" % new[:8]); return True


def scrub_ctx(deps, tid):
    """ctx من نوع job للعميل READY (نفس طريقة عامل الرفع). فارغ = ما نقدر ننفّذ."""
    raw = deps.psql(CTX_SQL.format(t=tid)); ctx, sep, flag = raw.rpartition("|")
    if not sep or not ctx.strip() or flag == "false": raise RuntimeError("الحساب مو جاهز أو الرفع من الموقع انوقف")
    return ctx.strip()


def tt_probe(deps, tid, acct):
    """v112: حالة المعلن (STATUS_ENABLE/STATUS_LIMIT…) من tiktok.read_advertiser (قراءة فقط). فشل القراءة يرمي RuntimeError برسالة Broker (يصنّفها الحارس)."""
    return str((_find_adv(_call(deps, read_ctx(deps, tid), "tiktok.read_advertiser", acct, {})) or {}).get("status") or "")


def tt_post_client(deps, tid, body):
    for uid in json.loads(deps.psql(tt_guardian.USERS_SQL, {"tid": tid}) or "[]"):
        if UUID_RE.fullmatch(str(uid)): _post(deps, str(uid), tid, body)


_TTG = {}


def process_tt_guardian(deps, out=print):
    g = _TTG.get("g")
    if g is None or g.deps is not deps:
        g = _TTG["g"] = tt_guardian.Guardian(deps, lambda tid, acct: tt_probe(deps, tid, acct), lambda tid, body: tt_post_client(deps, tid, body), kick=lambda: tt_guardian.kick_readiness(ROOT, out), out=out)
    return g.run()



# p361c: بدل ما كل خيط يشغّل docker exec مرتين (تنظيف + حجز) كل ثانيتين، استعلام واحد مشترك (كاش 1.5 ث) يقول أي طوابير فيها شغل.
# الخيط يتخطى خطوته لو طابوره فاضي، وعنده شبكة أمان: ينفّذ الخطوة كاملة كل 60 ثانية على الأقل. أي فشل بالاستعلام = نشغّل الكل (السلوك القديم).
QUEUE_TTL = 1.5; QUEUE_FULL_EVERY = 60
QUEUE_SQL = ("SELECT concat_ws(',', CASE WHEN EXISTS (SELECT 1 FROM web.chat_messages WHERE role = 'user' AND status IN ('pending', 'processing')) THEN 'chat' END, "
             "CASE WHEN EXISTS (SELECT 1 FROM web.reads WHERE status IN ('pending', 'processing')) THEN 'reads' END, "
             "CASE WHEN EXISTS (SELECT 1 FROM web.actions WHERE status = 'confirmed') THEN 'actions' END, "
             "CASE WHEN EXISTS (SELECT 1 FROM web.signup_requests WHERE status IN ('pending', 'processing')) THEN 'signup' END, "
             "CASE WHEN EXISTS (SELECT 1 FROM web.admin_cmds WHERE status IN ('pending', 'processing')) THEN 'admin' END, "
             "CASE WHEN EXISTS (SELECT 1 FROM web.pwd_resets WHERE status IN ('pending', 'done') OR code IS NOT NULL) THEN 'pwd' END);")
_QCACHE = {"t": 0.0, "s": None, "lock": threading.Lock()}


def queues(deps):
    """مجموعة الطوابير اللي فيها شغل الحين، أو None لو ما قدرنا نعرف (نشغّل كل شي)."""
    with _QCACHE["lock"]:
        if time.monotonic() - _QCACHE["t"] > QUEUE_TTL or _QCACHE["t"] == 0.0:
            try: _QCACHE["s"] = {x for x in (deps.psql(QUEUE_SQL) or "").strip().split(",") if x}
            except Exception: _QCACHE["s"] = None
            _QCACHE["t"] = time.monotonic()
        return _QCACHE["s"]


def main():
    deps = Deps(); print("web-actions started", flush=True); say = lambda m: print(m, flush=True)

    def loop(step, name, idle=1.5, hot=0.5, gate=None):
        warm = 0.0; last_full = 0.0                             # آخر وقت كان فيه شغل: بعدها نفحص أسرع لـ60 ثانية (رد فوري أثناء المحادثة)
        while True:
            busy = False; run = True
            if gate:
                q = queues(deps)
                if q is not None and gate not in q and time.monotonic() - last_full < QUEUE_FULL_EVERY: run = False
            if run:
                last_full = time.monotonic()
                try: busy = step(deps, say)
                except Exception as e: print("%s loop error: %s" % (name, scrub(e, 200)), flush=True); busy = False
            if busy: warm = time.monotonic()
            time.sleep(hot if busy or time.monotonic() - warm < 60 else idle)
    threading.Thread(target=loop, args=(process_chat, "chat", 2.5, 0.25, "chat"), daemon=True).start()      # المحادثة بخيطها: ما تنتظر رفعة طويلة
    threading.Thread(target=loop, args=(process_signup, "signup", 15, 0.3, "signup"), daemon=True).start()
    threading.Thread(target=loop, args=(process_notify, "notify", 120, 5), daemon=True).start()
    threading.Thread(target=loop, args=(process_push, "push", 20, 3), daemon=True).start()      # إشعارات الهاتف Web Push (v139)
    threading.Thread(target=loop, args=(process_proactive, "proact", 60, 10), daemon=True).start()      # مبادرات الموظف: تنبيه رصيد + تفقّد العميل الخامل (v138)
    threading.Thread(target=loop, args=(process_review, "review", 60, 10), daemon=True).start()      # تقرير الحملات الساعي والاقتراحات (v51)
    threading.Thread(target=loop, args=(pages_pub.process, "pages", 20, 5), daemon=True).start()      # نشر صفحات الهبوط للسيرفر الثاني + إشعار الطلبات (v55)
    threading.Thread(target=loop, args=(process_admin_cmds, "admin", 20, 1, "admin"), daemon=True).start()      # أوامر اشتراكات المالك من /admin (v56c)
    threading.Thread(target=loop, args=(process_pwd, "pwd", 15, 1, "pwd"), daemon=True).start()      # إيميل رموز «نسيت كلمة السر» (v74)
    threading.Thread(target=loop, args=(process_wa, "wa", 20, 5), daemon=True).start()      # رموز تحقق واتساب + التقرير اليومي (v54)
    threading.Thread(target=loop, args=(process_mail_reports, "mailrep", 30, 5), daemon=True).start()      # تقارير + تنبيهات على إيميل الحساب (v121)
    threading.Thread(target=loop, args=(process_rs_mail, "rsmail", 60, 10), daemon=True).start()      # تقارير الوكيل على الإيميل (v169)
    threading.Thread(target=loop, args=(process_dg_billing, "dgbill", 120, 60), daemon=True).start()
    threading.Thread(target=loop, args=(process_dg_spend, "dgspend", 60, 30), daemon=True).start()
    threading.Thread(target=loop, args=(process_rs_bal, "rsbal", 120, 60), daemon=True).start()      # رصيد حسابات الوكلاء لصفحة «الرصيد» (v152، قراءة فقط)
    threading.Thread(target=loop, args=(process_rs_camps, "rscamps", 120, 75), daemon=True).start()      # أرقام حملات الوكيل المباشرة من تيك توك (v158، قراءة فقط)
    threading.Thread(target=loop, args=(process_dg_review, "dgreview", 30, 30), daemon=True).start()      # بطاقة حالة الحملة (مراجعة/نشطة/مرفوضة) للمعلن (v145)      # حارس صرف المعلنين الحقيقي (v144)      # رسوم المعلنين من المحفظة (v142؛ مطفأة افتراضياً بـweb.billing_cfg)
    threading.Thread(target=loop, args=(process_guard, "guard", 60, 15), daemon=True).start()      # حارس الصرف لحملات فيسبوك من الموقع
    threading.Thread(target=loop, args=(process_backfill, "backfill", 120, 20), daemon=True).start()
    threading.Thread(target=loop, args=(process_tt_guardian, "ttguard", 300, 30), daemon=True).start()      # حارس تيك توك (v112): فحص ساعي لكل اتصال + تنبيه + منع الإطفاء الصامت + عزل فيسبوك      # تعبئة اسم/عملة الحسابات الناقصة
    threading.Thread(target=loop, args=(process_wa_checks, "wacheck", 20, 1), daemon=True).start()      # فحص أرقام واتساب (v62، قراءة فقط)
    threading.Thread(target=loop, args=(process_reads, "reads", 2.5, 0.2, "reads"), daemon=True).start()      # قراءة حملات الحساب لصفحة الموقع (بخيطها حتى ما تنتظر رفعة طويلة)      # تنبيهات الحارس بالموقع (قراءة DB فقط)
    for i in range(ACTION_WORKERS - 1):      # v113: رفعات متوازية (كل خيط يحجز إجراءً بـSKIP LOCKED فما في تداخل)
        threading.Thread(target=loop, args=(process_one, "actions%d" % (i + 2), 30, 0.5, "actions"), daemon=True).start()
    loop(process_one, "actions", 3, 0.5, "actions")


if __name__ == "__main__":
    main()
