-- 110 (v57): «ذاكرة العميل» للموظف الذكي: ملاحظة قصيرة + حقائق منقّحة عن عميل واحد، من محادثاته فقط.
-- عزل صارم: ما في أي صلاحية لـweb_rt (حاوية الموقع) على الجدول؛ يقرأه عامل المضيف فقط (postgres) بعد ما يحدد tenant المستخدم بنفسه، ويكتبه ctl للمالك فقط.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.client_memory (
  tenant_id uuid PRIMARY KEY,
  note text NOT NULL DEFAULT '' CHECK (length(note) <= 600),
  facts jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(facts) = 'object' AND length(facts::text) <= 2000),
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.client_memory FROM PUBLIC;
RESET ROLE;
