#!/usr/bin/env python3
"""قراءة فقط: أي حقل برد tiktok.read_video_info يفرّق بين كود Spark «عليه إضافات تفاعلية» وكود نظيف؟
  python3 ops/addon-probe.py   (يسأل: slug العميل، ثم كود فيه إضافات، ثم كود نظيف؛ الأكواد بإدخال مخفي ولا تُطبع)
ما يكتب ولا يغيّر شي: العملية المسموحة فقط tiktok.read_video_info (حارس بالكود). يطبع مسارات الحقول المختلفة بين الكودين + حقول اسمها يدل على إضافات؛ القيم الطويلة/الروابط تُخفى."""
import getpass, json, os, re, subprocess, sys

ALLOWED = {"tiktok.read_video_info"}
CAND = re.compile(r"add[\s_-]*on|interact|sticker|poll|cta|card|widget|plugin|extension|anchor|component", re.I)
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


def flatten(o, pre="", out=None, depth=0):
    """يفرد الرد إلى {مسار: قيمة}؛ القوائم أول 20 عنصر."""
    out = {} if out is None else out
    if depth > 8 or len(out) > 400: return out
    if isinstance(o, dict):
        for k, v in o.items(): flatten(v, pre + ("." if pre else "") + str(k), out, depth + 1)
    elif isinstance(o, list):
        if not o: out[pre] = []
        for i, v in enumerate(o[:20]): flatten(v, "%s[%d]" % (pre, i), out, depth + 1)
    else: out[pre] = o
    return out


def show(v):
    """قيمة آمنة للطباعة: الروابط والنصوص الطويلة/الشبيهة بالتوكن تُخفى."""
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    if isinstance(v, str) and (re.search(r"https?://|[A-Za-z0-9+/=_-]{32,}", v) or len(v) > 60): return "<%d chars>" % len(v)
    return s[:60]


def report(bad, good):
    """يقارن ردّ كود فيه إضافات (bad) بردّ كود نظيف (good) ← أسطر نصية."""
    fb, fg = flatten(bad), flatten(good); lines = []
    only_b = sorted(set(fb) - set(fg)); only_g = sorted(set(fg) - set(fb))
    diff = sorted(p for p in set(fb) & set(fg) if fb[p] != fg[p])
    lines.append("== حقول موجودة فقط بكود الإضافات (%d)" % len(only_b)); lines += ["  + %s = %s" % (p, show(fb[p])) for p in only_b[:40]]
    lines.append("== حقول موجودة فقط بالكود النظيف (%d)" % len(only_g)); lines += ["  - %s = %s" % (p, show(fg[p])) for p in only_g[:40]]
    lines.append("== حقول قيمتها مختلفة (%d)" % len(diff)); lines += ["  ~ %s : %s  |  %s" % (p, show(fb[p]), show(fg[p])) for p in diff[:40]]
    cand = sorted(p for p in set(fb) | set(fg) if CAND.search(p.rsplit(".", 1)[-1]))
    lines.append("== حقول اسمها يدل على إضافات (%d)" % len(cand)); lines += ["  ? %s : %s  |  %s" % (p, show(fb.get(p, "—")), show(fg.get(p, "—"))) for p in cand[:40]]
    return lines


def guard(calls):
    for c in calls:
        if c["op"] not in ALLOWED: sys.exit("refused: " + c["op"])
    return calls


def main():
    slug = input("slug العميل (مثل mohm): ").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", slug): sys.exit("slug غير صالح")
    def ask(label):
        for _ in range(3):
            c = re.sub(r"\s+", "", getpass.getpass(label + " (مخفي، الصق واضغط Enter): "))
            bad = sorted({ch for ch in c if not re.match(r"[A-Za-z0-9+/=_\-#.]", ch)})
            if re.fullmatch(r"[A-Za-z0-9+/=_\-#.]{12,300}", c): return c
            print("  ما انقبل: الطول %d (المطلوب 12-300)، حروف غير مسموحة: %s" % (len(c), " ".join(repr(ch) for ch in bad[:6]) or "لا"))
        sys.exit("توقفت بعد 3 محاولات")
    code_bad = ask("كود Spark الذي عليه إضافات تفاعلية"); code_good = ask("كود Spark نظيف من نفس الحساب")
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
    accts = [l.strip() for l in psql("select external_id from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled order by external_id" % ctx[0]) if l.strip()]
    shown = False
    for a in accts:
        rb, rg = run(ctx[0], [{"op": "tiktok.read_video_info", "acct": a, "params": {"auth_code": code_bad}}, {"op": "tiktok.read_video_info", "acct": a, "params": {"auth_code": code_good}}])
        print("ACCOUNT %s | addon-code ok=%s | clean-code ok=%s" % (a, rb.get("ok"), rg.get("ok")))
        if rb.get("ok") and rg.get("ok"):
            print("\n".join(report(rb.get("data"), rg.get("data")))); return 0
        for nm, r in (("addon", rb), ("clean", rg)):
            if not r.get("ok"): print("  %s error: %s" % (nm, json.dumps(r.get("error"), ensure_ascii=False)[:160]))
        if rg.get("ok") and not shown:
            shown = True; print("== شكل رد الكود النظيف:"); print("\n".join("  %s = %s" % (k, show(v)) for k, v in sorted(flatten(rg.get("data")).items())[:60]))
        exp = [nm for nm, r in (("الإضافات", rb), ("النظيف", rg)) if "40110" in json.dumps(r.get("error") or "") or "expired" in json.dumps(r.get("error") or "")]
        if exp: sys.exit("الكود (%s) منتهي الصلاحية. ولّد كود Spark جديد من تيك توك وشغّل الأداة فوراً." % " + ".join(exp))
    sys.exit("ما قدرت أقرأ الكودين من أي حساب")


if __name__ == "__main__":
    main()
