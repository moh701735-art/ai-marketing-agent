\set ON_ERROR_STOP on
SET ROLE app_owner;
DELETE FROM web.reads WHERE kind = 'page_videos';
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests'));
-- ملاحظة: دالة web.read_request تبقى بالفرع الجديد (يرفض بـ bad_read لأن القيد رجع)؛ أعد تطبيق 103 لإرجاعها كاملة.
RESET ROLE;
