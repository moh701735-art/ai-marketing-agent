"""v124: دوال المقارنة الصافية في ops/addon-probe.py (قراءة فقط، بلا شبكة)."""
import importlib.util, os, unittest

_P = os.path.join(os.path.dirname(__file__), "..", "..", "ops", "addon-probe.py")
_s = importlib.util.spec_from_file_location("addon_probe", _P); M = importlib.util.module_from_spec(_s); _s.loader.exec_module(M)


class T(unittest.TestCase):
    def test_flatten(self):
        f = M.flatten({"a": {"b": 1, "c": [{"d": 2}, 3]}, "e": []})
        self.assertEqual(f, {"a.b": 1, "a.c[0].d": 2, "a.c[1]": 3, "e": []})

    def test_report_finds_difference_and_candidates(self):
        bad = {"video": {"id": "1", "interactive_addon_type": "POLL", "tag": "x"}}
        good = {"video": {"id": "2", "tag": "x"}}
        out = "\n".join(M.report(bad, good))
        self.assertIn("+ video.interactive_addon_type", out)
        self.assertIn("~ video.id", out)
        self.assertIn("? video.interactive_addon_type", out)
        self.assertNotIn("video.tag", out)

    def test_discriminate_strong_field(self):
        items = [(True, {"v": {"id": "1", "k": "POLL"}}), (True, {"v": {"id": "2", "k": "POLL"}}), (False, {"v": {"id": "3"}}), (False, {"v": {"id": "4", "k": ""}})]
        out = "\n".join(M.discriminate(items)).split("== حقول مختلفة")[0]
        self.assertIn("* v.k", out); self.assertNotIn("v.id", out)

    def test_show_masks_urls_and_long(self):
        self.assertTrue(M.show("https://x.y/z?token=1").startswith("<"))
        self.assertTrue(M.show("a" * 70).startswith("<"))
        self.assertEqual(M.show("POLL"), "POLL")

    def test_guard_blocks_writes(self):
        with self.assertRaises(SystemExit): M.guard([{"op": "tiktok.launch_spark"}])
        self.assertEqual(len(M.guard([{"op": "tiktok.read_video_info"}])), 1)


if __name__ == "__main__":
    unittest.main()
