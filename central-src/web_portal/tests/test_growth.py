# -*- coding: utf-8 -*-
"""الفحص الإعلاني المجاني (v84a): التحليل الحتمي، المدخلات، النسخة الآمنة للمشاركة، وفحص نص الذكاء الاصطناعي."""
import json, os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import growth_analyze as ga
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from web_portal.actions import review

BASE = {"platform": "tiktok", "objective": "messages", "currency": "USD", "spend": "10", "messages": "40", "impressions": "50000", "clicks": "400", "days": "2"}


def run(**kw):
    f = dict(BASE); f.update(kw)
    for k in [k for k, v in f.items() if v is None]: f.pop(k)
    inp, err = ga.parse_form(f); assert err is None, err
    return inp, ga.analyze(inp)


class TParse(unittest.TestCase):
    def test_thresholds_match_the_smart_employee(self):
        self.assertEqual((ga.GOOD_COST, ga.OK_COST, ga.ZERO_SPEND, ga.MIN_SPEND, ga.FX), (review.GOOD_COST, review.OK_COST, review.ZERO_SPEND, review.MIN_SPEND, review.FX))

    def test_valid_and_conversion_and_arabic_digits(self):
        i, e = ga.parse_form(BASE); self.assertIsNone(e); self.assertEqual((i["spend_usd"], i["messages"], i["days"]), (10.0, 40, 2))
        i, _ = ga.parse_form({**BASE, "currency": "IQD", "spend": "15,550"}); self.assertEqual(i["spend_usd"], 10.0)
        i, _ = ga.parse_form({**BASE, "spend": "١٢٫٥", "messages": "٤٠", "clicks": "1,200"}); self.assertEqual((i["spend_usd"], i["messages"], i["clicks"]), (12.5, 40, 1200))

    def test_rejections(self):
        bad = lambda **kw: ga.parse_form({**BASE, **kw})[1]
        self.assertEqual(bad(platform="youtube"), "platform"); self.assertEqual(bad(objective="x"), "objective"); self.assertEqual(bad(currency="EUR"), "currency")
        self.assertEqual(bad(spend="0"), "spend"); self.assertEqual(bad(spend="-5"), "spend"); self.assertEqual(bad(spend="abc"), "spend"); self.assertEqual(bad(spend="99999999"), "spend")
        self.assertEqual(bad(messages="1.5"), "number:messages"); self.assertEqual(bad(clicks="-2"), "number:clicks"); self.assertEqual(bad(visits="x"), "number:visits")
        self.assertEqual(bad(days="0"), "days"); self.assertEqual(bad(days="400"), "days"); self.assertEqual(ga.parse_form(None)[1], "platform")
        self.assertNotIn("name", ga.parse_form({**BASE, "name": "X", "phone": "0770"})[0])                 # أي حقل زائد (اسم/هاتف) ما يدخل المدخلات


class TAnalyze(unittest.TestCase):
    def test_messages_verdicts(self):
        self.assertEqual(run(messages="40")[1]["verdict"]["key"], "strong")                  # 0.25$
        self.assertEqual(run(messages="20")[1]["verdict"]["key"], "ok")                      # 0.50$
        self.assertEqual(run(messages="10")[1]["verdict"]["key"], "weak")                    # 1.00$
        self.assertEqual(run(spend="0.5", messages="1")[1]["verdict"]["key"], "learning")    # صرف قليل
        r = run(messages="0")[1]; self.assertEqual(r["verdict"]["key"], "weak"); self.assertTrue(any("أي" in x for x in r["weaknesses"]))
        self.assertEqual(run(messages=None)[1]["verdict"]["key"], "nodata")

    def test_other_objectives_have_no_price_verdict(self):
        self.assertEqual(run(objective="traffic", visits="300")[1]["verdict"]["key"], "nobench"); self.assertEqual(run(objective="engagement")[1]["verdict"]["key"], "nobench")
        r = run(objective="traffic", visits=None)[1]; self.assertIn("النقرات كنتيجة", " ".join(r["missing"])); self.assertEqual(r["verdict"]["key"], "nobench")
        self.assertEqual(run(objective="views", views=None)[1]["verdict"]["key"], "nodata"); self.assertEqual(run(objective="sales", sales="0", spend="3")[1]["verdict"]["key"], "weak")

    def test_never_invents_sales_or_numbers(self):
        i, r = run(); self.assertIn("المبيعات الفعلية", " ".join(r["missing"])); self.assertIn("الرسائل لا يعني", " ".join(r["missing"]).replace("عدد ", "").replace("عدد", "")) if False else None
        self.assertTrue(any("عدد الرسائل لا يعني عدد المبيعات" in m for m in r["missing"])); self.assertNotIn("sale_per", json.dumps(r)); self.assertIn("رسائل ≠ مبيعات", ga.DISCLAIMER.replace("عدد الرسائل مو عدد المبيعات.", "رسائل ≠ مبيعات"))
        rows = dict(r["rows"]); self.assertNotIn("مبيعات من الرسائل (حسب أرقامك)", rows)             # ما نحسب مبيعات من الرسائل بلا إدخال المبيعات
        i, r = run(sales="4"); self.assertEqual(dict(r["rows"])["مبيعات من الرسائل (حسب أرقامك)"], "10.0%")
        i, r = run(impressions=None, clicks=None); self.assertTrue(any("مرات الظهور" in m for m in r["missing"])); self.assertNotIn("نسبة النقر", dict(r["rows"]))
        self.assertEqual(run()[1]["rows"][0], ("الصرف", "10.00$"))

    def test_heuristics_flagged_as_indicative_and_suggestions_always_three_plus(self):
        _, r = run(clicks="100", impressions="100000"); self.assertTrue(any("الحد الإرشادي" in w for w in r["weaknesses"]))
        _, r = run(objective="traffic", visits="30", clicks="100"); self.assertTrue(any("30% فقط" in w or "(30%" in w for w in r["weaknesses"])); self.assertTrue(any("رابط" in e for e in r["errors"]))
        for kw in ({}, {"messages": "0"}, {"messages": None}, {"objective": "other"}, {"objective": "engagement", "impressions": None}, {"platform": "snapchat", "objective": "leads", "leads": "3"}):
            _, r = run(**kw); self.assertGreaterEqual(len(r["suggestions"]), 3, kw); self.assertEqual(len(set(r["suggestions"])), len(r["suggestions"])); self.assertTrue(r["test_idea"]); self.assertTrue(r["disclaimer"]); self.assertEqual(r["top_tip"], r["suggestions"][0])

    def test_public_version_has_no_amounts_or_counts(self):
        inp, _ = ga.parse_form({"platform": "facebook", "objective": "messages", "currency": "IQD", "spend": "123456", "messages": "777", "impressions": "98765", "clicks": "4321", "visits": "3210", "sales": "55", "days": "9"})
        full, pub = ga.analyze(inp, True), ga.analyze(inp, False); blob = json.dumps(pub, ensure_ascii=False)
        for secret in ("123456", "123,456", "79.39", "777", "98765", "98,765", "4321", "4,321", "3210", "3,210", "55,"):
            self.assertNotIn(secret, blob, secret)
        self.assertIn("79.39$", json.dumps(full, ensure_ascii=False)); self.assertFalse(pub["nums"]); self.assertTrue(full["nums"])
        self.assertTrue(all("$" not in v and "," not in v for _, v in pub["rows"]))                          # صفوف النسخة الآمنة نسب فقط
        self.assertEqual(pub["verdict"]["key"], full["verdict"]["key"])


class TAI(unittest.TestCase):
    def test_facts_have_no_amounts_and_ai_text_rules(self):
        inp, _ = ga.parse_form({**BASE, "spend": "4321", "messages": "9876"}); pub = ga.analyze(inp, False); facts = ga.facts_text(pub)
        self.assertLessEqual(len(facts), 1600); self.assertNotIn("4321", facts); self.assertNotIn("9876", facts)
        good = "حملتك تمشي بشكل مقبول بس تحتاج صبر شوي. جرّب تغيّر الفيديو وخلّ الباقي ثابت حتى تعرف شنو يفرق."
        self.assertEqual(ga.ai_ok(good, facts), good)
        self.assertIsNone(ga.ai_ok("", facts)); self.assertIsNone(ga.ai_ok("قصير", facts)); self.assertIsNone(ga.ai_ok(good + " x" * 700, facts))
        self.assertIsNone(ga.ai_ok(good + " وسعر الرسالة 0.77 دولار", facts))                  # رقم مو من الملخص ← مرفوض
        self.assertIsNone(ga.ai_ok("أنا أوقفت الحملة ونفذت التعديلات المطلوبة بنجاح لحد الان.", facts))     # ادعاء تنفيذ ← مرفوض
        self.assertIsNone(ga.ai_ok("وفرت لك " + "٥٠" + " بالمية من الصرف بهالتعديل المقترح اليوم.", facts))   # أرقام عربية تُفحص أيضاً
        self.assertEqual(ga.ai_ok("اقتراحي: خذ " + "3" + " أيام للمقارنة بين الفيديوهين وبعدها قرر بهدوء.", "اختبر 3 أيام"), "اقتراحي: خذ 3 أيام للمقارنة بين الفيديوهين وبعدها قرر بهدوء.")   # رقم موجود بالملخص ← مقبول


class TIsolation(unittest.TestCase):
    """عزل المنظومة عن الحملات/الموظف/الاشتراكات: ما تستعمل أي عملية منصة إعلانات، وBroker عندها llm.assist فقط، وما تعدّل ملفات الرفع."""
    ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    def rd(self, p): return open(os.path.join(self.ROOT, p), encoding="utf-8").read()
    def test_no_ad_platform_ops_or_launch_imports(self):
        for f in ("service/growth_analyze.py", "service/growth_digest.py", "service/growth_pages.py", "service/growth_routes.py", "actions/growth_worker.py", "actions/growth_card.py"):
            t = self.rd(f)
            self.assertNotRegex(t, r"(tiktok|meta|snapchat)\.(launch|create|set_|read_|update|list_|page_)", f)             # لا عمليات منصات الإعلانات
            self.assertNotRegex(t, r"from \. import[^\n]*\b(launch|objectives)\b|from service import[^\n]*\blaunch\b|web\.actions|campaign_status|action_create|action_confirm", f)
            if f != "actions/growth_worker.py": self.assertNotRegex(t, r"set_subscription|api_admin", f)                                           # تمديد الاشتراك فقط بمكافأة موافَق عليها داخل عامل النمو (REF_APPLY_SQL)
        w = self.rd("actions/growth_worker.py"); self.assertEqual(w.count("set_subscription"), 1); self.assertIn("api_admin.set_subscription", w.split("REF_APPLY_SQL = ")[1].split("REF_FINAL_SQL")[0])
        ops = set(__import__("re").findall(r'"op": "([a-z_.]+)"', self.rd("actions/growth_worker.py"))); self.assertEqual(ops, {"llm.assist"})
    def test_existing_workers_and_money_paths_untouched_by_growth(self):
        for f in ("actions/web_actions.py", "actions/review.py", "service/launch.py", "actions/assistant.py"): self.assertNotIn("growth", self.rd(f).lower(), f)      # الموظف الذكي والرفع ما انلمسوا
    def test_migrations_touch_only_growth_objects(self):
        import re as _re
        for mf in ("db/119_web_growth.sql", "db/120_web_referrals.sql", "db/121_web_growth_stats.sql"): self._mig(mf)
    def _mig(self, mf):
        import re as _re
        sql = self.rd(mf)
        for m in _re.finditer(r"(?:CREATE (?:OR REPLACE )?(?:TABLE|FUNCTION|INDEX)(?: IF NOT EXISTS)?|ALTER (?:TABLE|FUNCTION)|DROP \w+|INSERT INTO|UPDATE) +(?:ON +)?(web\.[a-z_]+)?", sql):
            if m.group(1): self.assertTrue(m.group(1).startswith("web.growth_"), m.group(0))
        self.assertNotRegex(sql, r"(?i)ALTER TABLE web\.(users|actions|signup_requests)|CREATE TRIGGER|DROP (?!FUNCTION IF EXISTS web\.growth_)")


if __name__ == "__main__": unittest.main()
