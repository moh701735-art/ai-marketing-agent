import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P351_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p351' in s: print('APPLY351_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
r = re.compile(r'(?m)^([ \t]*[^\n#]*?)await self\.call\(step\("([a-z_0-9]+)"\), ')
m = list(r.finditer(s))
if not m: print('APPLY351_OK changed=0 (no legacy self.call(step("..."), ...) pattern found; nothing to fix)'); sys.exit(0)
if len(m) > 8: fail('unexpected count=%d (expected 1..8): %s' % (len(m), ' | '.join(ascii(s[x.start():x.end() + 40]) for x in m[:4])))
out, pos = [], 0
for i, x in enumerate(m):
    out.append(s[pos:x.start()]); out.append(x.group(1) + 'await step("' + x.group(2) + '", '); pos = x.end()
out.append(s[pos:])
new = ''.join(out)
first = new.find('await step("', m[0].start())
ln_end = new.find('\n', first)
new = new[:ln_end] + '   # p351: كان استدعاء step عبر self.call يرمي TypeError' + new[ln_end:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre351'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY351_OK video prepare: %d legacy self.call(step(...)) call(s) fixed' % len(m))
'''
open(os.path.join(H, "..", "ops", "p351-tt-legacy-step-calls.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p351s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup bash deploy/update.sh >/tmp/u.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_upload\n" % b)
print(len(T))
