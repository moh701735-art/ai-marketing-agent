# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from service import rs_pages as rp


def X(**k):
    d = {"delegate_id": "d0000001-0000-0000-0000-000000000001", "label": "متجر", "ad_account": "7593807340588253185", "role": "admin", "allowance": 50.0, "daily_limit": 3, "today_used": 0, "stat": None, "reviews": None}
    d.update(k); return d


class TRsPages(unittest.TestCase):
    def test_01_adv_state_never_guesses(self):
        self.assertEqual(rp.adv_state(X())[::2], ("off", "جديد"))                                                                                 # بلا أرقام ← جديد (ما نخمّن نشط)
        st = {"active": 2, "campaigns": 3, "currency": "USD", "spend_today": 1}
        self.assertEqual(rp.adv_state(X(stat=st))[::2], ("on", "نشط"))
        self.assertEqual(rp.adv_state(X(stat=st, reviews={"1": {"state": "review"}}))[::2], ("on", "نشط"))      # v153.8: النشطة الفعلية تغلب
        self.assertEqual(rp.adv_state(X(stat=st, reviews={"1": {"state": "rejected"}, "2": {"state": "review"}}))[::2], ("on", "نشط"))      # قراءة قديمة بلا act: العدد كما هو
        self.assertEqual(rp.adv_state(X(stat={"active": 0, "campaigns": 2}, reviews={"1": {"state": "rejected"}}))[::2], ("att", "حملات مرفوضة"))
        self.assertEqual(rp.adv_state(X(stat={"active": 0}, reviews={"2": {"state": "review"}}))[::2], ("on", "قيد المراجعة"))
        self.assertEqual(rp.adv_state(X(stat=st, spend_out=True))[::2], ("att", "رصيده خلص"))
        self.assertEqual(rp.adv_state(X(stat={"active": 0}, expired=True))[::2], ("off", "منتهي"))

    def test_01b_rejected_campaigns_are_not_active(self):      # v153.9
        import datetime as D
        U = D.timezone.utc; now = D.datetime(2026, 12, 24, 13, 40, tzinfo=U)
        def x(act, rv, active=None): return X(stat={"active": len(act) if active is None else active, "act": act, "campaigns": 3}, reviews=rv)
        rej = {"state": "rejected", "since": "2026-12-24T11:37:16Z"}; ok = {"state": "active", "since": "2026-12-23T23:51:57Z"}
        # الحملة ENABLE بتيك توك لكن مجموعتها مرفوضة ← مو نشطة
        self.assertEqual(rp.adv_state(x(["1", "2"], {"1": rej, "2": rej}), now)[::2], ("att", "حملات مرفوضة"))
        self.assertEqual(rp.adv_state(x(["1", "2"], {"1": ok, "2": rej}), now)[::2], ("on", "نشط"))        # وحدة تشتغل فعلاً
        self.assertEqual(rp.adv_state(x(["2"], {"1": ok, "2": {"state": "review", "since": "2026-12-24T13:30:00Z"}}), now)[::2], ("on", "قيد المراجعة"))
        self.assertEqual(rp.adv_state(x([], {"1": {"state": "rejected", "since": "2026-12-20T00:00:00Z"}}), now)[::2], ("off", "ماكو حملات نشطة"))   # رفض أقدم من 24 ساعة
        self.assertEqual(rp.adv_state(x(["9"], {}), now)[::2], ("on", "نشط"))                              # حملة ما رفعها الموقع (بلا مراجعة): نثق بحالة تيك توك
        self.assertEqual(rp._rv_counts(x(["1", "2"], {"1": ok, "2": rej}), now)["active"], 1)

    def test_01c_phone_contacts(self):      # v154
        from service import delegate as dgm
        self.assertEqual(dgm.clean_phone("07701234567"), "9647701234567")
        self.assertEqual(dgm.clean_phone("+964 770 123 4567"), "9647701234567")
        self.assertEqual(dgm.clean_phone("٠٧٧٠١٢٣٤٥٦٧"), "9647701234567")
        self.assertEqual(dgm.clean_phone(""), "")
        self.assertIsNone(dgm.clean_phone("12"))
        self.assertIsNone(dgm.clean_phone("abc<script>"))
        x = {"delegate_id": "0" * 8 + "-0000-0000-0000-" + "0" * 12, "label": "<b>عبد</b>", "ad_account": "77226", "phone": "9647701234567"}
        h = rp.contacts_page("c", {"name": "م"}, [x, {**x, "delegate_id": "1" * 8 + "-0000-0000-0000-" + "0" * 12, "phone": None}])
        self.assertIn("tel:+9647701234567", h); self.assertIn("https://wa.me/9647701234567", h); self.assertIn("إضافة رقم", h); self.assertNotIn("<b>عبد</b>", h)
        bad = rp.contacts_page("c", {"name": "م"}, [{**x, "phone": "1;<x>"}])
        self.assertNotIn("tel:", bad)                       # رقم تالف بالقاعدة ما يتحوّل لرابط

    def test_01d_direct_launch_pages(self):      # v155
        rows = [{"account": "7722600001", "agency": "نور<b>", "bal": {"balance": 120.5, "currency": "USD"}}, {"account": "7722600002", "agency": None, "bal": None}, {"account": "bad;<x>", "agency": "س"}]
        h = rp.launch_pick_page("c", {"name": "م"}, rows, {"7722600001": "حساب <i>1</i>"})
        self.assertIn('href="/ag/launch/7722600001"', h); self.assertIn("120.5 USD", h); self.assertIn("غير متاح", h)
        self.assertIn("نور&lt;b&gt;", h); self.assertNotIn("نور<b>", h); self.assertNotIn("bad;", h); self.assertNotIn("<i>1</i>", h)
        acts = [{"action_id": "0" * 8 + "-0000-0000-0000-" + "0" * 12, "status": "done", "name": "<u>حملة</u>", "agency": "نور", "usd_total": 30, "currency": "USD", "created_at": "2026-12-24T10:00:00Z"}, {"action_id": "zz", "status": "done"}]
        c = rp.campaigns_page("c", {"name": "م"}, acts, {})
        self.assertIn("/ag/action/00000000-0000-0000-0000-000000000000", c); self.assertNotIn("<u>", c); self.assertNotIn("/ag/action/zz", c)
        self.assertIn("/ag/launch", rp.home_page("c", {"name": "م", "totals": {}}, []))
        self.assertIn("ما رفعت حملات", rp.campaigns_page("c", {"name": "م"}, [], {}))

    def test_02_home_filter_search_escape_and_empty(self):
        st = {"active": 1, "campaigns": 1, "currency": "USD", "spend_today": 2.5, "results": 7}
        its = [X(label="<b>نور</b>", stat=st), X(delegate_id="d0000002-0000-0000-0000-000000000002", label="عيادة", ad_account="1111111", spend_out=True, stat=st)]
        rs = {"name": "وكيل <i>بغداد</i>", "city": "بغداد", "totals": {"n": 2, "spend_today": 2.5, "campaigns": 2, "live": 2, "results": 14}, "has_pwd": True}
        h = rp.home_page("c", rs, its); self.assertIn("&lt;b&gt;نور&lt;/b&gt;", h); self.assertNotIn("<b>نور</b>", h); self.assertIn("&lt;i&gt;بغداد&lt;/i&gt;", h); self.assertNotIn("<i>بغداد</i>", h)
        self.assertIn("الكل (2)", h); self.assertIn("نشط (1)", h); self.assertIn("متوقف (1)", h)
        h = rp.home_page("c", rs, its, f="off"); self.assertIn("عيادة", h); self.assertNotIn("نور", h)
        h = rp.home_page("c", rs, its, q="1111111"); self.assertIn("عيادة", h); self.assertNotIn("&lt;b&gt;نور", h)
        self.assertIn("ما في معلنين بهذا الفلتر", rp.home_page("c", rs, its, q="غير موجود"))
        self.assertNotIn("/ag/a/zz", rp.home_page("c", rs, [X(delegate_id="zz")]))                                                                         # معرّف غير صالح ما يُعرض

    def test_02b_new_design_pages(self):
        rs = {"name": "<i>بغداد</i>", "city": "x", "totals": {"n": 1}, "accounts": ["7593807340588253185"], "has_pwd": False, "max_allow_usd": 200}
        h = rp.me_page("c", rs); self.assertIn("/ag/logout", h); self.assertIn("&lt;i&gt;بغداد", h); self.assertNotIn("<i>بغداد", h)
        self.assertIn('href="/ag/add"', rp.home_page("c", rs, [])); self.assertIn("حسابي", h)
        st = {"active": 1, "campaigns": 3, "currency": "USD", "spend_today": 12, "spend_total": 62, "results": 342, "impressions": 48200, "at": "2026-12-23T09:30:00"}
        rv = {"1": {"state": "rejected", "name": "<k>", "reason": "ادعاء غير مثبت"}, "2": {"state": "review"}, "3": {"state": "active"}}
        h = rp.advertiser_page("c", rs, X(role="admin", allowance=100, daily_limit=3, stat=st, reviews=rv)); self.assertIn("ادعاء غير مثبت", h); self.assertIn("&lt;k&gt;", h); self.assertNotIn("<k>", h)
        self.assertIn("width:62%", h); self.assertIn("المتبقي: 38$", h); self.assertIn("48,200", h)

    def test_02c_iqd_account_shown_in_dinar_not_dollar(self):      # v165
        rs = {"name": "x", "city": "x", "totals": {"n": 1}, "accounts": ["7598585002137501703"], "has_pwd": False, "max_allow_usd": 200}
        st = {"active": 1, "campaigns": 1, "currency": "IQD", "spend_today": 45.38, "spend_total": 45.38, "results": 0, "impressions": 175, "at": "2026-12-25T17:28:24Z"}
        it = X(role="admin", allowance=100, daily_limit=10, stat=st)
        for h in (rp.advertiser_page("c", rs, it), rp._card(it)):
            self.assertIn("45.38 IQD", h); self.assertNotIn("45.38$", h); self.assertNotIn("$45.38", h)
        self.assertNotIn("width:", rp.advertiser_page("c", rs, it).split("رصيده وصرفه")[1].split("حالة حملاته")[0]); self.assertIn("100$", rp.advertiser_page("c", rs, it))      # الرصيد بالدولار بلا نسبة
    def test_02d_menu_subscription_rows(self):      # v166
        from service import pages
        fut, past = "2999-01-24T10:00:00+00:00", "2020-01-01T00:00:00+00:00"
        r = pages.sub_rows({"plan": {"tier": "p2"}, "sub": {"sub_ends_at": fut, "free": False}}); self.assertEqual(r, [("الباقة", "🔵 Power · ينتهي 2999-01-24")])
        self.assertIn("Starter", pages.sub_rows({"plan": {"tier": "p1"}, "sub": {"sub_ends_at": fut}})[0][1]); self.assertIn("Titan", pages.sub_rows({"plan": {"tier": "p3"}, "sub": {"sub_ends_at": fut}})[0][1])
        self.assertEqual(pages.sub_rows({"plan": {"tier": ""}, "sub": {"sub_ends_at": fut}}), [("الباقة", "كاملة · ينتهي 2999-01-24")])
        self.assertEqual(pages.sub_rows({"plan": {}, "sub": {"trial_ends_at": fut}}), [("الاشتراك", "أنت غير مشترك حالياً في الموقع")])
        self.assertEqual(pages.sub_rows({"plan": {}, "sub": {"free": True}}), [("الاشتراك", "أنت غير مشترك حالياً في الموقع")])
        self.assertEqual(pages.sub_rows({"plan": {"tier": "p2"}, "sub": {"sub_ends_at": past}}), [("الاشتراك", "انتهى اشتراكك بتاريخ 2020-01-01")])
        self.assertEqual(pages.sub_rows({"plan": {"tier": "p2"}}), [("الباقة", "🔵 Power")]); self.assertEqual(pages.sub_rows({"plan": {}}), [])      # فشل قراءة sub: بلا تخمين
        pages.CTX.who = {"name": "x", "email": "a@b.c", "status": "active", "plan": {"tier": "p2"}, "sub": {"sub_ends_at": fut}}
        try: h = pages.menu_html(); self.assertIn("Power", h); self.assertIn("2999-01-24", h)
        finally: pages.CTX.who = None

    def test_02e_monitoring_button_attn_filter_and_readonly(self):      # v167
        did = "11111111-1111-1111-1111-111111111111"
        ok = X(delegate_id=did, role="admin", allowance=100, daily_limit=3, today_used=1, uses=5, last_seen_at="2999-01-01T00:00:00Z", created_at="2020-01-01T00:00:00Z")
        bad = X(delegate_id="22222222-2222-2222-2222-222222222222", label="<متعثر>", spend_out=True, daily_limit=3, today_used=3, uses=0, last_seen_at="2020-01-01T00:00:00Z", created_at="2020-01-01T00:00:00Z")
        self.assertEqual(rp.attn(ok), []); w = rp.attn(bad); self.assertIn("وصل سقف الصرف وانوقفت حملاته", w); self.assertIn("وصل حد حملات اليوم", w); self.assertTrue(any(s.startswith("ما دخل من") for s in w))
        self.assertEqual(rp.attn(X(uses=0, last_seen_at=None, created_at="2999-01-01T00:00:00Z")), []); self.assertEqual(rp.attn(X(uses=0, last_seen_at=None, created_at="2020-01-01T00:00:00Z")), ["ما دخل أبداً"])
        c = rp._card(ok); self.assertIn('href="/ag/a/%s/view"' % did, c); self.assertIn("الدخول إلى المعلن", c); self.assertNotIn("⚠️", c); self.assertIn("⚠️", rp._card(bad)); self.assertNotIn("<متعثر>", rp._card(bad))
        rs = {"name": "x", "city": "x", "totals": {"n": 2}, "accounts": [], "has_pwd": False, "max_allow_usd": 200}
        h = rp.home_page("c", rs, [ok, bad]); self.assertIn("يحتاج متابعة (1)", h); self.assertIn("/ag?f=att", h)
        h = rp.home_page("c", rs, [ok, bad], f="att"); self.assertIn("&lt;متعثر&gt;", h); self.assertNotIn('href="/ag/a/%s"' % did, h)
        v = rp.view_html('<a href="/d/launch">a</a><a href="/d?f=on">b</a><a href="/d">c</a><a href="/d/action/aaaaaaaa-1111-2222-3333-444444444444">d</a><form method="post" action="/d/pwd"><input name="x"><button>go</button></form>', did)
        for f in ('/ag/a/%s/view/launch' % did, '/ag/a/%s/view?f=on' % did, 'href="/ag/a/%s/view"' % did, '/ag/a/%s/log#aaaaaaaaa-1111' % did, 'action="#"', "<input disabled", "<button disabled", 'onsubmit="return false"'): self.assertIn(f, v, f)
        self.assertNotIn('"/d', v)

    def test_02f_partner_badge_only_on_home_header(self):      # v168
        rs = {"name": "مهند", "city": "x", "totals": {"n": 0}, "accounts": [], "has_pwd": False, "max_allow_usd": 200}
        h = rp.home_page("c", rs, []); self.assertIn('<span class="pt">شريك معتمد</span>', h); self.assertIn("مهند", h)
        self.assertNotIn("شريك معتمد", rp.advertiser_page("c", rs, X(role="admin")))
        self.assertNotIn("شريك معتمد", rp.me_page("c", rs))

    def test_03_add_page_no_accounts_and_owner_page_escapes(self):
        self.assertIn("ما عندك حسابات إعلانية مخصّصة", rp.add_page("c", {"accounts": []}, {}))
        h = rp.add_page("c", {"accounts": ["7593807340588253185", "bad"], "max_allow_usd": 200}, {"7593807340588253185": "<x>"}); self.assertIn("&lt;x&gt;", h); self.assertNotIn('value="bad"', h)
        items = [{"reseller_id": "e0000001-0000-0000-0000-000000000001", "name": "<s>بغداد", "city": "x", "accounts": ["7593807340588253185"], "max_advertisers": 50, "max_allow_usd": 200, "has_pwd": False, "revoked": False, "totals": {"n": 3, "active": 3, "spend_today": 10, "campaigns": 2}}]
        h = rp.owner_page("c", items, [{"external_id": "7593807340588253185", "name": "<acc>"}]); self.assertIn("&lt;s&gt;بغداد", h); self.assertNotIn("<s>", h); self.assertIn("&lt;acc&gt;", h); self.assertIn("checked", h)


if __name__ == "__main__": unittest.main()
