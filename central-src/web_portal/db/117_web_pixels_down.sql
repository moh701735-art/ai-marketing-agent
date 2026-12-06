\set ON_ERROR_STOP on
SET ROLE app_owner;
DELETE FROM web.reads WHERE kind = 'pixels';
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos'));
-- ملاحظة: web.read_request وweb.lp_clean يبقيان بالفرع/الحقل الجديد (آمن: القيد يرفض النوع، وlp_clean يقبل tt_pixel اختياري)؛ أعد تطبيق 113 و106 لإرجاعهما حرفياً.
RESET ROLE;
