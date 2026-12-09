import os, subprocess, sys, tempfile, unittest
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
class T(unittest.TestCase):
    def test_patch_reproduces_working_file(self):
        old = subprocess.run(["git", "show", "bbb0c63:central-src/web_portal/service/static/webpx.js"], cwd=R, capture_output=True, text=True, check=True).stdout
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "web_portal/service/static"); os.makedirs(p); f = os.path.join(p, "webpx.js"); open(f, "w", encoding="utf-8").write(old)
            patch = os.path.join(R, "central-src/ops/p355-web-pixel-dev-warning.py.txt")
            env = dict(os.environ, P355_BASE=d + "/")
            r = subprocess.run([sys.executable, patch], env=env, capture_output=True, text=True); self.assertIn("APPLY355_OK changed=1", r.stdout, r.stderr)
            self.assertEqual(open(f, encoding="utf-8").read(), subprocess.run(["git", "show", "0b9d337:central-src/web_portal/service/static/webpx.js"], cwd=R, capture_output=True, text=True, check=True).stdout)
            self.assertTrue(os.path.exists(f + ".pre355"))
            r2 = subprocess.run([sys.executable, patch], env=env, capture_output=True, text=True); self.assertIn("changed=0", r2.stdout)
    def test_anchor_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "web_portal/service/static"); os.makedirs(p); f = os.path.join(p, "webpx.js"); open(f, "w").write("x")
            r = subprocess.run([sys.executable, os.path.join(R, "central-src/ops/p355-web-pixel-dev-warning.py.txt")], env=dict(os.environ, P355_BASE=d + "/"), capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0); self.assertEqual(open(f).read(), "x")
if __name__ == "__main__": unittest.main()
