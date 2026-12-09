import importlib.util, os, unittest
spec = importlib.util.spec_from_file_location("p", os.path.join(os.path.dirname(__file__), "..", "ops", "tt_spark_video_probe.py")); P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
class T(unittest.TestCase):
    def test_mask_url_hides_path_and_query(self):
        m = P.mask_url("https://v16.tiktokcdn.com/abc/def.mp4?sig=SECRET&x=1"); self.assertIn("host=v16.tiktokcdn.com", m); self.assertNotIn("SECRET", m); self.assertNotIn("abc", m); self.assertIn("https=yes", m)
        self.assertIn("https=no", P.mask_url("http://x.com/a")); self.assertIsNone(P.mask_url("hello")); self.assertIn("https=no", P.mask_url("//cdn.x.com/a"))
    def test_flatten_hides_secrets_masks_urls_and_limits(self):
        rows = P.flatten({"video_info": {"video_id": "v123", "preview_url": "https://c.x.com/p.mp4?s=SEC", "duration": 12.5}, "auth_code": "TOPSECRETCODE", "access_token": "t", "list": [{"a": 1}] * 9})
        txt = "|".join("%s=%s" % (p, v) for p, t, v in rows); self.assertNotIn("TOPSECRETCODE", txt); self.assertNotIn("SEC", txt.replace("SECRET", "")); self.assertIn("video_info.video_id=v123", txt); self.assertIn("auth_code=(hidden)", txt); self.assertIn("access_token=(hidden)", txt)
        self.assertLessEqual(len(P.flatten({"x": [{"y": i} for i in range(500)]})), 205)
    def test_video_url_excludes_covers(self):
        rows = [("v.cover_url", "str", "URL(host=a,len=9,https=yes)"), ("v.poster_url", "str", "URL(host=a,len=9,https=yes)"), ("v.preview_url", "str", "URL(host=b,len=9,https=yes)"), ("v.name", "str", "x")]
        self.assertEqual([p for p, _ in P.has_video_url(rows)], ["v.preview_url"])
        self.assertEqual(P.has_video_url([("a.image_url", "str", "URL(host=a,len=9,https=yes)")]), [])
    def test_candidates_only_from_spec_names(self):
        self.assertEqual(P.candidates(["advertiser_id", "auth_code"], "C1"), [{"auth_code": "C1"}]); self.assertEqual(P.candidates(["video_ids"], None, "V1"), [{"video_ids": ["V1"]}])
        self.assertEqual(P.candidates(["video_id"], None, "V1"), [{"video_id": "V1"}]); self.assertEqual(P.candidates(["foo"], "C1", "V1"), []); self.assertEqual(P.candidates([], "C1"), [])
    def test_read_only_guard_refuses_other_ops(self):
        for op in ("tiktok.create_ad", "tiktok.launch_spark", "tiktok.authorize_video", "tiktok.set_campaign_status"):
            with self.assertRaises(SystemExit): P.run_calls("ctx", [{"acct": "1", "op": op, "params": {}}])
        self.assertEqual(P.ALLOWED, {"tiktok.read_video_info", "tiktok.read_ad_video"})
    def test_source_mentions_no_write_op_and_ascii_pipe(self):
        s = open(os.path.join(os.path.dirname(__file__), "..", "ops", "tt_spark_video_probe.py"), encoding="utf-8").read()
        allowed = s.split("ALLOWED = ")[1].split("\n")[0]
        for bad in ("create_", "launch", "set_", "upload", "authorize", "delete", "update"): self.assertNotIn(bad, allowed)
        self.assertIn("LC_ALL=C sed", s)
if __name__ == "__main__": unittest.main()
