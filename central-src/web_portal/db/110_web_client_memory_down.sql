-- تراجع 110: يحذف جدول ذاكرة العميل (الملاحظات العامة web.assistant_notes ما تتأثر).
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP TABLE IF EXISTS web.client_memory;
RESET ROLE;
