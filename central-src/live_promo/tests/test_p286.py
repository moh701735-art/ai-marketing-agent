# -*- coding: utf-8 -*-
import importlib.util, os, re, unittest
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H)
s = importlib.util.spec_from_file_location("b2", os.path.join(MOD, "ops", "tt_live_b2.py")); tool = importlib.util.module_from_spec(s); s.loader.exec_module(tool)
SPEC = {"write": True, "params": {"campaign_name": "text*", "objective_type": "safe*", "budget_mode": "safe", "budget": "num"}}


class T(unittest.TestCase):
    def test_new_objectives_accepted_only_for_probe_campaign_paused_infinite(self):
        for o in ("VIDEO_VIEWS", "WEB_CONVERSIONS"):
            c = tool.campaign_call(o, SPEC); self.assertEqual(c["op"], "tiktok.probe_campaign"); self.assertEqual((c["params"]["objective_type"], c["params"]["budget_mode"]), (o, "BUDGET_MODE_INFINITE")); self.assertNotIn("budget", c["params"])
        for bad in ("TRAFFIC", "LEAD_GENERATION", "REACH", "PRODUCT_SALES", "", "video_views"):
            with self.assertRaises(SystemExit): tool.campaign_call(bad, SPEC)

    def test_separate_probe_campaign_name_per_objective(self):
        src = open(os.path.join(MOD, "ops", "tt_live_b2.py"), encoding="utf-8").read()
        self.assertIn('NAME = "PROBE-%s-DELETE-ME" % obj.replace("_", "-")', src); self.assertIn("global NAME", src)
        self.assertEqual(tool.NAME, "PROBE-LIVE-DELETE-ME")                                    # الافتراضي القديم (ENGAGEMENT) ما تغيّر

    def test_no_write_op_other_than_probe(self):
        src = open(os.path.join(MOD, "ops", "tt_live_b2.py"), encoding="utf-8").read()
        ops = set(re.findall(r'"op": "(tiktok\.[a-z_]+)"', src)); self.assertEqual(ops, {"tiktok.probe_campaign", "tiktok.probe_adgroup", "tiktok.probe_ad", "tiktok.read_campaigns", "tiktok.set_campaign_status"})
        self.assertIn('"operation_status": "DISABLE"', src); self.assertNotIn('"ENABLE"', src)


if __name__ == "__main__": unittest.main()
