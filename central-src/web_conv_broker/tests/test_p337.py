# -*- coding: utf-8 -*-
import importlib.util, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(H, "..", "..", "ops", "p337-web-conversions.py.txt")
SPARK = '''import re
OBJECTIVES = {"sales": "WEB_CONVERSIONS", "leads": "LEAD_GENERATION", "whatsapp": "LEAD_GENERATION", "tiktok_dm": "LEAD_GENERATION", "traffic": "TRAFFIC"}     # Product sal
OBJECTIVES["views"] = "VIDEO_VIEWS"  # p287


def validate(params: dict, allowed_countries=None):
    allowed = {"start_at", "end_at", "campaign_name", "landing_url", "objective", "budget", "spark_codes"}
    ctry_ok = [str(x).upper() for x in (allowed_countries or ["IQ"])]
    if not isinstance(params, dict) or set(params) - allowed: return None, "bad keys " + ",".join(sorted(set(params) - allowed))
    if params.get("objective") not in OBJECTIVES: return None, "bad objective"
    lu = params.get("landing_url")
    if params.get("objective") == "traffic":
        if not isinstance(lu, str): return None, "landing_url required"
    elif lu is not None: return None, "landing_url is only for the traffic objective"
    return {**params, "countries": ctry_ok}, None


def adgroup_params(p):
    a = {"billing_event": "OCPM", "gender": "GENDER_UNLIMITED"}
    if p["objective"] == "sales":
        a.update(optimization_goal="CONVERT", promotion_type="WEBSITE", optimization_event="BUTTON",
                 age_groups=["AGE_18_24"])
    elif p["objective"] == "views":  # p287
        a.update(optimization_goal="ENGAGED_VIEW", promotion_type="WEBSITE_OR_DISPLAY", billing_event="OCPM")
    elif p["objective"] == "traffic":      # (p176)
        a.update(optimization_goal="CLICK", promotion_type="WEBSITE", billing_event="CPC",
                 age_groups=["AGE_18_24"])
    else:
        a.update(optimization_goal="LEAD_GENERATION", promotion_type="LEAD_GENERATION", age_groups=["AGE_25_34"])
    a["search_result_enabled"] = False
    return a
'''
SERVICE = '''class S:
    def build(self, p, card):
        x = {"ad_name": "n", "call_to_action": "CONTACT_US"}
        if card:
            x["card_id"] = card
        if p.get("objective") == "traffic" and p.get("landing_url"):      # p176
            x["landing_page_url"] = str(p["landing_url"])
        return x
'''
CATALOG = '''OPS = {}
OPS["a"] = dict(params={"promotion_website_type": P("enum", values=("TIKTOK_NATIVE_PAGE",)), "promotion_target_type": P("enum", values=("INSTANT_PAGE",)),
                "optimization_event": P("enum", values=("BUTTON", "MESSAGE")), "search_result_enabled": P("bool"), "gender": P("enum", values=("GENDER_UNLIMITED",))})
OPS["probe"] = dict(params={"optimization_event": P("safe")})
'''.replace('P("', 'P("')


def mk(sp=SPARK, sv=SERVICE, ct=CATALOG):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app")
    for n, s in (("spark", sp), ("service", sv), ("catalog", ct)): open(d + "/broker/app/%s.py" % n, "w", encoding="utf-8").write(s)
    return d
def apply(d): return subprocess.run([sys.executable, P], env={**os.environ, "P337_BASE": d + "/"}, capture_output=True, text=True)
def rd(d, n): return open(d + "/broker/app/%s.py" % n, encoding="utf-8").read()
def load(d, n="spark"):
    s = importlib.util.spec_from_file_location("m%s%d" % (n, id(d)), d + "/broker/app/%s.py" % n); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = mk(); cls.r = apply(cls.d); assert "APPLY337_OK" in cls.r.stdout, cls.r.stdout + cls.r.stderr; cls.sp = load(cls.d); cls.old = load(mk())

    OK = {"objective": "web", "pixel_id": "7716217542079037458", "optimization_event": "SHOPPING", "landing_url": "https://pages.twasuliraq.com/shop-e9ffd4?utm_source=tiktok&utm_id=__CAMPAIGN_ID__&utm_campaign=__CAMPAIGN_NAME__&utm_medium=paid", "campaign_name": "x", "budget": 5}

    def test_valid_web_passes_and_keeps_fields_and_other_checks(self):
        c, e = self.sp.validate(dict(self.OK), allowed_countries=["IQ", "SA"]); self.assertIsNone(e)
        self.assertEqual((c["pixel_id"], c["optimization_event"], c["landing_url"], c["countries"]), (self.OK["pixel_id"], "SHOPPING", self.OK["landing_url"], ["IQ", "SA"]))
        self.assertEqual(self.sp.validate({**self.OK, "evil": 1})[1], "bad keys evil")            # الفحص الأصلي يبقى (مفتاح غريب مرفوض)

    def test_bad_web_inputs_rejected(self):
        for k, v in (("pixel_id", "abc"), ("pixel_id", "12"), ("pixel_id", 77162175), ("pixel_id", None), ("optimization_event", "BUTTON"), ("optimization_event", "x"), ("landing_url", "http://a.com/x"), ("landing_url", "https://a b"), ("landing_url", None),
                     ("landing_url", "https://wa.me/9647701234567"), ("landing_url", "https://api.whatsapp.com/send?phone=1"), ("landing_url", "https://wa.twasuliraq.com/w/abc"), ("landing_url", "https://WA.ME/1")):
            p = dict(self.OK); p[k] = v
            if v is None: p.pop(k)
            c, e = self.sp.validate(p); self.assertIsNone(c, (k, v)); self.assertTrue(e, (k, v))
        self.assertIn("WhatsApp", self.sp.validate({**self.OK, "landing_url": "https://wa.me/1"})[1])

    def test_whatsapp_lookalikes_that_are_fine(self):
        for u in ("https://pages.twasuliraq.com/shop-1", "https://example.com/wa.me", "https://shop.example.com/?x=wa.me"): self.assertIsNone(self.sp.validate({**self.OK, "landing_url": u})[1], u)

    def test_adgroup_branch_matches_reference_campaign(self):
        a = self.sp.adgroup_params(dict(self.OK))
        self.assertEqual((a["optimization_goal"], a["promotion_type"], a["billing_event"], a["pixel_id"], a["optimization_event"]), ("CONVERT", "WEBSITE", "OCPM", "7716217542079037458", "SHOPPING")); self.assertEqual(a["search_result_enabled"], False); self.assertNotIn("promotion_website_type", a)

    def test_registered_and_other_objectives_unchanged(self):
        self.assertEqual(self.sp.OBJECTIVES["web"], "WEB_CONVERSIONS"); self.assertNotIn("web", self.old.OBJECTIVES)
        for o in ("sales", "whatsapp", "traffic", "leads", "tiktok_dm", "views"):
            self.assertEqual(self.sp.adgroup_params({"objective": o}), self.old.adgroup_params({"objective": o}), o)
            self.assertEqual(self.sp.validate({"objective": o}), self.old.validate({"objective": o}), o)
        self.assertEqual(self.sp.validate({"objective": "traffic", "landing_url": "https://a.com"}), self.old.validate({"objective": "traffic", "landing_url": "https://a.com"}))
        self.assertEqual(self.sp.validate({"objective": "sales", "landing_url": "https://a.com"})[1], "landing_url is only for the traffic objective")      # الرابط ما ينفتح لغير web/traffic

    def test_pixel_keys_not_accepted_by_other_objectives(self):
        for o in ("sales", "traffic", "whatsapp"): self.assertIn("bad keys", self.sp.validate({"objective": o, "pixel_id": "123456"})[1])

    def test_service_landing_url_for_web_and_traffic_only(self):
        d = mk(); apply(d); S = load(d, "service").S()
        self.assertEqual(S.build({"objective": "web", "landing_url": "https://a.com"}, None)["landing_page_url"], "https://a.com")
        self.assertEqual(S.build({"objective": "traffic", "landing_url": "https://a.com"}, None)["landing_page_url"], "https://a.com")
        for o in ("sales", "whatsapp", "leads"): self.assertNotIn("landing_page_url", S.build({"objective": o, "landing_url": "https://a.com"}, None))
        self.assertEqual(S.build({"objective": "web"}, "c1")["card_id"], "c1")

    def test_catalog_enum_and_pixel_param(self):
        c = rd(self.d, "catalog"); self.assertIn('"pixel_id": P("id"), "optimization_event": P("enum", values=("BUTTON", "MESSAGE", "SHOPPING"', c)
        for e in ("ON_WEB_ORDER", "LANDING_PAGE_VIEW", "ENGAGED_SESSION"): self.assertIn('"%s"' % e, c)
        self.assertEqual(c.count('"optimization_event": P("safe")'), 1)                                 # عملية probe ما تغيّرت

    def test_oneliner_file(self):
        s = open(os.path.join(H, "..", "..", "..", "out", "p337s.txt"), encoding="utf-8").read(); self.assertEqual(s.count("\n"), 1); self.assertIn("deploy/update.sh", s); self.assertIn("(expect 3)", s)

    def test_idempotent_backup_marker_and_syntax(self):
        before = {n: rd(self.d, n) for n in ("spark", "service", "catalog")}; r = apply(self.d); self.assertIn("changed=0", r.stdout)
        self.assertEqual({n: rd(self.d, n) for n in before}, before)
        for n in before: self.assertTrue(os.path.exists(self.d + "/broker/app/%s.py.pre337" % n)); self.assertIn("p337" if n != "catalog" else '"pixel_id": P("id")', before[n]); compile(before[n], n, "exec")

    def test_fail_closed_writes_nothing_and_prints_lines(self):
        bad = ((SPARK.replace("OBJECTIVES = {", "OBJECTIVES = dict(a=1) #{"), SERVICE, CATALOG, "OBJECTIVES"), (SPARK.replace("def validate(params: dict, allowed_countries=None)", "def validate(params)"), SERVICE, CATALOG, "def validate"),
               (SPARK.replace('elif p["objective"] == "traffic":', 'elif p["objective"] == "trafficx":'), SERVICE, CATALOG, "traffic"), (SPARK, SERVICE.replace('== "traffic" and', '== "trafficx" and'), CATALOG, "landing_page_url"),
               (SPARK, SERVICE, CATALOG.replace('("BUTTON", "MESSAGE")', '("BUTTON",)'), "optimization_event"))
        for sp, sv, ct, frag in bad:
            d = mk(sp, sv, ct); before = {n: rd(d, n) for n in ("spark", "service", "catalog")}; r = apply(d); o = r.stdout + r.stderr
            self.assertIn("PATCH FAIL (nothing written)", o, frag); self.assertIn("anchor count=", o); self.assertEqual({n: rd(d, n) for n in before}, before, frag)
            self.assertFalse(any(os.path.exists(d + "/broker/app/%s.py.pre337" % n) for n in before))


if __name__ == "__main__": unittest.main()
