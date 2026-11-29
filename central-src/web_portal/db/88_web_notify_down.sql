\set ON_ERROR_STOP on
-- يرجّع chat_list لنسخة 85 (بدون unread). أعد تطبيق 85 بعده لو تريد النص الأصلي بالكامل.
REVOKE EXECUTE ON FUNCTION web.chat_seen(uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.chat_seen(uuid);
DROP TABLE IF EXISTS web.camp_notified;
ALTER TABLE web.users DROP COLUMN IF EXISTS chat_seen;
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.chat_list(p_user uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'pending', EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = p_user AND m.status IN ('pending','processing') AND m.created_at > now() - interval '10 minutes'),
    'messages', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'msg_id')::bigint) FROM (
        SELECT jsonb_build_object('msg_id', m.msg_id, 'role', m.role, 'body', m.body, 'status', m.status, 'payload', m.payload, 'created_at', m.created_at) AS x
        FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active' WHERE m.user_id = p_user ORDER BY m.msg_id DESC LIMIT least(greatest(p_n, 1), 40)) s), '[]'::jsonb)) $$;
RESET ROLE;
