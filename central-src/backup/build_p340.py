import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "backup_inventory.py"), encoding="utf-8").read()
T = r'''import os, sys
BASE = os.environ.get('P340_BASE', '/opt/central/')
TOOL = @@TOOL@@
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.isdir(BASE + 'ops'): fail('no ops/ dir under ' + BASE)
try: compile(TOOL, 'backup-inventory.py', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
tp = BASE + 'ops/backup-inventory.py'
if os.path.exists(tp) and open(tp, encoding='utf-8').read() == TOOL: print('APPLY340_OK changed=0 (already applied)'); sys.exit(0)
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY340_OK ops/backup-inventory.py written (read-only tool; nothing started, no DB/Broker/Caddy change)')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p340-backup-inventory.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
RUN = "cd /opt/central && python3 ops/backup-inventory.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'"
open(os.path.join(H, "..", "..", "out", "p340s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && %s\n" % (b, RUN))
open(os.path.join(H, "..", "..", "out", "p340r.txt"), "w").write(RUN + "\n")
print(len(body))
