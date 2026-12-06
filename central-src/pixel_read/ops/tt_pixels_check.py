#!/usr/bin/env python3
"""قراءة فقط (p331): بكسلات تيك توك لحساب/حسابات عميل عبر الـBroker (tiktok.read_pixels). ما يكتب ولا يصرف شي.
من /opt/central:  SA_SLUG=mohm [SA_ACCT=<advertiser_id>] [SA_NAME=<جزء من الاسم>] python3 ops/tt-pixels-check.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'
الإخراج ASCII فقط (الترجمة التلقائية ما تغيّره): سطر PIXEL لكل بكسل + سطر EVENT لكل حدث + FIELDS (أسماء الحقول الفعلية لاستعمالها بالباتش الجاي)."""
import json, os, re, subprocess, sys
OP = "tiktok.read_pixels"
SLUG = os.environ.get("SA_SLUG", "").strip(); NAME = os.environ.get("SA_NAME", "").strip(); ACCT = os.environ.get("SA_ACCT", "").strip()
PG = os.environ.get("PG_CONTAINER", "central-stg-pg"); NET = os.environ.get("BROKER_NETWORK", "central-stg_backend"); IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
BROKER_HOST = os.environ.get("BROKER_HOST", "central-stg-broker"); SECRETS = os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))
MAXACC = 60; MAXPAGES = 3
if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", SLUG): sys.exit("set SA_SLUG=<slug> [SA_ACCT=<id>] [SA_NAME=<part>]")
if ACCT and not re.fullmatch(r"[0-9]{6,25}", ACCT): sys.exit("bad SA_ACCT")
if NAME and not re.fullmatch(r"[^'\"\;\x00-\x1f]{1,40}", NAME): sys.exit("bad SA_NAME")


def psql(sql, soft=False):
    r = subprocess.run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode:
        if soft: return None, r.stderr.strip()[-300:]
        sys.exit("psql failed: " + r.stderr.strip()[-200:])
    rows = [l for l in r.stdout.splitlines() if l]
    return (rows, None) if soft else rows


def short(v, n=60):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "...(%d)" % len(s)


def find_pixels(d):
    """قائمة البكسلات من رد تيك توك (data.pixels أو data.list)."""
    if isinstance(d, dict):
        for k in ("pixels", "list"):
            if isinstance(d.get(k), list): return d[k]
        for v in d.values():
            r = find_pixels(v)
            if r is not None: return r
    return None


def render(slug, acct, name, ok, err, pixels):
    """أسطر ASCII لحساب واحد."""
    out = ["ACCOUNT|%s|%s|%s" % (slug, acct, short(name, 30))]
    if not ok: return out + ["  ERR|" + short(err, 300)]
    if not pixels: return out + ["  PIXELS|0"]
    out.append("  PIXELS|%d" % len(pixels))
    keys = []
    for p in pixels:
        if not isinstance(p, dict): continue
        for k in p:
            if k not in keys: keys.append(k)
        out.append("  PIXEL|%s|%s|mode=%s|status=%s|events=%s" % (p.get("pixel_id", "?"), short(p.get("pixel_name") or p.get("name") or "", 40), short(p.get("pixel_setup_mode", "?"), 20), short(p.get("status", "?"), 20), len(p.get("events") or []) if isinstance(p.get("events"), list) else "n/a"))
        for e in (p.get("events") or [])[:30]:
            if isinstance(e, dict): out.append("    EVENT|%s|%s" % (p.get("pixel_id", "?"), " ".join("%s=%s" % (k, short(v, 40)) for k, v in list(e.items())[:8])))
    return out + ["  FIELDS|" + ",".join(keys)]


def report(res, verbose=False):
    """أسطر الإخراج: افتراضياً الحسابات اللي فيها بكسل فقط + الأخطاء مجمّعة بنص واحد (حتى ما نغرق الشاشة)؛ verbose يطبع كل حساب."""
    out = []; errs = {}; with_px = 0; tot = 0
    for x in res:
        px = x.get("pixels") or []; tot += len(px)
        if not x["ok"]:
            k = short(x["err"], 200); errs.setdefault(k, []).append(x["id"])
            if verbose: out += render(x["slug"], x["id"], x["name"], False, x["err"], None)
            continue
        if px: with_px += 1
        if px or verbose: out += render(x["slug"], x["id"], x["name"], True, None, px)
    for k, ids in errs.items(): out.append("ERRGROUP|%d accounts|%s|e.g. %s" % (len(ids), k, ",".join(ids[:3])))
    out += ["=" * 40, "accounts=%d with_pixels=%d pixels_total=%d errors=%d (read-only, nothing created)" % (len(res), with_px, tot, sum(len(v) for v in errs.values()))]
    return out


PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
PS = 20      # حد تيك توك لـ/pixel/list/: page_size <= 20 (رد حي 40002)
def call(ctx, acct, page):
    body = json.dumps({"ctx": ctx, "platform": "tiktok", "op": job["op"], "ad_account": acct, "params": {"page": page, "page_size": PS}, "idempotency_key": "pxl-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12)
    sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
def pix(d):
    if isinstance(d, dict):
        for k in ("pixels", "list"):
            if isinstance(d.get(k), list): return d[k]
        for v in d.values():
            r = pix(v)
            if r is not None: return r
    return None
out = []
for j in job["jobs"]:
    for aid, name in j["accts"]:
        allp = []; err = None; ok = True
        for page in range(1, job["maxpages"] + 1):
            r = call(j["ctx"], aid, page)
            if not r.get("ok"): ok = False; err = r.get("error"); break
            lst = pix(r.get("data")) or []; allp += lst
            if len(lst) < PS: break
        out.append({"slug": j["slug"], "id": aid, "name": name, "ok": ok, "err": err, "pixels": allp})
print(json.dumps(out, ensure_ascii=False))
'''


def main():
    t = psql("select tenant_id from core.tenants where slug='%s'" % SLUG)
    if not t: sys.exit("tenant not found")
    ctx, err = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % t[0], soft=True)
    if err or not ctx: sys.exit("no context for tenant: %s" % (err or "none"))
    q = "select external_id, coalesce(name,'') from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled" % ctx[0]
    if NAME: q += " and name ilike '%%%s%%'" % NAME
    if ACCT: q += " and external_id='%s'" % ACCT
    rows, err = psql(q, soft=True)
    if err: sys.exit("list_ad_accounts: " + err.replace("\n", " ")[-200:])
    accts = [a.split("|") for a in rows][:MAXACC]
    if not accts: sys.exit("no matching tiktok ad accounts")
    job = json.dumps({"host": BROKER_HOST, "op": OP, "maxpages": MAXPAGES, "jobs": [{"slug": SLUG, "ctx": ctx[0], "accts": accts}]})
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY], input=job, capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    for l in report(res, verbose=bool(ACCT or NAME or os.environ.get("SA_ALL"))): print(l)


if __name__ == "__main__": main()
