import json, os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
FILES = {"web_portal/Dockerfile": "Dockerfile", "web_portal/service/__init__.py": "service/__init__.py", "web_portal/service/app.py": "service/app.py", "web_portal/service/security.py": "service/security.py",
         "web_portal/service/static/chat.js": "service/static/chat.js", "web_portal/service/static/fb.js": "service/static/fb.js", "web_portal/service/pages.py": "service/pages.py", "web_portal/service/objectives.py": "service/objectives.py", "web_portal/db/101_web_objectives.sql": "db/101_web_objectives.sql", "web_portal/db/101_web_objectives_down.sql": "db/101_web_objectives_down.sql", "web_portal/service/store.py": "service/store.py", "web_portal/db/81_web_portal.sql": "db/81_web_portal.sql",
         "web_portal/actions/markets.py": "actions/markets.py", "web_portal/db/98_web_menu_balances.sql": "db/98_web_menu_balances.sql", "web_portal/db/98_web_menu_balances_down.sql": "db/98_web_menu_balances_down.sql", "web_portal/db/99_web_snap_reads.sql": "db/99_web_snap_reads.sql", "web_portal/db/100_web_guard.sql": "db/100_web_guard.sql", "web_portal/db/100_web_guard_down.sql": "db/100_web_guard_down.sql", "web_portal/db/99_web_snap_reads_down.sql": "db/99_web_snap_reads_down.sql", "web_portal/db/97_web_bc_balance.sql": "db/97_web_bc_balance.sql", "web_portal/db/97_web_bc_balance_down.sql": "db/97_web_bc_balance_down.sql", "web_portal/db/96_web_read_balance_meta.sql": "db/96_web_read_balance_meta.sql", "web_portal/db/96_web_read_balance_meta_down.sql": "db/96_web_read_balance_meta_down.sql", "web_portal/db/95_web_read_balance.sql": "db/95_web_read_balance.sql", "web_portal/db/95_web_read_balance_down.sql": "db/95_web_read_balance_down.sql", "web_portal/service/static/menu.js": "service/static/menu.js", "web_portal/db/94_web_fb_pages.sql": "db/94_web_fb_pages.sql", "web_portal/db/94_web_fb_pages_down.sql": "db/94_web_fb_pages_down.sql", "web_portal/db/93_web_fb_shares.sql": "db/93_web_fb_shares.sql", "web_portal/db/93_web_fb_shares_down.sql": "db/93_web_fb_shares_down.sql", "web_portal/db/92_web_interests.sql": "db/92_web_interests.sql", "web_portal/db/92_web_interests_down.sql": "db/92_web_interests_down.sql", "web_portal/db/91_web_reads.sql": "db/91_web_reads.sql", "web_portal/db/91_web_reads_down.sql": "db/91_web_reads_down.sql", "web_portal/service/static/acct.js": "service/static/acct.js", "web_portal/db/90_web_testimonials.sql": "db/90_web_testimonials.sql", "web_portal/db/90_web_testimonials_down.sql": "db/90_web_testimonials_down.sql", "web_portal/db/89_web_reviews.sql": "db/89_web_reviews.sql", "web_portal/db/89_web_reviews_down.sql": "db/89_web_reviews_down.sql", "web_portal/db/88_web_notify.sql": "db/88_web_notify.sql", "web_portal/db/88_web_notify_down.sql": "db/88_web_notify_down.sql", "web_portal/db/87_web_platform_links.sql": "db/87_web_platform_links.sql", "web_portal/db/87_web_platform_links_down.sql": "db/87_web_platform_links_down.sql", "web_portal/db/86_web_signup.sql": "db/86_web_signup.sql", "web_portal/db/86_web_signup_down.sql": "db/86_web_signup_down.sql", "web_portal/db/81_web_portal_down.sql": "db/81_web_portal_down.sql", "web_portal/db/82_web_only_tenants.sql": "db/82_web_only_tenants.sql", "web_portal/db/83_web_links.sql": "db/83_web_links.sql", "web_portal/db/84_web_actions.sql": "db/84_web_actions.sql", "web_portal/db/84_web_actions_down.sql": "db/84_web_actions_down.sql", "web_portal/service/launch.py": "service/launch.py", "web_portal/actions/assistant.py": "actions/assistant.py", "web_portal/actions/__init__.py": "actions/__init__.py", "web_portal/db/85_web_chat.sql": "db/85_web_chat.sql", "web_portal/db/85_web_chat_down.sql": "db/85_web_chat_down.sql", "web_portal/actions/web_actions.py": "actions/web_actions.py", "ops/web-actions.py": "actions/web_actions.py", "web_portal/db/83_web_links_down.sql": "db/83_web_links_down.sql", "web_portal/linker/web_linker.py": "linker/web_linker.py", "ops/web-linker.py": "linker/web_linker.py", "web_portal/db/82_web_only_tenants_down.sql": "db/82_web_only_tenants_down.sql", "ops/web-portal.py": "deploy/web_portal_ctl.py"}
data = {dst: open(os.path.join(H, src), encoding="utf-8").read() for dst, src in FILES.items()}
T = r'''import os, shutil, sys
BASE = os.environ.get('P305_BASE', '/opt/central/')
FILES = @@FILES@@
def die(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if not os.path.isdir(BASE) or not os.path.isdir(BASE + 'ops') or not os.path.isdir(BASE + 'deploy'): die('not an /opt/central tree: ' + BASE)
for dst, txt in FILES.items():
    try: compile(txt, dst, 'exec') if dst.endswith('.py') else None
    except SyntaxError as e: die('syntax %s %s' % (dst, e))
changed = 0
for dst, txt in FILES.items():
    p = BASE + dst
    if os.path.exists(p) and open(p, encoding='utf-8').read() == txt: continue
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p): shutil.copy(p, p + '.pre305')
    open(p, 'w', encoding='utf-8').write(txt); changed += 1
os.chmod(BASE + 'ops/web-portal.py', 0o755)
print('APPLY305_OK changed=%d files (web portal package written under web_portal/ + ops/web-portal.py; nothing started, no DB/Caddy change yet)' % changed)
'''
body = T.replace("@@FILES@@", json.dumps(data, ensure_ascii=False))
open(os.path.join(H, "..", "ops", "p305-web-portal-package.py.txt"), "w", encoding="utf-8").write(body)
b = base64.b64encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
open(os.path.join(H, "..", "..", "out", "p305s.txt"), "w").write("cd /opt/central && echo '%s' | base64 -d | xz -d | python3 && python3 ops/web-portal.py --help | head -3\n" % b)
print(len(b))
