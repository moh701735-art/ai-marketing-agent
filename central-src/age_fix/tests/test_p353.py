import os, subprocess, sys, tempfile, unittest, importlib.util
H = os.path.dirname(__file__); P = os.path.join(H, "..", "..", "ops", "p353-web-age-both-bounds.py.txt")
LIVE = os.path.join(H, "..", "..", "web_portal", "service", "launch.py")
def run(d): return subprocess.run([sys.executable, "-"], input=open(P, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P353_BASE=d + "/"))
def orig():
    t = open(LIVE, encoding="utf-8").read()
    return t.replace('    if len(ages) == 1: ages.setdefault("age_min", 18); ages.setdefault("age_max", 65)   # p353: الـBroker يطلب الحدين معاً (age_min/age_max: both ints 18..65)\n', "").replace('    if ("age_min" in params) != ("age_max" in params): return "age_range"   # p353: حد واحد يرفضه الـBroker\n', "")
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/web_portal/service"); s.f = s.d + "/web_portal/service/launch.py"; open(s.f, "w", encoding="utf-8").write(orig())
    def test_01_patch_applies_equals_repo_and_is_idempotent(s):
        r = run(s.d); s.assertIn("APPLY353_OK changed=1", r.stdout, r.stderr); got = open(s.f, encoding="utf-8").read()
        s.assertEqual(got.replace("(age_min/age_max: both ints 18..65)", "").replace("# p353: حد واحد يرفضه الـBroker", "# p353").count("p353"), 2); s.assertTrue(os.path.exists(s.f + ".pre353")); s.assertIn("changed=0", run(s.d).stdout)
        s.assertIn('ages.setdefault("age_max", 65)', got); s.assertIn('("age_min" in params) != ("age_max" in params)', got)
    def test_02_anchor_mismatch_writes_nothing(s):
        open(s.f, "w", encoding="utf-8").write(orig().replace("params.update(ages)", "params.update(ages2)", 1)); r = run(s.d); s.assertIn("PATCH FAIL", r.stderr); s.assertFalse(os.path.exists(s.f + ".pre353"))
if __name__ == "__main__": unittest.main()
