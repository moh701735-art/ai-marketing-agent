#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فحص قراءة فقط: الدول اللي يرجّعها تيك توك (tiktok.read_regions) لكل هدف حملة على حساب واحد. ما ينشئ ولا يعدّل شي.
  SA_SLUG=mohm SA_NAME=boostpro13 python3 ops/tt-regions-check.py   (SA_ACCT=<advertiser_id> يتجاوز البحث بالاسم)
  SA_ALL=1 SA_SLUG=mohm python3 ops/tt-regions-check.py   (كل حسابات تيك توك المفعّلة للعميل: أي حساب يدعم المغرب)"""
import json, os, re, subprocess, sys

OBJS = ["TRAFFIC", "LEAD_GENERATION", "WEB_CONVERSIONS", "VIDEO_VIEWS", "REACH", "ENGAGEMENT"]
CHECK = {"MA": "2542007", "IQ": "99237", "SA": "102358", "AE": "290557", "EG": "357994"}
ONLY_OP = "tiktok.read_regions"


def fold(s): return re.sub(r"[^ -~]", "?", str(s))


def find_list(d):
    if isinstance(d, dict):
        for v in d.values():
            if isinstance(v, list) and v and isinstance(v[0], dict): return v
        for v in d.values():
            r = find_list(v)
            if r is not None: return r
    return None


def countries(items):
    """الدول فقط (level فيه COUNTRY): {location_id: region_code}"""
    out = {}
    for x in items or []:
        if isinstance(x, dict) and "COUNTRY" in str(x.get("level") or "").upper(): out[str(x.get("location_id") or x.get("region_id") or "")] = str(x.get("region_code") or "?")
    return out


def analyse(per):
    """per: {objective: items|None|error-str} -> سطور تقرير ASCII"""
    L = []
    for o, it in per.items():
        if not isinstance(it, list): L.append("%-16s ERROR: %s" % (o, fold(it)[:140])); continue
        c = countries(it); codes = set(c.values())
        flags = " ".join("%s=%s" % (k, "Y" if v in c else "N") for k, v in CHECK.items())
        mc = "Y" if "MA" in codes else "N"
        L.append("%-16s countries=%d  by-id: %s  | MA by region_code: %s" % (o, len(c), flags, mc))
    ok = {o: countries(it) for o, it in per.items() if isinstance(it, list)}
    if ok:
        allc = set().union(*[set(v.values()) for v in ok.values()]); L.append("")
        for o, c in ok.items(): L.append("%s: %s" % (o, ",".join(sorted(set(c.values())))[:900]))
        L.append(""); L.append("MA appears in objectives: %s" % (", ".join(o for o, c in ok.items() if "MA" in set(c.values())) or "NONE"))
    return L


MAX_ALL = 60


def table(rows):
    """rows: [(acct_id, name, items|error-str)] -> سطور ASCII: عدد الدول + MA/IQ/SA/AE/EG لكل حساب، وسطر ملخّص."""
    L = ["%-20s %-26s %-9s %s" % ("account_id", "name", "countries", " ".join(CHECK))]; ma, bad = [], 0
    for acct, name, it in rows:
        if not isinstance(it, list): bad += 1; L.append("%-20s %-26s ERROR: %s" % (acct, fold(name)[:26], fold(it)[:80])); continue
        c = countries(it); codes = set(c.values()); has = "MA" in codes
        if has: ma.append("%s (%s)" % (acct, fold(name)[:20]))
        L.append("%-20s %-26s %-9d %s" % (acct, fold(name)[:26], len(c), " ".join("%s=%s" % (k, "Y" if k in codes else "N") for k in CHECK)))
    L += ["", "accounts checked: %d, errors: %d" % (len(rows), bad), "accounts with MA: %s" % (", ".join(ma) or "NONE")]
    return L


PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read()); S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(c):
    body = json.dumps({"ctx": job["ctx"], "platform": "tiktok", "op": c["op"], "ad_account": c["acct"], "params": c["params"], "idempotency_key": "probe-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12); sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
print(json.dumps([{"label": c["label"], **{k: v for k, v in (lambda r: {"ok": bool(r.get("ok")), "data": r.get("data"), "error": r.get("error")})(call(c)).items()}} for c in job["calls"]], ensure_ascii=False))
'''


def run_calls(env, ctx, calls):
    if any(c["op"] != ONLY_OP for c in calls): raise SystemExit("REFUSED: only %s is allowed" % ONLY_OP)
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", env["net"], "-v", env["secrets"] + ":/s.json:ro", "--entrypoint", "python", env["img"], "-c", PY],
                       input=json.dumps({"host": env["host"], "ctx": ctx, "calls": calls}), capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def probe(res):
    per = {}
    for t in res:
        o = t["label"]
        per[o] = (find_list(t.get("data")) or []) if t.get("ok") else json.dumps(t.get("error"), ensure_ascii=False)
    return per


def main():
    slug = os.environ.get("SA_SLUG", "mohm").strip(); name = os.environ.get("SA_NAME", "boostpro13").strip(); acct = os.environ.get("SA_ACCT", "").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", slug) or not re.fullmatch(r"[A-Za-z0-9 _-]{1,40}", name) or (acct and not re.fullmatch(r"[0-9]{6,25}", acct)): sys.exit("bad SA_SLUG / SA_NAME / SA_ACCT")
    pg = os.environ.get("PG_CONTAINER", "central-stg-pg")
    env = {"net": os.environ.get("BROKER_NETWORK", "central-stg_backend"), "img": os.environ.get("BROKER_IMAGE", "central-broker:prod"), "host": os.environ.get("BROKER_HOST", "central-stg-broker"),
           "secrets": os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))}

    def psql(sql):
        r = subprocess.run(["docker", "exec", pg, "psql", "-U", "postgres", "-d", "central", "-At", "-c", sql], capture_output=True, text=True)
        if r.returncode: sys.exit("psql failed: " + r.stderr.strip()[-200:])
        return [l for l in r.stdout.splitlines() if l]
    tid = psql("select tenant_id from core.tenants where slug='%s'" % slug)
    if not tid: sys.exit("tenant not found")
    ctx = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % tid[0])
    if not ctx: sys.exit("no context for this tenant")
    if os.environ.get("SA_ALL") == "1":
        rows = [l for l in psql("select external_id || '|' || coalesce(name,'') from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled order by external_id" % ctx[0])][:MAX_ALL]
        if not rows: sys.exit("no enabled TikTok accounts for this tenant")
        ids = [r.split("|", 1) for r in rows]
        res = []
        for i in range(0, len(ids), 10):
            res += run_calls(env, ctx[0], [{"label": a_[0], "op": ONLY_OP, "acct": a_[0], "params": {"objective_type": "TRAFFIC"}} for a_ in ids[i:i + 10]])
        per = probe(res); names = {a_[0]: (a_[1] if len(a_) > 1 else "") for a_ in ids}
        print("== TikTok regions per account (read-only; nothing created) ==\n" + "\n".join(table([(k, names.get(k, ""), v) for k, v in per.items()]))); return
    if not acct:
        rows = psql("select external_id || '|' || coalesce(name,'') from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled and name ilike '%%%s%%' order by external_id" % (ctx[0], name))
        if not rows: sys.exit("no enabled TikTok account matching '%s' for this tenant (use SA_ACCT=<id>)" % name)
        acct = rows[0].split("|")[0]; print("ACCOUNT: %s (%d match)" % (fold(rows[0].split("|", 1)[1])[:30], len(rows)))
    res = run_calls(env, ctx[0], [{"label": o, "op": ONLY_OP, "acct": acct, "params": {"objective_type": o}} for o in OBJS])
    print("== TikTok regions by objective (read-only; nothing created) ==\n" + "\n".join(analyse(probe(res))))


if __name__ == "__main__":
    main()
