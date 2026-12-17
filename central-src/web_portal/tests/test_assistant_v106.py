# -*- coding: utf-8 -*-
"""v106: الموظف الذكي يفهم رسالة العميل المنظمة (دول + نفي + عمر + اهتمامات + مدة) ويسأل عن الدولة بدل ما يفترض العراق، ويقبل التعديلات بعد البطاقة."""
import os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
sys.path.insert(0, ROOT)
from actions import assistant as A
from service import launch as L

ACC1 = [{"id": "7593807340588253185", "name": "boostpro13", "currency": "IQD", "platform": "tiktok"}]
ACC2 = ACC1 + [{"id": "7598585002137501703", "name": "poost", "currency": "IQD", "platform": "tiktok"}]
WEB = ["IQ", "SA", "KW", "AE", "QA", "BH", "OM", "JO", "EG", "TR"]
CODE = "mwoOohU4Ynovg8sLk2PqR7xZ=="
SAMPLE = """إعدادات الحملة
مدة الحملة 24 ساعة
ميزانية 20 دولار
هدف الحملة: الزيارات (Traffic)
هدف التحسين: النقر على الرابط (Link Clicks)
زر الدعوة إلى الإجراء: تواصل معنا
مكان ظهور الإعلان: TikTok فقط
Audience Expansion: إيقاف (OFF)
الجمهور المستهدف فقط هذا بدون العراق
الدول: السعودية، الكويت، الإمارات، البحرين، عُمان وقطر.
العمر: من 18 إلى 34 سنة.
الجنس: الجميع.
اللغة: العربية.
نظام الجهاز: جميع الأجهزة (iOS وAndroid)
الاهتمامات: PUBG MOBILE, PUBG, PUBG Lovers, Shooter, Battle Royale, Esports (إذا متوفر), battle, pubglovers, esportspubgmobile
واهم شي تضيف هاي الاهتمامات بل حملة
كود #%s
رابط تلقرام https://t.me/+nkEetQbLuTw3Zjcy""" % CODE
FOUND = {"pubgmobile": "111", "pubg": "112", "pubglovers": "113", "shooter": "114", "battleroyale": "115", "esports": "116"}


def lookup(calls=None):
    def lk(acct, names):
        if calls is not None: calls.append((acct, list(names)))
        found, miss = [], []
        for n in names:
            k = "".join(ch for ch in n.lower() if ch.isalnum())
            if k in FOUND: found.append({"id": FOUND[k], "name": n})
            else: miss.append(n)
        return {"found": found, "missing": miss}
    return lk


class T(unittest.TestCase):
    def h(self, text, acc=ACC1, state=None, **o):
        return A.handle(text, acc, {"countries": WEB, "interest_lookup": lookup(), **o}, state)

    def test_01_sample_message_builds_plan_exact(self):
        calls = []
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": lookup(calls)}, None)
        self.assertTrue(r.get("launch"), r.get("reply"))
        p = r["launch"]["plan"]["params"]
        self.assertEqual(p["objective"], "traffic"); self.assertEqual(p["landing_url"], "https://t.me/+nkEetQbLuTw3Zjcy")
        self.assertEqual(p["days"], 1); self.assertEqual(r["launch"]["plan"]["usd"], 20.0)
        self.assertEqual(sorted(p["countries"]), sorted(["SA", "KW", "AE", "BH", "OM", "QA"])); self.assertNotIn("IQ", p["countries"])
        self.assertEqual((p["age_min"], p["age_max"]), (18, 34)); self.assertNotIn("gender", p)
        self.assertEqual(p["interest_ids"], ["111", "112", "113", "114", "115", "116"]); self.assertTrue(p["use_interests"])
        self.assertEqual(p["spark_codes"], ["#" + CODE])
        self.assertEqual(len(calls), 1)
        rep = r["reply"]
        self.assertIn("battle", rep); self.assertIn("esportspubgmobile", rep)      # اللي ما انلقى مذكور صراحة
        self.assertIn("ما انضافت", rep)
        self.assertEqual(r["state"].get("drafted"), 1)

    def test_02_no_country_asks_instead_of_iraq(self):
        r = self.h("ارفع حملة زيارات https://t.me/+abcdefgh ميزانية 20 دولار يوم واحد\nكود #%s" % CODE)
        self.assertFalse(r.get("launch")); self.assertIn("الدولة", r["reply"]); self.assertIn("ما أفترض العراق", r["reply"])
        r2 = self.h("العراق", state=r["state"])
        self.assertEqual(r2["launch"]["plan"]["params"]["countries"], ["IQ"])

    def test_03_single_country_tenant_does_not_ask(self):
        r = A.handle("ارفع حملة زيارات https://t.me/+abcdefgh ميزانية 20 دولار يوم واحد\nكود #%s" % CODE, ACC1, {"countries": ["IQ"]}, None)
        self.assertTrue(r.get("launch"), r.get("reply"))

    def test_04_parse_countries(self):
        pc = A.parse_countries
        self.assertEqual(pc("الدول: السعودية، الكويت وقطر"), (["SA", "KW", "QA"], [], []))
        self.assertEqual(pc("السعودية والامارات بدون العراق"), (["SA", "AE"], ["IQ"], []))
        self.assertEqual(pc("بدون العراق والكويت")[1], ["IQ", "KW"])
        self.assertEqual(pc("بدون العراق، السعودية"), (["SA"], ["IQ"], []))
        self.assertEqual(pc("دول الخليج ماعدا قطر")[0], ["SA", "KW", "AE", "BH", "OM"])
        self.assertEqual(pc("للسعودية وبالكويت")[0], ["SA", "KW"])
        self.assertEqual(pc("الهند وباكستان")[2], ["الهند", "باكستان"])
        self.assertEqual(pc("سلطنة عمان والمملكة العربية السعودية")[0], ["OM", "SA"])
        self.assertEqual(pc("بدون مصروف")[0], [])      # كلمة تشبه اسم دولة لكن مو هي

    def test_05_not_allowed_country_refused(self):
        r = A.handle("ارفع حملة زيارات https://t.me/+abcdefgh ميزانية 20 دولار يوم واحد الدول: الكويت والمغرب\nكود #%s" % CODE, ACC1, {"countries": ["IQ", "KW"]}, None)
        self.assertTrue(r.get("launch"), r.get("reply")); self.assertEqual(r["launch"]["plan"]["params"]["countries"], ["KW"])
        self.assertIn("غير مسموحة", r["reply"]); self.assertIn("المغرب", r["reply"])
        r = A.handle("الدول: المغرب", ACC1, {"countries": ["IQ", "KW"]}, {"form": {"objective": "traffic", "platform": "tiktok", "account_id": ACC1[0]["id"], "codes": ["#" + CODE], "url": "https://t.me/+abcdefgh", "budget": 20, "currency": "USD", "days": 1}})
        self.assertFalse(r.get("launch")); self.assertIn("غير مسموحة", r["reply"]); self.assertIn("الدولة", r["reply"])

    def test_06_age_gender_variants(self):
        for t, w in (("العمر: من 18 إلى 34 سنة", ("18", "34")), ("عمر من 25 الى 45", ("25", "45")), ("من 20 الى 40 سنة", ("20", "40")), ("العمر 23", ("23", None))):
            self.assertEqual(A._age_of(t), w, t)
        g = A.extract("الجنس: ذكور", ACC1, {})
        self.assertEqual(g.get("gender"), "male")
        self.assertEqual(A.extract("الجنس: الجميع", ACC1, {}).get("gender"), "all")

    def test_07_interests_parse(self):
        n, skip = A.parse_interests("الاهتمامات: PUBG MOBILE, PUBG (إذا متوفر), Shooter\nواهم شي")
        self.assertEqual(n, ["PUBG MOBILE", "PUBG", "Shooter"]); self.assertFalse(skip)
        n, _ = A.parse_interests("الاهتمامات:\nPUBG\nShooter\n\nشي ثاني")
        self.assertEqual(n, ["PUBG", "Shooter"])
        n, _ = A.parse_interests("الاهتمامات: PUBG\n- Shooter\n- Esports\nكلام آخر")
        self.assertEqual(n, ["PUBG", "Shooter", "Esports"])
        self.assertEqual(A.parse_interests("بدون اهتمامات"), ([], True))
        self.assertEqual(A.parse_interests("ارفع حملة ميزانية 20"), ([], False))

    def test_08_interest_lookup_failure_and_none_found_halt_honestly(self):
        def bad(acct, names): raise RuntimeError("down")
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": bad}, None)
        self.assertFalse(r.get("launch")); self.assertIn("بدون اهتمامات", r["reply"])
        r = A.handle(SAMPLE, ACC1, {"countries": WEB}, None)
        self.assertFalse(r.get("launch")); self.assertIn("بدون اهتمامات", r["reply"])
        r2 = A.handle("بدون اهتمامات", ACC1, {"countries": WEB}, r["state"])
        self.assertTrue(r2.get("launch"), r2.get("reply")); self.assertNotIn("interest_ids", r2["launch"]["plan"]["params"])

        def none(acct, names): return {"found": [], "missing": names}
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": none}, None)
        self.assertFalse(r.get("launch")); self.assertIn("ما لقيت ولا اهتمام", r["reply"])

    def test_09_update_after_card_changes_only_that_field(self):
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": lookup()}, None)
        r2 = A.handle("خلي الميزانية 30 دولار", ACC1, {"countries": WEB, "interest_lookup": lookup()}, r["state"])
        p = r2["launch"]["plan"]["params"]; self.assertEqual(r2["launch"]["plan"]["usd"], 30.0)
        self.assertEqual(p["countries"], r["launch"]["plan"]["params"]["countries"]); self.assertEqual(p["interest_ids"], r["launch"]["plan"]["params"]["interest_ids"])
        self.assertIn("عدّلتها", r2["reply"])
        r3 = A.handle("بدون الكويت", ACC1, {"countries": WEB, "interest_lookup": lookup()}, r2["state"])
        self.assertNotIn("KW", r3["launch"]["plan"]["params"]["countries"]); self.assertEqual(len(r3["launch"]["plan"]["params"]["countries"]), 5)
        r4 = A.handle("الدول السعودية فقط", ACC1, {"countries": WEB, "interest_lookup": lookup()}, r3["state"])
        self.assertEqual(r4["launch"]["plan"]["params"]["countries"], ["SA"])

    def test_10_new_code_after_card_starts_fresh_campaign(self):
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": lookup()}, None)
        r2 = A.handle("ارفع حملة زيارات https://t.me/+zzzzzzzz ميزانية 10 دولار يوم واحد\nكود #ZZZZZZZZZZZZZZ12345", ACC1, {"countries": WEB}, r["state"])
        self.assertFalse(r2.get("launch")); self.assertIn("الدولة", r2["reply"])      # ما ورث دول/اهتمامات الحملة السابقة
        self.assertNotIn("interest_ids", str(r2["state"]))

    def test_11_gibberish_after_card_is_not_rebuilt(self):
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": lookup()}, None)
        r2 = A.handle("شكراً", ACC1, {"countries": WEB}, r["state"])
        self.assertFalse(r2.get("launch")); self.assertIn("ما لقيت بالرسالة", r2["reply"])
        r3 = A.handle("شلون أغيّر الميزانية؟", ACC1, {"countries": WEB}, r["state"])
        self.assertTrue(r3.get("unknown"))      # سؤال ← الذكاء الاصطناعي

    def test_12_multi_account_still_asks_account_and_country(self):
        r = A.handle(SAMPLE, ACC2, {"countries": WEB, "interest_lookup": lookup()}, None)
        self.assertFalse(r.get("launch")); self.assertIn("الحساب", r["reply"]); self.assertNotIn("الدولة", r["reply"])
        r2 = A.handle("بحساب poost", ACC2, {"countries": WEB, "interest_lookup": lookup()}, r["state"])
        self.assertTrue(r2.get("launch"), r2.get("reply"))

    def test_13_ignored_settings_are_stated_honestly(self):
        r = A.handle(SAMPLE, ACC1, {"countries": WEB, "interest_lookup": lookup()}, None)
        self.assertIn("ما أقدر أغيّرها", r["reply"])


    def test_14_p362_guard_is_optional_only_when_asked(self):
        base = "ارفع حملة ميزانية 25 دولار 3 ايام كود AbCdEf123456"
        self.assertEqual(A.extract(base + " فعل الحارس الذكي", ACC1, {}).get("guard"), "1")
        self.assertIsNone(A.extract(base, ACC1, {}).get("guard")); self.assertIsNone(A.extract(base + " بدون حارس", ACC1, {}).get("guard"))

if __name__ == "__main__": unittest.main()
