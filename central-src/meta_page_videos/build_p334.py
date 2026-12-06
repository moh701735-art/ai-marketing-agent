import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "meta_page_raw.py"), encoding="utf-8").read()
T = r'''import os, sys, shutil
BASE = os.environ.get('P334_BASE', '/opt/central/')
TOOL = @@TOOL@@
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
cp = BASE + 'broker/app/catalog.py'
if not os.path.exists(cp): fail(cp + ' not found')
ct = open(cp, encoding='utf-8').read()
if 'p333' not in ct or 'p332' not in ct: fail('catalog lacks p332/p333 (meta.list_page_videos/posts not external yet)')
try: compile(TOOL, 'meta-page-raw.py', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
tp = BASE + 'ops/meta-page-raw.py'
os.makedirs(BASE + 'ops', exist_ok=True)
if os.path.exists(tp):
    cur = open(tp, encoding='utf-8').read()
    if cur == TOOL: print('APPLY334_OK changed=0 (already applied)'); sys.exit(0)
    shutil.copy(tp, tp + '.pre334')
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY334_OK ops/meta-page-raw.py installed (read-only); no restart needed')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p334-meta-page-raw-tool.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p334s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && grep -c 'OPS = ' ops/meta-page-raw.py\n" % b)
open(os.path.join(H, "..", "..", "out", "p334r.txt"), "w").write("cd /opt/central && SA_SLUG=mohm SA_PAGE=136965426169925 python3 ops/meta-page-raw.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'\n")
print(len(body))
