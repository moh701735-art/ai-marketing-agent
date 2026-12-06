# -*- coding: utf-8 -*-
import importlib.util, json, os, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H); ROOT = os.path.dirname(os.path.dirname(MOD)); P = os.path.join(os.path.dirname(MOD), "ops", "p331b-tt-pixels-tool.py.txt")
rd = lambda p: open(p, encoding="utf-8").read()
os.environ["SA_SLUG"] = "mohm"
spec = importlib.util.spec_from_file_location("pxl2", os.path.join(MOD, "ops", "tt_pixels_check.py")); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)


def mk(p331=True, tool="OLD page_size tiktok.read_pixels\n"):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); os.makedirs(d + "/ops")
    open(d + "/broker/app/catalog.py", "w").write('Op("tiktok.read_pixels"...)\n' if p331 else "x\n"); open(d + "/ops/tt-pixels-check.py", "w").write(tool); return d
def apply(d): return subprocess.run([sys.executable, P], env={**os.environ, "P331B_BASE": d + "/"}, capture_output=True, text=True)


class Patch(unittest.TestCase):
    def test_replaces_tool_only(self):
        d = mk(); r = apply(d); self.assertIn("APPLY331B_OK", r.stdout, r.stdout + r.stderr); self.assertEqual(rd(d + "/ops/tt-pixels-check.py"), rd(os.path.join(MOD, "ops", "tt_pixels_check.py")))
        self.assertEqual(rd(d + "/ops/tt-pixels-check.py.pre331b"), "OLD page_size tiktok.read_pixels\n"); self.assertEqual(rd(d + "/broker/app/catalog.py"), 'Op("tiktok.read_pixels"...)\n')
    def test_idempotent(self): d = mk(); apply(d); self.assertIn("changed=0", apply(d).stdout)
    def test_fail_closed(self):
        for kw in ({"p331": False}, {"tool": "something else\n"}):
            d = mk(**kw); before = rd(d + "/ops/tt-pixels-check.py"); r = apply(d); self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr); self.assertEqual(rd(d + "/ops/tt-pixels-check.py"), before)
    def test_oneliner(self):
        s = rd(os.path.join(ROOT, "out", "p331bs.txt")); self.assertEqual(s.count("\n"), 1); self.assertNotIn("update.sh", s)


class FakeBroker(BaseHTTPRequestHandler):
    log = []; mode = "pages"
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"]))); FakeBroker.log.append(b["params"])
        pg, ps = b["params"]["page"], b["params"]["page_size"]
        if FakeBroker.mode == "err" or ps > 20: out = {"ok": False, "error": {"class": "bad_request", "platform_code": "40002", "message": "page_size: number must be most 20"}}
        else:
            n = {1: 20, 2: 20, 3: 5}.get(pg, 0) if FakeBroker.mode == "pages" else (3 if pg == 1 else 0)
            out = {"ok": True, "data": {"data": {"pixels": [{"pixel_id": "9%d%02d" % (pg, i), "pixel_name": "P%d-%d" % (pg, i), "events": [{"event_type": "SHOPPING"}]} for i in range(n)], "page_info": {"page": pg}}}}
        raw = json.dumps(out).encode(); self.send_response(200); self.send_header("content-length", str(len(raw))); self.end_headers(); self.wfile.write(raw)


class Pagination(unittest.TestCase):
    def run_py(self, mode, maxpages=3):
        srv = HTTPServer(("127.0.0.1", 0), FakeBroker); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
        FakeBroker.log = []; FakeBroker.mode = mode
        sec = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump({"hmac_keys": {"n8n-runtime": {"key": "c2VjcmV0"}}}, sec); sec.close()
        code = T.PY.replace('"/s.json"', json.dumps(sec.name)).replace(":8080/", ":%d/" % port)
        r = subprocess.run([sys.executable, "-c", code], input=json.dumps({"host": "127.0.0.1", "op": "tiktok.read_pixels", "maxpages": maxpages, "jobs": [{"slug": "mohm", "ctx": "c", "accts": [["111111", "N"]]}]}), capture_output=True, text=True); srv.shutdown()
        self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout.strip().splitlines()[-1])
    def test_pages_until_short_page_and_size_is_20(self):
        res = self.run_py("pages"); self.assertEqual(len(res[0]["pixels"]), 45); self.assertTrue(res[0]["ok"]); self.assertEqual([p["page_size"] for p in FakeBroker.log], [20, 20, 20]); self.assertEqual([p["page"] for p in FakeBroker.log], [1, 2, 3])
    def test_stops_on_first_short_page(self):
        res = self.run_py("short"); self.assertEqual(len(res[0]["pixels"]), 3); self.assertEqual(len(FakeBroker.log), 1)
    def test_max_pages_cap(self):
        res = self.run_py("pages", maxpages=2); self.assertEqual(len(res[0]["pixels"]), 40); self.assertEqual(len(FakeBroker.log), 2)
    def test_error_is_reported_not_raised(self):
        res = self.run_py("err"); self.assertFalse(res[0]["ok"]); self.assertEqual(res[0]["err"]["platform_code"], "40002")


class Report(unittest.TestCase):
    def test_quiet_default_groups_errors_and_hides_empty_accounts(self):
        res = [{"slug": "m", "id": str(i), "name": "n", "ok": False, "err": {"message": "page_size: number must be most 20"}, "pixels": []} for i in range(5)]
        res += [{"slug": "m", "id": "7", "name": "A", "ok": True, "err": None, "pixels": [{"pixel_id": "5", "pixel_name": "X", "events": []}]}, {"slug": "m", "id": "8", "name": "B", "ok": True, "err": None, "pixels": []}]
        o = "\n".join(T.report(res)); self.assertIn("ERRGROUP|5 accounts", o); self.assertIn("PIXEL|5|X", o); self.assertNotIn("ACCOUNT|m|8", o); self.assertIn("accounts=7 with_pixels=1 pixels_total=1 errors=5", o)
        self.assertIn("ACCOUNT|m|8", "\n".join(T.report(res, verbose=True)))
    def test_output_is_ascii_for_ascii_input(self): self.assertTrue("\n".join(T.report([])).isascii())


if __name__ == "__main__": unittest.main()
