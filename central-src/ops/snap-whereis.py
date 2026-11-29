#!/usr/bin/env python3
"""أين حساب سناب؟ (قراءة فقط): يطبع لكل حساب سناب مربوط بالعميل اسمه وحالته وعملته ومنظمته (organization_id) واسم المنظمة، حتى تعرف أي منظمة/تسجيل دخول تفتح بـSnap Ads Manager.
لا يطبع توكنات ولا إيميلات. عمليات القراءة المسموحة فقط: snapchat.me / snapchat.orgs / snapchat.adaccount / snapchat.campaigns (آخر الحملات بكل حساب).  من /opt/central:  SA_SLUG=mohm python3 ops/snap-whereis.py"""
import json, os, re, subprocess, sys
ALLOWED = ("snapchat.me", "snapchat.orgs", "snapchat.adaccount", "snapchat.campaigns")
SLUG = os.environ.get("SA_SLUG", "").strip()
PG = os.environ.get("PG_CONTAINER", "central-stg-pg"); NET = os.environ.get("BROKER_NETWORK", "central-stg_backend"); IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
BROKER_HOST = os.environ.get("BROKER_HOST", "central-stg-broker"); SECRETS = os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))
UUID = re.compile(r"^[0-9a-fA-F-]{8,64}$")


def psql(sql):
    r = subprocess.run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode: sys.exit("psql failed: " + r.stderr.strip()[-200:])
    return [l for l in r.stdout.splitlines() if l]


def first(d, *keys):
    """أول قيمة موجودة بأي من المفاتيح (سناب يلف النتائج: {adaccounts:[{adaccount:{...}}]})"""
    return d.get(keys[0]) if isinstance(d, dict) and keys else None


def adaccount_of(resp):
    arr = ((resp.get("data") or {}).get("adaccounts") or []) if isinstance(resp, dict) else []
    x = (arr[0] or {}) if arr else {}
    return x.get("adaccount") or x if isinstance(x, dict) else {}


def orgs_of(resp):
    out = {}
    for x in ((resp.get("data") or {}).get("organizations") or []) if isinstance(resp, dict) else []:
        o = (x or {}).get("organization") or x or {}
        if isinstance(o, dict) and UUID.match(str(o.get("id") or "")): out[str(o["id"])] = str(o.get("name") or "")[:60]
    return out


def camps_of(resp):
    out = []
    for x in ((resp.get("data") or {}).get("campaigns") or []) if isinstance(resp, dict) else []:
        c = (x or {}).get("campaign") or x or {}
        if isinstance(c, dict) and c.get("id"): out.append((str(c.get("created_at") or ""), str(c["id"]), str(c.get("name") or "")[:50], str(c.get("status") or "")))
    return sorted(out, reverse=True)


def report(accts, me, orgs, details, camps=None):
    """يرجّع أسطر التقرير. accts: [(id,name)]، me: رد snapchat.me، orgs: رد snapchat.orgs، details: {id: رد snapchat.adaccount}."""
    omap = orgs_of(orgs); L = []
    m = ((me.get("data") or {}).get("me") or {}) if isinstance(me, dict) else {}
    L.append("snap login: " + (str(m.get("display_name") or "?")[:40] if me.get("ok") else "ERR " + json.dumps(me.get("error"), ensure_ascii=False)[:120]))
    L.append("orgs this login can see (%d):" % len(omap) if orgs.get("ok") else "orgs: ERR " + json.dumps(orgs.get("error"), ensure_ascii=False)[:120])
    for i, n in omap.items(): L.append("  ORG %s  %s" % (i, n))
    for aid, name in accts:
        r = details.get(aid) or {}
        L.append("-" * 60); L.append("linked account: %s  [%s]" % (aid, name))
        if not r.get("ok"): L.append("  ERR " + json.dumps(r.get("error"), ensure_ascii=False)[:200]); continue
        a = adaccount_of(r); org = str(a.get("organization_id") or "")
        L.append("  name=%s status=%s currency=%s tz=%s" % (str(a.get("name") or "")[:50], a.get("status"), a.get("currency"), a.get("timezone")))
        L.append("  organization_id=%s" % (org or "?"))
        L.append("  ORG MATCH: " + (omap[org] if org in omap else ("(not in the orgs list above)" if org else "unknown")))
        if camps is not None:
            cr = camps.get(aid) or {}
            if not cr.get("ok"): L.append("  campaigns: ERR " + json.dumps(cr.get("error"), ensure_ascii=False)[:200]); continue
            cl = camps_of(cr); L.append("  campaigns in this account (snap says): %d" % len(cl))
            for cat, cid, nm, st in cl[:8]: L.append("    CAMP %s  %s  status=%s  created=%s" % (cid, nm, st, cat[:19]))
    return L


PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(op, params=None):
    if op not in job["allowed"]: return {"ok": False, "error": {"message": "op not allowed"}}
    body = json.dumps({"ctx": job["ctx"], "platform": "snapchat", "op": op, "ad_account": "", "params": params or {}, "idempotency_key": "whereis-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12)
    sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
out = {"me": call("snapchat.me"), "orgs": call("snapchat.orgs"), "details": {}, "camps": {}}
for aid in job["ids"]:
    out["details"][aid] = call("snapchat.adaccount", {"oid": aid}); out["camps"][aid] = call("snapchat.campaigns", {"oid": aid, "limit": 50})
print(json.dumps(out, ensure_ascii=False))
'''


def main():
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", SLUG): sys.exit("set SA_SLUG=<slug>")
    tid = psql("select tenant_id from core.tenants where slug='%s'" % SLUG)
    if not tid: sys.exit("tenant not found")
    ctx = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % tid[0])
    if not ctx: sys.exit("no ctx")
    accts = [a.split("|", 1) for a in psql("select external_id, coalesce(name,'') from api.list_ad_accounts('%s') where platform::text='snapchat' and enabled" % ctx[0])]
    accts = [(a[0], a[1] if len(a) > 1 else "") for a in accts if UUID.match(a[0])]
    if not accts: sys.exit("no snapchat ad account linked")
    job = json.dumps({"ctx": ctx[0], "host": BROKER_HOST, "ids": [a[0] for a in accts], "allowed": list(ALLOWED)})
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY], input=job, capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
    d = json.loads(r.stdout.strip().splitlines()[-1])
    print("\n".join(report(accts, d["me"], d["orgs"], d["details"], d.get("camps"))))


if __name__ == "__main__": main()
