#!/usr/bin/env python3
"""قراءة فقط (p334): رد ميتا الخام لفيديوهات ومنشورات صفحة عبر الـBroker (meta.list_page_videos + meta.list_page_posts). ما يكتب ولا يصرف شي.
من /opt/central:  SA_SLUG=mohm [SA_PAGE=<page id>] python3 ops/meta-page-raw.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'
الإخراج ASCII فقط: لكل صفحة 4 نداءات (فيديوهات/منشورات، بحقول كاملة وبحقل id فقط) مع عدد النتائج والخطأ إن وُجد والرد الخام مقصوصاً."""
import json, os, re, subprocess, sys
SLUG = os.environ.get("SA_SLUG", "").strip(); PAGE = os.environ.get("SA_PAGE", "").strip()
PG = os.environ.get("PG_CONTAINER", "central-stg-pg"); NET = os.environ.get("BROKER_NETWORK", "central-stg_backend"); IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
BROKER_HOST = os.environ.get("BROKER_HOST", "central-stg-broker"); SECRETS = os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))
OPS = ("meta.list_page_videos", "meta.list_page_posts"); MAXPAGES = 3
CALLS = [("videos-full", OPS[0], {"fields": "id,description,created_time,permalink_url", "limit": 5}), ("videos-id", OPS[0], {"fields": "id", "limit": 5}),
         ("posts-full", OPS[1], {"fields": "id,permalink_url,message,created_time,attachments", "limit": 5}), ("posts-id", OPS[1], {"fields": "id", "limit": 5})]


def psql(sql, soft=False):
    r = subprocess.run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode:
        if soft: return None, r.stderr.strip()[-300:]
        sys.exit("psql failed: " + r.stderr.strip()[-200:])
    rows = [l for l in r.stdout.splitlines() if l]
    return (rows, None) if soft else rows


def short(v, n=60):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=True)
    s = s.encode("ascii", "replace").decode("ascii")
    return s if len(s) <= n else s[:n] + "...(%d)" % len(s)


def find_list(d):
    """قائمة النتائج من رد ميتا (data أو items، حتى لو متداخلة)."""
    if isinstance(d, dict):
        for k in ("data", "items"):
            if isinstance(d.get(k), list): return d[k]
        for k in ("data", "items"):
            if isinstance(d.get(k), dict):
                r = find_list(d[k])
                if r is not None: return r
    return None


def render(res):
    """أسطر ASCII: لكل صفحة نداءاتها + VERDICT نهائي."""
    out = []; errs = 0; total = 0; calls = 0
    for pg in res:
        out.append("PAGE|%s|%s" % (pg["page"], short(pg["name"], 30)))
        for c in pg["calls"]:
            calls += 1
            if not c["ok"]:
                errs += 1; e = c.get("err") if isinstance(c.get("err"), dict) else {"message": c.get("err")}
                out.append("  CALL|%s|ERR|class=%s|code=%s|%s" % (c["label"], short(e.get("class", "?"), 24), short(e.get("platform_code", e.get("code", "?")), 12), short(e.get("message", ""), 220))); continue
            lst = find_list(c.get("data")); n = len(lst) if lst is not None else -1; total += max(n, 0)
            out.append("  CALL|%s|ok|n=%s|keys=%s" % (c["label"], n if n >= 0 else "?", ",".join(sorted(c["data"].keys()))[:60] if isinstance(c.get("data"), dict) else type(c.get("data")).__name__))
            out.append("    RAW|" + short(c.get("data"), 380 if n else 300))
    out.append("=" * 40)
    if not calls: out.append("VERDICT|no calls were made")
    elif errs == calls: out.append("VERDICT|every call failed (%d): see ERR lines; check Broker/permissions" % calls)
    elif total == 0: out.append("VERDICT|Meta answered without error but returned NO videos and NO posts for these pages (%d ok calls, %d errors): page really empty for this token or no page-level access" % (calls - errs, errs))
    else: out.append("VERDICT|data returned: %d items in total (%d errors)" % (total, errs))
    return out + ["(read-only, nothing created)"]


PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
ALLOWED = set(job["ops"])
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(ctx, acct, op, params):
    if op not in ALLOWED: raise SystemExit("op not allowed: " + op)
    body = json.dumps({"ctx": ctx, "platform": "meta", "op": op, "ad_account": acct, "params": params, "idempotency_key": "mpr-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12)
    sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
out = []
for pid, name in job["pages"]:
    cs = []
    for label, op, params in job["calls"]:
        r = call(job["ctx"], job["acct"], op, dict(params, oid=pid))
        cs.append({"label": label, "ok": bool(r.get("ok")), "err": r.get("error"), "data": r.get("data") if r.get("ok") else None})
    out.append({"page": pid, "name": name, "calls": cs})
print(json.dumps(out, ensure_ascii=True))
'''


def main():
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", SLUG): sys.exit("set SA_SLUG=<slug> [SA_PAGE=<page id>]")
    if PAGE and not re.fullmatch(r"[0-9]{5,25}", PAGE): sys.exit("bad SA_PAGE")
    t = psql("select tenant_id from core.tenants where slug='%s'" % SLUG)
    if not t: sys.exit("tenant not found")
    ctx, err = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % t[0], soft=True)
    if err or not ctx: sys.exit("no context for tenant: %s" % (err or "none"))
    rows, err = psql("select external_id from api.list_ad_accounts('%s') where platform::text='meta' and enabled limit 1" % ctx[0], soft=True)
    if err or not rows: sys.exit("no enabled meta ad account: %s" % (err or "none"))
    acct = rows[0].split("|")[0]
    if PAGE: pages = [[PAGE, ""]]
    else:
        rows, err = psql("select page_id::text, coalesce(name,'') from api.list_pages('%s') limit %d" % (ctx[0], MAXPAGES), soft=True)
        if err or not rows: sys.exit("set SA_PAGE=<page id> (api.list_pages: %s)" % (err or "no pages"))
        pages = [r.split("|", 1) for r in rows]
    job = json.dumps({"host": BROKER_HOST, "ops": list(OPS), "ctx": ctx[0], "acct": acct, "pages": pages, "calls": CALLS})
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY], input=job, capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
    for l in render(json.loads(r.stdout.strip().splitlines()[-1])): print(l)


if __name__ == "__main__": main()
