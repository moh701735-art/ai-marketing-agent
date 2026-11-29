\set ON_ERROR_STOP on
-- أعد تطبيق 83 بعده لاسترجاع link_status القديمة.
REVOKE EXECUTE ON FUNCTION web.link_state_new(uuid, text, text), web.link_begin(uuid, text, text, text) FROM web_rt;
DROP FUNCTION IF EXISTS web.link_state_new(uuid, text, text), web.link_begin(uuid, text, text, text);
DELETE FROM web.link_requests WHERE platform <> 'tiktok';
ALTER TABLE web.link_requests DROP CONSTRAINT IF EXISTS link_requests_platform_check;
ALTER TABLE web.link_requests ADD CONSTRAINT link_requests_platform_check CHECK (platform IN ('tiktok'));
ALTER TABLE web.link_states DROP COLUMN IF EXISTS platform;
