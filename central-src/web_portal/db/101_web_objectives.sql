-- 101_web_objectives.sql : أهداف الحملات الموحّدة (v48). ملف جديد فقط؛ ما نغيّر web.action_create ولا أي هجرة قديمة.
-- يُسجَّل الهدف الموحد لكل إجراء رفع بعد إنشائه (نداء ثاني غير حرج)، ومنه يُحسب استعمال كل هدف بصفحة الأدمن.
-- الأعمدة nullable: الإجراءات القديمة تبقى كما هي (obj_* = NULL) وتبقى قابلة للعرض والمتابعة.
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS obj_unified text;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS obj_platform text;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS obj_optimization text;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS obj_event text;
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_obj_unified_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_obj_unified_check CHECK (obj_unified IS NULL OR obj_unified IN ('messages','traffic','sales','leads','video_views','conversions','live','awareness','engagement'));
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_obj_len_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_obj_len_check CHECK (length(coalesce(obj_platform, '')) <= 80 AND length(coalesce(obj_optimization, '')) <= 60 AND length(coalesce(obj_event, '')) <= 40);

-- يسجّل الهدف الموحد على مسودة المستخدم نفسه فقط (draft، من أنشأها). يرجّع true لو تم.
CREATE OR REPLACE FUNCTION web.action_tag_objective(p_user uuid, p_action uuid, p_unified text, p_platform text, p_optimization text, p_event text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF p_unified IS NULL OR p_unified NOT IN ('messages','traffic','sales','leads','video_views','conversions','live','awareness','engagement') THEN RAISE EXCEPTION 'bad_objective' USING ERRCODE = '22023'; END IF;
  UPDATE web.actions SET obj_unified = p_unified, obj_platform = left(coalesce(p_platform, ''), 80), obj_optimization = left(coalesce(p_optimization, ''), 60), obj_event = left(coalesce(p_event, ''), 40)
   WHERE action_id = p_action AND user_id = p_user AND status = 'draft' AND kind IN ('tiktok_launch','meta_launch','snap_launch');
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n = 1;
END $$;

-- استعمال الأهداف (للمالك فقط، is_admin): عدد الإجراءات حسب الهدف الموحد × المنصة × الحالة. غير المدير يرجع NULL.
CREATE OR REPLACE FUNCTION web.objective_usage(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN coalesce((SELECT jsonb_agg(x) FROM (
    SELECT coalesce(obj_unified, 'legacy') AS unified,
           CASE kind WHEN 'meta_launch' THEN 'meta' WHEN 'snap_launch' THEN 'snapchat' ELSE 'tiktok' END AS platform,
           count(*)::int AS total, count(*) FILTER (WHERE status = 'done')::int AS done, max(created_at) AS last_at
      FROM web.actions WHERE kind IN ('tiktok_launch','meta_launch','snap_launch') GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 60) x), '[]'::jsonb);
END $$;
ALTER FUNCTION web.action_tag_objective(uuid, uuid, text, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.objective_usage(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.action_tag_objective(uuid, uuid, text, text, text, text), web.objective_usage(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.action_tag_objective(uuid, uuid, text, text, text, text), web.objective_usage(uuid) TO web_rt;
RESET ROLE;
