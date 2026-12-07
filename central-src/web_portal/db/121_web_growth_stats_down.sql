-- تراجع 121: يمسح القياس ومصدر الملخص فقط. ما يلمس 119 ولا 120.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.growth_digest_src(uuid);
DROP FUNCTION IF EXISTS web.growth_stats(uuid, int);
DROP FUNCTION IF EXISTS web.growth_signup_note(text, text);
DROP TABLE IF EXISTS web.growth_signups;
RESET ROLE;
