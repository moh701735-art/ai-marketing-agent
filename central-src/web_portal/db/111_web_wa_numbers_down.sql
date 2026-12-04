-- تراجع 111: يحذف مدير أرقام واتساب (الحملات القديمة ما تتأثر: تستعمل whatsapp_number بالـparams).
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.wa_admin_overview(uuid), web.wa_check_apply(uuid, text, text), web.wa_checks_claim(int), web.wa_pick(uuid, uuid, text), web.wa_eligible(uuid, text), web.wa_num_recheck(uuid, uuid),
  web.wa_num_delete(uuid, uuid), web.wa_num_enable(uuid, uuid, boolean), web.wa_num_edit(uuid, uuid, text, text), web.wa_num_add(uuid, text, text, text, text, text, text, text), web.wa_num_list(uuid), web.wa_info(uuid), web.wa_camp(uuid), web.wa_acc(uuid), web.wa_max(uuid);
DROP TABLE IF EXISTS web.wa_numbers; DROP TABLE IF EXISTS web.wa_cfg;
RESET ROLE;
