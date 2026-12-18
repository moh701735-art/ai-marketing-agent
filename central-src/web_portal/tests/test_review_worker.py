# -*- coding: utf-8 -*-
import hashlib, importlib.util, json, os, sys, time, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT; sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("wa_rv", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(spec); spec.loader.exec_module(wa)
from service import launch as L
UID, TID = "b0000000-0000-0000-0000-000000000001", "a0000000-0000-0000-0000-000000000001"
SRC1, SRC2, SRC3 = "11111111-0000-0000-0000-000000000001", "11111111-0000-0000-0000-000000000002", "11111111-0000-0000-0000-000000000003"
NEWA, PAUSEA = "22222222-0000-0000-0000-000000000001", "22222222-0000-0000-0000-000000000002"
TT = {"id": "7593807340588253185", "name": "tt", "currency": "IQD"}
TP_PLAN, _e = L.build_plan({"objective": "whatsapp", "codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "whatsapp": "07701234567", "name": "عبايه"}, TT, {})
MP_PLAN, _e = L.build_meta_plan({"objective": "traffic", "post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "url": "https://x.com/a", "page_id": "109876543210", "name": "نور"}, {"id": "act_1419858500253406", "name": "fb", "currency": "USD"}, {"pages": [{"id": "109876543210", "name": "p"}]})


MW_PLAN, _e = L.build_meta_plan({"objective": "whatsapp", "post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "whatsapp": "07701234567", "page_id": "109876543210", "name": "نور"}, {"id": "act_1419858500253406", "name": "fb", "currency": "USD"}, {"pages": [{"id": "109876543210", "name": "p"}]})


def act(aid, kind, params, acct, cur, cid, age_h=24, **k):
    return {"action_id": aid, "kind": kind, "ad_account": acct, "currency": cur, "params": params, "cid": cid, "created": int(time.time() - age_h * 3600), "g_spend": None, "g_results": None, "g_stopped": False, "g_why": None, "last_status": None, "seq": None, "recent": False, "variants": None, **k}


class FD:
    def __init__(self, acts=None, due=True, fail_tt=False, props=None):
        self.acts, self.due, self.fail_tt, self.props = acts or [], due, fail_tt, props or []; self.msgs = []; self.marked = []; self.new_props = []; self.sets = []; self.created = []; self.replaces = []; self.status_calls = []; self.state = {"status": "done", "message": ""}; self.last_review_err = ""
    def psql(self, sql, v=None):
        v = v or {}
        if sql.startswith("UPDATE web.proposals SET status = 'expired'"): return ""
        if sql.startswith("SELECT jsonb_build_object('user_id', u.user_id"): return json.dumps({"user_id": UID, "tenant_id": TID}) if self.due else ""
        if sql.startswith("INSERT INTO web.review_state"): self.marked.append(v["u"]); return ""
        if "FROM web.actions a LEFT JOIN web.camp_guard" in sql: return "\n".join(json.dumps(a) for a in self.acts)
        if sql.startswith("INSERT INTO web.proposals"): self.new_props.append(v); return str(len(self.new_props))
        if "INSERT INTO web.chat_messages" in sql: self.msgs.append(v); return ""
        if sql.startswith("SELECT coalesce(jsonb_agg(jsonb_build_object('proposal_id'"): return json.dumps(self.props)
        if sql.startswith("UPDATE web.proposals SET status = :'st'"): self.sets.append((v["st"], v["p"])); return ""
        if sql.startswith("SELECT jsonb_build_object('kind', kind, 'params', params"): return json.dumps({"kind": "tiktok_launch", "params": TP_PLAN["params"], "ad_account": TT["id"], "currency": "IQD", "cid": "1883000000000001", "name": "عبايه"})
        if sql.startswith("SELECT web.action_create"): self.created.append(v); return json.dumps({"action_id": NEWA})
        if sql.startswith("UPDATE web.actions SET replaces_campaign"): self.replaces.append(v); return ""
        if sql.startswith("SELECT web.campaign_status_create"): self.status_calls.append(v); return json.dumps({"action_id": PAUSEA})
        if sql.startswith("SELECT jsonb_build_object('status', status"): return json.dumps(self.state)
        if sql.startswith("SELECT jsonb_build_object('user_id', a.user_id"): return json.dumps({"user_id": UID, "tenant_id": TID, "cid": "1883000000000001", "src": SRC1, "name": "عبايه"}) if getattr(self, "repl", False) else ""
        if sql.startswith("SELECT (SELECT ctx"): return "ctx-abc|true"
        return ""


class TReview(unittest.TestCase):
    def setUp(self):
        self._rc, self._rx = wa.read_campaigns, wa.read_ctx
        wa.read_ctx = lambda d, t: "ctx"
        self.camps = [{"id": "1883000000000001", "code": "on", "spend": 7 * 1555, "results": 10}]
        wa.read_campaigns = lambda d, c, a, cur, **kw: (_ for _ in ()).throw(RuntimeError("tiktok down")) if d.fail_tt else {"items": self.camps}

    def tearDown(self): wa.read_campaigns, wa.read_ctx = self._rc, self._rx

    def acts(self):
        return [act(SRC1, "tiktok_launch", TP_PLAN["params"], TT["id"], "IQD", "1883000000000001"),
                act(SRC2, "meta_launch", MW_PLAN["params"], "act_1419858500253406", "USD", "1883000000000002", g_spend=3.0, g_results=10),
                act(SRC3, "meta_launch", MP_PLAN["params"], "act_1419858500253406", "USD", "1883000000000003", age_h=1, g_spend=0.2, g_results=0)]

    def test_01_hourly_report_verdicts_proposals_and_marking(self):
        d = FD(self.acts()); self.assertTrue(wa.process_review(d, lambda m: None)); self.assertEqual(d.marked, [UID])
        body = "\n".join(m["body"] for m in d.msgs); self.assertIn("📊 تقرير الساعة", body); self.assertIn("سعر ال", body)
        self.assertIn("⚠️", body); self.assertIn("«تبديل 1»", body); self.assertIn("نساء فقط", body); self.assertIn("✅", body); self.assertIn("«كرر 2»", body); self.assertIn("⏳", body)
        self.assertEqual([(p["kind"], p["plat"]) for p in d.new_props], [("relaunch", "tiktok"), ("repeat", "meta")])                                  # اقتراحات للضعيفة والقوية فقط
        self.assertTrue(all(len(m["body"]) <= 2900 for m in d.msgs)); self.assertTrue(all(json.loads(m["payload"])["kind"] == "report" for m in d.msgs))
        pls = [json.loads(m["payload"]) for m in d.msgs]; self.assertNotIn("rcard", pls[0]); self.assertEqual(len([p for p in pls if "rcard" in p]), 3); self.assertEqual(pls[1]["rcard"]["v"], "weak")      # ملخص نصي ثم بطاقة لكل حملة، الضعيفة أولاً
        self.assertFalse(wa.process_review(FD(self.acts(), due=False), lambda m: None))                                                             # مو مستحقة: ما يرسل

    def test_02_site_paused_and_recently_declined_are_not_reproposed(self):
        a = self.acts(); a[0]["last_status"] = "PAUSED"; a[1]["recent"] = True; d = FD(a); wa.process_review(d, lambda m: None)
        body = "\n".join(m["body"] for m in d.msgs); self.assertNotIn("عبايه", body); self.assertEqual(d.new_props, []); self.assertNotIn("«كرر", body)

    def test_03_tiktok_read_failure_is_honest_not_silent_and_not_fake(self):
        d = FD(self.acts()[:1], fail_tt=True); wa.process_review(d, lambda m: None); body = "\n".join(m["body"] for m in d.msgs)
        self.assertNotIn("ما قدرت أقرأها", body); self.assertEqual(body.count("ما كدرت أقرأ بعض حسابات تيك توك"), 1); self.assertEqual(len(d.msgs), 1); self.assertEqual(d.new_props, [])      # سطر وحد بدل بطاقة لكل حملة

    def test_04_stopped_by_guard_shown_without_proposal_and_old_dropped(self):
        a = self.acts()[1:2]; a[0].update({"g_stopped": True, "g_why": "سعر الرسالة وصل 0.50$"}); d = FD(a); wa.process_review(d, lambda m: None)
        body = "\n".join(m["body"] for m in d.msgs); self.assertIn("أوقفها الحارس", body); self.assertEqual(d.new_props, [])

    def test_04b_deleted_skipped_missing_has_reason_and_detail_line(self):
        self.camps = [{"id": "1883000000000001", "code": "on", "spend": 7 * 1555, "results": 10, "impressions": 2000, "clicks": 50}]
        wa.read_campaigns = lambda d, c, a, cur, **kw: {"items": self.camps, "gone": ["1883000000000009"]}
        a = [self.acts()[0], act(SRC2, "tiktok_launch", TP_PLAN["params"], TT["id"], "IQD", "1883000000000009"), act(SRC3, "tiktok_launch", TP_PLAN["params"], TT["id"], "IQD", "1883000000000008")]
        d = FD(a); wa.process_review(d, lambda m: None); body = "\n".join(m["body"] for m in d.msgs)
        self.assertIn("ظهور 2000 · نقرات 50 · CTR 2.50%", body); self.assertNotIn("ما لقيتها بحساب تيك توك", body); self.assertNotIn("1883000000000008", body); self.assertNotIn("ما قدرت أقرأها", body)      # المنقولة/غير الموجودة ما تظهر: بطاقات للنشطة فقط

    def test_05_no_campaigns_no_message_and_still_marked(self):
        d = FD([]); self.assertTrue(wa.process_review(d, lambda m: None)); self.assertEqual(d.msgs, []); self.assertEqual(d.marked, [UID])


class TProposals(unittest.TestCase):
    def props(self): return [{"proposal_id": "33333333-0000-0000-0000-000000000001", "seq": 1, "kind": "relaunch", "platform": "tiktok", "cid": "1883000000000001", "src": SRC1, "ad_account": TT["id"],
                              "variants": [{"label": "نساء فقط", "delta": {"gender": "female"}}, {"label": "أعمار 18–34", "delta": {"age_min": "18", "age_max": "34"}}]},
                             {"proposal_id": "33333333-0000-0000-0000-000000000002", "seq": 2, "kind": "repeat", "platform": "tiktok", "cid": "1883000000000009", "src": SRC1, "ad_account": TT["id"], "variants": []}]

    def run_(self, text, props=None, ctx=None, **kw):
        from actions import review
        d = FD(props=self.props() if props is None else props); out = []
        reply = lambda body, payload=None, state=None, st="done": out.append((body, payload))
        ps = d.psql(wa.PROPOSALS_OPEN_SQL, {"u": UID}); rv = review.parse_reply(text, json.loads(ps)); self.assertIsNotNone(rv, text)
        ctx = ctx or {"accounts": [{"external_id": TT["id"], "name": "tt", "currency": "IQD", "platform": "tiktok"}], "opts": {"countries": ["IQ"]}}
        r = wa.handle_proposal(d, ctx, UID, TID, rv, json.loads(ps), reply, lambda fn: fn(), sleep=lambda x: None); self.assertTrue(r); return d, out

    def test_01_change_builds_draft_with_variant_replaces_old_and_requires_confirmation(self):
        d, out = self.run_("بدّل 1 أ"); (body, payload), = out
        self.assertIn("بجمهور: نساء فقط", body); self.assertIn("تأكيد وارفع", body); self.assertEqual(payload["confirm"]["action_id"], NEWA); self.assertTrue(payload["confirm"]["token"])
        c = d.created[0]; params = json.loads(c["params"]); self.assertEqual(params["gender"], "female"); self.assertEqual(params["budget"], TP_PLAN["params"]["budget"]); self.assertEqual(params["spark_codes"], TP_PLAN["params"]["spark_codes"])
        self.assertEqual(c["hash"], hashlib.sha256(payload["confirm"]["token"].encode()).hexdigest()); self.assertEqual(d.replaces[0]["cid"], "1883000000000001"); self.assertEqual(d.sets[-1][0], "accepted")
        self.assertEqual(d.status_calls, [])                                                                    # ما نوقّف القديمة قبل نجاح الجديدة

    def test_02_variant_letters_and_defaults_and_bounds(self):
        d, out = self.run_("نعم 1"); self.assertEqual(json.loads(d.created[0]["params"])["gender"], "female")                                   # نعم = الخيار الأول
        d, out = self.run_("بدّل 1 ب"); p = json.loads(d.created[0]["params"]); self.assertEqual((p["age_min"], p["age_max"]), (18, 34))
        d, out = self.run_("بدّل 1 ج"); self.assertEqual(d.created, []); self.assertIn("اختار أ أو ب", out[0][0])                                 # خيار غير موجود

    def test_03_repeat_creates_copy_without_replacing(self):
        d, out = self.run_("كرر 2"); self.assertEqual(d.replaces, []); self.assertIn("القديمة تبقى شغّالة", out[0][0]); self.assertEqual(json.loads(d.created[0]["params"]), TP_PLAN["params"])

    def test_04_pause_is_immediate_and_reports_real_result(self):
        d, out = self.run_("طفّي 1"); self.assertEqual(len(d.status_calls), 1); self.assertEqual(d.status_calls[0]["src"], SRC1); self.assertIn("جاري إيقاف", out[0][0]); self.assertEqual(d.created, [])
        self.assertTrue(any("طفّيت" in m["body"] for m in d.msgs)); self.assertEqual(d.sets[-1][0], "done")
        d2 = FD(props=self.props()); d2.state = {"status": "failed", "message": "tiktok رفض"}
        from actions import review
        wa.handle_proposal(d2, {"accounts": []}, UID, TID, review.parse_reply("طفّي 1", self.props()), self.props(), lambda *a, **k: None, lambda fn: fn(), sleep=lambda x: None)
        self.assertTrue(any("لسا ما تأكد" in m["body"] for m in d2.msgs)); self.assertEqual(d2.sets[-1][0], "failed")                          # فشل ← نقول بصدق

    def test_05_decline_and_ask_and_unknown(self):
        d, out = self.run_("لا 1"); self.assertEqual(d.sets[-1][0], "declined"); self.assertEqual(d.created + d.status_calls, [])
        d, out = self.run_("نعم"); self.assertIn("أي اقتراح تقصد", out[0][0]); self.assertEqual(d.created, [])                                   # غامض ← نسأل
        d, out = self.run_("كرر 9"); self.assertIn("أي اقتراح تقصد", out[0][0])

    def test_06_replace_old_only_after_new_done_and_honest_failure(self):
        d = FD(); d.repl = True; wa.replace_old(d, NEWA, spawn=lambda fn: fn(), sleep=lambda x: None)
        self.assertEqual(d.status_calls[0]["src"], SRC1); self.assertTrue(any("طفّيت القديمة" in m["body"] for m in d.msgs))
        d = FD(); d.repl = True; d.state = {"status": "failed", "message": "x"}; wa.replace_old(d, NEWA, spawn=lambda fn: fn(), sleep=lambda x: None); self.assertTrue(any("إيقاف القديمة" in m["body"] and "فشل" in m["body"] for m in d.msgs))
        d = FD(); wa.replace_old(d, NEWA, spawn=lambda fn: fn()); self.assertEqual((d.status_calls, d.msgs), ([], []))                              # رفعة عادية: ما يصير شي

    def test_07_invalid_variant_error_is_surfaced_and_nothing_created(self):
        pr = self.props(); pr[0]["variants"] = [{"label": "x", "delta": {"age_min": "99"}}]
        d, out = self.run_("بدّل 1 أ", props=pr); self.assertEqual(d.created, []); self.assertIn("ما كدرت أجهّز", out[0][0]); self.assertEqual(d.sets[-1][0], "failed")



class TCampaignChat(TReview):
    """v116 «الموظف برو ماكس»: أسئلة/أوامر الحملات بالاسم (حالة/قائمة/إيقاف/تمديد/تشغيل) + بطاقة بسطر ملخص + وقت متبقٍ."""
    def acts(self):
        a = TReview.acts(self); a[0]["created"] = int(time.time() - 18 * 3600); return a      # عبايه: يوم واحد، مرّ 18 ساعة ← تنتهي بعد ~6 ساعات

    def run_chat(self, text, acts=None, state=None, can_launch=True, **fk):
        d = FD(acts if acts is not None else self.acts(), **fk); sent = []
        reply = lambda body, payload=None, st=None, status="done": sent.append((body, payload, st))
        r = wa.campaign_chat(d, {}, UID, TID, text, state, can_launch, reply, lambda f: f(), lambda m: None, sleep=lambda s: None)
        return r, sent, d

    def test_01_status_card_has_headline_spend_results_state_and_remaining(self):
        r, sent, d = self.run_chat("شكد صرفت عبايه؟"); self.assertTrue(r); (body, pay, _), = sent
        self.assertIn("🟢 حملة نشطة · «عبايه» · رُفعت", body); self.assertIn("10 رسالة", body); self.assertIn("تنتهي بعد ~6 ساعة", body)
        rc = pay["rcard"]; self.assertEqual(rc["headline"], body); self.assertIn("المدة المتبقية", [x[0] for x in rc["rows"]])

    def test_02_list_all_campaigns_and_generic_spend_question(self):
        for q in ("شنو حملاتي الشغالة", "اعرض حملاتي", "شكد صرفت اليوم؟"):
            r, sent, d = self.run_chat(q); self.assertTrue(r, q); (body, pay, _), = sent; self.assertIn("حملاتك النشطة", body); self.assertIn("«عبايه»", body); self.assertIsNone(pay.get("rcard"))

    def test_03_not_found_ambiguous_and_unrelated(self):
        r, sent, d = self.run_chat("وضع حملة اسمها كذا"); self.assertTrue(r); self.assertIn("ما لقيت حملة بهذا الاسم", sent[0][0]); self.assertIn("«عبايه»", sent[0][0])
        r, sent, d = self.run_chat("مرحبا شلونك"); self.assertFalse(r); self.assertEqual(sent, [])                       # ما هو سؤال حملات ← يكمل للمنطق العادي
        r, sent, d = self.run_chat("شلون يشتغل الموقع"); self.assertFalse(r)                                             # «شلون» بدون حملة/اسم مطابق ← ما نعترضها
        r, sent, d = self.run_chat("ارفع حملة جديدة 20 دولار"); self.assertFalse(r)

    def test_04_bare_campaign_name_is_status_but_not_during_a_launch_form(self):
        r, sent, d = self.run_chat("عبايه"); self.assertTrue(r); self.assertIn("«عبايه»", sent[0][0])
        r, sent, d = self.run_chat("عبايه", state={"form": {"budget": 5}}); self.assertFalse(r)

    def test_05_extend_is_honest_not_fake(self):
        r, sent, d = self.run_chat("مدد لي حملة عبايه 6 ساعات"); self.assertTrue(r); body = sent[0][0]
        self.assertIn("جاري تمديد", body); self.assertIn("«عبايه»", body); self.assertNotIn("✅", body); self.assertEqual(d.status_calls, []); self.assertEqual(d.created, [])      # v125: التنفيذ بالخلفية والنتيجة برسالة لاحقة (اختباراته بـtest_extend)

    def test_06_pause_by_name_goes_through_status_action_and_reports_real_result(self):
        d = FD(self.acts()); d.state = {"status": "done", "message": ""}; sent = []; posted = []
        reply = lambda body, payload=None, st=None, status="done": sent.append(body)
        wa._post_orig = wa._post; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: r = wa.campaign_chat(d, {}, UID, TID, "وقف عبايه", None, True, reply, lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = wa._post_orig
        self.assertTrue(r); self.assertEqual(len(d.status_calls), 1); self.assertIn("جاري إيقاف", sent[0]); self.assertIn("طفّيت حملة «عبايه»", posted[0])
        d = FD(self.acts()); d.state = {"status": "failed", "message": "Params invalid"}; posted = []; wa._post = lambda dd, u, t, body, kind="alert": posted.append(body)
        try: wa.campaign_chat(d, {}, UID, TID, "وقف عبايه", None, True, lambda *a, **k: None, lambda f: f(), lambda m: None, sleep=lambda s: None)
        finally: wa._post = wa._post_orig
        self.assertIn("لسا ما تأكد", posted[0])                                                                           # الفشل ما يُعرض نجاحاً

    def test_07_pause_blocked_for_trial_and_already_paused_and_resume_points_to_my_campaigns(self):
        r, sent, d = self.run_chat("وقف عبايه", can_launch=False); self.assertTrue(r); self.assertEqual(d.status_calls, []); self.assertEqual(sent[0][0], wa.TRIAL_NO_LAUNCH)
        a = self.acts(); a[0]["last_status"] = "PAUSED"; r, sent, d = self.run_chat("وقف عبايه", acts=a); self.assertIn("موقوفة أصلاً", sent[0][0]); self.assertEqual(d.status_calls, [])
        r, sent, d = self.run_chat("شغل حملة عبايه"); self.assertTrue(r); self.assertIn("حملاتي", sent[0][0]); self.assertEqual(d.status_calls, [])

    def test_08_paused_campaign_is_shown_with_paused_state_only_when_asked(self):
        a = self.acts(); a[0]["last_status"] = "PAUSED"; r, sent, d = self.run_chat("وضع حملة عبايه", acts=a); self.assertTrue(r); self.assertIn("⏸ حملة موقوفة", sent[0][0]); self.assertNotIn("تنتهي", sent[0][0])
        d = FD(a); items = wa.collect_review_items(d, TID, a, time.time()); self.assertTrue(all(i["name"] != "عبايه" for i in items))               # التقرير الساعي ما تغيّر: المتوقفة ما تظهر

    def test_09_read_failure_is_explicit_and_no_acts_is_clear(self):
        r, sent, d = self.run_chat("شكد صرفت عبايه", fail_tt=True); self.assertTrue(r); self.assertIn("ما كدرت أقرأ", sent[0][0])
        r, sent, d = self.run_chat("وضع حملة جوان", acts=[]); self.assertTrue(r); self.assertIn("ما عندك حملات", sent[0][0])

    def test_10_list_shows_only_active_by_default_and_labels_other_states_on_request(self):
        a = self.acts(); b = act(SRC2, "tiktok_launch", dict(TP_PLAN["params"], campaign_name="جوان"), TT["id"], "IQD", "1883000000000004", age_h=40)       # يوم واحد، مرّ 40 ساعة ← منتهية
        c = act(SRC3, "tiktok_launch", dict(TP_PLAN["params"], campaign_name="موقوفة1"), TT["id"], "IQD", "1883000000000005", age_h=5); c["last_status"] = "PAUSED"
        self.camps = [{"id": "1883000000000001", "code": "on", "spend": 7 * 1555, "results": 10}, {"id": "1883000000000004", "code": "on", "spend": 3 * 1555, "results": 2}, {"id": "1883000000000005", "code": "off", "spend": 2 * 1555, "results": 0}]
        r, sent, d = self.run_chat("شنو اوضاع الحملات", acts=a[:1] + [b, c]); self.assertTrue(r); body = sent[0][0]
        self.assertIn("«عبايه»", body); self.assertNotIn("«جوان»", body); self.assertNotIn("موقوفة1", body); self.assertIn("غير النشطة (2)", body)                  # المنتهية والموقوفة ما تظهر بالافتراضي
        r, sent, d = self.run_chat("كل حملاتي", acts=a[:1] + [b, c]); body = sent[0][0]; self.assertIn("🏁 «جوان» (منتهية)", body); self.assertIn("⏸ «موقوفة1» (موقوفة)", body); self.assertIn("🟢 «عبايه» (نشطة)", body)
        r, sent, d = self.run_chat("الحملات الموقوفة", acts=a[:1] + [b, c]); body = sent[0][0]; self.assertIn("موقوفة1", body); self.assertNotIn("«عبايه»", body)
        r, sent, d = self.run_chat("وضع حملة جوان", acts=a[:1] + [b, c]); self.assertIn("🏁 حملة منتهية · «جوان»", sent[0][0]); self.assertNotIn("تنتهي بعد", sent[0][0])      # السؤال بالاسم يبيّن حالتها الحقيقية

    def test_11_platform_states_ended_budget_review_waiting(self):
        for code, label, word in (("done", "انتهت", "🏁 حملة منتهية"), ("warn", "الميزانية خلصت", "💸 حملة الميزانية خلصت"), ("warn", "قيد المراجعة/مرفوضة", "🟡 حملة معلّقة"), ("wait", "لسا ما بدت", "⏳ حملة لسا ما بدت")):
            self.camps = [{"id": "1883000000000001", "code": code, "label": label, "spend": 7 * 1555, "results": 10}]
            r, sent, d = self.run_chat("وضع حملة عبايه"); self.assertIn(word, sent[0][0], label)


if __name__ == "__main__": unittest.main()


class TAssistContext(unittest.TestCase):
    def test_01_ask_assist_gets_digest_and_relevant_notes_within_cap_and_never_crashes_without_extra(self):
        sent = []
        class D(FD):
            def psql(s, sql, v=None):
                if sql.startswith("SELECT jsonb_build_object('digest'"): return json.dumps({"digest": "آخر مراجعة: تيك توك «عبايه» ضعيفة", "notes": [{"title": "مرحلة التعلم", "body": "أول 24 ساعة لا تغيّر الحملة", "tags": "تعلم نتائج"}, {"title": "ميزانية", "body": "ابدأ صغير", "tags": "ميزانية"}]})
                if sql.startswith("SELECT jsonb_agg") or "chat_messages" in sql and "SELECT" in sql[:10]: return "[]"
                return super().psql(sql, v)
            def broker(s, job): sent.append(job); return {"ok": True, "data": {"reply": "رد"}}
        d = D(); orig = wa.scrub_ctx; wa.scrub_ctx = lambda dd, t: "ctx"
        try: txt, ok = wa.ask_assist(d, UID, TID, "5", "ليش النتائج ضعيفة بأول يوم", {"accounts": [], "launch": True})
        finally: wa.scrub_ctx = orig
        self.assertTrue(ok); ctx = sent[0]["params"]["context"]; self.assertLessEqual(len(ctx), 1800); self.assertIn("«عبايه» ضعيفة", ctx); self.assertIn("مرحلة التعلم", ctx); self.assertNotIn("ابدأ صغير", ctx)
        sent.clear(); d2 = FD(); wa.scrub_ctx = lambda dd, t: "ctx"
        try: d2.broker = lambda job: (sent.append(job), {"ok": True, "data": {"reply": "رد"}})[1]; txt, ok = wa.ask_assist(d2, UID, TID, "5", "سؤال", {"accounts": [], "launch": True})
        finally: wa.scrub_ctx = orig
        self.assertTrue(ok)                                                                       # بدون ملخص/ملاحظات: يشتغل عادي


class TAssistMemory(unittest.TestCase):
    def run_(self, mem_fn):
        sent = []
        class D(FD):
            def psql(s, sql, v=None):
                if sql.startswith("SELECT coalesce((SELECT jsonb_build_object('note'"): return mem_fn(s, sql, v)
                if sql.startswith("SELECT jsonb_agg") or "chat_messages" in sql and "SELECT" in sql[:10]: return "[]"
                return super().psql(sql, v)
            def broker(s, job): sent.append(job); return {"ok": True, "data": {"reply": "رد"}}
        d = D(); orig = wa.scrub_ctx; wa.scrub_ctx = lambda dd, t: "ctx"
        try: txt, ok = wa.ask_assist(d, UID, TID, "5", "شنو أسوي؟", {"accounts": [], "launch": True})
        finally: wa.scrub_ctx = orig
        self.assertTrue(ok); return sent[0]["params"].get("context", "")

    def test_01_memory_of_this_user_is_injected_from_own_tenant_query(self):
        seen = []
        def mem(s, sql, v): seen.append((sql, dict(v or {}))); return json.dumps({"note": "عميل يفضّل الواتساب", "facts": {"goals": ["رسائل واتساب"]}})
        ctx = self.run_(mem); self.assertIn("ذاكرة هذا العميل", ctx); self.assertIn("يفضّل الواتساب", ctx); self.assertLessEqual(len(ctx), 1800)
        self.assertEqual(seen[0][1], {"u": UID}); self.assertIn("web.users u WHERE u.user_id = :'u'", seen[0][0]); self.assertNotIn("tenant_id = :'t'", seen[0][0])     # tenant من المستخدم نفسه، مو من الطلب

    def test_02_sensitive_memory_or_missing_table_never_breaks_or_leaks(self):
        ctx = self.run_(lambda s, q, v: json.dumps({"note": "اتصل 07811317191", "facts": {"goals": ["https://x.com/a"]}})); self.assertNotIn("07811317191", ctx); self.assertNotIn("x.com", ctx)
        def boom(s, q, v): raise RuntimeError("relation web.client_memory does not exist")
        ctx = self.run_(boom); self.assertNotIn("ذاكرة هذا العميل", ctx)                                    # جدول غير موجود (قبل install) ← الباقي يشتغل
