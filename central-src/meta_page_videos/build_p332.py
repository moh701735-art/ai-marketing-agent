import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P332_BASE', '/opt/central/')
CT = BASE + 'broker/app/catalog.py'
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(CT): die(CT + ' not found')
s = open(CT, encoding='utf-8').read()
if 'p332' in s: print('APPLY332_OK changed=0 (already applied)'); sys.exit(0)
n = len(re.findall(r'Op\(\s*"meta\.list_page_videos"\s*,\s*"meta"\s*,\s*"GET"', s))
if n != 1: die('meta.list_page_videos GET op count=%d (expected 1); lines: %s' % (n, ' | '.join(ascii(l.strip()[:200]) for l in s.split('\n') if 'list_page_videos' in l)[:500]))
if 'INTERNAL_OPS' not in s or not re.search(r'^OPS\s*(:[^=]*)?=', s, re.M): die('OPS / INTERNAL_OPS definitions not found')
BLOCK = """

# p332: meta.list_page_videos (read-only GET) is callable from outside (it was INTERNAL_OPS only => "operation not in allowlist" for the site button "show page videos"). The op itself is unchanged; any other internal op stays internal.
def _p332_register():
    o = INTERNAL_OPS.get("meta.list_page_videos")
    if o is None or getattr(o, "write", True) or getattr(o, "method", "") != "GET" or getattr(o, "platform", "") != "meta": return
    OPS["meta.list_page_videos"] = o
try: _p332_register()
except Exception: pass
"""
new = s.rstrip('\n') + '\n' + BLOCK
try: compile(new, 'catalog.py', 'exec')
except SyntaxError as e: die('syntax %s' % e)
shutil.copy(CT, CT + '.pre332'); open(CT, 'w', encoding='utf-8').write(new)
print('APPLY332_OK catalog: meta.list_page_videos (read-only) is now allowed for external calls; Broker rebuild needed')
'''
open(os.path.join(H, "..", "ops", "p332-meta-page-videos-external.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
VERIFY = "docker exec central-stg-broker python -c \\\"from app import catalog as c; o=c.OPS.get('meta.list_page_videos'); print('p332 verify: external=%s write=%s method=%s posts_still_internal=%s' % (bool(o), getattr(o,'write',None), getattr(o,'method',None), 'meta.list_page_posts' not in c.OPS))\\\""
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: catalog p332=$(grep -c p332 broker/app/catalog.py) (expect 2)\" && %s\n" % (b, VERIFY)
open(os.path.join(H, "..", "..", "out", "p332s.txt"), "w").write(line)
print(len(line))
