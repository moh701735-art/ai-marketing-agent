#!/usr/bin/env python3
"""قراءة فقط (بدون شبكة، --network none): يطبع من صورة الـBroker الحية كيف ينشئ tiktok.launch_spark إعلان كل كود (أسطر الكود حول create_ad) + مواصفات tiktok.create_ad. للتأكد قبل بناء «تخطّي الكود المرفوض». من /opt/central:  python3 ops/addon-introspect.py"""
import json, os, re, subprocess, sys
IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
PY = r'''
import json, os, re, sys
for root in ("/app", "/srv", "/opt", "/"): sys.path.insert(0, root)
out = {"spec": {}, "src": []}
try:
    from app import catalog
    o = catalog.OPS.get("tiktok.create_ad")
    if o:
        out["spec"] = {"write": bool(getattr(o, "write", False)), "path": getattr(o, "path", None), "defaults": {k: str(v)[:60] for k, v in (getattr(o, "defaults", {}) or {}).items()}, "params": sorted((getattr(o, "params", {}) or {}).keys())}
except Exception as e: out["spec_error"] = type(e).__name__
hits = []
for root in ("/app", "/srv", "/opt", "/code", "/usr/src", "/home", "/broker", "/workspace"):
    for base, _, files in os.walk(root):
        if "site-packages" in base or "/proc" in base: continue
        for f in files:
            if f.endswith(".py") and not f.startswith("test_"):
                p = os.path.join(base, f)
                try: T = open(p, encoding="utf-8", errors="replace").read()
                except Exception: continue
                if "def _launch_spark" in T: hits.append((p, T.split("\n")))
out["files"] = [h[0] for h in hits]
for p, L in hits[:1]:
    st = next(i for i, l in enumerate(L) if "def _launch_spark" in l); en = min(len(L), st + 420)
    ap = [j for j in range(st, en) if "cre.append(x)" in L[j]]
    lo = max(st, (ap[0] if ap else st + 200) - 42); hi = min(en, (ap[0] if ap else st + 200) + 3)
    ex = [j for j in range(st, en) if "_p341_is_addon" in L[j] or "video_fallback" in L[j]]
    keep = list(range(lo, hi)) + [j for e in ex[:3] for j in range(e - 1, min(en, e + 8))]
    out["src"] = [p] + ["%d: %s" % (j + 1, L[j]) for j in sorted(set(keep))][:110]
print(json.dumps(out, ensure_ascii=True))
'''


def main():
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "python", IMG, "-c", PY], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("failed: " + (r.stderr or r.stdout)[-300:])
    d = json.loads(r.stdout.strip().splitlines()[-1])
    print("files:", d.get("files")); print("create_ad spec:", json.dumps(d.get("spec"), ensure_ascii=True)[:900], d.get("spec_error", ""))
    print("\n".join(re.sub(r"[^ -~]", "?", str(x))[:200] for x in d.get("src") or ["NO _launch_spark FOUND"]))


if __name__ == "__main__":
    main()
