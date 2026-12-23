\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_adopt(uuid, uuid, text, text[]);
RESET ROLE;
