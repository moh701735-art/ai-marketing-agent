-- تراجع 137: يرجّع الدوال القديمة (133) ويزيل المحفظة والأعمدة. بعد التراجع شغّل 133_web_delegates.sql لإعادة تعريف الدوال الأصلية.
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.dg_autorenew(), web.dg_renew(uuid, uuid), web.dg_delete(uuid, uuid), web.dg_update(uuid, uuid, text, numeric, int, int), web.dg_create(uuid, text, text, text, numeric, int, text, int),
  web.topup_decide(uuid, bigint, boolean), web.topup_pending(uuid), web.topup_request(uuid, numeric, text), web.wallet_info(uuid), web.wallet_charge(uuid, numeric, text), web.dg_today_used(uuid) CASCADE;
DROP TABLE IF EXISTS web.topup_requests, web.wallet_tx, web.wallets, web.billing_cfg;
ALTER TABLE web.delegates DROP COLUMN IF EXISTS daily_limit, DROP COLUMN IF EXISTS fee_exempt, DROP COLUMN IF EXISTS auto_renew, DROP COLUMN IF EXISTS fee_notified_at;
RESET ROLE;
