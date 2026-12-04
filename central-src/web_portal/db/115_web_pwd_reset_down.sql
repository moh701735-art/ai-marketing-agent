\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.pwd_reset_request(text, text, text, text), web.pwd_reset_verify(text, text, text), web.pwd_reset_apply(text, text), web.pwd_reset_token_ok(text), web.pwd_reset_admin(text, text, int);
DROP TABLE IF EXISTS web.pwd_resets, web.pwd_reset_ips;
RESET ROLE;
