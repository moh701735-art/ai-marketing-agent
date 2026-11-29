-- 90_web_testimonials.sql : آراء عملاء حقيقية وصلت المالك برسائل خاصة (واتساب/تليجرام) وأذنوا بنشرها. يدخلها المالك فقط من الطرفية (testimonial-add --real) بنص العميل الفعلي.
-- القاعدة: النص كما قاله العميل، والنجوم اختيارية ولا تدخل إلا إذا العميل نفسه ذكر تقييمه (بدونها تظهر بطاقة بلا نجوم ولا تدخل بمتوسط النجوم). ما في أرقام ولا آراء مكتوبة مسبقاً.
-- review_summary تضم المعتمد من web.reviews + web.testimonials. فقط مخطط web. التراجع: 90_web_testimonials_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.testimonials (
  id bigserial PRIMARY KEY,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 40),
  body text NOT NULL CHECK (char_length(body) BETWEEN 5 AND 300),
  stars int CHECK (stars IS NULL OR stars BETWEEN 1 AND 5),
  status text NOT NULL DEFAULT 'approved' CHECK (status IN ('approved','hidden')),
  created_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.testimonials FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.review_summary() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  WITH starred AS (
    SELECT stars FROM web.reviews WHERE status = 'approved'
    UNION ALL SELECT stars FROM web.testimonials WHERE status = 'approved' AND stars IS NOT NULL),
  cards AS (
    SELECT r.name, r.stars, r.body, r.updated_at AS t FROM web.reviews r WHERE r.status = 'approved' AND r.body IS NOT NULL AND btrim(r.body) <> ''
    UNION ALL SELECT t.name, t.stars, t.body, t.created_at FROM web.testimonials t WHERE t.status = 'approved')
  SELECT jsonb_build_object(
    'count', (SELECT count(*) FROM starred),
    'avg', (SELECT round(avg(stars)::numeric, 1) FROM starred),
    'items', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'t')::timestamptz DESC) FROM (
        SELECT jsonb_build_object('name', c.name, 'stars', c.stars, 'body', c.body, 't', c.t) AS x FROM cards c ORDER BY c.t DESC LIMIT 6) s), '[]'::jsonb)) $$;
ALTER FUNCTION web.review_summary() OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.review_summary() FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.review_summary() TO web_rt;
-- إضافة/إخفاء من المالك فقط بصلاحية postgres (ops/web-portal.py testimonial-add / testimonial-hide).
