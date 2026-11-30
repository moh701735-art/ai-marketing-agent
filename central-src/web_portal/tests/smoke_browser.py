"""فحص متصفح حقيقي (Chromium/Playwright) للصفحات الأساسية بخادم الموقع الحقيقي + مخزن وهمي: دخول، لوحة، حملاتي، تسجيل، صفحات الحسابات الثلاث.
يفشل لو في خطأ JavaScript/CSP بالـconsole أو صفحة ما انفتحت. الاستعمال:  python3 tests/smoke_browser.py [مجلد لقطات الشاشة]   (يحتاج node + playwright)"""
import os, subprocess, sys, threading, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", ".."))
from http.server import ThreadingHTTPServer
from web_portal.service import app, security as sec
spec = importlib.util.spec_from_file_location("ts", os.path.join(H, "test_service.py")); ts = importlib.util.module_from_spec(spec); spec.loader.exec_module(ts)
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/web-smoke"; os.makedirs(OUT, exist_ok=True)
st = ts.FakeStore(); st.add_user("Client@Acme.com", sec.hash_password("correct-horse-9")); st.launch_on = True
st.pages_list = [{"id": "109876543210", "name": "صفحة بلا إنستغرام", "ig": False}, {"id": "209876543210", "name": "صفحة مع إنستغرام", "ig": True}]      # v53: خيارات أماكن العرض
st.extra_accts = [{"platform": "tiktok", "external_id": "7700000000000000001", "name": "حساب ثاني", "currency": "USD", "enabled": True}, {"platform": "tiktok", "external_id": "7593807340588253185", "name": "تيك", "currency": "IQD", "enabled": True}, {"platform": "meta", "external_id": "act_1419858500253406", "name": "ميتا", "currency": "USD", "enabled": True}, ts.T.SACCT]
srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(st, cookie_secure=False, cfg={**ts.APPCFG, "meta_app_id": "1234567890123", "fb_share": True, "fb_agency_label": "Mohammed AI", "fb_agency_profile": "https://www.facebook.com/mohammed.x", "fb_agency_business": "123456789012345", "fb_help_video": "https://youtu.be/abc123"})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
env = {**os.environ, "NODE_PATH": os.environ.get("NODE_PATH", "/opt/node-tools/node_modules")}
r = subprocess.run(["node", os.path.join(H, "smoke_browser.cjs"), "http://127.0.0.1:%d" % srv.server_address[1], OUT, ts.T.SNID], env=env); sys.exit(r.returncode)
