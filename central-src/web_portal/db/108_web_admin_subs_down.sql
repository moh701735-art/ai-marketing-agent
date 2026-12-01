-- تراجع 108: يزيل دوال/طابور إدارة الاشتراكات. (عمود web.users.sub_ends_at يبقى: بيانات فقط.)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.admin_subs(uuid);
DROP FUNCTION IF EXISTS web.admin_cmd_create(uuid, text, text, text);
DROP TABLE IF EXISTS web.admin_cmds;
RESET ROLE;
