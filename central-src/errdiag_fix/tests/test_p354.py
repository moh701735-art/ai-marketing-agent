import os, subprocess, sys, tempfile, unittest
H = os.path.dirname(__file__); P = os.path.join(H, "..", "..", "ops", "p354-web-errdiag-pixel.py.txt"); LIVE = os.path.join(H, "..", "..", "web_portal", "service", "errdiag.py")
def run(d): return subprocess.run([sys.executable, "-"], input=open(P, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P354_BASE=d + "/"))
def orig():
    t = open(LIVE, encoding="utf-8").read(); i = t.index("def _vals("); j = t.index("def _country_text"); k = t.index('    ("pixel_event"'); k2 = t.index("\n", k) + 1
    old = 'def _hay(message, result):\n    try: r = json.dumps(result, ensure_ascii=False, default=str) if result else ""\n    except Exception: r = str(result)\n    return ("%s %s" % (message or "", r)).lower()\n\n\n'
    return (t[:i] + old + t[j:]).replace(t[k:k2], "")
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/web_portal/service"); s.f = s.d + "/web_portal/service/errdiag.py"; open(s.f, "w", encoding="utf-8").write(orig())
    def test_01_apply_equals_repo_and_idempotent(s):
        r = run(s.d); s.assertIn("APPLY354_OK changed=1", r.stdout, r.stderr); s.assertEqual(open(s.f, encoding="utf-8").read(), open(LIVE, encoding="utf-8").read()); s.assertTrue(os.path.exists(s.f + ".pre354")); s.assertIn("changed=0", run(s.d).stdout)
    def test_02_anchor_mismatch_writes_nothing(s):
        open(s.f, "w", encoding="utf-8").write(orig().replace("def _hay(", "def _hay2(")); r = run(s.d); s.assertIn("PATCH FAIL", r.stderr); s.assertFalse(os.path.exists(s.f + ".pre354"))
if __name__ == "__main__": unittest.main()
