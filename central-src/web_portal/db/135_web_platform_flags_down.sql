-- تراجع 135: يزيل دالة web.platform_flags (قراءة فقط).
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.platform_flags(uuid);
RESET ROLE;
