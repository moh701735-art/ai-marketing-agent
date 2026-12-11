import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P357_BASE', '/opt/central/')
PS, PK = 'broker/app/service.py', 'broker/app/spark.py'
s = open(BASE + PS, encoding='utf-8').read(); k = open(BASE + PK, encoding='utf-8').read()
if ('p357' in s or 'allow_plain_video' in s) and 'allow_plain_video' in k: print('APPLY357_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p342' not in s or '_p341_is_addon' not in s: fail('p342 is not applied (apply p342..p346 first)')
A = 'self._p341_is_addon(f):'
if s.count(A) != 1: fail('flow anchor count=%d' % s.count(A))
ra = list(re.finditer(r'(?<!get\()"interest_names"(?![\s]*:)', k))
rb = list(re.finditer(r'(?m)^    iid = params\.get\("interest_ids"\)\n', k))
if len(ra) != 1: fail('spark allowed-set anchor count=%d; lines: %s' % (len(ra), ' | '.join(ascii(l.strip()[:140]) for l in k.split('\n') if '"interest_names"' in l)[:400] or 'none'))
if len(rb) != 1: fail('spark iid anchor count=%d' % len(rb))
ns = s.replace(A, 'self._p341_is_addon(f) and p.get("allow_plain_video") is not False:   # p357: الموقع يرسل allow_plain_video=False صراحةً (فيديو عادي فقط بموافقة العميل)؛ تليجرام ما يرسل الحقل فيبقى السلوك القديم  |', 1)
VAL = ('    apv = params.get("allow_plain_video")   # p357\n'
       '    if apv is not None and not isinstance(apv, bool):\n'
       '        return None, "allow_plain_video must be a boolean"\n')
nk = k[:ra[0].start()] + '"interest_names", "allow_plain_video"' + k[ra[0].end():]
rb2 = list(re.finditer(r'(?m)^    iid = params\.get\("interest_ids"\)\n', nk))
nk = nk[:rb2[0].start()] + VAL + nk[rb2[0].start():]
for t, n in ((ns, PS), (nk, PK)):
    try: compile(t, n, 'exec')
    except SyntaxError as e: fail('syntax %s: %s' % (n, e))
shutil.copy(BASE + PS, BASE + PS + '.pre357'); shutil.copy(BASE + PK, BASE + PK + '.pre357')
open(BASE + PS, 'w', encoding='utf-8').write(ns); open(BASE + PK, 'w', encoding='utf-8').write(nk)
print('APPLY357_OK plain-video fallback now needs allow_plain_video != False (site sends it explicitly; legacy callers unchanged)')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p357-tt-spark-plain-video-consent.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p357=$(grep -c p357 broker/app/service.py) spark=$(grep -c allow_plain_video broker/app/spark.py) (expect 1 and 2)"'
open(os.path.join(H, "..", "..", "out", "p357s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
