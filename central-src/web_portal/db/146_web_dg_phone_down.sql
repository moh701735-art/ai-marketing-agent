-- تراجع 146: يرجّع rs_dg_list (هجرة 140) ويشيل دالة الهاتف والعمود.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_dg_list(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN NOT web.rs_active(p_rs) THEN NULL ELSE (SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL) AS x
    FROM web.delegates d WHERE d.reseller_id = p_rs AND d.revoked_at IS NULL ORDER BY d.created_at DESC LIMIT 500) s) END $$;
DROP FUNCTION IF EXISTS web.rs_dg_phone(uuid, uuid, text);
ALTER TABLE web.delegates DROP CONSTRAINT IF EXISTS delegates_phone_chk;
ALTER TABLE web.delegates DROP COLUMN IF EXISTS phone;
RESET ROLE;
