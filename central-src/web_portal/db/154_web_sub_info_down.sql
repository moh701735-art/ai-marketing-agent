-- 154_web_sub_info_down.sql : يرجّع v165 (يحذف web.sub_info؛ القائمة ترجع تعرض الباقة فقط إذا معروفة).
\set ON_ERROR_STOP on
DROP FUNCTION IF EXISTS web.sub_info(uuid);
