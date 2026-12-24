-- 149_web_rs_nocap.sql : (v157) رفع الوكيل المباشر بلا سقف رصيد: ميزانية الحملة تنقبل حتى لو أكبر من رصيد الوكالة المقروء (الصرف الفعلي يتحدّد برصيد الوكالة الحقيقي بتيك توك وينوقف لما يخلص). رصيد الحساب المقروء غالباً 0 لأن الرصيد على مستوى الـBusiness Center. يبقى: حد 50 رفعة/24 ساعة، وسقف الحملة الواحدة (web.actions.usd_total ≤ 300)، وتخصيص الحساب للوكيل. idempotent. التراجع: 149_web_rs_nocap_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_action_create(p_rs uuid, p_account text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_r jsonb;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = p_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  IF p_usd IS NULL OR p_usd <= 0 THEN RAISE EXCEPTION 'rs_balance' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE reseller_id = p_rs AND kind = 'tiktok_launch' AND created_at > now() - interval '24 hours') >= 50 THEN RAISE EXCEPTION 'rs_daily' USING ERRCODE = '54000'; END IF;
  v_r := web.action_create(r.owner_user_id, p_account, 'tiktok_launch', p_params, p_card, p_usd, p_cur, p_idem, p_confirm_hash);
  UPDATE web.actions SET reseller_id = p_rs WHERE action_id = (v_r->>'action_id')::uuid;
  RETURN v_r;
END $$;

CREATE OR REPLACE FUNCTION web.rs_action_confirm(p_rs uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; a web.actions;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND OR NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  SELECT * INTO a FROM web.actions WHERE action_id = p_action AND reseller_id = p_rs AND kind = 'tiktok_launch';
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = a.ad_account) THEN RAISE EXCEPTION 'rs_account' USING ERRCODE = '42501'; END IF;
  RETURN web.action_confirm(r.owner_user_id, p_action, p_confirm_hash);
END $$;

RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_action_create(uuid, text, jsonb, jsonb, numeric, text, text, text), web.rs_action_confirm(uuid, uuid, text) TO web_rt;
