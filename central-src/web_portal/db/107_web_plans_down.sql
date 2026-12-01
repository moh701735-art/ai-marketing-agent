-- تراجع 107: يزيل حارس الباقة ودوالها. chat_enabled ترجع لنسختها الأصلية بإعادة تطبيق 86_web_signup.sql. (أعمدة wa_sent_at/wa_tries تبقى: بيانات فقط.)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP TRIGGER IF EXISTS web_plan_guard ON web.actions;
DROP FUNCTION IF EXISTS web.plan_guard();
DROP FUNCTION IF EXISTS web.plan_info(uuid);
DROP FUNCTION IF EXISTS web.plan_pages(uuid);
DROP FUNCTION IF EXISTS web.plan_allows(uuid, text);
DROP FUNCTION IF EXISTS web.plan_tier(uuid);
RESET ROLE;
