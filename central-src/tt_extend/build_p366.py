import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P366_BASE', '/opt/central/')
CF = BASE + 'broker/app/catalog.py'
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.exists(CF): die(CF + ' not found')
s = open(CF, encoding='utf-8').read()
if 'tiktok.extend_adgroup' in s and 'p366' in s: print('APPLY366_OK changed=0 (already applied)'); sys.exit(0)
if 'tiktok.extend_adgroup' in s: die('tiktok.extend_adgroup already present without p366 marker')
ANCHOR = '       params={"adgroup_id": P("id", required=True), "search_result_enabled": P("bool", required=True)}),\n'
if s.count(ANCHOR) != 1: die('update_adgroup anchor count=%d (expected 1); lines: %s' % (s.count(ANCHOR), ' | '.join(ascii(l.strip()[:200]) for l in s.split('\n') if 'update_adgroup' in l)[:600]))
NEW = ('    # p366: extend an ad group END time only (no budget/status); schedule_type fixed to SCHEDULE_START_END; start time optional (unchanged value, if TikTok requires it)\n'
       '    Op("tiktok.extend_adgroup", "tiktok", "POST", "/adgroup/update/", write=True, bearer=False, advertiser_param="advertiser_id",\n'
       '       params={"adgroup_id": P("id", required=True), "schedule_type": P("enum", required=True, values=("SCHEDULE_START_END",)), "schedule_end_time": P("datetime", required=True), "schedule_start_time": P("datetime")}),\n')
new = s.replace(ANCHOR, ANCHOR + NEW)
try: compile(new, 'catalog.py', 'exec')
except SyntaxError as e: die('syntax %s' % e)
shutil.copy(CF, CF + '.pre366'); open(CF, 'w', encoding='utf-8').write(new)
print('APPLY366_OK tiktok.extend_adgroup added to catalog.py (end-time only); Broker rebuild needed')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p366-tt-extend-adgroup.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: catalog p366=$(grep -c p366 broker/app/catalog.py) (expect 1)\"\n" % b
open(os.path.join(H, "..", "..", "out", "p366s.txt"), "w").write(line)
print(len(line))
