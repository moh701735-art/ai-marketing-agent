import base64, lzma, os
H = os.path.dirname(os.path.abspath(__file__)); body = open(os.path.join(H, "..", "ops", "p337-web-conversions.py.txt"), encoding="utf-8").read()
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
line = ("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && "
        "echo \"markers: spark p337=$(grep -c p337 broker/app/spark.py) (expect 3) service p337=$(grep -c p337 broker/app/service.py) (expect 1) catalog pixel_id=$(grep -c 'pixel_id.: P' broker/app/catalog.py) (expect 1)\"\n") % b
open(os.path.join(H, "..", "..", "out", "p337s.txt"), "w").write(line); print(len(line))
