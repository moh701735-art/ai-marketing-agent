-- 146_web_dg_phone.sql : (v154) رقم هاتف المعلن يخزّنه الوكيل (اتصال/واتساب) ويشوفه الوكيل فقط عبر rs_dg_list. أرقام فقط بصيغة دولية بلا + (7-15 رقم). idempotent. التراجع: 146_web_dg_phone_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS phone text;
DO $c$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'delegates_phone_chk') THEN
    ALTER TABLE web.delegates ADD CONSTRAINT delegates_phone_chk CHECK (phone IS NULL OR phone ~ '^[0-9]{7,15}$');
  END IF;
END $c$;

CREATE OR REPLACE FUNCTION web.rs_dg_phone(p_rs uuid, p_id uuid, p_phone text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v text := nullif(btrim(coalesce(p_phone, '')), '');
BEGIN
  IF NOT web.rs_active(p_rs) THEN RAISE EXCEPTION 'rs_inactive' USING ERRCODE = '28000'; END IF;
  IF v IS NOT NULL AND v !~ '^[0-9]{7,15}$' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET phone = v WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL;
  RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION web.rs_dg_phone(uuid, uuid, text) FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.rs_dg_list(p_rs uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN NOT web.rs_active(p_rs) THEN NULL ELSE (SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL, 'phone', d.phone) AS x
    FROM web.delegates d WHERE d.reseller_id = p_rs AND d.revoked_at IS NULL ORDER BY d.created_at DESC LIMIT 500) s) END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_dg_phone(uuid, uuid, text) TO web_rt;
