\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.wa_forget(uuid);
RESET ROLE;
