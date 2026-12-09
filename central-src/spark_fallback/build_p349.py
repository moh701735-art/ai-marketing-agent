import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P349_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p349' in s: print('APPLY349_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p342' not in s or '_e342' not in s: fail('p342 is not applied')
r = re.compile(r'(?m)^([ \t]*)except Exception as _e342: _fa, _ff = None, None; made\["fallback_error"\] = type\(_e342\)\.__name__[ \t]*$')
m = list(r.finditer(s))
if len(m) != 1: fail('except anchor count=%d' % len(m))
NEW = m[0].group(1) + 'except Exception as _e342: _fa, _ff = None, None; made["fallback_error"] = type(_e342).__name__ + ":" + str(_e342)[:120] + "@" + str([(_x.name, _x.lineno) for _x in __import__("traceback").extract_tb(_e342.__traceback__)][-2:])   # p349: السبب الحرفي + مكان الخطأ (بلا أسرار)'
new = s[:m[0].start()] + NEW + s[m[0].end():]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre349'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY349_OK fallback exception now reports type, message and location')
'''
open(os.path.join(H, "..", "ops", "p349-tt-spark-fallback-error-detail.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p349s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && (nohup bash deploy/update.sh >/tmp/u.log 2>&1 &) ; sleep 1; echo STARTED_wait_3_min_then_run_check\n" % b)
print(len(T))
