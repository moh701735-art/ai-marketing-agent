-- 109_web_admin_links.sql : (v56k) لوحة المالك: لكل مستخدم موقع، كم حساب إعلاني مربوط/مفعّل بكل منصة (تيك توك/فيسبوك/سناب) وكم رفعة ناجحة بكل منصة.
--   web.admin_links(admin): مدير فقط (غيره NULL). قراءة فقط: api.list_ad_accounts(web.user_ctx(...)) مرة وحدة لكل عميل (tenant) ثم توزيع على مستخدميه؛
--   مستخدم غير فعّال = inactive؛ فشل قراءة عميل = err (ما يوقع الصفحة). حد 300 مستخدم (الأحدث). فقط مخطط web. التراجع: 109_web_admin_links_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE OR REPLACE FUNCTION web.admin_links(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE t record; per jsonb; tn jsonb := '{}'::jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  FOR t IN SELECT DISTINCT ON (u.tenant_id) u.tenant_id, u.user_id FROM web.users u WHERE u.status = 'active' AND u.tenant_id IS NOT NULL ORDER BY u.tenant_id, u.created_at LOOP
    BEGIN
      SELECT jsonb_build_object(
          'tiktok_on', count(*) FILTER (WHERE a.platform::text = 'tiktok' AND a.enabled), 'tiktok_all', count(*) FILTER (WHERE a.platform::text = 'tiktok'),
          'meta_on', count(*) FILTER (WHERE a.platform::text = 'meta' AND a.enabled), 'meta_all', count(*) FILTER (WHERE a.platform::text = 'meta'),
          'snapchat_on', count(*) FILTER (WHERE a.platform::text = 'snapchat' AND a.enabled), 'snapchat_all', count(*) FILTER (WHERE a.platform::text = 'snapchat'))
        INTO per FROM api.list_ad_accounts(web.user_ctx(t.user_id)) a;
    EXCEPTION WHEN OTHERS THEN per := jsonb_build_object('err', true);
    END;
    tn := tn || jsonb_build_object(t.tenant_id::text, coalesce(per, jsonb_build_object('err', true)));
  END LOOP;
  RETURN jsonb_build_object('users', coalesce((SELECT jsonb_object_agg(x.em, x.j) FROM (
      SELECT lower(u.email) AS em,
             coalesce(tn -> u.tenant_id::text, jsonb_build_object('inactive', true)) || jsonb_build_object(
               'l_tiktok', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind = 'tiktok_launch' AND a.status = 'done'),
               'l_meta', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind = 'meta_launch' AND a.status = 'done'),
               'l_snapchat', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind = 'snap_launch' AND a.status = 'done')) AS j
      FROM web.users u ORDER BY u.created_at DESC LIMIT 300) x), '{}'::jsonb));
END $$;

ALTER FUNCTION web.admin_links(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.admin_links(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.admin_links(uuid) TO web_rt;
