-- 88_web_notify.sql : تنبيهات الحارس داخل الموقع (حملات انرفعت من الموقع). عامل المضيف (web-actions) يقرأ حالة الحارس من core.campaigns (rule_state/rule_last_level، الحارس يكتبها كل 10 دقايق)
-- ويكتب رسالة من «الموظف الذكي» بمحادثة المستخدم (إيقاف تلقائي / وصول حد التنبيه). هذا الملف: جدول تتبع ما انرسل (حتى ما يتكرر) + عدّاد غير المقروء (النقطة الحمراء).
-- فقط مخطط web. يُطبَّق بعد 85/86/87. التراجع: 88_web_notify_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

ALTER TABLE web.users ADD COLUMN IF NOT EXISTS chat_seen bigint NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS web.camp_notified (
  tenant_id uuid NOT NULL,
  campaign_id text NOT NULL CHECK (campaign_id ~ '^[0-9]{4,25}$'),
  stop_sent boolean NOT NULL DEFAULT false,
  level_sent numeric NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, campaign_id));
REVOKE ALL ON web.camp_notified FROM PUBLIC;

-- نفس chat_list (85) + 'unread': رسائل المساعد التلقائية (تنبيه/إيقاف/تقرير) الأحدث من آخر مرة فتح فيها المستخدم المحادثة.
CREATE OR REPLACE FUNCTION web.chat_list(p_user uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'pending', EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = p_user AND m.status IN ('pending','processing') AND m.created_at > now() - interval '10 minutes'),
    'unread', (SELECT count(*) FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active'
               WHERE m.user_id = p_user AND m.role = 'assistant' AND m.msg_id > u.chat_seen AND m.payload->>'kind' IN ('alert','stop','report')),
    'messages', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'msg_id')::bigint) FROM (
        SELECT jsonb_build_object('msg_id', m.msg_id, 'role', m.role, 'body', m.body, 'status', m.status, 'payload', m.payload, 'created_at', m.created_at) AS x
        FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active' WHERE m.user_id = p_user ORDER BY m.msg_id DESC LIMIT least(greatest(p_n, 1), 40)) s), '[]'::jsonb)) $$;

-- المستخدم فتح المحادثة: كل ما وصله حتى الآن صار مقروء. يكتب فقط صفه (chat_seen).
CREATE OR REPLACE FUNCTION web.chat_seen(p_user uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.users u SET chat_seen = greatest(u.chat_seen, coalesce((SELECT max(m.msg_id) FROM web.chat_messages m WHERE m.user_id = u.user_id), 0)) WHERE u.user_id = p_user AND u.status = 'active' $$;

ALTER FUNCTION web.chat_list(uuid, int) OWNER TO app_owner;
ALTER FUNCTION web.chat_seen(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.chat_list(uuid, int), web.chat_seen(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.chat_list(uuid, int), web.chat_seen(uuid) TO web_rt;
-- العامل يكتب web.chat_messages وweb.camp_notified بصلاحية postgres (docker exec) مثل بقية العمال.
