-- تراجع 103: يزيل حد الحملة الأولى ودوال بحث فيسبوك. (دوال signup_create/fb_pages/read_request ترجع لنسخها بإعادة تطبيق 86/94/99.)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP TRIGGER IF EXISTS web_trial_limit ON web.actions;
DROP FUNCTION IF EXISTS web.trial_limit_guard();
DROP FUNCTION IF EXISTS web.launch_quota(uuid);
DROP FUNCTION IF EXISTS web.meta_interest_valid(uuid, text[]);
DELETE FROM web.reads WHERE kind = 'meta_interests';
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia'));
RESET ROLE;
-- (web.page_ig وعمود web.users.free يبقون: بيانات فقط، وإعادة تطبيق 94/86 ترجع الدوال لنسخها)
