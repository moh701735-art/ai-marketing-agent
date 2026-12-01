\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.lp_save(uuid, uuid, text, jsonb), web.lp_get(uuid, uuid), web.lp_list(uuid), web.lp_image_put(uuid, uuid, int, text, bytea), web.lp_image_del(uuid, uuid, int),
  web.lp_image_get(uuid, uuid, int), web.lp_submit(uuid, uuid), web.lp_disable(uuid, uuid, boolean), web.lp_admin_list(uuid), web.lp_admin_get(uuid, uuid), web.lp_admin_image_get(uuid, uuid, int),
  web.lp_admin_decide(uuid, uuid, text, text), web.order_create_public(text, text, text, text, text, text, int, jsonb, text, text), web.order_list(uuid, text, text, int), web.order_set_status(uuid, uuid, text), web.order_new_count(uuid), web.order_export(uuid, text, text),
  web.lp_clean(jsonb), web.lp_govs(), web.lp_auto(), web.lp_live_status();
DROP TABLE IF EXISTS web.orders, web.landing_images, web.landing_pages, web.lp_config;
RESET ROLE;
