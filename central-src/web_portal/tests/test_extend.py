# -*- coding: utf-8 -*-
"""v125: تمديد مدة حملة تيك توك + تمييز الحملات المتطابقة الاسم بالحساب الإعلاني (الوكيل ومسار «حملاتي» القديم)."""
import datetime, json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import UID, TID, TT, TP_PLAN, SRC1, SRC2, act, wa
import test_agent as A
from actions import agent, campaign_nlu

BN, JL = {"id": "7593807340588253185", "name": "بنين وداليا", "currency": "IQD", "platform": "tiktok"}, {"id": "7610438442517954567", "name": "عبايات جلنار", "currency": "IQD", "platform": "tiktok"}
NOW = datetime.datetime(2026, 12, 18, 13, 0, tzinfo=datetime.timezone.utc)


def fmt(d): return d.strftime("%Y-%m-%d %H:%M:%S")


class EB(A.AD):
    """Broker وهمي: llm.agent بالتسلسل + قراءة/كتابة مجموعات الإعلان."""
    def __init__(self, *a, groups=None, ext=None, after=None, **k):
        A.AD.__init__(self, *a, **k); self.groups = groups if groups is not None else [{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(NOW + datetime.timedelta(hours=5)), "secondary_status": "ADGROUP_STATUS_DELIVERY_OK"}]
        self.ext, self.after, self.writes, self.reads = ext, after, [], 0

    def broker(self, job):
        if job["op"] == "tiktok.read_adgroups":
            self.reads += 1
            g = self.groups if (self.reads == 1 or self.after is None) else self.after
            return {"ok": True, "data": {"data": {"list": g}}}
        if job["op"] == "tiktok.extend_adgroup":
            self.writes.append(job)
            if self.ext is not None: return self.ext
            self.after = [dict(self.groups[0], schedule_end_time=job["params"]["schedule_end_time"])]
            return {"ok": True, "data": {"data": {}}}
        return A.AD.broker(self, job)


class TExt(A.TAgent):
    def ctx(self): return {"launch": True, "accounts": [BN, JL], "opts": {"countries": ["IQ"]}}

    def two_accts(self):
        p = dict(TP_PLAN["params"], campaign_name="نور 17")
        a = [act(SRC1, "tiktok_launch", p, BN["id"], "IQD", "1883000000000001", age_h=20), act(SRC2, "tiktok_launch", p, JL["id"], "IQD", "1883000000000004", age_h=10)]
        self.camps.append({"id": "1883000000000004", "code": "on", "spend": 2000, "results": 3}); return a

    def go(self, text, replies, acts=None, **k):
        wa.AGENT_OFF["until"] = 0.0; d = EB(acts if acts is not None else self.acts(), replies=replies, **k); sent, posted = [], []
        old = wa._post; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: r = wa.agent_chat(d, self.ctx(), UID, TID, "7", text, None, True, lambda b, p=None, s=None, st="done": sent.append(b), lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = old
        return r, sent, posted, d

    def ext_plan(self, name="عبايه", **a): return [A.plan("", [{"tool": "extend_campaign", "args": dict({"name": name}, **a)}]), A.plan("")]

    # ---- الحسم بالحساب
    def test_01_same_name_two_accounts_asks_with_account_names(self):
        r, sent, posted, d = self.go("مدد نور 17 يوم", self.ext_plan("نور 17", hours=24), acts=self.two_accts())
        self.assertTrue(r); self.assertIn("حساب بنين وداليا", sent[0]); self.assertIn("حساب عبايات جلنار", sent[0]); self.assertEqual(d.writes, [])

    def test_02_by_account_phrase_resolves_and_extends_the_right_campaign(self):
        a = self.two_accts(); wa.read_ctx = lambda d, t: "ctx"
        r, sent, posted, d = self.go("مدد نور 17 يوم بحساب بنين وداليا", self.ext_plan("نور 17", hours=24), acts=a)
        self.assertTrue(r); self.assertIn("جاري تمديد", sent[0]); self.assertEqual(len(d.writes), 1); w = d.writes[0]
        self.assertEqual((w["op"], w["acct"], w["params"]["adgroup_id"]), ("tiktok.extend_adgroup", BN["id"], "1884000000000001"))
        self.assertRegex(w["params"]["schedule_end_time"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:00$")
        self.assertIn("✅ مدّدت «نور 17» يوم", posted[0]); self.assertIn("تأكدنا من تيك توك", posted[0])

    def test_02b_account_named_in_earlier_message_counts(self):
        a = self.two_accts(); wa.AGENT_OFF["until"] = 0.0
        d = EB(a, replies=self.ext_plan("نور 17", hours=24)); d.hist = None
        kind, cm = agent.resolve("نور 17", [{"name": "نور 17", "acct": "بنين وداليا", "act": {"created": 1}}, {"name": "نور 17", "acct": "عبايات جلنار", "act": {"created": 2}}], "مدد", texts=["مدد", "بحساب بنين وداليا"])
        self.assertEqual((kind, cm["acct"]), ("one", "بنين وداليا"))

    def test_03_same_account_duplicates_prefer_the_active_one_else_ask_or_latest(self):
        cs = [{"name": "نور 17", "acct": "بنين", "act": {"created": 1}, "src": "a"}, {"name": "نور 17", "acct": "بنين", "act": {"created": 2}, "src": "b"}]
        self.assertEqual(agent.resolve("نور 17", cs, "x", prefer=lambda c: c["src"] == "a")[1]["src"], "a")
        self.assertEqual(agent.resolve("نور 17", cs, "x")[0], "many")
        self.assertEqual(agent.resolve("نور 17", cs, "x", texts=["مدد الأحدث"])[1]["src"], "b")
        self.assertEqual(agent.resolve("نور", [{"name": "نور 17", "act": {}, "src": "a"}, {"name": "نور 18", "act": {}, "src": "b"}], "x", prefer=lambda c: c["src"] == "a")[0], "many")      # أسماء مختلفة لا تُخمَّن

    def test_04_narrow_needs_account_mention_and_no_false_match(self):
        cs = [{"name": "ن", "acct": "بنين وداليا"}, {"name": "ن", "acct": "عبايات جلنار"}]
        self.assertEqual(len(agent.narrow(cs, ["مدد نور 17"])), 2); self.assertEqual(agent.narrow(cs, ["بحساب جلنار عبايات"])[0]["acct"], "عبايات جلنار")

    # ---- منطق التمديد
    def test_05_extend_adds_hours_to_current_end_verified_by_readback(self):
        wa.read_ctx = lambda d, t: "ctx"; end = NOW + datetime.timedelta(hours=5); d = EB(self.acts(), groups=[{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(end), "secondary_status": "ADGROUP_STATUS_DELIVERY_OK"}])
        c = wa._camp_list(self.acts())[0]; ok, msg = wa.extend_campaign(d, TID, c, 24, now=NOW)
        self.assertTrue(ok, msg); self.assertEqual(d.writes[0]["params"], {"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(end + datetime.timedelta(hours=24))})
        self.assertIn("مدّدت «عبايه» يوم", msg); self.assertIn("تأكدنا", msg)
        self.assertIn(wa._bg(end + datetime.timedelta(hours=24)), msg); self.assertEqual(d.reads, 2)                      # قراءة قبل وبعد

    def test_06_ended_campaign_extends_from_now_not_from_the_past(self):
        wa.read_ctx = lambda d, t: "ctx"; end = NOW - datetime.timedelta(hours=30)
        d = EB(self.acts(), groups=[{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(end), "secondary_status": "ADGROUP_STATUS_TIME_DONE"}])
        ok, msg = wa.extend_campaign(d, TID, wa._camp_list(self.acts())[0], 12, now=NOW); self.assertTrue(ok, msg); self.assertEqual(d.writes[0]["params"]["schedule_end_time"], fmt(NOW + datetime.timedelta(hours=12)))

    def test_07_refusals_are_honest_and_write_nothing(self):
        wa.read_ctx = lambda d, t: "ctx"; c = wa._camp_list(self.acts())[0]
        for groups, hrs, want in (([], 24, "0 مجموعات"), ([{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_FROM_NOW_TO_END", "schedule_end_time": ""}], 24, "بلا وقت نهاية"),
                                  ([{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(NOW), "secondary_status": "ADGROUP_STATUS_DELETE"}], 24, "محذوفة"),
                                  (None, None, "كم تريد"), (None, 500, "كم تريد"), (None, 0, "كم تريد")):
            d = EB(self.acts(), groups=groups); ok, msg = wa.extend_campaign(d, TID, c, hrs if hrs is not None else 0, now=NOW); self.assertFalse(ok); self.assertIn(want, msg); self.assertEqual(d.writes, [])
        p = dict(TP_PLAN["params"], campaign_name="يومية", budget_mode="daily"); a = act(SRC1, "tiktok_launch", p, TT["id"], "IQD", "1883000000000001"); d = EB([a])
        ok, msg = wa.extend_campaign(d, TID, wa._camp_list([a])[0], 24, now=NOW); self.assertFalse(ok); self.assertIn("يومية", msg); self.assertEqual(d.writes, [])
        far = EB(self.acts(), groups=[{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(NOW + datetime.timedelta(days=13)), "secondary_status": ""}])
        ok, msg = wa.extend_campaign(far, TID, c, 72, now=NOW); self.assertFalse(ok); self.assertIn("حد الأمان", msg); self.assertEqual(far.writes, [])

    def test_08_platform_rejection_unknown_op_and_unverified_are_not_success(self):
        wa.read_ctx = lambda d, t: "ctx"; c = wa._camp_list(self.acts())[0]
        d = EB(self.acts(), ext={"ok": False, "error": {"class": "invalid_params", "message": "schedule_start_time invalid"}}); ok, msg = wa.extend_campaign(d, TID, c, 24, now=NOW); self.assertFalse(ok); self.assertIn("رفض", msg); self.assertNotIn("✅", msg)
        d = EB(self.acts(), ext={"ok": False, "error": {"class": "unknown_op"}}); ok, msg = wa.extend_campaign(d, TID, c, 24, now=NOW); self.assertFalse(ok); self.assertIn("لسا ما انفعّل", msg)
        d = EB(self.acts(), ext={"ok": True, "data": {"data": {}}}, after=[{"adgroup_id": "1884000000000001", "schedule_type": "SCHEDULE_START_END", "schedule_end_time": fmt(NOW + datetime.timedelta(hours=5)), "secondary_status": ""}])      # الكتابة «نجحت» لكن القراءة ما تغيّرت
        ok, msg = wa.extend_campaign(d, TID, c, 24, now=NOW); self.assertFalse(ok); self.assertIn("ما قدرت أتأكد", msg); self.assertNotIn("✅", msg)
        d = EB(self.acts()); d.broker = lambda job: (_ for _ in ()).throw(RuntimeError("down")); ok, msg = wa.extend_campaign(d, TID, c, 24, now=NOW); self.assertFalse(ok); self.assertIn("ما تغيّر شي", msg)

    def test_09_idempotent_key_is_stable_and_trial_cannot_extend(self):
        wa.read_ctx = lambda d, t: "ctx"; c = wa._camp_list(self.acts())[0]; ks = []
        for _ in range(2): d = EB(self.acts()); wa.extend_campaign(d, TID, c, 6, now=NOW); ks.append(d.writes[0]["idem"])
        self.assertEqual(ks[0], ks[1]); self.assertRegex(ks[0], r"^wa-[0-9a-f]{30}$")
        r, sent, posted, d = self.go("مدد عبايه 6 ساعات", self.ext_plan(hours=6)); self.assertTrue(r)
        wa.AGENT_OFF["until"] = 0.0; d2 = EB(self.acts(), replies=self.ext_plan(hours=6)); s2 = []
        wa.agent_chat(d2, self.ctx(), UID, TID, "7", "مدد", None, False, lambda b, p=None, s=None, st="done": s2.append(b), lambda f: f(), lambda m: None); self.assertEqual(s2[0], wa.TRIAL_NO_LAUNCH); self.assertEqual(d2.writes, [])

    def test_10_hours_from_text_or_ask_and_paused_not_resumed(self):
        self.assertEqual(wa.ext_hours({"hours": 6}, []), 6); self.assertEqual(wa.ext_hours({"days": 2}, []), 48); self.assertEqual(wa.ext_hours({}, ["مدد يومين"]), 48); self.assertIsNone(wa.ext_hours({"hours": 999}, ["مدد"]))
        r, sent, posted, d = self.go("مدد عبايه", self.ext_plan()); self.assertIn("كم تريد أمدّد", sent[0]); self.assertEqual(d.writes, [])
        a = self.acts(); a[0]["last_status"] = "PAUSED"; r, sent, posted, d = self.go("مدد عبايه يوم", self.ext_plan(hours=24), acts=a); self.assertIn("موقوفة", sent[0]); self.assertEqual(d.writes, [])

    def test_11_old_path_campaign_chat_extends_too(self):
        wa.read_ctx = lambda d, t: "ctx"; a = self.two_accts(); d = EB(a); sent, posted = [], []
        old = wa._post; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try:
            wa.campaign_chat(d, self.ctx(), UID, TID, "مدد نور 17 يوم بحساب جلنار عبايات", None, True, lambda b, p=None, s=None, st="done": sent.append(b), lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = old
        self.assertIn("جاري تمديد", sent[0]); self.assertEqual(d.writes[0]["acct"], JL["id"])


if __name__ == "__main__":
    unittest.main()
