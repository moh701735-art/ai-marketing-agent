\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_set_limits(uuid, uuid, int, int), web.rs_link_state_new(uuid, text, text), web.rs_link_begin(uuid, text, text), web.rs_agency_info(uuid), web.rs_agency_remove(uuid, text), web.rs_link_assign(uuid, uuid, text, text[], boolean);
DROP TABLE IF EXISTS web.reseller_linked;
DROP INDEX IF EXISTS web.web_link_requests_rs_idx;
ALTER TABLE web.link_requests DROP COLUMN IF EXISTS reseller_id, DROP COLUMN IF EXISTS agency;
ALTER TABLE web.link_states DROP COLUMN IF EXISTS reseller_id, DROP COLUMN IF EXISTS agency;
ALTER TABLE web.resellers DROP COLUMN IF EXISTS max_agencies, DROP COLUMN IF EXISTS max_agency_accounts;
-- rs_list يرجع لتعريف 140 (أعد تطبيق 140 إن لزم)
RESET ROLE;
