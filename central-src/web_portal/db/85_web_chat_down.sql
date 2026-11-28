\set ON_ERROR_STOP on
REVOKE EXECUTE ON FUNCTION web.chat_send(uuid, text), web.chat_list(uuid, int) FROM web_rt;
DROP FUNCTION IF EXISTS web.chat_send(uuid, text), web.chat_list(uuid, int);
DROP TABLE IF EXISTS web.chat_state; DROP TABLE IF EXISTS web.chat_messages;
