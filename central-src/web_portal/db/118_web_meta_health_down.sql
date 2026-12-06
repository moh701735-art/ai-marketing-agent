\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.meta_health_get(uuid, text);
DROP TABLE IF EXISTS web.meta_health;
RESET ROLE;
