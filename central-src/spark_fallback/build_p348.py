import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P348_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p348' in s: print('APPLY348_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p346' not in s or '_p346_url' not in s: fail('p346 is not applied (apply p346 first)')
rm = re.compile(r'(?m)^([ \t]*)@staticmethod[ \t]*\n\1def _p346_url\(')
ra = re.compile(r'(?m)^([ \t]*)url = self\._p346_url\(vi\)   # p346\n')
rb = re.compile(r'(?m)^([ \t]*)url = self\._p346_url\(vi2\)\n')
rc = re.compile(r'(?m)^([ \t]*)made\["fallback_why"\] = "no_video_url keys=" \+ [^\n]*\n')
M = {k: list(r.finditer(s)) for k, r in (('m', rm), ('a', ra), ('b', rb), ('c', rc))}
for k, v in M.items():
    if len(v) != 1: fail('anchor %s count=%d' % (k, len(v)))
g = M['m'][0].group(1)
METHODS = """    @staticmethod
    def _p348_scan(obj, depth=0):   # p348: رد read_video_info بشكل غير متوقع => نبحث بكل العمق عن أي رابط https بمفتاح فيديو (مو صورة/غلاف/أفاتار)
        if depth > 6:
            return ""
        its = list(obj.items()) if isinstance(obj, dict) else list(enumerate(obj)) if isinstance(obj, list) else []
        bad = ("cover", "image", "img", "avatar", "poster", "thumb", "icon")
        for k, v in its:
            if isinstance(v, str):
                kk = str(k).lower()
                if any(w in kk for w in ("url", "link", "play", "preview", "download", "src")) and not any(w in kk for w in bad):
                    u = v.strip()
                    if u.startswith("http://"):
                        u = "https://" + u[7:]
                    elif u.startswith("//"):
                        u = "https:" + u
                    low = u.lower().split("?")[0]
                    if u.startswith("https://") and not low.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")) and "avatar" not in low:
                        return u
        for k, v in its:
            if isinstance(v, (dict, list)):
                u = __class__._p348_scan(v, depth + 1)
                if u:
                    return u
        return ""

"""
def ind(block, I): return ''.join((I + l[4:] if l.startswith('    ') else l) + '\n' for l in block.rstrip('\n').split('\n')) if I != '    ' else block
MET = ind(METHODS, g) + '\n'
def add(m, txt): return (m.end(), m.end(), ''.join(m.group(1) + l + '\n' for l in txt.rstrip('\n').split('\n')))
KEYS = 'made["fallback_why"] = ("no_video_url top=" + ",".join(sorted(str(k) for k in d.keys()))[:120] + " data=" + ",".join(sorted(str(k) for k in ((d.get("data") or {}).keys() if isinstance(d.get("data"), dict) else [])))[:120] + " vi=" + ",".join(sorted(str(k) for k in (vi.keys() if isinstance(vi, dict) else [])))[:120])   # p348'
ins = [(M['m'][0].start(), M['m'][0].start(), MET),
       add(M['a'][0], 'if not url:\n    url = self._p348_scan(d)   # p348'),
       add(M['b'][0], 'if not url:\n    url = self._p348_scan(d2)   # p348'),
       (M['c'][0].start(), M['c'][0].end(), M['c'][0].group(1) + KEYS + '\n')]
new = s
for a0, b0, txt in sorted(ins, key=lambda x: -x[0]): new = new[:a0] + txt + new[b0:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre348'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY348_OK video fallback scans the whole read_video_info reply for the video url and reports top-level key names when missing')
'''
open(os.path.join(H, "..", "ops", "p348-tt-spark-fallback-scan.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p348=$(grep -c p348 broker/app/service.py) (expect 5)"'
open(os.path.join(H, "..", "..", "out", "p348s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
