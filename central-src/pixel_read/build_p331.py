import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "tt_pixels_check.py"), encoding="utf-8").read()
T = r'''import os, re, sys, shutil
BASE = os.environ.get('P331_BASE', '/opt/central/')
CT = 'broker/app/catalog.py'
TOOL = @@TOOL@@
OPLINE = 'Op("tiktok.read_pixels", "tiktok", "GET", "/pixel/list/", bearer=False, advertiser_param="advertiser_id", params={"page": P("int", lo=1, hi=100), "page_size": P("int", lo=1, hi=100)}),  # p331 read-only'
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(BASE + 'ops/tt-accounts-check.py'): fail('missing ops/tt-accounts-check.py (apply p203b first)')
ct = open(BASE + CT, encoding='utf-8').read()
tp = BASE + 'ops/tt-pixels-check.py'
if 'tiktok.read_pixels' in ct:
    if os.path.exists(tp) and open(tp, encoding='utf-8').read() == TOOL: print('APPLY331_OK changed=0 (already applied)'); sys.exit(0)
    fail('catalog already has tiktok.read_pixels but the tool file differs')
pat = re.compile(r'^([ \t]*)(Op\("tiktok\.read_campaigns")', re.M)
n = len(pat.findall(ct))
if n != 1:
    ex = ' | '.join([repr(l.strip()[:150]) for l in ct.split('\n') if 'tiktok.read_campaigns' in l][:3]) or 'none'
    fail('read_campaigns anchor count=%d: %s' % (n, ex))
new = pat.sub(lambda m: m.group(1) + OPLINE + '\n' + m.group(1) + m.group(2), ct, count=1)
for name, src in ((CT, new), ('tt-pixels-check.py', TOOL)):
    try: compile(src, name, 'exec')
    except SyntaxError as e: fail('syntax %s %s' % (name, e))
shutil.copy(BASE + CT, BASE + CT + '.pre331')
open(BASE + CT, 'w', encoding='utf-8').write(new)
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY331_OK catalog: read-only op tiktok.read_pixels (GET /pixel/list/) + ops/tt-pixels-check.py; Broker rebuild needed')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p331-tt-read-pixels.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: catalog p331=$(grep -c 'p331 read-only' broker/app/catalog.py) (expect 1) tool=$(test -x ops/tt-pixels-check.py && echo yes)\"\n" % b
open(os.path.join(H, "..", "..", "out", "p331s.txt"), "w").write(line)
open(os.path.join(H, "..", "..", "out", "p331r.txt"), "w").write("cd /opt/central && SA_SLUG=mohm python3 ops/tt-pixels-check.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'\n")
print(len(line))
