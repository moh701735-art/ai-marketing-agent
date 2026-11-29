\set ON_ERROR_STOP on
-- يمسح قراءات الرصيد ويرجّع قيد النوع لنسخة 91. دالة read_request: أعد تطبيق 91_web_reads.sql لإرجاعها.
DELETE FROM web.reads WHERE kind = 'balance';
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages'));
