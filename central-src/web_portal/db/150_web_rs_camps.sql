-- 150_web_rs_camps.sql : (v158) حملات الوكيل المباشرة (web.actions.reseller_id) تظهر بلوحته بأرقام تيك توك الفعلية (صرف/ظهور/رسائل واتساب/حالة المراجعة): العامل يقرأ (قراءة فقط) كل 5 دقايق ويخزّن بـweb.reseller_accounts.camps، والبوابة تعرضها للوكيل صاحبها فقط. idempotent. التراجع: 150_web_rs_camps_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.reseller_accounts ADD COLUMN IF NOT EXISTS camps jsonb, ADD COLUMN IF NOT EXISTS camps_at timestamptz;

-- العامل (postgres فقط): لكل (وكيل، حساب) عنده رفع مباشر ناجح آخر 45 يوم: معرّفات الحملات ومعرّف العملية لكل حملة
CREATE OR REPLACE FUNCTION web.rs_camp_targets() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('reseller_id', r.reseller_id, 'owner_user_id', r.owner_user_id, 'tenant_id', u.tenant_id, 'ad_account', a.ad_account,
             'currency', max(a.currency), 'cids', jsonb_agg(DISTINCT a.result->>'campaign_id'),
             'acts', jsonb_object_agg(a.result->>'campaign_id', a.action_id::text)) AS x
    FROM web.actions a JOIN web.resellers r ON r.reseller_id = a.reseller_id AND r.revoked_at IS NULL
         JOIN web.reseller_accounts ra ON ra.reseller_id = a.reseller_id AND ra.ad_account = a.ad_account
         JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active'
    WHERE a.kind = 'tiktok_launch' AND a.status = 'done' AND a.reseller_id IS NOT NULL AND a.created_at > now() - interval '45 days'
      AND a.result->>'campaign_id' ~ '^[0-9]{5,25}$'
    GROUP BY r.reseller_id, r.owner_user_id, u.tenant_id, a.ad_account LIMIT 200) s $$;

-- العامل: يحفظ آخر قراءة لحملات هذا الوكيل على هذا الحساب
CREATE OR REPLACE FUNCTION web.rs_camp_save(p_rs uuid, p_account text, p_camps jsonb) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c int;
BEGIN
  IF p_account !~ '^[0-9]{5,25}$' OR p_camps IS NULL OR jsonb_typeof(p_camps) <> 'array' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.reseller_accounts SET camps = p_camps, camps_at = now() WHERE reseller_id = p_rs AND ad_account = p_account;
  GET DIAGNOSTICS c = ROW_COUNT; RETURN c;
END $$;

-- البوابة: حملات الوكيل المباشرة (حساباته فقط) مع الوكالة ووقت القراءة؛ الوكيل غير الفعّال = []
CREATE OR REPLACE FUNCTION web.rs_camps(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.rs_active(p_rs) THEN
    (SELECT coalesce(jsonb_agg(jsonb_build_object('account', a.ad_account, 'agency', a.agency, 'camps', a.camps, 'at', a.camps_at) ORDER BY a.agency NULLS LAST, a.ad_account), '[]'::jsonb)
     FROM web.reseller_accounts a WHERE a.reseller_id = p_rs AND a.camps IS NOT NULL)
  ELSE '[]'::jsonb END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_camp_targets()', 'web.rs_camp_save(uuid, text, jsonb)', 'web.rs_camps(uuid)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_camps(uuid) TO web_rt;
