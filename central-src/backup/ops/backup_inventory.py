#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قراءة فقط (p340): جرد السيرفر لخطة النسخ الاحتياطي الخارجي + تشخيص حمل المعالج (هوستنجر خنق الـCPU).
ما يكتب ولا يوقف ولا يعيد تشغيل شي، وما يطبع أي قيمة سرية (أسماء المفاتيح فقط، الأسرار ما تُقرأ للإخراج).
من /opt/central:  python3 ops/backup-inventory.py 2>&1 | LC_ALL=C sed -E 's/[^ -~]/?/g'
الإخراج ASCII فقط (الترجمة التلقائية ما تخرّبه): أقسام ## وتصوّر كل الناتج."""
import json, os, re, subprocess, sys

ROOT = os.environ.get("CENTRAL_ROOT", "/opt/central").rstrip("/")
PG = os.environ.get("PG_CONTAINER", "central-stg-pg")
# حارس: أي أمر فيه كلمة من هذي ما ينفّذ (الأدوات كلها قراءة فقط والقائمة تحمي من تعديل مستقبلي بالغلط)
FORBID = re.compile(r"(^|[\s;|&])(rm|mv|cp|dd|tee|chmod|chown|kill|pkill|reboot|shutdown|restart|stop|start|down|up|pull|prune|drop|delete|insert|update|alter|truncate|create|grant|revoke|install|apt|pip)([\s;|&]|$)", re.I)
TOKEN = re.compile(r"[A-Za-z0-9_\-]{32,}")


def clean(s):
    s = TOKEN.sub("<id>", s)
    return "".join(ch if 32 <= ord(ch) < 127 or ch in "\n\t" else "?" for ch in s)


def run(cmd, timeout=25):
    """cmd قائمة؛ يرجّع النص (stdout+stderr) أو ERR:... ولا يرمي استثناء."""
    if FORBID.search(" ".join(cmd)): return "REFUSED: " + " ".join(cmd[:3])
    try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError: return "ERR: not installed (%s)" % cmd[0]
    except subprocess.TimeoutExpired: return "ERR: timeout (%s)" % cmd[0]
    except Exception as e: return "ERR: %s" % type(e).__name__
    return (r.stdout or "") + (("\n" + r.stderr) if r.returncode and r.stderr else "")


OUT = []
def sec(title): OUT.append("\n## " + title)
def line(s): OUT.append(clean(str(s)))
def lines(txt, n=40):
    for l in [x for x in txt.splitlines() if x.strip()][:n]: line(l.rstrip())


def kb(path):
    t = run(["du", "-sk", path]).split()
    return int(t[0]) if t and t[0].isdigit() else -1


def psql(q): return run(["docker", "exec", "-i", PG, "psql", "-U", "postgres", "-At", "-c", q])


def env_names(path):
    """أسماء المفاتيح فقط من ملف env (القيم ما تدخل الإخراج)."""
    try: return sorted({m.group(1) for l in open(path, encoding="utf-8", errors="replace") for m in [re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", l)] if m})
    except Exception as e: return ["<unreadable %s>" % type(e).__name__]


def stat_line(p):
    try: st = os.stat(p)
    except Exception: return "%s  MISSING" % p
    return "%s  size=%d mode=%o" % (p, st.st_size, st.st_mode & 0o777)


def main():
    sec("HOST"); lines(run(["uname", "-sr"])); lines(run(["uptime"])); line("nproc=" + run(["nproc"]).strip()); lines(run(["free", "-m"])); lines(run(["df", "-h", "/", ROOT]))
    sec("CPU TOP (who is eating the CPU)"); lines(run(["top", "-b", "-n1", "-o", "%CPU", "-w", "160"]), 18)
    sec("PROCESS COUNTS (many docker/psql = host polling workers)"); lines(run(["sh", "-c", "ps -eo comm | sort | uniq -c | sort -rn | head -10"]))
    sec("DOCKER STATS"); lines(run(["docker", "stats", "--no-stream", "--format", "{{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}}"]), 20)
    sec("CONTAINERS"); ps = run(["docker", "ps", "-a", "--format", "{{.Names}}|{{.Image}}|{{.Status}}"]); lines(ps, 30)
    names = [x.split("|")[0] for x in ps.splitlines() if "|" in x]
    sec("MOUNTS per container (type:name:source->dest)")
    for n in names:
        line("# " + n); lines(run(["docker", "inspect", "-f", "{{range .Mounts}}{{.Type}}:{{.Name}}:{{.Source}}->{{.Destination}}{{println}}{{end}}", n]), 12)
    sec("VOLUMES (name size_kb)")
    vraw = [x for x in run(["docker", "volume", "ls", "-q"]).splitlines() if x.strip()]
    if any(" " in x for x in vraw): lines("\n".join(vraw), 2); vraw = []     # رسالة خطأ docker مو أسماء volumes
    for v in [x.strip() for x in vraw if not re.fullmatch(r"[0-9a-f]{64}", x.strip())][:30]:
        mp = run(["docker", "volume", "inspect", "-f", "{{.Mountpoint}}", v]).strip(); line("%s %s" % (v, kb(mp) if mp.startswith("/") else "?"))
    sec("POSTGRES (container %s)" % PG); lines(psql("select version()"), 2)
    dbs = psql("select datname||'|'||pg_database_size(datname) from pg_database where not datistemplate"); lines(dbs)
    sec("PG ROLES (name|login|super)"); lines(psql("select rolname||'|'||rolcanlogin||'|'||rolsuper from pg_roles where rolname !~ '^pg_' order by 1"), 40)
    sec("SYSTEMD"); lines(run(["systemctl", "list-units", "--all", "--no-legend", "--plain", "web-*", "central*"]), 20)
    lines(run(["systemctl", "list-timers", "--all", "--no-pager", "--no-legend"]), 12)
    sec("CRONTAB (tokens hidden)"); lines(run(["crontab", "-l"]), 15)
    sec("%s TOP-LEVEL (size_kb)" % ROOT)
    try: ents = sorted(os.listdir(ROOT))
    except Exception as e: ents = []; line("ERR: cannot list %s (%s)" % (ROOT, type(e).__name__))
    total = 0
    for e in ents:
        k = kb(os.path.join(ROOT, e)); total += max(k, 0); line("%s %s" % (e, k))
    line("TOTAL_KB=%d" % total)
    sec("KEY FILES (stat only; env = key NAMES only, no values)")
    for rel in ("deploy/.env", "deploy/.secrets/broker_secrets.json", "deploy/Caddyfile", "Caddyfile", "web_portal/web.env", "web_portal/linker.env", "web_portal/pages.env", "web_portal/wa.env", "web_portal/mail.env", "web_portal/backup.env"):
        p = os.path.join(ROOT, rel); line(stat_line(p))
        if rel.endswith(".env") and os.path.exists(p): line("   keys: " + ", ".join(env_names(p)))
    try: sec_files = sorted(os.listdir(os.path.join(ROOT, "deploy", ".secrets")))
    except Exception: sec_files = []
    line("deploy/.secrets files: " + (", ".join(sec_files) if sec_files else "none/unreadable"))
    line("compose files: " + ", ".join(sorted(f for d in (ROOT, os.path.join(ROOT, "deploy")) if os.path.isdir(d) for f in os.listdir(d) if re.match(r"(docker-)?compose.*\.ya?ml$", f))))
    npre = sum(1 for d, _, fs in os.walk(ROOT) for f in fs if re.search(r"\.pre\d+", f)) if os.path.isdir(ROOT) else 0
    line("patch-backup files (.preNNN) under root: %d" % npre)
    sec("TOOLS")
    for t in ("openssl", "rclone", "pg_dump", "age", "gpg", "xz", "tar", "curl", "python3", "docker"):
        w = run(["which", t]).strip(); line("%s=%s" % (t, w if w and not w.startswith(("ERR", "REFUSED")) else "MISSING"))
    sec("SUMMARY")
    db_bytes = sum(int(x.split("|")[1]) for x in dbs.splitlines() if "|" in x and x.split("|")[1].isdigit())
    line("pg_total_mb=%d  central_root_mb=%d" % (db_bytes // 1048576, total // 1024))
    line("NOTE: this tool only reads; send the whole output (screenshot or text).")
    print("\n".join(OUT))


if __name__ == "__main__": main()
