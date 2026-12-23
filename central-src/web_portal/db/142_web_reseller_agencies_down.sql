\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_set_agency(uuid, uuid, jsonb), web.rs_agency_map(uuid), web.rs_wallet(uuid), web.rs_bal_targets(), web.rs_bal_save(uuid, text, jsonb);
ALTER TABLE web.reseller_accounts DROP COLUMN IF EXISTS agency, DROP COLUMN IF EXISTS bal, DROP COLUMN IF EXISTS bal_at;
RESET ROLE;
