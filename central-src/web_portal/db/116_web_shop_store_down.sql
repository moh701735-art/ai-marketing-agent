\set ON_ERROR_STOP on
-- تراجع 116: يحذف طلبات المحل ويرجّع القيود. الدوال القديمة ترجع بإعادة تطبيق 106 و114 (install يفعل ذلك).
SET ROLE app_owner;
DELETE FROM web.orders WHERE shop_id IS NOT NULL;
DROP FUNCTION IF EXISTS web.shop_order_create_public(text, uuid, text, text, text, text, text, int, text, text, jsonb, text, text), web.shop_item_save(uuid, uuid, uuid, uuid, text, bigint, text, boolean, bigint, text, text[], text[]), web.shop_list_clean(text[], int, int);
ALTER TABLE web.orders DROP CONSTRAINT IF EXISTS orders_source_target_check, DROP CONSTRAINT IF EXISTS orders_variant_check;
DROP INDEX IF EXISTS web.web_orders_shop_idx;
ALTER TABLE web.orders DROP COLUMN IF EXISTS shop_id, DROP COLUMN IF EXISTS item_id, DROP COLUMN IF EXISTS item_name, DROP COLUMN IF EXISTS item_price, DROP COLUMN IF EXISTS variant;
ALTER TABLE web.orders ALTER COLUMN page_id SET NOT NULL;
DELETE FROM web.shop_images WHERE ref LIKE '%:%';
ALTER TABLE web.shop_images DROP CONSTRAINT IF EXISTS shop_images_ref_check;
ALTER TABLE web.shop_images ADD CONSTRAINT shop_images_ref_check CHECK (ref = 'logo' OR ref ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$');
ALTER TABLE web.shop_items DROP CONSTRAINT IF EXISTS shop_items_details_check;
ALTER TABLE web.shop_items DROP COLUMN IF EXISTS old_price, DROP COLUMN IF EXISTS details, DROP COLUMN IF EXISTS sizes, DROP COLUMN IF EXISTS colors;
UPDATE web.shops SET biz_type = 'shop' WHERE biz_type = 'fashion';
ALTER TABLE web.shops DROP CONSTRAINT IF EXISTS shops_biz_type_check;
ALTER TABLE web.shops ADD CONSTRAINT shops_biz_type_check CHECK (biz_type IN ('restaurant', 'cafe', 'shop', 'other'));
ALTER TABLE web.shops DROP COLUMN IF EXISTS orders_on;
RESET ROLE;
