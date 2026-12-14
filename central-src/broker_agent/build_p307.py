"""يبني ops/p307-llm-agent.py.txt (سكربت التركيب) و out/p307s.txt (سطر واحد: يفكّه، يطبّقه، update.sh، علامات). يبني فوق p306 (يلزم llm.assist موجودة)."""
import base64, lzma, os
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
AGENT = open(os.path.join(H, "llmagent.py"), encoding="utf-8").read()
METHOD = '''    async def _agent(self, ctx: str, params: dict) -> tuple:
        """p307: llm.agent — وكيل: يرجع {say, calls} (JSON مُتحقَّق منه، أدوات من قائمة بيضاء). ما ينفّذ شي. نفس استيثاق/حد/تسجيل llm.assist."""
        def err(cls, msg, retry=False, status=200):
            return status, {"ok": False, "error": {"class": cls, "retryable": retry, "message": msg}}
        if not llmagent.valid(params): return err("invalid_params", "llm.agent requires {text: 1..1500, [context], [history], [results]}", status=400)
        if not self.s.llm_key: return err("unknown_op", "llm not configured", status=400)
        try:
            az = await self.central.authorize(ctx, "telegram", None, "read")
        except AuthzError as e:
            return (e.status if e.status in (400, 401, 403) else 502), {"ok": False, "error": {"class": "unauthorized" if e.status == 401 else "forbidden" if e.status == 403 else "central_unavailable", "retryable": False, "message": "llm.agent not authorized"}}
        tenant = az["tenant_id"]
        if not self.llm_bucket.allow((tenant, "llm")): return err("rate_limited_local", "tenant rate limit", True, 429)
        t0 = time.monotonic(); body = llmagent.build_request(params); status, raw = None, b""
        for attempt in (1, 2):
            status, raw = await self._gemini(body)
            if status is None or status >= 500:
                await self.sleep(0.4); continue
            break
        out = llmagent.parse(raw, final=bool(params.get("results"))) if status == 200 else None
        cls = None if out else ("auth_expired" if status in (400, 401, 403) else "rate_limited" if status == 429 else "bad_response" if status == 200 else "transient")
        await self.store.log_call(tenant, "llm", "llm.agent", status, int((time.monotonic() - t0) * 1000), cls, None)
        if not out: return err(cls, {"auth_expired": "llm key rejected", "rate_limited": "llm rate limited", "bad_response": "llm returned invalid output"}.get(cls, "llm unavailable"), cls in ("transient",))
        return 200, {"ok": True, "data": out}

'''
PATCH = '''import os, re, shutil, sys
BASE = os.environ.get('P307_BASE', '/opt/central/')
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
PS, PA = BASE + 'broker/app/service.py', BASE + 'broker/app/llmagent.py'
if not os.path.exists(PS): fail(PS + ' not found')
s = open(PS, encoding='utf-8').read(); s0 = s
AGENT = %(agent)r
METHOD = %(method)r
have = open(PA, encoding='utf-8').read() if os.path.exists(PA) else None
if 'p307' in s and have == AGENT: print('APPLY307_OK changed=0 (already applied)'); sys.exit(0)
if 'p307' in s: fail('service.py already has p307 but llmagent.py differs (manual check needed)')
FAILS = []
def raw(kw, n=4): return ' | '.join([ascii(l[:200]) for l in s.split('\\n') if kw in l][:n]) or 'none'
m1 = list(re.finditer(r'(?m)^from app import assist  # p306[ \\t]*\\n', s))
if len(m1) != 1: FAILS.append('p306 import anchor count=%%d (p306 must be applied first); RAW: %%s' %% (len(m1), raw('import assist')))
m2 = list(re.finditer(r'(?m)^([ \\t]+)if op_name == "llm\\.assist": return await self\\._assist\\(ctx, params\\)  # p306[ \\t]*\\n', s))
if len(m2) != 1: FAILS.append('llm.assist dispatch anchor count=%%d; RAW: %%s' %% (len(m2), raw('llm.assist', 6)))
m3 = list(re.finditer(r'(?m)^    async def admin_telegram\\(self, tenant: str, ref: str, op_name: str, params: dict\\) -> tuple:[ \\t]*\\n', s))
if len(m3) != 1: FAILS.append('admin_telegram anchor count=%%d; RAW: %%s' %% (len(m3), raw('def admin_telegram')))
d = list(re.finditer(r'(?m)^    async def _assist\\(self, ctx: str, params: dict\\) -> tuple:', s))
if len(d) != 1: FAILS.append('_assist def count=%%d; RAW: %%s' %% (len(d), raw('def _assist')))
if FAILS: fail(' || '.join(FAILS))
if not (m2[0].start() < d[0].start() < m3[0].start()): fail('anchors out of order (dispatch < _assist < admin_telegram expected)')
ind = m2[0].group(1)
out = s[:m1[0].end()] + 'from app import llmagent  # p307\\n' + s[m1[0].end():m2[0].end()] + ind + 'if op_name == "llm.agent": return await self._agent(ctx, params)  # p307\\n' + s[m2[0].end():m3[0].start()] + METHOD + s[m3[0].start():]
try: compile(out, 'service.py', 'exec')
except SyntaxError as e: fail('patched service.py does not compile: %%s' %% e)
try: compile(AGENT, 'llmagent.py', 'exec')
except SyntaxError as e: fail('llmagent.py does not compile: %%s' %% e)
shutil.copy(PS, PS + '.pre307')
open(PA, 'w', encoding='utf-8').write(AGENT)
open(PS, 'w', encoding='utf-8').write(out)
print('APPLY307_OK changed=1 (llm.agent added; llm.assist/llm.chat/parse_command untouched; backup service.py.pre307)')
''' % {"agent": AGENT, "method": METHOD}
open(os.path.join(ROOT, "central-src", "ops", "p307-llm-agent.py.txt"), "w", encoding="utf-8").write(PATCH)
blob = base64.b64encode(lzma.compress(PATCH.encode("utf-8"), preset=9)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: p307=$(grep -c p307 broker/app/service.py) (expect 3) llmagent.py=$(test -f broker/app/llmagent.py && echo yes || echo NO)\"\n" % blob
open(os.path.join(ROOT, "out", "p307s.txt"), "w", encoding="utf-8").write(line)
print(len(PATCH), len(line))
