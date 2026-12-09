import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P346_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p346' in s: print('APPLY346_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p345' not in s or '_p345_default' not in s: fail('p345 is not applied (apply p345 first)')
rb = re.compile(r'(?m)^([ \t]*)url = str\(vi\.get\("preview_url"\) or ""\)[ \t]*\n\1if url\.startswith\("http://"\):\n\1    url = "https://" \+ url\[7:\]\n\1elif url\.startswith\("//"\):\n\1    url = "https:" \+ url\n\1if not url\.startswith\("https://"\):\n\1    made\["fallback_why"\] = "no_video_url"\n')
ra = re.compile(r'(?m)^([ \t]*)@staticmethod[ \t]*\n\1def _p345_default\(')
mb, ma = list(rb.finditer(s)), list(ra.finditer(s))
if len(mb) != 1: fail('url block anchor count=%d' % len(mb))
if len(ma) != 1: fail('p345 method anchor count=%d' % len(ma))
gb, g1 = mb[0].group(1), ma[0].group(1)
METHODS = """    @staticmethod
    def _p346_url(vi):   # p346: رابط الفيديو من read_video_info: المفاتيح المعروفة أول، ثم أي https بمفتاح يدل على فيديو (مو صورة/غلاف)
        vi = vi if isinstance(vi, dict) else {}
        def norm(u):
            u = str(u or "").strip()
            if u.startswith("http://"):
                u = "https://" + u[7:]
            elif u.startswith("//"):
                u = "https:" + u
            return u if u.startswith("https://") else ""
        for k in ("preview_url", "video_url", "play_url", "download_url", "origin_url", "url"):
            u = norm(vi.get(k))
            if u:
                return u
        def isbad(x):
            x = str(x).lower()
            return any(w in x for w in ("cover", "image", "img", "avatar", "poster", "thumb", "icon")) or x.split("?")[0].endswith((".jpg", ".jpeg", ".png", ".webp", ".gif"))
        for k, v in vi.items():
            if isinstance(v, str) and any(w in str(k).lower() for w in ("url", "link", "play", "preview", "download", "src")) and not isbad(k):
                u = norm(v)
                if u and not isbad(u):
                    return u
        return ""

"""
NEW = """url = self._p346_url(vi)   # p346
if not url:   # p346: مرة ثانية (أحياناً الرد يجي بلا رابط) ثم نذكر أسماء المفاتيح فقط (بلا قيم) بسبب الفشل
    info2, fi2 = await step("fb_info2", "tiktok.read_video_info", {"auth_code": code})
    d2 = info2 if isinstance(info2, dict) else {}
    vi2 = d2.get("video_info") or (d2.get("data") or {}).get("video_info") or {}
    url = self._p346_url(vi2)
    if url:
        d, vi = d2, vi2
if not url:
    made["fallback_why"] = "no_video_url keys=" + ",".join(sorted(str(k) for k in (vi.keys() if isinstance(vi, dict) else [])))[:300]
"""
def ind(block, I): return ''.join((I + l[4:] if l.startswith('    ') else l) + '\n' for l in block.rstrip('\n').split('\n')) if I != '    ' else block
MET = ind(METHODS, g1) + '\n'
EX = ''.join(gb + l + '\n' for l in NEW.rstrip('\n').split('\n'))
ins = sorted([(ma[0].start(), ma[0].start(), MET), (mb[0].start(), mb[0].end(), EX)], reverse=True)
new = s
for a0, b0, txt in ins: new = new[:a0] + txt + new[b0:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre346'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY346_OK video fallback finds the video url from any video key, retries once, and reports key names when missing')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p346-tt-spark-fallback-video-url.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p346=$(grep -c p346 broker/app/service.py) (expect 4)"'
open(os.path.join(H, "..", "..", "out", "p346s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
