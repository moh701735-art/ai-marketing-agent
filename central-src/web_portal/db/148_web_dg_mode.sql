-- 148_web_dg_mode.sql : (v156) معلن الوكيل: (1) بدون رسم محفظة (ما يتوقف الإنشاء لو رصيد صاحب الحساب قليل)؛ (2) نوع الرصيد: «كلي» (مثل قبل) أو «يومي» (السقف يتجدد كل يوم بغداد)
-- أو «مفتوح» (بلا سقف = allowance_usd 100000). اليومي: dg_spent = ميزانيات رفعات اليوم فقط، والحارس يقارن صرف اليوم الفعلي ويوقف حملاته لحد باجر. idempotent. التراجع: 148_web_dg_mode_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS allow_daily boolean NOT NULL DEFAULT false;

-- المصروف من سقف المعلن: كلي = كل رفعاته المؤكدة؛ يومي = رفعات اليوم (يوم بغداد) فقط
CREATE OR REPLACE FUNCTION web.dg_spent(p_id uuid) RETURNS numeric
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(sum(a.usd_total), 0) FROM web.actions a WHERE a.delegate_id = p_id AND a.kind = 'tiktok_launch' AND a.status IN ('confirmed','processing','done')
     AND (NOT coalesce((SELECT d.allow_daily FROM web.delegates d WHERE d.delegate_id = p_id), false) OR a.created_at >= (date_trunc('day', now() AT TIME ZONE 'Asia/Baghdad') AT TIME ZONE 'Asia/Baghdad')) $$;

-- نوع الرصيد من جهة الوكيل (معلنه فقط): total | daily | open. open = بلا سقف (100000 = الحد الأعلى بالقاعدة)
CREATE OR REPLACE FUNCTION web.rs_dg_mode(p_rs uuid, p_id uuid, p_mode text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_mode NOT IN ('total','daily','open') THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET allow_daily = (p_mode = 'daily'), allowance_usd = CASE WHEN p_mode = 'open' AND d.role = 'admin' THEN 100000 ELSE d.allowance_usd END
   WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  PERFORM web.dg_log(p_id, 'mode', p_mode || ' via reseller'); RETURN true;
END $$;

-- معلن الوكيل بلا رسم محفظة: fee_exempt=true وبلا انتهاء
CREATE OR REPLACE FUNCTION web.rs_dg_create(p_rs uuid, p_label text, p_account text, p_role text, p_allow numeric, p_hash text, p_daily int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_tid uuid; v_label text := btrim(coalesce(p_label, '')); v_id uuid; v_allow numeric := coalesce(p_allow, 0); v_exp timestamptz;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_label) NOT BETWEEN 1 AND 60 OR p_role NOT IN ('viewer','admin') OR p_account !~ '^[0-9]{5,25}$' OR p_hash !~ '^[0-9a-f]{64}$' OR v_allow < 0 OR v_allow > r.max_allow_usd OR p_daily IS NULL OR p_daily NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF p_role = 'viewer' THEN v_allow := 0; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts a WHERE a.reseller_id = p_rs AND a.ad_account = p_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = r.owner_user_id AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(r.owner_user_id)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_account AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.delegates WHERE reseller_id = p_rs AND revoked_at IS NULL) >= r.max_advertisers THEN RAISE EXCEPTION 'rs_limit' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.delegates (owner_user_id, tenant_id, ad_account, label, role, allowance_usd, token_hash, expires_at, daily_limit, fee_exempt, reseller_id)
  VALUES (r.owner_user_id, v_tid, p_account, v_label, p_role, v_allow, p_hash, v_exp, p_daily, true, p_rs) RETURNING delegate_id INTO v_id;
  PERFORM web.dg_log(v_id, 'created', p_role || ' via reseller');
  RETURN jsonb_build_object('delegate_id', v_id);
END $$;

-- يطلّع daily_mode بالقوائم/الجلسة/أهداف الحارس (تعديل نصي على التعريف الحالي؛ يفشل صراحةً لو النص ما لقى المكان)
DO $p$ DECLARE f text; s text; n text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_session_get(text)', 'web.rs_dg_list(uuid)', 'web.dg_stat_targets()', 'web.dg_list(uuid)'] LOOP
    s := pg_get_functiondef(f::regprocedure);
    IF position('daily_mode' in s) > 0 THEN CONTINUE; END IF;
    n := replace(s, '''allowance'', d.allowance_usd', '''allowance'', d.allowance_usd, ''daily_mode'', d.allow_daily');
    IF n = s THEN RAISE EXCEPTION 'patch_miss %', f; END IF;
    EXECUTE n;
  END LOOP;
END $p$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_spent(uuid)', 'web.rs_dg_create(uuid, text, text, text, numeric, text, int)', 'web.rs_dg_mode(uuid, uuid, text)'] LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_dg_mode(uuid, uuid, text) TO web_rt;
