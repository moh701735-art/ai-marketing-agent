-- 151_web_rs_admin_only.sql : (v159) إنشاء الوكلاء للمدير (is_admin) فقط: حتى لو مستخدم عادي فتح /resellers أو أرسل الطلب، الإدراج بجدول web.resellers يُرفض بالقاعدة. + web.is_admin_user(uid) للبوابة. idempotent. التراجع: 151_web_rs_admin_only_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.is_admin_user(p_user uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) $$;

CREATE OR REPLACE FUNCTION web.rs_admin_only() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.is_admin_user(NEW.owner_user_id) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS rs_admin_only ON web.resellers;
CREATE TRIGGER rs_admin_only BEFORE INSERT ON web.resellers FOR EACH ROW EXECUTE FUNCTION web.rs_admin_only();

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.is_admin_user(uuid)', 'web.rs_admin_only()']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.is_admin_user(uuid) TO web_rt;
