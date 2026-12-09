import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, ADDON_MSG, run_patch
OPS = os.path.join(HERE, "..", "..", "ops")
PS = [(os.path.join(OPS, n), k, m) for n, k, m in (("p342-tt-spark-addons-fallback.py.txt", "P342_BASE", "APPLY342_OK"), ("p343-tt-spark-fallback-identity.py.txt", "P343_BASE", "APPLY343_OK"), ("p344-tt-spark-fallback-identity-match.py.txt", "P344_BASE", "APPLY344_OK"), ("p345-tt-spark-fallback-default-identity.py.txt", "P345_BASE", "APPLY345_OK"), ("p346-tt-spark-fallback-video-url.py.txt", "P346_BASE", "APPLY346_OK"))]
class VFake(Fake):
    def __init__(s, vi_seq, **k): Fake.__init__(s, **k); s.seq = list(vi_seq)
    async def step(s, name, op, params, idem=None):
        if op == "tiktok.read_video_info":
            s.calls.append((name, op, params, idem)); vi = s.seq.pop(0) if len(s.seq) > 1 else s.seq[0]
            return {"data": {"video_info": vi, "user_info": {"tiktok_name": "PostOwner"}}}, None
        return await Fake.step(s, name, op, params, idem)
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def apply_all(s, upto=5):
        for p, k, m in PS[:upto]: r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc346", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, fake):
        async def prep(ctx, ad_account, p, step, made, idem):
            fake.preps.append(p.get("video_url")); return {"video_id": "V", "image_id": "I", "identity_id": "ID1", "identity_type": "TT_USER"}, None
        svc = s.mod().Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        r = asyncio.run(svc._launch_spark("ctx", "acct", {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["C1"]}, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, ADDON)); return r, made
    def test_01_chain_idempotent_prereq_marker(s):
        r = run_patch(PS[4][0], s.d, "P346_BASE"); s.assertIn("p345 is not applied", r.stderr)
        s.apply_all(); sv = s.d + "/broker/app/service.py"; s.assertTrue(os.path.exists(sv + ".pre346")); s.assertEqual(sum(1 for l in open(sv, encoding="utf-8") if "p346" in l), 4); s.assertIn("changed=0", run_patch(PS[4][0], s.d, "P346_BASE").stdout)
    def test_02_known_key_unchanged(s):
        s.apply_all(); fk = VFake([{"video_id": "v1", "preview_url": "http://cdn/x.mp4"}]); r, made = s.flow(fk); s.assertEqual(r[0], 200); s.assertEqual(fk.preps, ["https://cdn/x.mp4"])
    def test_03_other_video_key_is_found_and_images_are_not(s):
        s.apply_all(); fk = VFake([{"video_id": "v1", "cover_url": "https://cdn/c.jpg", "preview_url": "", "play_url": "https://cdn/p.mp4"}]); r, made = s.flow(fk); s.assertEqual(r[0], 200); s.assertEqual(fk.preps, ["https://cdn/p.mp4"])
        fk = VFake([{"video_id": "v1", "cover_url": "https://cdn/c.jpg", "poster_url": "https://cdn/p.png"}]); r, made = s.flow(fk); s.assertFalse(r[1]["ok"]); s.assertIn("no_video_url keys=cover_url,poster_url,video_id", r[1]["error"]["message"]); s.assertEqual(fk.preps, [])
    def test_04_retry_once_when_first_reply_has_no_url(s):
        s.apply_all(); fk = VFake([{"video_id": "v1"}, {"video_id": "v1", "preview_url": "https://cdn/ok.mp4"}]); r, made = s.flow(fk); s.assertEqual(r[0], 200); s.assertEqual(fk.preps, ["https://cdn/ok.mp4"]); s.assertEqual(len([c for c in fk.calls if c[1] == "tiktok.read_video_info"]), 2)
    def test_05_anchor_failure_writes_nothing(s):
        s.apply_all(4); sv = s.d + "/broker/app/service.py"; txt = open(sv, encoding="utf-8").read(); open(sv, "w", encoding="utf-8").write(txt.replace('made["fallback_why"] = "no_video_url"', 'made["fallback_why"] = "x"'))
        r = run_patch(PS[4][0], s.d, "P346_BASE"); s.assertIn("url block anchor count=0", r.stderr); s.assertFalse(os.path.exists(sv + ".pre346"))
if __name__ == "__main__": unittest.main()
