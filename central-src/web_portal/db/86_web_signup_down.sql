\set ON_ERROR_STOP on
-- أعد تطبيق 85 و81 بعده لاسترجاع chat_send وsession_get القديمتين.
REVOKE EXECUTE ON FUNCTION web.signup_create(text, text, text, text, text, text), web.signup_state(text), web.chat_enabled(uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.signup_create(text, text, text, text, text, text), web.signup_state(text), web.chat_enabled(uuid);
DROP TABLE IF EXISTS web.signup_requests;
ALTER TABLE web.users DROP COLUMN IF EXISTS trial_ends_at;
ALTER TABLE web.users DROP COLUMN IF EXISTS phone;
