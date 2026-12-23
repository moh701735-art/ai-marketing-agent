-- 140_web_resellers_down.sql : تراجع v147 (يعيد dg_list/dg_create لنسخة 139/137 ويمسح طبقة الوكلاء؛ معلنو الوكلاء ينمسحون معها).
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew, 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

CREATE OR REPLACE FUNCTION web.dg_create(p_user uuid, p_label text, p_account text, p_role text, p_allow numeric, p_days int, p_hash text, p_daily int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_label text := btrim(coalesce(p_label, '')); v_id uuid; v_allow numeric := coalesce(p_allow, 0); c web.billing_cfg; v_fee boolean; v_exp timestamptz;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_label) NOT BETWEEN 1 AND 60 OR p_role NOT IN ('viewer','admin') OR p_account !~ '^[0-9]{5,25}$' OR p_hash !~ '^[0-9a-f]{64}$' OR v_allow < 0 OR v_allow > 100000 OR p_days IS NULL OR p_days NOT BETWEEN 0 AND 365 OR p_daily IS NULL OR p_daily NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  IF p_role = 'viewer' THEN v_allow := 0; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_account AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.delegates WHERE owner_user_id = p_user AND revoked_at IS NULL) >= 30 THEN RAISE EXCEPTION 'dg_limit' USING ERRCODE = '54000'; END IF;
  SELECT * INTO c FROM web.billing_cfg; v_fee := c.fee_on AND c.fee_usd > 0;
  IF v_fee THEN
    IF NOT web.wallet_charge(p_user, c.fee_usd, 'معلن: ' || left(v_label, 60)) THEN RAISE EXCEPTION 'wallet_low' USING ERRCODE = '54000'; END IF;
    v_exp := now() + make_interval(days => c.period_days);
  ELSE v_exp := CASE WHEN p_days > 0 THEN now() + make_interval(days => p_days) END; END IF;
  INSERT INTO web.delegates (owner_user_id, tenant_id, ad_account, label, role, allowance_usd, token_hash, expires_at, daily_limit, fee_exempt)
  VALUES (p_user, v_tid, p_account, v_label, p_role, v_allow, p_hash, v_exp, p_daily, NOT v_fee) RETURNING delegate_id INTO v_id;
  PERFORM web.dg_log(v_id, 'created', p_role);
  RETURN jsonb_build_object('delegate_id', v_id);
END $$;
DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_list(uuid)', 'web.dg_create(uuid, text, text, text, numeric, int, text, int)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
DROP FUNCTION IF EXISTS web.rs_dg_delete(uuid, uuid), web.rs_dg_pwd_clear(uuid, uuid), web.rs_dg_rotate(uuid, uuid, text), web.rs_dg_revoke(uuid, uuid), web.rs_dg_update(uuid, uuid, text, numeric, int),
  web.rs_dg_create(uuid, text, text, text, numeric, text, int), web.rs_dg_list(uuid), web.rs_set_pwd(text, text), web.rs_session_delete(text), web.rs_session_get(text), web.rs_session_create(uuid, text, int),
  web.rs_login_fail(uuid), web.rs_lookup(text), web.rs_pwd_clear(uuid, uuid), web.rs_rotate(uuid, uuid, text), web.rs_revoke(uuid, uuid), web.rs_update(uuid, uuid, text, text, text[], int, numeric), web.rs_list(uuid),
  web.rs_create(uuid, text, text, text, text[], int, numeric), web.rs_totals(uuid), web.rs_active(uuid);
DELETE FROM web.delegates WHERE reseller_id IS NOT NULL;
DROP INDEX IF EXISTS web.web_delegates_reseller_idx;
ALTER TABLE web.delegates DROP COLUMN IF EXISTS reseller_id;
DROP TABLE IF EXISTS web.reseller_sessions, web.reseller_accounts, web.resellers;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.dg_list(uuid), web.dg_create(uuid, text, text, text, numeric, int, text, int) TO web_rt;
