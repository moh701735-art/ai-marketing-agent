\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.wa_state(uuid), web.wa_request_code(uuid, text, text), web.wa_verify(uuid, text), web.wa_set(uuid, boolean, int);
DROP TABLE IF EXISTS web.wa_codes, web.wa_prefs;
RESET ROLE;
