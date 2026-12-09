import asyncio, importlib.util, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(__file__)
P342 = os.path.join(HERE, "..", "..", "ops", "p342-tt-spark-addons-fallback.py.txt")
P343 = os.path.join(HERE, "..", "..", "ops", "p343-tt-spark-fallback-identity.py.txt")
sys.path.insert(0, HERE)
from test_p342 import SRC   # نفس شجرة الاختبار (live-shaped)
ADDON_MSG = "Optimization location doesn't support interactive add-ons"
ADDON = (200, {"ok": False, "error": {"class": "bad_request", "message": ADDON_MSG}, "data": {"stage": "ad"}})
def run_patch(path, d, key): return subprocess.run([sys.executable, "-"], input=open(path, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, **{key: d + "/"}))
IDERR = (200, {"ok": False, "error": {"class": "invalid_params", "message": "dm_identity_ambiguous: several identities"}})
class Fake:
    def __init__(s, shape="nested", names=("PostOwner",), url="https://v16.cdn.com/v.mp4", fail_info=False, fail_ad=False, src="user_info"):
        s.calls = []; s.preps = []; s.shape = shape; s.names = names; s.url = url; s.fi = fail_info; s.fa = fail_ad; s.src = src
    async def step(s, name, op, params, idem=None):
        s.calls.append((name, op, params, idem))
        if op == "tiktok.read_video_info":
            if s.fi: return None, (200, {"ok": False, "error": {"message": "read denied"}})
            vi = {"video_id": "v1", "preview_url": s.url}
            ui = {}
            if s.names: ui["tiktok_name"] = s.names[0]
            if len(s.names) > 1: ui["tiktok_unique_id"] = s.names[1]
            if s.src == "user_info":
                if s.shape == "nested": return {"data": {"video_info": vi, "user_info": ui}}, None
                return {"video_info": vi, "user_info": ui}, None
            return {"video_info": dict(vi, user_info=ui)}, None
        if op == "tiktok.create_ad_video":
            return (None, (200, {"ok": False, "error": {"message": "ad failed"}})) if s.fa else ({"ad_ids": ["A1"]}, None)
        raise AssertionError(op)
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def both(s):
        r1 = run_patch(P342, s.d, "P342_BASE"); s.assertIn("APPLY342_OK", r1.stdout, r1.stderr)
        r2 = run_patch(P343, s.d, "P343_BASE"); s.assertIn("APPLY343_OK video fallback", r2.stdout, r2.stderr); return r2
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc343", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, fake, prep, f=ADDON, vid=None, dm_id=None, codes=("SECRETCODE1",), made0=None):
        svc = s.mod().Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}; made.update(made0 or {})
        p = {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": list(codes)}
        r = asyncio.run(svc._launch_spark("ctx", "acct", p, fake.step, made, "idem", vid, dm_id, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, f)); return r, made
    @staticmethod
    def prep_ok(fake, need=None, ids=None):
        async def prep(ctx, ad_account, p, step, made, idem):
            fake.preps.append((p.get("identity_name"), idem, p.get("video_url")))
            return {"video_id": "VID-" + idem, "image_id": "IMG", "identity_id": "ID1", "identity_type": "BC_AUTH_TT", "identity_bc": "BC9"}, None
        return prep
    def test_01_apply_chain_idempotent_marker_backup(s):
        s.both(); sv = s.d + "/broker/app/service.py"; s.assertTrue(os.path.exists(sv + ".pre343")); n = sum(1 for l in open(sv, encoding="utf-8") if "p343" in l)
        s.assertEqual(n, 7, n); s.assertIn("changed=0", run_patch(P343, s.d, "P343_BASE").stdout); s.assertEqual(sum(1 for l in open(sv, encoding="utf-8") if "p342" in l), 3)
    def test_02_requires_p342_and_fail_closed(s):
        sv = s.d + "/broker/app/service.py"; r = run_patch(P343, s.d, "P343_BASE"); s.assertIn("PATCH FAIL (nothing written)", r.stderr); s.assertIn("p342 is not applied", r.stderr); s.assertEqual(open(sv, encoding="utf-8").read(), SRC)
        run_patch(P342, s.d, "P342_BASE"); txt = open(sv, encoding="utf-8").read(); open(sv, "w", encoding="utf-8").write(txt.replace('made["ad_source"] = "video_fallback"', 'made["ad_source"] = "vf"'))
        r = run_patch(P343, s.d, "P343_BASE"); s.assertIn("flow anchor count=0", r.stderr); s.assertFalse(os.path.exists(sv + ".pre343"))
        open(sv, "w", encoding="utf-8").write(txt.replace('return (None, f) if f else (a, None)', 'return (None, f) if f else (a, 1)')); r = run_patch(P343, s.d, "P343_BASE"); s.assertIn("method anchor count=0", r.stderr)
    def test_03_identity_name_is_post_owner_both_shapes(s):
        s.both()
        for shape, src in (("nested", "user_info"), ("flat", "user_info"), ("x", "inner")):
            fk = Fake(shape=shape, src=src); r, made = s.flow(fk, s.prep_ok(fk)); s.assertEqual(r[0], 200, (shape, src)); s.assertEqual(made["ad_source"], "video_fallback"); s.assertEqual([n for n, _, _ in fk.preps], ["PostOwner"])
    def test_04_no_name_keeps_p342_behavior(s):
        s.both(); fk = Fake(names=()); r, made = s.flow(fk, s.prep_ok(fk)); s.assertEqual(r[0], 200); s.assertEqual(fk.preps[0][0], None); s.assertEqual(made["ad_source"], "video_fallback")
    def test_05_second_candidate_name_tried_only_on_identity_failure(s):
        s.both(); fk = Fake(names=("Display Name", "handle99")); seen = []
        async def prep(ctx, ad_account, p, step, made, idem):
            seen.append((p.get("identity_name"), idem))
            if p.get("identity_name") == "Display Name": return None, IDERR
            return {"video_id": "V", "image_id": "I", "identity_id": "ID1", "identity_type": "TT_USER"}, None
        r, made = s.flow(fk, prep); s.assertEqual(r[0], 200); s.assertEqual([n for n, _ in seen], ["Display Name", "handle99"]); s.assertEqual(len({i for _, i in seen}), 2); s.assertEqual(made["ad_source"], "video_fallback")
        s.assertEqual(len([c for c in fk.calls if c[1] == "tiktok.create_ad_video"]), 1)
    def test_06_identity_failure_shows_reason_names_and_keeps_original(s):
        s.both(); fk = Fake(names=("A", "B"))
        async def prep(ctx, ad_account, p, step, made, idem):
            made["identity_wanted"] = p.get("identity_name"); made["identities"] = [{"display_name": "Shop One", "username": "s1"}, "plain-name", {"username": "u3"}]; return None, IDERR
        r, made = s.flow(fk, prep); s.assertEqual(r[0], 200); env = r[1]; s.assertFalse(env["ok"]); m = env["error"]["message"]
        s.assertTrue(m.startswith(ADDON_MSG)); s.assertIn("[video-fallback: prepare_video_failed: dm_identity_ambiguous", m); s.assertIn("wanted=B", m); s.assertIn("available=Shop One, plain-name, u3", m)
        s.assertEqual(env["data"], {"stage": "ad"}); s.assertNotIn("ad_source", made); s.assertEqual([c for c in fk.calls if c[1] == "tiktok.create_ad_video"], []); s.assertNotIn("SECRETCODE1", m); s.assertEqual(env["error"]["class"], "bad_request")
    def test_07_non_identity_prepare_failure_no_retry_but_noted(s):
        s.both(); fk = Fake(names=("A", "B")); n = []
        async def prep(ctx, ad_account, p, step, made, idem): n.append(1); return None, (200, {"ok": False, "error": {"message": "upload denied"}})
        r, made = s.flow(fk, prep); s.assertEqual(len(n), 1); s.assertIn("upload denied", r[1]["error"]["message"]); s.assertTrue(r[1]["error"]["message"].startswith(ADDON_MSG))
    def test_08_other_failure_paths_are_explained(s):
        s.both()
        fk = Fake(fail_info=True); r, _ = s.flow(fk, s.prep_ok(fk)); s.assertIn("read_video_info_failed: read denied", r[1]["error"]["message"])
        fk = Fake(url=""); r, _ = s.flow(fk, s.prep_ok(fk)); s.assertIn("video-fallback: no_video_url", r[1]["error"]["message"])
        fk = Fake(fail_ad=True); r, _ = s.flow(fk, s.prep_ok(fk)); s.assertIn("video-fallback: ad failed", r[1]["error"]["message"])
        fk = Fake(); r, _ = s.flow(fk, s.prep_ok(fk), codes=()); s.assertIn("video-fallback: no_spark_codes", r[1]["error"]["message"])
    def test_09_exception_is_contained_and_named(s):
        s.both(); fk = Fake()
        async def boom(*a, **k): raise RuntimeError("secret detail")
        fk.step = boom; r, made = s.flow(fk, s.prep_ok(fk)); s.assertIn("video-fallback: RuntimeError", r[1]["error"]["message"]); s.assertNotIn("secret detail", r[1]["error"]["message"])
    def test_10_untouched_paths(s):
        s.both(); fk = Fake(); r, made = s.flow(fk, s.prep_ok(fk), f=None); s.assertEqual(r[0], 200); s.assertEqual(made["ad_ids"], ["ORIG"]); s.assertEqual(fk.calls, [])
        other = (200, {"ok": False, "error": {"message": "Invalid parameter budget"}}); r, _ = s.flow(fk, s.prep_ok(fk), f=other); s.assertEqual(r, other)
        for kw in ({"vid": {"video_id": "x"}}, {"dm_id": {"identity_id": "i"}}): r, _ = s.flow(Fake(), s.prep_ok(fk), **kw); s.assertEqual(r, ADDON)
    def test_11_message_capped_and_names_limited(s):
        s.both(); fk = Fake()
        async def prep(ctx, ad_account, p, step, made, idem): made["identities"] = ["n%02d" % i + "x" * 80 for i in range(20)]; return None, (200, {"ok": False, "error": {"message": "dm_identity_ambiguous " + "y" * 3000}})
        r, _ = s.flow(fk, prep); m = r[1]["error"]["message"]; s.assertLessEqual(len(m), 900); s.assertTrue(m.startswith(ADDON_MSG)); s.assertNotIn("n07", m)
if __name__ == "__main__": unittest.main()
