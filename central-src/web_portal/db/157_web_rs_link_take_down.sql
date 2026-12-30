\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_link_take(uuid, uuid, text[]);
RESET ROLE;
