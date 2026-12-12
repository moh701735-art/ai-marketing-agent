-- 127_web_wa_forget.sql : (v109) «احذف رقمي» من تقارير واتساب اليومية: المستخدم يشيل رقمه من حسابه (يتوقف التقرير فوراً ويُمسح الرمز/التفضيل).
-- الدالة تعمل لمستخدم active فقط وعلى صفّه هو فقط؛ ما تمس web.wa_numbers (أرقام الحملات) ولا أي حملة. idempotent. التراجع: 127_web_wa_forget_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.wa_forget(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN false; END IF;
  DELETE FROM web.wa_codes WHERE user_id = p_user;
  DELETE FROM web.wa_prefs WHERE user_id = p_user;          -- العامل يرسل فقط لـ enabled + verified فيتوقف الإرسال
  UPDATE web.users SET phone = NULL WHERE user_id = p_user;
  RETURN true;
END $$;
ALTER FUNCTION web.wa_forget(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.wa_forget(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.wa_forget(uuid) TO web_rt;
