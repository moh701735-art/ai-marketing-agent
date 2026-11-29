\set ON_ERROR_STOP on
-- يمسح قراءات menubal. لإرجاع read_request لنسخة 97 أعد تطبيق 97 (وقيد الأنواع يبقى الأوسع).
DELETE FROM web.reads WHERE kind = 'menubal';
