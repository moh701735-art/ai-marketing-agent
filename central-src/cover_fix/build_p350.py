import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P350_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p350' in s: print('APPLY350_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
r = re.compile(r'(?m)^([ \t]*)sg, fsg = await self\.call\(step\("cover_suggest"\), "tiktok\.suggest_cover", (\{[^\n]*\}\))[ \t]*$')
m = list(r.finditer(s))
if len(m) != 1: fail('cover_suggest anchor count=%d' % len(m))
new = s[:m[0].start()] + m[0].group(1) + 'sg, fsg = await step("cover_suggest", "tiktok.suggest_cover", ' + m[0].group(2) + '   # p350: كان self.call(step("cover_suggest"), ...) يرمي TypeError كلما ما رجع غلاف الفيديو' + s[m[0].end():]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre350'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY350_OK video prepare: cover suggestion call fixed (was raising TypeError when the video had no cover url)')
'''
open(os.path.join(H, "..", "ops", "p350-tt-cover-suggest-call.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p350s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup bash deploy/update.sh >/tmp/u.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_upload\n" % b)
print(len(T))
