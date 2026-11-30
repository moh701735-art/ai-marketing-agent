-- 104_web_admin_message.sql : (v53c) رسالة تذكير من المالك لعميل محدد: تظهر بمحادثة «الموظف الذكي» عنده (تنبيه أحمر). للمدير فقط (is_admin). ملف جديد؛ يُطبَّق آخراً.
-- حدود: نص 5..1500 حرف بلا محارف تحكّم، العميل لازم فعّال، وسقف 60 رسالة/ساعة للمدير.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.admin_message(p_admin uuid, p_email text, p_body text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_body text := btrim(coalesce(p_body, '')); v_uid uuid; v_tid uuid;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF char_length(v_body) NOT BETWEEN 5 AND 1500 OR v_body ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' THEN RAISE EXCEPTION 'bad_message' USING ERRCODE = '22023'; END IF;
  SELECT u.user_id, u.tenant_id INTO v_uid, v_tid FROM web.users u WHERE lower(u.email) = lower(btrim(coalesce(p_email, ''))) AND u.status = 'active';
  IF v_uid IS NULL THEN RAISE EXCEPTION 'user_not_found' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.chat_messages WHERE payload->>'from' = 'admin' AND created_at > now() - interval '1 hour') >= 60 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.chat_messages (user_id, tenant_id, role, body, payload) VALUES (v_uid, v_tid, 'assistant', v_body, '{"kind": "alert", "from": "admin"}'::jsonb);
  RETURN jsonb_build_object('sent', true);
END $$;
ALTER FUNCTION web.admin_message(uuid, text, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.admin_message(uuid, text, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.admin_message(uuid, text, text) TO web_rt;
