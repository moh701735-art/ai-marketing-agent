-- 105_web_wa.sql : (v54) تقرير يومي للعميل على واتساب (عبر مزوّد مثل Whapi). بموافقة العميل فقط + تحقق من الرقم برمز OTP يوصله واتساب.
-- الموقع (المكشوف) يكتب طلبات فقط؛ عامل المضيف (postgres) هو اللي يرسل (التوكن بملف على السيرفر). فقط مخطط web. يُطبَّق آخراً. التراجع: 105_web_wa_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.wa_prefs (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  enabled boolean NOT NULL DEFAULT false,
  send_hour int NOT NULL DEFAULT 9 CHECK (send_hour BETWEEN 6 AND 22),
  verified_at timestamptz,
  last_sent_on date,
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS web.wa_codes (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  code_hash text NOT NULL CHECK (code_hash ~ '^[0-9a-f]{64}$'),
  code text CHECK (code IS NULL OR code ~ '^[0-9]{6}$'),          -- نص الرمز يبقى فقط لحد ما العامل يرسله ثم ينمسح
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed')),
  attempts int NOT NULL DEFAULT 0,
  requested_today int NOT NULL DEFAULT 1,
  requested_on date NOT NULL DEFAULT current_date,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.wa_prefs, web.wa_codes FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.wa_state(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('phone', CASE WHEN u.phone ~ '^07[3-9][0-9]{8}$' THEN left(u.phone, 4) || '****' || right(u.phone, 3) ELSE NULL END,
         'verified', coalesce(p.verified_at IS NOT NULL, false), 'enabled', coalesce(p.enabled, false), 'hour', coalesce(p.send_hour, 9),
         'code', CASE WHEN c.user_id IS NULL THEN NULL WHEN c.expires_at <= now() THEN 'expired' ELSE c.status END)
  FROM web.users u LEFT JOIN web.wa_prefs p ON p.user_id = u.user_id LEFT JOIN web.wa_codes c ON c.user_id = u.user_id
  WHERE u.user_id = p_user AND u.status = 'active' $$;

-- طلب رمز: الموقع يولّد الرمز ويرسل بصمته؛ حدّ: مرة كل دقيقة و5 مرات باليوم
CREATE OR REPLACE FUNCTION web.wa_request_code(p_user uuid, p_code text, p_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_phone text; v_old web.wa_codes%ROWTYPE;
BEGIN
  IF NOT web.plan_allows(p_user, 'wa') THEN RAISE EXCEPTION 'plan_wa' USING ERRCODE = '54000'; END IF;      -- v56: واتساب ضمن باقة 2/3 فقط (الدالة من 107؛ تُحلّ وقت التشغيل)
  SELECT u.phone INTO v_phone FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_phone IS NULL OR v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'no_phone' USING ERRCODE = '22023'; END IF;
  IF p_code IS NULL OR p_code !~ '^[0-9]{6}$' OR p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  SELECT * INTO v_old FROM web.wa_codes WHERE user_id = p_user;
  IF FOUND AND v_old.updated_at > now() - interval '60 seconds' THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF FOUND AND v_old.requested_on = current_date AND v_old.requested_today >= 5 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.wa_codes (user_id, code_hash, code, status, attempts, requested_today, requested_on, expires_at, updated_at)
  VALUES (p_user, p_hash, p_code, 'pending', 0, 1, current_date, now() + interval '10 minutes', now())
  ON CONFLICT (user_id) DO UPDATE SET code_hash = EXCLUDED.code_hash, code = EXCLUDED.code, status = 'pending', attempts = 0, expires_at = EXCLUDED.expires_at, updated_at = now(),
    requested_today = CASE WHEN web.wa_codes.requested_on = current_date THEN web.wa_codes.requested_today + 1 ELSE 1 END, requested_on = current_date;
  RETURN jsonb_build_object('ok', true);
END $$;

-- تحقق الرمز: 5 محاولات، 10 دقايق، ينفع مرة وحدة؛ عند النجاح الرقم يصير «موثّق» والتقرير اليومي يتفعّل
CREATE OR REPLACE FUNCTION web.wa_verify(p_user uuid, p_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.wa_codes%ROWTYPE;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN false; END IF;
  SELECT * INTO c FROM web.wa_codes WHERE user_id = p_user FOR UPDATE;
  IF NOT FOUND OR c.expires_at <= now() OR c.attempts >= 5 OR c.status <> 'sent' THEN RETURN false; END IF;
  IF p_hash IS NULL OR p_hash <> c.code_hash THEN UPDATE web.wa_codes SET attempts = attempts + 1, updated_at = now() WHERE user_id = p_user; RETURN false; END IF;
  DELETE FROM web.wa_codes WHERE user_id = p_user;
  INSERT INTO web.wa_prefs (user_id, enabled, verified_at, updated_at) VALUES (p_user, true, now(), now())
  ON CONFLICT (user_id) DO UPDATE SET enabled = true, verified_at = now(), updated_at = now();
  RETURN true;
END $$;

-- تفعيل/تعطيل + ساعة الإرسال (بغداد). التفعيل يتطلب رقم موثّق؛ التعطيل دائماً مسموح
CREATE OR REPLACE FUNCTION web.wa_set(p_user uuid, p_enabled boolean, p_hour int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_enabled AND NOT web.plan_allows(p_user, 'wa') THEN RAISE EXCEPTION 'plan_wa' USING ERRCODE = '54000'; END IF;
  IF p_hour IS NULL OR p_hour NOT BETWEEN 6 AND 22 THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN false; END IF;
  IF p_enabled AND NOT EXISTS (SELECT 1 FROM web.wa_prefs p WHERE p.user_id = p_user AND p.verified_at IS NOT NULL) THEN RAISE EXCEPTION 'not_verified' USING ERRCODE = '42501'; END IF;
  UPDATE web.wa_prefs SET enabled = p_enabled, send_hour = p_hour, updated_at = now() WHERE user_id = p_user;
  IF NOT FOUND AND NOT p_enabled THEN INSERT INTO web.wa_prefs (user_id, enabled, send_hour) VALUES (p_user, false, p_hour); END IF;
  RETURN true;
END $$;
ALTER FUNCTION web.wa_state(uuid) OWNER TO app_owner;
ALTER FUNCTION web.wa_request_code(uuid, text, text) OWNER TO app_owner;
ALTER FUNCTION web.wa_verify(uuid, text) OWNER TO app_owner;
ALTER FUNCTION web.wa_set(uuid, boolean, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.wa_state(uuid), web.wa_request_code(uuid, text, text), web.wa_verify(uuid, text), web.wa_set(uuid, boolean, int) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.wa_state(uuid), web.wa_request_code(uuid, text, text), web.wa_verify(uuid, text), web.wa_set(uuid, boolean, int) TO web_rt;
