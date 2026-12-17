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

    def test_19_admin_block_shows_review_errors_and_plan_settings_without_numbers(self):
        h = wa_pages.wa_admin_block({"enabled": True, "max": {"p1": 0, "p2": 10, "p3": 30, "none": 30}, "camp": {"p1": False, "p2": True, "p3": True, "none": True}, "acc": {"p1": 1, "p2": 5, "p3": 20, "none": 50}, "total": 3, "by_status": {"check_failed": 2},
            "per_account": [], "review": 1, "campaigns_wa": 0, "review_list": [{"acct": A1, "failed": 2, "unsupported": 0}], "errors": [{"detail": "<i>تعذّر</i>", "n": 2}]})
        self.assertIn("حسابات تحتاج مراجعة", h); self.assertIn(A1, h); self.assertIn("&lt;i&gt;تعذّر", h); self.assertIn("Starter لا", h); self.assertNotIn("+964", h)
        self.assertTrue(wa_pages.PICK_ERR["plan_campaigns"].startswith("استخدام"))

    def test_18_normalize_table(self):
        N = wa_pages.normalize
        self.assertEqual(N("+964", "٠٧٧٠١٢٣٤٥٦٧")[:2], ("+9647701234567", "07701234567")); self.assertEqual(N("+966", "0551234567"), ("+966551234567", None, "السعودية", ""))
        for bad in (("+964", "07123"), ("+999", "07701234567"), ("+964", ""), ("+966", "+9647701234567")): self.assertEqual(N(*bad)[3], "bad_phone", bad)


if __name__ == "__main__": unittest.main()
