-- تراجع 139: يرجّع دوال 138 ويشيل العمود والدوال الجديدة.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.dg_review_targets(), web.dg_review_save(uuid, jsonb);
CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew, 'stat', d.stat, 'spend_out', d.spend_out_at IS NOT NULL,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

CREATE OR REPLACE FUNCTION web.dg_session_get(p_session_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('delegate_id', d.delegate_id, 'owner_user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'ad_account', d.ad_account, 'label', d.label, 'role', d.role,
         'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id), 'has_pwd', d.pwd IS NOT NULL, 'stat', d.stat, 'spend_out', d.spend_out_at IS NOT NULL, 'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'owner_name', coalesce(u.tenant_name, ''))
  FROM web.delegate_sessions s JOIN web.delegates d ON d.delegate_id = s.delegate_id JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active'
  WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now()) $$;

ALTER TABLE web.delegates DROP COLUMN IF EXISTS reviews;
RESET ROLE;
