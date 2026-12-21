\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.shop_save(uuid, uuid, text, jsonb), web.shop_get(uuid, uuid), web.shop_list(uuid), web.shop_section_save(uuid, uuid, uuid, text), web.shop_section_del(uuid, uuid, uuid),
  web.shop_item_save(uuid, uuid, uuid, uuid, text, bigint, text, boolean), web.shop_item_set(uuid, uuid, uuid, boolean), web.shop_item_del(uuid, uuid, uuid),
  web.shop_offer_save(uuid, uuid, uuid, text, text, bigint, bigint, date, date), web.shop_offer_set(uuid, uuid, uuid, boolean, boolean),
  web.shop_image_put(uuid, uuid, text, text, bytea), web.shop_image_del(uuid, uuid, text), web.shop_image_get(uuid, uuid, text), web.shop_publish(uuid, uuid, boolean), web.shop_delete(uuid, uuid),
  web.shop_public(text), web.shop_public_image(text, text), web.shop_admin_list(uuid), web.shop_admin_off(uuid, uuid, boolean), web.shop_mine(uuid, uuid), web.plan_shops(uuid), web.shop_txt(text, int, int);
DROP TABLE IF EXISTS web.shop_images, web.shop_offers, web.shop_items, web.shop_sections, web.shops;
RESET ROLE;
