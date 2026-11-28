import hashlib, importlib.util, json, os, subprocess, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT; sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("wa", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(spec); spec.loader.exec_module(wa)
from service import launch as L
TID = "a0000000-0000-0000-0000-000000000001"; AID = "11111111-2222-3333-4444-555555555555"
IQ = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
PL, _ = L.build_plan({"objective": "whatsapp", "codes": "AbCdEf123456", "budget": "25000", "currency": "IQD", "days": "1", "name": "t", "whatsapp": "07701234567"}, IQ)


class Deps:
    def __init__(self, **k):
        self.sql = []; self.jobs = []; self.k = k
    def row(self, params=None, **ov):
        d = {"action_id": AID, "tenant_id": TID, "ad_account": IQ["id"], "currency": "IQD", "usd": PL["usd"], "idem": "wa-" + "ab" * 15, "params": params or PL["params"]}; d.update(ov); return json.dumps(d)
    def psql(self, sql, v=None):
        self.sql.append((sql, v or {}))
        if sql.startswith("UPDATE web.actions a SET status = 'processing'"): return self.k.get("claim", "")
        if sql.startswith("SELECT (SELECT ctx"): return self.k.get("ctx", "ctx-abc|true")
        return ""
    def broker(self, job):
        self.jobs.append(job)
        if isinstance(self.k.get("resp"), Exception): raise self.k["resp"]
        return self.k.get("resp", {"ok": True, "data": {"campaign_id": "1883", "adgroup_id": "2", "ad_id": "3"}})
    def finished(self): return [(v["st"], v["msg"], json.loads(v["res"])) for s, v in self.sql if s.startswith("UPDATE web.actions SET status = :'st'")]


class T(unittest.TestCase):
    def run1(self, **k):
        d = Deps(**k); d.k.setdefault("claim", d.row()); out = []; busy = wa.process_one(d, out.append); return d, busy, out

    def test_01_nothing_to_do(self):
        d = Deps(); self.assertFalse(wa.process_one(d, lambda m: None)); self.assertEqual(d.jobs, []); self.assertTrue(d.sql[0][0].startswith("UPDATE web.actions SET status = 'expired'"))

    def test_02_success_sends_exact_launch_spark_params_with_stable_idem(self):
        d, busy, out = self.run1(); self.assertTrue(busy); (job,) = d.jobs
        self.assertEqual((job["ctx"], job["acct"], job["idem"], job["host"]), ("ctx-abc", IQ["id"], "wa-" + "ab" * 15, wa.HOST)); self.assertEqual(job["params"], PL["params"])
        (st, msg, res), = d.finished(); self.assertEqual(st, "done"); self.assertIn("1883", msg); self.assertEqual(res["campaign_id"], "1883")
        self.assertIn("'processing'", wa.FINISH_SQL); self.assertTrue(all("ctx" not in o for o in out))

    def test_03_second_validation_blocks_tampered_rows(self):
        for bad in ({"budget": 25000 * 50}, {"activate_now": False}, {"budget_mode": "daily"}, {"spark_codes": ["x y z"]}, {"extra": 1}):
            p = dict(PL["params"]); p.update(bad); d, _, _ = self.run1(claim=Deps().row(p)); self.assertEqual(d.jobs, [], bad); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("ما انرفع شي", msg)
        for ov in ({"ad_account": "12"}, {"idem": "x"}, {"usd": 301}, {"currency": "EUR"}, {"tenant_id": "bad"}):
            d, _, _ = self.run1(claim=Deps().row(**ov)); self.assertEqual(d.jobs, [], ov); self.assertEqual(d.finished()[0][0], "failed")

    def test_04_not_ready_or_feature_off_or_no_ctx(self):
        for ctx in ("ctx-abc|false", "ctx-abc|", "|true", ""):
            d, _, _ = self.run1(ctx=ctx); self.assertEqual(d.jobs, [], ctx); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("ما انرفع شي", msg)

    def test_05_broker_failure_is_verbatim_and_flags_partial_creation(self):
        d, _, _ = self.run1(resp={"ok": False, "error": {"class": "bad_request", "message": "TikTok code 40002: bad thing"}, "data": {"created_before_failure": {"campaign_id": "99"}}})
        (st, msg, res), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("40002: bad thing", msg); self.assertIn("bad_request", msg); self.assertIn("99", msg); self.assertIn("ما نحذف شي", msg)

    def test_06_timeout_and_exceptions_never_retry_and_warn(self):
        for exc in (subprocess.TimeoutExpired("x", 1), RuntimeError("boom")):
            d, _, _ = self.run1(resp=exc); self.assertEqual(len(d.jobs), 1); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("تأكد", msg)

    def test_07_ok_without_campaign_id_is_not_success(self):
        d, _, _ = self.run1(resp={"ok": True, "data": {}}); self.assertEqual(d.finished()[0][0], "failed")
        d, _, _ = self.run1(resp={"ok": True, "data": {"campaign_id": "5", "activation_error": "cannot enable"}}); st, msg, _ = d.finished()[0]; self.assertEqual(st, "done"); self.assertIn("التفعيل ما تم", msg)

    def test_08_result_is_sanitized(self):
        st, msg, res = wa.interpret({"ok": True, "data": {"campaign_id": "1", "access_token": "SECRETSECRET12345", "x-key": "k", "nested": {"a": 1}, "ctx": "zzz", "note": "ok" * 400, "bad key": 1}})
        self.assertNotIn("access_token", res); self.assertNotIn("ctx", res); self.assertNotIn("bad key", res); self.assertEqual(res["campaign_id"], "1"); self.assertEqual(res["nested"], {"a": 1}); self.assertLessEqual(len(res["note"]), 200)
        self.assertNotIn("SECRETSECRET", wa.scrub("access_token=SECRETSECRET12345 and more"))

    def test_09_sweep_marks_stale_states_honestly(self):
        s = wa.SWEEP_SQL; self.assertIn("'expired'", s); self.assertIn("ممكن الحملة انرفعت", s); self.assertIn("status = 'processing' AND updated_at < now() - interval '15 minutes'", s)
        self.assertNotIn("confirmed' ORDER", s)

    def test_10_broker_runner_embeds_hmac_and_timeout(self):
        self.assertIn("n8n-runtime", wa.PY); self.assertIn("tiktok.launch_spark", wa.PY); self.assertNotIn("__TO__", wa.PY); compile(wa.PY, "py", "exec")
        self.assertNotIn("ops-admin", wa.PY)


UID = "b0000000-0000-0000-0000-000000000002"
CODE = "#Kq9Z+abc/DEF=ghi12_jk-34.lmN0pQr5stu6vwXyz7Ab8Cd9Ef0=="
ACCTS = [{"id": "7593807340588253185", "name": "boostpro13", "currency": "IQD"}, {"id": "7598585002137501703", "name": "poost", "currency": "IQD"}]


class CDeps:
    def __init__(self, text, state=None, enabled=True, resp=None, create_err=None):
        self.text, self.state, self.enabled, self.resp, self.create_err = text, state, enabled, resp, create_err; self.replies = []; self.created = []; self.jobs = []
    def psql(self, sql, v=None):
        v = v or {}
        if sql.startswith("UPDATE web.chat_messages SET status = 'failed'"): return ""
        if sql.startswith("UPDATE web.chat_messages m SET"): return json.dumps({"msg_id": 5, "user_id": UID, "tenant_id": TID, "text": self.text})
        if sql.startswith("SELECT jsonb_build_object('enabled'"): return json.dumps({"enabled": self.enabled, "accounts": ACCTS, "opts": {"countries": ["IQ"], "audiences": []}, "state": self.state})
        if sql.startswith("SELECT web.action_create"):
            if self.create_err: raise RuntimeError(self.create_err)
            self.created.append(v); return json.dumps({"action_id": AID})
        if sql.startswith("INSERT INTO web.chat_messages"): self.replies.append(v); return ""
        if sql.startswith("SELECT (SELECT ctx"): return "ctx-abc|true"
        return ""
    def broker(self, job):
        self.jobs.append(job); return self.resp or {"ok": True, "data": {"mode": "exact", "paused": [{"name": "زوز", "account": IQ["id"], "verified": True}]}}


class TC(unittest.TestCase):
    def run1(self, text, **k):
        d = CDeps(text, **k); out = []; self.assertTrue(wa.process_chat(d, out.append)); return d

    def test_01_nothing_pending(self):
        class D(CDeps):
            def psql(self, sql, v=None): return "" if sql.startswith("UPDATE web.chat_messages m SET") else super().psql(sql, v)
        self.assertFalse(wa.process_chat(D("x")))

    def test_02_unknown_text_gets_help_not_a_guess(self):
        d = self.run1("هلو شلونك"); (r,) = d.replies; self.assertIn("الموظف الذكي", r["body"]); self.assertEqual((r["st"], r["state"]), ("done", "")); self.assertEqual(d.created, []); self.assertEqual(d.jobs, [])

    def test_03_missing_fields_asked_and_state_kept(self):
        d = self.run1("ارفع حملة على حساب poost واتساب"); (r,) = d.replies; self.assertIn("ناقصني", r["body"]); self.assertIn("كود Spark", r["body"]); self.assertEqual(json.loads(r["state"])["form"]["account_id"], ACCTS[1]["id"]); self.assertEqual(d.created, [])

    def test_04_full_request_creates_draft_with_confirm_token_and_never_launches(self):
        d = self.run1("ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد " + CODE); (r,) = d.replies; (c,) = d.created
        self.assertEqual((c["acct"], c["cur"], c["u"]), (ACCTS[0]["id"], "IQD", UID)); pr = json.loads(c["params"]); self.assertEqual((pr["budget"], pr["days"], pr["objective"], pr["activate_now"], pr["whatsapp_number"]), (25000, 1, "whatsapp", True, "07701234567")); self.assertEqual(pr["spark_codes"], [CODE[1:]])
        pay = json.loads(r["payload"]); self.assertEqual(pay["confirm"]["action_id"], AID); self.assertEqual(hashlib.sha256(pay["confirm"]["token"].encode()).hexdigest(), c["hash"]); self.assertRegex(c["idem"], r"^wa-[0-9a-f]{30}$"); self.assertTrue(pay["card"]); self.assertEqual(d.jobs, [])
        self.assertEqual(r["state"], "")          # الحوار يتصفّر بعد تجهيز المسودة

    def test_05_multi_turn_completion(self):
        d1 = self.run1("ارفع حملة زيارات على poost"); st = d1.replies[0]["state"]
        d2 = self.run1("https://example.com " + CODE + " ميزانية 20 دولار 3 ايام", state=json.loads(st)); self.assertEqual(len(d2.created), 1); pr = json.loads(d2.created[0]["params"]); self.assertEqual((pr["objective"], pr["budget"], pr["days"], pr["landing_url"]), ("traffic", 31100, 3, "https://example.com"))   # 20$ → 31100 دينار

    def test_06_pause_uses_pause_by_name_immediately_and_reports_honestly(self):
        d = self.run1("طفي حملة زوز بحساب poost"); (job,) = d.jobs; self.assertEqual((job["op"], job["params"], job["acct"]), ("tiktok.pause_by_name", {"name": "زوز", "accounts": [ACCTS[1]["id"]]}, "")); self.assertRegex(job["idem"], r"^wc-[0-9a-f]{30}$")
        self.assertEqual(len(d.replies), 2); self.assertIn("أنا طفيت الحملة «زوز»", d.replies[1]["body"]); self.assertEqual(d.created, [])
        d = self.run1("وقف حملة بسبوسة"); self.assertEqual(d.jobs[0]["params"]["accounts"], [a["id"] for a in ACCTS])                      # بدون حساب: كل حسابات العميل فقط
        d = self.run1("طفي حملة x", resp={"ok": True, "data": {"mode": "not_found", "similar": ["زوز 2"]}}); self.assertIn("ما لقيت حملة", d.replies[1]["body"]); self.assertIn("ما طفيت شي", d.replies[1]["body"])
        d = self.run1("طفي حملة x", resp={"ok": False, "error": {"message": "boom"}}); self.assertIn("ما كدرت أطفي", d.replies[1]["body"]); self.assertIn("boom", d.replies[1]["body"])
        d = self.run1("طفي حملة x", resp={"ok": True, "data": {"mode": "ambiguous", "ambiguous": [{"name": "a", "account": "1234567"}, {"name": "b", "account": "7654321"}]}}); self.assertIn("أكثر من حملة", d.replies[1]["body"]); self.assertIn("ما طفيت شي", d.replies[1]["body"])

    def test_07_disabled_cancel_and_errors(self):
        d = self.run1("ارفع حملة", enabled=False); self.assertEqual(d.replies[0]["st"], "failed"); self.assertEqual((d.created, d.jobs), ([], []))
        d = self.run1("إلغاء", state={"form": {"codes": ["x"]}}); self.assertIn("ألغيت", d.replies[0]["body"]); self.assertEqual(d.replies[0]["state"], "")
        d = self.run1("ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد " + CODE, create_err="action_in_progress"); self.assertIn("قيد التنفيذ", d.replies[0]["body"]); self.assertEqual(d.jobs, [])
        d = self.run1("ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 99999999 دينار يوم واحد " + CODE); self.assertEqual(d.created, []); self.assertIn("حد الموقع", d.replies[0]["body"])    # فوق السقف: ما تنشأ مسودة

    def test_08_broker_op_allowlist_and_bad_ids(self):
        with self.assertRaises(RuntimeError): wa.Deps().broker({"op": "tiktok.set_campaign_status"})
        class D(CDeps):
            def psql(self, sql, v=None): return json.dumps({"msg_id": 5, "user_id": "x", "tenant_id": "y", "text": "t"}) if sql.startswith("UPDATE web.chat_messages m SET") else super().psql(sql, v)
        d = D("x"); self.assertTrue(wa.process_chat(d, lambda m: None)); self.assertEqual(d.replies, [])


if __name__ == "__main__": unittest.main()
