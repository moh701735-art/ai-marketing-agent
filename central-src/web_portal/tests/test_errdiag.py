# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import errdiag as E, pages as P

CASES = [  # (رسالة، result، التصنيف المتوقع) — أغلبها أخطاء حقيقية من لقطات المالك/ملف المعرفة
    ("رفض: country_not_available [invalid_params]", {"countries_available": "36", "missing": ["MA"], "stage": "countries"}, "country"),
    ("رفض: الاستهداف مسموح فقط للدول: ACTIVATE_NOW, CALL_TO_ACTION", {}, "country"),
    ("رفض: whatsapp_not_linked [invalid_params]", {}, "whatsapp"),
    ("رفض: post_not_from_selected_page [invalid_params]", {}, "page"),
    ("رفض: post_has_no_video_or_not_on_your_pages [invalid_params]", {}, "page"),
    ("رفض: post_has_no_video_or_not_on_your_pages [invalid_params]", {"budget_usd": 10, "currency": "USD"}, "page"),      # حقل الميزانية بالنتيجة ما يضلل التشخيص
    ("رفض: video subcode 33 (#10) permission pages_read_engagement", {}, "page"),
    ("رفض: [bad_request] platform_code 40002 Due to system maintenance", {}, "temp"),
    ("رفض: This pixel event type does not exist. Please make sure that you have created the pixel event in Events Manager. [bad_request]", {"created_before_failure": {"campaign_id": "1"}}, "pixel_event"),
    ("رفض: [bad_request] platform_code 40002 Due to system maintenance", {"age_min": 23, "location_ids": ["99237"], "interests": 3}, "temp"),   # p354: أسماء مفاتيح النتيجة ما تضلل
    ("رفض: Invalid parameter (subcode 1885316)", {}, "account"),
    ("رفض: E3017 AdSquad ineligible for PIXEL_PURCHASE", {}, "account"),
    ("رفض: ADVERTISER_ACCOUNT_PUNISH", {}, "account"),
    ("رفض: (#200) Ad account owner has NOT grant ads_management or ads_read permission, refer to https://developers.facebook.com/docs [permission_denied]", {}, "adperm"),   # علي: مشاركة بصلاحية ناقصة
    ("رفض: Permissions error | لإنشاء إعلانات للحساب الإعلاني 3007113012883132 أو تعديلها، يرجى التواصل مع أحد المسؤولين للحصول على إذن بدور \"معلن\" أو أعلى. تأكد من أن رمز واجهة API يتضمن الإذن \"ads_management\"", {}, "adperm"),
    ("رفض: photo_post_not_supported [invalid_params]", {}, "photo"),
    ("رفض: [auth_expired]", {}, "auth"),
    ("رفض: tenant_not_ready", {}, "not_ready"),
    ("رفض: platform_not_enabled", {}, "not_enabled"),
    ("رفض: Ad sets that use daily budget must run 24 hours (subcode 1487793)", {}, "budget"),
    ("رفض: Invalid media format or content. The given input is a text-based media. [bad_request]", {"stage": "video_upload"}, "video_link"),          # v108b: رابط vt.tiktok.com (صفحة مو ملف)
    ("رفض: Optimization location doesn't support interactive add-ons [video-fallback: read_video_info_failed: Post has been deleted because it violated community guidelines.] [bad_request]", {"stage": "ad"}, "spark_gone"),
    ("رفض: كل الاهتمامات المحفوظة ما عادت متوفرة عند تيك توك", {}, "targeting"),
    ("plan_platform", {}, "plan"),
    ("رفض: شي غريب جداً 500000", {}, "other"),                                   # أرقام عادية ما تنقلب «خطأ مؤقت»
]


class T(unittest.TestCase):
    def test_01_table(self):
        for m, r, cat in CASES: self.assertEqual(E.diagnose(m, r)["cat"], cat, m)

    def test_02_country_names_arabic_and_count(self):
        d = E.diagnose("رفض: country_not_available", {"countries_available": "36", "missing": ["MA", "JO"]})
        self.assertIn("المغرب", d["why"]); self.assertIn("الأردن", d["why"]); self.assertIn("36", d["why"]); self.assertIn("ما انخلقت حملة", d["fix"])

    def test_03_partial_flag(self):
        self.assertTrue(E.diagnose("رفض: x — انخلق جزء من الحملة قبل الفشل (…)", {})["partial"])
        self.assertTrue(E.diagnose("رفض: x", {"created_before_failure": {"campaign_id": "1"}})["partial"]); self.assertFalse(E.diagnose("رفض: x", {})["partial"])

    def test_04_unknown_does_not_guess_and_every_rule_complete(self):
        d = E.diagnose("???", None); self.assertEqual(d["cat"], "other"); self.assertIn("ما قدرنا نحدد", d["why"])
        for cat, icon, title, why, fix, action, rx in E.RULES: self.assertTrue(icon and title and (fix or cat == "country") and action in ("edit", "plans", "link", "none"), cat)

    def test_05_failed_action_page_shows_card_details_and_escapes(self):
        a = {"status": "failed", "kind": "tiktok_launch", "ad_account": "7593807340588253185", "action_id": "12345678-aaaa-bbbb-cccc-1234567890ab", "message": "رفض: country_not_available [invalid_params] <script>x</script>",
             "result": {"countries_available": "36", "missing": ["MA"], "stage": "countries"}, "card": [["الدول", "المغرب"]]}
        h = P.action_page(a, "csrf")
        self.assertIn("الدولة غير متاحة", h); self.assertIn("المغرب", h); self.assertIn("شنو تسوي", h); self.assertIn("/account/tiktok/7593807340588253185", h); self.assertIn("<details>", h)
        self.assertNotIn("<script>x", h); self.assertIn("&lt;script&gt;", h); self.assertIn("wa.me/", h); self.assertIn("12345678", h)

    def test_06_done_and_status_pages_unchanged(self):
        ok = P.action_page({"status": "done", "kind": "tiktok_launch", "message": "تيك توك قبل", "result": {"campaign_id": "1883000000000001"}, "card": []}, "csrf")
        self.assertNotIn("شنو تسوي", ok)
        st = P.action_page({"status": "failed", "kind": "campaign_status", "message": "رفض: x", "result": {}, "card": []}, "csrf"); self.assertNotIn("شنو تسوي", st)

    def test_page_hint_mentions_plain_share_links(self):
        d = E.diagnose("رفض: post_has_no_video_or_not_on_your_pages [invalid_params]", {}); self.assertEqual(d["cat"], "page"); self.assertIn("/share/p/", d["fix"])

    def test_page_card_names_the_post_page_when_broker_returns_post_ids(self):
        res = {"stage": "post", "follow": "302 www.facebook.com > -> www.facebook.com/permalink.php", "pages_n": "9", "post_ids": {"page": "61552534012109", "post": "pfbid02DW44QKBEkihdqQhmVeXfVgF"}, "currency": "USD"}      # نتيجة المالك الحرفية
        d = E.diagnose("رفض: post_has_no_video_or_not_on_your_pages [invalid_params]", res); self.assertEqual(d["cat"], "page")
        self.assertIn("61552534012109", d["why"]); self.assertIn("9 صفحات", d["why"]); self.assertIn("اعرض فيديوهات الصفحة", d["fix"]); self.assertIn("ربط فيسبوك بالمشاركة", d["fix"])
        for bad in ({}, {"post_ids": {"page": "x<b>"}}, {"post_ids": "z"}): self.assertNotIn("تابع لصفحة رقمها", E.diagnose("رفض: post_has_no_video_or_not_on_your_pages", bad)["why"])      # بلا رقم صالح: النص العام


    def test_page_card_carries_page_id_only_for_page_category_and_valid_ids(self):
        res = {"post_ids": {"page": "100063929725365"}, "pages_n": "10"}
        self.assertEqual(E.diagnose("رفض: post_has_no_video_or_not_on_your_pages", res)["page_id"], "100063929725365")
        self.assertEqual(E.diagnose("رفض: post_has_no_video_or_not_on_your_pages", {"post_ids": {"page": "x<b>"}})["page_id"], "")
        self.assertEqual(E.diagnose("(#200) Ad account owner has NOT grant ads_management", res)["page_id"], "")      # تصنيف ثاني = بلا زر
        self.assertEqual(E.diagnose("خطأ مجهول تماماً")["page_id"], "")
        act = {"status": "failed", "kind": "meta_launch", "message": "رفض: post_has_no_video_or_not_on_your_pages [invalid_params]", "result": res, "card": [], "ad_account": "act_3007113012883132", "action_id": "abcdef12-0000-0000-0000-000000000000"}
        h = P.action_page(act, "csrf"); self.assertIn("/link/facebook-share?s=1&amp;page=100063929725365", h)
        bad = dict(act, result={"post_ids": {"page": "1\"><script>"}}); self.assertNotIn("link/facebook-share?s=1", P.action_page(bad, "csrf"))

    def test_interactive_addons_rejection_is_a_spark_video_problem_not_targeting(self):
        msg = "رفض: Optimization location doesn't support interactive add-ons [bad_request] — انخلق جزء من الحملة قبل الفشل"
        d = E.diagnose(msg, {"stage": "ad", "interests": [], "videos_ok": "1", "page_title": "بالواتساب +9647819560502", "campaign_id": "1883667747283010", "adgroup_id": "1883667729748066"})      # نتيجة المالك الحرفية
        self.assertEqual(d["cat"], "spark"); self.assertIn("إضافات تفاعلية", d["title"]); self.assertIn("كود Spark جديد", d["fix"]); self.assertTrue(d["partial"])

    def test_p361_platform_scope_tiktok_errors_never_say_facebook(self):
        tt = lambda m, r=None: E.diagnose(m, r or {}, "tiktok_launch")
        mt = lambda m, r=None: E.diagnose(m, r or {}, "meta_launch")
        d = tt("رفض: page_required [invalid_params]"); self.assertEqual(d["cat"], "tt_page"); self.assertNotIn("فيسبوك", d["title"] + d["fix"])      # حالة المالك: رفعة تيك توك فشلت بـpage_required فطلعت «مشكلة بصفحة فيسبوك»
        self.assertEqual(mt("رفض: page_required [invalid_params]")["cat"], "page")
        d = tt("رفض: no usable video (private, expired code, or not authorized) [invalid_params]"); self.assertEqual(d["cat"], "spark_unusable"); self.assertIn("Spark", d["fix"])      # قبل: «الحساب غير مربوط»
        self.assertEqual(tt("رفض: object does not exist")["cat"], "other"); self.assertEqual(mt("رفض: object does not exist")["cat"], "page")
        self.assertEqual(tt("رفض: photo_post_not_supported")["cat"], "other"); self.assertEqual(mt("رفض: photo_post_not_supported")["cat"], "photo")
        self.assertEqual(mt("رفض: This pixel event type does not exist")["cat"], "other")
        d = tt("رفض: tenant_not_ready"); self.assertEqual(d["cat"], "not_ready"); self.assertNotIn("فيسبوك", d["why"]); self.assertIn("فيسبوك", E.diagnose("رفض: tenant_not_ready", {}, "meta_launch")["why"])
        self.assertEqual(tt("رفض: country_not_available")["cat"], "country")
        for m, r, cat in CASES: self.assertTrue(E.diagnose(m, r, None)["cat"] == cat)      # kind غير معروف = سلوك قديم


if __name__ == "__main__": unittest.main()
