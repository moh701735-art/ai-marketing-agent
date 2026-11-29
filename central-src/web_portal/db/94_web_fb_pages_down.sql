\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.fb_pages(uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.fb_pages(uuid);
