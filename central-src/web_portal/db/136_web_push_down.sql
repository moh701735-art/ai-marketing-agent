-- تراجع 136: يزيل جداول ودوال Web Push.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.push_key(), web.push_subscribe(uuid, text, text, text, text);
DROP TABLE IF EXISTS web.push_subs, web.push_cfg;
ALTER TABLE web.users DROP COLUMN IF EXISTS push_sent;
RESET ROLE;
