-- 114_web_shops.sql : (v73) «المحل الرقمي»: منيو + عروض بصفحة عامة /m/<slug> وQR لمحل/مطعم/كوفي. صاحب المحل = مستخدم الموقع نفسه (إيميل + كلمة سر).
-- الصفحة العامة تنخدم من البوابة (دالة web.shop_public فقط؛ بدون نشر/عامل)؛ كل الدوال SECURITY DEFINER، عزل user/tenant داخل الدالة، الدور web_rt ما يلمس الجداول.
-- حدود: عدد المحلات حسب الباقة (web.plan_shops)، 12 قسم، 80 صنف، 20 عرض، صورة ≤400KB، مجموع صور المحل ≤12MB. يُطبَّق بـinstall ويُعاد بأمان.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.shops (
  shop_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  slug text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{3,38}[a-z0-9]$'),
  biz_type text NOT NULL DEFAULT 'restaurant' CHECK (biz_type IN ('restaurant', 'cafe', 'shop', 'other')),
  name text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 60),
  tagline text NOT NULL DEFAULT '' CHECK (char_length(tagline) <= 80),
  city text NOT NULL DEFAULT '' CHECK (char_length(city) <= 40),
  color text NOT NULL DEFAULT '#3b2417' CHECK (color ~ '^#[0-9a-fA-F]{6}$'),
  phone text NOT NULL DEFAULT '' CHECK (phone = '' OR phone ~ '^07[3-9][0-9]{8}$'),
  open_h int CHECK (open_h IS NULL OR open_h BETWEEN 0 AND 23),
  close_h int CHECK (close_h IS NULL OR close_h BETWEEN 0 AND 23),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'live', 'disabled')),
  admin_off boolean NOT NULL DEFAULT false,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE UNIQUE INDEX IF NOT EXISTS web_shops_slug_uq ON web.shops (slug);
CREATE INDEX IF NOT EXISTS web_shops_user_idx ON web.shops (user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS web.shop_sections (
  section_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  shop_id uuid NOT NULL REFERENCES web.shops(shop_id) ON DELETE CASCADE,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 40),
  pos int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_shop_sections_idx ON web.shop_sections (shop_id, pos, created_at);
CREATE TABLE IF NOT EXISTS web.shop_items (
  item_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  shop_id uuid NOT NULL REFERENCES web.shops(shop_id) ON DELETE CASCADE,
  section_id uuid REFERENCES web.shop_sections(section_id) ON DELETE SET NULL,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  price bigint NOT NULL CHECK (price BETWEEN 1 AND 999999999),
  descr text NOT NULL DEFAULT '' CHECK (char_length(descr) <= 120),
  available boolean NOT NULL DEFAULT true,
  pos int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_shop_items_idx ON web.shop_items (shop_id, pos, created_at);
CREATE TABLE IF NOT EXISTS web.shop_offers (
  offer_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  shop_id uuid NOT NULL REFERENCES web.shops(shop_id) ON DELETE CASCADE,
  title text NOT NULL CHECK (char_length(title) BETWEEN 2 AND 60),
  detail text NOT NULL DEFAULT '' CHECK (char_length(detail) <= 160),
  price bigint CHECK (price IS NULL OR price BETWEEN 1 AND 999999999),
  old_price bigint CHECK (old_price IS NULL OR old_price BETWEEN 1 AND 999999999),
  starts_on date,
  ends_on date,
  active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (starts_on IS NULL OR ends_on IS NULL OR ends_on >= starts_on),
  CHECK (old_price IS NULL OR price IS NULL OR old_price > price));
CREATE INDEX IF NOT EXISTS web_shop_offers_idx ON web.shop_offers (shop_id, created_at);
CREATE TABLE IF NOT EXISTS web.shop_images (
  shop_id uuid NOT NULL REFERENCES web.shops(shop_id) ON DELETE CASCADE,
  ref text NOT NULL CHECK (ref = 'logo' OR ref ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'),
  mime text NOT NULL CHECK (mime IN ('image/jpeg', 'image/png', 'image/webp')),
  data bytea NOT NULL CHECK (octet_length(data) BETWEEN 100 AND 409600),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (shop_id, ref));
REVOKE ALL ON web.shops, web.shop_sections, web.shop_items, web.shop_offers, web.shop_images FROM PUBLIC;

-- نص نظيف بطول محدد (يرفع bad_content)
CREATE OR REPLACE FUNCTION web.shop_txt(p text, lo int, hi int) RETURNS text LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog AS $$
DECLARE v text := btrim(coalesce(p, ''));
BEGIN
  IF v ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' OR char_length(v) NOT BETWEEN lo AND hi THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  RETURN v;
END $$;

-- عدد المحلات حسب الباقة: بدون باقة/تجربة 1، Starter 1، Power 3، Titan 10
CREATE OR REPLACE FUNCTION web.plan_shops(p_user uuid) RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE web.plan_tier(p_user) WHEN 'p2' THEN 3 WHEN 'p3' THEN 10 ELSE 1 END $$;

-- محل المستخدم (يقفل الصف) أو يرفع not_found. مساعد داخلي.
CREATE OR REPLACE FUNCTION web.shop_mine(p_user uuid, p_shop uuid) RETURNS web.shops LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  SELECT sh.* INTO s FROM web.shops sh JOIN web.users u ON u.user_id = sh.user_id AND u.status = 'active'
    WHERE sh.shop_id = p_shop AND sh.user_id = p_user AND sh.deleted_at IS NULL FOR UPDATE OF sh;
  IF NOT FOUND THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  RETURN s;
END $$;

-- إنشاء/تعديل محل. p_c: name, biz_type, tagline, city, color, phone, open_h, close_h
CREATE OR REPLACE FUNCTION web.shop_save(p_user uuid, p_shop uuid, p_hint text, p_c jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE u web.users%ROWTYPE; s web.shops%ROWTYPE; v_name text; v_tag text; v_city text; v_color text; v_phone text; v_type text; v_open int; v_close int; v_hint text; v_slug text; v_try int := 0;
BEGIN
  SELECT * INTO u FROM web.users WHERE user_id = p_user AND status = 'active';
  IF NOT FOUND THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF jsonb_typeof(p_c) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_name := web.shop_txt(p_c->>'name', 2, 60); v_tag := web.shop_txt(p_c->>'tagline', 0, 80); v_city := web.shop_txt(p_c->>'city', 0, 40);
  v_type := coalesce(nullif(p_c->>'biz_type', ''), 'restaurant'); IF v_type NOT IN ('restaurant', 'cafe', 'shop', 'other') THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_color := coalesce(nullif(p_c->>'color', ''), '#3b2417'); IF v_color !~ '^#[0-9a-fA-F]{6}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_phone := btrim(coalesce(p_c->>'phone', '')); IF v_phone <> '' AND v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p_c->>'open_h', '') <> '' THEN IF p_c->>'open_h' !~ '^[0-9]{1,2}$' OR (p_c->>'open_h')::int > 23 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF; v_open := (p_c->>'open_h')::int; END IF;
  IF coalesce(p_c->>'close_h', '') <> '' THEN IF p_c->>'close_h' !~ '^[0-9]{1,2}$' OR (p_c->>'close_h')::int > 23 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF; v_close := (p_c->>'close_h')::int; END IF;
  IF (v_open IS NULL) <> (v_close IS NULL) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_shop IS NULL THEN
    IF (SELECT count(*) FROM web.shops WHERE user_id = p_user AND deleted_at IS NULL) >= web.plan_shops(p_user) THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    v_hint := btrim(left(regexp_replace(lower(coalesce(p_hint, '')), '[^a-z0-9]+', '-', 'g'), 20), '-');
    IF char_length(v_hint) < 2 THEN v_hint := 'shop'; END IF;
    LOOP
      v_slug := v_hint || '-' || substr(md5(random()::text || clock_timestamp()::text), 1, 6);
      BEGIN
        INSERT INTO web.shops (user_id, tenant_id, slug, biz_type, name, tagline, city, color, phone, open_h, close_h)
        VALUES (p_user, u.tenant_id, v_slug, v_type, v_name, v_tag, v_city, v_color, v_phone, v_open, v_close) RETURNING * INTO s;
        EXIT;
      EXCEPTION WHEN unique_violation THEN v_try := v_try + 1; IF v_try > 5 THEN RAISE; END IF;
      END;
    END LOOP;
  ELSE
    s := web.shop_mine(p_user, p_shop);
    UPDATE web.shops SET biz_type = v_type, name = v_name, tagline = v_tag, city = v_city, color = v_color, phone = v_phone, open_h = v_open, close_h = v_close, updated_at = now()
      WHERE shop_id = p_shop RETURNING * INTO s;
  END IF;
  RETURN jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'status', s.status);
END $$;

CREATE OR REPLACE FUNCTION web.shop_get(p_user uuid, p_shop uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'status', s.status, 'admin_off', s.admin_off, 'biz_type', s.biz_type, 'name', s.name, 'tagline', s.tagline, 'city', s.city,
    'color', s.color, 'phone', s.phone, 'open_h', s.open_h, 'close_h', s.close_h,
    'logo', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = 'logo'),
    'sections', coalesce((SELECT jsonb_agg(jsonb_build_object('section_id', c.section_id, 'name', c.name) ORDER BY c.pos, c.created_at) FROM web.shop_sections c WHERE c.shop_id = s.shop_id), '[]'::jsonb),
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object('item_id', t.item_id, 'section_id', t.section_id, 'name', t.name, 'price', t.price, 'descr', t.descr, 'available', t.available,
        'img', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = t.item_id::text)) ORDER BY t.pos, t.created_at) FROM web.shop_items t WHERE t.shop_id = s.shop_id), '[]'::jsonb),
    'offers', coalesce((SELECT jsonb_agg(jsonb_build_object('offer_id', o.offer_id, 'title', o.title, 'detail', o.detail, 'price', o.price, 'old_price', o.old_price,
        'starts_on', o.starts_on, 'ends_on', o.ends_on, 'active', o.active) ORDER BY o.created_at DESC) FROM web.shop_offers o WHERE o.shop_id = s.shop_id), '[]'::jsonb),
    'today', (now() AT TIME ZONE 'Asia/Baghdad')::date)
  FROM web.shops s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.shop_id = p_shop AND s.user_id = p_user AND s.deleted_at IS NULL $$;

CREATE OR REPLACE FUNCTION web.shop_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'status', s.status, 'admin_off', s.admin_off, 'name', s.name, 'biz_type', s.biz_type,
    'items', (SELECT count(*) FROM web.shop_items t WHERE t.shop_id = s.shop_id), 'offers', (SELECT count(*) FROM web.shop_offers o WHERE o.shop_id = s.shop_id)) ORDER BY s.created_at DESC), '[]'::jsonb)
  FROM web.shops s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active' WHERE s.user_id = p_user AND s.deleted_at IS NULL $$;

-- أقسام
CREATE OR REPLACE FUNCTION web.shop_section_save(p_user uuid, p_shop uuid, p_section uuid, p_name text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; v_name text; v_id uuid;
BEGIN
  s := web.shop_mine(p_user, p_shop); v_name := web.shop_txt(p_name, 1, 40);
  IF p_section IS NULL THEN
    IF (SELECT count(*) FROM web.shop_sections WHERE shop_id = p_shop) >= 12 THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    INSERT INTO web.shop_sections (shop_id, name, pos) VALUES (p_shop, v_name, coalesce((SELECT max(pos) + 1 FROM web.shop_sections WHERE shop_id = p_shop), 0)) RETURNING section_id INTO v_id;
  ELSE
    UPDATE web.shop_sections SET name = v_name WHERE section_id = p_section AND shop_id = p_shop RETURNING section_id INTO v_id;
    IF v_id IS NULL THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  END IF;
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION web.shop_section_del(p_user uuid, p_shop uuid, p_section uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  DELETE FROM web.shop_sections WHERE section_id = p_section AND shop_id = p_shop;      -- الأصناف تبقى بلا قسم (SET NULL)
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN FOUND;
END $$;

-- أصناف
CREATE OR REPLACE FUNCTION web.shop_item_save(p_user uuid, p_shop uuid, p_item uuid, p_section uuid, p_name text, p_price bigint, p_descr text, p_available boolean) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; v_name text; v_descr text; v_id uuid;
BEGIN
  s := web.shop_mine(p_user, p_shop); v_name := web.shop_txt(p_name, 1, 60); v_descr := web.shop_txt(p_descr, 0, 120);
  IF p_price IS NULL OR p_price NOT BETWEEN 1 AND 999999999 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_section IS NOT NULL AND NOT EXISTS (SELECT 1 FROM web.shop_sections WHERE section_id = p_section AND shop_id = p_shop) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_item IS NULL THEN
    IF (SELECT count(*) FROM web.shop_items WHERE shop_id = p_shop) >= 80 THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    INSERT INTO web.shop_items (shop_id, section_id, name, price, descr, available, pos) VALUES (p_shop, p_section, v_name, p_price, v_descr, coalesce(p_available, true),
      coalesce((SELECT max(pos) + 1 FROM web.shop_items WHERE shop_id = p_shop), 0)) RETURNING item_id INTO v_id;
  ELSE
    UPDATE web.shop_items SET section_id = p_section, name = v_name, price = p_price, descr = v_descr, available = coalesce(p_available, available) WHERE item_id = p_item AND shop_id = p_shop RETURNING item_id INTO v_id;
    IF v_id IS NULL THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  END IF;
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION web.shop_item_set(p_user uuid, p_shop uuid, p_item uuid, p_available boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  UPDATE web.shop_items SET available = coalesce(p_available, available) WHERE item_id = p_item AND shop_id = p_shop;
  IF FOUND THEN UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop; END IF;
  RETURN FOUND;
END $$;

CREATE OR REPLACE FUNCTION web.shop_item_del(p_user uuid, p_shop uuid, p_item uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  DELETE FROM web.shop_items WHERE item_id = p_item AND shop_id = p_shop;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.shop_images WHERE shop_id = p_shop AND ref = p_item::text;
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN true;
END $$;

-- عروض (تاريخ بدء/انتهاء اختياري بتوقيت بغداد)
CREATE OR REPLACE FUNCTION web.shop_offer_save(p_user uuid, p_shop uuid, p_offer uuid, p_title text, p_detail text, p_price bigint, p_old bigint, p_from date, p_to date) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; v_title text; v_detail text; v_id uuid;
BEGIN
  s := web.shop_mine(p_user, p_shop); v_title := web.shop_txt(p_title, 2, 60); v_detail := web.shop_txt(p_detail, 0, 160);
  IF (p_price IS NOT NULL AND p_price NOT BETWEEN 1 AND 999999999) OR (p_old IS NOT NULL AND (p_old NOT BETWEEN 1 AND 999999999 OR p_price IS NULL OR p_old <= p_price))
     OR (p_from IS NOT NULL AND p_to IS NOT NULL AND p_to < p_from) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_offer IS NULL THEN
    IF (SELECT count(*) FROM web.shop_offers WHERE shop_id = p_shop) >= 20 THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    INSERT INTO web.shop_offers (shop_id, title, detail, price, old_price, starts_on, ends_on) VALUES (p_shop, v_title, v_detail, p_price, p_old, p_from, p_to) RETURNING offer_id INTO v_id;
  ELSE
    UPDATE web.shop_offers SET title = v_title, detail = v_detail, price = p_price, old_price = p_old, starts_on = p_from, ends_on = p_to WHERE offer_id = p_offer AND shop_id = p_shop RETURNING offer_id INTO v_id;
    IF v_id IS NULL THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  END IF;
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION web.shop_offer_set(p_user uuid, p_shop uuid, p_offer uuid, p_active boolean, p_delete boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  IF coalesce(p_delete, false) THEN DELETE FROM web.shop_offers WHERE offer_id = p_offer AND shop_id = p_shop;
  ELSE UPDATE web.shop_offers SET active = coalesce(p_active, active) WHERE offer_id = p_offer AND shop_id = p_shop; END IF;
  IF FOUND THEN UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop; END IF;
  RETURN FOUND;
END $$;

-- صور: logo أو item uuid؛ JPEG/PNG/WebP بالـmagic bytes، ≤400KB، مجموع المحل ≤12MB
CREATE OR REPLACE FUNCTION web.shop_image_put(p_user uuid, p_shop uuid, p_ref text, p_mime text, p_data bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; ok boolean; old_sz bigint;
BEGIN
  IF p_data IS NULL OR octet_length(p_data) NOT BETWEEN 100 AND 409600 OR p_ref IS NULL THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  ok := CASE p_mime
    WHEN 'image/jpeg' THEN substring(p_data from 1 for 3) = '\xffd8ff'::bytea
    WHEN 'image/png' THEN substring(p_data from 1 for 8) = '\x89504e470d0a1a0a'::bytea
    WHEN 'image/webp' THEN substring(p_data from 1 for 4) = '\x52494646'::bytea AND substring(p_data from 9 for 4) = '\x57454250'::bytea
    ELSE false END;
  IF NOT coalesce(ok, false) THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  s := web.shop_mine(p_user, p_shop);
  IF p_ref <> 'logo' AND NOT EXISTS (SELECT 1 FROM web.shop_items WHERE shop_id = p_shop AND item_id::text = p_ref) THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  SELECT coalesce(octet_length(data), 0) INTO old_sz FROM web.shop_images WHERE shop_id = p_shop AND ref = p_ref;
  IF (SELECT coalesce(sum(octet_length(data)), 0) FROM web.shop_images WHERE shop_id = p_shop) - coalesce(old_sz, 0) + octet_length(p_data) > 12582912 THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.shop_images (shop_id, ref, mime, data) VALUES (p_shop, p_ref, p_mime, p_data) ON CONFLICT (shop_id, ref) DO UPDATE SET mime = EXCLUDED.mime, data = EXCLUDED.data, created_at = now();
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.shop_image_del(p_user uuid, p_shop uuid, p_ref text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  DELETE FROM web.shop_images WHERE shop_id = p_shop AND ref = p_ref;
  IF FOUND THEN UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop; END IF;
  RETURN FOUND;
END $$;

CREATE OR REPLACE FUNCTION web.shop_image_get(p_user uuid, p_shop uuid, p_ref text) RETURNS TABLE (mime text, data bytea)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT i.mime, i.data FROM web.shop_images i JOIN web.shops s ON s.shop_id = i.shop_id JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE i.shop_id = p_shop AND i.ref = p_ref AND s.user_id = p_user AND s.deleted_at IS NULL $$;

-- نشر/إيقاف. النشر يحتاج صنف أو عرض واحد على الأقل، وما يرجع إذا أوقفه الأدمن
CREATE OR REPLACE FUNCTION web.shop_publish(p_user uuid, p_shop uuid, p_live boolean) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  IF coalesce(p_live, false) THEN
    IF s.admin_off THEN RAISE EXCEPTION 'admin_off' USING ERRCODE = '42501'; END IF;
    IF NOT EXISTS (SELECT 1 FROM web.shop_items WHERE shop_id = p_shop) AND NOT EXISTS (SELECT 1 FROM web.shop_offers WHERE shop_id = p_shop) THEN RAISE EXCEPTION 'empty_shop' USING ERRCODE = '22023'; END IF;
    UPDATE web.shops SET status = 'live', updated_at = now() WHERE shop_id = p_shop;
    RETURN 'live';
  END IF;
  UPDATE web.shops SET status = 'disabled', updated_at = now() WHERE shop_id = p_shop;
  RETURN 'disabled';
END $$;

CREATE OR REPLACE FUNCTION web.shop_delete(p_user uuid, p_shop uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  UPDATE web.shops SET status = 'disabled', deleted_at = now(), updated_at = now() WHERE shop_id = p_shop;
  RETURN true;
END $$;

-- ===== عام (بدون دخول): المحل الحيّ فقط، بدون أي معرّف مستخدم. العروض الفعّالة اليوم (توقيت بغداد) فقط =====
CREATE OR REPLACE FUNCTION web.shop_public(p_slug text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('slug', s.slug, 'biz_type', s.biz_type, 'name', s.name, 'tagline', s.tagline, 'city', s.city, 'color', s.color, 'phone', s.phone, 'open_h', s.open_h, 'close_h', s.close_h,
    'v', extract(epoch FROM s.updated_at)::bigint,
    'logo', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = 'logo'),
    'sections', coalesce((SELECT jsonb_agg(jsonb_build_object('section_id', c.section_id, 'name', c.name) ORDER BY c.pos, c.created_at) FROM web.shop_sections c WHERE c.shop_id = s.shop_id), '[]'::jsonb),
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object('item_id', t.item_id, 'section_id', t.section_id, 'name', t.name, 'price', t.price, 'descr', t.descr, 'available', t.available,
        'img', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = t.item_id::text)) ORDER BY t.pos, t.created_at) FROM web.shop_items t WHERE t.shop_id = s.shop_id), '[]'::jsonb),
    'offers', coalesce((SELECT jsonb_agg(jsonb_build_object('title', o.title, 'detail', o.detail, 'price', o.price, 'old_price', o.old_price, 'ends_on', o.ends_on) ORDER BY o.created_at DESC) FROM web.shop_offers o
        WHERE o.shop_id = s.shop_id AND o.active AND (o.starts_on IS NULL OR o.starts_on <= (now() AT TIME ZONE 'Asia/Baghdad')::date) AND (o.ends_on IS NULL OR o.ends_on >= (now() AT TIME ZONE 'Asia/Baghdad')::date)), '[]'::jsonb),
    'hour', extract(hour FROM (now() AT TIME ZONE 'Asia/Baghdad'))::int)
  FROM web.shops s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.slug = p_slug AND s.status = 'live' AND NOT s.admin_off AND s.deleted_at IS NULL $$;

CREATE OR REPLACE FUNCTION web.shop_public_image(p_slug text, p_ref text) RETURNS TABLE (mime text, data bytea)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT i.mime, i.data FROM web.shop_images i JOIN web.shops s ON s.shop_id = i.shop_id JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.slug = p_slug AND i.ref = p_ref AND s.status = 'live' AND NOT s.admin_off AND s.deleted_at IS NULL $$;

-- ===== الأدمن =====
CREATE OR REPLACE FUNCTION web.shop_admin_list(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  RETURN (SELECT coalesce(jsonb_agg(x ORDER BY x->>'updated_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'name', s.name, 'status', s.status, 'admin_off', s.admin_off, 'email', u.email,
      'items', (SELECT count(*) FROM web.shop_items t WHERE t.shop_id = s.shop_id), 'updated_at', s.updated_at) AS x
    FROM web.shops s JOIN web.users u ON u.user_id = s.user_id WHERE s.deleted_at IS NULL ORDER BY s.updated_at DESC LIMIT 100) q);
END $$;

CREATE OR REPLACE FUNCTION web.shop_admin_off(p_admin uuid, p_shop uuid, p_off boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  UPDATE web.shops SET admin_off = coalesce(p_off, false), status = CASE WHEN coalesce(p_off, false) THEN 'disabled' ELSE status END, updated_at = now() WHERE shop_id = p_shop AND deleted_at IS NULL;
  RETURN FOUND;
END $$;

DO $$ DECLARE f text; BEGIN
  FOR f IN SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname IN
    ('shop_txt','plan_shops','shop_mine','shop_save','shop_get','shop_list','shop_section_save','shop_section_del','shop_item_save','shop_item_set','shop_item_del','shop_offer_save','shop_offer_set',
     'shop_image_put','shop_image_del','shop_image_get','shop_publish','shop_delete','shop_public','shop_public_image','shop_admin_list','shop_admin_off') LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f);
    EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.plan_shops(uuid), web.shop_save(uuid, uuid, text, jsonb), web.shop_get(uuid, uuid), web.shop_list(uuid), web.shop_section_save(uuid, uuid, uuid, text), web.shop_section_del(uuid, uuid, uuid),
  web.shop_item_save(uuid, uuid, uuid, uuid, text, bigint, text, boolean), web.shop_item_set(uuid, uuid, uuid, boolean), web.shop_item_del(uuid, uuid, uuid),
  web.shop_offer_save(uuid, uuid, uuid, text, text, bigint, bigint, date, date), web.shop_offer_set(uuid, uuid, uuid, boolean, boolean),
  web.shop_image_put(uuid, uuid, text, text, bytea), web.shop_image_del(uuid, uuid, text), web.shop_image_get(uuid, uuid, text), web.shop_publish(uuid, uuid, boolean), web.shop_delete(uuid, uuid),
  web.shop_public(text), web.shop_public_image(text, text), web.shop_admin_list(uuid), web.shop_admin_off(uuid, uuid, boolean) TO web_rt;
