import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P345_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p345' in s: print('APPLY345_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p344' not in s or '_p344_pick' not in s: fail('p344 is not applied (apply p344 first)')
ra = re.compile(r'(?m)^([ \t]*)@staticmethod[ \t]*\n\1def _p344_pick\(')
rb = re.compile(r'(?m)^([ \t]*)_n44 = self\._p344_pick\(made\.get\("identities"\), self\._p343_names\(d, vi\)\)[ \t]*\n')
ma, mb = list(ra.finditer(s)), list(rb.finditer(s))
if len(ma) != 1: fail('p344 method anchor count=%d' % len(ma))
if len(mb) != 1: fail('p344 pick-call anchor count=%d' % len(mb))
g1, gb = ma[0].group(1), mb[0].group(1)
METHODS = """    @staticmethod
    def _p345_default(idents):   # p345: صاحب المنشور مو مربوط بالحساب الإعلاني => هوية TT_USER الوحيدة بالحساب (حسابه التيك توكي المخوَّل مباشرة). أكثر من وحدة أو ولا وحدة => "" (ما نخمّن)
        out = []
        for it in list(idents or []):
            if isinstance(it, dict):
                continue
            n = str(it)
            j = n.find("(TT_USER")
            if j >= 0:
                n = n[:j].strip()
                if n and n not in out:
                    out.append(n)
        return out[0] if len(out) == 1 else ""

"""
EXTRA = """if not _n44:   # p345: صاحب المنشور مو بالهويات => هوية الحساب الافتراضية (TT_USER الوحيدة) بدل ما يفشل
    _n44 = self._p345_default(made.get("identities"))
    if _n44:
        made["fallback_default"] = _n44
"""
def ind(block, I): return ''.join((I + l[4:] if l.startswith('    ') else l) + '\n' for l in block.rstrip('\n').split('\n')) if I != '    ' else block
MET = ind(METHODS, g1) + '\n'
EX = ''.join(gb + l + '\n' for l in EXTRA.rstrip('\n').split('\n'))
ins = sorted([(ma[0].start(), ma[0].start(), MET), (mb[0].end(), mb[0].end(), EX)], reverse=True)
new = s
for a0, b0, txt in ins: new = new[:a0] + txt + new[b0:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre345'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY345_OK video fallback uses the ad account own TikTok user identity when the post owner is not linked')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p345-tt-spark-fallback-default-identity.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p345=$(grep -c p345 broker/app/service.py) (expect 3)"'
open(os.path.join(H, "..", "..", "out", "p345s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
