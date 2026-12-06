-- 97_web_bc_balance.sql : رصيد الـBusiness Center («الوكالة») لقائمة الموقع. نوع قراءة جديد «bcbalance» (مفتاحه ثابت 'bc') + web.bc_configured(uid): هل عند عميل المستخدم bc_id مضبوط (api.fund_settings، نفس مصدر أمر /bcbalance بتليجرام).
-- القراءة نفسها (tiktok.read_bc_balance، قراءة فقط) ينفذها العامل. فقط مخطط web. يُطبَّق بعد 96. التراجع: 97_web_bc_balance_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos','pixels'));

CREATE OR REPLACE FUNCTION web.read_request(p_user uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_key text := btrim(coalesce(p_key, '')); v_id uuid; v_st text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','interests','pages','balance','bcbalance','menubal') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind = 'bcbalance' THEN v_key := 'bc'; ELSIF v_key = 'bc' THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind = 'bcbalance' THEN NULL;
  ELSIF p_kind IN ('campaigns','pages','balance') THEN
    IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.external_id = v_key
                   AND ((a.platform::text = 'tiktok' AND v_key ~ '^[0-9]{5,25}$') OR (p_kind = 'balance' AND a.platform::text = 'meta' AND v_key ~ '^act_[0-9]{5,25}$'))) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSE
    v_key := lower(regexp_replace(v_key, '[[:cntrl:]]+', ' ', 'g'));
    IF char_length(v_key) < 2 OR char_length(v_key) > 40 THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  END IF;
  SELECT r.read_id, r.status INTO v_id, v_st FROM web.reads r WHERE r.user_id = p_user AND r.kind = p_kind AND r.key = v_key
     AND ((r.status = 'done' AND r.updated_at > now() - make_interval(secs => greatest(p_ttl, 0))) OR (r.status IN ('pending','processing') AND r.created_at > now() - interval '2 minutes')) ORDER BY r.created_at DESC LIMIT 1;
  IF v_id IS NOT NULL THEN RETURN jsonb_build_object('read_id', v_id, 'status', v_st, 'reused', true); END IF;
  DELETE FROM web.reads WHERE user_id = p_user AND created_at < now() - interval '2 days';
  IF (SELECT count(*) FROM web.reads WHERE user_id = p_user AND created_at > now() - interval '10 minutes') >= 30 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.reads (user_id, tenant_id, kind, key) VALUES (p_user, v_tid, p_kind, v_key) RETURNING read_id INTO v_id;
  RETURN jsonb_build_object('read_id', v_id, 'status', 'pending', 'reused', false);
END $$;
ALTER FUNCTION web.read_request(uuid, text, text, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.read_request(uuid, text, text, int) FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.bc_configured(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_ctx text; v boolean;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN false; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN false; END IF;
  BEGIN
    SELECT (nullif(btrim(f.bc_id::text), '') IS NOT NULL AND btrim(f.bc_id::text) ~ '^[0-9]{5,25}$') INTO v FROM api.fund_settings(v_ctx) f LIMIT 1;
  EXCEPTION WHEN OTHERS THEN RETURN false;
  END;
  RETURN coalesce(v, false);
END $$;
ALTER FUNCTION web.bc_configured(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.bc_configured(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.read_request(uuid, text, text, int), web.bc_configured(uuid) TO web_rt;
