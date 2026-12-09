import asyncio, os, subprocess, sys, tempfile, unittest, importlib.util
P = os.path.join(os.path.dirname(__file__), "..", "..", "ops", "p350-tt-cover-suggest-call.py.txt")
SRC = '''class Svc:
    async def call(self, *a, **k): raise AssertionError("self.call must not be used for steps")
    async def f(self, step, video_id):
        sg, fsg = await self.call(step("cover_suggest"), "tiktok.suggest_cover", {"video_id": video_id, "poster_number": 3})
        if not fsg:
            sgl = (sg.get("list") if isinstance(sg, dict) else None) or []
            return sgl
        return fsg
'''
def run(d): return subprocess.run([sys.executable, "-"], input=open(P, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P350_BASE=d + "/"))
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); s.sv = s.d + "/broker/app/service.py"; open(s.sv, "w", encoding="utf-8").write(SRC)
    def test_01_apply_idempotent_marker_and_call_works(s):
        r = run(s.d); s.assertIn("APPLY350_OK video prepare", r.stdout, r.stderr); t = open(s.sv, encoding="utf-8").read(); s.assertEqual(sum(1 for l in t.splitlines() if "p350" in l), 1); s.assertTrue(os.path.exists(s.sv + ".pre350")); s.assertIn("changed=0", run(s.d).stdout)
        spec = importlib.util.spec_from_file_location("sv350", s.sv); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); got = []
        async def step(name, op, prm): got.append((name, op, prm)); return {"list": [{"url": "https://c/x.jpg"}]}, None
        r = asyncio.run(m.Svc().f(step, "V1")); s.assertEqual(r, [{"url": "https://c/x.jpg"}]); s.assertEqual(got, [("cover_suggest", "tiktok.suggest_cover", {"video_id": "V1", "poster_number": 3})])
    def test_02_anchor_failure_writes_nothing(s):
        open(s.sv, "w", encoding="utf-8").write(SRC.replace('"cover_suggest"', '"cover_x"')); r = run(s.d); s.assertIn("cover_suggest anchor count=0", r.stderr); s.assertFalse(os.path.exists(s.sv + ".pre350"))
if __name__ == "__main__": unittest.main()
