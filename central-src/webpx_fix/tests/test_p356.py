import os, subprocess, sys, tempfile, unittest
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
FILES = ("web_portal/actions/web_actions.py", "web_portal/service/launch.py", "web_portal/service/static/webpx.js")
PATCH = os.path.join(R, "central-src/ops/p356-web-pixel-unmade-events.py.txt")
class T(unittest.TestCase):
    def _tree(self, d):
        for f in FILES:
            old = subprocess.run(["git", "show", "0b9d337:central-src/" + f], cwd=R, capture_output=True, text=True, check=True).stdout
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True); open(os.path.join(d, f), "w", encoding="utf-8").write(old)
    def test_patch_reproduces_working_files_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            self._tree(d); env = dict(os.environ, P356_BASE=d + "/")
            r = subprocess.run([sys.executable, PATCH], env=env, capture_output=True, text=True); self.assertIn("APPLY356_OK changed=3", r.stdout, r.stderr)
            for f in FILES:
                self.assertEqual(open(os.path.join(d, f), encoding="utf-8").read(), open(os.path.join(R, "central-src", f), encoding="utf-8").read()); self.assertTrue(os.path.exists(os.path.join(d, f + ".pre356")))
            self.assertIn("changed=0", subprocess.run([sys.executable, PATCH], env=env, capture_output=True, text=True).stdout)
    def test_one_anchor_missing_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            self._tree(d); f = os.path.join(d, FILES[1]); s = open(f, encoding="utf-8").read().replace("pxo.get(\"events\")", "pxo.get(\"evts\")"); open(f, "w", encoding="utf-8").write(s)
            before = {x: open(os.path.join(d, x), encoding="utf-8").read() for x in FILES}
            r = subprocess.run([sys.executable, PATCH], env=dict(os.environ, P356_BASE=d + "/"), capture_output=True, text=True); self.assertNotEqual(r.returncode, 0)
            for x in FILES: self.assertEqual(open(os.path.join(d, x), encoding="utf-8").read(), before[x])
if __name__ == "__main__": unittest.main()
