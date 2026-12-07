#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قراءة فقط (p336): يبحث بالاسم عن حملة تيك توك (مثل «بيكسل نون» = الحملة المرجعية لتحويلات موقع ويب) بكل حسابات العميل ويطبع حقولها الفعلية
(حملة + مجموعة إعلانية + إعلان + أحداث البكسل المستعمل) عبر الـBroker. ما يكتب ولا يصرف ولا يغيّر شي (حارس بالكود: tiktok.read_* فقط).
من /opt/central:  SA_SLUG=mohm SA_NAME='بيكسل نون' [SA_CAMP=<campaign_id>] [SA_ACCT=<advertiser_id>] python3 ops/tt-campaign-dump.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'
الإخراج ASCII فقط (الترجمة التلقائية ما تغيّره): أسطر C| (الحملة) G| (المجموعة) A| (الإعلان) P| (البكسل وأحداثه) والمطلوب منك تصوّر البلوك كله."""
import json, os, re, subprocess, sys

ALLOWED = {"tiktok.read_campaigns", "tiktok.read_adgroups", "tiktok.read_ads", "tiktok.read_pixels"}
SECRET_KEY = re.compile(r"token|secret|key|password|authorization", re.I)
def _name():
    h = os.environ.get("SA_NAME_HEX", "").strip()          # الاسم بالـhex (UTF-8) حتى اللصق/الترجمة ما تخرّب الحروف العربية
    if h:
        try: return bytes.fromhex(h).decode("utf-8").strip()
        except Exception: sys.exit("bad SA_NAME_HEX")
    return os.environ.get("SA_NAME", "").strip()


SLUG = os.environ.get("SA_SLUG", "").strip(); NAME = _name(); ACCT = os.environ.get("SA_ACCT", "").strip(); CAMP = os.environ.get("SA_CAMP", "").strip()
PG = os.environ.get("PG_CONTAINER", "central-stg-pg"); NET = os.environ.get("BROKER_NETWORK", "central-stg_backend"); IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
BROKER_HOST = os.environ.get("BROKER_HOST", "central-stg-broker"); SECRETS = os.environ.get("SA_SECRETS", os.path.abspath("deploy/.secrets/broker_secrets.json"))
MAXACC = 60; MAXPAGES = 5; MAXMATCH = 3


def norm(s):
    """تطبيع عربي للمقارنة: توحيد ة/ه، ى/ي، ألف، وشيل الياء والمسافات والتشكيل (بكسل = بيكسل)."""
    s = re.sub(r"[ً-ٟـ]", "", str(s or "")).lower()
    s = s.replace("ة", "ه").replace("ى", "ي").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    return re.sub(r"[ي\s_\-]+", "", s)


def name_match(query, cand): return bool(norm(query)) and norm(query) in norm(cand)


def short(v, n=140):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "...(%d)" % len(s)


def find_list(d):
    if isinstance(d, dict):
        for k in ("list", "pixels"):
            if isinstance(d.get(k), list): return d[k]
        for v in d.values():
            r = find_list(v)
            if r is not None: return r
    return None


def dump(prefix, row, first=()):
    """أسطر `P|key|value`: المفاتيح المهمة أولاً ثم الباقي؛ أي مفتاح اسمه token/secret/key يُحجب."""
    out = ["%s|%s|%s" % (prefix, k, short(row[k], 200)) for k in first if k in row and not SECRET_KEY.search(k)]
    out += ["%s|%s|%s" % (prefix, k, "(hidden)" if SECRET_KEY.search(k) else short(v, 200)) for k, v in sorted(row.items()) if k not in first]
    return out + ["%s|FIELDS|%s" % (prefix, ",".join(sorted(k for k in row if not SECRET_KEY.search(k))))]


C_FIRST = ("campaign_id", "campaign_name", "objective_type", "campaign_type", "budget_mode", "budget", "operation_status", "secondary_status", "is_smart_performance_campaign", "campaign_automation_type")
G_FIRST = ("adgroup_id", "adgroup_name", "promotion_type", "promotion_target_type", "promotion_website_type", "optimization_goal", "optimization_event", "pixel_id", "billing_event", "bid_type", "bid_price", "conversion_bid_price",
           "deep_bid_type", "budget_mode", "budget", "pacing", "schedule_type", "placement_type", "placements", "location_ids", "languages", "age_groups", "gender", "interest_category_ids", "operating_systems", "app_id", "external_action", "messaging_app_type")
A_FIRST = ("ad_id", "ad_name", "ad_format", "call_to_action", "call_to_action_id", "landing_page_url", "identity_type", "identity_id", "identity_authorized_bc_id", "video_id", "tiktok_item_id", "item_group_ids", "creative_authorized", "ad_text", "display_name", "operation_status")


def report(match, camp, groups, ads, pix, errs):
    out = ["MATCH|%s|%s|%s" % (match["acct"], camp.get("campaign_id", "?"), short(camp.get("campaign_name", ""), 40))] + dump("C", camp, C_FIRST)
    for g in groups: out += dump("G", g, G_FIRST)
    for a in ads: out += dump("A", a, A_FIRST)
    for p in pix:
        out.append("P|pixel|%s|%s|mode=%s|status=%s" % (p.get("pixel_id", "?"), short(p.get("pixel_name") or p.get("name") or "", 40), short(p.get("pixel_setup_mode", "?"), 20), short(p.get("status", "?"), 20)))
        for e in (p.get("events") or [])[:40]:
            if isinstance(e, dict): out.append("P|event|%s" % " ".join("%s=%s" % (k, short(v, 40)) for k, v in list(e.items())[:8]))
    for k, v in errs.items(): out.append("ERR|%s|%s" % (k, short(v, 300)))
    return out


PY = r'''
import base64, hmac, hashlib, json, secrets, sys, time, urllib.request, urllib.error
job = json.loads(sys.stdin.read())
S = json.load(open("/s.json")); key = base64.b64decode(S["hmac_keys"]["n8n-runtime"]["key"])
def call(c):
    body = json.dumps({"ctx": job["ctx"], "platform": "tiktok", "op": c["op"], "ad_account": c["acct"], "params": c["params"], "idempotency_key": "cdump-" + secrets.token_hex(12)}).encode()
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
    r = call(c); out.append({"acct": c["acct"], "op": c["op"], "params": c["params"], "ok": bool(r.get("ok")), "data": r.get("data"), "error": r.get("error")})
print(json.dumps(out, ensure_ascii=False))
'''


def psql(sql, soft=False):
    r = subprocess.run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-d", "central", "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode:
        if soft: return None, r.stderr.strip()[-300:]
        sys.exit("psql failed: " + r.stderr.strip()[-200:])
    rows = [l for l in r.stdout.splitlines() if l]
    return (rows, None) if soft else rows


def run_calls(ctx, calls):
    for c in calls:
        if c["op"] not in ALLOWED: sys.exit("refused: op not read-only/allowed: %s" % c["op"])           # حارس: قراءة فقط
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", NET, "-v", SECRETS + ":/s.json:ro", "--entrypoint", "python", IMG, "-c", PY],
                       input=json.dumps({"host": BROKER_HOST, "ctx": ctx, "calls": calls}), capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("call failed: " + (r.stderr or r.stdout)[-300:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def search(ctx, accts):
    """يمرّ على كل حساب (صفحات read_campaigns بحجم 100) ويرجع (التطابقات، عيّنة أسماء للمساعدة، أخطاء مجمّعة)."""
    matches, seen, errs = [], [], {}
    pending = [(a, 1) for a in accts]
    while pending and len(matches) < MAXMATCH:
        res = run_calls(ctx, [{"acct": a, "op": "tiktok.read_campaigns", "params": {"page": p, "page_size": 100}} for a, p in pending])
        nxt = []
        for (a, p), t in zip(pending, res):
            if not t["ok"]: errs.setdefault(short(t["error"], 160), []).append(a); continue
            lst = find_list(t["data"]) or []
            for c in lst:
                if not isinstance(c, dict): continue
                if len(seen) < 12: seen.append("%s:%s" % (a[-6:], short(c.get("campaign_name", ""), 30)))
                if (CAMP and str(c.get("campaign_id")) == CAMP) or (NAME and name_match(NAME, c.get("campaign_name", ""))): matches.append({"acct": a, "camp": c})
            if len(lst) >= 100 and p < MAXPAGES: nxt.append((a, p + 1))
        pending = nxt
    return matches[:MAXMATCH], seen, errs


def drill(ctx, m):
    """مجموعات + إعلانات + بكسل الحملة. read_ads يجرَّب بصيغ params ممكنة (غير مؤكدة): أول وحدة تنجح تُعتمد؛ الفشل يطلع كنص."""
    a, cid = m["acct"], str(m["camp"].get("campaign_id"))
    res = run_calls(ctx, [{"acct": a, "op": "tiktok.read_adgroups", "params": {"campaign_ids": [cid], "page_size": 20}}])
    errs = {}; groups = []
    if res[0]["ok"]: groups = [g for g in (find_list(res[0]["data"]) or []) if isinstance(g, dict)]
    else: errs["read_adgroups"] = res[0]["error"]
    ads = []; gids = [str(g.get("adgroup_id")) for g in groups if g.get("adgroup_id")]
    variants = [{"campaign_ids": [cid], "page_size": 20}] + ([{"adgroup_ids": gids, "page_size": 20}] if gids else [])
    for pv in variants:
        r = run_calls(ctx, [{"acct": a, "op": "tiktok.read_ads", "params": pv}])[0]
        if r["ok"]: ads = [x for x in (find_list(r["data"]) or []) if isinstance(x, dict)]; errs.pop("read_ads", None)
        else: errs["read_ads"] = r["error"]
        if ads: break
    pix = []; pids = sorted({str(g.get("pixel_id")) for g in groups if g.get("pixel_id") and str(g.get("pixel_id")) != "0"})
    if pids:
        r = run_calls(ctx, [{"acct": a, "op": "tiktok.read_pixels", "params": {"page": 1, "page_size": 20}}])[0]
        if r["ok"]: pix = [p for p in (find_list(r["data"]) or []) if isinstance(p, dict) and str(p.get("pixel_id")) in pids]
        else: errs["read_pixels"] = r["error"]
    return groups, ads, pix, errs


def main():
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", SLUG): sys.exit("set SA_SLUG=<slug> and SA_NAME='<campaign name>' or SA_CAMP=<campaign_id>  [SA_ACCT=<advertiser_id>]")
    if not NAME and not CAMP: sys.exit("set SA_NAME='<campaign name>' or SA_CAMP=<campaign_id>")
    if ACCT and not re.fullmatch(r"[0-9]{6,25}", ACCT): sys.exit("bad SA_ACCT")
    if CAMP and not re.fullmatch(r"[0-9]{6,25}", CAMP): sys.exit("bad SA_CAMP")
    if NAME and not re.fullmatch(r"[^'\"\;\x00-\x1f]{1,60}", NAME): sys.exit("bad SA_NAME")
    t = psql("select tenant_id from core.tenants where slug='%s'" % SLUG)
    if not t: sys.exit("tenant not found")
    ctx, err = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % t[0], soft=True)
    if err or not ctx: sys.exit("no context for tenant: %s" % (err or "none"))
    q = "select external_id from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled" % ctx[0]
    if ACCT: q += " and external_id='%s'" % ACCT
    rows, err = psql(q + " order by external_id", soft=True)
    if err: sys.exit("list_ad_accounts: " + err.replace("\n", " ")[-200:])
    accts = [a.strip() for a in rows][:MAXACC]
    if not accts: sys.exit("no enabled tiktok ad accounts")
    matches, seen, errs = search(ctx[0], accts)
    if not matches:
        print("NOT FOUND|name=%s camp=%s|accounts_searched=%d" % (NAME or "-", CAMP or "-", len(accts)))
        for s in seen: print("SEEN|" + s)
        for k, v in errs.items(): print("ERRGROUP|%d accounts|%s|e.g. %s" % (len(v), k, ",".join(v[:3])))
        print("(read-only, nothing created) -- give me SA_CAMP=<campaign_id> from Ads Manager if the name does not match"); return
    for m in matches:
        groups, ads, pix, e2 = drill(ctx[0], m)
        for l in report(m, m["camp"], groups, ads, pix, e2): print(l)
        print("=" * 40)
    for k, v in errs.items(): print("ERRGROUP|%d accounts|%s|e.g. %s" % (len(v), k, ",".join(v[:3])))
    print("matches=%d (read-only, nothing created)" % len(matches))


if __name__ == "__main__": main()
