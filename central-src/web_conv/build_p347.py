import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P347_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p347' in s: print('APPLY347_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p337' not in s: fail('p337 is not applied (apply p337 first)')
ra = re.compile(r'(?m)^([ \t]*)elif p\["objective"\] == "traffic":([ \t]*# p187[^\n]*)$')
rb = re.compile(r'"" if p\["objective"\] == "traffic" else \(str\(page\.get\("title"\)')
ma, mb = list(ra.finditer(s)), list(rb.finditer(s))
if len(ma) != 1: fail('pages-stage anchor count=%d' % len(ma))
if len(mb) != 1: fail('page_title anchor count=%d' % len(mb))
new = s[:ma[0].start()] + ma[0].group(1) + 'elif p["objective"] in ("traffic", "web"):  # p347: تحويلات الويب برابط/بكسل، بدون صفحة فورية' + ma[0].group(2) + s[ma[0].end():mb[0].start()] + '"" if p["objective"] in ("traffic", "web") else (str(page.get("title")' + s[mb[0].end():]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre347'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY347_OK web conversions objective skips the instant-pages stage (like traffic); other objectives unchanged')
'''
open(os.path.join(H, "..", "ops", "p347-web-conv-no-pages.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p347=$(grep -c p347 broker/app/service.py) (expect 1)"'
open(os.path.join(H, "..", "..", "out", "p347s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
