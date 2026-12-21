# -*- coding: utf-8 -*-
"""v126: واجهة الموبايل للوحة (service/dash_ui.py): بنية الصفحة، الشريط السفلي، المهام السريعة، وعدم اختلاق أرقام. HTML فقط (بلا DB)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import pages as P, dash_ui as D, emp_img

TOK = "b" * 32
WHO = {"name": "محمد", "email": "m@x.co", "status": "READY", "user_id": "11111111-2222-3333-4444-555555555555"}
ACC = [{"platform": "tiktok", "external_id": "7593807340588253185", "name": "tt", "currency": "IQD", "enabled": True}]
CAMP = [{"name": "حملة أ", "platform": "tiktok", "external_id": "1", "status": "ACTIVE", "created_at": "2026-12-03T10:00:00Z"},
        {"name": "حملة ب", "platform": "tiktok", "external_id": "2", "status": "PAUSED", "created_at": "2026-12-02T10:00:00Z"},
        {"name": "حملة ج", "platform": "tiktok", "external_id": "3", "status": "DISABLE", "created_at": "2026-12-01T10:00:00Z"}]


def dash(accts=ACC, camps=CAMP, chat=None, who=WHO):
    P.CTX.__dict__.clear(); P.CTX.who = who; P.CTX.csrf = TOK; P.CTX.path = "/"
    return P.dashboard_page(TOK, who, accts, camps, chat=chat, links={})


class T(unittest.TestCase):
    def test_01_structure(self):
        h = dash(chat={"pending": False, "messages": [], "unread": 3})
        for k in ("class=\"dv2\"", "class=\"dh\"", "class=\"dhero\"", "class=\"dqs\"", "class=\"dstats\"", "class=\"drec\"", "class=\"bnav\"", "/static/emp-hero.webp", "Mohammed AI"):
            self.assertIn(k, h, k)
        self.assertIn("حالة الحساب: جاهز", h); self.assertIn("متصل وجاهز للعمل", h); self.assertIn("شنو تريد نسوي اليوم؟", h)
        self.assertEqual(h.count("class=\"drec\""), 1)

    def test_02_bottom_nav_links_are_real(self):
        nav = re.search(r"<nav class=\"bnav\".*?</nav>", dash(), re.S).group(0)
        self.assertEqual(re.findall(r"href=\"([^\"]+)\"", nav), ["/", "/campaigns", "/launch", "/email-reports", "#menu"])
        self.assertEqual(len(re.findall(r"class=\"bi", nav)), 4)
        self.assertIn("bplus", nav)
        self.assertIn("aria-current=\"page\"", nav)

    def test_03_nav_active_follows_path(self):
        self.assertIn("href=\"/campaigns\" aria-current=\"page\"", D.bottom_nav("/campaigns"))
        self.assertIn("href=\"/campaigns\" aria-current=\"page\"", D.bottom_nav("/campaigns/x"))
        self.assertNotIn("aria-current", D.bottom_nav("/plans"))

    def test_04_quick_actions_with_assistant(self):
        h = dash(chat={"pending": False, "messages": []})
        q = re.search(r"<nav class=\"dqs\".*?</nav>", h, re.S).group(0)
        self.assertEqual(q.count("action=\"/assistant/send\""), 3)
        self.assertEqual(q.count("name=\"csrf\" value=\"%s\"" % TOK), 3)
        self.assertIn("href=\"/launch\"", q)
        for t in ("اقتراحات ذكية", "تقارير اليوم", "فحص حملاتي", "إنشاء حملة"): self.assertIn(t, q)

    def test_05_no_assistant_means_plain_links(self):
        h = dash(chat=None)
        q = re.search(r"<nav class=\"dqs\".*?</nav>", h, re.S).group(0)
        self.assertNotIn("/assistant/send", q); self.assertIn("href=\"/campaigns\"", q); self.assertIn("href=\"/email-reports\"", q)
        self.assertNotIn("شنو تريد نسوي اليوم؟", h); self.assertNotIn("متصل وجاهز للعمل", h)
        self.assertIn("href=\"/email-reports\"", re.search(r"<a class=\"dbell\".*?>", h).group(0))

    def test_06_agent_state_from_server_only(self):
        self.assertIsNone(D.agent_state(None))
        self.assertEqual(D.agent_state({"pending": True})[0], "work")
        self.assertEqual(D.agent_state({"messages": [{"role": "assistant", "payload": {"confirm": {"x": 1}}}]})[0], "wait")
        self.assertEqual(D.agent_state({"messages": []}), ("ok", "متصل وجاهز للعمل"))

    def test_07_stats_are_real_counts(self):
        s = re.search(r"<section class=\"dstats\".*?</section>", dash(), re.S).group(0)
        self.assertRegex(s, r"<b>1</b><small>حملات نشطة")
        self.assertRegex(s, r"<b>2</b><small>حملات غير نشطة")
        self.assertEqual(s.count("class=\"ds "), 2); self.assertRegex(s, r"href=\"/campaigns\">(?:<svg.*?</svg>)? حملاتي")

    def test_08_no_fabricated_performance(self):
        h = dash()
        for bad in ("$16,080", "4,128", "تكلفة النتيجة", "الإنفاق الإجمالي", "+36.1%"): self.assertNotIn(bad, h)

    def test_09_no_accounts_keeps_link_cta(self):
        h = dash(accts=[], camps=[], who={**WHO, "status": "TESTING"})
        self.assertIn("/link\">🔗 اربط حسابك الإعلاني الآن", h); self.assertNotIn("class=\"drec\"", h)
        self.assertIn("href=\"/link\"", re.search(r"<nav class=\"dqs\".*?</nav>", h, re.S).group(0))

    def test_10_recent_max3_and_viewall(self):
        r = D.recent(CAMP + CAMP, P.ACTIVE_STATES, P.LOGO)
        self.assertEqual(r.count("<li>"), 3); self.assertIn("href=\"/campaigns\"", r); self.assertEqual(D.recent([], P.ACTIVE_STATES, P.LOGO), "")

    def test_11_other_pages_keep_nav_not_dv2(self):
        P.CTX.__dict__.clear(); P.CTX.who = WHO; P.CTX.csrf = TOK; P.CTX.path = "/campaigns"
        h = P.campaigns_page(TOK, WHO, [])
        self.assertIn("class=\"bnav\"", h); self.assertNotIn("class=\"dv2\"", h)

    def test_12_public_and_delegate_pages_have_no_nav(self):
        P.CTX.__dict__.clear()
        self.assertNotIn("class=\"bnav\"", P.login_page(TOK))
        P.CTX.who = {"dg": True, "label": "x", "role": "r"}; P.CTX.csrf = TOK; P.CTX.path = "/d"
        self.assertNotIn("class=\"bnav\"", P.page("x", "<p>x</p>"))

    def test_13_css_scoped_and_palette(self):
        css = D.DASH_CSS
        for c in ("#111B45", "#7438C8", "#E83EAA", "#2585E8", "#16A879", "#E34B59"): self.assertIn(c, css)
        self.assertIn("env(safe-area-inset-bottom)", css); self.assertIn("@media (min-width:768px)", css); self.assertIn("@media (min-width:1100px)", css)
        for rule in re.findall(r"(?m)^([^@/\s{][^{]*)\{", css.split("/* ---- الشريط السفلي")[0]):      # قبل قسم الشريط: كل قاعدة مقيّدة بـ.dv2 أو بمكوّنات اللوحة الجديدة فقط
            for sel in rule.split(","):
                self.assertRegex(sel.strip(), r"^(\.dv2|\.dbrand|\.dlogo|\.dbell|\.bdot|\.dhero|\.dimg|\.dtx|\.dpill|\.dchat|\.dall|\.dperf|\.dq|a\.dq|\.ds|\.drec|\.drh|\.rl|\.rn|\.rs|:root)", sel)

    def test_14_hero_image_served(self):
        self.assertEqual(emp_img.EMP_HERO_WEBP[:4], b"RIFF"); self.assertEqual(emp_img.EMP_HERO_WEBP[8:12], b"WEBP"); self.assertLess(len(emp_img.EMP_HERO_WEBP), 40000)
        self.assertIn("/static/emp-hero.webp", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "service", "app.py"), encoding="utf-8").read())


if __name__ == "__main__": unittest.main()


class PerfCard(unittest.TestCase):
    """v127: صرف/نتائج حقيقية من سجل الحارس فقط؛ بلا بيانات = ما تظهر البطاقة (لا أصفار مخترعة)."""
    G = lambda s, sp, rs: {"guard": {"spend_usd": sp, "results": rs, "checked_at": "2026-12-19T14:00:00+00:00"}}

    def test_sums_and_cost(self):
        p = D.perf_summary([self.G(3.5, 7), self.G(1.5, 0), {"guard": None}, {"name": "x"}])
        self.assertEqual((p["spend"], p["results"], p["cost"], p["n"]), (5.0, 7, 0.71, 2))

    def test_none_without_guard_data(self):
        self.assertIsNone(D.perf_summary([])); self.assertIsNone(D.perf_summary([{"guard": None}, {"guard": {"spend_usd": None}}])); self.assertIsNone(D.perf_summary(None))

    def test_no_cost_when_zero_results(self):
        p = D.perf_summary([self.G(2, 0)]); self.assertIsNone(p["cost"]); self.assertIn("-", D.perf_card(p))

    def test_card_hidden_and_shown(self):
        self.assertEqual(D.perf_card(None), "")
        self.assertNotIn("dperf", D.stats(1, 2, True)); h = D.stats(1, 2, True, D.perf_summary([self.G(3.5, 7)]))
        self.assertIn("dperf", h); self.assertIn("$3.50", h); self.assertIn("$0.50", h); self.assertIn("حملاتي", h)


class FbCard(unittest.TestCase):
    """بطاقة أرقام فيسبوك باللوحة: صرف/رسائل/سعر الرسالة لليوم وآخر 7 أيام؛ حالات الانتظار والغياب صادقة."""
    OK = {"n": 2, "today": {"spend": 2.5, "msgs": 4, "cost": 0.62}, "d7": {"spend": 12.0, "msgs": 22, "cost": 0.55}}

    def test_shows_both_periods_with_numbers(self):
        h = D.fb_card(self.OK)
        for k in ("dfb", "فيسبوك", "اليوم", "آخر 7 أيام", "$2.50", "$12.00", "$0.62", "$0.55", ">4<", ">22<", "سعر الرسالة"): self.assertIn(k, h, k)

    def test_no_cost_when_zero_messages_and_missing_period(self):
        h = D.fb_card({"n": 1, "today": {"spend": 1.0, "msgs": 0, "cost": None}, "d7": None})
        self.assertIn("$1.00", h); self.assertIn(">-<", h); self.assertIn("غير متاح", h)

    def test_hidden_pending_unavailable(self):
        self.assertEqual(D.fb_card(None), ""); self.assertIn("جاري قراءة", D.fb_card({"pending": True})); self.assertIn("غير متاحة حالياً", D.fb_card({"unavailable": True}))
        self.assertNotIn("dfb", D.stats(1, 2, True)); self.assertIn("dfb", D.stats(1, 2, True, None, self.OK))

    def test_dashboard_page_passes_card(self):
        P.CTX.__dict__.clear(); P.CTX.who = WHO; P.CTX.csrf = TOK; P.CTX.path = "/"
        self.assertIn("aria-label=\"أرقام فيسبوك\"", P.dashboard_page(TOK, WHO, ACC, CAMP, links={}, fbs=self.OK)); P.CTX.__dict__.clear(); P.CTX.who = WHO; P.CTX.csrf = TOK; P.CTX.path = "/"
        self.assertNotIn("أرقام فيسبوك\"", P.dashboard_page(TOK, WHO, ACC, CAMP, links={}))


class LoginLayout(unittest.TestCase):
    """v128: «إنشاء حساب مجاني» داخل بطاقة الدخول (بعد النموذج وفاصل «أو»)، بلا بانر كبير فوق."""
    def test_signup_button_inside_card_after_form(self):
        h = P.login_page("tok")
        i_form, i_or, i_btn = h.index('action="/login"'), h.index('class="or"'), h.index('class="b alt" href="/signup"')
        self.assertTrue(i_form < i_or < i_btn)
        self.assertLess(h.index("<h1>تسجيل الدخول</h1>"), i_btn)
        self.assertNotIn("✨", h); self.assertNotIn("(أول 3 حملات + صفحة هبوط)", h)
        self.assertEqual(h.count('href="/signup"'), 1); self.assertIn('class="full"', h)
