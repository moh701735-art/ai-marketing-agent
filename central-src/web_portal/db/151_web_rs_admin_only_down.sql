-- 151_web_rs_admin_only_down.sql : تراجع v159
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP TRIGGER IF EXISTS rs_admin_only ON web.resellers;
DROP FUNCTION IF EXISTS web.rs_admin_only();
DROP FUNCTION IF EXISTS web.is_admin_user(uuid);
RESET ROLE;
