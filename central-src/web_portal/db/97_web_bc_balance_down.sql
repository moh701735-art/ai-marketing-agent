\set ON_ERROR_STOP on
-- يمسح قراءات bcbalance ويلغي bc_configured. لإرجاع read_request لنسخة 96 أعد تطبيق 96 (وقيد الأنواع يبقى الأوسع).
DELETE FROM web.reads WHERE kind = 'bcbalance';
REVOKE EXECUTE ON FUNCTION web.bc_configured(uuid) FROM web_rt;
DROP FUNCTION IF EXISTS web.bc_configured(uuid);
