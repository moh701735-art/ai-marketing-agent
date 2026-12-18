# -*- coding: utf-8 -*-
"""v118: الوكيل (Broker llm.agent) — وحدة actions/agent.py + web_actions.agent_chat: التخطيط بالـLLM، التنفيذ والأرقام بالكود."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_review_worker as T
from test_review_worker import FD, UID, TID, TT, TP_PLAN, SRC1, SRC2, act, wa
from actions import agent


def plan(say="", calls=None): return {"ok": True, "data": {"say": say, "calls": calls or []}}


class AD(FD):
    """FD + Broker وهمي: يرجّع ردود llm.agent بالتسلسل ويسجّل المهام."""
    def __init__(self, *a, replies=None, fails=None, conn="ok", **k):
        FD.__init__(self, *a, **k); self.jobs = []; self.replies = list(replies or []); self.fails = fails or []; self.conn = conn

    def broker(self, job):
        self.jobs.append(job)
        if job["op"] != "llm.agent" or job["platform"] != "llm": raise RuntimeError("op not allowed")
        r = self.replies.pop(0) if self.replies else {"ok": False, "error": {"class": "unknown_op"}}
        if isinstance(r, Exception): raise r
        return r

    def psql(self, sql, v=None):
        if sql == wa.AGENT_FAILS_SQL: return json.dumps(self.fails)
        if sql == wa.AGENT_PREFLIGHT_SQL: return json.dumps({"state": self.conn})
        return FD.psql(self, sql, v)


class TAgent(T.TReview):
    def acts(self):
        a = T.TReview.acts(self); a[0]["created"] = int(time.time() - 18 * 3600); return a

    def ctx(self): return {"launch": True, "accounts": [{"id": TT["id"], "name": "tt", "currency": "IQD", "platform": "tiktok"}], "opts": {"countries": ["IQ"]}}

    def run_agent(self, text, replies, acts=None, can_launch=True, state=None, **k):
        wa.AGENT_OFF["until"] = 0.0; d = AD(acts if acts is not None else self.acts(), replies=replies, **k); sent, posted = [], []
        reply = lambda body, payload=None, st=None, status="done": sent.append((body, payload, st))
        old = wa._post; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: r = wa.agent_chat(d, self.ctx(), UID, TID, "7", text, state, can_launch, reply, lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = old
        return r, sent, posted, d

    def test_01_status_question_runs_tool_in_code_and_second_call_gets_results(self):
        r, sent, _p, d = self.run_agent("شنو صار بعبايه؟", [plan("هسه أجيب لك حالتها", [{"tool": "campaign_status", "args": {"name": "عبايه"}}]), plan("حملتك ماشية تمام، راقبها بعد ساعتين")])
        self.assertTrue(r); (body, pay, _), = sent; self.assertIn("🟢 حملة نشطة · «عبايه»", body); self.assertIn("10 رسالة", body); self.assertIn("حملتك ماشية تمام", body)
        self.assertEqual(pay["rcard"]["headline"].split("\n")[0][:12], body[:12]); self.assertEqual(len(d.jobs), 2)
        j1, j2 = d.jobs; self.assertEqual((j1["op"], j1["platform"], j1["acct"]), ("llm.agent", "llm", "")); self.assertIn("«عبايه»", j1["params"]["context"]); self.assertLessEqual(len(j1["params"]["context"]), 7000)
        self.assertNotIn("results", j1["params"]); self.assertIn("campaign_status", j2["params"]["results"]); self.assertIn("حالة ربط تيك توك: سليم", j1["params"]["context"])

    def test_02_plain_answer_without_tools_is_one_call_and_sanitized(self):
        r, sent, _p, d = self.run_agent("شنو يعني CPM؟", [plan("CPM هو سعر ظهور 1000 مرة.")]); self.assertTrue(r); self.assertEqual(sent[0][0], "CPM هو سعر ظهور 1000 مرة."); self.assertEqual(len(d.jobs), 1)
        r, sent, _p, d = self.run_agent("اسألك", [plan("جهزتلك الحملة وحفظت لك كل شي")]); self.assertFalse(r); self.assertEqual(sent, [])                      # ادّعاء «استلمت/حفظت» مرفوض (صدق)

    def test_03_broker_unavailable_or_garbage_falls_back_and_replies_nothing(self):
        for rep in ([{"ok": False, "error": {"class": "unknown_op"}}], [RuntimeError("down")], [{"ok": True, "data": {"reply": "x"}}], [plan("", [{"tool": "drop_db", "args": {}}])], []):
            r, sent, _p, d = self.run_agent("أي شي", rep); self.assertFalse(r, rep); self.assertEqual(sent, [], rep)

    def test_03b_unknown_op_disables_agent_for_five_minutes_then_retries(self):
        r, sent, _p, d = self.run_agent("أي شي", [{"ok": False, "error": {"class": "unknown_op"}}]); self.assertFalse(r); self.assertEqual(len(d.jobs), 1)
        d2 = AD(self.acts(), replies=[plan("هلا")]); out = []; self.assertFalse(wa.agent_chat(d2, self.ctx(), UID, TID, "7", "x", None, True, lambda *a, **k: out.append(a), lambda f: f(), lambda m: None)); self.assertEqual(d2.jobs, [])      # مغلق: ما يتصل
        self.assertTrue(wa.agent_chat(d2, self.ctx(), UID, TID, "7", "x", None, True, lambda *a, **k: out.append(a), lambda f: f(), lambda m: None, now=lambda: time.time() + 301)); self.assertEqual(len(d2.jobs), 1)      # بعد 5 دقايق يجرّب
        wa.AGENT_OFF["until"] = 0.0

    def test_04_list_default_active_only_and_all(self):
        b = act(SRC2, "tiktok_launch", dict(TP_PLAN["params"], campaign_name="جوان"), TT["id"], "IQD", "1883000000000004", age_h=40); self.camps.append({"id": "1883000000000004", "code": "off", "spend": 1555, "results": 3})
        r, sent, _p, d = self.run_agent("شنو الشغال", [plan("", [{"tool": "list_campaigns", "args": {"state": "active"}}])], acts=self.acts()[:1] + [b])
        self.assertTrue(r); self.assertIn("حملاتك النشطة", sent[0][0]); self.assertIn("«عبايه»", sent[0][0]); self.assertNotIn("«جوان»", sent[0][0]); self.assertIn("غير النشطة (1)", sent[0][0])
        r, sent, _p, d = self.run_agent("كل حملاتي", [plan("", [{"tool": "list_campaigns", "args": {"state": "all"}}])], acts=self.acts()[:1] + [b]); self.assertIn("«جوان»", sent[0][0])

    def test_05_pause_goes_through_real_status_action_and_reports_result(self):
        d_state = {"status": "done", "message": ""}
        d = AD(self.acts(), replies=[plan("", [{"tool": "pause_campaign", "args": {"name": "عبايه"}}]), plan("")]); d.state = d_state; sent, posted = [], []
        old = wa._post; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: r = wa.agent_chat(d, self.ctx(), UID, TID, "7", "طفي عبايه", None, True, lambda b, p=None, s=None, st="done": sent.append(b), lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = old
        self.assertTrue(r); self.assertEqual(len(d.status_calls), 1); self.assertIn("جاري إيقاف", sent[0]); self.assertIn("طفّيت حملة «عبايه»", posted[0])
        d = AD(self.acts(), replies=[plan("", [{"tool": "pause_campaign", "args": {"name": "عبايه"}}]), plan("")]); d.state = {"status": "failed", "message": "Params invalid"}; posted = []
        wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: wa.agent_chat(d, self.ctx(), UID, TID, "7", "طفي عبايه", None, True, lambda *a, **k: None, lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = old
        self.assertIn("لسا ما تأكد", posted[0])                                                                                                           # الفشل ما يُعرض نجاحاً

    def test_06_money_and_trial_guards(self):
        for tool in ("pause_campaign", "resume_campaign", "extend_campaign", "launch_campaign"):
            args = {"text": "ارفع"} if tool == "launch_campaign" else {"name": "عبايه"}
            if tool == "extend_campaign": args["hours"] = 6
            r, sent, _p, d = self.run_agent("x", [plan("", [{"tool": tool, "args": args}])], can_launch=False); self.assertTrue(r, tool); self.assertEqual(sent[0][0], wa.TRIAL_NO_LAUNCH); self.assertEqual(d.status_calls + d.created, [])
        r, sent, posted, d = self.run_agent("مدد عبايه 6 ساعات", [plan("", [{"tool": "extend_campaign", "args": {"name": "عبايه", "hours": 6}}]), plan("")]); self.assertIn("جاري تمديد", sent[0][0]); self.assertNotIn("✅", sent[0][0]); self.assertIn("ما تغيّر شي", posted[0]); self.assertEqual(d.status_calls + d.created, [])      # Broker بلا عملية التمديد ← فشل صادق (بلا ادّعاء نجاح)
        r, sent, _p, d = self.run_agent("شغل عبايه", [plan("", [{"tool": "resume_campaign", "args": {"name": "عبايه"}}]), plan("")]); self.assertIn("حملاتي", sent[0][0]); self.assertEqual(d.status_calls + d.created, [])      # تشغيل ما ينفّذ بنفسه

    def test_07_ambiguous_and_unknown_names_ask_instead_of_guessing(self):
        a = self.acts()[:1]; a[0] = dict(a[0], params=dict(TP_PLAN["params"], campaign_name="عبايه رجالية")); a.append(act(SRC2, "tiktok_launch", dict(TP_PLAN["params"], campaign_name="عبايه نسائية"), TT["id"], "IQD", "1883000000000004")); self.camps.append({"id": "1883000000000004", "code": "on", "spend": 1555, "results": 1})
        r, sent, _p, d = self.run_agent("وضع عبايه", [plan("", [{"tool": "campaign_status", "args": {"name": "عبايه"}}])], acts=a); self.assertTrue(r); self.assertIn("أكثر من حملة", sent[0][0])
        r, sent, _p, d = self.run_agent("وقف عبايه", [plan("", [{"tool": "pause_campaign", "args": {"name": "عبايه"}}])], acts=a); self.assertEqual(d.status_calls, []); self.assertIn("ما لقيت حملة", sent[0][0])            # الإيقاف صارم: اسم كامل فقط
        r, sent, _p, d = self.run_agent("وقف زيد", [plan("", [{"tool": "pause_campaign", "args": {"name": "حملة غير موجودة"}}])]); self.assertEqual(d.status_calls, []); self.assertIn("ما لقيت حملة", sent[0][0])

    def test_08_launch_text_goes_through_code_parser_money_from_code(self):
        txt = "ارفع حملة على حساب tt محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد اسم عبايه AbCdEf123456789"
        r, sent, _p, d = self.run_agent("ارفعلي حملة", [plan("", [{"tool": "launch_campaign", "args": {"text": txt}}])]); self.assertTrue(r)
        if d.created: self.assertEqual(json.loads(d.created[0]["params"])["budget"], 25000); self.assertTrue(sent[0][1].get("confirm"))                    # بطاقة تأكيد، ما انرفع شي
        else: self.assertTrue(sent[0][0])                                                                                                                   # أو يسأل عن الناقص
        r, sent, _p, d = self.run_agent("ارفع", [plan("", [{"tool": "launch_campaign", "args": {"text": txt.replace("25000 دينار", "50000000 دولار")}}])]); self.assertEqual(d.created, [])      # مبلغ ضخم: الكود يرفضه

    def test_09_connection_and_failures_tools_use_real_data(self):
        fails = [{"m": "رفض: no usable video (private, expired code, or not authorized) [invalid_params]", "r": {}, "k": "tiktok_launch", "t": 1765670100}]
        r, sent, _p, d = self.run_agent("ليش فشلت؟", [plan("", [{"tool": "why_failed", "args": {}}, {"tool": "connection_status", "args": {}}]), plan("")], conn="expired", fails=fails)
        self.assertTrue(r); self.assertIn("آخر رفعات فشلت", sent[0][0]); self.assertIn("انتهى الربط", sent[0][0]); self.assertIn("آخر رفعات فشلت", d.jobs[0]["params"]["context"]); self.assertIn("حالة ربط تيك توك: انتهى الربط", d.jobs[0]["params"]["context"])

    def test_10_ask_user_and_howto_and_report(self):
        r, sent, _p, d = self.run_agent("وقف", [plan("", [{"tool": "ask_user", "args": {"question": "أي حملة تقصد؟"}}])]); self.assertEqual(sent[0][0], "أي حملة تقصد؟")
        r, sent, _p, d = self.run_agent("شلون أربط تيك توك", [plan("", [{"tool": "howto", "args": {"topic": "ربط تيك توك"}}]), plan("")]); self.assertIn("جدّد الربط", sent[0][0])
        r, sent, _p, d = self.run_agent("كم صرفت", [plan("", [{"tool": "report", "args": {"range": "today"}}]), plan("")]); self.assertIn("ملخص حملاتك", sent[0][0]); self.assertIn("$", sent[0][0])

    def test_11_secrets_are_redacted_from_text_and_history(self):
        r, sent, _p, d = self.run_agent("كودي AbCdEf123456789 و07701234567", [plan("تمام")]); p = d.jobs[0]["params"]; self.assertNotIn("AbCdEf123456789", p["text"]); self.assertNotIn("07701234567", p["text"])


class TAgentUnit(unittest.TestCase):
    def test_plan_from_filters_and_caps(self):
        p, e = agent.plan_from(plan("x", [{"tool": "report", "args": {}}] * 5 + [{"tool": "nope", "args": {}}])); self.assertEqual((len(p["calls"]), e), (3, ""))
        self.assertEqual(agent.plan_from({"ok": False, "error": {"class": "rate_limited"}}), (None, "rate_limited")); self.assertEqual(agent.plan_from(None)[0], None); self.assertEqual(agent.plan_from(plan(""))[0], None)

    def test_build_context_caps_and_priority(self):
        lines = ["• «حملة %d» " % i + "س" * 100 for i in range(200)]; c = agent.build_context("BASE", "الآن", lines, ["فشل1"], "ربط: سليم", "", limit=2000)
        self.assertLessEqual(len(c), 2000); self.assertIn("BASE", c); self.assertIn("ربط: سليم", c); self.assertIn("فشل1", c); self.assertIn("حملة أخرى", c)

    def test_resolve(self):
        cs = [{"name": "جوان"}, {"name": "عبايه نسائية"}, {"name": "عبايه رجالية"}]
        self.assertEqual(agent.resolve("جوان", cs)[0], "one"); self.assertEqual(agent.resolve("عبايه", cs)[0], "many"); self.assertEqual(agent.resolve("ثلاجة", cs)[0], "none")

    def test_pick_one_mutation_only(self):
        reads, mut, ask = agent.pick([{"tool": "report", "args": {}}, {"tool": "pause_campaign", "args": {"name": "أ"}}, {"tool": "launch_campaign", "args": {"text": "x"}}, {"tool": "ask_user", "args": {"question": "؟"}}])
        self.assertEqual((len(reads), mut["tool"], ask["tool"]), (1, "pause_campaign", "ask_user"))


if __name__ == "__main__":
    unittest.main()
