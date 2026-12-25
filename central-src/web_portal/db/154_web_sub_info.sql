-- 154_web_sub_info.sql : (v166) حالة اشتراك المستخدم لقائمة «حسابي» (الباقة + تاريخ الانتهاء أو «غير مشترك»). قراءة فقط؛ plan_info ما انلمست.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.sub_info(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('sub_ends_at', u.sub_ends_at, 'trial_ends_at', u.trial_ends_at, 'free', coalesce(u.free, false))
  FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' $$;
ALTER FUNCTION web.sub_info(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.sub_info(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.sub_info(uuid) TO web_rt;
