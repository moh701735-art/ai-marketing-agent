-- 135_web_platform_flags.sql : (v129) قراءة فقط: أي منصات مفعّلة للمستخدم (features.<platform> من api.readiness_facts). الغاية: لوحة «ابدأ حملة» تعرف مسبقاً إن منصة مغلقة (مثلاً فيسبوك معزول عن علي) وتوضح السبب بدل ما تفشل الرفعة بآخر المعالج.
-- المفتاح الغائب = مفعّلة (نفس منطق الجاهزية: يُغلق فقط بـ false صريح). لا كتابة، لا تغيير جاهزية. idempotent.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.platform_flags(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_f jsonb;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN NULL; END IF;
  v_f := coalesce(api.readiness_facts(v_ctx)->'features', '{}'::jsonb);
  RETURN jsonb_build_object('tiktok', coalesce(v_f->>'tiktok', '') <> 'false', 'meta', coalesce(v_f->>'meta', '') <> 'false', 'snapchat', coalesce(v_f->>'snapchat', '') <> 'false');
END $$;
ALTER FUNCTION web.platform_flags(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.platform_flags(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.platform_flags(uuid) TO web_rt;
