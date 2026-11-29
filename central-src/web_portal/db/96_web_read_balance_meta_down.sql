\set ON_ERROR_STOP on
-- يمسح قراءات رصيد فيسبوك. لإرجاع دالة read_request لنسخة 95 أعد تطبيق 95_web_read_balance.sql.
DELETE FROM web.reads WHERE kind = 'balance' AND key LIKE 'act\_%';
