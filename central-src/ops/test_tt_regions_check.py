# -*- coding: utf-8 -*-
import importlib.util, os, unittest
H = os.path.dirname(os.path.abspath(__file__)); s = importlib.util.spec_from_file_location("t", os.path.join(H, "tt-regions-check.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
mk = lambda ids: [{"level": "COUNTRY", "location_id": i, "region_code": c} for c, i in ids.items()]


class T(unittest.TestCase):
    def test_table_marks_ma_errors_and_summary(self):
        out = "\n".join(m.table([("111", "boostpro13", mk({"IQ": "99237"})), ("222", "x", mk({"IQ": "99237", "MA": "2542007"})), ("333", "bad", "bad_request")]))
        self.assertIn("accounts with MA: 222", out); self.assertIn("errors: 1", out); self.assertIn("MA=N", out); self.assertIn("MA=Y", out)

    def test_none_when_no_account_has_ma(self):
        self.assertIn("accounts with MA: NONE", "\n".join(m.table([("1", "a", mk({"IQ": "99237"}))])))

    def test_only_read_regions_allowed_and_ascii_output(self):
        with self.assertRaises(SystemExit): m.run_calls({}, "c", [{"op": "tiktok.create_campaign"}])
        out = "\n".join(m.table([("1", "حساب عربي", mk({"IQ": "99237"}))])); self.assertTrue(all(ord(c) < 128 for c in out))

    def test_probe_handles_error_and_empty(self):
        per = m.probe([{"label": "1", "ok": False, "error": {"message": "x"}}, {"label": "2", "ok": True, "data": {"list": []}}]); self.assertIsInstance(per["1"], str); self.assertEqual(per["2"], [])


if __name__ == "__main__": unittest.main()
