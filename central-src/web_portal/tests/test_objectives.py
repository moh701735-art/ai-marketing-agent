# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from service import objectives as O, launch as L

BUILDER_KEYS = {"tiktok": set(L.OBJECTIVES), "meta": set(L.META_OBJECTIVES), "snapchat": set(L.SNAP_OBJECTIVES)}


class TCatalog(unittest.TestCase):
    def test_01_nine_unified_seven_required_present(self):
        for k in ("messages", "traffic", "sales", "leads", "video_views", "conversions", "live"): self.assertIn(k, O.INFO)
        self.assertEqual(len(O.INFO), 9); self.assertEqual(set(O.ORDER), set(O.INFO))

    def test_02_every_cell_exists_and_unsupported_has_reason(self):
        for p in O.PLATFORMS:
            for u in O.INFO:
                c = O.CAPS[p][u]; self.assertIn(c["status"], (O.READY, O.LIMITED, O.HIDDEN, O.UNSUPPORTED), (p, u))
                if c["status"] == O.UNSUPPORTED: self.assertTrue(c["reason"].strip() and c["key"] is None, (p, u))
                else: self.assertTrue(c["key"] and c["basis"], (p, u))
                if c["status"] in (O.LIMITED,): self.assertTrue(c["warn"], (p, u))
                if c["status"] == O.HIDDEN: self.assertTrue(c["reason"], (p, u))

    def test_03_platform_keys_exist_in_builders_and_are_unique(self):
        for p in O.PLATFORMS:
            keys = [c["key"] for c in O.CAPS[p].values() if c["key"]]
            self.assertEqual(len(keys), len(set(keys)), p)
            for k in keys: self.assertIn(k, BUILDER_KEYS[p], (p, k))      # ما نرسل مفتاح لا يعرفه بناة الخطط
        for p in O.PLATFORMS:          # كل هدف قديم شغّال لا يضيع من الكتالوج (توافق رجوعي)
            for k in BUILDER_KEYS[p]:
                if (p, k) == ("tiktok", "views") or (p, k) == ("tiktok", "web"): continue
                self.assertIn(k, O.LEGACY[p], (p, k))
        self.assertEqual(O.LEGACY["tiktok"]["views"], "video_views")

    def test_04_matrix_matches_code_facts(self):
        m = O.matrix()
        self.assertEqual(m["messages"], {"tiktok": "ready", "meta": "ready", "snapchat": "unsupported"})
        self.assertEqual(m["traffic"], {"tiktok": "ready", "meta": "ready", "snapchat": "ready"})
        self.assertEqual(m["sales"], {"tiktok": "limited", "meta": "unsupported", "snapchat": "unsupported"})
        self.assertEqual(m["leads"], {"tiktok": "ready", "meta": "unsupported", "snapchat": "unsupported"})
        self.assertEqual(m["video_views"], {"tiktok": "hidden", "meta": "unsupported", "snapchat": "ready"})
        self.assertEqual(set(m["live"].values()), {"unsupported"}); self.assertEqual(m["conversions"], {"tiktok": "hidden", "meta": "unsupported", "snapchat": "unsupported"})      # v86: تحويلات موقع ويب مبنية بتيك توك لكن مخفية لحد باتش p337 + objectives-enable
        self.assertEqual((m["awareness"]["meta"], m["engagement"]["meta"]), ("ready", "ready"))

    def test_05_available_filters_hidden_and_marks_unsupported(self):
        tt = O.available("tiktok"); ids = [x["unified"] for x in tt]
        self.assertNotIn("video_views", ids)                                             # مخفي عن العميل
        self.assertNotIn("conversions", ids); self.assertEqual([x for x in tt if x["unified"] == "live"][0]["status"], "unsupported")      # conversions مخفي عن العميل لحد تفعيله
        self.assertNotIn("live", [x["unified"] for x in O.available("tiktok", include_unsupported=False)])
        self.assertIn("video_views", [x["unified"] for x in O.available("tiktok", include_hidden=True)])
        en = O.parse_enabled("tiktok:video_views"); self.assertIn("video_views", [x["unified"] for x in O.available("tiktok", en)])

    def test_06_enable_switch_only_for_hidden(self):
        self.assertEqual(O.parse_enabled("tiktok:video_views,meta:sales, tiktok:live ,bogus,x:y"), frozenset({("tiktok", "video_views")}))     # unsupported ما يتفعّل أبداً
        self.assertEqual(O.parse_enabled(""), frozenset())

    def test_07_resolve_no_silent_fallback(self):
        c, u, err = O.resolve("tiktok", "messages"); self.assertEqual((c["key"], u, err), ("whatsapp", "messages", ""))
        c, u, err = O.resolve("tiktok", "whatsapp"); self.assertEqual((c["key"], u), ("whatsapp", "messages"))             # مفتاح قديم يُقبل
        c, u, err = O.resolve("meta", "engagement"); self.assertEqual(c["key"], "engagement")
        c, u, err = O.resolve("snapchat", "trf"); self.assertEqual((c["key"], u), ("trf", "traffic"))
        for p, o in (("meta", "leads"), ("snapchat", "messages"), ("tiktok", "live"), ("meta", "conversions"), ("meta", "sales")):
            c, u, err = O.resolve(p, o); self.assertIsNone(c); self.assertIn("غير متاح", err); self.assertIn(O.PLAT_AR[p], err)
        c, u, err = O.resolve("tiktok", "video_views"); self.assertIsNone(c); self.assertIn("غير مفعّل", err)               # مخفي
        c, u, err = O.resolve("tiktok", "video_views", O.parse_enabled("tiktok:video_views")); self.assertEqual(c["key"], "views")
        c, u, err = O.resolve("tiktok", "conversions"); self.assertIsNone(c); self.assertIn("غير مفعّل", err)                  # v86: مخفي لحد التفعيل
        c, u, err = O.resolve("tiktok", "conversions", O.parse_enabled("tiktok:conversions")); self.assertEqual((c["key"], u), ("web", "conversions"))
        c, u, err = O.resolve("tiktok", "nonsense"); self.assertIsNone(c); self.assertEqual(err, "هدف غير معروف.")
        c, u, err = O.resolve("tiktok", "awareness"); self.assertIsNone(c)
        self.assertEqual(O.resolve("bogus", "traffic")[2], "منصة غير معروفة.")

    def test_08_sales_tiktok_limited_with_explicit_warning(self):
        c, u, err = O.resolve("tiktok", "sales"); self.assertEqual(c["status"], "limited"); self.assertIn("ضغطات", c["warn"]); self.assertIn("مو على عمليات شراء", c["warn"])
        d = O.describe("tiktok", "sales"); self.assertTrue(d["warn"]); self.assertIn("سيتحوّل", d["note"]); self.assertNotIn("WEB_CONVERSIONS", d["note"] + d["label"])

    def test_09_describe_hides_api_details_except_debug(self):
        d = O.describe("tiktok", "messages"); self.assertEqual(d["label"], "💬 رسائل"); self.assertIn("LEAD_GENERATION", d["debug"]); self.assertNotIn("LEAD_GENERATION", d["label"] + d["note"])
        self.assertIsNone(O.describe("tiktok", "bogus"))

    def test_10_supported_list(self):
        self.assertEqual(O.supported_list("meta"), ["رسائل", "زيارات", "وعي (وصول)", "تفاعل"]); self.assertEqual(O.supported_list("snapchat"), ["زيارات", "مشاهدات"])
        self.assertNotIn("مشاهدات", O.supported_list("tiktok")); self.assertIn("مبيعات", O.supported_list("tiktok"))

    def test_11_no_secrets_in_catalog_text(self):
        blob = repr(O.CAPS) + repr(O.INFO)
        for bad in ("access_token", "secret", "Bearer ", "password"): self.assertNotIn(bad, blob)


if __name__ == "__main__": unittest.main()


class TPlans(unittest.TestCase):
    """لكل خلية مدعومة بالمصفوفة (ready/limited): الهدف الموحد ← خطة بنفس شكل Broker الحالي (انحدار) + بطاقة المراجعة تعرض الهدف الموحد؛ ولكل غير مدعومة: ما في خطة."""
    MA = "11111111-2222-4333-8444-555555555555"; SA = "5a1b2c3d-1111-4222-8333-444455556666"
    TT = {"id": "7593807340588253185", "name": "tt", "currency": "IQD"}; ME = {"id": "act_1419858500253406", "name": "fb", "currency": "USD"}; SN = {"id": "5a1b2c3d-1111-4222-8333-444455556666", "name": "sn", "currency": "USD"}
    FORMS = {
        ("tiktok", "whatsapp"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "whatsapp": "07701234567"},
        ("tiktok", "traffic"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "url": "https://example.com/x"},
        ("tiktok", "leads"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1"},
        ("tiktok", "sales"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1"},
        ("tiktok", "views"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1"},
        ("tiktok", "web"): {"codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "url": "https://pages.twasuliraq.com/shop-e9ffd4", "pixel_id": "7716217542079037458", "event": "SHOPPING"},
        ("meta", "whatsapp"): {"post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "whatsapp": "07701234567"},
        ("meta", "traffic"): {"post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "url": "https://example.com/x"},
        ("meta", "awareness"): {"post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1"},
        ("meta", "engagement"): {"post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1"},
        ("snapchat", "trf"): {"budget": "10", "currency": "USD", "days": "2", "url": "https://wa.twasuliraq.com/w/abcd1234", "headline": "x", "brand_name": "y", "media_id": MA},
        ("snapchat", "vid"): {"budget": "10", "currency": "USD", "days": "2", "headline": "x", "brand_name": "y", "media_id": MA},
    }
    SOPTS = {"snap_media": [{"id": MA, "name": "v"}], "snap_regions": [], "snap_interests": []}

    def build(self, plat, key, form):
        f = {**form, "objective": key}
        if plat == "tiktok": return L.build_plan(f, self.TT, {"pixel": {"id": "7716217542079037458", "name": "PX", "events": ["SHOPPING", "ON_WEB_ORDER", "PAGE_VIEW"]}} if key == "web" else {})
        if plat == "meta": return L.build_meta_plan(f, self.ME, {"pages": [{"id": "109876543210", "name": "صفحة"}]})
        return L.build_snap_plan(f, self.SN, self.SOPTS)

    @staticmethod
    def objkey(plat, plan):
        pr = plan["params"]
        return (pr.get("objective_key") or ("whatsapp" if pr.get("whatsapp") else None)) if plat == "meta" else pr.get("objective")      # فيسبوك: واتساب = المسار القديم بدون objective_key

    def test_01_every_supported_cell_builds_the_same_broker_payload_and_shows_unified_label(self):
        seen = set()
        for plat in O.PLATFORMS:
            for u, c in O.CAPS[plat].items():
                if c["status"] not in (O.READY, O.LIMITED, O.HIDDEN): continue
                form = self.FORMS[(plat, c["key"])]; plan, err = self.build(plat, c["key"], form)
                self.assertIsNone(err, (plat, u, err)); self.assertEqual(self.objkey(plat, plan), c["key"], (plat, u)); seen.add((plat, c["key"]))
                O.apply_to_plan(plan, plat, u); card = dict(plan["card"])
                self.assertEqual(card["الهدف"], O.describe(plat, u)["label"], (plat, u)); self.assertIn("سيتحوّل", card["ملاحظة"]); self.assertEqual(plan["obj"]["unified"], u)
                self.assertNotIn("تنبيه", card, (plat, u))               # لا تحذيرات للعميل ببطاقة المراجعة
        self.assertEqual(seen, set(self.FORMS))                                       # لا هدف مبني بالكود إلا وله اختبار

    def test_02_every_unsupported_cell_has_no_platform_key_and_resolve_refuses(self):
        for plat in O.PLATFORMS:
            for u, c in O.CAPS[plat].items():
                if c["status"] != O.UNSUPPORTED: continue
                cc, uu, err = O.resolve(plat, u); self.assertIsNone(cc, (plat, u)); self.assertIn("غير متاح", err); self.assertIsNone(c["key"])

    def test_03_legacy_objectives_still_build_after_unified_layer(self):
        for plat, key in (("tiktok", "whatsapp"), ("tiktok", "traffic"), ("meta", "whatsapp"), ("snapchat", "trf")):
            plan, err = self.build(plat, key, self.FORMS[(plat, key)]); self.assertIsNone(err); self.assertEqual(self.objkey(plat, plan), key)
