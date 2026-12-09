import asyncio, importlib.util, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, ADDON_MSG, run_patch
OPS = os.path.join(HERE, "..", "..", "ops")
PS = [(os.path.join(OPS, n), k, m) for n, k, m in (("p342-tt-spark-addons-fallback.py.txt", "P342_BASE", "APPLY342_OK"), ("p343-tt-spark-fallback-identity.py.txt", "P343_BASE", "APPLY343_OK"), ("p344-tt-spark-fallback-identity-match.py.txt", "P344_BASE", "APPLY344_OK"), ("p345-tt-spark-fallback-default-identity.py.txt", "P345_BASE", "APPLY345_OK"))]
REAL = ["سوس (TT_USER)", "Al jood (BC_AUTH_TT, B1)", "Boostpro7 (BC_AUTH_TT, B2)", "شركة DHR للشحن الدولي (BC_AUTH_TT, B3)", "Nadhara (BC_AUTH_TT, B4)", "boostpro7 (BC_AUTH_TT, B5)", "كوزتك وملابس (BC_AUTH_TT, B6)"]
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def apply_all(s, upto=4):
        for p, k, m in PS[:upto]: r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc345", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, fake, idents):
        seen = []
        async def prep(ctx, ad_account, p, step, made, idem):
            nm = p.get("identity_name"); seen.append(nm); made["identities"] = list(idents)
            hit = [i for i in idents if str(i).split(" (")[0] == nm]
            if hit: return {"video_id": "V" + idem, "image_id": "I", "identity_id": "ID1", "identity_type": "TT_USER"}, None
            made["identity_wanted"] = nm; return None, (200, {"ok": False, "error": {"class": "invalid_params", "message": "dm_identity_ambiguous"}})
        svc = s.mod().Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        r = asyncio.run(svc._launch_spark("ctx", "acct", {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["C1"]}, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, ADDON)); return r, made, seen
    def test_01_chain_idempotent_marker_prereq(s):
        r = run_patch(PS[3][0], s.d, "P345_BASE"); s.assertIn("p344 is not applied", r.stderr)
        s.apply_all(); sv = s.d + "/broker/app/service.py"; s.assertTrue(os.path.exists(sv + ".pre345")); s.assertEqual(sum(1 for l in open(sv, encoding="utf-8") if "p345" in l), 3); s.assertIn("changed=0", run_patch(PS[3][0], s.d, "P345_BASE").stdout)
    def test_02_real_account_post_owner_not_linked_uses_the_single_tt_user(s):
        s.apply_all(); fk = Fake(names=("الخبيرة ولدان",)); r, made, seen = s.flow(fk, REAL)
        s.assertEqual(r[0], 200); s.assertEqual(made["ad_source"], "video_fallback"); s.assertEqual(made["fallback_default"], "سوس"); s.assertEqual(seen[-1], "سوس"); s.assertEqual(len([c for c in fk.calls if c[1] == "tiktok.create_ad_video"]), 1)
    def test_03_post_owner_linked_still_wins_over_default(s):
        s.apply_all(); fk = Fake(names=("nadhara",)); r, made, seen = s.flow(fk, REAL); s.assertEqual(r[0], 200); s.assertEqual(made["fallback_picked"], "Nadhara"); s.assertNotIn("fallback_default", made)
    def test_04_zero_or_many_tt_user_keeps_failure_with_reason(s):
        s.apply_all()
        for ids in ([i for i in REAL if "TT_USER" not in i], REAL + ["ثاني (TT_USER)"]):
            fk = Fake(names=("الخبيرة ولدان",)); r, made, seen = s.flow(fk, ids); m = r[1]["error"]["message"]; s.assertFalse(r[1]["ok"]); s.assertTrue(m.startswith(ADDON_MSG)); s.assertIn("dm_identity_ambiguous", m); s.assertNotIn("fallback_default", made)
    def test_05_anchor_failure_writes_nothing(s):
        s.apply_all(3); sv = s.d + "/broker/app/service.py"; txt = open(sv, encoding="utf-8").read(); open(sv, "w", encoding="utf-8").write(txt.replace("_n44 = self._p344_pick(", "_n44 = self._p344_pickX("))
        r = run_patch(PS[3][0], s.d, "P345_BASE"); s.assertIn("pick-call anchor count=0", r.stderr); s.assertFalse(os.path.exists(sv + ".pre345"))
if __name__ == "__main__": unittest.main()
