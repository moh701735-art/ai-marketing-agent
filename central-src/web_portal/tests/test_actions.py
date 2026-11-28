import importlib.util, json, os, subprocess, sys, unittest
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


if __name__ == "__main__": unittest.main()
