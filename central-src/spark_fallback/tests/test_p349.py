import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, run_patch
from test_p346 import PS as PS46
OPS = os.path.join(HERE, "..", "..", "ops")
P349 = (os.path.join(OPS, "p349-tt-spark-fallback-error-detail.py.txt"), "P349_BASE", "APPLY349_OK")
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); s.sv = s.d + "/broker/app/service.py"; open(s.sv, "w", encoding="utf-8").write(SRC)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc349", s.sv); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def test_01_apply_idempotent_prereq(s):
        r = run_patch(*P349[:2], s.d) if False else run_patch(P349[0], s.d, P349[1]); s.assertIn("p342 is not applied", r.stderr)
        for p, k, m in PS46: s.assertIn(m, run_patch(p, s.d, k).stdout)
        r = run_patch(P349[0], s.d, P349[1]); s.assertIn("APPLY349_OK", r.stdout, r.stderr); t = open(s.sv, encoding="utf-8").read(); s.assertEqual(sum(1 for l in t.splitlines() if "p349" in l), 1); s.assertTrue(os.path.exists(s.sv + ".pre349")); s.assertIn("changed=0", run_patch(P349[0], s.d, P349[1]).stdout)
    def test_02_exception_detail_reaches_message(s):
        for p, k, m in PS46: run_patch(p, s.d, k)
        run_patch(P349[0], s.d, P349[1]); svc = s.mod().Svc()
        async def boom(*a, **k): raise TypeError("unsupported operand type(s) for +: 'NoneType' and 'str'")
        svc._prepare_video = boom; fk = Fake(); made = {"adgroup_id": "G1"}
        r = asyncio.run(svc._launch_spark("ctx", "acct", {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["SECRETCODE1"]}, fk.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, ADDON))
        m = r[1]["error"]["message"]; s.assertIn("TypeError:unsupported operand", m); s.assertIn("@[(", m); s.assertNotIn("SECRETCODE1", m)
    def test_03_anchor_failure_writes_nothing(s):
        for p, k, m in PS46: run_patch(p, s.d, k)
        t = open(s.sv, encoding="utf-8").read(); open(s.sv, "w", encoding="utf-8").write(t.replace("_e342: _fa", "_e342: _fb")); r = run_patch(P349[0], s.d, P349[1]); s.assertIn("except anchor count=0", r.stderr); s.assertFalse(os.path.exists(s.sv + ".pre349"))
if __name__ == "__main__": unittest.main()
