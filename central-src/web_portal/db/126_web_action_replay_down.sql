-- تراجع 126
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.action_replay_src(uuid, uuid);
