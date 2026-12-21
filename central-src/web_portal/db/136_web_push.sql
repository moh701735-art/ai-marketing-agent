-- 136_web_push.sql : (v139) إشعارات الهاتف (Web Push) من الموظف الذكي. اشتراكات الأجهزة + مفتاح VAPID (يُنشأ بالعامل أول مرة) + مؤشر آخر رسالة مدفوعة لكل مستخدم.
-- web_rt يقدر فقط: يقرأ المفتاح العام، يسجّل/يحذف اشتراك جهازه (دوال SECURITY DEFINER)؛ ما يشوف المفتاح الخاص ولا اشتراكات غيره. العامل (postgres) يقرأ ويرسل. idempotent. التراجع: 136_web_push_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.push_subs (
  sub_id bigserial PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  endpoint text NOT NULL UNIQUE CHECK (char_length(endpoint) <= 600 AND endpoint ~ '^https://([a-z0-9-]+[.])*(googleapis[.]com|push[.]apple[.]com|push[.]services[.]mozilla[.]com|notify[.]windows[.]com)/'),
  p256dh text NOT NULL CHECK (p256dh ~ '^[A-Za-z0-9_-]{80,100}$'),
  auth text NOT NULL CHECK (auth ~ '^[A-Za-z0-9_-]{20,30}$'),
  ua text CHECK (char_length(ua) <= 200),
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_push_subs_user_idx ON web.push_subs (user_id);
CREATE TABLE IF NOT EXISTS web.push_cfg (k text PRIMARY KEY, v text NOT NULL);
ALTER TABLE web.users ADD COLUMN IF NOT EXISTS push_sent bigint NOT NULL DEFAULT 0;
REVOKE ALL ON web.push_subs, web.push_cfg FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.push_key() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$ SELECT v FROM web.push_cfg WHERE k = 'vapid_pub' $$;

CREATE OR REPLACE FUNCTION web.push_subscribe(p_user uuid, p_endpoint text, p_p256dh text, p_auth text, p_ua text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  PERFORM 1 FROM web.users WHERE user_id = p_user AND status = 'active' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.push_subs WHERE user_id = p_user) THEN      -- أول جهاز: ما نرسل له رسائل قديمة، من هسه وطالع فقط
    UPDATE web.users SET push_sent = greatest(push_sent, coalesce((SELECT max(msg_id) FROM web.chat_messages WHERE user_id = p_user), 0)) WHERE user_id = p_user;
  END IF;
  DELETE FROM web.push_subs WHERE endpoint = p_endpoint AND user_id <> p_user;      -- نفس الجهاز/المتصفح انتقل لمستخدم ثاني
  INSERT INTO web.push_subs (user_id, endpoint, p256dh, auth, ua) VALUES (p_user, p_endpoint, p_p256dh, p_auth, left(p_ua, 200))
    ON CONFLICT (endpoint) DO UPDATE SET p256dh = EXCLUDED.p256dh, auth = EXCLUDED.auth, ua = EXCLUDED.ua;
  DELETE FROM web.push_subs WHERE user_id = p_user AND sub_id NOT IN (SELECT sub_id FROM web.push_subs WHERE user_id = p_user ORDER BY sub_id DESC LIMIT 5);      -- حد 5 أجهزة
  RETURN true;
END $$;

ALTER FUNCTION web.push_key() OWNER TO app_owner;
ALTER FUNCTION web.push_subscribe(uuid, text, text, text, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.push_key(), web.push_subscribe(uuid, text, text, text, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.push_key(), web.push_subscribe(uuid, text, text, text, text) TO web_rt;
