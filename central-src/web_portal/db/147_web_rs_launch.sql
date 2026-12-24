-- 147_web_rs_launch.sql : (v155) الوكيل يرفع حملات مباشرة من وكالاته (حساباته المخصّصة) بسقف رصيد الوكالة المخزّن (web.reseller_accounts.bal) مطروحاً منه ما رفعه ولم يظهر بالرصيد بعد. بدون معلن وسيط. الرصيد مجهول/قديم/بعملة غير عملة الحملة = رفض صريح. حد 50 رفعة/24 ساعة للوكيل. idempotent. التراجع: 147_web_rs_launch_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS reseller_id uuid;
CREATE INDEX IF NOT EXISTS web_actions_reseller_idx ON web.actions (reseller_id, created_at DESC) WHERE reseller_id IS NOT NULL;

-- المتاح للرفع على حساب وكيل: الرصيد المقروء (≤3 ساعات، نفس عملة الحملة) − ما رفعه الوكيل بعد وقت القراءة. NULL = مجهول (يُرفض).
CREATE OR REPLACE FUNCTION web.rs_avail(p_rs uuid, p_account text, p_cur text, p_except uuid) RETURNS numeric
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE a web.reseller_accounts; v_bal numeric; v_used numeric;
BEGIN
  SELECT * INTO a FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = p_account;
  IF NOT FOUND OR a.bal IS NULL OR a.bal_at IS NULL OR a.bal_at < now() - interval '3 hours' THEN RETURN NULL; END IF;
  IF upper(coalesce(a.bal->>'currency', 'USD')) <> upper(p_cur) THEN RETURN NULL; END IF;
  BEGIN v_bal := (a.bal->>'balance')::numeric; EXCEPTION WHEN OTHERS THEN RETURN NULL; END;
  IF v_bal IS NULL THEN RETURN NULL; END IF;
  SELECT coalesce(sum(x.usd_total), 0) INTO v_used FROM web.actions x
   WHERE x.reseller_id = p_rs AND x.ad_account = p_account AND x.kind = 'tiktok_launch' AND x.created_at > a.bal_at
     AND (p_except IS NULL OR x.action_id <> p_except)
     AND (x.status IN ('confirmed','processing','done') OR (x.status = 'draft' AND x.expires_at > now()));
  RETURN v_bal - v_used;
END $$;

CREATE OR REPLACE FUNCTION web.rs_action_create(p_rs uuid, p_account text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_av numeric; v_r jsonb;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = p_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  IF p_usd IS NULL OR p_usd <= 0 THEN RAISE EXCEPTION 'rs_balance' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE reseller_id = p_rs AND kind = 'tiktok_launch' AND created_at > now() - interval '24 hours') >= 50 THEN RAISE EXCEPTION 'rs_daily' USING ERRCODE = '54000'; END IF;
  v_av := web.rs_avail(p_rs, p_account, p_cur, NULL);
  IF v_av IS NULL THEN RAISE EXCEPTION 'rs_bal_unknown' USING ERRCODE = '54000'; END IF;
  IF p_usd > v_av THEN RAISE EXCEPTION 'rs_balance' USING ERRCODE = '54000'; END IF;
  v_r := web.action_create(r.owner_user_id, p_account, 'tiktok_launch', p_params, p_card, p_usd, p_cur, p_idem, p_confirm_hash);
  UPDATE web.actions SET reseller_id = p_rs WHERE action_id = (v_r->>'action_id')::uuid;
  RETURN v_r;
END $$;

CREATE OR REPLACE FUNCTION web.rs_action_confirm(p_rs uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; a web.actions; v_av numeric;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  SELECT * INTO a FROM web.actions WHERE action_id = p_action AND reseller_id = p_rs AND kind = 'tiktok_launch';
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = a.ad_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  IF a.status = 'draft' THEN
    v_av := web.rs_avail(p_rs, a.ad_account, a.currency, p_action);
    IF v_av IS NULL THEN RAISE EXCEPTION 'rs_bal_unknown' USING ERRCODE = '54000'; END IF;
    IF a.usd_total > v_av THEN RAISE EXCEPTION 'rs_balance' USING ERRCODE = '54000'; END IF;
  END IF;
  RETURN web.action_confirm(r.owner_user_id, p_action, p_confirm_hash);
END $$;

CREATE OR REPLACE FUNCTION web.rs_action_get(p_rs uuid, p_action uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'ad_account', a.ad_account, 'currency', a.currency, 'status', a.status, 'message', a.message, 'result', a.result, 'card', a.card,
                            'usd_total', a.usd_total, 'created_at', a.created_at, 'expires_at', a.expires_at,
                            'agency', (SELECT g.agency FROM web.reseller_accounts g WHERE g.reseller_id = p_rs AND g.ad_account = a.ad_account))
  FROM web.actions a WHERE a.action_id = p_action AND a.reseller_id = p_rs AND web.rs_active(p_rs) $$;

CREATE OR REPLACE FUNCTION web.rs_actions(p_rs uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'status', a.status, 'message', left(coalesce(a.message, ''), 200), 'usd_total', a.usd_total, 'currency', a.currency, 'created_at', a.created_at,
           'ad_account', a.ad_account, 'agency', (SELECT g.agency FROM web.reseller_accounts g WHERE g.reseller_id = p_rs AND g.ad_account = a.ad_account),
           'name', coalesce(a.params->>'campaign_name', a.params->>'name')) AS x
    FROM web.actions a WHERE a.reseller_id = p_rs AND a.status <> 'draft' AND web.rs_active(p_rs) ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 100)) s $$;

CREATE OR REPLACE FUNCTION web.rs_read_request(p_rs uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','pages','pixels','interests') THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  IF p_kind <> 'interests' AND NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = p_key) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  RETURN web.read_request(r.owner_user_id, p_kind, p_key, p_ttl);
END $$;

CREATE OR REPLACE FUNCTION web.rs_read_get(p_rs uuid, p_read uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v jsonb;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RETURN NULL; END IF;
  v := web.read_get(r.owner_user_id, p_read);
  IF v IS NULL OR (v->>'kind') NOT IN ('campaigns','pages','pixels','interests') THEN RETURN NULL; END IF;
  RETURN v;
END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_avail(uuid, text, text, uuid)', 'web.rs_action_create(uuid, text, jsonb, jsonb, numeric, text, text, text)', 'web.rs_action_confirm(uuid, uuid, text)', 'web.rs_action_get(uuid, uuid)', 'web.rs_actions(uuid, int)', 'web.rs_read_request(uuid, text, text, int)', 'web.rs_read_get(uuid, uuid)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_avail(uuid, text, text, uuid), web.rs_action_create(uuid, text, jsonb, jsonb, numeric, text, text, text), web.rs_action_confirm(uuid, uuid, text), web.rs_action_get(uuid, uuid), web.rs_actions(uuid, int), web.rs_read_request(uuid, text, text, int), web.rs_read_get(uuid, uuid) TO web_rt;
