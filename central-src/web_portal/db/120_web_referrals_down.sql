-- تراجع 120: يمسح الإحالات فقط (growth_ref_* وgrowth_rewards ودوالها). ما يلمس 119 ولا أي شي ثاني.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.growth_ref_decide(uuid, uuid, text);
DROP FUNCTION IF EXISTS web.growth_ref_admin(uuid);
DROP FUNCTION IF EXISTS web.growth_ref_dash(uuid);
DROP FUNCTION IF EXISTS web.growth_ref_attach(text, text, text, text);
DROP FUNCTION IF EXISTS web.growth_ref_click(text, text);
DROP FUNCTION IF EXISTS web.growth_ref_code(uuid);
DROP TABLE IF EXISTS web.growth_rewards;
DROP TABLE IF EXISTS web.growth_ref_attr;
DROP TABLE IF EXISTS web.growth_ref_codes;
RESET ROLE;
