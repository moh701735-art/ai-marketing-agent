import asyncio, os, subprocess, sys, tempfile, unittest, importlib.util
P = os.path.join(os.path.dirname(__file__), "..", "..", "ops", "p351-tt-legacy-step-calls.py.txt")
SRC = '''class Svc:
    async def call(self, *a, **k): raise AssertionError("self.call must not be used for steps")
    async def f(self, step, video_id, idem):
        sg2, fsg2 = await self.call(step("cover_suggest"), "tiktok.suggest_cover", {"video_id": video_id, "poster_number": 3})
        im2, fim2 = await self.call(step("cover"), "tiktok.upload_image_url", {"image_url": "https://c/x.jpg", "file_name": "c.jpg"}, f"{idem}-ci2")
        ok, f3 = await step("video_wait", "tiktok.read_ad_video", {"video_ids": [video_id]})
        return sg2, im2, ok
'''
def run(d): return subprocess.run([sys.executable, "-"], input=open(P, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P351_BASE=d + "/"))
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); s.sv = s.d + "/broker/app/service.py"; open(s.sv, "w", encoding="utf-8").write(SRC)
    def test_01_apply_fixes_both_calls_and_is_idempotent(s):
        r = run(s.d); s.assertIn("2 legacy", r.stdout, r.stderr); t = open(s.sv, encoding="utf-8").read(); s.assertNotIn("self.call(step(", t); s.assertEqual(sum(1 for l in t.splitlines() if "p351" in l), 1); s.assertTrue(os.path.exists(s.sv + ".pre351")); s.assertIn("changed=0", run(s.d).stdout)
        spec = importlib.util.spec_from_file_location("sv351", s.sv); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); got = []
        async def step(name, op, prm, idem=None): got.append((name, op, idem)); return {"list": []}, None
        asyncio.run(m.Svc().f(step, "V1", "IDEM")); s.assertEqual(got, [("cover_suggest", "tiktok.suggest_cover", None), ("cover", "tiktok.upload_image_url", "IDEM-ci2"), ("video_wait", "tiktok.read_ad_video", None)])
    def test_02_nothing_to_fix_writes_nothing(s):
        open(s.sv, "w", encoding="utf-8").write(SRC.replace("self.call(step(\"cover_suggest\"), ", "step(\"cover_suggest\", ").replace("self.call(step(\"cover\"), ", "step(\"cover\", "))
        r = run(s.d); s.assertIn("nothing to fix", r.stdout); s.assertFalse(os.path.exists(s.sv + ".pre351"))
    def test_03_too_many_matches_fails_closed(s):
        open(s.sv, "w", encoding="utf-8").write("class S:\n    async def f(s, step):\n" + "".join('        a, b = await s.call(step("x"), "o", {})\n'.replace("s.call", "self.call") for _ in range(9)))
        r = run(s.d); s.assertIn("PATCH FAIL", r.stderr); s.assertFalse(os.path.exists(s.sv + ".pre351"))
    def test_04_syntax_error_writes_nothing(s):
        open(s.sv, "w", encoding="utf-8").write("x = await self.call(step(\"a\"), \"o\", {\n")
        r = run(s.d); s.assertIn("PATCH FAIL", r.stderr); s.assertFalse(os.path.exists(s.sv + ".pre351"))
if __name__ == "__main__": unittest.main()
