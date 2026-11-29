-- 86_web_signup.sql : تسجيل ذاتي بتجربة مجانية (3 أيام) + بوابة انتهاء التجربة + المحادثة لعملاء التجربة (بدون رفع). يُطبَّق بعد 81/83/84/85 (آخر واحدة دائماً).
-- التصميم: الموقع (المكشوف) يكتب طلب تسجيل فقط (web.signup_requests) بعد حدود ضد السبام؛ عامل المضيف (postgres) ينشئ الزبون web_only (بدون telegram، بدون web_launch) والمستخدم ويضع trial_ends_at.
-- حدود: 3 طلبات/ساعة لكل جهاز (هاش IP)، 40 عالمياً بالساعة، وسقف 100 تجربة فعّالة+معلّقة. الإيميل الواحد = حساب واحد. كلمة السر scrypt (يحسبها الـservice).
-- التراجع: 86_web_signup_down.sql (ثم أعد تطبيق 85 لاسترجاع chat_send القديمة).
\set ON_ERROR_STOP on
SET ROLE app_owner;

ALTER TABLE web.users ADD COLUMN IF NOT EXISTS trial_ends_at timestamptz;
ALTER TABLE web.users ADD COLUMN IF NOT EXISTS phone text;      -- رقم هاتف المستخدم (واتساب) للتواصل؛ الجدد إلزامي بالتسجيل، القدامى NULL

CREATE TABLE IF NOT EXISTS web.signup_requests (
  req_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  name text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 60 AND name !~ '[[:cntrl:]]'),
  email text NOT NULL CHECK (char_length(email) BETWEEN 5 AND 120 AND email ~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'),
  pwd text NOT NULL CHECK (pwd ~ '^scrypt[$][0-9]{1,2}[$][0-9]{1,2}[$][0-9]{1,2}[$][A-Za-z0-9+/=_-]{8,64}[$][A-Za-z0-9+/=_-]{32,128}$'),
  ip_hash text NOT NULL CHECK (ip_hash ~ '^[0-9a-f]{64}$'),
  phone text,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','done','failed')),
  user_id uuid,
  message text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE web.signup_requests ADD COLUMN IF NOT EXISTS phone text;
ALTER TABLE web.users DROP CONSTRAINT IF EXISTS users_phone_check;
ALTER TABLE web.users ADD CONSTRAINT users_phone_check CHECK (phone IS NULL OR phone ~ '^07[3-9][0-9]{8}$');
ALTER TABLE web.signup_requests DROP CONSTRAINT IF EXISTS signup_requests_phone_check;
ALTER TABLE web.signup_requests ADD CONSTRAINT signup_requests_phone_check CHECK (phone IS NULL OR phone ~ '^07[3-9][0-9]{8}$');
CREATE INDEX IF NOT EXISTS web_signup_ip_idx ON web.signup_requests (ip_hash, created_at DESC);
CREATE INDEX IF NOT EXISTS web_signup_status_idx ON web.signup_requests (status, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS web_signup_email_live_uq ON web.signup_requests (lower(email)) WHERE status IN ('pending','processing','done');
REVOKE ALL ON web.signup_requests FROM PUBLIC;

DROP FUNCTION IF EXISTS web.signup_create(text, text, text, text, text);      -- النسخة القديمة بلا هاتف
CREATE OR REPLACE FUNCTION web.signup_create(p_name text, p_email text, p_pwd text, p_ip text, p_token text, p_phone text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_email text := lower(btrim(coalesce(p_email, ''))); v_name text := btrim(coalesce(p_name, '')); v_phone text := btrim(coalesce(p_phone, ''));
BEGIN
  IF v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_phone' USING ERRCODE = '22023'; END IF;
  IF char_length(v_name) NOT BETWEEN 2 AND 60 OR v_name ~ '[[:cntrl:]]' THEN RAISE EXCEPTION 'bad_name' USING ERRCODE = '22023'; END IF;
  IF char_length(v_email) NOT BETWEEN 5 AND 120 OR v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' THEN RAISE EXCEPTION 'bad_email' USING ERRCODE = '22023'; END IF;
  IF p_ip IS NULL OR p_ip !~ '^[0-9a-f]{64}$' OR p_token IS NULL OR p_token !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  IF EXISTS (SELECT 1 FROM web.users WHERE lower(email) = v_email) OR EXISTS (SELECT 1 FROM web.signup_requests WHERE lower(email) = v_email AND status IN ('pending','processing','done')) THEN RAISE EXCEPTION 'email_taken' USING ERRCODE = '23505'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE ip_hash = p_ip AND created_at > now() - interval '1 hour') >= 3 THEN RAISE EXCEPTION 'signup_rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'signup_busy' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.users WHERE trial_ends_at IS NOT NULL AND trial_ends_at > now()) + (SELECT count(*) FROM web.signup_requests WHERE status IN ('pending','processing')) >= 100 THEN RAISE EXCEPTION 'signup_closed' USING ERRCODE = '53400'; END IF;
  INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, phone) VALUES (p_token, v_name, v_email, p_pwd, p_ip, v_phone);
END $$;

-- حالة الطلب لصفحة الانتظار: pending|processing|done|failed|none. user_id يرجع فقط عند done (والرمز سرّي بمتصفح صاحبه).
CREATE OR REPLACE FUNCTION web.signup_state(p_token text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce((SELECT jsonb_build_object('status', r.status, 'user_id', CASE WHEN r.status = 'done' THEN r.user_id END) FROM web.signup_requests r WHERE r.token_hash = p_token AND r.created_at > now() - interval '1 day'), jsonb_build_object('status', 'none')) $$;

-- المحادثة: مفعّلة للرفع (web_launch + READY) أو لعملاء التجربة (features.web_chat) ما لم تنتهِ التجربة.
CREATE OR REPLACE FUNCTION web.chat_enabled(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_facts jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND (u.trial_ends_at IS NULL OR u.trial_ends_at > now())) THEN RETURN false; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN false; END IF;
  v_facts := api.readiness_facts(v_ctx);
  RETURN (coalesce(v_facts->>'status', '') = 'READY' AND coalesce(v_facts->'features'->>'web_launch', '') <> 'false') OR coalesce(v_facts->'features'->>'web_chat', '') = 'true';
END $$;

CREATE OR REPLACE FUNCTION web.chat_send(p_user uuid, p_body text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_id bigint; v_body text := btrim(coalesce(p_body, ''));
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.chat_enabled(p_user) THEN RAISE EXCEPTION 'chat_disabled' USING ERRCODE = '42501'; END IF;
  IF length(v_body) < 1 OR length(v_body) > 3000 THEN RAISE EXCEPTION 'bad_message' USING ERRCODE = '22023'; END IF;
  DELETE FROM web.chat_messages WHERE user_id = p_user AND created_at < now() - interval '7 days';
  IF (SELECT count(*) FROM web.chat_messages WHERE user_id = p_user AND role = 'user' AND created_at > now() - interval '10 minutes') >= 20 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF EXISTS (SELECT 1 FROM web.chat_messages WHERE user_id = p_user AND status IN ('pending','processing') AND created_at > now() - interval '10 minutes') THEN RAISE EXCEPTION 'chat_busy' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.chat_messages (user_id, tenant_id, role, body, status) VALUES (p_user, v_tid, 'user', v_body, 'pending') RETURNING msg_id INTO v_id;
  RETURN jsonb_build_object('msg_id', v_id);
END $$;

-- الجلسة ترجع حالة التجربة (الموقع يقفل الصفحات لما تنتهي)
CREATE OR REPLACE FUNCTION web.session_get(p_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('user_id', u.user_id, 'email', u.email, 'tenant_id', u.tenant_id, 'slug', coalesce(u.tenant_slug, ''), 'name', coalesce(u.tenant_name, u.tenant_slug, ''),
         'trial_ends_at', u.trial_ends_at, 'trial_expired', (u.trial_ends_at IS NOT NULL AND u.trial_ends_at <= now()))
  FROM web.sessions s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.session_hash = p_hash AND s.expires_at > now() $$;

ALTER FUNCTION web.signup_create(text, text, text, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.signup_state(text) OWNER TO app_owner;
ALTER FUNCTION web.chat_enabled(uuid) OWNER TO app_owner;
ALTER FUNCTION web.chat_send(uuid, text) OWNER TO app_owner;
ALTER FUNCTION web.session_get(text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.signup_create(text, text, text, text, text, text), web.signup_state(text), web.chat_enabled(uuid), web.chat_send(uuid, text), web.session_get(text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.signup_create(text, text, text, text, text, text), web.signup_state(text), web.chat_enabled(uuid), web.chat_send(uuid, text), web.session_get(text) TO web_rt;
-- العامل (postgres) ينشئ الزبون والمستخدم ويحدّث web.signup_requests؛ web_rt ما له أي صلاحية مباشرة على الجدول.
