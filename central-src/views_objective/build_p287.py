import base64, lzma, os
H = os.path.dirname(os.path.abspath(__file__)); body = open(os.path.join(H, "..", "ops", "p287-views-objective.py.txt"), encoding="utf-8").read()
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = "echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && echo \"markers: spark p287=$(grep -c p287 broker/app/spark.py) (expect 2)\"\n" % b
open(os.path.join(H, "..", "..", "out", "p287s.txt"), "w").write(line); print(len(line))
