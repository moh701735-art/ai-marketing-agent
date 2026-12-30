-- 157_web_rs_link_take.sql : (v172) إعادة ربط وكالة مربوطة أصلاً عند وكيل ثاني لنفس المالك = تنتقل للوكيل الجديد (بقرار المالك). المعلنون الفعّالون على هذي الحسابات ينتقلون معها.
-- العامل فقط (postgres) ينادي الدالة بعد ما التفويض ينجح بتوكن جديد؛ ما تنمنح للويب. idempotent. التراجع: 157_web_rs_link_take_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_link_take(p_owner uuid, p_rs uuid, p_accounts text[]) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE a text; o uuid; n int := 0;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.resellers WHERE reseller_id = p_rs AND owner_user_id = p_owner AND revoked_at IS NULL) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  FOREACH a IN ARRAY coalesce(p_accounts, ARRAY[]::text[]) LOOP
    IF a !~ '^[0-9]{5,25}$' THEN CONTINUE; END IF;
    SELECT l.reseller_id INTO o FROM web.reseller_linked l WHERE l.owner_user_id = p_owner AND l.ad_account = a AND l.reseller_id <> p_rs;
    IF o IS NULL THEN CONTINUE; END IF;
    UPDATE web.delegates d SET reseller_id = p_rs WHERE d.owner_user_id = p_owner AND d.ad_account = a AND d.reseller_id = o;
    DELETE FROM web.reseller_accounts WHERE reseller_id = o AND ad_account = a;
    DELETE FROM web.reseller_linked WHERE owner_user_id = p_owner AND ad_account = a AND reseller_id = o;
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;
REVOKE ALL ON FUNCTION web.rs_link_take(uuid, uuid, text[]) FROM PUBLIC;
RESET ROLE;
