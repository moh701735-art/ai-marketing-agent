import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
TOOL = open(os.path.join(H, "ops", "tt_spark_video_probe.py"), encoding="utf-8").read()
T = r'''import os, sys
BASE = os.environ.get('P341_BASE', '/opt/central/')
TOOL = @@TOOL@@
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.isdir(BASE + 'ops'): fail('no ops/ dir under ' + BASE)
try: compile(TOOL, 'tt-spark-video-probe.py', 'exec')
except SyntaxError as e: fail('syntax %s' % e)
tp = BASE + 'ops/tt-spark-video-probe.py'
if os.path.exists(tp) and open(tp, encoding='utf-8').read() == TOOL: print('APPLY341_OK changed=0 (already applied)'); sys.exit(0)
open(tp, 'w', encoding='utf-8').write(TOOL); os.chmod(tp, 0o755)
print('APPLY341_OK ops/tt-spark-video-probe.py written (read-only tool; nothing started, no DB/Broker/Caddy change)')
'''
body = T.replace("@@TOOL@@", json.dumps(TOOL, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p341-tt-spark-video-probe.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
RUN = "cd /opt/central && SA_SLUG=mohm python3 ops/tt-spark-video-probe.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'"
open(os.path.join(H, "..", "..", "out", "p341s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && %s\n" % (b, RUN))
open(os.path.join(H, "..", "..", "out", "p341r.txt"), "w").write(RUN + "\n")
print(len(body))
