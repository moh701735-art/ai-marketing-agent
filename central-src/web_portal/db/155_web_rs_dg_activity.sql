-- 155_web_rs_dg_activity.sql : (v167) سجل نشاط معلن لوكيله (مراقبة المدير للموظف): كل عمليات المعلن حتى اللي مسحها من واجهته. قراءة فقط.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_dg_activity(p_rs uuid, p_id uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN NOT web.rs_active(p_rs) OR NOT EXISTS (SELECT 1 FROM web.delegates d WHERE d.delegate_id = p_id AND d.reseller_id = p_rs AND d.revoked_at IS NULL) THEN NULL
    ELSE (SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
      SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'status', a.status, 'message', left(coalesce(a.message, ''), 300), 'usd_total', a.usd_total, 'created_at', a.created_at,
             'name', coalesce(a.params->>'campaign_name', a.params->>'name'), 'hidden', a.dg_hidden_at IS NOT NULL) AS x
      FROM web.actions a WHERE a.delegate_id = p_id AND a.status <> 'draft' ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 100)) s) END $$;
ALTER FUNCTION web.rs_dg_activity(uuid, uuid, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.rs_dg_activity(uuid, uuid, int) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_dg_activity(uuid, uuid, int) TO web_rt;
