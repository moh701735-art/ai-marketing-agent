import time, hashlib, importlib.util, json, os, re, subprocess, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT; sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("wa", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(spec); spec.loader.exec_module(wa)
from service import launch as L
TID = "a0000000-0000-0000-0000-000000000001"; AID = "11111111-2222-3333-4444-555555555555"
IQ = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
PLG, _ = L.build_plan({"objective": "whatsapp", "codes": "AbCdEf123456", "budget": "25000", "currency": "IQD", "days": "1", "name": "t", "whatsapp": "07701234567", "guard": "1"}, IQ)      # p362: الحارس اختياري، هذي خطة بحارس
PL, _ = L.build_plan({"objective": "whatsapp", "codes": "AbCdEf123456", "budget": "25000", "currency": "IQD", "days": "1", "name": "t", "whatsapp": "07701234567"}, IQ)


class Deps:
    def __init__(self, **k):
        self.sql = []; self.jobs = []; self.k = k
    def row(self, params=None, **ov):
        d = {"action_id": AID, "kind": "tiktok_launch", "tenant_id": TID, "ad_account": IQ["id"], "currency": "IQD", "usd": PL["usd"], "idem": "wa-" + "ab" * 15, "params": params or PL["params"]}; d.update(ov); return json.dumps(d)
    def psql(self, sql, v=None):
        self.sql.append((sql, v or {}))
        if sql.startswith("SELECT api.record_campaign"):
            if self.k.get("record_err"): raise RuntimeError(self.k["record_err"])
            return "uuid"
        if sql.startswith("SELECT count(*) FROM api.start_watch"):
            if self.k.get("watch_err"): raise RuntimeError(self.k["watch_err"])
            return "1"
        if sql.startswith("UPDATE web.actions a SET status = 'processing'"): return self.k.get("claim", "")
        if sql.startswith("SELECT (SELECT ctx"): return self.k.get("ctx", "ctx-abc|true")
        return ""
    def broker(self, job):
        if job.get("op") == "tiktok.read_video_info":      # v107: الفحص المسبق (قراءة فقط) ما يُحسب مع نداءات الرفع
            self.reads = getattr(self, "reads", []) + [job]
            vi = self.k.get("vinfo", {"ok": True, "data": {"video_info": {"video_id": "v"}}})
            if isinstance(vi, Exception): raise vi
            return vi(job) if callable(vi) else vi
        self.jobs.append(job)
        if isinstance(self.k.get("resp"), Exception): raise self.k["resp"]
        return self.k.get("resp", {"ok": True, "data": {"campaign_id": "1883", "adgroup_id": "2", "ad_id": "3"}})
    def finished(self): return [(v["st"], v["msg"], json.loads(v["res"])) for s, v in self.sql if s.startswith("UPDATE web.actions SET status = :'st'")]


class T(unittest.TestCase):
    def run1(self, **k):
        d = Deps(**k); d.k.setdefault("claim", d.row()); out = []; busy = wa.process_one(d, out.append); return d, busy, out

    def _skip_case(self, flagged, objective="whatsapp", codes=("c1" * 8, "c2" * 8, "c3" * 8, "c4" * 8)):
        params = {**PL["params"], "spark_codes": list(codes), "objective": objective}
        def vinfo(job):
            code = job["params"]["auth_code"]
            return {"ok": True, "data": {"data": {"item_info": {"interactive_add_on_list": ([{"type": "POLL"}] if code in flagged else [])}, "video_info": {"video_id": "v"}}}}
        return self.run1(vinfo=vinfo, claim=Deps().row(params=params))

    def test_00_v124_skips_codes_with_addons_and_launches_rest(self):
        c = ("c1" * 8, "c2" * 8, "c3" * 8, "c4" * 8)
        d, busy, out = self._skip_case({c[1], c[3]})
        self.assertEqual(len(d.jobs), 1); self.assertEqual(d.jobs[0]["params"]["spark_codes"], [c[0], c[2]]); self.assertEqual(d.jobs[0]["params"]["budget"], PL["params"]["budget"])
        st, msg, res = d.finished()[-1]; self.assertEqual(st, "done"); self.assertIn("2، 4", msg); self.assertEqual(res["skipped_codes"], [2, 4]); self.assertNotIn(c[1], msg)

    def test_00_v124_all_flagged_or_other_objective_or_unknown_unchanged(self):
        c = ("c1" * 8, "c2" * 8)
        d, _, _ = self._skip_case(set(c), codes=c); self.assertEqual(d.jobs, []); st, msg, res = d.finished()[-1]; self.assertEqual(st, "failed"); self.assertIn("ما انخلق شي", msg)      # كلها بإضافات (حقل موثّق): فحص مسبق يوقف قبل أي إنشاء
        d, _, _ = self.run1(vinfo=RuntimeError("down"), claim=Deps().row(params={**PL["params"], "spark_codes": list(c), "objective": "whatsapp"})); self.assertEqual(d.jobs[0]["params"]["spark_codes"], list(c))

    def test_00_v124_1_addon_rejection_stores_masked_code_signals(self):
        d, _, _ = self.run1(resp={"ok": False, "error": {"message": "Optimization location doesn't support interactive add-ons"}}, vinfo={"ok": True, "data": {"data": {"item_info": {"anchor_list": [], "item_type": "VIDEO"}}}})
        st, msg, res = d.finished()[-1]; self.assertEqual(st, "failed"); self.assertEqual(res["code_signals"][0]["n"], 1); self.assertIn("item_type=VIDEO", res["code_signals"][0]["sig"])
        d, _, _ = self.run1(resp={"ok": False, "error": {"message": "budget too low"}}); self.assertNotIn("code_signals", d.finished()[-1][2])

    def test_00_v124_2_broker_skipped_codes_note(self):
        d, _, _ = self.run1(resp={"ok": True, "data": {"campaign_id": "1883", "adgroup_id": "2", "ad_ids": ["3"], "skipped_codes": [2, 4]}})
        st, msg, res = d.finished()[-1]; self.assertEqual(st, "done"); self.assertIn("الكود رقم 2، 4", msg); self.assertEqual(res["skipped_codes"], [2, 4])
        d, _, _ = self.run1(); self.assertNotIn("تجاهلنا", d.finished()[-1][1])

    def test_01_nothing_to_do(self):
        d = Deps(); self.assertFalse(wa.process_one(d, lambda m: None)); self.assertEqual(d.jobs, []); self.assertTrue(d.sql[0][0].startswith("UPDATE web.actions SET status = 'expired'"))

    def test_02_success_sends_exact_launch_spark_params_with_stable_idem(self):
        d, busy, out = self.run1(); self.assertTrue(busy); (job,) = d.jobs
        self.assertEqual((job["ctx"], job["acct"], job["idem"], job["host"], job["platform"], job["op"]), ("ctx-abc", IQ["id"], "wa-" + "ab" * 15, wa.HOST, "tiktok", "tiktok.launch_spark")); self.assertEqual(job["params"], PL["params"])
        (st, msg, res), = d.finished(); self.assertEqual(st, "done"); self.assertIn("1883", msg); self.assertEqual(res["campaign_id"], "1883")
        self.assertIn("'processing'", wa.FINISH_SQL); self.assertTrue(all("ctx" not in o for o in out))

    def test_03_second_validation_blocks_tampered_rows(self):
        for bad in ({"budget": 25000 * 50}, {"activate_now": False}, {"budget_mode": "daily"}, {"spark_codes": ["x y z"]}, {"extra": 1}):
            p = dict(PL["params"]); p.update(bad); d, _, _ = self.run1(claim=Deps().row(p)); self.assertEqual(d.jobs, [], bad); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("ما انرفع شي", msg)
        for ov in ({"ad_account": "12"}, {"idem": "x"}, {"usd": 301}, {"currency": "EUR"}, {"tenant_id": "bad"}):
            d, _, _ = self.run1(claim=Deps().row(**ov)); self.assertEqual(d.jobs, [], ov); self.assertEqual(d.finished()[0][0], "failed")

    def test_04_not_ready_or_feature_off_or_no_ctx(self):
        d, _, _ = self.run1(ctx="ctx-abc|"); self.assertEqual(len(d.jobs), 1)      # بدون علم web_launch = مفعّل تلقائياً (قرار 29-11)
        for ctx in ("ctx-abc|false", "|true", "|", ""):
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
        self.assertIn("n8n-runtime", wa.PY); self.assertIn("job[\"op\"]", wa.PY); self.assertNotIn("__TO__", wa.PY); compile(wa.PY, "py", "exec")
        self.assertNotIn("ops-admin", wa.PY)


FB = {"id": "act_1143673748321865", "name": "محمد جديد 1", "currency": "USD"}
MPG, _ = L.build_meta_plan({"objective": "whatsapp", "post": "https://fb.watch/L9MP0g4T2x/", "budget": "10", "currency": "USD", "days": "1", "name": "ترويج", "whatsapp": "07811317191", "guard": "1"}, FB)
MP, _ = L.build_meta_plan({"objective": "whatsapp", "post": "https://fb.watch/L9MP0g4T2x/", "budget": "10", "currency": "USD", "days": "1", "name": "ترويج", "whatsapp": "07811317191"}, FB)


class BudgetWords(unittest.TestCase):
    def test_account_name_digits_are_not_days(self):
        """boostpro13 + سطر «يوم واحد» كان يتقرأ 13 يوم (حدث فعلاً: تيك توك رفض الميزانية). الرقم داخل اسم الحساب مو مدة."""
        for s, d in (("بحساب boostpro13\nيوم واحد", 1), ("بحساب boostpro13 يوم واحد", 1), ("بحساب boostpro13", None), ("حساب acc7 يومين", 2), ("لمدة 13 يوم", 13), ("13 يوم", 13), ("بحساب boostpro13\n3 ايام", 3), ("x_5\nيوم", 1)):
            self.assertEqual(wa.assistant._days(s), d, s)

    def test_day_phrases(self):
        for s, d in (("يوم واحد", 1), ("لمدة يوم", 1), ("ليوم", 1), ("يوم", 1), ("يوم وحده", 1), ("ليوم وحد", 1), ("24 ساعة", 1), ("٤٨ ساعه", 2), ("يومين", 2), ("3 ايام", 3), ("اسبوع", 7), ("اسبوعين", 14), ("كل يوم", None), ("اليوم", None), ("ارفعها اليوم", None), ("بدون مدة", None)):
            self.assertEqual(wa.assistant._days("حملة " + s), d, s)

    def test_bare_thousand_words_do_not_crash(self):
        """«25 الف» بدون كلمة ميزانية كان يرمي IndexError (no such group) ويفشّل رسالة الرفع كلها."""
        for s, want in (("25 الف", (25000.0, "IQD", False)), ("25الف", (25000.0, "IQD", False)), ("20 الف", (20000.0, "IQD", False)), ("10 دولار", (10.0, "USD", False)), ("ميزانية 5000", (5000.0, "IQD", True)), ("5", (5.0, "USD", True))):
            self.assertEqual(wa.assistant._budget("ارفع حملة يوم واحد " + s), want, s)
        r = wa.assistant.handle("ارفع حملة محادثات واتساب 07701234567 يوم واحد 25 الف\nAX8s9nC/RxQ/UCU5a0WezVNYa6fRXT4AC#=PwO2xrtIBdlfGo55J6r1o2YA1kOPqk\nبحساب boostpro13", [{"platform": "tiktok", "id": "7593807340588253185", "name": "boostpro13", "currency": "IQD"}], {}, None)
        self.assertTrue(r.get("launch"), r.get("reply"))


class TG(unittest.TestCase):
    """تسجيل الحملات بالحارس بعد الرفع الناجح (نفس تسلسل تليجرام)"""
    def go(self, meta=False, resp=None, **k):
        if resp is not None: k["resp"] = resp
        d = Deps(**k)
        guard = k.pop("guard", True); d.k.pop("guard", None)
        if meta: d.k["claim"] = d.row((MPG if guard else MP)["params"], kind="meta_launch", ad_account=FB["id"], currency="USD", usd=MP["usd"])
        else: d.k["claim"] = d.row((PLG if guard else PL)["params"])
        wa.process_one(d, lambda m: None); return d, d.finished()[0]

    def calls(self, d): return [(s.split("(")[0][:40], v) for s, v in d.sql if "record_campaign" in s or "start_watch" in s]

    def test_01_tiktok_success_records_then_watches_in_order(self):
        d, (st, msg, res) = self.go(); c = self.calls(d); self.assertEqual(len(c), 2); self.assertIn("record_campaign", d.sql[[i for i, (s, v) in enumerate(d.sql) if "record_campaign" in s][0]][0])
        rec = [v for s, v in d.sql if "record_campaign" in s][0]; self.assertEqual((rec["ctx"], rec["platform"], rec["acct"], rec["ext"], rec["name"], rec["obj"], rec["usd"]), ("ctx-abc", "tiktok", IQ["id"], "1883", "t", "whatsapp", str(PL["usd"])))
        wat = [(s, v) for s, v in d.sql if "start_watch" in s][0]; self.assertIn("'{0.3,0.4}'::numeric[], 0.5", wat[0]); self.assertEqual(wat[1], {"ctx": "ctx-abc", "ext": "1883"})
        self.assertEqual(st, "done"); self.assertEqual(res["guard"], "watching"); self.assertIn("بالحارس", msg); self.assertIn("0.30$", msg); self.assertIn("0.50$", msg)
        self.assertLess([i for i, (s, v) in enumerate(d.sql) if "record_campaign" in s][0], [i for i, (s, v) in enumerate(d.sql) if "start_watch" in s][0])

    def test_p362_guard_is_optional_off_records_but_never_watches(self):
        for meta in (False, True):
            d, (st, msg, res) = self.go(meta=meta, guard=False); self.assertEqual(st, "done"); self.assertEqual(res["guard"], "off"); self.assertIn("الحارس الذكي مطفأ", msg)
            self.assertTrue([1 for s, v in d.sql if "record_campaign" in s]); self.assertFalse([1 for s, v in d.sql if "start_watch" in s])
            self.assertNotIn("guard", d.jobs[0]["params"])      # الـBroker ما يستلم مفتاح guard أبداً
        d, (st, msg, res) = self.go(guard=True); self.assertNotIn("guard", d.jobs[0]["params"]); self.assertEqual(res["guard"], "watching")

    def test_02_record_failure_is_loud_and_no_watch(self):
        d, (st, msg, res) = self.go(record_err="ad_account_not_owned_or_disabled"); self.assertEqual(st, "done"); self.assertEqual(res["guard"], "not_recorded"); self.assertIn("ما انسجلت", msg); self.assertIn("راقبها يدوياً", msg)
        self.assertFalse([1 for s, v in d.sql if "start_watch" in s])

    def test_03_watch_failure_is_loud(self):
        d, (st, msg, res) = self.go(watch_err="boom"); self.assertEqual(res["guard"], "recorded_no_watch"); self.assertIn("الحارس ما اشتغل", msg)

    def test_04_not_activated_is_recorded_but_not_watched(self):
        for data in ({"campaign_id": "1883", "activation_error": "cannot"}, {"campaign_id": "1883", "status": "DISABLE"}):
            d, (st, msg, res) = self.go(resp={"ok": True, "data": data}); self.assertEqual(res["guard"], "recorded_not_active"); self.assertFalse([1 for s, v in d.sql if "start_watch" in s]); self.assertIn("ما حطيتها بالحارس", msg)

    def test_05_meta_records_only_and_says_no_auto_stop(self):
        d, (st, msg, res) = self.go(meta=True); rec = [v for s, v in d.sql if "record_campaign" in s]; self.assertEqual(len(rec), 1); self.assertEqual((rec[0]["platform"], rec[0]["acct"], rec[0]["obj"], rec[0]["name"]), ("meta", FB["id"], "whatsapp", "ترويج"))
        self.assertFalse([1 for s, v in d.sql if "start_watch" in s]); self.assertEqual(res["guard"], "recorded"); self.assertIn("حارس الصرف يراقبها", msg)

    def test_06_failed_launch_registers_nothing(self):
        d, (st, msg, res) = self.go(resp={"ok": False, "error": {"message": "nope"}}); self.assertEqual(st, "failed"); self.assertEqual(self.calls(d), [])

    def test_07_ok_without_campaign_id_registers_nothing(self):
        d, (st, msg, res) = self.go(resp={"ok": True, "data": {"adgroup_id": "2"}}); self.assertEqual(st, "failed"); self.assertEqual(self.calls(d), [])


class TM(unittest.TestCase):
    def run1(self, params=None, **ov):
        kw = {"kind": "meta_launch", "ad_account": FB["id"], "currency": "USD", "usd": MP["usd"]}; kw.update(ov)
        d = Deps(); d.k["claim"] = d.row(params or MP["params"], **kw); wa.process_one(d, lambda m: None); return d

    def test_01_meta_launch_goes_to_meta_op_and_is_reported(self):
        d = self.run1(); (job,) = d.jobs; self.assertEqual((job["platform"], job["op"], job["acct"], job["params"]), ("meta", "meta.launch_whatsapp", FB["id"], MP["params"])); (st, msg, res), = d.finished(); self.assertEqual(st, "done")
        d = Deps(resp={"ok": True, "data": {"campaign_id": "1", "adset_id": "2", "ad_id": "3", "status": "PAUSED"}}); d.k["claim"] = d.row(MP["params"], kind="meta_launch", ad_account=FB["id"], currency="USD", usd=MP["usd"]); wa.process_one(d, lambda m: None)
        (st, msg, res), = d.finished(); self.assertEqual(st, "done"); self.assertIn("بقت متوقفة", msg); self.assertIn("مجموعة 2", msg)

    def test_02_meta_second_validation_and_kind_checks(self):
        for bad in ({"budget_usd": 500.0}, {"countries": ["saudi"]}, {"countries": []}, {"provinces": ["بغداد"], "countries": ["IQ", "SA"]}, {"post_url": "https://evil.com/x"}, {"whatsapp": "123"}, {"extra": 1}, {"activate_now": False}):
            p = dict(MP["params"]); p.update(bad); d = self.run1(p); self.assertEqual(d.jobs, [], bad); self.assertEqual(d.finished()[0][0], "failed")
        d = self.run1(ad_account="1234567"); self.assertEqual(d.jobs, [])                          # حساب تيك توك بنوع فيسبوك
        d = Deps(); d.k["claim"] = d.row(kind="x"); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, []); self.assertEqual(d.finished()[0][0], "failed")
        d = Deps(); d.k["claim"] = d.row(kind="tiktok_launch", ad_account="act_1234567"); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, [])   # العكس


UID = "b0000000-0000-0000-0000-000000000002"
CODE = "#Kq9Z+abc/DEF=ghi12_jk-34.lmN0pQr5stu6vwXyz7Ab8Cd9Ef0=="
ACCTS = [{"id": "7593807340588253185", "name": "boostpro13", "currency": "IQD", "platform": "tiktok"}, {"id": "7598585002137501703", "name": "poost", "currency": "IQD", "platform": "tiktok"}]
FBACC = {"id": "act_1143673748321865", "name": "محمد جديد 1", "currency": "USD", "platform": "meta"}


class CDeps:
    def __init__(self, text, state=None, enabled=True, resp=None, create_err=None, accts=None):
        self.text, self.state, self.enabled, self.resp, self.create_err, self.accts = text, state, enabled, resp, create_err, accts or ACCTS; self.replies = []; self.created = []; self.jobs = []
    def psql(self, sql, v=None):
        v = v or {}
        if sql.startswith("UPDATE web.chat_messages SET status = 'failed'"): return ""
        if sql.startswith("UPDATE web.chat_messages m SET"): return json.dumps({"msg_id": 5, "user_id": UID, "tenant_id": TID, "text": self.text})
        if sql.startswith("SELECT jsonb_build_object('enabled'"): return json.dumps({"enabled": self.enabled, "accounts": self.accts, "opts": {"countries": ["IQ"], "audiences": []}, "state": self.state})
        if sql.startswith("SELECT web.action_create"):
            if self.create_err: raise RuntimeError(self.create_err)
            self.created.append(v); return json.dumps({"action_id": AID})
        if "INSERT INTO web.chat_messages" in sql: self.replies.append(v); return ""
        if sql.startswith("SELECT (SELECT ctx"): return "ctx-abc|true"
        return ""
    def broker(self, job):
        self.jobs.append(job); return self.resp or {"ok": True, "data": {"mode": "exact", "paused": [{"name": "زوز", "account": IQ["id"], "verified": True}]}}


class CDepsP(CDeps):
    """نفس CDeps + اقتراحين مفتوحين (1 و3) مثل لقطات المالك: كانت أي رسالة فيها رقم تنخطف كـ«أي اقتراح تقصد؟» وتمسح الحملة الجارية."""
    def psql(self, sql, v=None):
        if sql == wa.PROPOSALS_OPEN_SQL: return json.dumps([{"seq": 1, "proposal_id": "c0000000-0000-0000-0000-000000000001", "kind": "relaunch", "variants": 2, "src": ""}, {"seq": 3, "proposal_id": "c0000000-0000-0000-0000-000000000003", "kind": "repeat", "variants": 0, "src": ""}])
        return super().psql(sql, v)


class TC69(unittest.TestCase):
    FORM = {"form": {"platform": "tiktok", "account_id": ACCTS[0]["id"]}}

    def run1(self, text, state=None, **k):
        d = CDepsP(text, state=state, **k); out = []; self.assertTrue(wa.process_chat(d, out.append, spawn=lambda fn: fn())); return d

    def test_numbers_in_a_launch_message_are_not_hijacked_as_proposal_replies_and_state_survives(self):
        d = self.run1("ميزانيه 30 الف يوم واحد", state=self.FORM); (r,) = d.replies
        self.assertNotIn("أي اقتراح", r["body"]); f = json.loads(r["state"])["form"]; self.assertEqual((f["account_id"], f["budget"], f["currency"], f["days"]), (ACCTS[0]["id"], 30000, "IQD", 1))      # لقطة المالك
        d = self.run1("سميها بكج صلاه", state=json.loads(r["state"])); f = json.loads(d.replies[0]["state"])["form"]; self.assertEqual((f["name"], f["budget"], f["days"]), ("بكج صلاه", 30000, 1))
        d = self.run1("محادثات واتساب اريدها 07819560502", state={"form": f}); f2 = json.loads(d.replies[0]["state"])["form"]; self.assertEqual((f2["objective"], f2["whatsapp"], f2["name"]), ("whatsapp", "07819560502", "بكج صلاه"))      # كل شي محفوظ

    def test_unclear_message_during_a_form_asks_what_is_missing_and_keeps_everything(self):
        d = self.run1("هههه", state=self.FORM); (r,) = d.replies
        self.assertIn("ما فهمت «هههه»", r["body"]); self.assertIn("المحفوظ عندي", r["body"]); self.assertIn("ناقصني", r["body"]); self.assertNotIn("✅ استلمت وحفظت", r["body"]); self.assertEqual(json.loads(r["state"]), self.FORM); self.assertEqual(d.created, [])
        d = self.run1("شنو الفرق بين CPM وCPC؟", state=self.FORM); self.assertEqual(json.loads(d.replies[0]["state"]), self.FORM)      # سؤال: ما يمسح الحملة الجارية

    def test_yes_no_without_number_during_a_form_is_not_a_proposal_but_explicit_commands_still_work(self):
        d = self.run1("نعم", state=self.FORM); self.assertNotIn("أي اقتراح", d.replies[0]["body"]); self.assertEqual(json.loads(d.replies[0]["state"])["form"]["account_id"], ACCTS[0]["id"])
        d = self.run1("بدل 9", state=self.FORM); self.assertIn("أي اقتراح", d.replies[0]["body"]); self.assertEqual(json.loads(d.replies[0]["state"]), self.FORM)      # أمر صريح لاقتراح غلط: رد، والحملة الجارية تبقى
        d = self.run1("نعم"); self.assertIn("أي اقتراح", d.replies[0]["body"])                                                                                                       # بلا حملة جارية: السلوك القديم لرد الاقتراحات

    def test_sanitize_assist_strips_markdown_and_rejects_fake_save_claims(self):
        self.assertEqual(wa.assistant.sanitize_assist("**CPM** هو سعر الألف ظهور"), "CPM هو سعر الألف ظهور")
        for fake in ("✅ استلمت وحفظت: الحساب boostpro13", "جهزتلك كليشة الرفع، انسخها", "تمام عيني، حفظت لك الميزانية", "", None): self.assertIsNone(wa.assistant.sanitize_assist(fake), fake)
        self.assertIn("boostpro13", wa.assistant.form_status({"form": {"account_id": ACCTS[0]["id"], "budget": 30000, "currency": "IQD", "days": 1}}, ACCTS)); self.assertEqual(wa.assistant.form_status({}, ACCTS), "")


class TC(unittest.TestCase):
    def run1(self, text, **k):
        d = CDeps(text, **k); out = []; self.assertTrue(wa.process_chat(d, out.append, spawn=lambda fn: fn())); return d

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
        self.assertEqual((c["acct"], c["cur"], c["u"]), (ACCTS[0]["id"], "IQD", UID)); pr = json.loads(c["params"]); self.assertEqual((pr["budget"], pr["days"], pr["objective"], pr["activate_now"], pr["whatsapp_number"]), (25000, 1, "whatsapp", True, "07701234567")); self.assertEqual(pr["spark_codes"], [CODE])
        pay = json.loads(r["payload"]); self.assertEqual(pay["confirm"]["action_id"], AID); self.assertEqual(hashlib.sha256(pay["confirm"]["token"].encode()).hexdigest(), c["hash"]); self.assertRegex(c["idem"], r"^wa-[0-9a-f]{30}$"); self.assertTrue(pay["card"]); self.assertEqual(d.jobs, [])
        st = json.loads(r["state"]); self.assertEqual(st.get("drafted"), 1); self.assertEqual(st["form"]["budget"], 25000.0)          # v106: الحالة تبقى بعد البطاقة حتى التعديلات («ميزانية 30») تنطبق؛ كود جديد/«حملة جديدة» يبدأ حملة ثانية

    def test_05_multi_turn_completion(self):
        d1 = self.run1("ارفع حملة زيارات على poost"); st = d1.replies[0]["state"]
        d2 = self.run1("https://example.com " + CODE + " ميزانية 20 دولار 3 ايام", state=json.loads(st)); self.assertEqual(len(d2.created), 1); pr = json.loads(d2.created[0]["params"]); self.assertEqual((pr["objective"], pr["budget"], pr["days"], pr["landing_url"]), ("traffic", 31100, 3, "https://example.com"))   # 20$ → 31100 دينار

    def test_06_pause_uses_pause_by_name_immediately_and_reports_honestly(self):
        d = self.run1("طفي حملة زوز بحساب poost"); (job,) = d.jobs; self.assertEqual((job["op"], job["platform"], job["params"], job["acct"]), ("tiktok.pause_by_name", "tiktok", {"name": "زوز", "accounts": [ACCTS[1]["id"]]}, "")); self.assertRegex(job["idem"], r"^wc-[0-9a-f]{30}$")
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

    OWNER_FB = """ارفع حمله على فيس بوك

ارفع حمله يوم واحد
ميزانيه 10 دولار
بحساب محمد جديد 1
على فيس بوك

https://fb.watch/L9MP0g4T2x/?

الرقم 07811317191

سميها ترويج"""

    def test_09_facebook_launch_from_the_owners_real_message(self):
        d = self.run1(self.OWNER_FB, accts=ACCTS + [FBACC]); (c,) = d.created; self.assertEqual((c["acct"], c["kind"], c["cur"]), (FBACC["id"], "meta_launch", "USD")); pr = json.loads(c["params"])
        self.assertEqual(pr, {"post_url": "https://fb.watch/L9MP0g4T2x/", "budget_usd": 10.0, "days": 1, "name": "ترويج", "budget_mode": "total", "countries": ["IQ"], "activate_now": True, "whatsapp": "07811317191"}); self.assertEqual(d.jobs, [])
        pay = json.loads(d.replies[0]["payload"]); self.assertEqual(hashlib.sha256(pay["confirm"]["token"].encode()).hexdigest(), c["hash"])

    def test_10_platform_questions_and_cross_platform_safety(self):
        both = ACCTS + [FBACC]
        d = self.run1("ارفع حملة", accts=both); self.assertIn("على أي منصة", d.replies[0]["body"]); self.assertEqual(d.created, [])
        d = self.run1("ارفع حملة على فيسبوك", accts=both); b = d.replies[0]["body"]; self.assertIn("رابط منشور", b); self.assertIn("الميزانية", b); self.assertNotIn("Spark", b)       # ما يسأل عن كود Spark لفيسبوك
        d = self.run1("ارفع حملة على تيك توك واتساب", accts=both); self.assertIn("كود Spark", d.replies[0]["body"]); self.assertNotIn("منشور", d.replies[0]["body"])
        d = self.run1("ارفع حملة وعي على تيك توك", accts=both); self.assertIn("غير متاح على تيك توك", d.replies[0]["body"]); self.assertIn("المتاح هنا", d.replies[0]["body"])
        d = self.run1("ارفع حملة مبيعات على فيسبوك", accts=both); self.assertIn("غير متاح على فيسبوك", d.replies[0]["body"]); self.assertIn("المتاح هنا", d.replies[0]["body"]); self.assertEqual(d.created, [])      # بدون بناء خطة ولا fallback لواتساب
        d = self.run1("طفي حملة زوز على فيسبوك", accts=both); self.assertEqual(d.jobs, []); self.assertIn("ما انبنى بعد", d.replies[0]["body"])
        d = self.run1("وقف حملة بسبوسة", accts=both); self.assertEqual(d.jobs[0]["params"]["accounts"], [a["id"] for a in ACCTS])                # الإيقاف لحسابات تيك توك فقط
        d = self.run1("ارفع حملة على حساب محمد جديد 1 رابط https://fb.watch/abc123/ ميزانية 500 دولار يوم واحد الرقم 07811317191", accts=both); self.assertEqual(d.created, []); self.assertIn("حد الموقع", d.replies[0]["body"])   # فوق السقف
        d = self.run1("ارفع حملة على فيسبوك بحساب boostpro13 رابط https://fb.watch/abc123/", accts=both); self.assertIn("ناقصني", d.replies[0]["body"])         # حساب تيك توك لا يصلح لفيسبوك

    def test_11_account_ids_and_codes_in_name_are_not_mistaken(self):
        code = "tRaCmkg7cMPgFr+FEaS1cttNYoGT3ru1Z7XEIRJ4YRvI4RLCiJ7VP9c0AZUSFMM="
        txt = "ارفع حملة تيك توك بحساب boostpro13 واتساب 07868800195 ميزانية 9000 دينار يوم واحد act_1143673748321865\nسميها سديم #" + code + "\n" + code
        d = self.run1(txt, accts=ACCTS + [FBACC]); (c,) = d.created; pr = json.loads(c["params"])
        self.assertEqual(pr["spark_codes"], ["#" + code]); self.assertEqual(pr["campaign_name"], "سديم"); self.assertEqual((pr["budget"], pr["days"]), (9000, 1))
        for tok in ("act_1143673748321865", "7593807340588253185", "1234567890123456"): self.assertEqual(wa.assistant.extract("ارفع حملة " + tok, ACCTS + [FBACC], {}).get("codes"), None, tok)
        self.assertEqual(wa.assistant.extract("سميها حملة الصيف الكبرى", ACCTS, {}).get("name"), "حملة الصيف الكبرى")

    def test_12_pause_runs_in_its_own_thread_so_chat_is_not_blocked(self):
        d = CDeps("طفي حملة زوز بحساب poost"); queued = []; out = []
        self.assertTrue(wa.process_chat(d, out.append, spawn=queued.append)); self.assertEqual((len(d.replies), d.jobs), (1, [])); self.assertIn("أدور على الحملة", d.replies[0]["body"]); self.assertEqual(len(queued), 1)   # الرد الأول فوري والإيقاف مؤجّل
        queued[0](); self.assertEqual(len(d.jobs), 1); self.assertEqual(len(d.replies), 2); self.assertIn("أنا طفيت", d.replies[1]["body"])

    def test_13_owners_leads_message_with_arabic_digits(self):
        code = "#tRaCmkg7cMPgFr+FEaS1cttNYoGT3ru1Z7XEIRJ4YRvI4RLCiJ7VP9c0AZUSFMM="
        d = self.run1("ارفع حمله يدويه عميل محتمل\n07868800195\n\nيوم واحد\nميزانيه ٩ الف\nسميها سديم\n\n" + code + "\n\nبحساب boostpro13"); (c,) = d.created; pr = json.loads(c["params"])
        self.assertEqual((pr["objective"], pr["budget"], pr["days"], pr["campaign_name"], pr["spark_codes"]), ("leads", 9000, 1, "سديم", [code])); self.assertNotIn("whatsapp_number", pr)

    def test_08_broker_op_allowlist_and_bad_ids(self):
        with self.assertRaises(RuntimeError): wa.Deps().broker({"op": "tiktok.set_campaign_status", "platform": "tiktok"})
        with self.assertRaises(RuntimeError): wa.Deps().broker({"op": "meta.launch_whatsapp", "platform": "tiktok"})
        class D(CDeps):
            def psql(self, sql, v=None): return json.dumps({"msg_id": 5, "user_id": "x", "tenant_id": "y", "text": "t"}) if sql.startswith("UPDATE web.chat_messages m SET") else super().psql(sql, v)
        d = D("x"); self.assertTrue(wa.process_chat(d, lambda m: None)); self.assertEqual(d.replies, [])


class ADeps(CDeps):
    """CDeps + الذكاء الاصطناعي: assist بالسياق، تاريخ، ورد llm.assist."""
    def __init__(self, text, assist=True, llm=None, hist=None, launch=None, **k):
        super().__init__(text, **k); self.assist = assist; self.llm = llm; self.hist = hist or []; self.launch = launch; self.sqls = []
    def psql(self, sql, v=None):
        self.sqls.append((sql, v or {}))
        if sql.startswith("SELECT tenant_id FROM core.tenants WHERE slug"): return TID if (v or {}).get("slug") == "mohm" else ""
        if sql.startswith("SELECT jsonb_build_object('enabled'"):
            d = json.loads(super().psql(sql, v)); d["assist"] = self.assist
            if self.launch is not None: d["launch"] = self.launch
            return json.dumps(d)
        if sql.startswith("SELECT coalesce(jsonb_agg(x ORDER BY mid)"): return json.dumps(self.hist)
        return super().psql(sql, v)
    def broker(self, job):
        if job["op"] == "llm.agent": return {"ok": False, "error": {"class": "unknown_op"}}      # v118: الوكيل غير متاح بهذي الاختبارات ← المساعد القديم
        self.jobs.append(job)
        if isinstance(self.llm, Exception): raise self.llm
        return self.llm if self.llm is not None else {"ok": True, "data": {"reply": "CPM يعني سعر ألف ظهور."}}


class TA(unittest.TestCase):
    def go(self, text, **k):
        wa.AGENT_OFF["until"] = 0.0; d = ADeps(text, **k); out = []; q = []
        self.assertTrue(wa.process_chat(d, out.append, spawn=q.append)); return d, q

    def finish(self, q):
        for fn in q: fn()

    def test_01_general_question_goes_to_llm_with_context_and_no_draft(self):
        d, q = self.go("شنو الفرق بين CPM وCPC؟", hist=[{"r": "u", "t": "هلا"}, {"r": "a", "t": "هلا بيك"}]); self.assertEqual((d.jobs, d.replies), ([], []))      # الرد بخيط مستقل
        self.finish(q); (job,) = d.jobs; self.assertEqual((job["platform"], job["op"], job["acct"], job["host"]), ("llm", "llm.assist", "", wa.HOST)); self.assertEqual(job["ctx"], "ctx-abc")
        p = job["params"]; self.assertIn("CPM", p["text"]); self.assertEqual(p["history"], [{"r": "u", "t": "هلا"}, {"r": "a", "t": "هلا بيك"}]); self.assertIn("حسابات تيك توك", p["context"]); self.assertLessEqual(len(p["context"]), 1800)
        self.assertEqual(set(p), {"text", "context", "history"}); self.assertTrue(job["idem"].startswith("wl-"))
        (r,) = d.replies; self.assertEqual((r["st"], r["body"], r["mid"], r["state"]), ("done", "CPM يعني سعر ألف ظهور.", "5", "")); self.assertEqual(d.created, [])

    def test_02_clear_commands_keep_the_fast_path_without_llm(self):
        for text in ("ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار", "طفّي حملة زوز", "طفي حملة زوز", "إلغاء"):
            d, q = self.go(text); self.finish(q); self.assertTrue(all(j.get("platform") != "llm" for j in d.jobs), text)
        d, q = self.go("ارفع حملة على حساب boostpro13"); self.finish(q); self.assertEqual([j for j in d.jobs if j.get("platform") == "llm"], []); self.assertIn("ناقصني", d.replies[0]["body"])

    def test_03_secrets_are_redacted_before_leaving(self):
        code = "AX8s9nC/RxQ/UCU5a0WezVNYa6fRXT4AC#=PwO2xrtIBdlfGo55J6r1o2YA1kOPqk"
        d, q = self.go("شنو يعني هذا الرابط https://wa.me/9647701234567 ورقمي 07701234567 وايميلي a.b@x.com والمعرف 7593807340588253185", hist=[{"r": "u", "t": "كودي " + code}]); self.finish(q); (job,) = d.jobs
        blob = json.dumps(job["params"], ensure_ascii=False)
        for secret in (code, code[:15], "wa.me", "07701234567", "a.b@x.com", "7593807340588253185"): self.assertNotIn(secret, blob, secret)
        for ph in ("<كود>", "<رابط>", "<رقم>", "<إيميل>"): self.assertIn(ph, blob, ph)

    def test_04_context_has_names_and_currency_but_no_account_ids(self):
        many = [{"id": str(7593807340588253185 + i), "name": "حساب %d" % i, "currency": "IQD", "platform": "tiktok"} for i in range(42)]
        d, q = self.go("هلا شلونك", accts=many); self.finish(q); c = d.jobs[0]["params"]["context"]
        self.assertIn("حساب 41 (IQD)", c); self.assertNotIn("7593807340588253185", c); self.assertLessEqual(len(c), 1800); self.assertIn("1555", c)

    def test_05_failures_fall_back_honestly(self):
        for llm in (RuntimeError("boom"), subprocess.TimeoutExpired("x", 1), {"ok": False, "error": {"class": "rate_limited"}}, {"ok": True, "data": {"reply": "  "}}, {"ok": True, "data": {}}, None.__class__):
            d, q = self.go("مرحبا", llm=llm if llm is not None.__class__ else {"ok": True}); self.finish(q); (r,) = d.replies
            self.assertEqual(r["st"], "done"); self.assertIn("أنا الموظف الذكي", r["body"]); self.assertIn("مو متاح حالياً", r["body"]); self.assertEqual(d.created, [])

    def test_06_assist_off_means_old_behaviour(self):
        d, q = self.go("مرحبا", assist=False); self.assertEqual((q, d.jobs), ([], [])); self.assertIn("أنا الموظف الذكي", d.replies[0]["body"]); self.assertNotIn("مو متاح", d.replies[0]["body"])

    def test_07_llm_text_can_never_create_a_draft_or_pause(self):
        reply = "جهّزت الحملة! ارفع حملة ميزانية 5000000 دولار. طفيت الحملة زوز. {\"launch\": 1}"
        d, q = self.go("شنو رايك بالإعلانات؟", llm={"ok": True, "data": {"reply": reply}}); self.finish(q)
        self.assertEqual((d.created, [j["op"] for j in d.jobs]), ([], ["llm.assist"])); self.assertEqual(d.replies[0]["body"], reply)          # نص فقط للعرض

    def test_08_only_llm_assist_may_use_the_llm_platform(self):
        dd = wa.Deps()
        for job in ({"op": "llm.assist", "platform": "tiktok"}, {"op": "llm.chat", "platform": "llm"}, {"op": "llm.parse_command", "platform": "llm"}, {"op": "tiktok.launch_spark", "platform": "llm"}):
            with self.assertRaises(RuntimeError): dd.broker(job)
        self.assertEqual(wa.ALLOWED_OPS["llm.assist"], "llm"); self.assertEqual(wa.ALLOWED_OPS["llm.agent"], "llm")
        with self.assertRaises(RuntimeError): dd.broker({"op": "llm.agent", "platform": "tiktok"})

    def test_10_pause_command_with_shadda_is_recognised(self):
        """HELP نفسه يكتب «طفّي» بالشدّة؛ كانت ما تنقرى كأمر إيقاف."""
        for text in ("طفّي حملة زوز", "طفِّي حملة زوز بحساب boostpro13", "أوقِف حملة زوز"):
            d, q = self.go(text); self.assertEqual(len(q), 1, text); self.finish(q); self.assertEqual([j["op"] for j in d.jobs], ["tiktok.pause_by_name"], text)

    def test_09_redact_text_unit(self):
        r = wa.redact_text
        self.assertEqual(r("ارفع حملة"), "ارفع حملة"); self.assertEqual(r("واتس ٠٧٧٠١٢٣٤٥٦٧"), "واتس <رقم>"); self.assertIn("<رابط>", r("شوف http://x.com/a?b=1"))
        self.assertEqual(r("What is CPM and how do I lower it?"), "What is CPM and how do I lower it?"); self.assertNotIn("EAAB", r("tok EAABwzLixnjYBO0123456789abcdefXYZ"))



    def test_11_account_not_ready_chats_but_cannot_launch_or_pause_yet(self):
        for text in ("ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد AbCdEf123456", "طفّي حملة زوز"):
            d, q = self.go(text, launch=False); self.finish(q); self.assertEqual((d.created, d.jobs), ([], []), text); (r,) = d.replies
            self.assertEqual((r["body"], r["st"]), (wa.TRIAL_NO_LAUNCH, "done")); self.assertIn("تلقائياً", r["body"])

    def test_12_trial_ai_uses_service_tenant_ctx_only_for_llm_assist(self):
        d, q = self.go("شنو الفرق بين CPM وCPC؟", launch=False); self.finish(q); (job,) = d.jobs
        self.assertEqual((job["op"], job["platform"], job["ctx"]), ("llm.assist", "llm", "ctx-abc")); self.assertTrue(any(s.startswith("SELECT tenant_id FROM core.tenants WHERE slug") and v["slug"] == "mohm" for s, v in d.sqls))
        ctxq = [s for s, v in d.sqls if s.startswith("SELECT (SELECT ctx")]; self.assertTrue(ctxq and TID in ctxq[0])                       # سياق الزبون الخدمي (مو tenant العميل)
        self.assertEqual(d.replies[0]["body"], "CPM يعني سعر ألف ظهور.")
        d2, q2 = self.go("شنو CPM؟", launch=True); self.finish(q2); self.assertFalse(any(s.startswith("SELECT tenant_id FROM core.tenants WHERE slug") for s, v in d2.sqls))   # المشترك: سياقه هو

    def test_13_service_tenant_missing_falls_back_honestly(self):
        orig = wa.ASSIST_SERVICE_SLUG; wa.ASSIST_SERVICE_SLUG = "nobody"
        try: d, q = self.go("هلا", launch=False); self.finish(q)
        finally: wa.ASSIST_SERVICE_SLUG = orig
        self.assertEqual(d.jobs, []); self.assertIn("مو متاح حالياً", d.replies[0]["body"])

    def test_14_chat_disabled_message_for_expired_or_off(self):
        d, q = self.go("هلا", enabled=False); self.assertEqual(q, []); self.assertIn("غير مفعّلة", d.replies[0]["body"]); self.assertEqual(d.replies[0]["st"], "failed")


class SG(unittest.TestCase):
    class D:
        def __init__(self, claim="", fail=False, fail_mark=False): self.claim = claim; self.fail = fail; self.fail_mark = fail_mark; self.sql = []
        def psql(self, sql, v=None):
            self.sql.append((sql, v or {}))
            if sql == wa.SIGNUP_CLAIM_SQL: return self.claim
            if sql == wa.PROVISION_SQL and self.fail: raise RuntimeError("boom " + "x" * 400)
            if sql == wa.SIGNUP_FAIL_SQL and self.fail_mark: raise RuntimeError("db gone")
            return ""

    def test_01_nothing_pending(self):
        d = self.D(); self.assertFalse(wa.process_signup(d, lambda m: None)); self.assertEqual([s for s, _ in d.sql], [wa.SIGNUP_SWEEP_SQL, wa.SIGNUP_CLAIM_SQL])

    def test_02_provisions_claimed_request(self):
        rid = "11111111-2222-3333-4444-555555555555"; d = self.D(json.dumps({"req_id": rid})); out = []; self.assertTrue(wa.process_signup(d, out.append))
        self.assertEqual([(s == wa.PROVISION_SQL, v) for s, v in d.sql if s == wa.PROVISION_SQL], [(True, {"rid": rid})]); self.assertTrue(any("provisioned" in o for o in out))

    def test_03_bad_claim_or_id_never_provisions(self):
        for claim in ("not json", json.dumps({"req_id": "x; DROP"}), json.dumps({})):
            d = self.D(claim); self.assertTrue(wa.process_signup(d, lambda m: None)); self.assertNotIn(wa.PROVISION_SQL, [s for s, _ in d.sql], claim)

    def test_04_failure_marks_request_failed_without_secrets_and_survives_mark_failure(self):
        rid = "11111111-2222-3333-4444-555555555555"; d = self.D(json.dumps({"req_id": rid}), fail=True); out = []; self.assertTrue(wa.process_signup(d, out.append))
        (v,) = [v for s, v in d.sql if s == wa.SIGNUP_FAIL_SQL]; self.assertEqual(v["rid"], rid); self.assertLessEqual(len(v["msg"]), 200)
        d = self.D(json.dumps({"req_id": rid}), fail=True, fail_mark=True); self.assertTrue(wa.process_signup(d, lambda m: None))

    def test_05_provision_sql_is_closed_by_construction(self):
        self.assertIn("allowed_countries", wa.PROVISION_SQL); self.assertIn('"KM"', wa.PROVISION_SQL); self.assertIn('"IQ"', wa.PROVISION_SQL)      # v103
        self.assertIn("r.fb_id", wa.PROVISION_SQL)      # v100: دخول فيسبوك الجديد ينقل fb_id للمستخدم
        s = wa.PROVISION_SQL; self.assertIn("BEGIN;", s); self.assertTrue(s.rstrip().endswith("COMMIT;")); self.assertNotIn("web_launch", s); self.assertIn('"telegram\": false', s.replace('\\"', '"')) if False else None
        self.assertIn("1 / (SELECT count(*)", s); self.assertIn("'standard'", s); self.assertNotIn("interval '3 days'", s); self.assertIn("interval '365 days'", s); self.assertIn("'active', NULL, r.phone, true", s); self.assertNotIn("password", s.lower())


class TN(unittest.TestCase):
    """تنبيهات الحارس بالموقع (v29a): منطق نقي + حلقة العامل بـ deps مزيّفة."""
    T1 = "b0000000-0000-0000-0000-000000000001"; T2 = "b0000000-0000-0000-0000-000000000002"

    def row(self, cid, state, level, tid=None, sent=0, stop_sent=False, name="عبايه"):
        return {"tenant_id": tid or self.T1, "cid": cid, "name": name, "state": state, "level": level, "stop": 0.5, "alerts": [0.3, 0.4], "stop_sent": stop_sent, "level_sent": sent}

    def test_events_kinds_and_filters(self):
        rows = [self.row("1883150590245057", "stopped", 0.5), self.row("1828537175327", "watching", 0.4), self.row("1111111", "watching", 0.4, sent=0.4), self.row("2222222", "stopped", 0.5, stop_sent=True),
                self.row("3333333", "watching", 0), self.row("4444444", "off", 0.5), {"tenant_id": "bad", "cid": "5555555", "state": "stopped"}, self.row("abc", "stopped", 0.5), self.row("6666666", "watching", 0.3, tid=self.T2), "x"]
        ev = wa.notify_events(rows); self.assertEqual({t: sorted((e["kind"], e["cid"]) for e in v) for t, v in ev.items()}, {self.T1: [("alert", "1828537175327"), ("stop", "1883150590245057")], self.T2: [("alert", "6666666")]})
        self.assertEqual(wa.notify_events("nope"), {}); self.assertEqual(wa.notify_events([{"tenant_id": self.T1, "cid": "1234567", "state": "watching", "level": "x"}]), {})

    def test_text_is_honest_short_and_escaped_free(self):
        t = wa.notify_text(wa.notify_events([self.row("1883150590245057", "stopped", 0.5, name="عبايه 2353"), self.row("1828537175327", "watching", 0.4)])[self.T1])
        self.assertIn("الحارس أوقف حملة «عبايه 2353» تلقائياً", t); self.assertIn("0.5$", t); self.assertIn("…245057", t); self.assertIn("حد التنبيه 0.4$", t); self.assertIn("ما أشغّلها ثانية تلقائياً", t); self.assertNotIn("1883150590245057", t)
        self.assertTrue(t.index("أوقف") < t.index("حد التنبيه"))                                                                    # الإيقاف أول
        many = wa.notify_text(wa.notify_events([self.row("%d" % (1000000 + i), "stopped", 0.5) for i in range(30)])[self.T1]); self.assertLessEqual(len(many), 2800); self.assertIn("و22 حملة ثانية", many)

    def test_process_notify_sends_once_per_tenant_with_marks_and_survives_failures(self):
        calls = []
        class D:
            def __init__(s, rows, fail=None): s.rows = rows; s.fail = fail
            def psql(s, sql, v=None):
                calls.append((sql, v or {}))
                if sql == wa.NOTIFY_SQL: return json.dumps(s.rows) if not isinstance(s.rows, Exception) else (_ for _ in ()).throw(s.rows)
                if sql == wa.NOTIFY_SEND_SQL and s.fail == self.T1 and v["t"] == self.T1: raise RuntimeError("db boom")
                return ""
        rows = [self.row("1883150590245057", "stopped", 0.5), self.row("1828537175327", "watching", 0.4), self.row("6666666", "watching", 0.3, tid=self.T2)]
        logs = []; self.assertTrue(wa.process_notify(D(rows), logs.append))
        self.assertEqual(calls[0][0], wa.NOTIFY_RESET_SQL); sends = [c for c in calls if c[0] == wa.NOTIFY_SEND_SQL]; self.assertEqual([c[1]["t"] for c in sends], [self.T1, self.T2])
        v = sends[0][1]; self.assertEqual(json.loads(v["payload"]), {"kind": "stop", "campaigns": ["1883150590245057", "1828537175327"]}); self.assertEqual(json.loads(v["marks"]), [{"cid": "1883150590245057", "stop": True, "level": 0}, {"cid": "1828537175327", "stop": False, "level": 0.4}])
        self.assertEqual(json.loads(sends[1][1]["payload"])["kind"], "alert")
        calls.clear(); logs.clear(); self.assertTrue(wa.process_notify(D(rows, fail=self.T1), logs.append)); self.assertTrue(any("notify send failed" in l and "boom" in l for l in logs)); self.assertEqual([c[1]["t"] for c in calls if c[0] == wa.NOTIFY_SEND_SQL], [self.T1, self.T2])   # فشل عميل ما يمنع الثاني
        calls.clear(); logs.clear(); self.assertFalse(wa.process_notify(D(RuntimeError("down")), logs.append)); self.assertTrue(any("notify read failed" in l for l in logs)); self.assertFalse([c for c in calls if c[0] == wa.NOTIFY_SEND_SQL])
        calls.clear(); self.assertFalse(wa.process_notify(D([]), lambda m: None)); self.assertFalse([c for c in calls if c[0] == wa.NOTIFY_SEND_SQL])

    def test_notify_is_read_only_no_broker_and_no_write_ops(self):
        class D:
            def psql(s, sql, v=None): return "[]"
            def broker(s, job): raise AssertionError("notifier must never call the Broker")
        self.assertFalse(wa.process_notify(D(), lambda m: None))
        for q in (wa.NOTIFY_SQL, wa.NOTIFY_RESET_SQL, wa.NOTIFY_SEND_SQL): self.assertNotRegex(q, r"(?i)core\.campaigns\s+SET|DELETE FROM core|api\.rule_update|set_campaign_status")      # ما يعدّل الحارس ولا حملة
        self.assertIn("a.status = 'done'", wa.NOTIFY_SQL); self.assertIn("web.chat_enabled", wa.NOTIFY_SEND_SQL)


class TR(unittest.TestCase):
    """قراءة حملات الحساب (v31a): تحويل رد تيك توك، حالات الحملة، حلقة العامل بـ deps مزيّفة. قراءة فقط."""
    TID = "c0000000-0000-0000-0000-000000000001"; RID = "d0000000-0000-0000-0000-000000000001"

    def mk(self, camps_pages, report=None, report_fail=False, camp_err=None):
        calls = []
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                calls.append((job["op"], job["params"]))
                if job["op"] == "tiktok.read_campaigns":
                    if camp_err: return {"ok": False, "error": {"message": camp_err}}
                    pg = job["params"]["page"]; return {"ok": True, "data": {"data": {"list": camps_pages[pg - 1], "page_info": {"total_page": len(camps_pages)}}}}
                if report_fail and len(job["params"]["metrics"]) > 1: return {"ok": False, "error": {"message": "bad metric"}}
                if report is None: return {"ok": False, "error": {"message": "x"}}
                return {"ok": True, "data": {"data": {"list": [{"dimensions": {"campaign_id": k}, "metrics": m} for k, m in report.items()]}}}
        return D(), calls

    def test_status_table(self):
        T = wa.tt_status
        self.assertEqual(T("ENABLE", "CAMPAIGN_STATUS_DELIVERY_OK")[0], "on"); self.assertEqual(T("DISABLE", "CAMPAIGN_STATUS_DISABLE")[0], "off"); self.assertEqual(T("ENABLE", "CAMPAIGN_STATUS_BUDGET_EXCEED")[0], "warn")
        self.assertEqual(T("ENABLE", "CAMPAIGN_STATUS_TIME_DONE")[0], "done"); self.assertEqual(T("ENABLE", "CAMPAIGN_STATUS_NOT_START")[0], "wait"); self.assertEqual(T("DISABLE", "CAMPAIGN_STATUS_DELETE")[0], "gone")
        self.assertEqual(T("ENABLE", "CAMPAIGN_STATUS_AUDIT_DENY")[0], "warn"); self.assertEqual(T("ENABLE", "")[0], "on"); self.assertEqual(T("", "")[0], "wait")

    def test_iso_time_formats_and_read_campaigns_modified(self):
        self.assertEqual(wa.iso_time("2026-12-13 08:30:05"), "2026-12-13T08:30:05Z"); self.assertEqual(wa.iso_time("2026-12-13T08:30:05Z"), "2026-12-13T08:30:05Z")
        self.assertEqual(wa.iso_time(1765614605), "2025-12-13T08:30:05Z"); self.assertIsNone(wa.iso_time("")); self.assertIsNone(wa.iso_time("yesterday")); self.assertIsNone(wa.iso_time(None)); self.assertIsNone(wa.iso_time(True))
        camp = {"campaign_id": "1000001", "campaign_name": "A", "operation_status": "DISABLE", "secondary_status": "CAMPAIGN_STATUS_DISABLE", "modify_time": "2026-12-10 01:02:03"}
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                if job["op"] == "tiktok.read_campaigns": return {"ok": True, "data": {"data": {"list": [camp, {**camp, "campaign_id": "1000002", "modify_time": None}], "page_info": {"total_page": 1}}}}
                return {"ok": True, "data": {"data": {"list": []}}}
        r = wa.read_campaigns(D(), "c", "7593807340588253185", "USD"); self.assertEqual([x["modified"] for x in r["items"]], ["2026-12-10T01:02:03Z", None])

    def test_read_campaigns_today_spend_uses_baghdad_date_and_failure_keeps_rest(self):
        import datetime
        camp = {"campaign_id": "1000001", "campaign_name": "A", "operation_status": "ENABLE", "secondary_status": "CAMPAIGN_STATUS_DELIVERY_OK", "objective_type": "LEAD_GENERATION"}
        calls = []
        class D:
            fail_today = False
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                calls.append((job["op"], dict(job["params"])))
                if job["op"] == "tiktok.read_campaigns": return {"ok": True, "data": {"data": {"list": [camp], "page_info": {"total_page": 1}}}}
                if "query_lifetime" not in job["params"]:
                    if s.fail_today: return {"ok": False, "error": {"message": "x"}}
                    return {"ok": True, "data": {"data": {"list": [{"dimensions": {"campaign_id": "1000001"}, "metrics": {"spend": "20000"}}]}}}
                return {"ok": True, "data": {"data": {"list": [{"dimensions": {"campaign_id": "1000001"}, "metrics": {"spend": "40000", "impressions": "900", "clicks": "20", "result": "10"}}]}}}
        now = datetime.datetime(2026, 12, 3, 22, 30, tzinfo=datetime.timezone.utc)        # 01:30 ببغداد = اليوم التالي
        d = D(); r = wa.read_campaigns(d, "c", "7593807340588253185", "IQD", now=now, today=True); it = r["items"][0]
        self.assertEqual((it["spend"], it["spend_today"]), (40000.0, 20000.0)); tcall = [p for o, p in calls if o == "tiktok.read_report" and "query_lifetime" not in p][0]
        self.assertEqual((tcall["start_date"], tcall["end_date"], tcall["metrics"]), ("2026-12-04", "2026-12-04", ["spend"]))               # تاريخ بغداد مو UTC
        calls.clear(); d.fail_today = True; r = wa.read_campaigns(d, "c", "7593807340588253185", "IQD", now=now, today=True); self.assertEqual((r["items"][0]["spend"], r["items"][0]["spend_today"]), (40000.0, None))   # فشل اليوم ما يكسر الباقي
        calls.clear(); wa.read_campaigns(d, "c", "7593807340588253185", "IQD", now=now); self.assertEqual([1 for o, p in calls if o == "tiktok.read_report" and "query_lifetime" not in p], [])    # بدون today: ما نضيف نداء

    def test_read_campaigns_whatsapp_messages_come_from_conversion_when_result_is_zero(self):
        mk = lambda i, obj: {"campaign_id": str(i), "campaign_name": "c%d" % i, "operation_status": "ENABLE", "secondary_status": "CAMPAIGN_STATUS_DELIVERY_OK", "objective_type": obj}
        seen = []
        class D:
            reject_conv = False
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                if job["op"] == "tiktok.read_campaigns": return {"ok": True, "data": {"data": {"list": [mk(1000001, "LEAD_GENERATION"), mk(1000002, "TRAFFIC")], "page_info": {"total_page": 1}}}}
                seen.append(list(job["params"]["metrics"]))
                if "conversion" in job["params"]["metrics"] and s.reject_conv: return {"ok": False, "error": {"message": "bad metric"}}
                row = lambda c, m: {"dimensions": {"campaign_id": c}, "metrics": {k: v for k, v in m.items() if k in job["params"]["metrics"]}}
                return {"ok": True, "data": {"data": {"list": [row("1000001", {"spend": "25000", "result": "0", "conversion": "166"}), row("1000002", {"spend": "9000", "result": "0", "conversion": "5"})]}}}
        d = D(); r = wa.read_campaigns(d, "c", "7593807340588253185", "IQD"); a, b = r["items"][0], r["items"][1]
        self.assertEqual((a["id"], a["results"], a["results_kind"], round(a["cpr"])), ("1000001", 166.0, "messages", 151))              # رسائل واتساب من conversion
        self.assertEqual((b["results"], b["results_kind"]), (0.0, "results"))                                                           # غير LEAD_GENERATION يبقى result (لا نخمّن)
        d.reject_conv = True; seen.clear(); r = wa.read_campaigns(d, "c", "7593807340588253185", "IQD"); self.assertTrue(r["metrics"]); self.assertEqual(seen[-1], ["spend", "impressions", "clicks", "result"])   # رفض المقياس ← تراجع بدون كسر
        self.assertEqual(r["items"][0]["results_kind"], "results")

    def test_read_campaigns_counts_order_and_honest_missing_numbers(self):
        c = lambda i, n, op, sec="CAMPAIGN_STATUS_DELIVERY_OK": {"campaign_id": str(i), "campaign_name": n, "operation_status": op, "secondary_status": sec, "objective_type": "LEAD_GENERATION"}
        pages = [[c(1000001, "A", "ENABLE"), c(1000002, "B", "DISABLE", "CAMPAIGN_STATUS_DISABLE"), c(1000003, "C", "ENABLE"), c(1000004, "محذوفة", "DISABLE", "CAMPAIGN_STATUS_DELETE"), {"campaign_id": "bad", "campaign_name": "x"}]]
        d, calls = self.mk(pages, {"1000001": {"spend": "5000", "impressions": "900", "clicks": "20", "result": "10"}, "1000002": {"spend": "300", "result": "0"}})
        r = wa.read_campaigns(d, "ctx", "7593807340588253185", "IQD")
        self.assertEqual((r["total"], r["on"], r["off"], r["other"], r["metrics"], r["currency"]), (3, 2, 1, 0, True, "IQD"))
        self.assertEqual([x["id"] for x in r["items"]], ["1000001", "1000003", "1000002"])                                   # الشغّالة أول (الأعلى صرفاً أول)
        a, c3, b = r["items"]; self.assertEqual((a["spend"], a["results"], a["cpr"]), (5000.0, 10.0, 500.0)); self.assertEqual((c3["spend"], c3["results"], c3["cpr"]), (None, None, None)); self.assertIsNone(b["cpr"])      # ما في رقم = None (ما نخترع)
        self.assertEqual([op for op, _ in calls], ["tiktok.read_campaigns", "tiktok.read_report"]); self.assertEqual(calls[1][1]["data_level"], "AUCTION_CAMPAIGN"); self.assertEqual(calls[1][1]["query_lifetime"], "true")

    def test_pagination_and_report_fallback_and_total_failure(self):
        pg = [[{"campaign_id": str(2000000 + i), "campaign_name": "n", "operation_status": "ENABLE"} for i in range(100)], [{"campaign_id": "2000100", "campaign_name": "m", "operation_status": "ENABLE"}]]
        d, calls = self.mk(pg, {"2000000": {"spend": "1"}}, report_fail=True); r = wa.read_campaigns(d, "c", "7593807340588253185", "USD")
        self.assertEqual((r["total"], r["metrics"]), (101, True)); self.assertEqual(len([1 for op, _ in calls if op == "tiktok.read_campaigns"]), 2); self.assertEqual([p["metrics"] for op, p in calls if op == "tiktok.read_report"], [["spend", "impressions", "clicks", "result", "conversion"], ["spend", "impressions", "clicks", "result"], ["spend"]])
        self.assertEqual((len(r["items"]), r["truncated"]), (100, True))
        d, _ = self.mk([[{"campaign_id": "3000000", "campaign_name": "n", "operation_status": "ENABLE"}]], None); r = wa.read_campaigns(d, "c", "7593807340588253185", "USD"); self.assertEqual((r["total"], r["metrics"], r["items"][0]["spend"]), (1, False, None))
        d, _ = self.mk([], camp_err="Access token expired"); 
        with self.assertRaises(RuntimeError) as e: wa.read_campaigns(d, "c", "7593807340588253185", "USD")
        self.assertIn("Access token expired", str(e.exception))
        d, _ = self.mk([[]]); r = wa.read_campaigns(d, "c", "7593807340588253185", "USD"); self.assertEqual((r["total"], r["items"]), (0, []))                       # ما في حملات

    def run_loop(self, claim, ctx="ctx-1|false", broker=None, psql_extra=None):
        log = []; sqls = []
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, v or {}))
                if sql == wa.READ_CLAIM_SQL: return claim
                if sql.startswith("SELECT (SELECT ctx"): return ctx
                if psql_extra and sql in psql_extra: return psql_extra[sql]
                return ""
            def broker(s, job): return broker(job) if broker else {"ok": True, "data": {"data": {"list": []}}}
        busy = wa.process_reads(D(), log.append); return busy, sqls, log

    def test_process_reads_success_notready_timeout_and_garbage(self):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "campaigns", "key": "7593807340588253185", "currency": "IQD"})
        busy, sq, log = self.run_loop(claim); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertTrue(busy); self.assertEqual((fin["st"], json.loads(fin["res"])["total"]), ("done", 0)); self.assertEqual(fin["rid"], self.RID)
        busy, sq, _ = self.run_loop(claim, ctx=""); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual(fin["st"], "failed"); self.assertIn("مو جاهز", fin["msg"]); self.assertEqual(fin["res"], "")        # ما جاهز: رسالة صادقة
        def to(job): raise subprocess.TimeoutExpired("x", 1)
        busy, sq, _ = self.run_loop(claim, broker=to); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual(fin["st"], "failed"); self.assertIn("مهلة", fin["msg"])
        busy, sq, _ = self.run_loop(claim, broker=lambda j: {"ok": False, "error": {"message": "Permission denied sk-ant-abcdefghijk"}}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertIn("Permission denied", fin["msg"])
        self.assertFalse(self.run_loop("")[0]); busy, sq, log = self.run_loop("not json"); self.assertTrue(busy); self.assertFalse([1 for q, _ in sq if q == wa.READ_FINISH_SQL])
        bad = json.dumps({"read_id": "x", "tenant_id": self.TID, "kind": "campaigns", "key": "1"}); busy, sq, log = self.run_loop(bad); self.assertFalse([1 for q, _ in sq if q == wa.READ_FINISH_SQL])
        iv = json.dumps({"read_id": self.RID, "tenant_id": self.TID, "kind": "interests", "key": "عبايات"}); busy, sq, _ = self.run_loop(iv); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")

    def test_balance_read_shapes_missing_number_and_read_only(self):
        claim = lambda k="7593807340588253185": json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "balance", "key": k})
        seen = []
        def mk(body):
            def b(job): seen.append((job["op"], dict(job["params"]))); return {"ok": True, "data": {"data": body}}
            return b
        for body, exp in (({"list": [{"advertiser_id": "7593807340588253185", "balance": 1234567.5, "currency": "IQD", "status": "STATUS_ENABLE"}]}, (1234567.5, "IQD")),
                          ({"advertiser_id": "1", "balance": "12.5", "currency": "usd"}, (12.5, "USD")), ({"list": [{"advertiser_id": "1", "status": "STATUS_ENABLE"}]}, (None, "")), ({"list": []}, (None, ""))):
            busy, sq, _ = self.run_loop(claim(), broker=mk(body)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; r = json.loads(fin["res"]); self.assertEqual(fin["st"], "done"); self.assertEqual((r["balance"], r["currency"]), exp, body)
        self.assertTrue(all(op == "tiktok.read_advertiser" and prm == {} for op, prm in seen)); self.assertEqual(wa.ALLOWED_OPS["tiktok.read_advertiser"], "tiktok")
        busy, sq, _ = self.run_loop(claim(), broker=lambda j: {"ok": False, "error": {"message": "no permission"}}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual(fin["st"], "failed"); self.assertIn("no permission", fin["msg"])
        busy, sq, _ = self.run_loop(claim("abc"), broker=mk({})); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")     # مفتاح غير رقمي: ما يُنفَّذ

    def test_meta_balance_read_usd_only_minor_units_and_status(self):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "balance", "key": "act_1419858500253406"})
        seen = []
        def mk(body):
            def b(job): seen.append((job["platform"], job["op"], dict(job["params"]))); return {"ok": True, "data": body}
            return b
        for body, exp in (({"id": "act_1", "currency": "USD", "account_status": 1, "balance": "1250", "amount_spent": "30000"}, (12.5, 300.0, "USD", "نشط")),
                          ({"currency": "USD", "account_status": 3, "balance": "0", "amount_spent": "5"}, (0.0, 0.05, "USD", "غير مسدّد (مشكلة دفع)")),
                          ({"currency": "IQD", "account_status": 1, "balance": "1500000", "amount_spent": "9000000"}, (None, None, "IQD", "نشط")),       # وحدة الدينار غير مؤكدة: ما نعرض رقم
                          ({"currency": "USD", "account_status": 42}, (None, None, "USD", "حالة 42"))):
            busy, sq, _ = self.run_loop(claim, broker=mk(body)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; r = json.loads(fin["res"])
            self.assertEqual((fin["st"], r["kind"], r["due"], r["spent"], r["currency"], r["status"]), ("done", "meta", *exp), body)
        self.assertTrue(all(pl == "meta" and op == "meta.read_account" and "balance" in prm["fields"] for pl, op, prm in seen)); self.assertEqual(wa.ALLOWED_OPS["meta.read_account"], "meta")
        busy, sq, _ = self.run_loop(claim, broker=lambda j: {"ok": False, "error": {"message": "(#200) no permission"}}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual(fin["st"], "failed"); self.assertIn("no permission", fin["msg"])
        busy, sq, _ = self.run_loop(json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "balance", "key": "act_12"}), broker=mk({})); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")

    def test_bc_balance_read_uses_fund_settings_bc_id_and_never_guesses(self):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "bcbalance", "key": "bc"}); seen = []
        def mk(body):
            def b(job): seen.append((job["platform"], job["op"], job["acct"], dict(job["params"]))); return {"ok": True, "data": {"data": body}}
            return b
        for body, exp in (({"bc_id": "7001234567", "currency": "USD", "valid_account_balance": 4321.5, "account_balance": 5000, "frozen_balance": 100}, (4321.5, 100.0, "USD")),
                          ({"currency": "usd", "account_balance": "50.25"}, (50.25, None, "USD")), ({"currency": "USD"}, (None, None, "USD")), ({}, (None, None, ""))):
            busy, sq, _ = self.run_loop(claim, broker=mk(body), psql_extra={wa.BC_SQL: "7001234567|7593807340588253185"}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; r = json.loads(fin["res"])
            self.assertEqual((fin["st"], r["kind"], r["balance"], r["frozen"], r["currency"]), ("done", "bc", *exp), body)
        self.assertTrue(all(p == ("tiktok", "tiktok.read_bc_balance", "7593807340588253185", {"bc_id": "7001234567"}) for p in seen)); self.assertEqual(wa.ALLOWED_OPS["tiktok.read_bc_balance"], "tiktok")
        seen.clear()
        for out in ("|7593807340588253185", "7001234567|", "abc|1", ""):
            busy, sq, _ = self.run_loop(claim, broker=mk({"currency": "USD"}), psql_extra={wa.BC_SQL: out}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual(fin["st"], "failed", out)
        self.assertEqual(seen, [])                                                                                                                       # بدون bc_id/حساب: ما ننده Broker
        busy, sq, _ = self.run_loop(json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "bcbalance", "key": "x"}), broker=mk({}), psql_extra={wa.BC_SQL: "7001234567|1234567"}); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")

    def test_menu_balances_three_fields_bc_or_sum_usd_only_and_honest_gaps(self):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "menubal", "key": "all"}); calls = []
        TT1, TT2, FB1, FB2 = "7593807340588253185", "7593807340588253186", "act_1419858500253406", "act_1143673748321865"
        accts = "\n".join(["tiktok|%s|IQD" % TT1, "tiktok|%s|USD" % TT2, "meta|%s|USD" % FB1, "meta|%s|USD" % FB2, "snapchat|aaaaaaaa-1111|USD", "tiktok|abc|USD", "meta|act_1|USD"])
        def broker(bc=True, fb_fail=False):
            def b(job):
                calls.append((job["op"], job["acct"]))
                if job["op"] == "tiktok.read_bc_balance": return {"ok": True, "data": {"data": {"currency": "IQD", "valid_account_balance": 19469}}}
                if job["op"] == "tiktok.read_advertiser": return {"ok": True, "data": {"data": {"list": [{"advertiser_id": job["acct"], "balance": 100 if job["acct"] == TT1 else 2.5, "currency": "IQD" if job["acct"] == TT1 else "USD"}]}}}
                if job["op"] == "meta.read_account":
                    if fb_fail: return {"ok": False, "error": {"message": "(#200) nope"}}
                    return {"ok": True, "data": {"currency": "USD", "account_status": 3 if job["acct"] == FB2 else 1, "balance": "1250", "amount_spent": "5000"}}
            return b
        def run(bc_sql, **k):
            busy, sq, _ = self.run_loop(claim, broker=broker(**k), psql_extra={wa.MENU_ACCTS_SQL: accts, wa.BC_SQL: bc_sql}); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; return fin, json.loads(fin["res"] or "{}")
        fin, r = run("7001234567|%s" % TT1)                                                                                                            # عنده BC
        self.assertEqual(fin["st"], "done"); self.assertEqual(r["tiktok"]["text"], "19,469 IQD (رصيد الوكالة)"); self.assertEqual((r["tiktok"]["n"], r["tiktok"]["src"]), (2, "bc"))
        self.assertEqual(r["meta"]["text"], "مستحق 25.00 USD · 1 غير مسدّد"); self.assertEqual(r["meta"]["n"], 2); self.assertEqual(r["snap"]["text"], "1 حساب · الرصيد غير متاح بعد")
        self.assertFalse([c for c in calls if c[0] == "tiktok.read_advertiser"])                                                                         # BC: ما نقرأ الحسابات
        calls.clear(); fin, r = run("|%s" % TT1)                                                                                                         # بلا BC: مجموع الحسابات
        self.assertEqual(r["tiktok"]["text"], "100 IQD · 2.50 USD"); self.assertEqual(r["tiktok"]["src"], "accounts"); self.assertEqual(sorted(c[1] for c in calls if c[0] == "tiktok.read_advertiser"), [TT1, TT2])
        calls.clear(); fin, r = run("7001234567|%s" % TT1, fb_fail=True); self.assertEqual(r["meta"]["text"], "غير متاح")                                   # فشل فيسبوك: غير متاح (ما نخمّن)
        for op, acct in calls: self.assertIn(op, wa.ALLOWED_OPS)
        busy, sq, _ = self.run_loop(claim, broker=broker(), psql_extra={wa.MENU_ACCTS_SQL: "", wa.BC_SQL: "|"}); r = json.loads([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["res"])
        self.assertEqual((r["tiktok"]["text"], r["meta"]["text"], r["snap"]["text"]), ("غير مربوط",) * 3)

    def test_menu_balances_fb_stats_spend_messages_cost_per_period(self):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": "menubal", "key": "all"}); calls = []
        FB1, FB2 = "act_1419858500253406", "act_1143673748321865"
        accts = "\n".join(["meta|%s|USD" % FB1, "meta|%s|IQD" % FB2, "meta|act_5555555|EUR"])
        MSG = "onsite_conversion.messaging_conversation_started_7d"
        def broker(fail_preset=None):
            def b(job):
                calls.append((job["op"], job["acct"], job["params"].get("date_preset"), job["params"].get("level")))
                if job["op"] == "meta.read_account": return {"ok": True, "data": {"currency": "USD", "account_status": 1, "balance": "0", "amount_spent": "0"}}
                if job["op"] == "meta.read_insights":
                    if job["params"]["date_preset"] == fail_preset: return {"ok": False, "error": {"message": "(#100) bad preset"}}
                    t = job["params"]["date_preset"] == "today"
                    if job["acct"] == FB1: return {"ok": True, "data": {"data": [{"spend": "1.50" if t else "10.00", "actions": [{"action_type": "link_click", "value": "9"}, {"action_type": MSG, "value": "3" if t else "20"}]}]}}
                    return {"ok": True, "data": {"data": [{"spend": "1555" if t else "3110", "actions": [{"action_type": MSG, "value": "1" if t else "2"}]}]}}
            return b
        def run(**k):
            busy, sq, _ = self.run_loop(claim, broker=broker(**k), psql_extra={wa.MENU_ACCTS_SQL: accts, wa.BC_SQL: "|"}); return json.loads([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["res"])
        r = run()["fbstats"]
        self.assertEqual(r["today"], {"spend": 2.5, "msgs": 4, "cost": 0.62, "accounts": 2}); self.assertEqual(r["d7"], {"spend": 12.0, "msgs": 22, "cost": 0.55, "accounts": 2})   # دينار ÷1555، عملة EUR تُتجاهل
        ins = [c for c in calls if c[0] == "meta.read_insights"]; self.assertEqual(sorted({c[1] for c in ins}), sorted([FB1, FB2])); self.assertEqual({c[2] for c in ins}, {"today", "last_7d"}); self.assertEqual({c[3] for c in ins}, {"account"})
        for op, *_ in calls: self.assertIn(op, wa.ALLOWED_OPS)
        calls.clear(); r = run(fail_preset="today")["fbstats"]; self.assertIsNone(r["today"]); self.assertEqual(r["d7"]["spend"], 12.0)          # فترة فشلت = غير متاح (مو صفر)
        self.assertTrue(r["errors"])

    def test_only_read_ops_for_reads(self):
        self.assertEqual(wa.ALLOWED_OPS["tiktok.read_campaigns"], "tiktok"); self.assertEqual(wa.ALLOWED_OPS["tiktok.read_report"], "tiktok")
        for q in (wa.READ_CLAIM_SQL, wa.READ_FINISH_SQL, wa.READ_SWEEP_SQL): self.assertNotRegex(q, r"(?i)core\.campaigns|api\.|set_campaign_status")


class TP(unittest.TestCase):
    """صفحات الهبوط (v31a2): قراءة tiktok.read_instant_pages بدون تخمين أسماء."""
    def deps(self, bodies):
        calls = []
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                calls.append((job["op"], dict(job["params"])))
                b = bodies.pop(0)
                if isinstance(b, Exception): raise b
                return b if "ok" in b else {"ok": True, "data": {"data": b}}
        return D(), calls

    def test_names_status_filter_dedupe_and_keys(self):
        d, calls = self.deps([{"list": [{"page_id": "1", "title": "محمد", "status": "PUBLISHED"}, {"page_id": "2", "page_name": " حسن باش ", "status": "ACTIVE"}, {"page_id": "3", "title": "مسودة", "status": "DRAFT"}, {"page_id": "4", "title": "محمد"}, {"page_id": "5"}, "x"]}])
        r = wa.read_pages(d, "ctx", "7593807340588253185"); self.assertEqual((r["pages"], r["total"]), (["محمد", "حسن باش"], 2)); self.assertEqual(r["raw_keys"], ["page_id", "page_name", "status", "title"]); self.assertEqual(calls, [("tiktok.read_instant_pages", {"page": 1, "page_size": 100})])

    def test_retry_without_params_empty_and_failure(self):
        d, calls = self.deps([{"ok": False, "error": {"message": "invalid_params"}}, {"list": [{"title": "صفحتي"}]}]); r = wa.read_pages(d, "c", "7593807340588253185"); self.assertEqual(r["pages"], ["صفحتي"]); self.assertEqual([p for _, p in calls], [{"page": 1, "page_size": 100}, {}])
        d, _ = self.deps([{"list": [{"page_id": "1"}]}]); r = wa.read_pages(d, "c", "7593807340588253185"); self.assertEqual((r["pages"], r["total"], r["raw_keys"]), ([], 0, ["page_id"]))      # ما في اسم: قائمة فاضية مع مفاتيح للتشخيص
        d, _ = self.deps([{"ok": False, "error": {"message": "Permission denied"}}, {"ok": False, "error": {"message": "Permission denied"}}])
        with self.assertRaises(RuntimeError) as e: wa.read_pages(d, "c", "7593807340588253185")
        self.assertIn("Permission denied", str(e.exception))

    def test_process_reads_pages_kind_and_op_whitelist(self):
        claim = json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "pages", "key": "7593807340588253185", "currency": "IQD"}); sq = []
        class D:
            def psql(s, sql, v=None):
                sq.append((sql, v or {}))
                return claim if sql == wa.READ_CLAIM_SQL else "ctx-1|false" if sql.startswith("SELECT (SELECT ctx") else ""
            def broker(s, job): return {"ok": True, "data": {"data": {"list": [{"title": "صفحتي"}]}}} if job["op"] == "tiktok.read_instant_pages" else {"ok": False}
        self.assertTrue(wa.process_reads(D(), lambda m: None)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual((fin["st"], json.loads(fin["res"])["pages"]), ("done", ["صفحتي"]))
        self.assertEqual(wa.ALLOWED_OPS["tiktok.read_instant_pages"], "tiktok")


class TI(unittest.TestCase):
    """بحث اهتمامات تيك توك (v31b) + تسجيل حملة سمارت بالحارس."""
    def deps(self, bodies):
        calls = []
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                calls.append((job["op"], dict(job["params"]), job["acct"])); b = bodies.pop(0)
                if isinstance(b, Exception): raise b
                return b if "ok" in b else {"ok": True, "data": {"data": b}}
        return D(), calls

    def kw(self, by, fail=()):
        """broker مزيّف يرد حسب كلمة البحث (آمن مع الخيوط)."""
        calls = []
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                k = job["params"]["keywords"][0]; calls.append((job["op"], dict(job["params"]), job["acct"]))
                if k in fail: return {"ok": False, "error": {"message": "Permission denied"}}
                return {"ok": True, "data": {"data": {"recommended_keywords": by.get(k, [])}}}
        return D(), calls

    def test_expand_seeds_arabic_product_to_market_seeds(self):
        label, seeds = wa.expand_seeds("كوزمتيك"); self.assertIn("مكياج", label); self.assertEqual(seeds[:3], ["makeup", "lipstick", "mascara"]); self.assertLessEqual(len(seeds), 12)
        self.assertEqual(wa.expand_seeds("عبايات")[0] != "", True) if False else None
        label, seeds = wa.expand_seeds("ملابس"); self.assertTrue(label); self.assertTrue(all(re.fullmatch(r"[a-z &'-]+", x) for x in seeds))                                          # كلمات بحث إنكليزية فقط
        label, seeds = wa.expand_seeds("makeup"); self.assertEqual(seeds[0], "makeup"); self.assertTrue(label)                                                                  # إنكليزي: يبدأ بنفسه
        for w in ("كوزمتك", "كوزماتيك", "ميكاب", "عبايات", "موبايلات"): self.assertTrue(wa.expand_seeds(w)[0], w)                                                              # مرادفات وكتابة مختلفة
        self.assertTrue(wa.expand_seeds("fashionista")[0]); label, seeds = wa.expand_seeds("zzqqxx"); self.assertEqual((label, seeds), ("", ["zzqqxx"]))                                                                   # ما تطابق: الكلمة نفسها
        label, seeds = wa.expand_seeds("شي غريب ما موجود"); self.assertEqual((label, seeds), ("", ["شي غريب ما موجود"]))
        self.assertEqual(wa._norm_ar("كُوزمتِيك"), wa._norm_ar("كوزمتيك")); self.assertEqual(wa._norm_ar("أزياء"), wa._norm_ar("ازياء"))

    def test_read_interests_merges_seeds_filters_dedupes_and_keeps_order(self):
        rk = lambda i, n, st="EFFECTIVE": {"keyword_id": i, "keyword": n, "status": st}
        d, calls = self.kw({"makeup": [rk("101", "Makeup"), rk("102", "Old", "INEFFECTIVE"), rk("x1", "bad"), {"keyword_id": "104"}, "z"], "lipstick": [rk("101", "dup"), rk("201", "Lipstick")], "mascara": [rk("301", "Mascara"), {"keyword_id": "302", "keyword": "NoStatus"}]})
        r = wa.read_interests(d, "ctx", "7593807340588253185", "كوزمتيك"); self.assertEqual([(x["id"], x["name"]) for x in r["items"]][:4], [("101", "Makeup"), ("201", "Lipstick"), ("301", "Mascara"), ("302", "NoStatus")])      # ترتيب الكلمات محفوظ
        self.assertEqual((r["total"], "مكياج" in r["market"]), (4, True)); self.assertEqual(r["seeds"][:3], ["makeup", "lipstick", "mascara"]); self.assertTrue(all(o == "tiktok.recommend_interests" and p["language"] == "en" and p["limit"] == 12 for o, p, _ in calls)); self.assertEqual(len(calls), len(r["seeds"]))
        many = {"makeup": [rk(str(1000 + i), "m%d" % i) for i in range(12)], "lipstick": [rk(str(2000 + i), "l%d" % i) for i in range(12)], "mascara": [rk(str(3000 + i), "s%d" % i) for i in range(12)], "skincare": [rk(str(4000 + i), "k%d" % i) for i in range(12)], "beauty": [rk(str(5000 + i), "b%d" % i) for i in range(12)], "cosmetics": [rk(str(6000 + i), "c%d" % i) for i in range(12)]}
        d, _ = self.kw(many); r = wa.read_interests(d, "c", "7593807340588253185", "مكياج"); self.assertLessEqual(len(r["items"]), 60); self.assertEqual(len({x["id"] for x in r["items"]}), len(r["items"]))

    def test_read_interests_partial_total_and_empty(self):
        d, _ = self.kw({"makeup": [{"keyword_id": "101", "keyword": "Makeup"}]}, fail=("lipstick",)); r = wa.read_interests(d, "c", "7593807340588253185", "كوزمتيك"); self.assertEqual([x["id"] for x in r["items"]], ["101"])        # فشل كلمة ما يوقف الباقي
        d, _ = self.kw({}, fail=("makeup", "lipstick", "mascara", "skincare", "beauty", "cosmetics", "foundation", "eyeshadow", "nails", "perfume", "hair", "salon"))
        seeds = wa.expand_seeds("كوزمتيك")[1]; d, _ = self.kw({}, fail=tuple(seeds))
        with self.assertRaises(RuntimeError) as e: wa.read_interests(d, "c", "7593807340588253185", "كوزمتيك")
        self.assertIn("Permission denied", str(e.exception))
        d, _ = self.kw({}); r = wa.read_interests(d, "c", "7593807340588253185", "xyzzy"); self.assertEqual((r["items"], r["total"]), ([], 0))                                        # ما لقى: قائمة فاضية بدون خطأ

    def test_process_reads_interests_uses_account_from_claim(self):
        claim = json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "interests", "key": "fashion", "acct": "7593807340588253185"}); sq = []; seen = []
        class D:
            def psql(s, sql, v=None):
                sq.append((sql, v or {})); return claim if sql == wa.READ_CLAIM_SQL else "ctx-1|false" if sql.startswith("SELECT (SELECT ctx") else ""
            def broker(s, job): seen.append((job["op"], job["acct"])); return {"ok": True, "data": {"data": {"recommended_keywords": [{"keyword_id": "101", "keyword": "Apparel"}]}}}
        self.assertTrue(wa.process_reads(D(), lambda m: None)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]; self.assertEqual((fin["st"], json.loads(fin["res"])["items"]), ("done", [{"id": "101", "name": "Apparel"}])); self.assertEqual(set(seen), {("tiktok.recommend_interests", "7593807340588253185")})
        noacct = json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "interests", "key": "fashion", "acct": None}); sq.clear(); claim = noacct; wa.process_reads(D(), lambda m: None); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")      # بلا حساب تيك توك: فشل صريح
        self.assertEqual(wa.ALLOWED_OPS["tiktok.recommend_interests"], "tiktok")

    def mk(self, by, fail=()):
        """Broker مزيّف لـmeta.suggest_interests: يرد حسب نص product (نداءين: الكلمة نفسها + كلمات السوق)."""
        calls = []
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                pr = job["params"]["product"]; calls.append((job["op"], dict(job["params"]), job["acct"], job["platform"]))
                if pr in fail: return {"ok": False, "error": {"message": "Meta said no"}}
                return {"ok": True, "data": {"items": by.get(pr, [])}}
        return D(), calls

    def test_read_page_videos_merges_videos_edge_with_video_posts_reels_and_survives_one_failure(self):
        """v81: /videos لحاله يرجّع 0 (الريلز ما تطلع فيه) ← ندمج منشورات الصفحة اللي فيها فيديو/ريل؛ صورة/نص ما ينعرض؛ مكرر ينشال؛ فشل قائمة ما يلغي الثانية."""
        POSTS = {"data": [
            {"id": "109876543210_5550001", "permalink_url": "https://www.facebook.com/reel/5550001/", "message": "ريل <b>اليوم</b>", "created_time": "2026-12-05T10:00:00+0000", "attachments": {"data": [{"media_type": "video", "type": "video_inline"}]}},
            {"id": "109876543210_5550002", "permalink_url": "https://www.facebook.com/109876543210/posts/5550002", "message": "صورة", "created_time": "2026-12-04T10:00:00+0000", "attachments": {"data": [{"media_type": "photo", "type": "photo"}]}},
            {"id": "109876543210_5550003", "permalink_url": "https://www.facebook.com/photo?fbid=5550003", "created_time": "2026-12-03T10:00:00+0000", "attachments": {"data": [{"media_type": "video"}]}},
            {"id": "109876543210_5550004", "permalink_url": "https://www.facebook.com/109876543210/posts/5550004", "created_time": "2026-12-02T10:00:00+0000", "attachments": {"data": [{"media_type": "album", "subattachments": {"data": [{"type": "video_inline"}]}}]}},
            {"id": "109876543210_5550001", "permalink_url": "https://www.facebook.com/reel/5550001/", "attachments": {"data": [{"media_type": "video"}]}},
            {"id": "109876543210_5550005", "permalink_url": "https://evil.com/x", "attachments": {"data": [{"media_type": "video"}]}},
            {"id": "pfbid02abc", "permalink_url": "https://www.facebook.com/x/posts/pfbid02abc", "attachments": {"data": [{"media_type": "video"}]}}, "x", {"id": "109876543210_5550006"}]}
        VIDS = {"data": [{"id": "777777777777", "created_time": "2026-12-06T09:00:00+0000", "description": "فيديو", "permalink_url": "/109876543210/videos/777777777777/"}]}
        def mk(videos, posts, calls):
            class D:
                def psql(s, sql, v=None): return ""
                def broker(s, job):
                    assert job["op"] == "meta.page_media"; calls.append(job["params"]["kind"]); r = videos if job["params"]["kind"] == "videos" else posts
                    if isinstance(r, Exception): raise r
                    return r
            return D()
        c = []; r = wa.read_page_videos(mk({"ok": True, "data": {"data": []}}, {"ok": True, "data": POSTS}, c), "ctx", "act_1419858500253406", "109876543210")      # /videos فاضي (حالة المالك الحية)
        self.assertEqual(c, ["videos", "posts"]); ids = [x["id"] for x in r["items"]]
        self.assertEqual(sorted(ids), ["5550001", "5550004"]); self.assertEqual(r["total"], 2); self.assertEqual(r["items"][0]["id"], "5550001")      # الأحدث أول؛ صورة/photo/غريب/pfbid/مكرر/بلا مرفق مستبعد
        self.assertEqual(r["items"][0]["url"], "https://www.facebook.com/reel/5550001/"); self.assertEqual(r["items"][0]["created"], "2026-12-05")      # العنوان يُرسم بـtextContent بالمتصفح (acct.js)، فما نحتاج نشيل HTML هنا
        c = []; r = wa.read_page_videos(mk({"ok": True, "data": VIDS}, {"ok": True, "data": POSTS}, c), "ctx", "act_1419858500253406", "109876543210"); self.assertEqual([x["id"] for x in r["items"]], ["777777777777", "5550001", "5550004"])
        c = []; r = wa.read_page_videos(mk({"ok": False, "error": {"class": "unknown_op", "message": "operation not in allowlist"}}, {"ok": True, "data": POSTS}, c), "ctx", "act_1419858500253406", "109876543210"); self.assertEqual(r["total"], 2)      # /videos فشل والمنشورات اشتغلت
        c = []; r = wa.read_page_videos(mk({"ok": True, "data": VIDS}, {"ok": False, "error": {"message": "(#10) permission"}}, c), "ctx", "act_1419858500253406", "109876543210"); self.assertEqual([x["id"] for x in r["items"]], ["777777777777"])      # فشل واحد مع وجود نتائج: نعرض النتائج
        with self.assertRaises(RuntimeError) as e: wa.read_page_videos(mk({"ok": True, "data": {"data": []}}, {"ok": False, "error": {"class": "permission_denied", "message": "(#210) A page access token is required"}}, []), "c", "act_1419858500253406", "109876543210")
        self.assertIn("#210", str(e.exception))      # p335: فاضي + خطأ ميتا ← السبب الحقيقي، مو «ماطلع شي»
        with self.assertRaises(RuntimeError) as e: wa.read_page_videos(mk({"ok": False, "error": {"message": "(#10) permission"}}, {"ok": False, "error": {"message": "other"}}, []), "c", "act_1419858500253406", "109876543210")
        self.assertIn("permission", str(e.exception))                                                                                                      # الاثنين فشلوا: نص الأولى
        self.assertEqual(wa.read_page_videos(mk({"ok": True, "data": {"data": []}}, {"ok": True, "data": {"data": []}}, []), "c", "act_1419858500253406", "109876543210")["items"], [])      # فاضي فعلاً بدون خطأ
        self.assertEqual(wa.ALLOWED_OPS["meta.list_page_posts"], "meta"); self.assertEqual(wa.ALLOWED_OPS["meta.page_media"], "meta")

    def test_read_page_videos_parses_graph_list_builds_urls_filters_and_surfaces_errors(self):
        seen = []
        def mkb(resp):
            class D:
                def psql(s, sql, v=None): return ""
                def broker(s, job): seen.append((job["platform"], job["op"], job["acct"], dict(job["params"]))); return resp
            return D()
        data = {"data": [{"id": "111111111111", "description": "ريل <b>جديد</b>\nسطرين", "created_time": "2026-12-01T10:00:00+0000", "permalink_url": "/reel/111111111111/"},
                         {"id": "222222222222", "permalink_url": "https://www.facebook.com/page/videos/222222222222/"}, {"id": "333333333333"},
                         {"id": "bad"}, {"id": "111111111111"}, "x", {"id": "444444444444", "permalink_url": "https://evil.com/x"}], "paging": {}}
        r = wa.read_page_videos(mkb({"ok": True, "data": data}), "ctx", "act_1419858500253406", "109876543210")
        self.assertEqual(seen[0], ("meta", "meta.page_media", "act_1419858500253406", {"oid": "109876543210", "kind": "videos", "fields": "id,description,created_time,permalink_url", "limit": 10}))
        self.assertEqual((seen[1][1], seen[1][3]["oid"], seen[1][3]["kind"], seen[1][3]["fields"]), ("meta.page_media", "109876543210", "posts", "id,permalink_url,message,created_time,attachments")); self.assertEqual(len(seen), 2)
        urls = {x["id"]: x["url"] for x in r["items"]}
        self.assertEqual(urls["111111111111"], "https://www.facebook.com/reel/111111111111/"); self.assertEqual(urls["222222222222"], "https://www.facebook.com/page/videos/222222222222/")
        self.assertEqual(urls["333333333333"], "https://www.facebook.com/109876543210/videos/333333333333/"); self.assertEqual(urls["444444444444"], "https://www.facebook.com/109876543210/videos/444444444444/")   # رابط غريب ← يُستبدل
        self.assertEqual(r["total"], 4); self.assertEqual(r["items"][0]["created"], "2026-12-01"); self.assertNotIn("\n", r["items"][0]["title"])
        self.assertEqual(wa.read_page_videos(mkb({"ok": True, "data": {"data": []}}), "c", "act_1419858500253406", "109876543210")["items"], [])        # صفحة بلا فيديوهات
        with self.assertRaises(RuntimeError) as e: wa.read_page_videos(mkb({"ok": False, "error": {"class": "unknown_op", "message": "operation not in allowlist"}}), "c", "act_1419858500253406", "109876543210")
        self.assertIn("غير مفعّلة", str(e.exception)); self.assertNotIn("allowlist", str(e.exception))      # v81: رسالة مفهومة للعميل بدل النص التقني
        with self.assertRaises(RuntimeError) as e: wa.read_page_videos(mkb({"ok": False, "error": {"message": "(#10) permission"}}), "c", "act_1419858500253406", "109876543210")
        self.assertIn("permission", str(e.exception)); self.assertEqual(wa.ALLOWED_OPS["meta.list_page_videos"], "meta")

    def test_read_meta_interests_two_calls_merge_dedupe_validate_and_partial_failure(self):
        it = lambda i, n, sz=0: {"id": i, "name": n, "size": sz}
        label, seeds = wa.expand_seeds("كوزمتيك"); extra = ", ".join(seeds[:3])
        d, calls = self.mk({"كوزمتيك": [it("6003139266461", "Cosmetics", 5000000), it("bad", "x"), it("6003277229371", "Skin care", 0), "z"], extra: [it("6003139266461", "dup"), it("6003012345678", "Makeup", 900), {"id": "6003555555555", "name": ""}]})
        r = wa.read_meta_interests(d, "ctx", "act_1419858500253406", "كوزمتيك")
        self.assertEqual([(x["id"], x["name"], x["size"]) for x in r["items"]], [("6003139266461", "Cosmetics", 5000000), ("6003277229371", "Skin care", 0), ("6003012345678", "Makeup", 900)]); self.assertEqual(r["total"], 3)
        self.assertEqual([(c[0], c[1], c[2], c[3]) for c in calls], [("meta.suggest_interests", {"product": "كوزمتيك"}, "act_1419858500253406", "meta"), ("meta.suggest_interests", {"product": extra}, "act_1419858500253406", "meta")])
        d, _ = self.mk({"كوزمتيك": [it("6003139266461", "Cosmetics")]}, fail=(extra,)); r = wa.read_meta_interests(d, "c", "act_1419858500253406", "كوزمتيك"); self.assertEqual([x["id"] for x in r["items"]], ["6003139266461"])   # فشل النداء الثاني ما يوقف
        d, _ = self.mk({}, fail=("كوزمتيك", extra))
        with self.assertRaises(RuntimeError) as e: wa.read_meta_interests(d, "c", "act_1419858500253406", "كوزمتيك")
        self.assertIn("Meta said no", str(e.exception))
        d, calls = self.mk({"xyzzy": [it("6003139266461", "A")]}); r = wa.read_meta_interests(d, "c", "act_1419858500253406", "xyzzy"); self.assertEqual(len(calls), 1); self.assertEqual(r["total"], 1)         # كلمة بلا سوق: نداء واحد
        many = [it(str(6000000000000 + i), "n%d" % i) for i in range(80)]; d, _ = self.mk({"xyzzy": many}); self.assertEqual(len(wa.read_meta_interests(d, "c", "act_1419858500253406", "xyzzy")["items"]), 60)

    def test_process_reads_meta_interests_uses_meta_account_from_claim_and_rejects_bad_acct(self):
        sq = []; seen = []; state = {"claim": json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "meta_interests", "key": "tabyeed", "acct": "act_1419858500253406"})}
        class D:
            def psql(s, sql, v=None):
                sq.append((sql, v or {})); return state["claim"] if sql == wa.READ_CLAIM_SQL else "ctx-1|false" if sql.startswith("SELECT (SELECT ctx") else ""
            def broker(s, job): seen.append((job["op"], job["acct"], job["platform"])); return {"ok": True, "data": {"items": [{"id": "6003139266461", "name": "Whitening", "size": 10}]}}
        self.assertTrue(wa.process_reads(D(), lambda m: None)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]
        self.assertEqual((fin["st"], json.loads(fin["res"])["items"]), ("done", [{"id": "6003139266461", "name": "Whitening", "size": 10}])); self.assertEqual(seen[0], ("meta.suggest_interests", "act_1419858500253406", "meta"))
        for bad in ("7593807340588253185", "", None, "act_1;x"):                                                                                    # حساب تيك توك أو ناقص ← ما ننده Broker
            state["claim"] = json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "meta_interests", "key": "tabyeed", "acct": bad}); sq.clear(); seen.clear(); wa.process_reads(D(), lambda m: None)
            self.assertEqual(seen, []); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")
        self.assertEqual(wa.ALLOWED_OPS["meta.suggest_interests"], "meta"); self.assertIn("'meta_interests'", wa.READ_CLAIM_SQL); self.assertIn("IN ('meta_interests','page_videos') THEN 'meta'", wa.READ_CLAIM_SQL); self.assertIn("p.connection_id = a.connection_id", wa.READ_CLAIM_SQL)

    # ---- v79c: بكسلات حساب تيك توك (قراءة فقط) لاختيار بكسل صفحة الهبوط
    def _px(self, pid, name="بكسل", code="CABCDEFGH1234567XYZ9", **k): return {"pixel_id": pid, "pixel_name": name, "pixel_code": code, **k}

    def test_read_pixels_parses_paginates_with_page_size_20_and_filters_junk(self):
        calls = []
        pages_ = {1: {"pixels": [self._px("7687919237667176469", "ON <b>x</b>", events=[{"optimization_event": "ON_WEB_ORDER"}, {"event_type": "SHOPPING"}, {"event_type": "bad event!"}, "z", {"event_name": "BUTTON"}], pixel_setup_mode="MANUAL", activity_status="ACTIVE"),
                              self._px("bad"), self._px("7687919237667176469", "dup"), self._px("7687919237667176470", "كود غلط", code="abc<script>"), "x"] + [self._px("76879192376671765%02d" % i, "p%d" % i) for i in range(15)],
                   "page_info": {"total_page": 2}}, 2: {"pixels": [self._px("7687919237667176999", "الصفحة الثانية")], "page_info": {"total_page": 2}}}
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job):
                calls.append((job["platform"], job["op"], job["acct"], dict(job["params"]))); return {"ok": True, "data": {"data": pages_[job["params"]["page"]]}}
        r = wa.read_pixels(D(), "ctx", "7593807340588253185")
        self.assertEqual([c[3] for c in calls], [{"page": 1, "page_size": 20}, {"page": 2, "page_size": 20}]); self.assertEqual({c[:3] for c in calls}, {("tiktok", "tiktok.read_pixels", "7593807340588253185")})
        it = {x["id"]: x for x in r["items"]}; first = it["7687919237667176469"]
        self.assertEqual((first["name"], first["code"], first["mode"], first["active"]), ("ON <b>x</b>", "CABCDEFGH1234567XYZ9", "MANUAL", "ACTIVE")); self.assertEqual(first["events"], ["ON_WEB_ORDER", "SHOPPING", "BUTTON"])      # أحداث كما رجعت فقط، مفلترة
        self.assertEqual(it["7687919237667176470"]["code"], ""); self.assertIn("7687919237667176999", it); self.assertNotIn("bad", it); self.assertEqual(r["total"], len(r["items"])); self.assertEqual(r["total"], 18)
        self.assertEqual(wa.ALLOWED_OPS["tiktok.read_pixels"], "tiktok")

    def test_read_pixels_marks_events_with_event_id_zero_as_unmade_p356(self):
        evs = [{"event_id": "0", "optimization_event": "LANDING_PAGE_VIEW"}, {"event_id": 0, "event_type": "ON_WEB_ORDER"}, {"event_id": "123", "event_type": "SHOPPING"}, {"event_id": "0", "event_type": "SHOPPING"}, {"event_type": "PAGE_VISIT"}]
        class D:
            def psql(s, sql, v=None): return ""
            def broker(s, job): return {"ok": True, "data": {"data": {"pixels": [self._px("7687919237667176469", events=evs)], "page_info": {"total_page": 1}}}}
        D._px = staticmethod(self._px)
        it = wa.read_pixels(D(), "ctx", "7593807340588253185")["items"][0]
        self.assertEqual(it["unmade"], ["LANDING_PAGE_VIEW", "ON_WEB_ORDER"]); self.assertIn("SHOPPING", it["events"]); self.assertNotIn("PAGE_VISIT", it["unmade"])

    def test_read_pixels_stops_on_short_page_caps_three_pages_and_surfaces_errors(self):
        calls = []
        class D:
            def __init__(s, resp): s.resp = resp
            def psql(s, sql, v=None): return ""
            def broker(s, job): calls.append(job["params"]["page"]); return s.resp(job["params"]["page"])
        full = lambda pg: {"ok": True, "data": {"data": {"pixels": [self._px("7687919237667%06d" % (pg * 100 + i)) for i in range(20)], "page_info": {"total_page": 9}}}}
        r = wa.read_pixels(D(full), "c", "7593807340588253185"); self.assertEqual(calls, [1, 2, 3]); self.assertEqual(r["total"], 60)                       # سقف 3 صفحات حتى لو تيك توك يقول 9
        calls.clear(); r = wa.read_pixels(D(lambda pg: {"ok": True, "data": {"data": {"pixels": []}}}), "c", "7593807340588253185"); self.assertEqual((calls, r["items"]), ([1], []))
        calls.clear(); r = wa.read_pixels(D(lambda pg: {"ok": True, "data": {"data": {"list": [self._px("7687919237667176469")]}}}), "c", "7593807340588253185"); self.assertEqual((calls, r["total"]), ([1], 1))      # data.list بديل
        with self.assertRaises(RuntimeError) as e: wa.read_pixels(D(lambda pg: {"ok": False, "error": {"message": "page_size: number must be most 20"}}), "c", "7593807340588253185")
        self.assertIn("page_size", str(e.exception))

    def test_process_reads_pixels_dispatch_only_for_tiktok_account_key(self):
        sq = []; seen = []; state = {"claim": json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "pixels", "key": "7593807340588253185"})}
        class D:
            def psql(s, sql, v=None):
                sq.append((sql, v or {})); return state["claim"] if sql == wa.READ_CLAIM_SQL else "ctx-1|false" if sql.startswith("SELECT (SELECT ctx") else ""
            def broker(s, job): seen.append((job["op"], job["acct"], job["platform"])); return {"ok": True, "data": {"data": {"pixels": [self._px("7687919237667176469")]}}}
        self.assertTrue(wa.process_reads(D(), lambda m: None)); fin = [v for q, v in sq if q == wa.READ_FINISH_SQL][0]
        self.assertEqual((fin["st"], json.loads(fin["res"])["items"][0]["code"]), ("done", "CABCDEFGH1234567XYZ9")); self.assertEqual(seen[0], ("tiktok.read_pixels", "7593807340588253185", "tiktok"))
        for bad in ("act_1234567", "", "12;x", "abc"):                                                                                              # مفتاح غير رقم حساب تيك توك ← ما ننده Broker
            state["claim"] = json.dumps({"read_id": TR.RID, "tenant_id": TR.TID, "kind": "pixels", "key": bad}); sq.clear(); seen.clear(); wa.process_reads(D(), lambda m: None)
            self.assertEqual(seen, [], bad); self.assertEqual([v for q, v in sq if q == wa.READ_FINISH_SQL][0]["st"], "failed")

    # ---- v54: واتساب (بوابة Whapi + رموز التحقق + التقرير اليومي)
    WTOK = "WHAPI_secret_token_0123456789"

    def wa_env(self, extra=""):
        import tempfile
        d = tempfile.mkdtemp(); p = os.path.join(d, "wa.env"); open(p, "w").write("WHAPI_TOKEN=%s\n%s" % (self.WTOK, extra)); return p

    def fake_open(self, status=200, body=b'{"sent": true}', raise_http=None, calls=None):
        import io, urllib.error
        def uo(req, timeout=20):
            if calls is not None: calls.append((req.full_url, dict(req.header_items()), json.loads(req.data.decode()), timeout))
            if raise_http: raise urllib.error.HTTPError(req.full_url, raise_http[0], "x", {}, io.BytesIO(raise_http[1]))
            class R:
                def __init__(s): s.status = status
                def read(s): return body
                def __enter__(s): return s
                def __exit__(s, *a): return False
            return R()
        return uo

    def test_wa_gateway_phone_format_config_and_request_shape(self):
        from actions import wa_gateway as g
        self.assertEqual((g.intl("07811317191"), g.intl("٠٧٧٠١٢٣٤٥٦٧"), g.intl("+9647811317191"), g.intl("12345"), g.intl("07201234567"), g.intl(None)), ("9647811317191", None, None, None, None, None))
        p = self.wa_env(); self.assertTrue(g.configured(p)); self.assertFalse(g.configured(p + ".none"))
        calls = []; self.assertTrue(g.send_text("07701234567", "مرحبا", path=p, urlopen=self.fake_open(calls=calls)))
        (url, hdr, body, to), = calls; self.assertEqual(url, "https://gate.whapi.cloud/messages/text"); self.assertEqual(hdr["Authorization"], "Bearer " + self.WTOK); self.assertEqual(body, {"to": "9647701234567", "body": "مرحبا"}); self.assertEqual(to, 20)
        for bad in (("07701234567", ""), ("07701234567", "x" * 3501), ("0770", "hi")):
            with self.assertRaises(g.WaError): g.send_text(bad[0], bad[1], path=p, urlopen=self.fake_open())
        with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p + ".none", urlopen=self.fake_open()); self.assertIn("install-wa", str(e.exception))
        p2 = self.wa_env("WHAPI_BASE=http://evil.example\n")
        with self.assertRaises(g.WaError): g.send_text("07701234567", "hi", path=p2, urlopen=self.fake_open())                  # القاعدة https فقط

    def test_wa_gateway_errors_never_leak_token_and_failures_are_not_success(self):
        from actions import wa_gateway as g
        p = self.wa_env()
        for kw in ({"raise_http": (401, json.dumps({"error": {"message": "bad token " + self.WTOK}}).encode())}, {"raise_http": (500, b"<html>")}, {"status": 200, "body": b'{"error": {"message": "no ' + self.WTOK.encode() + b'"}}'}, {"status": 200, "body": b'{"sent": false}'}, {"status": 202, "body": b"{}"}):
            with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=self.fake_open(**kw))
            self.assertNotIn(self.WTOK, str(e.exception), kw)
        def boom(req, timeout=20): raise OSError("net down " + self.WTOK)
        with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=boom)
        self.assertNotIn(self.WTOK, str(e.exception)); self.assertIn("OSError", str(e.exception))

    WKEY = "WAHAkey_secret-0123456789"

    def waha_env(self, base="https://waha-x.up.railway.app", extra="WA_PROVIDER=waha\n", sess="WAHA_SESSION=work\n"):
        import tempfile
        d = tempfile.mkdtemp(); p = os.path.join(d, "wa.env"); open(p, "w").write("%sWAHA_BASE=%s\nWAHA_API_KEY=%s\n%s" % (extra, base, self.WKEY, sess)); return p

    def test_waha_provider_request_shape_selection_and_validation(self):
        from actions import wa_gateway as g
        p = self.waha_env(); calls = []; self.assertEqual(g.provider(p), "waha"); self.assertTrue(g.configured(p))
        self.assertTrue(g.send_text("07701234567", "مرحبا", path=p, urlopen=self.fake_open(status=201, body=b'{"id": "true_9647@c.us_ABC"}', calls=calls)))
        (url, hdr, body, to), = calls; self.assertEqual(url, "https://waha-x.up.railway.app/api/sendText"); self.assertEqual(hdr["X-api-key"], self.WKEY); self.assertNotIn("Authorization", hdr)
        self.assertEqual(body, {"session": "work", "chatId": "9647701234567@c.us", "text": "مرحبا"})
        calls.clear(); p2 = self.waha_env(base="http://localhost:3000/", sess=""); g.send_text("07701234567", "x", path=p2, urlopen=self.fake_open(calls=calls)); self.assertEqual((calls[0][0], calls[0][2]["session"]), ("http://localhost:3000/api/sendText", "default"))   # جلسة افتراضية، و«/» بالنهاية تنشال
        for base in ("http://evil.example.com", "ftp://x.y", "https://a b.com", "javascript:alert(1)", "https://x.com/path"):
            pb = self.waha_env(base=base); self.assertIsNone(g.provider(pb), base)                                                                  # عنوان غير مقبول ← غير مفعّل
            with self.assertRaises(g.WaError): g.send_text("07701234567", "hi", path=pb, urlopen=self.fake_open())
        self.assertIsNone(g.provider(self.waha_env(sess="WAHA_SESSION=bad session!\n")) and None) if False else None
        with self.assertRaises(g.WaError): g.send_text("07701234567", "hi", path=self.waha_env(sess="WAHA_SESSION=bad session!\n"), urlopen=self.fake_open())
        both = self.waha_env(extra="WHAPI_TOKEN=%s\n" % self.WTOK); self.assertEqual(g.provider(both), "waha")                                    # بلا WA_PROVIDER: WAHA أولى
        calls.clear(); g.send_text("07701234567", "hi", path=self.waha_env(extra="WA_PROVIDER=whapi\nWHAPI_TOKEN=%s\n" % self.WTOK), urlopen=self.fake_open(calls=calls)); self.assertIn("/messages/text", calls[0][0])   # اختيار صريح
        self.assertIsNone(g.provider(self.waha_env(extra="WA_PROVIDER=whapi\n")))                                                                  # whapi مطلوب بس ما في توكن
        for kw in ({"raise_http": (422, json.dumps({"statusCode": 422, "message": "session not ready " + self.WKEY}).encode())}, {"raise_http": (401, b"{}")}, {"status": 200, "body": b'{"statusCode": 500, "message": "boom ' + self.WKEY.encode() + b'"}'}, {"status": 204, "body": b""}):
            with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=self.fake_open(**kw))
            self.assertNotIn(self.WKEY, str(e.exception), kw)
        with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=self.fake_open(raise_http=(422, json.dumps({"statusCode": 422, "message": "session not ready"}).encode())))
        self.assertIn("session not ready", str(e.exception))

    def wa_deps(self, claims=(), daily=None, alerts=None):
        sq = []; claims = list(claims)
        class D:
            def psql(s, sql, v=None):
                sq.append((sql, dict(v or {})))
                if sql == wa.WA_CODE_CLAIM_SQL: return claims.pop(0) if claims else ""
                if sql == wa.WA_DAILY_SQL: return json.dumps(daily or [])
                if sql == wa.WA_ALERT_CLAIM_SQL: return json.dumps(alerts or [])
                return ""
        return D(), sq

    def test_process_wa_sends_otp_marks_sent_clears_and_failure_marks_failed(self):
        from actions import wa_gateway as g
        uid = "11111111-2222-4333-8444-555555555555"; row = json.dumps({"uid": uid, "phone": "07701234567", "code": "123456"}); sent = []
        d, sq = self.wa_deps(claims=[row]); old = g.ENV_PATH; g.ENV_PATH = self.wa_env()
        try:
            self.assertTrue(wa.process_wa(d, lambda m: None, send=lambda ph, b: sent.append((ph, b))))
            (ph, b), = sent; self.assertEqual(ph, "07701234567"); self.assertIn("123456", b); self.assertIn("10 دقايق", b)
            done = [v for q, v in sq if q == wa.WA_CODE_DONE_SQL]; self.assertEqual(done, [{"st": "sent", "uid": uid}]); self.assertIn("code = NULL", wa.WA_CODE_DONE_SQL)
            self.assertIn("code = NULL", wa.WA_CODE_SWEEP_SQL)
            d, sq = self.wa_deps(claims=[row]); log = []
            def bad(ph, b): raise RuntimeError("gateway said no " + self.WTOK)
            wa.process_wa(d, log.append, send=bad); self.assertEqual([v["st"] for q, v in sq if q == wa.WA_CODE_DONE_SQL], ["failed"]); self.assertTrue(log); self.assertTrue(all("secret_token" not in m for m in log))
            d, sq = self.wa_deps(claims=[json.dumps({"uid": "bad", "phone": "07701234567", "code": "123456"})]); wa.process_wa(d, lambda m: None, send=lambda *a: sent.append(a)); self.assertEqual(len(sent), 1)   # معرّف تالف ← ما يرسل
        finally: g.ENV_PATH = old
        d, sq = self.wa_deps(claims=[row]); old = g.ENV_PATH; g.ENV_PATH = "/nonexistent/wa.env"
        try: self.assertFalse(wa.process_wa(d, lambda m: None, send=lambda *a: sent.append(a))); self.assertEqual(sq, [])      # بدون توكن: ما يلمس القاعدة ولا يرسل
        finally: g.ENV_PATH = old

    def test_process_wa_alerts_send_stop_and_warning_mark_success_count_failures_and_only_plan_users(self):
        from actions import wa_gateway as g
        u1, u2, u3 = ("%08x-2222-4333-8444-555555555555" % i for i in (1, 2, 3)); sent = []
        al = [{"mid": 11, "uid": u1, "phone": "07701234567", "kind": "stop", "body": "⏸ توقفت حملتك «عبايه» تلقائياً.\nالسبب: صرف 0.50$ بدون نتائج."}, {"mid": 12, "uid": u2, "phone": "07701234568", "kind": "alert", "body": "⚠️ حملتك «ب»: سعر الرسالة 0.31$"},
              {"mid": "x", "uid": u3, "phone": "07701234569", "kind": "stop", "body": "bad mid"}, {"mid": 14, "uid": "bad", "phone": "07701234569", "kind": "stop", "body": "bad uid"}, {"mid": 15, "uid": u3, "phone": "07701234569", "kind": "alert", "body": "   "}]
        d, sq = self.wa_deps(alerts=al); old = g.ENV_PATH; g.ENV_PATH = self.wa_env()
        try:
            def send(ph, b):
                if ph == "07701234568": raise RuntimeError("blocked")
                sent.append((ph, b))
            self.assertTrue(wa.process_wa(d, lambda m: None, send=send))
        finally: g.ENV_PATH = old
        self.assertEqual([x[0] for x in sent], ["07701234567"]); self.assertIn("عبايه", sent[0][1]); self.assertIn("«تقارير واتساب»", sent[0][1]); self.assertNotIn("http", sent[0][1]); self.assertLessEqual(len(wa.wa_alert_text("stop", "x" * 5000)), 1000)
        self.assertEqual([v["mid"] for q, v in sq if q == wa.WA_ALERT_DONE_SQL], ["11"]); self.assertEqual([v["mid"] for q, v in sq if q == wa.WA_ALERT_FAIL_SQL], ["12"])          # نجاح ← علامة، فشل ← عدّاد محاولات فقط
        for need in ("web.plan_allows(u.user_id, 'wa')", "m.wa_sent_at IS NULL", "m.wa_tries < 3", "interval '2 hours'", "p.enabled AND p.verified_at IS NOT NULL", "IN ('stop', 'alert')"): self.assertIn(need, wa.WA_ALERT_CLAIM_SQL)
        self.assertIn("web.plan_allows(u.user_id, 'wa')", wa.WA_DAILY_SQL)                                                                                                       # التقرير اليومي أيضاً باقة 2/3 فقط

    def test_process_wa_daily_sends_once_marks_after_success_only_and_skips_empty(self):
        from actions import wa_gateway as g
        u1, u2, u3 = ("%08x-2222-4333-8444-555555555555" % i for i in (1, 2, 3)); sent = []
        daily = [{"uid": u1, "phone": "07701234567", "name": "علي <x>", "body": "🟢 حملة أ: ناجحة\n🔴 حملة ب: ضعيفة"}, {"uid": u2, "phone": "07701234568", "name": "", "body": "   "}, {"uid": u3, "phone": "07701234569", "name": "ب", "body": "تقرير"}]
        d, sq = self.wa_deps(daily=daily); old = g.ENV_PATH; g.ENV_PATH = self.wa_env()
        try:
            def send(ph, b):
                if ph == "07701234569": raise RuntimeError("blocked")
                sent.append((ph, b))
            self.assertTrue(wa.process_wa(d, lambda m: None, send=send))
        finally: g.ENV_PATH = old
        self.assertEqual([x[0] for x in sent], ["07701234567"]); self.assertIn("حملة أ", sent[0][1]); self.assertIn("علي <x>", sent[0][1]); self.assertIn("«تقارير واتساب»", sent[0][1])
        self.assertEqual([v["uid"] for q, v in sq if q == wa.WA_DAILY_MARK_SQL], [u1])                      # علامة اليوم للناجح فقط (الفاشل يُعاد، الفاضي ينتخطى)
        t = wa.wa_daily_text("n", "x" * 5000); self.assertLessEqual(len(t), 2700 + 200); self.assertNotIn("http", t)
        s = wa.WA_DAILY_SQL; self.assertIn("p.enabled AND p.verified_at IS NOT NULL", s); self.assertIn("Asia/Baghdad", s); self.assertIn("p.send_hour", s); self.assertIn("< 23", s); self.assertIn("interval '3 hours'", s)

    def test_smart_hybrid_registers_both_campaigns_or_says_so(self):
        calls = []
        class D:
            def psql(s, sql, v=None): calls.append((sql, v or {})); return ""
        j = {"ad_account": "7593807340588253185", "usd": 40.0, "params": {"campaign_name": "عبايه", "objective": "whatsapp", "smart": True, "guard": True}}
        msg, res = wa.register_guard(D(), "ctx", j, False, {"campaign_id": "1883000000001", "smart_campaign_id": "1883000000002", "status": "ENABLE"}, "ok.")
        recs = [v for q, v in calls if q == wa.RECORD_SQL]; ws = [v for q, v in calls if q == wa.WATCH_SQL]
        self.assertEqual([(r["ext"], r["name"], r["usd"]) for r in recs], [("1883000000001", "عبايه", "40.0"), ("1883000000002", "عبايه (سمارت)", "20.0")]); self.assertEqual([w["ext"] for w in ws], ["1883000000001", "1883000000002"]); self.assertEqual(res["smart_guard"], "watching"); self.assertIn("حملة سمارت 000002", msg)
        calls.clear(); msg, res = wa.register_guard(D(), "ctx", j, False, {"campaign_id": "1883000000001", "status": "ENABLE"}, "ok."); self.assertEqual(len([1 for q, _ in calls if q == wa.RECORD_SQL]), 1); self.assertEqual(res["smart_guard"], "unknown"); self.assertIn("ما رجع لي رقمها", msg)      # ما نخترع
        calls.clear(); msg, res = wa.register_guard(D(), "ctx", j, False, {"campaign_id": "1883000000001", "smart": {"campaign_id": "1883000000003"}, "status": "ENABLE"}, "ok."); self.assertEqual([v["ext"] for q, v in calls if q == wa.RECORD_SQL][-1], "1883000000003")
        calls.clear(); j2 = {**j, "params": {"campaign_name": "عبايه", "objective": "whatsapp", "guard": True}}; msg, res = wa.register_guard(D(), "ctx", j2, False, {"campaign_id": "1883000000001", "smart_campaign_id": "1883000000002", "status": "ENABLE"}, "ok."); self.assertEqual(len([1 for q, _ in calls if q == wa.RECORD_SQL]), 1); self.assertNotIn("smart_guard", res)    # يدوية عادية: نفس السلوك القديم


SNA = "5a1b2c3d-1111-4222-8333-444455556666"; SMA = "11111111-2222-4333-8444-555555555555"
SNPL, _e = L.build_snap_plan({"objective": "trf", "url": "https://wa.twasuliraq.com/w/abcd1234", "budget": "10", "currency": "USD", "days": "2", "name": "سناب", "headline": "اطلب", "brand_name": "متجر", "cta": "SHOP_NOW", "media_id": SMA, "regions": ["101"], "interests": ["SLC_1"]},
                             {"id": SNA, "name": "snap", "currency": "USD"}, {"snap_regions": [{"id": "101", "name": "بغداد"}], "snap_interests": [{"id": "SLC_1", "name": "أزياء"}], "snap_media": [{"id": SMA, "name": "فيديو"}]})
assert SNPL, _e


class TSN(unittest.TestCase):
    """سناب (v35): رفع مسودة متوقفة عبر snapchat.launch_draft، وقراءات الاستهداف/المكتبة (قراءة فقط)."""
    def run1(self, params=None, **ov):
        kw = {"kind": "snap_launch", "ad_account": SNA, "currency": "USD", "usd": SNPL["usd"]}; kw.update(ov)
        d = Deps(**ov.pop("deps", {})) if False else Deps(); d.k["claim"] = d.row(params or SNPL["params"], **kw); return d

    def go(self, d=None, **k):
        d = d or Deps(**k); d.k["claim"] = d.k.get("claim") or d.row(SNPL["params"], kind="snap_launch", ad_account=SNA, currency="USD", usd=SNPL["usd"]); wa.process_one(d, lambda m: None); return d

    def test_01_goes_to_snapchat_op_with_empty_ad_account_and_reports_paused(self):
        made = {"account_id": SNA, "objective": "trf", "status": "PAUSED", "currency": "USD", "campaign_id": "c-1", "adsquad_id": "s-2", "ad_id": "a-3", "creative": "created", "stage": "ad", "start_time": "2026-11-30T10:00:00.000+03:00"}
        d = self.go(resp={"ok": True, "data": made}); (job,) = d.jobs
        self.assertEqual((job["platform"], job["op"], job["acct"], job["idem"], job["params"]), ("snapchat", "snapchat.launch_draft", "", "wa-" + "ab" * 15, SNPL["params"]))
        (st, msg, res), = d.finished(); self.assertEqual(st, "done"); self.assertIn("متوقفة", msg); self.assertIn("Snap Ads Manager", msg); self.assertIn("c-1", msg); self.assertIn("مجموعة s-2", msg); self.assertIn("إعلان a-3", msg); self.assertEqual(res["adsquad_id"], "s-2")
        self.assertFalse([q for q, v in d.sql if q.startswith("SELECT api.record_campaign") or "start_watch" in q])                  # سناب: ما في حارس/تسجيل (كلها متوقفة)
        self.assertNotIn("تسجّلت", msg)

    def test_02_ok_without_ad_is_flagged_and_without_campaign_fails(self):
        d = self.go(resp={"ok": True, "data": {"campaign_id": "c-1", "adsquad_id": "s-2", "status": "PAUSED"}}); (st, msg, _), = d.finished(); self.assertEqual(st, "done"); self.assertIn("الإعلان (الفيديو) ما انبنى", msg)
        d = self.go(resp={"ok": True, "data": {"adsquad_id": "s-2"}}); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("Snap Ads Manager", msg)

    def test_03_failure_is_verbatim_and_lists_created_ids_no_rollback(self):
        d = self.go(resp={"ok": False, "error": {"class": "invalid_params", "message": "E3017 AdSquad ineligible"}, "data": {"stage": "ad", "campaign_id": "c-1", "adsquad_id": "s-2"}})
        (st, msg, res), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("E3017", msg); self.assertIn("c-1", msg); self.assertIn("s-2", msg); self.assertIn("Snap Ads Manager", msg); self.assertIn("ما نحذف شي", msg)
        d = self.go(resp=subprocess.TimeoutExpired("x", 1)); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("Snap Ads Manager", msg)
        d = self.go(resp=RuntimeError("down")); (st, msg, _), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("Snap Ads Manager", msg)

    def test_04_second_validation_and_kind_account_mismatches(self):
        for bad in ({"activate_now": True}, {"file_id": "abcdefghij12"}, {"budget": 99999}, {"media_id": "x"}, {"account_id": "11111111-2222-4333-8444-000000000000"}, {"extra": 1}, {"regions": ["a"]}):
            p = dict(SNPL["params"]); p.update(bad); d = self.run1(p); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, [], bad); self.assertEqual(d.finished()[0][0], "failed")
        for ov in ({"ad_account": "7593807340588253185"}, {"ad_account": "act_1234567"}, {"ad_account": SNA.upper()}, {"idem": "x"}, {"usd": 301}, {"currency": "EUR"}):
            d = self.run1(**ov); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, [], ov)
        d = Deps(); d.k["claim"] = d.row(kind="snap_launch", ad_account=SNA, currency="USD", usd=SNPL["usd"]); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, [])   # معاملات تيك توك بنوع سناب
        d = Deps(); d.k["claim"] = d.row(SNPL["params"], kind="tiktok_launch", ad_account=SNA, currency="USD", usd=SNPL["usd"]); wa.process_one(d, lambda m: None); self.assertEqual(d.jobs, [])      # العكس
        d = self.go(ctx="ctx-abc|false"); self.assertEqual(d.jobs, []); self.assertIn("ما انرفع شي", d.finished()[0][1])

    def test_05_allowed_ops_are_pinned_to_snapchat(self):
        for op in ("snapchat.launch_draft", "snapchat.t_regions", "snapchat.t_interests", "snapchat.media_list"): self.assertEqual(wa.ALLOWED_OPS[op], "snapchat")
        self.assertFalse([o for o in wa.ALLOWED_OPS if o.startswith("snapchat.") and o not in ("snapchat.launch_draft", "snapchat.t_regions", "snapchat.t_interests", "snapchat.media_list", "snapchat.set_status", "snapchat.stats")])       # قراءة/إيقاف/تفعيل عبر set_status فقط (يتحقق منه Broker)
        d = Deps()
        with self.assertRaises(RuntimeError): wa.Deps.broker(wa.Deps(), {"op": "snapchat.launch_draft", "platform": "tiktok"})


class TSR(unittest.TestCase):
    RID = "d0000000-0000-0000-0000-000000000001"; TID = "c0000000-0000-0000-0000-000000000001"

    def run_loop(self, kind, key, broker, ctx="ctx-1|false"):
        claim = json.dumps({"read_id": self.RID, "user_id": self.TID, "tenant_id": self.TID, "kind": kind, "key": key}); sqls = []; jobs = []
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, v or {}))
                if sql == wa.READ_CLAIM_SQL: return claim
                if sql.startswith("SELECT (SELECT ctx"): return ctx
                return ""
            def broker(s, job): jobs.append(job); return broker(job)
        wa.process_reads(D(), lambda m: None); fin = [v for q, v in sqls if q == wa.READ_FINISH_SQL][0]; return fin, jobs

    REG = {"targeting_dimensions": [{"sub_request_status": "SUCCESS", "region": {"id": "101", "name": "Baghdad Governorate"}}, {"region": {"id": "102", "name": "Basra"}}, {"region": {"id": "bad id", "name": "x"}}, {"region": {"id": "101", "name": "dup"}}, {"region": {"id": "103", "name": "Unknown Place"}}, {"nope": 1}]}
    INT = {"targeting_dimensions": [{"scls": {"id": "SLC_1", "name": "Fashion", "parentId": "x"}}, {"scls": {"id": "SLC_2", "name": "  "}}, {"scls": {"id": "evil", "name": "e"}}, {"scls": {"id": "SLC_3", "name": "Beauty"}}]}

    def test_01_target_read_parses_regions_arabic_and_interests_only_valid(self):
        def b(job): return {"ok": True, "data": self.REG if job["op"] == "snapchat.t_regions" else self.INT}
        fin, jobs = self.run_loop("snaptarget", SNA, b); r = json.loads(fin["res"]); self.assertEqual(fin["st"], "done")
        self.assertEqual(r["regions"], [{"id": "101", "name": "بغداد"}, {"id": "102", "name": "البصرة"}, {"id": "103", "name": "Unknown Place"}]); self.assertEqual(r["interests"], [{"id": "SLC_1", "name": "Fashion"}, {"id": "SLC_3", "name": "Beauty"}])
        self.assertEqual([(j["platform"], j["op"], j["acct"], j["params"]) for j in jobs], [("snapchat", "snapchat.t_regions", "", {"oid": "iq"}), ("snapchat", "snapchat.t_interests", "", {"oid": "scls", "country_code": "iq"})])

    def test_02_target_read_failures(self):
        fin, _ = self.run_loop("snaptarget", SNA, lambda j: {"ok": False, "error": {"message": "snap said no"}}); self.assertEqual(fin["st"], "failed"); self.assertIn("snap said no", fin["msg"])
        fin, _ = self.run_loop("snaptarget", SNA, lambda j: {"ok": True, "data": {"targeting_dimensions": []}}); self.assertEqual(fin["st"], "failed"); self.assertIn("محافظات", fin["msg"])      # بلا محافظات = خطأ صريح
        fin, _ = self.run_loop("snaptarget", SNA, lambda j: {"ok": True, "data": self.REG} if j["op"] == "snapchat.t_regions" else {"ok": False, "error": {"message": "int down"}}); r = json.loads(fin["res"])
        self.assertEqual((fin["st"], r["interests"]), ("done", [])); self.assertIn("int down", r["note"])                                                                                     # الاهتمامات فشلت: المحافظات تكفي
        fin, jobs = self.run_loop("snaptarget", "7593807340588253185", lambda j: {"ok": True, "data": {}}); self.assertEqual(fin["st"], "failed"); self.assertEqual(jobs, [])             # مفتاح مو UUID: ما ننده Broker
        fin, jobs = self.run_loop("snaptarget", SNA, lambda j: {"ok": True, "data": {}}, ctx=""); self.assertEqual(fin["st"], "failed"); self.assertIn("مو جاهز", fin["msg"]); self.assertEqual(jobs, [])

    def test_03_media_read_ready_videos_only_newest_first(self):
        body = {"media": [{"sub_request_status": "SUCCESS", "media": {"id": SMA, "name": "قديم", "type": "VIDEO", "media_status": "READY", "created_at": "2026-11-01T10:00:00Z"}},
                          {"media": {"id": "22222222-3333-4444-8555-666666666666", "name": "جديد", "type": "VIDEO", "media_status": "READY", "created_at": "2026-11-20T10:00:00Z"}},
                          {"media": {"id": "33333333-4444-4555-8666-777777777777", "name": "صورة", "type": "IMAGE", "media_status": "READY", "created_at": "2026-11-21T10:00:00Z"}},
                          {"media": {"id": "44444444-5555-4666-8777-888888888888", "name": "معالجة", "type": "VIDEO", "media_status": "PENDING_UPLOAD", "created_at": "2026-11-22T10:00:00Z"}},
                          {"media": {"id": "bad", "name": "x", "type": "VIDEO", "media_status": "READY"}}, {"media": {"id": "55555555-6666-4777-8888-999999999999", "type": "VIDEO", "created_at": "2026-11-10T10:00:00Z"}}]}
        fin, jobs = self.run_loop("snapmedia", SNA, lambda j: {"ok": True, "data": body}); r = json.loads(fin["res"]); self.assertEqual(fin["st"], "done")
        self.assertEqual([i["name"] for i in r["items"]], ["جديد", "فيديو 55555555", "قديم"]); self.assertEqual(r["total"], 3)
        (job,) = jobs; self.assertEqual((job["platform"], job["op"], job["acct"], job["params"]), ("snapchat", "snapchat.media_list", "", {"oid": SNA, "limit": 100}))
        fin, _ = self.run_loop("snapmedia", SNA, lambda j: {"ok": True, "data": {"media": []}}); self.assertEqual((fin["st"], json.loads(fin["res"])["items"]), ("done", []))
        fin, _ = self.run_loop("snapmedia", SNA, lambda j: {"ok": False, "error": {"message": "(E1001) not authorized"}}); self.assertEqual(fin["st"], "failed"); self.assertIn("E1001", fin["msg"])


class TBF(unittest.TestCase):
    """v38: تعبئة اسم/عملة حسابات تيك توك الناقصة (قراءة فقط ثم تحديث الفاضي فقط)."""
    T1 = "c0000000-0000-0000-0000-000000000001"; ACCT = "7700356402708611092"

    def run_bf(self, body, rows=None, err=None, ctx="ctx-1|", now=None):
        wa._BACKFILL_TRIED.clear(); sqls = []; jobs = []
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, v or {}))
                if sql == wa.BACKFILL_SQL: return "\n".join(rows if rows is not None else [json.dumps({"tenant_id": TBF.T1, "acct": TBF.ACCT})])
                if sql.startswith("SELECT (SELECT ctx"): return ctx
                return ""
            def broker(s, job):
                jobs.append(job)
                if err: raise err
                return body
        out = []; busy = wa.process_backfill(D(), out.append, now=now or time.time); return busy, sqls, jobs, out

    def test_fills_name_and_currency_read_only(self):
        busy, sq, jobs, out = self.run_bf({"ok": True, "data": {"data": {"list": [{"advertiser_id": self.ACCT, "name": "متجر <b>س</b>", "currency": "usd", "status": "STATUS_ENABLE"}]}}})
        self.assertTrue(busy); (job,) = jobs; self.assertEqual((job["platform"], job["op"], job["acct"], job["params"]), ("tiktok", "tiktok.read_advertiser", self.ACCT, {}))
        (upd,) = [v for q, v in sq if q == wa.BACKFILL_UPD_SQL]; self.assertEqual((upd["c"], upd["t"], upd["a"]), ("USD", self.T1, self.ACCT)); self.assertIn("متجر", upd["n"])
        self.assertIn("coalesce(currency, '') = ''", wa.BACKFILL_UPD_SQL); self.assertIn("IN ('', external_id)", wa.BACKFILL_UPD_SQL)          # يعبّي الفاضي فقط، ما يغيّر قيمة موجودة
        self.assertIn("a.external_id ~ '^[0-9]{5,25}$'", wa.BACKFILL_SQL); self.assertNotIn("DELETE", wa.BACKFILL_UPD_SQL.upper())

    def test_unreadable_unknown_currency_and_errors_change_nothing(self):
        for body in ({"ok": True, "data": {"data": {"list": [{"advertiser_id": self.ACCT, "currency": "EUR"}]}}}, {"ok": True, "data": {"data": {"list": []}}}):
            busy, sq, jobs, out = self.run_bf(body); self.assertTrue(busy); self.assertFalse([1 for q, v in sq if q == wa.BACKFILL_UPD_SQL], body)
        busy, sq, jobs, out = self.run_bf({"ok": False, "error": {"message": "no permission"}}); self.assertTrue(busy); self.assertFalse([1 for q, v in sq if q == wa.BACKFILL_UPD_SQL]); self.assertTrue([o for o in out if "failed" in o])
        busy, sq, jobs, out = self.run_bf({"ok": True}, ctx=""); self.assertTrue(busy); self.assertEqual(jobs, [])                                  # مو جاهز: ما ننده Broker
        busy, sq, jobs, out = self.run_bf({}, rows=[]); self.assertFalse(busy)
        busy, sq, jobs, out = self.run_bf({}, rows=["garbage", json.dumps({"tenant_id": "bad", "acct": "12"})]); self.assertFalse(busy); self.assertEqual(jobs, [])

    def test_retry_cooldown_per_account(self):
        wa._BACKFILL_TRIED.clear(); calls = []
        class D:
            def psql(s, sql, v=None):
                if sql == wa.BACKFILL_SQL: return json.dumps({"tenant_id": TBF.T1, "acct": TBF.ACCT})
                if sql.startswith("SELECT (SELECT ctx"): return "ctx-1|"
                return ""
            def broker(s, job): calls.append(1); return {"ok": True, "data": {"data": {"list": [{"advertiser_id": TBF.ACCT, "currency": "IQD"}]}}}
        t = [1000.0]; now = lambda: t[0]
        self.assertTrue(wa.process_backfill(D(), lambda m: None, now=now)); self.assertFalse(wa.process_backfill(D(), lambda m: None, now=now)); self.assertEqual(len(calls), 1)
        t[0] += 601; self.assertTrue(wa.process_backfill(D(), lambda m: None, now=now)); self.assertEqual(len(calls), 2)


class TGD(unittest.TestCase):
    """v38: حارس فيسبوك: قرارات صافية + دورة العامل (قراءة insights، إيقاف PAUSED فقط، رسائل صادقة)."""
    TID = "c0000000-0000-0000-0000-000000000001"; ACCT = "act_1419858500253406"; CID = "120249173007810534"

    def test_decide_table_messages(self):
        D = wa.guard_decide
        for obj, sp, rs, lvl, act, newlvl in (("whatsapp", 0.10, 0, 0, None, 0), ("whatsapp", 0.49, 0, 0, None, 0), ("whatsapp", 0.50, 0, 0, "stop", 0), ("whatsapp", 3, 0, 1, "stop", 1),
                                              ("whatsapp", 0.6, 3, 0, None, 0), ("whatsapp", 0.9, 3, 0, "alert", 1), ("whatsapp", 1.2, 3, 0, "alert", 2), ("whatsapp", 1.2, 3, 1, "alert", 2), ("whatsapp", 1.2, 3, 2, None, 2),
                                              ("whatsapp", 0.9, 3, 1, None, 1), ("whatsapp", 1.5, 3, 0, "stop", 0), ("whatsapp", 2.0, 3, 2, "stop", 2), ("whatsapp", 0.3, 1, 0, "alert", 1), ("whatsapp", None, 0, 0, None, 0)):
            r = D(obj, sp, rs, lvl); self.assertEqual((r["act"], r["level"]), (act, newlvl), (obj, sp, rs, lvl, r))
        for obj, sp, rs, act in (("traffic", 0.5, 0, "stop"), ("traffic", 5, 2, None), ("traffic", 0.4, 0, None), ("engagement", 0.5, 0, "stop"), ("engagement", 9, 1, None), ("awareness", 50, 0, None), ("awareness", 50, None, None)):
            self.assertEqual(D(obj, sp, rs, 0)["act"], act, (obj, sp, rs))
        self.assertIn("بدون أي رسالة", D("whatsapp", 0.6, 0, 0)["why"]); self.assertIn("سعر الرسالة وصل 0.5$", D("whatsapp", 1.5, 3, 0)["why"])

    def test_results_per_objective_and_usd(self):
        row = {"actions": [{"action_type": wa.GUARD_MSG_ACTION, "value": "4"}, {"action_type": "post_engagement", "value": "11"}, {"action_type": "link_click", "value": "7"}], "inline_link_clicks": "9"}
        self.assertEqual((wa.guard_results("whatsapp", row), wa.guard_results("traffic", row), wa.guard_results("engagement", row), wa.guard_results("awareness", row)), (4.0, 9.0, 11.0, None))
        self.assertEqual(wa.guard_results("whatsapp", {"actions": None}), 0.0); self.assertEqual(wa.guard_results("traffic", {"actions": [{"action_type": "link_click", "value": "3"}]}), 3.0)
        self.assertEqual((wa.guard_usd("12.5", "USD"), wa.guard_usd("1555", "IQD"), wa.guard_usd("x", "USD"), wa.guard_usd(None, "IQD")), (12.5, 1.0, None, None))

    def mk(self, ins, rows=None, set_err=None, post_status="PAUSED", ctx="ctx-1|", cur="USD", obj="whatsapp", read_err=None):
        sqls, jobs = [], []
        lst = rows if rows is not None else [json.dumps({"tenant_id": self.TID, "acct": self.ACCT, "cid": self.CID, "name": "عبايه <b>1</b>", "obj": obj, "cur": cur, "level": 0, "stop_fails": 0, "read_fails": 0, "read_notified": False})]
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, dict(v or {})))
                if sql == wa.GUARD_LIST_SQL: return "\n".join(lst)
                if sql.startswith("SELECT (SELECT ctx"): return ctx
                return ""
            def broker(s, job):
                jobs.append(job)
                if job["op"] == "meta.read_insights":
                    if read_err: raise read_err
                    return {"ok": True, "data": {"data": ins}}
                if job["op"] == "meta.set_status":
                    if set_err: return {"ok": False, "error": {"message": set_err}}
                    return {"ok": True, "data": {"success": True}}
                if job["op"] == "meta.get_object": return {"ok": True, "data": {"id": job["params"]["oid"], "effective_status": post_status}}
                raise AssertionError(job["op"])
        wa.process_guard.last = 0.0; out = []; busy = wa.process_guard(D(), out.append); return busy, sqls, jobs, out

    def row(self, spend, msgs=0): return {"campaign_id": self.CID, "spend": str(spend), "actions": [{"action_type": wa.GUARD_MSG_ACTION, "value": str(msgs)}] if msgs else []}

    def test_stop_zero_results_pauses_only_and_tells_user(self):
        busy, sq, jobs, out = self.mk([self.row(0.62)]); self.assertTrue(busy)
        self.assertEqual([j["op"] for j in jobs], ["meta.read_insights", "meta.set_status", "meta.get_object"]); st = [j for j in jobs if j["op"] == "meta.set_status"][0]
        self.assertEqual((st["platform"], st["acct"], st["params"]), ("meta", self.ACCT, {"oid": self.CID, "status": "PAUSED"})); self.assertEqual([j["params"] for j in jobs if j["op"] == "meta.read_insights"][0]["level"], "campaign")
        (msg,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertEqual(msg["t"], self.TID); self.assertIn("توقفت حملتك", msg["body"]); self.assertIn("عبايه &lt;b&gt;1&lt;/b&gt;".replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>"), msg["body"]); self.assertIn("بدون أي رسالة", msg["body"]); self.assertIn("0.62$", msg["body"]); self.assertEqual(json.loads(msg["payload"])["kind"], "stop")
        (u,) = [v for q, v in sq if q == wa.GUARD_UPD_SQL]; self.assertEqual((u["stopped"], u["sf"], u["c"]), ("true", "0", self.CID)); self.assertIn("بدون أي رسالة", u["why"])
        self.assertFalse([j for j in jobs if "ACTIVE" in json.dumps(j["params"])])                                                                 # ما نشغّل أبداً

    def test_alert_levels_once_each_and_no_stop(self):
        busy, sq, jobs, out = self.mk([self.row(0.9, 3)]); (u,) = [v for q, v in sq if q == wa.GUARD_UPD_SQL]; self.assertEqual((u["lvl"], u["stopped"]), ("1", "false")); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("حملتك", m["body"]); self.assertEqual(json.loads(m["payload"])["kind"], "alert")
        self.assertFalse([j for j in jobs if j["op"] == "meta.set_status"])
        rows = [json.dumps({"tenant_id": self.TID, "acct": self.ACCT, "cid": self.CID, "name": "x", "obj": "whatsapp", "cur": "USD", "level": 1, "stop_fails": 0, "read_fails": 0, "read_notified": False})]
        busy, sq, jobs, out = self.mk([self.row(0.9, 3)], rows=rows); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL])            # نفس المستوى: ما نكرر
        busy, sq, jobs, out = self.mk([self.row(1.2, 3)], rows=rows); self.assertEqual([v["lvl"] for q, v in sq if q == wa.GUARD_UPD_SQL], ["2"])

    def test_iqd_conversion_and_other_objectives(self):
        busy, sq, jobs, out = self.mk([self.row(1000, 0)], cur="IQD"); self.assertTrue([j for j in jobs if j["op"] == "meta.set_status"])               # 1000 دينار ≈ 0.64$ بدون رسائل ← إيقاف
        busy2, sq2, jobs2, out2 = self.mk([self.row(700, 0)], cur="IQD"); self.assertFalse([j for j in jobs2 if j["op"] == "meta.set_status"])           # 700 دينار ≈ 0.45$ ← لا إيقاف
        busy3, sq3, jobs3, _ = self.mk([self.row(5, 0)], obj="awareness"); self.assertFalse([j for j in jobs3 if j["op"] == "meta.set_status"])           # وعي: ما في إيقاف
        busy4, sq4, jobs4, _ = self.mk([{"campaign_id": self.CID, "spend": "0.8", "actions": [], "inline_link_clicks": "0"}], obj="traffic"); self.assertTrue([j for j in jobs4 if j["op"] == "meta.set_status"])

    def test_pause_failure_is_loud_and_retried_not_silent(self):
        busy, sq, jobs, out = self.mk([self.row(0.7)], set_err="(#200) Permission denied"); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("ما كدرت أطفيها", m["body"]); self.assertIn("Permission denied", m["body"]); self.assertIn("Ads Manager", m["body"])
        (u,) = [v for q, v in sq if q == wa.GUARD_UPD_SQL]; self.assertEqual((u["stopped"], u["sf"]), ("false", "1"))                          # يبقى مراقب ويعيد المحاولة
        rows = [json.dumps({"tenant_id": self.TID, "acct": self.ACCT, "cid": self.CID, "name": "x", "obj": "whatsapp", "cur": "USD", "level": 0, "stop_fails": 1, "read_fails": 0, "read_notified": False})]
        busy, sq, jobs, out = self.mk([self.row(0.7)], rows=rows, set_err="boom"); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL])      # الرسالة مرة أول فشل (وبعد 5)
        busy, sq, jobs, out = self.mk([self.row(0.7)], post_status="ACTIVE"); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("ما كدرت أطفيها", m["body"]); self.assertIn("الحالة بعد الإيقاف", m["body"])     # رد نجح لكن الحالة لسا ACTIVE

    def test_read_failures_notify_once_after_three_and_not_ready_is_silent_noop(self):
        rows = lambda rf, rn=False: [json.dumps({"tenant_id": self.TID, "acct": self.ACCT, "cid": self.CID, "name": "x", "obj": "whatsapp", "cur": "USD", "level": 0, "stop_fails": 0, "read_fails": rf, "read_notified": rn})]
        busy, sq, jobs, out = self.mk([], rows=rows(0), read_err=RuntimeError("token expired")); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL]); self.assertEqual([v["rf"] for q, v in sq if q == wa.GUARD_UPD_SQL], ["1"])
        busy, sq, jobs, out = self.mk([], rows=rows(2), read_err=RuntimeError("token expired")); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("ما كدرت أقرأ", m["body"]); self.assertIn("token expired", m["body"]); self.assertEqual([v["rn"] for q, v in sq if q == wa.GUARD_UPD_SQL], ["true"])
        busy, sq, jobs, out = self.mk([], rows=rows(5, True), read_err=RuntimeError("token expired")); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL])      # مرة وحدة بس
        busy, sq, jobs, out = self.mk([], rows=rows(0)); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL]); self.assertEqual([v["rf"] for q, v in sq if q == wa.GUARD_UPD_SQL], ["0"])       # حملة جديدة بلا صرف بعد
        busy, sq, jobs, out = self.mk([self.row(5, 0)], ctx=""); self.assertEqual([j["op"] for j in jobs], []); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL])      # مو جاهز: ما ننده Broker ولا نرسل

    def test_bad_rows_cooldown_and_seed_sql(self):
        busy, sq, jobs, out = self.mk([self.row(5)], rows=["garbage", json.dumps({"tenant_id": "bad", "acct": self.ACCT, "cid": self.CID}), json.dumps({"tenant_id": self.TID, "acct": "123", "cid": self.CID})]); self.assertEqual(jobs, [])
        class D:
            def psql(s, sql, v=None): return ""
        wa.process_guard.last = 0.0; self.assertFalse(wa.process_guard(D(), lambda m: None, now=lambda: 1000.0)); calls = []
        class D2(D):
            def psql(s, sql, v=None): calls.append(sql); return ""
        self.assertFalse(wa.process_guard(D2(), lambda m: None, now=lambda: 1100.0)); self.assertEqual(calls, [])                                    # ضمن 5 دقايق: ما يشتغل
        self.assertIn("a.kind = 'meta_launch' AND a.status = 'done'", wa.GUARD_SEED_SQL); self.assertIn("ON CONFLICT DO NOTHING", wa.GUARD_SEED_SQL); self.assertNotIn("DELETE", wa.GUARD_UPD_SQL.upper())
        self.assertEqual(wa.ALLOWED_OPS["meta.set_status"], "meta"); self.assertEqual(wa.ALLOWED_OPS["meta.read_insights"], "meta")


class TST(unittest.TestCase):
    """v38: أوامر إيقاف/تشغيل حملة من «حملاتي» + حارس سناب."""
    TT = "7000000000001"; META = "120249173007810534"; SNAP = "6a7427d7-65a2-4afa-b756-aae4224b3111"; CAMP = "11111111-aaaa-bbbb-cccc-222222222222"; T = "c0000000-0000-0000-0000-000000000009"

    def job(self, plat, st, acct=None, cid=None, **ov):
        acct = acct or {"tiktok": "7593807340588253185", "meta": "act_1419858500253406", "snapchat": self.SNAP}[plat]; cid = cid or {"tiktok": self.TT, "meta": self.META, "snapchat": self.CAMP}[plat]
        d = {"action_id": AID, "kind": "campaign_status", "tenant_id": self.T, "ad_account": acct, "currency": "USD", "usd": 0, "idem": "wa-" + "cd" * 15, "params": {"platform": plat, "campaign_id": cid, "status": st, "name": "عبايه <b>"}}; d.update(ov); return d

    def run_status(self, job, resp=None, ctx="ctx-1|", get=None, guarded=True):
        sqls, jobs = [], []
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, dict(v or {})))
                if sql.startswith("UPDATE web.actions a SET status = 'processing'"): return json.dumps(job)
                if sql.startswith("SELECT (SELECT ctx"): return ctx
                if sql == wa.GUARD_ON_SQL: return "1" if guarded else "0"
                return ""
            def broker(s, j):
                jobs.append(j)
                if isinstance(resp, Exception): raise resp
                if j["op"] == "meta.get_object": return {"ok": True, "data": {"effective_status": get or "PAUSED"}}
                if j["op"] == "tiktok.read_campaigns": return {"ok": True, "data": {"data": {"list": [{"campaign_id": self.TT, "campaign_name": "x", "operation_status": get or "DISABLE", "secondary_status": ""}], "page_info": {"total_page": 1}}}}
                if j["op"] == "tiktok.read_report": return {"ok": True, "data": {"data": {"list": []}}}
                return resp if isinstance(resp, dict) else {"ok": True, "data": {"status": "PAUSED", "verified": True}}
        wa.SWEEP_SQL; r = wa.process_one(D(), lambda m: None); fin = [(v["st"], v["msg"], json.loads(v["res"])) for q, v in sqls if q.startswith("UPDATE web.actions SET status = :'st'")]
        return r, sqls, jobs, fin

    def test_01_pause_each_platform_uses_exact_op_and_syncs_guard(self):
        r, sq, jobs, fin = self.run_status(self.job("tiktok", "PAUSED")); self.assertTrue(r)
        (op,) = [j for j in jobs if j["op"] == "tiktok.set_campaign_status"]; self.assertEqual((op["platform"], op["acct"], op["params"]), ("tiktok", "7593807340588253185", {"campaign_ids": [self.TT], "operation_status": "DISABLE"}))
        self.assertEqual(fin[0][0], "done"); self.assertIn("متوقفة", fin[0][1]); self.assertIn("عبايه <b>", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("meta", "PAUSED")); (op,) = [j for j in jobs if j["op"] == "meta.set_status"]; self.assertEqual((op["params"], op["platform"]), ({"oid": self.META, "status": "PAUSED"}, "meta"))
        (g,) = [v for q, v in sq if q == wa.GUARD_SYNC_SQL]; self.assertEqual((g["stopped"], g["p"], g["c"], g["t"]), ("true", "meta", self.META, self.T)); self.assertEqual(fin[0][0], "done")
        r, sq, jobs, fin = self.run_status(self.job("snapchat", "PAUSED")); (op,) = [j for j in jobs if j["op"] == "snapchat.set_status"]
        self.assertEqual((op["platform"], op["acct"], op["params"]), ("snapchat", "", {"account_id": self.SNAP, "campaign_id": self.CAMP, "status": "PAUSED"})); self.assertEqual(fin[0][0], "done")

    def test_02_resume_enables_rewatches_and_unstops_guard(self):
        r, sq, jobs, fin = self.run_status(self.job("tiktok", "ACTIVE"), get="ENABLE"); (op,) = [j for j in jobs if j["op"] == "tiktok.set_campaign_status"]; self.assertEqual(op["params"]["operation_status"], "ENABLE")
        self.assertTrue([1 for q, v in sq if q == wa.WATCH_SQL and v["ext"] == self.TT]); self.assertIn("شغّالة", fin[0][1]); self.assertIn("تصرف", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("meta", "ACTIVE"), get="ACTIVE"); (g,) = [v for q, v in sq if q == wa.GUARD_SYNC_SQL]; self.assertEqual((g["stopped"], g["why"]), ("false", "")); self.assertIn("ACTIVE", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("snapchat", "ACTIVE"), resp={"ok": True, "data": {"status": "ACTIVE", "verified": True}}); self.assertEqual(fin[0][0], "done"); self.assertFalse([1 for q, v in sq if q == wa.WATCH_SQL])

    def test_p362_resume_unguarded_campaign_never_starts_watch(self):
        r, sq, jobs, fin = self.run_status(self.job("tiktok", "ACTIVE"), get="ENABLE", guarded=False); self.assertEqual(fin[0][0], "done")
        self.assertFalse([1 for q, v in sq if q == wa.WATCH_SQL]); self.assertIn("مطفأ", fin[0][1]); self.assertNotIn("يراقبها", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("tiktok", "ACTIVE"), get="ENABLE", guarded=True); self.assertTrue([1 for q, v in sq if q == wa.WATCH_SQL])
        self.assertIn("GUARD_OPTIONAL", "GUARD_OPTIONAL_SINCE"); self.assertIn("a.params->>'guard' = 'true'", wa.GUARD_SEED_SQL); self.assertEqual(wa.GUARD_SEED_SQL.count("GUARD_OPTIONAL_SINCE"), 0); self.assertEqual(wa.GUARD_SEED_SQL.count(wa.GUARD_OPTIONAL_SINCE), 2)

    def test_03_failures_are_loud_never_fake_success(self):
        r, sq, jobs, fin = self.run_status(self.job("meta", "PAUSED"), resp={"ok": False, "error": {"message": "(#200) Permission denied"}}); self.assertEqual(fin[0][0], "failed"); self.assertIn("Permission denied", fin[0][1]); self.assertFalse([1 for q, v in sq if q == wa.GUARD_SYNC_SQL])
        r, sq, jobs, fin = self.run_status(self.job("snapchat", "ACTIVE"), resp={"ok": False, "error": {"message": "E2001 bad status"}}); self.assertEqual(fin[0][0], "failed"); self.assertIn("E2001", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("tiktok", "PAUSED"), resp=subprocess.TimeoutExpired("x", 1)); self.assertEqual(fin[0][0], "failed"); self.assertIn("تأكد من حالة الحملة", fin[0][1])
        r, sq, jobs, fin = self.run_status(self.job("meta", "PAUSED"), ctx="|"); self.assertEqual((fin[0][0], jobs), ("failed", []))                                  # مو جاهز: ما ننده Broker
        r, sq, jobs, fin = self.run_status(self.job("meta", "ACTIVE"), ctx="ctx-1|false"); self.assertEqual((fin[0][0], jobs), ("failed", []))                   # التشغيل مغلق web_launch=false
        r, sq, jobs, fin = self.run_status(self.job("meta", "PAUSED"), ctx="ctx-1|false"); self.assertEqual(fin[0][0], "done")                                      # الإيقاف يمر دائماً

    def test_04_tampered_rows_are_rejected_before_any_call(self):
        for bad in (self.job("meta", "ACTIVE", cid="12;drop"), self.job("snapchat", "PAUSED", cid="123456"), self.job("tiktok", "DELETE"), self.job("meta", "PAUSED", params={"platform": "whatsapp", "campaign_id": self.META, "status": "PAUSED"}), self.job("meta", "PAUSED", acct="1419858500253406"),
                    self.job("tiktok", "PAUSED", idem="bad"), self.job("meta", "PAUSED", tenant_id="x")):
            r, sq, jobs, fin = self.run_status(bad); self.assertEqual((jobs, fin[0][0]), ([], "failed"), bad)

    def snap_guard(self, stats, obj="traffic", read_err=None, set_err=None, cur="USD", level=0):
        sqls, jobs = [], []
        lst = json.dumps({"plat": "snapchat", "tenant_id": self.T, "acct": self.SNAP, "cid": self.CAMP, "name": "فستان", "obj": obj, "cur": cur, "level": level, "stop_fails": 0, "read_fails": 0, "read_notified": False})
        class D:
            def psql(s, sql, v=None):
                sqls.append((sql, dict(v or {})))
                if sql == wa.GUARD_LIST_SQL: return lst
                if sql.startswith("SELECT (SELECT ctx"): return "ctx-1|"
                return ""
            def broker(s, j):
                jobs.append(j)
                if j["op"] == "snapchat.stats":
                    if read_err: raise read_err
                    return {"ok": True, "data": stats}
                if j["op"] == "snapchat.set_status": return {"ok": False, "error": {"message": set_err}} if set_err else {"ok": True, "data": {"status": "PAUSED", "verified": True}}
                raise AssertionError(j["op"])
        wa.process_guard.last = 0.0; busy = wa.process_guard(D(), lambda m: None); return busy, sqls, jobs

    def stats(self, spend_micro, swipes=0, views=0): return {"request_status": "SUCCESS", "total_stats": [{"sub_request_status": "SUCCESS", "total_stat": {"id": self.CAMP, "type": "CAMPAIGN", "granularity": "TOTAL", "stats": {"impressions": 100, "swipes": swipes, "spend": spend_micro, "video_views": views}}}]}

    def test_05_snap_guard_stops_zero_swipes_and_tells_user(self):
        busy, sq, jobs = self.snap_guard(self.stats(700_000)); self.assertTrue(busy)
        self.assertEqual([j["op"] for j in jobs], ["snapchat.stats", "snapchat.set_status"]); self.assertEqual(jobs[0]["params"]["oid"], self.CAMP); self.assertEqual(jobs[0]["acct"], "")
        self.assertEqual(jobs[1]["params"], {"account_id": self.SNAP, "campaign_id": self.CAMP, "status": "PAUSED"}); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]
        self.assertIn("سناب شات", m["body"]); self.assertIn("توقفت حملتك", m["body"]); self.assertIn("فستان", m["body"]); self.assertIn("سحبات", m["body"]); (u,) = [v for q, v in sq if q == wa.GUARD_UPD_SQL]; self.assertEqual((u["stopped"], u["p"]), ("true", "snapchat"))
        busy, sq, jobs = self.snap_guard(self.stats(700_000, swipes=4)); self.assertEqual([j["op"] for j in jobs], ["snapchat.stats"])                                  # عنده نتائج: لا إيقاف
        busy, sq, jobs = self.snap_guard(self.stats(400_000)); self.assertEqual([j["op"] for j in jobs], ["snapchat.stats"])                                          # تحت 0.50$
        busy, sq, jobs = self.snap_guard(self.stats(900_000_000), cur="IQD"); self.assertEqual([j["op"] for j in jobs], ["snapchat.stats", "snapchat.set_status"])    # 900 دينار ≈ 0.58$ بلا نتائج
        busy, sq, jobs = self.snap_guard(self.stats(600_000, views=0), obj="engagement"); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("مشاهدات فيديو", m["body"])

    def test_06_snap_guard_failures_and_empty_stats(self):
        busy, sq, jobs = self.snap_guard(self.stats(700_000), set_err="E1 denied"); (m,) = [v for q, v in sq if q == wa.GUARD_MSG_SQL]; self.assertIn("ما كدرت أطفيها", m["body"]); self.assertIn("E1 denied", m["body"]); self.assertIn("حملاتي", m["body"])
        busy, sq, jobs = self.snap_guard({"request_status": "SUCCESS", "total_stats": []}); self.assertFalse([1 for q, v in sq if q == wa.GUARD_MSG_SQL]); self.assertEqual([j["op"] for j in jobs], ["snapchat.stats"])      # ما في صرف بعد (مسودة)
        busy, sq, jobs = self.snap_guard({}, read_err=RuntimeError("snap 401")); self.assertEqual([v["rf"] for q, v in sq if q == wa.GUARD_UPD_SQL], ["1"])
        self.assertEqual(wa.snap_row(self.stats(2_500_000, swipes=3, views=7)), {"spend": 2.5, "swipes": 3.0, "video_views": 7.0}); self.assertIsNone(wa.snap_row(None)); self.assertIsNone(wa.snap_row({"total_stats": [{"total_stat": {"stats": {}}}]}))
        ts = {"timeseries_stats": [{"timeseries_stat": {"timeseries": [{"stats": {"spend": 1_000_000, "swipes": 2}}, {"stats": {"spend": 500_000, "swipes": 1}}]}}]}; self.assertEqual(wa.snap_row(ts)["spend"], 1.5); self.assertEqual(wa.snap_row(ts)["swipes"], 3.0)

    def test_07_seed_covers_snap_and_meta_only_and_cap_per_cycle(self):
        self.assertIn("a.kind = 'snap_launch'", wa.GUARD_SEED_SQL); self.assertIn("'snapchat'", wa.GUARD_SEED_SQL); self.assertIn("platform IN ('meta','snapchat')", wa.GUARD_LIST_SQL); self.assertEqual(wa.ALLOWED_OPS["snapchat.set_status"], "snapchat"); self.assertEqual(wa.ALLOWED_OPS["tiktok.set_campaign_status"], "tiktok")
        self.assertLessEqual(wa.SNAP_PER_CYCLE, 60)



class TC116(unittest.TestCase):
    """v116: process_chat يمرّر أسئلة الحملات بالاسم لـcampaign_chat قبل منطق رفع حملة جديدة؛ والبقية بلا تغيير."""
    class D(CDeps):
        def psql(self, sql, v=None):
            if "FROM web.actions a LEFT JOIN web.camp_guard" in sql:
                p = dict(PL["params"]); p["campaign_name"] = "جوان"; p["days"] = 1
                return json.dumps({"action_id": "d0000000-0000-0000-0000-000000000001", "kind": "tiktok_launch", "ad_account": ACCTS[0]["id"], "currency": "IQD", "params": p, "cid": "1883000000000001", "created": int(time.time() - 18 * 3600),
                                   "g_spend": None, "g_results": None, "g_stopped": False, "g_why": None, "last_status": None, "seq": None, "recent": False, "variants": None})
            return super().psql(sql, v)

    def setUp(self):
        self._rc, self._rx = wa.read_campaigns, wa.read_ctx; wa.read_ctx = lambda d, t: "ctx"
        wa.read_campaigns = lambda d, c, a, cur, **kw: {"items": [{"id": "1883000000000001", "code": "on", "spend": 15550, "results": 24}]}

    def tearDown(self): wa.read_campaigns, wa.read_ctx = self._rc, self._rx

    def test_status_question_gets_headline_card_not_help_or_questions(self):
        d = self.D("شلون حملة جوان؟"); out = []; self.assertTrue(wa.process_chat(d, out.append, spawn=lambda fn: fn())); (r,) = d.replies
        self.assertIn("«جوان»", r["body"]); self.assertIn("24 رسالة", r["body"]); self.assertIn("🟢 حملة نشطة", r["body"]); self.assertIn("تنتهي بعد ~6 ساعة", r["body"]); self.assertNotIn("المنصة والحساب", r["body"]); self.assertIn("rcard", r["payload"])

    def test_launch_message_still_goes_to_the_old_launch_logic(self):
        d = self.D("ارفع حملة على حساب %s ميزانية 20 دولار يوم واحد" % ACCTS[0]["name"]); out = []; self.assertTrue(wa.process_chat(d, out.append, spawn=lambda fn: fn())); self.assertNotIn("«جوان» ·", d.replies[0]["body"])


if __name__ == "__main__": unittest.main()


class TReadback(unittest.TestCase):
    """v48: «تم» لا تُقال بدون قراءة راجعة من المنصة؛ والهدف المقروء يُقارن بالمتوقع من الكتالوج."""
    def mod(self):
        import importlib; return importlib.import_module("actions.web_actions")

    def test_v97_video_fallback_note_only_when_broker_reports_it(self):
        wa = self.mod(); base = {"campaign_id": "123", "adgroup_id": "5", "ad_ids": ["1"]}
        st, msg, res = wa.interpret({"ok": True, "data": {**base, "ad_source": "video_fallback", "spark_addons": True}}); self.assertEqual(st, "done"); self.assertIn("إضافات تفاعلية", msg); self.assertIn("فيديو عادي", msg); self.assertEqual(res["ad_source"], "video_fallback")
        st, msg, _ = wa.interpret({"ok": True, "data": base}); self.assertNotIn("إضافات تفاعلية", msg)
        st, msg, _ = wa.interpret({"ok": True, "data": {**base, "ad_source": "something_else"}}); self.assertNotIn("فيديو عادي", msg)

    def test_01_verified_requires_platform_readback(self):
        wa = self.mod(); ok = {"ok": True, "data": {"campaign_id": "123", "adset_id": "9", "readback": {"objective": "OUTCOME_TRAFFIC", "effective_status": "PAUSED"}}}
        exp = {"platform_objective": "OUTCOME_TRAFFIC"}
        st, msg, res = wa.interpret(ok, False, exp); self.assertEqual(st, "done"); self.assertIs(res["verified"], True); self.assertNotIn("لم نتمكن", msg)
        bad = {"ok": True, "data": {"campaign_id": "123", "readback": {"objective": "OUTCOME_AWARENESS"}}}
        st, msg, res = wa.interpret(bad, False, exp); self.assertIs(res["verified"], False); self.assertIn("يختلف عن المتوقع", msg)
        none = {"ok": True, "data": {"campaign_id": "123", "adset_id": "9"}}
        st, msg, res = wa.interpret(none, False, exp); self.assertEqual(st, "done"); self.assertIs(res["verified"], False)
        self.assertIn("تم إرسال الطلب ولكن لم نتمكن من التحقق من الحملة", msg)
        st, msg, res = wa.interpret({"ok": True, "data": {"campaign_id": "7", "status": "ENABLE"}}, False, None); self.assertIs(res["verified"], True)      # تيك توك: حالة مقروءة من المنصة
        st, msg, res = wa.interpret({"ok": True, "data": {"campaign_id": "7", "ad_id": "8", "stage": "ad"}}, True, None); self.assertIs(res["verified"], False); self.assertIn("لم نتمكن من التحقق", msg)   # سناب بدون قراءة

    def test_02_failed_launch_has_no_verified_flag(self):
        wa = self.mod(); st, msg, res = wa.interpret({"ok": False, "error": {"message": "x", "class": "bad_request"}, "data": {}}); self.assertEqual(st, "failed"); self.assertNotIn("verified", res)

    def test_03_unified_only_keys_never_reach_broker(self):
        for k in ("messages", "live", "conversions", "video_views", "leads_x"):          # مفاتيح الهدف الموحد/غير المدعومة ترفضها فحوص الأمان الموجودة
            self.assertTrue(L.validate_params({"objective": k}, 5, "USD") or L.validate_params({"objective": k}, 5, "USD") is not None)
            self.assertTrue(L.validate_meta_params({"objective": k}, 5, "USD")); self.assertTrue(L.validate_snap_params({"objective": k}, 5, "USD"))



class TObjAssistant(unittest.TestCase):
    """v48: الموظف الذكي يفهم الأهداف الموحدة السبعة+2؛ غير المدعوم يُرفض بسبب الكتالوج، والمدعوم يكمل بنفس مسار الأسئلة ثم بطاقة المراجعة (ما ينفّذ مباشرة)."""
    ACC = [{"id": "7593807340588253185", "name": "tt", "currency": "IQD", "platform": "tiktok"}, {"id": "act_1419858500253406", "name": "fb", "currency": "USD", "platform": "meta"}]

    def h(self, text, **opts):
        from actions import assistant as A
        return A.handle(text, self.ACC, {"countries": ["IQ"], **opts}, None)

    def test_01_phrases_map_to_unified_objectives(self):
        from actions import assistant as A
        for txt, k in (("أريد حملة رسائل", "whatsapp"), ("أريد زيارات للموقع", "traffic"), ("أريد مبيعات", "sales"), ("أريد ليدز", "leads"), ("أريد مشاهدات", "video_views"), ("أريد تحويلات", "conversions"), ("أريد لايف", "live"), ("أريد وعي", "awareness"), ("أريد تفاعل", "engagement")):
            self.assertEqual(A._objective(txt), k, txt)

    def test_02_unsupported_per_platform_is_refused_with_reason_and_supported_list(self):
        for txt, plat_ar in (("ارفع حملة لايف على تيك توك", "تيك توك"), ("ارفع حملة ليدز على فيسبوك", "فيسبوك"), ("ارفع حملة مشاهدات على فيسبوك", "فيسبوك"), ("ارفع حملة لايف على فيسبوك", "فيسبوك")):
            r = self.h(txt); self.assertIsNone(r.get("launch")); self.assertIn("غير متاح على " + plat_ar, r["reply"], txt); self.assertIn("المتاح هنا", r["reply"], txt)

    def test_02b_tiktok_web_conversions_hidden_until_enabled(self):      # v86: مبني لكن مخفي لحد باتش Broker p337 + objectives-enable
        r = self.h("ارفع حملة تحويلات على تيك توك"); self.assertIsNone(r.get("launch")); self.assertIn("غير مفعّل بعد", r["reply"]); self.assertIn("تحويلات موقع ويب", r["reply"])

    def test_03_hidden_tiktok_views_refused_until_enabled(self):
        r = self.h("ارفع حملة مشاهدات على تيك توك"); self.assertIn("غير مفعّل", r["reply"]); self.assertIsNone(r.get("launch"))
        r = self.h("ارفع حملة مشاهدات على تيك توك", obj_enabled="tiktok:video_views"); self.assertNotIn("غير مفعّل", r["reply"]); self.assertNotIn("غير متاح", r["reply"]); self.assertIn("ناقصني", r["reply"])

    def test_04_supported_goes_to_questions_never_direct_launch(self):
        for txt in ("ارفع حملة مبيعات على تيك توك", "ارفع حملة ليدز على تيك توك", "ارفع حملة زيارات على فيسبوك", "ارفع حملة تفاعل على فيسبوك"):
            r = self.h(txt); self.assertIsNone(r.get("launch"), txt); self.assertIn("ناقصني", r["reply"], txt)
        self.assertNotIn("⚠", self.h("ارفع حملة مبيعات على تيك توك")["reply"])          # بلا تحذير مخيف للعميل

    def test_05_meta_unsupported_never_defaults_silently_to_whatsapp(self):
        r = self.h("ارفع حملة ليدز على فيسبوك"); self.assertNotIn("واتساب", r["reply"].split("المتاح هنا")[0]); self.assertIn("الهدف:", r["reply"])


class TProposalChat(unittest.TestCase):
    """v51: ردّ العميل على اقتراح الموظف يُعترض قبل فهم الرسالة كأمر جديد؛ غيره يمر كالمعتاد."""
    PROPS = [{"proposal_id": "33333333-0000-0000-0000-000000000001", "seq": 1, "kind": "relaunch", "platform": "tiktok", "cid": "1883000000000001", "src": "11111111-0000-0000-0000-000000000001", "ad_account": IQ["id"], "variants": []}]

    def run1(self, text, props=None):
        pr = self.PROPS if props is None else props
        class D(CDeps):
            def psql(s, sql, v=None):
                if sql.startswith("SELECT coalesce(jsonb_agg(jsonb_build_object('proposal_id'"): return json.dumps(pr)
                if sql.startswith("UPDATE web.proposals SET status"): s.sets = getattr(s, "sets", []) + [v["st"]]; return ""
                return super().psql(sql, v)
        d = D(text); out = []; wa.process_chat(d, out.append, spawn=lambda fn: fn()); return d

    def test_01_decline_is_handled_by_proposal_flow(self):
        d = self.run1("لا"); self.assertEqual(d.sets, ["declined"]); self.assertIn("خليتها مثل ما هي", d.replies[-1]["body"]); self.assertEqual(d.created + d.jobs, [])

    def test_02_normal_commands_pass_through_when_proposals_open(self):
        d = self.run1("ارفع حملة على حساب poost واتساب"); self.assertIn("ناقصني", d.replies[-1]["body"]); self.assertFalse(getattr(d, "sets", []))
        d = self.run1("نعم"); self.assertEqual(d.sets, ["failed"]); self.assertIn("ما لقيت بيانات رفعة", d.replies[-1]["body"])      # «نعم» مع اقتراح وحيد = قبول: يمر لمسار الاقتراح، وبدون رفعة مصدر يفشل بصدق


class Parallel(unittest.TestCase):
    """v113: رفعات متوازية: كل خيط يحجز إجراءً (SKIP LOCKED) فما في تكرار ولا ضياع؛ فشل واحد ما يوقف الباقي؛ سقف تزامن Broker."""
    def test_workers_default_and_broker_semaphore_exist(self):
        self.assertEqual(wa.ACTION_WORKERS, 8); self.assertTrue(hasattr(wa, "BROKER_SEM"))

    def test_20_actions_by_8_threads_each_exactly_once_and_one_failure_does_not_stop_others(self):
        import threading
        lock = threading.Lock(); queue = []
        for i in range(20): queue.append(Deps().row(action_id="11111111-2222-3333-4444-%012d" % i, idem="wa-%030x" % (i + 1)))
        done = []; running = [0]; peak = [0]
        class PD(Deps):
            def psql(self, sql, v=None):
                if sql.startswith("UPDATE web.actions a SET status = 'processing'"):
                    with lock: return queue.pop(0) if queue else ""
                if sql.startswith("UPDATE web.actions SET status = :'st'"): 
                    with lock: done.append((v["aid"], v["st"]))
                    return ""
                return Deps.psql(self, sql, v)
            def broker(self, job):
                with lock: running[0] += 1; peak[0] = max(peak[0], running[0])
                time.sleep(0.02)
                try:
                    if job.get("idem") == "wa-%030x" % 5: raise RuntimeError("boom")      # إجراء واحد يفشل
                    return {"ok": True, "data": {"campaign_id": "1", "adgroup_id": "2", "ad_id": "3"}}
                finally:
                    with lock: running[0] -= 1
        def worker():
            d = PD()
            while wa.process_one(d, lambda m: None): pass
        ths = [threading.Thread(target=worker) for _ in range(8)]; [x.start() for x in ths]; [x.join(30) for x in ths]
        self.assertEqual(len(done), 20); self.assertEqual(len({a for a, _ in done}), 20)      # كل إجراء مرة وحدة
        self.assertEqual(sorted(st for _, st in done).count("failed"), 1); self.assertEqual(sorted(st for _, st in done).count("done"), 19)
        self.assertGreater(peak[0], 1)                                                           # فعلاً بالتوازي
