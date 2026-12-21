import importlib.util, json, os, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("wl", os.path.join(ROOT, "linker", "web_linker.py")); wl = importlib.util.module_from_spec(spec); spec.loader.exec_module(wl)
TID, RID = "11111111-2222-3333-4444-555555555555", "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
CFG = {"TIKTOK_APP_ID": "7688235455380193301", "TIKTOK_APP_SECRET": "supersecretvalue123"}
CODE = "AUTHcode1234567890abc"
TOKEN = "TOKEN_abcdefghijklmnopqrstuv"


class Deps:
    def __init__(self, claim=None, already="0", taken="", mine=""):
        self.mine = mine; self.claim = claim if claim is not None else "%s|%s|%s|web-demo|IQD" % (RID, TID, CODE); self.already = already; self.taken = taken; self.log = []; self.linked = None; self.fail_link = None
    def psql(self, sql, v=None):
        self.log.append((sql, dict(v or {})))
        if sql.startswith("UPDATE web.link_requests r SET status = 'processing'"): return self.claim
        if "c.status IN ('active', 'expired')" in sql: return getattr(self, "refresh_rows", "")
        if "count(*) FROM core.ad_accounts" in sql: return self.already + "\n"
        if "SELECT a.external_id FROM core.ad_accounts a WHERE a.tenant_id" in sql: return self.mine
        if "SELECT external_id FROM core.ad_accounts" in sql: return self.taken
        return ""
    def refresh_tiktok(self, tid, refs, token):
        if getattr(self, "fail_refresh", None): raise self.fail_refresh
        self.refreshed = (tid, list(refs), token)
    def do_link(self, slug, tid, token, chosen, info):
        if self.fail_link: raise self.fail_link
        self.linked = (slug, tid, token, list(chosen), dict(info))
    def finish(self):
        return [(v["st"], v["msg"], json.loads(v["res"])) for s, v in self.log if s.startswith("UPDATE web.link_requests SET status = :'st'")]


def run(deps, granted=("7001", "7002"), info=None, exch_err=None, code=CODE):
    ids = ["70010000001", "70010000002"] if granted == ("7001", "7002") else list(granted)
    info = info if info is not None else {ids[0]: ("Acme 1", "IQD"), ids[-1]: ("Acme 2", "IQD")}
    def exch(a, s, c):
        if exch_err: raise wl.Stop(exch_err)
        assert (a, s, c) == (CFG["TIKTOK_APP_ID"], CFG["TIKTOK_APP_SECRET"], CODE); return TOKEN, ids
    out = []; r = wl.process_one(deps, CFG, out.append, exch, lambda t, i: info)
    return r, out, ids


class TKick(unittest.TestCase):
    """v38: بعد ربط ناجح نشغّل فحص الجاهزية فوراً (حتى يرفع العميل خلال دقائق)، وبلا موافقة إدارة بفيسبوك افتراضياً."""
    def test_kick_after_done_only_and_never_breaks_link(self):
        d = Deps(); d.kicks = []; d.kick_readiness = lambda out=print: d.kicks.append(1); r, out, ids = run(d); self.assertEqual((d.finish()[0][0], d.kicks), ("done", [1]))
        d = Deps(); d.kicks = []; d.kick_readiness = lambda out=print: d.kicks.append(1); r, out, ids = run(d, exch_err="خطأ"); self.assertEqual((d.finish()[0][0], d.kicks), ("failed", []))      # الفشل ما يشغّل شي
        d = Deps(); d.kick_readiness = lambda out=print: (_ for _ in ()).throw(RuntimeError("boom")); r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "done"); self.assertTrue([o for o in out if "kick error" in o])   # فشل التشغيل ما يكسر الربط
        d = Deps(); r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "done")                                                                                           # deps بلا الدالة (اختبارات/نسخ قديمة)

    def test_v91_platform_features_synced_before_readiness_kick_only_on_success(self):
        """v91: بعد ربط ناجح نضبط features المنصات (تيك توك ينطفي لو ما عنده حساب) قبل فحص الجاهزية؛ الفشل ما يضبط شي؛ فشل الضبط ما يكسر الربط."""
        sync = lambda d: [(s, v) for s, v in d.log if s.startswith("UPDATE core.tenants t SET features")]
        d = Deps(); order = []; orig = d.psql
        d.psql = lambda sql, v=None: (order.append("sync") if sql.startswith("UPDATE core.tenants t SET features") else None, orig(sql, v))[1]
        d.kick_readiness = lambda out=print: order.append("kick"); r, out, ids = run(d)
        self.assertEqual(order, ["sync", "kick"]); self.assertEqual([v for s, v in sync(d)], [{"tid": TID, "plat": "tiktok"}])      # الضبط قبل الفحص وبنفس العميل
        d = Deps(); r, out, ids = run(d, exch_err="خطأ"); self.assertEqual(sync(d), [])                                                  # فشل الربط ← لا ضبط
        class Boom(Deps):
            def psql(s, sql, v=None):
                if sql.startswith("UPDATE core.tenants t SET features"): raise RuntimeError("db down")
                return Deps.psql(s, sql, v)
        d = Boom(); d.kicks = []; d.kick_readiness = lambda out=print: d.kicks.append(1); r, out, ids = run(d)
        self.assertEqual((d.finish()[0][0], d.kicks), ("done", [1])); self.assertTrue([o for o in out if "platform sync error" in o])      # الربط والفحص يكملون
        d = Deps(); self.assertFalse(wl.sync_platforms(d, "not-a-uuid", "meta")); self.assertEqual(d.log, [])                          # tid غير صالح
        d = Deps(); wl.sync_platforms(d, TID, "evil"); self.assertEqual(d.log[0][1], {"tid": TID, "plat": ""})                         # منصة غير معروفة ما تُفعَّل
        for frag in ("web_only", "unlinked_at IS NULL", "'{}'::jsonb END"): self.assertIn(frag, wl.SYNC_PLATFORMS_SQL)                    # عملاء الموقع فقط، ما نمس غير المنصات
        self.assertNotIn("status", wl.SYNC_PLATFORMS_SQL.split("SET features")[0].replace("UPDATE core.tenants t ", ""))                  # ما نلمس حالة العميل ولا guard_ready

    def test_live_kick_script_cooldown_and_missing_script(self):
        import tempfile, subprocess as sp
        root = tempfile.mkdtemp(); os.makedirs(root + "/deploy"); live = wl.Live.__new__(wl.Live); log = []
        old = (wl.ROOT, os.environ.get("WEB_READINESS_LOCK"), sp.Popen); wl.ROOT = root; os.environ["WEB_READINESS_LOCK"] = root + "/lock"; calls = []
        sp.Popen = lambda *a, **k: calls.append((a, k))
        try:
            self.assertFalse(live.kick_readiness(log.append)); self.assertEqual(calls, [])                                     # ما في سكربت
            open(root + "/deploy/run-readiness.sh", "w").write("#!/bin/bash\n"); self.assertTrue(live.kick_readiness(log.append)); self.assertEqual(len(calls), 1); self.assertEqual(calls[0][0][0], ["bash", root + "/deploy/run-readiness.sh"])
            self.assertFalse(live.kick_readiness(log.append)); self.assertEqual(len(calls), 1); self.assertTrue([m for m in log if "deferred" in m]); live._kick_timer.cancel()       # دقيقة انتظار: يتأجّل فحص واحد بدل ما يضيع
            self.assertFalse(live.kick_readiness(log.append)); self.assertTrue([m for m in log if "deferred already" in m])                                                   # ما يتكرر المؤجّل
            live._kick_timer = None
            os.utime(root + "/lock", (1, 1)); self.assertTrue(live.kick_readiness(log.append)); self.assertEqual(len(calls), 2)
        finally:
            wl.ROOT = old[0]; sp.Popen = old[2]
            if old[1] is None: os.environ.pop("WEB_READINESS_LOCK", None)
            else: os.environ["WEB_READINESS_LOCK"] = old[1]

    def test_facebook_share_auto_approval_is_default(self):
        self.assertIn("), true))::text", wl.SHARE_CLAIM_CHECK_SQL); self.assertNotIn("), false))::text", wl.SHARE_CLAIM_CHECK_SQL)


class TLinkMsgs(unittest.TestCase):
    """v82: رسائل فشل ربط تيك توك واضحة وتوجّه العميل؛ خطأ اتصال ≠ «تيك توك رفض»؛ تنبيه المالك مرة لكل عميل."""
    def test_network_error_retries_once_then_clear_message_not_rejection(self):
        calls = []
        def net(url, body=None, token=None): calls.append(1); return {"code": -1, "message": "URLError"}
        slept = []
        with self.assertRaises(wl.Stop) as e: wl.exchange("a", "b", CODE, call=net, sleep=slept.append)
        self.assertEqual((len(calls), slept), (2, [2])); self.assertEqual(str(e.exception), wl.NET_MSG); self.assertNotIn("رفض", str(e.exception)); self.assertNotIn("URLError", str(e.exception)); self.assertIn("اتصال", str(e.exception))
        seq = iter([{"code": -1, "message": "URLError"}, {"code": 0, "data": {"access_token": "T" * 30, "advertiser_ids": ["700100000001"]}}])
        tok, ids = wl.exchange("a", "b", CODE, call=lambda *a, **k: next(seq), sleep=lambda n: None); self.assertEqual((tok, ids), ("T" * 30, ["700100000001"]))      # الثانية نجحت
    def test_real_tiktok_rejection_is_not_retried(self):
        calls = []
        def rej(url, body=None, token=None): calls.append(1); return {"code": 40002, "message": "invalid auth_code"}
        with self.assertRaises(wl.Stop) as e: wl.exchange("a", "b", CODE, call=rej, sleep=lambda n: calls.append("slept"))
        self.assertEqual(calls, [1]); self.assertIn("رفض الرمز", str(e.exception))
    def test_no_granted_message_guides_both_causes_and_fits_scrub_limit(self):
        d = Deps(); run(d, granted=(), info={}); msg = d.finish()[0][1]; self.assertEqual(msg, wl.NO_ACCOUNTS_MSG); self.assertIn("علّم على حسابك", msg); self.assertIn("ads.tiktok.com", msg); self.assertIn("فاضية", msg); self.assertLess(len(wl.NO_ACCOUNTS_MSG), 200)
    def test_reason_hints_for_taken_currency_unreadable(self):
        d = Deps(taken="70010000001 70010000002"); run(d); self.assertIn("اطلب من الدعم", d.finish()[0][1])
        d = Deps(); run(d, info={"70010000001": ("A", "USD"), "70010000002": ("B", "USD")}); self.assertIn("اربط حساباً بنفس العملة", d.finish()[0][1])
        d = Deps(); run(d, info={}); m = d.finish()[0][1]; self.assertIn("فعّل كل الصلاحيات", m); self.assertLess(len(m), 200)
    def test_unexpected_error_shows_type_and_reference_but_no_secret(self):
        d = Deps(); out = []
        def boom(*a): raise ZeroDivisionError("x " + CODE)
        wl.process_one(d, CFG, out.append, boom, lambda *a: {}); msg = d.finish()[0][1]; self.assertIn("ZeroDivisionError", msg); self.assertIn(RID[:8], msg); self.assertNotIn(CODE, msg)
    def test_owner_alert_once_per_tenant_per_two_hours_and_never_breaks_failure(self):
        class D2(Deps):
            n_recent = "1"
            def psql(self, sql, v=None):
                if sql == wl.LINK_FAIL_RECENT_SQL: self.log.append((sql, dict(v or {}))); return self.n_recent + "\n"
                return Deps.psql(self, sql, v)
        d = D2(); run(d, granted=(), info={}); al = [v for s, v in d.log if s == wl.LINK_FAIL_ALERT_SQL]; self.assertEqual(len(al), 1); self.assertEqual(al[0]["tid"], TID); self.assertIn("فشل ربط تيك توك", al[0]["body"]); self.assertIn("حساب إعلاني", al[0]["body"])
        d = D2(); d.n_recent = "2"; run(d, granted=(), info={}); self.assertEqual([1 for s, v in d.log if s == wl.LINK_FAIL_ALERT_SQL], [])      # ثاني فشل خلال ساعتين: بلا إزعاج
        d = D2(); run(d); self.assertEqual([1 for s, v in d.log if s == wl.LINK_FAIL_ALERT_SQL], [])                                                       # نجاح: بلا تنبيه
        class D3(D2):
            def psql(self, sql, v=None):
                if sql == wl.LINK_FAIL_ALERT_SQL: raise RuntimeError("db down")
                return D2.psql(self, sql, v)
        d = D3(); r, out, ids = run(d, granted=(), info={}); self.assertTrue(r); self.assertEqual(d.finish()[0][0], "failed"); self.assertTrue([o for o in out if "link alert failed" in o])      # فشل التنبيه ما يكسر تسجيل الفشل


class TFunnel(unittest.TestCase):
    """v83: المساعد التلقائي: كل عميل واقف بمرحلة يوصله ما يلزم، والمالك يعرف السبب؛ بدون تكرار وبدون ما يكسر الحلقة."""
    UID = "11111111-aaaa-bbbb-cccc-000000000001"
    def mk(self, rows, stuck="0"):
        class D:
            log = []
            def psql(s, sql, v=None):
                s.log.append((sql, dict(v or {})))
                if sql == wl.FUNNEL_SQL: return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
                if sql == wl.FUNNEL_SIGNUP_SQL: return stuck + "\n"
                return ""
        d = D(); d.log = []; return d
    def row(self, stage, age=100, cls="", **k): return {"uid": self.UID, "name": "يوسف", "email": "u@x.co", "phone": "07701234567", "stage": stage, "age": age, "cls": cls, "req": "ab12cd34", **k}
    def sent(self, d, sql): return [v for s_, v in d.log if s_ == sql]
    def test_no_link_attempt_nudges_user_and_alerts_owner_after_60_min(self):
        d = self.mk([self.row("no_link_attempt", age=25)]); wl.process_funnel(d); n = self.sent(d, wl.FUNNEL_NUDGE_SQL); self.assertEqual(len(n), 1); self.assertIn("اربط حسابك الإعلاني", n[0]["body"]); self.assertIn("علّم على حسابك الإعلاني", n[0]["body"]); self.assertEqual(n[0]["key"], self.UID + ":no_link_attempt:ab12cd34"); self.assertEqual(self.sent(d, wl.FUNNEL_OWNER_SQL), [])   # بدري للمالك
        d = self.mk([self.row("no_link_attempt", age=75)]); wl.process_funnel(d); o = self.sent(d, wl.FUNNEL_OWNER_SQL); self.assertEqual(len(o), 1); self.assertIn("https://wa.me/9647701234567", o[0]["body"]); self.assertIn("u@x.co", o[0]["body"]); self.assertIn("onboarding-report", o[0]["body"]); self.assertEqual(o[0]["key"], "o:" + self.UID + ":no_link_attempt:ab12cd34"); self.assertEqual(o[0]["slug"], "mohm")
    def test_link_failed_text_per_class_and_no_duplicate_owner_alert(self):
        for cls, frag in (("no_accounts_granted", "ads.tiktok.com"), ("network", "انقطاع اتصال"), ("code_rejected", "رمز الربط انتهى"), ("taken_by_other_tenant", "مربوط بحساب ثاني"), ("currency_mismatch", "عملة"), ("other", "اكتب لنا")):
            d = self.mk([self.row("link_failed", age=30, cls=cls)]); wl.process_funnel(d); n = self.sent(d, wl.FUNNEL_NUDGE_SQL); self.assertEqual(len(n), 1, cls); self.assertIn(frag, n[0]["body"], cls); self.assertEqual(self.sent(d, wl.FUNNEL_OWNER_SQL), [], cls)      # المالك عنده تنبيه الفشل الأول
    def test_linked_not_ready_and_owner_only_stages(self):
        d = self.mk([self.row("linked_not_ready", age=40)]); wl.process_funnel(d); self.assertEqual(len(self.sent(d, wl.FUNNEL_NUDGE_SQL)), 1); self.assertEqual(len(self.sent(d, wl.FUNNEL_OWNER_SQL)), 1)
        for st in ("invite_not_accepted", "never_logged_in"):
            d = self.mk([self.row(st, age=45)]); wl.process_funnel(d); self.assertEqual(self.sent(d, wl.FUNNEL_NUDGE_SQL), [], st); self.assertEqual(len(self.sent(d, wl.FUNNEL_OWNER_SQL)), 1, st)      # ما نقدر نراسله بدون جلسة
            d = self.mk([self.row(st, age=10)]); wl.process_funnel(d); self.assertEqual(self.sent(d, wl.FUNNEL_OWNER_SQL), [], st)
        d = self.mk([self.row("no_link_attempt", age=3000)]); wl.process_funnel(d); self.assertEqual(len(self.sent(d, wl.FUNNEL_NUDGE_SQL)), 1); self.assertEqual(self.sent(d, wl.FUNNEL_OWNER_SQL), [])      # قديم (>24 ساعة): للعميل فقط، المالك يشوفه بالتقرير
    def test_bad_rows_ignored_and_failures_contained(self):
        rows = [self.row("no_link_attempt", uid="not-a-uuid"), self.row("weird_stage"), {"stage": "no_link_attempt"}]
        d = self.mk(rows); self.assertEqual(wl.process_funnel(d), 0)
        class D2:
            def psql(s, sql, v=None):
                if sql == wl.FUNNEL_SQL: return json.dumps(TFunnel.row(TFunnel, "no_link_attempt")) + "\n"
                if sql == wl.FUNNEL_NUDGE_SQL: raise RuntimeError("db down")
                return "0\n"
        out = []; wl.process_funnel(D2(), out=out.append); self.assertTrue([o for o in out if "funnel send failed" in o])
    def test_stuck_signups_alert_once_per_hour_key(self):
        d = self.mk([], stuck="3"); wl.process_funnel(d, now=lambda: 7200 * 5); o = self.sent(d, wl.FUNNEL_OWNER_SQL); self.assertEqual(len(o), 1); self.assertIn("3 طلب تسجيل عالق", o[0]["body"]); self.assertEqual(o[0]["key"], "o:signup:10")
        d = self.mk([], stuck="0"); wl.process_funnel(d); self.assertEqual(self.sent(d, wl.FUNNEL_OWNER_SQL), [])
    def test_no_state_change_sql_and_loop_wiring(self):
        for sql in (wl.FUNNEL_SQL, wl.FUNNEL_SIGNUP_SQL): self.assertTrue(sql.lstrip().upper().startswith(("WITH", "SELECT"))); self.assertNotRegex(sql, r"(?i)\bUPDATE\b|\bDELETE\b|\bINSERT\b")
        for sql in (wl.FUNNEL_NUDGE_SQL, wl.FUNNEL_OWNER_SQL): self.assertIn("web.chat_enabled", sql); self.assertIn("NOT EXISTS", sql); self.assertNotRegex(sql, r"(?i)\bUPDATE\b"); self.assertNotIn("core.tenants SET", sql)
        src = open(os.path.join(ROOT, "linker", "web_linker.py"), encoding="utf-8").read(); self.assertIn("process_funnel(deps", src); self.assertNotIn("guard_ready", src.split("def process_funnel")[1].split("def main")[0])


class T(unittest.TestCase):
    def test_01_success_links_all_matching_currency(self):
        d = Deps(); r, out, ids = run(d); self.assertTrue(r); st, msg, res = d.finish()[0]; self.assertEqual(st, "done"); self.assertEqual([a["id"] for a in res["linked"]], ids)
        self.assertEqual(d.linked[:2], ("web-demo", TID)); self.assertEqual(d.linked[3], ids); self.assertIn("خلال دقائق", msg)
        self.assertNotIn(TOKEN, json.dumps(d.log, ensure_ascii=False)); self.assertNotIn(CFG["TIKTOK_APP_SECRET"], json.dumps(d.log)); self.assertTrue(all(TOKEN not in o and CODE not in o for o in out))

    def test_02_no_work(self):
        d = Deps(claim=""); self.assertFalse(wl.process_one(d, CFG, lambda m: None)); self.assertEqual(d.finish(), [])

    def test_03_claim_with_command_tag_line(self):
        d = Deps(claim="%s|%s|%s|web-demo|IQD\nUPDATE 1" % (RID, TID, CODE)); r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "done")

    def test_04_second_agency_links_when_no_overlap(self):      # v102: عميل عنده حسابات تيك توك يقدر يربط وكالة ثانية (حسابات مختلفة)
        d = Deps(already="2", mine="55550000001 55550000002"); r, out, ids = run(d); st, msg, res = d.finish()[0]
        self.assertEqual(st, "done"); self.assertEqual(d.linked[3], ids); self.assertEqual([a["id"] for a in res["linked"]], ids)

    def test_04b_same_agency_reauth_refreshes_token_not_refused(self):      # v112: نفس الوكالة = تجديد توكن الاتصال الموجود (كان يُرفض وكان العميل ما يقدر يجدد المنتهي)
        rows = "70010000001|cid-1|ref-acme-tt-1|expired\n70010000002|cid-1|ref-acme-tt-1|expired"
        d = Deps(already="2", mine="70010000001\n99"); d.refresh_rows = rows; r, out, ids = run(d); st, msg, res = d.finish()[0]
        self.assertEqual(st, "done"); self.assertIn("تم تجديد ربط تيك توك لـ2 حساب", msg); self.assertIsNone(d.linked)                       # ما انربط شي جديد
        self.assertEqual(d.refreshed, (TID, [("cid-1", "ref-acme-tt-1")], TOKEN)); self.assertEqual((res["refreshed"], res["connections"]), (2, 1))

    def test_04c_refresh_refused_when_new_grant_misses_a_linked_account_writes_nothing(self):      # التفويض ينقصه حساب مربوط ← رفض بلا كتابة (ما نضيّق صلاحية حسابات شغّالة)
        rows = "70010000001|cid-1|ref-1|active\n70010000002|cid-1|ref-1|active\n70010000003|cid-1|ref-1|active"
        d = Deps(already="3", mine="70010000001"); d.refresh_rows = rows; r, out, ids = run(d); st, msg, _ = d.finish()[0]
        self.assertEqual(st, "failed"); self.assertIn("ما يشمل 1 من حساباتك", msg); self.assertFalse(hasattr(d, "refreshed")); self.assertIsNone(d.linked)

    def test_04d_refresh_refused_when_token_cannot_read_and_when_vault_fails(self):
        rows = "70010000001|cid-1|ref-1|expired\n70010000002|cid-1|ref-1|expired"
        d = Deps(already="2", mine="70010000001"); d.refresh_rows = rows; r, out, ids = run(d, info={"70010000001": ("A", "IQD")}); st, msg, _ = d.finish()[0]
        self.assertEqual(st, "failed"); self.assertIn("ما يقدر يقرأ 1", msg); self.assertFalse(hasattr(d, "refreshed"))
        d = Deps(already="2", mine="70010000001"); d.refresh_rows = rows; d.fail_refresh = wl.Stop("فشل حفظ التوكن الجديد (X). ما تغيّر شي."); r, out, ids = run(d); st, msg, _ = d.finish()[0]
        self.assertEqual(st, "failed"); self.assertIn("فشل حفظ", msg)
        d = Deps(already="2", mine="70010000001"); r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "failed"); self.assertIn("ما لقيت اتصال", d.finish()[0][1])      # لا اتصال ← رسالة واضحة

    def test_04e_two_connections_only_touched_ones_refreshed(self):
        rows = "70010000001|cid-1|ref-1|expired\n70010000002|cid-1|ref-1|expired\n88880000001|cid-2|ref-2|active"
        d = Deps(already="3", mine="70010000001"); d.refresh_rows = rows; r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "done"); self.assertEqual(d.refreshed[1], [("cid-1", "ref-1")])      # الاتصال الثاني (وكالة ثانية) ما انمس

    def test_05_taken_accounts_are_skipped_never_linked(self):
        d = Deps(taken="70010000001\n99999\n"); r, out, ids = run(d); st, msg, res = d.finish()[0]; self.assertEqual(st, "done"); self.assertEqual(d.linked[3], [ids[1]]); self.assertEqual(res["skipped_taken"], 1); self.assertIn("مربوطة بحساب ثاني", msg)

    def test_06_all_taken_fails_without_linking(self):
        d = Deps(taken="70010000001 70010000002"); r, out, ids = run(d); st, msg, res = d.finish()[0]; self.assertEqual(st, "failed"); self.assertIsNone(d.linked); self.assertIn("مربوط بحساب ثاني", msg); self.assertTrue(any("taken slug=" in str(x) and "70010000001" in str(x) for x in out)); self.assertNotIn("70010000001", msg)      # الأرقام بسجل المالك فقط، مو برسالة العميل

    def test_07_currency_mismatch_skipped(self):
        d = Deps(); info = {"70010000001": ("A", "USD"), "70010000002": ("B", "IQD")}; r, out, ids = run(d, info=info); st, msg, res = d.finish()[0]; self.assertEqual(d.linked[3], ["70010000002"]); self.assertEqual(res["skipped_currency"], 1)
        d2 = Deps(); r, out, ids = run(d2, info={"70010000001": ("A", "USD"), "70010000002": ("B", "USD")}); self.assertEqual(d2.finish()[0][0], "failed"); self.assertIsNone(d2.linked); self.assertIn("عملته غير IQD", d2.finish()[0][1])

    def test_08_empty_tenant_currency_never_links(self):
        d = Deps(claim="%s|%s|%s|web-demo|" % (RID, TID, CODE)); r, out, ids = run(d); self.assertEqual(d.finish()[0][0], "failed"); self.assertIsNone(d.linked)

    def test_09_exchange_failure_message_has_no_secrets(self):
        d = Deps(); r, out, ids = run(d, exch_err="تيك توك رفض الرمز (code=40002): bad %s and %s" % (CODE, CFG["TIKTOK_APP_SECRET"])); st, msg, _ = d.finish()[0]; self.assertEqual(st, "failed"); self.assertNotIn(CODE, msg); self.assertNotIn(CFG["TIKTOK_APP_SECRET"], msg); self.assertIsNone(d.linked)

    def test_10_no_granted_accounts(self):
        d = Deps(); r, out, ids = run(d, granted=(), info={}); self.assertEqual(d.finish()[0][0], "failed"); self.assertIn("ما رجّع أي حساب إعلاني", d.finish()[0][1])

    def test_11_unreadable_accounts_not_linked(self):
        d = Deps(); r, out, ids = run(d, info={"70010000002": ("B", "IQD")}); res = d.finish()[0][2]; self.assertEqual(d.linked[3], ["70010000002"]); self.assertEqual(res["skipped_unreadable"], 1)

    def test_12_link_failure_reports_nothing_linked(self):
        d = Deps(); d.fail_link = wl.Stop("فشل حفظ الربط (x). ما انربط شي."); r, out, ids = run(d); st, msg, _ = d.finish()[0]; self.assertEqual(st, "failed"); self.assertIn("ما انربط شي", msg)

    def test_13_bad_rows_rejected_before_any_call(self):
        for claim in ("%s|%s|%s|Bad Slug|IQD" % (RID, TID, CODE), "%s|%s|bad code!|web-demo|IQD" % (RID, TID), "%s|not-a-uuid|%s|web-demo|IQD" % (RID, CODE)):
            d = Deps(claim=claim); called = []; wl.process_one(d, CFG, lambda m: None, lambda *a: called.append(1), lambda *a: {}); self.assertEqual(called, [], claim); self.assertEqual(d.finish()[0][0], "failed")

    def test_14_unexpected_exception_is_contained_and_code_cleared(self):
        d = Deps(); out = []
        def boom(*a): raise ZeroDivisionError("x " + CODE)
        wl.process_one(d, CFG, out.append, boom, lambda *a: {}); st, msg, _ = d.finish()[0]; self.assertEqual(st, "failed"); self.assertNotIn(CODE, msg); self.assertTrue(all(CODE not in o for o in out))
        self.assertIn("auth_code = NULL", wl.FINISH_SQL)

    def test_15_sweep_and_load_cfg(self):
        self.assertIn("auth_code = NULL", wl.SWEEP_SQL); self.assertIn("interval '5 minutes'", wl.SWEEP_SQL); self.assertIn("interval '15 minutes'", wl.SWEEP_SQL)
        self.assertEqual(wl.load_cfg(CFG)["TIKTOK_APP_ID"], CFG["TIKTOK_APP_ID"])
        with self.assertRaises(SystemExit): wl.load_cfg({"TIKTOK_APP_ID": "abc", "TIKTOK_APP_SECRET": "x"})

    def test_16_account_info_and_exchange_shapes(self):
        calls = []
        def fake(url, body=None, token=None):
            calls.append((url, body, token))
            if "oauth2/access_token" in url: return {"code": 0, "data": {"access_token": "T" * 30, "advertiser_ids": [7001, "7002x", "700300000001"]}}
            return {"code": 0, "data": {"list": [{"advertiser_id": 111, "name": "N" * 100, "currency": "iqd"}]}}
        tok, ids = wl.exchange("1" * 10, "secret1234", "CODE12345", fake); self.assertEqual((tok, ids), ("T" * 30, ["700300000001"])); self.assertEqual(calls[0][1], {"app_id": "1" * 10, "secret": "secret1234", "auth_code": "CODE12345"})
        info = wl.account_info(tok, ["111"], fake); self.assertEqual(info, {"111": ("N" * 80, "IQD")}); self.assertEqual(calls[1][2], tok)
        with self.assertRaises(wl.Stop): wl.exchange("1" * 10, "secret1234", "CODE12345", lambda *a, **k: {"code": 40002, "message": "bad"})



SCFG = {**CFG, "SNAP_CLIENT_ID": "11111111-aaaa-bbbb-cccc-222222222222", "SNAP_CLIENT_SECRET": "snapsecretvalue_9876", "SNAP_REDIRECT": "https://app.example.test/snap/callback"}
SA = "aaaaaaaa-1111-2222-3333-444444444444"; SB = "bbbbbbbb-1111-2222-3333-444444444444"; SC = "cccccccc-1111-2222-3333-444444444444"; SD = "dddddddd-1111-2222-3333-444444444444"
STOK = {"a": "SNAPaccess_abcdefghijkl", "r": "SNAPrefresh_abcdefghijkl", "e": 9e9, "c": SCFG["SNAP_CLIENT_ID"], "s": SCFG["SNAP_CLIENT_SECRET"]}


class SDeps(Deps):
    def __init__(self, trial=False, taken_snap="", cur="IQD", **k):
        super().__init__(claim="%s|%s|%s|web-demo|%s|snapchat" % (RID, TID, CODE, cur), **k); self.trial = trial; self.taken_snap = taken_snap; self.saved = None; self.cur_updates = []
    def psql(self, sql, v=None):
        if sql.startswith("SELECT coalesce((features->>'trial')::boolean"): self.log.append((sql, dict(v or {}))); return "t" if self.trial else "f"
        if sql.startswith("UPDATE core.tenants SET currency"): self.log.append((sql, dict(v or {}))); self.cur_updates.append(v["c"]); return ""
        if "platform = 'snapchat'" in sql and sql.startswith("SELECT external_id"): self.log.append((sql, dict(v or {}))); return self.taken_snap
        return super().psql(sql, v)
    def save_snap(self, slug, tid, tok, chosen, uid): self.saved = (slug, tid, dict(tok), [dict(a) for a in chosen], uid)


def srun(deps, accts, ex_err=None, cfg=SCFG):
    def ex(c, code):
        if ex_err: raise wl.Stop(ex_err)
        assert code == CODE; return dict(STOK)
    out = []; r = wl.process_one(deps, cfg, out.append, snap_ex=ex, snap_list=lambda tok: ("snapuser1234567890", accts)); return r, out


def acct(i, cur="IQD", name=None): return {"id": "%08x-0000-0000-0000-000000000000" % i, "name": name or "Snap %d" % i, "cur": cur, "st": "ACTIVE", "org": "Org"}


class TS(unittest.TestCase):
    def test_01_snapchat_success_links_and_never_logs_secrets(self):
        d = SDeps(); r, out = srun(d, [acct(1), acct(2)]); self.assertTrue(r); (st, msg, res), = d.finish(); self.assertEqual(st, "done"); self.assertEqual(len(res["linked"]), 2); self.assertIn("خلال دقائق", msg)
        self.assertEqual((d.saved[0], d.saved[1], d.saved[4]), ("web-demo", TID, "snapuser1234567890")); self.assertEqual(d.saved[2]["r"], STOK["r"])
        blob = json.dumps(d.log, ensure_ascii=False) + " ".join(out)
        for secret in (STOK["a"], STOK["r"], SCFG["SNAP_CLIENT_SECRET"], CODE): self.assertNotIn(secret, blob, secret)

    def test_02_currency_mismatch_taken_and_unsupported_are_skipped_with_reasons(self):
        d = SDeps(taken_snap="%08x-0000-0000-0000-000000000000" % 1); r, out = srun(d, [acct(1), acct(2, "USD"), acct(3, "EUR"), acct(4)]); (st, msg, res), = d.finish()
        self.assertEqual(st, "done"); self.assertEqual([a["id"][:8] for a in d.saved[3]], ["00000004"]); self.assertEqual((res["skipped_taken"], res["skipped_currency"], res["skipped_unsupported"]), (1, 1, 1))
        d = SDeps(); srun(d, [acct(2, "USD")]); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("عملته غير IQD", msg); self.assertIsNone(d.saved)

    def test_03_trial_tenant_adopts_currency_of_first_link(self):
        d = SDeps(trial=True, cur="USD"); srun(d, [acct(1), acct(2), acct(3, "USD")]); self.assertEqual(d.cur_updates, ["IQD"]); self.assertEqual([a["cur"] for a in d.saved[3]], ["IQD", "IQD"])
        d = SDeps(trial=False, cur="USD"); srun(d, [acct(1), acct(2)]); self.assertEqual(d.cur_updates, []); (st, msg, _), = d.finish(); self.assertEqual(st, "failed")    # مشترك: العملة ما تتغيّر
        d = Deps(claim="%s|%s|%s|web-demo|USD" % (RID, TID, CODE)); d.psql = (lambda orig: lambda sql, v=None: "t" if sql.startswith("SELECT coalesce((features->>'trial')") else orig(sql, v))(d.psql)
        r, out, ids = run(d, info={"70010000001": ("A", "IQD"), "70010000002": ("B", "IQD")}); self.assertEqual(d.finish()[0][0], "done")                       # تيك توك أيضاً يتبنّى العملة لعميل التجربة

    def test_04_exchange_failure_and_not_configured_and_no_accounts(self):
        d = SDeps(); srun(d, [], ex_err="سناب رفض الرمز (invalid_grant)"); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("رفض الرمز", msg); self.assertIsNone(d.saved)
        d = SDeps(); srun(d, [acct(1)], cfg=CFG); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("غير مفعّل", msg)
        d = SDeps(); srun(d, []); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("حساب إعلاني", msg)

    def test_05_save_failure_is_failed_without_partial(self):
        d = SDeps(); d.save_snap = lambda *a: (_ for _ in ()).throw(wl.Stop("فشل حفظ")); srun(d, [acct(1)]); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("فشل حفظ", msg)

    def test_06_unknown_platform_and_bad_ids_never_touch_provider(self):
        d = Deps(claim="%s|%s|%s|web-demo|IQD|linkedin" % (RID, TID, CODE)); called = []; wl.process_one(d, SCFG, lambda m: None, lambda *a: called.append(1)); self.assertEqual(called, []); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("لسا غير مفعّل", msg)
        d = SDeps(); d.claim = "%s|%s|%s|BAD SLUG|IQD|snapchat" % (RID, TID, CODE); r, out = srun(d, [acct(1)]); self.assertEqual(d.finish()[0][0], "failed"); self.assertIsNone(d.saved)

    def test_07_snap_exchange_and_listing_with_fake_http(self):
        calls = []
        def form(url, data): calls.append((url, dict(data))); return 200, {"access_token": "A" * 20, "refresh_token": "R" * 20, "expires_in": 1800}
        tok = wl.snap_exchange(SCFG, CODE, form); self.assertEqual(calls[0][0], wl.SNAP_TOKEN_URL); self.assertEqual(calls[0][1]["redirect_uri"], SCFG["SNAP_REDIRECT"]); self.assertEqual((tok["a"], tok["c"]), ("A" * 20, SCFG["SNAP_CLIENT_ID"]))
        with self.assertRaises(wl.Stop): wl.snap_exchange(SCFG, CODE, lambda u, d: (400, {"error": "invalid_grant"}))
        def get(url, tk):
            if url.endswith("/me"): return 200, {"me": {"id": "u-1"}}
            if "with_ad_accounts" in url: return 200, {"organizations": [{"organization": {"id": "o1", "name": "Org", "ad_accounts": [{"id": "%08x-0000-0000-0000-000000000000" % 5, "name": "N", "currency": "iqd", "status": "ACTIVE"}, {"id": "bad id!"}]}}]}
            return 404, {}
        uid, a = wl.snap_accounts("tok", get); self.assertEqual((uid, [x["cur"] for x in a]), ("u-1", ["IQD"]))

MCFG = {**SCFG, "META_APP_ID": "1234567890123", "META_APP_SECRET": "metasecretvalue_55667788", "META_REDIRECT": "https://app.example.test/facebook/callback"}
MTOK = "EAAB_long_lived_token_abcdefghijklmnopqrstuvwxyz0123456789"


class MDeps(SDeps):
    def __init__(self, taken_meta="", **k):
        super().__init__(**k); self.claim = self.claim.replace("|snapchat", "|meta"); self.taken_meta = taken_meta; self.saved_meta = None
    def psql(self, sql, v=None):
        if sql.startswith("SELECT external_id FROM core.ad_accounts WHERE platform = 'meta'"): self.log.append((sql, dict(v or {}))); return self.taken_meta
        return super().psql(sql, v)
    def save_meta(self, slug, tid, tok, uid, chosen, pages): self.saved_meta = (slug, tid, tok, uid, [dict(a) for a in chosen], [dict(p) for p in pages])


def ma(i, cur="IQD", status="1", name=None): return {"id": "act_%d" % (1000000 + i), "name": name or "FB %d" % i, "cur": cur, "status": status}


def mrun(deps, accts, pages=None, exp=None, ex_err=None, cfg=MCFG):
    def ex(c, code):
        if ex_err: raise wl.Stop(ex_err)
        assert code == CODE; return MTOK, "1122334455", (exp if exp is not None else 2000000000), list(wl.META_NEED)
    out = []; r = wl.process_one(deps, cfg, out.append, meta_ex=ex, meta_list=lambda tok: (accts, pages if pages is not None else [{"id": "55501", "name": "Page", "ig": "17841400000000000"}])); return r, out


class TMP(unittest.TestCase):
    def test_meta_assets_runs_business_calls_in_parallel_with_same_result_order(self):
        import time as _t, threading
        lock = threading.Lock(); calls = []
        def g(path, q, timeout=30):
            _t.sleep(0.05)
            with lock: calls.append(path)
            if path == "/me/adaccounts": return 200, {"data": [{"id": "act_1000000", "name": "me", "currency": "USD", "account_status": 1}]}
            if path == "/me/businesses": return 200, {"data": [{"id": "5000%02d" % i + "0"} for i in range(12)]}
            if path == "/me/accounts": return 200, {"data": [{"id": "700001", "name": "P", "instagram_business_account": {"id": "88001"}}]}
            if path.endswith("owned_ad_accounts"): return (500, {}) if path.startswith("/5000030/") else (200, {"data": [{"id": "act_2%s" % path[1:7], "name": "o", "currency": "IQD", "account_status": 1}]})
            return 200, {"data": [{"id": "act_1000000", "name": "dup", "currency": "USD", "account_status": 1}]}
        t0 = _t.time(); a, p = wl.meta_assets("tok", g); dt = _t.time() - t0
        self.assertLess(dt, 0.9)                                                         # تسلسلي = 27 نداء × 0.05 ≈ 1.35 ثانية
        self.assertEqual(len(calls), 27); self.assertEqual(a[0]["id"], "act_1000000"); self.assertEqual(a[0]["name"], "me")      # الأول يبقى me/adaccounts (التكرار يتخطى)
        self.assertEqual(len(a), 12); self.assertEqual([x["id"] for x in a[1:3]], ["act_2500000", "act_2500001"])               # ترتيب البزنس ثابت، وبزنس فاشل ما يوقّف غيره
        self.assertEqual(p, [{"id": "700001", "name": "P", "ig": "88001"}])


class TM(unittest.TestCase):
    def test_01_success_links_accounts_and_pages_no_secret_leak(self):
        d = MDeps(); r, out = mrun(d, [ma(1), ma(2)]); (st, msg, res), = d.finish(); self.assertEqual(st, "done"); self.assertEqual((len(res["linked"]), res["pages"]), (2, 1)); self.assertIn("يصلح لحد", msg)
        self.assertEqual((d.saved_meta[0], d.saved_meta[1], d.saved_meta[2], d.saved_meta[3]), ("web-demo", TID, MTOK, "1122334455")); self.assertEqual(d.saved_meta[5][0]["ig"], "17841400000000000")
        blob = json.dumps(d.log, ensure_ascii=False) + " ".join(out)
        for secret in (MTOK, MCFG["META_APP_SECRET"], CODE): self.assertNotIn(secret, blob, secret)

    def test_02_only_active_supported_not_taken_matching_currency(self):
        d = MDeps(taken_meta="act_%d" % 1000001); r, out = mrun(d, [ma(1), ma(2, "USD"), ma(3, "EUR"), ma(4, status="9"), ma(5)]); (st, msg, res), = d.finish()
        self.assertEqual(st, "done"); self.assertEqual([a["id"] for a in d.saved_meta[4]], ["act_1000002", "act_1000005"]); self.assertEqual((res["skipped_taken"], res["skipped_currency"], res["skipped_inactive"], res["skipped_unsupported"]), (1, 0, 1, 1))     # فيسبوك: USD وIQD كلاهما يُربط (عملة الحساب نفسه)
        d = MDeps(); mrun(d, [ma(4, status="9")]); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("غير نشط", msg); self.assertIsNone(d.saved_meta)

    def test_03_trial_adopts_currency(self):
        d = MDeps(trial=True, cur="USD"); mrun(d, [ma(1), ma(2), ma(3, "USD")]); self.assertEqual(d.cur_updates, []); self.assertEqual(len(d.saved_meta[4]), 3)      # فيسبوك ما يغيّر ولا يقيّد عملة الزبون
        d = MDeps(cur="IQD"); mrun(d, [ma(1, "USD")]); (st, _, _), = d.finish(); self.assertEqual(st, "done"); self.assertEqual(len(d.saved_meta[4]), 1); self.assertEqual(d.cur_updates, [])    # زبون دينار + حساب فيسبوك دولار نشط ← يُربط

    def test_04_failures_are_clean(self):
        d = MDeps(); mrun(d, [ma(1)], ex_err="ناقصة صلاحيات بالموافقة: ads_management"); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("ads_management", msg); self.assertIsNone(d.saved_meta)
        d = MDeps(); mrun(d, [ma(1)], cfg=SCFG); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("غير مفعّل", msg)
        d = MDeps(); mrun(d, []); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("حساب إعلاني", msg)
        d = MDeps(); d.save_meta = lambda *a: (_ for _ in ()).throw(wl.Stop("فشل حفظ")); mrun(d, [ma(1)]); (st, msg, _), = d.finish(); self.assertEqual(st, "failed"); self.assertIn("فشل حفظ", msg)

    def test_05_exchange_chain_with_fake_graph(self):
        calls = []
        def g(path, params):
            calls.append((path, dict(params)))
            if path == "/oauth/access_token" and "code" in params: return 200, {"access_token": "SHORTtoken1234567890"}
            if path == "/oauth/access_token": return 200, {"access_token": MTOK, "expires_in": 5183944}
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "expires_at": 2000000000, "scopes": list(wl.META_NEED) + ["email"], "user_id": "1122334455"}}
        tok, uid, exp, sc = wl.meta_exchange(MCFG, CODE, g, now=lambda: 1.7e9); self.assertEqual((tok, uid, exp), (MTOK, "1122334455", 2000000000))
        self.assertEqual(calls[0][1]["redirect_uri"], MCFG["META_REDIRECT"]); self.assertEqual(calls[1][1]["grant_type"], "fb_exchange_token"); self.assertEqual(calls[2][1]["access_token"], "1234567890123|" + MCFG["META_APP_SECRET"])
        def short(path, params): return g(path, params) if path != "/debug_token" else (200, {"data": {"is_valid": True, "expires_at": 1.7e9 + 3600, "scopes": list(wl.META_NEED), "user_id": "1122334455"}})
        with self.assertRaises(wl.Stop) as c: wl.meta_exchange(MCFG, CODE, short, now=lambda: 1.7e9)
        self.assertIn("قصير", str(c.exception))
        def noscope(path, params): return g(path, params) if path != "/debug_token" else (200, {"data": {"is_valid": True, "expires_at": 0, "scopes": ["ads_read"], "user_id": "1122334455"}})
        with self.assertRaises(wl.Stop) as c: wl.meta_exchange(MCFG, CODE, noscope)
        self.assertIn("ads_management", str(c.exception)); self.assertIn("pages_read_engagement", str(c.exception))
        with self.assertRaises(wl.Stop): wl.meta_exchange(MCFG, CODE, lambda p, q: (400, {"error": {"message": "bad code"}}))
        self.assertEqual(wl.meta_exchange(MCFG, CODE, lambda p, q: g(p, q) if p != "/debug_token" else (200, {"data": {"is_valid": True, "expires_at": 0, "scopes": list(wl.META_NEED), "user_id": "1122334455"}}))[2], 0)   # توكن بلا انتهاء مقبول

    def test_06_assets_listing_merges_businesses_dedupes_and_pages(self):
        def g(path, q):
            assert q["access_token"] == "tok"
            if path == "/me/adaccounts":
                if "after" in q: return 200, {"data": [{"id": "act_1000002", "name": "B", "currency": "USD", "account_status": 1}]}
                return 200, {"data": [{"id": "act_1000001", "name": "A", "currency": "iqd", "account_status": 1}, {"id": "bad"}], "paging": {"cursors": {"after": "c2"}, "next": "x"}}
            if path == "/me/businesses": return 200, {"data": [{"id": "900001"}]}
            if path == "/900001/owned_ad_accounts": return 200, {"data": [{"id": "act_1000001", "name": "A", "currency": "IQD", "account_status": 1}, {"id": "act_1000003", "name": "C", "currency": "IQD", "account_status": 9}]}
            if path == "/900001/client_ad_accounts": return 500, {}
            if path == "/me/accounts": return 200, {"data": [{"id": "55501", "name": "P1", "instagram_business_account": {"id": "1784"}}, {"id": "x"}]}
            return 404, {}
        a, p = wl.meta_assets("tok", g); self.assertEqual(sorted(x["id"] for x in a), ["act_1000001", "act_1000002", "act_1000003"]); self.assertEqual([x["cur"] for x in a if x["id"] == "act_1000001"], ["IQD"])
        self.assertEqual(p, [{"id": "55501", "name": "P1", "ig": "1784"}])



# ---------- ربط فيسبوك بالمشاركة (هجرة 93) ----------
ATOK = "AGENCYTOKEN_abcdefghijklmnopqrstuvwxyz"; SHID = "99999999-8888-7777-6666-555555555555"


class ShDeps:
    def __init__(self, link=False, auto=False, cur="IQD", taken="", ptaken="", trial=False, pages=("109876543210",)):
        self.link = link; self.auto = auto; self.cur = cur; self.taken = taken; self.ptaken = ptaken; self.trial = trial; self.pages = list(pages); self.log = []; self.saved = None; self.fin = []; self.alerts = []; self.sweeps = 0
    def row(self): return json.dumps({"share_id": SHID, "tenant_id": TID, "account_id": "act_1234567890123", "page_ids": self.pages, "slug": "web-demo", "currency": self.cur, "name": "Acme", "auto": self.auto, **getattr(self, "extra", {})})
    def psql(self, sql, v=None):
        v = dict(v or {}); self.log.append((sql, v))
        if sql.startswith("UPDATE web.fb_shares SET status = 'failed'"): self.sweeps += 1; return ""
        if sql.startswith("UPDATE web.fb_shares s SET status = 'linking'"): return self.row() if self.link else ""
        if sql.startswith("UPDATE web.fb_shares s SET status = 'checking'"): return "" if self.link else self.row()
        if sql.startswith("UPDATE web.fb_shares SET status = :'st'"): self.fin.append((v["st"], v["msg"], json.loads(v["res"]) if v.get("res") else None)); return ""
        if sql.startswith("INSERT INTO web.chat_messages"): self.alerts.append(v); return ""
        if sql.startswith("SELECT external_id FROM core.ad_accounts"): return self.taken
        if sql.startswith("SELECT page_id FROM core.pages"): return self.ptaken
        if "FROM core.tenants WHERE tenant_id" in sql and "trial" in sql: return "t\n" if self.trial else "f\n"
        if sql.startswith("UPDATE core.tenants SET currency"): self.cur = v["c"]; return ""
        return ""
    def save_meta(self, slug, tid, tok, uid, chosen, pages): self.saved = (slug, tid, tok, uid, [dict(a) for a in chosen], [dict(p) for p in pages])


SCFG2 = {"FB_AGENCY_TOKEN": ATOK, "FB_AGENCY_UID": "10000123456789", "FB_AGENCY_EXPIRES": "2000000000"}


def fgraph(acct_status="1", cur="IQD", pages=None, acct_ok=True, seen=None, promote=None, promote_err=False):
    pages = {"109876543210": {"id": "109876543210", "name": "My Page", "instagram_business_account": {"id": "17841400000000001"}}} if pages is None else pages
    def g(path, q, timeout=30):
        if seen is not None: seen.append((path, dict(q)))
        assert q["access_token"] == ATOK
        if path == "/act_1234567890123": return (200, {"id": "act_1234567890123", "name": "Acme Ads", "currency": cur, "account_status": int(acct_status)}) if acct_ok else (400, {"error": {"message": "Unsupported get request " + ATOK}})
        if path.endswith("/promote_pages"):
            if promote_err: raise RuntimeError("graph down " + ATOK[:3])
            return (200, {"data": promote}) if promote is not None else (403, {"error": {"message": "no"}})
        pid = path[1:]
        return (200, pages[pid]) if pid in pages else (403, {"error": {"message": "no"}})
    return g


class TShare(unittest.TestCase):
    def go(self, d, g=None, cfg=SCFG2, now=lambda: 1.7e9):
        out = []; r = wl.process_share(d, cfg, out.append, g or fgraph(), now); return r, out

    def test_01_idle_returns_false_and_sweeps(self):
        d = ShDeps(); d.row = lambda: ""; r, _ = self.go(d); self.assertFalse(r); self.assertEqual(d.sweeps, 1)

    def test_02_check_ok_waits_for_owner_and_alerts_admin_without_token(self):
        d = ShDeps(); r, out = self.go(d); self.assertTrue(r); (st, msg, res), = d.fin
        self.assertEqual((st, res["account"]["cur"], [p["id"] for p in res["pages"]]), ("awaiting", "IQD", ["109876543210"])); self.assertIsNone(d.saved)
        self.assertEqual(len(d.alerts), 1); self.assertIn("fb-approve --id 99999999", d.alerts[0]["body"]); self.assertEqual(d.alerts[0]["slug"], "mohm")
        blob = json.dumps(d.log, ensure_ascii=False) + " ".join(out)
        for secret in (ATOK, SCFG2["FB_AGENCY_UID"]): self.assertNotIn(secret, blob)

    def test_03_auto_tenant_goes_straight_to_approved_no_alert(self):
        d = ShDeps(auto=True); self.go(d); (st, msg, res), = d.fin; self.assertEqual(st, "approved"); self.assertEqual(d.alerts, []); self.assertIsNone(d.saved)

    def test_04_approved_row_links_with_agency_token_and_marks_done(self):
        d = ShDeps(link=True); self.go(d); (st, msg, res), = d.fin; self.assertEqual(st, "done"); self.assertIn("انربط", msg)
        self.assertEqual((d.saved[0], d.saved[1], d.saved[2], d.saved[3]), ("web-demo", TID, ATOK, "10000123456789")); self.assertEqual(d.saved[4], [{"id": "act_1234567890123", "name": "Acme Ads", "cur": "IQD"}]); self.assertEqual(d.saved[5], [{"id": "109876543210", "name": "My Page", "ig": "17841400000000001"}])
        self.assertNotIn(ATOK, json.dumps(d.fin, ensure_ascii=False))

    def test_05_account_not_shared_inactive_unsupported_or_wrong_currency_fail_clean(self):
        for kw, frag in ((dict(acct_status="2"), "غير نشط"), (dict(cur="EUR"), "غير مدعومة")):
            d = ShDeps(); self.go(d, fgraph(**kw)); (st, msg, _), = d.fin; self.assertEqual(st, "failed", kw); self.assertIn(frag, msg); self.assertNotIn(ATOK, msg); self.assertEqual(d.alerts, [])
        d = ShDeps(cur="IQD"); self.go(d, fgraph(cur="USD")); (st, msg, _), = d.fin; self.assertEqual(st, "awaiting"); self.assertNotIn("غير عملة حسابك", msg)      # زبون دينار + حساب دولار: مقبول
        d = ShDeps(cur="USD", trial=True); self.go(d, fgraph(cur="IQD")); (st, _, _), = d.fin; self.assertEqual(st, "awaiting"); self.assertEqual(d.cur, "USD")   # التحقق ما يغيّر عملة التجربة (ما commit)
        d = ShDeps(link=True, cur="USD", trial=True); self.go(d, fgraph(cur="IQD")); (st, _, _), = d.fin; self.assertEqual(st, "done"); self.assertEqual(d.cur, "USD")        # فيسبوك لا يغيّر عملة الزبون حتى عند الربط الفعلي

    def test_05b_graph_failure_detail_goes_to_log_not_to_client(self):
        d = ShDeps(); out = []
        g = lambda path, q, timeout=30: (400, {"error": {"code": 100, "error_subcode": 33, "message": "Unsupported get request " + ATOK}})
        wl.process_share(d, SCFG2, out.append, g, lambda: 1.7e9); (st, msg, _), = d.fin; log = " ".join(out)
        self.assertEqual(st, "awaiting"); self.assertIn("code=100 sub=33", log); self.assertNotIn(ATOK, log + msg); self.assertNotIn("code=100", msg)       # v40: غير مقروء = ينتظر قبول الدعوة (مو فشل)

    def test_05c_not_shared_waits_for_invite_alerts_owner_once_rechecks_and_expires(self):
        d = ShDeps(); out = []; wl.process_share(d, SCFG2, out.append, fgraph(acct_ok=False), lambda: 1.7e9); (st, msg, res), = d.fin
        self.assertEqual((st, res["invite"], res["alerted"]), ("awaiting", True, False)); self.assertIn("بانتظار مشاركتك الحساب معنا", msg); self.assertIn("الشركاء", msg); self.assertNotIn(ATOK, json.dumps(d.fin, ensure_ascii=False) + " ".join(out))
        self.assertEqual(d.alerts, [])                                                                                                                       # أول دقايق: العميل غالباً يشارك الحين، ما نزعج المالك
        d = ShDeps(); d.extra = {"invite": True, "age_s": 700}; wl.process_share(d, SCFG2, lambda m: None, fgraph(acct_ok=False), lambda: 1.7e9); self.assertTrue(d.fin[0][2]["alerted"])
        (al,) = d.alerts; self.assertIn("لسا ما ظهر عندنا", al["body"]); self.assertIn("ما في دعوة تنقبل", al["body"]); self.assertIn("1234567890123", al["body"]); self.assertEqual(al["slug"], "mohm"); self.assertNotIn(ATOK, al["body"])
        d = ShDeps(); d.extra = {"invite": True, "alerted": True, "age_s": 3600}; wl.process_share(d, SCFG2, lambda m: None, fgraph(acct_ok=False), lambda: 1.7e9); self.assertEqual(d.fin[0][0], "awaiting"); self.assertEqual(d.alerts, [])   # مرة وحدة فقط
        d = ShDeps(auto=True); d.extra = {"invite": True, "age_s": 3600}; wl.process_share(d, SCFG2, lambda m: None, fgraph(), lambda: 1.7e9); self.assertEqual(d.fin[0][0], "approved"); self.assertNotIn("invite", d.fin[0][2]); self.assertEqual(d.alerts, [])   # انقبلت: يكمل المسار العادي
        d = ShDeps(); d.extra = {"invite": True, "age_s": 25 * 3600}; wl.process_share(d, SCFG2, lambda m: None, fgraph(acct_ok=False), lambda: 1.7e9); (st, msg, _), = d.fin; self.assertEqual(st, "expired"); self.assertIn("24 ساعة", msg); self.assertEqual(d.alerts, [])
        d = ShDeps(link=True); wl.process_share(d, SCFG2, lambda m: None, fgraph(acct_ok=False), lambda: 1.7e9); (st, msg, _), = d.fin; self.assertEqual(st, "failed"); self.assertIsNone(d.saved)                      # أثناء الربط الفعلي: فشل صريح مو انتظار
        self.assertIn("q.status = 'awaiting'", wl.SHARE_CLAIM_CHECK_SQL); self.assertIn('{\"invite\": true}', wl.SHARE_CLAIM_CHECK_SQL); self.assertIn("interval '2 minutes'", wl.SHARE_CLAIM_CHECK_SQL); self.assertIn("'invite'", wl._SHARE_ROW); self.assertIn("'age_s'", wl._SHARE_ROW); self.assertIn("'alerted'", wl._SHARE_ROW)

    def test_06_taken_account_and_pages_rules(self):
        d = ShDeps(taken="act_1234567890123\nact_9"); self.go(d); (st, msg, _), = d.fin; self.assertEqual(st, "failed"); self.assertIn("مربوط أصلاً", msg); self.assertIsNone(d.saved)
        d = ShDeps(ptaken="109876543210"); self.go(d); (st, msg, res), = d.fin; self.assertEqual((st, res["pages"]), ("awaiting", [])); self.assertTrue(res["notes"])
        d = ShDeps(pages=["109876543210", "209876543210"]); self.go(d); (st, msg, res), = d.fin; self.assertEqual([p["id"] for p in res["pages"]], ["109876543210"]); self.assertIn("ما انقرت", res["notes"][0])   # صفحة غير مشاركة تُتخطى
        d = ShDeps(link=True, pages=[]); self.go(d); (st, msg, _), = d.fin; self.assertEqual(st, "done"); self.assertIn("لازم صفحة", msg)

    def test_06b_pages_are_auto_discovered_from_promote_pages(self):
        pr = [{"id": "209876543210", "name": "صفحة <b>ثانية</b>", "instagram_business_account": {"id": "17841400000000009"}}, {"id": "109876543210", "name": "dup"}, {"id": "bad", "name": "x"}, {"id": "309876543210", "name": "taken"}]
        d = ShDeps(pages=(), ptaken="309876543210"); self.go(d, fgraph(promote=pr)); (st, msg, res), = d.fin; self.assertEqual(st, "awaiting")                           # العميل ما كتب صفحة: نلقاها لحالنا
        self.assertEqual([p["id"] for p in res["pages"]], ["209876543210", "109876543210"]); self.assertTrue(any("مربوطة بحساب ثاني" in n for n in res["notes"]))
        d = ShDeps(link=True, pages=()); self.go(d, fgraph(promote=pr[:2])); self.assertEqual([p["id"] for p in d.saved[5]], ["209876543210", "109876543210"]); self.assertEqual(d.saved[5][0]["ig"], "17841400000000009")
        d = ShDeps(pages=("109876543210",)); self.go(d, fgraph(promote=pr[:1])); (st, _, res), = d.fin; self.assertEqual([p["id"] for p in res["pages"]], ["109876543210", "209876543210"])      # الصفحة المكتوبة + المكتشفة بدون تكرار
        many = [{"id": "5%011d" % i, "name": "p%d" % i} for i in range(12)]; d = ShDeps(pages=()); self.go(d, fgraph(promote=many)); self.assertEqual(len(d.fin[0][2]["pages"]), 5)           # سقف 5
        for kw in (dict(promote=None), dict(promote_err=True)):                                                                                                      # فشل الاكتشاف ما يفشّل الربط
            d = ShDeps(pages=()); self.go(d, fgraph(**kw)); (st, msg, res), = d.fin; self.assertEqual((st, res["pages"]), ("awaiting", [])); self.assertNotIn(ATOK, json.dumps(d.fin, ensure_ascii=False))

    def test_07_missing_or_expired_agency_token_refuses_without_calling_graph(self):
        for cfg, frag in (({}, "متوقف مؤقتاً"), ({**SCFG2, "FB_AGENCY_EXPIRES": "1600000000"}, "تجديد"), ({**SCFG2, "FB_AGENCY_UID": "abc"}, "متوقف مؤقتاً")):
            d = ShDeps(); seen = []; self.go(d, fgraph(seen=seen), cfg=cfg); (st, msg, _), = d.fin; self.assertEqual(st, "failed"); self.assertIn(frag, msg); self.assertEqual(seen, [])
        d = ShDeps(); seen = []; self.go(d, fgraph(seen=seen), cfg={**SCFG2, "FB_AGENCY_EXPIRES": "0"}); self.assertEqual(d.fin[0][0], "awaiting")                       # بلا تاريخ انتهاء مقبول

    def test_08_unexpected_error_is_clean_and_never_leaks(self):
        def boom(path, q, timeout=30): raise RuntimeError("secret " + ATOK)
        d = ShDeps(); r, out = self.go(d, boom); (st, msg, _), = d.fin; self.assertEqual(st, "failed"); self.assertNotIn(ATOK, msg + " ".join(out)); self.assertTrue(r)
        d = ShDeps(link=True); d.save_meta = lambda *a: (_ for _ in ()).throw(wl.Stop("فشل حفظ")); self.go(d); (st, msg, _), = d.fin; self.assertEqual(st, "failed"); self.assertIn("فشل حفظ", msg)

    def test_09_bad_claim_rows_are_ignored(self):
        d = ShDeps(); d.row = lambda: "not json"; r, out = self.go(d); self.assertTrue(r); self.assertEqual(d.fin, [])
        d = ShDeps(); d.row = lambda: json.dumps({"share_id": "x"}); r, out = self.go(d); self.assertTrue(r); self.assertEqual(d.fin, [])
        d = ShDeps(); d.row = lambda: json.dumps({"share_id": SHID, "tenant_id": "bad", "account_id": "act_1234567890123", "page_ids": []}); self.go(d); self.assertEqual(d.fin[0][0], "failed")
class TIgField(unittest.TestCase):
    def test_instagram_id_from_business_account_then_connected_account_then_none(self):
        self.assertEqual(wl._ig_id({"instagram_business_account": {"id": "17841"}}), "17841")
        self.assertEqual(wl._ig_id({"connected_instagram_account": {"id": "17842"}}), "17842")                       # الربط من إعدادات الصفحة
        self.assertEqual(wl._ig_id({"instagram_business_account": {"id": "1"}, "connected_instagram_account": {"id": "2"}}), "1")
        for bad in ({}, {"instagram_business_account": None}, {"connected_instagram_account": "x"}, None): self.assertEqual(wl._ig_id(bad), "")


    def test_ig_fallback_edges_first_hit_wins_errors_ignored(self):
        calls = []
        def mk(res):
            def call(path, params):
                calls.append(path); r = res.get(path.split("/")[-1]); return r if r is not None else (400, {})
            return call
        self.assertEqual(wl._ig_fallback(mk({"instagram_accounts": (200, {"data": [{"id": "17841400000000001"}]})}), "T", "123456"), "17841400000000001")
        self.assertEqual(wl._ig_fallback(mk({"page_backed_instagram_accounts": (200, {"data": [{"id": "17841400000000002"}]})}), "T", "123456"), "17841400000000002")      # ثاني حافة
        self.assertEqual(wl._ig_fallback(mk({}), "T", "123456"), "")                                                                                                       # لا شي = فاضي
        self.assertEqual(wl._ig_fallback(mk({"instagram_accounts": (200, {"data": [{"id": "x<script>"}]})}), "T", "123456"), "")                                          # معرّف غير رقمي مرفوض
        def boom(path, params): raise RuntimeError("net")
        self.assertEqual(wl._ig_fallback(boom, "T", "123456"), "")                                                                                                         # الاستثناء ما يكسر الربط

class TProbe(unittest.TestCase):
    """v80: فحص «يقدر ينشئ حملة؟» (validate_only). perm فقط لنقص الصلاحية الصريح؛ غير هيك unknown/account/token وما يمنع عميل."""
    ER = lambda c, m, sub=None, st=400: (st, {"error": {"code": c, "error_subcode": sub, "message": m}})

    def test_01_classify_table(self):
        C = wl.classify_probe
        self.assertEqual(C(200, {"success": True})[0], "ok")
        self.assertEqual(C(200, {"id": "123"})[0], "created"); self.assertIn("validate_only", C(200, {"id": "123"})[1])
        self.assertEqual(C(200, {})[0], "unknown")
        self.assertEqual(C(400, {"error": {"code": 200, "message": "(#200) Ad account owner has NOT grant ads_management or ads_read permission"}})[0], "perm")
        self.assertEqual(C(403, {"error": {"code": 10, "message": "Application does not have permission for this action"}})[0], "perm")
        self.assertEqual(C(400, {"error": {"code": 294, "message": "Managing advertisements requires the extended permission ads_management"}})[0], "perm")
        self.assertEqual(C(400, {"error": {"code": 100, "message": "Permissions error: needs ads_management"}})[0], "perm")        # بالنص حتى لو الكود غير معروف
        self.assertEqual(C(400, {"error": {"code": 100, "error_subcode": 1885316, "message": "x"}})[0], "account")
        self.assertEqual(C(400, {"error": {"code": 100, "message": "Ad account is disabled: UNSETTLED"}})[0], "account")
        self.assertEqual(C(400, {"error": {"code": 190, "message": "Error validating access token"}})[0], "token")
        for st, j in ((400, {"error": {"code": 17, "message": "rate limit"}}), (500, {"error": {"code": 1, "message": "x"}}), (429, {}), (-1, {}), (400, {"error": {"code": 100, "message": "Invalid parameter foo"}}), (400, "junk"), (400, {})):
            self.assertEqual(wl.classify_probe(st, j)[0], "unknown", (st, j))

    def test_02_probe_sends_validate_only_with_token_in_body_and_never_leaks_it(self):
        calls = []
        def post(path, params, timeout=30):
            calls.append((path, dict(params))); return 400, {"error": {"code": 200, "message": "(#200) NOT grant ads_management %s" % TOKEN}}
        st, det = wl.meta_probe("act_3007113012883132", TOKEN, post)
        self.assertEqual(st, "perm"); self.assertNotIn(TOKEN, det); self.assertEqual(len(calls), 1)
        path, q = calls[0]; self.assertEqual(path, "/act_3007113012883132/campaigns")
        self.assertEqual(q["execution_options"], '["validate_only"]'); self.assertEqual(q["status"], "PAUSED"); self.assertEqual(q["access_token"], TOKEN)

    def test_03_probe_retries_once_when_budget_sharing_flag_required(self):
        calls = []
        def post(path, params, timeout=30):
            calls.append(dict(params))
            if "is_adset_budget_sharing_enabled" not in params: return 400, {"error": {"code": 100, "message": "Must specify True or False in is_adset_budget_sharing_enabled field"}}
            return 200, {"success": True}
        self.assertEqual(wl.meta_probe("act_30071130", TOKEN, post)[0], "ok"); self.assertEqual(len(calls), 2); self.assertTrue(all(c["execution_options"] == '["validate_only"]' for c in calls))

    def test_03b_probe_retries_on_subcode_4834011_with_generic_message(self):
        calls = []
        def post(path, params, timeout=30):
            calls.append(dict(params))
            if "is_adset_budget_sharing_enabled" not in params: return 400, {"error": {"code": 100, "error_subcode": 4834011, "message": "Invalid parameter"}}
            return 200, {"success": True}
        self.assertEqual(wl.meta_probe("act_30071130", TOKEN, post)[0], "ok"); self.assertEqual(len(calls), 2)

    def test_04_probe_refuses_bad_inputs_without_calling_graph(self):
        def post(*a, **k): raise AssertionError("must not call")
        for acct, tok in (("act_1", TOKEN), ("bad", TOKEN), ("act_30071130", "short"), ("", ""), (None, None)): self.assertEqual(wl.meta_probe(acct, tok, post)[0], "unknown")

    def test_05_created_response_is_reported_loudly(self):
        self.assertEqual(wl.meta_probe("act_30071130", TOKEN, lambda p, q, timeout=30: (200, {"id": "555"}))[0], "created")

class THealth(unittest.TestCase):
    """v80b: فحص بمرحلتين (قراءة ثم validate_only) + فحص دوري يكتب الحالة وينبّه العميل والمالك مرة وحدة عند التحول لحالة سيئة."""
    A, TOK_, UID = "act_3007113012883132", "EAAH" + "t" * 40, "10000123456789"
    OK = lambda c: (200, {"id": "3007113012883132", "account_status": 1})
    NOACC = (403, {"error": {"code": 200, "message": "(#200) Ad account owner has NOT grant ads_management or ads_read permission"}})
    NOOBJ = (400, {"error": {"code": 100, "error_subcode": 33, "message": "Unsupported get request. Object does not exist"}})

    def test_01_meta_check_stages(self):
        T = self.TOK_; get_ok = lambda p, q, timeout=30: (200, {"id": "3007113012883132", "account_status": 1}); post_ok = lambda p, q, timeout=30: (200, {"success": True})
        post_perm = lambda p, q, timeout=30: (400, {"error": {"code": 200, "message": "(#200) NOT grant ads_management"}}); boom = lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not post"))
        self.assertEqual(wl.meta_check(self.A, T, 1, get_ok, boom)[0], "ok")                          # المستوى 1: قراءة فقط، ما يستدعي POST
        self.assertEqual(wl.meta_check(self.A, T, 2, get_ok, post_ok)[0], "ok")
        self.assertEqual(wl.meta_check(self.A, T, 2, get_ok, post_perm)[0], "perm")
        self.assertEqual(wl.meta_check(self.A, T, 2, lambda *a, **k: self.NOACC, boom)[0], "noaccess")      # الحالة الحقيقية لعلي: مو مشارك أصلاً
        self.assertEqual(wl.meta_check(self.A, T, 2, lambda *a, **k: self.NOOBJ, boom)[0], "noaccess")
        self.assertEqual(wl.meta_check(self.A, T, 2, lambda *a, **k: (200, {"id": "3007113012883132", "account_status": 3}), boom)[0], "account")
        self.assertEqual(wl.meta_check(self.A, T, 1, lambda *a, **k: (400, {"error": {"code": 190, "message": "bad token"}}), boom)[0], "token")
        for r in ((-1, {}), (500, {}), (429, {}), (400, {"error": {"code": 17, "message": "limit"}}), (400, {"error": {"code": 100, "message": "Invalid parameter x"}}), (200, {"id": "999"})):
            self.assertEqual(wl.meta_check(self.A, T, 2, lambda *a, _r=r, **k: _r, boom)[0], "unknown", r)
        st, det = wl.meta_check(self.A, T, 2, lambda *a, **k: (403, {"error": {"code": 200, "message": "x " + T}}), boom); self.assertNotIn(T, det)
        for bad in ("bad", "act_1", ""): self.assertEqual(wl.meta_check(bad, T, 2, boom, boom)[0], "unknown")

    class HD:
        def __init__(self, rows): self.rows = rows; self.up = []; self.alerts = []
        def psql(self, sql, v=None):
            v = dict(v or {})
            if sql.startswith("SELECT coalesce(jsonb_agg(q.x)"): self.sel = v; return json.dumps(self.rows)
            if sql.startswith("INSERT INTO web.meta_health"): self.up.append(v); return ""
            if sql.startswith("INSERT INTO web.chat_messages"): self.alerts.append(v); return ""
            return ""

    def run_h(self, rows, level, get, post=None, **cfgx):
        d = self.HD(rows); cfg = {"FB_AGENCY_TOKEN": self.TOK_, "FB_AGENCY_UID": self.UID, "META_PROBE": str(level), **cfgx}; out = []
        n = wl.process_health(d, cfg, out.append, get, post or (lambda *a, **k: (200, {"success": True})), sleep=None); return d, n, out

    def test_02_sweep_off_by_default_and_level_gates(self):
        row = {"acct": self.A, "tid": TID, "slug": "ali", "name": "علي", "prev": None}
        def get(*a, **k): raise AssertionError("must not call graph when off")
        d, n, out = self.run_h([row], 0, get); self.assertEqual((n, d.up), (0, []))
        d, n, out = self.run_h([row], 1, lambda p, q, timeout=30: (200, {"id": "3007113012883132", "account_status": 1}), lambda *a, **k: (_ for _ in ()).throw(AssertionError("level1 must not post")))
        self.assertEqual((n, d.up[0]["st"], d.up[0]["acct"], d.alerts), (1, "ok", self.A, [])); self.assertEqual(d.sel, {"eu": "fb_" + self.UID})

    def test_03_transition_to_bad_alerts_client_and_owner_once_then_silent(self):
        row = {"acct": self.A, "tid": TID, "slug": "ali", "name": "علي", "prev": "ok"}; get = lambda *a, **k: self.NOACC
        d, n, out = self.run_h([row], 2, get); self.assertEqual(d.up[0]["st"], "noaccess"); self.assertEqual(len(d.alerts), 2)
        self.assertEqual(d.alerts[0]["slug"], "ali"); self.assertIn("مو مشارك", d.alerts[0]["body"]); self.assertIn("3007113012883132", d.alerts[0]["body"]); self.assertIn("تحكم كامل", d.alerts[0]["body"])
        self.assertEqual(d.alerts[1]["slug"], "mohm"); self.assertNotIn(self.TOK_, json.dumps(d.alerts) + json.dumps(d.up))
        d, n, out = self.run_h([{**row, "prev": "noaccess"}], 2, get); self.assertEqual((d.up[0]["st"], d.alerts), ("noaccess", []))      # ما يعيد التنبيه لنفس الحالة
        d, n, out = self.run_h([{**row, "prev": "perm"}], 2, get); self.assertEqual(d.alerts, [])                                          # perm ثم noaccess: لسا سيئة
        d, n, out = self.run_h([{**row, "prev": None}], 2, get); self.assertEqual(len(d.alerts), 2)                                       # أول فحص وسيئ: ينبّه
        d, n, out = self.run_h([row], 2, lambda *a, **k: (-1, {})); self.assertEqual((d.up[0]["st"], d.alerts), ("unknown", []))          # غير محسوم ما ينبّه ولا يمنع

    def test_04_created_stops_everything_and_alerts_owner(self):
        rows = [{"acct": self.A, "tid": TID, "slug": "ali", "name": "x", "prev": None}, {"acct": "act_5551234567", "tid": TID, "slug": "b", "name": "y", "prev": None}]; calls = []
        def post(p, q, timeout=30): calls.append(p); return 200, {"id": "777"}
        d, n, out = self.run_h(rows, 2, lambda p, q, timeout=30: (200, {"id": p[5:] if False else p.strip("/")[4:] and p.strip("/").replace("act_", ""), "account_status": 1}), post)
        self.assertEqual((len(calls), d.up), (1, [])); self.assertEqual(len(d.alerts), 1); self.assertIn("fb-perm-level", d.alerts[0]["body"]); self.assertTrue(any("STOPPED" in o for o in out))

    def test_05_bad_rows_skipped_and_token_missing_raises(self):
        d, n, out = self.run_h([{"acct": "bad", "tid": TID, "slug": "x"}, {"acct": self.A, "tid": "nope", "slug": "x"}], 2, lambda *a, **k: self.NOACC); self.assertEqual((n, d.up), (0, []))
        with self.assertRaises(wl.Stop): wl.process_health(self.HD([]), {"META_PROBE": "2"}, print, None, None)
        d = self.HD([]); d.psql = lambda sql, v=None: (_ for _ in ()).throw(RuntimeError("db"))
        self.assertEqual(wl.process_health(d, {"FB_AGENCY_TOKEN": self.TOK_, "FB_AGENCY_UID": self.UID, "META_PROBE": "1"}, lambda m: None), 0)

class TAssignAgency(unittest.TestCase):
    """v131: تعيين شخص الوكالة تلقائياً على الحساب/الصفحات المشاركة (best-effort، ما يفشّل الربط)."""
    ACCT = "act_1185788763836571"

    def graph(self, in_client=True):
        def g(path, q, timeout=30):
            if path == "/me/businesses": return 200, {"data": [{"id": "111111"}, {"id": "902995544761908"}]}
            if path == "/me/business_users": return 200, {"data": [{"id": "122360652998194750", "business": {"id": "902995544761908"}}]}
            if path == "/902995544761908/client_ad_accounts": return 200, {"data": [{"id": self.ACCT}] if in_client else []}
            return 200, {"data": []}
        return g

    def test_01_assigns_account_and_pages_with_business_user(self):
        posts = []
        def post(path, params, timeout=30): posts.append((path, dict(params))); return 200, {"success": True}
        st, note = wl.assign_agency_user(self.graph(), post, TOKEN, self.ACCT, ["109876543210987", "bad"])
        self.assertEqual(st, "ok"); self.assertEqual([p[0] for p in posts], ["/%s/assigned_users" % self.ACCT, "/109876543210987/assigned_users"])
        self.assertEqual(posts[0][1]["user"], "122360652998194750"); self.assertEqual(posts[0][1]["business"], "902995544761908"); self.assertIn("ADVERTISE", posts[0][1]["tasks"])

    def test_02_skip_when_account_not_in_agency_business(self):
        def post(*a, **k): raise AssertionError("must not post")
        self.assertEqual(wl.assign_agency_user(self.graph(False), post, TOKEN, self.ACCT)[0], "skip")

    def test_03_failure_is_reported_not_raised(self):
        self.assertEqual(wl.assign_agency_user(self.graph(), lambda *a, **k: (400, {"error": {"code": 200}}), TOKEN, self.ACCT)[0], "fail")
        def boom(*a, **k): raise RuntimeError("x")
        self.assertEqual(wl.assign_agency_user(self.graph(), boom, TOKEN, self.ACCT)[0], "fail")


class TShareProbe(unittest.TestCase):
    """v80b: مع META_PROBE=2 الربط بالمشاركة يتحقق من الإنشاء؛ بدونه (الافتراضي) السلوك القديم حرفياً."""
    def go(self, d, post, cfg):
        out = []; wl.process_share(d, cfg, out.append, fgraph(), lambda: 1.7e9, post); return out

    def test_01_perm_keeps_request_waiting_with_steps_and_never_links(self):
        perm = lambda p, q, timeout=30: (400, {"error": {"code": 200, "message": "(#200) Ad account owner has NOT grant ads_management"}})
        for link in (False, True):
            d = ShDeps(link=link, auto=True); self.go(d, perm, {**SCFG2, "META_PROBE": "2"}); (st, msg, res), = d.fin
            self.assertEqual(st, "failed" if link else "awaiting", link); self.assertIn("تحكم كامل", msg); self.assertIsNone(d.saved)      # مرحلة الربط (بعد الموافقة): يفشل بوضوح، ما ينربط
            if not link: self.assertTrue(res.get("invite"))                                                                             # مرحلة الفحص: ينتظر ويُعاد فحصه كل دقيقتين

    def test_02_ok_unknown_and_level_below_2_behave_as_before(self):
        boom = lambda p, q, timeout=30: (_ for _ in ()).throw(AssertionError("must not post"))
        for lvl in ("0", "1", "", "x"):
            d = ShDeps(auto=True); self.go(d, boom, {**SCFG2, "META_PROBE": lvl}); (st, _, _), = d.fin; self.assertEqual(st, "approved", lvl)
        for post in (lambda p, q, timeout=30: (200, {"success": True}), lambda p, q, timeout=30: (-1, {}), lambda p, q, timeout=30: (400, {"error": {"code": 100, "message": "Invalid parameter"}})):
            d = ShDeps(auto=True); self.go(d, post, {**SCFG2, "META_PROBE": "2"}); (st, _, _), = d.fin; self.assertEqual(st, "approved")



if __name__ == "__main__": unittest.main()