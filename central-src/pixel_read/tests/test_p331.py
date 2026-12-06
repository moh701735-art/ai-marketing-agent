# -*- coding: utf-8 -*-
import importlib.util, os, subprocess, sys, tempfile, unittest, json
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H); ROOT = os.path.dirname(os.path.dirname(MOD)); P = os.path.join(os.path.dirname(MOD), "ops", "p331-tt-read-pixels.py.txt")
def load(name, p):
    s = importlib.util.spec_from_file_location(name, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
rd = lambda p: open(p, encoding="utf-8").read()
CAT = '''
class P:
    def __init__(self, kind, **k): self.kind = kind; self.k = k
class Op:
    def __init__(self, name, platform, method, path, **k): self.name = name; self.platform = platform; self.method = method; self.path = path; self.k = k
OPS = {}
def _reg(*ops):
    for o in ops: OPS[o.name] = o
_reg(
    Op("tiktok.read_languages", "tiktok", "GET", "/tool/language/", bearer=False, advertiser_param="advertiser_id", params={}),
    @@CAMP@@
)
'''
def mk(camps=1):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); os.makedirs(d + "/ops"); open(d + "/ops/tt-accounts-check.py", "w").write("x=1\n")
    c = CAT.replace("@@CAMP@@", "\n    ".join('Op("tiktok.read_campaigns", "tiktok", "GET", "/campaign/get/", bearer=False, advertiser_param="advertiser_id", params={}),' for _ in range(camps)))
    open(d + "/broker/app/catalog.py", "w").write(c); return d
def apply(d): return subprocess.run([sys.executable, P], env={**os.environ, "P331_BASE": d + "/"}, capture_output=True, text=True)
tool = None
def T():
    global tool
    if tool is None:
        os.environ["SA_SLUG"] = "mohm"; tool = load("pxl", os.path.join(MOD, "ops", "tt_pixels_check.py"))
    return tool


class Patch(unittest.TestCase):
    def test_adds_read_only_op_and_tool(self):
        d = mk(); r = apply(d); self.assertIn("APPLY331_OK", r.stdout, r.stdout + r.stderr)
        cat = load("c1", d + "/broker/app/catalog.py"); op = cat.OPS["tiktok.read_pixels"]
        self.assertEqual((op.method, op.path), ("GET", "/pixel/list/")); self.assertEqual(op.k["advertiser_param"], "advertiser_id"); self.assertFalse(op.k.get("write", False))
        self.assertEqual(sorted(op.k["params"]), ["page", "page_size"]); self.assertEqual(op.k["params"]["page_size"].k["hi"], 100)
        self.assertIn("tiktok.read_languages", cat.OPS); self.assertIn("tiktok.read_campaigns", cat.OPS)
        self.assertTrue(os.path.exists(d + "/broker/app/catalog.py.pre331")); self.assertTrue(os.access(d + "/ops/tt-pixels-check.py", os.X_OK))
    def test_idempotent(self): d = mk(); apply(d); self.assertIn("changed=0", apply(d).stdout)
    def test_fail_closed_on_anchor_count(self):
        for n in (0, 2):
            d = mk(n); before = rd(d + "/broker/app/catalog.py"); r = apply(d); self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr)
            self.assertEqual(rd(d + "/broker/app/catalog.py"), before); self.assertFalse(os.path.exists(d + "/ops/tt-pixels-check.py"))
    def test_requires_p203b_tool(self):
        d = mk(); os.remove(d + "/ops/tt-accounts-check.py"); self.assertIn("PATCH FAIL", apply(d).stdout + apply(d).stderr)
    def test_no_write_op_added(self):
        d = mk(); apply(d); self.assertNotIn("write=True", rd(d + "/broker/app/catalog.py").split("p331")[1].split("\n")[0])
    def test_oneliners(self):
        s = rd(os.path.join(ROOT, "out", "p331s.txt")); self.assertEqual(s.count("\n"), 1); self.assertIn("bash deploy/update.sh", s)
        self.assertIn("python3 ops/tt-pixels-check.py", rd(os.path.join(ROOT, "out", "p331r.txt")))


class Tool(unittest.TestCase):
    def test_find_pixels_shapes(self):
        t = T(); self.assertEqual(t.find_pixels({"data": {"pixels": [{"pixel_id": "1"}]}}), [{"pixel_id": "1"}]); self.assertEqual(t.find_pixels({"list": []}), [])
        self.assertIsNone(t.find_pixels({"x": 1}))
    def test_render_ascii_lines_with_events_and_fields(self):
        t = T(); px = [{"pixel_id": "700123", "pixel_name": "Shop Pixel", "pixel_setup_mode": "MANUAL_SETUP", "status": "ACTIVE", "events": [{"event_type": "SHOPPING", "event_custom_name": "Purchase", "statistic_type": "ACTIVE"}]}]
        o = "\n".join(t.render("mohm", "7593807340588253185", "boostpro13", True, None, px))
        for s in ("ACCOUNT|mohm|7593807340588253185", "PIXELS|1", "PIXEL|700123|Shop Pixel|mode=MANUAL_SETUP|status=ACTIVE|events=1", "EVENT|700123|event_type=SHOPPING", "FIELDS|pixel_id,pixel_name"): self.assertIn(s, o)
    def test_render_zero_and_error(self):
        t = T(); self.assertIn("PIXELS|0", "\n".join(t.render("a", "1", "n", True, None, []))); self.assertIn("ERR|", "\n".join(t.render("a", "1", "n", False, {"message": "no permission"}, None)))
    def test_tool_only_calls_read_op_and_has_no_write_path(self):
        s = rd(os.path.join(MOD, "ops", "tt_pixels_check.py")); self.assertIn('OP = "tiktok.read_pixels"', s)
        for bad in ("create_", "set_campaign_status", "launch", "update_", "delete"): self.assertNotIn(bad, s.split("PY = r")[1].split("def main")[0], bad)


if __name__ == "__main__": unittest.main()
