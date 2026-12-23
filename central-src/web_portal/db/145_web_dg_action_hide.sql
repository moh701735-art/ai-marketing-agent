-- 145_web_dg_action_hide.sql : (v153.4) المعلن يمسح عمليات «آخر العمليات» من واجهته. المسح = إخفاء فقط (dg_hidden_at)، السجل الأصلي web.actions يبقى للمالك والتدقيق، والمصروف/الحدود ما تتأثر.
-- لا يُخفى إلا المنتهي (done/failed/expired) ولعمليات هذا المعلن فقط؛ الجارية/المنتظرة ما تُخفى. idempotent. التراجع: 145_web_dg_action_hide_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS dg_hidden_at timestamptz;

CREATE OR REPLACE FUNCTION web.dg_actions(p_id uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'status', a.status, 'message', left(coalesce(a.message, ''), 200), 'usd_total', a.usd_total, 'created_at', a.created_at,
           'name', coalesce(a.params->>'campaign_name', a.params->>'name')) AS x
    FROM web.actions a WHERE a.delegate_id = p_id AND a.status <> 'draft' AND a.dg_hidden_at IS NULL AND web.dg_active(p_id) ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 30)) s $$;

-- p_all=true: يخفي كل المنتهي لهذا المعلن؛ وإلا يخفي عملية وحدة (p_action). يرجّع عدد المخفي.
CREATE OR REPLACE FUNCTION web.dg_action_hide(p_id uuid, p_action uuid, p_all boolean) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF NOT web.dg_active(p_id) THEN RETURN 0; END IF;
  UPDATE web.actions SET dg_hidden_at = now()
   WHERE delegate_id = p_id AND dg_hidden_at IS NULL AND status IN ('done', 'failed', 'expired')
     AND (coalesce(p_all, false) OR action_id = p_action);
  GET DIAGNOSTICS n = ROW_COUNT; RETURN n;
END $$;
REVOKE ALL ON FUNCTION web.dg_action_hide(uuid, uuid, boolean) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.dg_action_hide(uuid, uuid, boolean) TO web_rt;
