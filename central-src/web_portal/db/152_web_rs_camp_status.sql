-- 152_web_rs_camp_status.sql : (v160) الوكيل يوقّف/يشغّل/يمسح حملاته المباشرة. «مسح» = إيقاف ثم إخفاء من لوحته (الإخفاء مشتق: يظهر فقط بعد نجاح عملية إيقاف hide=true).
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_camp_status(p_rs uuid, p_cid text, p_status text, p_name text, p_idem text, p_confirm_hash text, p_hide boolean) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_tid uuid; v_src web.actions; v_id uuid;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_status NOT IN ('PAUSED','ACTIVE') OR p_cid !~ '^[0-9]{5,25}$' OR p_idem !~ '^wa-[0-9a-f]{30}$' OR p_confirm_hash !~ '^[0-9a-f]{64}$' OR (p_hide AND p_status <> 'PAUSED') THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  SELECT * INTO v_src FROM web.actions a WHERE a.reseller_id = p_rs AND a.kind = 'tiktok_launch' AND a.status = 'done' AND a.result->>'campaign_id' = p_cid ORDER BY a.created_at DESC LIMIT 1;
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = v_src.ad_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  IF p_status = 'ACTIVE' AND NOT web.launch_enabled(r.owner_user_id) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = r.owner_user_id AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE reseller_id = p_rs AND kind = 'campaign_status' AND created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at)
  VALUES (r.owner_user_id, v_tid, 'campaign_status', v_src.ad_account, v_src.currency,
          jsonb_build_object('platform', 'tiktok', 'campaign_id', p_cid, 'status', p_status, 'name', left(coalesce(p_name, ''), 80), 'reseller', p_rs, 'hide', CASE WHEN p_hide THEN 'true' ELSE 'false' END),
          '[]'::jsonb, 0, p_idem, p_confirm_hash, 'confirmed', now() + interval '15 minutes') RETURNING action_id INTO v_id;
  UPDATE web.actions SET reseller_id = p_rs WHERE action_id = v_id;
  RETURN jsonb_build_object('action_id', v_id, 'name', left(coalesce(p_name, ''), 80));
END $$;

-- الحملات الممسوحة (إيقاف hide=true انتهى بنجاح) تنشال من قراءة الوكيل؛ لو فشل الإيقاف تبقى ظاهرة
CREATE OR REPLACE FUNCTION web.rs_camps(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.rs_active(p_rs) THEN
    (SELECT coalesce(jsonb_agg(jsonb_build_object('account', a.ad_account, 'agency', a.agency,
        'camps', coalesce((SELECT jsonb_agg(e) FROM jsonb_array_elements(CASE WHEN jsonb_typeof(a.camps) = 'array' THEN a.camps ELSE '[]'::jsonb END) e
                           WHERE NOT EXISTS (SELECT 1 FROM web.actions h WHERE h.reseller_id = p_rs AND h.kind = 'campaign_status' AND h.status = 'done'
                                             AND h.params->>'hide' = 'true' AND h.params->>'campaign_id' = e->>'id')), '[]'::jsonb),
        'at', a.camps_at) ORDER BY a.agency NULLS LAST, a.ad_account), '[]'::jsonb)
     FROM web.reseller_accounts a WHERE a.reseller_id = p_rs AND a.camps IS NOT NULL)
  ELSE '[]'::jsonb END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_camp_status(uuid, text, text, text, text, text, boolean)', 'web.rs_camps(uuid)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_camp_status(uuid, text, text, text, text, text, boolean), web.rs_camps(uuid) TO web_rt;
