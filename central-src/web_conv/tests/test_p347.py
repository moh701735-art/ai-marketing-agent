import os, subprocess, sys, tempfile, unittest
P = os.path.join(os.path.dirname(__file__), "..", "..", "ops", "p347-web-conv-no-pages.py.txt")
SRC = '''class Svc:
    async def f(self, p, step, wa):
        if p["objective"] == "sales":
            page = {}
        elif p["objective"] == "traffic":   # p187: حملة الزيارات برابط خارجي، بدون صفحة فورية
            page = {}
        else:
            pages, f = await step("pages"); page = {}
        made = {}
        made["page_title"] = "" if p["objective"] == "traffic" else (str(page.get("title") or "")[:60] if page else ("x" if p["objective"] == "tiktok_dm" else "w" + wa["local"]))
        if p.get("objective") in ("traffic", "web") and p.get("landing_url"):  # p337
            pass
        return page, made
'''
def run(d): return subprocess.run([sys.executable, "-"], input=open(P, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P347_BASE=d + "/"))
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); s.sv = s.d + "/broker/app/service.py"; open(s.sv, "w", encoding="utf-8").write(SRC)
    def test_01_apply_idempotent_backup_marker(s):
        r = run(s.d); s.assertIn("APPLY347_OK web conversions", r.stdout, r.stderr); t = open(s.sv, encoding="utf-8").read()
        s.assertEqual(sum(1 for l in t.splitlines() if "p347" in l), 1); s.assertTrue(os.path.exists(s.sv + ".pre347")); s.assertIn('in ("traffic", "web") else (str(page.get("title")', t)
        s.assertIn("changed=0", run(s.d).stdout)
    def test_02_web_skips_pages_others_unchanged(s):
        import asyncio, importlib.util
        run(s.d); spec = importlib.util.spec_from_file_location("sv347", s.sv); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        calls = []
        async def step(n): calls.append(n); return {"list": []}, None
        for obj, want in (("web", 0), ("traffic", 0), ("whatsapp", 1), ("leads", 1)):
            calls.clear(); r = asyncio.run(m.Svc().f({"objective": obj, "landing_url": "https://x.com"}, step, {"local": "07"}))
            s.assertEqual(len(calls), want, obj)
        page, made = asyncio.run(m.Svc().f({"objective": "web"}, step, {"local": "07"})); s.assertEqual(made["page_title"], "")
    def test_03_requires_p337_and_fail_closed(s):
        open(s.sv, "w", encoding="utf-8").write(SRC.replace("# p337", "# x")); r = run(s.d); s.assertIn("p337 is not applied", r.stderr); s.assertFalse(os.path.exists(s.sv + ".pre347"))
        open(s.sv, "w", encoding="utf-8").write(SRC.replace("# p187", "# q")); r = run(s.d); s.assertIn("pages-stage anchor count=0", r.stderr)
        open(s.sv, "w", encoding="utf-8").write(SRC.replace('"" if p["objective"] == "traffic" else', '"" if True else')); r = run(s.d); s.assertIn("page_title anchor count=0", r.stderr); s.assertEqual(open(s.sv, encoding="utf-8").read(), SRC.replace('"" if p["objective"] == "traffic" else', '"" if True else'))
if __name__ == "__main__": unittest.main()
