"""يبني سكربت تثبيت الخدمة العامة للسيرفر الثاني (Docker): out/pages-relay.txt = سطر واحد يفك السكربت ويشغّله.
السكربت يسأل السر (مخفي)، يكتب /opt/pages/pages.env (600)، يبني الصورة من relay.py + lp_render.py (المصدر المشترك مع البوابة)، ويشغّل الحاوية على 127.0.0.1:3100 فقط."""
import base64, io, os, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__)); SERVICE = os.path.join(HERE, "..", "service")
SCRIPT = r'''#!/bin/bash
# تثبيت خدمة صفحات الهبوط العامة (v55) على سيرفر منفصل. السر ما ينطبع. آمن لإعادة التشغيل.
set -e
read -rsp "PAGES secret (حروف وأرقام فقط، 24 خانة فأكثر، احفظه: تكتبه بالسيرفر المركزي أيضاً): " S </dev/tty; echo
[[ "$S" =~ ^[A-Za-z0-9]{24,100}$ ]] || { echo "BAD_SECRET: حروف وأرقام فقط 24 خانة فأكثر"; exit 1; }
CENTRAL="${PAGES_CENTRAL_URL:-https://app.mohammedai.tech}"; HOST="${PAGES_HOST:-pages.twasuliraq.com}"
[[ "$CENTRAL" =~ ^https://[a-z0-9.-]+$ ]] || { echo "BAD_CENTRAL_URL"; exit 1; }
[[ "$HOST" =~ ^[a-z0-9.-]+$ ]] || { echo "BAD_HOST"; exit 1; }
command -v docker >/dev/null || { apt-get update -qq && apt-get install -y -qq docker.io; }
systemctl enable --now docker
umask 077
mkdir -p /opt/pages/app
printf 'PAGES_SECRET=%s\nPAGES_CENTRAL_URL=%s\nPAGES_HOST=%s\nPAGES_DATA=/data\nPAGES_PORT=3100\n' "$S" "$CENTRAL" "$HOST" > /opt/pages/pages.env
umask 022
base64 -d <<'B64' | tar xz -C /opt/pages/app
@@TAR@@
B64
docker build -q -t pages-relay:1 /opt/pages/app >/dev/null
docker rm -f pages-relay >/dev/null 2>&1 || true
docker run -d --name pages-relay --restart unless-stopped --read-only --cap-drop ALL --security-opt no-new-privileges --memory 256m --cpus 0.5 --pids-limit 128 --tmpfs /tmp -v pages-data:/data -p 127.0.0.1:3100:3100 --env-file /opt/pages/pages.env pages-relay:1 >/dev/null
sleep 4
docker ps --filter name=pages-relay --format "الحاوية: {{.Names}} {{.Status}}"
curl -s -o /dev/null -w "فحص محلي (200 = شغّال): %{http_code}\n" http://127.0.0.1:3100/healthz || true
echo "تم. السر بملف /opt/pages/pages.env (600) وما انطبع. الخطوة الجاية: موقع Reverse Proxy بـCloudPanel لـ$HOST ← http://127.0.0.1:3100 + شهادة Let's Encrypt."
'''


def tar_b64():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for src, name in ((os.path.join(HERE, "relay.py"), "relay.py"), (os.path.join(SERVICE, "lp_render.py"), "lp_render.py"), (os.path.join(HERE, "Dockerfile"), "Dockerfile")):
            ti = t.gettarinfo(src, arcname=name); ti.uid = ti.gid = 0; ti.uname = ti.gname = "root"; ti.mtime = 0
            with open(src, "rb") as f: t.addfile(ti, f)
    b = base64.b64encode(buf.getvalue()).decode()
    return "\n".join(b[i:i + 76] for i in range(0, len(b), 76))


def build_script(): return SCRIPT.replace("@@TAR@@", tar_b64())


def build_line(path="/root/pages_relay_install.sh"):
    return "echo '%s' | base64 -d > %s && bash %s\n" % (base64.b64encode(build_script().encode("utf-8")).decode(), path, path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "out", "pages-relay.txt")
    with open(out, "w", encoding="utf-8") as f: f.write(build_line())
    print(os.path.getsize(out), "bytes ->", out)
