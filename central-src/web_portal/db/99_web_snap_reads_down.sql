\set ON_ERROR_STOP on
-- يمسح قراءات سناب. لإرجاع read_request لنسخة 98 أعد تطبيق 98 (وقيد الأنواع يبقى الأوسع).
DELETE FROM web.reads WHERE kind IN ('snaptarget','snapmedia');
