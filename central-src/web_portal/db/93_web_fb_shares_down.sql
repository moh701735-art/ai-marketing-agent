\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.share_begin(uuid, text, text[]), web.share_status(uuid), web.share_cancel(uuid), web.share_recheck(uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.share_begin(uuid, text, text[]), web.share_status(uuid), web.share_cancel(uuid), web.share_recheck(uuid);
DROP TABLE IF EXISTS web.fb_shares;
