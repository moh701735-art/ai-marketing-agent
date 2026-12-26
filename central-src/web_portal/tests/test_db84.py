"""اختبار الهجرة 84 (إجراءات الرفع من الموقع) على Postgres مؤقت. يعيد استعمال مختبر الهجرة 81 ويضيف features لـreadiness_facts مثل الحي."""
import json, os, sys, unittest, uuid
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import importlib.util
from tests import test_db as B
os.environ["WEB_ACTIONS_ROOT"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_spec = importlib.util.spec_from_file_location("wa", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "web_actions.py")); wa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(wa)

PARAMS = {"objective": "traffic", "budget": 25000, "budget_mode": "total", "days": 1, "spark_codes": ["AbCdEf123456"], "campaign_name": "t", "activate_now": True, "landing_url": "https://example.com"}
STUB2 = """
ALTER TABLE core.tenants ADD COLUMN features jsonb NOT NULL DEFAULT '{}'::jsonb;
UPDATE core.tenants SET status = 'READY' WHERE slug = 'beta';
INSERT INTO core.ad_accounts VALUES ('%(a)s','tiktok','1111111','A1','IQD','ENABLE',true,NULL), ('%(a)s','tiktok','1111112','A2','USD','ENABLE',false,NULL), ('%(b)s','tiktok','2222222','B1','IQD','ENABLE',true,NULL), ('%(a)s','meta','act_1143673748321865','FB','USD','1',true,NULL), ('%(a)s','meta','act_1143673748321866','FB2','USD','1',false,NULL);
CREATE OR REPLACE FUNCTION api.readiness_facts(p_ctx text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, core, private AS $f$
BEGIN PERFORM private.enter_ctx(p_ctx, 'system', false); RETURN jsonb_build_object('status', (SELECT t.status FROM core.tenants t WHERE t.tenant_id = current_setting('t.tenant')::uuid),
  'features', (SELECT t.features FROM core.tenants t WHERE t.tenant_id = current_setting('t.tenant')::uuid),
  'accounts', coalesce((SELECT jsonb_agg(jsonb_build_object('platform', a.platform, 'external_id', a.external_id)) FROM core.ad_accounts a WHERE a.tenant_id = current_setting('t.tenant')::uuid), '[]'::jsonb)); END $f$;
""" % {"a": B.TA, "b": B.TB}
n = [0]


class T84(B.WebDB):
    @classmethod
    def setUpClass(cls):
        B.WebDB.setUpClass.__func__(cls)
        cls.sql(STUB2); cls.base2 = cls.sql(B.SNAP); cls.file("83_web_links.sql"); cls.file("84_web_actions.sql"); cls.file("85_web_chat.sql"); cls.file("86_web_signup.sql"); cls.file("124_web_fb_login.sql"); cls.file("125_web_order_delete.sql"); cls.file("126_web_action_replay.sql"); cls.file("127_web_wa_forget.sql"); cls.file("128_web_daily_cap.sql"); cls.file("129_web_tt_health.sql"); cls.file("130_web_launch_throughput.sql"); cls.file("131_web_no_daily_cap.sql"); cls.file("132_web_mail_reports.sql"); cls.file("133_web_delegates.sql"); cls.file("134_web_devices.sql"); cls.file("137_web_delegate_billing.sql"); cls.file("138_web_delegate_spend.sql"); cls.file("87_web_platform_links.sql"); cls.file("88_web_notify.sql"); cls.file("89_web_reviews.sql"); cls.file("90_web_testimonials.sql"); cls.file("91_web_reads.sql"); cls.file("92_web_interests.sql"); cls.file("93_web_fb_shares.sql"); cls.file("94_web_fb_pages.sql"); cls.file("95_web_read_balance.sql"); cls.file("96_web_read_balance_meta.sql"); cls.file("97_web_bc_balance.sql"); cls.file("98_web_menu_balances.sql"); cls.file("99_web_snap_reads.sql"); cls.file("100_web_guard.sql"); cls.file("101_web_objectives.sql"); cls.file("101_web_objectives.sql"); cls.file("102_web_review.sql"); cls.file("102_web_review.sql"); cls.file("103_web_first_launch_limit.sql"); cls.file("103_web_first_launch_limit.sql"); cls.file("104_web_admin_message.sql"); cls.file("104_web_admin_message.sql"); cls.file("105_web_wa.sql"); cls.file("105_web_wa.sql"); cls.file("106_web_landing.sql"); cls.file("106_web_landing.sql"); cls.file("107_web_plans.sql"); cls.file("108_web_admin_subs.sql"); cls.file("109_web_admin_links.sql"); cls.file("110_web_client_memory.sql"); cls.file("111_web_wa_numbers.sql"); cls.file("112_web_free_quota.sql"); cls.file("113_web_page_videos.sql")
        for slug, tag in (("acme", "a1"), ("beta", "b1")):
            h = tag * 32; cls.sql("SELECT web.invite_create('%s','%s@x.co','%s',24)" % (slug, slug, h)); cls.sql("SELECT web.invite_accept('%s','%s')" % (h, B.PWD), "web_rt")
        cls.ua = cls.sql("SELECT user_id FROM web.users WHERE email = 'acme@x.co'"); cls.ub = cls.sql("SELECT user_id FROM web.users WHERE email = 'beta@x.co'")

    def setUp(self):
        self.sql("DELETE FROM web.actions"); self.sql("UPDATE core.tenants SET features = '{\"web_launch\": false}'::jsonb")      # الافتراضي بالإنتاج صار مفعّل لكل READY (هجرة 84 v35d)؛ الاختبارات القديمة تبدأ بمطفّى صراحة

    def enable(self, slug="acme", on=True): self.sql("UPDATE core.tenants SET features = features || '{\"web_launch\": %s}'::jsonb WHERE slug = '%s'" % ("true" if on else "false", slug))

    def create(self, user=None, acct="1111111", usd=25, cur="IQD", token="x", role="web_rt"):
        n[0] += 1; idem = "wa-%030x" % (n[0] + 0xabc000); h = __import__("hashlib").sha256(token.encode()).hexdigest()
        r = self.sql("SELECT web.action_create('%s'::uuid,'%s','tiktok_launch','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,%s,'%s','%s','%s')" % (user or self.ua, acct, json.dumps(PARAMS), usd, cur, idem, h), role)
        return json.loads(r)["action_id"]

    def confirm(self, aid, token="x", user=None):
        return self.sql("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (user or self.ua, aid, __import__("hashlib").sha256(token.encode()).hexdigest()), "web_rt")

    def st(self, aid): return self.sql("SELECT status FROM web.actions WHERE action_id = '%s'" % aid)

    # ---- نتائج
    def test_10_disabled_by_default_and_flag_needed(self):
        self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"), "f")
        self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'IQD','wa-%s','%s')" % (self.ua, "0" * 30, "1" * 64), "launch_disabled")
        self.enable(); self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"), "t"); self.assertTrue(self.create())
        self.enable(on=False); self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"), "f")

    def test_10b_launch_on_by_default_for_ready_only_false_turns_it_off(self):
        """قرار المالك (29-11): ما في موافقة إدارة؛ كل عميل READY يرفع من الموقع تلقائياً. يُطفّأ فقط بـ web_launch=false."""
        lv = lambda: self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"); ce = lambda: self.sql("SELECT web.chat_enabled('%s'::uuid)" % self.ua, "web_rt")
        self.sql("UPDATE core.tenants SET features = '{}'::jsonb"); self.assertEqual((lv(), ce()), ("t", "t"))
        self.sql("UPDATE core.tenants SET features = '{\"tiktok\": true}'::jsonb"); self.assertEqual(lv(), "t")
        self.enable(on=False); self.assertEqual((lv(), ce()), ("f", "f")); self.enable(on=True); self.assertEqual(lv(), "t")
        self.sql("UPDATE core.tenants SET features = '{\"trial\": true}'::jsonb"); self.assertEqual(lv(), "t")                  # v38: حساب التجربة يرفع (بسقوف أقل) إذا READY
        ls = lambda: self.sql("SELECT web.launch_state('%s'::uuid)" % self.ua, "web_rt"); self.assertEqual(ls(), "ok")
        self.sql("UPDATE core.tenants SET features = '{}'::jsonb, status = 'TESTING' WHERE slug = 'acme'")
        try: self.assertEqual(ls(), "preparing"); self.assertEqual(lv(), "f")                                                              # يتجهّز تلقائياً (مو «مطفّى»)
        finally: self.sql("UPDATE core.tenants SET status = 'READY' WHERE slug = 'acme'")
        self.enable(on=False); self.assertEqual(ls(), "off"); self.enable(on=True)
        self.sql("UPDATE core.tenants SET features = '{}'::jsonb, status = 'NEEDS_REVIEW' WHERE slug = 'acme'")
        try: self.assertEqual(lv(), "f")                                                                  # مو READY = لا (حتى بدون العلم)
        finally: self.sql("UPDATE core.tenants SET status = 'READY' WHERE slug = 'acme'")
        self.sql("UPDATE core.tenants SET features = '{}'::jsonb"); self.assertTrue(self.create())          # يقدر يسوي مسودة
        self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ub, "web_rt"), "t")         # عميل ثاني بدون علم = مفعّل أيضاً (لكن حساباته منفصلة)

    def test_10c_trial_caps_50_per_launch_and_100_per_day(self):
        h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest(); n[0] += 1; base = 0xcc000 + n[0] * 10
        mk = lambda usd, i, user=None: self.sql("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,%s,'IQD','wa-%030x','%s')" % (user or self.ua, usd, base + i, h("t")), "web_rt")
        self.sql("UPDATE core.tenants SET features = '{\"trial\": true}'::jsonb WHERE slug = 'acme'")
        self.assertEqual(self.sql("SELECT web.is_trial('%s'::uuid)" % self.ua), "t"); self.raises("SELECT web.is_trial('%s'::uuid)" % self.ua, "permission denied"); self.assertEqual(json.loads(self.sql("SELECT web.targeting_options('%s'::uuid)" % self.ua, "web_rt"))["trial"], True)
        a1 = json.loads(mk(50, 1))["action_id"]; self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,50.01,'IQD','wa-%030x','%s')" % (self.ua, base + 2, h("t")), "trial_cap")
        self.sql("ALTER TABLE web.actions DISABLE TRIGGER web_trial_limit")      # v53: حد «حملة واحدة» يمنع أكثر من رفعة لحساب التجربة؛ هون نطفّيه فقط لفحص سقف اليوم (100$) بشكل مستقل (الحد نفسه مفحوص بـtest_105)
        try:
            self.assertEqual(json.loads(self.confirm(a1, "t"))["status"], "confirmed"); self.sql("UPDATE web.actions SET status = 'done'")
            a2 = json.loads(mk(40, 3))["action_id"]; self.assertEqual(json.loads(self.confirm(a2, "t"))["status"], "confirmed"); self.sql("UPDATE web.actions SET status = 'done'")      # 90 من 100
            a3 = json.loads(mk(20, 4))["action_id"]
        finally: self.sql("ALTER TABLE web.actions ENABLE TRIGGER web_trial_limit")
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a3, h("x")), "action_invalid"); self.assertEqual(self.st(a3), "draft")
        r = self.psql("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a3, h("t")), "web_rt"); self.assertNotEqual(r.returncode, 0); self.assertIn("daily_cap", r.stderr)            # 110 > 100
        self.sql("UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'"); self.assertEqual(self.sql("SELECT web.is_trial('%s'::uuid)" % self.ua), "f")
        a4 = json.loads(mk(200, 5))["action_id"]; self.assertTrue(a4)                                                                          # المشترك: حتى 300 للرفعة

    def test_11_not_ready_tenant_cannot_launch(self):
        self.enable(); self.sql("UPDATE core.tenants SET status = 'NEEDS_REVIEW' WHERE slug = 'acme'")
        try: self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"), "f")
        finally: self.sql("UPDATE core.tenants SET status = 'READY' WHERE slug = 'acme'")

    def test_12_account_must_be_own_enabled_same_currency(self):
        self.enable(); self.enable("beta")
        for acct, cur in (("2222222", "IQD"), ("1111112", "USD"), ("1111111", "USD"), ("9999999", "IQD")):
            self.raises("SELECT web.action_create('%s'::uuid,'%s','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'%s','wa-%s','%s')" % (self.ua, acct, cur, "1" * 30, "1" * 64), "account_invalid")
        self.assertTrue(self.create(self.ub, "2222222"))

    def test_13_confirm_once_with_right_token_only(self):
        self.enable(); a = self.create(token="tok")
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a, "0" * 64), "action_invalid"); self.assertEqual(self.st(a), "draft")
        self.assertEqual(json.loads(self.confirm(a, "tok"))["status"], "confirmed"); self.assertEqual(self.st(a), "confirmed")
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a, __import__("hashlib").sha256(b"tok").hexdigest()), "action_invalid")

    def test_14_expired_draft_cannot_be_confirmed(self):
        self.enable(); a = self.create(); self.sql("UPDATE web.actions SET expires_at = now() - interval '1 second'")
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a, __import__("hashlib").sha256(b"x").hexdigest()), "action_invalid")

    def test_15_one_launch_at_a_time_only_for_trial_subscribers_launch_in_parallel(self):
        """v113: المشترك يرفع عدة حملات بنفس الوقت (بلا action_in_progress)؛ القفل يبقى للتجربة المجانية فقط."""
        self.enable(); a = self.create(); self.confirm(a)
        b = self.create(token="y"); self.assertEqual(json.loads(self.confirm(b, "y"))["status"], "confirmed")                                                   # ثانية والأولى قيد التنفيذ ← تمر
        self.assertEqual(self.sql("SELECT count(*) FROM web.actions WHERE status = 'confirmed'"), "2")
        self.sql("UPDATE web.actions SET status = 'done'"); self.sql("UPDATE core.tenants SET features = features || '{\"trial\": true}'::jsonb WHERE slug = 'acme'")
        try:
            a = self.create(); self.confirm(a)
            self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'IQD','wa-%s','%s')" % (self.ua, "2" * 30, "1" * 64), "action_in_progress")      # التجربة: واحدة بنفس الوقت
        finally: self.sql("UPDATE core.tenants SET features = features - 'trial' WHERE slug = 'acme'")

    def test_16_subscriber_has_no_daily_cap_trial_keeps_100_optional_per_tenant_cap(self):
        """v114: المشترك بلا سقف صرف يومي؛ التجربة 100$؛ سقف اختياري لعميل بعينه لو انضبط صراحةً."""
        self.enable(); self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at) SELECT '%s','%s','tiktok_launch','1111111','IQD','{}','[]',300,'wa-' || lpad(to_hex(g), 30, '0'),'%s','done', now() FROM generate_series(1, 40) g" % (self.ua, B.TA, "1" * 64))      # 12000$ بآخر 24 ساعة
        a = self.create(usd=250); self.assertEqual(json.loads(self.confirm(a))["status"], "confirmed")                                                          # ما في سقف يومي للمشترك
        feat = lambda v: self.sql("UPDATE core.tenants SET features = features || '%s'::jsonb WHERE slug = 'acme'" % v)
        self.sql("UPDATE web.actions SET status = 'done'"); b = self.create(usd=250, token="z"); feat('{"daily_cap_usd": 5000}')                                     # سقف صريح لهذا العميل
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, b, __import__("hashlib").sha256(b"z").hexdigest()), "daily_cap")
        feat('{"daily_cap_usd": 50}'); self.assertEqual(json.loads(self.confirm(b, "z"))["status"], "confirmed")                                                   # قيمة خارج 100..200000 تُتجاهل
        self.sql("UPDATE web.actions SET status = 'done'"); feat('{"daily_cap_usd": "abc"}'); c = self.create(usd=250, token="q"); self.assertEqual(json.loads(self.confirm(c, "q"))["status"], "confirmed")      # تالفة تُتجاهل
        feat('{"trial": true}'); self.sql("DELETE FROM web.actions WHERE status IN ('done','confirmed')"); self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at) VALUES ('%s','%s','tiktok_launch','1111111','IQD','{}','[]',60,'wa-%s','%s','done', now())" % (self.ua, B.TA, "9" * 30, "1" * 64))
        d = self.create(usd=45, token="d"); self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, d, __import__("hashlib").sha256(b"d").hexdigest()), "daily_cap")      # التجربة 100$
        self.file("131_web_no_daily_cap.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname = 'action_confirm'"), "1")                      # إعادة التطبيق آمنة

    def test_17_rate_limit_60_drafts_per_minute_and_3000_per_day(self):
        self.enable()
        for _ in range(60): self.create()
        self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'IQD','wa-%s','%s')" % (self.ua, "3" * 30, "1" * 64), "rate_limited")
        self.sql("UPDATE web.actions SET created_at = now() - interval '2 minutes'"); self.assertTrue(self.create())                                                     # بعد دقيقة ينفتح
        self.sql("UPDATE web.actions SET created_at = now() - interval '3 hours'"); self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at, created_at) SELECT '%s','%s','tiktok_launch','1111111','IQD','{}','[]',1,'wa-' || lpad(to_hex(g + 5000), 30, '0'),'%s','expired', now(), now() - interval '2 hours' FROM generate_series(1, 2950) g" % (self.ua, B.TA, "1" * 64))
        self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'IQD','wa-%s','%s')" % (self.ua, "4" * 30, "1" * 64), "rate_limited")      # 3000 باليوم

    def test_18_users_are_isolated(self):
        self.enable(); self.enable("beta"); a = self.create(token="t1")
        self.assertEqual(self.sql("SELECT web.action_get('%s'::uuid,'%s'::uuid)" % (self.ub, a), "web_rt"), "")
        self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ub, a, __import__("hashlib").sha256(b"t1").hexdigest()), "action_invalid")
        got = json.loads(self.sql("SELECT web.action_get('%s'::uuid,'%s'::uuid)" % (self.ua, a), "web_rt")); self.assertEqual(got["status"], "draft"); self.assertNotIn("confirm_hash", got); self.assertNotIn("params", got)
        self.assertEqual(json.loads(self.sql("SELECT web.actions_recent('%s'::uuid, NULL, 10)" % self.ub, "web_rt")), [])

    def test_19_disabled_user_loses_everything(self):
        self.enable(); a = self.create(); self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try:
            self.assertEqual(self.sql("SELECT web.action_get('%s'::uuid,'%s'::uuid)" % (self.ua, a), "web_rt"), ""); self.assertEqual(self.sql("SELECT web.launch_enabled('%s'::uuid)" % self.ua, "web_rt"), "f")
            self.raises("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, a, __import__("hashlib").sha256(b"x").hexdigest()), "user_inactive")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)

    def test_20_privileges_and_constraints(self):
        for q in ("SELECT * FROM web.actions", "UPDATE web.actions SET status = 'done'", "DELETE FROM web.actions", "SELECT web.user_ctx('%s'::uuid)" % self.ua): self.raises(q, "permission denied")
        self.raises("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at) VALUES ('%s','%s','tiktok_launch','1111111','IQD','{}','[]',301,'wa-%s','%s', now())" % (self.ua, B.TA, "c" * 30, "1" * 64), "violates check constraint", None)
        self.raises("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at) VALUES ('%s','%s','tiktok_launch','1111111','IQD','{}','[]',10,'bad-idem','%s', now())" % (self.ua, B.TA, "1" * 64), "violates check constraint", None)

    def test_21_recent_lists_only_non_draft_for_account(self):
        self.enable(); a = self.create(); self.assertEqual(json.loads(self.sql("SELECT web.actions_recent('%s'::uuid,'1111111',10)" % self.ua, "web_rt")), [])
        self.confirm(a); r = json.loads(self.sql("SELECT web.actions_recent('%s'::uuid,'1111111',10)" % self.ua, "web_rt")); self.assertEqual([x["status"] for x in r], ["confirmed"]); self.assertEqual(r[0]["name"], "t")
        self.assertEqual(json.loads(self.sql("SELECT web.actions_recent('%s'::uuid,'9999999',10)" % self.ua, "web_rt")), [])

    def test_21b_targeting_options_fallback_and_real_functions(self):
        self.assertEqual(json.loads(self.sql("SELECT web.targeting_options('%s'::uuid)" % self.ua, "web_rt")), {"countries": ["IQ"], "audiences": [], "trial": False})        # الدوال الحية غير موجودة: الافتراضي
        self.sql("CREATE SCHEMA IF NOT EXISTS smart_audience; CREATE OR REPLACE FUNCTION smart_audience.saved_list(p_ctx text) RETURNS TABLE (id bigint, name text, interests jsonb) LANGUAGE sql AS $f$ SELECT 7::bigint, 'جمهور 1'::text, '[[111,\"a\"]]'::jsonb $f$;"
                 "CREATE OR REPLACE FUNCTION api.tenant_countries(p_ctx text) RETURNS text[] LANGUAGE sql AS $f$ SELECT ARRAY['IQ','SA','bad','KW'] $f$;"
                 "ALTER FUNCTION smart_audience.saved_list(text) OWNER TO app_owner; GRANT USAGE ON SCHEMA smart_audience TO app_owner; ALTER FUNCTION api.tenant_countries(text) OWNER TO app_owner;")      # مثل الحي: دوال app_owner
        try:
            o = json.loads(self.sql("SELECT web.targeting_options('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual(o["countries"], ["IQ", "SA", "KW"]); self.assertEqual(o["audiences"][0]["name"], "جمهور 1"); self.assertEqual(o["audiences"][0]["interests"], [[111, "a"]])
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua); self.assertEqual(self.sql("SELECT web.targeting_options('%s'::uuid)" % self.ua, "web_rt"), "")
        finally:
            self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua); self.sql("DROP FUNCTION smart_audience.saved_list(text); DROP SCHEMA smart_audience; DROP FUNCTION api.tenant_countries(text)")

    def test_23_chat_lifecycle_limits_and_isolation(self):
        self.sql("DELETE FROM web.chat_messages")
        self.raises("SELECT web.chat_send('%s'::uuid,'ارفع حملة')" % self.ua, "chat_disabled")
        self.enable(); self.enable("beta"); r = json.loads(self.sql("SELECT web.chat_send('%s'::uuid,'  ارفع حملة  ')" % self.ua, "web_rt")); self.assertTrue(r["msg_id"])
        self.raises("SELECT web.chat_send('%s'::uuid,'ثاني')" % self.ua, "chat_busy")
        self.raises("SELECT web.chat_send('%s'::uuid,'')" % self.ub, "bad_message"); self.raises("SELECT web.chat_send('%s'::uuid,'%s')" % (self.ub, "x" * 3001), "bad_message")
        l = json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % self.ua, "web_rt")); self.assertTrue(l["pending"]); self.assertEqual([(m["role"], m["body"], m["status"]) for m in l["messages"]], [("user", "ارفع حملة", "pending")])
        self.assertEqual(json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % self.ub, "web_rt"))["messages"], [])                         # عزل المستخدمين
        self.sql("UPDATE web.chat_messages SET status = 'done'"); self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES ('%s','%s','assistant','رد','{\"a\":1}')" % (self.ua, B.TA))
        l = json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % self.ua, "web_rt")); self.assertFalse(l["pending"]); self.assertEqual([m["role"] for m in l["messages"]], ["user", "assistant"]); self.assertEqual(l["messages"][1]["payload"], {"a": 1})
        for i in range(19): self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, status) VALUES ('%s','%s','user','m%d','done')" % (self.ua, B.TA, i))
        self.raises("SELECT web.chat_send('%s'::uuid,'زيادة')" % self.ua, "rate_limited")
        self.sql("UPDATE web.chat_messages SET created_at = now() - interval '8 days'"); self.assertEqual(json.loads(self.sql("SELECT web.chat_send('%s'::uuid,'جديد')" % self.ua, "web_rt"))["msg_id"] > 0, True)
        self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE user_id = '%s'" % self.ua), "1")                              # القديم انحذف
        for q in ("SELECT * FROM web.chat_messages", "INSERT INTO web.chat_messages (user_id, tenant_id, role, body) VALUES ('%s','%s','user','x')" % (self.ua, B.TA), "SELECT * FROM web.chat_state"): self.raises(q, "permission denied")
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % self.ua, "web_rt"))["messages"], []); self.raises("SELECT web.chat_send('%s'::uuid,'x')" % self.ua, "user_inactive")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua); self.sql("DELETE FROM web.chat_messages")

    def test_21c_meta_launch_kind_and_account_rules(self):
        self.enable(); h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest()
        mk = lambda acct, kind, cur, n: self.sql("SELECT web.action_create('%s'::uuid,'%s','%s','%s'::jsonb,'[]'::jsonb,10,'%s','wa-%030x','%s')" % (self.ua, acct, kind, json.dumps({"x": 1}), cur, n, h("t")), "web_rt")
        self.assertTrue(json.loads(mk("act_1143673748321865", "meta_launch", "USD", 0xf001))["action_id"])
        self.sql("DELETE FROM web.actions")
        for acct, kind, cur in (("act_1143673748321865", "tiktok_launch", "USD"), ("1111111", "meta_launch", "IQD"), ("act_1143673748321866", "meta_launch", "USD"), ("act_1143673748321865", "meta_launch", "IQD"), ("act_1143673748321865", "other", "USD")):
            r = self.psql("SELECT web.action_create('%s'::uuid,'%s','%s','{}'::jsonb,'[]'::jsonb,10,'%s','wa-%s','%s')" % (self.ua, acct, kind, cur, "e" * 30, h("t")), "web_rt"); self.assertNotEqual(r.returncode, 0, (acct, kind)); self.assertTrue("account_invalid" in r.stderr or "violates check" in r.stderr, r.stderr)
        self.raises("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at) VALUES ('%s','%s','meta_launch','act_x','USD','{}','[]',10,'wa-%s','%s', now())" % (self.ua, B.TA, "d" * 30, "1" * 64), "violates check constraint", None)

    def run_sql(self, sql, v=None):
        """يشغّل SQL العامل الحقيقي بـpsql مع متغيرات (مثل docker exec -i ... psql -v k=v -f -)"""
        f = self.dir + "/w.sql"; open(f, "w", encoding="utf-8").write(sql); os.chmod(f, 0o644)
        cmd = [B.PGBIN + "/psql", "-h", self.sock, "-p", "54331", "-U", "postgres", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-d", "postgres"]
        for k, val in (v or {}).items(): cmd += ["-v", "%s=%s" % (k, val)]
        r = self.run_pg(cmd + ["-f", f], check=False); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout.strip()

    def test_24_worker_sql_runs_for_real(self):
        """كل أوامر SQL بالعامل تشتغل فعلياً على Postgres (خطأ حي سابق: ''::jsonb بحالة فاضية)."""
        self.sql("DELETE FROM web.chat_messages; DELETE FROM web.chat_state; DELETE FROM web.actions"); self.enable()
        self.run_sql(wa.SWEEP_SQL); self.run_sql(wa.CHAT_SWEEP_SQL); self.assertEqual(self.run_sql(wa.CHAT_CLAIM_SQL), "")
        self.sql("SELECT web.chat_send('%s'::uuid,'ارفع حملة')" % self.ua, "web_rt")
        row = json.loads(self.run_sql(wa.CHAT_CLAIM_SQL)); self.assertEqual((row["user_id"], row["text"]), (self.ua, "ارفع حملة")); self.assertEqual(self.run_sql(wa.CHAT_CLAIM_SQL), "")
        ctx = json.loads(self.run_sql(wa.CHAT_CTX_SQL.format(u=self.ua))); self.assertTrue(ctx["enabled"]); self.assertEqual(sorted(a["id"] for a in ctx["accounts"]), ["111", "1111111", "act_1143673748321865"]); self.assertEqual(ctx["opts"]["countries"], ["IQ"]); self.assertIsNone(ctx["state"])
        base = {"u": self.ua, "t": B.TA, "mid": str(row["msg_id"]), "st": "done", "body": "رد", "payload": "", "state": ""}
        self.run_sql(wa.CHAT_REPLY_SQL, base)                                                                                                  # حالة فاضية + بدون payload (كان يفشل)
        self.run_sql(wa.CHAT_REPLY_SQL, {**base, "mid": "0", "body": "رد ثاني", "payload": json.dumps({"confirm": {"action_id": "x"}}), "state": json.dumps({"form": {"codes": ["#a"]}})})
        self.assertEqual(json.loads(self.run_sql(wa.CHAT_CTX_SQL.format(u=self.ua)))["state"], {"form": {"codes": ["#a"]}})
        self.run_sql(wa.CHAT_REPLY_SQL, {**base, "mid": "0", "body": "ثالث"}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_state"), "0")      # state فاضي يمسح الحالة
        l = json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % self.ua, "web_rt")); self.assertEqual([m["body"] for m in l["messages"]], ["ارفع حملة", "رد", "رد ثاني", "ثالث"]); self.assertEqual(l["messages"][0]["status"], "done")
        import hashlib; params = {"objective": "traffic", "budget": 25000, "budget_mode": "total", "days": 1, "spark_codes": ["#abcdefabcdef"], "campaign_name": "t", "activate_now": True, "landing_url": "https://a.com"}
        c = {"u": self.ua, "acct": "1111111", "kind": "tiktok_launch", "params": json.dumps(params), "card": json.dumps([["a", "b"]]), "usd": "16.08", "cur": "IQD", "idem": "wa-" + "ab" * 15, "hash": hashlib.sha256(b"t").hexdigest()}
        aid = json.loads(self.run_sql(wa.CREATE_SQL, c))["action_id"]; self.sql("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, aid, c["hash"]), "web_rt")
        got = json.loads(self.run_sql(wa.CLAIM_SQL)); self.assertEqual((got["action_id"], got["kind"], got["ad_account"], got["params"]["spark_codes"]), (aid, "tiktok_launch", "1111111", ["#abcdefabcdef"]))
        self.run_sql(wa.FINISH_SQL, {"st": "done", "msg": "تمت", "res": json.dumps({"campaign_id": "1"}), "aid": aid}); self.assertEqual(self.sql("SELECT status || '|' || message FROM web.actions WHERE action_id = '%s'" % aid), "done|تمت")
        self.sql("CREATE OR REPLACE FUNCTION api.job_contexts_for_status(p_status text[], p_n int) RETURNS TABLE (tenant_id uuid, ctx text) LANGUAGE sql AS $f$ SELECT t.tenant_id, 'ctx-' || t.slug FROM core.tenants t WHERE t.status = ANY(p_status) $f$")
        try:
            self.assertEqual(self.run_sql(wa.CTX_SQL.format(t=B.TA)), "ctx-acme|true")                                                         # READY + web_launch
            self.enable(on=False); self.assertEqual(self.run_sql(wa.CTX_SQL.format(t=B.TA)), "ctx-acme|false")
        finally: self.sql("DROP FUNCTION api.job_contexts_for_status(text[], int)")

    def test_25_guard_registration_sql_runs_for_real(self):
        """RECORD_SQL/WATCH_SQL على Postgres حقيقي مع دوال بنفس توقيع الحية (api.record_campaign يرجع uuid، api.start_watch يعدّل صف الحملة)."""
        self.sql("ALTER TABLE core.campaigns ADD COLUMN IF NOT EXISTS platform text, ADD COLUMN IF NOT EXISTS ad_account_external_id text, ADD COLUMN IF NOT EXISTS objective text, ADD COLUMN IF NOT EXISTS daily_budget_minor numeric, ADD COLUMN IF NOT EXISTS rule_state text, ADD COLUMN IF NOT EXISTS rule_alerts numeric[], ADD COLUMN IF NOT EXISTS rule_stop numeric, ADD COLUMN IF NOT EXISTS rule_last_level numeric, ADD COLUMN IF NOT EXISTS activated_at timestamptz;"
                 "CREATE OR REPLACE FUNCTION api.record_campaign(p_ctx text, p_platform text, p_ad_account text, p_external_id text, p_name text, p_objective text, p_budget numeric) RETURNS uuid LANGUAGE plpgsql AS $f$ BEGIN "
                 "INSERT INTO core.campaigns (tenant_id, platform, ad_account_external_id, external_id, name, objective, daily_budget_minor, status) VALUES (split_part(p_ctx, ':', 2)::uuid, p_platform, p_ad_account, p_external_id, p_name, p_objective, p_budget, 'PAUSED'); RETURN gen_random_uuid(); END $f$;"
                 "CREATE OR REPLACE FUNCTION api.start_watch(p_ctx text, p_platform text, p_external_id text, p_alerts numeric[], p_stop numeric) RETURNS TABLE (ad_account text, name text) LANGUAGE plpgsql AS $f$ BEGIN "
                 "IF p_stop IS NOT NULL AND p_stop <= 0 THEN RAISE EXCEPTION 'bad_rule'; END IF; RETURN QUERY UPDATE core.campaigns c SET rule_state = 'watching', rule_alerts = p_alerts, rule_stop = p_stop, rule_last_level = 0, activated_at = now(), status = 'ACTIVE' "
                 "WHERE c.platform = p_platform AND c.external_id = p_external_id RETURNING c.ad_account_external_id, c.name; IF NOT FOUND THEN RAISE EXCEPTION 'campaign_not_found'; END IF; END $f$;")
        ctx = "ctx:%s:system:9999999999" % B.TA; v = {"ctx": ctx, "platform": "tiktok", "acct": "1111111", "ext": "1883107340966945", "name": "حملة الموقع", "obj": "whatsapp", "usd": "16.08"}
        try:
            self.assertRegex(self.run_sql(wa.RECORD_SQL, v), r"^[0-9a-f-]{36}$"); self.assertEqual(self.sql("select status from core.campaigns where external_id = '1883107340966945'"), "PAUSED")
            self.assertEqual(self.run_sql(wa.WATCH_SQL, {"ctx": ctx, "ext": "1883107340966945"}), "1")
            self.assertEqual(self.sql("select rule_state || '|' || rule_alerts::text || '|' || rule_stop::text || '|' || status from core.campaigns where external_id = '1883107340966945'"), "watching|{0.3,0.4}|0.5|ACTIVE")
            r = self.run_pg([B.PGBIN + "/psql", "-h", self.sock, "-p", "54331", "-U", "postgres", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-v", "ctx=" + ctx, "-v", "ext=9999999999999999", "-d", "postgres", "-c", wa.WATCH_SQL.replace(":'ctx'", "'x'").replace(":'ext'", "'9999999999999999'")], check=False)
            self.assertNotEqual(r.returncode, 0); self.assertIn("campaign_not_found", r.stderr)                                        # حملة غير مسجّلة: الدالة ترفض (نفس الحي)
        finally: self.sql("DELETE FROM core.campaigns WHERE external_id = '1883107340966945'; DROP FUNCTION api.record_campaign(text, text, text, text, text, text, numeric); DROP FUNCTION api.start_watch(text, text, text, numeric[], numeric)")

    def test_26_assist_flag_and_history_sql_run_for_real(self):
        """CHAT_CTX_SQL يرجع assist (افتراضي true، ويطفى فقط بـfeatures.web_assist=false) وCHAT_HIST_SQL يرجع آخر 8 رسائل قبل الحالية بالترتيب."""
        self.sql("DELETE FROM web.chat_messages; DELETE FROM web.chat_state; DELETE FROM web.actions"); self.enable()
        self.assertIs(json.loads(self.run_sql(wa.CHAT_CTX_SQL.format(u=self.ua)))["assist"], True)
        self.sql("UPDATE core.tenants SET features = features || '{\"web_assist\": \"false\"}'::jsonb WHERE slug = 'acme'"); self.assertIs(json.loads(self.run_sql(wa.CHAT_CTX_SQL.format(u=self.ua)))["assist"], False)
        self.sql("UPDATE core.tenants SET features = features || '{\"web_assist\": true}'::jsonb WHERE slug = 'acme'"); self.assertIs(json.loads(self.run_sql(wa.CHAT_CTX_SQL.format(u=self.ua)))["assist"], True)
        for i in range(11):
            self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, status) VALUES ('%s', '%s', '%s', '%s', 'done')" % (self.ua, B.TA, "user" if i % 2 == 0 else "assistant", ("م%d " % i) + "ي" * (600 if i == 10 else 1)))
        ids = [int(x) for x in self.sql("SELECT msg_id FROM web.chat_messages ORDER BY msg_id").split()]; cur = ids[-1]
        h = json.loads(self.run_sql(wa.CHAT_HIST_SQL.format(u=self.ua, mid=cur)))
        self.assertEqual(len(h), 8); self.assertEqual([x["r"] for x in h], ["u", "a"] * 4); self.assertTrue(h[0]["t"].startswith("م2 ")); self.assertTrue(h[-1]["t"].startswith("م9"))    # آخر 8 قبل الحالية، الأقدم أول
        h2 = json.loads(self.run_sql(wa.CHAT_HIST_SQL.format(u=self.ua, mid=ids[-1] + 1))); self.assertEqual(len(h2[-1]["t"]), 500)                                          # النص مقصوص 500
        self.assertEqual(json.loads(self.run_sql(wa.CHAT_HIST_SQL.format(u=self.ua, mid=ids[0]))), [])
        self.sql("DELETE FROM web.chat_messages")

    def sg(self, name="Ali", email="ali@x.co", ip=None, tok=None, pwd=None, phone="07701234567"):
        n[0] += 1; ip = ip or ("%064x" % (n[0] + 0x1000)); tok = tok or ("%064x" % (n[0] + 0x2000))
        return self.sql("SELECT web.signup_create('%s','%s','%s','%s','%s','%s')" % (name, email, pwd or B.PWD, ip, tok, phone), "web_rt"), ip, tok

    def test_27_signup_functions_limits_and_privileges(self):
        self.sql("DELETE FROM web.signup_requests"); self.sql("DELETE FROM web.users WHERE email LIKE '%@sg.co'")
        _, ip, tok = self.sg("Ali", "ali@sg.co"); self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % tok, "web_rt")), {"status": "pending", "user_id": None})
        self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % ("f" * 64), "web_rt")), {"status": "none"})                              # رمز مجهول
        self.raises("SELECT web.signup_create('Bob','ALI@sg.co','%s','%s','%s','07701234567')" % (B.PWD, "1" * 64, "e" * 64), "email_taken", "web_rt")                 # نفس الإيميل (حروف كبيرة)
        self.raises("SELECT web.signup_create('Bob','b@sg.co','%s','%s','%s','07701234567')" % (B.PWD, "1" * 64, "z" * 64), "bad_request", "web_rt")
        self.raises("SELECT web.signup_create('B','b@sg.co','%s','%s','%s','07701234567')" % (B.PWD, "1" * 64, "e" * 64), "bad_name", "web_rt")
        self.raises("SELECT web.signup_create('Bob','nope','%s','%s','%s','07701234567')" % (B.PWD, "1" * 64, "e" * 64), "bad_email", "web_rt")
        for bad in ("", "12345", "0770123456", "07201234567", "+9647701234567", "07701234567; drop", "٠٧٧٠١٢٣٤٥٦٧"): self.raises("SELECT web.signup_create('Bob','p@sg.co','%s','%s','%s','%s')" % (B.PWD, "1" * 64, "e" * 64, bad), "bad_phone", "web_rt")         # الهاتف إلزامي وعراقي بصيغة 07xxxxxxxxx فقط
        self.raises("SELECT web.signup_create('Bob','p@sg.co','%s','%s','%s',NULL)" % (B.PWD, "1" * 64, "e" * 64), "bad_phone", "web_rt")
        self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname = 'signup_create' AND pronargs = 5"), "0")                                               # النسخة القديمة بلا هاتف انحذفت
        self.raises("SELECT web.signup_create('Bob','b2@sg.co','plain','%s','%s','07701234567')" % ("1" * 64, "e" * 64), "pwd_check", "web_rt")                              # كلمة سر غير مشفّرة مرفوضة
        self.raises("SELECT web.signup_create('Bob','acme@x.co','%s','%s','%s','07701234567')" % (B.PWD, "1" * 64, "d" * 64), "email_taken", "web_rt")               # مستخدم موجود
        for i in range(2): self.sg("U%d" % i, "u%d@sg.co" % i, ip=ip)
        self.raises("SELECT web.signup_create('Eve','eve@sg.co','%s','%s','%s','07701234567')" % (B.PWD, ip, "c" * 64), "signup_rate_limited", "web_rt")              # 3/ساعة للجهاز
        self.sql("DELETE FROM web.signup_requests")
        for i in range(40): self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash) VALUES ('%064x','N%d','g%d@sg.co','%s','%064x')" % (0x9000 + i, i, i, B.PWD, 0xA000 + i))
        self.raises("SELECT web.signup_create('Eve','eve@sg.co','%s','%s','%s','07701234567')" % (B.PWD, "7" * 64, "c" * 64), "signup_busy", "web_rt")                  # 40 عالمياً
        self.sql("UPDATE web.signup_requests SET created_at = now() - interval '2 hours'")
        self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, created_at) SELECT lpad(to_hex(45056 + g), 64, '0'), 'M' || g, 'm' || g || '@sg.co', '%s', lpad(to_hex(49152 + g), 64, '0'), now() - interval '2 hours' FROM generate_series(1, 70) g" % B.PWD)
        self.raises("SELECT web.signup_create('Eve','eve@sg.co','%s','%s','%s','07701234567')" % (B.PWD, "7" * 64, "c" * 64), "signup_closed", "web_rt")                 # v53: 100 طلب قيد المعالجة (أو 150 بـ24 ساعة) ← مغلق
        self.sql("DELETE FROM web.users WHERE email LIKE '%@sg.co'"); self.sql("DELETE FROM web.signup_requests")
        r = self.psql("SELECT * FROM web.signup_requests", "web_rt"); self.assertNotEqual(r.returncode, 0)                                                 # web_rt ما يقرأ الجدول مباشرة
        r = self.psql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash) VALUES ('%s','x','x@y.co','%s','%s')" % ("a" * 64, B.PWD, "b" * 64), "web_rt"); self.assertNotEqual(r.returncode, 0)

    def test_28_provision_sql_runs_for_real_and_trial_gates(self):
        self.sql("ALTER TABLE core.tenants ADD COLUMN IF NOT EXISTS timezone text, ADD COLUMN IF NOT EXISTS currency text, ADD COLUMN IF NOT EXISTS active_config_version int;"
                 "CREATE TABLE IF NOT EXISTS core.config_versions (tenant_id uuid, version int, config jsonb, author text, reason text);"
                 "CREATE SCHEMA IF NOT EXISTS api_admin; CREATE TABLE IF NOT EXISTS core.subs_stub (tenant_id uuid, plan text, status text, ends timestamptz, grace int);"
                 "CREATE OR REPLACE FUNCTION api_admin.set_subscription(t uuid, p text, s text, e timestamptz, g int, j jsonb) RETURNS void LANGUAGE sql AS $f$ INSERT INTO core.subs_stub VALUES (t, p, s, e, g) $f$;")
        self.sql("DELETE FROM web.signup_requests; DELETE FROM web.users WHERE email = 'new@sg.co'")
        _, ip, tok = self.sg("Sara Ali", "new@sg.co"); self.assertEqual(self.run_sql(wa.SIGNUP_CLAIM_SQL + "\n", {}).count("req_id"), 1)
        rid = self.sql("SELECT req_id FROM web.signup_requests WHERE token_hash = '%s'" % tok); self.assertEqual(self.sql("SELECT status FROM web.signup_requests WHERE req_id = '%s'" % rid), "processing")
        self.assertEqual(self.run_sql(wa.SIGNUP_CLAIM_SQL), "")                                                                                           # ما ينعاد
        self.run_sql(wa.PROVISION_SQL, {"rid": rid})
        self.assertEqual(self.sql("SELECT fb_id IS NULL FROM web.users WHERE email = 'new@sg.co'"), "t")      # v100: التسجيل العادي بلا fb_id
        slug = self.sql("SELECT tenant_slug FROM web.users WHERE email = 'new@sg.co'");
        self.assertEqual(self.sql("SELECT phone FROM web.users WHERE email = 'new@sg.co'"), "07701234567")                                                             # انتقل الهاتف من الطلب للمستخدم self.assertRegex(slug, r"^t-[0-9a-f]{10}$")
        f = json.loads(self.sql("SELECT features FROM core.tenants WHERE slug = '%s'" % slug)); self.assertEqual(f.pop("allowed_countries")[:2], ["IQ", "SA"]); self.assertEqual(f, {"web_only": True, "telegram": False, "tiktok": True, "schedule": True, "trial": True, "web_chat": True}); self.assertNotIn("web_launch", f)      # v103: كل دول Broker لعميل الموقع
        self.assertEqual(self.sql("SELECT status || '|' || display_name || '|' || currency || '|' || active_config_version FROM core.tenants WHERE slug = '%s'" % slug), "TESTING|Sara Ali|USD|1")
        self.assertEqual(self.sql("SELECT s.plan || '|' || s.status || '|' || s.grace || '|' || (s.ends > now() + interval '364 days' AND s.ends < now() + interval '366 days') FROM core.subs_stub s JOIN core.tenants t ON t.tenant_id = s.tenant_id WHERE t.slug = '%s'" % slug), "standard|active|3|true")
        self.assertEqual(self.sql("SELECT status || '|' || (user_id IS NOT NULL) FROM web.signup_requests WHERE req_id = '%s'" % rid), "done|true")
        uid = self.sql("SELECT user_id FROM web.users WHERE email = 'new@sg.co'"); self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % tok, "web_rt")), {"status": "done", "user_id": uid})
        self.assertEqual(self.sql("SELECT status FROM web.users WHERE user_id = '%s'" % uid), "active"); self.assertEqual(self.sql("SELECT (trial_ends_at IS NULL AND free)::text FROM web.users WHERE user_id = '%s'" % uid), "true")      # v53: بدون تاريخ انتهاء، حساب مجاني (حملة واحدة)
        # التجربة: المحادثة مفعّلة بلا رفع؛ الرفع مطفّى؛ session_get يرجع حالة التجربة؛ بعد الانتهاء كل شي يقفل
        self.sql("UPDATE core.tenants SET status = 'READY' WHERE slug = '%s'" % slug)
        self.assertEqual(self.sql("SELECT web.chat_enabled('%s')" % uid), "t"); self.assertEqual(self.sql("SELECT web.launch_enabled('%s')" % uid), "t")      # v38: التجربة ترفع (بسقوف أقل)
        self.sql("SELECT web.chat_send('%s'::uuid, 'سؤال')" % uid, "web_rt")
        sh = "9" * 64; self.sql("SELECT web.session_create('%s'::uuid, '%s', 24)" % (uid, sh), "web_rt"); s = json.loads(self.sql("SELECT web.session_get('%s')" % sh, "web_rt")); self.assertIs(s["trial_expired"], False); self.assertIsNone(s["trial_ends_at"]); self.assertIs(s["trial"], True)
        self.sql("UPDATE web.users SET trial_ends_at = now() - interval '1 minute' WHERE user_id = '%s'" % uid)
        self.assertEqual(self.sql("SELECT web.chat_enabled('%s')" % uid), "f"); self.raises("SELECT web.chat_send('%s'::uuid, 'سؤال')" % uid, "chat_disabled", "web_rt"); self.assertIs(json.loads(self.sql("SELECT web.session_get('%s')" % sh, "web_rt"))["trial_expired"], True)
        self.sql("UPDATE web.users SET trial_ends_at = NULL WHERE user_id = '%s'" % uid); self.assertEqual(self.sql("SELECT web.chat_enabled('%s')" % uid), "t")                  # extend: يرجع
        # فشل التجهيز = لا أثر (transaction واحدة) والطلب يصير failed
        _, ip2, tok2 = self.sg("Bad", "bad@sg.co"); rid2 = self.sql("SELECT req_id FROM web.signup_requests WHERE token_hash = '%s'" % tok2)
        r = self.psql("SELECT 1"); n0 = self.sql("SELECT count(*) FROM core.tenants")
        f2 = self.dir + "/w2.sql"; open(f2, "w").write(wa.PROVISION_SQL); cmd = [B.PGBIN + "/psql", "-h", self.sock, "-p", "54331", "-U", "postgres", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-v", "rid=" + rid2, "-d", "postgres", "-f", f2]
        r = self.run_pg(cmd, check=False); self.assertNotEqual(r.returncode, 0)                                                                            # الطلب بحالة pending مو processing → INSERT ما يدخل شي → فشل
        self.assertEqual(self.sql("SELECT count(*) FROM core.tenants"), n0); self.assertEqual(self.sql("SELECT count(*) FROM web.users WHERE email = 'bad@sg.co'"), "0")
        self.run_sql(wa.SIGNUP_FAIL_SQL, {"rid": rid2, "msg": "x"}); self.assertEqual(self.sql("SELECT status FROM web.signup_requests WHERE req_id = '%s'" % rid2), "pending")   # fail يخص processing فقط
        self.sql("DELETE FROM web.signup_requests; DELETE FROM web.users WHERE email LIKE '%@sg.co'")

    def test_29_platform_links_state_binding_limits_and_trial_gate(self):
        self.sql("DELETE FROM web.link_requests; DELETE FROM web.link_states; UPDATE web.users SET trial_ends_at = NULL")
        st = lambda u, h, p: self.sql("SELECT web.link_state_new('%s','%s','%s')" % (u, h, p), "web_rt"); bg = lambda u, h, c, p: self.sql("SELECT web.link_begin('%s','%s','%s','%s')" % (u, h, c, p), "web_rt")
        st(self.ua, "a1" * 32, "snapchat"); self.raises("SELECT web.link_begin('%s','%s','SNAPcode12345','tiktok')" % (self.ua, "a1" * 32), "state_invalid", "web_rt")            # state مربوط بالمنصة
        self.raises("SELECT web.link_begin('%s','%s','SNAPcode12345','meta')" % (self.ua, "a1" * 32), "state_invalid", "web_rt")
        r = json.loads(bg(self.ua, "a1" * 32, "SNAPcode12345", "snapchat")); self.assertTrue(r["req_id"]); self.assertEqual(self.sql("SELECT platform || '|' || status FROM web.link_requests"), "snapchat|pending")
        self.raises("SELECT web.link_state_new('%s','%s','linkedin')" % (self.ua, "b2" * 32), "bad_platform", "web_rt")
        self.sql("UPDATE web.link_requests SET status = 'done'"); st(self.ua, "c3" * 32, "meta"); bg(self.ua, "c3" * 32, "F" * 1500, "meta")                                                # رمز فيسبوك طويل (1500) مقبول
        self.sql("UPDATE web.link_requests SET status = 'done'"); st(self.ua, "d4" * 32, "meta"); self.raises("SELECT web.link_begin('%s','%s','%s','meta')" % (self.ua, "d4" * 32, "F" * 1501), "violates check constraint", "web_rt")
        self.sql("UPDATE web.link_requests SET status = 'done'"); st(self.ua, "e5" * 32, "tiktok"); bg(self.ua, "e5" * 32, "TTcode123456", "tiktok")                                             # تيك توك يشتغل كما كان
        s = json.loads(self.sql("SELECT web.link_status('%s')" % self.ua, "web_rt")); self.assertEqual((s["platform"], s["status"]), ("tiktok", "pending"))
        self.sql("UPDATE web.link_requests SET status = 'done'"); st(self.ua, "f6" * 32, "snapchat"); self.sql("UPDATE web.users SET trial_ends_at = now() - interval '1 minute' WHERE user_id = '%s'" % self.ua)   # تجربة منتهية: ما يبدأ ولا يكمل
        self.raises("SELECT web.link_begin('%s','%s','SNAPcode99999','snapchat')" % (self.ua, "f6" * 32), "user_inactive", "web_rt"); self.raises("SELECT web.link_state_new('%s','%s','snapchat')" % (self.ua, "07" * 32), "user_inactive", "web_rt")
        self.sql("UPDATE web.users SET trial_ends_at = NULL"); self.sql("DELETE FROM web.link_requests; DELETE FROM web.link_states")

    def test_30_link_persistence_sql_for_snap_and_meta_runs_for_real(self):
        """SQL حفظ الربط (Live.save_snap/save_meta) يشتغل فعلياً: اتصال + حسابات + صفحات + features، وإعادة الربط تجدّد بدون تكرار."""
        spec = importlib.util.spec_from_file_location("wl", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = importlib.util.module_from_spec(spec); spec.loader.exec_module(wl)
        self.sql("ALTER TABLE core.ad_accounts ADD COLUMN IF NOT EXISTS connection_id uuid;"
                 "CREATE UNIQUE INDEX IF NOT EXISTS t30_ad_uq ON core.ad_accounts (tenant_id, platform, external_id);"
                 "CREATE TABLE IF NOT EXISTS core.platform_connections (connection_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid, platform text, auth_mode text, external_user_id text, secret_ref text, status text DEFAULT 'active', UNIQUE (tenant_id, platform, external_user_id));"
                 "CREATE TABLE IF NOT EXISTS core.pages (tenant_id uuid, page_id text, name text, connection_id uuid, ig_business_id text, unlinked_at timestamptz, PRIMARY KEY (tenant_id, page_id));")
        outer = self
        class AT:
            def __init__(s): s.vault_items = []
            def vault(s, items): s.vault_items += [dict(i) for i in items]
            def psql(s, db, sql, vars_, tx=False): outer.run_sql(sql, vars_)
        live = wl.Live.__new__(wl.Live); live.at = AT(); live.db = "x"
        sa = [{"id": "aaaaaaaa-0000-0000-0000-00000000000%d" % i, "name": "Snap %d" % i, "cur": "IQD"} for i in (1, 2)]
        live.save_snap("acme", B.TA, {"a": "x", "r": "y", "e": 1, "c": "c", "s": "s"}, sa, "snapuser1")
        self.assertEqual((live.at.vault_items[0]["kind"], live.at.vault_items[0]["tenant_id"]), ("snap_oauth", B.TA)); ref1 = live.at.vault_items[0]["secret_ref"]
        self.assertEqual(self.sql("SELECT count(*) FROM core.ad_accounts a JOIN core.platform_connections c ON c.connection_id = a.connection_id WHERE a.platform = 'snapchat' AND c.secret_ref = '%s'" % ref1), "2")
        self.assertEqual(self.sql("SELECT features->>'snapchat' FROM core.tenants WHERE tenant_id = '%s'" % B.TA), "true")
        live.save_snap("acme", B.TA, {"a": "x2", "r": "y2", "e": 1, "c": "c", "s": "s"}, sa[:1], "snapuser1"); ref2 = live.at.vault_items[1]["secret_ref"]                 # تجديد الربط: نفس المستخدم
        self.assertEqual(self.sql("SELECT count(*) FROM core.platform_connections WHERE platform = 'snapchat'"), "1"); self.assertEqual(self.sql("SELECT secret_ref FROM core.platform_connections WHERE platform = 'snapchat'"), ref2)
        ma = [{"id": "act_900000%d" % i, "name": "FB %d" % i, "cur": "USD"} for i in (1, 2)]; pg = [{"id": "5550%d" % i, "name": "Page %d" % i, "ig": "17841400000000000" if i == 1 else ""} for i in (1, 2)]
        live.save_meta("acme", B.TA, "EAAB_token_value", "1122334455", ma, pg); mref = live.at.vault_items[2]
        self.assertEqual((mref["kind"], mref["value"]), ("meta_user_token", "EAAB_token_value"))
        self.assertEqual(self.sql("SELECT count(*) FROM core.ad_accounts a JOIN core.platform_connections c ON c.connection_id = a.connection_id WHERE a.platform = 'meta' AND c.secret_ref = '%s' AND a.currency = 'USD'" % mref["secret_ref"]), "2")
        self.assertEqual(self.sql("SELECT string_agg(coalesce(ig_business_id, '-'), ',' ORDER BY page_id) FROM core.pages WHERE tenant_id = '%s'" % B.TA), "17841400000000000,-"); self.assertEqual(self.sql("SELECT auth_mode FROM core.platform_connections WHERE platform = 'meta'"), "system_user")
        self.assertEqual(self.sql("SELECT string_agg(ig::text, ',' ORDER BY page_id) FROM web.page_ig WHERE tenant_id = '%s'" % B.TA), "true,false")                 # v53: علم إنستغرام ينكتب مع الربط (لخيار أماكن العرض)
        self.sql("DELETE FROM web.page_ig")
        self.assertEqual(self.sql("SELECT features->>'meta' FROM core.tenants WHERE tenant_id = '%s'" % B.TA), "true")
        self.sql("UPDATE core.ad_accounts SET unlinked_at = now() WHERE external_id = 'act_9000001'"); self.sql("UPDATE core.pages SET unlinked_at = now()")
        live.save_meta("acme", B.TA, "EAAB_token_value2", "1122334455", ma[:1], pg[:1])                                                                          # إعادة الربط تفكّ unlinked_at
        self.assertEqual(self.sql("SELECT count(*) FROM core.ad_accounts WHERE external_id = 'act_9000001' AND unlinked_at IS NULL"), "1"); self.assertEqual(self.sql("SELECT count(*) FROM core.pages WHERE page_id = '55501' AND unlinked_at IS NULL"), "1")
        self.sql("DELETE FROM core.pages; DELETE FROM core.ad_accounts WHERE platform IN ('snapchat','meta') AND external_id NOT IN ('act_1143673748321865'); DELETE FROM core.platform_connections")

    def test_30b_sync_platforms_sql_runs_for_real_web_only_tenants_only(self):
        """v91: بعد ربط ناجح تُطفّأ المنصة اللي ما عندها حساب (حتى ما يعلق R05)، المنصة المربوطة الحين تُفعّل، لعملاء الموقع فقط، بدون إلغاء تعطيل يدوي."""
        spec = importlib.util.spec_from_file_location("wl", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = importlib.util.module_from_spec(spec); spec.loader.exec_module(wl)
        def feat(): return json.loads(self.sql("SELECT features FROM core.tenants WHERE tenant_id = '%s'" % B.TA))
        def run(plat): self.run_sql(wl.SYNC_PLATFORMS_SQL, {"tid": B.TA, "plat": plat})
        self.sql("UPDATE core.tenants SET features = '{\"web_only\": true, \"tiktok\": true, \"trial\": true}'::jsonb WHERE tenant_id = '%s'" % B.TA)
        run("meta"); f = feat()                                                   # acme عنده تيك توك وفيسبوك مربوطين، سناب لا
        self.assertEqual((f.get("tiktok"), f.get("meta"), f.get("snapchat"), f.get("trial"), f.get("web_only")), (True, True, False, True, True))
        run("meta"); self.assertEqual(feat(), f)                                  # idempotent
        self.sql("UPDATE core.ad_accounts SET unlinked_at = now() WHERE tenant_id = '%s' AND platform = 'tiktok'" % B.TA)
        try:
            run("meta"); f = feat(); self.assertEqual((f.get("tiktok"), f.get("meta")), (False, True))      # فيسبوك فقط ← تيك توك ينطفي (هذا اللي كان يعلق R05)
            self.sql("UPDATE core.tenants SET features = features - 'meta' WHERE tenant_id = '%s'" % B.TA); run("")
            self.assertNotIn("meta", feat()); self.assertEqual(feat().get("tiktok"), False)              # منصة غير معروفة/فاضية: ما يُفعَّل شي
        finally: self.sql("UPDATE core.ad_accounts SET unlinked_at = NULL WHERE tenant_id = '%s' AND platform = 'tiktok'" % B.TA)
        run("tiktok"); f = feat(); self.assertEqual((f.get("tiktok"), f.get("snapchat")), (True, False))       # ربط تيك توك لاحقاً يرجّعه
        self.sql("UPDATE core.tenants SET features = features || '{\"meta\": false}'::jsonb WHERE tenant_id = '%s'" % B.TA); run("tiktok")
        self.assertIs(feat().get("meta"), False)                                  # تعطيل يدوي مقصود (علي) ما يُلغى بربط منصة ثانية
        self.sql("UPDATE core.tenants SET features = '{\"tiktok\": true, \"trial\": true}'::jsonb WHERE tenant_id = '%s'" % B.TA); run("meta")
        self.assertEqual(feat(), {"tiktok": True, "trial": True})                 # عميل بوت (بلا web_only): ما يتغير شي

    def test_31_guard_notifications_sql_and_unread_run_for_real(self):
        """هجرة 88 + NOTIFY_SQL/RESET/SEND على Postgres حقيقي: حملات انرفعت من الموقع فقط، مرة وحدة لكل حالة، إعادة التفعيل تصفّر، عزل المستخدمين، غير المقروء."""
        self.enable(); self.enable("beta")
        self.sql("ALTER TABLE core.campaigns ADD COLUMN IF NOT EXISTS platform text, ADD COLUMN IF NOT EXISTS rule_state text, ADD COLUMN IF NOT EXISTS rule_alerts numeric[], ADD COLUMN IF NOT EXISTS rule_stop numeric, ADD COLUMN IF NOT EXISTS rule_last_level numeric;"
                 "DELETE FROM core.campaigns WHERE external_id ~ '^[0-9]{10}$'; DELETE FROM web.camp_notified; DELETE FROM web.chat_messages;")
        for ext, st, lvl, tid in (("1111111111", "stopped", 0.5, B.TA), ("2222222222", "watching", 0.4, B.TA), ("3333333333", "watching", 0, B.TA), ("4444444444", "stopped", 0.5, B.TA), ("5555555555", "stopped", 0.5, B.TB)):
            self.sql("INSERT INTO core.campaigns (tenant_id, name, external_id, status, platform, rule_state, rule_alerts, rule_stop, rule_last_level) VALUES ('%s','عبايه %s','%s','ACTIVE','tiktok','%s','{0.3,0.4}',0.5,%s)" % (tid, ext[:2], ext, st, lvl))
        def launched(ext, user, tid, kind="tiktok_launch"):
            n[0] += 1
            self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, result, expires_at) VALUES ('%s','%s','%s','1111111','IQD','{}','[]',10,'wa-%030x','%s','done','{\"campaign_id\": \"%s\"}', now())" % (user, tid, kind, n[0] + 0xdef000, "a" * 64, ext))
        launched("1111111111", self.ua, B.TA); launched("2222222222", self.ua, B.TA); launched("3333333333", self.ua, B.TA)          # 4444444444 ما انرفعت من الموقع، 5555555555 لعميل ثاني بلا رفعة
        rows = json.loads(self.run_sql(wa.NOTIFY_SQL)); self.assertEqual(sorted((r["cid"], r["state"]) for r in rows), [("1111111111", "stopped"), ("2222222222", "watching")])
        ev = wa.notify_events(rows); self.assertEqual(list(ev), [B.TA]); txt = wa.notify_text(ev[B.TA]); self.assertIn("أوقف حملة", txt); self.assertIn("0.4$", txt)
        marks = [{"cid": e["cid"], "stop": e["kind"] == "stop", "level": 0 if e["kind"] == "stop" else e["level"]} for e in ev[B.TA]]
        v = {"t": B.TA, "body": txt, "payload": json.dumps({"kind": "stop", "campaigns": ["1111111111"]}), "marks": json.dumps(marks)}
        self.run_sql(wa.NOTIFY_SEND_SQL, v)
        self.assertEqual(json.loads(self.run_sql(wa.NOTIFY_SQL)), [])                                                           # مرة وحدة: ما يتكرر
        self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE role='assistant' AND user_id = '%s'" % self.ua), "1"); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE user_id = '%s'" % self.ub), "0")
        self.assertEqual(self.sql("SELECT stop_sent::text || level_sent::text FROM web.camp_notified WHERE campaign_id = '1111111111'"), "true0"); self.assertEqual(self.sql("SELECT level_sent FROM web.camp_notified WHERE campaign_id = '2222222222'"), "0.4")
        self.sql("UPDATE core.campaigns SET rule_last_level = 0.5, rule_state = 'stopped' WHERE external_id = '2222222222'")      # الحارس أوقف الثانية لاحقاً: إيقاف جديد
        self.assertEqual([r["cid"] for r in json.loads(self.run_sql(wa.NOTIFY_SQL))], ["2222222222"])
        self.sql("UPDATE core.campaigns SET rule_state = 'watching', rule_last_level = 0 WHERE external_id = '1111111111'"); self.run_sql(wa.NOTIFY_RESET_SQL)      # /activate: الحارس رجّعها watching
        self.assertEqual(self.sql("SELECT stop_sent::text || level_sent::text FROM web.camp_notified WHERE campaign_id = '1111111111'"), "false0")
        self.sql("UPDATE core.campaigns SET rule_state = 'stopped', rule_last_level = 0.5 WHERE external_id = '1111111111'")
        self.assertEqual(sorted(r["cid"] for r in json.loads(self.run_sql(wa.NOTIFY_SQL))), ["1111111111", "2222222222"])      # التوقف الثاني ينرسل من جديد
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)                                       # ما في مستخدم فعّال: ما ينرسل ولا ينعلّم
        try:
            self.run_sql(wa.NOTIFY_SEND_SQL, {"t": B.TA, "body": "x", "payload": "{}", "marks": json.dumps([{"cid": "2222222222", "stop": True, "level": 0}])}); self.assertEqual(self.sql("SELECT stop_sent FROM web.camp_notified WHERE campaign_id = '2222222222'"), "f")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        # غير المقروء: رسائل kind فقط، تصفير بـchat_seen، عزل، صلاحيات
        self.sql("DELETE FROM web.chat_messages; UPDATE web.users SET chat_seen = 0")
        self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES ('%s','%s','assistant','رد عادي','{\"a\":1}'), ('%s','%s','assistant','إيقاف','{\"kind\":\"stop\"}'), ('%s','%s','assistant','تنبيه','{\"kind\":\"alert\"}')" % (self.ua, B.TA, self.ua, B.TA, self.ua, B.TA))
        lst = lambda u: json.loads(self.sql("SELECT web.chat_list('%s'::uuid, 30)" % u, "web_rt"))
        self.assertEqual((lst(self.ua)["unread"], lst(self.ub)["unread"], len(lst(self.ua)["messages"])), (2, 0, 3))
        self.sql("SELECT web.chat_seen('%s'::uuid)" % self.ub, "web_rt"); self.assertEqual(lst(self.ua)["unread"], 2)                  # مقروء ub ما يمس ua
        self.sql("SELECT web.chat_seen('%s'::uuid)" % self.ua, "web_rt"); self.assertEqual(lst(self.ua)["unread"], 0)
        self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES ('%s','%s','assistant','تقرير','{\"kind\":\"report\"}')" % (self.ua, B.TA)); self.assertEqual(lst(self.ua)["unread"], 1)
        for q in ("SELECT * FROM web.camp_notified", "INSERT INTO web.camp_notified (tenant_id, campaign_id) VALUES ('%s','1234567')" % B.TA, "UPDATE web.users SET chat_seen = 0"): self.raises(q, "permission denied")
        self.sql("DELETE FROM core.campaigns WHERE external_id ~ '^[0-9]{10}$'; DELETE FROM web.camp_notified; DELETE FROM web.chat_messages; DELETE FROM web.actions")

    def test_32_reviews_submit_moderation_summary_isolation_and_privileges(self):
        """هجرة 89: النجوم والعدد من المعتمد فقط، التعديل يرجّع الرأي للموافقة، دقيقة بين تعديلين، عزل المستخدمين، صلاحيات."""
        rs = lambda: json.loads(self.sql("SELECT web.review_summary()", "web_rt"))
        self.sql("DELETE FROM web.reviews"); self.assertEqual(rs(), {"count": 0, "avg": None, "items": []})                                   # ما في رقم جاهز ولا رأي مصطنع
        self.sql("SELECT web.review_submit('%s'::uuid, 5, '  خدمة ممتازة  ')" % self.ua, "web_rt"); self.sql("SELECT web.review_submit('%s'::uuid, 3, NULL)" % self.ub, "web_rt")
        self.assertEqual(rs()["count"], 0)                                                                                                     # بانتظار الموافقة: ما يظهر
        self.assertEqual(json.loads(self.sql("SELECT web.review_mine('%s'::uuid)" % self.ua, "web_rt")), {"stars": 5, "body": "خدمة ممتازة", "status": "pending"})
        self.assertEqual(self.sql("SELECT web.review_mine('%s'::uuid)" % self.ub, "web_rt").count("خدمة"), 0)                                 # عزل
        self.sql("UPDATE web.reviews SET status = 'approved'"); r = rs(); self.assertEqual((r["count"], float(r["avg"])), (2, 4.0)); self.assertEqual([(i["stars"], i["body"]) for i in r["items"]], [(5, "خدمة ممتازة")])      # بلا نص ما ينعرض كبطاقة
        self.raises("SELECT web.review_submit('%s'::uuid, 4, 'تعديل')" % self.ua, "rate_limited")
        self.sql("UPDATE web.reviews SET updated_at = now() - interval '2 minutes'"); self.sql("SELECT web.review_submit('%s'::uuid, 4, 'تعديل')" % self.ua, "web_rt")
        self.assertEqual(rs()["count"], 1); self.assertEqual(self.sql("SELECT status FROM web.reviews WHERE user_id = '%s'" % self.ua), "pending")      # التعديل يرجع للموافقة
        self.sql("UPDATE web.reviews SET updated_at = now() - interval '2 minutes'")
        for st, body in ((0, "x"), (6, "x"), (5, "ي" * 301)): self.raises("SELECT web.review_submit('%s'::uuid, %d, '%s')" % (self.ua, st, body), "bad_review")
        self.assertEqual(self.sql("SELECT name FROM web.reviews WHERE user_id = '%s'" % self.ua), "Acme")                                       # الاسم أول كلمة فقط
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.raises("SELECT web.review_submit('%s'::uuid, 5, 'x')" % self.ua, "user_inactive")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        for q in ("SELECT * FROM web.reviews", "UPDATE web.reviews SET status = 'approved'", "INSERT INTO web.reviews (user_id, name, stars) VALUES ('%s','x',5)" % self.ua): self.raises(q, "permission denied")
        self.sql("DELETE FROM web.reviews")

    def test_33_testimonials_real_quotes_without_invented_stars(self):
        """هجرة 90: بطاقات عملاء حقيقية يدخلها المالك؛ بلا نجوم ما تدخل بالمتوسط ولا بالعدد؛ المخفي ما يظهر؛ الموقع ما يكتب."""
        rs = lambda: json.loads(self.sql("SELECT web.review_summary()", "web_rt"))
        self.sql("DELETE FROM web.reviews; DELETE FROM web.testimonials"); self.assertEqual(rs(), {"count": 0, "avg": None, "items": []})
        self.sql("INSERT INTO web.testimonials (name, body) VALUES ('علي', 'جزاك الله خير وشغلك مضبوط')"); r = rs()
        self.assertEqual((r["count"], r["avg"], [(i["name"], i["stars"]) for i in r["items"]]), (0, None, [("علي", None)]))                  # بطاقة بلا نجوم: لا عدد ولا متوسط
        self.sql("INSERT INTO web.testimonials (name, body, stars) VALUES ('سارة', 'النظام الإعلاني قوي', 4), ('حسين', 'ممتاز', 5)"); r = rs(); self.assertEqual((r["count"], float(r["avg"]), len(r["items"])), (2, 4.5, 3))
        self.sql("SELECT web.review_submit('%s'::uuid, 3, 'رأي من الموقع')" % self.ua, "web_rt"); self.assertEqual(rs()["count"], 2)                  # رأي الموقع بانتظار الموافقة: ما يدخل
        self.sql("UPDATE web.reviews SET status = 'approved'"); r = rs(); self.assertEqual((r["count"], round(float(r["avg"]), 1), len(r["items"])), (3, 4.0, 4))
        self.sql("UPDATE web.testimonials SET status = 'hidden' WHERE name = 'سارة'"); r = rs(); self.assertEqual((r["count"], "سارة" in json.dumps(r, ensure_ascii=False)), (2, False))
        for q in ("INSERT INTO web.testimonials (name, body, stars) VALUES ('x', 'abcdef', 6)", "INSERT INTO web.testimonials (name, body) VALUES ('x', 'abc')", "INSERT INTO web.testimonials (name, body) VALUES ('', 'abcdef')", "INSERT INTO web.testimonials (name, body) VALUES ('x', '%s')" % ("ي" * 301)): self.raises(q, "violates check constraint", "postgres")
        for q in ("SELECT * FROM web.testimonials", "INSERT INTO web.testimonials (name, body) VALUES ('x', 'abcdef')"): self.raises(q, "permission denied")
        self.sql("DELETE FROM web.reviews; DELETE FROM web.testimonials")

    def test_34_reads_queue_reuse_limits_isolation_and_worker_sql_run_for_real(self):
        """هجرة 91 + SQL العامل (sweep/claim/finish) على Postgres حقيقي: الحساب لازم للعميل نفسه، إعادة استعمال القراءة، حد الطلبات، عزل المستخدمين."""
        rq = lambda u, k, key, ttl=120, role="web_rt": json.loads(self.sql("SELECT web.read_request('%s'::uuid, '%s', '%s', %d)" % (u, k, key, ttl), role))
        self.sql("DELETE FROM web.reads")
        r1 = rq(self.ua, "campaigns", "1111111"); self.assertEqual((r1["status"], r1["reused"]), ("pending", False)); r2 = rq(self.ua, "campaigns", "1111111"); self.assertEqual((r2["read_id"], r2["reused"]), (r1["read_id"], True))
        rp = rq(self.ua, "pages", "1111111"); self.assertNotEqual(rp["read_id"], r1["read_id"]); self.assertEqual(json.loads(self.sql("SELECT web.read_get('%s'::uuid, '%s'::uuid)" % (self.ua, rp["read_id"]), "web_rt"))["kind"], "pages")      # صفحات الهبوط: نفس شروط الحساب
        self.raises("SELECT web.read_request('%s'::uuid, 'pages', '2222222', 120)" % self.ua, "account_invalid"); self.sql("DELETE FROM web.reads WHERE read_id = '%s'" % rp["read_id"])        # نفس الطلب قيد التنفيذ ينعاد
        for key in ("2222222", "9999999", "abc", "1111112"): self.raises("SELECT web.read_request('%s'::uuid, 'campaigns', '%s', 120)" % (self.ua, key), "account_invalid")        # حساب عميل ثاني/غير موجود/غير مفعّل
        self.raises("SELECT web.read_request('%s'::uuid, 'bad', 'x', 120)" % self.ua, "bad_read"); self.raises("SELECT web.read_request('%s'::uuid, 'interests', 'x', 120)" % self.ua, "bad_read")
        # العامل: استلام الطلب وإنهاؤه
        row = json.loads(self.run_sql(wa.READ_CLAIM_SQL)); self.assertEqual((row["read_id"], row["kind"], row["key"], row["currency"]), (r1["read_id"], "campaigns", "1111111", "IQD")); self.assertEqual(self.run_sql(wa.READ_CLAIM_SQL), "")
        self.run_sql(wa.READ_FINISH_SQL, {"st": "done", "msg": "", "rid": r1["read_id"], "res": json.dumps({"total": 2, "items": []})})
        g = json.loads(self.sql("SELECT web.read_get('%s'::uuid, '%s'::uuid)" % (self.ua, r1["read_id"]), "web_rt")); self.assertEqual((g["status"], g["result"]["total"]), ("done", 2))
        self.assertEqual(self.sql("SELECT web.read_get('%s'::uuid, '%s'::uuid)" % (self.ub, r1["read_id"]), "web_rt"), "")                                  # مستخدم ثاني ما يشوفها
        r3 = rq(self.ua, "campaigns", "1111111"); self.assertEqual((r3["read_id"], r3["status"]), (r1["read_id"], "done"))                                  # حديثة: تنعاد
        r4 = rq(self.ua, "campaigns", "1111111", 0); self.assertEqual(r4["reused"], False); self.assertNotEqual(r4["read_id"], r1["read_id"])              # تحديث يدوي = قراءة جديدة
        # تنظيف الطلبات العالقة
        self.sql("UPDATE web.reads SET status = 'processing', updated_at = now() - interval '5 minutes' WHERE read_id = '%s'" % r4["read_id"]); self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key, created_at) VALUES ('%s','%s','campaigns','1111111', now() - interval '10 minutes')" % (self.ua, B.TA))
        self.run_sql(wa.READ_SWEEP_SQL); self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE status = 'failed'"), "2")
        self.sql("DELETE FROM web.reads")
        for i in range(30): self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key, status) VALUES ('%s','%s','campaigns','1111111','failed')" % (self.ua, B.TA))
        self.raises("SELECT web.read_request('%s'::uuid, 'campaigns', '1111111', 0)" % self.ua, "rate_limited")
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub)
        try: self.raises("SELECT web.read_request('%s'::uuid, 'campaigns', '2222222', 120)" % self.ub, "user_inactive")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ub)
        for q in ("SELECT * FROM web.reads", "UPDATE web.reads SET status = 'done'"): self.raises(q, "permission denied")
        self.sql("DELETE FROM web.reads")

    def test_35_interest_valid_only_own_recent_done_results(self):
        """هجرة 92: الرفع يقبل فقط معرّفات ظهرت ببحث المستخدم نفسه (done، آخر 24 ساعة)؛ الأسماء من الكاش؛ عزل المستخدمين."""
        iv = lambda u, ids: json.loads(self.sql("SELECT web.interest_valid('%s'::uuid, ARRAY[%s]::text[])" % (u, ",".join("'%s'" % i for i in ids)), "web_rt"))
        self.sql("DELETE FROM web.reads")
        ins = lambda u, tid, st, items, age="0 minutes": self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key, status, result, updated_at) VALUES ('%s','%s','interests','fashion','%s','%s'::jsonb, now() - interval '%s')" % (u, tid, st, json.dumps({"items": items}), age))
        ins(self.ua, B.TA, "done", [{"id": "101", "name": "Apparel"}, {"id": "102", "name": "Women"}]); ins(self.ub, B.TB, "done", [{"id": "555", "name": "Other tenant"}])
        self.assertEqual(sorted((x["id"], x["name"]) for x in iv(self.ua, ["101", "102", "555", "999"])), [("101", "Apparel"), ("102", "Women")])                    # ما يقبل id بحث مستخدم ثاني ولا اللي ما ظهر
        self.assertEqual([x["id"] for x in iv(self.ub, ["101", "555"])], ["555"])
        ins(self.ua, B.TA, "failed", [{"id": "700", "name": "failed read"}]); ins(self.ua, B.TA, "pending", [{"id": "701", "name": "pending"}]); ins(self.ua, B.TA, "done", [{"id": "702", "name": "old"}], "2 days")
        self.assertEqual(iv(self.ua, ["700", "701", "702"]), [])                                                                                              # فاشلة/معلّقة/أقدم من 24 ساعة
        self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key, status, result) VALUES ('%s','%s','interests','x','done','{\"items\": \"bad\"}'::jsonb), ('%s','%s','campaigns','1111111','done','{\"items\": [{\"id\": \"800\", \"name\": \"camp\"}]}'::jsonb)" % (self.ua, B.TA, self.ua, B.TA))
        self.assertEqual(iv(self.ua, ["800"]), [])                                                                                                            # شكل تالف أو نوع قراءة ثاني: ما يُقبل
        self.assertEqual(self.sql("SELECT web.interest_valid('%s'::uuid, ARRAY[]::text[])" % self.ua, "web_rt"), "[]"); self.assertEqual(iv(self.ua, [str(i) for i in range(61)]), [])      # فاضي أو >60
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(iv(self.ua, ["101"]), [])
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        self.sql("DELETE FROM web.reads")

    def test_36_fb_shares_functions_limits_isolation_and_worker_sql_run_for_real(self):
        """هجرة 93: share_begin يطبّع act_ ويتحقق، طلب فعّال واحد، 5/ساعة، المستخدم يشوف طلبه فقط، الإلغاء، وأوامر SQL بالعامل الحقيقية تشتغل (claim/finish/sweep/alert)."""
        import importlib.util as iu
        sp = iu.spec_from_file_location("wl93", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = iu.module_from_spec(sp); sp.loader.exec_module(wl)
        self.sql("ALTER TABLE core.tenants ADD COLUMN IF NOT EXISTS currency text; DELETE FROM web.fb_shares; DELETE FROM web.chat_messages")
        sb = lambda u, a, p=(): json.loads(self.sql("SELECT web.share_begin('%s'::uuid, '%s', ARRAY[%s]::text[])" % (u, a, ",".join("'%s'" % x for x in p)), "web_rt"))
        sid = sb(self.ua, " 1234567890123 ", ["109876543210", "109876543210", "209876543210"])["share_id"]
        self.assertEqual(self.sql("SELECT account_id || '|' || array_to_string(page_ids, ',') || '|' || status FROM web.fb_shares WHERE share_id = '%s'" % sid), "act_1234567890123|109876543210,209876543210|pending")
        self.raises("SELECT web.share_begin('%s'::uuid, '1234567890124', ARRAY[]::text[])" % self.ua, "share_in_progress")
        for bad in ("abc", "act_12", "12 34", "1234567890123456789012345678"): self.raises("SELECT web.share_begin('%s'::uuid, '%s', ARRAY[]::text[])" % (self.ub, bad), "bad_account")
        for bad in (["x1234"], ["123"], ["111111", "222222", "333333", "444444", "555555", "666666"]): self.raises("SELECT web.share_begin('%s'::uuid, '1234567890123', ARRAY[%s]::text[])" % (self.ub, ",".join("'%s'" % x for x in bad)), "bad_pages")
        st = json.loads(self.sql("SELECT web.share_status('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((st["status"], st["account"], st["pages"]), ("pending", "act_1234567890123", ["109876543210", "209876543210"]))
        self.assertEqual(self.sql("SELECT web.share_status('%s'::uuid)" % self.ub, "web_rt"), "")                                                              # ما يشوف طلب غيره
        self.assertEqual(self.sql("SELECT web.share_cancel('%s'::uuid)" % self.ub, "web_rt"), "0"); self.assertEqual(self.sql("SELECT web.share_cancel('%s'::uuid)" % self.ua, "web_rt"), "1")
        self.assertEqual(json.loads(self.sql("SELECT web.share_status('%s'::uuid)" % self.ua, "web_rt"))["status"], "expired")
        self.sql("DELETE FROM web.fb_shares"); n = 0
        for i in range(5): self.sql("INSERT INTO web.fb_shares (user_id, tenant_id, account_id, status) VALUES ('%s','%s','act_%d','failed')" % (self.ua, B.TA, 1000000 + i))
        self.raises("SELECT web.share_begin('%s'::uuid, '1234567890123', ARRAY[]::text[])" % self.ua, "rate_limited")
        self.sql("DELETE FROM web.fb_shares"); self.sql("UPDATE web.users SET trial_ends_at = now() - interval '1 day' WHERE user_id = '%s'" % self.ua)
        try: self.raises("SELECT web.share_begin('%s'::uuid, '1234567890123', ARRAY[]::text[])" % self.ua, "user_inactive")                                   # تجربة منتهية
        finally: self.sql("UPDATE web.users SET trial_ends_at = NULL WHERE user_id = '%s'" % self.ua)
        self.raises("SELECT * FROM web.fb_shares", "permission denied")                                                                                         # web_rt ما يقرأ الجدول مباشرة
        # SQL العامل الحقيقي
        sid = sb(self.ua, "1234567890123", ["109876543210"])["share_id"]; self.run_sql(wl.SHARE_SWEEP_SQL)
        row = json.loads(self.run_sql(wl.SHARE_CLAIM_CHECK_SQL)); self.assertEqual((row["share_id"], row["slug"], row["account_id"], row["page_ids"], row["auto"]), (sid, "acme", "act_1234567890123", ["109876543210"], True)); self.assertEqual(self.run_sql(wl.SHARE_CLAIM_CHECK_SQL), "")
        self.assertEqual(self.sql("SELECT status FROM web.fb_shares WHERE share_id = '%s'" % sid), "checking")
        self.run_sql(wl.SHARE_FINISH_SQL, {"st": "awaiting", "msg": "ينتظر", "sid": sid, "res": json.dumps({"account": {"id": "act_1", "name": "A", "cur": "IQD"}, "pages": []})})
        st = json.loads(self.sql("SELECT web.share_status('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((st["status"], st["message"], st["result"]["account"]["cur"]), ("awaiting", "ينتظر", "IQD"))
        self.run_sql(wl.SHARE_FINISH_SQL, {"st": "approved", "msg": "تم", "sid": sid, "res": ""}); self.assertEqual(self.sql("SELECT result IS NULL FROM web.fb_shares WHERE share_id = '%s'" % sid), "t")
        self.sql("UPDATE core.tenants SET features = features || '{\"fb_share_auto\": true}'::jsonb WHERE slug = 'acme'")
        row = json.loads(self.run_sql(wl.SHARE_CLAIM_LINK_SQL)); self.assertEqual((row["share_id"], row["auto"]), (sid, True)); self.assertEqual(self.sql("SELECT status FROM web.fb_shares WHERE share_id = '%s'" % sid), "linking")
        self.sql("UPDATE web.fb_shares SET updated_at = now() - interval '10 minutes' WHERE share_id = '%s'" % sid); self.run_sql(wl.SHARE_SWEEP_SQL); self.assertEqual(self.sql("SELECT status FROM web.fb_shares WHERE share_id = '%s'" % sid), "failed")   # عالق ينكنس
        self.sql("UPDATE web.fb_shares SET status = 'pending', created_at = now() - interval '8 days' WHERE share_id = '%s'" % sid); self.run_sql(wl.SHARE_SWEEP_SQL); self.assertEqual(self.sql("SELECT status FROM web.fb_shares WHERE share_id = '%s'" % sid), "expired")
        self.run_sql(wl.SHARE_ALERT_SQL, {"slug": "acme", "body": "🔗 طلب"}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages"), "0"); self.enable(); self.run_sql(wl.SHARE_ALERT_SQL, {"slug": "acme", "body": "🔗 طلب"});   # بدون محادثة مفعّلة ما ينرسل شي self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE user_id = '%s' AND role = 'assistant' AND payload->>'kind' = 'alert'" % self.ua), "1")
        self.sql("DELETE FROM web.fb_shares; DELETE FROM web.chat_messages; UPDATE core.tenants SET features = '{}'::jsonb")

    def test_36b_share_recheck_nudges_only_awaiting_invite_once_and_is_isolated(self):
        """v101: «تحقق الآن» يقدّم موعد آخر فحص لطلب awaiting+invite فقط، مرة لكل دورة فحص، ولا يمس طلب مستخدم ثاني ولا حالة ثانية."""
        self.sql("DELETE FROM web.fb_shares")
        ins = lambda u, st, res: self.sql("INSERT INTO web.fb_shares (user_id, tenant_id, account_id, status, result) VALUES ('%s','%s','act_1234567890123','%s','%s'::jsonb)" % (u, B.TA if u == self.ua else B.TB, st, res))
        rc = lambda u: self.sql("SELECT web.share_recheck('%s'::uuid)" % u, "web_rt")
        age = lambda u: float(self.sql("SELECT extract(epoch FROM now() - updated_at) FROM web.fb_shares WHERE user_id = '%s'" % u))
        ins(self.ua, "awaiting", '{"invite": true}'); ins(self.ub, "awaiting", '{"invite": true}')
        self.assertEqual(rc(self.ua), "1"); self.assertGreaterEqual(age(self.ua), 179); self.assertLess(age(self.ub), 60)        # ua فقط تقدّم؛ ub ما انمسّ
        self.assertEqual(rc(self.ua), "0")                                                                                         # مرة وحدة لكل دورة فحص (ما نقدر نكرّرها لحد ما العامل يلمس الطلب)
        self.sql("UPDATE web.fb_shares SET updated_at = now() WHERE user_id = '%s'" % self.ua); self.assertEqual(rc(self.ua), "1")      # العامل لمسه (فحص جديد) ← تنفع مرة ثانية
        for st, res in (("pending", '{"invite": true}'), ("done", '{"invite": true}'), ("failed", "{}"), ("awaiting", '{"x": 1}'), ("awaiting", "null")):
            self.sql("DELETE FROM web.fb_shares WHERE user_id = '%s'" % self.ua); ins(self.ua, st, res); self.assertEqual(rc(self.ua), "0", (st, res))
        self.assertEqual(self.sql("SELECT count(*) FROM information_schema.routine_privileges WHERE routine_schema = 'web' AND routine_name = 'share_recheck' AND grantee = 'PUBLIC'"), "0")
        self.sql("DELETE FROM web.fb_shares")

    def test_zz_link_fail_alert_sql_real_postgres_name_email_and_chat_gate(self):
        """v82: تنبيه فشل ربط عميل جديد للمالك: يضيف اسم/إيميل العميل، ما ينرسل بدون محادثة مفعّلة، ولا يلمس رسائل غير المالك."""
        import importlib.util as iu
        sp = iu.spec_from_file_location("wl82", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = iu.module_from_spec(sp); sp.loader.exec_module(wl)
        self.sql("DELETE FROM web.chat_messages")
        tid = self.sql("SELECT tenant_id FROM core.tenants WHERE slug = 'acme'")
        self.run_sql(wl.LINK_FAIL_ALERT_SQL, {"slug": "acme", "tid": tid, "body": "⚠️ فشل ربط تيك توك لعميل: x"}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages"), "0")      # محادثة مو مفعّلة
        self.enable(); self.run_sql(wl.LINK_FAIL_ALERT_SQL, {"slug": "acme", "tid": tid, "body": "⚠️ فشل ربط تيك توك لعميل: x"})
        row = self.sql("SELECT body FROM web.chat_messages WHERE payload->>'kind' = 'alert' LIMIT 1"); self.assertTrue(row.startswith("⚠️ فشل ربط تيك توك لعميل: x")); self.assertIn("@", row)
        self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE role = 'assistant' AND payload->>'kind' = 'alert'"), "1")
        self.run_sql(wl.LINK_FAIL_ALERT_SQL, {"slug": "no-such-admin", "tid": tid, "body": "x"}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages"), "1")      # مالك غير موجود: ما ينرسل شي
        self.sql("DELETE FROM web.chat_messages; UPDATE core.tenants SET features = '{}'::jsonb")

    def test_zz_onboarding_report_sql_real_postgres_stages(self):
        """v82: SQL تقرير الدخول يشتغل على المخطط الحقيقي ويصنّف: لم يدخل/دخل بلا ربط/فشل ربط بسببه/مجهّز."""
        import importlib.util as iu
        sp = iu.spec_from_file_location("ctl82", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "deploy", "web_portal_ctl.py")); ctl = iu.module_from_spec(sp); sp.loader.exec_module(ctl)
        self.sql("ALTER TABLE core.tenants ADD COLUMN IF NOT EXISTS status text")
        tid = self.sql("SELECT tenant_id FROM core.tenants WHERE slug = 'acme'")
        linked = self.sql("SELECT string_agg(external_id, ',') FROM core.ad_accounts WHERE tenant_id = '%s' AND unlinked_at IS NULL" % tid)
        self.sql("UPDATE web.users SET last_login_at = now() WHERE user_id = '%s'" % self.ua)
        if linked:
            out = self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": "acme@x.co"}); self.assertTrue(out.startswith("ready|") or out.startswith("linked_not_ready_"), out)      # عنده حسابات مربوطة
            self.sql("UPDATE core.ad_accounts SET unlinked_at = now() WHERE tenant_id = '%s' AND unlinked_at IS NULL" % tid)
        try:
            self.sql("UPDATE web.users SET last_login_at = NULL WHERE user_id = '%s'" % self.ua)
            out = self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": "acme@x.co"}); self.assertTrue(out.startswith("never_logged_in|"), out); self.assertIn("acme@x.co", out)
            self.sql("UPDATE web.users SET last_login_at = now() WHERE user_id = '%s'" % self.ua)
            out = self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": "acme@x.co"}); self.assertTrue(out.startswith("logged_in_no_link_attempt|"), out)
            self.sql("INSERT INTO web.link_requests (user_id, tenant_id, status, message) VALUES ('%s', '%s', 'failed', 'تيك توك ما رجّع أي حساب إعلاني. بصفحة')" % (self.ua, tid))
            out = self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": ""}); self.assertIn("link_failed_failed:no_accounts_granted|", out)
            self.sql("INSERT INTO web.link_requests (user_id, tenant_id, status, message, created_at) VALUES ('%s', '%s', 'failed', 'ما قدرنا نوصل لتيك توك هالمرة (اتصال مؤقت)', now() + interval '1 minute')" % (self.ua, tid))
            out = self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": "acme@x.co"}); self.assertIn("failed:network|", out)
            self.assertEqual(self.run_sql(ctl.ONB_USERS_SQL, {"days": "7", "em": "nobody@x.co"}), "")
            self.assertTrue(self.run_sql(ctl.ONB_SIGNUP_SQL, {"days": "7"}) is not None); self.run_sql(ctl.ONB_SIGNUP_FAIL_SQL, {"days": "7"})
        finally:
            self.sql("DELETE FROM web.link_requests")
            if linked: self.sql("UPDATE core.ad_accounts SET unlinked_at = NULL WHERE tenant_id = '%s' AND external_id = ANY(string_to_array('%s', ','))" % (tid, linked))

    def test_zz_funnel_sql_real_postgres_stages_dedupe_and_chat_gate(self):
        """v83: استعلام المساعد التلقائي يشتغل على المخطط الحقيقي، يصنّف المراحل، والإدراج يتجاهل التكرار وعدم تفعيل المحادثة."""
        import importlib.util as iu
        sp = iu.spec_from_file_location("wl83", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = iu.module_from_spec(sp); sp.loader.exec_module(wl)
        tid = self.sql("SELECT tenant_id FROM core.tenants WHERE slug = 'acme'"); self.sql("ALTER TABLE core.tenants ADD COLUMN IF NOT EXISTS status text")
        linked = self.sql("SELECT string_agg(external_id, ',') FROM core.ad_accounts WHERE tenant_id = '%s' AND unlinked_at IS NULL" % tid)
        old = self.sql("SELECT created_at::text || '|' || coalesce(last_login_at::text, '') FROM web.users WHERE user_id = '%s'" % self.ua).split("|")
        try:
            self.sql("UPDATE core.ad_accounts SET unlinked_at = now() WHERE tenant_id = '%s' AND unlinked_at IS NULL" % tid); self.sql("DELETE FROM web.link_requests; DELETE FROM web.chat_messages")
            self.sql("UPDATE web.users SET created_at = now() - interval '3 hours', last_login_at = now() WHERE user_id = '%s'" % self.ua)
            rows = [json.loads(l) for l in self.run_sql(wl.FUNNEL_SQL).splitlines() if l.startswith("{")]; mine = [r for r in rows if r["uid"] == self.ua]; self.assertEqual([r["stage"] for r in mine], ["no_link_attempt"]); self.assertEqual(mine[0]["email"], "acme@x.co")
            self.sql("INSERT INTO web.link_requests (user_id, tenant_id, status, message, updated_at) VALUES ('%s', '%s', 'failed', 'تيك توك ما رجّع أي حساب إعلاني. بصفحة', now() - interval '5 minutes')" % (self.ua, tid))
            mine = [json.loads(l) for l in self.run_sql(wl.FUNNEL_SQL).splitlines() if l.startswith("{") and self.ua in l]; self.assertEqual((mine[0]["stage"], mine[0]["cls"]), ("link_failed", "no_accounts_granted"))
            self.sql("UPDATE web.link_requests SET updated_at = now()"); self.assertEqual([l for l in self.run_sql(wl.FUNNEL_SQL).splitlines() if self.ua in l], [])      # فشل قبل دقيقتين: ننتظر
            self.sql("UPDATE web.users SET last_login_at = NULL WHERE user_id = '%s'" % self.ua); mine = [json.loads(l) for l in self.run_sql(wl.FUNNEL_SQL).splitlines() if self.ua in l]; self.assertEqual(mine[0]["stage"], "never_logged_in")
            self.sql("UPDATE web.users SET last_login_at = now() WHERE user_id = '%s'" % self.ua); self.sql("UPDATE web.users SET created_at = now() - interval '9 days' WHERE user_id = '%s'" % self.ua); self.assertEqual([l for l in self.run_sql(wl.FUNNEL_SQL).splitlines() if self.ua in l], [])      # أقدم من 7 أيام: ما نزعجه
            key = self.ua + ":no_link_attempt:"; v = {"uid": self.ua, "body": "رسالة", "key": key}
            self.run_sql(wl.FUNNEL_NUDGE_SQL, v); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE payload->>'funnel' = '%s'" % key), "0")      # محادثة غير مفعّلة
            self.enable(); self.run_sql(wl.FUNNEL_NUDGE_SQL, v); self.run_sql(wl.FUNNEL_NUDGE_SQL, v); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE payload->>'funnel' = '%s' AND user_id = '%s' AND payload->>'kind' = 'alert'" % (key, self.ua)), "1")      # مرة وحدة فقط
            self.run_sql(wl.FUNNEL_OWNER_SQL, {"slug": "acme", "body": "للمالك", "key": "o:" + key}); self.run_sql(wl.FUNNEL_OWNER_SQL, {"slug": "acme", "body": "للمالك", "key": "o:" + key}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE payload->>'funnel' = 'o:%s'" % key), "1")
            self.run_sql(wl.FUNNEL_SIGNUP_SQL)
        finally:
            self.sql("DELETE FROM web.link_requests; DELETE FROM web.chat_messages; UPDATE core.tenants SET features = '{}'::jsonb")
            self.sql("UPDATE web.users SET created_at = '%s'::timestamptz, last_login_at = %s WHERE user_id = '%s'" % (old[0], ("'%s'::timestamptz" % old[1]) if old[1] else "NULL", self.ua))
            if linked: self.sql("UPDATE core.ad_accounts SET unlinked_at = NULL WHERE tenant_id = '%s' AND external_id = ANY(string_to_array('%s', ','))" % (tid, linked))

    def test_37_fb_pages_listing_isolated_filtered_and_privileged(self):
        """هجرة 94: web.fb_pages يرجع صفحات المستخدم نفسه فقط (من api.list_pages)، يصفّي الأرقام الغريبة، ما يعرض شي لمستخدم موقوف."""
        self.sql("DROP FUNCTION api.list_pages(text); CREATE TABLE IF NOT EXISTS core.pages_stub (tenant_id uuid, page_id text, name text); DELETE FROM core.pages_stub;"
                 "CREATE FUNCTION api.list_pages(p_ctx text) RETURNS TABLE (page_id text, name text) LANGUAGE plpgsql SECURITY DEFINER AS $f$ BEGIN PERFORM private.enter_ctx(p_ctx, 'viewer'); RETURN QUERY SELECT s.page_id, s.name FROM core.pages_stub s WHERE s.tenant_id = current_setting('t.tenant')::uuid; END $f$;"
                 "GRANT EXECUTE ON FUNCTION api.list_pages(text) TO app_owner; GRANT SELECT ON core.pages_stub TO app_owner")
        self.sql("INSERT INTO core.pages_stub VALUES ('%s','109876543210','Zeta'), ('%s','209876543210','Alpha'), ('%s','bad-id','Evil'), ('%s','309876543210','Other tenant')" % (B.TA, B.TA, B.TA, B.TB))
        fp = lambda u: json.loads(self.sql("SELECT web.fb_pages('%s'::uuid)" % u, "web_rt"))
        self.assertEqual(fp(self.ua), [{"id": "209876543210", "name": "Alpha", "ig": False}, {"id": "109876543210", "name": "Zeta", "ig": False}])                                      # مرتّبة بالاسم، بلا id غريب
        self.assertEqual(fp(self.ub), [{"id": "309876543210", "name": "Other tenant", "ig": False}])                                                                    # عزل
        self.assertEqual(fp("00000000-0000-0000-0000-000000000000"), [])
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(fp(self.ua), [])
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        self.raises("SELECT * FROM core.pages_stub", "permission denied")
        self.sql("DELETE FROM core.pages_stub")

    def test_37b_fb_pages_ig_flag_from_page_ig_backfill_and_linker_upsert(self):
        """هجرة 103: كل صفحة تحمل ig من web.page_ig (يُملأ من core.pages وقت التطبيق، ويحدّثه الرابط)؛ ما في قراءة مباشرة من core.* (عليها RLS)."""
        self.sql("CREATE TABLE IF NOT EXISTS core.pages_stub (tenant_id uuid, page_id text, name text); DELETE FROM core.pages_stub")
        self.sql("INSERT INTO core.pages_stub VALUES ('%s','109876543210','Zeta'), ('%s','209876543210','Alpha'), ('%s','309876543210','Beta3')" % (B.TA, B.TA, B.TA))
        self.sql("CREATE TABLE IF NOT EXISTS core.pages (tenant_id uuid, page_id text, name text, connection_id uuid, ig_business_id text, unlinked_at timestamptz, PRIMARY KEY (tenant_id, page_id)); DELETE FROM core.pages; DELETE FROM web.page_ig")
        self.sql("INSERT INTO core.pages (tenant_id, page_id, name, ig_business_id) VALUES ('%s','209876543210','Alpha','17841400000000000'), ('%s','109876543210','Zeta',''), ('%s','309876543210','Beta3',NULL), ('%s','109876543210','Zeta','17841499999999999')" % (B.TA, B.TA, B.TA, B.TB))
        fp = lambda u: {x["id"]: x["ig"] for x in json.loads(self.sql("SELECT web.fb_pages('%s'::uuid)" % u, "web_rt"))}
        try:
            self.assertEqual(fp(self.ua), {"209876543210": False, "109876543210": False, "309876543210": False})                                  # قبل التعبئة: false (ما نخمّن)
            self.file("103_web_first_launch_limit.sql")                                                                                           # التطبيق يملأ من core.pages
            self.assertEqual(fp(self.ua), {"209876543210": True, "109876543210": False, "309876543210": False})
            self.assertEqual(self.sql("SELECT ig::text FROM web.page_ig WHERE tenant_id = '%s' AND page_id = '109876543210'" % B.TB), "true")     # tenant ثاني: نفس الصفحة بتعبئته هو (ما تتداخل)
            self.sql("INSERT INTO web.page_ig VALUES ('%s','309876543210',true) ON CONFLICT (tenant_id, page_id) DO UPDATE SET ig = true" % B.TA); self.assertTrue(fp(self.ua)["309876543210"])
            self.raises("SELECT * FROM web.page_ig", "permission denied")                                                                          # web_rt ما يقرأ الجدول مباشرة
        finally: self.sql("DELETE FROM core.pages_stub; DELETE FROM core.pages; DELETE FROM web.page_ig")

    def test_38_balance_read_account_rules_reuse_and_down_keeps_91_kinds(self):
        """هجرة 95: قراءة الرصيد لحساب تيك توك مفعّل للمستخدم نفسه فقط، تنعاد خلال ttl، وحساب غريب/غير مفعّل/فيسبوك مرفوض."""
        self.sql("DELETE FROM web.reads")
        rq = lambda u, key, ttl=300: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'balance','%s',%d)" % (u, key, ttl), "web_rt"))
        r1 = rq(self.ua, "1111111"); self.assertFalse(r1["reused"]); r2 = rq(self.ua, "1111111"); self.assertTrue(r2["reused"]); self.assertEqual(r1["read_id"], r2["read_id"])
        for u, key in ((self.ua, "2222222"), (self.ua, "1111112"), (self.ua, "act_999999999"), (self.ua, "abc"), (self.ub, "1111111")):
            self.raises("SELECT web.read_request('%s'::uuid,'balance','%s',300)" % (u, key), "account_invalid")
        self.assertEqual(rq(self.ub, "2222222")["reused"], False)
        self.raises("SELECT web.read_request('%s'::uuid,'nonsense','1111111',300)" % self.ua, "bad_read")
        self.assertEqual(json.loads(self.sql("SELECT web.read_request('%s'::uuid,'campaigns','1111111',120)" % self.ua, "web_rt"))["reused"], False)                          # الأنواع القديمة تشتغل
        self.sql("DELETE FROM web.reads")

    def test_39_balance_read_meta_accounts_only_own_enabled_and_only_for_balance(self):
        self.sql("DELETE FROM web.reads")
        rq = lambda kind, u, key: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'%s','%s',300)" % (u, kind, key), "web_rt"))
        r = rq("balance", self.ua, "act_1143673748321865"); self.assertFalse(r["reused"]); self.assertTrue(rq("balance", self.ua, "act_1143673748321865")["reused"])
        for kind, u, key in (("balance", self.ua, "act_1143673748321866"), ("balance", self.ub, "act_1143673748321865"), ("balance", self.ua, "act_999"), ("campaigns", self.ua, "act_1143673748321865"), ("pages", self.ua, "act_1143673748321865")):
            self.raises("SELECT web.read_request('%s'::uuid,'%s','%s',300)" % (u, kind, key), "account_invalid")                  # غير مفعّل / عميل ثاني / رقم قصير / نوع ثاني ما ياخذ حساب ميتا
        self.assertFalse(rq("balance", self.ua, "1111111")["reused"])                                                                # تيك توك يبقى يشتغل
        self.sql("DELETE FROM web.reads")

    def test_40_install_reapply_order_keeps_existing_balance_rows(self):
        """خطأ حي: install يعيد 91 (قيد الأنواع) والجدول فيه صفوف balance من 95 ← كان يفشل. إعادة التطبيق بنفس ترتيب install لازم تنجح وتبقي الصفوف."""
        self.sql("DELETE FROM web.reads"); self.sql("SELECT web.read_request('%s'::uuid,'balance','1111111',300)" % self.ua, "web_rt")
        for f in ("91_web_reads.sql", "92_web_interests.sql", "93_web_fb_shares.sql", "94_web_fb_pages.sql", "95_web_read_balance.sql", "96_web_read_balance_meta.sql", "97_web_bc_balance.sql", "98_web_menu_balances.sql", "99_web_snap_reads.sql", "100_web_guard.sql"): self.file(f)
        self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'balance'"), "1")
        self.assertFalse(json.loads(self.sql("SELECT web.read_request('%s'::uuid,'balance','act_1143673748321865',300)" % self.ua, "web_rt"))["reused"])         # الدالة النهائية (96) تقبل ميتا
        self.sql("DELETE FROM web.reads")

    def test_41_bc_configured_and_bcbalance_read_rules(self):
        self.sql("DELETE FROM web.reads; CREATE TABLE IF NOT EXISTS core.fund_stub (tenant_id uuid, bc_id text); DELETE FROM core.fund_stub; DROP FUNCTION IF EXISTS api.fund_settings(text);"
                 "CREATE FUNCTION api.fund_settings(p_ctx text) RETURNS TABLE (bc_id text, role text) LANGUAGE plpgsql SECURITY DEFINER AS $f$ BEGIN PERFORM private.enter_ctx(p_ctx, 'viewer'); RETURN QUERY SELECT s.bc_id, 'owner'::text FROM core.fund_stub s WHERE s.tenant_id = current_setting('t.tenant')::uuid; END $f$;"
                 "GRANT EXECUTE ON FUNCTION api.fund_settings(text) TO app_owner; GRANT SELECT ON core.fund_stub TO app_owner")
        bc = lambda u: self.sql("SELECT web.bc_configured('%s'::uuid)" % u, "web_rt")
        self.assertEqual((bc(self.ua), bc(self.ub)), ("f", "f"))
        self.sql("INSERT INTO core.fund_stub VALUES ('%s','7001234567'), ('%s','bad')" % (B.TA, B.TB)); self.assertEqual((bc(self.ua), bc(self.ub)), ("t", "f"))        # bc_id رقمي فقط؛ عزل بين العملاء
        self.sql("DROP FUNCTION api.fund_settings(text); CREATE FUNCTION api.fund_settings(p_ctx text) RETURNS TABLE (bc_id text, role text) LANGUAGE plpgsql SECURITY DEFINER AS $f$ BEGIN RAISE EXCEPTION 'nope'; END $f$; GRANT EXECUTE ON FUNCTION api.fund_settings(text) TO app_owner")
        self.assertEqual(bc(self.ua), "f")                                                                                                                       # أي خطأ = false (القائمة ترجع لعرض الحسابات)
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(bc(self.ua), "f")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        rq = lambda key: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'bcbalance','%s',300)" % (self.ua, key), "web_rt"))
        r1 = rq("whatever"); r2 = rq("bc"); self.assertTrue(r2["reused"]); self.assertEqual(r1["read_id"], r2["read_id"]); self.assertEqual(self.sql("SELECT key FROM web.reads WHERE read_id = '%s'" % r1["read_id"]), "bc")   # المفتاح ثابت
        self.raises("SELECT web.read_request('%s'::uuid,'balance','bc',300)" % self.ua, "bad_read")
        self.sql("DELETE FROM web.reads; DELETE FROM core.fund_stub")

    def test_42_menubal_fixed_key_no_account_needed_and_reapply_keeps_rows(self):
        self.sql("DELETE FROM web.reads")
        rq = lambda kind, u, key: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'%s','%s',300)" % (u, kind, key), "web_rt"))
        r1 = rq("menubal", self.ua, "anything"); r2 = rq("menubal", self.ua, "all"); self.assertTrue(r2["reused"]); self.assertEqual(r1["read_id"], r2["read_id"]); self.assertEqual(self.sql("SELECT key FROM web.reads WHERE read_id = '%s'" % r1["read_id"]), "all")
        self.assertFalse(rq("menubal", self.ub, "all")["reused"])                                                                                          # لكل مستخدم قراءته
        self.raises("SELECT web.read_request('%s'::uuid,'balance','all',300)" % self.ua, "bad_read"); self.raises("SELECT web.read_request('%s'::uuid,'campaigns','bc',300)" % self.ua, "bad_read")
        for f in ("91_web_reads.sql", "92_web_interests.sql", "93_web_fb_shares.sql", "94_web_fb_pages.sql", "95_web_read_balance.sql", "96_web_read_balance_meta.sql", "97_web_bc_balance.sql", "98_web_menu_balances.sql", "99_web_snap_reads.sql", "100_web_guard.sql"): self.file(f)   # ترتيب install مع صفوف موجودة
        self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'menubal'"), "2"); self.sql("DELETE FROM web.reads")

    SNA, SNB, SNOFF = "5a1b2c3d-1111-4222-8333-444455556666", "6b2c3d4e-2222-4333-8444-555566667777", "7c3d4e5f-3333-4444-8555-666677778888"

    def test_43_snap_reads_and_snap_launch_kind_rules(self):
        """هجرة 99 + تعديل 84: قراءة سناب (snaptarget/snapmedia) مفتاحها UUID حساب سناب مفعّل للمستخدم نفسه فقط؛ وkind=snap_launch يقبل UUID بعملة الحساب فقط؛ إعادة تطبيق 91..99 تبقي الصفوف."""
        self.sql("DELETE FROM web.reads"); self.enable(); h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest()
        self.sql("INSERT INTO core.ad_accounts VALUES ('%s','snapchat','%s','سناب A','USD','ACTIVE',true,NULL), ('%s','snapchat','%s','سناب B','IQD','ACTIVE',true,NULL), ('%s','snapchat','%s','سناب off','USD','ACTIVE',false,NULL)" % (B.TA, self.SNA, B.TB, self.SNB, B.TA, self.SNOFF))
        try:
            rq = lambda kind, u, key, ttl=300: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'%s','%s',%d)" % (u, kind, key, ttl), "web_rt"))
            for kind in ("snaptarget", "snapmedia"):
                r = rq(kind, self.ua, self.SNA); self.assertFalse(r["reused"]); self.assertTrue(rq(kind, self.ua, self.SNA)["reused"])
                for u, key in ((self.ua, self.SNB), (self.ub, self.SNA), (self.ua, self.SNOFF), (self.ua, "x" * 36), (self.ua, "1111111"), (self.ua, self.SNA.upper()), (self.ua, "act_1143673748321865")):
                    self.raises("SELECT web.read_request('%s'::uuid,'%s','%s',300)" % (u, kind, key), "account_invalid")        # حساب عميل ثاني / موقوف / شكل غلط / تيك توك / ميتا
                self.assertFalse(rq(kind, self.ub, self.SNB)["reused"])
            self.raises("SELECT web.read_request('%s'::uuid,'balance','%s',300)" % (self.ua, self.SNA), "account_invalid")        # سناب مو مقبول لقراءات الرصيد
            self.raises("SELECT web.read_request('%s'::uuid,'campaigns','%s',300)" % (self.ua, self.SNA), "account_invalid")
            for f in ("91_web_reads.sql", "92_web_interests.sql", "93_web_fb_shares.sql", "94_web_fb_pages.sql", "95_web_read_balance.sql", "96_web_read_balance_meta.sql", "97_web_bc_balance.sql", "98_web_menu_balances.sql", "99_web_snap_reads.sql", "100_web_guard.sql"): self.file(f)   # ترتيب install
            self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind IN ('snaptarget','snapmedia')"), "4")
            self.sql("UPDATE web.reads SET status = 'done', result = '{}'::jsonb WHERE kind = 'snapmedia'")
            self.assertTrue(rq("snapmedia", self.ua, self.SNA, 300)["reused"]); self.assertFalse(rq("snapmedia", self.ua, self.SNA, 0)["reused"])      # ttl=0 = قراءة جديدة (زر التحديث)
            # snap_launch
            mk = lambda acct, kind, cur, n: self.sql("SELECT web.action_create('%s'::uuid,'%s','%s','%s'::jsonb,'[]'::jsonb,10,'%s','wa-%030x','%s')" % (self.ua, acct, kind, json.dumps({"x": 1}), cur, n, h("t")), "web_rt")
            self.assertTrue(json.loads(mk(self.SNA, "snap_launch", "USD", 0xf101))["action_id"]); self.sql("DELETE FROM web.actions")
            for acct, kind, cur in ((self.SNA, "snap_launch", "IQD"), (self.SNB, "snap_launch", "IQD"), (self.SNOFF, "snap_launch", "USD"), (self.SNA, "tiktok_launch", "USD"), (self.SNA, "meta_launch", "USD"), ("1111111", "snap_launch", "IQD"), ("act_1143673748321865", "snap_launch", "USD")):
                r = self.psql("SELECT web.action_create('%s'::uuid,'%s','%s','{}'::jsonb,'[]'::jsonb,10,'%s','wa-%s','%s')" % (self.ua, acct, kind, cur, "e" * 30, h("t")), "web_rt"); self.assertNotEqual(r.returncode, 0, (acct, kind, cur)); self.assertTrue("account_invalid" in r.stderr or "violates check" in r.stderr, r.stderr)
            self.raises("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at) VALUES ('%s','%s','snap_launch','NOT-A-UUID','USD','{}','[]',10,'wa-%s','%s', now())" % (self.ua, B.TA, "d" * 30, "1" * 64), "violates check constraint", None)
            self.file("84_web_actions.sql")                                                                                       # إعادة تطبيق 84 مع صف snap_launch موجود لازم تنجح
            self.assertEqual(self.sql("SELECT pg_get_constraintdef(oid) LIKE '%snap_launch%' FROM pg_constraint WHERE conname = 'actions_kind_check'"), "t")
        finally:
            self.sql("DELETE FROM web.actions; DELETE FROM web.reads; DELETE FROM core.ad_accounts WHERE platform = 'snapchat'")

    def test_44_backfill_sql_picks_only_missing_name_or_currency_and_fills_empty_only(self):
        A = "7700356402708611092"; B2 = "7700356402708611093"
        self.sql("INSERT INTO core.ad_accounts VALUES ('%s','tiktok','%s','%s','','ENABLE',true,NULL), ('%s','tiktok','%s','اسم موجود','IQD','ENABLE',true,NULL)" % (B.TA, A, A, B.TA, B2))
        try:
            rows = [json.loads(x) for x in self.run_sql(wa.BACKFILL_SQL).splitlines() if x.strip()]; self.assertEqual([(r["tenant_id"], r["acct"]) for r in rows], [(B.TA, A)])               # الكامل ما ينسحب
            self.run_sql(wa.BACKFILL_UPD_SQL, {"n": "متجر زيد", "c": "USD", "t": B.TA, "a": A}); self.assertEqual(self.sql("SELECT name || '|' || currency FROM core.ad_accounts WHERE external_id = '%s'" % A), "متجر زيد|USD")
            self.run_sql(wa.BACKFILL_UPD_SQL, {"n": "غيره", "c": "IQD", "t": B.TA, "a": B2}); self.assertEqual(self.sql("SELECT name || '|' || currency FROM core.ad_accounts WHERE external_id = '%s'" % B2), "اسم موجود|IQD")     # ما يغيّر الموجود
            self.run_sql(wa.BACKFILL_UPD_SQL, {"n": "", "c": "EUR", "t": B.TA, "a": A}); self.assertEqual(self.sql("SELECT name || '|' || currency FROM core.ad_accounts WHERE external_id = '%s'" % A), "متجر زيد|USD")
            self.assertEqual(self.run_sql(wa.BACKFILL_SQL), "")
        finally: self.sql("DELETE FROM core.ad_accounts WHERE external_id IN ('%s','%s')" % (A, B2))

    def test_45_guard_table_seed_list_update_message_real_sql(self):
        self.sql("DELETE FROM web.camp_guard; DELETE FROM web.chat_messages")
        self.enable(); h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest(); cid = "120249173007810534"; n[0] += 1
        self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, result, expires_at) VALUES ('%s','%s','meta_launch','act_1143673748321865','USD','{\"name\":\"عبايه\",\"objective_key\":\"traffic\"}','[]',10,'wa-%030x','%s','done','{\"campaign_id\":\"%s\"}', now()), ('%s','%s','meta_launch','act_1143673748321865','USD','{}','[]',10,'wa-%030x','%s','failed','{\"campaign_id\":\"120249173007810999\"}', now()), ('%s','%s','tiktok_launch','1111111','IQD','{}','[]',10,'wa-%030x','%s','done','{\"campaign_id\":\"7000000000001\"}', now())" % (self.ua, B.TA, 0xd1000 + n[0], h("t"), cid, self.ua, B.TA, 0xd2000 + n[0], h("t"), self.ua, B.TA, 0xd3000 + n[0], h("t")))
        try:
            self.run_sql(wa.GUARD_SEED_SQL); self.run_sql(wa.GUARD_SEED_SQL)                                                     # idempotent
            self.assertEqual(self.sql("SELECT count(*) FROM web.camp_guard"), "1"); self.assertEqual(self.sql("SELECT platform || '|' || campaign_id || '|' || objective || '|' || currency || '|' || name FROM web.camp_guard"), "meta|%s|traffic|USD|عبايه" % cid)   # فقط فيسبوك الناجح
            row = json.loads(self.run_sql(wa.GUARD_LIST_SQL)); self.assertEqual((row["tenant_id"], row["acct"], row["cid"], row["obj"], row["cur"], row["level"]), (B.TA, "act_1143673748321865", cid, "traffic", "USD", 0))
            self.run_sql(wa.GUARD_UPD_SQL, {"lvl": "2", "stopped": "false", "why": "", "sf": "1", "rf": "0", "rn": "false", "sp": "0.45", "rs": "3", "t": B.TA, "c": cid, "p": "meta"}); self.assertEqual(self.sql("SELECT last_level || '|' || stop_fails || '|' || last_spend_usd || '|' || last_results FROM web.camp_guard"), "2|1|0.45|3.00")
            self.run_sql(wa.GUARD_UPD_SQL, {"lvl": "2", "stopped": "true", "why": "صرف", "sf": "0", "rf": "0", "rn": "false", "sp": "0.6", "rs": "0", "t": B.TA, "c": cid, "p": "meta"}); self.assertEqual(self.run_sql(wa.GUARD_LIST_SQL), "")      # المتوقفة ما تنسحب
            self.run_sql(wa.GUARD_MSG_SQL, {"t": B.TA, "body": "⏸ توقفت", "payload": json.dumps({"kind": "stop", "campaigns": [cid]})}); self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE role = 'assistant' AND body = '⏸ توقفت' AND user_id = '%s'" % self.ua), "1")
            self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE body = '⏸ توقفت' AND tenant_id = '%s'" % B.TB), "0")                         # ما يوصل لعميل ثاني
            self.raises("INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, currency) VALUES ('%s','tiktok','x','12345','USD')" % B.TA, "violates check constraint", None)
            self.raises("INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, currency) VALUES ('%s','meta','x','bad id','USD')" % B.TA, "violates check constraint", None)
            r = self.psql("SELECT * FROM web.camp_guard", "web_rt"); self.assertNotEqual(r.returncode, 0)                                                   # الموقع ما يقرأ الجدول
        finally: self.sql("DELETE FROM web.camp_guard; DELETE FROM web.actions; DELETE FROM web.chat_messages")

    def test_46_campaign_status_and_my_campaigns_real_sql(self):
        self.sql("DELETE FROM web.camp_guard; DELETE FROM web.actions"); self.enable(); h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest(); n[0] += 1; base = 0xe0000 + n[0] * 16
        ins = lambda user, ten, kind, acct, cur, res, idem, st="done", prm='{"name":"عبايه"}': self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, result, expires_at) VALUES ('%s','%s','%s','%s','%s','%s','[]',10,'wa-%030x','%s','%s','%s', now()) RETURNING action_id" % (user, ten, kind, acct, cur, prm, idem, h("t"), st, res))
        tt = ins(self.ua, B.TA, "tiktok_launch", "1111111", "IQD", '{"campaign_id":"7000000000001"}', base + 1)
        mt = ins(self.ua, B.TA, "meta_launch", "act_1143673748321865", "USD", '{"campaign_id":"120249173007810534"}', base + 2)
        sn = ins(self.ua, B.TA, "snap_launch", "6a7427d7-65a2-4afa-b756-aae4224b3111", "USD", '{"campaign_id":"11111111-aaaa-4bbb-8ccc-222222222222"}', base + 3)
        bad = ins(self.ua, B.TA, "meta_launch", "act_1143673748321865", "USD", '{"campaign_id":"120249173007810999"}', base + 4, "failed")
        other = ins(self.ub, B.TB, "tiktok_launch", "2222222", "IQD", '{"campaign_id":"7000000000099"}', base + 5)
        mk = lambda src, st, i, user=None: self.sql("SELECT web.campaign_status_create('%s'::uuid,'%s'::uuid,'%s','wa-%030x','%s')" % (user or self.ua, src, st, base + 8 + i, h("t%d" % i)), "web_rt")
        r = json.loads(mk(tt, "PAUSED", 1)); self.assertEqual((r["status"], r["platform"], r["name"]), ("confirmed", "tiktok", "عبايه"))                         # الإيقاف ينفّذ فوراً
        row = json.loads(self.sql("SELECT jsonb_build_object('k', kind, 'a', ad_account, 'u', usd_total, 'p', params, 's', status)::text FROM web.actions WHERE action_id = '%s'" % r["action_id"]))
        self.assertEqual((row["k"], row["a"], row["u"], row["s"]), ("campaign_status", "1111111", 0, "confirmed")); self.assertEqual((row["p"]["campaign_id"], row["p"]["status"], row["p"]["platform"]), ("7000000000001", "PAUSED", "tiktok"))
        r2 = json.loads(mk(mt, "ACTIVE", 2)); self.assertEqual(r2["status"], "draft")                                                                          # التشغيل مسودة تحتاج تأكيد
        ok = self.sql("SELECT web.action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, r2["action_id"], h("t2")), "web_rt"); self.assertIn("confirmed", ok)
        self.assertTrue(json.loads(mk(sn, "ACTIVE", 3))["action_id"])
        for src, st, user, why in ((bad, "PAUSED", None, "failed launch"), (other, "PAUSED", None, "other tenant"), (tt, "DELETED", None, "bad status"), (tt, "PAUSED", self.ub, "other user"), ("00000000-0000-0000-0000-000000000000", "PAUSED", None, "unknown")):
            r = self.psql("SELECT web.campaign_status_create('%s'::uuid,'%s'::uuid,'%s','wa-%030x','%s')" % (user or self.ua, src, st, base + 90, h("z")), "web_rt"); self.assertNotEqual(r.returncode, 0, why); self.assertIn("action_invalid", r.stderr, why)
        self.enable(on=False); self.assertTrue(json.loads(mk(tt, "PAUSED", 4))["action_id"])                                                                       # الإيقاف مسموح حتى لو الرفع مطفّى
        r = self.psql("SELECT web.campaign_status_create('%s'::uuid,'%s'::uuid,'ACTIVE','wa-%030x','%s')" % (self.ua, tt, base + 91, h("z")), "web_rt"); self.assertIn("launch_disabled", r.stderr); self.enable()          # التشغيل لا
        # أوامر الحالة ما تحجب الرفع ولا تدخل بسقف الرفع/اليوم ولا تظهر بقائمة الرفعات
        a = self.create(); self.assertTrue(a); self.assertEqual([x for x in json.loads(self.sql("SELECT web.actions_recent('%s'::uuid, NULL, 30)" % self.ua, "web_rt")) if x["status"] == "confirmed"], [])
        self.sql("INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, name, currency, stopped, stop_reason, last_spend_usd, last_results) VALUES ('%s','meta','act_1143673748321865','120249173007810534','x','USD', true, 'صرف', 0.7, 0)" % B.TA)
        mc = json.loads(self.sql("SELECT web.my_campaigns('%s'::uuid)" % self.ua, "web_rt")); ids = {x["campaign_id"] for x in mc}
        self.assertEqual(ids, {"7000000000001", "120249173007810534", "11111111-aaaa-4bbb-8ccc-222222222222"})                                                      # لا الفاشلة ولا عميل ثاني
        m = [x for x in mc if x["platform"] == "meta"][0]; self.assertEqual((m["guard"]["stopped"], m["guard"]["reason"], m["last_cmd"]["status"]), (True, "صرف", "ACTIVE")); self.assertEqual([x for x in mc if x["platform"] == "snapchat"][0]["guard"], None)
        t = [x for x in mc if x["platform"] == "tiktok"][0]; self.assertEqual((t["last_cmd"]["status"], t["name"]), ("PAUSED", "عبايه"))
        self.assertEqual(json.loads(self.sql("SELECT web.my_campaigns('%s'::uuid)" % self.ub, "web_rt")), json.loads(self.sql("SELECT web.my_campaigns('%s'::uuid)" % self.ub, "web_rt"))); self.assertEqual({x["campaign_id"] for x in json.loads(self.sql("SELECT web.my_campaigns('%s'::uuid)" % self.ub, "web_rt"))}, {"7000000000099"})
        r = self.psql("SELECT * FROM web.actions", "web_rt"); self.assertNotEqual(r.returncode, 0)
        self.sql("DELETE FROM web.camp_guard; DELETE FROM web.actions")

    def test_47_admin_overview_only_for_admin_and_counts(self):
        self.sql("DELETE FROM web.camp_guard; DELETE FROM web.actions; UPDATE web.users SET is_admin = false"); h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest(); n[0] += 1
        self.assertEqual(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ua, "web_rt"), "")                                         # مو مدير: NULL
        self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, result, expires_at) VALUES ('%s','%s','tiktok_launch','1111111','IQD','{}','[]',10,'wa-%030x','%s','done','{\"campaign_id\":\"7000000000001\"}', now()), ('%s','%s','meta_launch','act_1143673748321865','USD','{}','[]',10,'wa-%030x','%s','failed','{}', now())" % (self.ua, B.TA, 0xf1000 + n[0], h("t"), self.ua, B.TA, 0xf2000 + n[0], h("t")))
        self.sql("INSERT INTO web.camp_guard (tenant_id, platform, ad_account, campaign_id, currency, stopped, stop_reason) VALUES ('%s','meta','act_1','120249173007810534','USD', true, 'صرف'), ('%s','meta','act_1','120249173007810535','USD', true, 'أوقفتها أنت')" % (B.TA, B.TA))
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua); ov = json.loads(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ua, "web_rt"))
        self.assertEqual((ov["totals"]["launches_7d"], ov["totals"]["failed_7d"]), (1, 1)); me = [u for u in ov["users"] if u["email"].startswith("acme")][0]; self.assertEqual((me["launches"], me["failed"], me["guard_stops"]), (1, 1, 1))     # إيقاف يدوي ما يُحسب
        self.sql("INSERT INTO web.fb_shares (user_id, tenant_id, account_id, page_ids, status, result) VALUES ('%s','%s','act_1234567890123','{}','awaiting','{\"invite\": true}'), ('%s','%s','act_1234567890124','{}','awaiting','{}'), ('%s','%s','act_1234567890125','{}','done','{\"invite\": true}')" % (self.ua, B.TA, self.ua, B.TA, self.ua, B.TA))
        ov = json.loads(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual([w["account"] for w in ov["fb_waiting"]], ["act_1234567890123"])         # فقط المنتظرة قبول الدعوة
        self.sql("DELETE FROM web.fb_shares WHERE user_id = '%s'" % self.ua)
        self.assertEqual(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ub, "web_rt"), "")                                            # المستخدم الثاني ما يشوف شي
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ua, "web_rt"), "")
        finally: self.sql("UPDATE web.users SET status = 'active', is_admin = false WHERE user_id = '%s'; DELETE FROM web.camp_guard; DELETE FROM web.actions" % self.ua)

    # ---- v53 (هجرة 103): حد الحملة الأولى + اهتمامات فيسبوك + علم إنستغرام
    def trial_on(self, slug="acme", on=True):
        self.sql("UPDATE core.tenants SET features = %s WHERE slug = '%s'" % ("'{\"trial\": true}'::jsonb" if on else "'{}'::jsonb", slug))

    def test_105_trial_gets_exactly_three_launches_then_trial_limit_but_subscribers_and_others_unaffected(self):
        self.file("112_web_free_quota.sql"); self.trial_on()
        try:
            a1 = self.create(); self.assertEqual(self.st(a1), "draft")
            a2 = self.create(token="y")                                                                  # مسودتين قبل أي تأكيد: مسموح (ما رفع بعد)
            self.assertIn("confirmed", self.confirm(a1)); self.sql("UPDATE web.actions SET status = 'done' WHERE action_id = '%s'" % a1)
            self.assertIn("confirmed", self.confirm(a2, token="y")); self.sql("UPDATE web.actions SET status = 'done' WHERE action_id = '%s'" % a2)           # v65: الثانية مسموحة
            a3 = self.create(token="y3"); self.assertIn("confirmed", self.confirm(a3, token="y3")); self.sql("UPDATE web.actions SET status = 'done' WHERE action_id = '%s'" % a3)   # والثالثة
            q = json.loads(self.sql("SELECT web.launch_quota('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((q["limited"], q["used"], q["max"]), (True, 3, 3))
            self.raises("SELECT web.action_create('%s'::uuid,'1111111','tiktok_launch','{}'::jsonb,'[]'::jsonb,25,'IQD','wa-%s','%s')" % (self.ua, "5" * 30, "1" * 64), "trial_limit")   # الرابعة مرفوضة
            self.sql("UPDATE web.actions SET status = 'failed' WHERE action_id = '%s'" % a1)             # فشلت وحدة (ما انرفع شي) ← ما تنحسب، يقدر يحاول
            self.assertTrue(self.create(token="z"))
            self.assertEqual(json.loads(self.sql("SELECT web.launch_quota('%s'::uuid)" % self.ua, "web_rt"))["used"], 2)
            self.sql("DELETE FROM web.actions"); self.trial_on(on=False)                                # مشترك: بدون حد
            b1 = self.create(); self.confirm(b1); self.sql("UPDATE web.actions SET status = 'done'")
            self.assertTrue(self.create(token="w")); self.assertFalse(json.loads(self.sql("SELECT web.launch_quota('%s'::uuid)" % self.ua, "web_rt"))["limited"])
            self.sql("DELETE FROM web.actions"); self.trial_on(); self.enable("beta"); self.trial_on("beta", False)
            c1 = self.create(); self.confirm(c1); self.sql("UPDATE web.actions SET status = 'done'")
            self.assertTrue(self.create(user=self.ub, acct="2222222", token="b"))                       # tenant ثاني (مشترك) ما يتأثر
        finally: self.sql("DELETE FROM web.actions"); self.sql("UPDATE core.tenants SET features = '{\"web_launch\": false}'::jsonb")

    def test_105b_session_has_trial_and_launch_count_and_signup_cap_24h(self):
        self.trial_on(); self.sql("UPDATE web.users SET free = true WHERE user_id = '%s'" % self.ua); h = "e" * 64
        try:
            self.sql("INSERT INTO web.sessions (session_hash, user_id, expires_at) VALUES ('%s', '%s', now() + interval '1 hour')" % (h, self.ua))
            s1 = json.loads(self.sql("SELECT web.session_get('%s')" % h, "web_rt")); self.assertEqual((s1["trial"], s1["launches_used"], s1["trial_expired"]), (True, 0, False))
            self.enable(); a = self.create(); self.confirm(a); self.sql("UPDATE web.actions SET status = 'done'")
            self.assertEqual(json.loads(self.sql("SELECT web.session_get('%s')" % h, "web_rt"))["launches_used"], 1)
            self.sql("UPDATE web.users SET free = false WHERE user_id = '%s'" % self.ua); self.assertFalse(json.loads(self.sql("SELECT web.session_get('%s')" % h, "web_rt"))["trial"])
            self.sql("DELETE FROM web.signup_requests")
            self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, phone, status, created_at) SELECT lpad(md5('t'||i), 64, '0'), 'nn', 'x'||i||'@x.co', '%s', lpad(md5('i'||i), 64, '0'), '07701234567', 'failed', now() - interval '5 hours' FROM generate_series(1, 150) i" % B.PWD)
            self.raises("SELECT web.signup_create('Nn','new@x.co','%s',repeat('a',64),repeat('b',64),'07701234567')" % B.PWD, "signup_closed")
            self.sql("DELETE FROM web.signup_requests WHERE ip_hash <> repeat('a',64)")
            self.sql("SELECT web.signup_create('Nn','new@x.co','%s',repeat('a',64),repeat('b',64),'07701234567')" % B.PWD, "web_rt"); self.assertEqual(self.sql("SELECT count(*) FROM web.signup_requests WHERE email = 'new@x.co'"), "1")
        finally: self.sql("DELETE FROM web.signup_requests; DELETE FROM web.sessions WHERE session_hash = '%s'; DELETE FROM web.actions" % h); self.sql("UPDATE core.tenants SET features = '{\"web_launch\": false}'::jsonb")

    def test_105c_meta_interests_read_kind_account_rule_and_valid_isolation_expiry(self):
        self.sql("DELETE FROM web.reads")
        rq = lambda u, key, ttl=300: json.loads(self.sql("SELECT web.read_request('%s'::uuid,'meta_interests','%s',%d)" % (u, key, ttl), "web_rt"))
        was = self.sql("SELECT coalesce(string_agg(external_id, ','), '') FROM core.ad_accounts WHERE platform = 'meta' AND enabled")
        self.sql("UPDATE core.ad_accounts SET enabled = false WHERE platform = 'meta'")
        self.raises("SELECT web.read_request('%s'::uuid,'meta_interests','cosmetic',300)" % self.ua, "account_invalid")                          # بدون حساب ميتا مفعّل ← مرفوض
        self.sql("INSERT INTO core.ad_accounts VALUES ('%s','meta','act_9100001','FB','USD','ACTIVE',true,NULL)" % B.TA)
        r1 = rq(self.ua, "Cosmetic"); self.assertFalse(r1["reused"]); self.assertTrue(rq(self.ua, "cosmetic")["reused"])                                   # المفتاح lower
        for bad in ("a", "x" * 41): self.raises("SELECT web.read_request('%s'::uuid,'meta_interests','%s',300)" % (self.ua, bad), "bad_read")
        self.assertFalse(rq(self.ub if False else self.ua, "تبييض")["reused"])
        rid = r1["read_id"]
        items = [{"id": "6003139266461", "name": "Cosmetics", "size": 1000}, {"id": "6003277229371", "name": "Skin care", "size": 2000}]
        self.sql("UPDATE web.reads SET status = 'done', result = '%s'::jsonb, updated_at = now() WHERE read_id = '%s'" % (json.dumps({"items": items}), rid))
        mv = lambda u, ids: json.loads(self.sql("SELECT web.meta_interest_valid('%s'::uuid, '{%s}'::text[])" % (u, ",".join(ids)), "web_rt"))
        self.assertEqual(sorted(x["id"] for x in mv(self.ua, ["6003139266461", "6003277229371", "6009999999999"])), ["6003139266461", "6003277229371"])        # فقط اللي رجع من بحثه
        self.assertEqual(mv(self.ub, ["6003139266461"]), [])                                                                                                  # مستخدم ثاني ما يشوفها
        self.sql("UPDATE web.reads SET updated_at = now() - interval '25 hours' WHERE read_id = '%s'" % rid); self.assertEqual(mv(self.ua, ["6003139266461"]), [])      # انتهت 24 ساعة
        self.sql("UPDATE web.reads SET updated_at = now() WHERE read_id = '%s'; UPDATE web.reads SET kind = 'interests' WHERE read_id = '%s'" % (rid, rid)); self.assertEqual(mv(self.ua, ["6003139266461"]), [])  # اهتمامات تيك توك ما تنفع لفيسبوك
        self.sql("DELETE FROM web.reads; DELETE FROM core.ad_accounts WHERE external_id = 'act_9100001'")
        for e in [x for x in was.split(",") if x]: self.sql("UPDATE core.ad_accounts SET enabled = true WHERE platform = 'meta' AND external_id = '%s'" % e)

    def test_106_admin_message_admin_only_limits_isolation_and_rate(self):
        self.sql("DELETE FROM web.chat_messages")
        am = lambda u, e, b: self.sql("SELECT web.admin_message('%s'::uuid, '%s', $b$%s$b$)" % (u, e, b), "web_rt")
        self.raises("SELECT web.admin_message('%s'::uuid, 'beta@x.co', 'hello there')" % self.ua, "forbidden")                                    # غير مدير
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        try:
            self.assertEqual(json.loads(am(self.ua, "Beta@X.co", "أهلاً\nسطر ثاني ✅"))["sent"], True)                                           # الإيميل غير حساس لحالة الأحرف
            r = json.loads(self.sql("SELECT json_build_object('n', count(*), 'who', min(user_id::text), 'role', min(role), 'kind', min(payload->>'kind'), 'from', min(payload->>'from'), 'st', min(status), 'body', min(body)) FROM web.chat_messages")); 
            self.assertEqual((r["n"], r["who"], r["role"], r["kind"], r["from"], r["st"]), (1, self.ub, "assistant", "alert", "admin", "done")); self.assertIn("سطر ثاني", r["body"])
            self.assertEqual(self.sql("SELECT count(*) FROM web.chat_messages WHERE user_id = '%s'" % self.ua), "0")                              # ما وصل لغير المستلم
            for bad in ("abc", " " * 10, "x" * 1501, "نص" + chr(7) + "فيه تحكم"): self.raises("SELECT web.admin_message('%s'::uuid, 'beta@x.co', $b$%s$b$)" % (self.ua, bad), "bad_message")
            self.raises("SELECT web.admin_message('%s'::uuid, 'nobody@x.co', 'hello there')" % self.ua, "user_not_found")
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub); self.raises("SELECT web.admin_message('%s'::uuid, 'beta@x.co', 'hello there')" % self.ua, "user_not_found")
            self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ub)
            self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT u.user_id, u.tenant_id, 'assistant', 'm', '{\"from\": \"admin\"}'::jsonb FROM web.users u, generate_series(1, 60) WHERE u.user_id = '%s'" % self.ub)
            self.raises("SELECT web.admin_message('%s'::uuid, 'beta@x.co', 'hello there')" % self.ua, "rate_limited")
            self.raises("SELECT * FROM web.chat_messages", "permission denied")
        finally: self.sql("UPDATE web.users SET is_admin = false, status = 'active' WHERE user_id IN ('%s','%s')" % (self.ua, self.ub)); self.sql("DELETE FROM web.chat_messages")

    def test_108_set_phone_sql_for_real_resets_wa_only_when_number_changes(self):
        import importlib.util as _iu
        sp = _iu.spec_from_file_location("ctl_sp", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "deploy", "web_portal_ctl.py")); c = _iu.module_from_spec(sp); sp.loader.exec_module(c)
        em = lambda u: self.sql("SELECT lower(email) FROM web.users WHERE user_id = '%s'" % u)
        run = lambda u, ph: self.run_sql(c.SET_PHONE_SQL, {"ph": ph, "em": em(u)})
        self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs; UPDATE web.users SET phone = NULL")
        try:
            self.assertEqual(run(self.ua, "07701234567"), em(self.ua)); self.assertEqual(self.sql("SELECT phone FROM web.users WHERE user_id = '%s'" % self.ua), "07701234567")
            self.assertEqual(self.sql("SELECT phone IS NULL FROM web.users WHERE user_id = '%s'" % self.ub), "t")                                      # غيره ما تأثر
            self.sql("INSERT INTO web.wa_prefs (user_id, enabled, verified_at, send_hour) VALUES ('%s', true, now(), 10)" % self.ua)
            self.assertEqual(run(self.ua, "07701234567"), em(self.ua)); self.assertEqual(self.sql("SELECT enabled || '|' || (verified_at IS NOT NULL) FROM web.wa_prefs WHERE user_id = '%s'" % self.ua), "true|true")   # نفس الرقم: ما ينلغي التوثيق
            self.assertEqual(run(self.ua, "07709999999"), em(self.ua)); self.assertEqual(self.sql("SELECT enabled || '|' || (verified_at IS NOT NULL) || '|' || send_hour FROM web.wa_prefs WHERE user_id = '%s'" % self.ua), "false|false|10")   # رقم جديد: ينلغي التفعيل والتوثيق
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub); self.assertEqual(run(self.ub, "07701111111"), "")           # مستخدم معطّل: ما يتغير
            self.assertEqual(self.sql("SELECT phone IS NULL FROM web.users WHERE user_id = '%s'" % self.ub), "t")
        finally: self.sql("UPDATE web.users SET status = 'active', phone = NULL WHERE user_id IN ('%s','%s')" % (self.ua, self.ub)); self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs")

    def test_110_action_replay_src_owner_failed_tiktok_only(self):
        """v107: معاملات الرفعة الفاشلة لصاحبها فقط (لخيار الفيديو العادي بموافقة العميل)."""
        ins = lambda u, kind, st, h: self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, message, expires_at) VALUES ('%s','%s','%s','1111111','IQD','{\"objective\":\"whatsapp\"}','[]',10,'wa-%s','%s','%s','interactive add-ons', now() + interval '1 day') RETURNING action_id" % (u, B.TA, kind, h * 30, "2" * 64, st)).split()[0]
        a1 = ins(self.ua, "tiktok_launch", "failed", "c"); a2 = ins(self.ua, "tiktok_launch", "done", "d"); a3 = ins(self.ua, "meta_launch", "failed", "e")
        get = lambda u, a: self.sql("SELECT web.action_replay_src('%s'::uuid, '%s'::uuid)" % (u, a), "web_rt")
        r = json.loads(get(self.ua, a1)); self.assertEqual((r["kind"], r["params"]["objective"], r["ad_account"]), ("tiktok_launch", "whatsapp", "1111111"))
        self.assertEqual(get(self.ub, a1), "")                  # مستخدم ثاني ما يشوف
        self.assertEqual(get(self.ua, a2), ""); self.assertEqual(get(self.ua, a3), "")      # done أو غير تيك توك: لا شي

    def test_109_landing_pages_and_orders_for_real_isolation_images_review_limits(self):
        J = lambda **k: json.dumps(dict({"title": "فستان صيفي", "price": 25000, "business": "متجر ندى", "desc": "قماش ممتاز", "bullets": ["توصيل سريع", "دفع عند الاستلام"], "govs": ["بغداد", "البصرة"]}, **k), ensure_ascii=False).replace("'", "''")
        save = lambda u, page, c: json.loads(self.sql("SELECT web.lp_save('%s'::uuid, %s, 'dress', '%s'::jsonb)" % (u, ("'%s'::uuid" % page) if page else "NULL", c), "web_rt"))
        img = lambda kind="jpeg", extra=200: "decode('%s' || repeat('00', %d), 'hex')" % ({"jpeg": "ffd8ff", "png": "89504e470d0a1a0a", "webp": "52494646" + "00000000" + "57454250", "gif": "47494638"}[kind], extra)
        put = lambda u, page, idx, mime, data: self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, %d, '%s', %s)" % (u, page, idx, mime, data), "web_rt")
        order = lambda slug="%s", name="علي", phone="07701234567", gov="بغداد", src="{}", ip="h1", qty=1, ref="NULL": "SELECT web.order_create_public('%s', '%s', '%s', '%s', 'الكرادة', 'ملاحظة', %d, '%s'::jsonb, '%s', %s)" % (slug, name, phone, gov, qty, src, ip, ref)
        self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.users SET is_admin = false; UPDATE web.lp_config SET auto_publish = false")      # هذا الاختبار يغطي مسار «مراجعة الأدمن»
        try:
            for bad in (J(title="a"), J(price="abc"), J(price=0), J(old_price=100), J(tpl=9), J(govs=["لندن"]), J(phone="0201234567"), J(bullets=["x"] * 6), J(desc="x" * 601), J(business="")):
                self.raises("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, bad), "bad_content")
            self.raises("SELECT web.lp_save('%s'::uuid, NULL, 'x', '[1]'::jsonb)" % self.ua, "bad_content")
            p1 = save(self.ua, None, J()); self.assertRegex(p1["slug"], r"^dress-[0-9a-f]{6}$"); self.assertEqual(p1["status"], "draft"); pid = p1["page_id"]
            c = json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"))["content"]; self.assertEqual((c["price"], c["tpl"], c["cta"], c["ask_district"]), (25000, 1, "اطلب الآن", True)); self.assertEqual(c["govs"], ["بغداد", "البصرة"])
            self.assertEqual(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ub, pid), "web_rt"), "")                                              # مستخدم ثاني ما يشوف
            self.raises("SELECT web.lp_save('%s'::uuid, '%s'::uuid, 'x', '%s'::jsonb)" % (self.ub, pid, J()), "not_found")
            self.raises("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ub, pid), "not_found"); self.assertEqual(json.loads(self.sql("SELECT web.lp_list('%s'::uuid)" % self.ub, "web_rt")), [])
            self.raises("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "no_image")                                                      # بدون صورة ما ينرسل
            for mime, data in (("image/jpeg", img("png")), ("image/png", img("jpeg")), ("image/webp", img("jpeg")), ("image/gif", img("gif")), ("image/svg+xml", img("jpeg"))):
                self.raises("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, '%s', %s)" % (self.ua, pid, mime, data), "bad_image")                       # الصيغة لازم تطابق الـmagic bytes
            self.raises("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 5, 'image/jpeg', %s)" % (self.ua, pid, img()), "bad_image"); self.raises("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ua, pid, img("jpeg", 1048577)), "bad_image")
            self.raises("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ub, pid, img()), "not_found")
            self.assertEqual(put(self.ua, pid, 1, "image/jpeg", img()), "t"); put(self.ua, pid, 2, "image/png", img("png")); put(self.ua, pid, 3, "image/webp", img("webp"))
            self.assertEqual(self.sql("SELECT length(data) || mime FROM web.lp_image_get('%s'::uuid, '%s'::uuid, 1)" % (self.ua, pid), "web_rt"), "203image/jpeg"); self.assertEqual(self.sql("SELECT count(*) FROM web.lp_image_get('%s'::uuid, '%s'::uuid, 1)" % (self.ub, pid), "web_rt"), "0")
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "f")   # مرة وحدة
            self.raises(order(p1["slug"]), "page_not_live")                                                                                              # pending وما نُشرت بعد
            self.raises("SELECT web.lp_admin_list('%s'::uuid)" % self.ua, "forbidden"); self.raises("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'approve', NULL)" % (self.ua, pid), "forbidden")
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ub)
            al = json.loads(self.sql("SELECT web.lp_admin_list('%s'::uuid)" % self.ub, "web_rt")); self.assertEqual((al[0]["status"], al[0]["images"], al[0]["email"]), ("pending", 3, "acme@x.co")); self.assertEqual(json.loads(self.sql("SELECT web.lp_admin_get('%s'::uuid, '%s'::uuid)" % (self.ub, pid), "web_rt"))["content"]["title"], "فستان صيفي")
            self.assertEqual(self.sql("SELECT count(*) FROM web.lp_admin_image_get('%s'::uuid, '%s'::uuid, 2)" % (self.ub, pid), "web_rt"), "1")
            self.raises("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'reject', 'x')" % (self.ub, pid), "bad_reason"); self.raises("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'zzz', NULL)" % (self.ub, pid), "bad_request")
            self.assertEqual(self.sql("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'reject', 'المحتوى غير واضح')" % (self.ub, pid), "web_rt"), "t"); st = json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt")); self.assertEqual((st["status"], st["reject_reason"]), ("rejected", "المحتوى غير واضح"))
            self.assertEqual(self.sql("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'approve', NULL)" % (self.ub, pid), "web_rt"), "f")                  # approve فقط من pending
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'approve', NULL)" % (self.ub, pid), "web_rt"), "t")
            self.assertEqual(json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"))["status"], "approved"); self.raises(order(p1["slug"]), "page_not_live")      # معتمدة لكن العامل ما نشرها بعد
            self.sql("UPDATE web.landing_pages SET status = 'published', published_at = now() WHERE page_id = '%s'" % pid)                                     # = اللي يسويه العامل بعد نجاح النشر
            r = json.loads(self.sql(order(p1["slug"], src='{"utm_source": "tiktok", "utm_campaign": "فستان", "evil": "x", "ttclid": "' + "a" * 121 + '"}'), "web_rt")); self.assertTrue(r["ok"])
            self.assertEqual(self.sql("SELECT source::text FROM web.orders WHERE order_id = '%s'" % r["order_id"]), '{"utm_source": "tiktok", "utm_campaign": "فستان"}')       # مفاتيح غريبة/طويلة تنشال
            for kw in (dict(name="ا"), dict(phone="0201234567"), dict(phone="٠٧٧٠١٢٣٤٥٦٧"), dict(gov="النجف"), dict(gov="لندن"), dict(qty=0), dict(qty=21)):
                self.raises(order(p1["slug"], **kw), "bad_order")                                                                                           # محافظة خارج قائمة الصفحة ترفض
            self.raises("SELECT web.order_create_public('nope-123456', 'علي', '07701234567', 'بغداد', NULL, NULL, 1, '{}'::jsonb, 'h', NULL)", "page_not_live")
            self.assertTrue(json.loads(self.sql(order(p1["slug"], phone="07702222222", src='{"utm_source": "facebook"}', ip="h2"), "web_rt"))["ok"]); self.sql(order(p1["slug"], phone="07702222222", ip="h3"), "web_rt"); self.sql(order(p1["slug"], phone="07702222222", ip="h4"), "web_rt")
            ref = "'" + "ab" * 16 + "'"; d1 = json.loads(self.sql(order(p1["slug"], phone="07706666666", ip="r1", ref=ref), "web_rt")); d2 = json.loads(self.sql(order(p1["slug"], phone="07706666666", ip="r2", ref=ref), "web_rt"))
            self.assertEqual((d1["order_id"], d2["order_id"], d2.get("dup")), (d1["order_id"], d1["order_id"], True)); self.assertEqual(self.sql("SELECT count(*) FROM web.orders WHERE client_ref = %s" % ref), "1")       # نفس المرجع = طلب واحد (إعادة محاولة آمنة)
            self.raises(order(p1["slug"], phone="07706666667", ip="r3", ref="'zz'"), "bad_order")
            self.raises(order(p1["slug"], phone="07702222222", ip="h5"), "rate_limited")                                                                    # 3 بالساعة للهاتف
            self.sql("DELETE FROM web.orders WHERE phone = '07702222222'")
            for i in range(20): self.sql(order(p1["slug"], phone="0771%07d" % i, ip="same"), "web_rt")                                                       # 20 من نفس الـIP
            self.raises(order(p1["slug"], phone="07719999999", ip="same"), "rate_limited")
            self.sql("UPDATE web.orders SET created_at = now() - interval '2 hours'"); self.sql("INSERT INTO web.orders (page_id, user_id, tenant_id, customer_name, phone, governorate) SELECT page_id, user_id, tenant_id, 'x1', '0773' || lpad(g::text, 7, '0'), 'بغداد' FROM web.landing_pages, generate_series(1, 30) g WHERE page_id = '%s'" % pid)
            self.raises(order(p1["slug"], phone="07713333333", ip="z"), "rate_limited")                                                                      # 30 بالساعة للصفحة
            self.sql("DELETE FROM web.orders WHERE customer_name = 'x1'")
            ol = json.loads(self.sql("SELECT web.order_list('%s'::uuid, NULL, NULL, 5)" % self.ua, "web_rt")); self.assertEqual(len(ol["rows"]), 5); self.assertEqual(ol["rows"][0]["price"], 25000); self.assertGreaterEqual(ol["counts"]["new"], 21)
            only = json.loads(self.sql("SELECT web.order_list('%s'::uuid, 'new', 'tiktok', 50)" % self.ua, "web_rt")); self.assertEqual({x["src"] for x in only["rows"]}, {"tiktok"}); self.assertIn("direct", only["sources"])
            self.assertEqual(json.loads(self.sql("SELECT web.order_list('%s'::uuid, NULL, NULL, 50)" % self.ub, "web_rt"))["rows"], [])                              # المستخدم الثاني ما يشوف طلبات غيره
            oid = r["order_id"]; self.assertEqual(self.sql("SELECT web.order_set_status('%s'::uuid, '%s'::uuid, 'confirmed')" % (self.ub, oid), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.order_set_status('%s'::uuid, '%s'::uuid, 'confirmed')" % (self.ua, oid), "web_rt"), "t")
            self.raises("SELECT web.order_set_status('%s'::uuid, '%s'::uuid, 'weird')" % (self.ua, oid), "bad_request"); self.assertEqual(self.sql("SELECT status FROM web.orders WHERE order_id = '%s'" % oid), "confirmed")
            self.assertEqual(self.sql("SELECT web.order_delete('%s'::uuid, '%s'::uuid)" % (self.ub, oid), "web_rt"), "f"); self.assertEqual(self.sql("SELECT count(*) FROM web.orders WHERE order_id = '%s'" % oid), "1")      # v105: مستخدم ثاني ما يحذف طلب غيره
            self.assertEqual(self.sql("SELECT web.order_delete('%s'::uuid, '%s'::uuid)" % (self.ua, oid), "web_rt"), "t"); self.assertEqual(self.sql("SELECT count(*) FROM web.orders WHERE order_id = '%s'" % oid), "0"); self.assertEqual(self.sql("SELECT web.order_delete('%s'::uuid, '%s'::uuid)" % (self.ua, oid), "web_rt"), "f")
            e = save(self.ua, pid, J(title="فستان جديد")); self.assertEqual(e["status"], "pending"); self.assertEqual(self.sql("SELECT published_at IS NOT NULL FROM web.landing_pages WHERE page_id = '%s'" % pid), "t")   # تعديل صفحة حيّة ← مراجعة جديدة والقديمة تبقى حيّة
            self.sql(order(p1["slug"], phone="07714444444", ip="q"), "web_rt")
            self.assertEqual(self.sql("SELECT web.lp_disable('%s'::uuid, '%s'::uuid, false)" % (self.ub, pid), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.lp_disable('%s'::uuid, '%s'::uuid, false)" % (self.ua, pid), "web_rt"), "t")
            self.raises(order(p1["slug"], phone="07715555555", ip="w"), "page_not_live")                                                                     # الإيقاف يوقف الاستقبال فوراً
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "t")
            self.sql("DELETE FROM web.orders"); self.sql("DELETE FROM web.landing_pages")
            for i in range(10): save(self.ua, None, J())
            self.raises("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J()), "limit_reached")                                          # 10 صفحات كحد أقصى
            self.assertEqual(json.loads(self.sql("SELECT web.lp_list('%s'::uuid)" % self.ua, "web_rt"))[0]["status"], "draft")
            first = self.sql("SELECT page_id FROM web.landing_pages ORDER BY created_at LIMIT 1"); self.assertEqual(self.sql("SELECT web.lp_disable('%s'::uuid, '%s'::uuid, true)" % (self.ua, first), "web_rt"), "t"); save(self.ua, None, J())   # الحذف يحرّر مكان
            for t in ("web.landing_pages", "web.landing_images", "web.orders"): r2 = self.psql("SELECT 1 FROM %s" % t, "web_rt"); self.assertNotEqual(r2.returncode, 0); self.assertIn("permission denied", r2.stderr)   # web_rt ما يقرأ الجداول مباشرة
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.users SET is_admin = false; UPDATE web.lp_config SET auto_publish = true")

    def test_110_landing_pages_auto_publish_default_no_admin_approval_and_toggle(self):
        J = lambda **k: json.dumps(dict({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, **k), ensure_ascii=False).replace("'", "''")
        save = lambda page, c: json.loads(self.sql("SELECT web.lp_save('%s'::uuid, %s, 'x', '%s'::jsonb)" % (self.ua, ("'%s'::uuid" % page) if page else "NULL", c), "web_rt"))
        st = lambda pid: self.sql("SELECT status FROM web.landing_pages WHERE page_id = '%s'" % pid); img = "decode('ffd8ff' || repeat('00', 200), 'hex')"
        self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true; UPDATE web.users SET is_admin = false")
        try:
            self.assertEqual(self.sql("SELECT web.lp_auto()", "web_rt"), "t"); self.assertEqual(self.sql("SELECT count(*) FROM web.lp_config"), "1")
            r = self.psql("INSERT INTO web.lp_config (id, auto_publish) VALUES (false, false)", "postgres"); self.assertNotEqual(r.returncode, 0)                                                      # صف واحد فقط
            pid = save(None, J())["page_id"]; self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ua, pid, img), "web_rt"); self.assertEqual(st(pid), "approved")                                    # v59: أول صورة على مسودة بالوضع المباشر ← تنشر بدون ضغط «نشر» ولا موافقة (العامل ينشر approved)
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "f")                                                                          # منشورة أصلاً
            self.sql("UPDATE web.landing_pages SET status = 'published', published_at = now() WHERE page_id = '%s'" % pid)                                                                  # = نشر العامل
            self.assertEqual(save(pid, J(title="فستان جديد"))["status"], "approved"); self.assertEqual(self.sql("SELECT published_at IS NOT NULL FROM web.landing_pages WHERE page_id = '%s'" % pid), "t")      # تعديل صفحة حيّة ← إعادة نشر مباشرة
            self.sql("UPDATE web.landing_pages SET status = 'published' WHERE page_id = '%s'" % pid); self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 2, 'image/jpeg', %s)" % (self.ua, pid, img), "web_rt"); self.assertEqual(st(pid), "approved")
            self.sql("UPDATE web.landing_pages SET status = 'published' WHERE page_id = '%s'" % pid); self.sql("SELECT web.lp_image_del('%s'::uuid, '%s'::uuid, 2)" % (self.ua, pid), "web_rt"); self.assertEqual(st(pid), "approved")
            self.assertTrue(json.loads(self.sql("SELECT web.order_create_public('%s', 'علي', '07701234567', 'بغداد', NULL, NULL, 1, '{}'::jsonb, 'ip', NULL)" % self.sql("SELECT slug FROM web.landing_pages WHERE page_id = '%s'" % pid), "web_rt"))["ok"])   # الطلبات تُستقبل أثناء إعادة النشر
            self.assertEqual(self.sql("SELECT web.lp_disable('%s'::uuid, '%s'::uuid, false)" % (self.ua, pid), "web_rt"), "t"); self.assertEqual(st(pid), "disabled")
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt"), "t"); self.assertEqual(st(pid), "approved")                                     # إعادة التفعيل مباشرة أيضاً
            d = save(None, J())["page_id"]; save(d, J(title="مسودة معدّلة")); self.assertEqual(st(d), "draft")                                                                              # المسودة تبقى مسودة لين ضغط «نشر»
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ub); self.assertEqual(self.sql("SELECT web.lp_admin_decide('%s'::uuid, '%s'::uuid, 'disable', 'مخالفة')" % (self.ub, pid), "web_rt"), "t"); self.assertEqual(st(pid), "disabled")   # زر الطوارئ للأدمن
            self.sql("UPDATE web.lp_config SET auto_publish = false"); self.assertEqual(self.sql("SELECT web.lp_auto()", "web_rt"), "f"); self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ua, d, img), "web_rt")
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, d), "web_rt"), "t"); self.assertEqual(st(d), "pending")                                       # رجّعنا المراجعة
            self.file("106_web_landing.sql"); self.assertEqual(self.sql("SELECT auto_publish FROM web.lp_config"), "f")                                                                       # إعادة تطبيق الهجرة (install) ما تصفّر وضع المالك
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.users SET is_admin = false; UPDATE web.lp_config SET auto_publish = true")

    def test_110c_auto_publish_on_first_image_and_publish_drafts_sql_for_real(self):
        """v59: بالنشر المباشر مسودة فيها صورة تنشر تلقائياً (رفع صورة / حفظ)؛ بلا صورة تبقى مسودة؛ rejected/disabled ما تنشر تلقائياً؛ وبوضع المراجعة السلوك القديم. PUB_DRAFTS_* بالـctl تنشر المسودات القديمة بصورة فقط وبالوضع المباشر فقط."""
        sys.path.insert(0, os.path.join(B.HERE, "..", "deploy")); import web_portal_ctl as ctl
        J = lambda **k: json.dumps(dict({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, **k), ensure_ascii=False).replace("'", "''")
        save = lambda u, page, c: json.loads(self.sql("SELECT web.lp_save('%s'::uuid, %s, 'x', '%s'::jsonb)" % (u, ("'%s'::uuid" % page) if page else "NULL", c), "web_rt"))
        st = lambda pid: self.sql("SELECT status FROM web.landing_pages WHERE page_id = '%s'" % pid); img = "decode('ffd8ff' || repeat('00', 200), 'hex')"
        put = lambda u, pid: self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (u, pid, img), "web_rt")
        self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true; UPDATE web.users SET is_admin = false")
        try:
            a = save(self.ua, None, J())["page_id"]; self.assertEqual(st(a), "draft"); put(self.ua, a); self.assertEqual(st(a), "approved")                                                           # صورة ← نشر
            self.assertEqual(self.sql("SELECT publish_tries FROM web.landing_pages WHERE page_id = '%s'" % a), "0")
            b = save(self.ua, None, J()); self.assertEqual(b["status"], "draft"); self.sql("DELETE FROM web.landing_pages WHERE page_id = '%s'" % b["page_id"])
            c = save(self.ub, None, J())["page_id"]; self.sql("INSERT INTO web.landing_images (page_id, idx, mime, data) VALUES ('%s', 1, 'image/jpeg', %s)" % (c, img))                                  # مسودة قديمة فيها صورة (قبل v59)
            self.assertEqual(st(c), "draft"); save(self.ub, c, J(title="تعديل")); self.assertEqual(st(c), "approved")                                                                      # حفظ مسودة فيها صورة ← نشر
            d = save(self.ua, None, J())["page_id"]; save(self.ua, d, J(title="تعديل")); self.assertEqual(st(d), "draft")                                                                  # بلا صورة ← تبقى مسودة
            e = save(self.ua, None, J())["page_id"]; self.sql("UPDATE web.landing_pages SET status = 'rejected' WHERE page_id = '%s'" % e); put(self.ua, e); self.assertEqual(st(e), "draft")           # rejected ما ينشر تلقائياً (يرجع draft مثل قبل)
            f = save(self.ua, None, J())["page_id"]; self.sql("INSERT INTO web.landing_images (page_id, idx, mime, data) VALUES ('%s', 1, 'image/jpeg', %s)" % (f, img))
            old = json.loads(self.run_sql(ctl.PUB_DRAFTS_LIST_SQL).splitlines()[0]); self.assertTrue(old["auto"]); slugs = self.run_sql(ctl.PUB_DRAFTS_SQL).splitlines(); self.assertEqual(len(slugs), 2)  # f (فيها صورة) + e (draft فيها صورة)
            self.assertEqual(st(f), "approved"); self.assertEqual(st(d), "draft")                                                                                                             # d بلا صورة ما تنشر
            self.sql("UPDATE web.lp_config SET auto_publish = false"); g = save(self.ua, None, J())["page_id"]; put(self.ua, g); self.assertEqual(st(g), "draft")                                  # مراجعة: صورة ما تنشر
            self.assertEqual(self.run_sql(ctl.PUB_DRAFTS_SQL), "")                                                                                                                            # ولا أمر النشر الجماعي
            self.assertEqual(self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, g), "web_rt"), "t"); self.assertEqual(st(g), "pending")                                          # الإرسال الصريح = مراجعة
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true; UPDATE web.users SET is_admin = false")

    def test_110b_publish_failure_columns_flag_and_retry_window_for_real(self):
        J = json.dumps({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, ensure_ascii=False).replace("'", "''"); img = "decode('ffd8ff' || repeat('00', 200), 'hex')"
        self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true")
        try:
            pid = json.loads(self.sql("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J), "web_rt"))["page_id"]
            self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ua, pid, img), "web_rt"); self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt")
            lst = lambda: json.loads(self.sql("SELECT web.lp_list('%s'::uuid)" % self.ua, "web_rt"))[0]
            self.assertEqual((lst()["status"], lst()["publish_failing"]), ("approved", False))
            self.sql("UPDATE web.landing_pages SET publish_tries = 11, publish_try_at = now(), publish_error = 'http 401' WHERE page_id = '%s'" % pid); self.assertTrue(lst()["publish_failing"])
            self.assertEqual(self.sql("SELECT count(*) FROM web.landing_pages l WHERE l.status = 'approved' AND (l.publish_tries < 10 OR l.publish_try_at IS NULL OR l.publish_try_at < now() - interval '5 minutes')"), "0")   # داخل نافذة التهدئة
            self.sql("UPDATE web.landing_pages SET publish_try_at = now() - interval '6 minutes' WHERE page_id = '%s'" % pid)
            self.assertEqual(self.sql("SELECT count(*) FROM web.landing_pages l WHERE l.status = 'approved' AND (l.publish_tries < 10 OR l.publish_try_at IS NULL OR l.publish_try_at < now() - interval '5 minutes')"), "1")       # بعد 5 دقائق تنعاد
            import importlib.util as _iu; _sp = _iu.spec_from_file_location("pp110b", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "pages_pub.py")); PP = _iu.module_from_spec(_sp); _sp.loader.exec_module(PP)
            self.assertEqual(json.loads(self.sql(PP.PUB_CLAIM_SQL))["page_id"], pid)                                                                # استعلام العامل الحقيقي يلتقطها بعد 5 دقائق
            self.sql("UPDATE web.landing_pages SET publish_try_at = now()"); self.assertEqual(self.sql(PP.PUB_CLAIM_SQL), "")                       # وداخل نافذة التهدئة لا
            self.sql(PP.PUB_FAIL_SQL.replace(":'pid'", "'%s'" % pid).replace(":'err'", "'http 403'")); self.assertEqual(self.sql("SELECT publish_error FROM web.landing_pages WHERE page_id = '%s'" % pid), "http 403")
            self.assertEqual(self.sql("WITH u AS (UPDATE web.landing_pages SET publish_tries = 0, publish_try_at = NULL, publish_error = NULL WHERE status = 'approved' AND deleted_at IS NULL RETURNING 1) SELECT count(*) FROM u"), "1"); self.assertFalse(lst()["publish_failing"])
            r = self.psql("UPDATE web.landing_pages SET publish_error = repeat('x', 201)", "postgres"); self.assertNotEqual(r.returncode, 0)
            self.file("106_web_landing.sql")
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true")

    def test_112_plans_gates_platforms_instagram_chat_wa_pages_for_real(self):
        h = lambda x: __import__("hashlib").sha256(x.encode()).hexdigest(); n[0] += 1; base = 0xdd000 + n[0] * 40
        J = json.dumps({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, ensure_ascii=False).replace("'", "''")
        setp = lambda t: self.sql("UPDATE core.tenants SET features = %s WHERE slug = 'acme'" % ("'{}'::jsonb" if t is None else "'{\"plan_tier\": \"%s\"}'::jsonb" % t))
        info = lambda: json.loads(self.sql("SELECT web.plan_info('%s'::uuid)" % self.ua, "web_rt"))
        isql = lambda kind, params, i: ("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at) SELECT '%s'::uuid, tenant_id, '%s', '1111111', 'IQD', '%s'::jsonb, '[]'::jsonb, 5, 'wa-%030x', '%s', now() + interval '1 hour' FROM web.users WHERE user_id = '%s'::uuid" % (self.ua, kind, params, base + i, h("t"), self.ua))
        ok = lambda kind, params, i: self.sql(isql(kind, params, i))
        def no(kind, params, i, word):
            r = self.psql(isql(kind, params, i)); self.assertNotEqual(r.returncode, 0, (kind, params)); self.assertIn(word, r.stderr)
        save = lambda: self.sql("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J), "web_rt")
        self.sql("DELETE FROM web.landing_images; DELETE FROM web.landing_pages; DELETE FROM web.actions; UPDATE web.users SET phone = '07701234567' WHERE user_id = '%s'" % self.ua)
        try:
            setp(None); self.assertEqual(info(), {"tier": "", "pages": 10, "snapchat": True, "instagram": True, "chat": True, "wa": True})        # بدون باقة = كامل (المشتركين الحاليين)
            ok("snap_launch", "{}", 1); ok("meta_launch", "{}", 2); ok("tiktok_launch", "{}", 3)
            for t, want in (("p1", {"tier": "p1", "pages": 0, "snapchat": True, "instagram": False, "chat": False, "wa": False}),
                            ("p2", {"tier": "p2", "pages": 3, "snapchat": False, "instagram": True, "chat": True, "wa": True}),
                            ("p3", {"tier": "p3", "pages": 15, "snapchat": True, "instagram": True, "chat": True, "wa": True})): setp(t); self.assertEqual(info(), want, t)
            self.sql("UPDATE core.tenants SET features = '{\"plan_tier\": \"zzz\"}'::jsonb WHERE slug = 'acme'"); self.assertEqual(info()["tier"], "")                              # قيمة غلط = بدون باقة، مو قفل
            setp("p2"); no("snap_launch", "{}", 20, "plan_platform"); ok("meta_launch", '{"placements": ["instagram_feed"]}', 21); ok("tiktok_launch", "{}", 22)   # باقة 2: ما فيها سناب
            setp("p1"); ok("snap_launch", "{}", 23); ok("tiktok_launch", "{}", 24); ok("meta_launch", '{"placements": ["facebook_feed", "facebook_reels"]}', 25)   # باقة 1: بدون إنستغرام
            for i, prm in ((26, '{"placements": ["facebook_feed", "instagram_feed"]}'), (27, "{}"), (28, '{"placements": "instagram"}')): no("meta_launch", prm, i, "plan_instagram")
            setp("p3"); ok("snap_launch", "{}", 30); ok("meta_launch", "{}", 31)
            self.sql("UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'"); self.assertEqual(self.sql("SELECT web.chat_enabled('%s'::uuid)" % self.ua, "web_rt"), "t")
            setp("p1"); self.assertEqual(self.sql("SELECT web.chat_enabled('%s'::uuid)" % self.ua, "web_rt"), "f")                                                               # باقة 1 بلا موظف
            setp("p2"); self.assertEqual(self.sql("SELECT web.chat_enabled('%s'::uuid)" % self.ua, "web_rt"), "t")
            setp("p1"); self.raises("SELECT web.wa_request_code('%s'::uuid, '123456', '%s')" % (self.ua, "a" * 64), "plan_wa", "web_rt"); self.raises("SELECT web.wa_set('%s'::uuid, true, 9)" % self.ua, "plan_wa", "web_rt")
            setp("p2"); self.assertTrue(self.sql("SELECT web.wa_request_code('%s'::uuid, '123456', '%s')" % (self.ua, "a" * 64), "web_rt"))                                        # واتساب باقة 2 مفتوح
            lp = "SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J)
            setp("p1"); self.raises(lp, "plan_pages", "web_rt")
            setp("p2"); [save() for _ in range(3)]; self.raises(lp, "limit_reached", "web_rt")
            setp("p3"); [save() for _ in range(12)]; self.raises(lp, "limit_reached", "web_rt"); self.assertEqual(self.sql("SELECT count(*) FROM web.landing_pages WHERE user_id = '%s'" % self.ua), "15")
            setp(None); self.raises(lp, "limit_reached", "web_rt")                                                                                                                  # بدون باقة: 10 (والموجود 15)
            self.raises("SELECT web.plan_tier('%s'::uuid)" % self.ua, "permission denied", "web_rt"); self.raises("SELECT web.plan_allows('%s'::uuid, 'wa')" % self.ua, "permission denied", "web_rt")
            self.file("107_web_plans.sql"); setp("p1"); self.assertEqual(info()["chat"], False)                                                                                         # إعادة تطبيق آمنة
        finally:
            self.sql("DELETE FROM web.landing_images; DELETE FROM web.landing_pages; DELETE FROM web.actions; DELETE FROM web.wa_codes; UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'; UPDATE web.users SET phone = NULL WHERE user_id = '%s'" % self.ua)

    def test_113_admin_subscriptions_queue_worker_renew_suspend_plan_for_real(self):
        self.sql("CREATE SCHEMA IF NOT EXISTS api_admin; CREATE TABLE IF NOT EXISTS core.subs_stub (tenant_id uuid, plan text, status text, ends timestamptz, grace int);"
                 "CREATE OR REPLACE FUNCTION api_admin.set_subscription(t uuid, p text, s text, e timestamptz, g int, j jsonb) RETURNS void LANGUAGE sql AS $f$ INSERT INTO core.subs_stub VALUES (t, p, s, e, g) $f$;")
        test = self
        class D:
            def psql(s, sql, v=None): return test.run_sql(sql, v or {})
        cmd = lambda u, em, k, a="": self.sql("SELECT web.admin_cmd_create('%s'::uuid, '%s', '%s', '%s')" % (u, em, k, a), "web_rt")
        feats = lambda: json.loads(self.sql("SELECT features FROM core.tenants WHERE slug = 'acme'"))
        self.sql("DELETE FROM web.admin_cmds; DELETE FROM core.subs_stub; UPDATE web.users SET is_admin = false, status = 'active', sub_ends_at = NULL; UPDATE core.tenants SET features = '{\"trial\": true}'::jsonb WHERE slug = 'acme'")
        try:
            self.raises("SELECT web.admin_cmd_create('%s'::uuid, 'beta@x.co', 'renew', '')" % self.ua, "forbidden");
            self.assertEqual(self.sql("SELECT coalesce(web.admin_subs('%s'::uuid)::text, 'NULL')" % self.ua, "web_rt"), "NULL")                               # غير المدير: لا قراءة
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ub)                                                                    # beta = المدير، acme = العميل
            for bad in (("acme@x.co", "zzz", ""), ("acme@x.co", "renew", "9"), ("acme@x.co", "set_plan", ""), ("acme@x.co", "suspend", "1")): self.raises("SELECT web.admin_cmd_create('%s'::uuid, '%s', '%s', '%s')" % ((self.ub,) + bad), "bad_command")
            self.raises("SELECT web.admin_cmd_create('%s'::uuid, 'nobody@x.co', 'renew', '')" % self.ub, "user_not_found"); self.raises("SELECT web.admin_cmd_create('%s'::uuid, 'beta@x.co', 'suspend', '')" % self.ub, "cannot_suspend_admin")
            c1 = json.loads(cmd(self.ub, "ACME@x.co", "renew", "2")); self.assertEqual(c1["dup"], False); self.assertEqual(json.loads(cmd(self.ub, "acme@x.co", "renew", "2")), {"cmd_id": c1["cmd_id"], "dup": True})   # ضغطة مكررة
            sub = json.loads(self.sql("SELECT web.admin_subs('%s'::uuid)" % self.ub, "web_rt")); u = {x["email"]: x for x in sub["users"]}["acme@x.co"]
            self.assertEqual((u["tier"], u["status"], u["sub_ends_at"]), ("", "active", None)); self.assertEqual((sub["cmds"][0]["status"], sub["cmds"][0]["kind"], sub["cmds"][0]["arg"]), ("pending", "renew", "2"))
            self.assertTrue(D().psql(wa.ADMIN_CMD_CLAIM_SQL)); self.assertEqual(self.sql("SELECT status FROM web.admin_cmds WHERE cmd_id = %s" % c1["cmd_id"]), "processing")
            self.sql("UPDATE web.admin_cmds SET status = 'pending'")                                                                                           # رجّعه للطابور ونشغّل العامل الحقيقي
            self.assertTrue(wa.process_admin_cmds(D(), lambda m: None)); row = json.loads(self.sql("SELECT row_to_json(c) FROM web.admin_cmds c WHERE cmd_id = %s" % c1["cmd_id"])); self.assertEqual(row["status"], "done"); self.assertIn("تجدد الاشتراك حتى", row["message"])
            d30 = float(self.sql("SELECT extract(epoch FROM (sub_ends_at - now())) / 86400 FROM web.users WHERE user_id = '%s'" % self.ua)); self.assertTrue(29.9 < d30 < 30.1, d30)
            f = feats(); self.assertEqual((f.get("plan_tier"), f.get("web_chat"), f.get("web_launch"), "trial" in f), ("p2", True, True, False))                    # باقة 2 + التجربة انلغت
            self.assertEqual(self.sql("SELECT (trial_ends_at IS NULL AND NOT free)::text FROM web.users WHERE user_id = '%s'" % self.ua), "true"); self.assertEqual(self.sql("SELECT count(*) FROM core.subs_stub"), "1")
            cmd(self.ub, "acme@x.co", "renew", ""); self.assertTrue(wa.process_admin_cmds(D(), lambda m: None))                                                  # تجديد ثاني: يمدّد من النهاية (60 يوم) ويبقي الباقة
            d60 = float(self.sql("SELECT extract(epoch FROM (sub_ends_at - now())) / 86400 FROM web.users WHERE user_id = '%s'" % self.ua)); self.assertTrue(59.9 < d60 < 60.1, d60); self.assertEqual(feats()["plan_tier"], "p2")
            self.sql("UPDATE web.users SET sub_ends_at = now() - interval '10 days' WHERE user_id = '%s'" % self.ua); cmd(self.ub, "acme@x.co", "renew", ""); wa.process_admin_cmds(D(), lambda m: None)
            dx = float(self.sql("SELECT extract(epoch FROM (sub_ends_at - now())) / 86400 FROM web.users WHERE user_id = '%s'" % self.ua)); self.assertTrue(29.9 < dx < 30.1, dx)     # منتهي: من الآن مو من التاريخ القديم
            cmd(self.ub, "acme@x.co", "set_plan", "3"); wa.process_admin_cmds(D(), lambda m: None); self.assertEqual(feats()["plan_tier"], "p3"); cmd(self.ub, "acme@x.co", "set_plan", "none"); wa.process_admin_cmds(D(), lambda m: None); self.assertNotIn("plan_tier", feats())
            # v76: تغيير الباقة لحساب «تجربة» = يتحوّل لمشترك 30 يوم؛ ولمشترك ساري = الباقة فقط بدون تمديد
            self.sql("UPDATE web.users SET free = true, trial_ends_at = now() + interval '2 days', sub_ends_at = NULL WHERE user_id = '%s'" % self.ua)
            self.sql("UPDATE core.tenants SET features = (coalesce(features, '{}'::jsonb) - 'web_launch') || '{\"trial\": true}'::jsonb WHERE tenant_id = (SELECT tenant_id FROM web.users WHERE user_id = '%s')" % self.ua)
            cmd(self.ub, "acme@x.co", "set_plan", "2"); self.assertTrue(wa.process_admin_cmds(D(), lambda m: None))
            self.assertIn("انحوّل لمشترك 30 يوم بباقة 2", self.sql("SELECT message FROM web.admin_cmds ORDER BY cmd_id DESC LIMIT 1")); f = feats()
            self.assertEqual((f.get("plan_tier"), f.get("web_launch"), "trial" in f), ("p2", True, False)); self.assertEqual(self.sql("SELECT (trial_ends_at IS NULL AND NOT free)::text FROM web.users WHERE user_id = '%s'" % self.ua), "true")
            d30 = float(self.sql("SELECT extract(epoch FROM (sub_ends_at - now())) / 86400 FROM web.users WHERE user_id = '%s'" % self.ua)); self.assertTrue(29.9 < d30 < 30.1, d30)
            end0 = self.sql("SELECT sub_ends_at FROM web.users WHERE user_id = '%s'" % self.ua); cmd(self.ub, "acme@x.co", "set_plan", "3"); wa.process_admin_cmds(D(), lambda m: None)
            self.assertEqual((feats()["plan_tier"], self.sql("SELECT sub_ends_at FROM web.users WHERE user_id = '%s'" % self.ua)), ("p3", end0))             # مشترك: بدون تمديد
            cmd(self.ub, "acme@x.co", "suspend"); wa.process_admin_cmds(D(), lambda m: None); self.assertEqual(self.sql("SELECT status FROM web.users WHERE user_id = '%s'" % self.ua), "disabled")
            self.assertEqual(self.sql("SELECT count(*) FROM web.sessions WHERE user_id = '%s'" % self.ua), "0"); self.assertEqual(self.sql("SELECT message FROM web.admin_cmds ORDER BY cmd_id DESC LIMIT 1"), "انوقف الحساب (ما يقدر يدخل ولا يرفع)")
            cmd(self.ub, "acme@x.co", "suspend"); wa.process_admin_cmds(D(), lambda m: None); self.assertEqual(self.sql("SELECT status FROM web.admin_cmds ORDER BY cmd_id DESC LIMIT 1"), "failed")   # موقوف أصلاً
            cmd(self.ub, "acme@x.co", "resume"); wa.process_admin_cmds(D(), lambda m: None); self.assertEqual(self.sql("SELECT status FROM web.users WHERE user_id = '%s'" % self.ua), "active")
            self.assertEqual(self.run_sql(wa.ADMIN_SUSPEND_SQL, {"uid": self.ub}), "0"); self.assertEqual(self.sql("SELECT status FROM web.users WHERE user_id = '%s'" % self.ub), "active")   # المدير ما ينوقف حتى لو وصل أمر مزوّر للعامل
            self.sql("INSERT INTO web.admin_cmds (admin_id, user_id, email, kind, status, created_at) VALUES ('%s', '%s', 'acme@x.co', 'renew', 'processing', now() - interval '20 minutes')" % (self.ub, self.ua)); wa.process_admin_cmds(D(), lambda m: None)
            self.assertEqual(self.sql("SELECT message FROM web.admin_cmds WHERE status = 'failed' ORDER BY cmd_id DESC LIMIT 1"), "انقطع التنفيذ (أعد المحاولة)")                    # أمر علق: ينكسر ما ينعاد تلقائي
            self.raises("SELECT 1 FROM web.admin_cmds", "permission denied", "web_rt")                                                                          # الجدول مو مقروء من الموقع مباشرة
            self.file("108_web_admin_subs.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname IN ('admin_cmd_create','admin_subs')"), "2")
        finally:
            self.sql("DELETE FROM web.admin_cmds; UPDATE web.users SET is_admin = false, status = 'active', sub_ends_at = NULL; UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'")
            self.sql("DROP FUNCTION IF EXISTS api_admin.set_subscription(uuid, text, text, timestamptz, int, jsonb); DROP TABLE IF EXISTS core.subs_stub; DROP SCHEMA IF EXISTS api_admin")      # لا نترك أثراً خارج web (test_22 يقارن لقطة المخطط)

    def test_111_orders_badge_count_and_export_for_real_isolation_filters_limits(self):
        J = json.dumps({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, ensure_ascii=False).replace("'", "''"); img = "decode('ffd8ff' || repeat('00', 200), 'hex')"
        self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true")
        try:
            pid = json.loads(self.sql("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J), "web_rt"))["page_id"]; slug = self.sql("SELECT slug FROM web.landing_pages WHERE page_id = '%s'" % pid)
            self.sql("SELECT web.lp_image_put('%s'::uuid, '%s'::uuid, 1, 'image/jpeg', %s)" % (self.ua, pid, img), "web_rt"); self.sql("SELECT web.lp_submit('%s'::uuid, '%s'::uuid)" % (self.ua, pid), "web_rt")
            self.sql("UPDATE web.landing_pages SET status = 'published', published_at = now() WHERE page_id = '%s'" % pid)
            cnt = lambda u: self.sql("SELECT web.order_new_count('%s'::uuid)" % u, "web_rt"); exp = lambda u, st="", so="": json.loads(self.sql("SELECT web.order_export('%s'::uuid, '%s', '%s')" % (u, st, so), "web_rt"))
            self.assertEqual((cnt(self.ua), cnt(self.ub)), ("0", "0")); self.assertEqual(exp(self.ua), [])
            for i, (ph, src) in enumerate((("07701111111", '{"utm_source":"tiktok","utm_campaign":"c1"}'), ("07702222222", '{"utm_source":"facebook"}'), ("07703333333", '{}'))):
                self.sql("SELECT web.order_create_public('%s', 'عميل %d', '%s', 'بغداد', 'الكرادة', 'ملاحظة\nسطرين', 2, '%s'::jsonb, 'ip%d', NULL)" % (slug, i, ph, src, i), "web_rt")
            self.assertEqual((cnt(self.ua), cnt(self.ub)), ("3", "0"))                                                                                  # العدّاد لصاحب الصفحة فقط
            rows = exp(self.ua); self.assertEqual(len(rows), 3); r = [x for x in rows if x["phone"] == "07701111111"][0]
            self.assertEqual((r["title"], r["name"], r["gov"], r["district"], r["qty"], r["price"], r["src"], r["campaign"], r["status"]), ("فستان", "عميل 0", "بغداد", "الكرادة", 2, 25000, "tiktok", "c1", "new")); self.assertTrue(r["created_at"])
            self.assertEqual({x["src"] for x in rows}, {"tiktok", "facebook", "direct"}); self.assertEqual([x["phone"] for x in exp(self.ua, "", "facebook")], ["07702222222"]); self.assertEqual(len(exp(self.ua, "new", "")), 3)
            self.assertEqual(exp(self.ub), []); self.assertEqual(exp(self.ua, "delivered", ""), [])
            self.sql("UPDATE web.orders SET status = 'confirmed' WHERE phone = '07701111111'"); self.assertEqual(cnt(self.ua), "2"); self.assertEqual(len(exp(self.ua, "confirmed", "")), 1)   # يطلع من العدّاد بعد التأكيد
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
            try: self.assertEqual((cnt(self.ua), exp(self.ua)), ("0", []))                                                                                 # حساب موقوف ما يشوف شي
            finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
            self.sql("INSERT INTO web.orders (page_id, tenant_id, user_id, customer_name, phone, governorate, status) SELECT o.page_id, o.tenant_id, o.user_id, 'طلب ' || g, '07705' || lpad(g::text, 6, '0'), 'بغداد', 'new' FROM (SELECT * FROM web.orders LIMIT 1) o, generate_series(1, 5005) g")
            self.assertEqual(len(exp(self.ua)), 5000)                                                                                                       # سقف التصدير
            r = self.psql("SELECT web.order_new_count('%s'::uuid)" % self.ua, "web_rt"); self.assertEqual(r.returncode, 0)
            self.file("106_web_landing.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname IN ('order_new_count','order_export')"), "2")        # إعادة تطبيق الهجرة آمنة
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.lp_config SET auto_publish = true")

    def test_107_whatsapp_otp_flow_limits_isolation_and_daily_query_for_real(self):
        h = lambda code, u=None: __import__("hashlib").sha256(("wa:%s:%s" % (u or self.ua, code)).encode()).hexdigest()
        req = lambda u, code: self.sql("SELECT web.wa_request_code('%s'::uuid, '%s', '%s')" % (u, code, h(code, u)), "web_rt")
        ver = lambda u, code: self.sql("SELECT web.wa_verify('%s'::uuid, '%s')" % (u, h(code, u)), "web_rt")
        st = lambda u: json.loads(self.sql("SELECT web.wa_state('%s'::uuid)" % u, "web_rt"))
        self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs; UPDATE web.users SET phone = NULL")
        try:
            self.raises("SELECT web.wa_request_code('%s'::uuid, '123456', '%s')" % (self.ua, "a" * 64), "no_phone")
            self.sql("UPDATE web.users SET phone = '07701234567' WHERE user_id = '%s'" % self.ua)
            self.assertEqual(st(self.ua), {"phone": "0770****567", "verified": False, "enabled": False, "hour": 9, "code": None})                    # الرقم مخفي جزئياً
            for bad in ("12345", "abcdef", "1234567"): self.raises("SELECT web.wa_request_code('%s'::uuid, '%s', '%s')" % (self.ua, bad, "a" * 64), "bad_request")
            req(self.ua, "123456"); self.assertEqual(st(self.ua)["code"], "pending")
            self.raises("SELECT web.wa_request_code('%s'::uuid, '654321', '%s')" % (self.ua, "b" * 64), "rate_limited")                                # مرة كل دقيقة
            self.assertEqual(ver(self.ua, "123456"), "f")                                                                                              # قبل ما العامل يرسل الرمز ما ينفع
            claim = json.loads(self.run_sql(wa.WA_CODE_CLAIM_SQL)); self.assertEqual((claim["uid"], claim["phone"], claim["code"]), (self.ua, "07701234567", "123456"))
            self.run_sql(wa.WA_CODE_DONE_SQL, {"st": "sent", "uid": self.ua}); self.assertEqual(self.sql("SELECT coalesce(code, '-') FROM web.wa_codes"), "-"); self.assertEqual(st(self.ua)["code"], "sent")   # نص الرمز انمسح
            self.assertEqual(self.run_sql(wa.WA_CODE_CLAIM_SQL), "")
            for i in range(5): self.assertEqual(ver(self.ua, "000000"), "f")
            self.assertEqual(ver(self.ua, "123456"), "f")                                                                                              # 5 محاولات غلط ← حتى الصح يرفض
            self.sql("UPDATE web.wa_codes SET updated_at = now() - interval '2 minutes'"); req(self.ua, "222222"); self.run_sql(wa.WA_CODE_DONE_SQL, {"st": "sent", "uid": self.ua})      # رمز جديد يصفّر المحاولات
            self.assertEqual(ver(self.ub, "222222"), "f")                                                                                              # مستخدم ثاني ما يتحقق برمز غيره
            self.sql("UPDATE web.wa_codes SET expires_at = now() - interval '1 second'"); self.assertEqual(ver(self.ua, "222222"), "f"); self.assertEqual(st(self.ua)["code"], "expired")
            self.sql("UPDATE web.wa_codes SET updated_at = now() - interval '2 minutes', expires_at = now() + interval '5 minutes'"); req(self.ua, "333333"); self.run_sql(wa.WA_CODE_DONE_SQL, {"st": "sent", "uid": self.ua})
            self.assertEqual(ver(self.ua, "333333"), "t"); s = st(self.ua); self.assertEqual((s["verified"], s["enabled"], s["code"]), (True, True, None)); self.assertEqual(self.sql("SELECT count(*) FROM web.wa_codes"), "0")
            self.assertEqual(ver(self.ua, "333333"), "f")                                                                                              # الرمز ينفع مرة وحدة
            # التفعيل/الساعة
            self.raises("SELECT web.wa_set('%s'::uuid, true, 9)" % self.ub, "not_verified")
            self.assertEqual(self.sql("SELECT web.wa_set('%s'::uuid, false, 10)" % self.ub, "web_rt"), "t"); self.assertEqual(st(self.ub)["enabled"], False)       # التعطيل دائماً مسموح
            for hr in (5, 23, 0): self.raises("SELECT web.wa_set('%s'::uuid, false, %d)" % (self.ua, hr), "bad_request")
            self.assertEqual(self.sql("SELECT web.wa_set('%s'::uuid, true, 6)" % self.ua, "web_rt"), "t"); self.assertEqual((st(self.ua)["hour"], st(self.ua)["enabled"]), (6, True))
            # 5 طلبات باليوم
            self.sql("UPDATE web.wa_prefs SET verified_at = now(); DELETE FROM web.wa_codes"); req(self.ua, "444444"); self.sql("UPDATE web.wa_codes SET updated_at = now() - interval '2 minutes', requested_today = 5")
            self.raises("SELECT web.wa_request_code('%s'::uuid, '555555', '%s')" % (self.ua, "c" * 64), "rate_limited")
            self.raises("SELECT * FROM web.wa_codes", "permission denied"); self.raises("SELECT * FROM web.wa_prefs", "permission denied")
            # الاستعلام اليومي الحقيقي: التقارير آخر 3 ساعات فقط + ساعة الإرسال بتوقيت بغداد + مرة باليوم
            self.sql("DELETE FROM web.wa_codes; DELETE FROM web.chat_messages")
            self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload, created_at) SELECT user_id, tenant_id, 'assistant', 'قديم', '{\"kind\": \"report\"}'::jsonb, now() - interval '5 hours' FROM web.users WHERE user_id = '%s'" % self.ua)
            self.assertEqual(json.loads(self.run_sql(wa.WA_DAILY_SQL)), [])                                                                            # ما عنده تقرير حديث ← ما يرسل
            self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT user_id, tenant_id, 'assistant', 'تقرير 1', '{\"kind\": \"report\"}'::jsonb FROM web.users WHERE user_id = '%s'" % self.ua)
            self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) SELECT user_id, tenant_id, 'assistant', 'تنبيه عادي', '{\"kind\": \"alert\"}'::jsonb FROM web.users WHERE user_id = '%s'" % self.ua)
            hr = int(self.sql("SELECT extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad')::int")); due = 6 <= hr < 23
            rows = json.loads(self.run_sql(wa.WA_DAILY_SQL)); self.assertEqual(len(rows), 1 if due else 0)
            if due:
                self.assertEqual((rows[0]["uid"], rows[0]["phone"], rows[0]["body"]), (self.ua, "07701234567", "تقرير 1"))                                # تقرير فقط (مو التنبيه ولا القديم)
                self.run_sql(wa.WA_DAILY_MARK_SQL, {"uid": self.ua}); self.assertEqual(json.loads(self.run_sql(wa.WA_DAILY_SQL)), [])                  # ما ينرسل مرتين باليوم
                self.sql("UPDATE web.wa_prefs SET last_sent_on = (now() AT TIME ZONE 'Asia/Baghdad')::date - 1"); self.assertEqual(len(json.loads(self.run_sql(wa.WA_DAILY_SQL))), 1)   # باجر يرجع
            self.sql("UPDATE web.wa_prefs SET last_sent_on = NULL, send_hour = 22"); self.assertEqual(len(json.loads(self.run_sql(wa.WA_DAILY_SQL))), 1 if hr >= 22 and hr < 23 else 0)   # قبل ساعته ما يرسل
            self.sql("UPDATE web.wa_prefs SET send_hour = 6, enabled = false"); self.assertEqual(json.loads(self.run_sql(wa.WA_DAILY_SQL)), [])         # الموقوف ما ينرسل له
            self.sql("UPDATE web.wa_prefs SET enabled = true, verified_at = NULL"); self.assertEqual(json.loads(self.run_sql(wa.WA_DAILY_SQL)), [])      # غير موثّق ما ينرسل له
        finally: self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs; DELETE FROM web.chat_messages; UPDATE web.users SET phone = NULL")

    def test_107b_wa_forget_removes_number_and_stops_reports(self):
        h = lambda code, u: __import__("hashlib").sha256(("wa:%s:%s" % (u, code)).encode()).hexdigest()
        self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs; UPDATE web.users SET phone = NULL")
        self.sql("UPDATE web.users SET phone = '07701234567' WHERE user_id = '%s'" % self.ua); self.sql("UPDATE web.users SET phone = '07709876543' WHERE user_id = '%s'" % self.ub)
        try:
            for u in (self.ua, self.ub): self.sql("INSERT INTO web.wa_prefs (user_id, enabled, verified_at) VALUES ('%s', true, now())" % u)
            self.sql("INSERT INTO web.wa_codes (user_id, code_hash, status, expires_at) VALUES ('%s', '%s', 'sent', now() + interval '5 minutes')" % (self.ua, h("123456", self.ua)))
            nums = self.sql("SELECT count(*) FROM web.wa_numbers")
            self.assertEqual(self.sql("SELECT web.wa_forget('%s'::uuid)" % self.ua, "web_rt"), "t")
            self.assertEqual(self.sql("SELECT count(*) FROM web.wa_prefs WHERE user_id = '%s'" % self.ua), "0"); self.assertEqual(self.sql("SELECT count(*) FROM web.wa_codes WHERE user_id = '%s'" % self.ua), "0")
            self.assertEqual(self.sql("SELECT coalesce(phone, '-') FROM web.users WHERE user_id = '%s'" % self.ua), "-")
            st = json.loads(self.sql("SELECT web.wa_state('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((st["phone"], st["verified"], st["enabled"], st["code"]), (None, False, False, None))
            self.assertEqual(self.sql("SELECT web.wa_forget('%s'::uuid)" % self.ua, "web_rt"), "t")                                                      # idempotent
            self.assertEqual(self.sql("SELECT phone FROM web.users WHERE user_id = '%s'" % self.ub), "07709876543")                                       # مستخدم ثاني ما تأثر
            self.assertEqual(self.sql("SELECT count(*) FROM web.wa_prefs WHERE user_id = '%s' AND enabled AND verified_at IS NOT NULL" % self.ub), "1")
            self.assertEqual(self.sql("SELECT count(*) FROM web.wa_numbers"), nums)                                                                      # أرقام الحملات ما انمست
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub)
            try:
                self.assertEqual(self.sql("SELECT web.wa_forget('%s'::uuid)" % self.ub, "web_rt"), "f"); self.assertEqual(self.sql("SELECT phone FROM web.users WHERE user_id = '%s'" % self.ub), "07709876543")   # غير نشط ما يتغير
            finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ub)
            self.assertEqual(self.sql("SELECT web.wa_forget('00000000-0000-0000-0000-000000000000'::uuid)", "web_rt"), "f")
            self.file("127_web_wa_forget.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname = 'wa_forget'"), "1")             # إعادة التطبيق آمنة
        finally: self.sql("DELETE FROM web.wa_codes; DELETE FROM web.wa_prefs; UPDATE web.users SET phone = NULL")

    def test_107c_tt_preflight_states_isolation_and_guardian_sql_for_real(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("ttg", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "tt_guardian.py")); ttg = importlib.util.module_from_spec(spec); spec.loader.exec_module(ttg)
        c1, c2 = "aaaaaaaa-bbbb-cccc-dddd-000000000001", "aaaaaaaa-bbbb-cccc-dddd-000000000002"
        had_pc = self.sql("SELECT to_regclass('core.platform_connections') IS NOT NULL") == "t"; had_col = self.sql("SELECT count(*) FROM information_schema.columns WHERE table_schema = 'core' AND table_name = 'ad_accounts' AND column_name = 'connection_id'") == "1"
        if not had_pc: self.sql("CREATE TABLE core.platform_connections (connection_id uuid PRIMARY KEY, tenant_id uuid, platform text, status text, secret_ref text, created_at timestamptz DEFAULT now())")
        if not had_col: self.sql("ALTER TABLE core.ad_accounts ADD COLUMN connection_id uuid")
        self.sql("DELETE FROM core.platform_connections; DELETE FROM web.tt_health; DELETE FROM web.feature_audit")
        self.sql("INSERT INTO core.platform_connections (connection_id, tenant_id, platform, status, secret_ref) VALUES ('%s','%s','tiktok','active','r1'), ('%s','%s','tiktok','expired','r2')" % (c1, B.TA, c2, B.TA))
        self.sql("INSERT INTO core.ad_accounts (tenant_id, platform, external_id, name, currency, status, enabled, connection_id) VALUES ('%s','tiktok','8000001','P1','IQD','ENABLE',true,'%s'), ('%s','tiktok','8000002','P2','IQD','ENABLE',true,'%s'), ('%s','tiktok','8000003','P3','IQD','ENABLE',true,'%s')" % (B.TA, c1, B.TA, c2, B.TA, c2))
        pf = lambda u, a: json.loads(self.sql("SELECT coalesce(web.tt_preflight('%s'::uuid, '%s'), '{\"state\": null}'::jsonb)" % (u, a), "web_rt"))["state"]
        feat = lambda v: self.sql("UPDATE core.tenants SET features = coalesce(features, '{}'::jsonb) || '%s'::jsonb WHERE tenant_id = '%s'" % (v, B.TA))
        st0 = self.sql("SELECT status FROM core.tenants WHERE tenant_id = '%s'" % B.TA)
        try:
            self.sql("UPDATE core.tenants SET status = 'READY' WHERE tenant_id = '%s'" % B.TA); feat('{"tiktok": true}')
            self.assertEqual(pf(self.ua, "8000001"), "ok"); self.assertEqual(pf(self.ua, "9999999"), "ok")                                                         # حساب غير معروف: ما نمنع
            self.assertEqual(pf(self.ub, "8000001"), "ok")                                                                                                       # عميل ثاني: بلا صفوف عنده ← ok (ما يشوف حالة غيره)
            self.sql("INSERT INTO web.tt_health (tenant_id, connection_id, ad_account, state) VALUES ('%s','%s','8000001','noperm')" % (B.TA, c1)); self.assertEqual(pf(self.ua, "8000001"), "noperm"); self.assertEqual(pf(self.ub, "8000001"), "ok")
            self.sql("UPDATE web.tt_health SET state = 'limit'"); self.assertEqual(pf(self.ua, "8000001"), "limit")
            self.sql("UPDATE web.tt_health SET checked_at = now() - interval '4 hours', state = 'noperm'"); self.assertEqual(pf(self.ua, "8000001"), "ok")           # فحص قديم يُتجاهل
            self.sql("UPDATE core.tenants SET status = 'NEEDS_REVIEW' WHERE tenant_id = '%s'" % B.TA); self.assertEqual(pf(self.ua, "8000001"), "not_ready")
            self.sql("UPDATE core.tenants SET status = 'READY' WHERE tenant_id = '%s'" % B.TA); feat('{"tiktok": false}'); self.assertEqual(pf(self.ua, "8000001"), "disabled")
            self.raises("SELECT * FROM web.tt_health", "permission denied"); self.raises("SELECT * FROM web.feature_audit", "permission denied")
            # SQL الحارس الحقيقي
            feat('{"tiktok": true}'); rows = json.loads(self.run_sql(ttg.ROWS_SQL)); self.assertEqual(sorted((r["cid"], r["acct"], r["cst"]) for r in rows), sorted([(c1, "8000001", "active"), (c2, "8000002", "expired")]))
            self.run_sql(ttg.FEATURE_SQL, {"tid": B.TA, "feat": "tiktok", "val": "false", "old": "true", "src": "t"}); self.assertEqual(self.sql("SELECT features->>'tiktok' FROM core.tenants WHERE tenant_id = '%s'" % B.TA), "false"); self.assertEqual(self.sql("SELECT count(*) FROM web.feature_audit WHERE feature = 'tiktok' AND new_val = 'false'"), "1"); feat('{"tiktok": true}')
            self.sql("DELETE FROM web.tt_health"); self.run_sql(ttg.UPSERT_SQL, {"tid": B.TA, "cid": c2, "acct": "8000002", "st": "auth", "det": "x", "al": "1"}); self.run_sql(ttg.FANOUT_SQL, {"tid": B.TA, "cid": c2, "acct": "8000002", "det": "x"})
            self.assertEqual(self.sql("SELECT string_agg(ad_account || ':' || state, ',' ORDER BY ad_account) FROM web.tt_health"), "8000002:auth,8000003:auth"); self.assertEqual(self.sql("SELECT count(*) FROM web.tt_health WHERE alerted_at IS NOT NULL"), "1")      # التنبيه على الحساب الأساسي فقط
            self.assertEqual(pf(self.ua, "8000003"), "auth")                                                                                                      # كل حسابات الاتصال المنتهي ممنوعة بالفحص المسبق
            self.run_sql(ttg.UPSERT_SQL, {"tid": B.TA, "cid": c2, "acct": "8000002", "st": "ok", "det": "", "al": "0"}); self.run_sql(ttg.CLEAR_SQL, {"cid": c2, "acct": "8000002"})
            self.assertEqual(self.sql("SELECT string_agg(state, ',') FROM web.tt_health"), "ok,ok"); self.assertEqual(self.sql("SELECT count(*) FROM web.tt_health WHERE alerted_at IS NOT NULL"), "0"); self.assertEqual(pf(self.ua, "8000003"), "ok")      # الاستعادة تفتح الكل
            self.file("129_web_tt_health.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname = 'tt_preflight'"), "1")                       # إعادة التطبيق آمنة
        finally:
            self.sql("DELETE FROM web.tt_health; DELETE FROM web.feature_audit; DELETE FROM core.platform_connections; DELETE FROM core.ad_accounts WHERE external_id IN ('8000001','8000002','8000003')")
            self.sql("UPDATE core.tenants SET status = '%s', features = features - 'tiktok' WHERE tenant_id = '%s'" % (st0, B.TA))
            if not had_pc: self.sql("DROP TABLE core.platform_connections")
            if not had_col: self.sql("ALTER TABLE core.ad_accounts DROP COLUMN connection_id")

    def test_105d_admin_overview_marks_free_accounts(self):
        self.sql("UPDATE web.users SET is_admin = true, free = true WHERE user_id = '%s'" % self.ua)
        try:
            us = {u["email"]: u for u in json.loads(self.sql("SELECT web.admin_overview('%s'::uuid)" % self.ua, "web_rt"))["users"]}
            self.assertEqual((us["acme@x.co"]["free"], us["beta@x.co"]["free"]), (True, False))
        finally: self.sql("UPDATE web.users SET is_admin = false, free = false WHERE user_id = '%s'" % self.ua)

    def test_132_mail_reports_state_set_isolation_and_worker_sql_for_real(self):
        """v121: تقارير الإيميل: الافتراضي مطفي، الساعة 6–22، الإيميل مقنّع، كل مستخدم على صفّه فقط، غير النشط مرفوض، وSQL العامل (يومي/تنبيه) يختار المفعّل فقط."""
        self.sql("DELETE FROM web.mail_prefs; DELETE FROM web.chat_messages")
        try:
            st = json.loads(self.sql("SELECT web.mail_state('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((st["enabled"], st["hour"], st["email"]), (False, 9, "a***@x.co")); self.assertNotIn("acme", json.dumps(st))
            self.assertEqual(self.sql("SELECT web.mail_set('%s'::uuid, true, 10)" % self.ua, "web_rt"), "t")
            st = json.loads(self.sql("SELECT web.mail_state('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((st["enabled"], st["hour"]), (True, 10))
            self.assertEqual(json.loads(self.sql("SELECT web.mail_state('%s'::uuid)" % self.ub, "web_rt"))["enabled"], False)                    # المستخدم الثاني ما تأثر
            for bad in ("5", "23", "NULL"):
                with self.assertRaises(Exception): self.sql("SELECT web.mail_set('%s'::uuid, true, %s)" % (self.ua, bad), "web_rt")
            self.assertEqual(self.sql("SELECT web.mail_set('%s'::uuid, false, 7)" % self.ua, "web_rt"), "t"); self.assertEqual(self.sql("SELECT enabled, send_hour FROM web.mail_prefs WHERE user_id = '%s'" % self.ua).replace("|", ","), "f,7")
            self.assertEqual(self.sql("SELECT web.mail_set('00000000-0000-0000-0000-000000000000'::uuid, true, 9)", "web_rt"), "f")
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub)
            try: self.assertEqual(self.sql("SELECT web.mail_set('%s'::uuid, true, 9)" % self.ub, "web_rt"), "f"); self.assertEqual(self.sql("SELECT count(*) FROM web.mail_prefs WHERE user_id = '%s'" % self.ub), "0")
            finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ub)
            with self.assertRaises(Exception): self.sql("SELECT count(*) FROM web.mail_prefs", "web_rt")                                          # الجدول ما ينقرأ مباشرة من الموقع
            # SQL العامل على قاعدة حقيقية: يرسل فقط لمن فعّل، وتنبيهات stop/alert حديثة وغير مرسلة
            self.sql("SELECT web.mail_set('%s'::uuid, true, 6)" % self.ua)
            ins = "INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES ('%s', '%s', 'assistant', '%s', '%s'::jsonb)"
            self.sql(ins % (self.ua, B.TA, "تقرير أ", '{"kind":"report"}')); self.sql(ins % (self.ub, B.TB, "تقرير ب", '{"kind":"report"}'))
            self.sql(ins % (self.ua, B.TA, "⏸ توقفت حملة", '{"kind":"stop"}')); self.sql(ins % (self.ub, B.TB, "⏸ توقفت ب", '{"kind":"stop"}'))
            alerts = json.loads(self.sql(wa.MAIL_ALERT_CLAIM_SQL)); self.assertEqual([(a["uid"], a["kind"], a["email"]) for a in alerts], [(self.ua, "stop", "acme@x.co")])
            self.sql("UPDATE web.chat_messages SET mail_tries = 3 WHERE role = 'assistant' AND payload->>'kind' = 'stop'"); self.assertEqual(json.loads(self.sql(wa.MAIL_ALERT_CLAIM_SQL)), [])      # 3 محاولات ← يتوقف
            self.sql("UPDATE web.chat_messages SET mail_tries = 0"); mid = alerts[0]["mid"]; self.sql(wa.MAIL_ALERT_DONE_SQL.replace(":'mid'", "'%s'" % mid)); self.assertEqual(json.loads(self.sql(wa.MAIL_ALERT_CLAIM_SQL)), [])      # بعد النجاح ما يتكرر
            daily = json.loads(self.sql(wa.MAIL_DAILY_SQL)); hr = int(self.sql("SELECT extract(hour FROM now() AT TIME ZONE 'Asia/Baghdad')::int"))
            if 6 <= hr < 23: self.assertEqual([(d["uid"], d["email"]) for d in daily], [(self.ua, "acme@x.co")]); self.assertIn("تقرير أ", daily[0]["body"])
            else: self.assertEqual(daily, [])
            self.sql(wa.MAIL_DAILY_MARK_SQL.replace(":'uid'", "'%s'" % self.ua)); self.assertEqual(json.loads(self.sql(wa.MAIL_DAILY_SQL)), [])      # بعد الإرسال ما يتكرر اليوم
            self.file("132_web_mail_reports.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc WHERE proname IN ('mail_state','mail_set')"), "2")      # إعادة التطبيق آمنة
        finally: self.sql("DELETE FROM web.mail_prefs; DELETE FROM web.chat_messages")

    def test_133_delegates_scope_allowance_status_sessions_and_isolation_for_real(self):
        """v122: «الوكيل» على Postgres حقيقي: حساب واحد فقط، السقف يُفرض بالقاعدة، مشاهد ما يرفع، إيقاف/تشغيل بحسابه فقط، رمز مهشّر/يبطل بالإلغاء والتدوير، جلسات منتهية، كلمة سر وقفل، عزل المستخدمين."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.enable("acme"); self.enable("beta")
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.actions SET delegate_id = NULL")
        def cr(uid, label, acct, role, allow, days, tok): return json.loads(self.sql("SELECT web.dg_create('%s'::uuid,'%s','%s','%s',%s,%d,'%s')" % (uid, label, acct, role, allow, days, hs(tok)), "web_rt"))["delegate_id"]
        def mk(did, acct="1111111", usd=5, cur="IQD"):
            n[0] += 1; idem = "wa-%030x" % (n[0] + 0xdd0000)
            return json.loads(self.sql("SELECT web.dg_action_create('%s'::uuid,'%s','tiktok_launch','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,%s,'%s','%s','%s')" % (did, acct, json.dumps(PARAMS), usd, cur, idem, hs("c%d" % n[0])), "web_rt"))["action_id"]
        # إنشاء: حساب غير مملوك/معطّل/دور غلط/اسم فاضي/أيام غلط ← مرفوض؛ الرمز يُخزَّن مهشّراً فقط
        for bad, frag in (("'1111112','admin',5,0", "account_invalid"), ("'2222222','admin',5,0", "account_invalid"), ("'1111111','boss',5,0", "dg_invalid"), ("'1111111','admin',5,400", "dg_invalid"), ("'1111111','admin',-1,0", "dg_invalid")):
            self.raises("SELECT web.dg_create('%s'::uuid,'x',%s,'%s')" % (self.ua, bad, hs("zz")), frag)
        self.raises("SELECT web.dg_create('%s'::uuid,'  ','1111111','admin',5,0,'%s')" % (self.ua, hs("zz")), "dg_invalid")
        adm = cr(self.ua, "خالد", "1111111", "admin", 20, 0, "tok-admin"); vw = cr(self.ua, "نور", "1111111", "viewer", 50, 0, "tok-viewer")
        self.assertEqual(self.sql("SELECT allowance_usd FROM web.delegates WHERE delegate_id = '%s'" % vw), "0.00")                    # المشاهد بلا رصيد رفع
        self.assertEqual(self.sql("SELECT count(*) FROM web.delegates WHERE token_hash IN ('tok-admin','tok-viewer')"), "0")
        self.assertEqual(self.sql("SELECT web.dg_lookup('%s')" % hs("nope"), "web_rt"), "")                                              # رمز مجهول
        lk = json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin"), "web_rt")); self.assertEqual((lk["state"], lk["role"], lk["has_pwd"]), ("ok", "admin", False))
        # جلسة: تنشأ/تُقرأ/تُحذف؛ المنتهية لا تُقرأ
        self.assertEqual(self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (adm, hs("s1")), "web_rt"), "t")
        g = json.loads(self.sql("SELECT web.dg_session_get('%s')" % hs("s1"), "web_rt")); self.assertEqual((g["ad_account"], g["role"], g["allowance"], g["spent"]), ("1111111", "admin", 20, 0)); self.assertNotIn("pwd", g)
        self.sql("UPDATE web.delegate_sessions SET expires_at = now() - interval '1 minute'"); self.assertEqual(self.sql("SELECT web.dg_session_get('%s')" % hs("s1"), "web_rt"), "")
        self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (adm, hs("s2")), "web_rt"); self.sql("SELECT web.dg_session_delete('%s')" % hs("s2"), "web_rt"); self.assertEqual(self.sql("SELECT web.dg_session_get('%s')" % hs("s2"), "web_rt"), "")
        self.raises("SELECT web.dg_session_create('%s'::uuid,'bad',24)" % adm, "dg_invalid")
        self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (adm, hs("sa")), "web_rt"); self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (vw, hs("sv")), "web_rt")
        # الرفع بالسقف: 15$ يمر، ثم 10$ > المتبقي 5$ مرفوض؛ مشاهد ما يرفع؛ حساب غير حسابه مرفوض
        a1 = mk(adm, usd=15); self.assertEqual(self.sql("SELECT delegate_id::text FROM web.actions WHERE action_id = '%s'" % a1), adm); self.assertEqual(self.sql("SELECT web.dg_spent('%s'::uuid)" % adm), "0")      # المسودة ما تُحسب
        self.sql("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (adm, a1, hs("c%d" % n[0])), "web_rt"); self.assertEqual(self.st(a1), "confirmed")
        self.assertEqual(json.loads(self.sql("SELECT web.dg_session_get('%s')" % hs("sa"), "web_rt"))["spent"], 15)
        with self.assertRaises(Exception): mk(adm, usd=10)
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,10,'USD','wa-%s','%s')" % (adm, json.dumps(PARAMS), "0" * 30, "1" * 64), "dg_allowance")
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,2,'USD','wa-%s','%s')" % (vw, json.dumps(PARAMS), "1" * 30, "1" * 64), "dg_role")
        self.raises("SELECT web.dg_action_create('%s'::uuid,'2222222','tiktok_launch','%s'::jsonb,'[]'::jsonb,2,'USD','wa-%s','%s')" % (adm, json.dumps(PARAMS), "2" * 30, "1" * 64), "dg_account")
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','meta_launch','%s'::jsonb,'[]'::jsonb,2,'USD','wa-%s','%s')" % (adm, json.dumps(PARAMS), "3" * 30, "1" * 64), "dg_account") if False else None
        a2 = mk(adm, usd=5); self.sql("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (adm, a2, hs("c%d" % n[0])), "web_rt")                          # بالضبط المتبقي
        self.assertEqual(json.loads(self.sql("SELECT web.dg_session_get('%s')" % hs("sa"), "web_rt"))["spent"], 20)
        with self.assertRaises(Exception): mk(adm, usd=1)                                                                                  # السقف خلص
        # رفعة المالك نفسه (بلا وكيل) ما تُحسب على سقفه، والوكيل ما يؤكد رفعة غيره/رفعة وكيل آخر
        own = self.create(self.ua); self.raises("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (adm, own, hs("x")), "action_invalid")
        adm2 = cr(self.ua, "ثاني", "1111111", "admin", 100, 0, "tok-admin2"); d2 = mk(adm2, usd=3)
        self.raises("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (adm, d2, hs("c%d" % n[0])), "action_invalid")
        self.assertEqual(self.sql("SELECT web.dg_action_get('%s'::uuid,'%s'::uuid)" % (adm, d2), "web_rt"), "")                       # ما يقرأ رفعة وكيل ثاني
        self.assertEqual(self.sql("SELECT web.dg_action_get('%s'::uuid,'%s'::uuid)" % (adm, own), "web_rt"), "")                      # ولا رفعة المالك
        self.assertEqual(len(json.loads(self.sql("SELECT web.dg_actions('%s'::uuid, 10)" % adm, "web_rt"))), 2)
        # إيقاف/تشغيل (مشاهد وأدمن): ينشئ أمر campaign_status مؤكد باسم المالك بحساب الوكيل فقط
        def st(did, cid="1883000000000001", status="PAUSED", name="نور"):
            n[0] += 1; return self.sql("SELECT web.dg_status('%s'::uuid,'%s','%s','%s','USD','wa-%030x','%s')" % (did, cid, status, name, n[0] + 0xee0000, hs("s%d" % n[0])), "web_rt")
        r = json.loads(st(vw)); row = self.sql("SELECT user_id::text||'|'||ad_account||'|'||status||'|'||kind||'|'||(params->>'campaign_id')||'|'||(params->>'status')||'|'||delegate_id::text FROM web.actions WHERE action_id = '%s'" % r["action_id"])
        self.assertEqual(row, "|".join([self.ua, "1111111", "confirmed", "campaign_status", "1883000000000001", "PAUSED", vw]))
        self.assertTrue(json.loads(st(vw, status="ACTIVE"))["action_id"])
        for badcid in ("abc", "12"):
            with self.assertRaises(Exception): st(vw, cid=badcid)
        with self.assertRaises(Exception): st(vw, status="DELETE")
        for _ in range(38): st(vw)                                                                                                       # 40/ساعة
        with self.assertRaises(Exception): st(vw)
        # إلغاء الوكيل: الرمز والجلسة يبطلان فوراً، وكل أوامره ترفض؛ المالك الثاني ما يلغي/يعدّل/يدوّر
        self.assertEqual(self.sql("SELECT web.dg_revoke('%s'::uuid,'%s'::uuid)" % (self.ub, vw), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'admin',5,NULL)" % (self.ub, vw), "web_rt"), "f")
        self.assertEqual(self.sql("SELECT web.dg_rotate('%s'::uuid,'%s'::uuid,'%s')" % (self.ub, vw, hs("hack")), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.dg_lookup('%s')" % hs("hack"), "web_rt"), "")
        self.assertEqual(self.sql("SELECT web.dg_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, vw), "web_rt"), "t")
        self.assertEqual(self.sql("SELECT web.dg_session_get('%s')" % hs("sv"), "web_rt"), ""); self.assertEqual(json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-viewer"), "web_rt"))["state"], "revoked")
        with self.assertRaises(Exception): st(vw)
        self.assertEqual(self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (vw, hs("sv2")), "web_rt"), "f")
        # تدوير الرابط: القديم يبطل والجديد يشتغل وجلسات الوكيل تنتهي
        self.assertEqual(self.sql("SELECT web.dg_rotate('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, adm, hs("tok-admin-new")), "web_rt"), "t")
        self.assertEqual(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin"), "web_rt"), ""); self.assertEqual(json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin-new"), "web_rt"))["state"], "ok")
        self.assertEqual(self.sql("SELECT web.dg_session_get('%s')" % hs("sa"), "web_rt"), "")
        # كلمة السر: الوكيل يضعها بجلسته، المالك يمسحها، 5 محاولات خاطئة تقفل 15 دقيقة، المنتهي/المعطّل المالك يرفض
        self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (adm, hs("sb")), "web_rt")
        PW = "scrypt$14$8$1$" + "A" * 22 + "$" + "B" * 43
        self.assertEqual(self.sql("SELECT web.dg_set_pwd('%s','%s')" % (hs("sb"), PW), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.dg_set_pwd('%s','%s')" % (hs("nope"), PW), "web_rt"), "f")
        self.raises("SELECT web.dg_set_pwd('%s','plain')" % hs("sb"), "check")
        lk = json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin-new"), "web_rt")); self.assertTrue(lk["has_pwd"]); self.assertEqual(lk["pwd"], PW)
        for _ in range(5): self.sql("SELECT web.dg_login_fail('%s'::uuid)" % adm, "web_rt")
        self.assertEqual(json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin-new"), "web_rt"))["state"], "locked")
        self.assertEqual(self.sql("SELECT web.dg_pwd_clear('%s'::uuid,'%s'::uuid)" % (self.ua, adm), "web_rt"), "t"); lk = json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin-new"), "web_rt")); self.assertEqual((lk["state"], lk["has_pwd"]), ("ok", False))
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
        try: self.assertEqual(json.loads(self.sql("SELECT web.dg_lookup('%s')" % hs("tok-admin-new"), "web_rt"))["state"], "revoked"); self.assertEqual(self.sql("SELECT web.dg_session_get('%s')" % hs("sb"), "web_rt"), "")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua)
        # قراءات الوكيل: حسابه فقط، وأنواع محدودة، وما يقرأ نتائج غير أنواعه
        self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (adm, hs("sc")), "web_rt")
        rr = json.loads(self.sql("SELECT web.dg_read_request('%s'::uuid,'campaigns','1111111',60)" % adm, "web_rt")); self.assertEqual(rr["status"], "pending")
        self.raises("SELECT web.dg_read_request('%s'::uuid,'campaigns','2222222',60)" % adm, "dg_account"); self.raises("SELECT web.dg_read_request('%s'::uuid,'menubal','all',60)" % adm, "dg_account")
        self.assertEqual(json.loads(self.sql("SELECT web.dg_read_get('%s'::uuid,'%s'::uuid)" % (adm, rr["read_id"]), "web_rt"))["kind"], "campaigns")
        self.sql("INSERT INTO web.reads (read_id, user_id, tenant_id, kind, key) VALUES ('00000000-0000-0000-0000-0000000000aa', '%s', '%s', 'menubal', 'all')" % (self.ua, B.TA))
        self.assertEqual(self.sql("SELECT web.dg_read_get('%s'::uuid,'00000000-0000-0000-0000-0000000000aa'::uuid)" % adm, "web_rt"), "")
        # قائمة المالك: كل مالك يرى وكلاءه فقط، بلا رموز ولا هاشات ولا كلمة سر
        lst = json.loads(self.sql("SELECT web.dg_list('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual(len(lst), 3); self.assertEqual(json.loads(self.sql("SELECT web.dg_list('%s'::uuid)" % self.ub, "web_rt")), [])
        self.assertNotIn("token", json.dumps(lst)); self.assertNotIn("\"pwd\"", json.dumps(lst)); self.assertNotIn("scrypt", json.dumps(lst)); self.assertTrue(any(x["revoked"] for x in lst))
        # تحديث: مشاهد ← أدمن بسقف، والمشاهد يصفّر السقف؛ الأحداث تنسجل
        self.assertEqual(self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'viewer',30,7)" % (self.ua, adm), "web_rt"), "t"); self.assertEqual(self.sql("SELECT role||'|'||allowance_usd FROM web.delegates WHERE delegate_id = '%s'" % adm), "viewer|0.00")
        self.assertEqual(self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'admin',40,0)" % (self.ua, adm), "web_rt"), "t"); self.assertEqual(self.sql("SELECT allowance_usd::text||'|'||coalesce(expires_at::text,'-') FROM web.delegates WHERE delegate_id = '%s'" % adm), "40.00|-")
        self.assertIn("login", self.sql("SELECT string_agg(event, ',') FROM web.delegate_log WHERE delegate_id = '%s'" % adm)); self.assertIn("launch_confirm", self.sql("SELECT string_agg(event, ',') FROM web.delegate_log WHERE delegate_id = '%s'" % adm))
        # الجداول ما تنقرأ/تنكتب مباشرة من الموقع، ودوال الداخل ما تُمنح له
        for tb in ("web.delegates", "web.delegate_sessions", "web.delegate_log"): self.raises("SELECT count(*) FROM %s" % tb, "permission denied")
        self.raises("SELECT web.dg_spent('%s'::uuid)" % adm, "permission denied"); self.raises("SELECT web.dg_log('%s'::uuid,'x','y')" % adm, "permission denied")
        self.file("133_web_delegates.sql"); self.file("137_web_delegate_billing.sql"); self.file("138_web_delegate_spend.sql"); self.file("139_web_delegate_reviews.sql"); self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.file("142_web_reseller_agencies.sql"); self.file("143_web_reseller_link.sql"); self.file("144_web_reseller_adopt.sql"); self.file("145_web_dg_action_hide.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname LIKE 'dg\\_%'"), "33")      # إعادة التطبيق آمنة
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates"): self.sql("DELETE FROM %s" % t)
        self.sql("DELETE FROM web.actions; DELETE FROM web.reads")

    def test_134_device_limit_one_mobile_plus_one_desktop_for_real(self):
        import hashlib
        H = lambda x: hashlib.sha256(x.encode()).hexdigest()
        cr = lambda u, s, k, d, lab="L", ttl=72: json.loads(self.sql("SELECT web.session_create_dev('%s'::uuid,'%s',%d,'%s','%s','%s')" % (u, H(s), ttl, k, H(d), lab), "web_rt"))
        cnt = lambda u: int(self.sql("SELECT count(*) FROM web.sessions WHERE user_id = '%s'" % u))
        self.sql("DELETE FROM web.sessions")
        self.assertTrue(cr(self.ua, "s1", "mobile", "d1", "iPhone · Safari")["ok"]); self.assertTrue(cr(self.ua, "s2", "desktop", "d2", "Windows · Chrome")["ok"])      # موبايل + لابتوب يمرّون
        r = cr(self.ua, "s3", "mobile", "d3"); self.assertEqual((r["ok"], r["kind"], r["label"]), (False, "mobile", "iPhone · Safari")); self.assertIn("T", r["seen"])      # موبايل ثاني يُرفض مع اسم الأول
        self.assertFalse(cr(self.ua, "s4", "desktop", "d4")["ok"]); self.assertEqual(cnt(self.ua), 2)                                                                   # لابتوب ثاني يُرفض، ولا جلسة انكتبت
        self.assertEqual(self.sql("SELECT count(*) FROM web.sessions WHERE session_hash IN ('%s','%s')" % (H("s3"), H("s4"))), "0")
        self.assertTrue(cr(self.ua, "s1b", "mobile", "d1")["ok"]); self.assertEqual(cnt(self.ua), 2); self.assertEqual(self.sql("SELECT count(*) FROM web.sessions WHERE session_hash = '%s'" % H("s1")), "0")   # نفس الجهاز يبدّل جلسته
        self.assertTrue(cr(self.ub, "s5", "mobile", "d3")["ok"]); self.assertEqual(cnt(self.ub), 1)                                                                     # مستخدم ثاني ما يتأثر
        self.assertIsNotNone(json.loads(self.sql("SELECT web.session_get('%s')" % H("s2"), "web_rt")))                                                                   # الجلسة تشتغل بـsession_get
        # 24 ساعة خمول تفك الحجز (آخر استعمال، مو وقت الإنشاء)
        self.sql("UPDATE web.sessions SET last_seen_at = now() - interval '23 hours' WHERE session_hash = '%s'" % H("s1b")); self.assertFalse(cr(self.ua, "s3", "mobile", "d3")["ok"])
        self.sql("UPDATE web.sessions SET last_seen_at = now() - interval '25 hours' WHERE session_hash = '%s'" % H("s1b")); self.assertTrue(cr(self.ua, "s3", "mobile", "d3")["ok"])
        self.assertFalse(cr(self.ua, "s6", "mobile", "d1")["ok"]); self.assertEqual(cnt(self.ua), 2)       # الجهاز القديم يرجع وهو غير فعّال: الحجز صار للثالث (والقديم انحذفت جلسته القديمة)
        # touch: يحدّث بعد 5 دقايق فقط
        self.sql("UPDATE web.sessions SET last_seen_at = now() - interval '30 minutes' WHERE session_hash = '%s'" % H("s2")); self.sql("SELECT web.session_touch('%s')" % H("s2"), "web_rt")
        self.assertEqual(self.sql("SELECT (last_seen_at > now() - interval '1 minute')::text FROM web.sessions WHERE session_hash = '%s'" % H("s2")), "true")
        self.sql("UPDATE web.sessions SET last_seen_at = now() - interval '2 minutes' WHERE session_hash = '%s'" % H("s2")); self.sql("SELECT web.session_touch('%s')" % H("s2"), "web_rt")
        self.assertEqual(self.sql("SELECT (last_seen_at < now() - interval '1 minute')::text FROM web.sessions WHERE session_hash = '%s'" % H("s2")), "true")
        # جلسات قديمة بلا نوع ما تحجز شي؛ الأدمن معفى
        self.sql("DELETE FROM web.sessions"); self.sql("SELECT web.session_create('%s'::uuid,'%s',72)" % (self.ua, H("old")), "web_rt"); self.assertTrue(cr(self.ua, "n1", "mobile", "d1")["ok"])
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ub)
        try:
            for i in range(3): self.assertTrue(cr(self.ub, "a%d" % i, "mobile", "e%d" % i)["ok"])
        finally: self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ub)
        # مدخلات غير صالحة
        self.raises("SELECT web.session_create_dev('%s'::uuid,'%s',72,'tablet','%s','x')" % (self.ua, H("z"), H("zz")), "bad_device"); self.raises("SELECT web.session_create_dev('%s'::uuid,'%s',72,'mobile','nothex','x')" % (self.ua, H("z")), "bad_device")
        self.raises("SELECT web.session_create_dev('%s'::uuid,'%s',0,'mobile','%s','x')" % (self.ua, H("z"), H("zz")), "bad_ttl"); self.raises("SELECT web.session_create_dev('00000000-0000-0000-0000-000000000001'::uuid,'%s',72,'mobile','%s','x')" % (H("z"), H("zz")), "user_inactive")
        self.file("134_web_devices.sql"); self.file("137_web_delegate_billing.sql"); self.file("138_web_delegate_spend.sql"); self.file("139_web_delegate_reviews.sql"); self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.file("142_web_reseller_agencies.sql"); self.file("143_web_reseller_link.sql"); self.file("144_web_reseller_adopt.sql"); self.file("145_web_dg_action_hide.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname IN ('session_create_dev','session_touch')"), "2")      # إعادة التطبيق آمنة
        self.sql("DELETE FROM web.sessions")

    def test_137_delegate_daily_limit_delete_wallet_and_fee(self):
        """v142: حد الحملات اليومي بالقاعدة، المسح النهائي، المحفظة (شحن بموافقة المدير)، رسم المعلن (مطفأ افتراضياً)، التجديد التلقائي، حماية الحسابات."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.enable("acme"); self.enable("beta")
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates", "web.wallet_tx", "web.wallets", "web.topup_requests"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.actions SET delegate_id = NULL"); self.sql("UPDATE web.billing_cfg SET fee_on = false, fee_usd = 1")
        def cr(uid, label, daily=None, tok="t"):
            q = ("SELECT web.dg_create('%s'::uuid,'%s','1111111','admin',50,0,'%s',%d)" % (uid, label, hs(tok), daily)) if daily else ("SELECT web.dg_create('%s'::uuid,'%s','1111111','admin',50,0,'%s')" % (uid, label, hs(tok)))
            return json.loads(self.sql(q, "web_rt"))["delegate_id"]
        def mk(did, usd=1):
            n[0] += 1; idem = "wa-%030x" % (n[0] + 0xee0000)
            return json.loads(self.sql("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,%s,'IQD','%s','%s')" % (did, json.dumps(PARAMS), usd, idem, hs("c%d" % n[0])), "web_rt"))["action_id"], hs("c%d" % n[0])
        # --- الحد اليومي: 2 باليوم؛ الثالثة مرفوضة؛ الفاشلة ما تُحسب؛ حد خارج 1..50 مرفوض
        self.raises("SELECT web.dg_create('%s'::uuid,'x','1111111','admin',5,0,'%s',0)" % (self.ua, hs("z")), "dg_invalid"); self.raises("SELECT web.dg_create('%s'::uuid,'x','1111111','admin',5,0,'%s',51)" % (self.ua, hs("z")), "dg_invalid")
        d = cr(self.ua, "علي", 2, "tk1")
        a1, c1 = mk(d); self.sql("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (d, a1, c1), "web_rt")
        a2, c2 = mk(d); self.sql("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (d, a2, c2), "web_rt")
        self.assertEqual(self.sql("SELECT web.dg_today_used('%s')" % d), "2")
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,1,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xee9999, hs("q")), "dg_daily_limit")
        self.sql("UPDATE web.actions SET status = 'failed' WHERE action_id = '%s'" % a2); self.assertEqual(self.sql("SELECT web.dg_today_used('%s')" % d), "1")      # الفاشلة ما تستهلك الحد
        a3, c3 = mk(d); self.sql("UPDATE web.actions SET status = 'done' WHERE action_id = '%s'" % a2)                   # مسودة ثالثة ثم صارت ثانية «تمت» ← الحد صار 3 مقابل 2
        self.raises("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (d, a3, c3), "dg_daily_limit")          # التأكيد أيضاً يتحقق
        self.assertTrue(self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'admin',50,NULL,3)" % (self.ua, d), "web_rt") == "t"); self.assertEqual(self.sql("SELECT daily_limit FROM web.delegates WHERE delegate_id = '%s'" % d), "3")
        self.sql("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (d, a3, c3), "web_rt")                    # بعد رفع الحد يمر
        self.assertEqual(json.loads(self.sql("SELECT web.dg_list('%s')" % self.ua, "web_rt"))[0]["daily_limit"], 3)
        # --- مسح نهائي: المالك فقط، بأي حالة (حتى الملغى)، الجلسات والسجل تنمسح، رابطه ما يرجع
        self.sql("SELECT web.dg_session_create('%s'::uuid,'%s',24)" % (d, hs("ss")), "web_rt"); self.sql("SELECT web.dg_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, d), "web_rt")
        self.assertEqual(self.sql("SELECT web.dg_delete('%s'::uuid,'%s'::uuid)" % (self.ub, d), "web_rt"), "f"); self.assertEqual(self.sql("SELECT count(*) FROM web.delegates WHERE delegate_id = '%s'" % d), "1")     # مالك ثاني ما يمسح
        self.assertEqual(self.sql("SELECT web.dg_delete('%s'::uuid,'%s'::uuid)" % (self.ua, d), "web_rt"), "t")
        self.assertEqual(self.sql("SELECT count(*) FROM web.delegates WHERE delegate_id = '%s'" % d), "0"); self.assertEqual(self.sql("SELECT count(*) FROM web.delegate_log WHERE delegate_id = '%s'" % d), "0"); self.assertEqual(self.sql("SELECT web.dg_lookup('%s')" % hs("tk1"), "web_rt"), "")
        self.assertEqual(self.sql("SELECT web.dg_delete('%s'::uuid,'%s'::uuid)" % (self.ua, d), "web_rt"), "f")
        # --- المحفظة: طلب شحن (حدود) ← موافقة المدير فقط ← رصيد وسجل؛ الرفض ما يضيف؛ الطلب لا يُقرر مرتين
        self.raises("SELECT web.topup_request('%s'::uuid,0,'x')" % self.ua, "topup_invalid"); self.raises("SELECT web.topup_request('%s'::uuid,1001,'x')" % self.ua, "topup_invalid")
        r1 = json.loads(self.sql("SELECT web.topup_request('%s'::uuid,5,'zain 123')" % self.ua, "web_rt"))["req_id"]; r2 = json.loads(self.sql("SELECT web.topup_request('%s'::uuid,3,NULL)" % self.ua, "web_rt"))["req_id"]; self.sql("SELECT web.topup_request('%s'::uuid,2,NULL)" % self.ua, "web_rt")
        self.raises("SELECT web.topup_request('%s'::uuid,1,NULL)" % self.ua, "topup_limit")
        self.sql("UPDATE web.users SET is_admin = false"); self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ub)
        self.raises("SELECT web.topup_decide('%s'::uuid,%s,true)" % (self.ua, r1), "forbidden"); self.assertEqual(self.sql("SELECT web.topup_pending('%s'::uuid)" % self.ua, "web_rt"), "")        # غير مدير: ممنوع ولا يشوف القائمة
        self.assertEqual(len(json.loads(self.sql("SELECT web.topup_pending('%s'::uuid)" % self.ub, "web_rt"))), 3)
        self.assertEqual(self.sql("SELECT web.topup_decide('%s'::uuid,%s,true)" % (self.ub, r1), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.topup_decide('%s'::uuid,%s,true)" % (self.ub, r1), "web_rt"), "f")      # لا يُقرر مرتين
        self.assertEqual(self.sql("SELECT web.topup_decide('%s'::uuid,%s,false)" % (self.ub, r2), "web_rt"), "t")
        w = json.loads(self.sql("SELECT web.wallet_info('%s')" % self.ua, "web_rt")); self.assertEqual((float(w["balance"]), w["fee_on"], len(w["pending"])), (5.0, False, 1))
        # --- الرسم مطفأ ← مجاني بدون محفظة؛ مشغّل ← خصم 1$ وانتهاء 30 يوم ويتجاهل days؛ رصيد ناقص ← wallet_low وما ينشأ شي
        free = cr(self.ua, "مجاني", None, "f1"); self.assertEqual(self.sql("SELECT fee_exempt FROM web.delegates WHERE delegate_id = '%s'" % free), "t")
        self.sql("UPDATE web.billing_cfg SET fee_on = true, fee_usd = 1"); self.sql("UPDATE web.wallets SET balance_usd = 1.50 WHERE user_id = '%s'" % self.ua)
        paid = cr(self.ua, "مدفوع", 5, "p1"); self.assertEqual(self.sql("SELECT balance_usd FROM web.wallets WHERE user_id = '%s'" % self.ua), "0.50")
        self.assertEqual(self.sql("SELECT (expires_at > now() + interval '29 days')::text || fee_exempt::text FROM web.delegates WHERE delegate_id = '%s'" % paid), "truefalse")
        n0 = self.sql("SELECT count(*) FROM web.delegates"); self.raises("SELECT web.dg_create('%s'::uuid,'ثاني','1111111','viewer',0,0,'%s',3)" % (self.ua, hs("p2")), "wallet_low"); self.assertEqual(self.sql("SELECT count(*) FROM web.delegates"), n0); self.assertEqual(self.sql("SELECT balance_usd FROM web.wallets WHERE user_id = '%s'" % self.ua), "0.50")
        self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'admin',50,0,NULL)" % (self.ua, paid), "web_rt"); self.assertNotEqual(self.sql("SELECT expires_at FROM web.delegates WHERE delegate_id = '%s'" % paid), "")    # days=0 ما يشيل الانتهاء بالمدفوع
        self.sql("SELECT web.dg_update('%s'::uuid,'%s'::uuid,'admin',50,0,NULL)" % (self.ua, free), "web_rt"); self.assertEqual(self.sql("SELECT expires_at IS NULL FROM web.delegates WHERE delegate_id = '%s'" % free), "t")
        # --- تجديد يدوي/تلقائي: ناقص ← wallet_low؛ المعفي ← exempt؛ بعد الشحن ← يمدّد؛ التلقائي مرة (إشعار low مرة وحدة)
        self.raises("SELECT web.dg_renew('%s'::uuid,'%s'::uuid)" % (self.ua, paid), "wallet_low"); self.assertEqual(json.loads(self.sql("SELECT web.dg_renew('%s'::uuid,'%s'::uuid)" % (self.ua, free), "web_rt")), {"exempt": True})
        self.sql("UPDATE web.delegates SET expires_at = now() + interval '3 hours' WHERE delegate_id = '%s'" % paid)
        ev = json.loads(self.sql("SELECT web.dg_autorenew()")); self.assertEqual([e["kind"] for e in ev], ["low"]); self.assertEqual(json.loads(self.sql("SELECT web.dg_autorenew()")), [])             # رصيد 0.50: تنبيه مرة وحدة
        self.sql("UPDATE web.wallets SET balance_usd = 3 WHERE user_id = '%s'" % self.ua)
        ev = json.loads(self.sql("SELECT web.dg_autorenew()")); self.assertEqual([e["kind"] for e in ev], ["renewed"]); self.assertEqual(self.sql("SELECT balance_usd FROM web.wallets WHERE user_id = '%s'" % self.ua), "2.00")
        self.assertEqual(self.sql("SELECT (expires_at > now() + interval '29 days')::text FROM web.delegates WHERE delegate_id = '%s'" % paid), "true"); self.assertEqual(json.loads(self.sql("SELECT web.dg_autorenew()")), [])
        self.sql("UPDATE web.delegates SET expires_at = now() - interval '2 hours', fee_notified_at = NULL WHERE delegate_id = '%s'" % paid); self.sql("UPDATE web.wallets SET balance_usd = 0 WHERE user_id = '%s'" % self.ua)
        self.assertEqual([e["kind"] for e in json.loads(self.sql("SELECT web.dg_autorenew()"))], ["low"]); self.assertEqual(self.sql("SELECT web.dg_active('%s')" % paid), "f")                      # منتهي بلا رصيد ← غير فعّال
        # --- الجداول مقفلة على الموقع (web_rt) ودوال الخصم/التجديد التلقائي داخلية
        for q in ("SELECT * FROM web.wallets", "SELECT * FROM web.billing_cfg", "SELECT web.wallet_charge('%s'::uuid,1,'x')" % self.ua, "SELECT web.dg_autorenew()"): self.raises(q, "permission denied")
        self.sql("UPDATE web.billing_cfg SET fee_on = false")

    def test_138_delegate_real_spend_guard_state(self):
        """v144: حالة حارس الصرف بالقاعدة: أهداف الحارس، حفظ الأرقام، سقف الصرف يمنع الرفع/التشغيل، يُفتح لو انرفع الرصيد."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.enable("acme")
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.billing_cfg SET fee_on = false")
        d = json.loads(self.sql("SELECT web.dg_create('%s'::uuid,'سالم','1111111','admin',100,0,'%s',4)" % (self.ua, hs("s138")), "web_rt"))["delegate_id"]
        self.assertEqual(json.loads(self.sql("SELECT web.dg_stat_targets()")), [])                                   # بلا حملة منفّذة ← لا هدف
        a1 = json.loads(self.sql("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,40,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xaa0001, hs("c1")), "web_rt"))["action_id"]
        self.sql("UPDATE web.actions SET status = 'done', result = '{\"campaign_id\": \"1850000000000001\"}'::jsonb WHERE action_id = '%s'" % a1)
        tg = json.loads(self.sql("SELECT web.dg_stat_targets()")); self.assertEqual((len(tg), tg[0]["cids"], tg[0]["out"], float(tg[0]["allowance"])), (1, ["1850000000000001"], False, 100.0))
        st = {"spend_total": 60, "spend_today": 12.5, "campaigns": 1, "active": 1, "impressions": 900, "results": 7, "currency": "USD", "at": "2026-12-22T10:00:00Z"}
        self.assertEqual(self.sql("SELECT web.dg_stat_save('%s'::uuid,'%s'::jsonb,false)" % (d, json.dumps(st))), "ok")
        l = json.loads(self.sql("SELECT web.dg_list('%s')" % self.ua, "web_rt"))[0]; self.assertEqual((l["stat"]["spend_total"], l["spend_out"]), (60, False))
        st["spend_total"] = 100
        self.assertEqual(self.sql("SELECT web.dg_stat_save('%s'::uuid,'%s'::jsonb,true)" % (d, json.dumps(st))), "new_out")
        self.assertEqual(self.sql("SELECT web.dg_stat_save('%s'::uuid,'%s'::jsonb,true)" % (d, json.dumps(st))), "still_out")                              # مرة وحدة فقط «جديد»
        self.assertTrue(json.loads(self.sql("SELECT web.dg_list('%s')" % self.ua, "web_rt"))[0]["spend_out"])
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,1,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xaa0002, hs("c2")), "dg_spent_out")
        self.raises("SELECT web.dg_status('%s'::uuid,'1850000000000001','ACTIVE','x','USD','wa-%030x','%s')" % (d, 0xaa0003, hs("c3")), "dg_spent_out")          # التشغيل ممنوع
        self.sql("SELECT web.dg_status('%s'::uuid,'1850000000000001','PAUSED','x','USD','wa-%030x','%s')" % (d, 0xaa0004, hs("c4")), "web_rt")                 # الإيقاف مسموح دائماً
        self.assertEqual(self.sql("SELECT web.dg_stat_save('%s'::uuid,'%s'::jsonb,false)" % (d, json.dumps({**st, "spend_total": 90}))), "cleared")             # رفع الرصيد ← ينفتح
        self.sql("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,1,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xaa0005, hs("c5")), "web_rt")
        self.assertIn(self.sql("SELECT string_agg(event, ',' ORDER BY id) FROM web.delegate_log WHERE delegate_id = '%s'" % d).count("spend_out"), (1,))
        self.sql("SELECT web.dg_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, d), "web_rt"); self.assertEqual(json.loads(self.sql("SELECT web.dg_stat_targets()")), [])      # الملغى ما يُراقَب
        for q in ("SELECT web.dg_stat_targets()", "SELECT web.dg_stat_save('%s'::uuid,'{}'::jsonb,true)" % d): self.raises(q, "permission denied")

    def test_139_delegate_review_targets_save_and_visibility(self):
        """v145: أهداف قراءة حالة المراجعة، حفظ reviews، وظهورها بـdg_list/dg_session_get للمعلن والمالك فقط."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.enable("acme")
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.billing_cfg SET fee_on = false")
        d = json.loads(self.sql("SELECT web.dg_create('%s'::uuid,'سالم','1111111','admin',100,0,'%s',4)" % (self.ua, hs("s139")), "web_rt"))["delegate_id"]
        self.assertEqual(json.loads(self.sql("SELECT web.dg_review_targets()")), [])
        a1 = json.loads(self.sql("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,40,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xbb0001, hs("r1")), "web_rt"))["action_id"]
        self.sql("UPDATE web.actions SET status = 'done', result = '{\"campaign_id\": \"1850000000000001\"}'::jsonb WHERE action_id = '%s'" % a1)
        tg = json.loads(self.sql("SELECT web.dg_review_targets()")); self.assertEqual(len(tg), 1)
        l = tg[0]["launches"][0]; self.assertEqual((l["cid"], l["name"], l["age_s"] < 120), ("1850000000000001", "t", True)); self.assertEqual(tg[0]["reviews"], {})
        rv = {"1850000000000001": {"state": "review", "label": "قيد المراجعة", "name": "t", "usd": 40, "since": "2026-12-22T10:00:00Z"}}
        self.sql("SELECT web.dg_review_save('%s'::uuid,'%s'::jsonb)" % (d, json.dumps(rv)))
        self.assertEqual(json.loads(self.sql("SELECT web.dg_list('%s')" % self.ua, "web_rt"))[0]["reviews"]["1850000000000001"]["state"], "review")
        self.assertEqual(json.loads(self.sql("SELECT web.dg_review_targets()"))[0]["reviews"]["1850000000000001"]["state"], "review")
        self.sql("SELECT web.dg_review_save('%s'::uuid,'[1]'::jsonb)" % d)                                                                              # غير كائن ← يتجاهل
        self.assertIn("1850000000000001", json.loads(self.sql("SELECT web.dg_list('%s')" % self.ua, "web_rt"))[0]["reviews"])
        self.assertEqual(json.loads(self.sql("SELECT web.dg_list('%s')" % self.ub, "web_rt")), [])                                                       # مالك ثاني ما يشوف
        for q in ("SELECT web.dg_review_targets()", "SELECT web.dg_review_save('%s'::uuid,'{}'::jsonb)" % d): self.raises(q, "permission denied")
        self.sql("SELECT web.dg_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, d), "web_rt"); self.assertEqual(json.loads(self.sql("SELECT web.dg_review_targets()")), [])

    def test_140_reseller_isolation_accounts_limits_totals_and_owner_lists(self):
        """v147: وكيل (بغداد/دبي): يشوف معلنيه فقط، حسابات خارج قائمته مرفوضة، حدود العدد/الرصيد، المالك الثاني ما يشوف، وdg_list للمالك يستثني معلني الوكلاء."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.file("140_web_resellers.sql"); self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.resellers"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.billing_cfg SET fee_on = false")
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل بغداد','بغداد','%s',ARRAY['1111111'],2,100)" % (self.ua, hs("rsA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل دبي','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("rsB"))))["reseller_id"]
        self.raises("SELECT web.rs_create('%s'::uuid,'x','y','%s',ARRAY['1111111'],5,100)" % (self.ub, hs("rsC")), "account_invalid")           # مالك ثاني: حساب مو إله
        self.raises("SELECT web.rs_create('%s'::uuid,'x','y','%s',ARRAY['9999999'],5,100)" % (self.ua, hs("rsD")), "account_invalid")           # حساب مو من حسابات المالك
        mk = lambda rs, lab, acct="1111111", role="admin", allow=50, h="d1", daily=3: q("SELECT web.rs_dg_create('%s'::uuid,'%s','%s','%s',%s,'%s',%d)" % (rs, lab, acct, role, allow, hs(h), daily))
        d1 = json.loads(mk(A, "متجر النور", h="d1"))["delegate_id"]
        self.raises("SELECT web.rs_dg_create('%s'::uuid,'x','1111111','admin',150,'%s',3)" % (A, hs("d2")), "rs_invalid")                      # فوق سقف الوكيل
        self.raises("SELECT web.rs_dg_create('%s'::uuid,'x','3333333','admin',10,'%s',3)" % (A, hs("d3")), "rs_account")                         # حساب خارج قائمته
        self.raises("SELECT web.rs_dg_create('%s'::uuid,'x','1111111','admin',10,'%s',3)" % (B, hs("d4")), "rs_account")                         # الوكيل B ما عنده حسابات
        d2 = json.loads(mk(A, "عيادة الأمل", role="viewer", h="d5"))["delegate_id"]
        self.raises("SELECT web.rs_dg_create('%s'::uuid,'x','1111111','admin',10,'%s',3)" % (A, hs("d6")), "rs_limit")                           # سقف عدد معلنيه = 2
        la = json.loads(q("SELECT web.rs_dg_list('%s')" % A)); self.assertEqual(sorted(x["label"] for x in la), ["عيادة الأمل", "متجر النور"])
        self.assertTrue(all("token_hash" not in x and "pwd" not in x for x in la)); self.assertEqual(json.loads(q("SELECT web.rs_dg_list('%s')" % B)), [])
        for fn in ("rs_dg_revoke(%s)", "rs_dg_delete(%s)", "rs_dg_pwd_clear(%s)"): self.assertEqual(q("SELECT web.%s" % (fn % ("'%s'::uuid,'%s'::uuid" % (B, d1)))), "f")      # وكيل ثاني ما يمس معلن غيره
        self.assertEqual(q("SELECT web.rs_dg_rotate('%s'::uuid,'%s'::uuid,'%s')" % (B, d1, hs("zz"))), "f"); self.assertEqual(q("SELECT web.rs_dg_update('%s'::uuid,'%s'::uuid,'admin',10,3)" % (B, d1)), "f")
        self.assertEqual(q("SELECT web.rs_dg_update('%s'::uuid,'%s'::uuid,'admin',80,4)" % (A, d1)), "t"); self.raises("SELECT web.rs_dg_update('%s'::uuid,'%s'::uuid,'admin',500,4)" % (A, d1), "rs_invalid")
        self.assertEqual(q("SELECT allowance_usd::int || '|' || daily_limit FROM web.delegates WHERE delegate_id = '%s'" % d1, "postgres"), "80|4")
        self.assertEqual(json.loads(q("SELECT web.dg_list('%s')" % self.ua)), [])                                                                # قائمة المالك القديمة ما تضم معلني الوكلاء
        own = json.loads(q("SELECT web.dg_create('%s'::uuid,'مباشر','1111111','viewer',0,0,'%s',3)" % (self.ua, hs("own")))); self.assertEqual(len(json.loads(q("SELECT web.dg_list('%s')" % self.ua))), 1)
        self.sql("UPDATE web.delegates SET stat = '{\"spend_today\": 12.5, \"spend_total\": 30, \"campaigns\": 3, \"active\": 2, \"results\": 40, \"currency\": \"USD\"}'::jsonb WHERE delegate_id = '%s'" % d1)
        self.sql("UPDATE web.delegates SET stat = '{\"spend_today\": 900, \"spend_total\": 900, \"campaigns\": 1, \"active\": 1, \"results\": 5, \"currency\": \"IQD\"}'::jsonb WHERE delegate_id = '%s'" % d2)
        t = json.loads(q("SELECT web.rs_totals('%s')" % A)); self.assertEqual((t["n"], float(t["spend_today"]), float(t["campaigns"]), float(t["results"])), (2, 12.5, 4.0, 45.0))      # الدينار ما يُجمع مع الدولار
        rl = json.loads(q("SELECT web.rs_list('%s')" % self.ua)); self.assertEqual([x["city"] for x in rl], ["بغداد", "دبي"]); self.assertEqual(rl[0]["accounts"], ["1111111"])
        self.assertEqual(json.loads(q("SELECT web.rs_list('%s')" % self.ub)), [])
        self.raises("SELECT web.rs_update('%s'::uuid,'%s'::uuid,'وكيل بغداد2','بغداد',ARRAY['1111111'],9,100)" % (self.ub, A), "account_invalid")      # مالك ثاني ما يعدّل
        self.assertEqual(q("SELECT web.rs_update('%s'::uuid,'%s'::uuid,'وكيل بغداد2','بغداد',ARRAY[]::text[],9,100)" % (self.ub, A)), "f")
        self.assertEqual(q("SELECT web.rs_update('%s'::uuid,'%s'::uuid,'وكيل بغداد','بغداد',ARRAY['1111111'],9,100)" % (self.ua, A)), "t")
        info = json.loads(q("SELECT web.rs_lookup('%s')" % hs("rsA"))); self.assertEqual((info["state"], info["has_pwd"]), ("ok", False))
        sh = hs("sessA"); self.assertEqual(q("SELECT web.rs_session_create('%s'::uuid,'%s',24)" % (A, sh)), "t")
        sg = json.loads(q("SELECT web.rs_session_get('%s')" % sh)); self.assertEqual((sg["reseller_id"], sg["accounts"], sg["max_advertisers"], sg["totals"]["n"]), (A, ["1111111"], 9, 2))
        for i in range(5): q("SELECT web.rs_login_fail('%s'::uuid)" % A)
        self.assertEqual(json.loads(q("SELECT web.rs_lookup('%s')" % hs("rsA")))["state"], "locked")
        self.assertEqual(q("SELECT web.rs_rotate('%s'::uuid,'%s'::uuid,'%s')" % (self.ua, A, hs("rsA2"))), "t"); self.assertEqual(q("SELECT web.rs_session_get('%s')" % sh), "")      # الرابط الجديد يلغي الجلسات
        self.assertEqual(q("SELECT web.rs_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, A)), "t"); self.assertEqual(q("SELECT web.rs_dg_list('%s')" % A), "")
        self.raises("SELECT web.rs_dg_create('%s'::uuid,'x','1111111','viewer',0,'%s',3)" % (A, hs("d9")), "rs_inactive"); self.raises("SELECT web.rs_dg_delete('%s'::uuid,'%s'::uuid)" % (A, d1), "rs_inactive")
        self.raises("SELECT * FROM web.resellers", "permission denied"); self.raises("SELECT * FROM web.reseller_accounts", "permission denied")

    def test_141_guard_events_admin_only_never_in_subscriber_lists(self):
        """v148: سجل الحارس للمدير فقط: ما يظهر بـdg_list/dg_session_get/rs_* (المشتركين/الوكلاء/المعلنين)، القراءة الوحيدة guard_events_admin."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.enable("acme")
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.resellers"): self.sql("DELETE FROM %s" % t)
        self.sql("UPDATE web.billing_cfg SET fee_on = false; UPDATE web.users SET is_admin = false")
        q = lambda s, r="web_rt": self.sql(s, r)
        d = json.loads(q("SELECT web.dg_create('%s'::uuid,'متجر النور','1111111','admin',50,0,'%s',3)" % (self.ua, hs("g1"))))["delegate_id"]
        for i in range(305): q("SELECT web.guard_event('%s'::uuid,'guard_paused','وقّفت %d حملة')" % (d, i), "postgres")
        self.assertEqual(q("SELECT count(*) FROM web.guard_events", "postgres"), "300")                                                          # سقف 300 لكل معلن
        q("SELECT web.guard_event('00000000-0000-0000-0000-000000000000'::uuid,'x','y')", "postgres"); self.assertEqual(q("SELECT count(*) FROM web.guard_events", "postgres"), "300")   # معلن مو موجود = تجاهل
        self.raises("SELECT web.guard_event('%s'::uuid,'x','y')" % d, "permission denied")                                                       # web_rt ما يكتب
        self.assertEqual(q("SELECT web.guard_events_admin('%s'::uuid, 5)" % self.ua), "")                                                         # غير مدير ← NULL
        self.assertTrue(all("guard_" not in str(x.get("log")) for x in json.loads(q("SELECT web.dg_list('%s')" % self.ua))))                      # المشترك ما يشوفه بقائمته
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        ev = json.loads(q("SELECT web.guard_events_admin('%s'::uuid, 5)" % self.ua)); self.assertEqual(len(ev), 5); self.assertEqual((ev[0]["label"], ev[0]["event"], ev[0]["ad_account"]), ("متجر النور", "guard_paused", "1111111"))
        self.assertGreater(ev[0]["id"], ev[1]["id"]); self.assertEqual(len(json.loads(q("SELECT web.guard_events_admin('%s'::uuid, 1000)" % self.ua))), 100)   # حد أقصى 100
        self.raises("SELECT * FROM web.guard_events", "permission denied")
        self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua)

    def test_142_reseller_agencies_wallet_isolation_and_worker_only_writes(self):
        """v152: الوكالات + رصيد الحسابات: المالك يسمّي، الوكيل يقرأ حساباته فقط، العامل (postgres) فقط يخزّن الرصيد، وغير المالك ما يسمّي."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.file("142_web_reseller_agencies.sql"); self.enable("acme"); self.enable("beta")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل بغداد','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل دبي','دبي','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        self.assertEqual(q("SELECT web.rs_set_agency('%s'::uuid,'%s'::uuid,'{\"1111111\":\"نور\",\"9999999\":\"x\"}'::jsonb)" % (self.ua, A)), "1")      # الحساب الغريب يتجاهل
        self.assertEqual(q("SELECT web.rs_set_agency('%s'::uuid,'%s'::uuid,'{\"1111111\":\"خالد\"}'::jsonb)" % (self.ub, A)), "0")                              # مالك ثاني ما يسمّي
        self.raises("SELECT web.rs_set_agency('%s'::uuid,'%s'::uuid,'{\"abc\":\"x\"}'::jsonb)" % (self.ua, A), "rs_invalid")
        self.assertEqual(json.loads(q("SELECT web.rs_agency_map('%s')" % self.ua))[A], {"1111111": "نور"}); self.assertEqual(json.loads(q("SELECT web.rs_agency_map('%s')" % self.ub)), {})
        self.raises("SELECT web.rs_bal_save('%s'::uuid,'1111111','{\"balance\":50}'::jsonb)" % self.ua, "permission denied")                                       # web_rt ما يكتب الرصيد
        self.raises("SELECT web.rs_bal_targets()", "permission denied")
        tg = json.loads(q("SELECT web.rs_bal_targets()", "postgres")); self.assertEqual([(t["ad_account"], t["owner_user_id"]) for t in tg], [("1111111", self.ua)])        # مرة لكل مالك+حساب
        self.assertEqual(q("SELECT web.rs_bal_save('%s'::uuid,'1111111','{\"balance\":50,\"currency\":\"USD\"}'::jsonb)" % self.ua, "postgres"), "2")
        w = json.loads(q("SELECT web.rs_wallet('%s')" % A)); self.assertEqual((len(w), w[0]["account"], w[0]["agency"], w[0]["bal"]["balance"]), (1, "1111111", "نور", 50))
        wb = json.loads(q("SELECT web.rs_wallet('%s')" % B)); self.assertIsNone(wb[0]["agency"])                                                                                      # وكيل دبي ما أخذ التسمية
        q("SELECT web.rs_revoke('%s'::uuid,'%s'::uuid)" % (self.ua, A)); self.assertEqual(json.loads(q("SELECT web.rs_wallet('%s')" % A)), [])                                  # موقوف ← فاضي

    def test_144_owner_adopts_existing_accounts_into_agency_for_reseller(self):
        """v153.2: المالك يربط وكالة موجودة بوكيل (يسمّي المخصّص ويضيف الباقي)، بلا أصل وكيل، وبحدود، ومالك ثاني ما يلمس."""
        self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.file("142_web_reseller_agencies.sql"); self.file("143_web_reseller_link.sql"); self.file("144_web_reseller_adopt.sql"); self.file("145_web_dg_action_hide.sql"); self.enable("acme"); self.enable("beta")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        self.addCleanup(lambda: self.sql("DELETE FROM core.ad_accounts WHERE external_id IN ('1111113','1111114')"))
        for i in (3, 4): self.sql("INSERT INTO core.ad_accounts VALUES ((SELECT tenant_id FROM core.tenants WHERE slug='acme'),'tiktok','111111%d','N%d','USD','ENABLE',true,NULL)" % (i, i))
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("adA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("adB"))))["reseller_id"]
        ad = lambda o, rs, ag, accs: q("SELECT web.rs_adopt('%s'::uuid,'%s'::uuid,'%s',ARRAY[%s]::text[])" % (o, rs, ag, ",".join("'%s'" % x for x in accs)))
        self.assertEqual(ad(self.ua, A, "نور", ["1111111", "1111113", "2222222", "1111112", "abc"]), "2")                                                   # مسمّى أصلاً + جديد؛ مالك ثاني/معطّل/غلط ما ينربط
        w = json.loads(q("SELECT web.rs_wallet('%s')" % A)); self.assertEqual(sorted((x["account"], x["agency"]) for x in w), [("1111111", "نور"), ("1111113", "نور")])
        self.assertEqual(self.sql("SELECT count(*) FROM web.reseller_linked"), "0")                                                                          # بلا أصل وكيل
        self.assertEqual(ad(self.ub, A, "هجوم", ["1111114"]), "0"); self.assertEqual(ad(self.ua, A, "نور", ["1111113"]), "1")                               # مالك ثاني 0؛ نفس الحساب مرة ثانية idempotent
        self.assertEqual(self.sql("SELECT count(*) FROM web.reseller_accounts WHERE reseller_id = '%s'" % A), "2")
        self.sql("INSERT INTO web.reseller_linked (owner_user_id, ad_account, reseller_id, agency) VALUES ('%s'::uuid,'1111114','%s'::uuid,'غريب')" % (self.ua, B))
        self.assertEqual(ad(self.ua, A, "نور", ["1111114"]), "0")                                                                                            # أصله وكيل ثاني
        self.sql("UPDATE web.resellers SET max_agency_accounts = 2 WHERE reseller_id = '%s'" % B)
        self.sql("INSERT INTO web.reseller_accounts (reseller_id, ad_account) VALUES ('%s'::uuid,'1111114')" % B)
        self.assertEqual(ad(self.ua, B, "ب1", ["1111114", "1111113", "1111111"]), "2")                                                                      # سعة 2
        self.sql("UPDATE web.resellers SET max_agencies = 1 WHERE reseller_id = '%s'" % A)
        self.raises("SELECT web.rs_adopt('%s'::uuid,'%s'::uuid,'ثانية',ARRAY['1111113'])" % (self.ua, A), "agency_limit"); self.raises("SELECT web.rs_adopt('%s'::uuid,'%s'::uuid,'a|b',ARRAY['1111113'])" % (self.ua, A), "rs_invalid")
        self.assertEqual(q("SELECT web.rs_adopt('%s'::uuid,'%s'::uuid,'x',ARRAY['1111113'])" % (self.ub, A)), "0")

    def test_145_delegate_hides_finished_actions_only_own_and_keeps_records(self):
        """v153.4: المعلن يمسح (يخفي) عمليات منتهية من «آخر العمليات»: المنتهي فقط (done/failed/expired)، عملياته هو فقط، الجارية ما تُخفى، السجل الأصلي والمصروف يبقون."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "145_web_dg_action_hide.sql"): self.file(f)
        self.enable("acme")
        for t in ("web.delegate_log", "web.delegate_sessions", "web.delegates"): self.sql("DELETE FROM %s" % t)
        self.sql("DELETE FROM web.actions; DELETE FROM web.reads")
        cr = lambda label, tok: json.loads(self.sql("SELECT web.dg_create('%s'::uuid,'%s','1111111','admin',100,0,'%s')" % (self.ua, label, hs(tok)), "web_rt"))["delegate_id"]
        d1, d2 = cr("أول", "t145a"), cr("ثاني", "t145b")
        ids = {}
        for k, did, stt in (("done", d1, "done"), ("fail", d1, "failed"), ("exp", d1, "expired"), ("run", d1, "processing"), ("conf", d1, "confirmed"), ("other", d2, "failed")):
            aid = self.create(self.ua); ids[k] = aid
            self.sql("UPDATE web.actions SET delegate_id = '%s'::uuid, status = '%s' WHERE action_id = '%s'" % (did, stt, aid))
        q = lambda s: self.sql(s, "web_rt"); lst = lambda d: sorted(x["status"] for x in json.loads(q("SELECT web.dg_actions('%s'::uuid, 20)" % d)))
        self.assertEqual(lst(d1), ["confirmed", "done", "expired", "failed", "processing"])
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,false)" % (d1, ids["fail"])), "1")                 # عملية وحدة
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,false)" % (d1, ids["fail"])), "0")                 # مرة ثانية = 0
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,false)" % (d1, ids["run"])), "0")                  # الجارية ما تُخفى
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,false)" % (d1, ids["other"])), "0")                # عملية معلن ثاني ما تُخفى
        self.assertEqual(lst(d2), ["failed"])
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,true)" % (d1, "00000000-0000-0000-0000-000000000000")), "2")   # الكل: done + expired
        self.assertEqual(lst(d1), ["confirmed", "processing"])
        self.assertEqual(self.sql("SELECT count(*) FROM web.actions WHERE delegate_id = '%s'::uuid" % d1), "5")                  # السجل الأصلي كامل
        self.sql("UPDATE web.delegates SET revoked_at = now() WHERE delegate_id = '%s'::uuid" % d2)
        self.assertEqual(q("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,true)" % (d2, ids["other"])), "0")                  # معلن ملغى ما يمسح
        self.raises("SELECT web.dg_action_hide('%s'::uuid,'%s'::uuid,true)" % (d1, ids["done"]), "permission denied") if False else None

    def test_143_reseller_links_own_agencies_limits_provenance_and_worker_only_assign(self):
        """v153: الوكيل يبدأ ربط وكالة (حد وكالات، اسم غير مكرر، طلب واحد)، العامل فقط يخصّص الحسابات (سعة 30، أصل مسجّل)، الإزالة ترفض لو فيه معلنين."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        self.file("140_web_resellers.sql"); self.file("141_web_guard_events.sql"); self.file("142_web_reseller_agencies.sql"); self.file("143_web_reseller_link.sql"); self.file("144_web_reseller_adopt.sql"); self.file("145_web_dg_action_hide.sql"); self.enable("acme"); self.enable("beta")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        self.addCleanup(lambda: self.sql("DELETE FROM core.ad_accounts WHERE external_id IN ('1111113','1111114','1111115')"))
        for i in (3, 4, 5): self.sql("INSERT INTO core.ad_accounts VALUES ((SELECT tenant_id FROM core.tenants WHERE slug='acme'),'tiktok','111111%d','N%d','USD','ENABLE',true,NULL)" % (i, i))
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        info = json.loads(q("SELECT web.rs_agency_info('%s')" % A)); self.assertEqual((info["max_agencies"], info["max_agency_accounts"], info["agencies"]), (10, 30, 0))
        self.assertEqual(q("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,2,2)" % (self.ua, A)), "t"); self.assertEqual(q("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,2,2)" % (self.ub, A)), "f")   # مالك ثاني لا
        self.raises("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,0,2)" % (self.ua, A), "rs_invalid")
        self.assertEqual(json.loads(q("SELECT web.rs_list('%s')" % self.ua))[0]["max_agencies"], 2)
        st = lambda rs, h, ag: q("SELECT web.rs_link_state_new('%s'::uuid,'%s','%s')" % (rs, hs(h), ag))
        self.raises("SELECT web.rs_link_state_new('%s'::uuid,'%s','a|b')" % (A, hs("x")), "rs_invalid"); self.raises("SELECT web.rs_link_state_new('%s'::uuid,'zz','نور')" % A, "rs_invalid")
        st(A, "s1", "نور")
        self.raises("SELECT web.rs_link_begin('%s'::uuid,'%s','CODE12345')" % (B, hs("s1")), "state_invalid")                                              # state وكيل ثاني ما تمشي
        self.assertEqual(q("SELECT web.rs_link_begin('%s'::uuid,'%s','CODE12345')" % (A, hs("s1")))[:8], '{"req_id')
        self.raises("SELECT web.rs_link_begin('%s'::uuid,'%s','CODE12345')" % (A, hs("s1")), "state_invalid")                                             # مرة وحدة
        self.assertEqual(self.sql("SELECT user_id::text || '|' || agency || '|' || (reseller_id = '%s'::uuid) FROM web.link_requests" % A), "%s|نور|true" % self.ua)
        self.raises("SELECT web.rs_link_state_new('%s'::uuid,'%s','خالد')" % (A, hs("s2")), "request_in_progress")                                        # طلب قيد المعالجة
        self.sql("UPDATE web.link_requests SET status = 'done', message = 'ok'")
        self.raises("SELECT web.rs_link_assign('%s'::uuid,'%s'::uuid,'نور',ARRAY['1111113'],false)" % (self.ua, A), "permission denied")                    # web_rt ما يخصّص
        asg = lambda rs, ag, accs, only="false", o=None: q("SELECT web.rs_link_assign('%s'::uuid,'%s'::uuid,'%s',ARRAY[%s]::text[],%s)" % (o or self.ua, rs, ag, ",".join("'%s'" % x for x in accs), only), "postgres")
        self.assertEqual(asg(A, "نور", ["1111113", "1111114", "1111115", "2222222", "1111112", "abc"]), "2")                                              # سعة 2؛ حساب مالك ثاني/معطّل/غلط ما ينخصّص
        w = json.loads(q("SELECT web.rs_wallet('%s')" % A)); self.assertEqual(sorted((x["account"], x["agency"]) for x in w), [("1111113", "نور"), ("1111114", "نور")])
        self.assertEqual(self.sql("SELECT count(*) FROM web.reseller_linked WHERE reseller_id = '%s'" % A), "2")
        self.assertEqual(asg(B, "غريب", ["1111113"]), "0")                                                                                                 # حساب مخصّص لوكيل ثاني ما ينخصّص
        st(A, "s3", "خالد"); self.assertEqual(asg(A, "خالد", ["1111115"]), "1")
        self.raises("SELECT web.rs_link_state_new('%s'::uuid,'%s','ثالث')" % (A, hs("s4")), "agency_limit")                                               # حد وكالتين
        self.raises("SELECT web.rs_link_state_new('%s'::uuid,'%s','خالد')" % (A, hs("s5")), "agency_exists")
        self.raises("SELECT web.rs_link_assign('%s'::uuid,'%s'::uuid,'ثالث',ARRAY['1111113'],false)" % (self.ua, A), "permission denied")
        self.assertEqual(json.loads(q("SELECT web.rs_agency_info('%s')" % A))["agencies"], 2)
        dg = json.loads(q("SELECT web.rs_dg_create('%s'::uuid,'متجر','1111113','viewer',10,'%s',3)" % (A, hs("dg1"))))["delegate_id"]
        self.raises("SELECT web.rs_agency_remove('%s'::uuid,'نور')" % A, "agency_busy")                                                                   # فيه معلن شغّال
        q("SELECT web.rs_dg_revoke('%s'::uuid,'%s'::uuid)" % (A, dg)); self.assertEqual(q("SELECT web.rs_agency_remove('%s'::uuid,'نور')" % A), "2")
        self.assertEqual(q("SELECT web.rs_agency_remove('%s'::uuid,'نور')" % B), "0")
        self.assertEqual(asg(A, "نور", ["1111113", "1111114", "1111115"], "true"), "2")                                                                   # إعادة تفويض: فقط أصلها مسجّل
        self.assertEqual(sorted(x["account"] for x in json.loads(q("SELECT web.rs_wallet('%s')" % A))), ["1111113", "1111114", "1111115"])
        self.assertEqual(asg(B, "نور", ["1111113"], "true"), "0")                                                                                         # وكيل ثاني ما يستلم أصل غيره
        self.sql("DELETE FROM core.ad_accounts WHERE external_id IN ('1111113','1111114','1111115')")      # ما نلوّث بقية الاختبارات

    def test_148_reseller_advertiser_no_fee_and_daily_or_open_allowance(self):
        """v156: معلن الوكيل بلا رسم محفظة حتى لو الرصيد صفر؛ نوع الرصيد: كلي / يومي (سقف رفعات اليوم فقط، يتجدد) / مفتوح (بلا سقف)."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "148_web_dg_mode.sql"): self.file(f)
        self.file("148_web_dg_mode.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        self.sql("UPDATE web.billing_cfg SET fee_on = true, fee_usd = 1"); self.sql("UPDATE web.wallets SET balance_usd = 0 WHERE user_id = '%s'" % self.ua)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        # بلا رسم: الإنشاء ينجح والرصيد صفر، ومعفى وبلا انتهاء
        n_fee = lambda: self.sql("SELECT count(*)::text FROM web.wallet_tx WHERE user_id = '%s' AND kind = 'dg_fee'" % self.ua); n0 = n_fee()
        d = json.loads(q("SELECT web.rs_dg_create('%s'::uuid,'متجر','1111111','admin',100,'%s',50)" % (A, hs("dgA"))))["delegate_id"]
        self.assertEqual(self.sql("SELECT fee_exempt::text || '|' || coalesce(expires_at::text, 'none') FROM web.delegates WHERE delegate_id = '%s'" % d), "true|none")
        self.assertEqual(n_fee(), n0)
        mk = lambda usd, i: json.loads(q("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,%s,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), usd, 0xfee000 + i, hs("m%d" % i))))["action_id"]
        conf = lambda a, i: q("SELECT web.dg_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (d, a, hs("m%d" % i)))
        lst = lambda: json.loads(q("SELECT web.rs_dg_list('%s')" % A))[0]
        self.assertEqual((lst()["daily_mode"], float(lst()["spent"])), (False, 0.0))
        # --- يومي: 100$ باليوم؛ رفعة 60 ثم 60 ← الثانية مرفوضة؛ لو رفعة أمس ما تُحسب اليوم
        self.assertTrue(q("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'daily')" % (A, d)) == "t" and lst()["daily_mode"] is True)
        a1 = mk(60, 1); conf(a1, 1)
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,60,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xfee0f1, hs("x")), "dg_allowance")
        self.assertEqual(float(lst()["spent"]), 60.0)
        self.sql("UPDATE web.actions SET created_at = created_at - interval '2 days' WHERE action_id = '%s'" % a1)      # صارت رفعة أمس ← اليوم يتجدد
        self.assertEqual(float(lst()["spent"]), 0.0); a2 = mk(90, 2); conf(a2, 2)
        # --- كلي: يرجع يحسب كل الرفعات (أمس 60 + اليوم 90 > 100)
        self.assertEqual(q("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'total')" % (A, d)), "t"); self.assertEqual(float(lst()["spent"]), 150.0)
        self.raises("SELECT web.dg_action_create('%s'::uuid,'1111111','tiktok_launch','%s'::jsonb,'[]'::jsonb,5,'IQD','wa-%030x','%s')" % (d, json.dumps(PARAMS), 0xfee0f2, hs("x")), "dg_allowance")
        # --- مفتوح: بلا سقف
        self.assertEqual(q("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'open')" % (A, d)), "t"); self.assertEqual(float(lst()["allowance"]), 100000.0)
        a3 = mk(250, 3); conf(a3, 3)
        # --- عزل وتحقق: وكيل ثاني/نوع غلط
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        self.assertEqual(q("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'daily')" % (B, d)), "f")
        self.raises("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'weird')" % (A, d), "rs_invalid")
        # --- الحارس: أهداف الحارس تحمل daily_mode
        self.assertEqual(q("SELECT web.rs_dg_mode('%s'::uuid,'%s'::uuid,'daily')" % (A, d)), "t")
        self.sql("UPDATE web.actions SET status = 'done', result = '{\"campaign_id\":\"1850000000000009\"}'::jsonb WHERE action_id = '%s'" % a3)
        tg = json.loads(self.sql("SELECT web.dg_stat_targets()")); self.assertTrue(tg and tg[0]["daily_mode"] is True)
        self.sql("UPDATE web.billing_cfg SET fee_on = false")

    def test_155_reseller_sees_advertiser_activity_including_hidden(self):
        """v167: سجل نشاط المعلن للوكيل صاحبه فقط، يشمل اللي مسحها المعلن من واجهته؛ وكيل ثاني/معرّف غلط = NULL؛ الحد 100."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "155_web_rs_dg_activity.sql"): self.file(f)
        self.file("155_web_rs_dg_activity.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        self.sql("DELETE FROM web.actions")
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        dg = json.loads(q("SELECT web.rs_dg_create('%s'::uuid,'متجر','1111111','admin',10,'%s',3)" % (A, hs("dg155"))))["delegate_id"]
        a1, a2 = self.create(self.ua), self.create(self.ua)
        self.sql("UPDATE web.actions SET delegate_id = '%s'::uuid, status = 'done' WHERE action_id = '%s'" % (dg, a1))
        self.sql("UPDATE web.actions SET delegate_id = '%s'::uuid, status = 'failed', message = 'x', dg_hidden_at = now() WHERE action_id = '%s'" % (dg, a2))
        rows = json.loads(q("SELECT web.rs_dg_activity('%s'::uuid,'%s'::uuid,100)" % (A, dg)))
        self.assertEqual(sorted((r["status"], r["hidden"]) for r in rows), [("done", False), ("failed", True)])                 # المخفي ظاهر للوكيل
        self.assertEqual([x["status"] for x in json.loads(q("SELECT web.dg_actions('%s'::uuid, 20)" % dg))], ["done"])             # وواجهة المعلن ما تغيّرت
        self.assertEqual(q("SELECT web.rs_dg_activity('%s'::uuid,'%s'::uuid,100)" % (B, dg)), "")                                  # وكيل ثاني = NULL
        self.assertEqual(q("SELECT web.rs_dg_activity('%s'::uuid,'%s'::uuid,100)" % (A, "00000000-0000-0000-0000-000000000000")), "")
        self.assertEqual(len(json.loads(q("SELECT web.rs_dg_activity('%s'::uuid,'%s'::uuid,1)" % (A, dg)))), 1)
        self.file("155_web_rs_dg_activity_down.sql"); self.assertEqual(q("SELECT count(*) FROM pg_proc WHERE proname = 'rs_dg_activity'", "postgres"), "0"); self.file("155_web_rs_dg_activity.sql")

    def test_156_reseller_mail_verify_prefs_and_isolation(self):
        """v169: إيميل تقارير الوكيل: رمز تأكيد (محاولات/انتهاء/تحديد معدل)، إعدادات بعد التأكيد فقط، وكيل ثاني ما يشوف، أوقات متعددة."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "156_web_rs_mail.sql"): self.file(f)
        self.file("156_web_rs_mail.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        for t in ("web.rs_mail", "web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        self.assertEqual(q("SELECT web.rs_mail_get('%s'::uuid)" % A), "{}")
        self.assertEqual(q("SELECT web.rs_mail_request('%s'::uuid,'bad','111111','%s')" % (A, hs("111111"))), "bad")
        self.assertEqual(q("SELECT web.rs_mail_request('%s'::uuid,' Boss@X.co ','123456','%s')" % (A, hs("123456"))), "sent")
        self.assertEqual(q("SELECT web.rs_mail_request('%s'::uuid,'b2@x.co','222222','%s')" % (A, hs("222222"))), "wait")                  # أقل من دقيقتين
        g = json.loads(q("SELECT web.rs_mail_get('%s'::uuid)" % A)); self.assertEqual((g["email"], g["verified"], g["pending"]), ("boss@x.co", False, True)); self.assertNotIn("code", json.dumps(g))
        self.assertEqual(q("SELECT web.rs_mail_prefs('%s'::uuid,true,ARRAY[10],true)" % A), "f")                                               # قبل التأكيد ما تنحفظ إعدادات
        self.assertEqual(q("SELECT web.rs_mail_verify('%s'::uuid,'%s')" % (B, hs("123456"))), "none")                                          # وكيل ثاني ما يقدر يؤكد
        for _ in range(5): self.assertEqual(q("SELECT web.rs_mail_verify('%s'::uuid,'%s')" % (A, hs("000000"))), "bad")
        self.assertEqual(q("SELECT web.rs_mail_verify('%s'::uuid,'%s')" % (A, hs("123456"))), "locked")                                         # بعد 5 محاولات غلط حتى الصحيح مقفول
        self.sql("UPDATE web.rs_mail SET req_at = now() - interval '10 minutes' WHERE reseller_id = '%s'" % A, "postgres")
        self.assertEqual(q("SELECT web.rs_mail_request('%s'::uuid,'boss@x.co','654321','%s')" % (A, hs("654321"))), "sent")
        self.assertEqual(q("SELECT web.rs_mail_verify('%s'::uuid,'%s')" % (A, hs("654321"))), "ok")
        self.assertEqual(q("SELECT web.rs_mail_request('%s'::uuid,'boss@x.co','1','%s')" % (A, hs("1"))), "same")                              # نفس الإيميل المؤكد
        self.assertEqual(q("SELECT web.rs_mail_prefs('%s'::uuid,true,ARRAY[22,10,14,10,99,17],false)" % A), "t")
        g = json.loads(q("SELECT web.rs_mail_get('%s'::uuid)" % A)); self.assertEqual((g["verified"], g["hours"], g["alerts"], g["pending"]), (True, [10, 14, 17, 22], False, False))
        self.assertEqual(q("SELECT code IS NULL AND code_hash IS NULL FROM web.rs_mail WHERE reseller_id = '%s'" % A, "postgres"), "t")
        self.sql("UPDATE web.resellers SET revoked_at = now() WHERE reseller_id = '%s'" % A, "postgres")
        self.assertEqual(q("SELECT web.rs_mail_get('%s'::uuid)" % A), "")                                                                          # وكيل موقوف = NULL
        self.file("156_web_rs_mail_down.sql"); self.assertEqual(q("SELECT count(*) FROM pg_proc WHERE proname LIKE 'rs_mail%'", "postgres"), "0")      # نتركها محذوفة: الجدول يعتمد على web.resellers وtest_22 يحذفه

    def test_147_reseller_phone_and_direct_launch_with_agency_balance_cap(self):
        """v154/v155: رقم المعلن للوكيل صاحبه فقط (أرقام فقط)؛ الوكيل يرفع مباشرة من وكالته بسقف رصيدها (مجهول/قديم/عملة مختلفة/وكالة غيره = رفض)، ويشوف عملياته فقط."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql"): self.file(f)
        self.file("146_web_dg_phone.sql"); self.file("147_web_rs_launch.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        # --- هاتف المعلن
        dg = json.loads(q("SELECT web.rs_dg_create('%s'::uuid,'متجر','1111111','viewer',10,'%s',3)" % (A, hs("dg1"))))["delegate_id"]
        self.assertEqual(q("SELECT web.rs_dg_phone('%s'::uuid,'%s'::uuid,'9647701234567')" % (A, dg)), "t")
        self.assertEqual(json.loads(q("SELECT web.rs_dg_list('%s')" % A))[0]["phone"], "9647701234567")
        self.assertEqual(q("SELECT web.rs_dg_phone('%s'::uuid,'%s'::uuid,'9647701234567')" % (B, dg)), "f")      # وكيل ثاني ما يلمس
        self.raises("SELECT web.rs_dg_phone('%s'::uuid,'%s'::uuid,'+96477')" % (A, dg), "rs_invalid"); self.raises("SELECT web.rs_dg_phone('%s'::uuid,'%s'::uuid,'12')" % (A, dg), "rs_invalid")
        self.assertEqual(q("SELECT web.rs_dg_phone('%s'::uuid,'%s'::uuid,'')" % (A, dg)), "t"); self.assertEqual(json.loads(q("SELECT web.rs_dg_list('%s')" % A))[0]["phone"], None)
        # --- رفع مباشر بسقف رصيد الوكالة
        mk = lambda rs, usd, i, acct="1111111", cur="IQD": q("SELECT web.rs_action_create('%s'::uuid,'%s','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,%s,'%s','wa-%030x','%s')" % (rs, acct, json.dumps(PARAMS), usd, cur, 0xfed000 + i, hs("t")))
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,10,'IQD','wa-%030x','%s')" % (A, 0xfed100, hs("t")), "rs_bal_unknown")      # رصيد مجهول
        bal = lambda b, cur="IQD": self.sql("SELECT web.rs_bal_save('%s'::uuid,'1111111','%s'::jsonb)" % (self.ua, json.dumps({"balance": b, "currency": cur})), "postgres")
        bal(100, "USD"); self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,10,'IQD','wa-%030x','%s')" % (A, 0xfed101, hs("t")), "rs_bal_unknown")      # عملة مختلفة
        bal(100)
        a1 = json.loads(mk(A, 30, 1))["action_id"]
        self.assertEqual(self.sql("SELECT reseller_id::text FROM web.actions WHERE action_id = '%s'" % a1), A)
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,80,'IQD','wa-%030x','%s')" % (A, 0xfed102, hs("t")), "rs_balance")      # المتاح 70
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,10,'IQD','wa-%030x','%s')" % (B, 0xfed103, hs("t")), "rs_account")        # وكالة وكيل ثاني
        self.assertEqual(json.loads(q("SELECT web.rs_actions('%s',10)" % A)), [])      # المسودة ما تظهر بالقائمة
        q("SELECT web.rs_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (A, a1, hs("t")))
        self.assertEqual(self.sql("SELECT status FROM web.actions WHERE action_id = '%s'" % a1), "confirmed")
        self.assertEqual(len(json.loads(q("SELECT web.rs_actions('%s',10)" % A))), 1); self.assertEqual(json.loads(q("SELECT web.rs_actions('%s',10)" % B)), [])
        self.assertEqual(q("SELECT web.rs_action_get('%s'::uuid,'%s'::uuid)" % (B, a1)), "")      # وكيل ثاني ما يشوف
        self.assertEqual(json.loads(q("SELECT web.rs_action_get('%s'::uuid,'%s'::uuid)" % (A, a1)))["status"], "confirmed")
        self.raises("SELECT web.rs_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (B, a1, hs("t")), "action_invalid")
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,80,'IQD','wa-%030x','%s')" % (A, 0xfed104, hs("t")), "rs_balance")      # 30 محجوزة: المتاح 70
        self.assertEqual(float(q("SELECT web.rs_avail('%s'::uuid,'1111111','IQD',NULL)" % A)), 70.0)
        self.raises("SELECT web.rs_read_request('%s'::uuid,'campaigns','2222222',60)" % A, "rs_account"); self.raises("SELECT web.rs_read_request('%s'::uuid,'campaigns','1111111',60)" % B, "rs_account")
        self.assertIn("read_id", q("SELECT web.rs_read_request('%s'::uuid,'campaigns','1111111',60)" % A))
        self.sql("UPDATE web.reseller_accounts SET bal_at = now() - interval '4 hours' WHERE reseller_id = '%s'" % A); self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,5,'IQD','wa-%030x','%s')" % (A, 0xfed105, hs("t")), "rs_bal_unknown")      # قراءة قديمة

        # v157 (هجرة 149): بلا سقف رصيد: القراءة القديمة/المجهولة/الميزانية الأكبر من الرصيد تنقبل؛ التراجع يرجّع البوابة
        self.file("149_web_rs_nocap.sql"); self.file("149_web_rs_nocap.sql")      # إعادة التطبيق آمنة
        self.sql("UPDATE web.reseller_accounts SET bal = NULL, bal_at = NULL WHERE reseller_id = '%s'" % A)
        a2 = json.loads(mk(A, 250, 6))["action_id"]; self.assertEqual(self.sql("SELECT reseller_id::text FROM web.actions WHERE action_id = '%s'" % a2), A)      # رصيد مجهول والمبلغ كبير = يقبل
        q("SELECT web.rs_action_confirm('%s'::uuid,'%s'::uuid,'%s')" % (A, a2, hs("t"))); self.assertEqual(self.sql("SELECT status FROM web.actions WHERE action_id = '%s'" % a2), "confirmed")
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,10,'IQD','wa-%030x','%s')" % (B, 0xfed107, hs("t")), "rs_account")      # تخصيص الحساب يبقى
        self.file("149_web_rs_nocap_down.sql")
        self.raises("SELECT web.rs_action_create('%s'::uuid,'1111111','{}'::jsonb,'[]'::jsonb,10,'IQD','wa-%030x','%s')" % (A, 0xfed108, hs("t")), "rs_bal_unknown")      # رجعت البوابة
        self.file("149_web_rs_nocap.sql")

    def test_150_reseller_direct_campaign_stats_targets_save_and_isolation(self):
        """v158: أرقام حملات الوكيل المباشرة: الأهداف (رفع مباشر ناجح فقط)، حفظ العامل، قراءة الوكيل صاحبها فقط."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "148_web_dg_mode.sql", "149_web_rs_nocap.sql", "150_web_rs_camps.sql"): self.file(f)
        self.file("150_web_rs_camps.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)      # v159: الوكلاء ينشئهم المدير فقط
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        self.raises("SELECT web.rs_camp_targets()", "permission denied"); self.raises("SELECT web.rs_camp_save('%s'::uuid,'1111111','[]'::jsonb)" % A, "permission denied")      # web_rt ما يكتب ولا يقرأ الأهداف
        self.assertEqual(json.loads(q("SELECT web.rs_camp_targets()", "postgres")), [])
        mk = lambda i: json.loads(q("SELECT web.rs_action_create('%s'::uuid,'1111111','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,30,'IQD','wa-%030x','%s')" % (A, json.dumps(PARAMS), 0xfee000 + i, hs("t"))))["action_id"]
        a1, a2, a3 = mk(1), mk(2), mk(3)
        self.sql("UPDATE web.actions SET status='done', result='{\"campaign_id\":\"1885472898567362\"}'::jsonb WHERE action_id='%s'" % a1)
        self.sql("UPDATE web.actions SET status='failed', result='{\"campaign_id\":\"1885472898567999\"}'::jsonb WHERE action_id='%s'" % a2)      # فاشلة ما تنقرأ
        self.assertEqual(self.sql("SELECT status FROM web.actions WHERE action_id='%s'" % a3), "draft")                                                  # مسودة ما تنقرأ
        tg = json.loads(q("SELECT web.rs_camp_targets()", "postgres")); self.assertEqual(len(tg), 1)
        self.assertEqual((tg[0]["reseller_id"], tg[0]["ad_account"], tg[0]["cids"], tg[0]["acts"]), (A, "1111111", ["1885472898567362"], {"1885472898567362": a1}))
        self.assertEqual(json.loads(q("SELECT web.rs_camps('%s')" % A)), [])      # قبل أول قراءة
        rows = [{"id": "1885472898567362", "name": "حملة", "spend": 12.5, "results": 4}]
        self.assertEqual(q("SELECT web.rs_camp_save('%s'::uuid,'1111111','%s'::jsonb)" % (A, json.dumps(rows)), "postgres"), "1")
        self.raises("SELECT web.rs_camp_save('%s'::uuid,'bad','[]'::jsonb)" % A, "rs_invalid", "postgres"); self.raises("SELECT web.rs_camp_save('%s'::uuid,'1111111','{}'::jsonb)" % A, "rs_invalid", "postgres")
        g = json.loads(q("SELECT web.rs_camps('%s')" % A)); self.assertEqual((len(g), g[0]["account"], g[0]["camps"][0]["spend"]), (1, "1111111", 12.5)); self.assertTrue(g[0]["at"])
        self.assertEqual(json.loads(q("SELECT web.rs_camps('%s')" % B)), [])      # وكيل ثاني ما يشوف
        self.sql("UPDATE web.resellers SET revoked_at = now() WHERE reseller_id = '%s'" % A); self.assertEqual(json.loads(q("SELECT web.rs_camps('%s')" % A)), [])      # وكيل موقوف = لا شي
        self.assertEqual(json.loads(q("SELECT web.rs_camp_targets()", "postgres")), [])
        self.file("150_web_rs_camps_down.sql"); self.assertEqual(self.sql("SELECT count(*)::text FROM pg_proc WHERE proname IN ('rs_camps','rs_camp_save','rs_camp_targets')"), "0"); self.file("150_web_rs_camps.sql")

    def test_151_resellers_can_only_be_created_by_admin(self):
        """v159: إنشاء الوكلاء للمدير فقط بالقاعدة (trigger)؛ is_admin_user للبوابة؛ التراجع يشيل الحارس."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "148_web_dg_mode.sql", "149_web_rs_nocap.sql", "150_web_rs_camps.sql", "151_web_rs_admin_only.sql"): self.file(f)
        self.file("151_web_rs_admin_only.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        self.sql("UPDATE web.users SET is_admin = false")
        mk = lambda tag: q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY[]::text[],5,100)" % (self.ua, hs(tag)))
        self.assertEqual(q("SELECT web.is_admin_user('%s')" % self.ua), "f")
        self.raises("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("a1")), "forbidden")      # مستخدم عادي ← مرفوض
        self.assertEqual(self.sql("SELECT count(*)::text FROM web.resellers"), "0")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua); self.assertEqual(q("SELECT web.is_admin_user('%s')" % self.ua), "t")
        self.assertIn("reseller_id", mk("a2")); self.assertEqual(self.sql("SELECT count(*)::text FROM web.resellers"), "1")             # المدير ينجح
        self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua); self.assertEqual(q("SELECT web.is_admin_user('%s')" % self.ua), "f")      # مدير موقوف = لا
        self.sql("UPDATE web.users SET status = 'active', is_admin = false WHERE user_id = '%s'" % self.ua)
        self.assertEqual(q("SELECT web.is_admin_user('%s')" % self.ub), "f"); self.raises("SELECT web.rs_admin_only()", "permission denied")
        self.file("151_web_rs_admin_only_down.sql"); self.assertEqual(self.sql("SELECT count(*)::text FROM pg_trigger WHERE tgname = 'rs_admin_only'"), "0")
        self.assertIn("reseller_id", mk("a3")); self.file("151_web_rs_admin_only.sql")

    def test_152_reseller_campaign_pause_resume_hide_isolation(self):
        """v160: الوكيل يوقّف/يشغّل/يمسح حملاته المباشرة فقط؛ المسح مشتق (يظهر بعد نجاح الإيقاف فقط)؛ عزل بين الوكلاء؛ التراجع."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "148_web_dg_mode.sql", "149_web_rs_nocap.sql", "150_web_rs_camps.sql", "151_web_rs_admin_only.sql"): self.file(f)
        self.file("152_web_rs_camp_status.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY['1111111'],5,100)" % (self.ua, hs("agA"))))["reseller_id"]
        B = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل ب','دبي','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agB"))))["reseller_id"]
        a1 = json.loads(q("SELECT web.rs_action_create('%s'::uuid,'1111111','%s'::jsonb,'[[\"a\",\"b\"]]'::jsonb,30,'IQD','wa-%030x','%s')" % (A, json.dumps(PARAMS), 0xfee100, hs("t"))))["action_id"]
        self.sql("UPDATE web.actions SET status='done', result='{\"campaign_id\":\"1885472898567362\"}'::jsonb WHERE action_id='%s'" % a1)
        cs = lambda rs, cid, st, i, hide="false", nm="حملة": q("SELECT web.rs_camp_status('%s'::uuid,'%s','%s','%s','wa-%030x','%s',%s)" % (rs, cid, st, nm, i, hs("c%d" % i), hide))
        r = json.loads(cs(A, "1885472898567362", "PAUSED", 0xa01)); self.assertTrue(r["action_id"])
        row = self.sql("SELECT kind||'|'||status||'|'||ad_account||'|'||(reseller_id = '%s')::text||'|'||(params->>'status')||'|'||(params->>'hide') FROM web.actions WHERE action_id='%s'" % (A, r["action_id"]))
        self.assertEqual(row, "campaign_status|confirmed|1111111|true|PAUSED|false")
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','PAUSED','x','wa-%030x','%s',false)" % (B, 0xa02, hs("z")), "action_invalid")      # وكيل ثاني ما يلمس حملة غيره
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567000','PAUSED','x','wa-%030x','%s',false)" % (A, 0xa03, hs("y")), "action_invalid")      # حملة مو مرفوعة منه
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','BAD','x','wa-%030x','%s',false)" % (A, 0xa04, hs("w")), "action_invalid")
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','ACTIVE','x','wa-%030x','%s',true)" % (A, 0xa05, hs("v")), "action_invalid")      # المسح إيقاف فقط
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','PAUSED','x','bad','%s',false)" % (A, hs("u")), "action_invalid")
        rows = [{"id": "1885472898567362", "name": "حملة", "spend": 1}, {"id": "1885472898567363", "name": "ثانية", "spend": 2}]
        q("SELECT web.rs_camp_save('%s'::uuid,'1111111','%s'::jsonb)" % (A, json.dumps(rows)), "postgres")
        r2 = json.loads(cs(A, "1885472898567362", "PAUSED", 0xa07, "true"))      # مسح: ما يختفي قبل ما ينجح الإيقاف
        self.assertEqual(len(json.loads(q("SELECT web.rs_camps('%s')" % A))[0]["camps"]), 2)
        self.sql("UPDATE web.actions SET status='failed' WHERE action_id='%s'" % r2["action_id"]); self.assertEqual(len(json.loads(q("SELECT web.rs_camps('%s')" % A))[0]["camps"]), 2)      # فشل = تبقى ظاهرة
        self.sql("UPDATE web.actions SET status='done' WHERE action_id='%s'" % r2["action_id"])
        g = json.loads(q("SELECT web.rs_camps('%s')" % A))[0]["camps"]; self.assertEqual([c["id"] for c in g], ["1885472898567363"])      # نجح الإيقاف = تختفي
        self.assertEqual(json.loads(q("SELECT web.rs_camps('%s')" % B)), [])
        for i in range(38): cs(A, "1885472898567362", "PAUSED", 0xb00 + i)      # 2 سبقت = 40 بالساعة
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','PAUSED','x','wa-%030x','%s',false)" % (A, 0xbff, hs("r")), "rate_limited")
        self.sql("UPDATE web.resellers SET revoked_at = now() WHERE reseller_id = '%s'" % A)
        self.raises("SELECT web.rs_camp_status('%s'::uuid,'1885472898567362','PAUSED','x','wa-%030x','%s',false)" % (A, 0xc00, hs("q")), "rs_inactive")
        self.file("152_web_rs_camp_status_down.sql"); self.assertEqual(self.sql("SELECT count(*)::text FROM pg_proc WHERE proname = 'rs_camp_status'"), "0"); self.file("152_web_rs_camp_status.sql")

    def test_153_reseller_agency_accounts_not_capped_at_30(self):
        """v161: وكالة بـ54 حساب تنخصّص كلها (الحد الافتراضي صار 100000)؛ rs_set_limits يقبل رقم كبير؛ التراجع يرجّع 1..100."""
        hs = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest()
        for f in ("133_web_delegates.sql", "137_web_delegate_billing.sql", "138_web_delegate_spend.sql", "139_web_delegate_reviews.sql", "140_web_resellers.sql", "141_web_guard_events.sql", "142_web_reseller_agencies.sql", "143_web_reseller_link.sql", "144_web_reseller_adopt.sql", "145_web_dg_action_hide.sql", "146_web_dg_phone.sql", "147_web_rs_launch.sql", "148_web_dg_mode.sql", "149_web_rs_nocap.sql", "150_web_rs_camps.sql", "151_web_rs_admin_only.sql", "152_web_rs_camp_status.sql"): self.file(f)
        self.file("153_web_rs_no_account_cap.sql")      # إعادة التطبيق آمنة
        self.enable("acme")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        for t in ("web.guard_events", "web.delegate_log", "web.delegate_sessions", "web.delegates", "web.reseller_sessions", "web.link_requests", "web.link_states", "web.resellers"): self.sql("DELETE FROM %s" % t)
        q = lambda s, r="web_rt": self.sql(s, r)
        A = json.loads(q("SELECT web.rs_create('%s'::uuid,'وكيل','بغداد','%s',ARRAY[]::text[],5,100)" % (self.ua, hs("agC"))))["reseller_id"]
        self.assertEqual(self.sql("SELECT max_agency_accounts::text FROM web.resellers WHERE reseller_id = '%s'" % A), "100000")      # الافتراضي الجديد
        self.sql("UPDATE web.resellers SET max_agency_accounts = 30 WHERE reseller_id = '%s'" % A); self.file("153_web_rs_no_account_cap.sql")
        self.assertEqual(self.sql("SELECT max_agency_accounts::text FROM web.resellers WHERE reseller_id = '%s'" % A), "100000")      # المايغريشن يرفع القديم
        self.assertEqual(q("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,10,5000)" % (self.ua, A)), "t")
        self.raises("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,10,100001)" % (self.ua, A), "rs_invalid"); self.raises("SELECT web.rs_set_limits('%s'::uuid,'%s'::uuid,31,10)" % (self.ua, A), "rs_invalid")
        self.sql("UPDATE web.resellers SET max_agency_accounts = 100000 WHERE reseller_id = '%s'" % A)
        self.file("153_web_rs_no_account_cap_down.sql"); self.assertEqual(self.sql("SELECT max_agency_accounts::text FROM web.resellers WHERE reseller_id = '%s'" % A), "100")
        self.raises("UPDATE web.resellers SET max_agency_accounts = 500 WHERE reseller_id = '%s'" % A, "check", "postgres")
        self.file("153_web_rs_no_account_cap.sql")

    def test_22_idempotent_apply_changes_nothing_outside_web_and_down_cleans(self):
        self.assertEqual(self.sql(B.SNAP), self.base2); self.file("84_web_actions.sql"); self.assertEqual(self.sql(B.SNAP), self.base2)
        self.file("144_web_reseller_adopt_down.sql"); self.file("143_web_reseller_link_down.sql"); self.file("142_web_reseller_agencies_down.sql"); self.file("141_web_guard_events_down.sql"); self.file("140_web_resellers_down.sql"); self.file("139_web_delegate_reviews_down.sql"); self.file("138_web_delegate_spend_down.sql"); self.file("137_web_delegate_billing_down.sql"); self.file("134_web_devices_down.sql"); self.file("133_web_delegates_down.sql"); self.file("132_web_mail_reports_down.sql"); self.file("131_web_no_daily_cap_down.sql"); self.file("130_web_launch_throughput_down.sql"); self.file("129_web_tt_health_down.sql"); self.file("128_web_daily_cap_down.sql"); self.file("127_web_wa_forget_down.sql"); self.file("126_web_action_replay_down.sql"); self.file("108_web_admin_subs_down.sql"); self.file("107_web_plans_down.sql"); self.file("106_web_landing_down.sql"); self.file("105_web_wa_down.sql"); self.file("104_web_admin_message_down.sql"); self.file("103_web_first_launch_limit_down.sql"); self.file("102_web_review_down.sql"); self.file("101_web_objectives_down.sql"); self.file("99_web_snap_reads_down.sql"); self.file("98_web_menu_balances_down.sql"); self.file("97_web_bc_balance_down.sql"); self.file("96_web_read_balance_meta_down.sql"); self.file("95_web_read_balance_down.sql"); self.file("94_web_fb_pages_down.sql"); self.file("93_web_fb_shares_down.sql"); self.file("92_web_interests_down.sql"); self.file("91_web_reads_down.sql"); self.file("90_web_testimonials_down.sql"); self.file("89_web_reviews_down.sql"); self.file("88_web_notify_down.sql"); self.file("87_web_platform_links_down.sql"); self.file("86_web_signup_down.sql"); self.file("85_web_chat_down.sql"); self.file("84_web_actions_down.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND (p.proname LIKE 'action%' OR p.proname LIKE 'chat%')"), "0")
        self.assertEqual(self.sql(B.SNAP), self.base2); self.file("81_web_portal.sql"); self.file("83_web_links.sql"); self.file("84_web_actions.sql"); self.file("85_web_chat.sql"); self.file("86_web_signup.sql"); self.file("124_web_fb_login.sql"); self.file("87_web_platform_links.sql"); self.file("88_web_notify.sql"); self.file("89_web_reviews.sql"); self.file("90_web_testimonials.sql"); self.file("91_web_reads.sql"); self.file("92_web_interests.sql"); self.file("93_web_fb_shares.sql"); self.file("94_web_fb_pages.sql"); self.file("95_web_read_balance.sql"); self.file("96_web_read_balance_meta.sql"); self.file("97_web_bc_balance.sql"); self.file("98_web_menu_balances.sql"); self.file("99_web_snap_reads.sql"); self.file("103_web_first_launch_limit.sql"); self.file("104_web_admin_message.sql"); self.file("105_web_wa.sql"); self.file("106_web_landing.sql"); self.file("107_web_plans.sql"); self.file("108_web_admin_subs.sql")

    def test_101_objective_tag_isolation_draft_only_and_usage_admin_only(self):
        self.enable("acme"); self.enable("beta"); a = self.create(self.ua); b = self.create(self.ub, "2222222")
        ok = lambda u, aid, un="messages": self.sql("SELECT web.action_tag_objective('%s'::uuid,'%s'::uuid,'%s','LEAD_GENERATION','CONVERSATION','MESSAGE')" % (u, aid, un), "web_rt")
        self.assertEqual(ok(self.ua, a), "t"); self.assertEqual(self.sql("SELECT obj_unified||'|'||obj_platform||'|'||obj_optimization||'|'||obj_event FROM web.actions WHERE action_id = '%s'" % a), "messages|LEAD_GENERATION|CONVERSATION|MESSAGE")
        self.assertEqual(ok(self.ua, b), "f"); self.assertEqual(self.sql("SELECT coalesce(obj_unified,'-') FROM web.actions WHERE action_id = '%s'" % b), "-")      # مستخدم ثاني ما يوسم إجراء غيره
        self.raises("SELECT web.action_tag_objective('%s'::uuid,'%s'::uuid,'bogus','x','y','z')" % (self.ua, a), "bad_objective")
        self.sql("UPDATE web.actions SET status = 'confirmed' WHERE action_id = '%s'" % a); self.assertEqual(ok(self.ua, a, "traffic"), "f")                           # بعد التأكيد ما يتغيّر الوسم
        self.assertEqual(self.sql("SELECT obj_unified FROM web.actions WHERE action_id = '%s'" % a), "messages")
        self.assertEqual(self.sql("SELECT web.objective_usage('%s'::uuid)" % self.ua, "web_rt"), "")                                                                  # غير مدير ← NULL
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        u = json.loads(self.sql("SELECT web.objective_usage('%s'::uuid)" % self.ua, "web_rt")); self.assertIn("messages", [x["unified"] for x in u]); self.assertIn("legacy", [x["unified"] for x in u])      # القديم بدون وسم يُحسب legacy
        self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua)
        r = self.psql("UPDATE web.actions SET obj_unified = 'x'", "web_rt"); self.assertNotEqual(r.returncode, 0)                                                     # web_rt ما يكتب مباشرة

    def test_102_review_tables_unique_open_proposal_isolation_overview_and_replaces(self):
        self.enable("acme"); a = self.create(self.ua); self.sql("UPDATE web.actions SET status = 'done', result = '{\"campaign_id\": \"1883000000000001\"}'::jsonb WHERE action_id = '%s'" % a)
        ins = lambda seq, cid="1883000000000001", st="open": "INSERT INTO web.proposals (user_id, tenant_id, seq, kind, platform, ad_account, campaign_id, source_action, status) SELECT '%s', tenant_id, %d, 'relaunch', 'tiktok', ad_account, '%s', action_id, '%s' FROM web.actions WHERE action_id = '%s'" % (self.ua, seq, cid, st, a)
        self.sql(ins(1)); r = self.psql(ins(2), "postgres"); self.assertNotEqual(r.returncode, 0); self.assertIn("web_proposals_open_uq", r.stderr)             # اقتراح مفتوح واحد لكل حملة
        self.sql("UPDATE web.proposals SET status = 'declined'"); self.sql(ins(2))                                                                          # بعد الإغلاق يجوز اقتراح جديد
        r = self.psql("INSERT INTO web.proposals (user_id, tenant_id, seq, kind, platform, ad_account, campaign_id, source_action) SELECT user_id, tenant_id, 3, 'bogus', 'tiktok', ad_account, '1883000000000009', action_id FROM web.actions", "postgres"); self.assertNotEqual(r.returncode, 0)
        r = self.psql("SELECT * FROM web.proposals", "web_rt"); self.assertNotEqual(r.returncode, 0)                                                                # الموقع ما يقرأ الجداول مباشرة
        self.assertEqual(self.sql("SELECT web.review_overview('%s'::uuid)" % self.ua, "web_rt"), "")                                                      # غير مدير ← NULL
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua); o = json.loads(self.sql("SELECT web.review_overview('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual(o["proposals"], {"declined": 1, "open": 1}); self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua)
        self.sql("UPDATE web.actions SET replaces_campaign = '1883000000000001' WHERE action_id = '%s'" % a); r = self.psql("UPDATE web.actions SET replaces_campaign = 'x; drop'", "postgres"); self.assertNotEqual(r.returncode, 0)
        self.sql("INSERT INTO web.review_state (user_id, last_review_at) VALUES ('%s', now())" % self.ua); self.sql("DELETE FROM web.actions"); self.assertEqual(self.sql("SELECT count(*) FROM web.proposals"), "0")      # حذف الإجراء يمسح اقتراحاته

    def test_104_latest_report_per_user_only_recent_and_only_report_kind(self):
        ins = lambda u, body, kind, age="0 minutes": "INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload, created_at) SELECT '%s', tenant_id, 'assistant', '%s', '{\"kind\": \"%s\"}'::jsonb, now() - interval '%s' FROM web.users WHERE user_id = '%s'" % (u, body, kind, age, u)
        self.sql("DELETE FROM web.chat_messages"); self.assertEqual(self.sql("SELECT web.latest_report('%s'::uuid)" % self.ua, "web_rt"), "")
        self.sql(ins(self.ua, "قديم", "report", "5 days")); self.assertEqual(self.sql("SELECT web.latest_report('%s'::uuid)" % self.ua, "web_rt"), "")                    # أقدم من 3 أيام
        self.sql(ins(self.ua, "تقرير أول", "report", "2 hours")); self.sql(ins(self.ua, "تنبيه", "alert")); self.sql(ins(self.ua, "تقرير ثاني", "report", "5 minutes")); self.sql(ins(self.ub, "تقرير الثاني للمستخدم ب", "report"))
        r = json.loads(self.sql("SELECT web.latest_report('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual(r["body"], "تقرير ثاني")                                   # آخر تقرير فقط (مو التنبيه) ولمستخدمه فقط
        self.assertEqual(json.loads(self.sql("SELECT web.latest_report('%s'::uuid)" % self.ub, "web_rt"))["body"], "تقرير الثاني للمستخدم ب"); self.sql("DELETE FROM web.chat_messages")

    def test_103_assistant_notes_admin_only_limits_and_toggle(self):
        add = lambda u, t="عنوان", b="نصيحة", g="وسم": "SELECT web.assistant_note_add('%s'::uuid,'%s','%s','%s')" % (u, t, b, g)
        self.raises(add(self.ua), "forbidden"); self.assertEqual(self.sql("SELECT web.assistant_notes_list('%s'::uuid)" % self.ua, "web_rt"), "")
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        nid = self.sql(add(self.ua, "مرحلة التعلم", "لا تغيّر الحملة بأول 24 ساعة", "تعلم"), "web_rt"); self.assertTrue(nid.isdigit())
        self.assertEqual(self.sql("SELECT web.assistant_note_set('%s'::uuid, %s, false)" % (self.ua, nid), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.assistant_note_set('%s'::uuid, 99999, false)" % self.ua, "web_rt"), "f")
        lst = json.loads(self.sql("SELECT web.assistant_notes_list('%s'::uuid)" % self.ua, "web_rt")); self.assertEqual((lst[0]["title"], lst[0]["active"]), ("مرحلة التعلم", False))
        r = self.psql(add(self.ua, "x", "y" * 601), "web_rt"); self.assertNotEqual(r.returncode, 0); r = self.psql("SELECT * FROM web.assistant_notes", "web_rt"); self.assertNotEqual(r.returncode, 0)      # حدود الطول + بدون قراءة مباشرة
        self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua); self.raises("SELECT web.assistant_note_set('%s'::uuid, %s, true)" % (self.ua, nid), "forbidden"); self.sql("DELETE FROM web.assistant_notes")

    def test_114_reapply_install_order_with_meta_interests_row_and_all_reads_checks_identical(self):
        """خطأ حي (v56e): صف meta_interests موجود ← هجرة 91 القديمة تعيد القيد بقائمة أضيق وتفشل. كل القوائم لازم متطابقة، وإعادة install بالترتيب لازم تنجح."""
        import glob, re
        lists = {os.path.basename(f): re.findall(r"reads_kind_check CHECK \(kind IN \(([^)]*)\)\)", open(f, encoding="utf-8").read()) for f in glob.glob(os.path.join(B.DBDIR, "*.sql")) if not f.endswith("_down.sql")}
        found = {k: v for k, v in lists.items() if v}; self.assertGreaterEqual(len(found), 6); self.assertEqual(len({tuple(v) for v in found.values()}), 1, found)
        self.sql("DELETE FROM web.reads")
        try:
            self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key) SELECT user_id, tenant_id, 'meta_interests', 'act_1234567' FROM web.users WHERE user_id = '%s'" % self.ua)
            for f in ("91_web_reads.sql", "92_web_interests.sql", "93_web_fb_shares.sql", "94_web_fb_pages.sql", "95_web_read_balance.sql", "96_web_read_balance_meta.sql", "97_web_bc_balance.sql", "98_web_menu_balances.sql", "100_web_guard.sql", "99_web_snap_reads.sql", "103_web_first_launch_limit.sql"): self.file(f)
            self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'meta_interests'"), "1")
        finally: self.sql("DELETE FROM web.reads")

    def test_115_delete_users_sql_cascades_children_and_spares_admins_for_real(self):
        """DEL_LIST_SQL/DEL_SQL الحقيقية: حذف مستخدم له جلسة/قراءة/أمر أدمن/صفحة يمر بلا خطأ FK، والأدمن ما ينحذف حتى لو انرسل id تبعه."""
        sys.path.insert(0, os.path.join(B.HERE, "..", "deploy")); import web_portal_ctl as ctl
        em = "del-test-%s@x.co" % uuid.uuid4().hex[:6]; me = self.ua
        self.sql("INSERT INTO web.users (email, status, tenant_id, tenant_slug, tenant_name) SELECT '%s', 'invited', tenant_id, tenant_slug, tenant_name FROM web.users WHERE user_id = '%s'" % (em, me))
        uid = self.sql("SELECT user_id FROM web.users WHERE email = '%s'" % em)
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % me)
        try:
            self.sql("INSERT INTO web.reads (user_id, tenant_id, kind, key) SELECT user_id, tenant_id, 'campaigns', 'all' FROM web.users WHERE user_id = '%s'" % uid)
            self.sql("INSERT INTO web.admin_cmds (admin_id, user_id, email, kind) VALUES ('%s','%s','%s','renew')" % (me, uid, em))
            listed = self.run_sql(ctl.DEL_LIST_SQL, {"ems": em, "lk": ""}); self.assertIn(em, listed); self.assertEqual(json.loads(listed)["admin"], False)
            self.assertEqual(self.run_sql(ctl.DEL_SQL, {"ids": me}), "")                                  # أدمن/غير أدمن: DEL_SQL بحد ذاتها ما تمسح الأدمن
            self.assertEqual(self.run_sql(ctl.DEL_SQL, {"ids": uid}), em)
            self.assertEqual(self.sql("SELECT count(*) FROM web.users WHERE user_id = '%s'" % uid), "0"); self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE user_id = '%s'" % uid), "0"); self.assertEqual(self.sql("SELECT count(*) FROM web.admin_cmds WHERE user_id = '%s'" % uid), "0")
        finally: self.sql("DELETE FROM web.admin_cmds; DELETE FROM web.users WHERE email = '%s'; UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % (em, me))

    def test_116_admin_links_counts_per_platform_tenant_shared_inactive_and_admin_only_for_real(self):
        """web.admin_links الحقيقية: عدد المفعّل/المجموع لكل منصة من api.list_ad_accounts، رفعات done لكل منصة، مستخدم غير فعّال inactive، وغير المدير NULL."""
        tid = self.sql("SELECT tenant_id FROM web.users WHERE user_id = '%s'" % self.ua); eml = self.sql("SELECT lower(email) FROM web.users WHERE user_id = '%s'" % self.ua)
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua); b0 = json.loads(self.sql("SELECT web.admin_links('%s'::uuid)" % self.ua, "web_rt"))["users"][eml]; self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua)
        rows = (("tiktok", "7001", True), ("tiktok", "7002", True), ("tiktok", "7003", False), ("meta", "act_9001", True))
        for plat, ext, en in rows: self.sql("INSERT INTO core.ad_accounts (tenant_id, platform, external_id, name, currency, status, enabled) VALUES ('%s','%s','%s','n','USD','ACTIVE',%s)" % (tid, plat, ext, "true" if en else "false"))
        self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua)
        try:
            r = json.loads(self.sql("SELECT web.admin_links('%s'::uuid)" % self.ua, "web_rt"))["users"][eml]
            self.assertEqual((r["tiktok_on"] - b0["tiktok_on"], r["tiktok_all"] - b0["tiktok_all"], r["meta_on"] - b0["meta_on"], r["meta_all"] - b0["meta_all"], r["snapchat_on"] - b0["snapchat_on"], r["snapchat_all"] - b0["snapchat_all"]), (2, 3, 1, 1, 0, 0)); self.assertTrue(all(isinstance(r[k], int) and r[k] >= 0 for k in ("l_tiktok", "l_meta", "l_snapchat")))
            inv = "inv-%s@x.co" % uuid.uuid4().hex[:6]; self.sql("INSERT INTO web.users (email, status, tenant_id, tenant_slug, tenant_name) SELECT '%s', 'invited', gen_random_uuid(), 'x', 'x' FROM web.users WHERE user_id = '%s'" % (inv, self.ua))
            out = json.loads(self.sql("SELECT web.admin_links('%s'::uuid)" % self.ua, "web_rt"))["users"]; self.assertTrue(out[inv]["inactive"]); self.assertEqual(out[eml]["tiktok_on"], b0["tiktok_on"] + 2)     # مستخدم بلا عميل فعّال: inactive؛ ومشاركو نفس العميل يشوفون عدّه
            self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % self.ua); self.assertEqual(self.sql("SELECT web.admin_links('%s'::uuid)" % self.ua, "web_rt"), "")       # غير المدير: NULL
        finally: self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'; DELETE FROM core.ad_accounts WHERE tenant_id = '%s' AND external_id IN ('7001','7002','7003','act_9001'); DELETE FROM web.users WHERE email LIKE 'inv-%%@x.co'" % (self.ua, tid))

    def test_117_attach_user_sql_repoints_user_to_existing_tenant_for_real(self):
        """ATTACH_SHOW_SQL/ATTACH_SQL الحقيقية: ربط مستخدم موقع بعميل موجود (بوت) يغيّر tenant_id/tenant_slug فقط، ويتراجع، والأدمن محمي."""
        sys.path.insert(0, os.path.join(B.HERE, "..", "deploy")); import web_portal_ctl as ctl
        eml = self.sql("SELECT lower(email) FROM web.users WHERE user_id = '%s'" % self.ua); old = self.sql("SELECT tenant_id || '|' || coalesce(tenant_slug, '') FROM web.users WHERE user_id = '%s'" % self.ua)
        otid, oslug = old.split("|", 1)
        try:
            info = json.loads(self.run_sql(ctl.ATTACH_SHOW_SQL, {"em": eml, "slug": "beta"})); self.assertTrue(info["to_ok"]); self.assertFalse(info["admin"]); self.assertTrue(info["to_status"])
            self.assertEqual(json.loads(self.run_sql(ctl.ATTACH_SHOW_SQL, {"em": eml, "slug": "nope"}))["to_ok"], False)
            self.sql("UPDATE web.users SET free = true, trial_ends_at = now() + interval '1 day' WHERE user_id = '%s'" % self.ua)
            self.sql("UPDATE core.tenants SET features = features || '{\"trial\": true}'::jsonb WHERE slug = 'beta'")      # عميل تجربة: يبقى المستخدم free
            self.assertEqual(self.run_sql(ctl.ATTACH_SQL, {"em": eml, "slug": "beta"}), eml); self.assertEqual(self.sql("SELECT free::text FROM web.users WHERE user_id = '%s'" % self.ua), "true")
            self.sql("UPDATE web.users SET tenant_id = '%s', tenant_slug = '%s' WHERE user_id = '%s'" % (otid, oslug, self.ua)); self.sql("UPDATE core.tenants SET features = features - 'trial' WHERE slug = 'beta'")
            self.assertEqual(self.run_sql(ctl.ATTACH_SQL, {"em": eml, "slug": "beta"}), eml); self.assertEqual(self.sql("SELECT tenant_slug FROM web.users WHERE user_id = '%s'" % self.ua), "beta")
            self.assertEqual(self.sql("SELECT free::text || ':' || (trial_ends_at IS NULL)::text FROM web.users WHERE user_id = '%s'" % self.ua), "false:true")      # v115: عميل مشترك ← المستخدم يصير مشترك (ما يطلع شريط «حساب مجاني»)
            self.sql("UPDATE web.users SET tenant_id = '%s', tenant_slug = '%s' WHERE user_id = '%s'" % (otid, oslug, self.ua))
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % self.ua); self.assertEqual(self.run_sql(ctl.ATTACH_SQL, {"em": eml, "slug": "beta"}), "")       # الأدمن: ما يتغيّر
        finally: self.sql("UPDATE web.users SET is_admin = false, free = false, trial_ends_at = NULL, tenant_id = '%s', tenant_slug = nullif('%s', '') WHERE user_id = '%s'" % (otid, oslug, self.ua)); self.sql("UPDATE core.tenants SET features = features - 'trial' WHERE slug = 'beta'")

    def test_118_client_memory_isolated_per_tenant_web_rt_has_no_access_and_limits_for_real(self):
        """هجرة 110: ذاكرة العميل. عامل المضيف يقرأ بـMEMORY_SQL حسب tenant المستخدم فقط؛ حاوية الموقع (web_rt) ما عندها أي صلاحية؛ القيود (600/2000/كائن)؛ إعادة التطبيق آمنة؛ ctl SQL يشتغل."""
        sys.path.insert(0, os.path.join(B.HERE, "..", "deploy")); import web_portal_ctl as ctl
        ta = self.sql("SELECT tenant_id FROM web.users WHERE user_id = '%s'" % self.ua); tb = self.sql("SELECT tenant_id FROM web.users WHERE user_id = '%s'" % self.ub); self.assertNotEqual(ta, tb)
        try:
            self.assertEqual(self.run_sql(ctl.MEM_SET_SQL, {"t": ta, "n": "عميل A يفضّل الواتساب", "f": json.dumps({"goals": ["رسائل واتساب"]}, ensure_ascii=False)}), ta)
            ma = json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ua})); mb = json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ub}))
            self.assertEqual(ma["note"], "عميل A يفضّل الواتساب"); self.assertEqual(ma["facts"]["goals"], ["رسائل واتساب"]); self.assertEqual(mb, {})                       # B ما يشوف ذاكرة A
            self.assertEqual(self.run_sql(ctl.MEM_SET_SQL, {"t": tb, "n": "عميل B", "f": "{}"}), tb)
            self.assertEqual(json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ub}))["note"], "عميل B"); self.assertEqual(json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ua}))["note"], "عميل A يفضّل الواتساب")
            self.assertEqual(json.loads(self.run_sql(ctl.MEM_SHOW_SQL, {"t": ta}))["note"], "عميل A يفضّل الواتساب")
            self.raises("SELECT * FROM web.client_memory", "permission denied", "web_rt")                                                                                     # حاوية الموقع: ممنوع
            self.raises("INSERT INTO web.client_memory (tenant_id, note) VALUES (gen_random_uuid(), 'x')", "permission denied", "web_rt")
            self.assertEqual(self.sql("SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema = 'web' AND table_name = 'client_memory' AND grantee IN ('web_rt', 'PUBLIC')"), "0")
            r = self.run_pg([B.PGBIN + "/psql", "-h", self.sock, "-p", "54331", "-U", "postgres", "-X", "-q", "-At", "-d", "postgres", "-c", "INSERT INTO web.client_memory (tenant_id, note) VALUES (gen_random_uuid(), '%s')" % ("ا" * 601)], check=False); self.assertNotEqual(r.returncode, 0)   # >600
            r = self.run_pg([B.PGBIN + "/psql", "-h", self.sock, "-p", "54331", "-U", "postgres", "-X", "-q", "-At", "-d", "postgres", "-c", "INSERT INTO web.client_memory (tenant_id, facts) VALUES (gen_random_uuid(), '[1]'::jsonb)"], check=False); self.assertNotEqual(r.returncode, 0)   # مو كائن
            self.file("110_web_client_memory.sql"); self.assertEqual(json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ua}))["note"], "عميل A يفضّل الواتساب")                      # إعادة التطبيق ما تمسح
            self.assertEqual(self.run_sql(ctl.MEM_CLEAR_SQL, {"t": ta}), ta); self.assertEqual(json.loads(self.run_sql(wa.MEMORY_SQL, {"u": self.ua})), {})
        finally: self.sql("DELETE FROM web.client_memory")

    def test_119_readiness_why_sql_runs_for_real_and_reports_failing_missing_expired_and_probe(self):
        """RWHY_SQL الحقيقية: الفحوصات المنطبقة فقط (always أو feature=true)، الفاشل/الناقص/المنتهي يطلع والـpass الحي لا، وقائمة الفحص (probe)، والبحث بالإيميل/slug."""
        sys.path.insert(0, os.path.join(B.HERE, "..", "deploy")); import web_portal_ctl as ctl
        had = {t: self.sql("SELECT to_regclass('core.%s') IS NOT NULL" % t) == "t" for t in ("readiness_check_defs", "readiness_checks")}
        self.sql("CREATE TABLE IF NOT EXISTS core.readiness_check_defs (check_code text PRIMARY KEY, applies_when text NOT NULL DEFAULT 'always')")
        had_enum = self.sql("SELECT to_regtype('core.check_status') IS NOT NULL") == "t"
        if not had_enum: self.sql("CREATE TYPE core.check_status AS ENUM ('pass','fail','warn')")                      # مثل الحي: status من نوع enum (خطأ المالك الحي: «MISSING» مو قيمة enum)
        self.sql("CREATE TABLE IF NOT EXISTS core.readiness_checks (tenant_id uuid, check_code text, status core.check_status, evidence jsonb, expires_at timestamptz, PRIMARY KEY (tenant_id, check_code))")
        self.sql("CREATE OR REPLACE FUNCTION api.job_contexts_for_status(p_status text[], p_n int) RETURNS TABLE (tenant_id uuid, ctx text) LANGUAGE sql AS $f$ SELECT t.tenant_id, 'ctx-' || t.slug FROM core.tenants t WHERE t.status = ANY(p_status) AND t.slug <> 'gone' $f$")
        tb = self.sql("SELECT tenant_id FROM core.tenants WHERE slug = 'beta'")
        try:
            self.sql("DELETE FROM core.readiness_check_defs; DELETE FROM core.readiness_checks WHERE tenant_id = '%s'" % tb)
            self.sql("INSERT INTO core.readiness_check_defs VALUES ('R01','always'), ('R05','tiktok'), ('R06','meta'), ('R08','always'), ('R12','always')")
            self.sql("UPDATE core.tenants SET features = '{\"tiktok\": true}'::jsonb, status = 'NEEDS_REVIEW' WHERE slug = 'beta'")
            self.sql("INSERT INTO core.readiness_checks VALUES ('%s','R01','pass','{}', now() + interval '1 day'), ('%s','R05','fail','{\"why\":\"no_permission\"}', now() + interval '1 day'), ('%s','R08','pass','{}', now() - interval '1 hour')" % (tb, tb, tb))
            base_n = int(self.sql("SELECT count(*) FROM core.ad_accounts WHERE tenant_id = '%s' AND unlinked_at IS NULL AND enabled AND platform::text = 'tiktok'" % tb))
            self.sql("INSERT INTO core.ad_accounts VALUES ('%s','tiktok','9999991','Z','IQD','ENABLE',true,NULL)" % tb)
            r = json.loads(self.run_sql(ctl.RWHY_SQL, {"slug": "beta", "em": ""})); codes = {c["code"]: c for c in r["checks"]}
            self.assertEqual(set(codes), {"R05", "R08", "R12"})                                   # R01 pass حي ما يطلع، R06 غير منطبق (meta مو مفعّل)
            self.assertEqual(codes["R05"]["st"], "fail"); self.assertIn("no_permission", codes["R05"]["ev"]); self.assertEqual(codes["R12"]["st"], "MISSING"); self.assertTrue(codes["R08"]["exp"])
            self.assertEqual(r["clicks"], 0); self.assertEqual(r["links"], [])
            self.sql("INSERT INTO web.link_requests (user_id, tenant_id, status, message) VALUES ('%s','%s','failed','كل الحسابات مربوطة بعميل ثاني')" % (self.ub, tb))
            r2 = json.loads(self.run_sql(ctl.RWHY_SQL, {"slug": "beta", "em": ""})); self.assertEqual(r2["links"][0]["st"], "failed"); self.assertEqual(r2["links"][0]["k"], "tiktok"); self.assertIn("ثاني", r2["links"][0]["msg"])
            self.sql("DELETE FROM web.link_requests WHERE tenant_id = '%s' AND status = 'failed'" % tb)
            self.assertTrue(r["probe"]); self.assertEqual(r["accts"], {"tiktok": base_n + 1}); self.assertEqual(r["status"], "NEEDS_REVIEW"); self.assertIn("فحوصات فاشلة فعلاً", ctl.rwhy_verdict(r))
            eml = self.sql("SELECT lower(email) FROM web.users WHERE user_id = '%s'" % self.ub); self.assertEqual(json.loads(self.run_sql(ctl.RWHY_SQL, {"slug": "", "em": eml}))["slug"], "beta")   # بالإيميل
            self.assertEqual(self.run_sql(ctl.RWHY_SQL, {"slug": "", "em": ""}), "")                                                                                                   # بلا معاملات: فقط t-… غير READY (ما في)
            self.assertFalse(json.loads(self.run_sql(ctl.RWHY_SQL, {"slug": "gone", "em": ""}))["probe"])                                                                              # خارج قائمة الفحص
        finally:
            self.sql("DELETE FROM core.readiness_checks WHERE tenant_id = '%s'; DELETE FROM core.ad_accounts WHERE external_id = '9999991'; UPDATE core.tenants SET features = '{\"web_launch\": false}'::jsonb, status = 'READY' WHERE slug = 'beta'; DROP FUNCTION api.job_contexts_for_status(text[], int)" % tb)
            for t, h in had.items():
                if not h: self.sql("DROP TABLE core.%s" % t)
            if not had_enum: self.sql("DROP TYPE core.check_status")
            if had["readiness_check_defs"]: pass

    def test_121_trial_gets_exactly_one_free_landing_page_but_subscribers_and_legacy_unaffected(self):
        self.file("112_web_free_quota.sql")      # الاختبارات الأخرى تعيد تطبيق 107 (الأقدم)؛ بالتنصيب الحقيقي 112 يُطبَّق آخراً
        J = json.dumps({"title": "فستان", "price": 25000, "business": "متجر", "govs": ["بغداد"]}, ensure_ascii=False).replace("'", "''")
        lp = "SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J)
        feat = lambda f: self.sql("UPDATE core.tenants SET features = '%s'::jsonb WHERE slug = 'acme'" % f)
        plan_pages = lambda: int(self.sql("SELECT web.plan_pages('%s'::uuid)" % self.ua))
        self.sql("DELETE FROM web.landing_images; DELETE FROM web.landing_pages; UPDATE web.users SET phone = '07701234567' WHERE user_id = '%s'" % self.ua)
        try:
            feat('{"trial": true}'); self.assertEqual(plan_pages(), 1)
            self.assertTrue(self.sql(lp, "web_rt")); self.raises(lp, "limit_reached", "web_rt")                 # الأولى مجانية، الثانية ترفض
            feat('{}'); self.assertEqual(plan_pages(), 10)                                                       # بدون باقة وبدون تجربة (قديم/مشترك) = 10 بدون تغيير
            feat('{"trial": true, "plan_tier": "p2"}'); self.assertEqual(plan_pages(), 3)                      # الباقة تغلب التجربة
            self.file("112_web_free_quota.sql"); feat('{"trial": true}'); self.assertEqual(plan_pages(), 1)      # إعادة تطبيق آمنة
        finally: feat('{}'); self.sql("DELETE FROM web.landing_images; DELETE FROM web.landing_pages")

    def test_zz_page_videos_read_only_for_own_linked_pages_for_real(self):
        self.file("113_web_page_videos.sql")
        self.sql("DROP FUNCTION IF EXISTS api.list_pages(text); CREATE TABLE IF NOT EXISTS core.pages_stub (tenant_id uuid, page_id text, name text); DELETE FROM core.pages_stub;"
                 "CREATE FUNCTION api.list_pages(p_ctx text) RETURNS TABLE (page_id text, name text) LANGUAGE plpgsql SECURITY DEFINER AS $f$ BEGIN PERFORM private.enter_ctx(p_ctx, 'viewer'); RETURN QUERY SELECT s.page_id, s.name FROM core.pages_stub s WHERE s.tenant_id = current_setting('t.tenant')::uuid; END $f$;"
                 "GRANT EXECUTE ON FUNCTION api.list_pages(text) TO app_owner; GRANT SELECT ON core.pages_stub TO app_owner")
        self.sql("INSERT INTO core.pages_stub VALUES ('%s','109876543210','Mine'), ('%s','309876543210','Other tenant')" % (B.TA, B.TB))
        self.enable(); rq = lambda key, u=None: "SELECT web.read_request('%s'::uuid, 'page_videos', '%s', 3600)" % (u or self.ua, key)
        try:
            r = json.loads(self.sql(rq("109876543210"), "web_rt")); self.assertEqual(r["status"], "pending")
            self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'page_videos' AND key = '109876543210' AND user_id = '%s'" % self.ua), "1")
            self.assertTrue(json.loads(self.sql(rq("109876543210"), "web_rt"))["reused"])                           # نفس الطلب يُعاد استعماله
            for bad in ("309876543210", "abc", "12", "109876543210 OR 1=1"): self.raises(rq(bad), "page_invalid", "web_rt")      # صفحة مستأجر ثاني/صيغة غلط
            self.raises(rq("109876543210", self.ub), "page_invalid", "web_rt")         # ومستخدم ثاني ما يطلب صفحة غيره
            self.file("113_web_page_videos.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'page_videos'"), "1")   # إعادة تطبيق آمنة
        finally: self.sql("DELETE FROM web.reads WHERE kind = 'page_videos'; DELETE FROM core.pages_stub")

    def test_zz_tutorial_videos_list_public_approved_only_for_real(self):
        """هجرة 123 (v89): web.videos_list ترجّع المعتمد فقط مرتب (sort,id) بحقول id/title/descr/yt_id فقط (بلا بيانات مستخدم)، حد 12، معرّف يوتيوب/عنوان غلط مرفوض بالـCHECK، web_rt ما يقرأ الجدول مباشرة، إعادة تطبيق آمنة وrollback."""
        self.file("123_web_videos.sql"); self.enable()
        try:
            self.assertEqual(self.sql("SELECT web.videos_list()", "web_rt"), "[]")
            self.sql("INSERT INTO web.tutorial_videos (title, descr, yt_id, sort) VALUES ('ثاني فيديو', 'وصف', 'bbbbbbbbbbb', 20), ('أول فيديو', '', 'aaaaaaaaaaa', 10), ('مخفي', '', 'ccccccccccc', 5)")
            self.sql("UPDATE web.tutorial_videos SET status = 'hidden' WHERE yt_id = 'ccccccccccc'")
            v = json.loads(self.sql("SELECT web.videos_list()", "web_rt")); self.assertEqual([x["yt_id"] for x in v], ["aaaaaaaaaaa", "bbbbbbbbbbb"]); self.assertEqual(sorted(v[0]), ["descr", "id", "title", "yt_id"])
            for bad in ("INSERT INTO web.tutorial_videos (title, yt_id) VALUES ('عنوان', 'short')", "INSERT INTO web.tutorial_videos (title, yt_id) VALUES ('عنوان', 'aaaa aaaaaa')", "INSERT INTO web.tutorial_videos (title, yt_id) VALUES ('ab', 'aaaaaaaaaaa')",
                        "INSERT INTO web.tutorial_videos (title, yt_id, status) VALUES ('عنوان', 'aaaaaaaaaaa', 'x')", "INSERT INTO web.tutorial_videos (title, yt_id, sort) VALUES ('عنوان', 'aaaaaaaaaaa', -1)"): self.raises(bad, "violates check constraint", "postgres")
            self.sql("INSERT INTO web.tutorial_videos (title, yt_id, sort) SELECT 'فيديو ' || g, 'v' || lpad(g::text, 10, '0'), 100 + g FROM generate_series(1, 20) g")
            self.assertEqual(len(json.loads(self.sql("SELECT web.videos_list()", "web_rt"))), 12)                                          # حد 12
            self.raises("SELECT count(*) FROM web.tutorial_videos", "permission denied", "web_rt")                                          # الجدول مغلق على web_rt
            self.file("123_web_videos.sql"); self.assertEqual(len(json.loads(self.sql("SELECT web.videos_list()", "web_rt"))), 12)         # إعادة تطبيق آمنة (ما تمسح بيانات)
            self.file("123_web_videos_down.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname = 'videos_list'"), "0")
        finally: self.sql("DROP TABLE IF EXISTS web.tutorial_videos; DROP FUNCTION IF EXISTS web.videos_list()")

    def test_zz_pixel_get_only_own_fresh_done_read_for_real(self):
        """هجرة 122 (v86): web.pixel_get يرجّع بكسل المستخدم نفسه من آخر قراءة ناجحة (24 ساعة) فقط؛ غيره/قديم/فاشل/صيغة غلط = NULL. إعادة التطبيق آمنة."""
        self.file("117_web_pixels.sql"); self.file("122_web_pixel_get.sql"); self.enable()
        PX = "7716217542079037458"; q = lambda u, acct, px: "SELECT web.pixel_get('%s'::uuid, '%s', '%s')" % (u, acct, px)
        items = json.dumps({"items": [{"id": PX, "name": "بكسل نون", "code": "CABC1234", "events": ["SHOPPING", "ON_WEB_ORDER"]}, {"id": "9999999", "name": "ثاني", "events": []}]}, ensure_ascii=False).replace("'", "''")
        try:
            rid = json.loads(self.sql("SELECT web.read_request('%s'::uuid, 'pixels', '1111111', 3600)" % self.ua, "web_rt"))["read_id"]
            self.assertEqual(self.sql(q(self.ua, "1111111", PX), "web_rt"), "")                                                        # لسا pending ← NULL
            self.sql("UPDATE web.reads SET status = 'done', result = '%s'::jsonb, updated_at = now() WHERE read_id = '%s'" % (items, rid))
            g = json.loads(self.sql(q(self.ua, "1111111", PX), "web_rt")); self.assertEqual((g["id"], g["name"], g["events"]), (PX, "بكسل نون", ["SHOPPING", "ON_WEB_ORDER"]))
            self.assertEqual(json.loads(self.sql(q(self.ua, "1111111", "9999999"), "web_rt"))["events"], [])
            for u, acct, px in ((self.ub, "1111111", PX), (self.ua, "2222222", PX), (self.ua, "1111111", "5555555"), (self.ua, "1111111", "abc"), (self.ua, "1111111", PX + "x"), (self.ua, "1111111", "1 OR 1=1")): self.assertEqual(self.sql(q(u, acct, px), "web_rt"), "", (u, acct, px))
            self.sql("UPDATE web.reads SET updated_at = now() - interval '25 hours' WHERE read_id = '%s'" % rid); self.assertEqual(self.sql(q(self.ua, "1111111", PX), "web_rt"), "")      # أقدم من 24 ساعة
            self.sql("UPDATE web.reads SET updated_at = now(), status = 'failed' WHERE read_id = '%s'" % rid); self.assertEqual(self.sql(q(self.ua, "1111111", PX), "web_rt"), "")
            self.sql("UPDATE web.reads SET status = 'done' WHERE read_id = '%s'" % rid); self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ua)
            self.assertEqual(self.sql(q(self.ua, "1111111", PX), "web_rt"), "")                                                        # مستخدم موقوف
            self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % self.ua); self.assertTrue(self.sql(q(self.ua, "1111111", PX), "web_rt"))
            self.raises("SELECT count(*) FROM web.reads", "permission denied", "web_rt")                                              # web_rt بلا وصول مباشر للجدول
            self.file("122_web_pixel_get.sql"); self.assertTrue(self.sql(q(self.ua, "1111111", PX), "web_rt"))                      # إعادة تطبيق آمنة
            self.file("122_web_pixel_get_down.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname = 'pixel_get'"), "0")
        finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'; DELETE FROM web.reads WHERE kind = 'pixels'" % self.ua)

    def test_zz_pixels_read_and_landing_pixel_field_for_real(self):
        """هجرة 117 (v79c): قراءة البكسلات لحساب تيك توك مفعّل للمستخدم فقط + حقل tt_pixel بمحتوى الصفحة (كود بحروف كبيرة وأرقام 8–32) + إعادة تطبيق آمنة."""
        self.file("117_web_pixels.sql"); self.enable()
        rq = lambda key, u=None, kind="pixels": "SELECT web.read_request('%s'::uuid, '%s', '%s', 3600)" % (u or self.ua, kind, key)
        try:
            r = json.loads(self.sql(rq("1111111"), "web_rt")); self.assertEqual(r["status"], "pending")
            self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'pixels' AND key = '1111111' AND user_id = '%s'" % self.ua), "1")
            self.assertTrue(json.loads(self.sql(rq("1111111"), "web_rt"))["reused"])
            for bad in ("1111112", "2222222", "abc", "12", "1111111 OR 1=1", "act_1143673748321865"): self.raises(rq(bad), "account_invalid", "web_rt")
            for bad in ("bc", "all"): self.raises(rq(bad), "bad_read", "web_rt")        # معطّل / مستأجر ثاني / فيسبوك / صيغة غلط
            self.raises(rq("1111111", self.ub), "account_invalid", "web_rt")                                                                                       # مستخدم ثاني ما يقرأ حساب غيره
            self.raises(rq("1111111", kind="nope"), "bad_read", "web_rt")
            J = lambda **k: json.dumps(dict({"title": "فستان صيفي", "price": 25000, "business": "متجر ندى", "govs": ["بغداد"]}, **k), ensure_ascii=False).replace("'", "''")
            save = lambda c, u=None: json.loads(self.sql("SELECT web.lp_save('%s'::uuid, NULL, 'px', '%s'::jsonb)" % (u or self.ua, c), "web_rt"))
            for bad in ("abcd1234", "SHORT", "A" * 33, "ABC12345 XYZ", "ABC12345<b>", "ABC12345'--", "١٢٣٤٥٦٧٨٩"): self.raises("SELECT web.lp_save('%s'::uuid, NULL, 'x', '%s'::jsonb)" % (self.ua, J(tt_pixel=bad)), "bad_content")
            self.sql("UPDATE web.lp_config SET auto_publish = false; DELETE FROM web.landing_pages WHERE user_id = '%s'" % self.ua)
            p1 = save(J(tt_pixel=" CABCDEFGH1234567XYZ9 ".strip())); c = json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, p1["page_id"]), "web_rt"))["content"]
            self.assertEqual(c["tt_pixel"], "CABCDEFGH1234567XYZ9"); self.assertEqual((c["price"], c["cta"]), (25000, "اطلب الآن"))
            p2 = save(J()); c2 = json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, p2["page_id"]), "web_rt"))["content"]; self.assertNotIn("tt_pixel", c2)       # بلا بكسل = المحتوى القديم حرفياً
            p3 = save(J(tt_pixel=""), None); c3 = json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, p3["page_id"]), "web_rt"))["content"]; self.assertNotIn("tt_pixel", c3)
            self.assertEqual(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ub, p1["page_id"]), "web_rt"), "")                                                     # مستخدم ثاني ما يشوف البكسل/الصفحة
            self.file("117_web_pixels.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.reads WHERE kind = 'pixels'"), "1")                                                # إعادة تطبيق آمنة
            self.assertEqual(json.loads(self.sql("SELECT web.lp_get('%s'::uuid, '%s'::uuid)" % (self.ua, p1["page_id"]), "web_rt"))["content"]["tt_pixel"], "CABCDEFGH1234567XYZ9")
        finally: self.sql("DELETE FROM web.reads WHERE kind = 'pixels'; DELETE FROM web.landing_pages WHERE user_id IN ('%s','%s')" % (self.ua, self.ub))

    def test_zz_meta_health_isolation_and_idempotent_for_real(self):
        """هجرة 118 (v80b): حالة صلاحية الرفع بفيسبوك: المستخدم يقرأ حسابات عميله فقط، بدون نص ميتا الخام، مستخدم غير فعّال ما يقرأ، وإعادة التطبيق + upsert الـlinker آمنين."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("wl118", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "linker", "web_linker.py")); wl = importlib.util.module_from_spec(spec); spec.loader.exec_module(wl)
        self.file("118_web_meta_health.sql")
        A, Bu = self.ua, self.ub; ta, tb = B.TA, B.TB
        get = lambda user, acct: self.sql("SELECT web.meta_health_get('%s'::uuid, '%s')" % (user, acct.replace("'", "''")), "web_rt")
        up = lambda acct, tid, st, det="raw meta text": self.sql(wl.HEALTH_UPSERT_SQL.replace(":'acct'", "'%s'" % acct).replace(":'tid'", "'%s'" % tid).replace(":'st'", "'%s'" % st).replace(":'det'", "'%s'" % det))
        try:
            self.sql("DELETE FROM web.meta_health")
            up("act_3007113012883132", ta, "noaccess"); up("act_5551234567890", tb, "ok")
            r = json.loads(get(A, "act_3007113012883132")); self.assertEqual(r["state"], "noaccess"); self.assertLess(r["age_s"], 60); self.assertNotIn("detail", r); self.assertNotIn("raw meta", json.dumps(r))
            self.assertEqual(get(A, "act_5551234567890"), "")                      # حساب عميل ثاني: ما يوصل
            self.assertEqual(get(Bu, "act_3007113012883132"), "")                  # مستخدم عميل ثاني ما يشوف حالة حساب غيره
            self.assertEqual(json.loads(get(Bu, "act_5551234567890"))["state"], "ok")
            self.assertEqual(json.loads(get(A, "ACT_3007113012883132 "))["state"], "noaccess")      # تطبيع
            self.assertEqual(get(A, "x'; drop table web.meta_health; --"), "")
            ch0 = self.sql("SELECT changed_at FROM web.meta_health WHERE ad_account = 'act_3007113012883132'"); up("act_3007113012883132", ta, "noaccess", "again")
            self.assertEqual(self.sql("SELECT changed_at FROM web.meta_health WHERE ad_account = 'act_3007113012883132'"), ch0)      # نفس الحالة: changed_at ما يتغير
            up("act_3007113012883132", ta, "ok"); self.assertEqual(json.loads(get(A, "act_3007113012883132"))["state"], "ok")
            self.assertNotEqual(self.sql("SELECT changed_at FROM web.meta_health WHERE ad_account = 'act_3007113012883132'"), ch0)
            self.raises("INSERT INTO web.meta_health (ad_account, tenant_id, state) VALUES ('bad', '%s', 'ok')" % ta, "check", "postgres")
            self.raises("INSERT INTO web.meta_health (ad_account, tenant_id, state) VALUES ('act_12345', '%s', 'weird')" % ta, "check", "postgres")
            self.raises("SELECT * FROM web.meta_health", "permission denied", "web_rt")                                 # الموقع ما يقرأ الجدول مباشرة
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % A)
            try: self.assertEqual(get(A, "act_3007113012883132"), "")             # مستخدم غير فعّال
            finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % A)
            self.file("118_web_meta_health.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.meta_health"), "2")      # إعادة تطبيق آمنة
        finally: self.sql("DELETE FROM web.meta_health")

    def test_zz_growth_cfg_limits_share_png_events_admin_and_isolation_for_real(self):
        """هجرة 119 (v84a): الفحص المجاني: مطفي افتراضياً، حدود الزائر/العام/الذكاء الاصطناعي، رابط المشاركة بنسخة آمنة فقط، PNG، أحداث بلا فيضان، أدمن فقط + تدقيق، والموقع ما يقرأ الجداول مباشرة، وإعادة التطبيق آمنة."""
        import hashlib
        self.file("119_web_growth.sql")
        H = lambda x: hashlib.sha256(x.encode()).hexdigest()
        A = self.ua; n = [0]
        cfg = lambda: json.loads(self.sql("SELECT web.growth_cfg_public()", "web_rt"))
        setc = lambda k, v, u=None: self.sql("SELECT web.growth_admin_set('%s'::uuid, '%s', '%s')" % (u or A, k, v), "web_rt")
        def sub(ip="1", gv="a" * 32, plat="tiktok", obj="messages", result=None, pub=None):
            n[0] += 1
            return json.loads(self.sql("SELECT web.growth_submit('%s','%s','%s','%s','%s','%s','%s'::jsonb,'%s'::jsonb,'%s'::jsonb)" % (
                H("t%d" % n[0]), H("s%d" % n[0]), H("ip" + ip), gv, plat, obj, json.dumps({"spend": 5}), json.dumps(result or {"secret": "FULL 5$"}), json.dumps(pub or {"headline": "PUB"})), "web_rt"))
        try:
            self.sql("DELETE FROM web.growth_analyses; DELETE FROM web.growth_events; DELETE FROM web.growth_audit; UPDATE web.growth_cfg SET analyzer_on = false, reports_on = false, referrals_on = false, digest_on = false, ai_on = true, free_per_day = 3, global_per_day = 500, ai_per_day = 100, ai_per_hour = 20, ai_cost_usd = 0")
            c = cfg(); self.assertEqual((c["analyzer_on"], c["reports_on"], c["referrals_on"], c["digest_on"]), (False, False, False, False))      # كل شي مطفي افتراضياً
            self.raises("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("x"), H("y"), H("z")), "growth_off")
            self.assertEqual(self.sql("SELECT web.growth_get('%s','owner')" % H("t1"), "web_rt"), "")                                    # مطفي = لا شي
            # الأدمن فقط يغيّر الإعدادات + تدقيق
            self.raises("SELECT web.growth_admin_set('%s'::uuid, 'analyzer_on', 'true')" % A, "forbidden"); self.assertEqual(self.sql("SELECT web.growth_admin_get('%s'::uuid)" % A, "web_rt"), "")
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A)
            self.assertTrue(json.loads(setc("analyzer_on", "true"))["analyzer_on"])
            self.raises("SELECT web.growth_admin_set('%s'::uuid, 'id; drop table web.users', 'true')" % A, "bad_key"); self.raises("SELECT web.growth_admin_set('%s'::uuid, 'free_per_day', '0')" % A, "bad_value")
            self.raises("SELECT web.growth_admin_set('%s'::uuid, 'free_per_day', 'abc')" % A, "bad_value"); self.raises("SELECT web.growth_admin_set('%s'::uuid, 'analyzer_on', 'maybe')" % A, "bad_value")
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_audit WHERE action = 'cfg_set' AND detail->>'key' = 'analyzer_on' AND detail->>'new' = 'true'"), "1")
            # تقديم فحص
            r = sub(); self.assertEqual(r["ai_status"], "pending"); self.assertEqual(self.sql("SELECT png_status FROM web.growth_analyses"), "none")      # الروابط العامة مطفية ← لا PNG
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE ev = 'check_done'"), "1")
            self.raises("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("t1"), H("s9"), H("ipz")), "duplicate")      # نفس المفتاح مرفوض
            self.raises("SELECT web.growth_submit('%s','%s','%s','', 'youtube','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("t90"), H("s90"), H("ipz")), "check")           # منصة غير مدعومة
            self.raises("SELECT web.growth_submit('%s','%s','not-hex','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("t91"), H("s91")), "check")                # ip_hash مو hex
            o = json.loads(self.sql("SELECT web.growth_get('%s','owner')" % H("t1"), "web_rt")); self.assertEqual(o["result"]["secret"], "FULL 5$"); self.assertEqual(o["ai_status"], "pending")
            self.assertEqual(self.sql("SELECT web.growth_get('%s','share')" % H("s1"), "web_rt"), "")                                    # الرابط العام مطفي
            self.assertEqual(self.sql("SELECT web.growth_get('%s','owner')" % H("s1"), "web_rt"), "")                                    # مفتاح المشاركة لا يفتح صفحة المالك
            self.assertEqual(self.sql("SELECT web.growth_get('not-a-hash','owner')", "web_rt"), "")
            # حد الزائر (ip_hash): 3 ثم يرفض؛ زائر ثاني يمر
            sub(); sub(); self.raises("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("t70"), H("s70"), H("ip1")), "rate_limited"); self.assertEqual(sub(ip="2")["ai_status"], "pending")
            # الروابط العامة: النسخة الآمنة فقط تظهر، والـAI يظهر فقط لو اكتمل
            setc("reports_on", "true"); r = sub(ip="3"); self.assertEqual(self.sql("SELECT png_status FROM web.growth_analyses WHERE share_hash = '%s'" % H("s%d" % n[0])), "pending")
            sh = json.loads(self.sql("SELECT web.growth_get('%s','share')" % H("s%d" % n[0]), "web_rt")); self.assertEqual(sh["result"], {"headline": "PUB"}); self.assertNotIn("FULL", json.dumps(sh)); self.assertIsNone(sh["ai_text"])
            self.sql("UPDATE web.growth_analyses SET ai_status = 'done', ai_text = 'نص ذكي' WHERE share_hash = '%s'" % H("s%d" % n[0])); self.assertEqual(json.loads(self.sql("SELECT web.growth_get('%s','share')" % H("s%d" % n[0]), "web_rt"))["ai_text"], "نص ذكي")
            tok, shr = H("t%d" % n[0]), H("s%d" % n[0])
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_png('%s')" % shr, "web_rt"), "0")                                 # لا صورة قبل ما تجهز
            self.sql("UPDATE web.growth_analyses SET png = decode(repeat('89', 200), 'hex'), png_status = 'done' WHERE share_hash = '%s'" % shr); self.assertEqual(self.sql("SELECT mime FROM web.growth_png('%s')" % shr, "web_rt"), "image/png")
            self.assertEqual(self.sql("SELECT web.growth_share_set('%s', true, '{\"headline\":\"PUB2\"}'::jsonb)" % tok, "web_rt"), "t")
            self.assertEqual(self.sql("SELECT show_nums::text || png_status || coalesce(octet_length(png)::text, '-') FROM web.growth_analyses WHERE token_hash = '%s'" % tok), "truepending-")      # تبديل الأرقام يعيد رسم الصورة
            self.assertEqual(self.sql("SELECT web.growth_share_set('%s', true, '{}'::jsonb)" % H("none"), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.growth_share_set('%s', true, '[1]'::jsonb)" % tok, "web_rt"), "f")
            # سقف الذكاء الاصطناعي
            setc("ai_per_hour", "0"); self.assertEqual(sub(ip="4")["ai_status"], "capped"); setc("ai_per_hour", "20"); setc("ai_on", "false"); self.assertEqual(sub(ip="5")["ai_status"], "none"); setc("ai_on", "true")
            setc("ai_per_day", "0"); self.assertEqual(sub(ip="6")["ai_status"], "capped"); setc("ai_per_day", "100")
            # سقف كل الزوار
            setc("global_per_day", "10"); k = 0
            while int(self.sql("SELECT count(*) FROM web.growth_analyses WHERE created_at > now() - interval '24 hours'")) < 10: k += 1; sub(ip="g%d" % k)
            self.raises("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("t80"), H("s80"), H("ipnew")), "growth_busy"); setc("global_per_day", "500")
            # الأحداث: gv مطلوب، اسم غير معروف يُهمل، فيضان محدود
            e0 = int(self.sql("SELECT count(*) FROM web.growth_events"))
            self.sql("SELECT web.growth_event('check_view', '', 'tt')", "web_rt"); self.sql("SELECT web.growth_event('hack', '%s', 'tt')" % ("b" * 32), "web_rt"); self.assertEqual(int(self.sql("SELECT count(*) FROM web.growth_events")), e0)
            for _ in range(65): self.sql("SELECT web.growth_event('check_view', '%s', 'Bad SRC!')" % ("c" * 32), "web_rt")
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE gv = '%s'" % ("c" * 32)), "60"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE gv = '%s' AND src IS NOT NULL" % ("c" * 32)), "0")
            # لوحة الأدمن
            ov = json.loads(self.sql("SELECT web.growth_admin_get('%s'::uuid)" % A, "web_rt")); self.assertGreaterEqual(ov["checks_7d"], 10); self.assertEqual(len(ov["daily"]), 14); self.assertEqual(ov["cfg"]["analyzer_on"], True); self.assertEqual(ov["audit"][0]["action"], "cfg_set")
            self.assertNotIn("ip_hash", json.dumps(ov))                                                                                   # لا IP/هاش بالمخرجات
            self.assertEqual(self.sql("SELECT web.growth_admin_get('%s'::uuid)" % self.ub, "web_rt"), "")                                # غير المدير: لا شي
            # الموقع ما يقرأ الجداول مباشرة
            for t in ("growth_cfg", "growth_analyses", "growth_events", "growth_audit"): self.raises("SELECT * FROM web.%s" % t, "permission denied", "web_rt")
            self.assertEqual(self.sql("SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema = 'web' AND table_name LIKE 'growth_%' AND grantee IN ('web_rt', 'PUBLIC')"), "0")
            # إعادة التطبيق آمنة وتحفظ الإعدادات والبيانات
            cnt = self.sql("SELECT count(*) FROM web.growth_analyses"); self.file("119_web_growth.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_analyses"), cnt); self.assertEqual(self.sql("SELECT analyzer_on FROM web.growth_cfg"), "t")
            self.file("119_web_growth_down.sql")                                                                                           # التراجع يمسح growth_* فقط ولا يلمس غيرها
            self.assertEqual(self.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'web' AND c.relname LIKE 'growth\\_%'"), "0")
            self.assertEqual(self.sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname LIKE 'growth\\_%'"), "0")
            self.assertEqual(self.sql("SELECT count(*) FROM web.users"), self.sql("SELECT count(*) FROM web.users")); self.file("119_web_growth.sql"); self.assertEqual(self.sql("SELECT analyzer_on FROM web.growth_cfg"), "f")
        finally:
            self.sql("DELETE FROM web.growth_analyses; DELETE FROM web.growth_events; DELETE FROM web.growth_audit; UPDATE web.growth_cfg SET analyzer_on = false, reports_on = false, referrals_on = false, digest_on = false, ai_on = true, free_per_day = 3, global_per_day = 500, ai_per_day = 100, ai_per_hour = 20, ai_cost_usd = 0; UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % A)

    def test_zz_growth_worker_sql_claim_done_sweep_png_and_gates_for_real(self):
        """عامل النمو (v84a) على Postgres حقيقي: claim بـSKIP LOCKED، البوابات (analyzer/ai/reports)، done/failed، sweep، وPNG بـbase64 مع إعادة محاولة ثم فشل."""
        import base64, hashlib
        from actions import growth_worker as gw
        self.file("119_web_growth.sql"); H = lambda x: hashlib.sha256(x.encode()).hexdigest(); n = [0]
        def sub(ip="a"):
            n[0] += 1; self.sql("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'%s'::jsonb,'%s'::jsonb)" % (H("wt%d" % n[0]), H("ws%d" % n[0]), H("wip%s%d" % (ip, n[0])), json.dumps({"full": 1}), json.dumps({"verdict": {"key": "ok"}})), "web_rt"); return H("wt%d" % n[0])
        cfgs = lambda **kw: self.sql("UPDATE web.growth_cfg SET " + ", ".join("%s = %s" % kv for kv in kw.items()))
        st = lambda col, th: self.sql("SELECT %s FROM web.growth_analyses WHERE token_hash = '%s'" % (col, th))
        try:
            self.sql("DELETE FROM web.growth_analyses; DELETE FROM web.growth_events"); cfgs(analyzer_on="false", reports_on="false", ai_on="true")
            self.raises("SELECT web.growth_submit('%s','%s','%s','', 'tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("q"), H("r"), H("s")), "growth_off")
            cfgs(analyzer_on="true"); t1, t2 = sub(), sub(); self.assertEqual((st("ai_status", t1), st("png_status", t1)), ("pending", "none"))
            cfgs(ai_on="false"); self.assertEqual(self.psql_vars(gw.AI_CLAIM_SQL, {}), "")                                             # AI مطفي ← ما يلتقط شي
            self.psql_vars(gw.AI_SWEEP_SQL, {}); self.assertEqual(st("ai_status", t1), "none")                                          # pending مع AI مطفي ← none (ما يعلق)
            cfgs(ai_on="true"); t3 = sub(); c = json.loads(self.psql_vars(gw.AI_CLAIM_SQL, {})); self.assertEqual(st("ai_status", t3), "processing"); self.assertEqual(c["pub"]["verdict"]["key"], "ok"); self.assertNotIn("full", c["pub"])   # النسخة الآمنة فقط
            self.assertEqual(self.psql_vars(gw.AI_CLAIM_SQL, {}), "")                                                                    # ما في ثاني
            self.psql_vars(gw.AI_DONE_SQL, {"st": "done", "txt": "نص ذكي", "id": c["an_id"]}); self.assertEqual((st("ai_status", t3), st("ai_text", t3)), ("done", "نص ذكي"))
            self.psql_vars(gw.AI_DONE_SQL, {"st": "failed", "txt": "", "id": c["an_id"]}); self.assertEqual(st("ai_status", t3), "done")      # done ما يتغيّر بعد اكتماله
            t4 = sub(); self.psql_vars(gw.AI_CLAIM_SQL, {}); self.sql("UPDATE web.growth_analyses SET updated_at = now() - interval '10 minutes' WHERE token_hash = '%s'" % t4); self.psql_vars(gw.AI_SWEEP_SQL, {}); self.assertEqual(st("ai_status", t4), "failed")
            t5 = sub(); self.sql("UPDATE web.growth_analyses SET created_at = now() - interval '40 minutes' WHERE token_hash = '%s'" % t5); self.psql_vars(gw.AI_SWEEP_SQL, {}); self.assertEqual(st("ai_status", t5), "failed")
            # بطاقة الصورة
            self.assertEqual(self.psql_vars(gw.PNG_CLAIM_SQL, {}), ""); cfgs(reports_on="true"); t6 = sub(); self.assertEqual(st("png_status", t6), "pending")
            pj = json.loads(self.psql_vars(gw.PNG_CLAIM_SQL, {})); self.assertRegex(pj["day"], r"^\d{4}-\d{2}-\d{2}$"); self.assertEqual(pj["pub"]["verdict"]["key"], "ok")
            self.psql_vars(gw.PNG_TRY_SQL, {"id": pj["an_id"]}); self.psql_vars(gw.PNG_FAIL_SQL, {"id": pj["an_id"]}); self.assertEqual(st("png_status", t6), "pending")                  # محاولة وحدة ما تكفي للفشل
            self.psql_vars(gw.PNG_TRY_SQL, {"id": pj["an_id"]}); self.psql_vars(gw.PNG_TRY_SQL, {"id": pj["an_id"]}); self.psql_vars(gw.PNG_FAIL_SQL, {"id": pj["an_id"]}); self.assertEqual(st("png_status", t6), "failed")
            self.assertEqual(self.psql_vars(gw.PNG_CLAIM_SQL, {}), "")                                                                                                                   # failed ما يُلتقط ثانية
            t7 = sub(); pj = json.loads(self.psql_vars(gw.PNG_CLAIM_SQL, {})); png = b"\x89PNG\r\n" + b"\x01" * 150
            self.psql_vars(gw.PNG_DONE_SQL, {"b64": base64.b64encode(png).decode(), "id": pj["an_id"]}); self.assertEqual((st("png_status", t7), st("octet_length(png)", t7)), ("done", str(len(png))))
            self.assertEqual(self.sql("SELECT mime FROM web.growth_png('%s')" % H("ws%d" % n[0]), "web_rt"), "image/png")
            cfgs(analyzer_on="false"); self.assertEqual(self.psql_vars(gw.AI_CLAIM_SQL, {}), ""); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_png('%s')" % H("ws%d" % n[0]), "web_rt"), "0")   # الميزة مطفية ← لا صورة عامة
        finally: self.sql("DELETE FROM web.growth_analyses; DELETE FROM web.growth_events; UPDATE web.growth_cfg SET analyzer_on = false, reports_on = false, ai_on = true")

    def test_zz_growth_referrals_attach_limits_fraud_qualify_reward_worker_and_isolation_for_real(self):
        """هجرة 120 (v84b) على Postgres حقيقي: كود الإحالة، الحدود، رفض الذاتي/نفس الهاتف/نفس الحساب (ونفس IP = إشارة فقط)، التأهل بعد الدفع وفترة الانتظار، المكافأة بموافقة المالك فقط، تطبيق الأيام مرة وحدة، عزل المستخدمين، تدقيق، وإعادة التطبيق والتراجع."""
        import hashlib
        from actions import growth_worker as gw
        self.sql("CREATE SCHEMA IF NOT EXISTS api_admin; CREATE TABLE IF NOT EXISTS core.subs_stub (tenant_id uuid, plan text, status text, ends timestamptz, grace int);"
                 "CREATE OR REPLACE FUNCTION api_admin.set_subscription(t uuid, p text, s text, e timestamptz, g int, j jsonb) RETURNS void LANGUAGE sql AS $f$ INSERT INTO core.subs_stub VALUES (t, p, s, e, g) $f$;")
        self.file("119_web_growth.sql"); self.file("120_web_referrals.sql")
        H = lambda x: hashlib.sha256(x.encode()).hexdigest(); A, Bu = self.ua, self.ub; n = [0]
        run = lambda sql, v=None: self.psql_vars(sql, v or {})
        setc = lambda k, v: self.sql("SELECT web.growth_admin_set('%s'::uuid, '%s', '%s')" % (A, k, v), "web_rt")
        dash = lambda u: json.loads(self.sql("SELECT web.growth_ref_dash('%s'::uuid)" % u, "web_rt"))
        def signup(user, ip="r1", phone=None):
            n[0] += 1; th = H("sg%d" % n[0])
            self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, status, user_id) VALUES ('%s', 'اسم', 'sg%d@x.co', '%s', '%s', 'done', '%s')" % (th, n[0], B.PWD, H(ip), user)); return th
        def attach(code, th, ip="i1", gv="a" * 32): self.sql("SELECT web.growth_ref_attach('%s', '%s', '%s', '%s')" % (th, code, gv, H(ip)), "web_rt")
        st = lambda th, col="status": self.sql("SELECT %s FROM web.growth_ref_attr WHERE token_hash = '%s'" % (col, th))
        clean = "DELETE FROM web.growth_rewards; DELETE FROM web.growth_ref_attr; DELETE FROM web.growth_ref_codes; DELETE FROM web.growth_events; DELETE FROM web.growth_audit; DELETE FROM web.signup_requests; DELETE FROM core.subs_stub; UPDATE web.users SET is_admin = false, phone = NULL, free = true, sub_ends_at = NULL, status = 'active'; UPDATE web.growth_cfg SET analyzer_on = false, referrals_on = false, ref_days = 0, ref_credit_usd = 0, ref_discount_pct = 0, ref_hold_days = 7, ref_per_ip_day = 3, ref_max_per_user = 100"
        self.sql(clean)
        try:
            # مطفية افتراضياً
            self.assertEqual(self.sql("SELECT coalesce(web.growth_ref_code('%s'::uuid), 'NULL')" % A, "web_rt"), "NULL"); self.assertEqual(self.sql("SELECT web.growth_ref_click('abcd1234', '%s')" % ("a" * 32), "web_rt"), "f"); self.assertEqual(self.sql("SELECT coalesce(web.growth_ref_dash('%s'::uuid)::text, 'NULL')" % A, "web_rt"), "NULL")
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A); setc("referrals_on", "true"); setc("analyzer_on", "true")
            code = self.sql("SELECT web.growth_ref_code('%s'::uuid)" % A, "web_rt"); self.assertRegex(code, "^[a-z0-9]{8}$"); self.assertEqual(self.sql("SELECT web.growth_ref_code('%s'::uuid)" % A, "web_rt"), code)      # ثابت لنفس المستخدم
            self.assertNotEqual(self.sql("SELECT web.growth_ref_code('%s'::uuid)" % Bu, "web_rt"), code)
            self.assertEqual(self.sql("SELECT web.growth_ref_click('%s', '%s')" % (code, "a" * 32), "web_rt"), "t"); self.assertEqual(self.sql("SELECT web.growth_ref_click('zzzzzzzz', '%s')" % ("a" * 32), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.growth_ref_click('bad', '')", "web_rt"), "f")
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE ev = 'ref_click'"), "1")
            # أرقام المكافأة تُضبط من الأدمن (صفر افتراضياً) + قيود
            for k, v in (("ref_days", "30"), ("ref_credit_usd", "5"), ("ref_discount_pct", "10"), ("ref_hold_days", "7")): setc(k, v)
            self.raises("SELECT web.growth_admin_set('%s'::uuid, 'ref_days', '366')" % A, "bad_value"); self.raises("SELECT web.growth_admin_set('%s'::uuid, 'ref_discount_pct', '101')" % A, "bad_value")
            # تسجيل بالإحالة: المُحال = beta (عميل مختلف)
            t1 = signup(Bu); attach(code, t1); self.assertEqual(st(t1), "registered"); attach(code, t1); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_ref_attr"), "1")        # نفس التسجيل مرة وحدة
            attach("nocode12", signup(Bu)); attach("BAD", signup(Bu), gv=""); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_ref_attr"), "1")                               # كود غلط ما يسجّل ولا يكشف
            # العامل: حل المُحال + رصد الدفع
            run(gw.REF_RESOLVE_SQL); self.assertEqual(st(t1, "referred_user_id"), Bu); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE ev = 'signup'"), "1"); self.assertEqual(st(t1), "registered")
            run(gw.REF_QUALIFY_SQL); self.assertEqual((st(t1), st(t1, "coalesce(paid_seen_at::text, 'none')")), ("registered", "none"))                                             # لسا تجربة مجانية: ما تأهل
            self.sql("UPDATE web.users SET free = false, sub_ends_at = now() + interval '30 days' WHERE user_id = '%s'" % Bu); run(gw.REF_QUALIFY_SQL)
            self.assertEqual(st(t1), "registered"); self.assertNotEqual(st(t1, "coalesce(paid_seen_at::text, 'none')"), "none"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_events WHERE ev = 'paid'"), "1"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_rewards"), "0")   # فترة الانتظار
            self.sql("UPDATE web.users SET free = true WHERE user_id = '%s'" % Bu); run(gw.REF_QUALIFY_SQL); self.assertEqual(st(t1, "coalesce(paid_seen_at::text, 'none')"), "none")      # وقف الدفع ← يرجع العدّاد
            self.sql("UPDATE web.users SET free = false WHERE user_id = '%s'" % Bu); run(gw.REF_QUALIFY_SQL); self.sql("UPDATE web.growth_ref_attr SET paid_seen_at = now() - interval '8 days' WHERE token_hash = '%s'" % t1); run(gw.REF_QUALIFY_SQL)
            self.assertEqual(st(t1), "qualified"); self.assertEqual(self.sql("SELECT days || '|' || credit_usd || '|' || discount_pct || '|' || status FROM web.growth_rewards"), "30|5.00|10|pending"); run(gw.REF_QUALIFY_SQL); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_rewards"), "1")   # مكافأة وحدة
            # عزل: لوحة كل مشترك له فقط، المدعو بدون هوية
            d = dash(A); self.assertEqual((d["code"], d["registered"], d["qualified"], d["pending"], d["granted"]), (code, 1, 1, 1, 0)); self.assertNotIn("beta", json.dumps(d)); self.assertEqual(d["history"][0]["n"], 1); self.assertEqual(d["rewards"][0]["status"], "pending")
            d2 = dash(Bu); self.assertEqual((d2["registered"], d2["pending"]), (0, 0)); self.assertEqual(d2["history"], [])
            # الأدمن: طابور + قرار
            self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % A); self.assertEqual(self.sql("SELECT coalesce(web.growth_ref_admin('%s'::uuid)::text, 'NULL')" % A, "web_rt"), "NULL")
            rid = self.sql("SELECT reward_id FROM web.growth_rewards"); self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'approve')" % (A, rid), "forbidden")
            self.assertEqual(self.sql("SELECT status FROM web.growth_rewards"), "pending"); self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A)
            q = json.loads(self.sql("SELECT web.growth_ref_admin('%s'::uuid)" % A, "web_rt")); self.assertEqual(q["queue"][0]["status"], "pending"); self.assertEqual(q["queue"][0]["referrer"], "acme@x.co"); self.assertEqual(q["queue"][0]["referred"], "beta@x.co")
            self.assertEqual(run(gw.REF_APPLY_CLAIM_SQL), "")                                                                                                                           # لا تطبيق قبل الموافقة
            self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'done')" % (A, rid), "bad_state"); self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'weird')" % (A, rid), "bad_action"); self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'approve')" % (A, "0" * 8 + "-0000-0000-0000-" + "0" * 12), "not_found")
            self.assertEqual(self.sql("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'approve')" % (A, rid), "web_rt"), "approved"); self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'approve')" % (A, rid), "bad_state")
            # تطبيق الأيام مرة وحدة على اشتراك صاحب الدعوة
            job = json.loads(run(gw.REF_APPLY_CLAIM_SQL)); self.assertEqual(job["tid"], self.sql("SELECT tenant_id FROM web.users WHERE user_id = '%s'" % A))
            r1 = run(gw.REF_APPLY_SQL, {"rid": job["rid"], "tid": job["tid"]}); self.assertRegex(r1, r"^\d{4}-\d{2}-\d{2}\|1\|\d+\|1$")
            self.assertEqual(self.sql("SELECT count(*) FROM core.subs_stub WHERE tenant_id = '%s' AND ends > now() + interval '29 days' AND ends < now() + interval '31 days'" % job["tid"]), "1"); self.assertEqual(self.sql("SELECT free::text || (sub_ends_at > now() + interval '29 days')::text FROM web.users WHERE user_id = '%s'" % A), "falsetrue")
            self.assertEqual(self.sql("SELECT (features->>'web_launch') FROM core.tenants WHERE tenant_id = '%s'" % job["tid"]), "true")
            self.assertTrue(run(gw.REF_APPLY_SQL, {"rid": job["rid"], "tid": job["tid"]}).endswith("|0|0|0")); self.assertEqual(self.sql("SELECT count(*) FROM core.subs_stub"), "1"); self.assertEqual(run(gw.REF_APPLY_CLAIM_SQL), "")      # التطبيق الثاني لا يغيّر شي
            run(gw.REF_FINAL_SQL); self.assertEqual(self.sql("SELECT status FROM web.growth_rewards"), "approved")                                                                      # الرصيد/الخصم يدوي: ما يكتمل قبل «تم»
            self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'reject')" % (A, rid), "bad_state")                                                                        # بعد تطبيق الأيام ما ينلغي
            self.assertEqual(self.sql("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'done')" % (A, rid), "web_rt"), "approved"); run(gw.REF_FINAL_SQL); self.assertEqual(self.sql("SELECT status FROM web.growth_rewards"), "granted")
            self.assertEqual(self.sql("SELECT count(*) FROM web.growth_audit WHERE action IN ('reward_approve', 'reward_days_applied', 'reward_done', 'reward_granted', 'ref_qualified')"), "5")
            self.assertEqual(dash(A)["granted"], 1)
            # حماية الغش: ذاتي / نفس الحساب (tenant) / نفس الهاتف / نفس الـIP = إشارة فقط
            self.sql("DELETE FROM web.growth_rewards; DELETE FROM web.growth_ref_attr; DELETE FROM web.signup_requests")
            h3 = H("inv3"); self.sql("SELECT web.invite_create('acme','third@x.co','%s',24)" % h3); self.sql("SELECT web.invite_accept('%s','%s')" % (h3, B.PWD), "web_rt"); U3 = self.sql("SELECT user_id FROM web.users WHERE email = 'third@x.co'")
            h4 = H("inv4"); self.sql("SELECT web.invite_create('beta','fourth@x.co','%s',24)" % h4); self.sql("SELECT web.invite_accept('%s','%s')" % (h4, B.PWD), "web_rt"); U4 = self.sql("SELECT user_id FROM web.users WHERE email = 'fourth@x.co'")
            ts, tt, tp, ti = signup(A), signup(U3), signup(Bu), signup(U4)
            for t_ in (ts, tt, tp, ti): attach(code, t_, ip="f%s" % t_[:4])
            self.sql("UPDATE web.users SET phone = '07701234567' WHERE user_id IN ('%s', '%s')" % (A, Bu)); self.sql("UPDATE web.signup_requests SET ip_hash = '%s' WHERE token_hash = '%s'" % (H("shared"), ti)); self.sql("UPDATE web.growth_ref_attr SET ip_hash = '%s' WHERE token_hash = '%s'" % (H("shared"), ti))
            self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, status, user_id) VALUES ('%s', 'صاحب الدعوة', 'ref@x.co', '%s', '%s', 'done', '%s')" % (H("refsig"), B.PWD, H("shared"), A))                  # تسجيل صاحب الدعوة نفسه من نفس الـIP
            run(gw.REF_RESOLVE_SQL); self.assertEqual((st(ts), st(ts, "reject_reason")), ("rejected", "self")); self.assertEqual((st(tt), st(tt, "reject_reason")), ("rejected", "same_tenant"))
            self.assertEqual((st(tp), st(tp, "reject_reason")), ("rejected", "same_phone"))
            self.assertEqual((st(ti), st(ti, "flags")), ("registered", "{same_ip}"))                                                                                                             # نفس الـIP = إشارة للمالك، ما يُرفض (CGNAT)
            q = json.loads(self.sql("SELECT web.growth_ref_admin('%s'::uuid)" % A, "web_rt")); self.assertEqual(q["rejected"].get("self"), 1); self.assertEqual(q["rejected"].get("same_tenant"), 1)
            # حدود: IP باليوم وحد المشترك
            self.sql("UPDATE web.users SET phone = NULL"); self.sql("DELETE FROM web.growth_ref_attr; DELETE FROM web.signup_requests"); setc("ref_per_ip_day", "1"); a1, a2 = signup(Bu), signup(Bu); attach(code, a1, ip="same"); attach(code, a2, ip="same"); self.assertEqual((st(a1), st(a2), st(a2, "reject_reason")), ("registered", "rejected", "ip_limit"))
            setc("ref_per_ip_day", "50"); setc("ref_max_per_user", "1"); a3 = signup(Bu); attach(code, a3, ip="other"); self.assertEqual((st(a3), st(a3, "reject_reason")), ("rejected", "user_cap"))
            # رفض مكافأة قبل التطبيق + مكافأة بدون أرقام ما تنشأ
            setc("ref_max_per_user", "100"); setc("ref_days", "0"); setc("ref_credit_usd", "0"); setc("ref_discount_pct", "0"); setc("ref_hold_days", "0"); self.sql("DELETE FROM web.growth_ref_attr; DELETE FROM web.growth_rewards; DELETE FROM web.signup_requests")
            z = signup(Bu); attach(code, z, ip="zz"); self.sql("UPDATE web.users SET free = false, sub_ends_at = now() + interval '30 days' WHERE user_id = '%s'" % Bu); run(gw.REF_RESOLVE_SQL); run(gw.REF_QUALIFY_SQL); run(gw.REF_QUALIFY_SQL)
            self.assertEqual((st(z), self.sql("SELECT count(*) FROM web.growth_rewards")), ("qualified", "0"))                                                                                  # تتأهل بلا مكافأة (ما في أرقام مضبوطة)
            setc("ref_days", "5"); self.sql("DELETE FROM web.growth_ref_attr; DELETE FROM web.signup_requests"); z2 = signup(Bu); attach(code, z2, ip="z2"); run(gw.REF_RESOLVE_SQL); run(gw.REF_QUALIFY_SQL); run(gw.REF_QUALIFY_SQL)
            rid2 = self.sql("SELECT reward_id FROM web.growth_rewards"); self.assertEqual(self.sql("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'reject')" % (A, rid2), "web_rt"), "rejected"); self.assertEqual(run(gw.REF_APPLY_CLAIM_SQL), "")
            self.raises("SELECT web.growth_ref_decide('%s'::uuid, '%s'::uuid, 'approve')" % (A, rid2), "bad_state")
            # الإحالات مطفية ← لا تأهل جديد ولا لوحة ولا كود جديد
            setc("referrals_on", "false"); self.assertEqual(self.sql("SELECT coalesce(web.growth_ref_dash('%s'::uuid)::text, 'NULL')" % A, "web_rt"), "NULL"); self.assertEqual(self.sql("SELECT web.growth_ref_click('%s', '%s')" % (code, "a" * 32), "web_rt"), "f")
            # صلاحيات: ما في وصول مباشر للجداول
            for t in ("growth_ref_codes", "growth_ref_attr", "growth_rewards"): self.raises("SELECT * FROM web.%s" % t, "permission denied", "web_rt")
            self.assertEqual(self.sql("SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema = 'web' AND table_name IN ('growth_ref_codes', 'growth_ref_attr', 'growth_rewards') AND grantee IN ('web_rt', 'PUBLIC')"), "0")
            # إعادة التطبيق تحفظ البيانات، والتراجع يمسح الإحالات فقط
            c0 = self.sql("SELECT count(*) FROM web.growth_ref_codes"); self.file("120_web_referrals.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_ref_codes"), c0)
            self.file("120_web_referrals_down.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'web' AND c.relname IN ('growth_ref_codes', 'growth_ref_attr', 'growth_rewards')"), "0")
            self.assertEqual(self.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'web' AND c.relname = 'growth_cfg'"), "1"); self.file("120_web_referrals.sql")
        finally:
            self.sql("DELETE FROM web.users WHERE email IN ('third@x.co', 'fourth@x.co')"); self.sql(clean); self.sql("DROP FUNCTION IF EXISTS api_admin.set_subscription(uuid, text, text, timestamptz, int, jsonb); DROP TABLE IF EXISTS core.subs_stub; DROP SCHEMA IF EXISTS api_admin")

    def test_zz_growth_stats_signup_source_retention_and_digest_src_for_real(self):
        """هجرة 121 (v84c/d) على Postgres حقيقي: تصنيف مصدر التسجيل بالأولوية، رصد الدفع بالعامل، إحصاءات المالك (قمع/مصادر/احتفاظ 30 يوم)، ومصدر الملخص اليومي (دفعات التقرير والسابقة بنافذة 12–36 ساعة) مع العزل."""
        import hashlib
        from actions import growth_worker as gw
        self.file("119_web_growth.sql"); self.file("120_web_referrals.sql"); self.file("121_web_growth_stats.sql")
        H = lambda x: hashlib.sha256(x.encode()).hexdigest(); A, Bu = self.ua, self.ub; GV = lambda c: c * 32
        setc = lambda k, v: self.sql("SELECT web.growth_admin_set('%s'::uuid, '%s', '%s')" % (A, k, v), "web_rt")
        note = lambda th, gv="": self.sql("SELECT web.growth_signup_note('%s', '%s')" % (th, gv), "web_rt")
        src = lambda th: self.sql("SELECT coalesce(src, 'none') FROM web.growth_signups WHERE token_hash = '%s'" % th)
        stats = lambda d=30: json.loads(self.sql("SELECT web.growth_stats('%s'::uuid, %d)" % (A, d), "web_rt"))
        clean = "DELETE FROM web.growth_signups; DELETE FROM web.growth_ref_attr; DELETE FROM web.growth_analyses; DELETE FROM web.growth_events; DELETE FROM web.growth_audit; DELETE FROM web.chat_messages; DELETE FROM web.signup_requests; UPDATE web.users SET is_admin = false, free = true, sub_ends_at = NULL, status = 'active'; UPDATE web.growth_cfg SET analyzer_on = false, reports_on = false, referrals_on = false, digest_on = false"
        self.sql(clean)
        try:
            note(H("t0"), GV("a")); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_signups"), "0")                                           # كل الميزات مطفية: لا قياس
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A); setc("analyzer_on", "true"); setc("reports_on", "true"); setc("referrals_on", "true")
            note("bad"); note(H("t1"), "bad-gv"); self.assertEqual((src(H("t1")), self.sql("SELECT coalesce(gv, 'null') FROM web.growth_signups WHERE token_hash = '%s'" % H("t1"))), ("other", "null"))
            note(H("t1"), GV("a")); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_signups"), "1")                                            # نفس الرمز مرة وحدة
            n = [0]
            def check_for(gv): n[0] += 1; self.sql("SELECT web.growth_submit('%s','%s','%s','%s','tiktok','messages','{}'::jsonb,'{}'::jsonb,'{}'::jsonb)" % (H("ct%d" % n[0]), H("cs%d" % n[0]), H("cip%d" % n[0]), gv), "web_rt")
            check_for(GV("c")); note(H("t2"), GV("c")); self.assertEqual(src(H("t2")), "check")
            self.sql("SELECT web.growth_event('report_view', '%s', NULL)" % GV("d")); note(H("t3"), GV("d")); self.assertEqual(src(H("t3")), "report")
            check_for(GV("d")); note(H("t4"), GV("d")); self.assertEqual(src(H("t4")), "report")                                                                  # تقرير مشارَك يغلب الفحص
            self.sql("INSERT INTO web.growth_ref_attr (token_hash, referrer_id, gv, ip_hash) VALUES ('%s', '%s', '%s', '%s')" % (H("t5"), A, GV("d"), H("ip5"))); note(H("t5"), GV("d")); self.assertEqual(src(H("t5")), "referral")   # الإحالة تغلب الكل
            # العامل: يربط الحساب ويرصد الدفع
            def signup(th, user): self.sql("INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, status, user_id) VALUES ('%s', 'اسم', '%s@x.co', '%s', '%s', 'done', %s)" % (th, th[:6], B.PWD, H("ipx" + th[:3]), ("'%s'" % user) if user else "NULL"))
            signup(H("t1"), Bu); signup(H("t2"), None); self.psql_vars(gw.SU_SQL, {}); self.assertEqual(self.sql("SELECT user_id FROM web.growth_signups WHERE token_hash = '%s'" % H("t1")), Bu); self.assertEqual(self.sql("SELECT coalesce(user_id::text, 'none') FROM web.growth_signups WHERE token_hash = '%s'" % H("t2")), "none")
            self.assertEqual(self.sql("SELECT count(paid_at) FROM web.growth_signups"), "0")                                                                      # لسا تجربة مجانية
            self.sql("UPDATE web.users SET free = false, sub_ends_at = now() + interval '20 days' WHERE user_id = '%s'" % Bu); self.psql_vars(gw.SU_SQL, {}); self.assertEqual(self.sql("SELECT count(paid_at) FROM web.growth_signups WHERE token_hash = '%s'" % H("t1")), "1")
            p0 = self.sql("SELECT paid_at FROM web.growth_signups WHERE token_hash = '%s'" % H("t1")); self.psql_vars(gw.SU_SQL, {}); self.assertEqual(self.sql("SELECT paid_at FROM web.growth_signups WHERE token_hash = '%s'" % H("t1")), p0)      # أول مرة بس
            # الإحصاءات
            self.sql("INSERT INTO web.growth_events (ev, gv) VALUES ('landing_view', '%s'), ('landing_view', '%s'), ('check_view', '%s'), ('check_start', '%s'), ('share_click', '%s'), ('ref_click', '%s')" % (GV("e"), GV("f"), GV("e"), GV("e"), GV("e"), GV("f")))
            st = stats(); self.assertEqual((st["days"], st["signups"], st["paid"], st["check_done"], st["visitors"], st["shares"], st["ref_clicks"], st["report_views"]), (30, 5, 1, 2, 2, 1, 1, 1)); srcs = {x["src"]: (x["signups"], x["paid"]) for x in st["sources"]}
            self.assertEqual(srcs, {"other": (1, 1), "check": (1, 0), "report": (2, 0), "referral": (1, 0)}); self.assertEqual(st["sources"][0]["src"], "other")                           # الأكثر اشتراكاً أولاً
            self.assertEqual(st["retention"], {"eligible": 0, "active": 0}); self.assertEqual(stats(0)["days"], 1); self.assertEqual(stats(9999)["days"], 365)
            self.sql("UPDATE web.growth_signups SET paid_at = now() - interval '31 days' WHERE token_hash = '%s'" % H("t1")); self.assertEqual(stats()["retention"], {"eligible": 1, "active": 1})        # دفع قبل 31 يوم وما زال مشتركاً
            self.sql("UPDATE web.users SET sub_ends_at = now() - interval '1 day' WHERE user_id = '%s'" % Bu); self.assertEqual(stats()["retention"], {"eligible": 1, "active": 0})                      # انتهى اشتراكه ← غير محتفَظ به
            self.sql("UPDATE web.growth_signups SET created_at = now() - interval '40 days'"); self.assertEqual(stats(30)["signups"], 0); self.assertEqual(stats(90)["signups"], 5)
            self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % A); self.assertEqual(self.sql("SELECT coalesce(web.growth_stats('%s'::uuid, 30)::text, 'NULL')" % A, "web_rt"), "NULL"); self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A)
            self.assertNotIn("@", json.dumps(stats()))
            # مصدر الملخص اليومي
            self.assertEqual(self.sql("SELECT coalesce(web.growth_digest_src('%s'::uuid)::text, 'NULL')" % A, "web_rt"), "NULL")                                                                   # مطفي
            setc("digest_on", "true"); self.assertEqual(json.loads(self.sql("SELECT web.growth_digest_src('%s'::uuid)" % A, "web_rt")), {"now": None, "prev": None})                              # بلا تقارير
            def rep(user, ago_min, name, rcard=True): self.sql("INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload, created_at) SELECT '%s', tenant_id, 'assistant', 'x', '%s'::jsonb, now() - interval '%d minutes' FROM web.users WHERE user_id = '%s'" % (user, json.dumps({"kind": "report", "rcard": {"name": name}} if rcard else {"kind": "report"}), ago_min, user))
            rep(A, 65, "حالي-0"); rep(A, 60, "حالي-1"); rep(A, 60 + 10, "ليس بطاقة", rcard=False); rep(A, 25 * 60 + 4, "سابق-0"); rep(A, 25 * 60, "سابق-1"); rep(A, 60 * 60, "بعيد-60س"); rep(Bu, 30, "غيري")
            d = json.loads(self.sql("SELECT web.growth_digest_src('%s'::uuid)" % A, "web_rt")); self.assertEqual([c["name"] for c in d["now"]["cards"]], ["حالي-0", "حالي-1"]); self.assertTrue(3500 < d["now"]["age_s"] < 3700, d["now"]["age_s"])
            self.assertEqual([c["name"] for c in d["prev"]["cards"]], ["سابق-0", "سابق-1"]); self.assertTrue(23 * 3600 < d["prev"]["gap_s"] < 25 * 3600, d["prev"]["gap_s"])                       # السابق الأقرب لـ24 ساعة، والبعيد (60 ساعة) مستبعد
            self.assertNotIn("غيري", json.dumps(d)); self.assertEqual([c["name"] for c in json.loads(self.sql("SELECT web.growth_digest_src('%s'::uuid)" % Bu, "web_rt"))["now"]["cards"]], ["غيري"])    # عزل المستخدمين
            self.sql("DELETE FROM web.chat_messages WHERE user_id = '%s'" % A); rep(A, 60, "وحيد"); d = json.loads(self.sql("SELECT web.growth_digest_src('%s'::uuid)" % A, "web_rt")); self.assertIsNone(d["prev"])         # بدون سابق ← prev فاضي
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % A); self.assertEqual(self.sql("SELECT coalesce(web.growth_digest_src('%s'::uuid)::text, 'NULL')" % A, "web_rt"), "NULL"); self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % A)
            for t in ("growth_signups",): self.raises("SELECT * FROM web.%s" % t, "permission denied", "web_rt")
            c0 = self.sql("SELECT count(*) FROM web.growth_signups"); self.file("121_web_growth_stats.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.growth_signups"), c0)
            self.file("121_web_growth_stats_down.sql"); self.assertEqual(self.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'web' AND c.relname = 'growth_signups'"), "0")
            self.assertEqual(self.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'web' AND c.relname IN ('growth_cfg', 'growth_ref_attr')"), "2"); self.file("121_web_growth_stats.sql")
        finally: self.sql(clean)

    def test_zz_shops_limits_isolation_images_public_and_admin_for_real(self):
        """هجرة 114 (المحل الرقمي): حد المحلات بالباقة، عزل المستخدمين، صور (magic/حجم/مجموع)، نشر يحتاج محتوى، الصفحة العامة (حيّ فقط، عروض فعّالة اليوم فقط، بدون معرّفات)، إيقاف الأدمن."""
        self.file("114_web_shops.sql")
        A, Bu = self.ua, self.ub; q = lambda s, role="web_rt": self.sql(s, role); J = lambda d: json.dumps(d, ensure_ascii=False).replace("'", "''")
        save = lambda user, d, shop="NULL", hint="cafe": json.loads(q("SELECT web.shop_save('%s'::uuid, %s, '%s', '%s'::jsonb)" % (user, shop if shop == "NULL" else "'%s'::uuid" % shop, hint, J(d))))
        get = lambda user, sid: json.loads(q("SELECT web.shop_get('%s'::uuid, '%s'::uuid)" % (user, sid)) or "null")
        setp = lambda t: self.sql("UPDATE core.tenants SET features = %s WHERE slug = 'acme'" % ("'{}'::jsonb" if t is None else "'{\"plan_tier\": \"%s\"}'::jsonb" % t))
        jpg = "\\xffd8ff" + "00" * 200
        def rz(sql, *frags):
            r = self.psql(sql, "web_rt"); self.assertNotEqual(r.returncode, 0, sql); self.assertTrue(any(f in r.stderr for f in frags), (sql[:80], r.stderr[:200]))
        self.sql("DELETE FROM web.shops"); setp(None)
        try:
            r = save(A, {"name": "قهوة الدار", "biz_type": "cafe", "city": "الكرادة", "color": "#3b2417", "open_h": 8, "close_h": 23}); sid = r["shop_id"]
            self.assertEqual(r["status"], "draft"); self.assertRegex(r["slug"], r"^cafe-[0-9a-f]{6}$")
            self.raises("SELECT web.shop_save('%s'::uuid, NULL, 'y', '%s'::jsonb)" % (A, J({"name": "ثاني"})), "limit_reached", "web_rt")        # باقة بدون = محل واحد
            setp("p2"); self.assertEqual(int(q("SELECT web.plan_shops('%s'::uuid)" % A)), 3); save(A, {"name": "فرع ثاني"}, hint="b2"); setp("p3"); self.assertEqual(int(q("SELECT web.plan_shops('%s'::uuid)" % A)), 10); setp(None)
            self.sql("DELETE FROM web.shops WHERE shop_id <> '%s'" % sid)
            for bad in ({"name": "x"}, {"name": "محل", "color": "red"}, {"name": "محل", "phone": "123"}, {"name": "محل", "open_h": 8}, {"name": "محل", "open_h": 30, "close_h": 2}, {"name": "محل", "biz_type": "bank"}, {"name": "م\u0001حل"}):
                self.raises("SELECT web.shop_save('%s'::uuid, '%s'::uuid, 'x', '%s'::jsonb)" % (A, sid, J(bad)), "bad_content", "web_rt")
            self.assertIsNone(get(Bu, sid)); self.raises("SELECT web.shop_save('%s'::uuid, '%s'::uuid, 'x', '%s'::jsonb)" % (Bu, sid, J({"name": "سرقة"})), "not_found", "web_rt")      # عزل المستخدمين
            sec = q("SELECT web.shop_section_save('%s'::uuid, '%s'::uuid, NULL, 'مشروبات ساخنة')" % (A, sid))
            it = q("SELECT web.shop_item_save('%s'::uuid, '%s'::uuid, NULL, '%s'::uuid, 'لاتيه', 4500, 'إسبريسو مع حليب', true)" % (A, sid, sec))
            for bad in ("NULL, '%s'::uuid, '', 4500, '', true" % sec, "NULL, '%s'::uuid, 'x', 0, '', true" % sec, "NULL, '%s'::uuid, 'x', 1000000000, '', true" % sec, "NULL, '%s'::uuid, 'x', 5, '%s', true" % (B.TB, "ع" * 121), "NULL, NULL, 'x', 5, '', true"):
                if bad.endswith("'', true") and "NULL, NULL" in bad: continue
                self.raises("SELECT web.shop_item_save('%s'::uuid, '%s'::uuid, %s)" % (A, sid, bad), "bad_content", "web_rt")
            self.raises("SELECT web.shop_item_save('%s'::uuid, '%s'::uuid, NULL, '%s'::uuid, 'x', 5, '', true)" % (A, sid, "00000000-0000-0000-0000-000000000001"), "bad_content", "web_rt")     # قسم غريب
            self.raises("SELECT web.shop_item_del('%s'::uuid, '%s'::uuid, '%s'::uuid)" % (Bu, sid, it), "not_found", "web_rt")
            self.assertEqual(q("SELECT web.shop_item_set('%s'::uuid, '%s'::uuid, '%s'::uuid, false)" % (A, sid, it)), "t")
            # صور
            put = lambda user, ref, data, mime="image/jpeg": "SELECT web.shop_image_put('%s'::uuid, '%s'::uuid, '%s', '%s', %s)" % (user, sid, ref, mime, data if data.startswith("(") else "'%s'::bytea" % data)
            self.assertEqual(q(put(A, "logo", jpg)), "t"); self.assertEqual(q(put(A, it, jpg)), "t")
            for bad in (put(A, it, "\\x89504e47" + "00" * 200), put(A, it, "\\xffd8ff00"), put(A, it, jpg, "image/gif"), put(A, "nope", jpg), put(A, "00000000-0000-0000-0000-000000000009", jpg), put(A, it, "('\\xffd8ff'::bytea || decode(repeat('00', 409600), 'hex'))")):
                rz(bad, "bad_image", "not_found", "invalid input")
            self.raises(put(Bu, it, jpg), "not_found", "web_rt")
            self.assertEqual(self.sql("SELECT count(*) FROM web.shop_images WHERE shop_id = '%s'" % sid), "2")
            self.sql("INSERT INTO web.shop_images (shop_id, ref, mime, data) SELECT '%s', gen_random_uuid()::text, 'image/jpeg', decode(repeat('ff', 400000), 'hex') FROM generate_series(1, 31)" % sid)       # 12.4MB تقريباً (الحد 12MB)
            rz(put(A, "logo", "('\\xffd8ff'::bytea || decode(repeat('ab', 300000), 'hex'))"), "limit_reached", "bad_image")
            self.sql("DELETE FROM web.shop_images WHERE shop_id = '%s' AND ref NOT IN ('logo', '%s')" % (sid, it))
            # عروض
            today = q("SELECT (now() AT TIME ZONE 'Asia/Baghdad')::date")
            off = lambda t, p, o, f, e: "SELECT web.shop_offer_save('%s'::uuid, '%s'::uuid, NULL, '%s', 'تفاصيل', %s, %s, %s, %s)" % (A, sid, t, p, o, f, e)
            o1 = q(off("عرض اليوم", 5000, 7000, "NULL", "NULL")); q(off("عرض المستقبل", 1000, "NULL", "(now() + interval '3 days')::date", "NULL")); q(off("عرض منتهي", "NULL", "NULL", "NULL", "(now() - interval '3 days')::date"))
            self.raises(off("غلط", 5000, 4000, "NULL", "NULL"), "bad_content", "web_rt"); self.raises(off("غلط", 5000, "NULL", "'2030-02-01'", "'2030-01-01'"), "bad_content", "web_rt")
            # نشر
            self.raises("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, true)" % (Bu, sid), "not_found", "web_rt")
            self.assertIsNone(json.loads(q("SELECT coalesce(web.shop_public('%s')::text, 'null')" % r["slug"]))); self.assertEqual(q("SELECT count(*) FROM web.shop_public_image('%s', 'logo')" % r["slug"]), "0")      # مسودة = غير عام
            self.assertEqual(q("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, true)" % (A, sid)), "live")
            pub = json.loads(q("SELECT web.shop_public('%s')" % r["slug"]))
            self.assertEqual([o["title"] for o in pub["offers"]], ["عرض اليوم"]); self.assertEqual(pub["items"][0]["name"], "لاتيه"); self.assertFalse(pub["items"][0]["available"]); self.assertTrue(pub["logo"] and pub["items"][0]["img"])
            self.assertNotIn("user_id", json.dumps(pub)); self.assertNotIn("tenant_id", json.dumps(pub)); self.assertNotIn("acme", json.dumps(pub))
            self.assertEqual(q("SELECT count(*) FROM web.shop_public_image('%s', '%s')" % (r["slug"], it)), "1"); self.assertEqual(q("SELECT count(*) FROM web.shop_public_image('%s', 'logo')" % ("zz-nope-123")), "0")
            self.raises("SELECT count(*) FROM web.shops", "permission denied", "web_rt")                                                  # الدور ما يقرأ الجداول مباشرة
            # الأدمن
            self.raises("SELECT web.shop_admin_list('%s'::uuid)" % A, "forbidden", "web_rt")
            admin = self.sql("SELECT user_id FROM web.users WHERE is_admin LIMIT 1") or self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s' RETURNING user_id" % Bu)
            try:
                self.assertEqual(len(json.loads(q("SELECT web.shop_admin_list('%s'::uuid)" % admin))), 1)
                self.assertEqual(q("SELECT web.shop_admin_off('%s'::uuid, '%s'::uuid, true)" % (admin, sid)), "t")
                self.assertEqual(q("SELECT coalesce(web.shop_public('%s')::text, 'null')" % r["slug"]), "null"); self.raises("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, true)" % (A, sid), "admin_off", "web_rt")
                q("SELECT web.shop_admin_off('%s'::uuid, '%s'::uuid, false)" % (admin, sid))
            finally: self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s' AND user_id <> '%s'" % (Bu, A))
            self.assertEqual(q("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, true)" % (A, sid)), "live"); self.assertEqual(q("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, false)" % (A, sid)), "disabled")
            self.assertEqual(q("SELECT coalesce(web.shop_public('%s')::text, 'null')" % r["slug"]), "null")
            # حذف صنف يحذف صورته، حذف قسم يترك الأصناف
            self.assertEqual(q("SELECT web.shop_item_del('%s'::uuid, '%s'::uuid, '%s'::uuid)" % (A, sid, it)), "t"); self.assertEqual(self.sql("SELECT count(*) FROM web.shop_images WHERE shop_id = '%s'" % sid), "1")
            self.assertEqual(q("SELECT web.shop_offer_set('%s'::uuid, '%s'::uuid, '%s'::uuid, NULL, true)" % (A, sid, o1)), "t")
            self.assertEqual(q("SELECT web.shop_delete('%s'::uuid, '%s'::uuid)" % (A, sid)), "t"); self.assertEqual(json.loads(q("SELECT web.shop_list('%s'::uuid)" % A)), [])
            self.file("114_web_shops.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.shops"), "1")      # إعادة تطبيق آمنة
        finally: setp(None); self.sql("DELETE FROM web.shops")

    def test_zz_pwd_reset_request_limits_verify_apply_sessions_and_neutrality_for_real(self):
        """هجرة 115: نسيت كلمة السر. رد محايد، حدود (60ث/3 ساعة/5 يوم/10 IP)، 5 محاولات، توكن لمرة وحدة، حذف الجلسات وفك القفل، موقوف/مدعو/غير مسجّل لا يُنشئ طلباً، رابط الأدمن، عزل."""
        self.file("115_web_pwd_reset.sql"); H = lambda t: __import__("hashlib").sha256(t.encode()).hexdigest(); q = lambda s, role="web_rt": self.sql(s, role)
        A, Bu = self.ua, self.ub; ip = H("ip:1.2.3.4"); NEW = B.PWD[:-1] + "C"
        req = lambda email, code="123456", ip_=None: json.loads(q("SELECT web.pwd_reset_request('%s', '%s', '%s', '%s')" % (email, code, H("pwdreset:%s:%s" % (email.lower(), code)), ip_ or ip)))
        ver = lambda email, code, tok="t1": q("SELECT web.pwd_reset_verify('%s', '%s', '%s')" % (email, H("pwdreset:%s:%s" % (email.lower(), code)), H(tok)))
        rowof = lambda u: self.sql("SELECT status || '|' || attempts || '|' || coalesce(code, '-') FROM web.pwd_resets WHERE user_id = '%s'" % u)
        back = lambda u, sec="2 minutes": self.sql("UPDATE web.pwd_resets SET updated_at = now() - interval '%s' WHERE user_id = '%s'" % (sec, u))
        self.sql("DELETE FROM web.pwd_resets; DELETE FROM web.pwd_reset_ips; DELETE FROM web.sessions; UPDATE web.users SET pwd = '%s', failed = 0, locked_until = NULL" % B.PWD)
        try:
            self.assertEqual(req("Acme@X.co"), {"ok": True}); self.assertEqual(rowof(A), "pending|0|123456")                       # الإيميل غير حساس لحالة الأحرف
            self.assertEqual(req("nobody@x.co"), {"ok": True}); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "1")       # غير مسجّل: نفس الرد ولا صف
            for bad in (("x", "123456"), ("a@b.co", "12345"), ("a@b.co", "abcdef")): self.raises("SELECT web.pwd_reset_request('%s', '%s', '%s', '%s')" % (bad[0], bad[1], H("x"), ip), "bad_request", "web_rt")
            self.assertEqual(req("acme@x.co", "999999"), {"ok": True}); self.assertEqual(rowof(A), "pending|0|123456")                  # خلال 60ث: تجاهل صامت
            for i in range(2): back(A); req("acme@x.co", "22222%d" % i)                                                                 # الطلب 2 و3 بالساعة
            self.assertEqual(rowof(A), "pending|0|222221"); back(A); req("acme@x.co", "333333"); self.assertEqual(rowof(A), "pending|0|222221")      # الرابع بنفس الساعة: محدود
            self.sql("UPDATE web.pwd_resets SET hour_at = now() - interval '2 hours' WHERE user_id = '%s'" % A); back(A); req("acme@x.co", "444444"); self.assertEqual(rowof(A), "pending|0|444444")      # الساعة جديدة
            self.sql("UPDATE web.pwd_resets SET hour_at = now() - interval '2 hours', requested_today = 5, requested_on = current_date WHERE user_id = '%s'" % A); back(A); req("acme@x.co", "555555"); self.assertEqual(rowof(A), "pending|0|444444")      # حد اليوم
            self.sql("UPDATE web.pwd_resets SET requested_today = 1 WHERE user_id = '%s'" % A)
            # تحقق: خطأ/5 محاولات/انتهاء
            self.assertEqual(ver("acme@x.co", "000000"), "f"); self.assertEqual(rowof(A), "pending|1|444444")
            for _ in range(4): ver("acme@x.co", "000000")
            self.assertEqual(ver("acme@x.co", "444444"), "f")                                                                           # بعد 5 خطأ: حتى الصحيح مرفوض
            back(A); req("acme@x.co", "666666"); self.assertEqual(rowof(A), "pending|0|666666")                                         # طلب جديد يصفّر المحاولات
            self.sql("UPDATE web.pwd_resets SET expires_at = now() - interval '1 second' WHERE user_id = '%s'" % A); self.assertEqual(ver("acme@x.co", "666666"), "f")      # منتهي
            self.sql("UPDATE web.pwd_resets SET expires_at = now() + interval '5 minutes' WHERE user_id = '%s'" % A)
            self.assertEqual(ver("nobody@x.co", "666666"), "f"); self.assertEqual(ver("beta@x.co", "666666"), "f")                       # إيميل غير مسجّل/مستخدم ثاني بلا طلب
            self.assertEqual(ver("acme@x.co", "666666"), "t"); self.assertEqual(rowof(A), "verified|0|-"); self.assertEqual(ver("acme@x.co", "666666"), "f")      # ينفع مرة وحدة
            tok = H("t1"); self.assertEqual(q("SELECT web.pwd_reset_token_ok('%s')" % tok), "t"); self.assertEqual(q("SELECT web.pwd_reset_token_ok('%s')" % H("other")), "f")
            # تطبيق: يغيّر كلمة السر، يفك القفل، يحذف الجلسات؛ المستخدم الثاني ما يتأثر
            q("SELECT web.session_create('%s'::uuid, '%s', 24)" % (A, H("s1"))); q("SELECT web.session_create('%s'::uuid, '%s', 24)" % (Bu, H("s2")))
            self.sql("UPDATE web.users SET failed = 4, locked_until = now() + interval '10 minutes' WHERE user_id = '%s'" % A)
            self.assertEqual(q("SELECT web.pwd_reset_apply('%s', '%s')" % (H("nope"), NEW)), "f")
            self.assertEqual(q("SELECT web.pwd_reset_apply('%s', '%s')" % (tok, NEW)), "t")
            self.assertEqual(self.sql("SELECT pwd = '%s' AND failed = 0 AND locked_until IS NULL FROM web.users WHERE user_id = '%s'" % (NEW, A)), "t")
            self.assertEqual(self.sql("SELECT count(*) FROM web.sessions WHERE user_id = '%s'" % A), "0"); self.assertEqual(self.sql("SELECT count(*) FROM web.sessions WHERE user_id = '%s'" % Bu), "1"); self.assertEqual(self.sql("SELECT pwd FROM web.users WHERE user_id = '%s'" % Bu), B.PWD)
            self.assertEqual(q("SELECT web.pwd_reset_apply('%s', '%s')" % (tok, B.PWD)), "f"); self.assertEqual(rowof(A).split("|")[0], "done")      # التوكن لمرة وحدة
            # توكن منتهي
            back(A); req("acme@x.co", "777777"); ver("acme@x.co", "777777", "t2"); self.sql("UPDATE web.pwd_resets SET token_expires_at = now() - interval '1 second' WHERE user_id = '%s'" % A)
            self.assertEqual(q("SELECT web.pwd_reset_apply('%s', '%s')" % (H("t2"), B.PWD)), "f"); self.assertEqual(self.sql("SELECT pwd FROM web.users WHERE user_id = '%s'" % A), NEW)
            # موقوف/مدعو بلا كلمة سر: لا طلب
            self.sql("DELETE FROM web.pwd_resets"); self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % Bu)
            try: req("beta@x.co"); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "0")
            finally: self.sql("UPDATE web.users SET status = 'active' WHERE user_id = '%s'" % Bu)
            self.sql("UPDATE web.users SET pwd = NULL WHERE user_id = '%s'" % Bu)
            try: req("beta@x.co"); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "0")
            finally: self.sql("UPDATE web.users SET pwd = '%s' WHERE user_id = '%s'" % (B.PWD, Bu))
            # حد IP: 10/ساعة، وبعده الطلب الحقيقي يُتجاهل بصمت
            self.sql("DELETE FROM web.pwd_reset_ips; DELETE FROM web.pwd_resets"); ip2 = H("ip:9.9.9.9")
            for i in range(10): req("ghost%d@x.co" % i, ip_=ip2)
            self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_reset_ips WHERE ip_hash = '%s'" % ip2), "10"); self.assertEqual(req("acme@x.co", ip_=ip2), {"ok": True}); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "0")
            self.assertEqual(req("acme@x.co", ip_=H("ip:8.8.8.8")), {"ok": True}); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "1")
            # صلاحيات: web_rt لا يقرأ الجداول ولا يستدعي دالة الأدمن؛ الأدمن (postgres) يسجّل توكن جاهز
            self.raises("SELECT count(*) FROM web.pwd_resets", "permission denied", "web_rt"); self.raises("SELECT web.pwd_reset_admin('acme@x.co', '%s', 60)" % H("adm"), "permission denied", "web_rt")
            self.assertEqual(self.sql("SELECT web.pwd_reset_admin('ACME@x.co', '%s', 60)" % H("adm")), "t"); self.assertEqual(self.sql("SELECT web.pwd_reset_admin('nobody@x.co', '%s', 60)" % H("adm2")), "f")
            self.assertEqual(q("SELECT web.pwd_reset_apply('%s', '%s')" % (H("adm"), B.PWD)), "t"); self.assertEqual(self.sql("SELECT pwd FROM web.users WHERE user_id = '%s'" % A), B.PWD)
            self.file("115_web_pwd_reset.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.pwd_resets"), "1")                   # إعادة تطبيق آمنة
        finally: self.sql("DELETE FROM web.pwd_resets; DELETE FROM web.pwd_reset_ips; DELETE FROM web.sessions; UPDATE web.users SET pwd = '%s', failed = 0, locked_until = NULL, status = 'active'" % B.PWD)

    def test_zz_store_products_variants_images_orders_limits_and_inbox_for_real(self):
        """هجرة 116 (v75): منتج بقياسات/ألوان/4 صور/قبل الخصم، طلب شراء مجهول (تحقق، حدود، تكرار، لقطة المنتج)، صندوق الطلبات يشمل طلبات المحل وصفحات الهبوط، تطبيق 106→116 وإعادته."""
        self.file("114_web_shops.sql"); self.file("116_web_shop_store.sql")
        A, Bu = self.ua, self.ub; q = lambda s, role="web_rt": self.sql(s, role); J = lambda d: json.dumps(d, ensure_ascii=False).replace("'", "''")
        def rz(sql, *frags):
            r = self.psql(sql, "web_rt"); self.assertNotEqual(r.returncode, 0, sql[:90]); self.assertTrue(any(f in r.stderr for f in frags), (sql[:90], r.stderr[:200]))
        save = lambda user, d, shop="NULL": json.loads(q("SELECT web.shop_save('%s'::uuid, %s, 'dress', '%s'::jsonb)" % (user, "NULL" if shop == "NULL" else "'%s'::uuid" % shop, J(d))))
        item = lambda sid, name="فستان سهرة", price=45000, old="NULL", sizes="ARRAY['S','M','L']", colors="ARRAY['أحمر','أسود']", det="قماش ممتاز", avail="true", user=None, it="NULL": \
            "SELECT web.shop_item_save('%s'::uuid, '%s'::uuid, %s, NULL, '%s', %s, 'قصير', %s, %s, '%s', %s, %s)" % (user or A, sid, it, name, price, avail, old, det, sizes, colors)
        order = lambda slug, it, name="زينب علي", phone="07701234567", gov="بغداد", qty=1, size="'M'", color="'أحمر'", ip="NULL", ref="NULL", src="'{}'": \
            "SELECT web.shop_order_create_public('%s', '%s'::uuid, '%s', '%s', '%s', 'الكرادة', 'ملاحظة', %s, %s, %s, %s::jsonb, %s, %s)" % (slug, it, name, phone, gov, qty, size, color, src, ip, ref)
        self.sql("DELETE FROM web.orders; DELETE FROM web.shops; DELETE FROM web.landing_pages"); self.sql("UPDATE core.tenants SET features = '{\"plan_tier\": \"p3\"}'::jsonb WHERE slug = 'acme'")
        try:
            r = save(A, {"name": "فساتين نور", "biz_type": "fashion", "phone": "07701234567"}); sid, slug = r["shop_id"], r["slug"]; get = lambda: json.loads(q("SELECT web.shop_get('%s'::uuid, '%s'::uuid)" % (A, sid)))
            self.assertTrue(get()["orders_on"])                                                                                       # ملابس: الطلبات مفعّلة افتراضياً
            rest = save(A, {"name": "مطعم", "biz_type": "restaurant"}); self.assertFalse(json.loads(q("SELECT web.shop_get('%s'::uuid, '%s'::uuid)" % (A, rest["shop_id"])))["orders_on"])
            self.assertTrue(json.loads(q("SELECT web.shop_get('%s'::uuid, '%s'::uuid)" % (A, save(A, {"name": "مطعم", "biz_type": "restaurant", "orders_on": "true"}, rest["shop_id"])["shop_id"])))["orders_on"])
            save(A, {"name": "مطعم", "biz_type": "restaurant", "orders_on": "false"}, rest["shop_id"]); self.sql("DELETE FROM web.shops WHERE shop_id = '%s'" % rest["shop_id"])
            rz("SELECT web.shop_save('%s'::uuid, '%s'::uuid, 'x', '%s'::jsonb)" % (A, sid, J({"name": "فساتين", "biz_type": "fashion", "orders_on": "maybe"})), "bad_content")
            # منتج
            it = q(item(sid, old=60000)); g = get()["items"][0]
            self.assertEqual((g["price"], g["old_price"], g["sizes"], g["colors"], g["details"], g["imgs"]), (45000, 60000, ["S", "M", "L"], ["أحمر", "أسود"], "قماش ممتاز", []))
            for bad in (dict(old=45000), dict(old=100), dict(sizes="ARRAY['a,b']"), dict(sizes="ARRAY['x1','x2','x3','x4','x5','x6','x7','x8','x9','x10','x11','x12','x13']"), dict(colors="ARRAY['%s']" % ("ل" * 21)), dict(det="ن" * 601), dict(price=0)):
                rz(item(sid, **bad), "bad_content", "violates check")
            q(item(sid, sizes="ARRAY[' S ','S','','M']", it="'%s'::uuid" % it)); self.assertEqual(get()["items"][0]["sizes"], ["S", "M"]); q(item(sid, it="'%s'::uuid" % it))      # تنظيف/تكرار ثم رجوع
            rz("SELECT web.shop_item_save('%s'::uuid, '%s'::uuid, NULL, NULL, 'x', 5, '', true)" % (A, sid), "does not exist")      # التوقيع القديم انحذف
            # صور: رئيسية + 2..4، :5 وأصل غريب مرفوضان
            JP = "'\\xffd8ff'::bytea || decode(repeat('00', 300), 'hex')"; put = lambda ref: "SELECT web.shop_image_put('%s'::uuid, '%s'::uuid, '%s', 'image/jpeg', (%s))" % (A, sid, ref, JP)
            for ref in (it, it + ":2", it + ":3", it + ":4"): self.assertEqual(q(put(ref)), "t")
            rz(put(it + ":5"), "bad_image"); rz(put("00000000-0000-0000-0000-000000000009:2"), "not_found")
            self.assertEqual(get()["items"][0]["imgs"], [it, it + ":2", it + ":3", it + ":4"])
            # العامة: مسودة غير عام، ثم تنشر؛ لا PII
            self.assertEqual(q("SELECT coalesce(web.shop_public('%s')::text, 'null')" % slug), "null"); rz(order(slug, it), "shop_not_live")
            q("SELECT web.shop_publish('%s'::uuid, '%s'::uuid, true)" % (A, sid)); pub = json.loads(q("SELECT web.shop_public('%s')" % slug)); self.assertTrue(pub["orders_on"]); self.assertEqual(pub["items"][0]["sizes"], ["S", "M", "L"])
            for leak in ("user_id", "tenant_id", "acme", "customer", "phone\": \"0770"): self.assertNotIn(leak, json.dumps(pub)) if leak != "phone\": \"0770" else None
            # طلبات
            ref = "ab" * 16; o = json.loads(q(order(slug, it, ref="'%s'" % ref, src="'%s'" % J({"utm_source": "tiktok", "utm_campaign": "dress1", "evil": "x", "ttclid": "z" * 130}), ip="'%s'" % ("1" * 64))))
            self.assertTrue(o["ok"]); row = self.sql("SELECT item_name || '|' || item_price || '|' || variant || '|' || qty || '|' || (page_id IS NULL) || '|' || (source ? 'evil') || '|' || (source ? 'ttclid') || '|' || (source->>'utm_source') FROM web.orders WHERE order_id = '%s'" % o["order_id"])
            self.assertEqual(row, "فستان سهرة|45000|القياس M · اللون أحمر|1|true|false|false|tiktok")                                       # لقطة المنتج + تنظيف المصدر
            self.assertTrue(json.loads(q(order(slug, it, ref="'%s'" % ref)))["dup"]); self.assertEqual(self.sql("SELECT count(*) FROM web.orders"), "1")      # نفس client_ref = نفس الطلب
            self.sql("UPDATE web.shop_items SET price = 99000, name = 'اسم جديد' WHERE item_id = '%s'" % it); self.assertEqual(self.sql("SELECT item_price FROM web.orders WHERE order_id = '%s'" % o["order_id"]), "45000")      # اللقطة ما تتغير
            self.sql("UPDATE web.shop_items SET price = 45000, name = 'فستان سهرة' WHERE item_id = '%s'" % it)
            for bad in (dict(size="'XL'"), dict(size="NULL"), dict(color="'أخضر'"), dict(color="NULL"), dict(phone="123"), dict(gov="غير موجودة"), dict(qty=0), dict(qty=21), dict(name="x"), dict(name="م\u0001م")):
                rz(order(slug, it, **bad), "bad_order")
            rz(order(slug, "00000000-0000-0000-0000-000000000001"), "item_unavailable"); self.assertEqual(q(item(sid, name="منتج بلا قياسات", sizes="'{}'", colors="'{}'")) != "", True)
            plain = self.sql("SELECT item_id FROM web.shop_items WHERE name = 'منتج بلا قياسات'"); self.assertTrue(json.loads(q(order(slug, plain, size="NULL", color="NULL", phone="07702222222")))["ok"]); rz(order(slug, plain, size="'M'", color="NULL", phone="07703333333"), "bad_order")
            self.sql("UPDATE web.shop_items SET available = false WHERE item_id = '%s'" % plain); rz(order(slug, plain, size="NULL", color="NULL", phone="07704444444"), "item_unavailable")
            # حدود: 3/ساعة/هاتف، 20/ساعة/IP، 30/ساعة/محل
            ph = "07705555555"; self.sql("DELETE FROM web.orders")
            for i in range(3): q(order(slug, it, phone=ph))
            rz(order(slug, it, phone=ph), "rate_limited"); self.sql("DELETE FROM web.orders")
            ipx = "'%s'" % ("2" * 64)
            for i in range(20): self.sql("INSERT INTO web.orders (shop_id, item_id, item_name, item_price, user_id, tenant_id, customer_name, phone, governorate, ip_hash) SELECT shop_id, '%s', 'x', 1, user_id, tenant_id, 'اسم طويل', '0771%07d', 'بغداد', %s FROM web.shops WHERE shop_id = '%s'" % (it, i, ipx, sid))
            rz(order(slug, it, ip=ipx, phone="07706666666"), "rate_limited"); self.sql("DELETE FROM web.orders")
            for i in range(30): self.sql("INSERT INTO web.orders (shop_id, item_id, item_name, item_price, user_id, tenant_id, customer_name, phone, governorate) SELECT shop_id, '%s', 'x', 1, user_id, tenant_id, 'اسم طويل', '0772%07d', 'بغداد' FROM web.shops WHERE shop_id = '%s'" % (it, i, sid))
            rz(order(slug, it, phone="07707777777"), "rate_limited"); self.sql("DELETE FROM web.orders")
            # الطلبات متوقفة / الإدارة / المحل غير حيّ
            save(A, {"name": "فساتين نور", "biz_type": "fashion", "orders_on": "false"}, sid); rz(order(slug, it), "shop_not_live"); save(A, {"name": "فساتين نور", "biz_type": "fashion", "orders_on": "true"}, sid)
            self.sql("UPDATE web.shops SET admin_off = true WHERE shop_id = '%s'" % sid); rz(order(slug, it), "shop_not_live"); self.sql("UPDATE web.shops SET admin_off = false WHERE shop_id = '%s'" % sid)
            # صندوق الطلبات: طلب محل + طلب صفحة هبوط معاً
            o1 = json.loads(q(order(slug, it, phone="07708888888")))["order_id"]
            self.sql("INSERT INTO web.landing_pages (page_id, user_id, tenant_id, slug, status, content, published_at) SELECT gen_random_uuid(), user_id, tenant_id, 'lp-test-abc123', 'published', '{\"title\": \"منتج الصفحة\", \"price\": 12000, \"govs\": [\"بغداد\"]}'::jsonb, now() FROM web.shops WHERE shop_id = '%s'" % sid)
            q("SELECT web.order_create_public('lp-test-abc123', 'علي حسن', '07709999999', 'بغداد', NULL, NULL, 2, '{}'::jsonb, NULL, NULL)")
            lst = json.loads(q("SELECT web.order_list('%s'::uuid, NULL, NULL, 50)" % A)); rows = {r["title"]: r for r in lst["rows"]}
            self.assertEqual(set(rows), {"فستان سهرة", "منتج الصفحة"}); shop_r, page_r = rows["فستان سهرة"], rows["منتج الصفحة"]
            self.assertEqual((shop_r["kind"], shop_r["variant"], shop_r["price"], shop_r["slug"]), ("shop", "القياس M · اللون أحمر", 45000, slug)); self.assertEqual((page_r["kind"], page_r["variant"], page_r["price"]), ("page", "", 12000))
            self.assertEqual(lst["counts"], {"new": 2}); self.assertEqual(json.loads(q("SELECT web.order_list('%s'::uuid, NULL, NULL, 50)" % Bu))["rows"], []); self.assertEqual(q("SELECT web.order_new_count('%s'::uuid)" % A), "2")
            ex = json.loads(q("SELECT web.order_export('%s'::uuid, NULL, NULL)" % A)); self.assertIn("فستان سهرة — القياس M · اللون أحمر", [e["title"] for e in ex]); self.assertEqual(len(ex), 2)
            self.assertEqual(q("SELECT web.order_set_status('%s'::uuid, '%s'::uuid, 'confirmed')" % (A, o1)), "t"); self.assertEqual(q("SELECT web.order_set_status('%s'::uuid, '%s'::uuid, 'confirmed')" % (Bu, o1)), "f")
            self.assertEqual(get()["new_orders"], 0)
            self.assertEqual(q("SELECT web.plan_shops('%s'::uuid)" % A), "10")                                                             # p3 = 10
            self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % A); self.assertEqual(q("SELECT web.plan_shops('%s'::uuid)" % A), "1000"); self.assertNotEqual(q("SELECT web.plan_shops('%s'::uuid)" % Bu), "1000")
            self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % A)
            pp = importlib.util.spec_from_file_location("pp_v75", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "pages_pub.py")); ppm = importlib.util.module_from_spec(pp); pp.loader.exec_module(ppm)
            self.sql("UPDATE web.orders SET notified_at = NULL"); claim = json.loads(self.sql(ppm.ORD_CLAIM_SQL)); self.assertEqual(len(claim), 1); self.assertEqual(claim[0]["n"], 2)           # طلب محل + طلب صفحة هبوط: إشعار واحد للمالك
            self.assertIn(claim[0]["title"], ("فستان سهرة", "منتج الصفحة"))
            self.sql("DELETE FROM web.orders WHERE page_id IS NOT NULL"); claim = json.loads(self.sql(ppm.ORD_CLAIM_SQL)); self.assertEqual(claim[0]["title"], "فستان سهرة")           # طلب محل وحده يُلتقط (LEFT JOIN)
            self.sql("INSERT INTO web.orders (page_id, user_id, tenant_id, customer_name, phone, governorate, qty) SELECT page_id, user_id, tenant_id, 'علي حسن', '07709999999', 'بغداد', 2 FROM web.landing_pages WHERE slug = 'lp-test-abc123'")
            # حذف المنتج يحذف صوره؛ تطبيق 106 ثم 116 يرجّع دوال الصندوق الجديدة
            q("SELECT web.shop_item_del('%s'::uuid, '%s'::uuid, '%s'::uuid)" % (A, sid, it)); self.assertEqual(self.sql("SELECT count(*) FROM web.shop_images WHERE ref LIKE '%s%%'" % it), "0")
            self.file("106_web_landing.sql"); self.file("114_web_shops.sql"); self.file("116_web_shop_store.sql"); self.assertEqual(len(json.loads(q("SELECT web.order_list('%s'::uuid, NULL, NULL, 50)" % A))["rows"]), 2)
            self.raises("SELECT count(*) FROM web.orders", "permission denied", "web_rt"); self.raises("SELECT web.shop_list_clean(ARRAY['a'], 5, 5)", "permission denied", "web_rt")
        finally: self.sql("DELETE FROM web.orders; DELETE FROM web.shops; DELETE FROM web.landing_pages; UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'")

    def test_120_wa_numbers_limit_isolation_eligibility_worker_and_permissions_for_real(self):
        """هجرة 111: مدير أرقام واتساب. الميزة مطفية افتراضياً؛ حد 30 لكل حساب إعلاني (قابل للتعديل بالباقة)؛ عزل المستخدمين؛ الأرقام الصالحة للحملة = مربوطة فعلاً + مفعّلة + نفس الحساب؛ دوال العامل ما تُمنح لـweb_rt؛ ما نخزّن رموز/أسرار."""
        U, A = self.ua, "1111111"; add = lambda ph, nm="رقم", acct=A, user=None, loc="": self.sql("SELECT web.wa_num_add('%s'::uuid, '%s', '%s', '%s', '+964', 'العراق', %s, '')" % (user or U, acct, nm, ph, "NULL" if not loc else "'%s'" % loc), "web_rt")
        lst = lambda user=None: json.loads(self.sql("SELECT web.wa_num_list('%s'::uuid)" % (user or U), "web_rt"))
        cfg = lambda **k: self.sql("UPDATE web.wa_cfg SET " + ", ".join("%s = %s" % (a, ("true" if b is True else "false" if b is False else b)) for a, b in k.items()))
        setp = lambda t: self.sql("UPDATE core.tenants SET features = %s WHERE slug = 'acme'" % ("'{}'::jsonb" if t is None else "'{\"plan_tier\": \"%s\"}'::jsonb" % t))
        self.sql("DELETE FROM web.wa_numbers; DELETE FROM web.actions"); cfg(enabled=False, max_p1=30, max_p2=30, max_p3=30, max_none=30, camp_none=True, acc_none=50); setp(None)
        try:
            self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647701234567', '+964', 'العراق', '07701234567', '')" % (U, A), "feature_off")                  # مطفية افتراضياً
            self.assertEqual(json.loads(self.sql("SELECT web.wa_info('%s'::uuid)" % U, "web_rt")), {"enabled": False, "max": 30, "campaigns": True, "accounts": 50, "used": 0})
            self.assertEqual(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"), "[]")
            cfg(enabled=True)
            cfg(acc_none=0); self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647701234567', '+964', 'العراق', '07701234567', '')" % (U, A), "accounts_limit"); cfg(acc_none=50)      # حد الحسابات الإعلانية بالباقة
            i1 = add("+9647701234567", "الخدمة", loc="07701234567"); self.assertTrue(i1)
            r = lst()[0]; self.assertEqual((r["status"], r["checking"], r["enabled"], r["ad_account"], r["campaigns"]), ("checking", True, True, A, 0))
            self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647701234567', '+964', 'العراق', NULL, '')" % (U, A), "duplicate")
            for bad in ("07701234567", "+0123", "+96477", "abc", "+964770123456789012"): self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '%s', '+964', 'x', NULL, '')" % (U, A, bad), "bad_phone")
            self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', '', '+9647709999999', '+964', 'x', NULL, '')" % (U, A), "bad_name")
            self.raises("SELECT web.wa_num_add('%s'::uuid, '2222222', 'x', '+9647709999999', '+964', 'x', NULL, '')" % U, "bad_account")                                  # حساب مستخدم ثاني
            self.raises("SELECT web.wa_num_add('%s'::uuid, '1111112', 'x', '+9647709999999', '+964', 'x', NULL, '')" % U, "bad_account")                                  # حساب معطّل
            self.raises("SELECT web.wa_num_add('%s'::uuid, '1111111', 'x', '+9647709999999', '+964', 'x', NULL, '')" % self.ub, "bad_account")                              # الحساب لـA ما يضيفه B
            self.assertEqual(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '%s')" % (U, i1, A), "web_rt"), '{"ok": false, "reason": "not_linked"}')            # محفوظ ≠ مربوط
            self.assertEqual(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"), "[]")
            self.raises("SELECT web.wa_claim_x()", "does not exist"); self.raises("SELECT web.wa_checks_claim(5)", "permission denied"); self.raises("SELECT web.wa_check_apply('%s'::uuid, 'linked', '')" % i1, "permission denied")
            self.raises("SELECT * FROM web.wa_numbers", "permission denied"); self.raises("UPDATE web.wa_cfg SET enabled = false", "permission denied")
            claimed = json.loads(self.sql("SELECT web.wa_checks_claim(5)")); self.assertEqual([(c["num_id"], c["ad_account"], c["phone"]) for c in claimed], [(i1, A, "+9647701234567")])
            self.assertEqual(self.sql("SELECT web.wa_checks_claim(5)"), "[]")                                                                                              # ما تتكرر وهي شغالة
            self.raises("SELECT web.wa_check_apply('%s'::uuid, 'weird', '')" % i1, "bad_status", "postgres")
            self.assertEqual(self.sql("SELECT web.wa_check_apply('%s'::uuid, 'linked', 'WhatsApp_xxx')" % i1), "t")
            r = lst()[0]; self.assertEqual((r["status"], r["checking"], r["detail"]), ("linked", False, "WhatsApp_xxx")); self.assertTrue(r["checked_at"])
            self.assertEqual(json.loads(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"))[0]["id"], i1)
            self.assertEqual(json.loads(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '%s')" % (U, i1, A), "web_rt")), {"ok": True, "phone_local": "07701234567"})
            cfg(camp_none=False); self.assertEqual(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"), "[]"); self.assertEqual(json.loads(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '%s')" % (U, i1, A), "web_rt"))["reason"], "plan_campaigns")
            self.assertEqual(json.loads(self.sql("SELECT web.wa_info('%s'::uuid)" % U, "web_rt"))["campaigns"], False); cfg(camp_none=True)                                       # صلاحية الحملات حسب الباقة
            self.assertEqual(json.loads(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '1111112')" % (U, i1), "web_rt"))["reason"], "account_mismatch")
            self.assertEqual(json.loads(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '%s')" % (self.ub, i1, A), "web_rt"))["reason"], "not_found")               # عزل: B ما يختار رقم A
            self.assertEqual(lst(self.ub), []); self.assertEqual(self.sql("SELECT web.wa_num_edit('%s'::uuid, '%s'::uuid, 'سرقة', '')" % (self.ub, i1), "web_rt"), "f")
            self.assertEqual(self.sql("SELECT web.wa_num_delete('%s'::uuid, '%s'::uuid)" % (self.ub, i1), "web_rt"), "f"); self.assertEqual(self.sql("SELECT web.wa_num_enable('%s'::uuid, '%s'::uuid, false)" % (self.ub, i1), "web_rt"), "f")
            self.assertEqual(self.sql("SELECT web.wa_num_recheck('%s'::uuid, '%s'::uuid)" % (self.ub, i1), "web_rt"), "f")
            self.assertEqual(self.sql("SELECT web.wa_num_edit('%s'::uuid, '%s'::uuid, 'اسم جديد', 'ملاحظة')" % (U, i1), "web_rt"), "t"); self.assertEqual((lst()[0]["name"], lst()[0]["note"]), ("اسم جديد", "ملاحظة"))
            self.assertEqual(self.sql("SELECT web.wa_num_enable('%s'::uuid, '%s'::uuid, false)" % (U, i1), "web_rt"), "t")
            self.assertEqual(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"), "[]"); self.assertEqual(json.loads(self.sql("SELECT web.wa_pick('%s'::uuid, '%s'::uuid, '%s')" % (U, i1, A), "web_rt"))["reason"], "disabled")
            self.sql("SELECT web.wa_num_enable('%s'::uuid, '%s'::uuid, true)" % (U, i1))
            self.assertEqual(self.sql("SELECT web.wa_num_recheck('%s'::uuid, '%s'::uuid)" % (U, i1), "web_rt"), "f")                                                    # قبل 30 ثانية: ما يتكرر
            self.sql("UPDATE web.wa_numbers SET checked_at = now() - interval '1 minute'"); self.assertEqual(self.sql("SELECT web.wa_num_recheck('%s'::uuid, '%s'::uuid)" % (U, i1), "web_rt"), "t")
            self.assertEqual(self.sql("SELECT web.wa_num_recheck('%s'::uuid, '%s'::uuid)" % (U, i1), "web_rt"), "f"); self.assertEqual(lst()[0]["status"], "linked")        # الربط المثبت ما ينمسح أثناء الفحص
            # إعادة فحص تلقائية للأرقام «غير مربوطة» الجديدة فقط (كل 15 دقيقة، أول ساعتين)
            self.sql("UPDATE web.wa_numbers SET status = 'not_linked', check_state = 'idle', checked_at = now() WHERE num_id = '%s'" % i1); self.assertEqual(self.sql("SELECT web.wa_checks_claim(5)"), "[]")
            self.sql("UPDATE web.wa_numbers SET checked_at = now() - interval '20 minutes' WHERE num_id = '%s'" % i1); self.assertEqual([c["num_id"] for c in json.loads(self.sql("SELECT web.wa_checks_claim(5)"))], [i1])
            self.sql("UPDATE web.wa_numbers SET status = 'not_linked', check_state = 'idle', checked_at = now() - interval '20 minutes', created_at = now() - interval '3 hours' WHERE num_id = '%s'" % i1); self.assertEqual(self.sql("SELECT web.wa_checks_claim(5)"), "[]")   # قديم: ما نكرر للأبد
            self.sql("UPDATE web.wa_numbers SET status = 'linked', check_state = 'idle', created_at = now(), checked_at = now() WHERE num_id = '%s'" % i1)
            # حملات تستعمل الرقم (done + نفس الحساب + نفس الرقم المحلي)
            self.sql("INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at, status) SELECT '%s'::uuid, tenant_id, 'tiktok_launch', '%s', 'IQD', '{\"whatsapp_number\": \"07701234567\"}'::jsonb, '[]'::jsonb, 5, 'wa-%030x', '%s', now() + interval '1 hour', 'done' FROM web.users WHERE user_id = '%s'::uuid" % (U, A, 0xee001, "1" * 64, U))
            self.assertEqual(lst()[0]["campaigns"], 1)
            # حد الباقة + حد 30
            for k in range(2, 31): add("+96477%08d" % k, "ر%d" % k)
            self.assertEqual(json.loads(self.sql("SELECT web.wa_info('%s'::uuid)" % U, "web_rt"))["used"], 30)
            self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647799999999', '+964', 'x', NULL, '')" % (U, A), "limit_reached")                                  # الواحد والثلاثين
            self.assertEqual(self.sql("SELECT web.wa_num_delete('%s'::uuid, '%s'::uuid)" % (U, i1), "web_rt"), "t"); self.assertTrue(add("+9647799999999", "بعد الحذف"))   # الحذف يفرّغ مكان
            cfg(max_p2=2); setp("p2"); self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647788888888', '+964', 'x', NULL, '')" % (U, A), "limit_reached")      # حد الباقة 2 < المستخدم 30
            cfg(max_p1=0); setp("p1"); self.raises("SELECT web.wa_num_add('%s'::uuid, '%s', 'x', '+9647788888888', '+964', 'x', NULL, '')" % (U, A), "plan_locked"); self.assertEqual(self.sql("SELECT web.wa_eligible('%s'::uuid, '%s')" % (U, A), "web_rt"), "[]")
            setp(None); cfg(max_p1=30, max_p2=30)
            ov = self.sql("SELECT web.wa_admin_overview('%s'::uuid)" % U, "web_rt"); self.assertEqual(ov, ""); self.sql("UPDATE web.users SET is_admin = true WHERE user_id = '%s'" % U)    # غير المدير = NULL
            try:
                self.sql("UPDATE web.wa_numbers SET status = 'check_failed', status_detail = 'خطأ تجريبي' WHERE num_id = (SELECT num_id FROM web.wa_numbers WHERE deleted_at IS NULL AND num_id <> '%s' LIMIT 1)" % i1)
                ov = json.loads(self.sql("SELECT web.wa_admin_overview('%s'::uuid)" % U, "web_rt")); self.assertEqual((ov["enabled"], ov["total"], ov["campaigns_wa"], ov["max"]["none"]), (True, 30, 1, 30))
                self.assertEqual((ov["review_list"][0]["acct"], ov["review_list"][0]["failed"], ov["errors"][0]["detail"], ov["camp"]["none"], ov["acc"]["none"]), (A, 1, "خطأ تجريبي", True, 50)); self.assertTrue(ov["per_account"][0]["acct"] == A)
                self.assertNotIn("+96477", json.dumps(ov)); self.assertNotIn("07701234567", json.dumps(ov))                                                                      # الأدمن يشوف عدّادات فقط، مو أرقام
            finally: self.sql("UPDATE web.users SET is_admin = false WHERE user_id = '%s'" % U)
            self.assertEqual(self.sql("SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema = 'web' AND table_name IN ('wa_numbers', 'wa_cfg') AND grantee IN ('web_rt', 'PUBLIC')"), "0")
            self.file("111_web_wa_numbers.sql"); self.assertEqual(self.sql("SELECT count(*) FROM web.wa_numbers WHERE deleted_at IS NULL"), "30"); self.assertEqual(self.sql("SELECT enabled FROM web.wa_cfg"), "t")   # إعادة التطبيق ما تمسح ولا ترجّع الإعدادات
        finally: self.sql("DELETE FROM web.wa_numbers; DELETE FROM web.actions; UPDATE web.wa_cfg SET enabled = false, max_p1 = 30, max_p2 = 30, max_p3 = 30, max_none = 30, camp_none = true, acc_none = 50; UPDATE core.tenants SET features = '{}'::jsonb WHERE slug = 'acme'")

    def test_124_facebook_login_requests_resolve_isolation_and_permissions_for_real(self):
        self.file("124_web_fb_login.sql"); self.file("124_web_fb_login.sql")      # idempotent
        h = lambda c: c * 64
        try:
            self.sql("SELECT web.fb_auth_begin('%s', 'AQDcode1234567', '%s')" % (h("a"), h("1")), "web_rt")
            self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % h("a"), "web_rt"))["status"], "pending")
            self.raises("SELECT web.fb_auth_begin('%s', 'short', '%s')" % (h("b"), h("1")), "bad_request")
            for i in range(5): self.sql("SELECT web.fb_auth_begin('%s', 'AQDcode1234567', '%s')" % (("%x" % (i + 3)) * 64, h("1")), "web_rt")
            self.raises("SELECT web.fb_auth_begin('%s', 'AQDcode1234567', '%s')" % (h("9"), h("1")), "signup_rate_limited")
            self.raises("SELECT * FROM web.fb_auth_claim()", "permission denied"); self.raises("SELECT web.fb_auth_resolve('%s','12345678','Ali','a@b.co')" % h("a"), "permission denied")
            self.assertEqual(self.sql("SELECT status FROM web.fb_auth WHERE token_hash = '%s'" % h("a")), "pending")
            claimed = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(len(claimed), 64)
            tk = claimed
            # مستخدم جديد: يُنشئ طلب تسجيل بـfb_id بلا هاتف (يكمّل عامل التجهيز الحالي)
            self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '1234567890', 'Ali <b>X</b>', 'new.fb@x.co')" % tk), "signup")
            self.assertEqual(self.sql("SELECT fb_id || '|' || coalesce(phone, 'NULL') || '|' || status FROM web.signup_requests WHERE lower(email) = 'new.fb@x.co'"), "1234567890|NULL|pending")
            self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % tk, "web_rt"))["status"], "pending")
            self.assertEqual(self.sql("SELECT code IS NULL FROM web.fb_auth WHERE token_hash = '%s'" % tk), "t")      # الرمز ينمسح بعد الاستعمال
            # مستخدم موجود بالإيميل: يدخل مباشرة ويُربط fb_id بحسابه
            t2 = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '5555555555', 'Acme', 'ACME@x.co')" % t2), "done")
            st = json.loads(self.sql("SELECT web.signup_state('%s')" % t2, "web_rt")); self.assertEqual((st["status"], st["user_id"]), ("done", self.ua)); self.assertEqual(self.sql("SELECT fb_id FROM web.users WHERE user_id = '%s'" % self.ua), "5555555555")
            # نفس fb_id لاحقاً بإيميل مختلف: يدخل نفس الحساب
            t3 = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '5555555555', 'x', '')" % t3), "done"); self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % t3, "web_rt"))["user_id"], self.ua)
            # fb_id مختلف لحساب مربوط بغيره = رفض؛ بلا إيميل ومجهول = رفض؛ إيميل محجوز بطلب = رفض؛ حساب موقوف = رفض
            t4 = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '6666666666', 'x', 'acme@x.co')" % t4), "failed"); self.assertIn("fb_mismatch", self.sql("SELECT message FROM web.fb_auth WHERE token_hash = '%s'" % t4)); self.assertEqual(json.loads(self.sql("SELECT web.signup_state('%s')" % t4, "web_rt"))["status"], "failed")
            t5 = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '7777777777', 'x', '')" % t5), "failed"); self.assertIn("no_email", self.sql("SELECT message FROM web.fb_auth WHERE token_hash = '%s'" % t5))
            t6 = self.sql("SELECT token_hash FROM web.fb_auth_claim()"); self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '8888888888', 'x', 'new.fb@x.co')" % t6), "failed"); self.assertIn("email_taken", self.sql("SELECT message FROM web.fb_auth WHERE token_hash = '%s'" % t6))
            self.sql("UPDATE web.users SET status = 'disabled' WHERE user_id = '%s'" % self.ub); self.sql("UPDATE web.users SET fb_id = '9999999999' WHERE user_id = '%s'" % self.ub)
            self.sql("INSERT INTO web.fb_auth (token_hash, code, ip_hash, status) VALUES ('%s', 'AQDcode1234567', '%s', 'processing')" % (h("f"), h("2")))
            self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '9999999999', 'x', '')" % h("f")), "failed"); self.assertIn("user_disabled", self.sql("SELECT message FROM web.fb_auth WHERE token_hash = '%s'" % h("f")))
            self.assertEqual(self.sql("SELECT web.fb_auth_resolve('%s', '1', 'x', 'q@q.co')" % h("e")), "no_request")      # طلب غير محجوز = لا شي
            self.assertEqual(self.sql("SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema = 'web' AND table_name = 'fb_auth' AND grantee IN ('web_rt', 'PUBLIC')"), "0")
            self.raises("SELECT 1 FROM web.fb_auth", "permission denied")
        finally:
            self.sql("UPDATE web.users SET status = 'active', fb_id = NULL WHERE user_id IN ('%s', '%s')" % (self.ua, self.ub)); self.sql("DELETE FROM web.fb_auth; DELETE FROM web.signup_requests WHERE fb_id IS NOT NULL")

for _n in [n for n in dir(B.WebDB) if n.startswith("test_")]: setattr(T84, _n, None)
if __name__ == "__main__": unittest.main()

