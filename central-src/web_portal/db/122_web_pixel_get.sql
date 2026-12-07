-- 122 (v86): قراءة «بكسل واحد» من آخر قراءة بكسلات ناجحة للمستخدم نفسه (24 ساعة) ← يتحقق الخادم أن البكسل وحدثه من حسابه هو (مو من نص النموذج) قبل رفع حملة «تحويلات موقع ويب».
-- دالة قراءة فقط، SECURITY DEFINER، لـweb_rt فقط. آمنة لإعادة التطبيق. بلا أي تغيير بجداول موجودة.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.pixel_get(p_user uuid, p_acct text, p_pixel text) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('id', x->>'id', 'name', left(coalesce(x->>'name', ''), 60),
                            'events', CASE WHEN jsonb_typeof(x->'events') = 'array' THEN x->'events' ELSE '[]'::jsonb END)
  FROM web.reads r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active',
       jsonb_array_elements(CASE WHEN jsonb_typeof(r.result->'items') = 'array' THEN r.result->'items' ELSE '[]'::jsonb END) x
  WHERE r.user_id = p_user AND r.kind = 'pixels' AND r.key = p_acct AND r.status = 'done' AND r.updated_at > now() - interval '24 hours'
    AND p_pixel ~ '^[0-9]{5,25}$' AND (x->>'id') = p_pixel
  ORDER BY r.updated_at DESC LIMIT 1 $$;
ALTER FUNCTION web.pixel_get(uuid, text, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.pixel_get(uuid, text, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.pixel_get(uuid, text, text) TO web_rt;
