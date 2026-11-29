# -*- coding: utf-8 -*-
import importlib.util, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(H, "..", "..", "ops", "p287-views-objective.py.txt")
SPARK = '''import re
OBJECTIVES = {"sales": "WEB_CONVERSIONS", "leads": "LEAD_GENERATION", "whatsapp": "LEAD_GENERATION", "tiktok_dm": "LEAD_GENERATION", "traffic": "TRAFFIC"}  # objectives


def validate(params):
    if params.get("objective") not in OBJECTIVES: return None, "bad objective"
    lu = params.get("landing_url")
    if params.get("objective") == "traffic":
        if not isinstance(lu, str): return None, "landing_url required"
    elif lu: return None, "landing_url only traffic"
    return params, None


def adgroup_params(p):
    a = {"billing_event": "OCPM", "gender": "GENDER_UNLIMITED"}
    if p["objective"] == "sales":
        a.update(optimization_goal="CONVERT", promotion_type="WEBSITE", optimization_event="BUTTON",
                 age_groups=["AGE_18_24"])
    elif p["objective"] == "whatsapp":
        a.update(optimization_goal="CONVERSATION", promotion_type="MSG", age_groups=["AGE_18_24"])
    elif p["objective"] == "traffic":      # (p176)
        a.update(optimization_goal="CLICK", promotion_type="WEBSITE", billing_event="CPC",
                 age_groups=["AGE_18_24"])
    else:
        a.update(optimization_goal="LEAD_GENERATION", promotion_type="LEAD_GENERATION", age_groups=["AGE_25_34"])
    a["search_result_enabled"] = False
    return a
'''
def mk(src=SPARK):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); open(d + "/broker/app/spark.py", "w", encoding="utf-8").write(src); return d
def apply(d): return subprocess.run([sys.executable, P], env={**os.environ, "P287_BASE": d + "/"}, capture_output=True, text=True)
def load(d):
    s = importlib.util.spec_from_file_location("sp%d" % id(d), d + "/broker/app/spark.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = mk(); cls.r = apply(cls.d); assert "APPLY287_OK" in cls.r.stdout, cls.r.stdout + cls.r.stderr; cls.sp = load(cls.d); cls.old = load(mk())

    def test_views_objective_and_adgroup(self):
        self.assertEqual(self.sp.OBJECTIVES["views"], "VIDEO_VIEWS"); self.assertNotIn("views", self.old.OBJECTIVES)
        self.assertEqual(self.sp.validate({"objective": "views"})[1], None)
        a = self.sp.adgroup_params({"objective": "views"}); self.assertEqual((a["optimization_goal"], a["promotion_type"], a["billing_event"]), ("ENGAGED_VIEW", "WEBSITE_OR_DISPLAY", "OCPM")); self.assertEqual(a["search_result_enabled"], False)
        self.assertEqual(self.sp.validate({"objective": "views", "landing_url": "https://a.com"})[1], "landing_url only traffic")    # الرابط للزيارات فقط

    def test_other_objectives_unchanged(self):
        for o in ("sales", "whatsapp", "traffic", "leads", "tiktok_dm"):
            self.assertEqual(self.sp.adgroup_params({"objective": o}), self.old.adgroup_params({"objective": o}), o)
        self.assertEqual({k: v for k, v in self.sp.OBJECTIVES.items() if k != "views"}, self.old.OBJECTIVES)

    def test_idempotent_backup_and_marker(self):
        before = open(self.d + "/broker/app/spark.py", encoding="utf-8").read(); r = apply(self.d); self.assertIn("changed=0", r.stdout); self.assertEqual(open(self.d + "/broker/app/spark.py", encoding="utf-8").read(), before)
        self.assertTrue(os.path.exists(self.d + "/broker/app/spark.py.pre287")); self.assertEqual(before.count("p287"), 2)

    def test_fail_closed_prints_lines_writes_nothing(self):
        for src, frag in ((SPARK.replace("OBJECTIVES = {", "OBJECTIVES = dict(a=1) #{").replace('"traffic"}', '"traffic"'), "OBJECTIVES"), (SPARK.replace('elif p["objective"] == "traffic":', 'elif p["objective"] == "trafficx":'), "traffic")):
            d = mk(src); r = apply(d); self.assertNotEqual(r.returncode, 0); self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout); self.assertIn(frag, r.stderr + r.stdout); self.assertEqual(open(d + "/broker/app/spark.py", encoding="utf-8").read(), src); self.assertFalse(os.path.exists(d + "/broker/app/spark.py.pre287"))
        d = mk(SPARK + SPARK.replace("def validate", "def validate2")); r = apply(d); self.assertNotEqual(r.returncode, 0)          # مرساة مكررة = رفض


if __name__ == "__main__": unittest.main()
