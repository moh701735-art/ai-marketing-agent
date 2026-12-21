# -*- coding: utf-8 -*-
"""v137 «الموظف الذكي يفهم ويكمّل»: أرقام أسماء الحملات (نور 17 ≠ نور 19)، والرد القصير على سؤال التوضيح («بحساب بنين وداليا»، «اخر وحده»، «2»، «يومين»)
يكمّل الأمر الأصلي، وحملة قيد التجهيز ما تبلع رسائل الحملات. لقطات المالك 2026-12-21."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import FD, UID, TID, TP_PLAN, act, wa
import test_agent as A
import test_extend as E
from actions import agent, campaign_nlu as C

BN, JL = E.BN, E.JL
ASK = "عندي أكثر من حملة تشبه هذا الاسم:\n1) «نور 17»\nأي وحدة؟"


def S(i): return "11111111-0000-0000-0000-%012d" % i


class TUnit(unittest.TestCase):
    NS = [{"name": "نور 19"}, {"name": "نور 18"}, {"name": "نور 17"}, {"name": "جوان"}]

    def test_01_numbers_discriminate_serial_names(self):
        self.assertEqual([m["name"] for m in C.match("لك بابه مدد حمله نور 17 بحساب بنين وداليا", self.NS)], ["نور 17"])
        self.assertEqual([m["name"] for m in C.match("وقف نور ١٧", self.NS, strict=True)], ["نور 17"])
        self.assertEqual(len(C.match("نور", self.NS)), 3)                                  # بلا رقم: يبقى الغموض ويُسأل
        self.assertEqual(len(C.match("مدد نور 20", self.NS)), 3)                           # رقم ما يطابق أي اسم: ما نخمّن

    def test_02_choose_latest_earliest_and_ordinal(self):
        cs = [{"name": "a", "act": {"created": 300}}, {"name": "b", "act": {"created": 900}}, {"name": "c", "act": {"created": 100}}]
        for t in ("اخر وحده", "الأحدث", "آخر وحدة", "الاخيره"): self.assertEqual(C.choose(cs, t)["name"], "b", t)
        self.assertEqual(C.choose(cs, "الأقدم")["name"], "c"); self.assertIsNone(C.choose(cs, "هذي"))
        self.assertEqual(C.choose(cs, "", 1)["name"], "b"); self.assertEqual([C.ordinal(x) for x in ("2", "رقم 3", "الثانيه", "هههه")], [1, 2, 1, None])

    def test_03_clarify_chain(self):
        H = [{"r": "u", "t": "مدد حمله نور 17"}, {"r": "a", "t": ASK}]
        self.assertEqual(agent.clarify(H, "بحساب بنين وداليا"), {"text": "مدد حمله نور 17 بحساب بنين وداليا", "pick": None})
        self.assertEqual(agent.clarify(H, "اخر وحده")["text"], "مدد حمله نور 17 اخر وحده")
        self.assertEqual(agent.clarify(H, "2"), {"text": "مدد حمله نور 17", "pick": 1})
        H2 = H + [{"r": "u", "t": "بحساب بنين"}, {"r": "a", "t": ASK}]
        self.assertEqual(agent.clarify(H2, "اخر وحده")["text"], "مدد حمله نور 17 بحساب بنين اخر وحده")      # سلسلة توضيحين
        H3 = [{"r": "u", "t": "مدد حمله نور 17"}, {"r": "a", "t": "كم تريد أمدّد «نور 17»؟ اكتب المدة"}]
        self.assertEqual(agent.clarify(H3, "يومين")["text"], "مدد حمله نور 17 يومين")
        self.assertIsNone(agent.clarify(H, "مدد حمله جوان يوم"))                              # أمر جديد قائم بذاته
        self.assertIsNone(agent.clarify(H, "ارفع حملة جديدة ميزانية 20 دولار"))
        self.assertIsNone(agent.clarify([{"r": "u", "t": "x"}, {"r": "a", "t": "اهلا"}], "بحساب بنين"))   # آخر رد مو سؤال توضيح
        self.assertIsNone(agent.clarify([], "اخر وحده"))


class CD(E.EB):
    """process_chat كامل: claim + ctx + تاريخ المحادثة + التقاط الردود."""
    def __init__(self, acts, text, hist, cstate=None, **k):
        E.EB.__init__(self, acts, **k); self.text, self.hist, self.cstate, self.outs = text, hist, cstate, []

    def psql(self, sql, v=None):
        if sql.startswith("UPDATE web.chat_messages SET status = 'failed'"): return ""
        if sql.startswith("UPDATE web.chat_messages m SET"): return json.dumps({"msg_id": 9, "user_id": UID, "tenant_id": TID, "text": self.text})
        if sql.startswith("SELECT jsonb_build_object('enabled'"): return json.dumps({"enabled": True, "launch": True, "assist": True, "accounts": [BN, JL], "opts": {"countries": ["IQ"], "audiences": []}, "state": self.cstate})
        if sql == wa.CHAT_HIST_SQL.format(u=UID, mid=9): return json.dumps(self.hist)
        if "INSERT INTO web.chat_messages" in sql and v and "body" in v and v.get("mid") == "9": self.outs.append(v); return ""
        return E.EB.psql(self, sql, v)


class TFlow(unittest.TestCase):
    def setUp(self):
        self._rc, self._rx, self._po = wa.read_campaigns, wa.read_ctx, wa._post
        wa.read_ctx = lambda d, t: "ctx"; self.posted = []; wa._post = lambda dd, u, t, body, kind="alert": self.posted.append(body); wa.AGENT_OFF["until"] = 0.0
        self.camps = [{"id": "188300000000000%d" % i, "code": "on", "spend": 1000, "results": 2} for i in range(1, 6)]
        wa.read_campaigns = lambda d, c, a, cur, **kw: {"items": self.camps}

    def tearDown(self): wa.read_campaigns, wa.read_ctx, wa._post = self._rc, self._rx, self._po

    def acts(self):
        def nm(n, i, ac, age): return act(S(i), "tiktok_launch", dict(TP_PLAN["params"], campaign_name=n), ac["id"], "IQD", "188300000000000%d" % i, age_h=age)
        return [nm("نور 19", 1, BN, 2), nm("نور 18", 2, BN, 20), nm("نور 17", 3, BN, 44), nm("نور 17", 4, JL, 10), nm("نور 19", 5, JL, 3)]

    def chat(self, text, hist=None, cstate=None, replies=None):
        d = CD(self.acts(), text, hist or [], cstate, replies=replies); self.assertTrue(wa.process_chat(d, lambda m: None, spawn=lambda f: f())); return d

    def test_01_owner_screenshot_number_and_account_pick_the_exact_campaign(self):
        d = self.chat("لك بابه مدد حمله نور 17 بحساب بنين وداليا")
        (r,) = d.outs; self.assertNotIn("عندي أكثر من حملة", r["body"]); self.assertIn("كم تريد أمدّد «نور 17»", r["body"])

    def test_02_duration_reply_completes_the_extend(self):
        h = [{"r": "u", "t": "لك بابه مدد حمله نور 17 بحساب بنين وداليا"}, {"r": "a", "t": "كم تريد أمدّد «نور 17»؟ اكتب المدة (مثلاً: يوم)"}]
        d = self.chat("يومين", h); self.assertIn("جاري تمديد «نور 17» 48 ساعة", d.outs[0]["body"]); self.assertEqual(d.writes[0]["acct"], BN["id"])

    def test_03_same_name_two_accounts_then_account_or_latest_or_number(self):
        d = self.chat("مدد حمله نور 17 يومين"); body = d.outs[0]["body"]; self.assertIn("عندي أكثر من حملة", body); self.assertIn("حساب بنين وداليا", body); self.assertIn("حساب عبايات جلنار", body); self.assertEqual(d.writes, [])
        h = [{"r": "u", "t": "مدد حمله نور 17 يومين"}, {"r": "a", "t": body}]
        d = self.chat("بحساب عبايات جلنار", h); self.assertEqual(d.writes[0]["acct"], JL["id"])
        d = self.chat("اخر وحده", h); self.assertIn("جاري تمديد", d.outs[0]["body"]); self.assertEqual(d.writes[0]["acct"], JL["id"])        # الأحدث = جلنار (10 ساعات) مو بنين (44)
        first = body.split("1) ")[1].split("\n")[0]; second = body.split("2) ")[1].split("\n")[0]
        for n, line in (("1", first), ("2", second)):
            d = self.chat(n, h); want = JL["id"] if "جلنار" in line else BN["id"]; self.assertEqual(d.writes[0]["acct"], want, (n, line))

    def test_04_form_in_progress_does_not_swallow_unclear_message_with_agent(self):
        form = {"form": {"platform": "tiktok", "account_id": BN["id"], "budget": 16, "currency": "USD", "days": 5}}
        d = self.chat("هههه شنو هذا", cstate=form, replies=[A.plan("ما فهمت قصدك، تريد تكمل حملة الفيسبوك لو تسأل عن حملة ثانية؟")])
        (r,) = d.outs; self.assertIn("تريد تكمل حملة", r["body"]); self.assertNotIn("المحفوظ عندي", r["body"]); self.assertEqual(json.loads(r["state"])["form"]["budget"], 16)
        d = self.chat("هههه", cstate=form); (r,) = d.outs; self.assertIn("ما فهمت", r["body"]); self.assertIn("المحفوظ عندي", r["body"])        # الوكيل غير متاح ← الرد القديم (الحالة محفوظة)

    def test_05_free_worded_ask_with_open_form_completes_extend(self):
        form = {"form": {"platform": "facebook", "budget": 16, "currency": "USD", "days": 5}}
        h = [{"r": "u", "t": "مددها"}, {"r": "a", "t": "تدلل، شكد تريد أمدد لك حملة «نور 17» (الأحدث)؟ (مثلاً: يوم، يومين، أو 24 ساعة)"}]
        d = self.chat("يومين", h, cstate=form); (r,) = d.outs
        self.assertIn("جاري تمديد «نور 17» 48 ساعة", r["body"]); self.assertNotIn("استلمت وحفظت", r["body"]); self.assertEqual(d.writes[0]["acct"], JL["id"])


if __name__ == "__main__":
    unittest.main()
