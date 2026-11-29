-- 87_web_platform_links.sql : ربط منصات ثانية (سناب شات الآن، فيسبوك لاحقاً) بنفس نمط تيك توك: الموقع يكتب state + رمز تفويض فقط؛ عامل المضيف يبدّل الرمز ويحفظ التوكن بالخزنة.
-- يُطبَّق بعد 83 (آخر واحدة، يستبدل link_state_new/link_begin/link_status). التراجع: 87_web_platform_links_down.sql (ثم أعد تطبيق 83).
\set ON_ERROR_STOP on
SET ROLE app_owner;

ALTER TABLE web.link_states ADD COLUMN IF NOT EXISTS platform text NOT NULL DEFAULT 'tiktok';
ALTER TABLE web.link_requests DROP CONSTRAINT IF EXISTS link_requests_platform_check;
ALTER TABLE web.link_requests ADD CONSTRAINT link_requests_platform_check CHECK (platform IN ('tiktok','snapchat','meta'));
ALTER TABLE web.link_requests DROP CONSTRAINT IF EXISTS link_requests_auth_code_check;
ALTER TABLE web.link_requests ADD CONSTRAINT link_requests_auth_code_check CHECK (auth_code IS NULL OR (char_length(auth_code) BETWEEN 8 AND 1500 AND auth_code ~ '^[A-Za-z0-9._~+/=-]+$'));      -- (حد التكرار بـregex بوستغرس 255 فقط)

CREATE OR REPLACE FUNCTION web.link_state_new(p_user uuid, p_hash text, p_platform text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_platform NOT IN ('tiktok','snapchat','meta') THEN RAISE EXCEPTION 'bad_platform' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_user AND status = 'active' AND (trial_ends_at IS NULL OR trial_ends_at > now())) THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  DELETE FROM web.link_states WHERE expires_at < now() - interval '1 day';
  INSERT INTO web.link_states (state_hash, user_id, expires_at, platform) VALUES (p_hash, p_user, now() + interval '15 minutes', p_platform);
END $$;

CREATE OR REPLACE FUNCTION web.link_begin(p_user uuid, p_state_hash text, p_code text, p_platform text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_req uuid;
BEGIN
  UPDATE web.link_states SET used_at = now() WHERE state_hash = p_state_hash AND user_id = p_user AND platform = p_platform AND used_at IS NULL AND expires_at > now();
  IF NOT FOUND THEN RAISE EXCEPTION 'state_invalid' USING ERRCODE = '28000'; END IF;
  SELECT tenant_id INTO v_tid FROM web.users WHERE user_id = p_user AND status = 'active' AND (trial_ends_at IS NULL OR trial_ends_at > now());
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF EXISTS (SELECT 1 FROM web.link_requests WHERE user_id = p_user AND status IN ('pending','processing') AND created_at > now() - interval '15 minutes') THEN RAISE EXCEPTION 'request_in_progress' USING ERRCODE = '55000'; END IF;
  INSERT INTO web.link_requests (user_id, tenant_id, platform, auth_code) VALUES (p_user, v_tid, p_platform, p_code) RETURNING req_id INTO v_req;
  RETURN jsonb_build_object('req_id', v_req);
END $$;

CREATE OR REPLACE FUNCTION web.link_status(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('req_id', r.req_id, 'platform', r.platform, 'status', r.status, 'message', r.message, 'result', r.result, 'created_at', r.created_at)
  FROM web.link_requests r WHERE r.user_id = p_user ORDER BY r.created_at DESC LIMIT 1 $$;

ALTER FUNCTION web.link_state_new(uuid, text, text) OWNER TO app_owner;
ALTER FUNCTION web.link_begin(uuid, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.link_status(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.link_state_new(uuid, text, text), web.link_begin(uuid, text, text, text), web.link_status(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.link_state_new(uuid, text, text), web.link_begin(uuid, text, text, text), web.link_status(uuid) TO web_rt;
