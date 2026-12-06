-- 120_web_referrals.sql : نظام الإحالات (v84b). مستقل: جداول growth_ref_*/growth_rewards فقط، بلا triggers ولا تعديل لأي جدول/دالة قائمة (signup_create وPROVISION ما تتغير).
-- الفكرة: لكل مشترك رابط /ref/<code> ← كوكي ← عند نجاح التسجيل تُسجَّل «إحالة» ← عامل web-growth يراقب (بالـpolling) تحوّل المُحال لمشترك مدفوع (free=false وsub_ends_at ساري) ويتأهل بعد فترة انتظار ← مكافأة «مستحقة» ← المالك يوافق بضغطة ← الأيام تُنفَّذ بالعامل (بنفس منطق تجديد الأدمن).
-- لا مكافأة قبل التأهل، ولا صرف قبل موافقتك، ولا إحالة ذاتية/نفس الهاتف/نفس العميل، وكل عملية بـweb.growth_audit. يُطبَّق بعد 119. التراجع: 120_web_referrals_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.growth_ref_codes (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  code text NOT NULL UNIQUE CHECK (code ~ '^[a-z0-9]{8}$'),
  created_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.growth_ref_codes FROM PUBLIC;

CREATE TABLE IF NOT EXISTS web.growth_ref_attr (
  attr_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),                      -- هاش رمز التسجيل (مفتاح الربط بطلب signup)
  referrer_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  referred_user_id uuid UNIQUE REFERENCES web.users(user_id) ON DELETE SET NULL,               -- يُملأ بعد ما ينجهّز حساب المُحال (العامل)
  gv text CHECK (gv IS NULL OR gv ~ '^[0-9a-f]{32}$'),
  ip_hash text NOT NULL CHECK (ip_hash ~ '^[0-9a-f]{64}$'),
  status text NOT NULL DEFAULT 'registered' CHECK (status IN ('registered', 'qualified', 'rejected')),
  reject_reason text CHECK (reject_reason IS NULL OR length(reject_reason) <= 40),
  flags text[] NOT NULL DEFAULT '{}',                                                         -- إشارات تحتاج نظر المالك (مثل same_ip) ولا ترفض تلقائياً (CGNAT بالعراق)
  paid_seen_at timestamptz,
  qualified_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_growth_attr_ref_idx ON web.growth_ref_attr (referrer_id, created_at);
CREATE INDEX IF NOT EXISTS web_growth_attr_ip_idx ON web.growth_ref_attr (ip_hash, created_at);
CREATE INDEX IF NOT EXISTS web_growth_attr_open_idx ON web.growth_ref_attr (created_at) WHERE status = 'registered';
REVOKE ALL ON web.growth_ref_attr FROM PUBLIC;

CREATE TABLE IF NOT EXISTS web.growth_rewards (
  reward_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  attr_id uuid NOT NULL UNIQUE REFERENCES web.growth_ref_attr(attr_id) ON DELETE CASCADE,        -- مكافأة واحدة لكل مُحال
  referrer_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  days int NOT NULL DEFAULT 0 CHECK (days BETWEEN 0 AND 365),
  credit_usd numeric(8,2) NOT NULL DEFAULT 0 CHECK (credit_usd >= 0),
  discount_pct int NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 100),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'granted', 'rejected')),
  decided_by uuid,
  decided_at timestamptz,
  days_applied_at timestamptz,
  manual_done_at timestamptz,
  granted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (days > 0 OR credit_usd > 0 OR discount_pct > 0));
CREATE INDEX IF NOT EXISTS web_growth_rw_status_idx ON web.growth_rewards (status, created_at);
CREATE INDEX IF NOT EXISTS web_growth_rw_ref_idx ON web.growth_rewards (referrer_id);
REVOKE ALL ON web.growth_rewards FROM PUBLIC;

-- رابط المشترك (يُنشأ عند أول طلب): فقط والإحالات مفعّلة والمستخدم فعّال.
CREATE OR REPLACE FUNCTION web.growth_ref_code(p_user uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v text; i int := 0;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.growth_cfg c WHERE c.id AND c.referrals_on) OR NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN NULL; END IF;
  SELECT code INTO v FROM web.growth_ref_codes WHERE user_id = p_user;
  IF v IS NOT NULL THEN RETURN v; END IF;
  LOOP
    i := i + 1; v := substr(md5(random()::text || clock_timestamp()::text || p_user::text), 1, 8);
    BEGIN INSERT INTO web.growth_ref_codes (user_id, code) VALUES (p_user, v); RETURN v;
    EXCEPTION WHEN unique_violation THEN
      SELECT code INTO v FROM web.growth_ref_codes WHERE user_id = p_user; IF v IS NOT NULL THEN RETURN v; END IF;
      IF i >= 6 THEN RAISE EXCEPTION 'code_busy' USING ERRCODE = '53400'; END IF;
    END;
  END LOOP;
END $$;

-- ضغطة على رابط دعوة: صالح؟ (لا نكشف أي شي عن صاحبه) + حدث ref_click.
CREATE OR REPLACE FUNCTION web.growth_ref_click(p_code text, p_gv text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_code IS NULL OR p_code !~ '^[a-z0-9]{8}$' OR NOT EXISTS (SELECT 1 FROM web.growth_cfg c WHERE c.id AND c.referrals_on) THEN RETURN false; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.growth_ref_codes r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active' WHERE r.code = p_code) THEN RETURN false; END IF;
  PERFORM web.growth_event('ref_click', p_gv, NULL); RETURN true;
END $$;

-- بعد نجاح التسجيل: يسجّل الإحالة بصمت (أي رفض/حد ما ينكشف للزائر، ولا يعطّل التسجيل أبداً).
CREATE OR REPLACE FUNCTION web.growth_ref_attach(p_token_hash text, p_code text, p_gv text, p_ip_hash text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.growth_cfg; v_ref uuid; v_st text := 'registered'; v_why text;
BEGIN
  SELECT * INTO c FROM web.growth_cfg WHERE id;
  IF NOT coalesce(c.referrals_on, false) OR p_code IS NULL OR p_code !~ '^[a-z0-9]{8}$' OR p_token_hash !~ '^[0-9a-f]{64}$' OR p_ip_hash !~ '^[0-9a-f]{64}$' THEN RETURN; END IF;
  SELECT r.user_id INTO v_ref FROM web.growth_ref_codes r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active' WHERE r.code = p_code;
  IF v_ref IS NULL THEN RETURN; END IF;
  IF (SELECT count(*) FROM web.growth_ref_attr a WHERE a.ip_hash = p_ip_hash AND a.created_at > now() - interval '24 hours') >= c.ref_per_ip_day THEN v_st := 'rejected'; v_why := 'ip_limit';
  ELSIF (SELECT count(*) FROM web.growth_ref_attr a WHERE a.referrer_id = v_ref AND a.status <> 'rejected') >= c.ref_max_per_user THEN v_st := 'rejected'; v_why := 'user_cap'; END IF;
  INSERT INTO web.growth_ref_attr (token_hash, referrer_id, gv, ip_hash, status, reject_reason) VALUES (p_token_hash, v_ref, nullif(p_gv, ''), p_ip_hash, v_st, v_why) ON CONFLICT (token_hash) DO NOTHING;
END $$;

-- لوحة المشترك: أرقامه هو فقط. المُحال يظهر «مدعو #n» بدون أي هوية.
CREATE OR REPLACE FUNCTION web.growth_ref_dash(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.growth_cfg; v_code text;
BEGIN
  SELECT * INTO c FROM web.growth_cfg WHERE id;
  IF NOT coalesce(c.referrals_on, false) OR NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN NULL; END IF;
  SELECT code INTO v_code FROM web.growth_ref_codes WHERE user_id = p_user;
  RETURN jsonb_build_object('code', v_code,
    'registered', (SELECT count(*) FROM web.growth_ref_attr WHERE referrer_id = p_user AND status <> 'rejected'),
    'qualified', (SELECT count(*) FROM web.growth_ref_attr WHERE referrer_id = p_user AND status = 'qualified'),
    'pending', (SELECT count(*) FROM web.growth_rewards WHERE referrer_id = p_user AND status IN ('pending', 'approved')),
    'granted', (SELECT count(*) FROM web.growth_rewards WHERE referrer_id = p_user AND status = 'granted'),
    'rule', jsonb_build_object('days', c.ref_days, 'credit_usd', c.ref_credit_usd, 'discount_pct', c.ref_discount_pct, 'hold_days', c.ref_hold_days),
    'rewards', coalesce((SELECT jsonb_agg(jsonb_build_object('status', status, 'days', days, 'credit_usd', credit_usd, 'discount_pct', discount_pct, 'at', created_at) ORDER BY created_at DESC) FROM (SELECT * FROM web.growth_rewards WHERE referrer_id = p_user ORDER BY created_at DESC LIMIT 20) x), '[]'::jsonb),
    'history', coalesce((SELECT jsonb_agg(jsonb_build_object('n', n, 'status', status, 'at', created_at) ORDER BY created_at DESC) FROM (SELECT row_number() OVER (ORDER BY created_at) n, status, created_at FROM web.growth_ref_attr WHERE referrer_id = p_user AND status <> 'rejected') y), '[]'::jsonb));
END $$;

-- لوحة المالك: أرقام + طابور المكافآت (مستحقة/موافَق عليها تنتظر تنفيذ يدوي) + أحدث المرفوضات والمصروفة.
CREATE OR REPLACE FUNCTION web.growth_ref_admin(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN jsonb_build_object(
    'attr', coalesce((SELECT jsonb_object_agg(status, n) FROM (SELECT status, count(*) n FROM web.growth_ref_attr WHERE created_at > now() - interval '30 days' GROUP BY status) a), '{}'::jsonb),
    'rewards', coalesce((SELECT jsonb_object_agg(status, n) FROM (SELECT status, count(*) n FROM web.growth_rewards GROUP BY status) b), '{}'::jsonb),
    'queue', coalesce((SELECT jsonb_agg(q ORDER BY (q->>'created_at')) FROM (
        SELECT jsonb_build_object('reward_id', r.reward_id, 'status', r.status, 'days', r.days, 'credit_usd', r.credit_usd, 'discount_pct', r.discount_pct, 'referrer', ur.email, 'referred', rf.email, 'flags', a.flags,
               'paid_seen_at', a.paid_seen_at, 'created_at', r.created_at, 'days_applied', r.days_applied_at IS NOT NULL, 'manual_done', r.manual_done_at IS NOT NULL) q
          FROM web.growth_rewards r JOIN web.growth_ref_attr a ON a.attr_id = r.attr_id JOIN web.users ur ON ur.user_id = r.referrer_id LEFT JOIN web.users rf ON rf.user_id = a.referred_user_id
         WHERE r.status IN ('pending', 'approved') ORDER BY r.created_at LIMIT 50) z), '[]'::jsonb),
    'recent', coalesce((SELECT jsonb_agg(jsonb_build_object('status', status, 'at', coalesce(granted_at, decided_at, created_at)) ORDER BY coalesce(granted_at, decided_at, created_at) DESC) FROM (SELECT * FROM web.growth_rewards WHERE status IN ('granted', 'rejected') ORDER BY coalesce(granted_at, decided_at, created_at) DESC LIMIT 10) w), '[]'::jsonb),
    'rejected', coalesce((SELECT jsonb_object_agg(reject_reason, n) FROM (SELECT reject_reason, count(*) n FROM web.growth_ref_attr WHERE status = 'rejected' AND created_at > now() - interval '30 days' GROUP BY reject_reason) r2), '{}'::jsonb));
END $$;

-- قرار المالك على مكافأة: approve (مستحقة ← موافَق؛ الأيام يطبّقها العامل) | reject | done (تم تنفيذ الرصيد/الخصم يدوياً).
CREATE OR REPLACE FUNCTION web.growth_ref_decide(p_admin uuid, p_reward uuid, p_action text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE r web.growth_rewards; n int;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  SELECT * INTO r FROM web.growth_rewards WHERE reward_id = p_reward FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  IF p_action = 'approve' THEN
    IF r.status <> 'pending' THEN RAISE EXCEPTION 'bad_state' USING ERRCODE = '22023'; END IF;
    UPDATE web.growth_rewards SET status = 'approved', decided_by = p_admin, decided_at = now() WHERE reward_id = p_reward;
  ELSIF p_action = 'reject' THEN
    IF r.status NOT IN ('pending', 'approved') OR r.days_applied_at IS NOT NULL THEN RAISE EXCEPTION 'bad_state' USING ERRCODE = '22023'; END IF;
    UPDATE web.growth_rewards SET status = 'rejected', decided_by = p_admin, decided_at = now() WHERE reward_id = p_reward;
  ELSIF p_action = 'done' THEN
    IF r.status <> 'approved' OR (r.credit_usd = 0 AND r.discount_pct = 0) OR r.manual_done_at IS NOT NULL THEN RAISE EXCEPTION 'bad_state' USING ERRCODE = '22023'; END IF;
    UPDATE web.growth_rewards SET manual_done_at = now() WHERE reward_id = p_reward;
  ELSE RAISE EXCEPTION 'bad_action' USING ERRCODE = '22023'; END IF;
  INSERT INTO web.growth_audit (actor, action, detail) VALUES (p_admin::text, 'reward_' || p_action, jsonb_build_object('reward', p_reward, 'days', r.days, 'credit_usd', r.credit_usd, 'discount_pct', r.discount_pct));
  RETURN (SELECT status FROM web.growth_rewards WHERE reward_id = p_reward);
END $$;

DO $$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.growth_ref_code(uuid)', 'web.growth_ref_click(text,text)', 'web.growth_ref_attach(text,text,text,text)', 'web.growth_ref_dash(uuid)', 'web.growth_ref_admin(uuid)', 'web.growth_ref_decide(uuid,uuid,text)'] LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP; END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.growth_ref_code(uuid) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_ref_click(text,text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_ref_attach(text,text,text,text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_ref_dash(uuid) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_ref_admin(uuid) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_ref_decide(uuid,uuid,text) TO web_rt;
