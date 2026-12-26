-- 156_web_rs_mail.sql : (v169) تقارير الوكيل على الإيميل: تقرير بعدة أوقات باليوم + تنبيهات فورية. الإيميل لازم يتأكد برمز (ما نرسل لعنوان ما تأكد).
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.rs_mail (
  reseller_id uuid PRIMARY KEY REFERENCES web.resellers(reseller_id) ON DELETE CASCADE,
  email text NOT NULL CHECK (email ~ '^[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,200}[.][a-z]{2,20}$'),
  code text, code_hash text, code_expires timestamptz, tries int NOT NULL DEFAULT 0,
  req_day date, req_n int NOT NULL DEFAULT 0, req_at timestamptz,
  verified_at timestamptz,
  enabled boolean NOT NULL DEFAULT true,
  hours int[] NOT NULL DEFAULT '{10,14,17,20,22}' CHECK (hours <@ '{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23}'::int[] AND cardinality(hours) <= 12),
  alerts boolean NOT NULL DEFAULT true,
  sent_day date, sent_slots int[] NOT NULL DEFAULT '{}',
  alert_state jsonb NOT NULL DEFAULT '{}'::jsonb, last_alert_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.rs_mail FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.rs_mail_get(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER STABLE SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN NOT web.rs_active(p_rs) THEN NULL ELSE coalesce((SELECT jsonb_build_object('email', m.email, 'verified', m.verified_at IS NOT NULL,
    'pending', m.code_hash IS NOT NULL AND m.code_expires > now(), 'enabled', m.enabled, 'hours', to_jsonb(m.hours), 'alerts', m.alerts)
    FROM web.rs_mail m WHERE m.reseller_id = p_rs), '{}'::jsonb) END $$;

-- طلب رمز تحقق لإيميل: الرمز العادي يُحفظ مؤقتاً لين العامل يرسله ثم يُمسح (نفس نمط استعادة كلمة السر)
CREATE OR REPLACE FUNCTION web.rs_mail_request(p_rs uuid, p_email text, p_code text, p_hash text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE m web.rs_mail; e text := lower(btrim(coalesce(p_email, '')));
BEGIN
  IF NOT web.rs_active(p_rs) THEN RETURN 'none'; END IF;
  IF e !~ '^[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,200}[.][a-z]{2,20}$' THEN RETURN 'bad'; END IF;
  SELECT * INTO m FROM web.rs_mail WHERE reseller_id = p_rs FOR UPDATE;
  IF FOUND THEN
    IF m.email = e AND m.verified_at IS NOT NULL THEN RETURN 'same'; END IF;
    IF m.req_at > now() - interval '120 seconds' THEN RETURN 'wait'; END IF;
    IF m.req_day = current_date AND m.req_n >= 5 THEN RETURN 'limit'; END IF;
    UPDATE web.rs_mail SET email = e, code = p_code, code_hash = p_hash, code_expires = now() + interval '15 minutes', tries = 0, verified_at = NULL,
           req_day = current_date, req_n = CASE WHEN req_day = current_date THEN req_n + 1 ELSE 1 END, req_at = now(), alert_state = '{}'::jsonb, updated_at = now()
     WHERE reseller_id = p_rs;
  ELSE
    INSERT INTO web.rs_mail (reseller_id, email, code, code_hash, code_expires, req_day, req_n, req_at) VALUES (p_rs, e, p_code, p_hash, now() + interval '15 minutes', current_date, 1, now());
  END IF;
  RETURN 'sent';
END $$;

CREATE OR REPLACE FUNCTION web.rs_mail_verify(p_rs uuid, p_hash text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE m web.rs_mail;
BEGIN
  IF NOT web.rs_active(p_rs) THEN RETURN 'none'; END IF;
  SELECT * INTO m FROM web.rs_mail WHERE reseller_id = p_rs FOR UPDATE;
  IF NOT FOUND OR m.code_hash IS NULL THEN RETURN 'none'; END IF;
  IF m.code_expires <= now() THEN RETURN 'expired'; END IF;
  IF m.tries >= 5 THEN RETURN 'locked'; END IF;
  IF m.code_hash <> p_hash THEN UPDATE web.rs_mail SET tries = tries + 1 WHERE reseller_id = p_rs; RETURN 'bad'; END IF;
  UPDATE web.rs_mail SET verified_at = now(), code = NULL, code_hash = NULL, code_expires = NULL, tries = 0, updated_at = now() WHERE reseller_id = p_rs;
  RETURN 'ok';
END $$;

CREATE OR REPLACE FUNCTION web.rs_mail_prefs(p_rs uuid, p_enabled boolean, p_hours int[], p_alerts boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RETURN false; END IF;
  UPDATE web.rs_mail SET enabled = p_enabled, hours = (SELECT coalesce(array_agg(DISTINCT h ORDER BY h), '{}') FROM unnest(p_hours) h WHERE h BETWEEN 0 AND 23),
         alerts = p_alerts, updated_at = now() WHERE reseller_id = p_rs AND verified_at IS NOT NULL;
  RETURN FOUND;
END $$;

ALTER FUNCTION web.rs_mail_get(uuid) OWNER TO app_owner; ALTER FUNCTION web.rs_mail_request(uuid, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.rs_mail_verify(uuid, text) OWNER TO app_owner; ALTER FUNCTION web.rs_mail_prefs(uuid, boolean, int[], boolean) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.rs_mail_get(uuid), web.rs_mail_request(uuid, text, text, text), web.rs_mail_verify(uuid, text), web.rs_mail_prefs(uuid, boolean, int[], boolean) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_mail_get(uuid), web.rs_mail_request(uuid, text, text, text), web.rs_mail_verify(uuid, text), web.rs_mail_prefs(uuid, boolean, int[], boolean) TO web_rt;
