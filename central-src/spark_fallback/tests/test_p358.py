import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, run_patch
from test_p346 import PS
from test_p357 import SPARK
P357 = os.path.join(HERE, "..", "..", "ops", "p357-tt-spark-plain-video-consent.py.txt")
P358 = os.path.join(HERE, "..", "..", "ops", "p358-tt-spark-skip-addon-codes.py.txt")
SRC58 = SRC.replace("        x = 1\n", "        x = 1\n        cre = []\n        cre.extend(p.get('_cre') or [])\n", 1)      # الأصلي يبني cre قبل نقطة الإدراج


class CFake(Fake):
    """create_ad: كل إعلان فيه tiktok_item_id بقائمة bad يُرفض بخطأ الإضافات؛ الطلب المجمّع يُرفض إذا فيه أي bad."""
    def __init__(s, bad=()): Fake.__init__(s); s.bad = set(bad)
    async def step(s, name, op, params, idem=None):
        if op == "tiktok.create_ad":
            s.calls.append((name, op, params, idem)); xs = params["creatives"]
            if any(x["tiktok_item_id"] in s.bad for x in xs): return None, ADDON
            return {"ad_ids": ["AD-" + x["tiktok_item_id"] for x in xs]}, None
        return await Fake.step(s, name, op, params, idem)


class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app")
        open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC58); open(s.d + "/broker/app/spark.py", "w", encoding="utf-8").write(SPARK)
        for p, k, m in PS: r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
        r = run_patch(P357, s.d, "P357_BASE"); s.assertIn("APPLY357_OK", r.stdout, r.stderr)
    def flow(s, bad, extra=None, n=4, f=ADDON):
        fake = CFake(bad); svc = s.mod().Svc(); made = {"adgroup_id": "G1"}
        p = {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["C%d" % i for i in range(1, n + 1)], "allow_plain_video": False, "_cre": [{"tiktok_item_id": "I%d" % i} for i in range(1, n + 1)], **(extra or {})}
        r = asyncio.run(svc._launch_spark("ctx", "acct", p, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, f)); return r, made, fake
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc358", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def test_01_apply_idempotent_backup(s):
        r = run_patch(P358, s.d, "P358_BASE"); s.assertIn("APPLY358_OK", r.stdout, r.stderr); s.assertTrue(os.path.exists(s.d + "/broker/app/service.py.pre358"))
        s.assertIn("changed=0", run_patch(P358, s.d, "P358_BASE").stdout); s.assertEqual(open(s.d + "/broker/app/service.py", encoding="utf-8").read().count("p358:"), 1)
    def test_02_skips_rejected_codes_and_launches_rest(s):
        run_patch(P358, s.d, "P358_BASE"); r, made, fk = s.flow({"I2", "I4"})
        s.assertEqual(r[0], 200); s.assertTrue(r[1]["ok"]); s.assertEqual(made["ad_ids"], ["AD-I1", "AD-I3"]); s.assertEqual(made["skipped_codes"], [2, 4])
        s.assertEqual(len({c[3] for c in fk.calls if c[1] == "tiktok.create_ad"}), 4); s.assertTrue(all(c[2]["adgroup_id"] == "G1" for c in fk.calls))      # مفاتيح idem مختلفة وبنفس المجموعة
    def test_03_all_rejected_keeps_original_error(s):
        run_patch(P358, s.d, "P358_BASE"); r, made, _ = s.flow({"I1", "I2"}, n=2)
        s.assertFalse(r[1]["ok"]); s.assertIn("interactive add-ons", r[1]["error"]["message"]); s.assertNotIn("skipped_codes", made)
    def test_04_legacy_callers_and_single_code_unchanged(s):
        run_patch(P358, s.d, "P358_BASE")
        r, made, fk = s.flow({"I1"}, n=1); s.assertFalse(r[1]["ok"]); s.assertEqual([c for c in fk.calls if c[1] == "tiktok.create_ad"], [])      # كود واحد: لا تقسيم
        r, made, fk = s.flow({"I2"}, extra={"allow_plain_video": None}); s.assertEqual([c for c in fk.calls if c[1] == "tiktok.create_ad"], [])      # تليجرام (بدون allow_plain_video=False): مسار قديم
    def test_05_no_addon_error_no_split(s):
        run_patch(P358, s.d, "P358_BASE"); r, made, fk = s.flow({"I2"}, f=(200, {"ok": False, "error": {"message": "budget too low"}}))
        s.assertFalse(r[1]["ok"]); s.assertEqual([c for c in fk.calls if c[1] == "tiktok.create_ad"], [])
    def test_06_prereq_and_anchor_failures_write_nothing(s):
        d2 = tempfile.mkdtemp(); os.makedirs(d2 + "/broker/app"); open(d2 + "/broker/app/service.py", "w", encoding="utf-8").write(SRC58)
        r = run_patch(P358, d2, "P358_BASE"); s.assertIn("p357 is not applied", r.stderr); s.assertFalse(os.path.exists(d2 + "/broker/app/service.py.pre358"))
if __name__ == "__main__": unittest.main()
