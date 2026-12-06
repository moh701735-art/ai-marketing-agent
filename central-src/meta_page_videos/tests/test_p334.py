# -*- coding: utf-8 -*-
import importlib.util, json, os, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H); ROOT = os.path.dirname(os.path.dirname(MOD)); P = os.path.join(os.path.dirname(MOD), "ops", "p334-meta-page-raw-tool.py.txt")
rd = lambda p: open(p, encoding="utf-8").read()
spec = importlib.util.spec_from_file_location("mpr", os.path.join(MOD, "ops", "meta_page_raw.py")); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)


def mk(p333=True, tool=None):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app")
    open(d + "/broker/app/catalog.py", "w").write("# p332\n# p333\n" if p333 else "x\n")
    if tool is not None: os.makedirs(d + "/ops"); open(d + "/ops/meta-page-raw.py", "w").write(tool)
    return d
def apply(d): return subprocess.run([sys.executable, P], env={**os.environ, "P334_BASE": d + "/"}, capture_output=True, text=True)


class Patch(unittest.TestCase):
    def test_installs_tool(self):
        d = mk(); r = apply(d); self.assertIn("APPLY334_OK", r.stdout, r.stdout + r.stderr)
        self.assertEqual(rd(d + "/ops/meta-page-raw.py"), rd(os.path.join(MOD, "ops", "meta_page_raw.py"))); self.assertEqual(rd(d + "/broker/app/catalog.py"), "# p332\n# p333\n")
    def test_idempotent_and_backup(self):
        d = mk(); apply(d); self.assertIn("changed=0", apply(d).stdout)
        d = mk(tool="old\n"); apply(d); self.assertEqual(rd(d + "/ops/meta-page-raw.py.pre334"), "old\n")
    def test_fail_closed_without_p333(self):
        d = mk(p333=False); r = apply(d); self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr); self.assertFalse(os.path.exists(d + "/ops/meta-page-raw.py"))
    def test_oneliner(self):
        s = rd(os.path.join(ROOT, "out", "p334s.txt")); self.assertEqual(s.count("\n"), 1); self.assertNotIn("update.sh", s)


class FakeBroker(BaseHTTPRequestHandler):
    log = []; mode = "empty"
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"]))); FakeBroker.log.append((b["op"], b["params"], b["ad_account"]))
        if FakeBroker.mode == "err": out = {"ok": False, "error": {"class": "permission_denied", "platform_code": "10", "message": "(#10) Application does not have permission عربي"}}
        elif FakeBroker.mode == "data":
            out = {"ok": True, "data": {"data": [{"id": "1234567", "permalink_url": "/reel/1234567"}], "paging": {}}}
        else: out = {"ok": True, "data": {"data": [], "paging": {}}}
        raw = json.dumps(out).encode(); self.send_response(200); self.send_header("content-length", str(len(raw))); self.end_headers(); self.wfile.write(raw)


class Run(unittest.TestCase):
    def run_py(self, mode, ops=T.OPS, calls=None):
        srv = HTTPServer(("127.0.0.1", 0), FakeBroker); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
        FakeBroker.log = []; FakeBroker.mode = mode
        sec = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump({"hmac_keys": {"n8n-runtime": {"key": "c2VjcmV0"}}}, sec); sec.close()
        code = T.PY.replace('"/s.json"', json.dumps(sec.name)).replace(":8080/", ":%d/" % port)
        r = subprocess.run([sys.executable, "-c", code], input=json.dumps({"host": "127.0.0.1", "ops": list(ops), "ctx": "c", "acct": "act_1", "pages": [["136965426169925", "P1"], ["102270418076331", "P2"]], "calls": calls or T.CALLS}), capture_output=True, text=True)
        srv.shutdown(); return r
    def test_four_calls_per_page_only_list_ops_and_get_oid(self):
        r = self.run_py("empty"); self.assertEqual(r.returncode, 0, r.stderr); res = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(len(FakeBroker.log), 8); self.assertEqual({o for o, _, _ in FakeBroker.log}, set(T.OPS)); self.assertTrue(all(p["oid"] in ("136965426169925", "102270418076331") and p["limit"] == 5 for _, p, _ in FakeBroker.log))
        self.assertTrue(all(a == "act_1" for _, _, a in FakeBroker.log)); self.assertEqual([c["label"] for c in res[0]["calls"]], ["videos-full", "videos-id", "posts-full", "posts-id"])
    def test_guard_refuses_other_ops(self):
        r = self.run_py("empty", calls=[("x", "meta.create_campaign", {})]); self.assertNotEqual(r.returncode, 0); self.assertIn("op not allowed", r.stderr); self.assertEqual(FakeBroker.log, [])
    def test_verdicts(self):
        for mode, want in (("empty", "NO videos and NO posts"), ("err", "every call failed"), ("data", "data returned: 8 items")):
            r = self.run_py(mode); res = json.loads(r.stdout.strip().splitlines()[-1]); o = "\n".join(T.render(res)); self.assertIn(want, o, o); self.assertTrue(o.isascii(), mode)
        o = "\n".join(T.render(json.loads(self.run_py("err").stdout.strip().splitlines()[-1]))); self.assertIn("class=permission_denied", o); self.assertIn("code=10", o)
    def test_mixed_errors_and_ok_is_not_all_failed(self):
        res = [{"page": "1", "name": "n", "calls": [{"label": "a", "ok": False, "err": {"message": "m"}, "data": None}, {"label": "b", "ok": True, "err": None, "data": {"data": []}}]}]
        o = "\n".join(T.render(res)); self.assertIn("NO videos", o); self.assertIn("1 errors", o)
    def test_unknown_shape_shows_raw_not_crash(self):
        o = "\n".join(T.render([{"page": "1", "name": "", "calls": [{"label": "a", "ok": True, "err": None, "data": {"weird": 1}}]}])); self.assertIn("n=?", o); self.assertIn("RAW|", o)
    def test_nested_list_and_no_calls(self):
        self.assertEqual(len(T.find_list({"data": {"data": [1, 2]}})), 2); self.assertIn("no calls", "\n".join(T.render([])))
    def test_read_only_source(self):
        s = rd(os.path.join(MOD, "ops", "meta_page_raw.py")); self.assertNotIn("create_", s); self.assertNotIn("set_status", s)


if __name__ == "__main__": unittest.main()
