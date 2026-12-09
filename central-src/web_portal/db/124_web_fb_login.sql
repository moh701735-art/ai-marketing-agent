-- 124 (v100): «المتابعة بفيسبوك» لدخول الموقع/تسجيله (public_profile + email فقط؛ لا يربط حسابات إعلانية). يُطبَّق بعد 86 (يعيد تعريف signup_state).
-- التصميم: البوابة (بلا أسرار) تخزّن رمز التفويض بـweb.fb_auth؛ عامل الربط (عنده سر التطبيق) يبدّله ويقرأ /me ثم يستدعي web.fb_auth_resolve (للعامل فقط).
\set ON_ERROR_STOP on
SET ROLE app_owner;

ALTER TABLE web.users ADD COLUMN IF NOT EXISTS fb_id text;
ALTER TABLE web.users DROP CONSTRAINT IF EXISTS users_fb_id_check;
ALTER TABLE web.users ADD CONSTRAINT users_fb_id_check CHECK (fb_id IS NULL OR fb_id ~ '^[0-9]{5,25}$');
CREATE UNIQUE INDEX IF NOT EXISTS web_users_fb_id_uq ON web.users (fb_id) WHERE fb_id IS NOT NULL;
ALTER TABLE web.signup_requests ADD COLUMN IF NOT EXISTS fb_id text;
ALTER TABLE web.signup_requests DROP CONSTRAINT IF EXISTS signup_requests_fb_id_check;
ALTER TABLE web.signup_requests ADD CONSTRAINT signup_requests_fb_id_check CHECK (fb_id IS NULL OR fb_id ~ '^[0-9]{5,25}$');

CREATE TABLE IF NOT EXISTS web.fb_auth (
  token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  code text CHECK (code IS NULL OR (code ~ '^[A-Za-z0-9._~+/=-]+$' AND char_length(code) BETWEEN 8 AND 1500)),
  ip_hash text NOT NULL CHECK (ip_hash ~ '^[0-9a-f]{64}$'),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','done','failed')),
  user_id uuid,
  message text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_fb_auth_ip_idx ON web.fb_auth (ip_hash, created_at DESC);
CREATE INDEX IF NOT EXISTS web_fb_auth_status_idx ON web.fb_auth (status, created_at);
REVOKE ALL ON web.fb_auth FROM PUBLIC;

-- البوابة: تسجّل المحاولة (حدود ضد السبام: 6/ساعة لكل جهاز، 80/ساعة عام).
CREATE OR REPLACE FUNCTION web.fb_auth_begin(p_token text, p_code text, p_ip text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_token IS NULL OR p_token !~ '^[0-9a-f]{64}$' OR p_ip IS NULL OR p_ip !~ '^[0-9a-f]{64}$' OR p_code IS NULL OR p_code !~ '^[A-Za-z0-9._~+/=-]+$' OR char_length(p_code) NOT BETWEEN 8 AND 1500 THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.fb_auth WHERE ip_hash = p_ip AND created_at > now() - interval '1 hour') >= 6 THEN RAISE EXCEPTION 'signup_rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.fb_auth WHERE created_at > now() - interval '1 hour') >= 80 THEN RAISE EXCEPTION 'signup_busy' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.fb_auth (token_hash, code, ip_hash) VALUES (p_token, p_code, p_ip);
END $$;

-- صفحة الانتظار: نفس الواجهة القديمة (signup_requests أولاً، وإلا طلب فيسبوك).
CREATE OR REPLACE FUNCTION web.signup_state(p_token text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(
    (SELECT jsonb_build_object('status', r.status, 'user_id', CASE WHEN r.status = 'done' THEN r.user_id END) FROM web.signup_requests r WHERE r.token_hash = p_token AND r.created_at > now() - interval '1 day'),
    (SELECT CASE WHEN f.status = 'done' AND f.user_id IS NOT NULL THEN jsonb_build_object('status', 'done', 'user_id', f.user_id)
                 WHEN f.status = 'failed' THEN jsonb_build_object('status', 'failed', 'msg', left(coalesce(f.message, ''), 40))
                 ELSE jsonb_build_object('status', 'pending') END FROM web.fb_auth f WHERE f.token_hash = p_token AND f.created_at > now() - interval '1 day'),
    jsonb_build_object('status', 'none')) $$;

-- العامل فقط: يحجز طلباً، ينظّف المنتهي، يحسم الهوية.
CREATE OR REPLACE FUNCTION web.fb_auth_claim() RETURNS TABLE (token_hash text, code text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.fb_auth SET status = 'failed', message = 'انتهت مهلة المعالجة', code = NULL, updated_at = now() WHERE status IN ('pending','processing') AND created_at < now() - interval '10 minutes';
  RETURN QUERY UPDATE web.fb_auth f SET status = 'processing', updated_at = now() WHERE f.token_hash = (SELECT q.token_hash FROM web.fb_auth q WHERE q.status = 'pending' ORDER BY q.created_at LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING f.token_hash, f.code;
END $$;

CREATE OR REPLACE FUNCTION web.fb_auth_fail(p_token text, p_msg text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.fb_auth SET status = 'failed', message = left(coalesce(p_msg, ''), 300), code = NULL, updated_at = now() WHERE token_hash = p_token $$;

CREATE OR REPLACE FUNCTION web.fb_auth_resolve(p_token text, p_fb text, p_name text, p_email text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_ip text; v_email text := lower(btrim(coalesce(p_email, ''))); v_name text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60); v_u record;
  v_dummy text := 'scrypt$14$8$1$' || repeat('A', 16) || '$' || repeat('A', 86);
BEGIN
  SELECT ip_hash INTO v_ip FROM web.fb_auth WHERE token_hash = p_token AND status = 'processing';
  IF v_ip IS NULL THEN RETURN 'no_request'; END IF;
  IF p_fb IS NULL OR p_fb !~ '^[0-9]{5,25}$' THEN PERFORM web.fb_auth_fail(p_token, 'bad_fb'); RETURN 'failed'; END IF;
  SELECT user_id, status INTO v_u FROM web.users WHERE fb_id = p_fb;
  IF NOT FOUND AND v_email <> '' THEN
    SELECT user_id, status, fb_id INTO v_u FROM web.users WHERE lower(email) = v_email;
    IF FOUND THEN
      IF v_u.fb_id IS NOT NULL AND v_u.fb_id <> p_fb THEN PERFORM web.fb_auth_fail(p_token, 'fb_mismatch'); RETURN 'failed'; END IF;
      IF v_u.status = 'active' THEN UPDATE web.users SET fb_id = p_fb WHERE user_id = v_u.user_id AND fb_id IS NULL; END IF;
    END IF;
  END IF;
  IF v_u.user_id IS NOT NULL THEN
    IF v_u.status <> 'active' THEN PERFORM web.fb_auth_fail(p_token, 'user_disabled'); RETURN 'failed'; END IF;
    UPDATE web.fb_auth SET status = 'done', user_id = v_u.user_id, code = NULL, updated_at = now() WHERE token_hash = p_token; RETURN 'done';
  END IF;
  IF v_email = '' OR char_length(v_email) NOT BETWEEN 5 AND 120 OR v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' THEN PERFORM web.fb_auth_fail(p_token, 'no_email'); RETURN 'failed'; END IF;
  IF EXISTS (SELECT 1 FROM web.signup_requests WHERE lower(email) = v_email AND status IN ('pending','processing','done')) THEN PERFORM web.fb_auth_fail(p_token, 'email_taken'); RETURN 'failed'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE ip_hash = v_ip AND created_at > now() - interval '1 hour') >= 3 THEN PERFORM web.fb_auth_fail(p_token, 'signup_rate_limited'); RETURN 'failed'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE created_at > now() - interval '1 hour') >= 40 THEN PERFORM web.fb_auth_fail(p_token, 'signup_busy'); RETURN 'failed'; END IF;
  IF (SELECT count(*) FROM web.users WHERE trial_ends_at IS NOT NULL AND trial_ends_at > now()) + (SELECT count(*) FROM web.signup_requests WHERE status IN ('pending','processing')) >= 100 THEN PERFORM web.fb_auth_fail(p_token, 'signup_closed'); RETURN 'failed'; END IF;
  IF char_length(v_name) < 2 THEN v_name := 'عميل'; END IF;
  INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, phone, fb_id) VALUES (p_token, v_name, v_email, v_dummy, v_ip, NULL, p_fb);
  UPDATE web.fb_auth SET status = 'done', code = NULL, updated_at = now() WHERE token_hash = p_token;
  RETURN 'signup';
END $$;

ALTER FUNCTION web.fb_auth_begin(text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.signup_state(text) OWNER TO app_owner;
ALTER FUNCTION web.fb_auth_claim() OWNER TO app_owner;
ALTER FUNCTION web.fb_auth_fail(text, text) OWNER TO app_owner;
ALTER FUNCTION web.fb_auth_resolve(text, text, text, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.fb_auth_begin(text, text, text), web.signup_state(text), web.fb_auth_claim(), web.fb_auth_fail(text, text), web.fb_auth_resolve(text, text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.fb_auth_begin(text, text, text), web.signup_state(text) TO web_rt;
RESET ROLE;
