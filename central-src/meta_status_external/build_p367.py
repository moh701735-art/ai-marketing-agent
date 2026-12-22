import os
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P367_BASE', '/opt/central/')
CT = BASE + 'broker/app/catalog.py'
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(CT): die(CT + ' not found')
s = open(CT, encoding='utf-8').read()
if 'p367' in s: print('APPLY367_OK changed=0 (already applied)'); sys.exit(0)
for nm, mth in (("meta.set_status", "POST"), ("meta.get_object", "GET")):
    n = len(re.findall(r'Op\(\s*"%s"\s*,\s*"meta"\s*,\s*"%s"' % (re.escape(nm), mth), s))
    if n != 1: die('%s %s op count=%d (expected 1)' % (nm, mth, n))
if 'INTERNAL_OPS' not in s or not re.search(r'^OPS\s*(:[^=]*)?=', s, re.M): die('OPS / INTERNAL_OPS definitions not found')
BLOCK = """

# p367: meta.get_object (read-only GET) and meta.set_status (PAUSED/ACTIVE only) are callable from outside (they were INTERNAL_OPS only => unknown_op for the site pause/resume button and the spend guard). Ops unchanged; each is registered only if it still has the exact safe shape; any other internal op stays internal.
def _p367_register():
    g = INTERNAL_OPS.get("meta.get_object")
    if g is not None and getattr(g, "platform", "") == "meta" and getattr(g, "method", "") == "GET" and not getattr(g, "write", True): OPS["meta.get_object"] = g
    o = INTERNAL_OPS.get("meta.set_status")
    if o is None or getattr(o, "platform", "") != "meta" or getattr(o, "method", "") != "POST" or not getattr(o, "write", False): return
    ps = getattr(o, "params", {}) or {}
    st = ps.get("status")
    if set(ps) != {"oid", "status"} or getattr(ps.get("oid"), "kind", "") != "id" or getattr(st, "kind", "") != "enum" or not set(getattr(st, "values", ()) or ()) <= {"ACTIVE", "PAUSED"} or not getattr(st, "values", ()): return
    OPS["meta.set_status"] = o
try: _p367_register()
except Exception: pass
"""
new = s.rstrip('\n') + '\n' + BLOCK
try: compile(new, 'catalog.py', 'exec')
except SyntaxError as e: die('syntax %s' % e)
shutil.copy(CT, CT + '.pre367'); open(CT, 'w', encoding='utf-8').write(new)
print('APPLY367_OK catalog: meta.get_object (read) + meta.set_status (PAUSED/ACTIVE) are now allowed for external calls; Broker rebuild needed')
'''
open(os.path.join(H, "..", "ops", "p367-meta-status-external.py.txt"), "w", encoding="utf-8").write(T)
print(len(T))
