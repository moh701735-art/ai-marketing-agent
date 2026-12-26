# -*- coding: utf-8 -*-
"""طبقة قاعدة البيانات: كل شي عبر دوال web.* و api.list_* (SECURITY DEFINER). الدور web_rt ما يقدر يقرأ أي جدول مباشرة."""
import json

try:
    import psycopg
except Exception:   # الاختبارات تستعمل FakeStore
    psycopg = None


class Store:
    def __init__(self, dsn):
        self.dsn = dsn

    def _one(self, sql, args=()):
        with psycopg.connect(self.dsn, connect_timeout=5, autocommit=True) as c:
            r = c.execute(sql, args).fetchone()
            return r[0] if r else None

    def ping(self): return self._one("SELECT 1") == 1
    def invite_peek(self, h): return self._one("SELECT web.invite_peek(%s)", (h,))
    def invite_state(self, h): return self._one("SELECT web.invite_state(%s)", (h,))
    def invite_accept(self, h, pwd): return self._one("SELECT web.invite_accept(%s, %s)", (h, pwd))
    def login_lookup(self, email): return self._one("SELECT web.login_lookup(%s)", (email,))
    def login_fail(self, uid): self._one("SELECT web.login_fail(%s::uuid)", (uid,))
    def login_ok(self, uid): self._one("SELECT web.login_ok(%s::uuid)", (uid,))
    def session_create(self, uid, h, ttl_h): self._one("SELECT web.session_create(%s::uuid, %s, %s)", (uid, h, ttl_h))
    def session_create_dev(self, uid, h, ttl_h, kind, dev, label): return self._one("SELECT web.session_create_dev(%s::uuid, %s, %s, %s, %s, %s)", (uid, h, ttl_h, kind, dev, label))
    def session_touch(self, h): self._one("SELECT web.session_touch(%s)", (h,))
    def session_get(self, h): return self._one("SELECT web.session_get(%s)", (h,))
    def session_delete(self, h): self._one("SELECT web.session_delete(%s)", (h,))

    def link_state_new(self, uid, h, platform="tiktok"): self._one("SELECT web.link_state_new(%s::uuid, %s, %s)", (uid, h, platform))
    def link_begin(self, uid, h, code, platform="tiktok"): return self._one("SELECT web.link_begin(%s::uuid, %s, %s, %s)", (uid, h, code, platform))
    def link_status(self, uid): return self._one("SELECT web.link_status(%s::uuid)", (uid,))

    def dashboard(self, uid):
        """{'status','accounts','campaigns'} لعميل المستخدم فقط (الـctx يُحسب داخل القاعدة)، أو None لو المستخدم غير فعّال."""
        with psycopg.connect(self.dsn, connect_timeout=5, autocommit=True) as c:
            r = c.execute("SELECT web.overview(%s::uuid)", (uid,)).fetchone()[0]
            if r is None: return None
            return json.loads(r) if isinstance(r, str) else r

    # ---- رفع الحملات من الموقع (هجرة 84): الموقع يكتب مسودة فقط؛ التنفيذ بعامل على المضيف
    @staticmethod
    def _js(r): return json.loads(r) if isinstance(r, str) else r

    def launch_enabled(self, uid): return bool(self._one("SELECT web.launch_enabled(%s::uuid)", (uid,)))
    def platform_flags(self, uid): return self._js(self._one("SELECT web.platform_flags(%s::uuid)", (uid,)))      # v129: {tiktok,meta,snapchat: bool} (false = معزولة عنده)
    def launch_state(self, uid): return str(self._one("SELECT web.launch_state(%s::uuid)", (uid,)) or "off")      # ok | preparing | off
    def chat_enabled(self, uid): return bool(self._one("SELECT web.chat_enabled(%s::uuid)", (uid,)))
    def signup_create(self, name, email, pwd, ip_hash, token_hash, phone=""): self._one("SELECT web.signup_create(%s, %s, %s, %s, %s, %s)", (name, email, pwd, ip_hash, token_hash, phone))
    def fb_auth_begin(self, token_hash, code, ip_hash): self._one("SELECT web.fb_auth_begin(%s, %s, %s)", (token_hash, code, ip_hash))
    def signup_state(self, token_hash): return self._js(self._one("SELECT web.signup_state(%s)", (token_hash,))) or {"status": "none"}
    def action_create(self, uid, acct, params, card, usd, cur, idem, chash, kind="tiktok_launch"):
        return self._js(self._one("SELECT web.action_create(%s::uuid, %s, %s, %s::jsonb, %s::jsonb, %s::numeric, %s, %s, %s)", (uid, acct, kind if kind in ("tiktok_launch", "meta_launch", "snap_launch") else "tiktok_launch", json.dumps(params), json.dumps(card), usd, cur, idem, chash)))
    def action_confirm(self, uid, aid, chash): return self._js(self._one("SELECT web.action_confirm(%s::uuid, %s::uuid, %s)", (uid, aid, chash)))
    def action_replay_src(self, uid, aid): return self._js(self._one("SELECT web.action_replay_src(%s::uuid, %s::uuid)", (uid, aid)))      # v107: معاملات رفعة تيك توك فاشلة لصاحبها فقط
    def action_get(self, uid, aid): return self._js(self._one("SELECT web.action_get(%s::uuid, %s::uuid)", (uid, aid)))
    def actions_recent(self, uid, acct, n=8): return self._js(self._one("SELECT web.actions_recent(%s::uuid, %s, %s)", (uid, acct, n))) or []
    def campaign_status_create(self, uid, src, status, idem, chash): return self._js(self._one("SELECT web.campaign_status_create(%s::uuid, %s::uuid, %s, %s, %s)", (uid, src, status, idem, chash)))
    def admin_overview(self, uid): return self._js(self._one("SELECT web.admin_overview(%s::uuid)", (uid,)))      # None = مو مدير
    def action_tag_objective(self, uid, aid, unified, platform_obj, optimization, event): return bool(self._one("SELECT web.action_tag_objective(%s::uuid, %s::uuid, %s, %s, %s, %s)", (uid, aid, unified, platform_obj, optimization, event)))
    def latest_report(self, uid): return self._js(self._one("SELECT web.latest_report(%s::uuid)", (uid,)))      # None = ما في تقرير
    def review_overview(self, uid): return self._js(self._one("SELECT web.review_overview(%s::uuid)", (uid,)))      # None = مو مدير
    def assistant_notes(self, uid): return self._js(self._one("SELECT web.assistant_notes_list(%s::uuid)", (uid,)))      # None = مو مدير
    def assistant_note_add(self, uid, title, body, tags): return self._one("SELECT web.assistant_note_add(%s::uuid, %s, %s, %s)", (uid, title, body, tags))
    def assistant_note_set(self, uid, nid, active): return bool(self._one("SELECT web.assistant_note_set(%s::uuid, %s, %s)", (uid, int(nid), bool(active))))
    def admin_subs(self, uid): return self._js(self._one("SELECT web.admin_subs(%s::uuid)", (uid,)))      # v56c: مشتركو لوحة المالك (مدير فقط)
    def admin_links(self, uid): return self._js(self._one("SELECT web.admin_links(%s::uuid)", (uid,)))      # v56k: الحسابات المربوطة/المفعّلة لكل مستخدم + رفعات لكل منصة (مدير فقط)
    def admin_cmd(self, uid, email, kind, arg=""): return self._js(self._one("SELECT web.admin_cmd_create(%s::uuid, %s, %s, %s)", (uid, email, kind, arg)))      # تجديد/إيقاف/تفعيل/باقة (الطابور)
    def admin_message(self, uid, email, body): return self._js(self._one("SELECT web.admin_message(%s::uuid, %s, %s)", (uid, email, body)))      # v53c: رسالة المالك لعميل (مدير فقط)
    def wa_state(self, uid): return self._js(self._one("SELECT web.wa_state(%s::uuid)", (uid,)))      # v54: تقرير واتساب اليومي
    def wa_request_code(self, uid, code, h): return self._js(self._one("SELECT web.wa_request_code(%s::uuid, %s, %s)", (uid, code, h)))
    def wa_verify(self, uid, h): return bool(self._one("SELECT web.wa_verify(%s::uuid, %s)", (uid, h)))
    def wa_set(self, uid, enabled, hour): return bool(self._one("SELECT web.wa_set(%s::uuid, %s, %s)", (uid, bool(enabled), int(hour))))
    def mail_state(self, uid): return self._js(self._one("SELECT web.mail_state(%s::uuid)", (uid,)))      # v121: تقارير الإيميل (إيميل مقنّع + مفعّل + ساعة)
    def mail_set(self, uid, enabled, hour): return bool(self._one("SELECT web.mail_set(%s::uuid, %s, %s)", (uid, bool(enabled), int(hour))))
    # ---- v122: «الوكيل» (هجرة 133): رابط وصول مقيّد بحساب واحد. جهة المالك ثم جهة الوكيل (الجلسة تحدد delegate_id، ما يجي من النموذج)
    def dg_create(self, uid, label, acct, role, allow, days, h, daily=3): return self._js(self._one("SELECT web.dg_create(%s::uuid, %s, %s, %s, %s::numeric, %s, %s, %s)", (uid, label, acct, role, allow, int(days), h, int(daily))))
    def dg_list(self, uid): return self._js(self._one("SELECT web.dg_list(%s::uuid)", (uid,))) or []
    def dg_update(self, uid, did, role, allow, days, daily=None): return bool(self._one("SELECT web.dg_update(%s::uuid, %s::uuid, %s, %s::numeric, %s, %s::int)", (uid, did, role, allow, days, daily)))
    def dg_delete(self, uid, did): return bool(self._one("SELECT web.dg_delete(%s::uuid, %s::uuid)", (uid, did)))
    def dg_renew(self, uid, did): return self._js(self._one("SELECT web.dg_renew(%s::uuid, %s::uuid)", (uid, did)))
    def wallet_info(self, uid): return self._js(self._one("SELECT web.wallet_info(%s::uuid)", (uid,))) or {}
    def topup_request(self, uid, amount, note): return self._js(self._one("SELECT web.topup_request(%s::uuid, %s::numeric, %s)", (uid, amount, note)))
    def topup_pending(self, admin): return self._js(self._one("SELECT web.topup_pending(%s::uuid)", (admin,)))
    def guard_events_admin(self, admin, lim=40): return self._js(self._one("SELECT web.guard_events_admin(%s::uuid, %s)", (admin, int(lim))))      # v148: سجل الحارس — للمدير فقط
    def topup_decide(self, admin, req, approve): return bool(self._one("SELECT web.topup_decide(%s::uuid, %s::bigint, %s::boolean)", (admin, int(req), bool(approve))))
    def dg_revoke(self, uid, did): return bool(self._one("SELECT web.dg_revoke(%s::uuid, %s::uuid)", (uid, did)))
    def dg_rotate(self, uid, did, h): return bool(self._one("SELECT web.dg_rotate(%s::uuid, %s::uuid, %s)", (uid, did, h)))
    def dg_pwd_clear(self, uid, did): return bool(self._one("SELECT web.dg_pwd_clear(%s::uuid, %s::uuid)", (uid, did)))
    def dg_lookup(self, h): return self._js(self._one("SELECT web.dg_lookup(%s)", (h,)))
    def dg_login_fail(self, did): self._one("SELECT web.dg_login_fail(%s::uuid)", (did,))
    def dg_session_create(self, did, h, ttl_h): return bool(self._one("SELECT web.dg_session_create(%s::uuid, %s, %s)", (did, h, ttl_h)))
    def dg_session_get(self, h): return self._js(self._one("SELECT web.dg_session_get(%s)", (h,)))
    def dg_session_delete(self, h): self._one("SELECT web.dg_session_delete(%s)", (h,))
    def dg_set_pwd(self, h, pwd): return bool(self._one("SELECT web.dg_set_pwd(%s, %s)", (h, pwd)))
    def dg_action_create(self, did, acct, params, card, usd, cur, idem, chash): return self._js(self._one("SELECT web.dg_action_create(%s::uuid, %s, 'tiktok_launch', %s::jsonb, %s::jsonb, %s::numeric, %s, %s, %s)", (did, acct, json.dumps(params), json.dumps(card, ensure_ascii=False), usd, cur, idem, chash)))
    def dg_action_confirm(self, did, aid, chash): return self._js(self._one("SELECT web.dg_action_confirm(%s::uuid, %s::uuid, %s)", (did, aid, chash)))
    def dg_status(self, did, cid, status, name, cur, idem, chash): return self._js(self._one("SELECT web.dg_status(%s::uuid, %s, %s, %s, %s, %s, %s)", (did, cid, status, name, cur, idem, chash)))
    def dg_actions(self, did, n=10): return self._js(self._one("SELECT web.dg_actions(%s::uuid, %s)", (did, n))) or []
    def dg_action_hide(self, did, aid, all_=False): return int(self._one("SELECT web.dg_action_hide(%s::uuid, %s::uuid, %s)", (did, aid, bool(all_))) or 0)
    def dg_action_get(self, did, aid): return self._js(self._one("SELECT web.dg_action_get(%s::uuid, %s::uuid)", (did, aid)))
    # v147: «الوكيل» (بغداد/دبي…) فوق المعلنين. جهة المالك (uid) ثم جهة الوكيل (rid من جلسته)
    def rs_create(self, uid, name, city, h, accts, mx, mxa): return self._js(self._one("SELECT web.rs_create(%s::uuid, %s, %s, %s, %s::text[], %s::int, %s::numeric)", (uid, name, city, h, list(accts), mx, mxa)))
    def rs_list(self, uid): return self._js(self._one("SELECT web.rs_list(%s::uuid)", (uid,))) or []
    def rs_update(self, uid, rid, name, city, accts, mx, mxa): return bool(self._one("SELECT web.rs_update(%s::uuid, %s::uuid, %s, %s, %s::text[], %s::int, %s::numeric)", (uid, rid, name, city, list(accts), mx, mxa)))
    def rs_revoke(self, uid, rid): return bool(self._one("SELECT web.rs_revoke(%s::uuid, %s::uuid)", (uid, rid)))
    def rs_rotate(self, uid, rid, h): return bool(self._one("SELECT web.rs_rotate(%s::uuid, %s::uuid, %s)", (uid, rid, h)))
    def rs_pwd_clear(self, uid, rid): return bool(self._one("SELECT web.rs_pwd_clear(%s::uuid, %s::uuid)", (uid, rid)))
    def rs_lookup(self, h): return self._js(self._one("SELECT web.rs_lookup(%s)", (h,)))
    def rs_login_fail(self, rid): self._one("SELECT web.rs_login_fail(%s::uuid)", (rid,))
    def rs_session_create(self, rid, h, ttl_h): return bool(self._one("SELECT web.rs_session_create(%s::uuid, %s, %s::int)", (rid, h, ttl_h)))
    def rs_session_get(self, h): return self._js(self._one("SELECT web.rs_session_get(%s)", (h,)))
    def rs_session_delete(self, h): self._one("SELECT web.rs_session_delete(%s)", (h,))
    def rs_set_pwd(self, h, pwd): return bool(self._one("SELECT web.rs_set_pwd(%s, %s)", (h, pwd)))
    def rs_set_agency(self, uid, rid, mp): return int(self._one("SELECT web.rs_set_agency(%s::uuid, %s::uuid, %s::jsonb)", (uid, rid, json.dumps(mp, ensure_ascii=False))) or 0)     # v152: أسماء الوكالات (المالك)
    def rs_agency_map(self, uid): return self._js(self._one("SELECT web.rs_agency_map(%s::uuid)", (uid,))) or {}
    def rs_wallet(self, rid): return self._js(self._one("SELECT web.rs_wallet(%s::uuid)", (rid,))) or []
    def is_admin_user(self, uid): return bool(self._one("SELECT web.is_admin_user(%s::uuid)", (uid,)))      # v159: مدير المنصة؟ (لوحة الوكلاء له فقط)
    def rs_camp_status(self, rid, cid, status, name, idem, chash, hide=False): return self._js(self._one("SELECT web.rs_camp_status(%s::uuid, %s, %s, %s, %s, %s, %s::boolean)", (rid, cid, status, name, idem, chash, bool(hide))))      # v160: إيقاف/تشغيل/مسح حملة الوكيل
    def rs_camps(self, rid): return self._js(self._one("SELECT web.rs_camps(%s::uuid)", (rid,))) or []      # v158: حملات الوكيل المباشرة بأرقام تيك توك
    def rs_set_limits(self, uid, rid, ma, mc): return bool(self._one("SELECT web.rs_set_limits(%s::uuid, %s::uuid, %s::int, %s::int)", (uid, rid, ma, mc)))     # v153: حدود الوكالات (المالك)
    def rs_adopt(self, uid, rid, agency, accounts): return int(self._one("SELECT web.rs_adopt(%s::uuid, %s::uuid, %s, %s::text[])", (uid, rid, agency, list(accounts))) or 0)     # v153.2: المالك يربط وكالة موجودة بوكيل
    def rs_link_state_new(self, rid, h, agency): self._one("SELECT web.rs_link_state_new(%s::uuid, %s, %s)", (rid, h, agency))
    def rs_link_begin(self, rid, h, code): return self._js(self._one("SELECT web.rs_link_begin(%s::uuid, %s, %s)", (rid, h, code)))
    def rs_agency_info(self, rid): return self._js(self._one("SELECT web.rs_agency_info(%s::uuid)", (rid,))) or {}
    def rs_agency_remove(self, rid, agency): return int(self._one("SELECT web.rs_agency_remove(%s::uuid, %s)", (rid, agency)) or 0)
    def rs_mail_get(self, rid): return self._js(self._one("SELECT web.rs_mail_get(%s::uuid)", (rid,)))      # v169: None = وكيل غير فعّال، {} = ما سجّل إيميل
    def rs_mail_request(self, rid, email, code, h): return str(self._one("SELECT web.rs_mail_request(%s::uuid, %s, %s, %s)", (rid, email, code, h)) or "none")
    def rs_mail_verify(self, rid, h): return str(self._one("SELECT web.rs_mail_verify(%s::uuid, %s)", (rid, h)) or "none")
    def rs_mail_prefs(self, rid, enabled, hours, alerts): return bool(self._one("SELECT web.rs_mail_prefs(%s::uuid, %s, %s::int[], %s)", (rid, bool(enabled), list(hours), bool(alerts))))
    def rs_dg_list(self, rid): return self._js(self._one("SELECT web.rs_dg_list(%s::uuid)", (rid,))) or []
    def rs_dg_create(self, rid, label, acct, role, allow, h, daily): return self._js(self._one("SELECT web.rs_dg_create(%s::uuid, %s, %s, %s, %s::numeric, %s, %s::int)", (rid, label, acct, role, allow, h, daily)))
    # v155: الوكيل يرفع مباشرة من وكالاته (سقف رصيد الوكالة)
    def rs_action_create(self, rid, acct, params, card, usd, cur, idem, chash): return self._js(self._one("SELECT web.rs_action_create(%s::uuid, %s, %s::jsonb, %s::jsonb, %s::numeric, %s, %s, %s)", (rid, acct, json.dumps(params), json.dumps(card, ensure_ascii=False), usd, cur, idem, chash)))
    def rs_action_confirm(self, rid, aid, chash): return self._js(self._one("SELECT web.rs_action_confirm(%s::uuid, %s::uuid, %s)", (rid, aid, chash)))
    def rs_action_get(self, rid, aid): return self._js(self._one("SELECT web.rs_action_get(%s::uuid, %s::uuid)", (rid, aid)))
    def rs_actions(self, rid, n=50): return self._js(self._one("SELECT web.rs_actions(%s::uuid, %s)", (rid, n))) or []
    def rs_read_request(self, rid, kind, key, ttl=120): return self._js(self._one("SELECT web.rs_read_request(%s::uuid, %s, %s, %s)", (rid, kind, key, ttl)))
    def rs_read_get(self, rid, read): return self._js(self._one("SELECT web.rs_read_get(%s::uuid, %s::uuid)", (rid, read)))
    def rs_dg_activity(self, rid, did, n=100): return self._js(self._one("SELECT web.rs_dg_activity(%s::uuid, %s::uuid, %s)", (rid, did, int(n))))      # v167: None = المعلن مو للوكيل
    def rs_dg_mode(self, rid, did, mode): return bool(self._one("SELECT web.rs_dg_mode(%s::uuid, %s::uuid, %s)", (rid, did, mode)))
    def rs_dg_phone(self, rid, did, phone): return bool(self._one("SELECT web.rs_dg_phone(%s::uuid, %s::uuid, %s)", (rid, did, phone or "")))
    def rs_dg_update(self, rid, did, role, allow, daily): return bool(self._one("SELECT web.rs_dg_update(%s::uuid, %s::uuid, %s, %s::numeric, %s::int)", (rid, did, role, allow, daily)))
    def rs_dg_revoke(self, rid, did): return bool(self._one("SELECT web.rs_dg_revoke(%s::uuid, %s::uuid)", (rid, did)))
    def rs_dg_rotate(self, rid, did, h): return bool(self._one("SELECT web.rs_dg_rotate(%s::uuid, %s::uuid, %s)", (rid, did, h)))
    def rs_dg_pwd_clear(self, rid, did): return bool(self._one("SELECT web.rs_dg_pwd_clear(%s::uuid, %s::uuid)", (rid, did)))
    def rs_dg_delete(self, rid, did): return bool(self._one("SELECT web.rs_dg_delete(%s::uuid, %s::uuid)", (rid, did)))
    def dg_read_request(self, did, kind, key, ttl=120): return self._js(self._one("SELECT web.dg_read_request(%s::uuid, %s, %s, %s)", (did, kind, key, ttl)))
    def dg_read_get(self, did, rid): return self._js(self._one("SELECT web.dg_read_get(%s::uuid, %s::uuid)", (did, rid)))
    def wa_forget(self, uid): return bool(self._one("SELECT web.wa_forget(%s::uuid)", (uid,)))      # v109: حذف رقم التقرير اليومي من حساب المستخدم
    # ---- صفحات الهبوط + الطلبات (هجرة 106، v55)
    def lp_auto(self): return bool(self._one("SELECT web.lp_auto()"))      # true = نشر مباشر بدون موافقة الأدمن
    def lp_save(self, uid, page, hint, content): return self._js(self._one("SELECT web.lp_save(%s::uuid, %s::uuid, %s, %s::jsonb)", (uid, page, hint, json.dumps(content, ensure_ascii=False))))
    def lp_get(self, uid, page): return self._js(self._one("SELECT web.lp_get(%s::uuid, %s::uuid)", (uid, page)))
    def lp_list(self, uid): return self._js(self._one("SELECT web.lp_list(%s::uuid)", (uid,))) or []
    def lp_image_put(self, uid, page, idx, mime, data): return bool(self._one("SELECT web.lp_image_put(%s::uuid, %s::uuid, %s, %s, %s)", (uid, page, int(idx), mime, data)))
    def lp_image_del(self, uid, page, idx): return bool(self._one("SELECT web.lp_image_del(%s::uuid, %s::uuid, %s)", (uid, page, int(idx))))
    def lp_submit(self, uid, page): return bool(self._one("SELECT web.lp_submit(%s::uuid, %s::uuid)", (uid, page)))
    def lp_disable(self, uid, page, delete=False): return bool(self._one("SELECT web.lp_disable(%s::uuid, %s::uuid, %s)", (uid, page, bool(delete))))
    def _img(self, sql, args):
        with psycopg.connect(self.dsn, connect_timeout=5, autocommit=True) as c:
            r = c.execute(sql, args).fetchone()
            return (r[0], bytes(r[1])) if r else None
    def lp_image_get(self, uid, page, idx): return self._img("SELECT mime, data FROM web.lp_image_get(%s::uuid, %s::uuid, %s)", (uid, page, int(idx)))
    def lp_admin_list(self, uid): return self._js(self._one("SELECT web.lp_admin_list(%s::uuid)", (uid,)))      # يرفع forbidden لغير المدير
    def lp_admin_get(self, uid, page): return self._js(self._one("SELECT web.lp_admin_get(%s::uuid, %s::uuid)", (uid, page)))
    def lp_admin_image_get(self, uid, page, idx): return self._img("SELECT mime, data FROM web.lp_admin_image_get(%s::uuid, %s::uuid, %s)", (uid, page, int(idx)))
    def lp_admin_decide(self, uid, page, action, reason=""): return bool(self._one("SELECT web.lp_admin_decide(%s::uuid, %s::uuid, %s, %s)", (uid, page, action, reason)))
    def order_create_public(self, slug, name, phone, gov, district, notes, qty, source, ip_hash, ref):
        return self._js(self._one("SELECT web.order_create_public(%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)", (slug, name, phone, gov, district or None, notes or None, int(qty), json.dumps(source or {}, ensure_ascii=False), ip_hash, ref)))
    def order_list(self, uid, status="", source="", limit=100): return self._js(self._one("SELECT web.order_list(%s::uuid, %s, %s, %s)", (uid, status or None, source or None, int(limit)))) or {"counts": {}, "sources": {}, "rows": []}
    def plan_info(self, uid):
        v = self._js(self._one("SELECT web.plan_info(%s::uuid)", (uid,)))
        return v if isinstance(v, dict) else {}      # باقة المستخدم: tier/pages/snapchat/instagram/chat/wa
    def sub_info(self, uid):      # v166: sub_ends_at/trial_ends_at/free لقائمة «حسابي»
        v = self._js(self._one("SELECT web.sub_info(%s::uuid)", (uid,)))
        return v if isinstance(v, dict) else {}
    # ---- مدير أرقام واتساب (v62): كل الدوال تتحقق من المستخدم/الحساب/الباقة بالقاعدة
    def wa_info(self, uid):
        v = self._js(self._one("SELECT web.wa_info(%s::uuid)", (uid,)))
        return v if isinstance(v, dict) else {"enabled": False, "max": 0, "used": 0}
    def wa_list(self, uid): return self._js(self._one("SELECT web.wa_num_list(%s::uuid)", (uid,))) or []
    def wa_add(self, uid, acct, name, phone, cc, country, local, note): return str(self._one("SELECT web.wa_num_add(%s::uuid, %s, %s, %s, %s, %s, %s, %s)", (uid, acct, name, phone, cc, country, local, note)))
    def wa_edit(self, uid, num, name, note): return bool(self._one("SELECT web.wa_num_edit(%s::uuid, %s::uuid, %s, %s)", (uid, num, name, note)))
    def wa_enable(self, uid, num, on): return bool(self._one("SELECT web.wa_num_enable(%s::uuid, %s::uuid, %s)", (uid, num, bool(on))))
    def wa_delete(self, uid, num): return bool(self._one("SELECT web.wa_num_delete(%s::uuid, %s::uuid)", (uid, num)))
    def wa_recheck(self, uid, num): return bool(self._one("SELECT web.wa_num_recheck(%s::uuid, %s::uuid)", (uid, num)))
    def wa_eligible(self, uid, acct): return self._js(self._one("SELECT web.wa_eligible(%s::uuid, %s)", (uid, acct))) or []
    def wa_pick(self, uid, num, acct):
        v = self._js(self._one("SELECT web.wa_pick(%s::uuid, %s::uuid, %s)", (uid, num, acct)))
        return v if isinstance(v, dict) else {"ok": False, "reason": "error"}
    def wa_admin_overview(self, uid): return self._js(self._one("SELECT web.wa_admin_overview(%s::uuid)", (uid,)))      # None = مو مدير
    def order_new_count(self, uid): return int(self._one("SELECT web.order_new_count(%s::uuid)", (uid,)) or 0)      # شعار أيقونة الطلبات
    def order_export(self, uid, status="", source=""): return self._js(self._one("SELECT web.order_export(%s::uuid, %s, %s)", (uid, status or None, source or None))) or []
    def order_set_status(self, uid, order, status): return bool(self._one("SELECT web.order_set_status(%s::uuid, %s::uuid, %s)", (uid, order, status)))
    def order_delete(self, uid, order): return bool(self._one("SELECT web.order_delete(%s::uuid, %s::uuid)", (uid, order)))      # v105
    def objective_usage(self, uid): return self._js(self._one("SELECT web.objective_usage(%s::uuid)", (uid,)))      # None = مو مدير
    def my_campaigns(self, uid): return self._js(self._one("SELECT web.my_campaigns(%s::uuid)", (uid,))) or []
    def targeting_options(self, uid): return self._js(self._one("SELECT web.targeting_options(%s::uuid)", (uid,))) or {"countries": ["IQ"], "audiences": []}

    # ---- ربط فيسبوك بالمشاركة (هجرة 93)
    def bc_configured(self, uid): return bool(self._one("SELECT web.bc_configured(%s::uuid)", (uid,)) in (True, "t", "true"))
    def fb_pages(self, uid): return self._js(self._one("SELECT web.fb_pages(%s::uuid)", (uid,))) or []
    def meta_health(self, uid, acct): return self._js(self._one("SELECT web.meta_health_get(%s::uuid, %s)", (uid, acct)))      # v80b: {state, age_s} أو None
    def tt_preflight(self, uid, acct): return self._js(self._one("SELECT web.tt_preflight(%s::uuid, %s)", (uid, acct)))      # v112: {state} فحص مسبق قبل رفع تيك توك
    def share_begin(self, uid, acct, pages): return self._js(self._one("SELECT web.share_begin(%s::uuid, %s, %s::text[])", (uid, acct, list(pages))))
    def share_status(self, uid): return self._js(self._one("SELECT web.share_status(%s::uuid)", (uid,)))
    def share_cancel(self, uid): return self._one("SELECT web.share_cancel(%s::uuid)", (uid,))
    def share_recheck(self, uid): return self._one("SELECT web.share_recheck(%s::uuid)", (uid,))

    # ---- قراءات حية لصفحة الحساب (هجرة 91)
    def read_request(self, uid, kind, key, ttl=120): return self._js(self._one("SELECT web.read_request(%s::uuid, %s, %s, %s)", (uid, kind, key, ttl)))
    def read_get(self, uid, rid): return self._js(self._one("SELECT web.read_get(%s::uuid, %s::uuid)", (uid, rid)))

    def meta_interest_valid(self, uid, ids): return self._js(self._one("SELECT web.meta_interest_valid(%s::uuid, %s::text[])", (uid, list(ids)))) or []
    def launch_quota(self, uid): return self._js(self._one("SELECT web.launch_quota(%s::uuid)", (uid,))) or {}
    def interest_valid(self, uid, ids): return self._js(self._one("SELECT web.interest_valid(%s::uuid, %s::text[])", (uid, list(ids)))) or []
    def pixel_get(self, uid, acct, pixel): return self._js(self._one("SELECT web.pixel_get(%s::uuid, %s, %s)", (uid, acct, pixel)))      # v86: بكسل المستخدم (من آخر قراءة له) أو None

    # ---- فيديوهات الشرح (هجرة 123)
    def videos_list(self): return self._js(self._one("SELECT web.videos_list()")) or []

    # ---- آراء العملاء (هجرة 89)
    def review_summary(self): return self._js(self._one("SELECT web.review_summary()")) or {"count": 0, "avg": None, "items": []}
    def review_mine(self, uid): return self._js(self._one("SELECT web.review_mine(%s::uuid)", (uid,)))
    def review_submit(self, uid, stars, body): return self._js(self._one("SELECT web.review_submit(%s::uuid, %s, %s)", (uid, stars, body)))

    # ---- الموظف الذكي (هجرة 85)
    def chat_send(self, uid, body): return self._js(self._one("SELECT web.chat_send(%s::uuid, %s)", (uid, body)))
    def push_key(self): return self._one("SELECT web.push_key()")      # v139: مفتاح VAPID العام (الخاص ما يظهر للبوابة)
    def push_subscribe(self, uid, ep, p256dh, auth, ua): return bool(self._one("SELECT web.push_subscribe(%s::uuid, %s, %s, %s, %s)", (uid, ep, p256dh, auth, ua)))
    def chat_seen(self, uid): self._one("SELECT web.chat_seen(%s::uuid)", (uid,))      # هجرة 88: كل رسائل المحادثة صارت مقروءة
    def chat_list(self, uid, n=30): return self._js(self._one("SELECT web.chat_list(%s::uuid, %s)", (uid, n))) or {"pending": False, "messages": []}



    # ---- منظومة النمو (هجرة 119، v84a): الفحص المجاني + التقارير العامة + أحداث القياس + مركز النمو. كل الحدود بالقاعدة.
    def growth_cfg_public(self): return self._js(self._one("SELECT web.growth_cfg_public()")) or {}
    def growth_submit(self, token_hash, share_hash, ip_hash, gv, platform, objective, inp, result, pub):
        return self._js(self._one("SELECT web.growth_submit(%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb)", (token_hash, share_hash, ip_hash, gv or "", platform, objective, json.dumps(inp), json.dumps(result), json.dumps(pub))))
    def growth_get(self, h, kind): return self._js(self._one("SELECT web.growth_get(%s, %s)", (h, kind)))      # None = غير موجود/مطفي
    def growth_share_set(self, h, show, pub): return bool(self._one("SELECT web.growth_share_set(%s, %s, %s::jsonb)", (h, bool(show), json.dumps(pub))))
    def growth_png(self, share_hash): return self._img("SELECT mime, data FROM web.growth_png(%s)", (share_hash,))
    def growth_event(self, ev, gv, src=None): self._one("SELECT web.growth_event(%s, %s, %s)", (ev, gv or "", src))
    def growth_admin_get(self, uid): return self._js(self._one("SELECT web.growth_admin_get(%s::uuid)", (uid,)))      # None = مو مدير
    def growth_admin_set(self, uid, key, val): return self._js(self._one("SELECT web.growth_admin_set(%s::uuid, %s, %s)", (uid, key, val)))      # يرفع forbidden/bad_key/bad_value

    # ---- القياس + الملخص اليومي (هجرة 121، v84c/d)
    def growth_signup_note(self, token_hash, gv): self._one("SELECT web.growth_signup_note(%s, %s)", (token_hash, gv or ""))
    def growth_stats(self, uid, days): return self._js(self._one("SELECT web.growth_stats(%s::uuid, %s)", (uid, int(days))))      # None = مو مدير
    def growth_digest_src(self, uid): return self._js(self._one("SELECT web.growth_digest_src(%s::uuid)", (uid,)))      # None = الملخص مطفي
    # ---- الإحالات (هجرة 120، v84b): الحدود/الحماية/العزل كلها بالقاعدة
    def growth_ref_code(self, uid): return self._one("SELECT web.growth_ref_code(%s::uuid)", (uid,))      # None = الإحالات مطفية/مستخدم غير فعّال
    def growth_ref_click(self, code, gv): return bool(self._one("SELECT web.growth_ref_click(%s, %s)", (code, gv or "")))
    def growth_ref_attach(self, token_hash, code, gv, ip_hash): self._one("SELECT web.growth_ref_attach(%s, %s, %s, %s)", (token_hash, code, gv or "", ip_hash))
    def growth_ref_dash(self, uid): return self._js(self._one("SELECT web.growth_ref_dash(%s::uuid)", (uid,)))      # None = مطفي
    def growth_ref_admin(self, uid): return self._js(self._one("SELECT web.growth_ref_admin(%s::uuid)", (uid,)))      # None = مو مدير
    def growth_ref_decide(self, uid, rid, action): return str(self._one("SELECT web.growth_ref_decide(%s::uuid, %s::uuid, %s)", (uid, rid, action)))      # يرفع forbidden/bad_state/not_found

    # ---- نسيت كلمة السر (هجرة 115، v74): الدوال تتحقق وتحدّ كل شي بالقاعدة، وترجع رد محايد
    def pwd_reset_request(self, email, code, code_hash, ip_hash): return self._js(self._one("SELECT web.pwd_reset_request(%s, %s, %s, %s)", (email, code, code_hash, ip_hash)))
    def pwd_reset_verify(self, email, code_hash, token_hash): return bool(self._one("SELECT web.pwd_reset_verify(%s, %s, %s)", (email, code_hash, token_hash)))
    def pwd_reset_apply(self, token_hash, pwd): return bool(self._one("SELECT web.pwd_reset_apply(%s, %s)", (token_hash, pwd)))
    def pwd_reset_token_ok(self, token_hash): return bool(self._one("SELECT web.pwd_reset_token_ok(%s)", (token_hash,)))
