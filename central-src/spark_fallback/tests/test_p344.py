import asyncio, importlib.util, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(__file__); sys.path.insert(0, HERE)
from test_p342 import SRC
from test_p343 import Fake, ADDON, ADDON_MSG, run_patch
OPS = os.path.join(HERE, "..", "..", "ops")
P342, P343, P344 = (os.path.join(OPS, n) for n in ("p342-tt-spark-addons-fallback.py.txt", "p343-tt-spark-fallback-identity.py.txt", "p344-tt-spark-fallback-identity-match.py.txt"))
IDENTS = ["سوس (TT_USER)", "Al jood (BC_AUTH_TT, BC1)", "الخبيرة ولدان 🌸 (BC_AUTH_TT, BC2)", "Boostpro7 Official (BC_AUTH_TT, BC3)", "DHR مكتب (BC_AUTH_TT, BC4)"]
class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); os.makedirs(s.d + "/broker/app"); open(s.d + "/broker/app/service.py", "w", encoding="utf-8").write(SRC)
    def all3(s):
        for p, k, m in ((P342, "P342_BASE", "APPLY342_OK"), (P343, "P343_BASE", "APPLY343_OK"), (P344, "P344_BASE", "APPLY344_OK")):
            r = run_patch(p, s.d, k); s.assertIn(m, r.stdout, r.stderr)
    def mod(s):
        spec = importlib.util.spec_from_file_location("svc344", s.d + "/broker/app/service.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    def flow(s, fake, idents=IDENTS, f=ADDON):
        seen = []
        async def prep(ctx, ad_account, p, step, made, idem):
            nm = p.get("identity_name"); seen.append((nm, idem)); made["identities"] = list(idents)
            hit = [i for i in idents if (i.get("display_name") or i.get("username") if isinstance(i, dict) else str(i).split(" (")[0]) == nm]
            if hit: return {"video_id": "V" + idem, "image_id": "I", "identity_id": "ID1", "identity_type": "BC_AUTH_TT", "identity_bc": "BC9"}, None
            made["identity_wanted"] = nm; return None, (200, {"ok": False, "error": {"class": "invalid_params", "message": "dm_identity_ambiguous"}})
        svc = s.mod().Svc(); svc._prepare_video = prep; made = {"adgroup_id": "G1"}
        r = asyncio.run(svc._launch_spark("ctx", "acct", {"objective": "whatsapp", "campaign_name": "camp", "spark_codes": ["SECRETCODE1"]}, fake.step, made, "idem", None, None, "txt", True, {"page_id": 77}, "gname", False, {"ad_ids": ["ORIG"]}, f)); return r, made, seen
    def test_01_apply_chain_idempotent_marker_prereq(s):
        r = run_patch(P344, s.d, "P344_BASE"); s.assertIn("p343 is not applied", r.stderr)
        s.all3(); sv = s.d + "/broker/app/service.py"; s.assertTrue(os.path.exists(sv + ".pre344")); s.assertEqual(sum(1 for l in open(sv, encoding="utf-8") if "p344" in l), 3); s.assertIn("changed=0", run_patch(P344, s.d, "P344_BASE").stdout)
    def test_02_word_order_emoji_variants_match_and_retry_with_exact_name(s):
        s.all3()
        for wanted in ("ولدان الخبيره", "الخبيرة ولدان", "ولدان الخبيرة 💎"):
            fk = Fake(names=(wanted,)); r, made, seen = s.flow(fk); s.assertEqual(r[0], 200, wanted); s.assertEqual(made["ad_source"], "video_fallback"); s.assertEqual(made["fallback_picked"], "الخبيرة ولدان 🌸")
            s.assertEqual(seen[-1][0], "الخبيرة ولدان 🌸"); s.assertEqual(len({i for _, i in seen}), len(seen)); s.assertEqual(len([c for c in fk.calls if c[1] == "tiktok.create_ad_video"]), 1)
    def test_03_contains_match(s):
        s.all3(); fk = Fake(names=("boostpro7",)); r, made, seen = s.flow(fk); s.assertEqual(r[0], 200); s.assertEqual(made["fallback_picked"], "Boostpro7 Official")
    def test_04_ambiguous_or_unknown_stays_failure_with_reason(s):
        s.all3(); two = ["Shop Alpha (TT_USER)", "Shop Beta (BC_AUTH_TT, B)"]
        for fk, ids in ((Fake(names=("Shop",)), two), (Fake(names=("Totally Different",)), IDENTS)):
            r, made, seen = s.flow(fk, idents=ids); m = r[1]["error"]["message"]; s.assertFalse(r[1]["ok"]); s.assertTrue(m.startswith(ADDON_MSG)); s.assertIn("dm_identity_ambiguous", m); s.assertNotIn("fallback_picked", made); s.assertEqual(len(seen), 1)
    def test_05_same_display_name_two_types_is_one_candidate(s):
        s.all3(); ids = ["Foo Bar (TT_USER)", "Foo Bar (BC_AUTH_TT, B1)"]; fk = Fake(names=("foo  bar!",)); r, made, seen = s.flow(fk, idents=ids); s.assertEqual(r[0], 200); s.assertEqual(made["fallback_picked"], "Foo Bar")
    def test_06_dict_shaped_identities_and_no_extra_attempt_when_ok_or_non_identity(s):
        s.all3(); fk = Fake(names=("al jood",)); r, made, seen = s.flow(fk, idents=[{"display_name": "Al jood"}, {"username": "other"}]); s.assertEqual(r[0], 200); s.assertEqual(made["fallback_picked"], "Al jood")
        fk = Fake(names=("Al jood",)); r, made, seen = s.flow(fk); s.assertEqual(r[0], 200); s.assertNotIn("fallback_picked", made); s.assertEqual(len(seen), 1)
        fk = Fake(names=("x",)); svc = s.mod().Svc(); n = []
        async def prep(*a, **k): n.append(1); return None, (200, {"ok": False, "error": {"message": "upload denied"}})
        svc._prepare_video = prep; made = {"adgroup_id": "G1", "identities": IDENTS}; asyncio.run(svc._launch_spark("c", "a", {"objective": "whatsapp", "campaign_name": "c", "spark_codes": ["C"]}, fk.step, made, "i", None, None, "t", True, None, "g", False, {"ad_ids": []}, ADDON)); s.assertEqual(len(n), 1)
    def test_07_anchor_failures_write_nothing(s):
        for p, k in ((P342, "P342_BASE"), (P343, "P343_BASE")): run_patch(p, s.d, k)
        sv = s.d + "/broker/app/service.py"; txt = open(sv, encoding="utf-8").read(); open(sv, "w", encoding="utf-8").write(txt.replace('made["fallback_why"] = "prepare_video_failed"', 'made["fallback_why"] = "x"'))
        r = run_patch(P344, s.d, "P344_BASE"); s.assertIn("prepare-failure anchor count=0", r.stderr); s.assertFalse(os.path.exists(sv + ".pre344"))
if __name__ == "__main__": unittest.main()
