#!/usr/bin/env python3
"""قراءة فقط: أي مقياس بتقرير تيك توك = عدد رسائل واتساب؟ يقارن result/conversion/... لحملات LEAD_GENERATION الشغالة بمستويين (حملة/إعلان) مدى الحياة.
  SA_SLUG=mohm [SA_ACCT=<advertiser_id>] [SA_CAMP=<campaign_id>] python3 ops/wa-results-probe.py
ما يكتب ولا يغيّر شي: العمليات المسموحة فقط tiktok.read_campaigns و tiktok.read_report (حارس بالكود)."""
import json, os, re, subprocess, sys, datetime

ALLOWED = {"tiktok.read_campaigns", "tiktok.read_report"}
BASE = ["spend", "result", "conversion", "cost_per_result", "cost_per_conversion"]
EXTRA = [["conversion_rate"], ["messaging_conversation_started"], ["total_messaging_conversation_started"], ["onsite_conversion_messaging_conversation_started"], ["result_rate"]]
PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(c):
    body = json.dumps({"ctx": job["ctx"], "platform": "tiktok", "op": c["op"], "ad_account": c["acct"], "params": c["params"], "idempotency_key": "probe-" + secrets.token_hex(12)}).encode()
    ts, n = int(time.time()), secrets.token_hex(12)
    sig = hmac.new(key, ("%d.%s." % (ts, n)).encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request("http://%s:8080/v1/call" % job["host"], data=body, method="POST", headers={"content-type": "application/json", "x-key-id": "n8n-runtime", "x-timestamp": str(ts), "x-nonce": n, "x-signature": sig})
    try: return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read() or b"{}")
        except Exception: return {"ok": False, "error": {"message": "http %s" % e.code}}
    except Exception as e: return {"ok": False, "error": {"message": str(e)[:160]}}
print(json.dumps([{"ok": bool((r := call(c)).get("ok")), "data": r.get("data"), "error": r.get("error")} for c in job["calls"]], ensure_ascii=False))
'''


def find_list(d):
    if isinstance(d, dict):
        if isinstance(d.get("list"), list): return d["list"]
        for v in d.values():
            r = find_list(v)
            if r is not None: return r
    return None


def guard(calls):
    for c in calls:
        if c["op"] not in ALLOWED: sys.exit("refused: " + c["op"])
    return calls


def pick_campaigns(items, want=None, n=3):
    """حملات LEAD_GENERATION الشغالة (الأعلى صرفاً غير معروف هنا فناخذ الأوائل)، أو الحملة المحددة."""
    out = [c for c in items if isinstance(c, dict) and re.fullmatch(r"[0-9]{6,25}", str(c.get("campaign_id") or ""))]
    if want: out = [c for c in out if str(c["campaign_id"]) == want]
    else: out = [c for c in out if str(c.get("objective_type")) == "LEAD_GENERATION" and str(c.get("operation_status")) == "ENABLE"] or [c for c in out if str(c.get("objective_type")) == "LEAD_GENERATION"]
    return out[:n]


def fmt_rows(body, ids, level):
    rows = []
    for x in find_list(body) or []:
        d, m = x.get("dimensions") or {}, x.get("metrics") or {}
        cid = str(d.get("campaign_id") or d.get("ad_id") or "")
        if level == "AUCTION_CAMPAIGN" and cid not in ids: continue
        rows.append("  %s %s | %s" % (level[8:11], cid[-8:], " ".join("%s=%s" % (k, m[k]) for k in sorted(m))))
    return rows[:12] or ["  (لا صفوف)"]


def main():
    slug, acct, want = (os.environ.get(k, "").strip() for k in ("SA_SLUG", "SA_ACCT", "SA_CAMP"))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", slug) or (acct and not re.fullmatch(r"[0-9]{6,25}", acct)) or (want and not re.fullmatch(r"[0-9]{6,25}", want)): sys.exit("set SA_SLUG=<slug> [SA_ACCT=<advertiser_id>] [SA_CAMP=<campaign_id>]")
    pg = os.environ.get("PG_CONTAINER", "central-stg-pg")
    env = {"net": os.environ.get("BROKER_NETWORK", "central-stg_backend"), "img": os.environ.get("BROKER_IMAGE", "central-broker:prod"), "host": os.environ.get("BROKER_HOST", "central-stg-broker"),
           "secrets": os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))}

    def psql(sql):
        r = subprocess.run(["docker", "exec", pg, "psql", "-U", "postgres", "-d", "central", "-At", "-c", sql], capture_output=True, text=True)
        if r.returncode: sys.exit("psql failed: " + r.stderr.strip()[-200:])
        return [l for l in r.stdout.splitlines() if l]

    def run(ctx, calls):
        r = subprocess.run(["docker", "run", "--rm", "-i", "--network", env["net"], "-v", env["secrets"] + ":/s.json:ro", "--entrypoint", "python", env["img"], "-c", PY],
                           input=json.dumps({"host": env["host"], "ctx": ctx, "calls": guard(calls)}), capture_output=True, text=True)
        if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
        return json.loads(r.stdout.strip().splitlines()[-1])
    tid = psql("select tenant_id from core.tenants where slug='%s'" % slug)
    ctx = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % tid[0]) if tid else []
    if not ctx: sys.exit("tenant/context not found")
    accts = [acct] if acct else [l.strip() for l in psql("select external_id from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled order by external_id" % ctx[0]) if l.strip()]
    day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    for a in accts:
        res = run(ctx[0], [{"op": "tiktok.read_campaigns", "acct": a, "params": {"page": 1, "page_size": 100}}])[0]
        camps = pick_campaigns(find_list(res.get("data")) or [], want) if res.get("ok") else []
        if not camps: continue
        ids = {str(c["campaign_id"]) for c in camps}
        print("ACCOUNT %s | campaigns: %s" % (a, ", ".join("%s(%s)" % (str(c["campaign_id"])[-8:], c.get("objective_type")) for c in camps)))
        for level, dim in (("AUCTION_CAMPAIGN", "campaign_id"), ("AUCTION_AD", "ad_id")):
            p = {"report_type": "BASIC", "data_level": level, "dimensions": [dim], "metrics": BASE, "query_lifetime": "true", "start_date": day, "end_date": day, "page_size": 200}
            if level == "AUCTION_AD": p["filtering"] = [{"field_name": "campaign_ids", "filter_type": "IN", "filter_value": json.dumps(sorted(ids))}]
            r = run(ctx[0], [{"op": "tiktok.read_report", "acct": a, "params": p}])[0]
            print("LEVEL %s ok=%s" % (level, r.get("ok")) + ("" if r.get("ok") else " err=" + json.dumps(r.get("error"), ensure_ascii=False)[:200]))
            if r.get("ok"): print("\n".join(fmt_rows(r.get("data"), ids, level)))
        for extra in EXTRA:
            p = {"report_type": "BASIC", "data_level": "AUCTION_CAMPAIGN", "dimensions": ["campaign_id"], "metrics": ["spend"] + extra, "query_lifetime": "true", "start_date": day, "end_date": day, "page_size": 200}
            r = run(ctx[0], [{"op": "tiktok.read_report", "acct": a, "params": p}])[0]
            print("EXTRA %s -> %s" % (extra[0], "ACCEPTED " + (fmt_rows(r.get("data"), ids, "AUCTION_CAMPAIGN")[0] if r.get("ok") else "") if r.get("ok") else "rejected " + json.dumps(r.get("error"), ensure_ascii=False)[:110]))
        return 0
    sys.exit("no LEAD_GENERATION campaigns found in the tenant's accounts")


if __name__ == "__main__":
    main()
