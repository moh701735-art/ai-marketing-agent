-- تراجع 119: يمسح منظومة النمو فقط (growth_*). لا يلمس أي شي ثاني.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.growth_admin_set(uuid, text, text);
DROP FUNCTION IF EXISTS web.growth_admin_get(uuid);
DROP FUNCTION IF EXISTS web.growth_event(text, text, text);
DROP FUNCTION IF EXISTS web.growth_png(text);
DROP FUNCTION IF EXISTS web.growth_share_set(text, boolean, jsonb);
DROP FUNCTION IF EXISTS web.growth_get(text, text);
DROP FUNCTION IF EXISTS web.growth_submit(text, text, text, text, text, text, jsonb, jsonb, jsonb);
DROP FUNCTION IF EXISTS web.growth_cfg_public();
DROP TABLE IF EXISTS web.growth_audit;
DROP TABLE IF EXISTS web.growth_events;
DROP TABLE IF EXISTS web.growth_analyses;
DROP TABLE IF EXISTS web.growth_cfg;
RESET ROLE;
