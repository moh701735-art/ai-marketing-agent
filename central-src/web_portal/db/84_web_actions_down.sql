\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.targeting_options(uuid), web.launch_enabled(uuid), web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.action_confirm(uuid, uuid, text), web.action_get(uuid, uuid), web.actions_recent(uuid, text, int) FROM web_rt;
DROP FUNCTION IF EXISTS web.targeting_options(uuid), web.actions_recent(uuid, text, int), web.action_get(uuid, uuid), web.action_confirm(uuid, uuid, text), web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.launch_enabled(uuid), web.user_ctx(uuid);
DROP FUNCTION IF EXISTS web.launch_state(uuid), web.is_trial(uuid), web.campaign_status_create(uuid, uuid, text, text, text), web.my_campaigns(uuid), web.admin_overview(uuid);
DROP TABLE IF EXISTS web.actions;
