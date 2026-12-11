import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, run_patch
from test_p346 import PS, VFake
P357 = os.path.join(HERE, "..", "..", "ops", "p357-tt-spark-plain-video-consent.py.txt")
SPARK = '''
def validate(params, allowed_countries=None):
    allowed = {"objective", "interest_count", "interest_ids", "interest_names", "countries"}
    iid = params.get("interest_ids")
    if iid is not None and not isinstance(iid, list):
        return None, "interest_ids must be a list"
    return params, None
'''


class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app")
        open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC); open(s.d + "/broker/app/spark.py", "w", encoding="utf-8").write(SPARK)
        for p, k, m in PS: r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
    def mod(s, n="service", tag="x"):
        spec = importlib.util.spec_from_file_location(tag, s.d + "/broker/app/%s.py" % n); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, extra):
        fake = VFake([{"video_id": "v1", "preview_url": "https://cdn/x.mp4"}])
        async def prep(ctx, ad_account, p, step, made, idem):
            fake.preps.append(p.get("video_url")); return {"video_id": "V", "image_id": "I", "identity_id": "ID1", "identity_type": "TT_USER"}, None
        svc = s.mod("service", "svc357").Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        p = {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["C1"], **extra}
        r = asyncio.run(svc._launch_spark("ctx", "acct", p, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, ADDON)); return r, made, fake
    def test_01_apply_idempotent_and_backups(s):
        r = run_patch(P357, s.d, "P357_BASE"); s.assertIn("APPLY357_OK", r.stdout, r.stderr)
        for n in ("service", "spark"): s.assertTrue(os.path.exists(s.d + "/broker/app/%s.py.pre357" % n))
        s.assertIn("changed=0", run_patch(P357, s.d, "P357_BASE").stdout)
        sv = open(s.d + "/broker/app/service.py", encoding="utf-8").read(); s.assertEqual(sv.count("p357"), 1)
    def test_01b_already_applied_under_old_number_is_recognised(s):
        r = run_patch(P357, s.d, "P357_BASE"); s.assertIn("APPLY357_OK", r.stdout)
        sv = s.d + "/broker/app/service.py"; t = open(sv, encoding="utf-8").read().replace("p357", "p348"); open(sv, "w", encoding="utf-8").write(t)      # نسخة طُبّقت سابقاً بالرقم القديم
        r = run_patch(P357, s.d, "P357_BASE"); s.assertIn("changed=0", r.stdout, r.stderr)
    def test_02_absent_keeps_legacy_fallback(s):
        run_patch(P357, s.d, "P357_BASE"); r, made, fk = s.flow({}); s.assertEqual(r[0], 200); s.assertEqual(made.get("ad_source"), "video_fallback"); s.assertEqual(fk.preps, ["https://cdn/x.mp4"])
    def test_03_false_blocks_fallback_and_keeps_real_error(s):
        run_patch(P357, s.d, "P357_BASE"); r, made, fk = s.flow({"allow_plain_video": False})
        s.assertFalse(r[1]["ok"]); s.assertIn("interactive add-ons", r[1]["error"]["message"]); s.assertEqual(fk.preps, []); s.assertNotIn("ad_source", made)
        s.assertFalse([c for c in fk.calls if c[1] == "tiktok.create_ad_video"])      # ما انخلق إعلان بديل
    def test_04_true_allows_fallback(s):
        run_patch(P357, s.d, "P357_BASE"); r, made, fk = s.flow({"allow_plain_video": True}); s.assertEqual(r[0], 200); s.assertEqual(made.get("ad_source"), "video_fallback")
    def test_05_spark_validate_accepts_bool_only(s):
        run_patch(P357, s.d, "P357_BASE"); sp = s.mod("spark", "spk357")
        s.assertIsNone(sp.validate({"allow_plain_video": True})[1]); s.assertIsNone(sp.validate({"allow_plain_video": False})[1]); s.assertIsNone(sp.validate({})[1])
        s.assertEqual(sp.validate({"allow_plain_video": "yes"})[1], "allow_plain_video must be a boolean")
        s.assertIn('"allow_plain_video"', open(s.d + "/broker/app/spark.py", encoding="utf-8").read())
    def test_06_prereq_and_anchor_failures_write_nothing(s):
        d2 = tempfile.mkdtemp(); os.makedirs(d2 + "/broker/app"); open(d2 + "/broker/app/service.py", "w", encoding="utf-8").write(SRC); open(d2 + "/broker/app/spark.py", "w", encoding="utf-8").write(SPARK)
        r = run_patch(P357, d2, "P357_BASE"); s.assertIn("p342 is not applied", r.stderr)
        sk = s.d + "/broker/app/spark.py"; open(sk, "w", encoding="utf-8").write(SPARK.replace('"interest_names", ', ""))
        r = run_patch(P357, s.d, "P357_BASE"); s.assertIn("spark allowed-set anchor count=0", r.stderr); s.assertFalse(os.path.exists(s.d + "/broker/app/service.py.pre357"))
if __name__ == "__main__": unittest.main()
