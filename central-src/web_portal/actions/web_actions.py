#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عامل رفع الحملات لبوابة الويب (مثبّت كـ ops/web-actions.py، خدمة systemd على السيرفر نفسه؛ مو مكشوف للإنترنت).
يأخذ الإجراءات المؤكَّدة (web.actions.status='confirmed') ويرفعها عبر Broker بنفس عملية تيك توك المستعملة ببوتات تليجرام (tiktok.launch_spark) —
نفس المصادقة (HMAC n8n-runtime داخل صورة Broker، ما يطلع المفتاح لأي حاوية ثانية) ونفس فحوصات Broker (قفل العراق، السقوف، idempotency).
أمان إضافي: فحص ثاني للمعاملات قبل الإرسال (service/launch.py)، العميل لازم READY وميزة web_launch شغالة وقت التنفيذ، مفتاح idempotency ثابت
لكل إجراء، وما في إعادة محاولة تلقائية أبداً (لو انقطع التنفيذ نخبرك تتأكد من تيك توك بدل ما نرفع مرتين). النتيجة صادقة: تمت ≠ تصرف."""
import json, os, re, subprocess, sys, time

ROOT = os.environ.get("WEB_ACTIONS_ROOT", "/opt/central")
sys.path.insert(0, os.path.join(ROOT, "web_portal"))
from service import launch   # noqa: E402  (وحدة نقية بدون شبكة)

PG = os.environ.get("PG_CONTAINER", "central-stg-pg")
NET = os.environ.get("BROKER_NETWORK", "central-stg_backend")
IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
HOST = os.environ.get("BROKER_HOST", "central-stg-broker")
SECRETS = os.environ.get("SA_SECRETS", os.path.join(ROOT, "deploy", ".secrets", "broker_secrets.json"))
CALL_TIMEOUT = int(os.environ.get("WEB_ACTIONS_CALL_TIMEOUT", "240"))
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

SWEEP_SQL = ("UPDATE web.actions SET status = 'expired', updated_at = now() WHERE status = 'draft' AND expires_at < now() - interval '5 minutes';\n"
             "UPDATE web.actions SET status = 'failed', updated_at = now(), message = 'ما انبدأ التنفيذ (العامل كان متوقف). ما انرفع شي؛ ارفع من جديد.' WHERE status = 'confirmed' AND updated_at < now() - interval '15 minutes';\n"
             "UPDATE web.actions SET status = 'failed', updated_at = now(), message = 'التنفيذ انقطع قبل ما نعرف النتيجة. ممكن الحملة انرفعت: افتح تيك توك Ads Manager وتأكد قبل ما ترفع ثانية.' WHERE status = 'processing' AND updated_at < now() - interval '15 minutes';")
CLAIM_SQL = ("UPDATE web.actions a SET status = 'processing', updated_at = now() WHERE a.action_id = (SELECT q.action_id FROM web.actions q WHERE q.status = 'confirmed' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) "
             "RETURNING jsonb_build_object('action_id', a.action_id, 'tenant_id', a.tenant_id, 'ad_account', a.ad_account, 'currency', a.currency, 'usd', a.usd_total, 'idem', a.idem, 'params', a.params)::text;")
FINISH_SQL = "UPDATE web.actions SET status = :'st', message = :'msg', result = :'res'::jsonb, updated_at = now() WHERE action_id = :'aid'::uuid AND status = 'processing';"
CTX_SQL = ("SELECT (SELECT ctx FROM api.job_contexts_for_status(ARRAY['READY'], 200) j WHERE j.tenant_id = '{t}' LIMIT 1) || '|' || "
           "coalesce((SELECT features->>'web_launch' FROM core.tenants WHERE tenant_id = '{t}'), '');")

# مشغّل Broker: يشتغل داخل صورة Broker (المفتاح من ملف الأسرار المركّب للقراءة فقط، ما يطلع للمضيف).
PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
body = json.dumps({"ctx": job["ctx"], "platform": "tiktok", "op": "tiktok.launch_spark", "ad_account": job["acct"], "params": job["params"], "idempotency_key": job["idem"]}).encode()
ts, n = int(time.time()), secrets.token_hex(12)
sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
try: print(json.dumps(json.loads(urllib.request.urlopen(req, timeout=__TO__).read()), ensure_ascii=False))
except urllib.error.HTTPError as e: print(e.read().decode("utf-8", "replace") or json.dumps({"ok": False, "error": {"message": "http %s" % e.code}}))
except Exception as e: print(json.dumps({"ok": False, "error": {"message": str(e)[:200]}}))
'''.replace("__TO__", str(CALL_TIMEOUT - 20))
KNOWN = ("campaign_id", "adgroup_id", "ad_id", "status", "readback", "interests_note", "interests_dropped", "activation_error", "budget_note", "currency", "page_title", "created_before_failure", "stage")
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


def interpret(resp):
    """يحوّل رد Broker إلى (status, message, result) بصدق: ok=true → done لكن نص يوضح أن الصرف/التفعيل الفعلي يُقرأ من تيك توك."""
    if not isinstance(resp, dict): return "failed", "رد غير مفهوم من Broker. تأكد من تيك توك قبل ما ترفع ثانية.", {}
    data = clean_data(resp.get("data"))
    if resp.get("ok"):
        ids = ["%s %s" % (lab, scrub(data[k], 40)) for k, lab in (("campaign_id", "حملة"), ("adgroup_id", "مجموعة"), ("ad_id", "إعلان")) if data.get(k)]
        if not data.get("campaign_id"):
            return "failed", "Broker قال تم بدون رقم حملة. تأكد من تيك توك قبل ما ترفع ثانية.", data
        msg = "تيك توك قبل الإنشاء (%s)." % "، ".join(ids)
        if data.get("activation_error"): msg += " لكن التفعيل ما تم: " + scrub(data["activation_error"], 200)
        return "done", msg, data
    e = resp.get("error") or {}
    msg = "رفض: %s%s" % (scrub(e.get("message") or "فشل غير معروف"), (" [%s]" % scrub(e.get("class"), 40)) if e.get("class") else "")
    made = data.get("created_before_failure") or {k: data[k] for k in ("campaign_id", "adgroup_id", "ad_id") if data.get(k)}
    if made: msg += " — انخلق جزء من الحملة قبل الفشل (%s). افتحها بتيك توك Ads Manager وتأكد (ما نحذف شي تلقائياً)." % scrub(json.dumps(made, ensure_ascii=False), 160)
    return "failed", msg, data


class Deps:
    """كل أثر جانبي هنا (تُستبدل بالاختبارات)."""
    def sh(self, cmd, input=None, timeout=60):
        r = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=timeout); return r.returncode, r.stdout, r.stderr

    def psql(self, sql, v=None):
        cmd = ["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1"]
        for k, val in (v or {}).items(): cmd += ["-v", "%s=%s" % (k, val)]
        rc, o, e = self.sh(cmd + ["-f", "-"], input=sql); 
        if rc: raise RuntimeError("psql: " + scrub(e, 200))
        return o.strip()

    def broker(self, job):
        rc, o, e = self.sh(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY], input=json.dumps(job), timeout=CALL_TIMEOUT)
        if rc or not o.strip(): raise RuntimeError("broker call failed: " + scrub(e or o, 200))
        return json.loads(o.strip().splitlines()[-1])


def finish(deps, aid, st, msg, res):
    deps.psql(FINISH_SQL, {"st": st, "msg": msg, "res": json.dumps(res, ensure_ascii=False), "aid": aid})


def process_one(deps, out=print):
    """يعالج إجراء مؤكَّد واحد. يرجع True لو لقى شي يشتغل عليه."""
    deps.psql(SWEEP_SQL)
    row = deps.psql(CLAIM_SQL)
    if not row: return False
    try: j = json.loads(row.splitlines()[0])
    except Exception: out("claim parse failed"); return True
    aid = str(j.get("action_id") or "")
    if not UUID_RE.fullmatch(aid): out("bad action id"); return True
    tid = str(j.get("tenant_id") or "")
    if not UUID_RE.fullmatch(tid): finish(deps, aid, "failed", "بيانات الإجراء تالفة. ما انرفع شي.", {}); return True
    bad = launch.validate_params(j.get("params"), j.get("usd"), j.get("currency"))
    if bad or not re.fullmatch(r"[0-9]{5,25}", str(j.get("ad_account") or "")) or not re.fullmatch(r"wa-[0-9a-f]{30}", str(j.get("idem") or "")):
        finish(deps, aid, "failed", "فحص الأمان رفض الطلب (%s). ما انرفع شي." % (bad or "حقل"), {}); out("rejected %s %s" % (aid[:8], bad)); return True
    try: ctx_raw = deps.psql(CTX_SQL.format(t=tid))
    except Exception as e: finish(deps, aid, "failed", "ما قدرت أجهّز سياق التنفيذ (%s). ما انرفع شي." % scrub(e, 100), {}); return True
    ctx, sep, flag = ctx_raw.rpartition("|")
    if not sep: ctx, flag = "", ""
    if not ctx.strip() or flag != "true":
        finish(deps, aid, "failed", "الحساب مو جاهز أو الرفع من الموقع انوقف وقت التنفيذ. ما انرفع شي.", {}); out("not ready %s" % aid[:8]); return True
    out("launching %s account=%s usd=%s" % (aid[:8], j["ad_account"], j["usd"]))
    try: resp = deps.broker({"ctx": ctx.strip(), "host": HOST, "acct": j["ad_account"], "params": j["params"], "idem": j["idem"]})
    except subprocess.TimeoutExpired: finish(deps, aid, "failed", "انتهت مهلة الانتظار قبل ما نعرف النتيجة. ممكن الحملة انرفعت: تأكد من تيك توك Ads Manager قبل ما ترفع ثانية.", {}); return True
    except Exception as e: finish(deps, aid, "failed", "تعذّر الاتصال بـBroker (%s). تأكد من تيك توك قبل ما ترفع ثانية." % scrub(e, 100), {}); return True
    st, msg, res = interpret(resp); finish(deps, aid, st, msg, res); out("%s %s" % (st, aid[:8])); return True


def main():
    deps = Deps(); print("web-actions started", flush=True)
    while True:
        try: busy = process_one(deps, lambda m: print(m, flush=True))
        except Exception as e: print("loop error: %s" % scrub(e, 200), flush=True); busy = False
        time.sleep(0.5 if busy else 3)


if __name__ == "__main__":
    main()
