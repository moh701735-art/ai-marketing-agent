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


def discriminate(items):
    """items: [(has_addon: bool, data)] ← أسطر: حقول قيمها منفصلة تماماً بين مجموعة الإضافات والنظيفة (تفرّق بدقة)، ثم حقول مختلفة جزئياً."""
    fl = [(a, flatten(d)) for a, d in items]; paths = sorted({p for _, f in fl for p in f})
    def vals(flag, p): return {json.dumps(f.get(p, "<missing>"), ensure_ascii=False, sort_keys=True) for a, f in fl if a == flag}
    sep, part = [], []
    for p in paths:
        va, vc = vals(True, p), vals(False, p)
        if not va or not vc or va == vc: continue
        (sep if not (va & vc) and (len(va) == 1 or len(vc) == 1) else part).append((p, va, vc))
    sh = lambda vs: " / ".join(show(json.loads(v)) if v != '"<missing>"' else "—" for v in sorted(vs))[:90]
    out = ["== حقول تفرّق بدقة (قيمة ثابتة بمجموعة ومنفصلة عن الأخرى) (%d)" % len(sep)] + ["  * %s : إضافات=[%s]  نظيف=[%s]" % (p, sh(a), sh(c)) for p, a, c in sep[:40]]
    out += ["== حقول مختلفة جزئياً (%d)" % len(part)] + ["  ~ %s : إضافات=[%s]  نظيف=[%s]" % (p, sh(a), sh(c)) for p, a, c in part[:25]]
    cand = sorted(p for p in paths if CAND.search(p.rsplit(".", 1)[-1]))
    return out + ["== حقول اسمها يدل على إضافات (%d)" % len(cand)] + ["  ? " + p for p in cand[:30]]


def matrix(datas):
    """بدون معرفة أي كود فيه إضافات: لكل حقل يتغير بين الأكواد يطبع قيمته لكل كود (1..n)."""
    fl = [flatten(d) for d in datas]; paths = sorted({p for f in fl for p in f}); out = []
    for p in paths:
        vs = [json.dumps(f.get(p, "<missing>"), ensure_ascii=False, sort_keys=True) for f in fl]
        if len(set(vs)) > 1 and len(set(vs)) < len(vs) or (len(set(vs)) > 1 and CAND.search(p.rsplit(".", 1)[-1])):
            out.append("  %s : %s" % (p, " | ".join("%d=%s" % (i + 1, "—" if v == '"<missing>"' else show(json.loads(v))) for i, v in enumerate(vs))))
    return ["== حقول تتغير بين الأكواد (قيمة كل كود) (%d)" % len(out)] + out[:60] + ["== كل الحقول موجودة بالكود 1 (للاطلاع): %d حقل" % len(fl[0])] + ["  %s = %s" % (p, show(v)) for p, v in sorted(fl[0].items())[:50]]


def guard(calls):
    for c in calls:
        if c["op"] not in ALLOWED: sys.exit("refused: " + c["op"])
    return calls


def manual():
    slug = input("slug العميل (مثل mohm): ").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", slug): sys.exit("slug غير صالح")
    def ask(label):
        for _ in range(30):
            c = re.sub(r"\s+", "", getpass.getpass(label + " (مخفي، الصق واضغط Enter): "))
            if not c: continue   # سطر فاضي من اللصق: تجاهله
            if re.fullmatch(r"[A-Za-z0-9+/=_\-#.]{12,300}", c): return c
            bad = sorted({ch for ch in c if not re.match(r"[A-Za-z0-9+/=_\-#.]", ch)})
            print("  ما انقبل: الطول %d (المطلوب 12-300)، حروف غير مسموحة: %s" % (len(c), " ".join(repr(ch) for ch in bad[:6]) or "لا"))
        sys.exit("توقفت")
    try: n = int(input("كم كود عندك (2-8)؟ ").strip())
    except ValueError: sys.exit("رقم غير صالح")
    if not 2 <= n <= 8: sys.exit("العدد بين 2 و8")
    pat = input("إذا تعرف حالة كل كود اكتب y (عليه إضافات) / n (نظيف) بالترتيب مثل yynn. إذا ما تعرف اضغط Enter فقط: ").strip().lower()
    if pat and (not re.fullmatch("[yn]{%d}" % n, pat) or "y" not in pat or "n" not in pat): sys.exit("لازم %d حروف y/n فيها y و n، أو Enter فقط" % n)
    codes = [(ask("الكود %d" % (i + 1)), (pat[i] == "y") if pat else None) for i in range(n)]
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
    got, dead = {}, set()
    for a in accts:
        todo = [i for i in range(len(codes)) if i not in got and i not in dead]
        if not todo: break
        rs = run(ctx[0], [{"op": "tiktok.read_video_info", "acct": a, "params": {"auth_code": codes[i][0]}} for i in todo])
        for i, r in zip(todo, rs):
            if r.get("ok"): got[i] = r.get("data")
            elif "40110" in json.dumps(r.get("error") or "") or "expired" in json.dumps(r.get("error") or ""): dead.add(i)
        print("ACCOUNT %s | نجح %d/%d | منتهي %s" % (a, len(got), len(codes), sorted(i + 1 for i in dead) or "—"))
    if dead: print("تنبيه: الأكواد المنتهية %s (ولّد جديدة وشغّل فوراً)" % sorted(i + 1 for i in dead))
    if not pat:
        if len(got) < 2: sys.exit("نجح أقل من كودين، ما أقدر أقارن")
        print("\n".join(matrix([got[i] for i in sorted(got)]))); return 0
    items = [(codes[i][1], got[i]) for i in sorted(got)]
    if not any(a for a, _ in items) or all(a for a, _ in items): sys.exit("ما نجح قراءة كود بإضافات وكود نظيف معاً، ما أقدر أقارن")
    print("\n".join(discriminate(items)))
    return 0



SIG = re.compile(r"anchor|item_type|status|add[_-]?on|interact|sticker|poll|card|cta", re.I)


def summary(n, data):
    """سطر مختصر لكل كود: الحقول ذات الدلالة فقط (بلا روابط/معرفات)."""
    f = flatten(data); keep = {k: v for k, v in f.items() if SIG.search(k.rsplit(".", 1)[-1]) or "anchor_list" in k}
    return "  كود %d: %s" % (n, "; ".join("%s=%s" % (k.replace("data.", "").replace("item_info.", ""), show(v)) for k, v in sorted(keep.items())[:14]) or "—")


def auto():
    """بدون أسئلة: يأخذ آخر رفعة تيك توك فاشلة بخطأ الإضافات من web.actions ويقرأ أكوادها (قراءة فقط)."""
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
    row = psql("select row_to_json(t) from (select tenant_id, ad_account, left(message,200) message, params->'spark_codes' codes, params->>'objective' obj, created_at::text at from web.actions "
               "where kind='tiktok_launch' and status='failed' and jsonb_typeof(params->'spark_codes')='array' order by (message ilike '%interactive%' or message ilike '%add-on%') desc, created_at desc limit 1) t")
    if not row: sys.exit("ما لقيت رفعة تيك توك فاشلة بالقاعدة")
    a = json.loads(row[0]); codes = [c for c in a["codes"] if isinstance(c, str)][:8]
    print("آخر رفعة فاشلة: %s | هدف=%s | أكواد=%d\nالرسالة: %s" % (a["at"], a["obj"], len(codes), a["message"].replace("\n", " ")))
    ctx = psql("select ctx from api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'],100) where tenant_id='%s'" % re.sub(r"[^0-9a-f-]", "", a["tenant_id"]))
    if not ctx: sys.exit("سياق العميل غير موجود")
    got, dead = {}, set()
    for acct in [str(a["ad_account"])] + [x.strip() for x in psql("select external_id from api.list_ad_accounts('%s') where platform::text='tiktok' and enabled order by external_id" % ctx[0]) if x.strip() and x.strip() != str(a["ad_account"])]:
        todo = [i for i in range(len(codes)) if i not in got and i not in dead]
        if not todo: break
        for i, r in zip(todo, run(ctx[0], [{"op": "tiktok.read_video_info", "acct": acct, "params": {"auth_code": codes[i]}} for i in todo])):
            if r.get("ok"): got[i] = r.get("data")
            elif "40110" in json.dumps(r.get("error") or "") or "expired" in json.dumps(r.get("error") or ""): dead.add(i)
    print("انقرأ %d/%d | منتهي: %s" % (len(got), len(codes), sorted(i + 1 for i in dead) or "—"))
    for i in sorted(got): print(summary(i + 1, got[i]))
    if len(got) >= 2: print("\n".join(matrix([got[i] for i in sorted(got)])[:70]))
    return 0


def main():
    return manual() if "--manual" in sys.argv else auto()


if __name__ == "__main__":
    main()
