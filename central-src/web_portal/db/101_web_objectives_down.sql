\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.action_tag_objective(uuid, uuid, text, text, text, text), web.objective_usage(uuid);
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_obj_unified_check, DROP CONSTRAINT IF EXISTS actions_obj_len_check;
ALTER TABLE web.actions DROP COLUMN IF EXISTS obj_unified, DROP COLUMN IF EXISTS obj_platform, DROP COLUMN IF EXISTS obj_optimization, DROP COLUMN IF EXISTS obj_event;
RESET ROLE;
