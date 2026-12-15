-- تراجع 134: يزيل دوال حد الأجهزة وأعمدة الجلسات الإضافية.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.session_touch(text), web.session_create_dev(uuid, text, int, text, text, text);
DROP INDEX IF EXISTS web.web_sessions_dev_idx;
ALTER TABLE web.sessions DROP COLUMN IF EXISTS last_seen_at, DROP COLUMN IF EXISTS device_label, DROP COLUMN IF EXISTS device_hash, DROP COLUMN IF EXISTS device_kind;
RESET ROLE;
