import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "tt_pixels_check.py"), encoding="utf-8").read()
T = r'''import os, sys, shutil
BASE = os.environ.get('P331B_BASE', '/opt/central/')
TOOL = @@TOOL@@
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
ct = open(BASE + 'broker/app/catalog.py', encoding='utf-8').read()
if 'tiktok.read_pixels' not in ct: fail('catalog has no tiktok.read_pixels (apply p331 first)')
tp = BASE + 'ops/tt-pixels-check.py'
if not os.path.exists(tp): fail('missing ops/tt-pixels-check.py (apply p331 first)')
cur = open(tp, encoding='utf-8').read()
if cur == TOOL: print('APPLY331B_OK changed=0 (already applied)'); sys.exit(0)
if 'page_size' not in cur or 'tiktok.read_pixels' not in cur: fail('ops/tt-pixels-check.py is not the p331 tool (unexpected content)')
try: compile(TOOL, 'tt-pixels-check.py', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(tp, tp + '.pre331b')
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY331B_OK ops/tt-pixels-check.py v2 (page_size 20, pagination, grouped output); no Broker rebuild needed')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p331b-tt-pixels-tool.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p331bs.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && grep -c 'PS = 20' ops/tt-pixels-check.py\n" % b)
open(os.path.join(H, "..", "..", "out", "p331br.txt"), "w").write("cd /opt/central && SA_SLUG=mohm python3 ops/tt-pixels-check.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'\n")
print(len(body))
