# -*- coding: utf-8 -*-
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from actions import tg_knowledge as K

SENS = ["07811317191", "+9647811317191", "9647811317191", "a.b@gmail.com", "https://wa.me/9647811317191", "www.example.com/x", "mohammedai.tech/app",
        "@some_user", "act_1143673748321865", "7593807340588253185", "#ZXhhbXBsZXNwYXJrY29kZTEyMw==", "QWxhZGRpbjpvcGVuIHNlc2FtZQQWxhZGRpbjpvcGVuIHNlc2FtZQ"]


class T(unittest.TestCase):
    def test_redact_removes_everything_sensitive(self):
        for s in SENS:
            t, hit = K.redact("كلمني على %s اذا تريد" % s)
            self.assertTrue(hit, s); self.assertEqual(K.leaks(t), [], (s, t))

    def test_redact_keeps_normal_text_and_small_numbers(self):
        t, hit = K.redact("الميزانية 5 دولار ليومين، 25000 دينار")
        self.assertEqual(hit, []); self.assertIn("5 دولار", t); self.assertIn("25000", t)

    def test_leaks_catches_what_redact_would(self):
        for s in SENS: self.assertTrue(K.leaks(s), s)
        self.assertEqual(K.leaks("ارفع الحملة بميزانية 5 دولار ليوم واحد"), [])

    def test_load_export_text_entities_and_media(self):
        d = {"name": "Bot", "messages": [
            {"id": 1, "type": "message", "date": "2026-01-01T10:00:00", "from": "Owner", "text": "شلون أطفي الحملة؟"},
            {"id": 2, "type": "message", "date": "2026-01-01T10:00:05", "from": "MyAdsBot", "text": ["اكتب ", {"type": "bold", "text": "طفي حملة"}, " واسم الحملة"]},
            {"id": 3, "type": "service", "text": "x"}, {"id": 4, "type": "message", "from": "Owner", "text": ""}]}
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "result.json"); json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            m = K.load_export(p)
        self.assertEqual(len(m), 2); self.assertEqual(m[1]["text"], "اكتب طفي حملة واسم الحملة")

    def test_full_export_format_is_read(self):
        d = {"chats": {"list": [{"name": "a", "messages": [{"type": "message", "from": "X", "text": "hi"}]}, {"name": "b", "messages": [{"type": "message", "from": "Y", "text": "yo"}]}]}}
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "r.json"); json.dump(d, open(p, "w"))
            self.assertEqual(len(K.load_export(p)), 2)

    def test_pairs_use_bot_names_and_stay_inside_chat(self):
        msgs = [{"chat": 0, "from": "Me", "date": "1", "text": "سؤال"}, {"chat": 0, "from": "AdsBot", "date": "2", "text": "جواب"},
                {"chat": 1, "from": "Me", "date": "3", "text": "سؤال2"}, {"chat": 2, "from": "AdsBot", "date": "4", "text": "جواب غريب من محادثة ثانية"}]
        self.assertEqual([(q, a) for q, a, _ in K.split_pairs(msgs, ["adsbot"])], [("سؤال", "جواب")])

    def _pairs(self):
        a = "للإيقاف اكتب: طفي حملة ثم اسم الحملة، والبوت يوقفها فوراً ويرجّع لك الصرف والنتائج الفعلية حتى توكد."
        b = "اذا تريد توقف الحملة اكتب وقف الحملة واسمها؛ الإيقاف فوري وما ينحذف شي."
        return [("شلون اطفي الحملة؟", a, "2026-01-02"), ("اريد اوقف حملتي", b, "2026-01-03"),
                ("كلمني 07811317191", "تواصل ويانا على https://wa.me/9647811317191 للتفاصيل الكاملة جداً جداً جداً", "2026-01-04")]

    def test_draft_notes_make_clean_notes_only(self):
        notes, st = K.draft_notes(self._pairs(), min_pairs=2)
        self.assertEqual(len(notes), 1); n = notes[0]
        self.assertEqual(n["tags"], "stop"); self.assertLessEqual(len(n["body"]), K.MAX_BODY); self.assertLessEqual(len(n["title"]), K.MAX_TITLE)
        self.assertEqual(K.leaks(n["body"] + n["title"]), [])

    def test_min_pairs_and_leaky_answers_dropped(self):
        notes, st = K.draft_notes(self._pairs()[2:], min_pairs=1)
        self.assertEqual(notes, [])                                              # الجواب الوحيد فيه رابط/رقم: ينشطب أو يُرفض، ما يطلع منه ملاحظة بأثر
        for n in K.draft_notes(self._pairs(), min_pairs=1)[0]: self.assertEqual(K.leaks(n["body"]), [])

    def test_clip_cuts_at_sentence(self):
        t = "جملة أولى طويلة. " * 60
        c = K._clip(t); self.assertLessEqual(len(c), K.MAX_BODY); self.assertTrue(c.endswith("."))

    def test_main_writes_drafts_without_samples(self):
        d = {"messages": []}
        for q, a, _ in self._pairs()[:2]:
            d["messages"] += [{"type": "message", "from": "Me", "date": "1", "text": q}, {"type": "message", "from": "AdsBot", "date": "2", "text": a}]
        with tempfile.TemporaryDirectory() as td:
            p, o = os.path.join(td, "r.json"), os.path.join(td, "d.json"); json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            self.assertEqual(K.main([p, "--bot", "adsbot", "--out", o]), 0)
            out = json.load(open(o, encoding="utf-8"))
        self.assertEqual(len(out["notes"]), 1); self.assertEqual(sorted(out["notes"][0]), ["body", "tags", "title"])   # sample_q ما يُكتب بملف الإدخال

    def test_client_facts_from_client_messages_only_and_clean(self):
        msgs = [{"chat": 0, "from": "Zaid", "date": "1", "text": "اريد رسائل واتساب بميزانية 5 دولار للعراق"}, {"chat": 0, "from": "AdsBot", "date": "2", "text": "ميزانية 500 دولار للسعودية"},
                {"chat": 0, "from": "Zaid", "date": "3", "text": "كلمني 07811317191 وارفع حمله بميزانية 10 دولار للعراق"}, {"chat": 0, "from": "Zaid", "date": "4", "text": "وقف الحملة"}]
        f = K.client_facts(msgs, ["adsbot"])
        self.assertIn("رسائل واتساب", f["goals"]); self.assertEqual(f["countries"], ["العراق"]); self.assertEqual(f["budget"], "غالباً 10 دولار"); self.assertNotIn("السعودية", json.dumps(f, ensure_ascii=False))   # رد البوت ما يدخل
        self.assertEqual(K.leaks(json.dumps(f, ensure_ascii=False)), []); self.assertTrue(set(f) <= set(K.FACT_KEYS))

    def test_fact_keys_match_review_and_ctl(self):
        from actions import review as R
        self.assertEqual(tuple(k for k, _ in R.MEM_KEYS), K.FACT_KEYS)

    def test_owner_phrasebook_only_owner_arabic_no_commands_names_or_english(self):
        T = lambda f, t: {"chat": 0, "from": f, "date": "1", "text": t}
        msgs = [T("Me", "طفي حمله بخاخ"), T("Me", "وقف حمله بوب بحساب بنين وداليا"), T("Me", "/campaigns"), T("Me", "stop campaign please"), T("Me", "طفي حمله 07811317191"),
                T("Me", "شخبار حمله سديم"), T("Me", "شلون حمله زيت"), T("Me", "اريد اعبي رصيد"), T("Me", "عبايه"), T("Me", "ستائر"), T("AdsBot", "طفي حمله من البوت"), T("Me", "وقف حمله ام زهراء")]
        notes, prods, st = K.owner_phrasebook(msgs, "Me", skip=("بوب", "سديم"))
        body = " ".join(n["body"] for n in notes)
        self.assertIn("طفي حمله بخاخ", body); self.assertIn("شلون حمله زيت", body)
        for bad in ("بنين", "داليا", "سديم", "07811317191", "stop campaign", "/campaigns", "البوت", "زهراء", "بوب"): self.assertNotIn(bad, body)
        self.assertEqual(sorted(prods), ["ستائر", "عبايه"]); self.assertEqual({n["tags"] for n in notes} >= {"stop", "status", "topup"}, True)
        for n in notes: self.assertLessEqual(len(n["body"]), K.MAX_BODY); self.assertEqual(K.leaks(n["body"]), [])


if __name__ == "__main__": unittest.main()
