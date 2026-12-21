-- 116_web_shop_store.sql : (v75) «المحل الرقمي» للفساتين والمنتجات: منتج بتفاصيل كاملة (قبل الخصم، وصف، قياسات، ألوان، حتى 4 صور) + طلب شراء من الزبون (منتج واحد بالطلب، الدفع عند الاستلام)
-- يعيد استعمال web.orders وصندوق «الطلبات» (page_id صار اختيارياً + shop_id/item_*). تُطبَّق **آخراً** (بعد 106 و114) لأن install يعيد تطبيقهما فيرجعان نسخهما القديمة من الدوال؛ كلها CREATE OR REPLACE. مخطط web فقط.
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.shops DROP CONSTRAINT IF EXISTS shops_biz_type_check;
ALTER TABLE web.shops ADD CONSTRAINT shops_biz_type_check CHECK (biz_type IN ('restaurant', 'cafe', 'shop', 'fashion', 'other'));
ALTER TABLE web.shops ADD COLUMN IF NOT EXISTS orders_on boolean NOT NULL DEFAULT false;
ALTER TABLE web.shop_items ADD COLUMN IF NOT EXISTS old_price bigint CHECK (old_price IS NULL OR old_price BETWEEN 1 AND 999999999);
ALTER TABLE web.shop_items ADD COLUMN IF NOT EXISTS details text NOT NULL DEFAULT '';
ALTER TABLE web.shop_items ADD COLUMN IF NOT EXISTS sizes text[] NOT NULL DEFAULT '{}';
ALTER TABLE web.shop_items ADD COLUMN IF NOT EXISTS colors text[] NOT NULL DEFAULT '{}';
ALTER TABLE web.shop_items DROP CONSTRAINT IF EXISTS shop_items_details_check;
ALTER TABLE web.shop_items ADD CONSTRAINT shop_items_details_check CHECK (char_length(details) <= 600);
ALTER TABLE web.shop_images DROP CONSTRAINT IF EXISTS shop_images_ref_check;
ALTER TABLE web.shop_images ADD CONSTRAINT shop_images_ref_check CHECK (ref = 'logo' OR ref ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(:[2-4])?$');
-- الطلبات: صفحة هبوط أو محل (واحد فقط)
ALTER TABLE web.orders ALTER COLUMN page_id DROP NOT NULL;
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS shop_id uuid REFERENCES web.shops(shop_id) ON DELETE CASCADE;
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS item_id uuid;
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS item_name text;
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS item_price bigint;
ALTER TABLE web.orders ADD COLUMN IF NOT EXISTS variant text;
ALTER TABLE web.orders DROP CONSTRAINT IF EXISTS orders_source_target_check;
ALTER TABLE web.orders ADD CONSTRAINT orders_source_target_check CHECK ((page_id IS NULL) <> (shop_id IS NULL));
ALTER TABLE web.orders DROP CONSTRAINT IF EXISTS orders_variant_check;
ALTER TABLE web.orders ADD CONSTRAINT orders_variant_check CHECK (variant IS NULL OR char_length(variant) <= 80);
CREATE INDEX IF NOT EXISTS web_orders_shop_idx ON web.orders (shop_id, created_at DESC) WHERE shop_id IS NOT NULL;

-- قائمة نظيفة (قياسات/ألوان): عناصر 1..p_len حرف، بدون محارف تحكم، فريدة، حتى p_max
-- المالك (الأدمن) بلا حد محلات: باقي المستخدمين حسب الباقة (1 / 3 / 10)
CREATE OR REPLACE FUNCTION web.plan_shops(p_user uuid) RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN 1000
              ELSE CASE web.plan_tier(p_user) WHEN 'p2' THEN 3 WHEN 'p3' THEN 10 ELSE 1 END END $$;

CREATE OR REPLACE FUNCTION web.shop_list_clean(p text[], p_max int, p_len int) RETURNS text[] LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog AS $$
DECLARE r text[] := '{}'; e text; v text;
BEGIN
  IF p IS NULL THEN RETURN r; END IF;
  FOREACH e IN ARRAY p LOOP
    v := btrim(coalesce(e, ''));
    IF v = '' THEN CONTINUE; END IF;
    IF v ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f,|]' OR char_length(v) > p_len THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
    IF NOT (v = ANY (r)) THEN r := r || v; END IF;
  END LOOP;
  IF coalesce(array_length(r, 1), 0) > p_max THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  RETURN r;
END $$;

-- محل: + fashion + orders_on (غائب = يبقى الموجود، وعند الإنشاء الافتراضي true لغير المنيو)
CREATE OR REPLACE FUNCTION web.shop_save(p_user uuid, p_shop uuid, p_hint text, p_c jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE u web.users%ROWTYPE; s web.shops%ROWTYPE; v_name text; v_tag text; v_city text; v_color text; v_phone text; v_type text; v_open int; v_close int; v_hint text; v_slug text; v_try int := 0; v_orders boolean;
BEGIN
  SELECT * INTO u FROM web.users WHERE user_id = p_user AND status = 'active';
  IF NOT FOUND THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF jsonb_typeof(p_c) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_name := web.shop_txt(p_c->>'name', 2, 60); v_tag := web.shop_txt(p_c->>'tagline', 0, 80); v_city := web.shop_txt(p_c->>'city', 0, 40);
  v_type := coalesce(nullif(p_c->>'biz_type', ''), 'restaurant'); IF v_type NOT IN ('restaurant', 'cafe', 'shop', 'fashion', 'other') THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_color := coalesce(nullif(p_c->>'color', ''), '#3b2417'); IF v_color !~ '^#[0-9a-fA-F]{6}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_phone := btrim(coalesce(p_c->>'phone', '')); IF v_phone <> '' AND v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p_c->>'open_h', '') <> '' THEN IF p_c->>'open_h' !~ '^[0-9]{1,2}$' OR (p_c->>'open_h')::int > 23 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF; v_open := (p_c->>'open_h')::int; END IF;
  IF coalesce(p_c->>'close_h', '') <> '' THEN IF p_c->>'close_h' !~ '^[0-9]{1,2}$' OR (p_c->>'close_h')::int > 23 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF; v_close := (p_c->>'close_h')::int; END IF;
  IF (v_open IS NULL) <> (v_close IS NULL) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p_c->>'orders_on', '') NOT IN ('', 'true', 'false') THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_shop IS NULL THEN
    IF (SELECT count(*) FROM web.shops WHERE user_id = p_user AND deleted_at IS NULL) >= web.plan_shops(p_user) THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    v_orders := coalesce(nullif(p_c->>'orders_on', '')::boolean, v_type NOT IN ('restaurant', 'cafe'));
    v_hint := btrim(left(regexp_replace(lower(coalesce(p_hint, '')), '[^a-z0-9]+', '-', 'g'), 20), '-');
    IF char_length(v_hint) < 2 THEN v_hint := 'shop'; END IF;
    LOOP
      v_slug := v_hint || '-' || substr(md5(random()::text || clock_timestamp()::text), 1, 6);
      BEGIN
        INSERT INTO web.shops (user_id, tenant_id, slug, biz_type, name, tagline, city, color, phone, open_h, close_h, orders_on)
        VALUES (p_user, u.tenant_id, v_slug, v_type, v_name, v_tag, v_city, v_color, v_phone, v_open, v_close, v_orders) RETURNING * INTO s;
        EXIT;
      EXCEPTION WHEN unique_violation THEN v_try := v_try + 1; IF v_try > 5 THEN RAISE; END IF;
      END;
    END LOOP;
  ELSE
    s := web.shop_mine(p_user, p_shop);
    v_orders := coalesce(nullif(p_c->>'orders_on', '')::boolean, s.orders_on);
    UPDATE web.shops SET biz_type = v_type, name = v_name, tagline = v_tag, city = v_city, color = v_color, phone = v_phone, open_h = v_open, close_h = v_close, orders_on = v_orders, updated_at = now()
      WHERE shop_id = p_shop RETURNING * INTO s;
  END IF;
  RETURN jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'status', s.status);
END $$;

-- منتج بتفاصيل كاملة (يحلّ محل التوقيع القديم ذي 8 معاملات)
DROP FUNCTION IF EXISTS web.shop_item_save(uuid, uuid, uuid, uuid, text, bigint, text, boolean);
CREATE OR REPLACE FUNCTION web.shop_item_save(p_user uuid, p_shop uuid, p_item uuid, p_section uuid, p_name text, p_price bigint, p_descr text, p_available boolean,
                                               p_old bigint, p_details text, p_sizes text[], p_colors text[]) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; v_name text; v_descr text; v_details text; v_sizes text[]; v_colors text[]; v_id uuid;
BEGIN
  s := web.shop_mine(p_user, p_shop); v_name := web.shop_txt(p_name, 1, 60); v_descr := web.shop_txt(p_descr, 0, 120); v_details := web.shop_txt(p_details, 0, 600);
  v_sizes := web.shop_list_clean(p_sizes, 12, 12); v_colors := web.shop_list_clean(p_colors, 12, 20);
  IF p_price IS NULL OR p_price NOT BETWEEN 1 AND 999999999 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_old IS NOT NULL AND (p_old NOT BETWEEN 1 AND 999999999 OR p_old <= p_price) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_section IS NOT NULL AND NOT EXISTS (SELECT 1 FROM web.shop_sections WHERE section_id = p_section AND shop_id = p_shop) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p_item IS NULL THEN
    IF (SELECT count(*) FROM web.shop_items WHERE shop_id = p_shop) >= (CASE WHEN EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.is_admin) THEN 1000 ELSE 80 END) THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
    INSERT INTO web.shop_items (shop_id, section_id, name, price, descr, available, pos, old_price, details, sizes, colors) VALUES (p_shop, p_section, v_name, p_price, v_descr, coalesce(p_available, true),
      coalesce((SELECT max(pos) + 1 FROM web.shop_items WHERE shop_id = p_shop), 0), p_old, v_details, v_sizes, v_colors) RETURNING item_id INTO v_id;
  ELSE
    UPDATE web.shop_items SET section_id = p_section, name = v_name, price = p_price, descr = v_descr, available = coalesce(p_available, available), old_price = p_old, details = v_details, sizes = v_sizes, colors = v_colors
      WHERE item_id = p_item AND shop_id = p_shop RETURNING item_id INTO v_id;
    IF v_id IS NULL THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  END IF;
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN v_id;
END $$;

-- حذف صنف يحذف كل صوره (ref أو ref:n)
CREATE OR REPLACE FUNCTION web.shop_item_del(p_user uuid, p_shop uuid, p_item uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE;
BEGIN
  s := web.shop_mine(p_user, p_shop);
  DELETE FROM web.shop_items WHERE item_id = p_item AND shop_id = p_shop;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.shop_images WHERE shop_id = p_shop AND (ref = p_item::text OR ref LIKE p_item::text || ':%');
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN true;
END $$;

-- صور: logo | item | item:2..4
CREATE OR REPLACE FUNCTION web.shop_image_put(p_user uuid, p_shop uuid, p_ref text, p_mime text, p_data bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; ok boolean; old_sz bigint; v_base text;
BEGIN
  IF p_data IS NULL OR octet_length(p_data) NOT BETWEEN 100 AND 409600 OR p_ref IS NULL OR (p_ref <> 'logo' AND p_ref !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(:[2-4])?$') THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  ok := CASE p_mime
    WHEN 'image/jpeg' THEN substring(p_data from 1 for 3) = '\xffd8ff'::bytea
    WHEN 'image/png' THEN substring(p_data from 1 for 8) = '\x89504e470d0a1a0a'::bytea
    WHEN 'image/webp' THEN substring(p_data from 1 for 4) = '\x52494646'::bytea AND substring(p_data from 9 for 4) = '\x57454250'::bytea
    ELSE false END;
  IF NOT coalesce(ok, false) THEN RAISE EXCEPTION 'bad_image' USING ERRCODE = '22023'; END IF;
  s := web.shop_mine(p_user, p_shop); v_base := split_part(p_ref, ':', 1);
  IF p_ref <> 'logo' AND NOT EXISTS (SELECT 1 FROM web.shop_items WHERE shop_id = p_shop AND item_id::text = v_base) THEN RAISE EXCEPTION 'not_found' USING ERRCODE = '22023'; END IF;
  SELECT coalesce(octet_length(data), 0) INTO old_sz FROM web.shop_images WHERE shop_id = p_shop AND ref = p_ref;
  IF (SELECT coalesce(sum(octet_length(data)), 0) FROM web.shop_images WHERE shop_id = p_shop) - coalesce(old_sz, 0) + octet_length(p_data) > 12582912 THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.shop_images (shop_id, ref, mime, data) VALUES (p_shop, p_ref, p_mime, p_data) ON CONFLICT (shop_id, ref) DO UPDATE SET mime = EXCLUDED.mime, data = EXCLUDED.data, created_at = now();
  UPDATE web.shops SET updated_at = now() WHERE shop_id = p_shop;
  RETURN true;
END $$;

-- عرض صاحب المحل: + الحقول الجديدة وقائمة صور كل منتج (imgs = المراجع بالترتيب)
CREATE OR REPLACE FUNCTION web.shop_get(p_user uuid, p_shop uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('shop_id', s.shop_id, 'slug', s.slug, 'status', s.status, 'admin_off', s.admin_off, 'biz_type', s.biz_type, 'name', s.name, 'tagline', s.tagline, 'city', s.city,
    'color', s.color, 'phone', s.phone, 'open_h', s.open_h, 'close_h', s.close_h, 'orders_on', s.orders_on,
    'logo', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = 'logo'),
    'sections', coalesce((SELECT jsonb_agg(jsonb_build_object('section_id', c.section_id, 'name', c.name) ORDER BY c.pos, c.created_at) FROM web.shop_sections c WHERE c.shop_id = s.shop_id), '[]'::jsonb),
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object('item_id', t.item_id, 'section_id', t.section_id, 'name', t.name, 'price', t.price, 'old_price', t.old_price, 'descr', t.descr, 'details', t.details,
        'sizes', to_jsonb(t.sizes), 'colors', to_jsonb(t.colors), 'available', t.available,
        'img', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = t.item_id::text),
        'imgs', coalesce((SELECT jsonb_agg(i.ref ORDER BY i.ref) FROM web.shop_images i WHERE i.shop_id = s.shop_id AND (i.ref = t.item_id::text OR i.ref LIKE t.item_id::text || ':%')), '[]'::jsonb)) ORDER BY t.pos, t.created_at)
      FROM web.shop_items t WHERE t.shop_id = s.shop_id), '[]'::jsonb),
    'offers', coalesce((SELECT jsonb_agg(jsonb_build_object('offer_id', o.offer_id, 'title', o.title, 'detail', o.detail, 'price', o.price, 'old_price', o.old_price,
        'starts_on', o.starts_on, 'ends_on', o.ends_on, 'active', o.active) ORDER BY o.created_at DESC) FROM web.shop_offers o WHERE o.shop_id = s.shop_id), '[]'::jsonb),
    'new_orders', (SELECT count(*) FROM web.orders o WHERE o.shop_id = s.shop_id AND o.status = 'new'),
    'today', (now() AT TIME ZONE 'Asia/Baghdad')::date)
  FROM web.shops s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.shop_id = p_shop AND s.user_id = p_user AND s.deleted_at IS NULL $$;

-- العامة (بلا دخول، بلا أي معرّف مستخدم/عميل)
CREATE OR REPLACE FUNCTION web.shop_public(p_slug text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('slug', s.slug, 'biz_type', s.biz_type, 'name', s.name, 'tagline', s.tagline, 'city', s.city, 'color', s.color, 'phone', s.phone, 'open_h', s.open_h, 'close_h', s.close_h,
    'orders_on', s.orders_on, 'v', extract(epoch FROM s.updated_at)::bigint,
    'logo', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = 'logo'),
    'sections', coalesce((SELECT jsonb_agg(jsonb_build_object('section_id', c.section_id, 'name', c.name) ORDER BY c.pos, c.created_at) FROM web.shop_sections c WHERE c.shop_id = s.shop_id), '[]'::jsonb),
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object('item_id', t.item_id, 'section_id', t.section_id, 'name', t.name, 'price', t.price, 'old_price', t.old_price, 'descr', t.descr, 'details', t.details,
        'sizes', to_jsonb(t.sizes), 'colors', to_jsonb(t.colors), 'available', t.available,
        'img', EXISTS (SELECT 1 FROM web.shop_images i WHERE i.shop_id = s.shop_id AND i.ref = t.item_id::text),
        'imgs', coalesce((SELECT jsonb_agg(i.ref ORDER BY i.ref) FROM web.shop_images i WHERE i.shop_id = s.shop_id AND (i.ref = t.item_id::text OR i.ref LIKE t.item_id::text || ':%')), '[]'::jsonb)) ORDER BY t.pos, t.created_at)
      FROM web.shop_items t WHERE t.shop_id = s.shop_id), '[]'::jsonb),
    'offers', coalesce((SELECT jsonb_agg(jsonb_build_object('title', o.title, 'detail', o.detail, 'price', o.price, 'old_price', o.old_price, 'ends_on', o.ends_on) ORDER BY o.created_at DESC) FROM web.shop_offers o
        WHERE o.shop_id = s.shop_id AND o.active AND (o.starts_on IS NULL OR o.starts_on <= (now() AT TIME ZONE 'Asia/Baghdad')::date) AND (o.ends_on IS NULL OR o.ends_on >= (now() AT TIME ZONE 'Asia/Baghdad')::date)), '[]'::jsonb),
    'hour', extract(hour FROM (now() AT TIME ZONE 'Asia/Baghdad'))::int)
  FROM web.shops s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.slug = p_slug AND s.status = 'live' AND NOT s.admin_off AND s.deleted_at IS NULL $$;

-- طلب شراء من صفحة محل (مجهول): منتج واحد، الدفع عند الاستلام. نفس تحقق/حدود order_create_public + قياس/لون من قوائم المنتج.
CREATE OR REPLACE FUNCTION web.shop_order_create_public(p_slug text, p_item uuid, p_name text, p_phone text, p_gov text, p_district text, p_notes text, p_qty int, p_size text, p_color text,
                                                         p_source jsonb, p_ip_hash text, p_ref text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE s web.shops%ROWTYPE; it web.shop_items%ROWTYPE; v_name text := btrim(coalesce(p_name, '')); v_phone text := btrim(coalesce(p_phone, '')); v_gov text := btrim(coalesce(p_gov, ''));
        v_dist text := nullif(btrim(coalesce(p_district, '')), ''); v_notes text := nullif(btrim(coalesce(p_notes, '')), ''); v_size text := nullif(btrim(coalesce(p_size, '')), ''); v_color text := nullif(btrim(coalesce(p_color, '')), '');
        v_var text; v_src jsonb := '{}'::jsonb; k text; v text; v_id uuid;
BEGIN
  IF p_ref IS NOT NULL AND p_ref !~ '^[0-9a-f]{32}$' THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF;
  IF p_ref IS NOT NULL THEN SELECT order_id INTO v_id FROM web.orders WHERE client_ref = p_ref; IF FOUND THEN RETURN jsonb_build_object('ok', true, 'order_id', v_id, 'dup', true); END IF; END IF;
  SELECT sh.* INTO s FROM web.shops sh JOIN web.users u ON u.user_id = sh.user_id AND u.status = 'active'
  WHERE sh.slug = lower(btrim(coalesce(p_slug, ''))) AND sh.status = 'live' AND NOT sh.admin_off AND sh.deleted_at IS NULL AND sh.orders_on;
  IF NOT FOUND THEN RAISE EXCEPTION 'shop_not_live' USING ERRCODE = '22023'; END IF;
  SELECT * INTO it FROM web.shop_items WHERE item_id = p_item AND shop_id = s.shop_id;
  IF NOT FOUND OR NOT it.available THEN RAISE EXCEPTION 'item_unavailable' USING ERRCODE = '22023'; END IF;
  IF char_length(v_name) NOT BETWEEN 2 AND 80 OR v_phone !~ '^07[3-9][0-9]{8}$' OR NOT (v_gov = ANY (web.lp_govs())) OR coalesce(char_length(v_dist), 0) > 80 OR coalesce(char_length(v_notes), 0) > 300
     OR (v_name || coalesce(v_dist, '') || coalesce(v_notes, '') || coalesce(v_size, '') || coalesce(v_color, '')) ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' OR p_qty IS NULL OR p_qty NOT BETWEEN 1 AND 20 THEN
    RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023';
  END IF;
  IF coalesce(array_length(it.sizes, 1), 0) > 0 THEN IF v_size IS NULL OR NOT (v_size = ANY (it.sizes)) THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF; ELSIF v_size IS NOT NULL THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF;
  IF coalesce(array_length(it.colors, 1), 0) > 0 THEN IF v_color IS NULL OR NOT (v_color = ANY (it.colors)) THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF; ELSIF v_color IS NOT NULL THEN RAISE EXCEPTION 'bad_order' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.orders WHERE shop_id = s.shop_id AND created_at > now() - interval '1 hour') >= 30 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.orders WHERE phone = v_phone AND created_at > now() - interval '1 hour') >= 3 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF p_ip_hash IS NOT NULL AND (SELECT count(*) FROM web.orders WHERE ip_hash = p_ip_hash AND created_at > now() - interval '1 hour') >= 20 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF jsonb_typeof(p_source) = 'object' THEN
    FOREACH k IN ARRAY ARRAY['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'ttclid', 'fbclid', 'ScCid', 'ref'] LOOP
      v := btrim(coalesce(p_source->>k, ''));
      IF v <> '' AND char_length(v) <= 120 AND v !~ '[\x01-\x1f\x7f]' THEN v_src := v_src || jsonb_build_object(k, v); END IF;
    END LOOP;
  END IF;
  v_var := nullif(btrim(concat_ws(' · ', CASE WHEN v_size IS NOT NULL THEN 'القياس ' || v_size END, CASE WHEN v_color IS NOT NULL THEN 'اللون ' || v_color END)), '');
  INSERT INTO web.orders (page_id, shop_id, item_id, item_name, item_price, variant, user_id, tenant_id, customer_name, phone, governorate, district, notes, qty, source, ip_hash, client_ref)
  VALUES (NULL, s.shop_id, it.item_id, it.name, it.price, v_var, s.user_id, s.tenant_id, v_name, v_phone, v_gov, v_dist, v_notes, p_qty, v_src, left(coalesce(p_ip_hash, ''), 64), p_ref) RETURNING order_id INTO v_id;
  RETURN jsonb_build_object('ok', true, 'order_id', v_id);
END $$;

-- صندوق الطلبات يشمل طلبات صفحات الهبوط وطلبات المحل (العنوان = اسم الصفحة أو المنتج؛ السعر من الصفحة أو لقطة المنتج؛ variant = القياس/اللون)
CREATE OR REPLACE FUNCTION web.order_list(p_user uuid, p_status text, p_source text, p_limit int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object(
    'counts', (SELECT coalesce(jsonb_object_agg(s, c), '{}'::jsonb) FROM (SELECT status s, count(*) c FROM web.orders WHERE user_id = p_user GROUP BY status) t),
    'sources', (SELECT coalesce(jsonb_object_agg(s, c), '{}'::jsonb) FROM (SELECT coalesce(nullif(source->>'utm_source', ''), 'direct') s, count(*) c FROM web.orders WHERE user_id = p_user GROUP BY 1) t),
    'rows', (SELECT coalesce(jsonb_agg(r ORDER BY r->>'created_at' DESC), '[]'::jsonb) FROM (
      SELECT jsonb_build_object('order_id', o.order_id, 'title', coalesce(l.content->>'title', o.item_name), 'slug', coalesce(l.slug, sh.slug), 'name', o.customer_name, 'phone', o.phone, 'gov', o.governorate,
        'district', coalesce(o.district, ''), 'notes', coalesce(o.notes, ''), 'qty', o.qty, 'price', coalesce((l.content->>'price')::bigint, o.item_price), 'variant', coalesce(o.variant, ''),
        'kind', CASE WHEN o.shop_id IS NOT NULL THEN 'shop' ELSE 'page' END, 'src', coalesce(nullif(o.source->>'utm_source', ''), 'direct'), 'campaign', coalesce(o.source->>'utm_campaign', ''),
        'status', o.status, 'created_at', o.created_at) AS r
      FROM web.orders o LEFT JOIN web.landing_pages l ON l.page_id = o.page_id LEFT JOIN web.shops sh ON sh.shop_id = o.shop_id
      WHERE o.user_id = p_user AND (nullif(p_status, '') IS NULL OR o.status = p_status) AND (nullif(p_source, '') IS NULL OR coalesce(nullif(o.source->>'utm_source', ''), 'direct') = p_source)
      ORDER BY o.created_at DESC LIMIT least(greatest(coalesce(p_limit, 100), 1), 200)) q))
  WHERE EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') $$;

CREATE OR REPLACE FUNCTION web.order_export(p_user uuid, p_status text, p_source text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(r ORDER BY r->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('created_at', o.created_at, 'title', coalesce(l.content->>'title', o.item_name) || coalesce(' — ' || nullif(o.variant, ''), ''), 'name', o.customer_name, 'phone', o.phone, 'gov', o.governorate,
      'district', coalesce(o.district, ''), 'notes', coalesce(o.notes, ''), 'qty', o.qty, 'price', coalesce((l.content->>'price')::bigint, o.item_price), 'src', coalesce(nullif(o.source->>'utm_source', ''), 'direct'),
      'campaign', coalesce(o.source->>'utm_campaign', ''), 'status', o.status) AS r
    FROM web.orders o LEFT JOIN web.landing_pages l ON l.page_id = o.page_id JOIN web.users u ON u.user_id = o.user_id AND u.status = 'active'
    WHERE o.user_id = p_user AND (nullif(p_status, '') IS NULL OR o.status = p_status) AND (nullif(p_source, '') IS NULL OR coalesce(nullif(o.source->>'utm_source', ''), 'direct') = p_source)
    ORDER BY o.created_at DESC LIMIT 5000) q $$;

DO $$ DECLARE f text; BEGIN
  FOR f IN SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'web' AND p.proname IN
    ('shop_list_clean','shop_save','shop_item_save','shop_item_del','shop_image_put','shop_get','shop_public','shop_order_create_public','order_list','order_export') LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f);
    EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.shop_save(uuid, uuid, text, jsonb), web.shop_item_save(uuid, uuid, uuid, uuid, text, bigint, text, boolean, bigint, text, text[], text[]), web.shop_item_del(uuid, uuid, uuid),
  web.shop_image_put(uuid, uuid, text, text, bytea), web.shop_get(uuid, uuid), web.shop_public(text),
  web.shop_order_create_public(text, uuid, text, text, text, text, text, int, text, text, jsonb, text, text), web.order_list(uuid, text, text, int), web.order_export(uuid, text, text) TO web_rt;
