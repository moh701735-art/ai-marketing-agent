-- 118_web_meta_health.sql : حالة «هل نقدر نرفع حملة بهذا الحساب الإعلاني بفيسبوك؟» (فحص استباقي بدل ما العميل يصطدم بخطأ #200 عند الرفع).
-- يكتبها عامل web-linker (بالمضيف، postgres) فقط؛ الموقع يقرأ عبر دالة تخص المستخدم نفسه (حسابات عميله فقط) وما يشوف نص رد ميتا الخام. يُطبَّق بعد 117. التراجع: 118_web_meta_health_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.meta_health (
  ad_account text PRIMARY KEY CHECK (ad_account ~ '^act_[0-9]{5,25}$'),
  tenant_id uuid NOT NULL,
  state text NOT NULL CHECK (state IN ('ok','noaccess','perm','account','token','unknown')),
  detail text,
  checked_at timestamptz NOT NULL DEFAULT now(),
  changed_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_meta_health_tenant_idx ON web.meta_health (tenant_id);
REVOKE ALL ON web.meta_health FROM PUBLIC;

-- حالة حساب واحد للمستخدم: فقط لو الحساب تابع لعميله (tenant) ومستخدمه فعّال. age_s = عمر الفحص بالثواني. بدون detail (نص ميتا الخام ما يوصل للعميل).
CREATE OR REPLACE FUNCTION web.meta_health_get(p_user uuid, p_acct text) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('state', h.state, 'age_s', extract(epoch FROM now() - h.checked_at)::bigint)
    FROM web.meta_health h JOIN web.users u ON u.tenant_id = h.tenant_id AND u.user_id = p_user AND u.status = 'active'
   WHERE h.ad_account = lower(btrim(coalesce(p_acct, '')))
$$;
ALTER FUNCTION web.meta_health_get(uuid, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.meta_health_get(uuid, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.meta_health_get(uuid, text) TO web_rt;
