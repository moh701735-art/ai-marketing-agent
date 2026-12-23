-- 143_web_reseller_link.sql : (v153) الوكيل يربط وكالاته (تفويض تيك توك) بنفسه: حتى max_agencies وكالة، كل وكالة حتى max_agency_accounts حساب، USD/IQD.
-- الحسابات تنربط على حساب المالك (نفس عامل الربط)، والعامل وحده يخصّصها للوكيل (rs_link_assign) ويسجّل أصلها بـweb.reseller_linked، فالوكيل ما يقدر
-- يستلم حساب مربوط أصلاً (التفويض وحده ما يكفي). كل دوال الوكيل تأخذ reseller_id من جلسته. idempotent. التراجع: 143_web_reseller_link_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.resellers ADD COLUMN IF NOT EXISTS max_agencies int NOT NULL DEFAULT 10 CHECK (max_agencies BETWEEN 1 AND 30);
ALTER TABLE web.resellers ADD COLUMN IF NOT EXISTS max_agency_accounts int NOT NULL DEFAULT 30 CHECK (max_agency_accounts BETWEEN 1 AND 100);
ALTER TABLE web.link_states ADD COLUMN IF NOT EXISTS reseller_id uuid REFERENCES web.resellers(reseller_id) ON DELETE CASCADE;
ALTER TABLE web.link_states ADD COLUMN IF NOT EXISTS agency text CHECK (agency IS NULL OR char_length(agency) BETWEEN 1 AND 40);
ALTER TABLE web.link_requests ADD COLUMN IF NOT EXISTS reseller_id uuid REFERENCES web.resellers(reseller_id) ON DELETE SET NULL;
ALTER TABLE web.link_requests ADD COLUMN IF NOT EXISTS agency text CHECK (agency IS NULL OR char_length(agency) BETWEEN 1 AND 40);
CREATE INDEX IF NOT EXISTS web_link_requests_rs_idx ON web.link_requests (reseller_id, created_at DESC) WHERE reseller_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS web.reseller_linked (
  owner_user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  reseller_id uuid NOT NULL REFERENCES web.resellers(reseller_id) ON DELETE CASCADE,
  agency text NOT NULL CHECK (char_length(agency) BETWEEN 1 AND 40),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_user_id, ad_account));
REVOKE ALL ON web.reseller_linked FROM PUBLIC;

-- المالك: حدود الوكالات لوكيله
CREATE OR REPLACE FUNCTION web.rs_set_limits(p_user uuid, p_id uuid, p_agencies int, p_accounts int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_agencies IS NULL OR p_agencies NOT BETWEEN 1 AND 30 OR p_accounts IS NULL OR p_accounts NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.resellers r SET max_agencies = p_agencies, max_agency_accounts = p_accounts
   WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  RETURN FOUND;
END $$;

-- قائمة المالك: نفس rs_list + الحدود وعدد الوكالات
CREATE OR REPLACE FUNCTION web.rs_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at'), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('reseller_id', r.reseller_id, 'name', r.name, 'city', r.city, 'max_advertisers', r.max_advertisers, 'max_allow_usd', r.max_allow_usd,
           'max_agencies', r.max_agencies, 'max_agency_accounts', r.max_agency_accounts,
           'agencies', (SELECT count(DISTINCT a.agency) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id AND a.agency IS NOT NULL),
           'accounts', (SELECT coalesce(jsonb_agg(a.ad_account ORDER BY a.ad_account), '[]'::jsonb) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id),
           'has_pwd', r.pwd IS NOT NULL, 'revoked', r.revoked_at IS NOT NULL, 'last_seen_at', r.last_seen_at, 'uses', r.uses, 'created_at', r.created_at, 'totals', web.rs_totals(r.reseller_id)) AS x
    FROM web.resellers r JOIN web.users u ON u.user_id = r.owner_user_id AND u.status = 'active' WHERE r.owner_user_id = p_user ORDER BY r.created_at LIMIT 50) s $$;

-- الوكيل: يبدأ ربط وكالة (يسجّل state باسم الوكالة). يفحص السعة والتكرار.
CREATE OR REPLACE FUNCTION web.rs_link_state_new(p_rs uuid, p_hash text, p_agency text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE r web.resellers; v_ag text := btrim(coalesce(p_agency, ''));
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF p_hash !~ '^[0-9a-f]{64}$' OR char_length(v_ag) NOT BETWEEN 1 AND 40 OR v_ag ~ '[|<>[:cntrl:]]' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs;
  IF EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND lower(agency) = lower(v_ag)) THEN RAISE EXCEPTION 'agency_exists' USING ERRCODE = '23505'; END IF;
  IF (SELECT count(DISTINCT agency) FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency IS NOT NULL) >= r.max_agencies THEN RAISE EXCEPTION 'agency_limit' USING ERRCODE = '54000'; END IF;
  IF EXISTS (SELECT 1 FROM web.link_requests WHERE reseller_id = p_rs AND status IN ('pending','processing') AND created_at > now() - interval '15 minutes') THEN RAISE EXCEPTION 'request_in_progress' USING ERRCODE = '55000'; END IF;
  DELETE FROM web.link_states WHERE expires_at < now() - interval '1 day';
  DELETE FROM web.link_states WHERE reseller_id = p_rs AND used_at IS NULL;
  INSERT INTO web.link_states (state_hash, user_id, expires_at, platform, reseller_id, agency) VALUES (p_hash, r.owner_user_id, now() + interval '15 minutes', 'tiktok', p_rs, v_ag);
END $$;

-- الوكيل: عودة تيك توك بالكود (callback). ينشئ طلب ربط باسم المالك + الوكيل + الوكالة.
CREATE OR REPLACE FUNCTION web.rs_link_begin(p_rs uuid, p_state_hash text, p_code text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_owner uuid; v_ag text; v_tid uuid; v_req uuid;
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  UPDATE web.link_states SET used_at = now() WHERE state_hash = p_state_hash AND reseller_id = p_rs AND platform = 'tiktok' AND used_at IS NULL AND expires_at > now() RETURNING user_id, agency INTO v_owner, v_ag;
  IF NOT FOUND THEN RAISE EXCEPTION 'state_invalid' USING ERRCODE = '28000'; END IF;
  SELECT tenant_id INTO v_tid FROM web.users WHERE user_id = v_owner AND status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF EXISTS (SELECT 1 FROM web.link_requests WHERE reseller_id = p_rs AND status IN ('pending','processing') AND created_at > now() - interval '15 minutes') THEN RAISE EXCEPTION 'request_in_progress' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.link_requests (user_id, tenant_id, platform, auth_code, reseller_id, agency) VALUES (v_owner, v_tid, 'tiktok', p_code, p_rs, v_ag) RETURNING req_id INTO v_req;
  RETURN jsonb_build_object('req_id', v_req);
END $$;

-- الوكيل: معلومات صفحة الوكالات (الحدود + آخر طلب ربط)
CREATE OR REPLACE FUNCTION web.rs_agency_info(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.rs_active(p_rs) THEN (
    SELECT jsonb_build_object('max_agencies', r.max_agencies, 'max_agency_accounts', r.max_agency_accounts,
      'agencies', (SELECT count(DISTINCT a.agency) FROM web.reseller_accounts a WHERE a.reseller_id = r.reseller_id AND a.agency IS NOT NULL),
      'last', (SELECT jsonb_build_object('status', q.status, 'message', q.message, 'agency', q.agency, 'created_at', q.created_at) FROM web.link_requests q WHERE q.reseller_id = r.reseller_id ORDER BY q.created_at DESC LIMIT 1))
    FROM web.resellers r WHERE r.reseller_id = p_rs) ELSE '{}'::jsonb END $$;

-- الوكيل: يشيل وكالة من موقعه (يحرّر السعة). مرفوض لو عليها معلنون غير ملغيين. الحسابات تبقى مربوطة عند المالك.
CREATE OR REPLACE FUNCTION web.rs_agency_remove(p_rs uuid, p_agency text) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF EXISTS (SELECT 1 FROM web.delegates d JOIN web.reseller_accounts a ON a.reseller_id = d.reseller_id AND a.ad_account = d.ad_account
              WHERE d.reseller_id = p_rs AND a.agency = p_agency AND d.revoked_at IS NULL) THEN RAISE EXCEPTION 'agency_busy' USING ERRCODE = '55000'; END IF;
  DELETE FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency = p_agency; GET DIAGNOSTICS n = ROW_COUNT; RETURN n;
END $$;

-- العامل فقط (postgres): تخصيص الحسابات المربوطة للوكيل. p_only_linked = إعادة تفويض (نخصّص فقط اللي أصله مسجّل لهذا الوكيل).
-- يرجع عدد الحسابات المخصّصة. السعة: max_agency_accounts لكل وكالة، max_agencies لعدد الوكالات.
CREATE OR REPLACE FUNCTION web.rs_link_assign(p_owner uuid, p_rs uuid, p_agency text, p_accounts text[], p_only_linked boolean) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_ag text := btrim(coalesce(p_agency, '')); a text; n int := 0; room int; v_name text;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND owner_user_id = p_owner AND revoked_at IS NULL;
  IF NOT FOUND THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_ag) NOT BETWEEN 1 AND 40 OR v_ag ~ '[|<>[:cntrl:]]' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT p_only_linked AND NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency = v_ag)
     AND (SELECT count(DISTINCT agency) FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency IS NOT NULL) >= r.max_agencies THEN RAISE EXCEPTION 'agency_limit' USING ERRCODE = '54000'; END IF;
  FOREACH a IN ARRAY coalesce(p_accounts, ARRAY[]::text[]) LOOP
    IF a !~ '^[0-9]{5,25}$' THEN CONTINUE; END IF;
    IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_owner)) x WHERE x.platform::text = 'tiktok' AND x.external_id = a AND x.enabled) THEN CONTINUE; END IF;
    v_name := v_ag;
    IF p_only_linked THEN
      SELECT l.agency INTO v_name FROM web.reseller_linked l WHERE l.owner_user_id = p_owner AND l.ad_account = a AND l.reseller_id = p_rs;
      IF v_name IS NULL THEN CONTINUE; END IF;
    END IF;
    IF EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = a) THEN CONTINUE; END IF;
    IF EXISTS (SELECT 1 FROM web.reseller_linked l WHERE l.owner_user_id = p_owner AND l.ad_account = a AND l.reseller_id <> p_rs) THEN CONTINUE; END IF;      -- أصله وكيل ثاني
    SELECT r.max_agency_accounts - count(*) INTO room FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency = v_name;
    IF room <= 0 THEN CONTINUE; END IF;
    INSERT INTO web.reseller_accounts (reseller_id, ad_account, agency) VALUES (p_rs, a, v_name);
    INSERT INTO web.reseller_linked (owner_user_id, ad_account, reseller_id, agency) VALUES (p_owner, a, p_rs, v_name) ON CONFLICT (owner_user_id, ad_account) DO NOTHING;
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.rs_set_limits(uuid, uuid, int, int)', 'web.rs_list(uuid)', 'web.rs_link_state_new(uuid, text, text)', 'web.rs_link_begin(uuid, text, text)', 'web.rs_agency_info(uuid)',
                           'web.rs_agency_remove(uuid, text)', 'web.rs_link_assign(uuid, uuid, text, text[], boolean)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_set_limits(uuid, uuid, int, int), web.rs_list(uuid), web.rs_link_state_new(uuid, text, text), web.rs_link_begin(uuid, text, text), web.rs_agency_info(uuid), web.rs_agency_remove(uuid, text) TO web_rt;
