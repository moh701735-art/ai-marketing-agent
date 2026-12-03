-- 106_web_landing.sql : (v55) صفحات الهبوط + طلباتها. العميل يبني صفحة منتج (صور + نص + نموذج طلب COD)، الأدمن يوافق، عامل المضيف ينشرها لخدمة عامة منفصلة
-- (بالسيرفر الثاني)، والطلبات ترجع هنا مع مصدرها (UTM/ttclid/fbclid/ScCid). مخطط web فقط؛ كل الدوال SECURITY DEFINER (عزل user/tenant داخل الدالة).
-- الموقع (web_rt) ما يلمس الجداول مباشرة. النشر للخدمة العامة وإشعار الطلب من عامل المضيف (postgres) فقط. يُطبَّق بـinstall ويُعاد بأمان.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.landing_pages (
  page_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  slug text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{3,38}[a-z0-9]$'),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','pending','approved','published','rejected','disabled')),
  content jsonb NOT NULL DEFAULT '{}'::jsonb,
  reject_reason text CHECK (reject_reason IS NULL OR char_length(reject_reason) <= 200),
  publish_tries int NOT NULL DEFAULT 0,
  published_at timestamptz,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE web.landing_pages ADD COLUMN IF NOT EXISTS publish_try_at timestamptz;
ALTER TABLE web.landing_pages ADD COLUMN IF NOT EXISTS publish_error text CHECK (publish_error IS NULL OR char_length(publish_error) <= 200);
CREATE UNIQUE INDEX IF NOT EXISTS web_landing_slug_uq ON web.landing_pages (slug);
CREATE INDEX IF NOT EXISTS web_landing_user_idx ON web.landing_pages (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS web_landing_status_idx ON web.landing_pages (status, updated_at);
CREATE TABLE IF NOT EXISTS web.landing_images (
  page_id uuid NOT NULL REFERENCES web.landing_pages(page_id) ON DELETE CASCADE,
  idx int NOT NULL CHECK (idx BETWEEN 1 AND 4),
  mime text NOT NULL CHECK (mime IN ('image/jpeg','image/png','image/webp')),
  data bytea NOT NULL CHECK (octet_length(data) BETWEEN 100 AND 1048576),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (page_id, idx));
CREATE TABLE IF NOT EXISTS web.orders (
  order_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  page_id uuid NOT NULL REFERENCES web.landing_pages(page_id) ON DELETE CASCADE,
  user_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  customer_name text NOT NULL CHECK (char_length(customer_name) BETWEEN 2 AND 80),
  phone text NOT NULL CHECK (phone ~ '^07[3-9][0-9]{8}$'),
  governorate text NOT NULL,
  district text CHECK (district IS NULL OR char_length(district) <= 80),
  notes text CHECK (notes IS NULL OR char_length(notes) <= 300),
  qty int NOT NULL DEFAULT 1 CHECK (qty BETWEEN 1 AND 20),
  source jsonb NOT NULL DEFAULT '{}'::jsonb,
  status text NOT NULL DEFAULT 'new' CHECK (status IN ('new','confirmed','delivered','canceled')),
  ip_hash text,
  client_ref text CHECK (client_ref IS NULL OR client_ref ~ '^[0-9a-f]{32}$'),
  notified_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS client_ref text;
CREATE UNIQUE INDEX IF NOT EXISTS web_orders_ref_uq ON web.orders (client_ref) WHERE client_ref IS NOT NULL;
CREATE INDEX IF NOT EXISTS web_orders_user_idx ON web.orders (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS web_orders_page_idx ON web.orders (page_id, created_at DESC);
CREATE INDEX IF NOT EXISTS web_orders_notify_idx ON web.orders (created_at) WHERE notified_at IS NULL;
CREATE TABLE IF NOT EXISTS web.lp_config (id boolean PRIMARY KEY DEFAULT true CHECK (id), auto_publish boolean NOT NULL DEFAULT true);
INSERT INTO web.lp_config (id, auto_publish) VALUES (true, true) ON CONFLICT (id) DO NOTHING;                                    -- الافتراضي: نشر مباشر بدون موافقة (قرار المالك)؛ ctl pages-review --on يرجّع المراجعة
REVOKE ALL ON web.landing_pages, web.landing_images, web.orders, web.lp_config FROM PUBLIC;

-- المحافظات الـ18 (نفس launch.IQ_PROVINCES)
CREATE OR REPLACE FUNCTION web.lp_govs() RETURNS text[] LANGUAGE sql IMMUTABLE AS $$
  SELECT ARRAY['بغداد','البصرة','نينوى','أربيل','السليمانية','دهوك','كركوك','الأنبار','ديالى','صلاح الدين','بابل','كربلاء','النجف','القادسية','ذي قار','ميسان','المثنى','واسط']::text[] $$;

-- تنظيف/تحقق محتوى الصفحة (المرجع الوحيد؛ الواجهة تعكسه لرسائل ودّية). يرجّع jsonb نظيف أو يرفع bad_content
CREATE OR REPLACE FUNCTION web.lp_clean(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, web AS $$
DECLARE
  v_title text; v_desc text; v_biz text; v_cta text; v_del text; v_phone text; v_price bigint; v_old bigint; v_tpl int;
  v_bul jsonb := '[]'::jsonb; v_govs jsonb := '[]'::jsonb; b text; g text; e jsonb;
BEGIN
  IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_title := btrim(coalesce(p->>'title', '')); v_desc := btrim(coalesce(p->>'desc', '')); v_biz := btrim(coalesce(p->>'business', ''));
  v_cta := btrim(coalesce(nullif(btrim(p->>'cta'), ''), 'اطلب الآن')); v_del := btrim(coalesce(p->>'delivery', '')); v_phone := btrim(coalesce(p->>'phone', ''));
  IF (v_title || v_desc || v_biz || v_cta || v_del) ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF char_length(v_title) NOT BETWEEN 2 AND 80 OR char_length(v_desc) > 600 OR char_length(v_biz) NOT BETWEEN 2 AND 60
     OR char_length(v_cta) NOT BETWEEN 2 AND 30 OR char_length(v_del) > 120 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p->>'price', '') !~ '^[0-9]{1,9}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_price := (p->>'price')::bigint; IF v_price < 1 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p->>'old_price', '') <> '' THEN
    IF p->>'old_price' !~ '^[0-9]{1,9}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
    v_old := (p->>'old_price')::bigint; IF v_old <= v_price THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  END IF;
  IF coalesce(nullif(p->>'tpl', ''), '1') !~ '^[1-3]$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_tpl := coalesce(nullif(p->>'tpl', ''), '1')::int;
  IF v_phone <> '' AND v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p ? 'bullets' THEN
    IF jsonb_typeof(p->'bullets') <> 'array' OR jsonb_array_length(p->'bullets') > 5 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
    FOR e IN SELECT * FROM jsonb_array_elements(p->'bullets') LOOP
      IF jsonb_typeof(e) <> 'string' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      b := btrim(e #>> '{}');
      IF b ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' OR char_length(b) > 100 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      IF b <> '' THEN v_bul := v_bul || to_jsonb(b); END IF;
    END LOOP;
  END IF;
  IF p ? 'govs' AND jsonb_typeof(p->'govs') = 'array' AND jsonb_array_length(p->'govs') > 0 THEN
    FOR e IN SELECT * FROM jsonb_array_elements(p->'govs') LOOP
      g := e #>> '{}';
      IF jsonb_typeof(e) <> 'string' OR NOT (g = ANY (web.lp_govs())) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      IF NOT v_govs ? g THEN v_govs := v_govs || to_jsonb(g); END IF;
    END LOOP;
  ELSE
    SELECT jsonb_agg(x) INTO v_govs FROM unnest(web.lp_govs()) x;
  END IF;
  RETURN jsonb_build_object('title', v_title, 'desc', v_desc, 'business', v_biz, 'cta', v_cta, 'delivery', v_del, 'phone', v_phone,
    'price', v_price, 'old_price', v_old, 'tpl', v_tpl, 'bullets', v_bul, 'govs', v_govs,
    'ask_district', coalesce(p->>'ask_district', 'true') = 'true', 'ask_notes', coalesce(p->>'ask_notes', 'true') = 'true');
END $$;

-- وضع النشر: true = مباشر (الحالة المعتمدة approved وعامل المضيف ينشر)، false = مراجعة الأدمن (pending). الحالة اللي تأخذها صفحة «حيّة» عند الإرسال أو التعديل
CREATE OR REPLACE FUNCTION web.lp_auto() RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ SELECT coalesce((SELECT auto_publish FROM web.lp_config WHERE id), true) $$;
CREATE OR REPLACE FUNCTION web.lp_live_status() RETURNS text LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ SELECT CASE WHEN web.lp_auto() THEN 'approved' ELSE 'pending' END $$;

-- حفظ صفحة (جديدة أو تعديل). التعديل على صفحة منشورة/معتمدة/معلّقة يرجّعها «pending» (مراجعة جديدة)؛ غيرها draft. حدّ 10 صفحات للمستخدم
CREATE OR REPLACE FUNCTION web.lp_save(p_user uuid, p_page uuid, p_hint text, p_content jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE u web.users%ROWTYPE; pg web.landing_pages%ROWTYPE; v_c jsonb; v_hint text; v_slug text; v_try int := 0; v_st text;
BEGIN
  SELECT * INTO u FROM web.users WHERE user_id = p_user AND status = 'active';
  IF NOT FOUND THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  v_c := web.lp_clean(p_content);
  IF p_page IS NULL THEN
    IF web.plan_pages(p_user) <= 0 THEN RAISE EXCEPTION 'plan_pages' USING ERRCODE = '54000'; END IF;      -- v56: الحد حسب الباقة (1: صفر، 2: 3، 3: 15، بدون باقة: 10) من هجرة 107
    IF (SELECT count(*) FROM web.landing_pages WHERE user_id = p_user AND deleted_at IS NULL) >= web.plan_pages(p_user) THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    v_hint := btrim(left(regexp_replace(lower(coalesce(p_hint, '')), '[^a-z0-9]+', '-', 'g'), 20), '-');
    IF char_length(v_hint) < 2 THEN v_hint := 'shop'; END IF;
    LOOP
      v_slug := v_hint || '-' || substr(md5(random()::text || clock_timestamp()::text), 1, 6);
      BEGIN
        INSERT INTO web.landing_pages (user_id, tenant_id, slug, content) VALUES (p_user, u.tenant_id, v_slug, v_c) RETURNING * INTO pg;
        EXIT;
      EXCEPTION WHEN unique_violation THEN
        v_try := v_try + 1; IF v_try > 5 THEN RAISE; END IF;
      END;
    END LOOP;
  ELSE
    SELECT * INTO pg FROM web.landing_pages WHERE page_id = p_page AND user_id = p_user AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
    v_st := CASE WHEN pg.status IN ('published', 'approved', 'pending') OR (pg.status = 'draft' AND web.lp_auto() AND EXISTS (SELECT 1 FROM web.landing_images WHERE page_id = p_page)) THEN web.lp_live_status() ELSE 'draft' END;      -- v59: بالنشر المباشر مسودة فيها صورة تنشر بدون خطوة إضافية
    UPDATE web.landing_pages SET content = v_c, status = v_st, reject_reason = NULL, updated_at = now() WHERE page_id = p_page RETURNING * INTO pg;
  END IF;
  RETURN jsonb_build_object('page_id', pg.page_id, 'slug', pg.slug, 'status', pg.status);
END $$;

CREATE OR REPLACE FUNCTION web.lp_get(p_user uuid, p_page uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('page_id', l.page_id, 'slug', l.slug, 'status', l.status, 'content', l.content, 'reject_reason', l.reject_reason,
    'live', l.published_at IS NOT NULL, 'updated_at', l.updated_at,
    'images', coalesce((SELECT jsonb_agg(jsonb_build_object('idx', i.idx, 'mime', i.mime, 'size', octet_length(i.data)) ORDER BY i.idx) FROM web.landing_images i WHERE i.page_id = l.page_id), '[]'::jsonb))
  FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active'
  WHERE l.page_id = p_page AND l.user_id = p_user AND l.deleted_at IS NULL $$;

CREATE OR REPLACE FUNCTION web.lp_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object('page_id', l.page_id, 'slug', l.slug, 'status', l.status, 'title', l.content->>'title', 'live', l.published_at IS NOT NULL,
    'new_orders', (SELECT count(*) FROM web.orders o WHERE o.page_id = l.page_id AND o.status = 'new'),
    'orders', (SELECT count(*) FROM web.orders o WHERE o.page_id = l.page_id), 'reject_reason', l.reject_reason, 'created_at', l.created_at,
    'publish_failing', (l.status = 'approved' AND l.publish_tries > 0)) ORDER BY l.created_at DESC), '[]'::jsonb)
  FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active'
  WHERE l.user_id = p_user AND l.deleted_at IS NULL $$;

-- صورة: JPEG/PNG/WebP فقط (بالـmagic bytes)، ≤1MB، idx 1..4. تغيير صورة صفحة حيّة يرجّعها pending
CREATE OR REPLACE FUNCTION web.lp_image_put(p_user uuid, p_page uuid, p_idx int, p_mime text, p_data bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE pg web.landing_pages%ROWTYPE; ok boolean;
BEGIN
  IF p_idx IS NULL OR p_idx NOT BETWEEN 1 AND 4 OR p_data IS NULL OR octet_length(p_data) NOT BETWEEN 100 AND 1048576 THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  ok := CASE p_mime
    WHEN 'image/jpeg' THEN substring(p_data from 1 for 3) = '\xffd8ff'::bytea
    WHEN 'image/png' THEN substring(p_data from 1 for 8) = '\x89504e470d0a1a0a'::bytea
    WHEN 'image/webp' THEN substring(p_data from 1 for 4) = '\x52494646'::bytea AND substring(p_data from 9 for 4) = '\x57454250'::bytea
    ELSE false END;
  IF NOT coalesce(ok, false) THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  SELECT l.* INTO pg FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active' WHERE l.page_id = p_page AND l.user_id = p_user AND l.deleted_at IS NULL FOR UPDATE OF l;
  IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  INSERT INTO web.landing_images (page_id, idx, mime, data) VALUES (p_page, p_idx, p_mime, p_data)
  ON CONFLICT (page_id, idx) DO UPDATE SET mime = EXCLUDED.mime, data = EXCLUDED.data, created_at = now();
  UPDATE web.landing_pages SET status = CASE WHEN status IN ('published', 'approved', 'pending') OR (status = 'draft' AND web.lp_auto()) THEN web.lp_live_status() ELSE 'draft' END,      -- v59: بالنشر المباشر أول صورة على مسودة تنشر الصفحة (rejected/disabled قرار مقصود: يحتاج «نشر» صريح)
    publish_tries = CASE WHEN status IN ('published', 'approved', 'pending') OR (status = 'draft' AND web.lp_auto()) THEN 0 ELSE publish_tries END, reject_reason = NULL, updated_at = now() WHERE page_id = p_page;
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.lp_image_del(p_user uuid, p_page uuid, p_idx int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active' WHERE l.page_id = p_page AND l.user_id = p_user AND l.deleted_at IS NULL) THEN RETURN false; END IF;
  DELETE FROM web.landing_images WHERE page_id = p_page AND idx = p_idx;
  UPDATE web.landing_pages SET status = CASE WHEN status IN ('published', 'approved', 'pending') THEN web.lp_live_status() ELSE 'draft' END, updated_at = now() WHERE page_id = p_page;
  RETURN true;
END $$;

-- صورة لصاحب الصفحة (معاينة)
CREATE OR REPLACE FUNCTION web.lp_image_get(p_user uuid, p_page uuid, p_idx int) RETURNS TABLE (mime text, data bytea)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT i.mime, i.data FROM web.landing_images i JOIN web.landing_pages l ON l.page_id = i.page_id JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active'
  WHERE i.page_id = p_page AND i.idx = p_idx AND l.user_id = p_user AND l.deleted_at IS NULL $$;

-- إرسال للمراجعة: لازم صورة وحدة على الأقل
CREATE OR REPLACE FUNCTION web.lp_submit(p_user uuid, p_page uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE pg web.landing_pages%ROWTYPE;
BEGIN
  SELECT l.* INTO pg FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active' WHERE l.page_id = p_page AND l.user_id = p_user AND l.deleted_at IS NULL FOR UPDATE OF l;
  IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  IF pg.status NOT IN ('draft', 'rejected', 'disabled') THEN RETURN false; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.landing_images WHERE page_id = p_page) THEN RAISE EXCEPTION 'no_image' USING ERRCODE = '22023'; END IF;
  PERFORM web.lp_clean(pg.content);
  UPDATE web.landing_pages SET status = web.lp_live_status(), reject_reason = NULL, publish_tries = 0, updated_at = now() WHERE page_id = p_page;
  RETURN true;
END $$;

-- إيقاف (يوقف الاستقبال فوراً والعامل يشيلها من الخدمة العامة) أو حذف (إخفاء + إيقاف)
CREATE OR REPLACE FUNCTION web.lp_disable(p_user uuid, p_page uuid, p_delete boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.landing_pages l SET status = 'disabled', deleted_at = CASE WHEN p_delete THEN now() ELSE l.deleted_at END, updated_at = now()
  FROM web.users u WHERE u.user_id = l.user_id AND u.status = 'active' AND l.page_id = p_page AND l.user_id = p_user AND l.deleted_at IS NULL;
  RETURN FOUND;
END $$;

-- ===== الأدمن =====
CREATE OR REPLACE FUNCTION web.lp_admin_list(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  RETURN (SELECT coalesce(jsonb_agg(x ORDER BY (x->>'status') <> 'pending', x->>'updated_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('page_id', l.page_id, 'slug', l.slug, 'status', l.status, 'title', l.content->>'title', 'email', u.email, 'name', coalesce(u.tenant_name, ''),
      'images', (SELECT count(*) FROM web.landing_images i WHERE i.page_id = l.page_id), 'orders', (SELECT count(*) FROM web.orders o WHERE o.page_id = l.page_id),
      'updated_at', l.updated_at) AS x
    FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id WHERE l.deleted_at IS NULL ORDER BY l.updated_at DESC LIMIT 100) q);
END $$;

CREATE OR REPLACE FUNCTION web.lp_admin_get(p_admin uuid, p_page uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  RETURN (SELECT jsonb_build_object('page_id', l.page_id, 'slug', l.slug, 'status', l.status, 'content', l.content, 'email', u.email, 'reject_reason', l.reject_reason,
    'images', coalesce((SELECT jsonb_agg(jsonb_build_object('idx', i.idx, 'mime', i.mime, 'size', octet_length(i.data)) ORDER BY i.idx) FROM web.landing_images i WHERE i.page_id = l.page_id), '[]'::jsonb))
    FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id WHERE l.page_id = p_page AND l.deleted_at IS NULL);
END $$;

CREATE OR REPLACE FUNCTION web.lp_admin_image_get(p_admin uuid, p_page uuid, p_idx int) RETURNS TABLE (mime text, data bytea)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  RETURN QUERY SELECT i.mime, i.data FROM web.landing_images i JOIN web.landing_pages l ON l.page_id = i.page_id WHERE i.page_id = p_page AND i.idx = p_idx AND l.deleted_at IS NULL;
END $$;

-- قرار الأدمن: approve (من pending فقط) ← العامل ينشرها | reject (سبب 3..200) | disable (أي صفحة)
CREATE OR REPLACE FUNCTION web.lp_admin_decide(p_admin uuid, p_page uuid, p_action text, p_reason text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_reason text := btrim(coalesce(p_reason, '')); pg web.landing_pages%ROWTYPE;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF p_action NOT IN ('approve', 'reject', 'disable') THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  SELECT * INTO pg FROM web.landing_pages WHERE page_id = p_page AND deleted_at IS NULL FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  IF p_action = 'approve' THEN
    IF pg.status <> 'pending' THEN RETURN false; END IF;
    UPDATE web.landing_pages SET status = 'approved', reject_reason = NULL, publish_tries = 0, updated_at = now() WHERE page_id = p_page;
  ELSIF p_action = 'reject' THEN
    IF pg.status <> 'pending' THEN RETURN false; END IF;
    IF char_length(v_reason) NOT BETWEEN 3 AND 200 OR v_reason ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' THEN RAISE EXCEPTION 'bad_reason' USING ERRCODE = '22023'; END IF;
    UPDATE web.landing_pages SET status = 'rejected', reject_reason = v_reason, updated_at = now() WHERE page_id = p_page;
  ELSE
    UPDATE web.landing_pages SET status = 'disabled', reject_reason = nullif(v_reason, ''), updated_at = now() WHERE page_id = p_page;
  END IF;
  RETURN true;
END $$;

-- ===== الطلبات =====
-- استقبال طلب عام (تستدعيه البوابة بعد التحقق من توقيع الخدمة العامة). صفحات «حيّة» فقط، وحدود: 30/ساعة/صفحة، 3/ساعة/هاتف، 20/ساعة/IP
CREATE OR REPLACE FUNCTION web.order_create_public(p_slug text, p_name text, p_phone text, p_gov text, p_district text, p_notes text, p_qty int, p_source jsonb, p_ip_hash text, p_ref text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE pg web.landing_pages%ROWTYPE; v_name text := btrim(coalesce(p_name, '')); v_phone text := btrim(coalesce(p_phone, '')); v_gov text := btrim(coalesce(p_gov, ''));
        v_dist text := nullif(btrim(coalesce(p_district, '')), ''); v_notes text := nullif(btrim(coalesce(p_notes, '')), ''); v_src jsonb := '{}'::jsonb; k text; v text; v_id uuid;
BEGIN
  IF p_ref IS NOT NULL AND p_ref !~ '^[0-9a-f]{32}$' THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF;
  IF p_ref IS NOT NULL THEN SELECT order_id INTO v_id FROM web.orders WHERE client_ref = p_ref; IF FOUND THEN RETURN jsonb_build_object('ok', true, 'order_id', v_id, 'dup', true); END IF; END IF;
  SELECT l.* INTO pg FROM web.landing_pages l JOIN web.users u ON u.user_id = l.user_id AND u.status = 'active'
  WHERE l.slug = lower(btrim(coalesce(p_slug, ''))) AND l.deleted_at IS NULL AND l.published_at IS NOT NULL AND l.status IN ('published', 'approved', 'pending');
  IF NOT FOUND THEN RAISE EXCEPTION 'page_not_live' USING ERRCODE = '22023'; END IF;
  IF char_length(v_name) NOT BETWEEN 2 AND 80 OR v_phone !~ '^07[3-9][0-9]{8}$' OR NOT (v_gov = ANY (web.lp_govs()))
     OR NOT (pg.content->'govs' ? v_gov) OR coalesce(char_length(v_dist), 0) > 80 OR coalesce(char_length(v_notes), 0) > 300
     OR (v_name || coalesce(v_dist, '') || coalesce(v_notes, '')) ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' OR p_qty IS NULL OR p_qty NOT BETWEEN 1 AND 20 THEN
    RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023';
  END IF;
  IF (SELECT count(*) FROM web.orders WHERE page_id = pg.page_id AND created_at > now() - interval '1 hour') >= 30 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.orders WHERE phone = v_phone AND created_at > now() - interval '1 hour') >= 3 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF p_ip_hash IS NOT NULL AND (SELECT count(*) FROM web.orders WHERE ip_hash = p_ip_hash AND created_at > now() - interval '1 hour') >= 20 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF jsonb_typeof(p_source) = 'object' THEN
    FOREACH k IN ARRAY ARRAY['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'ttclid', 'fbclid', 'ScCid', 'ref'] LOOP
      v := btrim(coalesce(p_source->>k, ''));
      IF v <> '' AND char_length(v) <= 120 AND v !~ '[\x01-\x1f\x7f]' THEN v_src := v_src || jsonb_build_object(k, v); END IF;
    END LOOP;
  END IF;
  INSERT INTO web.orders (page_id, user_id, tenant_id, customer_name, phone, governorate, district, notes, qty, source, ip_hash, client_ref)
  VALUES (pg.page_id, pg.user_id, pg.tenant_id, v_name, v_phone, v_gov, v_dist, v_notes, p_qty, v_src, left(coalesce(p_ip_hash, ''), 64), p_ref) RETURNING order_id INTO v_id;
  RETURN jsonb_build_object('ok', true, 'order_id', v_id);
END $$;

-- قائمة الطلبات لصاحبها: counts + rows (فلتر حالة/مصدر اختياري). حد 200
CREATE OR REPLACE FUNCTION web.order_list(p_user uuid, p_status text, p_source text, p_limit int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'counts', (SELECT coalesce(jsonb_object_agg(s, c), '{}'::jsonb) FROM (SELECT status s, count(*) c FROM web.orders WHERE user_id = p_user GROUP BY status) t),
    'sources', (SELECT coalesce(jsonb_object_agg(s, c), '{}'::jsonb) FROM (SELECT coalesce(nullif(source->>'utm_source', ''), 'direct') s, count(*) c FROM web.orders WHERE user_id = p_user GROUP BY 1) t),
    'rows', (SELECT coalesce(jsonb_agg(r ORDER BY r->>'created_at' DESC), '[]'::jsonb) FROM (
      SELECT jsonb_build_object('order_id', o.order_id, 'title', l.content->>'title', 'slug', l.slug, 'name', o.customer_name, 'phone', o.phone, 'gov', o.governorate, 'district', coalesce(o.district, ''),
        'notes', coalesce(o.notes, ''), 'qty', o.qty, 'price', (l.content->>'price')::bigint, 'src', coalesce(nullif(o.source->>'utm_source', ''), 'direct'), 'campaign', coalesce(o.source->>'utm_campaign', ''),
        'status', o.status, 'created_at', o.created_at) AS r
      FROM web.orders o JOIN web.landing_pages l ON l.page_id = o.page_id
      WHERE o.user_id = p_user AND (nullif(p_status, '') IS NULL OR o.status = p_status) AND (nullif(p_source, '') IS NULL OR coalesce(nullif(o.source->>'utm_source', ''), 'direct') = p_source)
      ORDER BY o.created_at DESC LIMIT least(greatest(coalesce(p_limit, 100), 1), 200)) q))
  WHERE EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') $$;

-- عدّاد الشعار على أيقونة «الطلبات»: عدد الطلبات الجديدة (status = new) لصاحبها
CREATE OR REPLACE FUNCTION web.order_new_count(p_user uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT count(*)::int FROM web.orders o JOIN web.users u ON u.user_id = o.user_id AND u.status = 'active' WHERE o.user_id = p_user AND o.status = 'new' $$;

-- تصدير الطلبات (نسخ/تنزيل): نفس فلتر الصفحة، حتى 5000 طلب، لصاحبها فقط
CREATE OR REPLACE FUNCTION web.order_export(p_user uuid, p_status text, p_source text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(r ORDER BY r->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('created_at', o.created_at, 'title', l.content->>'title', 'name', o.customer_name, 'phone', o.phone, 'gov', o.governorate, 'district', coalesce(o.district, ''),
      'notes', coalesce(o.notes, ''), 'qty', o.qty, 'price', (l.content->>'price')::bigint, 'src', coalesce(nullif(o.source->>'utm_source', ''), 'direct'), 'campaign', coalesce(o.source->>'utm_campaign', ''), 'status', o.status) AS r
    FROM web.orders o JOIN web.landing_pages l ON l.page_id = o.page_id JOIN web.users u ON u.user_id = o.user_id AND u.status = 'active'
    WHERE o.user_id = p_user AND (nullif(p_status, '') IS NULL OR o.status = p_status) AND (nullif(p_source, '') IS NULL OR coalesce(nullif(o.source->>'utm_source', ''), 'direct') = p_source)
    ORDER BY o.created_at DESC LIMIT 5000) q $$;

CREATE OR REPLACE FUNCTION web.order_set_status(p_user uuid, p_order uuid, p_status text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_status NOT IN ('new', 'confirmed', 'delivered', 'canceled') THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  UPDATE web.orders o SET status = p_status, updated_at = now() FROM web.users u WHERE u.user_id = o.user_id AND u.status = 'active' AND o.order_id = p_order AND o.user_id = p_user;
  RETURN FOUND;
END $$;

DO $$ DECLARE f text; BEGIN
  FOR f IN SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname IN
    ('lp_govs','lp_auto','lp_live_status','lp_clean','lp_save','lp_get','lp_list','lp_image_put','lp_image_del','lp_image_get','lp_submit','lp_disable','lp_admin_list','lp_admin_get','lp_admin_image_get','lp_admin_decide','order_create_public','order_list','order_set_status','order_new_count','order_export') LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f);
    EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.lp_auto(), web.lp_save(uuid, uuid, text, jsonb), web.lp_get(uuid, uuid), web.lp_list(uuid), web.lp_image_put(uuid, uuid, int, text, bytea), web.lp_image_del(uuid, uuid, int),
  web.lp_image_get(uuid, uuid, int), web.lp_submit(uuid, uuid), web.lp_disable(uuid, uuid, boolean), web.lp_admin_list(uuid), web.lp_admin_get(uuid, uuid), web.lp_admin_image_get(uuid, uuid, int),
  web.lp_admin_decide(uuid, uuid, text, text), web.order_create_public(text, text, text, text, text, text, int, jsonb, text, text), web.order_list(uuid, text, text, int), web.order_set_status(uuid, uuid, text), web.order_new_count(uuid), web.order_export(uuid, text, text) TO web_rt;
