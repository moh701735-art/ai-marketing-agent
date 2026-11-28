import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import launch as L
IQ = {"id": "7593807340588253185", "name": "boostpro13", "currency": "IQD"}
US = {"id": "7411557482537173008", "name": "ALSHMARI", "currency": "USD"}
def F(**k):
    d = {"objective": "whatsapp", "codes": "AbCdEf123456\nZZZZ-9999-aaaa", "budget": "25000", "currency": "IQD", "days": "1", "name": "تجربة", "whatsapp": "07701234567", "url": ""}
    d.update(k); return d


class T(unittest.TestCase):
    def test_01_iqd_to_iqd_account(self):
        p, e = L.build_plan(F(), IQ); self.assertIsNone(e); self.assertEqual(p["params"]["budget"], 25000); self.assertEqual(p["usd"], round(25000 / 1555, 2)); self.assertEqual(p["params"]["budget_mode"], "total"); self.assertTrue(p["params"]["activate_now"])
        self.assertEqual(p["params"]["spark_codes"], ["AbCdEf123456", "ZZZZ-9999-aaaa"]); self.assertEqual(p["params"]["whatsapp_number"], "07701234567"); self.assertNotIn("landing_url", p["params"])
    def test_02_currency_conversions(self):
        p, _ = L.build_plan(F(budget="10", currency="USD"), IQ); self.assertEqual(p["params"]["budget"], round(10 * 1555)); self.assertEqual(p["usd"], 10)
        p, _ = L.build_plan(F(budget="31100", currency="IQD"), US); self.assertEqual(p["params"]["budget"], 20.0); self.assertEqual(p["usd"], 20.0)
        p, _ = L.build_plan(F(budget="12.5", currency="USD"), US); self.assertEqual(p["params"]["budget"], 12.5)
    def test_03_no_guessing_currency_or_commas(self):
        for bad in (dict(currency=""), dict(currency="EUR"), dict(budget="5,000"), dict(budget="5٬000"), dict(budget="abc"), dict(budget="0"), dict(budget="-5"), dict(budget="1e3"), dict(budget="10 USD"), dict(budget="")):
            p, e = L.build_plan(F(**bad), IQ); self.assertIsNone(p, bad); self.assertTrue(e, bad)
    def test_04_caps(self):
        self.assertIsNone(L.build_plan(F(budget="301", currency="USD"), US)[1]) if False else None
        p, e = L.build_plan(F(budget="301", currency="USD"), US); self.assertIsNone(p); self.assertIn("300", e)
        p, e = L.build_plan(F(budget="500000", currency="IQD"), IQ); self.assertIsNone(p)   # ≈321$
        p, e = L.build_plan(F(budget="300", currency="USD"), US); self.assertIsNone(e)
        p, e = L.build_plan(F(budget="1000", currency="IQD"), IQ); self.assertIsNone(p); self.assertIn("الأدنى", e)   # ≈0.64$
    def test_05_days_and_codes(self):
        for d in ("0", "31", "x", "", "1.5"): self.assertIsNone(L.build_plan(F(days=d), IQ)[0], d)
        self.assertEqual(L.build_plan(F(days="٣"), IQ)[0]["params"]["days"], 3)
        self.assertIsNone(L.build_plan(F(codes=""), IQ)[0]); self.assertIsNone(L.build_plan(F(codes="abc"), IQ)[0])
        self.assertIsNone(L.build_plan(F(codes="\n".join("code%05d" % i for i in range(11))), IQ)[0])
        self.assertEqual(L.parse_codes("#abcdef123, abcdef123 xyz-123456"), ["abcdef123", "xyz-123456"])
    def test_06_objective_requirements(self):
        self.assertIsNone(L.build_plan(F(whatsapp="12345"), IQ)[0]); self.assertIsNone(L.build_plan(F(whatsapp="0660000000"), IQ)[0])
        for n in ("+964 770 123 4567", "9647701234567", "٠٧٧٠١٢٣٤٥٦٧", "0770-123-4567"): self.assertEqual(L.wa_local(n), "07701234567", n)
        p, e = L.build_plan(F(objective="traffic", url="https://example.com/p?x=1"), IQ); self.assertIsNone(e); self.assertEqual(p["params"]["landing_url"], "https://example.com/p?x=1"); self.assertNotIn("whatsapp_number", p["params"])
        for u in ("http://example.com", "example.com", "https://a b.com", "javascript:alert(1)", "https://x.com/<script>"): self.assertIsNone(L.build_plan(F(objective="traffic", url=u), IQ)[0], u)
        p, e = L.build_plan(F(objective="leads", whatsapp="x", url="y"), IQ); self.assertIsNone(e); self.assertNotIn("whatsapp_number", p["params"]); self.assertNotIn("landing_url", p["params"])
        self.assertIsNone(L.build_plan(F(objective="dm"), IQ)[0]); self.assertIsNone(L.build_plan(F(objective=""), IQ)[0])
    def test_07_name_sanitized_and_account_checks(self):
        p, _ = L.build_plan(F(name="سطر\n‮ثاني\x00"), IQ); self.assertNotRegex(p["params"]["campaign_name"], r"[\x00-\x1f‮]"); self.assertEqual(L.build_plan(F(name=""), IQ)[0]["params"]["campaign_name"], "حملة موقع")
        self.assertEqual(len(L.build_plan(F(name="ا" * 500), IQ)[0]["params"]["campaign_name"]), 120)
        self.assertIsNone(L.build_plan(F(), {"id": "12", "name": "x", "currency": "IQD"})[0]); self.assertIsNone(L.build_plan(F(), {"id": IQ["id"], "name": "x", "currency": "EUR"})[0]); self.assertIsNone(L.build_plan(F(), None)[0])
    def test_08_card_is_honest_and_complete(self):
        p, _ = L.build_plan(F(), IQ); txt = " ".join(a + " " + b for a, b in p["card"])
        for w in ("boostpro13", "IQD", "محادثات واتساب", "25,000", "≈", "إجمالي", "تنفعّل مباشرة", "07701234567"): self.assertIn(w, txt, w)
    def test_09_validate_params_second_check(self):
        p, _ = L.build_plan(F(), IQ); pr, usd = p["params"], p["usd"]
        self.assertIsNone(L.validate_params(pr, usd, "IQD"))
        for k, v in (("budget_mode", "daily"), ("activate_now", False), ("days", 99), ("spark_codes", []), ("spark_codes", ["a b c d e f"]), ("budget", 0), ("budget", True), ("campaign_name", ""), ("objective", "dm"), ("whatsapp_number", "123")):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_params(q, usd, "IQD"), k)
        q = dict(pr); q["extra"] = 1; self.assertTrue(L.validate_params(q, usd, "IQD"))
        q = dict(pr); q["budget"] = 25000 * 10; self.assertTrue(L.validate_params(q, usd, "IQD"))     # ميزانية لا تطابق المبلغ المؤكد
        self.assertTrue(L.validate_params(pr, 301, "IQD")); self.assertTrue(L.validate_params(pr, usd, "EUR"))


if __name__ == "__main__": unittest.main()
