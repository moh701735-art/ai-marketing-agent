#!/usr/bin/env python3
"""قراءة فقط (بدون شبكة): يطبع من كتالوج الـBroker الحي مواصفات عمليات القراءة/الإيقاف لفيسبوك وسناب (المعاملات، النوع، الإلزامي، القيم المسموحة، المسار) حتى نبني حارس الصرف على أسماء حقيقية.
لا يطبع توكنات ولا يداند أي منصة: يشغّل صورة الـBroker بلا شبكة (--network none) ويقرأ catalog.OPS فقط.   من /opt/central:  python3 ops/ads-catalog-dump.py"""
import json, os, re, subprocess, sys
IMG = os.environ.get("BROKER_IMAGE", "central-broker:prod")
WANT = ("meta.read_insights", "meta.get_object", "meta.set_status", "meta.read_campaigns", "snapchat.stats", "snapchat.campaigns", "snapchat.account_stats", "tiktok.set_campaign_status")
PY = r'''
import json, sys, re
for root in ("/app", "/srv", "/opt", "/"): sys.path.insert(0, root)
try: from app import catalog
except Exception:
    try: from broker.app import catalog
    except Exception as e:
        print(json.dumps({"error": "catalog import failed: %s" % type(e).__name__})); sys.exit(0)
WANT = __WANT__
def spec(v):
    d = {}
    for a in ("kind", "required", "lo", "hi", "choices", "values", "enum", "max_len", "pattern"):
        x = getattr(v, a, None)
        if x not in (None, False, ()): d[a] = (sorted(x) if isinstance(x, (set, frozenset)) else list(x) if isinstance(x, (tuple, list)) else x)
    return d or {"repr": repr(v)[:120]}
out = {"ops": {}, "snap_ops": [], "meta_ops": []}
for n, o in sorted(catalog.OPS.items()):
    if n.startswith("snapchat."): out["snap_ops"].append(n)
    if n.startswith("meta."): out["meta_ops"].append(n)
    if n in WANT:
        out["ops"][n] = {"write": bool(getattr(o, "write", False)), "method": getattr(o, "method", None), "path": getattr(o, "path", None), "needs_account": getattr(o, "needs_account", None),
                         "defaults": {k: str(v)[:60] for k, v in (getattr(o, "defaults", {}) or {}).items()}, "params": {k: spec(v) for k, v in (getattr(o, "params", {}) or {}).items()}}
print(json.dumps(out, ensure_ascii=False, default=str))
'''.replace("__WANT__", repr(list(WANT)))


def fold(s): return re.sub(r"[^ -~]", "?", str(s))


def render(d):
    """أسطر ASCII: عملة بسطر ثم معاملاتها بأسطر (حتى لا تقصّها شاشة ضيقة)."""
    if not isinstance(d, dict) or d.get("error"): return ["ERROR " + fold((d or {}).get("error", "no data"))]
    L = ["snapchat ops: " + ", ".join(d.get("snap_ops") or []), "meta ops: " + ", ".join(d.get("meta_ops") or [])]
    for n in WANT:
        o = (d.get("ops") or {}).get(n)
        if not o: L.append("OP %s : NOT IN CATALOG" % n); continue
        L.append("OP %s write=%s %s %s needs_account=%s" % (n, o.get("write"), o.get("method"), o.get("path"), o.get("needs_account")))
        if o.get("defaults"): L.append("   defaults: " + fold(json.dumps(o["defaults"], ensure_ascii=False))[:300])
        for k, v in (o.get("params") or {}).items(): L.append("   P %s = %s" % (fold(k), fold(json.dumps(v, ensure_ascii=False))[:240]))
    return L


def main():
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "python", IMG, "-c", PY], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit("introspection failed: " + (r.stderr or r.stdout)[-300:])
    try: d = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: sys.exit("bad output")
    print("\n".join(render(d)))


if __name__ == "__main__": main()
