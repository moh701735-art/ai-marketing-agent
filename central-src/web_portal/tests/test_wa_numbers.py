# -*- coding: utf-8 -*-
import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from actions import wa_numbers as W

NID = "11111111-1111-1111-1111-111111111111"
JOB = {"num_id": NID, "user_id": "u", "tenant_id": "22222222-2222-2222-2222-222222222222", "ad_account": "7593807340588253185", "phone": "+9647701234567"}


class Deps:
    def __init__(self, jobs): self.jobs = jobs; self.applied = []; self.claims = 0
    def psql(self, sql, v=None):
        if "wa_checks_claim" in sql: self.claims += 1; return json.dumps(self.jobs) if self.claims == 1 else "[]"
        self.applied.append((v["nid"], v["st"], v["dt"])); return "t"


def run(job, reply):
    calls = []
    def call(ctx, op, acct, params): calls.append((op, acct, params)); r = reply(len(calls), params); return r if not isinstance(r, Exception) else (_ for _ in ()).throw(r)
    return W.check_one(job, lambda tid: "ctx", call), calls


class T(unittest.TestCase):
    def test_linked_only_when_event_set_for_that_number_exists_and_only_read_op_is_called(self):
        (st, dt), calls = run(JOB, lambda n, p: {"message_event_set_list": [{"message_event_set_id": "1", "message_event_name": "WhatsApp_9647701234567_ab"}]})
        self.assertEqual(st, "linked"); self.assertEqual([c[0] for c in calls], ["tiktok.read_message_event_set"]); self.assertEqual(calls[0][2], {"messaging_app_type": "WHATSAPP", "messaging_app_account_id": "9647701234567"})

    def test_empty_list_is_not_linked_and_tries_local_format_second(self):
        (st, dt), calls = run(JOB, lambda n, p: {"message_event_set_list": []})
        self.assertEqual(st, "not_linked"); self.assertEqual([c[2]["messaging_app_account_id"] for c in calls], ["9647701234567", "07701234567"]); self.assertIn("Events Manager", dt)

    def test_local_format_hit_counts(self):
        (st, _), calls = run(JOB, lambda n, p: {"message_event_set_list": [] if n == 1 else [{"message_event_set_id": "9", "message_event_name": "WhatsApp_07701234567_x"}]})
        self.assertEqual((st, len(calls)), ("linked", 2))

    def test_other_numbers_event_set_is_not_proof(self):
        (st, _), _ = run(JOB, lambda n, p: {"message_event_set_list": [{"message_event_set_id": "1", "message_event_name": "WhatsApp_9647709999999_ab"}]})
        self.assertEqual(st, "not_linked")                                                       # مصدر لرقم ثاني ما يثبت ربط رقمنا
        (st, _), _ = run(JOB, lambda n, p: {"message_event_set_list": [{"message_event_name": "WhatsApp_9647701234567_ab"}]}); self.assertEqual(st, "not_linked")   # بلا id
        (st, _), _ = run(JOB, lambda n, p: {"message_event_set_list": "weird"}); self.assertEqual(st, "not_linked")                                       # شكل غريب ما نفترض شي

    def test_errors_are_honest_never_linked(self):
        for msg, want in (("auth_expired", "check_failed"), ("no permission to operate (40001)", "unsupported"), ("boom 500", "check_failed")):
            (st, dt), _ = run(JOB, lambda n, p, m=msg: RuntimeError(m)); self.assertEqual(st, want, msg); self.assertNotEqual(st, "linked")
        (st, dt), _ = run(JOB, lambda n, p: RuntimeError("auth_expired")); self.assertIn("انتهى ربط", dt)

    def test_tenant_not_ready_and_bad_inputs(self):
        (st, dt), calls = (W.check_one(JOB, lambda tid: (_ for _ in ()).throw(RuntimeError("حسابك لسا مو جاهز للقراءة")), lambda *a: self.fail("no call")), [])
        self.assertEqual((st, dt), ("check_failed", W.MSG["not_ready"]))
        self.assertEqual(W.check_one(dict(JOB, phone="9647701234567"), lambda t: "c", lambda *a: self.fail("no call"))[0], "check_failed")          # بلا +
        self.assertEqual(W.check_one(dict(JOB, ad_account="x"), lambda t: "c", lambda *a: self.fail("no call"))[0], "check_failed")

    def test_process_records_each_result_never_logs_phone_and_is_idempotent_on_empty(self):
        d = Deps([JOB, dict(JOB, num_id="33333333-3333-3333-3333-333333333333", phone="+9647709999999"), {"num_id": "bad"}]); logs = []
        def call(ctx, op, acct, params): return {"message_event_set_list": [{"message_event_set_id": "1", "message_event_name": "WhatsApp_9647701234567_a"}]}
        self.assertTrue(W.process(d, logs.append, lambda t: "c", call))
        self.assertEqual([(a[0][:8], a[1]) for a in d.applied], [("11111111", "linked"), ("33333333", "not_linked")])
        self.assertFalse(any("964770" in l or "0770" in l for l in logs), logs)                                                                       # لا أرقام بالسجل
        self.assertFalse(W.process(d, logs.append, lambda t: "c", call))                                                                                # ما في شغل
        self.assertFalse(W.process(Deps([]), print, lambda t: "c", call))

    def test_worker_wiring(self):
        from actions import web_actions as A
        self.assertEqual(A.ALLOWED_OPS.get("tiktok.read_message_event_set"), "tiktok"); self.assertTrue(callable(A.process_wa_checks))
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "web_actions.py"), encoding="utf-8").read(); self.assertIn("process_wa_checks, \"wacheck\"", src)
        for bad in ("tiktok.create_", "launch_spark", "set_campaign_status"): self.assertNotIn(bad, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "wa_numbers.py"), encoding="utf-8").read())   # قراءة فقط


if __name__ == "__main__": unittest.main()
