#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قراءة فقط (p341): لماذا يرفض تيك توك إعلان Spark (Interactive add-ons) وهل نقدر نرفع نفس الفيديو كملف عادي بدل المنشور؟
يقرأ آخر رفعة تيك توك فاشلة للعميل (web.actions)، ياخذ أول كود Spark منها، ويقرأ معلومات الفيديو عبر الـBroker (tiktok.read_video_info / read_ad_video فقط)
ويطبع أسماء الحقول وهل فيه رابط فيديو (المضيف + الطول فقط، بدون الرابط الكامل). ما يكتب ولا يصرف ولا ينشئ شي.
من /opt/central:  SA_SLUG=<slug> [SA_ACCT=<advertiser_id>] python3 ops/tt-spark-video-probe.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'
الإخراج ASCII فقط: SPEC| (أسماء بارامترات العمليات)، CALL| (نتيجة كل نداء)، F| (حقل=نوع/قيمة مختصرة)، VERDICT|."""
import json, os, re, subprocess, sys

ALLOWED = {"tiktok.read_video_info", "tiktok.read_ad_video"}
SECRET_KEY = re.compile(r"token|secret|key|password|authorization|auth_code", re.I)
CODE_NAMES = ("auth_code", "video_code", "spark_code", "code", "tiktok_auth_code")
ID_NAMES = ("video_id", "video_ids", "item_id", "item_ids", "material_id")
URLISH = re.compile(r"url|link|src|poster|cover|preview|download", re.I)
SLUG = os.environ.get("SA_SLUG", "").strip(); ACCT = os.environ.get("SA_ACCT", "").strip()
PG = os.environ.get("PG_CONTAINER", "central-stg-pg"); NET = os.environ.get("BROKER_NETWORK", "central-stg_backend"); IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
BROKER_HOST = os.environ.get("BROKER_HOST", "central-stg-broker"); SECRETS = os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))


def short(v, n=60):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "...(%d)" % len(s)


def mask_url(v):
    """رابط https ← host + الطول فقط (ما نطبع الرابط الكامل: موقّع ومؤقت)."""
    m = re.match(r"(?i)(https?:)?//([^/\s]+)(/[^\s]*)?", v.strip()) if isinstance(v, str) else None
    return "URL(host=%s,len=%d,https=%s)" % (m.group(2)[:60], len(v), "yes" if v.strip().lower().startswith("https://") else "no") if m else None


def flatten(d, pre="", out=None, depth=0):
    """يسطّح dict/list إلى (path, type, قيمة مختصرة). المفاتيح السرية تُحجب، والروابط تُختصر."""
    out = [] if out is None else out
    if depth > 5 or len(out) > 200: return out
    if isinstance(d, dict):
        for k, v in sorted(d.items()):
            p = pre + ("." if pre else "") + str(k)
            if SECRET_KEY.search(str(k)): out.append((p, "hidden", "(hidden)")); continue
            flatten(v, p, out, depth + 1)
    elif isinstance(d, list):
        out.append((pre, "list", "n=%d" % len(d)))
        for i, v in enumerate(d[:3]): flatten(v, "%s[%d]" % (pre, i), out, depth + 1)
    else:
        mu = mask_url(d) if (isinstance(d, str) and (URLISH.search(pre) or d.lower().startswith(("http", "//")))) else None
        out.append((pre, type(d).__name__, mu or short(d)))
    return out


def has_video_url(rows):
    """هل فيه حقل رابط فيديو قابل للتحميل؟ (مو غلاف/صورة): اسم المسار فيه video/preview/play/download/url وليس cover/poster/image وقيمته https."""
    hits = []
    for p, t, v in rows:
        pl = p.lower()
        if v.startswith("URL(") and not re.search(r"cover|poster|image|thumb|avatar|icon", pl) and re.search(r"video|preview|play|download|url", pl): hits.append((p, v))
    return hits


def candidates(spec_names, code, vid=None):
    """بارامترات المحاولة حسب أسماء بارامترات العملية بالكتالوج (بدون تخمين خارجها)."""
    names = list(spec_names or [])
    out = []
    for n in CODE_NAMES:
        if n in names and code: out.append({n: code})
    for n in ID_NAMES:
        if n in names and vid: out.append({n: [vid] if n.endswith("s") else vid})
    return out


INTRO = r'''
import json, sys, re
for root in ("/app", "/srv", "/opt", "/"): sys.path.insert(0, root)
try: from app import catalog
except Exception:
    try: from broker.app import catalog
    except Exception as e: print(json.dumps({"error": "catalog import failed: %s" % type(e).__name__})); sys.exit(0)
out = {}
for n, o in sorted(catalog.OPS.items()):
    if n.startswith("tiktok.") and re.search(r"video|spark|authoriz|material|cover", n, re.I):
        out[n] = {"write": bool(getattr(o, "write", False)), "path": getattr(o, "path", "?"), "params": sorted((getattr(o, "params", {}) or {}).keys())}
print(json.dumps(out))
'''
PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(c):
    body = json.dumps({"ctx": job["ctx"], "platform": "tiktok", "op": c["op"], "ad_account": c["acct"], "params": c["params"], "idempotency_key": "svp-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12)
    sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
out = []
for c in job["calls"]:
    r = call(c); out.append({"op": c["op"], "ok": bool(r.get("ok")), "data": r.get("data"), "error": r.get("error")})
print(json.dumps(out, ensure_ascii=False))
'''


def psql(sql, soft=False):
    r = subprocess.run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode:
        if soft: return None, r.stderr.strip()[-300:]
        sys.exit("psql failed: " + r.stderr.strip()[-200:])
    rows = [l for l in r.stdout.splitlines() if l]
    return (rows, None) if soft else rows


def docker_py(code, stdin=""):
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", code], input=stdin, capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("docker run failed: " + (r.stderr or r.stdout)[-300:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def run_calls(ctx, calls):
    for c in calls:
        if c["op"] not in ALLOWED: sys.exit("refused: op not allowed (read-only guard): %s" % c["op"])
    return docker_py(PY, json.dumps({"host": BROKER_HOST, "ctx": ctx, "calls": calls}))


def main():
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", SLUG): sys.exit("set SA_SLUG=<slug> [SA_ACCT=<advertiser_id>]")
    if ACCT and not re.fullmatch(r"[0-9]{6,25}", ACCT): sys.exit("bad SA_ACCT")
    spec = docker_py(INTRO)
    for n, s in spec.items() if "error" not in spec else []: print("SPEC|%s|write=%s|params=%s" % (n, s["write"], ",".join(s["params"])))
    if "error" in spec: print("SPEC|ERR|" + spec["error"])
    t = psql("select tenant_id from core.tenants where slug='%s'" % SLUG)
    if not t: sys.exit("tenant not found")
    ctx, err = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % t[0], soft=True)
    if err or not ctx: sys.exit("no context for tenant: %s" % (err or "none"))
    q = ("select a.ad_account, a.params->'spark_codes'->>0 from web.actions a join web.users u using(user_id) join core.tenants t on t.tenant_id=u.tenant_id where t.slug='%s' and a.kind='tiktok_launch' "
         "and a.status='failed' and a.message ilike '%%interactive%%'" % SLUG) + (" and a.ad_account='%s'" % ACCT if ACCT else "") + " order by a.created_at desc limit 1"
    rows, err = psql(q, soft=True)
    if err or not rows: sys.exit("no failed 'interactive add-ons' launch found for this tenant (%s)" % (err or "none"))
    acct, code = (rows[0].split("|", 1) + [""])[:2]
    if not re.fullmatch(r"[0-9]{6,25}", acct or "") or not code: sys.exit("could not read account/code from the failed action")
    print("TARGET|account=%s|code_len=%d" % (acct, len(code)))
    got = False; last = None
    for op in ("tiktok.read_video_info", "tiktok.read_ad_video"):
        names = (spec.get(op) or {}).get("params") or []
        cands = candidates(names, code if op == "tiktok.read_video_info" else None, last)
        if not cands: print("CALL|%s|no usable param name in spec (%s)" % (op, ",".join(names))); continue
        for p in cands:
            r = run_calls(ctx[0], [{"acct": acct, "op": op, "params": p}])[0]
            print("CALL|%s|params=%s|ok=%s%s" % (op, ",".join(p), r["ok"], "" if r["ok"] else "|err=" + short(r["error"], 200)))
            if not r["ok"]: continue
            rows_ = flatten(r["data"]); got = True
            for p_, ty, v in rows_[:120]: print("F|%s|%s|%s" % (p_, ty, v))
            for p_, v in has_video_url(rows_): print("VIDEOURL|%s|%s" % (p_, v))
            vids = [v for p_, ty, v in rows_ if p_.lower().endswith("video_id") and ty == "str"]
            if vids: last = vids[0]
            break
    print("VERDICT|%s" % ("data-read-ok (see VIDEOURL lines: a downloadable video link means the file fallback is feasible)" if got else "no read succeeded (see CALL/SPEC lines)"))
    print("(read-only; nothing created)")


if __name__ == "__main__": main()
