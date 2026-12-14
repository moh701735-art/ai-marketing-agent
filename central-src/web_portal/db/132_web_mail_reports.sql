-- 132_web_mail_reports.sql : (v121) تقارير يومية + تنبيهات فورية على إيميل الحساب (مجانية، بديل واتساب المدفوع). بموافقة العميل فقط (الافتراضي مطفي).
-- الإيميل = web.users.email (موثّق بالدخول/الاستعادة) فلا حاجة لتحقق ثاني. الموقع (المكشوف) يكتب التفضيلات فقط عبر دوال SECURITY DEFINER؛ عامل المضيف (postgres) هو اللي يرسل (SMTP بملف السيرفر).
-- idempotent. التراجع: 132_web_mail_reports_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.mail_prefs (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  enabled boolean NOT NULL DEFAULT false,
  send_hour int NOT NULL DEFAULT 9 CHECK (send_hour BETWEEN 6 AND 22),
  last_sent_on date,
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.mail_prefs FROM PUBLIC;
ALTER TABLE web.chat_messages ADD COLUMN IF NOT EXISTS mail_sent_at timestamptz;
ALTER TABLE web.chat_messages ADD COLUMN IF NOT EXISTS mail_tries int NOT NULL DEFAULT 0;

-- حالة الصفحة: الإيميل مقنّع (a***@gmail.com) + مفعّل؟ + الساعة + آخر يوم انرسل فيه تقرير فعلاً
CREATE OR REPLACE FUNCTION web.mail_state(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('email', left(split_part(u.email, '@', 1), 1) || '***@' || split_part(u.email, '@', 2),
         'enabled', coalesce(p.enabled, false), 'hour', coalesce(p.send_hour, 9), 'last_sent_on', p.last_sent_on)
  FROM web.users u LEFT JOIN web.mail_prefs p ON p.user_id = u.user_id
  WHERE u.user_id = p_user AND u.status = 'active' $$;

-- تفعيل/تعطيل + ساعة الإرسال (بغداد). التعطيل دائماً مسموح؛ المستخدم active فقط وعلى صفّه هو فقط
CREATE OR REPLACE FUNCTION web.mail_set(p_user uuid, p_enabled boolean, p_hour int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_hour IS NULL OR p_hour NOT BETWEEN 6 AND 22 THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN false; END IF;
  INSERT INTO web.mail_prefs (user_id, enabled, send_hour, updated_at) VALUES (p_user, coalesce(p_enabled, false), p_hour, now())
  ON CONFLICT (user_id) DO UPDATE SET enabled = coalesce(p_enabled, false), send_hour = p_hour, updated_at = now();
  RETURN true;
END $$;
ALTER FUNCTION web.mail_state(uuid) OWNER TO app_owner;
ALTER FUNCTION web.mail_set(uuid, boolean, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.mail_state(uuid), web.mail_set(uuid, boolean, int) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.mail_state(uuid), web.mail_set(uuid, boolean, int) TO web_rt;
