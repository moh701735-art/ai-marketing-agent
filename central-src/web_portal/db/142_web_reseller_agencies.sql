-- 142_web_reseller_agencies.sql : (v152) «الوكالات» + رصيد الحسابات لموقع الوكيل. المالك يسمّي الوكالة لكل حساب مخصّص (agency)، والعامل يقرأ رصيد كل حساب من تيك توك
-- (قراءة فقط) ويخزّنه (bal/bal_at). الوكيل يشوف فقط حساباته المخصّصة. idempotent. التراجع: 142_web_reseller_agencies_down.sql.
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.reseller_accounts ADD COLUMN IF NOT EXISTS agency text CHECK (agency IS NULL OR char_length(agency) BETWEEN 1 AND 40);
ALTER TABLE web.reseller_accounts ADD COLUMN IF NOT EXISTS bal jsonb;
ALTER TABLE web.reseller_accounts ADD COLUMN IF NOT EXISTS bal_at timestamptz;

-- المالك: يحدّد اسم الوكالة لحسابات وكيله. p_map = {"<ad_account>": "اسم الوكالة" | ""}. يرجع عدد الحسابات المحدّثة.
CREATE OR REPLACE FUNCTION web.rs_set_agency(p_user uuid, p_id uuid, p_map jsonb) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE k text; v text; n int := 0; c int;
BEGIN
  IF p_map IS NULL OR jsonb_typeof(p_map) <> 'object' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.resellers r JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active' WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL) THEN RETURN 0; END IF;
  FOR k, v IN SELECT key, value FROM jsonb_each_text(p_map) LOOP
    IF k !~ '^[0-9]{5,25}$' OR char_length(btrim(coalesce(v, ''))) > 40 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
    UPDATE web.reseller_accounts SET agency = nullif(btrim(v), '') WHERE reseller_id = p_id AND ad_account = k; GET DIAGNOSTICS c = ROW_COUNT; n := n + c;
  END LOOP;
  RETURN n;
END $$;

-- المالك: خريطة الوكالات لكل وكلائه {reseller_id: {ad_account: agency}}
CREATE OR REPLACE FUNCTION web.rs_agency_map(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_object_agg(rid, m), '{}'::jsonb) FROM (
    SELECT r.reseller_id::text AS rid, coalesce(jsonb_object_agg(a.ad_account, a.agency) FILTER (WHERE a.agency IS NOT NULL), '{}'::jsonb) AS m
    FROM web.resellers r JOIN web.reseller_accounts a ON a.reseller_id = r.reseller_id
    WHERE r.owner_user_id = p_user GROUP BY r.reseller_id) s $$;

-- الوكيل: حساباته (المخصّصة له فقط) مع الوكالة والرصيد المخزّن
CREATE OR REPLACE FUNCTION web.rs_wallet(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.rs_active(p_rs) THEN
    (SELECT coalesce(jsonb_agg(jsonb_build_object('account', a.ad_account, 'agency', a.agency, 'bal', a.bal, 'bal_at', a.bal_at) ORDER BY a.agency NULLS LAST, a.ad_account), '[]'::jsonb)
     FROM web.reseller_accounts a WHERE a.reseller_id = p_rs)
  ELSE '[]'::jsonb END $$;

-- العامل (postgres فقط): الحسابات المطلوب قراءة رصيدها (مرة لكل مالك+حساب)
CREATE OR REPLACE FUNCTION web.rs_bal_targets() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x), '[]'::jsonb) FROM (
    SELECT DISTINCT jsonb_build_object('owner_user_id', r.owner_user_id, 'tenant_id', u.tenant_id, 'ad_account', a.ad_account) AS x
    FROM web.resellers r JOIN web.reseller_accounts a ON a.reseller_id = r.reseller_id JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active'
    WHERE r.revoked_at IS NULL LIMIT 500) s $$;

-- العامل: يحفظ الرصيد المقروء لكل صفوف هذا المالك/الحساب
CREATE OR REPLACE FUNCTION web.rs_bal_save(p_owner uuid, p_account text, p_bal jsonb) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c int;
BEGIN
  IF p_account !~ '^[0-9]{5,25}$' OR p_bal IS NULL OR jsonb_typeof(p_bal) <> 'object' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.reseller_accounts a SET bal = p_bal, bal_at = now() FROM web.resellers r WHERE r.reseller_id = a.reseller_id AND r.owner_user_id = p_owner AND a.ad_account = p_account;
  GET DIAGNOSTICS c = ROW_COUNT; RETURN c;
END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_set_agency(uuid, uuid, jsonb)', 'web.rs_agency_map(uuid)', 'web.rs_wallet(uuid)', 'web.rs_bal_targets()', 'web.rs_bal_save(uuid, text, jsonb)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_set_agency(uuid, uuid, jsonb), web.rs_agency_map(uuid), web.rs_wallet(uuid) TO web_rt;
