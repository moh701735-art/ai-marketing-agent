-- 152_web_rs_camp_status_down.sql : يرجّع v159 (يحذف دالة إيقاف/تشغيل/مسح الوكيل ويرجّع rs_camps الأصلية)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_camp_status(uuid, text, text, text, text, text, boolean);
CREATE OR REPLACE FUNCTION web.rs_camps(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.rs_active(p_rs) THEN
    (SELECT coalesce(jsonb_agg(jsonb_build_object('account', a.ad_account, 'agency', a.agency, 'camps', a.camps, 'at', a.camps_at) ORDER BY a.agency NULLS LAST, a.ad_account), '[]'::jsonb)
     FROM web.reseller_accounts a WHERE a.reseller_id = p_rs AND a.camps IS NOT NULL)
  ELSE '[]'::jsonb END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_camps(uuid) TO web_rt;
