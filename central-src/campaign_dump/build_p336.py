import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "tt_campaign_dump.py"), encoding="utf-8").read()
T = r'''import os, sys
BASE = os.environ.get('P336_BASE', '/opt/central/')
TOOL = @@TOOL@@
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.isdir(BASE + 'ops'): fail('no ops/ dir under ' + BASE)
try: compile(TOOL, 'tt-campaign-dump.py', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
tp = BASE + 'ops/tt-campaign-dump.py'
if os.path.exists(tp) and open(tp, encoding='utf-8').read() == TOOL: print('APPLY336_OK changed=0 (already applied)'); sys.exit(0)
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY336_OK ops/tt-campaign-dump.py written (read-only tool; nothing started, no DB/Broker/Caddy change)')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p336-tt-campaign-dump.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
HEXNAME = "بيكسل نون".encode("utf-8").hex()
RUN = "cd /opt/central && SA_SLUG=mohm SA_NAME_HEX=%s python3 ops/tt-campaign-dump.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'" % HEXNAME
open(os.path.join(H, "..", "..", "out", "p336s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && %s\n" % (b, RUN))
open(os.path.join(H, "..", "..", "out", "p336r.txt"), "w").write(RUN + "\n")
print(len(body))
