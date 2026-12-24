-- 148_web_dg_mode_down.sql : تراجع v156 (النصوص الأصلية للدوال تُستعاد بإعادة تشغيل 146/140؛ العمود يُحذف بعد تحويل اليومي لسقف كلي)
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.rs_dg_mode(uuid, uuid, text);
CREATE OR REPLACE FUNCTION web.dg_spent(p_id uuid) RETURNS numeric
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(sum(a.usd_total), 0) FROM web.actions a WHERE a.delegate_id = p_id AND a.kind = 'tiktok_launch' AND a.status IN ('confirmed','processing','done') $$;
DO $p$ DECLARE f text; s text; n text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_session_get(text)', 'web.rs_dg_list(uuid)', 'web.dg_stat_targets()', 'web.dg_list(uuid)'] LOOP
    s := pg_get_functiondef(f::regprocedure);
    n := replace(s, ', ''daily_mode'', d.allow_daily', '');
    IF n <> s THEN EXECUTE n; END IF;
  END LOOP;
END $p$;
ALTER TABLE web.delegates DROP COLUMN IF EXISTS allow_daily;
RESET ROLE;
