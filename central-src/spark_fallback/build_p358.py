import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P358_BASE', '/opt/central/')
PS = 'broker/app/service.py'
s = open(BASE + PS, encoding='utf-8').read()
if 'p358' in s: print('APPLY358_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'allow_plain_video' not in s or '_p341_is_addon' not in s: fail('p357 is not applied (apply p342..p357 first)')
ra = list(re.finditer(r'(?m)^([ \t]*)if f and not vid and not dm_id and self\._p341_is_addon\(f\) and p\.get\("allow_plain_video"\) is not False:', s))
if len(ra) != 1: fail('flow anchor count=%d' % len(ra))
g = ra[0].group(1)
if 'cre = []' not in s: fail('creatives list (cre) not found')
BLOCK = (g + 'if f and not vid and not dm_id and len(cre) > 1 and p.get("allow_plain_video") is False and self._p341_is_addon(f):   # p358: الموقع: تيك توك يرفض طلب الإعلانات كله إذا كود واحد عليه إضافات تفاعلية => ننشئ إعلان كل كود لحاله ونتجاهل المرفوض ونكمل بالباقي (نفس الحملة والمجموعة)\n'
         + g + '    _ids, _skip = [], []\n'
         + g + '    for _k, _x in enumerate(cre, 1):\n'
         + g + '        _a1, _f1 = await step("ad", "tiktok.create_ad", {"adgroup_id": made["adgroup_id"], "creatives": [_x]}, f"{idem}-d{_k}")\n'
         + g + '        if _f1:\n'
         + g + '            _skip.append(_k)\n'
         + g + '        else:\n'
         + g + '            _ids += [str(_i) for _i in ((_a1 or {}).get("ad_ids") or [])]\n'
         + g + '    if _ids:\n'
         + g + '        a, f = {"ad_ids": _ids}, None\n'
         + g + '        made["skipped_codes"] = _skip\n')
ns = s[:ra[0].start()] + BLOCK + s[ra[0].start():]
try: compile(ns, PS, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + PS, BASE + PS + '.pre358')
open(BASE + PS, 'w', encoding='utf-8').write(ns)
print('APPLY358_OK add-on rejection (website only, allow_plain_video=False): ads are created per code, rejected codes skipped, rest launch')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p358-tt-spark-skip-addon-codes.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p358=$(grep -c p358 broker/app/service.py) (expect 1)"'
open(os.path.join(H, "..", "..", "out", "p358s.txt"), "w").write("cd /opt/central && echo '%s' | base64 -d | xz -d | python3 && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
