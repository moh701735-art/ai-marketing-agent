-- تراجع 133: يزيل دوال/جداول «الوكيل». (عمود web.actions.delegate_id يبقى: بيانات فقط.)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.dg_read_get(uuid, uuid), web.dg_read_request(uuid, text, text, int), web.dg_action_get(uuid, uuid), web.dg_actions(uuid, int), web.dg_status(uuid, text, text, text, text, text, text),
  web.dg_action_confirm(uuid, uuid, text), web.dg_action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.dg_active(uuid), web.dg_set_pwd(text, text), web.dg_session_delete(text),
  web.dg_session_get(text), web.dg_session_create(uuid, text, int), web.dg_login_fail(uuid), web.dg_lookup(text), web.dg_pwd_clear(uuid, uuid), web.dg_rotate(uuid, uuid, text), web.dg_revoke(uuid, uuid),
  web.dg_update(uuid, uuid, text, numeric, int), web.dg_list(uuid), web.dg_create(uuid, text, text, text, numeric, int, text), web.dg_spent(uuid), web.dg_log(uuid, text, text);
DROP TABLE IF EXISTS web.delegate_log, web.delegate_sessions, web.delegates;
RESET ROLE;
