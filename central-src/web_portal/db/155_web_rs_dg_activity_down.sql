-- 155_web_rs_dg_activity_down.sql : يرجّع v166 (يحذف دالة سجل النشاط؛ الصفحة تتعطل بهدوء).
\set ON_ERROR_STOP on
DROP FUNCTION IF EXISTS web.rs_dg_activity(uuid, uuid, int);
