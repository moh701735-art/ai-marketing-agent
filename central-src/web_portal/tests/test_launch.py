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
    def test_04b_real_spark_codes_with_base64_chars_are_not_split(self):
        long1 = "#Kq9Z+abc/DEF=ghi12_jk-34.lmN0pQr5stu6vwXyz7Ab8Cd9Ef0Gh1Ij2Kl3Mn4Op5Qr6St7Uv8Wx9Yz=="
        long2 = "Zm9vYmFy/MTIzNDU2Nzg5MDEyMzQ1Njc4OTA+abc=="
        p, e = L.build_plan(F(codes=long1 + "\n" + long2 + ", " + long1), IQ); self.assertIsNone(e, e); self.assertEqual(p["params"]["spark_codes"], [long1, long2])   # الكود يبقى مثل ما انلصق (مع # الأولى)، التكرار ينشال، + / = تبقى
        self.assertIn("…", " ".join(b for a, b in p["card"] if a == "أكواد Spark")); self.assertNotIn(long2, " ".join(b for a, b in p["card"]))                     # البطاقة تعرض الكود مختصراً
        self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan(F(codes="short12 abcdefghijkl"), IQ); self.assertIsNone(p); self.assertIn("رقم 1", e)           # كود أقصر من 12
        p, e = L.build_plan(F(codes="abcdefghijkl bad!code!here1"), IQ); self.assertIsNone(p); self.assertIn("رقم 2", e)    # رمز غير مسموح
        p, e = L.build_plan(F(codes="\n".join("code-number-%03d" % i for i in range(6))), IQ); self.assertIsNone(p); self.assertIn("5", e)   # حد Broker 5

    def test_05_days_and_codes(self):
        for d in ("0", "31", "x", "", "1.5"): self.assertIsNone(L.build_plan(F(days=d), IQ)[0], d)
        self.assertEqual(L.build_plan(F(days="٣"), IQ)[0]["params"]["days"], 3)
        self.assertIsNone(L.build_plan(F(codes=""), IQ)[0]); self.assertIsNone(L.build_plan(F(codes="abc"), IQ)[0])
        self.assertIsNone(L.build_plan(F(codes="\n".join("code%010d" % i for i in range(6))), IQ)[0])
        self.assertEqual(L.parse_codes("#abcdef123456, abcdef123456 xyz-12345678 short"), ["#abcdef123456", "xyz-12345678"])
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
        for k, v in (("budget_mode", "daily"), ("activate_now", False), ("days", 99), ("spark_codes", []), ("spark_codes", ["a b c d e f"]), ("spark_codes", ["short"]), ("spark_codes", ["abcdefghijkl"] * 6), ("budget", 0), ("budget", True), ("campaign_name", ""), ("objective", "dm"), ("whatsapp_number", "123")):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_params(q, usd, "IQD"), k)
        q = dict(pr); q["extra"] = 1; self.assertIn("extra", L.validate_params(q, usd, "IQD"))                       # الرسالة تسمّي الحقل
        q = dict(pr); q["budget"] = 25000 * 10; self.assertTrue(L.validate_params(q, usd, "IQD"))     # ميزانية لا تطابق المبلغ المؤكد
        self.assertTrue(L.validate_params(pr, 301, "IQD")); self.assertTrue(L.validate_params(pr, usd, "EUR"))

    OPTS = {"countries": ["IQ", "SA"], "audiences": [{"id": "7", "name": "جمهور 1", "interests": [[111, "ملابس"], [222, "عطور"]]}, {"id": "8", "name": "فاضي", "interests": []}]}

    def test_10_targeting_params_and_card(self):
        p, e = L.build_plan(F(countries=["IQ", "SA"], age_min="25", age_max="40", gender="female", audience="7"), IQ, self.OPTS); self.assertIsNone(e)
        pr = p["params"]; self.assertEqual((pr["countries"], pr["age_min"], pr["age_max"], pr["gender"]), (["IQ", "SA"], 25, 40, "female")); self.assertEqual((pr["interest_ids"], pr["interest_names"], pr["use_interests"]), (["111", "222"], ["ملابس", "عطور"], True))
        txt = " ".join(a + " " + b for a, b in p["card"]); [self.assertIn(w, txt) for w in ("العراق، السعودية", "من 25 إلى 40", "إناث", "جمهور 1 (2 اهتمام)")]
        self.assertIsNone(L.validate_params(pr, p["usd"], "IQD"))
        p, _ = L.build_plan(F(), IQ, self.OPTS); self.assertEqual({k for k in p["params"]} & {"countries", "age_min", "age_max", "gender", "interest_ids", "use_interests"}, set()); self.assertIn("كل الأعمار", " ".join(b for a, b in p["card"])); self.assertIn("بدون اهتمامات", " ".join(b for a, b in p["card"]))

    def test_11_targeting_rejections(self):
        for bad in (dict(countries=["KW"]), dict(countries="IR"), dict(age_min="17"), dict(age_max="70"), dict(age_min="40", age_max="30"), dict(age_min="2x"), dict(gender="x"), dict(audience="999"), dict(audience="8")):
            p, e = L.build_plan(F(**bad), IQ, self.OPTS); self.assertIsNone(p, bad); self.assertTrue(e, bad)
        p, e = L.build_plan(F(countries=["KW"]), IQ); self.assertIsNone(p)                        # بدون خيارات = العراق فقط
        p, e = L.build_plan(F(countries=["iq", "IQ"]), IQ); self.assertIsNone(e); self.assertEqual(p["params"]["countries"], ["IQ"])
        p, e = L.build_plan(F(audience="7"), IQ); self.assertIsNone(p)                            # الجمهور لازم يجي من خيارات العميل مو من الطلب

    def test_12_validate_params_targeting(self):
        p, _ = L.build_plan(F(countries=["IQ"], age_min="20", age_max="30", gender="male", audience="7"), IQ, self.OPTS); pr, usd = p["params"], p["usd"]
        for k, v in (("countries", []), ("countries", ["iraq"]), ("age_min", 10), ("age_max", True), ("gender", "all"), ("interest_ids", ["a"]), ("interest_ids", []), ("use_interests", False), ("interest_names", ["x"] * 9)):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_params(q, usd, "IQD"), k)
        q = dict(pr); q["age_min"], q["age_max"] = 50, 30; self.assertTrue(L.validate_params(q, usd, "IQD"))
        q = dict(pr); del q["use_interests"]; self.assertTrue(L.validate_params(q, usd, "IQD"))

    FB = {"id": "act_1143673748321865", "name": "محمد جديد 1", "currency": "USD"}

    def FM(self, **k):
        d = {"objective": "whatsapp", "post": "https://fb.watch/L9MP0g4T2x/", "budget": "10", "currency": "USD", "days": "1", "name": "ترويج", "whatsapp": "07811317191"}; d.update(k); return d

    def test_13_meta_plan_shapes_and_validation(self):
        p, e = L.build_meta_plan(self.FM(), self.FB); self.assertIsNone(e); self.assertEqual(p["kind"], "meta_launch"); self.assertEqual(p["params"]["whatsapp"], "07811317191"); self.assertNotIn("objective_key", p["params"]); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        p, e = L.build_meta_plan(self.FM(objective="traffic", url="https://a.com", gender="male", age_min="20", age_max="30", budget="31100", currency="IQD"), self.FB); self.assertIsNone(e)
        self.assertEqual((p["params"]["objective_key"], p["params"]["link_url"], p["params"]["genders"], p["params"]["age_min"], p["params"]["budget_usd"]), ("traffic", "https://a.com", ["1"], 20, 20.0)); self.assertNotIn("whatsapp", p["params"]); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        for bad in (dict(post="https://evil.com/x"), dict(post="http://fb.watch/x"), dict(post=""), dict(whatsapp="12"), dict(budget="301"), dict(budget="5,000"), dict(currency=""), dict(days="0"), dict(objective="leads"), dict(objective="traffic", url="http://x"), dict(objective="awareness", age_min="10")):
            p, e = L.build_meta_plan(self.FM(**bad), self.FB); self.assertIsNone(p, bad); self.assertTrue(e, bad)
        for acct in (None, {**self.FB, "id": "123456"}, {**self.FB, "currency": "EUR"}): self.assertIsNone(L.build_meta_plan(self.FM(), acct)[0])
        self.assertIsNone(L.build_meta_plan(self.FM(), {"id": "act_1143673748321865", "name": "x", "currency": "IQD"})[1])

    def test_14_meta_validate_params_tamper(self):
        p, _ = L.build_meta_plan(self.FM(), self.FB); pr, usd = p["params"], p["usd"]
        for k, v in (("budget_usd", 500.0), ("budget_mode", "daily"), ("activate_now", False), ("days", 40), ("post_url", "https://x.com/y"), ("countries", ["SA"]), ("whatsapp", "1"), ("genders", ["1"]), ("link_url", "https://a.com"), ("objective_key", "dm"), ("extra", 1)):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_meta_params(q, usd, "USD"), k)
        self.assertTrue(L.validate_meta_params(pr, 301, "USD")); self.assertTrue(L.validate_meta_params(pr, usd, "EUR")); self.assertTrue(L.validate_meta_params([], usd, "USD"))



class TMP2(T):
    """صفحة فيسبوك + محافظات (نموذج الموقع)."""
    PGS = [{"id": "109876543210", "name": "صفحة أ"}, {"id": "209876543210", "name": "صفحة ب"}]
    test_13_meta_plan_shapes_and_validation = test_14_meta_validate_params_tamper = None

    def test_15_page_required_and_server_side_list(self):
        for pgs, form, frag in (([], {}, "ما في صفحة"), (self.PGS, {}, "اختار الصفحة"), (self.PGS, {"page_id": "555555555"}, "اختار الصفحة"), (self.PGS, {"page_id": "109876543210; drop"}, "اختار الصفحة")):
            p, e = L.build_meta_plan(self.FM(**form), self.FB, {"pages": pgs}); self.assertIsNone(p, form); self.assertIn(frag, e)
        p, e = L.build_meta_plan(self.FM(page_id="209876543210"), self.FB, {"pages": self.PGS}); self.assertIsNone(e); self.assertEqual(p["params"]["page_id"], "209876543210"); self.assertIn(("الصفحة", "صفحة ب"), p["card"]); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        p, e = L.build_meta_plan(self.FM(), self.FB, {"pages": self.PGS[:1]}); self.assertEqual(p["params"]["page_id"], "109876543210")                 # صفحة وحدة ← تلقائي
        p, e = L.build_meta_plan(self.FM(), self.FB); self.assertNotIn("page_id", p["params"])                                                          # مسار الموظف الذكي (بدون opts) ما تغيّر

    def test_16_provinces_only_for_whatsapp_validated_and_in_card(self):
        o = {"pages": self.PGS[:1]}
        p, e = L.build_meta_plan(self.FM(provinces=["بغداد", "البصرة", "بغداد"]), self.FB, o); self.assertEqual(p["params"]["provinces"], ["بغداد", "البصرة"]); self.assertIn(("الدول", "العراق — بغداد، البصرة"), p["card"]); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        p, e = L.build_meta_plan(self.FM(provinces="واسط"), self.FB, o); self.assertEqual(p["params"]["provinces"], ["واسط"])
        for bad in (["Baghdad"], ["بغداد", "x"], ["' OR 1=1"]):
            p, e = L.build_meta_plan(self.FM(provinces=bad), self.FB, o); self.assertIsNone(p); self.assertIn("محافظة", e)
        p, e = L.build_meta_plan(self.FM(objective="traffic", url="https://a.com", provinces=["بغداد"]), self.FB, o); self.assertNotIn("provinces", p["params"])
        p, e = L.build_meta_plan(self.FM(), self.FB, o); self.assertNotIn("provinces", p["params"])

    def test_17_worker_validator_rejects_tampered_page_and_provinces(self):
        p, e = L.build_meta_plan(self.FM(provinces=["بغداد"], page_id="109876543210"), self.FB, {"pages": self.PGS}); base = p["params"]; usd = p["usd"]
        self.assertIsNone(L.validate_meta_params(base, usd, "USD"))
        for k, v in (("page_id", "abc"), ("page_id", "1"), ("provinces", []), ("provinces", "بغداد"), ("provinces", ["x"]), ("provinces", ["بغداد", "بغداد"]), ("provinces", ["بغداد"] * 19)):
            self.assertIsNotNone(L.validate_meta_params({**base, k: v}, usd, "USD"), (k, v))
        q, _ = L.build_meta_plan(self.FM(objective="awareness"), self.FB); self.assertIsNotNone(L.validate_meta_params({**q["params"], "provinces": ["بغداد"]}, q["usd"], "USD"))   # محافظات مع هدف غير الرسائل مرفوضة


class TPG(unittest.TestCase):
    ACC = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
    F = {"codes": "AbCdEf123456789", "budget": "40000", "currency": "IQD", "days": "1"}

    def test_page_name_only_for_sales_and_leads(self):
        for obj in ("sales", "leads"):
            p, e = L.build_plan({**self.F, "objective": obj, "page_name": "  حسن باش\n"}, self.ACC); self.assertIsNone(e); self.assertEqual(p["params"]["page_name"], "حسن باش"); self.assertIn(("التفاصيل", "صفحة الهبوط: حسن باش"), p["card"]); self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, _ = L.build_plan({**self.F, "objective": "sales"}, self.ACC); self.assertNotIn("page_name", p["params"])                                    # بلا اختيار: الـBroker يقرر ويرفض بقائمة الصفحات
        p, _ = L.build_plan({**self.F, "objective": "whatsapp", "whatsapp": "07701234567", "page_name": "x"}, self.ACC); self.assertNotIn("page_name", p["params"])
        p, _ = L.build_plan({**self.F, "objective": "traffic", "url": "https://example.com", "page_name": "x"}, self.ACC); self.assertNotIn("page_name", p["params"])

    def test_validate_rejects_bad_page_name(self):
        p, _ = L.build_plan({**self.F, "objective": "sales", "page_name": "صفحتي"}, self.ACC)
        for bad in ("", "x" * 81, 5, "a\x00b"): self.assertEqual(L.validate_params({**p["params"], "page_name": bad}, p["usd"], "IQD"), "page_name", repr(bad))
        q, _ = L.build_plan({**self.F, "objective": "traffic", "url": "https://example.com"}, self.ACC); self.assertEqual(L.validate_params({**q["params"], "page_name": "x"}, q["usd"], "IQD"), "page_name")      # لهدف غير مبيعات/عملاء
        long, _ = L.build_plan({**self.F, "objective": "sales", "page_name": "ي" * 200}, self.ACC); self.assertEqual(len(long["params"]["page_name"]), 80)


class TSM(unittest.TestCase):
    ACC = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
    F = {"codes": "AbCdEf123456789", "budget": "40000", "currency": "IQD", "days": "1", "objective": "whatsapp", "whatsapp": "07701234567"}

    def test_smart_only_whatsapp_and_min_budget(self):
        p, e = L.build_plan({**self.F, "mode": "smart"}, self.ACC); self.assertIsNone(e); self.assertIs(p["params"]["smart"], True); self.assertIn("نوع الحملة", [k for k, _ in p["card"]]); self.assertIn("سمارت (هجين)", dict(p["card"])["نوع الحملة"]); self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan({**self.F}, self.ACC); self.assertNotIn("smart", p["params"]); self.assertTrue(dict(p["card"])["نوع الحملة"].startswith("يدوية"))        # الافتراضي يدوية
        p, e = L.build_plan({**self.F, "mode": "manual"}, self.ACC); self.assertNotIn("smart", p["params"])
        for obj, extra in (("sales", {}), ("traffic", {"url": "https://example.com"}), ("leads", {})):
            p, e = L.build_plan({**self.F, "objective": obj, "mode": "smart", **extra}, self.ACC); self.assertIsNone(e); self.assertNotIn("smart", p["params"], obj)      # لغير الواتساب: يتجاهله ويرفع يدوي
        p, e = L.build_plan({**self.F, "mode": "weird"}, self.ACC); self.assertIsNone(p); self.assertIn("نوع الحملة", e)
        p, e = L.build_plan({**self.F, "mode": "smart", "budget": "1000"}, self.ACC); self.assertIsNone(p)                                                       # أقل من الحد الأدنى للموقع أصلاً
        q, _ = L.build_plan({**self.F, "mode": "smart"}, self.ACC)
        for bad in (False, "true", 1, None): self.assertEqual(L.validate_params({**q["params"], "smart": bad}, q["usd"], "IQD"), "smart", repr(bad))
        t, _ = L.build_plan({**self.F, "objective": "sales"}, self.ACC); self.assertEqual(L.validate_params({**t["params"], "smart": True}, t["usd"], "IQD"), "smart")


class TIN(unittest.TestCase):
    ACC = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
    F = {"codes": "AbCdEf123456789", "budget": "40000", "currency": "IQD", "days": "1", "objective": "sales"}
    PK = [{"id": "1001", "name": "Apparel"}, {"id": "1002", "name": "Women's Clothing"}, {"id": "1003", "name": "<b>x</b>"}]

    def test_picked_interests_only_from_own_results_names_from_cache(self):
        p, e = L.build_plan({**self.F, "interest_pick": ["1001", "1002", "1001"]}, self.ACC, {"picked": self.PK}); self.assertIsNone(e)
        self.assertEqual((p["params"]["interest_ids"], p["params"]["interest_names"], p["params"]["use_interests"]), (["1001", "1002"], ["Apparel", "Women's Clothing"], True)); self.assertIn("الاستهداف التفصيلي", [k for k, _ in p["card"]]); self.assertNotIn("الجمهور", [k for k, _ in p["card"]])
        self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan({**self.F, "interest_pick": ["1001", "9999"]}, self.ACC, {"picked": self.PK}); self.assertIsNone(p); self.assertIn("انتهت صلاحيتها", e)                      # معرّف ما ظهر ببحثك: مرفوض
        p, e = L.build_plan({**self.F, "interest_pick": ["1001"]}, self.ACC, {}); self.assertIsNone(p)                                                                       # بلا كاش: مرفوض
        p, e = L.build_plan({**self.F, "interest_pick": ["10x1"]}, self.ACC, {"picked": self.PK}); self.assertIsNone(p)
        big = [{"id": str(100000 + i), "name": "n%d" % i} for i in range(51)]; p, e = L.build_plan({**self.F, "interest_pick": [x["id"] for x in big]}, self.ACC, {"picked": big}); self.assertIsNone(p); self.assertIn("50", e)
        ok = big[:50]; p, e = L.build_plan({**self.F, "interest_pick": [x["id"] for x in ok]}, self.ACC, {"picked": ok}); self.assertIsNone(e); self.assertEqual((len(p["params"]["interest_ids"]), len(p["params"]["interest_names"])), (50, 8)); self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan({**self.F}, self.ACC, {"picked": self.PK}); self.assertNotIn("interest_ids", p["params"]); self.assertIn(("الجمهور", "بدون اهتمامات (استهداف عام)"), p["card"])      # بدون اختيار: عام
        p, e = L.build_plan({**self.F, "interest_pick": "1001"}, self.ACC, {"picked": self.PK}); self.assertEqual(p["params"]["interest_ids"], ["1001"])                      # قيمة وحدة كنص

if __name__ == "__main__": unittest.main()
