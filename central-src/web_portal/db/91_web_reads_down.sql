\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.read_request(uuid, text, text, int), web.read_get(uuid, uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.read_request(uuid, text, text, int), web.read_get(uuid, uuid);
DROP TABLE IF EXISTS web.reads;
