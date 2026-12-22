-- تراجع 138: يرجّع دوال 137/133 ويشيل العمودين والدوال الجديدة.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.dg_stat_targets(), web.dg_stat_save(uuid, jsonb, boolean);
CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

CREATE OR REPLACE FUNCTION web.dg_session_get(p_session_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('delegate_id', d.delegate_id, 'owner_user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'ad_account', d.ad_account, 'label', d.label, 'role', d.role,
         'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id), 'has_pwd', d.pwd IS NOT NULL, 'owner_name', coalesce(u.tenant_name, ''))
  FROM web.delegate_sessions s JOIN web.delegates d ON d.delegate_id = s.delegate_id JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active'
  WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now()) $$;

CREATE OR REPLACE FUNCTION web.dg_action_create(p_id uuid, p_account text, p_kind text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v_r jsonb;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF d.role <> 'admin' THEN RAISE EXCEPTION 'dg_role' USING ERRCODE = '42501'; END IF;
  IF p_kind <> 'tiktok_launch' OR p_account IS DISTINCT FROM d.ad_account THEN RAISE EXCEPTION 'dg_account' USING ERRCODE = '42501'; END IF;
  IF p_usd IS NULL OR p_usd > d.allowance_usd - web.dg_spent(p_id) THEN RAISE EXCEPTION 'dg_allowance' USING ERRCODE = '54000'; END IF;
  IF web.dg_today_used(p_id) >= d.daily_limit THEN RAISE EXCEPTION 'dg_daily_limit' USING ERRCODE = '54000'; END IF;
  v_r := web.action_create(d.owner_user_id, d.ad_account, 'tiktok_launch', p_params, p_card, p_usd, p_cur, p_idem, p_confirm_hash);
  UPDATE web.actions SET delegate_id = p_id WHERE action_id = (v_r->>'action_id')::uuid;
  PERFORM web.dg_log(p_id, 'launch_draft', p_usd::text || '$');
  RETURN v_r;
END $$;

CREATE OR REPLACE FUNCTION web.dg_action_confirm(p_id uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; a web.actions; v_r jsonb;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF d.role <> 'admin' THEN RAISE EXCEPTION 'dg_role' USING ERRCODE = '42501'; END IF;
  SELECT * INTO a FROM web.actions WHERE action_id = p_action AND delegate_id = p_id AND kind = 'tiktok_launch' AND ad_account = d.ad_account;
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF a.status = 'draft' AND a.usd_total > d.allowance_usd - web.dg_spent(p_id) THEN RAISE EXCEPTION 'dg_allowance' USING ERRCODE = '54000'; END IF;
  IF a.status = 'draft' AND web.dg_today_used(p_id) >= d.daily_limit THEN RAISE EXCEPTION 'dg_daily_limit' USING ERRCODE = '54000'; END IF;
  v_r := web.action_confirm(d.owner_user_id, p_action, p_confirm_hash);
  PERFORM web.dg_log(p_id, 'launch_confirm', a.usd_total::text || '$');
  RETURN v_r;
END $$;

CREATE OR REPLACE FUNCTION web.dg_status(p_id uuid, p_cid text, p_status text, p_name text, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v_id uuid;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF p_status NOT IN ('PAUSED','ACTIVE') OR p_cid !~ '^[0-9]{5,25}$' OR p_idem !~ '^wa-[0-9a-f]{30}$' OR p_confirm_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF p_status = 'ACTIVE' AND NOT web.launch_enabled(d.owner_user_id) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE delegate_id = p_id AND kind = 'campaign_status' AND created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at, delegate_id)
  VALUES (d.owner_user_id, d.tenant_id, 'campaign_status', d.ad_account, CASE WHEN upper(p_cur) = 'IQD' THEN 'IQD' ELSE 'USD' END,
          jsonb_build_object('platform', 'tiktok', 'campaign_id', p_cid, 'status', p_status, 'name', left(coalesce(p_name, ''), 80), 'delegate', p_id), '[]'::jsonb, 0, p_idem, p_confirm_hash, 'confirmed', now() + interval '15 minutes', p_id)
  RETURNING action_id INTO v_id;
  PERFORM web.dg_log(p_id, CASE WHEN p_status = 'PAUSED' THEN 'pause' ELSE 'resume' END, left(coalesce(p_name, ''), 80));
  RETURN jsonb_build_object('action_id', v_id, 'name', left(coalesce(p_name, ''), 80));
END $$;

ALTER TABLE web.delegates DROP COLUMN IF EXISTS spend_out_at, DROP COLUMN IF EXISTS stat;
RESET ROLE;
