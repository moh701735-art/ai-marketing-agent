-- 100_web_guard.sql : حارس الصرف لحملات الموقع على فيسبوك (v38) وسناب لاحقاً: جدول حالة الحارس. الموقع ما يكتب فيه؛ عامل المضيف (web-actions) يزرعه من web.actions (حملات الموقع المنفّذة) ويحدّثه ويكتب رسائل «الموظف الذكي».
-- القواعد (مثل حارس تيك توك p201): سعر الرسالة ≥0.30$ تنبيه، ≥0.40$ تنبيه ثاني، ≥0.50$ أو صرف ≥0.50$ بدون نتائج ← إيقاف تلقائي (PAUSED فقط، ما يعيد التشغيل أبداً). فقط مخطط web. التراجع: 100_web_guard_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.camp_guard (
  tenant_id uuid NOT NULL,
  platform text NOT NULL CHECK (platform IN ('meta','snapchat')),
  ad_account text NOT NULL,
  campaign_id text NOT NULL CHECK (campaign_id ~ '^([0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$'),
  name text NOT NULL DEFAULT '',
  objective text NOT NULL DEFAULT 'whatsapp',
  currency text NOT NULL CHECK (currency IN ('USD','IQD')),
  last_level int NOT NULL DEFAULT 0 CHECK (last_level BETWEEN 0 AND 2),
  stopped boolean NOT NULL DEFAULT false,
  stop_reason text,
  stop_fails int NOT NULL DEFAULT 0,
  read_fails int NOT NULL DEFAULT 0,
  read_notified boolean NOT NULL DEFAULT false,
  last_spend_usd numeric(12,2),
  last_results numeric(12,2),
  checked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, platform, campaign_id));
CREATE INDEX IF NOT EXISTS web_camp_guard_active_idx ON web.camp_guard (platform, created_at) WHERE NOT stopped;
REVOKE ALL ON web.camp_guard FROM PUBLIC;
RESET ROLE;
-- الموقع (web_rt) ما يقرأ ولا يكتب هذا الجدول مباشرة؛ العامل بصلاحية postgres عبر docker exec.
