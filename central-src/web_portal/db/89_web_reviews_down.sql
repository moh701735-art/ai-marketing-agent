\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.review_summary(), web.review_mine(uuid), web.review_submit(uuid, int, text) FROM web_rt;
DROP FUNCTION IF EXISTS web.review_summary(), web.review_mine(uuid), web.review_submit(uuid, int, text);
DROP TABLE IF EXISTS web.reviews;
