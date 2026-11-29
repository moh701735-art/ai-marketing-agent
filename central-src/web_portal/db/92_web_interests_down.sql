\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.interest_valid(uuid, text[]) FROM web_rt;
DROP FUNCTION IF EXISTS web.interest_valid(uuid, text[]);
