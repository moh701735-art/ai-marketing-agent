-- 130_web_launch_throughput.sql : (v113) رفع حملات بكثافة بلا حواجز تعيق: حد المسودات 60/دقيقة و3000/يوم لكل مستخدم (كان 10/ساعة)، وقفل «رفعة وحدة بنفس الوقت» صار للتجربة المجانية فقط،
-- وسقف الصرف اليومي للمشترك 5000$ (قابل للتعديل لكل عميل بـfeatures.daily_cap_usd؛ التجربة 100$). نفس جسم web.action_create (84) وweb.action_confirm (128) حرفياً إلا هذه الأسطر. idempotent. التراجع: 130_web_launch_throughput_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.action_create(p_user uuid, p_account text, p_kind text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_ctx text; v_id uuid;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  v_ctx := web.user_ctx(p_user);
  IF p_usd > 50 AND web.is_trial(p_user) THEN RAISE EXCEPTION 'trial_cap' USING ERRCODE = '54000'; END IF;
  IF p_kind NOT IN ('tiktok_launch','meta_launch','snap_launch') THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(v_ctx) a WHERE a.platform::text = CASE p_kind WHEN 'meta_launch' THEN 'meta' WHEN 'snap_launch' THEN 'snapchat' ELSE 'tiktok' END AND a.external_id = p_account AND a.enabled AND upper(a.currency) = upper(p_cur)) THEN
    RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE user_id = p_user AND kind <> 'campaign_status' AND created_at > now() - interval '1 minute') >= 60 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE user_id = p_user AND kind <> 'campaign_status' AND created_at > now() - interval '24 hours') >= 3000 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF web.is_trial(p_user) AND EXISTS (SELECT 1 FROM web.actions WHERE tenant_id = v_tid AND kind <> 'campaign_status' AND status IN ('confirmed','processing') AND updated_at > now() - interval '20 minutes') THEN RAISE EXCEPTION 'action_in_progress' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, expires_at)
  VALUES (p_user, v_tid, p_kind, p_account, upper(p_cur), p_params, p_card, p_usd, p_idem, p_confirm_hash, now() + interval '15 minutes') RETURNING action_id INTO v_id;
  RETURN jsonb_build_object('action_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.action_confirm(p_user uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_usd numeric; v_sum numeric; v_cap numeric := 5000; v_ov numeric; v_kind text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF NOT web.launch_enabled(p_user) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  SELECT a.usd_total, a.kind INTO v_usd, v_kind FROM web.actions a WHERE a.action_id = p_action AND a.user_id = p_user AND a.status = 'draft' AND a.expires_at > now() AND a.confirm_hash = p_confirm_hash;
  IF v_usd IS NULL THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  SELECT coalesce(sum(a.usd_total), 0) INTO v_sum FROM web.actions a WHERE a.tenant_id = v_tid AND a.status IN ('confirmed','processing','done') AND a.updated_at > now() - interval '24 hours';
  IF web.is_trial(p_user) THEN v_cap := 100;
  ELSE      -- سقف خاص بالعميل (features.daily_cap_usd، من ctl set-daily-cap)؛ غير صالح/خارج 100..200000 يُتجاهل
    BEGIN v_ov := (api.readiness_facts(web.user_ctx(p_user))->'features'->>'daily_cap_usd')::numeric; EXCEPTION WHEN OTHERS THEN v_ov := NULL; END;
    IF v_ov IS NOT NULL AND v_ov BETWEEN 100 AND 200000 THEN v_cap := v_ov; END IF;
  END IF;
  IF v_sum + v_usd > v_cap THEN RAISE EXCEPTION 'daily_cap' USING ERRCODE = '54000'; END IF;
  IF v_kind <> 'campaign_status' AND web.is_trial(p_user) AND EXISTS (SELECT 1 FROM web.actions WHERE tenant_id = v_tid AND kind <> 'campaign_status' AND action_id <> p_action AND status IN ('confirmed','processing') AND updated_at > now() - interval '20 minutes') THEN RAISE EXCEPTION 'action_in_progress' USING ERRCODE = '55000'; END IF;
  UPDATE web.actions SET status = 'confirmed', updated_at = now() WHERE action_id = p_action AND user_id = p_user AND status = 'draft' AND expires_at > now() AND confirm_hash = p_confirm_hash;
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  RETURN jsonb_build_object('action_id', p_action, 'status', 'confirmed');
END $$;

ALTER FUNCTION web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.action_confirm(uuid, uuid, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.action_confirm(uuid, uuid, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.action_confirm(uuid, uuid, text) TO web_rt;
