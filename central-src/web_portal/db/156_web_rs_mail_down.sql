\set ON_ERROR_STOP on
DROP FUNCTION IF EXISTS web.rs_mail_get(uuid), web.rs_mail_request(uuid, text, text, text), web.rs_mail_verify(uuid, text), web.rs_mail_prefs(uuid, boolean, int[], boolean);
DROP TABLE IF EXISTS web.rs_mail;
