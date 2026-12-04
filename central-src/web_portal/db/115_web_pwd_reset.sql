-- 115_web_pwd_reset.sql : (v74) «نسيت كلمة السر»: رمز 6 أرقام بالإيميل ← توكن لمرة وحدة ← كلمة سر جديدة. الموقع (web_rt) يكتب الطلب فقط؛ عامل المضيف يرسل الإيميل.
-- أمان: رد محايد دائماً (لا ينكشف مسجّل/غير مسجّل)، الرمز مخزّن بهاش (والنص الصريح بـcode لحد الإرسال فقط)، 5 محاولات، انتهاء 15 دقيقة، حدود (60ث بين طلبين، 3/ساعة، 5/يوم لكل إيميل، 10/ساعة لكل IP)،
-- التطبيق يحذف كل جلسات المستخدم ويفك القفل. يُطبَّق بـinstall ويُعاد بأمان. مخطط web فقط.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.pwd_resets (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  channel text NOT NULL DEFAULT 'email' CHECK (channel IN ('email')),
  code_hash text CHECK (code_hash IS NULL OR code_hash ~ '^[0-9a-f]{64}$'),
  code text CHECK (code IS NULL OR code ~ '^[0-9]{6}$'),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed', 'verified', 'done')),
  attempts int NOT NULL DEFAULT 0,
  requested_today int NOT NULL DEFAULT 1,
  requested_on date NOT NULL DEFAULT current_date,
  hour_n int NOT NULL DEFAULT 1,
  hour_at timestamptz NOT NULL DEFAULT now(),
  token_hash text CHECK (token_hash IS NULL OR token_hash ~ '^[0-9a-f]{64}$'),
  token_expires_at timestamptz,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE UNIQUE INDEX IF NOT EXISTS web_pwd_resets_token_uq ON web.pwd_resets (token_hash) WHERE token_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS web_pwd_resets_status_idx ON web.pwd_resets (status, updated_at);
CREATE TABLE IF NOT EXISTS web.pwd_reset_ips (ip_hash text NOT NULL CHECK (ip_hash ~ '^[0-9a-f]{64}$'), at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_pwd_reset_ips_idx ON web.pwd_reset_ips (ip_hash, at);
REVOKE ALL ON web.pwd_resets, web.pwd_reset_ips FROM PUBLIC;

-- طلب رمز. الرد دائماً {ok:true} (حتى لو الإيميل غير مسجّل/محدود/موقوف). يرفع bad_request فقط لمدخلات مشوّهة (التطبيق يتحقق منها قبل).
CREATE OR REPLACE FUNCTION web.pwd_reset_request(p_email text, p_code text, p_hash text, p_ip text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_email text := lower(btrim(coalesce(p_email, ''))); u web.users%ROWTYPE; o web.pwd_resets%ROWTYPE;
BEGIN
  IF v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' OR char_length(v_email) > 120 OR p_code IS NULL OR p_code !~ '^[0-9]{6}$' OR p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$'
     OR p_ip IS NULL OR p_ip !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  DELETE FROM web.pwd_reset_ips WHERE at < now() - interval '1 hour';
  DELETE FROM web.pwd_resets WHERE updated_at < now() - interval '1 day' AND status IN ('sent', 'failed', 'done', 'verified', 'pending');
  IF (SELECT count(*) FROM web.pwd_reset_ips WHERE ip_hash = p_ip) >= 10 THEN RETURN jsonb_build_object('ok', true); END IF;
  INSERT INTO web.pwd_reset_ips (ip_hash) VALUES (p_ip);
  SELECT * INTO u FROM web.users WHERE lower(email) = v_email AND status = 'active' AND pwd IS NOT NULL;
  IF NOT FOUND THEN RETURN jsonb_build_object('ok', true); END IF;
  SELECT * INTO o FROM web.pwd_resets WHERE user_id = u.user_id FOR UPDATE;
  IF FOUND THEN
    IF o.updated_at > now() - interval '60 seconds' THEN RETURN jsonb_build_object('ok', true); END IF;
    IF o.requested_on = current_date AND o.requested_today >= 5 THEN RETURN jsonb_build_object('ok', true); END IF;
    IF o.hour_at > now() - interval '1 hour' AND o.hour_n >= 3 THEN RETURN jsonb_build_object('ok', true); END IF;
  END IF;
  INSERT INTO web.pwd_resets (user_id, code_hash, code, status, attempts, requested_today, requested_on, hour_n, hour_at, token_hash, token_expires_at, expires_at, updated_at)
  VALUES (u.user_id, p_hash, p_code, 'pending', 0, 1, current_date, 1, now(), NULL, NULL, now() + interval '15 minutes', now())
  ON CONFLICT (user_id) DO UPDATE SET code_hash = EXCLUDED.code_hash, code = EXCLUDED.code, status = 'pending', attempts = 0, token_hash = NULL, token_expires_at = NULL, expires_at = EXCLUDED.expires_at, updated_at = now(),
    requested_today = CASE WHEN web.pwd_resets.requested_on = current_date THEN web.pwd_resets.requested_today + 1 ELSE 1 END, requested_on = current_date,
    hour_n = CASE WHEN web.pwd_resets.hour_at > now() - interval '1 hour' THEN web.pwd_resets.hour_n + 1 ELSE 1 END, hour_at = CASE WHEN web.pwd_resets.hour_at > now() - interval '1 hour' THEN web.pwd_resets.hour_at ELSE now() END;
  RETURN jsonb_build_object('ok', true);
END $$;

-- تحقق الرمز: ينجح مرة وحدة (5 محاولات، 15 دقيقة) ويسجّل توكن إعادة التعيين (هاشه فقط). يرجّع true/false بدون تفصيل السبب.
CREATE OR REPLACE FUNCTION web.pwd_reset_verify(p_email text, p_code_hash text, p_token_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_email text := lower(btrim(coalesce(p_email, ''))); o web.pwd_resets%ROWTYPE; v_uid uuid;
BEGIN
  IF p_code_hash IS NULL OR p_code_hash !~ '^[0-9a-f]{64}$' OR p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN RETURN false; END IF;
  SELECT user_id INTO v_uid FROM web.users WHERE lower(email) = v_email AND status = 'active';
  IF v_uid IS NULL THEN RETURN false; END IF;
  SELECT * INTO o FROM web.pwd_resets WHERE user_id = v_uid FOR UPDATE;
  IF NOT FOUND OR o.status NOT IN ('pending', 'sent') OR o.expires_at <= now() OR o.attempts >= 5 OR o.code_hash IS NULL THEN RETURN false; END IF;
  IF o.code_hash <> p_code_hash THEN UPDATE web.pwd_resets SET attempts = attempts + 1, updated_at = now() WHERE user_id = v_uid; RETURN false; END IF;
  UPDATE web.pwd_resets SET status = 'verified', code = NULL, code_hash = NULL, token_hash = p_token_hash, token_expires_at = now() + interval '15 minutes', updated_at = now() WHERE user_id = v_uid;
  RETURN true;
END $$;

-- تطبيق كلمة السر الجديدة (توكن لمرة وحدة). يفك القفل ويحذف كل الجلسات. يرجّع true/false.
CREATE OR REPLACE FUNCTION web.pwd_reset_apply(p_token_hash text, p_pwd text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE o web.pwd_resets%ROWTYPE;
BEGIN
  IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' OR p_pwd IS NULL THEN RETURN false; END IF;
  SELECT * INTO o FROM web.pwd_resets WHERE token_hash = p_token_hash AND status = 'verified' AND token_expires_at > now() FOR UPDATE;
  IF NOT FOUND THEN RETURN false; END IF;
  UPDATE web.users SET pwd = p_pwd, failed = 0, locked_until = NULL WHERE user_id = o.user_id AND status = 'active';
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.sessions WHERE user_id = o.user_id;
  UPDATE web.pwd_resets SET status = 'done', token_hash = NULL, token_expires_at = NULL, code = NULL, code_hash = NULL, updated_at = now() WHERE user_id = o.user_id;
  RETURN true;
END $$;

-- هل التوكن صالح (لعرض نموذج كلمة السر الجديدة بدون استهلاكه)
CREATE OR REPLACE FUNCTION web.pwd_reset_token_ok(p_token_hash text) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT EXISTS (SELECT 1 FROM web.pwd_resets WHERE token_hash = p_token_hash AND status = 'verified' AND token_expires_at > now()) $$;

-- رابط طوارئ من المالك (ctl فقط: لا يُمنح للدور web_rt): يسجّل توكن جاهز لمستخدم active بالإيميل. يرجّع true لو انسجّل.
CREATE OR REPLACE FUNCTION web.pwd_reset_admin(p_email text, p_token_hash text, p_minutes int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_uid uuid; v_min int := least(greatest(coalesce(p_minutes, 60), 5), 1440);
BEGIN
  IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN RETURN false; END IF;
  SELECT user_id INTO v_uid FROM web.users WHERE lower(email) = lower(btrim(coalesce(p_email, ''))) AND status = 'active';
  IF v_uid IS NULL THEN RETURN false; END IF;
  INSERT INTO web.pwd_resets (user_id, status, token_hash, token_expires_at, expires_at, updated_at) VALUES (v_uid, 'verified', p_token_hash, now() + make_interval(mins => v_min), now() + make_interval(mins => v_min), now())
  ON CONFLICT (user_id) DO UPDATE SET status = 'verified', code = NULL, code_hash = NULL, attempts = 0, token_hash = EXCLUDED.token_hash, token_expires_at = EXCLUDED.token_expires_at, expires_at = EXCLUDED.expires_at, updated_at = now();
  RETURN true;
END $$;

DO $$ DECLARE f text; BEGIN
  FOR f IN SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname IN ('pwd_reset_request','pwd_reset_verify','pwd_reset_apply','pwd_reset_token_ok','pwd_reset_admin') LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f);
    EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.pwd_reset_request(text, text, text, text), web.pwd_reset_verify(text, text, text), web.pwd_reset_apply(text, text), web.pwd_reset_token_ok(text) TO web_rt;
