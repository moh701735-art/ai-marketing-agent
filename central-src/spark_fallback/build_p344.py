import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P344_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p344' in s: print('APPLY344_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p343' not in s or '_p343_names' not in s: fail('p343 is not applied (apply p343 first)')
ra = re.compile(r'(?m)^([ \t]*)async def _p341_video_fallback\(self, ctx[^\n]*\n')
rb = re.compile(r'(?m)^([ \t]*)if fp or not vp:[ \t]*\n\1    made\["fallback_why"\] = "prepare_video_failed"[ \t]*\n')
ma, mb = list(ra.finditer(s)), list(rb.finditer(s))
if len(ma) != 1: fail('fallback method anchor count=%d' % len(ma))
if len(mb) != 1: fail('prepare-failure anchor count=%d' % len(mb))
g1, gb = ma[0].group(1), mb[0].group(1)
METHODS = """    @staticmethod
    def _p344_pick(idents, wanted):   # p344: نطابق اسم صاحب المنشور مع هويات الحساب بتطبيع (همزات/ة/إيموجي/ترتيب الكلمات) ونرجّع الاسم الحرفي للهوية أو ""
        def nz(x):
            x = __import__("unicodedata").normalize("NFKC", str(x)).casefold()
            for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي"), ("ـ", "")):
                x = x.replace(a, b)
            return "".join(c for c in x if c.isalnum())
        def toks(x):
            return frozenset(t for t in (nz(w) for w in str(x).split()) if t)
        cands = []
        for it in list(idents or []):
            if isinstance(it, dict):
                n = str(it.get("display_name") or it.get("username") or it.get("name") or "").strip()
            else:
                n = str(it)
                cut = [n.find(m) for m in ("(TT_USER", "(BC_AUTH_TT", "(AUTH_CODE") if n.find(m) >= 0]
                if cut:
                    n = n[:min(cut)]
                n = n.strip()
            if n and n not in cands:
                cands.append(n)
        best, bs = [], 0
        for c in cands:
            sc = 0
            for w in [x for x in (wanted or []) if str(x).strip()]:
                a, b = nz(c), nz(w)
                ta, tb = toks(c), toks(w)
                if not a or not b:
                    continue
                if a == b or ta == tb:
                    sc = max(sc, 3)
                elif min(len(a), len(b)) >= 3 and (a in b or b in a):
                    sc = max(sc, 2)
                elif ta and tb and (ta <= tb or tb <= ta) and min(len(a), len(b)) >= 3:
                    sc = max(sc, 2)
            if sc > bs:
                best, bs = [c], sc
            elif sc == bs and sc:
                best.append(c)
        return best[0] if len(best) == 1 else ""

"""
EXTRA = """if (fp or not vp) and "identity" in str(fp).lower():   # p344: ما تطابق الاسم حرفياً => نطابق بتطبيع ونعيد مرة وحدة بالاسم الحرفي للهوية
    _n44 = self._p344_pick(made.get("identities"), self._p343_names(d, vi))
    if _n44 and _n44 != pv.get("identity_name"):
        pv["identity_name"] = _n44
        vp, fp = await self._prepare_video(ctx, ad_account, pv, step, made, f"{idem}-fb{i}f")
        if vp and not fp:
            made["fallback_picked"] = _n44
"""
def ind(block, I): return ''.join((I + l[4:] if l.startswith('    ') else l) + '\n' for l in block.rstrip('\n').split('\n')) if I != '    ' else block
MET = ind(METHODS, g1) + '\n'
EX = ''.join(gb + l + '\n' for l in EXTRA.rstrip('\n').split('\n'))
ins = sorted([(ma[0].start(), MET), (mb[0].start(), EX)], reverse=True)
new = s
for pos, txt in ins: new = new[:pos] + txt + new[pos:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre344'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY344_OK video fallback matches the post owner identity with normalization')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p344-tt-spark-fallback-identity-match.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p344=$(grep -c p344 broker/app/service.py) (expect 3)"'
open(os.path.join(H, "..", "..", "out", "p344s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
