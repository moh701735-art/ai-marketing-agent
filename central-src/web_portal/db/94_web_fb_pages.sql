-- 94_web_fb_pages.sql : صفحات فيسبوك المربوطة بحساب المستخدم (لقائمة «اختيار الصفحة» بنموذج رفع فيسبوك). قراءة فقط عبر api.list_pages (نفس مصدر معالج تليجرام)، بلا أسرار.
-- فقط مخطط web. يُطبَّق بعد 81. التراجع: 94_web_fb_pages_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.fb_pages(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_ctx text; v_out jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN '[]'::jsonb; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN '[]'::jsonb; END IF;
  SELECT coalesce(jsonb_agg(jsonb_build_object('id', p.page_id::text, 'name', p.name::text) ORDER BY p.name), '[]'::jsonb) INTO v_out FROM api.list_pages(v_ctx) p WHERE p.page_id::text ~ '^[0-9]{5,25}$';
  RETURN v_out;
END $$;
ALTER FUNCTION web.fb_pages(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.fb_pages(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.fb_pages(uuid) TO web_rt;
