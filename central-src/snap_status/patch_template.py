import os, re, shutil, sys
BASE = os.environ.get('P288_BASE', '/opt/central/')
SF, CT, SV = 'broker/app/snapflow.py', 'broker/app/catalog.py', 'broker/app/service.py'
rd = lambda p: open(BASE + p, encoding='utf-8').read()
sf, ct, sv = rd(SF), rd(CT), rd(SV)
if 'p288' in sf and 'snapchat.update_campaign' in ct: print('APPLY288_OK changed=0 (already applied)'); sys.exit(0)
BODY = r'''@@BODY@@'''
FUNCS = r'''@@FUNCS@@'''
RUNL = r'''@@RUNL@@'''
for t in (BODY, FUNCS, RUNL):
    if "'''" in t: sys.exit('PATCH FAIL (nothing written): block contains triple quotes')
fails = []
def lw(txt, kw): return ' | '.join(ascii(l.strip()[:200]) for l in txt.split('\n') if kw in l)[:600] or 'none'
# ---- snapflow.py
A_BODY = '    raise ValueError(op_name)\n'
A_RUN_DEF = 'async def run(svc, op_name: str, ctx: str, ad_account, params: dict, idem: str):\n'
A_RUN_LINE = '    if op_name == "snapchat.launch_draft": return await launch_draft(svc, ctx, ad_account, params or {}, idem)\n'
for a, nm in ((A_BODY, 'body raise'), (A_RUN_DEF, 'run def'), (A_RUN_LINE, 'run launch_draft line')):
    if sf.count(a) != 1: fails.append('snapflow %s anchor count=%d; lines: %s' % (nm, sf.count(a), lw(sf, 'ValueError' if 'raise' in nm else 'async def run' if 'def' in nm else 'launch_draft')))
# ---- catalog.py
mk = list(re.finditer(r'(?m)^([ \t]*)Op\("snapchat\.create_ad",[^\n]*\n', ct))
if len(mk) != 1: fails.append('catalog snapchat.create_ad anchor count=%d (needs p197b)' % len(mk))
for n in ('snapchat.campaign_get', 'snapchat.adsquads_of', 'snapchat.ads_of', 'snapchat.update_campaign', 'snapchat.update_adsquad', 'snapchat.update_ad'):
    if '"%s"' % n in ct: fails.append('catalog already has %s' % n)
if re.search(r'method\s+(not\s+)?in\s*[\(\[\{]', ct) or re.search(r'method\s*[!=]=\s*"(GET|POST)"', ct): fails.append('catalog restricts HTTP methods; lines: %s' % lw(ct, 'method'))
# ---- service.py: composite dispatch + PUT must reach the HTTP call through op.method
md = list(re.finditer(r'in \(\s*"snapchat\.launch_draft",\s*\)', sv))
if len(md) != 1: fails.append('service dispatch tuple anchor count=%d; lines: %s' % (len(md), lw(sv, 'launch_draft')))
direct = re.search(r'(?m)^[^#\n]*\.request\(\s*op\.method', sv)
via_var = re.search(r'(?m)^[^#\n]*\.request\(\s*method\b', sv) and re.search(r'(?m)^[^#\n]*(?:return\s+op\.method\b|\bmethod\s*=\s*op\.method\b)', sv)      # الحي: _build يرجّع op.method ثم client.request(method, ...)
if not (direct or via_var): fails.append('service HTTP call does not take its method from op.method (PUT unsupported?); lines: %s' % lw(sv, 'method'))
if fails: sys.exit('PATCH FAIL (nothing written): ' + ' || '.join(fails))
if 'p288' not in sf:
    sf = sf.replace(A_BODY, BODY + A_BODY).replace(A_RUN_DEF, FUNCS + A_RUN_DEF).replace(A_RUN_LINE, A_RUN_LINE + RUNL)
I = mk[0].group(1)
OPS = [
 'Op("snapchat.campaign_get", "snapchat", "GET", "/campaigns/{oid}", needs_account=False, bearer=True, params={"oid": P("safe", required=True)}),',
 'Op("snapchat.adsquads_of", "snapchat", "GET", "/campaigns/{oid}/adsquads", needs_account=False, bearer=True, params={"oid": P("safe", required=True)}),',
 'Op("snapchat.ads_of", "snapchat", "GET", "/adsquads/{oid}/ads", needs_account=False, bearer=True, params={"oid": P("safe", required=True)}),',
 'Op("snapchat.update_campaign", "snapchat", "PUT", "/adaccounts/{oid}/campaigns", needs_account=False, write=True, bearer=True, params={"oid": P("safe", required=True), "payload_json": P("text", required=True, max_len=12000), "status": P("enum", values=("ACTIVE", "PAUSED"), required=True)}),',
 'Op("snapchat.update_adsquad", "snapchat", "PUT", "/campaigns/{oid}/adsquads", needs_account=False, write=True, bearer=True, params={"oid": P("safe", required=True), "payload_json": P("text", required=True, max_len=12000), "status": P("enum", values=("ACTIVE", "PAUSED"), required=True)}),',
 'Op("snapchat.update_ad", "snapchat", "PUT", "/adsquads/{oid}/ads", needs_account=False, write=True, bearer=True, params={"oid": P("safe", required=True), "payload_json": P("text", required=True, max_len=12000), "status": P("enum", values=("ACTIVE", "PAUSED"), required=True)}),']
ct2 = ct[:mk[0].end()] + ''.join(I + o + '   # p288\n' for o in OPS) + ct[mk[0].end():]
sv2 = sv[:md[0].start()] + 'in ("snapchat.launch_draft", "snapchat.set_status")' + sv[md[0].end():]
for p, t in ((SF, sf), (CT, ct2), (SV, sv2)):
    try: compile(t, p, 'exec')
    except SyntaxError as e: sys.exit('PATCH FAIL (nothing written): syntax %s %s' % (p, e))
for p, t in ((SF, sf), (CT, ct2), (SV, sv2)):
    shutil.copy(BASE + p, BASE + p + '.pre288'); open(BASE + p, 'w', encoding='utf-8').write(t)
print('APPLY288_OK changed=3 (snapflow set_status + catalog 6 ops + service dispatch) p288')
