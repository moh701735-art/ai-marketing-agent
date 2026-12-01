"""فحص متصفح حقيقي لصفحات الهبوط (v55): بوابة العميل (قائمة/منشئ/رفع صورة فعلي بالـcanvas/معاينة) + الخدمة العامة (صفحة منتج بعرض الجوال + إرسال طلب حقيقي يوصل المخزن).
يفشل لو في خطأ console/CSP. الاستعمال: python3 tests/smoke_landing.py [مجلد لقطات]   (يحتاج node + playwright)."""
import base64, importlib.util, json, os, struct, subprocess, sys, tempfile, threading, zlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", ".."))
from http.server import ThreadingHTTPServer
from web_portal.service import app, security as sec
sys.path.insert(0, os.path.join(H, "..")); sys.path.insert(0, H)
spec = importlib.util.spec_from_file_location("tl", os.path.join(H, "test_lp_service.py")); tl = importlib.util.module_from_spec(spec); sys.modules["tests.test_service"] = importlib.import_module("test_service"); spec.loader.exec_module(tl)
rs = importlib.util.spec_from_file_location("relay", os.path.join(H, "..", "pages_relay", "relay.py")); R = importlib.util.module_from_spec(rs); rs.loader.exec_module(R)
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/landing-smoke"; os.makedirs(OUT, exist_ok=True)


def png(w=900, h=600):
    rows = b"".join(b"\x00" + b"".join(bytes([x * 255 // w, y * 255 // h, 160]) for x in range(w)) for y in range(h))
    def ch(t, d): c = struct.pack(">I", len(d)) + t + d; return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


data = tempfile.mkdtemp(); R.DATA = data; R.cfg.update(secret="SmokeSecretValue1234567890abc", central="http://127.0.0.1:1", host="pages.example.test")
IMG = png(); pid = tl.PID
R.store_page("dress-abc123", {"title": "فستان صيفي أنيق", "desc": "قماش ممتاز ناعم ومريح لكل المناسبات.", "business": "متجر ندى", "cta": "اطلب الآن", "delivery": "التوصيل لكل المحافظات خلال 2-4 أيام", "phone": "07701234567", "price": 25000, "old_price": 35000, "tpl": 1,
             "bullets": ["قماش قطني", "خياطة متينة", "دفع عند الاستلام"], "govs": ["بغداد", "البصرة"], "ask_district": True, "ask_notes": True}, [{"idx": 1, "mime": "image/png", "b64": base64.b64encode(IMG).decode()}])
relay = R.ThreadingHTTPServer(("127.0.0.1", 0), R.H); relay.daemon_threads = True; threading.Thread(target=relay.serve_forever, daemon=True).start()
st = tl.LpStore(); uid = st.add_user("Client@Acme.com", sec.hash_password("correct-horse-9"))
st.new_n = 7
st.listing = [{"page_id": pid, "slug": "dress-abc123", "status": "published", "title": "فستان صيفي أنيق", "live": True, "new_orders": 1, "orders": 3, "reject_reason": None}]
st.pg[pid] = {"page_id": pid, "slug": "dress-abc123", "status": "draft", "owner": uid, "content": {"title": "فستان صيفي أنيق", "business": "متجر ندى", "desc": "قماش ممتاز", "price": 25000, "old_price": 35000, "govs": ["بغداد", "البصرة"], "bullets": ["قماش قطني"], "tpl": 1, "cta": "اطلب الآن", "delivery": "", "phone": "", "ask_district": True, "ask_notes": True}, "images": [], "reject_reason": None, "live": False}
portal = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(st, cookie_secure=False, cfg=tl.CFG)); portal.daemon_threads = True; threading.Thread(target=portal.serve_forever, daemon=True).start()
png_path = os.path.join(OUT, "product.png"); open(png_path, "wb").write(IMG)
env = {**os.environ, "NODE_PATH": os.environ.get("NODE_PATH", "/opt/node-tools/node_modules")}
r = subprocess.run(["node", os.path.join(H, "smoke_landing.cjs"), "http://127.0.0.1:%d" % portal.server_address[1], "http://127.0.0.1:%d" % relay.server_address[1], OUT, pid, png_path], env=env)
print("orders stored in fake central:", len(st.orders)); sys.exit(r.returncode)
