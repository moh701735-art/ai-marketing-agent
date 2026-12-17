#!/usr/bin/env python3
"""p361: (1) تشخيص أخطاء الرفع حسب المنصة (تيك توك ≠ فيسبوك) (2) تخفيف حمل السيرفر: استعلام التنبيهات البطيء (10 ث) + تقليل تقليب العمال + كاش ستاتيك الموقع.
يبني ops/p361-load-errdiag.py.txt و out/p361.txt (base64+xz). التعديلات نصية مع تأكيد (مرة وحدة لكل مرساة) على نسخة السيرفر؛ أي فشل = لا يكتب شي."""
import base64, json, lzma, os
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..", "..")
err = open(os.path.join(H, "..", "web_portal", "service", "errdiag.py"), encoding="utf-8").read()

def between(s, a, b):
    i = s.index(a); j = s.index(b, i); return s[i:j]

rules_new = between(err, '    ("spark_unusable"', '    ("pixel_event"')
scope_new = between(err, "\n# p361: نطاق المنصة", "OTHER = (")
loop_new = between(err, "    plat = KIND_PLAT.get", "            if cat == \"country\"")

EDITS = {
    "web_portal/service/errdiag.py": [
        ('    ("pixel_event"', rules_new + '    ("pixel_event"'),
        ("OTHER = (", scope_new + "OTHER = ("),
        ("    for cat, icon, title, why, fix, action, rx in RULES:\n        if re.search(rx, hay, re.I):\n", loop_new),
    ],
    "web_portal/actions/web_actions.py": [
        # استعلام التنبيهات: EXISTS مترابط (304×709 صف + فك JSON، 10 ثواني) ← IN فرعي يُحسب مرة وحدة
        ("AND EXISTS (SELECT 1 FROM web.actions a WHERE a.tenant_id = c.tenant_id AND a.kind = 'tiktok_launch' AND a.status = 'done' AND a.result->>'campaign_id' = c.external_id AND a.created_at > now() - interval '30 days') ",
         "AND (c.tenant_id, c.external_id) IN (SELECT a.tenant_id, a.result->>'campaign_id' FROM web.actions a WHERE a.kind = 'tiktok_launch' AND a.status = 'done' AND a.created_at > now() - interval '30 days') "),
        # تنظيف المنتهية كل 30 ث مو كل دورة لكل عامل
        ("def process_one(deps, out=print):", "_SWEEP = {\"t\": -1e9}\n\n\ndef _sweep(deps):\n    every = getattr(deps, \"sweep_every\", 0)      # p361: بالإنتاج 30 ث؛ الاختبارات (بلا الحقل) كل مرة\n    if every and time.monotonic() - _SWEEP[\"t\"] < every: return\n    deps.psql(SWEEP_SQL); _SWEEP[\"t\"] = time.monotonic()\n\n\ndef process_one(deps, out=print):"),
        ("    deps.psql(SWEEP_SQL)\n    row = deps.psql(CLAIM_SQL)", "    _sweep(deps)\n    row = deps.psql(CLAIM_SQL)"),
        ("class Deps:\n", "class Deps:\n    sweep_every = 30\n"),
        # العمال الإضافيون يفحصون كل 10 ث (كانوا 3 ث × 8 عمال × استعلامين = ~5 تنفيذات docker بالثانية وهم فاضيين)
        ("args=(process_one, \"actions%d\" % (i + 2), 3, 0.5)", "args=(process_one, \"actions%d\" % (i + 2), 10, 0.5)"),
    ],
}
APP_NOTE = "static js cache"   # app.py: regex (انظر السكربت)

T = r'''import os, re, shutil, sys
BASE = os.environ.get('P361_BASE', '/opt/central/')
EDITS = @@EDITS@@
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.isdir(BASE + 'web_portal') or not os.path.isdir(BASE + 'ops'): die('not an /opt/central tree: ' + BASE)
new = {}
for rel, edits in EDITS.items():
    p = BASE + rel
    if not os.path.exists(p): die('missing ' + rel)
    s = open(p, encoding='utf-8').read()
    if 'p361' in s and rel.endswith('errdiag.py'): print('already applied: ' + rel); continue
    if rel.endswith('web_actions.py') and '_sweep(deps)' in s: print('already applied: ' + rel); continue
    for old, nw in edits:
        if s.count(old) != 1: die('%s: anchor count %d for %r' % (rel, s.count(old), old[:60]))
        s = s.replace(old, nw)
    try: compile(s, rel, 'exec')
    except SyntaxError as e: die('syntax %s %s' % (rel, e))
    new[rel] = s
rel = 'web_portal/service/app.py'; p = BASE + rel; s = open(p, encoding='utf-8').read()
if 'JSC =' not in s:
    pat = re.compile(r'(if path == "/static/[a-z]+\.js": return self\.send\(200 if [A-Z_]+ else 404, [A-Z_]+, "application/javascript; charset=utf-8")\)')
    s2, n = pat.subn(r'\1, extra=JSC)', s)
    if n < 5: die('app.py static lines %d' % n)
    a = 'HEADERS = {'
    if s2.count(a) != 1: die('app.py HEADERS anchor')
    s2 = s2.replace(a, 'JSC = {"Cache-Control": "public, max-age=300"}      # p361: ستاتيك JS يتخزّن 5 دقايق (قبل: no-store وكل تنقل يعيد تحميله)\n' + a)
    try: compile(s2, rel, 'exec')
    except SyntaxError as e: die('syntax app.py %s' % e)
    new[rel] = s2
for rel, s in new.items():
    p = BASE + rel
    if not os.path.exists(p + '.pre361'): shutil.copy(p, p + '.pre361')
    open(p, 'w', encoding='utf-8').write(s)
print('APPLY361_OK changed=%d (%s)' % (len(new), ', '.join(sorted(new))))
'''
body = T.replace("@@EDITS@@", json.dumps(EDITS, ensure_ascii=False))
open(os.path.join(H, "p361-load-errdiag.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(R, "out", "p361.txt"), "w").write("cd /opt/central && echo '%s' | base64 -d | xz -d | python3\n" % b)
print("b64 len", len(b), "body", len(body))
