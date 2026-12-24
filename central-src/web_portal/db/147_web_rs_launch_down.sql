-- 147_web_rs_launch_down.sql : تراجع v155 (يبقى عمود web.actions.reseller_id فارغاً بلا ضرر)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_read_get(uuid, uuid), web.rs_read_request(uuid, text, text, int), web.rs_actions(uuid, int), web.rs_action_get(uuid, uuid), web.rs_action_confirm(uuid, uuid, text),
  web.rs_action_create(uuid, text, jsonb, jsonb, numeric, text, text, text), web.rs_avail(uuid, text, text, uuid);
DROP INDEX IF EXISTS web.web_actions_reseller_idx;
RESET ROLE;
