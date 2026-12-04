# -*- coding: utf-8 -*-
"""v62: مدير أرقام واتساب end-to-end بدون أي اتصال حقيقي: الموقع (HTTP) + مخزن بالذاكرة بنفس قواعد القاعدة + عامل الفحص مع Mock لواجهة تيك توك.
السيناريوهات الـ16 من طلب المالك. (قواعد القاعدة نفسها مختبرة على Postgres حقيقي بـtest_db84::test_120.)"""
import json, re, threading, unittest
from http.server import ThreadingHTTPServer
from tests.test_service import FakeStore, Client
from web_portal.service import app, security as sec, wa_pages
from web_portal.actions import wa_numbers as W

A1, A2 = "7593807340588253185", "7593807340588253186"
ACCT = {"platform": "tiktok", "external_id": A1, "name": "boostpro13", "currency": "IQD", "enabled": True}
ACCT2 = {**ACCT, "external_id": A2, "name": "second"}
FORM = {"account": A1, "objective": "whatsapp", "codes": "AbCdEf123456", "budget": "25000", "currency": "IQD", "days": "1", "name": "تجربة", "whatsapp": "07701234567", "url": ""}
CFG = {"app_id": "7688235455380193301", "base_url": "https://app.example.test"}


class WaStore(FakeStore):
    """نفس منطق web.wa_* بالقاعدة (ملكية/حد/باقة/ربط فعلي)."""
    def __init__(self):
        super().__init__(); self.nums = {}; self.on = True; self.mx = 30; self.n = 0; self.mine = {A1, A2}; self.campaigns = {}
    def wa_info(self, uid): return {"enabled": self.on, "max": self.mx, "used": len([x for x in self.nums.values() if x["user"] == uid and not x["del"]])}
    def _mine(self, uid): return [x for x in self.nums.values() if x["user"] == uid and not x["del"]]
    def wa_list(self, uid): return [{**{k: v for k, v in x.items() if k not in ("user", "del")}, "campaigns": self.campaigns.get(x.get("local"), 0)} for x in self._mine(uid)]
    def wa_add(self, uid, acct, name, phone, cc, country, local, note):
        if not self.on: raise RuntimeError("feature_off")
        if self.mx <= 0: raise RuntimeError("plan_locked")
        if acct not in self.mine: raise RuntimeError("bad_account")
        if len([x for x in self._mine(uid) if x["ad_account"] == acct]) >= self.mx: raise RuntimeError("limit_reached")
        if any(x["ad_account"] == acct and x["phone"] == phone for x in self._mine(uid)): raise RuntimeError("duplicate")
        self.n += 1; i = "%08x-0000-0000-0000-%012x" % (self.n, self.n)
        self.nums[i] = {"id": i, "user": uid, "del": False, "name": name, "phone": phone, "local": local, "country_code": cc, "country": country, "ad_account": acct, "status": "checking", "detail": "", "enabled": True, "note": note, "created_at": "2026-12-03T10:00:00", "checked_at": None, "checking": True}
        return i
    def _get(self, uid, i): x = self.nums.get(i); return x if x and x["user"] == uid and not x["del"] else None
    def wa_edit(self, uid, i, name, note): x = self._get(uid, i); x and x.update(name=name, note=note); return bool(x)
    def wa_enable(self, uid, i, on): x = self._get(uid, i); x and x.update(enabled=bool(on)); return bool(x)
    def wa_delete(self, uid, i): x = self._get(uid, i); x and x.update({"del": True, "enabled": False}); return bool(x)
    def wa_recheck(self, uid, i):
        x = self._get(uid, i)
        if not x or x["checking"]: return False
        x.update(checking=True, status=x["status"] if x["status"] == "linked" else "checking"); return True
    def wa_eligible(self, uid, acct): return [{"id": x["id"], "name": x["name"], "phone": x["phone"]} for x in self._mine(uid) if self.on and x["ad_account"] == acct and x["enabled"] and x["status"] == "linked" and x["local"]]
    def wa_pick(self, uid, i, acct):
        x = self._get(uid, i)
        if not self.on: return {"ok": False, "reason": "feature_off"}
        if not x: return {"ok": False, "reason": "not_found"}
        for bad, why in ((x["ad_account"] != acct, "account_mismatch"), (not x["enabled"], "disabled"), (x["status"] != "linked", "not_linked"), (not x["local"], "unsupported_country")):
            if bad: return {"ok": False, "reason": why}
        return {"ok": True, "phone_local": x["local"]}
    def wa_admin_overview(self, uid):
        if uid not in getattr(self, "admins", set()): raise RuntimeError("forbidden")
        rows = [x for x in self.nums.values() if not x["del"]]
        return {"enabled": self.on, "max": {"p1": 30, "p2": 30, "p3": 30, "none": 30}, "total": len(rows), "by_status": {"linked": len([x for x in rows if x["status"] == "linked"])}, "per_account": [{"acct": A1, "n": len(rows), "linked": 0}], "review": 0, "campaigns_wa": 0}
    # عامل الفحص: نفس claim/apply
    def claim(self): out = [x for x in self.nums.values() if x["checking"] and not x["del"]]; return [{"num_id": x["id"], "user_id": x["user"], "tenant_id": "22222222-2222-2222-2222-222222222222", "ad_account": x["ad_account"], "phone": x["phone"]} for x in out]
    def apply(self, nid, st, dt): x = self.nums[nid]; x.update(status=st, detail=dt, checking=False, checked_at="2026-12-03T10:05:00")


class MockTikTok:
    """واجهة تيك توك الوهمية: مصادر الرسائل لكل (حساب، رقم). أخطاء قابلة للحقن. تسجّل كل عملية للتأكد أنها قراءة فقط."""
    def __init__(self): self.sets = {}; self.err = None; self.ops = []
    def link(self, acct, phone): self.sets.setdefault(acct, set()).add(re.sub(r"\D", "", phone))
    def __call__(self, ctx, op, acct, params):
        self.ops.append(op)
        if self.err: raise RuntimeError(self.err)
        d = params["messaging_app_account_id"]; hit = [x for x in self.sets.get(acct, ()) if x == d or x.endswith(d.lstrip("0"))]
        return {"message_event_set_list": [{"message_event_set_id": "1", "message_event_name": "WhatsApp_%s_ab" % hit[0]}] if hit else []}


class T(unittest.TestCase):
    def setUp(self):
        self.st = WaStore(); self.st.extra_accts = [ACCT, ACCT2]; self.st.launch_on = True; self.tt = MockTikTok()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=CFG)); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.cl = Client(self.srv.server_address[1])
        self.uid = self.st.add_user("Client@Acme.com", sec.hash_password("correct-horse-9")); self.login(self.cl)
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()
    def login(self, cl, email="client@acme.com"): t = cl.csrf(); return cl.req("POST", "/login", {"csrf": t, "email": email, "password": "correct-horse-9"})
    def other(self):
        self.st.add_user("Other@Acme.com", sec.hash_password("correct-horse-9")); c = Client(self.srv.server_address[1]); self.login(c, "other@acme.com"); return c
    def add(self, phone="07701234567", name="خدمة", acct=A1, cc="+964", cl=None):
        cl = cl or self.cl; t = cl.csrf("/wa-numbers"); s, b, h = cl.req("POST", "/wa-numbers/add", {"csrf": t, "account": acct, "name": name, "cc": cc, "phone": phone, "note": ""}); return s, h.get("location", "")
    def run_checks(self):
        class D:
            def __init__(d, st): d.st = st; d.done = False
            def psql(d, sql, v=None):
                if "wa_checks_claim" in sql:
                    if d.done: return "[]"
                    d.done = True; return json.dumps(d.st.claim())
                d.st.apply(v["nid"], v["st"], v["dt"]); return "t"
        d = D(self.st)
        while W.process(d, lambda m: None, lambda tid: "ctx", self.tt): pass
    def page(self, cl=None, q=""): s, b, _ = (cl or self.cl).req("GET", "/wa-numbers" + q); return s, b
    def nid(self, n=0): return sorted(self.st.nums)[n]

    def test_01_add_one_number_goes_to_checking_not_linked(self):
        s, loc = self.add(); self.assertEqual((s, loc), (302, "/wa-numbers?m=added")); x = self.st.nums[self.nid()]
        self.assertEqual((x["phone"], x["local"], x["status"], x["ad_account"]), ("+9647701234567", "07701234567", "checking", A1))
        s, b = self.page(); self.assertIn("قيد الفحص", b); self.assertNotIn("مربوط بتيك توك — صالح", b)                                         # ما ندّعي ربط

    def test_02_add_30_and_03_31st_rejected_per_ad_account(self):
        for k in range(30): self.assertEqual(self.add("0770%07d" % (1000000 + k), "ر%d" % k)[1], "/wa-numbers?m=added", k)
        self.assertEqual(self.add("07709999999", "31")[1], "/wa-numbers?m=limit_reached"); self.assertEqual(len(self.st.nums), 30)
        self.assertEqual(self.add("07709999999", "حساب ثاني", acct=A2)[1], "/wa-numbers?m=added")                                              # الحد لكل حساب إعلاني
        s, b = self.page(); self.assertIn("30 رقم لكل حساب إعلاني هو حد إدارة داخلي", b); self.assertIn("مو حد من تيك توك", b)

    def test_04_rename_05_delete_06_disable(self):
        self.add(); i = self.nid(); t = self.cl.csrf("/wa-numbers")
        self.assertEqual(self.cl.req("POST", "/wa-numbers/%s/edit" % i, {"csrf": t, "name": "المبيعات", "note": "ملاحظة"})[2]["location"], "/wa-numbers?m=edited"); self.assertEqual(self.st.nums[i]["name"], "المبيعات")
        self.assertEqual(self.cl.req("POST", "/wa-numbers/%s/toggle" % i, {"csrf": t, "on": "0"})[2]["location"], "/wa-numbers?m=toggled"); self.assertFalse(self.st.nums[i]["enabled"])
        s, b = self.page(); self.assertIn("معطّل", b)
        self.assertEqual(self.cl.req("POST", "/wa-numbers/%s/delete" % i, {"csrf": t})[2]["location"], "/wa-numbers?m=deleted"); self.assertTrue(self.st.nums[i]["del"])
        self.assertEqual(self.add()[1], "/wa-numbers?m=added")                                                                                 # الحذف يفرّغ المكان ويسمح بنفس الرقم

    def test_07_link_to_ad_account_only_own_accounts(self):
        self.assertEqual(self.add(acct="7593807340599999")[1], "/wa-numbers?m=bad_account"); self.assertEqual(self.add(acct="abc")[1], "/wa-numbers?m=bad_account")
        self.assertEqual(self.add(acct=A2)[1], "/wa-numbers?m=added"); self.assertEqual(self.st.nums[self.nid()]["ad_account"], A2)

    def test_08_choose_number_in_campaign_uses_linked_number_only_end_to_end(self):
        self.add("07701234567", "الخدمة"); self.tt.link(A1, "+9647701234567"); self.run_checks(); self.assertEqual(self.st.nums[self.nid()]["status"], "linked"); self.assertEqual(set(self.tt.ops), {"tiktok.read_message_event_set"})
        tok = self.cl.csrf("/account/tiktok/" + A1); s, b, _ = self.cl.req("GET", "/account/tiktok/" + A1); self.assertIn('name="wa_pick"', b); self.assertIn("خدمة — +9647701234567", b)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "whatsapp": "07709999999", "wa_pick": self.nid(), "csrf": tok}); self.assertEqual(s, 200, b[:300])
        a = list(self.st.actions.values())[-1]; self.assertEqual(a["params"]["whatsapp_number"], "07701234567")                                   # الرقم المختار يغلب المكتوب

    def test_09_account_without_eligible_numbers_has_no_picker_and_other_account_number_refused(self):
        self.add("07701234567", "A1"); self.tt.link(A1, "+9647701234567"); self.run_checks()
        s, b, _ = self.cl.req("GET", "/account/tiktok/" + A2); self.assertNotIn('name="wa_pick"', b)
        tok = self.cl.csrf("/account/tiktok/" + A2); s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "account": A2, "wa_pick": self.nid(), "csrf": tok}); self.assertEqual(s, 400); self.assertIn("حساب إعلاني ثاني", b)
        self.assertEqual(getattr(self.st, "actions", {}), {})

    def test_10_unsupported_market_saved_but_not_usable_for_launch(self):
        self.assertEqual(self.add("0551234567", "سعودي", cc="+966")[1], "/wa-numbers?m=added"); self.tt.link(A1, "+966551234567"); self.run_checks(); self.assertEqual(self.st.nums[self.nid()]["status"], "linked")
        self.assertEqual(self.st.wa_eligible(self.uid, A1), [])                                                                                    # مربوط لكن ما له صيغة محلية للرفع الحالي
        tok = self.cl.csrf("/account/tiktok/" + A1); s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "wa_pick": self.nid(), "csrf": tok}); self.assertEqual(s, 400); self.assertIn("خارج العراق", b)

    def test_11_unverified_number_is_refused(self):
        self.add(); self.run_checks(); x = self.st.nums[self.nid()]; self.assertEqual(x["status"], "not_linked"); self.assertIn("Events Manager", x["detail"])
        tok = self.cl.csrf("/account/tiktok/" + A1); s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "wa_pick": self.nid(), "csrf": tok}); self.assertEqual(s, 400); self.assertIn("مو مربوط بتيك توك", b); self.assertEqual(getattr(self.st, "actions", {}), {})

    def test_12_insufficient_permissions_marks_unsupported(self):
        self.add(); self.tt.err = "no permission to operate advertiser (40001)"; self.run_checks(); x = self.st.nums[self.nid()]
        self.assertEqual(x["status"], "unsupported"); s, b = self.page(); self.assertIn("غير مدعوم", b); self.assertEqual(self.st.wa_eligible(self.uid, A1), [])

    def test_13_cross_user_access_blocked_everywhere(self):
        self.add(); self.tt.link(A1, "+9647701234567"); self.run_checks(); i = self.nid(); c = self.other(); t = c.csrf("/wa-numbers")
        s, b = self.page(c); self.assertNotIn("+9647701234567", b); self.assertNotIn("<h2>خدمة", b)
        for act, data in (("edit", {"name": "سرقة", "note": ""}), ("toggle", {"on": "0"}), ("delete", {}), ("recheck", {})):
            self.assertIn(c.req("POST", "/wa-numbers/%s/%s" % (i, act), {"csrf": t, **data})[2]["location"], ("/wa-numbers?m=nf", "/wa-numbers?m=wait"), act)
        x = self.st.nums[i]; self.assertEqual((x["name"], x["enabled"], x["del"]), ("خدمة", True, False))
        self.assertEqual(c.req("POST", "/wa-numbers/%s/edit" % i, {"name": "x"})[0], 403)                                                         # بلا CSRF
        self.st.extra_accts = [ACCT]; tk = c.csrf("/account/tiktok/" + A1); s, b, _ = c.req("POST", "/launch/preview", {**FORM, "wa_pick": i, "csrf": tk}); self.assertEqual(s, 400); self.assertIn("مو من أرقامك", b)
        self.assertEqual(Client(self.srv.server_address[1]).req("GET", "/wa-numbers")[0], 302)                                                    # بلا جلسة

    def test_14_tiktok_api_failure_never_marks_linked(self):
        self.add(); self.tt.link(A1, "+9647701234567"); self.tt.err = "boom 500 upstream"; self.run_checks(); x = self.st.nums[self.nid()]
        self.assertEqual(x["status"], "check_failed"); s, b = self.page(); self.assertIn("تعذّر الفحص", b); self.assertEqual(self.st.wa_eligible(self.uid, A1), [])

    def test_15_idempotent_retry(self):
        self.assertEqual(self.add()[1], "/wa-numbers?m=added"); self.assertEqual(self.add()[1], "/wa-numbers?m=duplicate"); self.assertEqual(len(self.st.nums), 1)
        t = self.cl.csrf("/wa-numbers"); i = self.nid(); self.assertEqual(self.cl.req("POST", "/wa-numbers/%s/recheck" % i, {"csrf": t})[2]["location"], "/wa-numbers?m=wait")   # لسا شغّال
        self.tt.link(A1, "+9647701234567"); self.run_checks(); self.run_checks(); self.assertEqual(self.st.nums[i]["status"], "linked"); self.assertEqual(len(self.tt.ops), 1)   # ما انفحص مرتين

    def test_16_old_campaigns_and_manual_number_unaffected_when_feature_off_or_no_pick(self):
        tok = self.cl.csrf("/account/tiktok/" + A1); s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "csrf": tok}); self.assertEqual(s, 200)
        self.assertEqual(list(self.st.actions.values())[-1]["params"]["whatsapp_number"], "07701234567")                                          # الرقم اليدوي القديم كما هو
        self.st.on = False; s, b, _ = self.cl.req("GET", "/account/tiktok/" + A1); self.assertNotIn('name="wa_pick"', b); self.assertIn('name="whatsapp"', b)
        s, b = self.page(); self.assertEqual(s, 200); self.assertIn("قيد التحديث", b)
        tok = self.cl.csrf("/account/tiktok/" + A1); s, b, _ = self.cl.req("POST", "/launch/preview", {**FORM, "wa_pick": "11111111-0000-0000-0000-000000000001", "csrf": tok}); self.assertEqual(s, 400)   # الميزة مطفية: ما نقبل wa_pick

    def test_17_bad_input_xss_admin_block_menu_and_plan_lock(self):
        for ph in ("abc", "123", "0712345678", "+9660551"): self.assertEqual(self.add(ph, "x")[1], "/wa-numbers?m=bad_phone", ph)
        self.assertEqual(self.add("07701234567", "<script>alert(1)</script>")[1], "/wa-numbers?m=added"); s, b = self.page(); self.assertNotIn("<script>alert(1)", b); self.assertIn("&lt;script&gt;", b)
        s, b = self.page(q="?q=zzz"); self.assertIn("ما في أرقام مطابقة", b); s, b = self.page(q="?st=linked"); self.assertIn("ما في أرقام مطابقة", b); s, b = self.page(q="?st=checking"); self.assertIn("&lt;script&gt;", b)
        s, b, _ = self.cl.req("GET", "/"); self.assertIn('href="/wa-numbers"', b)
        self.st.mx = 0; s, b = self.page(); self.assertIn("الباقات", b); self.assertNotIn('action="/wa-numbers/add"', b)
        self.st.admins = {self.uid}; self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}; s, b, _ = self.cl.req("GET", "/admin"); self.assertIn("مدير الأرقام", b); self.assertNotIn("7701234567", b)

    def test_19_admin_block_shows_review_errors_and_plan_settings_without_numbers(self):
        h = wa_pages.wa_admin_block({"enabled": True, "max": {"p1": 0, "p2": 10, "p3": 30, "none": 30}, "camp": {"p1": False, "p2": True, "p3": True, "none": True}, "acc": {"p1": 1, "p2": 5, "p3": 20, "none": 50}, "total": 3, "by_status": {"check_failed": 2},
            "per_account": [], "review": 1, "campaigns_wa": 0, "review_list": [{"acct": A1, "failed": 2, "unsupported": 0}], "errors": [{"detail": "<i>تعذّر</i>", "n": 2}]})
        self.assertIn("حسابات تحتاج مراجعة", h); self.assertIn(A1, h); self.assertIn("&lt;i&gt;تعذّر", h); self.assertIn("Starter لا", h); self.assertNotIn("+964", h)
        self.assertTrue(wa_pages.PICK_ERR["plan_campaigns"].startswith("استخدام"))

    def test_20_howto_card_only_for_unlinked_numbers(self):
        self.add(); self.run_checks(); s, b = self.page(); self.assertIn("كيف أربط هذا الرقم بتيك توك؟", b); self.assertIn("Events Manager", b); self.assertIn('rel="noopener noreferrer"', b)
        self.tt.link(A1, "+9647701234567"); self.st.nums[self.nid()]["checking"] = True; self.run_checks(); s, b = self.page(); self.assertNotIn("كيف أربط هذا الرقم", b)

    def test_18_normalize_table(self):
        N = wa_pages.normalize
        self.assertEqual(N("+964", "٠٧٧٠١٢٣٤٥٦٧")[:2], ("+9647701234567", "07701234567")); self.assertEqual(N("+966", "0551234567"), ("+966551234567", None, "السعودية", ""))
        for bad in (("+964", "07123"), ("+999", "07701234567"), ("+964", ""), ("+966", "+9647701234567")): self.assertEqual(N(*bad)[3], "bad_phone", bad)


if __name__ == "__main__": unittest.main()
