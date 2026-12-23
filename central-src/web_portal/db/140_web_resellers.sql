-- 140_web_resellers.sql : (v147) «الوكيل» (بغداد/دبي/…): طبقة فوق المعلن. الوكيل يدخل برابط + كلمة سر، يشوف معلنيه فقط، ويضيف معلنين
-- على حسابات إعلانية خصّصها له المالك فقط (web.reseller_accounts). المعلن نفسه = صف web.delegates عادي (reseller_id يشير للوكيل).
-- العزل بالقاعدة: كل دالة rs_* تأخذ reseller_id من جلسة الوكيل (لا من النموذج)، وتفلتر delegates.reseller_id = وكيله، وترفض أي حساب خارج قائمته.
-- الاسم الداخلي resellers (لا يتعارض مع مسار /agents القديم = المعلنين). المعلنون القدامى (reseller_id NULL) ما يتأثرون. idempotent. التراجع: 140_web_resellers_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.resellers (
  reseller_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  city text NOT NULL DEFAULT '' CHECK (char_length(city) <= 40),
  token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  pwd text CHECK (pwd IS NULL OR pwd ~ '^scrypt[$][0-9]{1,2}[$][0-9]{1,2}[$][0-9]{1,2}[$][A-Za-z0-9+/=_-]{8,64}[$][A-Za-z0-9+/=_-]{32,128}$'),
  failed int NOT NULL DEFAULT 0,
  locked_until timestamptz,
  revoked_at timestamptz,
  last_seen_at timestamptz,
  uses int NOT NULL DEFAULT 0,
  max_advertisers int NOT NULL DEFAULT 100 CHECK (max_advertisers BETWEEN 1 AND 500),
  max_allow_usd numeric(10,2) NOT NULL DEFAULT 200 CHECK (max_allow_usd >= 0 AND max_allow_usd <= 100000),
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_resellers_owner_idx ON web.resellers (owner_user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS web.reseller_accounts (
  reseller_id uuid NOT NULL REFERENCES web.resellers(reseller_id) ON DELETE CASCADE,
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  PRIMARY KEY (reseller_id, ad_account));
CREATE TABLE IF NOT EXISTS web.reseller_sessions (
  session_hash text PRIMARY KEY CHECK (session_hash ~ '^[0-9a-f]{64}$'),
  reseller_id uuid NOT NULL REFERENCES web.resellers(reseller_id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL);
CREATE INDEX IF NOT EXISTS web_reseller_sessions_idx ON web.reseller_sessions (reseller_id);
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS reseller_id uuid REFERENCES web.resellers(reseller_id) ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS web_delegates_reseller_idx ON web.delegates (reseller_id, created_at DESC) WHERE reseller_id IS NOT NULL;
REVOKE ALL ON web.resellers, web.reseller_accounts, web.reseller_sessions FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.rs_active(p_rs uuid) RETURNS boolean
LANGUAGE sql SECURITY DEFINER STABLE SET search_path = pg_catalog, web AS $$
  SELECT EXISTS (SELECT 1 FROM web.resellers r JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active' WHERE r.reseller_id = p_rs AND r.revoked_at IS NULL) $$;

-- مجاميع الوكيل (من أرقام الحارس المخزّنة؛ الصرف بالدولار فقط حتى ما نجمع عملات مختلفة)
CREATE OR REPLACE FUNCTION web.rs_totals(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER STABLE SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('n', count(*), 'active', count(*) FILTER (WHERE d.expires_at IS NULL OR d.expires_at > now()),
         'spend_today', coalesce(sum((d.stat->>'spend_today')::numeric) FILTER (WHERE coalesce(d.stat->>'currency', 'USD') = 'USD'), 0),
         'spend_total', coalesce(sum((d.stat->>'spend_total')::numeric) FILTER (WHERE coalesce(d.stat->>'currency', 'USD') = 'USD'), 0),
         'campaigns', coalesce(sum((d.stat->>'campaigns')::numeric), 0), 'live', coalesce(sum((d.stat->>'active')::numeric), 0),
         'results', coalesce(sum((d.stat->>'results')::numeric), 0), 'spent_out', count(*) FILTER (WHERE d.spend_out_at IS NOT NULL))
  FROM web.delegates d WHERE d.reseller_id = p_rs AND d.revoked_at IS NULL $$;

-- ===== جهة المالك =====
CREATE OR REPLACE FUNCTION web.rs_create(p_user uuid, p_name text, p_city text, p_hash text, p_accounts text[], p_max int, p_max_allow numeric) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_name text := btrim(coalesce(p_name, '')); v_city text := btrim(coalesce(p_city, '')); v_id uuid; a text;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_name) NOT BETWEEN 1 AND 60 OR char_length(v_city) > 40 OR p_hash !~ '^[0-9a-f]{64}$' OR p_max IS NULL OR p_max NOT BETWEEN 1 AND 500 OR p_max_allow IS NULL OR p_max_allow < 0 OR p_max_allow > 100000 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.resellers WHERE owner_user_id = p_user AND revoked_at IS NULL) >= 20 THEN RAISE EXCEPTION 'rs_limit' USING ERRCODE = '54000'; END IF;
  FOREACH a IN ARRAY coalesce(p_accounts, ARRAY[]::text[]) LOOP
    IF a !~ '^[0-9]{5,25}$' OR NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) x WHERE x.platform::text = 'tiktok' AND x.external_id = a AND x.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  END LOOP;
  INSERT INTO web.resellers (owner_user_id, name, city, token_hash, max_advertisers, max_allow_usd) VALUES (p_user, v_name, v_city, p_hash, p_max, p_max_allow) RETURNING reseller_id INTO v_id;
  INSERT INTO web.reseller_accounts (reseller_id, ad_account) SELECT v_id, x FROM (SELECT DISTINCT unnest(coalesce(p_accounts, ARRAY[]::text[])) AS x) s;
  RETURN jsonb_build_object('reseller_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.rs_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at'), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('reseller_id', r.reseller_id, 'name', r.name, 'city', r.city, 'max_advertisers', r.max_advertisers, 'max_allow_usd', r.max_allow_usd,
           'accounts', (SELECT coalesce(jsonb_agg(a.ad_account ORDER BY a.ad_account), '[]'::jsonb) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id),
           'has_pwd', r.pwd IS NOT NULL, 'revoked', r.revoked_at IS NOT NULL, 'last_seen_at', r.last_seen_at, 'uses', r.uses, 'created_at', r.created_at, 'totals', web.rs_totals(r.reseller_id)) AS x
    FROM web.resellers r JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active' WHERE r.owner_user_id = p_user ORDER BY r.created_at LIMIT 50) s $$;

-- تعديل: الاسم/المدينة/الحدود + استبدال قائمة الحسابات (كلها لازم من حسابات المالك)
CREATE OR REPLACE FUNCTION web.rs_update(p_user uuid, p_id uuid, p_name text, p_city text, p_accounts text[], p_max int, p_max_allow numeric) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_name text := btrim(coalesce(p_name, '')); v_city text := btrim(coalesce(p_city, '')); a text;
BEGIN
  IF char_length(v_name) NOT BETWEEN 1 AND 60 OR char_length(v_city) > 40 OR p_max IS NULL OR p_max NOT BETWEEN 1 AND 500 OR p_max_allow IS NULL OR p_max_allow < 0 OR p_max_allow > 100000 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  FOREACH a IN ARRAY coalesce(p_accounts, ARRAY[]::text[]) LOOP
    IF a !~ '^[0-9]{5,25}$' OR NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) x WHERE x.platform::text = 'tiktok' AND x.external_id = a AND x.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  END LOOP;
  UPDATE web.resellers r SET name = v_name, city = v_city, max_advertisers = p_max, max_allow_usd = p_max_allow
   WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.reseller_accounts WHERE reseller_id = p_id AND NOT (ad_account = ANY (coalesce(p_accounts, ARRAY[]::text[])));
  INSERT INTO web.reseller_accounts (reseller_id, ad_account) SELECT p_id, x FROM (SELECT DISTINCT unnest(coalesce(p_accounts, ARRAY[]::text[])) AS x) s ON CONFLICT DO NOTHING;
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_revoke(p_user uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.resellers r SET revoked_at = now() WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.reseller_sessions WHERE reseller_id = p_id; RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_rotate(p_user uuid, p_id uuid, p_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.resellers r SET token_hash = p_hash, failed = 0, locked_until = NULL WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.reseller_sessions WHERE reseller_id = p_id; RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_pwd_clear(p_user uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.resellers r SET pwd = NULL, failed = 0, locked_until = NULL WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.reseller_sessions WHERE reseller_id = p_id; RETURN true;
END $$;

-- ===== دخول الوكيل (قبل الجلسة) =====
CREATE OR REPLACE FUNCTION web.rs_lookup(p_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('reseller_id', r.reseller_id, 'name', r.name, 'pwd', r.pwd, 'has_pwd', r.pwd IS NOT NULL,
         'state', CASE WHEN r.revoked_at IS NOT NULL OR NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = r.owner_user_id AND u.status = 'active') THEN 'revoked'
                       WHEN r.locked_until IS NOT NULL AND r.locked_until > now() THEN 'locked' ELSE 'ok' END)
  FROM web.resellers r WHERE r.token_hash = p_hash $$;

CREATE OR REPLACE FUNCTION web.rs_login_fail(p_id uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.resellers SET failed = failed + 1, locked_until = CASE WHEN failed + 1 >= 5 THEN now() + interval '15 minutes' ELSE locked_until END WHERE reseller_id = p_id $$;

CREATE OR REPLACE FUNCTION web.rs_session_create(p_id uuid, p_session_hash text, p_ttl_h int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_session_hash !~ '^[0-9a-f]{64}$' OR p_ttl_h IS NULL OR p_ttl_h NOT BETWEEN 1 AND 720 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT web.rs_active(p_id) THEN RETURN false; END IF;
  INSERT INTO web.reseller_sessions (session_hash, reseller_id, expires_at) VALUES (p_session_hash, p_id, now() + make_interval(hours => p_ttl_h));
  DELETE FROM web.reseller_sessions WHERE reseller_id = p_id AND expires_at < now();
  UPDATE web.resellers SET failed = 0, locked_until = NULL, last_seen_at = now(), uses = uses + 1 WHERE reseller_id = p_id;
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_session_get(p_session_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('reseller_id', r.reseller_id, 'owner_user_id', r.owner_user_id, 'name', r.name, 'city', r.city, 'has_pwd', r.pwd IS NOT NULL,
         'max_advertisers', r.max_advertisers, 'max_allow_usd', r.max_allow_usd, 'totals', web.rs_totals(r.reseller_id),
         'accounts', (SELECT coalesce(jsonb_agg(a.ad_account ORDER BY a.ad_account), '[]'::jsonb) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id))
  FROM web.reseller_sessions s JOIN web.resellers r ON r.reseller_id = s.reseller_id JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active'
  WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND r.revoked_at IS NULL $$;

CREATE OR REPLACE FUNCTION web.rs_session_delete(p_session_hash text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ DELETE FROM web.reseller_sessions WHERE session_hash = p_session_hash $$;

CREATE OR REPLACE FUNCTION web.rs_set_pwd(p_session_hash text, p_pwd text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_id uuid;
BEGIN
  SELECT r.reseller_id INTO v_id FROM web.reseller_sessions s JOIN web.resellers r ON r.reseller_id = s.reseller_id WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND r.revoked_at IS NULL;
  IF v_id IS NULL THEN RETURN false; END IF;
  UPDATE web.resellers SET pwd = p_pwd, failed = 0, locked_until = NULL WHERE reseller_id = v_id;
  DELETE FROM web.reseller_sessions WHERE reseller_id = v_id AND session_hash <> p_session_hash; RETURN true;
END $$;

-- ===== معلنو الوكيل (reseller_id من جلسته، كل دالة تفلتر عليه) =====
CREATE OR REPLACE FUNCTION web.rs_dg_list(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN NOT web.rs_active(p_rs) THEN NULL ELSE (SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL) AS x
    FROM web.delegates d WHERE d.reseller_id = p_rs AND d.revoked_at IS NULL ORDER BY d.created_at DESC LIMIT 500) s) END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_create(p_rs uuid, p_label text, p_account text, p_role text, p_allow numeric, p_hash text, p_daily int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_tid uuid; v_label text := btrim(coalesce(p_label, '')); v_id uuid; v_allow numeric := coalesce(p_allow, 0); c web.billing_cfg; v_fee boolean; v_exp timestamptz;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_label) NOT BETWEEN 1 AND 60 OR p_role NOT IN ('viewer','admin') OR p_account !~ '^[0-9]{5,25}$' OR p_hash !~ '^[0-9a-f]{64}$' OR v_allow < 0 OR v_allow > r.max_allow_usd OR p_daily IS NULL OR p_daily NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF p_role = 'viewer' THEN v_allow := 0; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts a WHERE a.reseller_id = p_rs AND a.ad_account = p_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = r.owner_user_id AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(r.owner_user_id)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_account AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.delegates WHERE reseller_id = p_rs AND revoked_at IS NULL) >= r.max_advertisers THEN RAISE EXCEPTION 'rs_limit' USING ERRCODE = '54000'; END IF;
  SELECT * INTO c FROM web.billing_cfg; v_fee := c.fee_on AND c.fee_usd > 0;
  IF v_fee THEN
    IF NOT web.wallet_charge(r.owner_user_id, c.fee_usd, 'معلن (وكيل ' || left(r.name, 30) || '): ' || left(v_label, 40)) THEN RAISE EXCEPTION 'wallet_low' USING ERRCODE = '54000'; END IF;
    v_exp := now() + make_interval(days => c.period_days);
  END IF;
  INSERT INTO web.delegates (owner_user_id, tenant_id, ad_account, label, role, allowance_usd, token_hash, expires_at, daily_limit, fee_exempt, reseller_id)
  VALUES (r.owner_user_id, v_tid, p_account, v_label, p_role, v_allow, p_hash, v_exp, p_daily, NOT v_fee, p_rs) RETURNING delegate_id INTO v_id;
  PERFORM web.dg_log(v_id, 'created', p_role || ' via reseller');
  RETURN jsonb_build_object('delegate_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_update(p_rs uuid, p_id uuid, p_role text, p_allow numeric, p_daily int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE r web.resellers;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_role NOT IN ('viewer','admin') OR p_allow IS NULL OR p_allow < 0 OR p_allow > r.max_allow_usd OR (p_daily IS NOT NULL AND p_daily NOT BETWEEN 1 AND 50) THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET role = p_role, allowance_usd = CASE WHEN p_role = 'viewer' THEN 0 ELSE p_allow END, daily_limit = coalesce(p_daily, d.daily_limit)
   WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  PERFORM web.dg_log(p_id, 'updated', p_role || ' ' || p_allow::text || ' via reseller'); RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_revoke(p_rs uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  UPDATE web.delegates d SET revoked_at = now() WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; PERFORM web.dg_log(p_id, 'revoked', 'via reseller'); RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_rotate(p_rs uuid, p_id uuid, p_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET token_hash = p_hash, failed = 0, locked_until = NULL WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; PERFORM web.dg_log(p_id, 'rotated', 'via reseller'); RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_pwd_clear(p_rs uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  UPDATE web.delegates d SET pwd = NULL, failed = 0, locked_until = NULL WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.rs_dg_delete(p_rs uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  DELETE FROM web.delegates d WHERE d.delegate_id = p_id AND d.reseller_id = p_rs; RETURN FOUND;
END $$;

-- ===== المعلنون المباشرون (بلا وكيل) فقط يُحسبون بسقف 30 وبقائمة المالك؛ معلنو الوكلاء بقائمة الوكيل =====

CREATE OR REPLACE FUNCTION web.dg_create(p_user uuid, p_label text, p_account text, p_role text, p_allow numeric, p_days int, p_hash text, p_daily int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_label text := btrim(coalesce(p_label, '')); v_id uuid; v_allow numeric := coalesce(p_allow, 0); c web.billing_cfg; v_fee boolean; v_exp timestamptz;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_label) NOT BETWEEN 1 AND 60 OR p_role NOT IN ('viewer','admin') OR p_account !~ '^[0-9]{5,25}$' OR p_hash !~ '^[0-9a-f]{64}$' OR v_allow < 0 OR v_allow > 100000 OR p_days IS NULL OR p_days NOT BETWEEN 0 AND 365 OR p_daily IS NULL OR p_daily NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  IF p_role = 'viewer' THEN v_allow := 0; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_account AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.delegates WHERE owner_user_id = p_user AND reseller_id IS NULL AND revoked_at IS NULL) >= 30 THEN RAISE EXCEPTION 'dg_limit' USING ERRCODE = '54000'; END IF;
  SELECT * INTO c FROM web.billing_cfg; v_fee := c.fee_on AND c.fee_usd > 0;
  IF v_fee THEN
    IF NOT web.wallet_charge(p_user, c.fee_usd, 'معلن: ' || left(v_label, 60)) THEN RAISE EXCEPTION 'wallet_low' USING ERRCODE = '54000'; END IF;
    v_exp := now() + make_interval(days => c.period_days);
  ELSE v_exp := CASE WHEN p_days > 0 THEN now() + make_interval(days => p_days) END; END IF;
  INSERT INTO web.delegates (owner_user_id, tenant_id, ad_account, label, role, allowance_usd, token_hash, expires_at, daily_limit, fee_exempt)
  VALUES (p_user, v_tid, p_account, v_label, p_role, v_allow, p_hash, v_exp, p_daily, NOT v_fee) RETURNING delegate_id INTO v_id;
  PERFORM web.dg_log(v_id, 'created', p_role);
  RETURN jsonb_build_object('delegate_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew, 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user AND d.reseller_id IS NULL ORDER BY d.created_at DESC LIMIT 100) s $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_active(uuid)', 'web.rs_totals(uuid)', 'web.rs_create(uuid, text, text, text, text[], int, numeric)', 'web.rs_list(uuid)', 'web.rs_update(uuid, uuid, text, text, text[], int, numeric)',
    'web.rs_revoke(uuid, uuid)', 'web.rs_rotate(uuid, uuid, text)', 'web.rs_pwd_clear(uuid, uuid)', 'web.rs_lookup(text)', 'web.rs_login_fail(uuid)', 'web.rs_session_create(uuid, text, int)', 'web.rs_session_get(text)',
    'web.rs_session_delete(text)', 'web.rs_set_pwd(text, text)', 'web.rs_dg_list(uuid)', 'web.rs_dg_create(uuid, text, text, text, numeric, text, int)', 'web.rs_dg_update(uuid, uuid, text, numeric, int)',
    'web.rs_dg_revoke(uuid, uuid)', 'web.rs_dg_rotate(uuid, uuid, text)', 'web.rs_dg_pwd_clear(uuid, uuid)', 'web.rs_dg_delete(uuid, uuid)', 'web.dg_list(uuid)', 'web.dg_create(uuid, text, text, text, numeric, int, text, int)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_totals(uuid), web.rs_create(uuid, text, text, text, text[], int, numeric), web.rs_list(uuid), web.rs_update(uuid, uuid, text, text, text[], int, numeric), web.rs_revoke(uuid, uuid), web.rs_rotate(uuid, uuid, text),
  web.rs_pwd_clear(uuid, uuid), web.rs_lookup(text), web.rs_login_fail(uuid), web.rs_session_create(uuid, text, int), web.rs_session_get(text), web.rs_session_delete(text), web.rs_set_pwd(text, text), web.rs_dg_list(uuid),
  web.rs_dg_create(uuid, text, text, text, numeric, text, int), web.rs_dg_update(uuid, uuid, text, numeric, int), web.rs_dg_revoke(uuid, uuid), web.rs_dg_rotate(uuid, uuid, text), web.rs_dg_pwd_clear(uuid, uuid), web.rs_dg_delete(uuid, uuid),
  web.dg_list(uuid), web.dg_create(uuid, text, text, text, numeric, int, text, int) TO web_rt;
