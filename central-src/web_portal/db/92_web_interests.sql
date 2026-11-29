-- 92_web_interests.sql : الاستهداف التفصيلي (اهتمامات تيك توك) بنموذج الرفع. نتائج البحث تنحفظ بـweb.reads (kind=interests) لكل مستخدم؛ الرفع يقبل فقط معرّفات اهتمامات ظهرت بنتائج بحث هذا المستخدم نفسه
-- خلال آخر 24 ساعة (نفس قاعدة «منشئ الجمهور الذكي»: ما يُرسل أي ID خارج ما رجّعه تيك توك). الأسماء تنقرأ من الكاش، مو من النموذج. فقط مخطط web. يُطبَّق بعد 91. التراجع: 92_web_interests_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE OR REPLACE FUNCTION web.interest_valid(p_user uuid, p_ids text[]) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(DISTINCT jsonb_build_object('id', x->>'id', 'name', left(coalesce(x->>'name', ''), 60))), '[]'::jsonb)
  FROM web.reads r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active', jsonb_array_elements(CASE WHEN jsonb_typeof(r.result->'items') = 'array' THEN r.result->'items' ELSE '[]'::jsonb END) x
  WHERE r.user_id = p_user AND r.kind = 'interests' AND r.status = 'done' AND r.updated_at > now() - interval '24 hours'
    AND array_length(p_ids, 1) BETWEEN 1 AND 60 AND (x->>'id') = ANY(p_ids) $$;

ALTER FUNCTION web.interest_valid(uuid, text[]) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.interest_valid(uuid, text[]) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.interest_valid(uuid, text[]) TO web_rt;
