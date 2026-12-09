-- تراجع 124: يمسح جدول/دوال دخول فيسبوك فقط، ويرجّع signup_state للنسخة السابقة (86). أعمدة fb_id تبقى (آمنة).
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.fb_auth_resolve(text, text, text, text);
DROP FUNCTION IF EXISTS web.fb_auth_fail(text, text);
DROP FUNCTION IF EXISTS web.fb_auth_claim();
DROP FUNCTION IF EXISTS web.fb_auth_begin(text, text, text);
DROP TABLE IF EXISTS web.fb_auth;
CREATE OR REPLACE FUNCTION web.signup_state(p_token text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce((SELECT jsonb_build_object('status', r.status, 'user_id', CASE WHEN r.status = 'done' THEN r.user_id END) FROM web.signup_requests r WHERE r.token_hash = p_token AND r.created_at > now() - interval '1 day'), jsonb_build_object('status', 'none')) $$;
RESET ROLE;
