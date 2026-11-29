-- 89_web_reviews.sql : تقييمات وآراء العملاء الحقيقية بالموقع. الآراء تُكتب فقط من مستخدم مسجّل دخول (تقييم واحد لكل مستخدم، يقدر يعدّله) وتبقى «بانتظار الموافقة» لحد ما المالك يوافق عليها
-- (ops/web-portal.py review-approve). النجوم والعدد تنحسب من المعتمد فقط؛ ما في أرقام جاهزة ولا آراء مكتوبة مسبقاً. الاسم المعروض = أول كلمة من اسم الحساب (خصوصية).
-- فقط مخطط web. يُطبَّق بعد 81. التراجع: 89_web_reviews_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.reviews (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 40),
  stars int NOT NULL CHECK (stars BETWEEN 1 AND 5),
  body text CHECK (body IS NULL OR char_length(body) <= 300),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','hidden')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.reviews FROM PUBLIC;

-- عام (بلا جلسة): ملخص المعتمد فقط + آخر 6 آراء فيها نص.
CREATE OR REPLACE FUNCTION web.review_summary() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'count', (SELECT count(*) FROM web.reviews WHERE status = 'approved'),
    'avg', (SELECT round(avg(stars)::numeric, 1) FROM web.reviews WHERE status = 'approved'),
    'items', coalesce((SELECT jsonb_agg(x ORDER BY (x->>'t')::timestamptz DESC) FROM (
        SELECT jsonb_build_object('name', r.name, 'stars', r.stars, 'body', r.body, 't', r.updated_at) AS x
        FROM web.reviews r WHERE r.status = 'approved' AND r.body IS NOT NULL AND btrim(r.body) <> '' ORDER BY r.updated_at DESC LIMIT 6) s), '[]'::jsonb)) $$;

CREATE OR REPLACE FUNCTION web.review_mine(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('stars', r.stars, 'body', coalesce(r.body, ''), 'status', r.status) FROM web.reviews r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active' WHERE r.user_id = p_user $$;

-- تقييم/تعديل: يرجع دايماً لـ«بانتظار الموافقة». دقيقة بين تعديل وتعديل.
CREATE OR REPLACE FUNCTION web.review_submit(p_user uuid, p_stars int, p_body text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_name text; v_body text := nullif(btrim(coalesce(p_body, '')), '');
BEGIN
  SELECT left(split_part(btrim(coalesce(u.tenant_name, u.tenant_slug, '')), ' ', 1), 40) INTO v_name FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_name IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF v_name = '' THEN v_name := 'عميل'; END IF;
  IF p_stars IS NULL OR p_stars < 1 OR p_stars > 5 OR (v_body IS NOT NULL AND char_length(v_body) > 300) THEN RAISE EXCEPTION 'bad_review' USING ERRCODE = '22023'; END IF;
  IF EXISTS (SELECT 1 FROM web.reviews WHERE user_id = p_user AND updated_at > now() - interval '1 minute') THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.reviews (user_id, name, stars, body, status) VALUES (p_user, v_name, p_stars, v_body, 'pending')
  ON CONFLICT (user_id) DO UPDATE SET name = EXCLUDED.name, stars = EXCLUDED.stars, body = EXCLUDED.body, status = 'pending', updated_at = now();
  RETURN jsonb_build_object('status', 'pending');
END $$;

ALTER FUNCTION web.review_summary() OWNER TO app_owner;
ALTER FUNCTION web.review_mine(uuid) OWNER TO app_owner;
ALTER FUNCTION web.review_submit(uuid, int, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.review_summary(), web.review_mine(uuid), web.review_submit(uuid, int, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.review_summary(), web.review_mine(uuid), web.review_submit(uuid, int, text) TO web_rt;
-- الموافقة/الإخفاء من المالك فقط بصلاحية postgres (ops/web-portal.py review-approve / review-hide).
