-- تراجع 132: يزيل دوال/جدول تقارير الإيميل. (أعمدة mail_sent_at/mail_tries بـchat_messages تبقى: بيانات فقط.)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.mail_state(uuid), web.mail_set(uuid, boolean, int);
DROP TABLE IF EXISTS web.mail_prefs;
RESET ROLE;
