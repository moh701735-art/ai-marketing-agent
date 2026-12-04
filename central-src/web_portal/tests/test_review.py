# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from actions import review as R
from service import launch as L


class TEval(unittest.TestCase):
    def ev(self, **k): return R.evaluate({"obj": "whatsapp", "spend_usd": 3.0, "results": 10, "age_h": 24, "running": True, **k})["v"]

    def test_01_message_campaign_price_table(self):
        self.assertEqual(self.ev(spend_usd=3.0, results=10), "strong")                        # 0.30$
        self.assertEqual(self.ev(spend_usd=4.0, results=10), "strong")                        # 0.40$ حد
        self.assertEqual(self.ev(spend_usd=5.0, results=10), "ok")                            # 0.50$
        self.assertEqual(self.ev(spend_usd=6.0, results=10), "ok")                            # 0.60$ حد
        self.assertEqual(self.ev(spend_usd=7.0, results=10), "weak")                          # 0.70$
        e = R.evaluate({"obj": "whatsapp", "spend_usd": 7.0, "results": 10, "age_h": 24, "running": True}); self.assertEqual(e["cost"], 0.7); self.assertIn("0.70$", e["why"])

    def test_02_zero_results_learning_and_states(self):
        self.assertEqual(self.ev(spend_usd=0.6, results=0, age_h=3), "weak")                  # صرف ≥0.50$ بلا نتائج بعد 3 ساعات
        self.assertEqual(self.ev(spend_usd=0.6, results=0, age_h=1), "learning")              # بدري
        self.assertEqual(self.ev(spend_usd=0.3, results=0, age_h=10), "learning")             # صرف قليل
        self.assertEqual(self.ev(spend_usd=0.5, results=2, age_h=2), "learning")
        self.assertEqual(self.ev(spend_usd=None), "nodata"); self.assertEqual(self.ev(running=False), "paused")
        self.assertEqual(self.ev(stopped_by="سعر الرسالة وصل 0.50$"), "stopped")
        self.assertEqual(self.ev(results=None, spend_usd=3), "learning")                      # ما رجعت نتائج: ما نحكم

    def test_03_non_message_objectives_never_judged_by_price(self):
        for obj in ("traffic", "leads", "sales", "views", "trf", "vid", "engagement"):
            self.assertEqual(R.evaluate({"obj": obj, "spend_usd": 9.0, "results": 1, "age_h": 30, "running": True})["v"], "ok", obj)       # سعر عالي بس بدون حكم
            self.assertEqual(R.evaluate({"obj": obj, "spend_usd": 1.0, "results": 0, "age_h": 30, "running": True})["v"], "weak", obj)      # صرف بلا نتائج = ضعيفة

    def test_04_usd_conversion(self):
        self.assertEqual(R.usd(15550, "IQD"), 10.0); self.assertEqual(R.usd("3.456", "USD"), 3.46); self.assertIsNone(R.usd(None, "USD")); self.assertIsNone(R.usd("x", "IQD"))


class TVariants(unittest.TestCase):
    def test_01_tiktok_menu_changes_something_and_is_capped(self):
        v = R.make_variants("tiktok_launch", "whatsapp", {"objective": "whatsapp"}); self.assertEqual([x["label"] for x in v], ["نساء فقط", "أعمار 18–34", "أعمار 25–44"])
        v = R.make_variants("tiktok_launch", "whatsapp", {"gender": "female", "age_min": 18, "age_max": 34}); self.assertEqual([x["label"] for x in v], ["رجال فقط", "أعمار 25–44"])
        self.assertLessEqual(len(R.make_variants("tiktok_launch", "traffic", {})), 3)

    def test_02_meta_whatsapp_provinces_only_others_age_gender_snap_ok(self):
        v = R.make_variants("meta_launch", "whatsapp", {"provinces": ["بغداد"]}); self.assertTrue(all("provinces" in x["delta"] for x in v)); self.assertNotIn("محافظات: بغداد", [x["label"] for x in v])
        v = R.make_variants("meta_launch", "traffic", {"objective_key": "traffic", "genders": ["2"]}); self.assertEqual(v[0]["label"], "رجال فقط")
        v = R.make_variants("snap_launch", "trf", {"gender": "m"}); self.assertEqual(v[0]["label"], "نساء فقط")

    def test_03_every_variant_builds_a_valid_plan_with_the_same_builders(self):
        MA = "11111111-2222-4333-8444-555555555555"
        TT = {"id": "7593807340588253185", "name": "tt", "currency": "IQD"}; ME = {"id": "act_1419858500253406", "name": "fb", "currency": "USD"}; SN = {"id": "5a1b2c3d-1111-4222-8333-444455556666", "name": "sn", "currency": "USD"}
        cases = [("tiktok_launch", TT, L.build_plan, {"objective": "whatsapp", "codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "whatsapp": "07701234567"}, {}),
                 ("meta_launch", ME, L.build_meta_plan, {"objective": "whatsapp", "post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "whatsapp": "07701234567", "page_id": "109876543210"}, {"pages": [{"id": "109876543210", "name": "x"}]}),
                 ("meta_launch", ME, L.build_meta_plan, {"objective": "traffic", "post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "url": "https://x.com/a", "page_id": "109876543210"}, {"pages": [{"id": "109876543210", "name": "x"}]}),
                 ("snap_launch", SN, L.build_snap_plan, {"objective": "vid", "budget": "10", "currency": "USD", "days": "2", "headline": "h", "brand_name": "b", "media_id": MA}, {"snap_media": [{"id": MA, "name": "v"}], "snap_regions": [], "snap_interests": []})]
        for kind, acct, b, form, opts in cases:
            plan, err = b(form, acct, opts); self.assertIsNone(err, (kind, err)); obj = plan["params"].get("objective_key") or plan["params"].get("objective") or "whatsapp"
            for var in R.make_variants(kind, obj, plan["params"]):
                p2, e2 = L.rebuild_plan(kind, plan["params"], acct, {}, var["delta"]); self.assertIsNone(e2, (kind, var)); self.assertNotEqual(p2["params"], plan["params"], (kind, var))
                for k in ("budget", "budget_usd", "days", "spark_codes", "post_url", "media_id", "page_id"): self.assertEqual(p2["params"].get(k), plan["params"].get(k), (kind, k))          # الميزانية/الأيام/المحتوى ما تتغير


class TReport(unittest.TestCase):
    def mk(self, v, plat="tiktok", seq=None, **k): return {"plat": plat, "name": "حملة <ب>", "obj": "whatsapp", "spend_usd": 2.5, "results": 5, "cost": 0.5, "v": v, "seq": seq, **k}

    def test_01_report_sections_proposals_and_limits(self):
        items = [self.mk("weak", seq=1, variants=["نساء فقط", "أعمار 18–34"]), self.mk("strong", "meta", seq=2), self.mk("learning", "snapchat"), self.mk("paused", "tiktok")]
        (m,) = R.build_report(items); self.assertIn("📊 تقرير الساعة", m); self.assertIn("تيك توك", m); self.assertIn("فيسبوك/إنستغرام", m); self.assertIn("سناب شات", m)
        self.assertIn("«بدّل 1 أ»", m); self.assertIn("أ) نساء فقط", m); self.assertIn("«كرر 2»", m); self.assertIn("عندك 3 حملة شغّالة", m)
        big = [self.mk("ok", name="ح" * 50) for _ in range(120)]; msgs = R.build_report(big); self.assertGreater(len(msgs), 1); self.assertTrue(all(len(x) <= R.MAX_MSG for x in msgs))

    def test_02_non_message_report_has_no_price_judgement(self):
        m = R.build_report([self.mk("ok", obj="traffic", cost=1.2)])[0]; self.assertIn("نقرة", m); self.assertNotIn("(ضعيفة)", m)


class TParse(unittest.TestCase):
    ONE = [{"seq": 1, "kind": "relaunch"}]; TWO = [{"seq": 1, "kind": "relaunch"}, {"seq": 2, "kind": "repeat"}]

    def test_01_single_open_proposal_short_replies(self):
        for t, act in (("نعم", "accept"), ("ايه", "accept"), ("تمام", "accept"), ("أوكي", "accept"), ("لا", "decline"), ("خليها", "decline"), ("طفيها", "pause"), ("اطفي", "pause"), ("كررها", "repeat"), ("بدلها", "change")):
            r = R.parse_reply(t, self.ONE); self.assertEqual((r["act"], r["seq"]), (act, 1), t)

    def test_02_numbers_letters_and_arabic_digits(self):
        r = R.parse_reply("بدّل 2 ب", self.TWO); self.assertEqual((r["act"], r["seq"], r["variant"]), ("change", 2, 1))
        r = R.parse_reply("بدّل ١ أ", self.TWO); self.assertEqual((r["act"], r["seq"], r["variant"]), ("change", 1, 0))
        r = R.parse_reply("كرر 2", self.TWO); self.assertEqual((r["act"], r["seq"]), ("repeat", 2)); r = R.parse_reply("طفّي 1", self.TWO); self.assertEqual((r["act"], r["seq"]), ("pause", 1))
        r = R.parse_reply("نعم 2", self.TWO); self.assertEqual((r["act"], r["seq"]), ("accept", 2))

    def test_03_ambiguity_unknown_seq_and_non_replies(self):
        self.assertEqual(R.parse_reply("نعم", self.TWO)["act"], "ask"); self.assertEqual(R.parse_reply("كرر 9", self.TWO)["act"], "ask")
        for t in ("شلون حالك", "ارفع حملة واتساب بدولار", "ما هو سعر الرسالة المناسب؟", "", "x" * 100): self.assertIsNone(R.parse_reply(t, self.ONE), t)
        self.assertIsNone(R.parse_reply("نعم", []))                                              # بدون اقتراحات مفتوحة ما نعترض الرسالة


if __name__ == "__main__": unittest.main()


class TCtx(unittest.TestCase):
    def test_01_digest_and_notes_and_context_cap(self):
        items = [{"plat": "tiktok", "name": "عبايه", "v": "weak", "spend_usd": 7.0, "cost": 0.7}, {"plat": "meta", "name": "نور", "v": "strong", "spend_usd": 3.0, "cost": 0.3}]
        d = R.digest(items); self.assertIn("عبايه", d); self.assertIn("ضعيفة", d); self.assertIn("سعر 0.7$", d); self.assertLessEqual(len(R.digest(items * 30)), 450); self.assertEqual(R.digest([]), "")
        notes = [{"title": "مرحلة التعلّم", "body": "أول 24 ساعة الحملة تتعلّم لا تغيّرها بسرعة", "tags": "تعلم نتائج ضعيفة"}, {"title": "الميزانية", "body": "ابدأ بميزانية صغيرة", "tags": "ميزانية"}, {"title": "عام", "body": "كن صادقاً", "tags": "عام"}]
        n = R.pick_notes(notes, "ليش النتائج ضعيفة بأول يوم؟"); self.assertIn("مرحلة التعلّم", n); self.assertNotIn("ابدأ بميزانية", n); self.assertEqual(R.pick_notes(notes, "xyz"), "- عام: كن صادقاً")
        self.assertEqual(R.pick_notes([], "x"), ""); self.assertLessEqual(len(R.pick_notes(notes * 20, "ميزانية تعلم نتائج")), 450)
        ctx = R.compose_context("ب" * 3000, d, n); self.assertLessEqual(len(ctx), 1800); self.assertIn(d, ctx); self.assertIn(n, ctx)                  # base يتقصّ، الأحدث يبقى
        self.assertEqual(R.compose_context("حسابات", "", ""), "حسابات")

    def test_02_report_never_drops_a_campaign_when_split(self):
        items = [{"plat": "tiktok", "name": "حملة%03d" % i, "obj": "traffic", "spend_usd": 1.0, "results": 1, "cost": 1.0, "v": "ok"} for i in range(150)]
        msgs = R.build_report(items); body = "\n".join(msgs); self.assertTrue(all(len(m) <= R.MAX_MSG for m in msgs))
        for i in range(150): self.assertIn("حملة%03d" % i, body)


class TMemory(unittest.TestCase):
    def test_01_memory_line_formats_cleans_and_caps(self):
        m = {"note": "يفضّل رسائل واتساب وميزانية صغيرة", "facts": {"goals": ["رسائل واتساب", "زيارات"], "budget": "غالباً 5 دولار", "countries": ["العراق"], "zzz": "x"}}
        t = R.memory_line(m); self.assertIn("ذاكرة هذا العميل", t); self.assertIn("رسائل واتساب", t); self.assertIn("غالباً 5 دولار", t); self.assertNotIn("zzz", t); self.assertLessEqual(len(t), 350)
        self.assertLessEqual(len(R.memory_line({"note": "ا" * 600, "facts": {k: "ب" * 70 for k, _ in R.MEM_KEYS}})), 350)
        self.assertEqual(R.memory_line({}), ""); self.assertEqual(R.memory_line(None), ""); self.assertEqual(R.memory_line({"note": "", "facts": {}}), "")

    def test_02_memory_line_scrubs_any_leftover_sensitive_text(self):
        m = {"note": "كلمه 07811317191 او https://wa.me/9647811317191", "facts": {"products": "act_1143673748321865", "goals": ["a@b.com"], "tone": "ودّي"}}
        t = R.memory_line(m)
        for bad in ("07811317191", "wa.me", "act_1143", "a@b.com"): self.assertNotIn(bad, t)
        self.assertIn("ودّي", t)

    def test_03_compose_keeps_memory_inside_cap_and_trims_base_first(self):
        mem = R.memory_line({"note": "عميل مبتدئ", "facts": {"goals": ["مبيعات"]}}); ctx = R.compose_context("ب" * 3000, "ملخص", "- ن: ك", mem)
        self.assertLessEqual(len(ctx), 1800); self.assertIn(mem, ctx); self.assertIn("ملخص", ctx)
        self.assertEqual(R.compose_context("حسابات", "", "", ""), "حسابات")


class TCards(unittest.TestCase):
    def mk(self, v, plat="tiktok", seq=None, **k): return {"plat": plat, "name": "حملة حسن", "obj": "whatsapp", "spend_usd": 25.7, "spend_raw": 40000, "cur": "IQD", "results": 20, "cost": 1.29, "impressions": 2000, "clicks": 50, "v": v, "seq": seq, **k}

    def test_01_money2_both_currencies_and_unknowns(self):
        self.assertEqual(R.money2(25.7, "IQD", 40000), "40,000 د.ع (≈$25.72)"); self.assertEqual(R.money2(None, "IQD"), "—")
        self.assertEqual(R.money2(10, "USD"), "$10 (≈15,550 د.ع)"); self.assertEqual(R.money2(2, "IQD"), "3,110 د.ع (≈$2)")                    # بلا raw: من الدولار بـ1555

    def test_02_card_rows_verdict_hint_and_no_ids(self):
        c = R.card(self.mk("weak", seq=3, spend_today_usd=12.86, spend_today_raw=20000, variants=["نساء فقط", "18–34"]))
        d = dict(c["rows"]); self.assertEqual(d["صرف اليوم"], "20,000 د.ع (≈$12.86)"); self.assertEqual(d["الصرف الكلي"], "40,000 د.ع (≈$25.72)"); self.assertEqual(d["النتائج"], "20 رسالة"); self.assertIn("سعر الرسالة", d); self.assertEqual(d["CTR"], "2.50%")
        self.assertIn("«تبديل 3»", c["hint"]); self.assertIn("أ) نساء فقط", c["hint"]); self.assertEqual(c["verdict"], "ضعيفة"); self.assertEqual(c["plat"], "تيك توك")
        self.assertEqual(dict(R.card(self.mk("strong", "meta", seq=2)))["hint"], "ناجحة! اكتب «كرر 2» لو تريد نكررها"); self.assertEqual(dict(R.card(self.mk("ok")))["hint"], "أداء عادي: خليها وتابع.")
        self.assertEqual(dict(R.card(self.mk("weak", seq=1)))["rows"][0], ("صرف اليوم", "غير متوفر"))                                                      # فيسبوك/سناب أو قراءة اليوم فشلت: صريح
        self.assertEqual(R.card(self.mk("nodata", why_nodata="ما لقيتها"))["rows"], []); self.assertIn("ما لقيتها", R.card(self.mk("nodata", why_nodata="ما لقيتها"))["hint"])

    def test_03_build_cards_order_limit_summary_and_fallback_text(self):
        items = [self.mk("ok", spend_usd=9), self.mk("strong", seq=2, spend_usd=5), self.mk("weak", seq=1, spend_usd=1), self.mk("learning", spend_usd=0.2)]
        out = R.build_cards(items); self.assertEqual(out[0][1], {"kind": "report"}); self.assertIn("عندك 4 حملة شغّالة", out[0][0]); self.assertIn("⚠️ ضعيفة 1", out[0][0]); self.assertIn("«تبديل رقمها»", out[0][0])
        self.assertEqual([p["rcard"]["v"] for _, p in out[1:]], ["weak", "strong", "ok", "learning"])                                                       # الضعيفة أولاً ثم ناجحة ثم الأعلى صرفاً
        self.assertTrue(all("rcard" in p and b for b, p in out[1:])); self.assertIn("تبديل 1", out[1][0])                                                  # نص احتياطي للـdigest/الموظف
        big = [self.mk("ok", spend_usd=i) for i in range(30)]; o2 = R.build_cards(big); self.assertEqual(len(o2), 1 + R.CARD_LIMIT + 1); self.assertIn("و 18 حملة أخرى", o2[-1][0])
        self.assertTrue(all(len(b) <= 2900 for b, _ in o2))

    def test_04_parse_tabdeel_forms(self):
        P = [{"seq": 1, "kind": "relaunch", "variants": 2}, {"seq": 3, "kind": "relaunch", "variants": 2}]
        self.assertEqual(R.parse_reply("تبديل 3", P), {"act": "change", "seq": 3, "variant": None}); self.assertEqual(R.parse_reply("تبديل 3 ب", P), {"act": "change", "seq": 3, "variant": 1})
        self.assertEqual(R.parse_reply("تبديل", P)["act"], "ask"); self.assertEqual(R.parse_reply("تبديل", [P[0]]), {"act": "change", "seq": 1, "variant": None}); self.assertEqual(R.parse_reply("تبديل 9", P)["why"], "unknown_seq")


class TParse69(unittest.TestCase):
    P = [{"seq": 1, "kind": "relaunch", "variants": 2}, {"seq": 3, "kind": "repeat", "variants": 0}]

    def test_number_without_a_command_word_is_not_a_reply_and_in_form_needs_explicit_number(self):
        for t in ("ميزانيه 30 الف يوم واحد", "30", "ارفع حمله 5 دولار", "07819560502", "سميها بكج 2"): self.assertIsNone(R.parse_reply(t, self.P), t)
        self.assertEqual(R.parse_reply("بدل 9", self.P)["why"], "unknown_seq"); self.assertEqual(R.parse_reply("نعم", self.P)["act"], "ask")
        self.assertIsNone(R.parse_reply("نعم", self.P, in_form=True)); self.assertIsNone(R.parse_reply("لا", self.P, in_form=True))
        self.assertEqual(R.parse_reply("طفّي 1", self.P, in_form=True)["act"], "pause"); self.assertEqual(R.parse_reply("كرر 3", self.P, in_form=True)["seq"], 3)


if __name__ == "__main__": unittest.main()
