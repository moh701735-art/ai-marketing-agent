import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, shutil, sys
BASE = os.environ.get('P353_BASE', '/opt/central/')
P = 'web_portal/service/launch.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p353' in s: print('APPLY353_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
A = '            ages[k] = int(raw)\n    if len(ages) == 2 and ages["age_min"] > ages["age_max"]: return None, "العمر «من» لازم يكون أصغر أو يساوي «إلى»."\n    params.update(ages)\n    gender = str(form.get("gender") or "all")'
B = '    if "age_min" in params and "age_max" in params and params["age_min"] > params["age_max"]: return "age_range"\n    if "gender" in params and params["gender"] not in ("male", "female"): return "gender"'
if s.count(A) != 1: fail('tiktok age block count=%d' % s.count(A))
if s.count(B) != 1: fail('validate age block count=%d' % s.count(B))
A2 = A.replace('    if len(ages) == 2', '    if len(ages) == 1: ages.setdefault("age_min", 18); ages.setdefault("age_max", 65)   # p353: الـBroker يطلب الحدين معاً\n    if len(ages) == 2', 1)
B2 = B.replace('    if "gender" in params', '    if ("age_min" in params) != ("age_max" in params): return "age_range"   # p353\n    if "gender" in params', 1)
new = s.replace(A, A2).replace(B, B2)
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre353'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY353_OK changed=1 (TikTok age: single bound now completed to 18..65)')
'''
open(os.path.join(H, "..", "ops", "p353-web-age-both-bounds.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p353s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup python3 ops/web-portal.py install >/tmp/i.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_upload\n" % b)
print(len(T))
