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
        for n in ("+964 07701234567", "009647701234567", "\u200e0770 123 4567\u200f", "0770.123.4567", "٠٧٧٠١٢٣٤٥٦٧ ", "７７０１２３４５６７", "770 123 4567"): self.assertEqual(L.wa_local(n), "07701234567", repr(n))
        for n in ("0660000000", "077012345", "077012345678", "06701234567", "", None, "abc"): self.assertIsNone(L.wa_local(n), repr(n))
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

    def test_p353_single_age_bound_is_completed_and_validated(self):
        for form, want in ((dict(age_min="23"), (23, 65)), (dict(age_max="30"), (18, 30)), (dict(age_min="25", age_max="40"), (25, 40))):
            p, e = L.build_plan(F(**form), IQ, self.OPTS); self.assertIsNone(e, e); pr = p["params"]; self.assertEqual((pr["age_min"], pr["age_max"]), want); self.assertIsNone(L.validate_params(pr, p["usd"], "IQD"))
            self.assertIn("من %d إلى %d" % want, " ".join(b for a, b in p["card"]))
        p, _ = L.build_plan(F(age_min="23"), IQ, self.OPTS); q = dict(p["params"]); del q["age_max"]; self.assertEqual(L.validate_params(q, p["usd"], "IQD"), "age_range")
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

    def test_14d_instagram_placement_without_detection_is_a_warning_not_a_refusal(self):
        pgs = [{"id": "109876543210", "name": "ص", "ig": False}, {"id": "209876543210", "name": "ص2", "ig": True}]
        for pl in ("ig", "both"):
            p, e = L.build_meta_plan(self.FM(placement=pl, page_id="109876543210"), self.FB, {"pages": pgs}); self.assertIsNone(e, pl); self.assertEqual(p["params"]["placements"], list(L.META_PLACE[pl])); self.assertIn("⚠️ إنستغرام غير مؤكد", dict(p["card"]))
            p, e = L.build_meta_plan(self.FM(placement=pl, page_id="209876543210"), self.FB, {"pages": pgs}); self.assertIsNone(e); self.assertNotIn("⚠️ إنستغرام غير مؤكد", dict(p["card"]))        # مكتشف: بلا تحذير
        p, e = L.build_meta_plan(self.FM(placement="fb", page_id="109876543210"), self.FB, {"pages": pgs}); self.assertNotIn("⚠️ إنستغرام غير مؤكد", dict(p["card"]))
        self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))

    def test_14c_plain_post_link_warns_but_video_link_does_not(self):
        for u in ("https://www.facebook.com/share/p/158jnHov6ws/", "https://www.facebook.com/page/posts/123", "https://www.facebook.com/story.php?id=1"):
            p, e = L.build_meta_plan(self.FM(post=u), self.FB); self.assertIsNone(e, u); self.assertIn("رابط منشور عادي", dict(p["card"])["⚠️ تنبيه"], u)      # تنبيه فقط، ما يرفض
        for u in ("https://www.facebook.com/photo?fbid=1439949334812710&set=a.498927765581543", "https://www.facebook.com/photo.php?fbid=1", "https://www.facebook.com/mypage/photos/a.1/2/"):
            p, e = L.build_meta_plan(self.FM(post=u), self.FB); self.assertIsNone(p, u); self.assertIn("رابط صورة", e, u)                                  # صورة: ترفض قبل الإجراء (نفس رفض الـBroker photo_post_not_supported)
        for u in ("https://fb.watch/L9MP0g4T2x/", "https://www.facebook.com/reel/123456", "https://www.facebook.com/share/r/abc123/", "https://www.facebook.com/share/v/abc123/", "https://www.facebook.com/page/videos/123"):
            p, e = L.build_meta_plan(self.FM(post=u), self.FB); self.assertIsNone(e, u); self.assertNotIn("⚠️ تنبيه", dict(p["card"]), u)

    def test_14b_meta_countries_by_tenant_allowed_list_and_provinces_only_with_iraq_alone(self):
        OPT = {"countries": ["IQ", "SA", "KW"]}
        p, e = L.build_meta_plan(self.FM(), self.FB); self.assertEqual(p["params"]["countries"], ["IQ"])                                                  # الافتراضي العراق
        p, e = L.build_meta_plan(self.FM(countries=["SA", "kw"]), self.FB, OPT); self.assertIsNone(e); self.assertEqual(p["params"]["countries"], ["SA", "KW"]); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        self.assertIn("السعودية، الكويت", dict(p["card"])["الدول"])
        for bad_opts, cs in ((None, ["SA"]), ({"countries": ["IQ"]}, ["IQ", "SA"]), (OPT, ["EG"])):
            p, e = L.build_meta_plan(self.FM(countries=cs), self.FB, bad_opts); self.assertIsNone(p, cs); self.assertIn("غير مسموحة", e)                      # دولة غير مفعّلة لحسابه ترفض بالخادم مهما كان النموذج
        p, e = L.build_meta_plan(self.FM(countries=["IQ"]), self.FB, OPT); self.assertIsNone(e)
        pr = dict(p["params"], provinces=["بغداد"]); self.assertIsNone(L.validate_meta_params(pr, p["usd"], "USD"))
        self.assertEqual(L.validate_meta_params(dict(pr, countries=["IQ", "SA"]), p["usd"], "USD"), "provinces")                                           # المحافظات مع العراق وحده فقط
        p, e = L.build_meta_plan(self.FM(countries=["IQ", "SA"]), self.FB, OPT); self.assertIsNone(e); self.assertNotIn("provinces", p["params"])

    def test_14_meta_validate_params_tamper(self):
        p, _ = L.build_meta_plan(self.FM(), self.FB); pr, usd = p["params"], p["usd"]
        for k, v in (("budget_usd", 500.0), ("budget_mode", "daily"), ("activate_now", False), ("days", 40), ("post_url", "https://x.com/y"), ("countries", ["saudi"]), ("countries", []), ("countries", ["SA", "SA"]), ("whatsapp", "1"), ("genders", ["1"]), ("link_url", "https://a.com"), ("objective_key", "dm"), ("extra", 1)):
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


class TVIEWS(unittest.TestCase):
    ACC = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}

    def test_views_plan_no_extra_fields_and_validates(self):
        F = {"objective": "views", "codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "name": "مشاهدات", "whatsapp": "07701234567", "url": "https://evil.com", "page_name": "x"}
        p, e = L.build_plan(F, self.ACC); self.assertIsNone(e, e); pr = p["params"]; self.assertEqual(pr["objective"], "views")
        for k in ("whatsapp_number", "landing_url", "page_name", "smart"): self.assertNotIn(k, pr)                           # حقول الأهداف الثانية ما تروح مع المشاهدات
        self.assertIn(("الهدف", "مشاهدات فيديو"), p["card"]); self.assertIn(("التفاصيل", "تحسين على مشاهدات الفيديو (بدون رابط)"), p["card"]); self.assertIsNone(L.validate_params(pr, p["usd"], "IQD"))
        self.assertIsNotNone(L.validate_params({**pr, "landing_url": "https://a.com"}, p["usd"], "IQD")); self.assertIsNotNone(L.validate_params({**pr, "objective": "nope"}, p["usd"], "IQD"))
        p, e = L.build_plan({**F, "mode": "smart"}, self.ACC); self.assertNotIn("smart", p["params"])                           # سمارت لواتساب فقط


class TTRIAL(unittest.TestCase):
    """v38: حسابات التجربة ترفع بسقف 50$ للرفعة (المشتركون 300$)."""
    ACC = {"id": "7593807340588253185", "name": "x", "currency": "USD"}
    F = {"objective": "views", "codes": "AbCdEf123456789", "currency": "USD", "days": "1"}

    def test_trial_cap_50_vs_300_all_builders(self):
        self.assertEqual((L.cap_of({"trial": True}), L.cap_of({}), L.cap_of(None)), (50, 300, 300))
        p, e = L.build_plan({**self.F, "budget": "50"}, self.ACC, {"trial": True}); self.assertIsNone(e)
        p, e = L.build_plan({**self.F, "budget": "51"}, self.ACC, {"trial": True}); self.assertIsNone(p); self.assertIn("التجربة المجانية 50$", e); self.assertIn("اشترك", e)
        p, e = L.build_plan({**self.F, "budget": "51"}, self.ACC, {}); self.assertIsNone(e)                                           # المشترك
        p, e = L.build_plan({**self.F, "budget": "301"}, self.ACC, {}); self.assertIn("فوق حد الموقع 300$", e)
        mf = {"objective": "whatsapp", "post": "https://fb.watch/abc123/", "budget": "51", "currency": "USD", "days": "1", "whatsapp": "07701234567"}
        p, e = L.build_meta_plan(mf, {"id": "act_1234567", "name": "f", "currency": "USD"}, {"trial": True}); self.assertIsNone(p); self.assertIn("التجربة", e)
        p, e = L.build_meta_plan(mf, {"id": "act_1234567", "name": "f", "currency": "USD"}, {}); self.assertIsNone(e)
        sf = {"objective": "vid", "budget": "51", "currency": "USD", "days": "1", "headline": "x", "brand_name": "y", "media_id": MA}
        o = {"snap_media": [{"id": MA, "name": "v"}], "snap_regions": [], "snap_interests": []}
        p, e = L.build_snap_plan({**sf, "objective": "vid"}, {"id": SA, "name": "s", "currency": "USD"}, {**o, "trial": True}); self.assertIsNone(p); self.assertIn("التجربة", e)
        p, e = L.build_snap_plan({**sf, "objective": "vid"}, {"id": SA, "name": "s", "currency": "USD"}, o); self.assertIsNone(e, e)


SA, MA, MB = "5a1b2c3d-1111-4222-8333-444455556666", "11111111-2222-4333-8444-555555555555", "22222222-3333-4444-8555-666666666666"


class TSNAP(unittest.TestCase):
    """سناب: مسودة متوقفة (زيارات/مشاهدات)، كل الاختيارات من قراءات سناب المخزنة فقط."""
    SN = {"id": SA, "name": "حساب سناب <b>", "currency": "USD"}
    SI = {"id": SA, "name": "سناب دينار", "currency": "IQD"}
    OPTS = {"snap_regions": [{"id": "101", "name": "بغداد"}, {"id": "102", "name": "البصرة"}, {"id": "bad id", "name": "x"}], "snap_interests": [{"id": "SLC_%d" % i, "name": "اهتمام %d" % i} for i in range(1, 15)],
            "snap_media": [{"id": MA, "name": "فيديو 1"}, {"id": MB, "name": "فيديو 2"}, {"id": "not-a-uuid", "name": "x"}]}

    def F(self, **k):
        d = {"objective": "trf", "url": "https://wa.twasuliraq.com/w/abcd1234", "budget": "10", "currency": "USD", "days": "2", "name": "حملة سناب", "headline": "اطلب الآن", "brand_name": "متجري", "cta": "SHOP_NOW", "media_id": MA}
        d.update(k); return d

    def test_01_trf_plan_shape_and_paused_note(self):
        p, e = L.build_snap_plan(self.F(), self.SN, self.OPTS); self.assertIsNone(e, e)
        self.assertEqual(p["kind"], "snap_launch"); self.assertEqual(p["usd"], 10.0); self.assertEqual(p["currency"], "USD")
        pr = p["params"]; self.assertEqual((pr["account_id"], pr["objective"], pr["budget"], pr["days"], pr["media_id"], pr["landing_url"], pr["cta"], pr["lang"]), (SA, "trf", 10.0, 2, MA, "https://wa.twasuliraq.com/w/abcd1234", "SHOP_NOW", "ar"))
        for bad in ("activate_now", "file_id", "pixel_id", "regions", "interests", "gender", "min_age"): self.assertNotIn(bad, pr)
        txt = " ".join(v for _, v in p["card"]); self.assertIn("متوقفة", txt); self.assertIn("Snap Ads Manager", txt); self.assertIn("فيديو 1", txt); self.assertIn(("الدول", "العراق (كل المحافظات)"), p["card"])
        self.assertIsNone(L.validate_snap_params(pr, p["usd"], "USD"))

    def test_02_vid_has_no_url_or_cta_and_iqd_conversion(self):
        p, e = L.build_snap_plan(self.F(objective="vid", url="", cta="SHOP_NOW", budget="25000", currency="IQD"), self.SI, self.OPTS); self.assertIsNone(e, e)
        pr = p["params"]; self.assertEqual(pr["budget"], 25000); self.assertNotIn("landing_url", pr); self.assertNotIn("cta", pr); self.assertAlmostEqual(p["usd"], 16.08, 2)
        self.assertIsNone(L.validate_snap_params(pr, p["usd"], "IQD"))
        p, e = L.build_snap_plan(self.F(budget="10", currency="USD"), self.SI, self.OPTS); self.assertEqual(p["params"]["budget"], round(10 * L.FX))      # دولار ← حساب دينار
        p, e = L.build_snap_plan(self.F(budget="31100", currency="IQD"), self.SN, self.OPTS); self.assertEqual(p["params"]["budget"], round(31100 / L.FX, 2))   # دينار ← حساب دولار

    def test_03_targeting_from_server_lists_only(self):
        p, e = L.build_snap_plan(self.F(regions=["101", "102", "101"], interests=["SLC_1", "SLC_2"], age_min="21", age_max="34", gender="female", lang="ku"), self.SN, self.OPTS); self.assertIsNone(e, e)
        pr = p["params"]; self.assertEqual((pr["regions"], pr["interests"], pr["min_age"], pr["max_age"], pr["gender"], pr["lang"]), (["101", "102"], ["SLC_1", "SLC_2"], 21, 34, "f", "ku"))
        self.assertIn(("الدول", "العراق — بغداد، البصرة"), p["card"]); self.assertIsNone(L.validate_snap_params(pr, p["usd"], "USD"))
        p, e = L.build_snap_plan(self.F(regions="101", lang=""), self.SN, self.OPTS); self.assertEqual((p["params"]["regions"], p["params"]["lang"]), (["101"], ""))      # قيمة وحدة كنص + كل اللغات
        for form, frag in (({"regions": ["999"]}, "محافظة"), ({"regions": ["bad id"]}, "محافظة"), ({"interests": ["SLC_99"]}, "الاهتمامات"), ({"interests": ["x; drop"]}, "الاهتمامات"),
                           ({"interests": ["SLC_%d" % i for i in range(1, 12)]}, "الحد الأقصى 10"), ({"age_min": "17"}, "العمر"), ({"age_max": "51"}, "العمر"), ({"age_min": "40", "age_max": "30"}, "أصغر"),
                           ({"gender": "x"}, "الجنس"), ({"lang": "fr"}, "اللغة")):
            p, e = L.build_snap_plan(self.F(**form), self.SN, self.OPTS); self.assertIsNone(p, form); self.assertIn(frag, e, form)

    def test_04_media_must_be_from_own_library(self):
        for form, o, frag in (({"media_id": "33333333-4444-4555-8666-777777777777"}, self.OPTS, "اختار الفيديو"), ({"media_id": ""}, self.OPTS, "اختار الفيديو"), ({"media_id": "not-a-uuid"}, self.OPTS, "اختار الفيديو"), ({}, {**self.OPTS, "snap_media": []}, "ما لقيت فيديوات"), ({}, {}, "ما لقيت فيديوات")):
            p, e = L.build_snap_plan(self.F(**form), self.SN, o); self.assertIsNone(p, form); self.assertIn(frag, e, form)

    def test_05_money_objective_text_and_account_rules(self):
        for form, frag in (({"objective": "sal"}, "هدف"), ({"objective": "whatsapp"}, "هدف"), ({"objective": "leads"}, "هدف"), ({"budget": "0.5"}, "الحد الأدنى"), ({"budget": "5,000"}, "فواصل"), ({"budget": "400"}, "فوق حد"), ({"budget": "5", "currency": ""}, "عملة"),
                           ({"days": "0"}, "1 و 30"), ({"days": "31"}, "1 و 30"), ({"days": "x"}, "رقم"), ({"url": "http://a.com"}, "https"), ({"url": ""}, "https"), ({"cta": "HACK"}, "الإجراء"), ({"headline": "x" * 35}, "34"), ({"brand_name": "y" * 26}, "25"), ({"headline": "<b>"}, "< >")):
            p, e = L.build_snap_plan(self.F(**form), self.SN, self.OPTS); self.assertIsNone(p, form); self.assertIn(frag, e, form)
        for acct in (None, {}, {"id": "7593807340588253185", "currency": "USD"}, {"id": SA.upper(), "currency": "USD"}, {"id": SA, "currency": "EUR"}):
            p, e = L.build_snap_plan(self.F(), acct, self.OPTS); self.assertIsNone(p, acct)
        p, e = L.build_snap_plan(self.F(headline="", brand_name=""), {"id": SA, "name": "اسم الحساب الطويل جداً جداً جداً", "currency": "USD"}, self.OPTS); self.assertEqual((p["params"]["headline"], p["params"]["brand_name"]), ("حملة سناب", "اسم الحساب الطويل جداً جداً جداً"[:25]))   # افتراضات

    def test_06_worker_validator_rejects_tamper(self):
        p, e = L.build_snap_plan(self.F(regions=["101"], interests=["SLC_1"], age_min="21", gender="male"), self.SN, self.OPTS); base, usd = p["params"], p["usd"]; self.assertIsNone(L.validate_snap_params(base, usd, "USD"))
        for k, v in (("activate_now", True), ("file_id", "abcdefghij12"), ("pixel_id", MA), ("evil", 1), ("account_id", "7593"), ("objective", "sal"), ("budget", 1000), ("budget", True), ("days", 0), ("days", 31), ("days", True), ("name", ""), ("name", "a\nb"), ("media_id", "x"),
                     ("headline", ""), ("headline", "x" * 35), ("brand_name", "y" * 26), ("brand_name", "<i>"), ("landing_url", "http://a.com"), ("cta", "HACK"), ("regions", []), ("regions", ["1", "1"]), ("regions", ["x"]), ("regions", "101"), ("regions", ["1"] * 26),
                     ("interests", []), ("interests", ["SLC_1", "SLC_1"]), ("interests", ["x"]), ("interests", ["SLC_%d" % i for i in range(1, 12)]), ("min_age", 17), ("min_age", 99), ("max_age", 10), ("gender", "a"), ("gender", "male"), ("lang", "fr")):
            self.assertIsNotNone(L.validate_snap_params({**base, k: v}, usd, "USD"), (k, v))
        self.assertIsNotNone(L.validate_snap_params({k: v for k, v in base.items() if k != "landing_url"}, usd, "USD")); self.assertIsNotNone(L.validate_snap_params({k: v for k, v in base.items() if k != "media_id"}, usd, "USD"))
        for bad_usd, cur in ((0.5, "USD"), (301, "USD"), (usd, "EUR"), ("x", "USD"), (usd * 2, "USD")): self.assertIsNotNone(L.validate_snap_params(base, bad_usd, cur), (bad_usd, cur))
        self.assertIsNotNone(L.validate_snap_params([], usd, "USD"))
        v, _ = L.build_snap_plan(self.F(objective="vid", url=""), self.SN, self.OPTS); self.assertIsNotNone(L.validate_snap_params({**v["params"], "landing_url": "https://a.com"}, v["usd"], "USD")); self.assertIsNotNone(L.validate_snap_params({**v["params"], "cta": "MORE"}, v["usd"], "USD"))


class TFB(unittest.TestCase):
    def test_fb_account_and_pages_input(self):
        F, P = L.fb_account_input, L.fb_page_inputs
        for raw, want in (("1234567890123", "1234567890123"), ("act_1234567890123", "1234567890123"), (" 1234 5678 90123 ", "1234567890123"), ("https://adsmanager.facebook.com/x?act=1234567890123&business_id=99", "1234567890123"),
                          ("٣٤٥٦٧٨٩٠١٢٣٤٥", "3456789012345"), ("abc", ""), ("12", ""), ("", ""), (None, ""), ("act=123456&x=1", "123456")): assert F(raw) == want, (raw, F(raw))
        assert P("109876543210, 209876543210\n109876543210 https://x/?id=309876543210 abc 12") == ["109876543210", "209876543210", "309876543210"]; assert len(P(" ".join(str(10000 + i) for i in range(20)))) == 5 and P(None) == []


class TV53(unittest.TestCase):
    """v53: أماكن عرض فيسبوك (فيس/إنستغرام/الاثنين) + الاستهداف التفصيلي بالاهتمامات (من بحث المستخدم نفسه فقط)."""
    FB = {"id": "act_1143673748321865", "name": "محمد جديد 1", "currency": "USD"}
    PGS = [{"id": "109876543210", "name": "بدون إنستغرام", "ig": False}, {"id": "209876543210", "name": "مع إنستغرام", "ig": True}]
    PK = [{"id": "6003139266461", "name": "Cosmetics"}, {"id": "6003277229371", "name": "Skin care"}, {"id": "6003012345678", "name": "Makeup"}]

    def F(self, **k):
        d = {"objective": "whatsapp", "post": "https://fb.watch/L9MP0g4T2x/", "budget": "10", "currency": "USD", "days": "1", "name": "ت", "whatsapp": "07811317191", "page_id": "209876543210"}; d.update(k); return d

    def build(self, form, **o): return L.build_meta_plan(form, self.FB, {"pages": self.PGS, **o})

    def test_01_placements_tokens_and_cards(self):
        for k, toks, lab in (("fb", ["facebook_feed", "facebook_reels", "facebook_stories"], "فيسبوك فقط"), ("ig", ["instagram_feed", "instagram_reels", "instagram_stories"], "إنستغرام فقط"), ("both", None, "فيسبوك + إنستغرام")):
            p, e = self.build(self.F(placement=k)); self.assertIsNone(e, k)
            self.assertEqual(p["params"]["placements"], toks or L.META_PLACE["fb"] + L.META_PLACE["ig"]); self.assertIn(lab, dict(p["card"])["أماكن العرض"])
            self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"), k)
        p, e = self.build(self.F()); self.assertNotIn("placements", p["params"])                      # بدون اختيار = السلوك القديم (ميتا تلقائي)
        p, e = self.build(self.F(placement="fb", page_id="109876543210")); self.assertIsNone(e)       # فيسبوك فقط مسموح لصفحة بلا إنستغرام

    def test_02_instagram_needs_linked_instagram_and_bad_values(self):
        for pl in ("ig", "both"):
            p, e = self.build(self.F(placement=pl, page_id="109876543210")); self.assertIsNone(e); self.assertIn("⚠️ إنستغرام غير مؤكد", dict(p["card"]))      # v66: تحذير مو رفض
        p, e = self.build(self.F(placement="messenger")); self.assertIsNone(p); self.assertIn("أماكن العرض", e)
        p, e = L.build_meta_plan(self.F(placement="ig"), self.FB); self.assertIsNone(e); self.assertIn("⚠️ إنستغرام غير مؤكد", dict(p["card"]))      # بدون قائمة صفحات: تحذير (ميتا تقرر)

    def test_03_placements_validation_tamper(self):
        p, _ = self.build(self.F(placement="both")); pr, usd = p["params"], p["usd"]
        for bad in (["messenger_inbox"], [], ["facebook_feed", "facebook_feed"], "facebook_feed", ["x"] * 7, [1]):
            q = dict(pr); q["placements"] = bad; self.assertTrue(L.validate_meta_params(q, usd, "USD"), bad)
        q = dict(pr); q["placements"] = ["instagram_explore"]; self.assertTrue(L.validate_meta_params(q, usd, "USD"))

    def test_04_interests_only_from_own_search(self):
        ids = [x["id"] for x in self.PK]
        p, e = self.build(self.F(interest_pick=ids), meta_picked=self.PK); self.assertIsNone(e); self.assertEqual(p["params"]["interests"], ids)
        self.assertIn("3 اهتمام", dict(p["card"])["الاستهداف التفصيلي"]); self.assertIn("Cosmetics", dict(p["card"])["الاستهداف التفصيلي"])
        self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        p, e = self.build(self.F(interest_pick=["6009999999999"]), meta_picked=self.PK); self.assertIsNone(p); self.assertIn("انتهت صلاحيتها", e)      # id ما رجع من بحثه
        p, e = self.build(self.F(interest_pick=ids)); self.assertIsNone(p)                                                                        # بدون نتائج بحث ← رفض
        p, e = self.build(self.F(interest_pick=["12"]), meta_picked=self.PK); self.assertIsNone(p)
        many = [{"id": str(6000000000000 + i), "name": "n%d" % i} for i in range(151)]      # v135: الحد 150 لفيسبوك (كان 50)
        p, e = self.build(self.F(interest_pick=[x["id"] for x in many]), meta_picked=many); self.assertIsNone(p); self.assertIn("150", e)
        p, e = self.build(self.F(interest_pick=[x["id"] for x in many[:150]]), meta_picked=many); self.assertIsNone(e); self.assertEqual(len(p["params"]["interests"]), 150); self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"))
        q = dict(p["params"]); q["interests"] = [x["id"] for x in many]; self.assertEqual(L.validate_meta_params(q, p["usd"], "USD"), "interests")      # 151 مرفوض بالمدقق

    def test_05_whatsapp_gender_and_age_v135(self):
        p, e = self.build(self.F(objective="whatsapp", gender="female", age_min="25", age_max="45")); self.assertIsNone(e)
        pr = p["params"]; self.assertEqual((pr["gender"], pr["age_min"], pr["age_max"]), ("female", 25, 45)); self.assertNotIn("genders", pr); self.assertNotIn("objective_key", pr)      # مفاتيح البروكر الأصلية لعملية الرسائل
        self.assertIsNone(L.validate_meta_params(pr, p["usd"], "USD")); c = dict(p["card"]); self.assertEqual(c["الجنس"], "إناث"); self.assertIn("من 25 إلى 45", c["العمر"])
        p, e = self.build(self.F(objective="whatsapp", gender="male")); self.assertIsNone(e); self.assertEqual(p["params"]["gender"], "male"); self.assertNotIn("age_min", p["params"])
        p, e = self.build(self.F(objective="whatsapp", gender="all")); self.assertIsNone(e); self.assertNotIn("gender", p["params"])          # الكل = بلا مفتاح (السلوك القديم)
        for bad in (dict(age_min="17"), dict(age_max="66"), dict(age_min="40", age_max="30"), dict(age_min="abc")):
            p, e = self.build(self.F(objective="whatsapp", **bad)); self.assertIsNone(p, bad); self.assertTrue(e, bad)
        p, _ = self.build(self.F(objective="whatsapp", gender="female", age_min="25", age_max="45")); pr = p["params"]
        for k, v in (("gender", "other"), ("gender", ["2"]), ("age_min", 50), ("age_max", 17), ("age_min", True)):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_meta_params(q, p["usd"], "USD"), (k, v))
        q = dict(pr); q["genders"] = ["2"]; self.assertTrue(L.validate_meta_params(q, p["usd"], "USD"))                                      # genders للرسائل مرفوض
        q = dict(pr); q["link_url"] = "https://a.com"; self.assertTrue(L.validate_meta_params(q, p["usd"], "USD"))
        t, _ = self.build(self.F(objective="traffic", url="https://a.com", gender="female", age_min="25")); q = dict(t["params"]); q["gender"] = "female"; self.assertTrue(L.validate_meta_params(q, t["usd"], "USD"))   # gender بغير الرسائل مرفوض (genders هناك)
        self.assertEqual(t["params"]["genders"], ["2"])
        form, extra = L.form_from_params("meta_launch", pr, "USD"); self.assertEqual((form["gender"], form["age_min"], form["age_max"]), ("female", "25", "45"))      # إعادة بناء الخطة تحافظ على الجنس
        p2, e2 = self.build(form); self.assertIsNone(e2); self.assertEqual(p2["params"]["gender"], "female")

    def test_05_interests_validation_tamper_and_all_objectives(self):
        for obj, extra in (("whatsapp", {}), ("traffic", {"url": "https://a.com"}), ("awareness", {}), ("engagement", {})):
            p, e = self.build(self.F(objective=obj, interest_pick=[self.PK[0]["id"]], placement="both", **extra), meta_picked=self.PK); self.assertIsNone(e, obj)
            self.assertIsNone(L.validate_meta_params(p["params"], p["usd"], "USD"), obj)
        pr, usd = p["params"], p["usd"]
        for bad in ([], ["abc"], ["6003139266461", "6003139266461"], "6003139266461", ["1"] * 51, [6003139266461]):
            q = dict(pr); q["interests"] = bad; self.assertTrue(L.validate_meta_params(q, usd, "USD"), bad)

    def test_06_rebuild_keeps_placements_and_interests(self):
        p, e = self.build(self.F(placement="both", interest_pick=[self.PK[0]["id"]]), meta_picked=self.PK); self.assertIsNone(e)
        p2, e2 = L.rebuild_plan("meta_launch", p["params"], self.FB, {}); self.assertIsNone(e2, e2)
        self.assertEqual((p2["params"]["placements"], p2["params"]["interests"]), (p["params"]["placements"], p["params"]["interests"]))
        p3, e3 = L.rebuild_plan("meta_launch", p["params"], self.FB, {}, {"age_min": "20", "age_max": "30"} if False else {"placement": "fb"}); self.assertIsNone(e3); self.assertEqual(p3["params"]["placements"], L.META_PLACE["fb"])


class WebConv(unittest.TestCase):
    """v86: تحويلات موقع ويب. البكسل/الحدث يتحقق منهم الخادم (opts["pixel"] من قراءة المستخدم نفسه)، مو من نص النموذج."""
    PX = {"id": "7716217542079037458", "name": "بكسل نون", "events": ["SHOPPING", "ON_WEB_ORDER", "PAGE_VIEW"]}
    def W(self, **k):
        d = dict(objective="web", url="https://pages.twasuliraq.com/shop-e9ffd4", pixel_id="7716217542079037458", event="SHOPPING", whatsapp=""); d.update(k); return F(**d)
    def test_valid_plan_params_card_and_second_check(self):
        p, e = L.build_plan(self.W(), IQ, {"pixel": self.PX}); self.assertIsNone(e)
        pr = p["params"]; self.assertEqual((pr["objective"], pr["pixel_id"], pr["optimization_event"]), ("web", "7716217542079037458", "SHOPPING"))
        self.assertTrue(pr["landing_url"].startswith("https://pages.twasuliraq.com/shop-e9ffd4?utm_source=tiktok&utm_id=__CAMPAIGN_ID__&utm_campaign=__CAMPAIGN_NAME__")); self.assertNotIn("whatsapp_number", pr); self.assertNotIn("smart", pr)
        c = dict(p["card"]); self.assertIn("بكسل نون", c["التفاصيل"]); self.assertIn("SHOPPING", c["التفاصيل"]); self.assertIn("شرط التحويل", c); self.assertNotIn("تنبيه", c)
        self.assertIsNone(L.validate_params(pr, p["usd"], "IQD"))
    def test_utm_not_duplicated_and_existing_query_kept(self):
        p, _ = L.build_plan(self.W(url="https://a.com/x?ref=1"), IQ, {"pixel": self.PX}); self.assertTrue(p["params"]["landing_url"].startswith("https://a.com/x?ref=1&utm_source=tiktok"))
        p, _ = L.build_plan(self.W(url="https://a.com/x?utm_source=custom"), IQ, {"pixel": self.PX}); self.assertEqual(p["params"]["landing_url"], "https://a.com/x?utm_source=custom")
    def test_pixel_and_event_must_come_from_server_lookup(self):
        for opts, kw in (({}, {}), ({"pixel": None}, {}), ({"pixel": self.PX}, {"pixel_id": "1111111111"}), ({"pixel": self.PX}, {"pixel_id": "abc"}), ({"pixel": self.PX}, {"event": "LANDING_PAGE_VIEW"}),
                         ({"pixel": self.PX}, {"event": "PAGE_VIEW"}), ({"pixel": self.PX}, {"event": "BUTTON"}), ({"pixel": self.PX}, {"event": ""}), ({"pixel": {**self.PX, "events": []}}, {})):
            p, e = L.build_plan(self.W(**kw), IQ, opts); self.assertIsNone(p, (opts, kw)); self.assertTrue(e, (opts, kw))
    def test_unmade_event_rejected_before_upload_p356(self):
        px = {**self.PX, "events": ["SHOPPING", "LANDING_PAGE_VIEW"], "unmade": ["LANDING_PAGE_VIEW"]}
        p, e = L.build_plan(self.W(event="LANDING_PAGE_VIEW"), IQ, {"pixel": px}); self.assertIsNone(p); self.assertIn("LANDING_PAGE_VIEW", e); self.assertIn("غير منشأ" if False else "منشأ", e)
        p, e = L.build_plan(self.W(event="SHOPPING"), IQ, {"pixel": px}); self.assertIsNone(e)
        p, e = L.build_plan(self.W(event="LANDING_PAGE_VIEW"), IQ, {"pixel": {**px, "unmade": []}}); self.assertIsNone(e)      # قراءة قديمة بلا unmade = يمشي (لا نحجب بلا دليل)
    def test_url_rules(self):
        for u in ("", "http://a.com", "https://a b", "javascript:alert(1)", "https://wa.me/9647701234567", "https://api.whatsapp.com/send?phone=1", "https://wa.twasuliraq.com/w/abc", "https://WA.ME/1"):
            p, e = L.build_plan(self.W(url=u), IQ, {"pixel": self.PX}); self.assertIsNone(p, u); self.assertTrue(e, u)
        self.assertIn("واتساب", L.build_plan(self.W(url="https://wa.me/1"), IQ, {"pixel": self.PX})[1])
    def test_second_check_rejects_tampering_and_other_objectives_cannot_carry_pixel(self):
        p, _ = L.build_plan(self.W(), IQ, {"pixel": self.PX}); pr = p["params"]
        for k, v in (("pixel_id", "x"), ("pixel_id", None), ("optimization_event", "BUTTON"), ("landing_url", "http://a.com")):
            bad = dict(pr); bad[k] = v
            if v is None: bad.pop(k)
            self.assertTrue(L.validate_params(bad, p["usd"], "IQD"), (k, v))
        w, _ = L.build_plan(F(), IQ); bad = {**w["params"], "pixel_id": "7716217542079037458"}; self.assertEqual(L.validate_params(bad, w["usd"], "IQD"), "pixel")
        bad = {**w["params"], "landing_url": "https://a.com"}; self.assertEqual(L.validate_params(bad, w["usd"], "IQD"), "landing_url")                   # الرابط ما ينفتح لواتساب
        s, _ = L.build_plan(F(objective="sales", whatsapp=""), IQ); self.assertEqual(L.validate_params({**s["params"], "landing_url": "https://a.com"}, s["usd"], "IQD"), "landing_url")
    def test_other_objectives_unchanged_and_web_listed(self):
        self.assertEqual(L.OBJECTIVES["web"], "تحويلات موقع ويب"); self.assertEqual(set(L.OBJECTIVES) - {"web"}, {"whatsapp", "traffic", "leads", "sales", "views"})
        p, e = L.build_plan(F(objective="traffic", url="https://a.com", whatsapp=""), IQ); self.assertIsNone(e); self.assertNotIn("pixel_id", p["params"]); self.assertEqual(p["params"]["landing_url"], "https://a.com")




class TGuard362(unittest.TestCase):
    """p362: الحارس الذكي اختياري (غير مفعّل افتراضياً)."""
    def test_guard_default_off_and_on_for_all_platforms(self):
        p, e = L.build_plan(F(), IQ); self.assertIsNone(e); self.assertNotIn("guard", p["params"]); self.assertIn("مطفأ", dict(p["card"])["الحارس الذكي"]); self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan(F(guard="1"), IQ); self.assertIsNone(e); self.assertIs(p["params"]["guard"], True); self.assertIn("مفعّل", dict(p["card"])["الحارس الذكي"]); self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        bad = {**p["params"], "guard": "yes"}; self.assertEqual(L.validate_params(bad, p["usd"], "IQD"), "guard")
        p2, e = L.rebuild_plan("tiktok_launch", p["params"], IQ, {}, {}); self.assertIsNone(e); self.assertIs(p2["params"]["guard"], True)

    def test_11_continuous_daily(self):      # v153.6 «مستمر»
        p, e = L.build_plan(F(budget="20", currency="USD", cont="1", days=""), US); self.assertIsNone(e, e)
        pr = p["params"]; self.assertEqual((pr["budget_mode"], pr["days"], pr["budget"]), ("daily", 90, 20.0)); self.assertEqual(p["usd"], 140.0)      # المالك: سقف على 7 أيام
        self.assertIsNone(L.validate_params(pr, p["usd"], "USD")); self.assertNotIn("cont", pr)
        txt = " ".join(a + " " + b for a, b in p["card"]); self.assertIn("مستمر", txt); self.assertIn("يومياً", txt)
        d, e = L.build_plan(F(budget="5", currency="USD", cont="1"), US, {"dg": True}); self.assertIsNone(e, e)      # المعلن: حجز يوم واحد (v164)
        self.assertEqual((d["params"]["days"], d["usd"]), (30, 5.0)); self.assertIsNone(L.validate_params(d["params"], d["usd"], "USD"))
        p, e = L.build_plan(F(budget="20", currency="USD", cont="1"), US, {"dg": True}); self.assertIsNone(e, e); self.assertEqual(p["usd"], 20.0)      # v164: المعلن يحجز يوم واحد فقط
        p, e = L.build_plan(F(budget="400", currency="USD", cont="1"), US, {"dg": True}); self.assertIsNone(p); self.assertIn("السقف", e)      # يومية 400 > سقف الرفعة 300
        p, e = L.build_plan(F(budget="50", currency="USD", cont="1"), US); self.assertIsNone(p)      # 50×7=350 > 300
        p, e = L.build_plan(F(budget="10", currency="USD", cont="1", days="3"), US, {"trial": True}); self.assertIsNone(p)      # تجريبي: 70 > 50
        p, e = L.build_plan(F(budget="20000", currency="IQD", cont="1"), IQ); self.assertIsNone(e, e); self.assertEqual(p["params"]["budget"], 20000)
        self.assertIsNone(L.validate_params(p["params"], p["usd"], "IQD"))
        p, e = L.build_plan(F(budget="5", currency="USD", cont="1", mode="smart"), US); self.assertIsNone(p); self.assertIn("سمارت", e)
    def test_12_continuous_validate_rejects_tampering(self):
        p, _ = L.build_plan(F(budget="5", currency="USD", cont="1"), US); pr, usd = p["params"], p["usd"]
        for k, v in (("days", 60), ("days", 1), ("days", True), ("budget", 500), ("smart", True)):
            q = dict(pr); q[k] = v; self.assertTrue(L.validate_params(q, usd, "USD"), k)
        self.assertTrue(L.validate_params(pr, usd * 10, "USD"))      # المحجوز لازم يطابق يومية × أيام الحجز
        p2, _ = L.build_plan(F(budget="5", currency="USD"), US); q = {**p2["params"], "budget_mode": "daily"}; self.assertTrue(L.validate_params(q, p2["usd"], "USD"))      # total مع days=1 ما يصير daily
    def test_13_continuous_survives_rebuild_and_keeps_window(self):
        d, _ = L.build_plan(F(budget="5", currency="USD", cont="1"), US, {"dg": True})
        r, e = L.rebuild_plan("tiktok_launch", d["params"], US, {}, {"age_min": "20", "age_max": "30"}); self.assertIsNone(e, e)
        self.assertEqual((r["params"]["budget_mode"], r["params"]["days"], r["usd"]), ("daily", 30, 5.0))


if __name__ == "__main__": unittest.main()
