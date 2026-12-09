import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, shutil, sys
BASE = os.environ.get('P356_BASE', '/opt/central/')
FILES = {
 'web_portal/actions/web_actions.py': [
  ('            evs = []\n            for e in (x.get("events") or [])[:40]:\n                if not isinstance(e, dict): continue\n                for k in PIXEL_EV_KEYS:\n                    v = str(e.get(k) or "").strip()\n                    if re.fullmatch(r"[A-Za-z0-9_]{2,40}", v) and v not in evs: evs.append(v)\n',
   '            evs, zero_n, made_n = [], [], []   # p356: حدث event_id=0 = غير منشأ فعلياً بالبكسل (تيك توك يرفضه كتحسين)\n            for e in (x.get("events") or [])[:40]:\n                if not isinstance(e, dict): continue\n                zero = e.get("event_id") is not None and str(e.get("event_id")).strip() == "0"\n                for k in PIXEL_EV_KEYS:\n                    v = str(e.get(k) or "").strip()\n                    if re.fullmatch(r"[A-Za-z0-9_]{2,40}", v):\n                        if v not in evs: evs.append(v)\n                        (zero_n if zero else made_n).append(v)\n            unmade = [n for n in dict.fromkeys(zero_n) if n not in made_n]\n'),
  ('"mode": scrub(x.get("pixel_setup_mode") or "", 30)[:20], "active": scrub(x.get("activity_status") or x.get("status") or "", 30)[:20], "events": evs[:20]})',
   '"mode": scrub(x.get("pixel_setup_mode") or "", 30)[:20], "active": scrub(x.get("activity_status") or x.get("status") or "", 30)[:20], "events": evs[:20], "unmade": unmade[:20]})'),
 ],
 'web_portal/service/launch.py': [
  ('        if ev not in WEB_EVENTS or ev not in [str(e) for e in (pxo.get("events") or [])]: return None,',
   '        if ev in [str(e) for e in (pxo.get("unmade") or [])]: return None, "حدث «%s» مو منشأ فعلياً بهذا البكسل (تيك توك يعتبره بلا بيانات). اختار حدث له بيانات حقيقية (مثل SHOPPING) أو أنشئه من تيك توك Events Manager وبعدها اضغط «حدّث البكسلات»." % ev   # p356\n        if ev not in WEB_EVENTS or ev not in [str(e) for e in (pxo.get("events") or [])]: return None,'),
 ],
 'web_portal/service/static/webpx.js': [
  ("    var list = EVENTS.filter(function (e) { return (p.events || []).indexOf(e) >= 0; });\n    if (!list.length) { ev.appendChild(opt('', 'ما فيه أحداث تحويل بهذا البكسل')); say('هذا البكسل ما استلم أحداث تحويل بعد: ركّبه بموقعك وخلّي موقعك يرسل الحدث أول.'); return; }\n",
   "    var bad = p.unmade || [];   // p356: أحداث event_id=0 غير منشأة فعلياً (تيك توك يرفضها)\n    var list = EVENTS.filter(function (e) { return (p.events || []).indexOf(e) >= 0 && bad.indexOf(e) < 0; });\n    if (!list.length) { ev.appendChild(opt('', 'ما فيه حدث تحويل صالح بهذا البكسل')); say(bad.length ? 'أحداث هذا البكسل (' + bad.join('، ') + ') غير منشأة فعلياً بتيك توك. أنشئ حدث له بيانات (مثل SHOPPING) من Events Manager، وبعدها اضغط «حدّث البكسلات».' : 'هذا البكسل ما استلم أحداث تحويل بعد: ركّبه بموقعك وخلّي موقعك يرسل الحدث أول.'); return; }\n"),
 ],
}
data = {}
for P, pairs in FILES.items():
    s = open(BASE + P, encoding='utf-8').read(); data[P] = s
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if all('p356' in s for s in data.values()): print('APPLY356_OK changed=0 (already applied)'); sys.exit(0)
new = {}
for P, pairs in FILES.items():
    s = data[P]
    if 'p356' in s: fail('%s partially applied' % P)
    for a, b in pairs:
        if s.count(a) != 1: fail('%s anchor count=%d: %s' % (P, s.count(a), a[:60].strip()))
        s = s.replace(a, b)
    new[P] = s
try: compile(new['web_portal/actions/web_actions.py'], 'wa', 'exec'); compile(new['web_portal/service/launch.py'], 'l', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
for P, s in new.items():
    shutil.copy(BASE + P, BASE + P + '.pre356'); open(BASE + P, 'w', encoding='utf-8').write(s)
print('APPLY356_OK changed=3 (pixel events with event_id=0 hidden/rejected before upload)')
'''
open(os.path.join(H, "..", "ops", "p356-web-pixel-unmade-events.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p356s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup python3 ops/web-portal.py install >/tmp/i.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_refresh_and_press_update_pixels\n" % b)
