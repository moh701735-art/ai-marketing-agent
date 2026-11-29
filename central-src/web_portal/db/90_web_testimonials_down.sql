\set ON_ERROR_STOP on
DROP TABLE IF EXISTS web.testimonials;
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.review_summary() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'count', (SELECT count(*) FROM web.reviews WHERE status = 'approved'),
    'avg', (SELECT round(avg(stars)::numeric, 1) FROM web.reviews WHERE status = 'approved'),
    'items', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'t')::timestamptz DESC) FROM (
        SELECT jsonb_build_object('name', r.name, 'stars', r.stars, 'body', r.body, 't', r.updated_at) AS x
        FROM web.reviews r WHERE r.status = 'approved' AND r.body IS NOT NULL AND btrim(r.body) <> '' ORDER BY r.updated_at DESC LIMIT 6) s), '[]'::jsonb)) $$;
RESET ROLE;
