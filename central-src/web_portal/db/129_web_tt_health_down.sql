\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.tt_preflight(uuid, text);
DROP TABLE IF EXISTS web.tt_health, web.feature_audit;
RESET ROLE;
