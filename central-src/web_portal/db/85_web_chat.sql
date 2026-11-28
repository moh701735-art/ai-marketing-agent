-- 85_web_chat.sql : «الموظف الذكي» بالموقع. الموقع (المكشوف) يكتب رسالة المستخدم فقط ويقرأ المحادثة؛ عامل المضيف (ops/web-actions.py) يفهمها بمحلل عربي ثابت
-- (بدون LLM) ويرد: يسأل عن الناقص، أو يجهّز مسودة رفع ببطاقة مراجعة (نفس مسار web.actions وزر التأكيد)، أو يطفّي حملة بالاسم. الميزة تتبع web_launch.
-- حدود: 20 رسالة/10 دقائق، رسالة معلّقة وحدة، 3000 حرف، تُحذف محادثة أقدم من 7 أيام. فقط مخطط web (يُطبَّق بعد 84). التراجع: 85_web_chat_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.chat_messages (
  msg_id bigserial PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  role text NOT NULL CHECK (role IN ('user','assistant')),
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 3000),
  status text NOT NULL DEFAULT 'done' CHECK (status IN ('pending','processing','done','failed')),
  payload jsonb,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_chat_user_idx ON web.chat_messages (user_id, msg_id DESC);
CREATE INDEX IF NOT EXISTS web_chat_pending_idx ON web.chat_messages (status, msg_id) WHERE status IN ('pending','processing');
CREATE TABLE IF NOT EXISTS web.chat_state (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  state jsonb NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.chat_messages, web.chat_state FROM PUBLIC;
GRANT USAGE, SELECT ON SEQUENCE web.chat_messages_msg_id_seq TO app_owner;

CREATE OR REPLACE FUNCTION web.chat_send(p_user uuid, p_body text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_id bigint; v_body text := btrim(coalesce(p_body, ''));
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  IF length(v_body) < 1 OR length(v_body) > 3000 THEN RAISE EXCEPTION 'bad_message' USING ERRCODE = '22023'; END IF;
  DELETE FROM web.chat_messages WHERE user_id = p_user AND created_at < now() - interval '7 days';
  IF (SELECT count(*) FROM web.chat_messages WHERE user_id = p_user AND role = 'user' AND created_at > now() - interval '10 minutes') >= 20 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF EXISTS (SELECT 1 FROM web.chat_messages WHERE user_id = p_user AND status IN ('pending','processing') AND created_at > now() - interval '10 minutes') THEN RAISE EXCEPTION 'chat_busy' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.chat_messages (user_id, tenant_id, role, body, status) VALUES (p_user, v_tid, 'user', v_body, 'pending') RETURNING msg_id INTO v_id;
  RETURN jsonb_build_object('msg_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.chat_list(p_user uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'pending', EXISTS (SELECT 1 FROM web.chat_messages m WHERE m.user_id = p_user AND m.status IN ('pending','processing') AND m.created_at > now() - interval '10 minutes'),
    'messages', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'msg_id')::bigint) FROM (
        SELECT jsonb_build_object('msg_id', m.msg_id, 'role', m.role, 'body', m.body, 'status', m.status, 'payload', m.payload, 'created_at', m.created_at) AS x
        FROM web.chat_messages m JOIN web.users u ON u.user_id = m.user_id AND u.status = 'active' WHERE m.user_id = p_user ORDER BY m.msg_id DESC LIMIT least(greatest(p_n, 1), 40)) s), '[]'::jsonb)) $$;

ALTER FUNCTION web.chat_send(uuid, text) OWNER TO app_owner;
ALTER FUNCTION web.chat_list(uuid, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.chat_send(uuid, text), web.chat_list(uuid, int) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.chat_send(uuid, text), web.chat_list(uuid, int) TO web_rt;
-- العامل يكتب ردود المساعد وحالة الحوار بصلاحية postgres (docker exec) مثل عامل الرفع.
