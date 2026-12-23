-- تراجع 145: يرجّع dg_actions (هجرة 133) ويشيل دالة الإخفاء والعمود.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.dg_actions(p_id uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'status', a.status, 'message', left(coalesce(a.message, ''), 200), 'usd_total', a.usd_total, 'created_at', a.created_at,
           'name', coalesce(a.params->>'campaign_name', a.params->>'name')) AS x
    FROM web.actions a WHERE a.delegate_id = p_id AND a.status <> 'draft' AND web.dg_active(p_id) ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 30)) s $$;
DROP FUNCTION IF EXISTS web.dg_action_hide(uuid, uuid, boolean);
ALTER TABLE web.actions DROP COLUMN IF EXISTS dg_hidden_at;
RESET ROLE;
