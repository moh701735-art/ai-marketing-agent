-- تراجع 109: يزيل دالة قراءة الربط للوحة المالك.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.admin_links(uuid);
RESET ROLE;
