import asyncio, importlib.util, os, subprocess, sys, tempfile, unittest
PATCH = os.path.join(os.path.dirname(__file__), "..", "..", "ops", "p342-tt-spark-addons-fallback.py.txt")
SRC = '''
class Svc:
    async def _launch_spark(self, ctx, ad_account, p, step, made, idem, vid, dm_id, text, wa, page, gname, smart_budget, a, f):
        x = 1
        if f:
            return f
        made["ad_ids"] = [str(x) for x in (a.get("ad_ids") or [])][:10]
        if smart_budget:
            made["smart"] = 1
        return 200, {"ok": True, "data": dict(made)}

    async def _prepare_video(self, ctx: str, ad_account: str, p: dict, step, made: dict, idem: str):
        """تجهيز الفيديو"""
        return None, None
'''
ADDON = (200, {"ok": False, "error": {"class": "bad_request", "message": "Optimization location doesn't support interactive add-ons"}, "data": {"stage": "ad"}})
def apply(d, base=None): return subprocess.run([sys.executable, "-"], input=open(PATCH, encoding="utf-8").read(), text=True, capture_output=True, env=dict(os.environ, P342_BASE=d + "/"))
class Fake:
    def __init__(s, info_shape="flat", url="https://v16.cdn.com/v.mp4?x=1", fail_info=False, fail_prep=False, fail_ad=False):
        s.calls = []; s.preps = []; s.shape = info_shape; s.url = url; s.fi = fail_info; s.fp = fail_prep; s.fa = fail_ad
    async def step(s, name, op, params, idem=None):
        s.calls.append((name, op, params, idem))
        if op == "tiktok.read_video_info":
            if s.fi: return None, (200, {"ok": False, "error": {"message": "x"}})
            vi = {"video_id": "v1", "preview_url": s.url}
            return ({"video_info": vi} if s.shape == "flat" else {"data": {"video_info": vi}}), None
        if op == "tiktok.create_ad_video":
            return (None, (200, {"ok": False, "error": {"message": "ad failed"}})) if s.fa else ({"ad_ids": ["A1", "A2"]}, None)
        raise AssertionError(op)
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def run_flow(s, fake, f=ADDON, vid=None, dm_id=None, codes=("C1",), prep_fail=False):
        m = s.mod(); svc = m.Svc()
        async def prep(ctx, ad_account, p, step, made, idem):
            fake.preps.append((p.get("video_url"), idem, p["campaign_name"]))
            if prep_fail: return None, (200, {"ok": False, "error": {"message": "prep"}})
            return {"video_id": "VID-" + idem, "image_id": "IMG", "identity_id": "ID1", "identity_type": "BC_AUTH_TT", "identity_bc": "BC9"}, None
        svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        p = {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": list(codes)}
        r = asyncio.run(svc._launch_spark("ctx", "acct", p, fake.step, made, "idem", vid, dm_id, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, f))
        return r, made
    def test_01_apply_idempotent_backup_marker_count(s):
        r = apply(s.d); s.assertIn("APPLY342_OK Spark", r.stdout, r.stderr); s.assertTrue(os.path.exists(s.d + "/broker/app/service.py.pre342"))
        s.assertEqual(sum(1 for l in open(s.d + "/broker/app/service.py", encoding="utf-8") if "p342" in l), 3); s.assertIn("changed=0", apply(s.d).stdout)
    def test_02_no_failure_unchanged_and_no_calls(s):
        apply(s.d); fk = Fake(); r, made = s.run_flow(fk, f=None); s.assertEqual(r[0], 200); s.assertEqual(made["ad_ids"], ["ORIG"]); s.assertEqual(fk.calls, []); s.assertNotIn("ad_source", made)
    def test_03_addon_rejection_falls_back_to_one_video_ad_on_same_adgroup(s):
        apply(s.d); fk = Fake(); r, made = s.run_flow(fk, codes=("C1", "C2"))
        s.assertEqual(r[0], 200); s.assertEqual(made["ad_source"], "video_fallback"); s.assertTrue(made["spark_addons"]); s.assertEqual(made["ad_ids"], ["A1", "A2"])
        ads = [c for c in fk.calls if c[1] == "tiktok.create_ad_video"]; s.assertEqual(len(ads), 1); creatives = ads[0][2]["creatives"]; s.assertEqual(ads[0][2]["adgroup_id"], "G1"); s.assertEqual(len(creatives), 2)
        x = creatives[0]; s.assertEqual((x["ad_format"], x["identity_type"], x["identity_id"], x["identity_authorized_bc_id"], x["image_ids"], x["page_id"], x["call_to_action"], x["ad_text"]), ("SINGLE_VIDEO", "BC_AUTH_TT", "ID1", "BC9", ["IMG"], "77", "SEND_MESSAGE", "txt"))
        s.assertEqual([c[3] for c in fk.calls if c[1] == "tiktok.read_video_info"], [None, None]); s.assertEqual([c[2] for c in fk.calls if c[1] == "tiktok.read_video_info"], [{"auth_code": "C1"}, {"auth_code": "C2"}])
        s.assertEqual(len({i for _, i, _ in fk.preps}), 2); s.assertEqual(len({c["video_id"] for c in creatives}), 2); s.assertEqual(ads[0][3], "idem-dfb")     # كل رفع بمفتاح idempotency مختلف (وإلا يرجع نفس الفيديو)
        s.assertEqual([u for u, _, _ in fk.preps], ["https://v16.cdn.com/v.mp4?x=1"] * 2)
    def test_04_other_failures_untouched(s):
        apply(s.d); other = (200, {"ok": False, "error": {"message": "Invalid parameter budget"}}); fk = Fake(); r, made = s.run_flow(fk, f=other); s.assertEqual(r, other); s.assertEqual(fk.calls, [])
    def test_05_video_or_dm_objective_never_falls_back(s):
        apply(s.d)
        for kw in ({"vid": {"video_id": "x"}}, {"dm_id": {"identity_id": "i"}}): fk = Fake(); r, _ = s.run_flow(fk, **kw); s.assertEqual(r, ADDON); s.assertEqual(fk.calls, [])
    def test_06_any_fallback_problem_keeps_original_failure(s):
        apply(s.d)
        for fk, kw in ((Fake(fail_info=True), {}), (Fake(url=""), {}), (Fake(url="ftp://x"), {}), (Fake(), {"prep_fail": True}), (Fake(fail_ad=True), {}), (Fake(), {"codes": ()})):
            r, made = s.run_flow(fk, **kw); s.assertEqual(r, ADDON); s.assertNotIn("ad_source", made)
    def test_07_url_normalization_and_nested_shape_and_three_code_cap(s):
        apply(s.d); fk = Fake(info_shape="nested", url="http://v16.cdn.com/a.mp4"); r, made = s.run_flow(fk, codes=("C1", "C2", "C3", "C4", "C5")); s.assertEqual(r[0], 200)
        s.assertEqual({u for u, _, _ in fk.preps}, {"https://v16.cdn.com/a.mp4"}); s.assertEqual(len(fk.preps), 3)
        fk2 = Fake(url="//v16.cdn.com/b.mp4"); s.run_flow(fk2); s.assertEqual(fk2.preps[0][0], "https://v16.cdn.com/b.mp4")
    def test_08_exception_inside_fallback_is_contained(s):
        apply(s.d); m = s.mod(); fk = Fake()
        async def boom(*a, **k): raise RuntimeError("x")
        fk.step = boom; r, made = s.run_flow(fk); s.assertEqual(r, ADDON)
    def test_09_missing_anchor_writes_nothing(s):
        open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write("x = 1\n"); r = apply(s.d); s.assertIn("PATCH FAIL (nothing written)", r.stderr); s.assertEqual(open(s.d + "/broker/app/service.py").read(), "x = 1\n")
        open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC.replace('        if smart_budget:\n', '        if smart_budget2:\n')); r = apply(s.d); s.assertIn("ad-stage anchor count=0", r.stderr); s.assertFalse(os.path.exists(s.d + "/broker/app/service.py.pre342"))
    def test_10_is_addon_regex_variants(s):
        apply(s.d); S = s.mod().Svc
        for m in ("interactive add-ons", "Interactive Add-Ons", "interactive_add_ons", "interactive addon"): s.assertTrue(S._p341_is_addon((200, {"error": {"message": m}})), m)
        for bad in ("budget", "", None): s.assertFalse(S._p341_is_addon((200, {"error": {"message": bad}})))
        s.assertFalse(S._p341_is_addon(None)); s.assertFalse(S._p341_is_addon("x"))
if __name__ == "__main__": unittest.main()
