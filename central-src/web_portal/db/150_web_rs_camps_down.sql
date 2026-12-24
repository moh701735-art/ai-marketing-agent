-- 150_web_rs_camps_down.sql : يرجّع v158 (يحذف دوال وأعمدة حملات الوكيل المخزّنة)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_camps(uuid), web.rs_camp_save(uuid, text, jsonb), web.rs_camp_targets();
ALTER TABLE web.reseller_accounts DROP COLUMN IF EXISTS camps, DROP COLUMN IF EXISTS camps_at;
RESET ROLE;
