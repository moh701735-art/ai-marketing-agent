-- 141_web_guard_events_down.sql : تراجع v148 (يمسح سجل الحارس).
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.guard_events_admin(uuid, int), web.guard_event(uuid, text, text);
DROP TABLE IF EXISTS web.guard_events;
RESET ROLE;
