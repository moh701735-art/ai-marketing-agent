import base64, lzma, os, re
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, "..", "broker_snap", "snapflow.py"), encoding="utf-8").read()
tpl = open(os.path.join(H, "patch_template.py"), encoding="utf-8").read()
def cut(a, b): i = src.index(a); j = src.index(b, i); return src[i:j]
BODY = cut("    if op_name in UPDATE_OPS:", "    raise ValueError(op_name)")
FUNCS = cut("# ---- p288:", "async def run(svc, op_name")
RUNL = '    if op_name == "snapchat.set_status": return await set_status(svc, ctx, ad_account, params or {}, idem)       # p288\n'
assert BODY.strip() and FUNCS.strip() and "p288" in FUNCS
out = tpl.replace("@@BODY@@", BODY).replace("@@FUNCS@@", FUNCS).replace("@@RUNL@@", RUNL)
open(os.path.join(H, "..", "ops", "p288-snap-status.py.txt"), "w", encoding="utf-8").write(out)
b = base64.b64encode(lzma.compress(out.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: snapflow p288=$(grep -c p288 broker/app/snapflow.py) (expect 3) catalog p288=$(grep -c p288 broker/app/catalog.py) (expect 6)\"\n" % b
open(os.path.join(H, "..", "..", "out", "p288s.txt"), "w").write(line); print(len(line))
