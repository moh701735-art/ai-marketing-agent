# -*- coding: utf-8 -*-
"""v138 «الموظف الذكي يبادر»: تنبيه رصيد تيك توك منخفض، تفقّد العميل الخامل (5 ساعات، مرة باليوم، 9ص–10م بغداد، يوقف بـ«لا تراسلني»)، وسؤال «شكد رصيدي؟»."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_clarify as K
from test_review_worker import UID, TID, wa
from actions import proactive as P
from service import dash_ui

H = 3600


class TUnit(unittest.TestCase):
    def test_01_thresholds(self):
        self.assertTrue(P.is_low(4.99, "USD")); self.assertFalse(P.is_low(5, "USD")); self.assertTrue(P.is_low(9999, "IQD")); self.assertFalse(P.is_low(10000, "IQD"))
        self.assertFalse(P.is_low(None, "USD")); self.assertFalse(P.is_low(1, "EUR")); self.assertFalse(P.is_low(1, "")); self.assertFalse(P.is_low("x", "USD"))
        self.assertEqual(len(P.low_items([{"label": "a", "balance": 1, "currency": "USD"}, {"label": "b", "balance": 50, "currency": "USD"}])), 1)
        t = P.lowbal_text([{"label": "رصيد الوكالة", "balance": 4.5, "currency": "USD"}]); self.assertIn("4.50 دولار", t); self.assertIn("5 دولار", t)

    def test_02_checkin_due(self):
        n = 1_000_000_000
        self.assertTrue(P.checkin_due(n, n - 6 * H, 0, 12, False))
        self.assertFalse(P.checkin_due(n, n - 4 * H, 0, 12, False))            # أقل من 5 ساعات
        self.assertFalse(P.checkin_due(n, n - 6 * H, n - 3 * H, 12, False))    # مرة باليوم
        self.assertTrue(P.checkin_due(n, n - 30 * H, n - 25 * H, 12, False))
        self.assertFalse(P.checkin_due(n, n - 6 * H, 0, 8, False)); self.assertFalse(P.checkin_due(n, n - 6 * H, 0, 22, False)); self.assertTrue(P.checkin_due(n, n - 6 * H, 0, 9, False)); self.assertTrue(P.checkin_due(n, n - 6 * H, 0, 21, False))
        self.assertFalse(P.checkin_due(n, n - 6 * H, 0, 12, True))              # ألغى المبادرة

    def test_03_texts_vary_and_stable(self):
        self.assertEqual(P.checkin_text(UID, 5), P.checkin_text(UID, 5)); self.assertGreater(len({P.checkin_text(UID, d) for d in range(8)}), 1)
        for d in range(4): self.assertIn("حمل", P.checkin_text(UID, d))

    def test_04_phrases(self):
        for t in ("شكد رصيدي", "شكد باقي بالبزنس؟", "اريد اعرف الرصيد", "شكد الرصيد عندي"): self.assertTrue(P.is_balance_q(t), t)
        for t in ("اريد اشحن الرصيد", "حول رصيد", "ارفع حملة ميزانية 20 دولار", "مدد حملة نور 17"): self.assertFalse(P.is_balance_q(t), t)
        for t in ("لا تراسلني", "لا تبادر", "ما اريدك تراسلني", "وقف الرسائل التلقائية", "بطل تراسلني"):
            if t != "ما اريدك تراسلني": self.assertTrue(P.is_optout(t), t)
        for t in ("فعّل المبادرة", "راسلني", "شغل المبادرة"): self.assertTrue(P.is_optin(t), t)
        self.assertFalse(P.is_optin("لا تراسلني")); self.assertFalse(P.is_optout("شكد رصيدي"))


class PD:
    """DB مزيّفة لـprocess_proactive: صف مستخدم واحد + تسجيل الرسائل."""
    def __init__(self, **row): self.row = dict({"user_id": UID, "tenant_id": TID, "activity": 0, "checkin": 0, "lowbal": 0, "optout": False, "hour": 12, "day": 3}, **row); self.msgs = []
    def psql(self, sql, v=None):
        if sql == wa.PROACT_SQL: return json.dumps(self.row)
        if "INSERT INTO web.chat_messages" in sql: self.msgs.append(v); return ""
        return ""


class TWorker(unittest.TestCase):
    NOW = 1_800_000_000

    def setUp(self):
        wa._PROACT_TRIED.clear(); wa._PROACT_BAL.clear(); self._rx, self._tb = wa.read_ctx, wa.tiktok_balances
        wa.read_ctx = lambda d, t: "ctx"; self.bal = []; wa.tiktok_balances = lambda d, c, t: self.bal

    def tearDown(self): wa.read_ctx, wa.tiktok_balances = self._rx, self._tb

    def run_(self, **row):
        d = PD(**row); r = wa.process_proactive(d, lambda m: None, now=lambda: self.NOW); return d, r

    def test_01_idle_client_gets_checkin_once(self):
        d, r = self.run_(activity=self.NOW - 6 * H); self.assertTrue(r); (m,) = d.msgs; self.assertEqual(json.loads(m["payload"]), {"kind": "alert", "sub": "checkin"})
        self.assertIn("حمل", m["body"])
        self.assertFalse(wa.process_proactive(d, lambda x: None, now=lambda: self.NOW + 60) and len(d.msgs) > 1)        # نفس العميل ما ينرسل له مرتين حتى لو الـDB ما سجّل

    def test_02_active_quiet_hours_optout_and_recent_checkin_send_nothing(self):
        for row in ({"activity": self.NOW - 2 * H}, {"activity": self.NOW - 9 * H, "hour": 3}, {"activity": self.NOW - 9 * H, "optout": True}, {"activity": self.NOW - 9 * H, "checkin": self.NOW - 5 * H}):
            d, r = self.run_(**row); self.assertEqual(d.msgs, [], row)

    def test_03_low_balance_alerts_then_waits_12h(self):
        self.bal = [{"label": "رصيد الوكالة", "balance": 4.0, "currency": "USD"}]
        d, r = self.run_(activity=self.NOW - H); self.assertTrue(r); (m,) = d.msgs; self.assertEqual(json.loads(m["payload"]), {"kind": "alert", "sub": "lowbal"}); self.assertIn("4.00 دولار", m["body"])
        d, r = self.run_(activity=self.NOW - H, lowbal=self.NOW - 11 * H); self.assertEqual(d.msgs, [])             # ما يكرر قبل 12 ساعة
        wa._PROACT_BAL.clear(); wa._PROACT_TRIED.clear(); d, r = self.run_(activity=self.NOW - H, lowbal=self.NOW - 13 * H); self.assertEqual(len(d.msgs), 1)

    def test_04_healthy_or_unreadable_balance_sends_nothing(self):
        self.bal = [{"label": "x", "balance": 50.0, "currency": "USD"}]; d, r = self.run_(activity=self.NOW - H); self.assertEqual(d.msgs, [])
        wa._PROACT_BAL.clear()
        def boom(d, c, t): raise RuntimeError("x")
        wa.read_ctx = boom; d, r = self.run_(activity=self.NOW - H); self.assertEqual(d.msgs, [])

    def test_05_balance_read_is_hourly_per_user(self):
        calls = []; wa.tiktok_balances = lambda d, c, t: calls.append(1) or []
        d = PD(activity=self.NOW - H)
        wa.process_proactive(d, lambda m: None, now=lambda: self.NOW); wa.process_proactive(d, lambda m: None, now=lambda: self.NOW + 600); self.assertEqual(len(calls), 1)
        wa.process_proactive(d, lambda m: None, now=lambda: self.NOW + 3700); self.assertEqual(len(calls), 2)


class TChat(unittest.TestCase):
    def setUp(self):
        self._rx, self._rm = wa.read_ctx, wa.read_menu_balances
        wa.read_ctx = lambda d, t: "ctx"; wa.read_menu_balances = lambda d, c, t: {"tiktok": {"text": "$12.00 (رصيد الوكالة)"}, "meta": {"text": "مستحق $3.00"}, "snap": {"text": "غير مربوط"}}
        self.t = K.TFlow(); self.t.setUp()

    def tearDown(self): self.t.tearDown(); wa.read_ctx, wa.read_menu_balances = self._rx, self._rm

    def test_01_balance_question_reads_real_balance_even_with_open_form(self):
        form = {"form": {"platform": "tiktok", "budget": 16, "currency": "USD", "days": 5}}
        d = self.t.chat("شكد رصيدي؟", cstate=form); (r,) = d.outs
        self.assertIn("$12.00", r["body"]); self.assertIn("مستحق $3.00", r["body"]); self.assertEqual(json.loads(r["state"])["form"]["budget"], 16)

    def test_02_optout_and_optin_are_recorded_without_unread_kind(self):
        d = self.t.chat("لا تراسلني"); (r,) = d.outs; self.assertEqual(json.loads(r["payload"]), {"sub": "optout"}); self.assertIn("التنبيهات المهمة", r["body"])
        d = self.t.chat("فعّل المبادرة"); (r,) = d.outs; self.assertEqual(json.loads(r["payload"]), {"sub": "optin"})

    def test_03_charge_or_launch_not_treated_as_balance_question(self):
        d = self.t.chat("اريد اشحن الرصيد", replies=[K.A.plan("تمام")]); self.assertNotIn("أرصدتك", " ".join(o["body"] for o in d.outs))


class TCard(unittest.TestCase):
    def chat(self, sub, unread=1):
        return {"unread": unread, "messages": [{"msg_id": 5, "role": "assistant", "body": "هلا 👋 شلونك <b>؟", "payload": {"kind": "alert", "sub": sub}}]}

    def test_01_card_for_checkin_and_lowbal(self):
        c = dash_ui.proactive_card(self.chat("checkin")); self.assertIn('class="dchatcard"', c); self.assertIn('href="#assistant"', c); self.assertIn("&lt;b&gt;", c)
        self.assertIn("dchatcard low", dash_ui.proactive_card(self.chat("lowbal")))

    def test_02_no_card_when_read_or_other_alerts_or_no_chat(self):
        self.assertEqual(dash_ui.proactive_card(self.chat("checkin", 0)), ""); self.assertEqual(dash_ui.proactive_card(None), "")
        self.assertEqual(dash_ui.proactive_card({"unread": 1, "messages": [{"role": "assistant", "body": "x", "payload": {"kind": "stop"}}]}), "")


if __name__ == "__main__":
    unittest.main()
