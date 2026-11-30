-- 84_web_actions.sql : رفع حملات تيك توك من بوابة الويب. الموقع (المكشوف) يكتب «مسودة» فقط (معاملات مفحوصة + بطاقة مراجعة)، والمستخدم يؤكد بزر،
-- وعامل على المضيف (ops/web-actions.py) ينفّذها عبر Broker بنفس عملية تيك توك المستعملة ببوتات تليجرام. الموقع ما يمسك مفاتيح Broker.
-- الأمان: ميزة web_launch لكل عميل (features)، الحساب لازم من حسابات العميل نفسه (مفعّل وبنفس العملة)، سقف 300$ للرفعة و500$ لكل 24 ساعة للعميل،
-- رفعة وحدة بنفس الوقت، 10 مسودات بالساعة، المسودة تنتهي بعد 15 دقيقة، التأكيد برمز لمرة وحدة (هاشه فقط). التراجع: 84_web_actions_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.actions (
  action_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('tiktok_launch')),
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  currency text NOT NULL CHECK (currency IN ('USD','IQD')),
  params jsonb NOT NULL,
  card jsonb NOT NULL,
  usd_total numeric(10,2) NOT NULL CHECK (usd_total >= 1 AND usd_total <= 300),
  idem text NOT NULL CHECK (idem ~ '^wa-[0-9a-f]{30}$'),
  confirm_hash text NOT NULL CHECK (confirm_hash ~ '^[0-9a-f]{64}$'),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','confirmed','processing','done','failed','expired')),
  message text,
  result jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL);
-- فيسبوك (v18+): نوع إجراء جديد وحساب act_… (تعديل القيود بشكل idempotent لجدول موجود)
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_kind_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_kind_check CHECK (kind IN ('tiktok_launch','meta_launch','snap_launch','campaign_status'));
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_usd_total_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_usd_total_check CHECK (usd_total <= 300 AND (usd_total >= 1 OR (kind = 'campaign_status' AND usd_total = 0)));   -- v38: أمر إيقاف/تشغيل حملة (بدون مبلغ)
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_ad_account_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_ad_account_check CHECK (ad_account ~ '^([0-9]{5,25}|act_[0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$');   -- + سناب (UUID، v35)
ALTER TABLE web.users ADD COLUMN IF NOT EXISTS is_admin boolean NOT NULL DEFAULT false;      -- v38: صفحة /admin للمالك (ops/web-portal.py make-admin)
CREATE UNIQUE INDEX IF NOT EXISTS web_actions_idem_uq ON web.actions (idem);
CREATE INDEX IF NOT EXISTS web_actions_user_idx ON web.actions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS web_actions_status_idx ON web.actions (status, created_at) WHERE status IN ('confirmed','processing');
REVOKE ALL ON web.actions FROM PUBLIC;

-- داخلي (غير ممنوح للموقع): ctx من نوع system لعميل المستخدم الفعّال
CREATE OR REPLACE FUNCTION web.user_ctx(p_user uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RETURN NULL; END IF;
  RETURN private.sign_ctx(jsonb_build_object('t', v_tid, 'r', 'system', 'e', extract(epoch FROM now())::bigint + 300, 'k', 'system'));
END $$;

-- هل الرفع من الموقع مفعّل لعميل هذا المستخدم؟ مفعّل تلقائياً لكل عميل READY (بدون موافقة إدارة)؛ يُطفّأ فقط بـ features.web_launch=false (enable-web-launch --off، وتجارب الموقع تبدأ false)
CREATE OR REPLACE FUNCTION web.launch_enabled(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_facts jsonb;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN false; END IF;
  v_facts := api.readiness_facts(v_ctx);
  RETURN coalesce(v_facts->>'status', '') = 'READY' AND coalesce(v_facts->'features'->>'web_launch', '') <> 'false';      -- v38: حتى التجربة ترفع (بسقوف أقل: web.is_trial)
END $$;

-- حساب تجربة مجانية؟ (features.trial=true) ← سقوف الرفع أقل (50$ للرفعة، 100$ باليوم)
CREATE OR REPLACE FUNCTION web.is_trial(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN false; END IF;
  RETURN coalesce(api.readiness_facts(v_ctx)->'features'->>'trial', '') = 'true';
END $$;

-- حالة الرفع لصفحات الموقع: ok (جاهز) | preparing (الحساب READY بعد؛ يتجهّز تلقائياً) | off (مطفّى صراحةً web_launch=false)
CREATE OR REPLACE FUNCTION web.launch_state(p_user uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_facts jsonb;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN 'off'; END IF;
  v_facts := api.readiness_facts(v_ctx);
  IF coalesce(v_facts->'features'->>'web_launch', '') = 'false' THEN RETURN 'off'; END IF;
  IF coalesce(v_facts->>'status', '') = 'READY' THEN RETURN 'ok'; END IF;
  RETURN 'preparing';
END $$;

CREATE OR REPLACE FUNCTION web.action_create(p_user uuid, p_account text, p_kind text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_ctx text; v_id uuid;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  v_ctx := web.user_ctx(p_user);
  IF p_usd > 50 AND web.is_trial(p_user) THEN RAISE EXCEPTION 'trial_cap' USING ERRCODE = '54000'; END IF;
  IF p_kind NOT IN ('tiktok_launch','meta_launch','snap_launch') THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(v_ctx) a WHERE a.platform::text = CASE p_kind WHEN 'meta_launch' THEN 'meta' WHEN 'snap_launch' THEN 'snapchat' ELSE 'tiktok' END AND a.external_id = p_account AND a.enabled AND upper(a.currency) = upper(p_cur)) THEN
    RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE user_id = p_user AND kind <> 'campaign_status' AND created_at > now() - interval '1 hour') >= 10 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF EXISTS (SELECT 1 FROM web.actions WHERE tenant_id = v_tid AND kind <> 'campaign_status' AND status IN ('confirmed','processing') AND updated_at > now() - interval '20 minutes') THEN RAISE EXCEPTION 'action_in_progress' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at)
  VALUES (p_user, v_tid, p_kind, p_account, upper(p_cur), p_params, p_card, p_usd, p_idem, p_confirm_hash, now() + interval '15 minutes') RETURNING action_id INTO v_id;
  RETURN jsonb_build_object('action_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.action_confirm(p_user uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_usd numeric; v_sum numeric; v_cap numeric := 500; v_kind text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  SELECT a.usd_total, a.kind INTO v_usd, v_kind FROM web.actions a WHERE a.action_id = p_action AND a.user_id = p_user AND a.status = 'draft' AND a.expires_at > now() AND a.confirm_hash = p_confirm_hash;
  IF v_usd IS NULL THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  SELECT coalesce(sum(a.usd_total), 0) INTO v_sum FROM web.actions a WHERE a.tenant_id = v_tid AND a.status IN ('confirmed','processing','done') AND a.updated_at > now() - interval '24 hours';
  IF web.is_trial(p_user) THEN v_cap := 100; END IF;
  IF v_sum + v_usd > v_cap THEN RAISE EXCEPTION 'daily_cap' USING ERRCODE = '54000'; END IF;
  IF v_kind <> 'campaign_status' AND EXISTS (SELECT 1 FROM web.actions WHERE tenant_id = v_tid AND kind <> 'campaign_status' AND action_id <> p_action AND status IN ('confirmed','processing') AND updated_at > now() - interval '20 minutes') THEN RAISE EXCEPTION 'action_in_progress' USING ERRCODE = '55000'; END IF;
  UPDATE web.actions SET status = 'confirmed', updated_at = now() WHERE action_id = p_action AND user_id = p_user AND status = 'draft' AND expires_at > now() AND confirm_hash = p_confirm_hash;
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  RETURN jsonb_build_object('action_id', p_action, 'status', 'confirmed');
END $$;

CREATE OR REPLACE FUNCTION web.action_get(p_user uuid, p_action uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'ad_account', a.ad_account, 'currency', a.currency, 'status', a.status, 'message', a.message, 'result', a.result, 'card', a.card,
                            'usd_total', a.usd_total, 'created_at', a.created_at, 'expires_at', a.expires_at)
  FROM web.actions a JOIN web.users u ON u.user_id = a.user_id AND u.status = 'active' WHERE a.action_id = p_action AND a.user_id = p_user $$;

CREATE OR REPLACE FUNCTION web.actions_recent(p_user uuid, p_account text, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'status', a.status, 'message', a.message, 'usd_total', a.usd_total, 'created_at', a.created_at, 'name', coalesce(a.params->>'campaign_name', a.params->>'name')) AS x
    FROM web.actions a JOIN web.users u ON u.user_id = a.user_id AND u.status = 'active'
    WHERE a.user_id = p_user AND a.kind <> 'campaign_status' AND (p_account IS NULL OR a.ad_account = p_account) AND a.status <> 'draft' ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 30)) s $$;

-- v38: إيقاف/تشغيل حملة رفعها هذا المستخدم من الموقع. المصدر = رفعة منتهية (done) للمستخدم نفسه؛ المنصة/الحساب/رقم الحملة تُؤخذ منها (مو من النموذج).
-- الإيقاف (PAUSED) ينفَّذ فوراً بدون مراجعة (يقلّل الصرف)؛ التشغيل (ACTIVE) مسودة تحتاج تأكيد بزر ورمز مثل الرفع، ويتطلب أن الرفع من الموقع مفعّل.
CREATE OR REPLACE FUNCTION web.campaign_status_create(p_user uuid, p_src uuid, p_status text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_src web.actions%ROWTYPE; v_plat text; v_cid text; v_id uuid;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_status NOT IN ('PAUSED','ACTIVE') THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF p_status = 'ACTIVE' AND NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  SELECT * INTO v_src FROM web.actions a WHERE a.action_id = p_src AND a.user_id = p_user AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'done';
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  v_cid := v_src.result->>'campaign_id';
  IF v_cid IS NULL OR v_cid !~ '^([0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$' THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  v_plat := CASE v_src.kind WHEN 'meta_launch' THEN 'meta' WHEN 'snap_launch' THEN 'snapchat' ELSE 'tiktok' END;
  IF (SELECT count(*) FROM web.actions WHERE user_id = p_user AND kind = 'campaign_status' AND created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at)
  VALUES (p_user, v_tid, 'campaign_status', v_src.ad_account, v_src.currency,
          jsonb_build_object('platform', v_plat, 'campaign_id', v_cid, 'status', p_status, 'name', left(coalesce(v_src.params->>'campaign_name', v_src.params->>'name', ''), 80), 'src', p_src, 'objective', coalesce(v_src.params->>'objective_key', v_src.params->>'objective', '')),
          '[]'::jsonb, 0, p_idem, p_confirm_hash, CASE WHEN p_status = 'PAUSED' THEN 'confirmed' ELSE 'draft' END, now() + interval '15 minutes') RETURNING action_id INTO v_id;
  RETURN jsonb_build_object('action_id', v_id, 'status', CASE WHEN p_status = 'PAUSED' THEN 'confirmed' ELSE 'draft' END, 'platform', v_plat, 'name', left(coalesce(v_src.params->>'campaign_name', v_src.params->>'name', ''), 80));
END $$;

-- حملاتي: كل حملات المستخدم المرفوعة من الموقع (آخر 90 يوم) + آخر أمر إيقاف/تشغيل + حالة الحارس (فيسبوك/سناب) إن وُجدت. plpgsql: جدول الحارس يتبع هجرة 100.
CREATE OR REPLACE FUNCTION web.my_campaigns(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_out jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN '[]'::jsonb; END IF;
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) INTO v_out FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'platform', CASE a.kind WHEN 'meta_launch' THEN 'meta' WHEN 'snap_launch' THEN 'snapchat' ELSE 'tiktok' END, 'ad_account', a.ad_account, 'currency', a.currency,
             'name', coalesce(a.params->>'campaign_name', a.params->>'name', ''), 'campaign_id', a.result->>'campaign_id', 'usd_total', a.usd_total, 'created_at', a.created_at,
             'last_cmd', (SELECT jsonb_build_object('status', s.params->>'status', 'state', s.status, 'at', s.updated_at, 'message', s.message) FROM web.actions s WHERE s.user_id = p_user AND s.kind = 'campaign_status' AND s.params->>'campaign_id' = a.result->>'campaign_id' AND s.status IN ('confirmed','processing','done','failed') ORDER BY s.created_at DESC LIMIT 1),
             'guard', (SELECT jsonb_build_object('stopped', g.stopped, 'reason', g.stop_reason, 'spend_usd', g.last_spend_usd, 'results', g.last_results, 'checked_at', g.checked_at) FROM web.camp_guard g WHERE g.tenant_id = a.tenant_id AND g.campaign_id = a.result->>'campaign_id' LIMIT 1)) AS x
    FROM web.actions a WHERE a.user_id = p_user AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'done' AND a.result->>'campaign_id' IS NOT NULL AND a.created_at > now() - interval '90 days'
    ORDER BY a.created_at DESC LIMIT 60) s;
  RETURN v_out;
EXCEPTION WHEN undefined_table THEN
  RETURN '[]'::jsonb;
END $$;

-- v38: نظرة المالك: كل المستخدمين + أرقامهم + نشاطهم. فقط لمستخدم is_admin=true (غيره يرجع NULL). الأعمدة المتأخرة (phone/trial_ends_at من 86/87) تُقرأ ديناميكياً حتى لا تفشل ترتيب الهجرات.
CREATE OR REPLACE FUNCTION web.admin_overview(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_out jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  EXECUTE $q$
    SELECT jsonb_build_object(
      'users', coalesce((SELECT jsonb_agg(x ORDER BY x->>'created_at' DESC) FROM (
          SELECT jsonb_build_object('email', u.email, 'name', u.tenant_name, 'phone', u.phone, 'slug', u.tenant_slug, 'status', u.status, 'trial_ends_at', u.trial_ends_at, 'created_at', u.created_at, 'last_login_at', u.last_login_at,
                 'launches', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'done'),
                 'failed', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'failed'),
                 'last_launch_at', (SELECT max(a.created_at) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'done'),
                 'guard_stops', (SELECT count(*) FROM web.camp_guard g WHERE g.tenant_id = u.tenant_id AND g.stopped AND coalesce(g.stop_reason, '') <> 'أوقفتها أنت')) AS x
          FROM web.users u ORDER BY u.created_at DESC LIMIT 200) s), '[]'::jsonb),
      'fb_waiting', coalesce((SELECT jsonb_agg(x ORDER BY x->>'created_at') FROM (
          SELECT jsonb_build_object('name', u.tenant_name, 'email', u.email, 'phone', u.phone, 'account', s.account_id, 'created_at', s.created_at) AS x
          FROM web.fb_shares s JOIN web.users u ON u.user_id = s.user_id WHERE s.status IN ('awaiting','checking') AND s.result @> '{"invite": true}'::jsonb AND s.created_at > now() - interval '2 days' ORDER BY s.created_at LIMIT 50) w), '[]'::jsonb),
      'totals', jsonb_build_object('users', (SELECT count(*) FROM web.users), 'active', (SELECT count(*) FROM web.users WHERE status = 'active'),
                 'launches_7d', (SELECT count(*) FROM web.actions WHERE kind IN ('tiktok_launch','meta_launch','snap_launch') AND status = 'done' AND created_at > now() - interval '7 days'),
                 'failed_7d', (SELECT count(*) FROM web.actions WHERE kind IN ('tiktok_launch','meta_launch','snap_launch') AND status = 'failed' AND created_at > now() - interval '7 days'),
                 'signups_7d', (SELECT count(*) FROM web.users WHERE created_at > now() - interval '7 days')))
  $q$ INTO v_out;
  RETURN v_out;
EXCEPTION WHEN undefined_table OR undefined_column THEN
  RETURN jsonb_build_object('users', '[]'::jsonb, 'totals', '{}'::jsonb, 'note', 'schema_incomplete');
END $$;

-- خيارات الاستهداف لعميل المستخدم: الدول المسموحة (api.tenant_countries، الافتراضي IQ) والجماهير المحفوظة (smart_audience.saved_list). أي فشل = الافتراضي.
CREATE OR REPLACE FUNCTION web.targeting_options(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_c jsonb := '["IQ"]'::jsonb; v_a jsonb := '[]'::jsonb;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN NULL; END IF;
  BEGIN
    EXECUTE 'SELECT coalesce(jsonb_agg(c), ''["IQ"]''::jsonb) FROM unnest(api.tenant_countries($1)) c WHERE c ~ ''^[A-Z]{2}$''' INTO v_c USING v_ctx;
  EXCEPTION WHEN OTHERS THEN v_c := '["IQ"]'::jsonb; END;
  BEGIN
    EXECUTE 'SELECT coalesce(jsonb_agg(jsonb_build_object(''id'', v.id, ''name'', v.name, ''interests'', v.interests)), ''[]''::jsonb) FROM smart_audience.saved_list($1) v' INTO v_a USING v_ctx;
  EXCEPTION WHEN OTHERS THEN v_a := '[]'::jsonb; END;
  RETURN jsonb_build_object('countries', v_c, 'audiences', v_a, 'trial', web.is_trial(p_user));
END $$;

ALTER FUNCTION web.user_ctx(uuid) OWNER TO app_owner;
ALTER FUNCTION web.launch_enabled(uuid) OWNER TO app_owner;
ALTER FUNCTION web.is_trial(uuid) OWNER TO app_owner;
ALTER FUNCTION web.launch_state(uuid) OWNER TO app_owner;
ALTER FUNCTION web.targeting_options(uuid) OWNER TO app_owner;
ALTER FUNCTION web.campaign_status_create(uuid, uuid, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.my_campaigns(uuid) OWNER TO app_owner;
ALTER FUNCTION web.admin_overview(uuid) OWNER TO app_owner;
ALTER FUNCTION web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.action_confirm(uuid, uuid, text) OWNER TO app_owner;
ALTER FUNCTION web.action_get(uuid, uuid) OWNER TO app_owner;
ALTER FUNCTION web.actions_recent(uuid, text, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.user_ctx(uuid), web.is_trial(uuid), web.launch_state(uuid), web.launch_enabled(uuid), web.targeting_options(uuid), web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.action_confirm(uuid, uuid, text), web.action_get(uuid, uuid), web.actions_recent(uuid, text, int), web.campaign_status_create(uuid, uuid, text, text, text), web.my_campaigns(uuid), web.admin_overview(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.launch_state(uuid), web.launch_enabled(uuid), web.targeting_options(uuid), web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.action_confirm(uuid, uuid, text), web.action_get(uuid, uuid), web.actions_recent(uuid, text, int), web.campaign_status_create(uuid, uuid, text, text, text), web.my_campaigns(uuid), web.admin_overview(uuid) TO web_rt;
-- web.user_ctx داخلي فقط (ما يُمنح لـweb_rt). العامل (ops/web-actions.py) يشتغل بصلاحية postgres عبر docker exec مثل عامل الربط.
