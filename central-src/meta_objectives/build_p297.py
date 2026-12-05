import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(H, "p297_replacements.json"), encoding="utf-8"))
T = r'''import json, os, re, shutil, sys
BASE = os.environ.get('P297_BASE', '/opt/central/')
MF = BASE + 'broker/app/metaflow.py'
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(MF): die(MF + ' not found')
s = open(MF, encoding='utf-8').read()
if '# p297' in s: print('APPLY297_OK changed=0 (already applied)'); sys.exit(0)
R = json.loads(@@R@@)
i = [m.start() for m in re.finditer(r'(?m)^async def launch_objective\(', s)]
if len(i) != 1: die('launch_objective count=%d (expected 1; p286 not applied?)' % len(i))
a = i[0]; m = re.search(r'(?m)^(?:async )?def _partial\(', s[a:]); z = a + (m.start() if m else len(s) - a)
body = s[a:z]
for old, new in R:
    if body.count(old) != 1: die('anchor count=%d (expected 1): %s | lines: %s' % (body.count(old), ascii(old[:90]), ' | '.join(ascii(l.strip()[:200]) for l in body.split('\n') if '_call(' in l or '_fail(' in l or 'resolve_post(' in l)[:900]))
    body = body.replace(old, new)
out = s[:a] + body + s[z:]
out = out.rstrip('\n') + '\n# p297: launch_objective now uses the LIVE signatures _call(svc, ctx, op, acct, prm, key, stage, made), _fail(stage, msg, made, cls), resolve_post(svc, ctx, url, made, stage, page_name)\n'
try: compile(out, 'metaflow.py', 'exec')
except SyntaxError as e: die('syntax %s' % e)
shutil.copy(MF, MF + '.pre297'); open(MF, 'w', encoding='utf-8').write(out)
print('APPLY297_OK launch_objective fixed to the live helper signatures (%d call sites); Broker rebuild needed' % len(R))
'''.replace('@@R@@', repr(json.dumps(R, ensure_ascii=False)))
open(os.path.join(H, "..", "ops", "p297-meta-objectives-live-sigs.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: metaflow p297=$(grep -c p297 broker/app/metaflow.py) (expect 1)\"\n" % b
open(os.path.join(H, "..", "..", "out", "p297s.txt"), "w").write(line)
print(len(line))
