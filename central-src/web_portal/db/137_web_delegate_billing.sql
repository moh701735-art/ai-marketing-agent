-- 137_web_delegate_billing.sql : (v142) «معلن على الحسابات الإعلانية» (كان «الوكيل»): (1) حد رفع يومي لكل معلن (يوم بغداد)،
-- (2) مسح المعلن نهائياً بأي وقت، (3) رسم شهري لكل معلن يُخصم من محفظة صاحب الحساب (مسبقة الدفع؛ الشحن بطلب + موافقة المدير).
-- الرسم مطفأ افتراضياً (web.billing_cfg.fee_on=false)؛ المعلنون الموجودون قبل التشغيل معفيون (fee_exempt) ولا ينتهون بسببه.
-- الانتهاء بالرسم = expires_at نفسه (كل دوال الوصول تفحصه أصلاً) فلا تغيير بدوال الجلسات. idempotent. التراجع: 137_web_delegate_billing_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS daily_limit int NOT NULL DEFAULT 3 CHECK (daily_limit BETWEEN 1 AND 50);
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS fee_exempt boolean NOT NULL DEFAULT false;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS auto_renew boolean NOT NULL DEFAULT true;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS fee_notified_at timestamptz;
DO $m$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'web' AND table_name = 'billing_cfg') THEN
    UPDATE web.delegates SET fee_exempt = true, daily_limit = 50;      -- مرة وحدة: الموجودون قبل الميزة بلا رسم ولا تقييد يومي جديد
  END IF;
END $m$;
CREATE TABLE IF NOT EXISTS web.billing_cfg (id boolean PRIMARY KEY DEFAULT true CHECK (id), fee_on boolean NOT NULL DEFAULT false, fee_usd numeric(6,2) NOT NULL DEFAULT 1.00 CHECK (fee_usd BETWEEN 0 AND 100), period_days int NOT NULL DEFAULT 30 CHECK (period_days BETWEEN 1 AND 366));
INSERT INTO web.billing_cfg (id) VALUES (true) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS web.wallets (user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE, balance_usd numeric(10,2) NOT NULL DEFAULT 0 CHECK (balance_usd >= 0), updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS web.wallet_tx (id bigserial PRIMARY KEY, user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE, kind text NOT NULL CHECK (kind IN ('topup','dg_fee')),
  amount numeric(10,2) NOT NULL, balance_after numeric(10,2) NOT NULL, note text CHECK (char_length(note) <= 120), created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_wallet_tx_idx ON web.wallet_tx (user_id, id DESC);
CREATE TABLE IF NOT EXISTS web.topup_requests (req_id bigserial PRIMARY KEY, user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE, amount numeric(8,2) NOT NULL CHECK (amount BETWEEN 1 AND 1000),
  note text CHECK (char_length(note) <= 200), status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')), created_at timestamptz NOT NULL DEFAULT now(), decided_at timestamptz, decided_by uuid);
CREATE INDEX IF NOT EXISTS web_topup_req_idx ON web.topup_requests (status, created_at);
REVOKE ALL ON web.billing_cfg, web.wallets, web.wallet_tx, web.topup_requests FROM PUBLIC;

-- عدد رفعات المعلن الفعلية اليوم (يوم بغداد). الفاشلة/المسودات ما تُحسب
CREATE OR REPLACE FUNCTION web.dg_today_used(p_id uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT count(*)::int FROM web.actions a WHERE a.delegate_id = p_id AND a.kind = 'tiktok_launch' AND a.status IN ('confirmed','processing','done')
     AND a.created_at >= (date_trunc('day', now() AT TIME ZONE 'Asia/Baghdad') AT TIME ZONE 'Asia/Baghdad') $$;

-- خصم من المحفظة (داخلي؛ ما يُمنح لـweb_rt). يرجع false لو الرصيد ما يكفي
CREATE OR REPLACE FUNCTION web.wallet_charge(p_user uuid, p_amount numeric, p_note text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_bal numeric;
BEGIN
  IF p_amount IS NULL OR p_amount <= 0 THEN RETURN true; END IF;
  SELECT balance_usd INTO v_bal FROM web.wallets WHERE user_id = p_user FOR UPDATE;
  IF NOT FOUND OR v_bal < p_amount THEN RETURN false; END IF;
  UPDATE web.wallets SET balance_usd = balance_usd - p_amount, updated_at = now() WHERE user_id = p_user;
  INSERT INTO web.wallet_tx (user_id, kind, amount, balance_after, note) VALUES (p_user, 'dg_fee', -p_amount, v_bal - p_amount, left(p_note, 120));
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.wallet_info(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER STABLE SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('balance', coalesce((SELECT balance_usd FROM web.wallets WHERE user_id = p_user), 0), 'fee_on', c.fee_on, 'fee', c.fee_usd, 'period_days', c.period_days,
    'tx', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', t.created_at, 'kind', t.kind, 'amount', t.amount, 'note', t.note) ORDER BY t.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.wallet_tx WHERE user_id = p_user ORDER BY id DESC LIMIT 10) t),
    'pending', (SELECT coalesce(jsonb_agg(jsonb_build_object('req_id', r.req_id, 'amount', r.amount, 'at', r.created_at) ORDER BY r.req_id DESC), '[]'::jsonb) FROM web.topup_requests r WHERE r.user_id = p_user AND r.status = 'pending'))
  FROM web.billing_cfg c WHERE EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') $$;

CREATE OR REPLACE FUNCTION web.topup_request(p_user uuid, p_amount numeric, p_note text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_id bigint;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_amount IS NULL OR p_amount < 1 OR p_amount > 1000 OR char_length(coalesce(p_note, '')) > 200 THEN RAISE EXCEPTION 'topup_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.topup_requests WHERE user_id = p_user AND status = 'pending') >= 3 THEN RAISE EXCEPTION 'topup_limit' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.topup_requests (user_id, amount, note) VALUES (p_user, round(p_amount, 2), nullif(btrim(p_note), '')) RETURNING req_id INTO v_id;
  RETURN jsonb_build_object('req_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.topup_pending(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('req_id', r.req_id, 'email', u.email, 'name', coalesce(u.tenant_name, ''), 'amount', r.amount, 'note', coalesce(r.note, ''), 'at', r.created_at) ORDER BY r.req_id), '[]'::jsonb)
          FROM web.topup_requests r JOIN web.users u ON u.user_id = r.user_id WHERE r.status = 'pending');
END $$;

CREATE OR REPLACE FUNCTION web.topup_decide(p_admin uuid, p_req bigint, p_approve boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE r web.topup_requests; v_bal numeric;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  SELECT * INTO r FROM web.topup_requests WHERE req_id = p_req AND status = 'pending' FOR UPDATE;
  IF NOT FOUND THEN RETURN false; END IF;
  IF p_approve THEN
    INSERT INTO web.wallets (user_id, balance_usd) VALUES (r.user_id, r.amount) ON CONFLICT (user_id) DO UPDATE SET balance_usd = web.wallets.balance_usd + EXCLUDED.balance_usd, updated_at = now() RETURNING balance_usd INTO v_bal;
    INSERT INTO web.wallet_tx (user_id, kind, amount, balance_after, note) VALUES (r.user_id, 'topup', r.amount, v_bal, 'شحن #' || r.req_id);
  END IF;
  UPDATE web.topup_requests SET status = CASE WHEN p_approve THEN 'approved' ELSE 'rejected' END, decided_at = now(), decided_by = p_admin WHERE req_id = p_req;
  RETURN true;
END $$;

-- ===== إنشاء/تعديل/مسح/تجديد =====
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
CREATE OR REPLACE FUNCTION web.dg_create(p_user uuid, p_label text, p_account text, p_role text, p_allow numeric, p_days int, p_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ SELECT web.dg_create(p_user, p_label, p_account, p_role, p_allow, p_days, p_hash, 3) $$;

CREATE OR REPLACE FUNCTION web.dg_update(p_user uuid, p_id uuid, p_role text, p_allow numeric, p_days int, p_daily int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_role NOT IN ('viewer','admin') OR p_allow IS NULL OR p_allow < 0 OR p_allow > 100000 OR (p_days IS NOT NULL AND p_days NOT BETWEEN 0 AND 365) OR (p_daily IS NOT NULL AND p_daily NOT BETWEEN 1 AND 50) THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET role = p_role, allowance_usd = CASE WHEN p_role = 'viewer' THEN 0 ELSE p_allow END, daily_limit = coalesce(p_daily, d.daily_limit),
         expires_at = CASE WHEN NOT d.fee_exempt OR p_days IS NULL THEN d.expires_at WHEN p_days = 0 THEN NULL ELSE now() + make_interval(days => p_days) END      -- المدفوع: الانتهاء بالتجديد فقط
   WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND d.revoked_at IS NULL AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  IF NOT FOUND THEN RETURN false; END IF;
  PERFORM web.dg_log(p_id, 'updated', p_role || ' ' || p_allow::text);
  RETURN true;
END $$;
CREATE OR REPLACE FUNCTION web.dg_update(p_user uuid, p_id uuid, p_role text, p_allow numeric, p_days int) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ SELECT web.dg_update(p_user, p_id, p_role, p_allow, p_days, NULL::int) $$;

CREATE OR REPLACE FUNCTION web.dg_delete(p_user uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  DELETE FROM web.delegates d WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  RETURN FOUND;
END $$;

CREATE OR REPLACE FUNCTION web.dg_renew(p_user uuid, p_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE d web.delegates; c web.billing_cfg;
BEGIN
  SELECT * INTO c FROM web.billing_cfg;
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id AND owner_user_id = p_user AND revoked_at IS NULL FOR UPDATE;
  IF NOT FOUND THEN RETURN NULL; END IF;
  IF d.fee_exempt OR NOT c.fee_on OR c.fee_usd <= 0 THEN RETURN jsonb_build_object('exempt', true); END IF;
  IF NOT web.wallet_charge(p_user, c.fee_usd, 'تجديد معلن: ' || left(d.label, 60)) THEN RAISE EXCEPTION 'wallet_low' USING ERRCODE = '54000'; END IF;
  UPDATE web.delegates SET expires_at = greatest(coalesce(expires_at, now()), now()) + make_interval(days => c.period_days), fee_notified_at = NULL WHERE delegate_id = p_id;
  PERFORM web.dg_log(p_id, 'renewed', c.fee_usd::text || '$');
  RETURN jsonb_build_object('renewed', true);
END $$;

CREATE OR REPLACE FUNCTION web.dg_autorenew() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.billing_cfg; d web.delegates; v_out jsonb := '[]'::jsonb;
BEGIN
  SELECT * INTO c FROM web.billing_cfg;
  IF NOT c.fee_on OR c.fee_usd <= 0 THEN RETURN v_out; END IF;
  FOR d IN SELECT x.* FROM web.delegates x JOIN web.users u ON u.user_id = x.owner_user_id AND u.status = 'active'
            WHERE NOT x.fee_exempt AND x.revoked_at IS NULL AND x.auto_renew AND x.expires_at IS NOT NULL AND x.expires_at < now() + interval '1 day' AND x.expires_at > now() - interval '7 days'
            ORDER BY x.expires_at LIMIT 200 FOR UPDATE OF x SKIP LOCKED LOOP
    IF web.wallet_charge(d.owner_user_id, c.fee_usd, 'تجديد معلن: ' || left(d.label, 60)) THEN
      UPDATE web.delegates SET expires_at = greatest(expires_at, now()) + make_interval(days => c.period_days), fee_notified_at = NULL WHERE delegate_id = d.delegate_id;
      PERFORM web.dg_log(d.delegate_id, 'renewed', c.fee_usd::text || '$');
      v_out := v_out || jsonb_build_object('user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'label', d.label, 'kind', 'renewed', 'fee', c.fee_usd);
    ELSIF d.fee_notified_at IS NULL THEN
      UPDATE web.delegates SET fee_notified_at = now() WHERE delegate_id = d.delegate_id;
      v_out := v_out || jsonb_build_object('user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'label', d.label, 'kind', 'low', 'fee', c.fee_usd);
    END IF;
  END LOOP;
  RETURN v_out;
END $$;

-- ===== القائمة + الحد اليومي بالرفع =====
CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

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

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_today_used(uuid)', 'web.wallet_charge(uuid, numeric, text)', 'web.wallet_info(uuid)', 'web.topup_request(uuid, numeric, text)', 'web.topup_pending(uuid)', 'web.topup_decide(uuid, bigint, boolean)',
    'web.dg_create(uuid, text, text, text, numeric, int, text, int)', 'web.dg_create(uuid, text, text, text, numeric, int, text)', 'web.dg_update(uuid, uuid, text, numeric, int, int)', 'web.dg_update(uuid, uuid, text, numeric, int)',
    'web.dg_delete(uuid, uuid)', 'web.dg_renew(uuid, uuid)', 'web.dg_autorenew()', 'web.dg_list(uuid)', 'web.dg_action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text)', 'web.dg_action_confirm(uuid, uuid, text)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.dg_today_used(uuid), web.wallet_info(uuid), web.topup_request(uuid, numeric, text), web.topup_pending(uuid), web.topup_decide(uuid, bigint, boolean),
  web.dg_create(uuid, text, text, text, numeric, int, text, int), web.dg_create(uuid, text, text, text, numeric, int, text), web.dg_update(uuid, uuid, text, numeric, int, int), web.dg_update(uuid, uuid, text, numeric, int),
  web.dg_delete(uuid, uuid), web.dg_renew(uuid, uuid), web.dg_list(uuid), web.dg_action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.dg_action_confirm(uuid, uuid, text) TO web_rt;
