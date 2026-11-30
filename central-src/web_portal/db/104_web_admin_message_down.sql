\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.admin_message(uuid, text, text);
RESET ROLE;
