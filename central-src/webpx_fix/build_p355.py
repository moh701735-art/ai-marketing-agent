import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, shutil, sys
BASE = os.environ.get('P355_BASE', '/opt/central/')
P = 'web_portal/service/static/webpx.js'
s = open(BASE + P, encoding='utf-8').read()
if 'p355' in s: print('APPLY355_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
A1 = "items.forEach(function (p) { sel.appendChild(opt(p.id, (p.name || 'بكسل') + ' · ' + p.id)); });"
B1 = "items.forEach(function (p) { sel.appendChild(opt(p.id, (p.name || 'بكسل') + ' · ' + p.id + (/^DEVELOP/i.test(p.mode || '') ? ' ⚠️ وضع مطوّر' : ''))); });   // p355"
A2 = "    say('اختار حدث التحويل المناسب (مثل SHOPPING للشراء). لازم موقعك يرسل هذا الحدث.');\n"
B2 = A2 + "    if (/^DEVELOP/i.test(p.mode || '')) say('⚠️ هذا بكسل بوضع المطوّر (Developer Mode): تيك توك رفض أحداثه سابقاً بخطأ «حدث البكسل غير موجود». الأفضل بكسل بوضع عادي (Standard) له أحداث فعلية بـEvents Manager.');   // p355\n"
if s.count(A1) != 1: fail('pixel option line count=%d' % s.count(A1))
if s.count(A2) != 1: fail('event say line count=%d' % s.count(A2))
new = s.replace(A1, B1).replace(A2, B2)
shutil.copy(BASE + P, BASE + P + '.pre355'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY355_OK changed=1 (pixel dropdown: developer-mode warning)')
'''
open(os.path.join(H, "..", "ops", "p355-web-pixel-dev-warning.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p355s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup python3 ops/web-portal.py install >/tmp/i.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_refresh_page\n" % b)
print(len(T))
