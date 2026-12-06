import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P333_BASE', '/opt/central/')
CT = BASE + 'broker/app/catalog.py'
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(CT): die(CT + ' not found')
s = open(CT, encoding='utf-8').read()
if 'p333' in s: print('APPLY333_OK changed=0 (already applied)'); sys.exit(0)
n = len(re.findall(r'Op\(\s*"meta\.list_page_posts"\s*,\s*"meta"\s*,\s*"GET"', s))
if n != 1: die('meta.list_page_posts GET op count=%d (expected 1); lines: %s' % (n, ' | '.join(ascii(l.strip()[:200]) for l in s.split('\n') if 'list_page_posts' in l)[:500]))
if 'INTERNAL_OPS' not in s or not re.search(r'^OPS\s*(:[^=]*)?=', s, re.M): die('OPS / INTERNAL_OPS definitions not found')
BLOCK = """

# p333: meta.list_page_posts (read-only GET published_posts) is callable from outside (INTERNAL_OPS only) so the site can list page posts with video/reels. Op unchanged; any other internal op stays internal.
def _p333_register():
    o = INTERNAL_OPS.get("meta.list_page_posts")
    if o is None or getattr(o, "write", True) or getattr(o, "method", "") != "GET" or getattr(o, "platform", "") != "meta": return
    OPS["meta.list_page_posts"] = o
try: _p333_register()
except Exception: pass
"""
new = s.rstrip('\n') + '\n' + BLOCK
try: compile(new, 'catalog.py', 'exec')
except SyntaxError as e: die('syntax %s' % e)
shutil.copy(CT, CT + '.pre333'); open(CT, 'w', encoding='utf-8').write(new)
print('APPLY333_OK catalog: meta.list_page_posts (read-only) is now allowed for external calls; Broker rebuild needed')
'''
open(os.path.join(H, "..", "ops", "p333-meta-page-posts-external.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
VERIFY = "docker exec central-stg-broker python -c \"from app import catalog as c; o=c.OPS.get('meta.list_page_posts'); print('p333 verify: external=%s write=%s method=%s videos_still_external=%s' % (bool(o), getattr(o,'write',None), getattr(o,'method',None), 'meta.list_page_videos' in c.OPS))\""
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: catalog p333=$(grep -c p333 broker/app/catalog.py) (expect 3)\" && %s\n" % (b, VERIFY)
open(os.path.join(H, "..", "..", "out", "p333s.txt"), "w").write(line)
print(len(line))
