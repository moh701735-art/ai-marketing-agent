import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, run_patch
from test_p346 import PS as PS46
OPS = os.path.join(HERE, "..", "..", "ops")
PS = PS46 + [(os.path.join(OPS, "p348-tt-spark-fallback-scan.py.txt"), "P348_BASE", "APPLY348_OK")]
class RFake(Fake):
    def __init__(s, replies, **k): Fake.__init__(s, **k); s.replies = list(replies)
    async def step(s, name, op, params, idem=None):
        if op == "tiktok.read_video_info":
            s.calls.append((name, op, params, idem)); return (s.replies.pop(0) if len(s.replies) > 1 else s.replies[0]), None
        return await Fake.step(s, name, op, params, idem)
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def apply_all(s, upto=6):
        for p, k, m in PS[:upto]: r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc348", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, fake):
        async def prep(ctx, ad_account, p, step, made, idem):
            fake.preps.append(p.get("video_url")); return {"video_id": "V", "image_id": "I", "identity_id": "ID1", "identity_type": "TT_USER"}, None
        svc = s.mod().Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        r = asyncio.run(svc._launch_spark("ctx", "acct", {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["C1"]}, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, ADDON)); return r, made
    def test_01_chain_prereq_idempotent_marker(s):
        s.apply_all(5); r = run_patch(PS[5][0], s.d, "P348_BASE"); s.assertIn("APPLY348_OK video fallback", r.stdout, r.stderr)
        sv = s.d + "/broker/app/service.py"; s.assertTrue(os.path.exists(sv + ".pre348")); s.assertEqual(sum(1 for l in open(sv, encoding="utf-8") if "p348" in l), 5); s.assertIn("changed=0", run_patch(PS[5][0], s.d, "P348_BASE").stdout)
    def test_02_requires_p346(s):
        s.apply_all(4); r = run_patch(PS[5][0], s.d, "P348_BASE"); s.assertIn("p346 is not applied", r.stderr)
    def test_03_unexpected_shape_url_found_deep(s):
        s.apply_all()
        for rep in ({"data": {"list": [{"info": {"video": {"play_url": "http://cdn/v.mp4"}}}]}}, {"videos": [{"video_url": "https://cdn/v.mp4", "cover_url": "https://cdn/c.jpg"}]}):
            fk = RFake([dict(rep, user_info={"tiktok_name": "PostOwner"})]); r, made = s.flow(fk); s.assertEqual(r[0], 200, rep); s.assertEqual(fk.preps, ["https://cdn/v.mp4"])
    def test_04_only_images_fails_with_key_names(s):
        s.apply_all(); fk = RFake([{"data": {"avatar_url": "https://a/x.png", "cover_url": "https://a/c.jpg"}}]); r, made = s.flow(fk)
        s.assertFalse(r[1]["ok"]); m = r[1]["error"]["message"]; s.assertIn("no_video_url top=data", m); s.assertIn("data=avatar_url,cover_url", m); s.assertNotIn("https://a", m)
    def test_05_empty_reply_reports_empty_keys(s):
        s.apply_all(); fk = RFake([{}]); r, made = s.flow(fk); s.assertIn("no_video_url top= data= vi=", r[1]["error"]["message"])
    def test_06_anchor_failure_writes_nothing(s):
        s.apply_all(5); sv = s.d + "/broker/app/service.py"; t = open(sv, encoding="utf-8").read(); open(sv, "w", encoding="utf-8").write(t.replace("url = self._p346_url(vi2)", "url = self._p346_url(vi3)"))
        r = run_patch(PS[5][0], s.d, "P348_BASE"); s.assertIn("anchor b count=0", r.stderr); s.assertFalse(os.path.exists(sv + ".pre348"))
if __name__ == "__main__": unittest.main()
