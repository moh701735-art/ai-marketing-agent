import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
METHOD = open(os.path.join(H, "method_p335.py.txt"), encoding="utf-8").read()
T = open(os.path.join(H, "patch_p335_template.py"), encoding="utf-8").read().replace("@@METHOD@@", METHOD)
open(os.path.join(H, "..", "ops", "p335-meta-page-media.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: service p335=$(grep -c p335 broker/app/service.py) (expect 2)\" && grep -n 'async def _page_media' broker/app/service.py\n" % b
open(os.path.join(H, "..", "..", "out", "p335s.txt"), "w").write(line)
print(len(line))
