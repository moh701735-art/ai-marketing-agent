# -*- coding: utf-8 -*-
"""v61: Design System والواجهة. نتأكد إن التحسين البصري ما كسر وظيفة (نفس الروابط/الأفعال/CSRF)، والألوان المعتمدة، والأيقونات، والأزرار."""
import os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import pages as P, ui

UID = "11111111-2222-3333-4444-555555555555"; TOK = "a" * 32
ACC = [{"platform": "tiktok", "external_id": "111", "name": "A", "currency": "USD", "enabled": True}, {"platform": "meta", "external_id": "act_1", "name": "F", "currency": "USD", "enabled": False}]


RC2 = {"name": "n", "plat": "p", "v": "weak", "verdict": "ضعيفة", "rows": [["صرف اليوم", "40,000 د.ع (≈$25.72)"]], "seq": 1}


class T(unittest.TestCase):
    def setUp(self): P.CTX.__dict__.clear()
    tearDown = setUp

    def test_01_palette_and_button_styles_are_in_every_page(self):
        h = P.page("t", "<p>x</p>")
        for c in ("#111B45", "#7438C8", "#E83EAA", "#2585E8", "#16A879", "#E34B59"): self.assertIn(c, h, c)
        for cls in ("button.yes", "button.no", "button.edit", "button.go", "button.neutral", "button:disabled", "button.loading"): self.assertIn(cls, h, cls)
        self.assertRegex(h, r"min-height:4[68]px"); self.assertNotIn("http://", ui.UI_CSS); self.assertNotIn("@import", ui.UI_CSS)         # بلا موارد خارجية (CSP)
        self.assertIn("#2585E8", ui.UI_CSS.split("button.yes")[1][:80]); self.assertIn("#E34B59", ui.UI_CSS.split("button.no")[1][:80]); self.assertIn("var(--violet)", ui.UI_CSS.split("button.edit")[1][:80])

    def test_02_icons_inline_svg_unknown_safe_and_all_nav_icons_exist(self):
        for n in ui.NAV_ICONS: self.assertTrue(ui.icon(n).startswith("<svg"), n)
        self.assertEqual(ui.icon("nope"), ""); self.assertIn("aria-hidden", ui.icon("bot")); self.assertNotIn("<script", ui.icon("bot"))

    def test_03_menu_same_names_and_destinations_with_icons_and_current_marker(self):
        P.CTX.who = {"name": "a", "email": "a@x.co", "status": "READY", "new_orders": 3}; P.CTX.csrf = TOK; P.CTX.path = "/campaigns"
        h = P.menu_html()
        for href, label in (("/", "اللوحة"), ("/campaigns", "حملاتي"), ("/launch", "ابدأ حملة"), ("/plans", "الباقات"), ("/pages", "صفحات الهبوط"), ("/orders", "الطلبات")):
            self.assertRegex(h, r'<a class="ni k-\w+" href="%s"[^>]*><span class="ni-i"><svg.*?</svg></span><span>%s</span>' % (re.escape(href), label), href)         # نفس الاسم والوجهة + أيقونة SVG
        mn = re.search(r'<nav class="mnav".*?</nav>', h, re.S).group(0); self.assertEqual(mn.count('aria-current="page"'), 1); self.assertRegex(h, r'href="/campaigns" aria-current="page"'); self.assertIn('class="nb"', h)
        P.CTX.path = "/pages/abc"; h2 = P.menu_html(); self.assertRegex(h2, r'href="/pages" aria-current="page"'); self.assertNotRegex(h2, r'href="/" aria-current')
        P.CTX.path = "/"; self.assertRegex(P.menu_html(), r'href="/" aria-current="page"')

    def test_04_review_card_structure_confirm_goes_to_launch_confirm_and_cancel_only_sends_text(self):
        pay = {"card": [["الحساب", "boostpro13"], ["الهدف", "محادثات واتساب"], ["الميزانية الإجمالية", "$25"], ["المدة", "3 أيام"], ["الدول", "العراق"], ["المنصة", "تيك توك"], ["مفتاح خطير", "<x>"], ["التفاصيل", "<b>ok</b>"]],
               "confirm": {"action_id": UID, "token": TOK}}
        h = P.chat_bubble({"role": "assistant", "msg_id": 5, "body": "جهّزت الحملة", "payload": pay}, "C" * 40)
        self.assertIn('class="rv"', h); self.assertIn("مراجعة الحملة", h); self.assertIn("بانتظار تأكيدك", h); self.assertIn('aria-label="TikTok"', h)                  # شعار المنصة
        self.assertIn("boostpro13", h); self.assertNotIn("مفتاح خطير", h); self.assertNotIn("<b>ok</b>", h); self.assertIn("&lt;b&gt;ok&lt;/b&gt;", h)
        forms = re.findall(r'<form method="post" action="([^"]+)"[^>]*>(.*?)</form>', h)
        conf = [f for f in forms if f[0] == "/launch/confirm"]; say = [f for f in forms if f[0] == "/assistant/send"]
        self.assertEqual(len(conf), 1); self.assertIn('name="action_id" value="%s"' % UID, conf[0][1]); self.assertIn('name="token" value="%s"' % TOK, conf[0][1]); self.assertIn('class="go"', conf[0][1]); self.assertIn("تأكيد وارفع", conf[0][1])
        self.assertEqual(len(say), 1); self.assertIn('name="text" value="إلغاء"', say[0][1]); self.assertIn('class="no"', say[0][1]); self.assertNotIn("/launch/confirm", say[0][1])  # الرفض ما يمس مسار التنفيذ
        self.assertEqual(h.count('data-id="5"'), 1); self.assertTrue(h.startswith('<div class="bub a rvb"'))                                                                       # جذر واحد (chat.js)
        bad = P.chat_bubble({"role": "assistant", "msg_id": 6, "body": "x", "payload": {"card": pay["card"], "confirm": {"action_id": "../x", "token": "t"}}}, "c")
        self.assertNotIn("/launch/confirm", bad); self.assertNotIn("تأكيد وارفع", bad)                                                                                                # تأكيد بمعرّف غير صالح ما ينعرض
        plain = P.chat_bubble({"role": "assistant", "msg_id": 7, "body": "مرحبا", "payload": {}}, "c"); self.assertNotIn("rv", plain); self.assertIn("مرحبا", plain)

    def test_05_report_card_action_buttons_send_existing_chat_commands(self):
        rc = {"name": "حملة", "plat": "تيك توك", "v": "weak", "verdict": "ضعيفة", "rows": [["a", "b"]], "hint": "h", "seq": 3}
        h = P.chat_bubble({"role": "assistant", "msg_id": 8, "body": "b", "payload": {"rcard": rc}}, "c")
        self.assertTrue(h.startswith('<div class="bub a rcb"') and h.endswith("</div></div>") and h.count('class="acts"') == 1)                                                           # الأزرار داخل الجذر الواحد (chat.js يدرج firstChild فقط)
        self.assertIn("\u2066≈$25.72\u2069", P.chat_bubble({"role": "assistant", "msg_id": 3, "body": "x", "payload": {"rcard": RC2}}, "c"))                                              # عزل اتجاه المبالغ
        texts = re.findall(r'name="text" value="([^"]+)"', h); self.assertEqual(texts, ["تبديل 3", "طفّي 3", "خليها 3"]); self.assertIn('class="yes"', h); self.assertIn('class="no"', h); self.assertIn('class="neutral"', h)
        self.assertEqual(re.findall(r'name="text" value="([^"]+)"', P.chat_bubble({"role": "assistant", "msg_id": 9, "body": "b", "payload": {"rcard": dict(rc, v="strong", seq=2)}}, "c")), ["كرر 2"])
        for bad in (dict(seq=0), dict(seq="x"), dict(seq=1000), dict(v="ok")):
            self.assertNotIn("name=\"text\"", P.chat_bubble({"role": "assistant", "msg_id": 9, "body": "b", "payload": {"rcard": dict(rc, **bad)}}, "c"))
        from actions import review as R                                                                                                                                              # النصوص تُفهم فعلاً كأوامر
        props = [{"seq": 3, "kind": "relaunch", "variants": 2}]
        self.assertEqual(R.parse_reply("تبديل 3", props)["act"], "change"); self.assertEqual(R.parse_reply("طفّي 3", props)["act"], "pause"); self.assertEqual(R.parse_reply("خليها 3", props)["act"], "decline")
        from actions import assistant as A
        r = A.handle("إلغاء", [{"id": "111", "name": "A", "currency": "USD"}], {}, {"form": {"objective": "whatsapp"}}); self.assertEqual(r["state"], {}); self.assertNotIn("launch", r)      # زر «إلغاء» = تفريغ الحالة فقط، ما ينشئ شي

    def test_06_widget_header_status_fab_and_send_button(self):
        w = lambda chat: P.assistant_widget("c", chat)
        h = w({"pending": False, "messages": []}); self.assertIn('class="fab"', h); self.assertIn('class="hd"', h); self.assertIn('id="ai-st"', h); self.assertIn("جاهز", h); self.assertIn("botg", h);
        self.assertIn("st-work", w({"pending": True, "messages": []})); self.assertIn("يحلل ويجهّز", w({"pending": True, "messages": []}))
        wait = w({"pending": False, "messages": [{"role": "assistant", "msg_id": 1, "body": "x", "payload": {"confirm": {"action_id": UID, "token": TOK}}}]}); self.assertIn("st-wait", wait); self.assertIn("ينتظر موافقتك", wait)
        done = w({"pending": False, "messages": [{"role": "assistant", "msg_id": 1, "body": "x", "payload": {"confirm": {"action_id": UID, "token": TOK}}}, {"role": "user", "msg_id": 2, "body": "y"}]}); self.assertNotIn("st-wait", done)
        self.assertIn('action="/assistant/send"', h); self.assertIn('name="csrf"', h); self.assertIn("/static/chat.js", h); self.assertEqual(w(None), "")

    def test_06b_pro_widget_v119(self):
        """v119: واجهة «موظف الترويج الذكي» فقط عند chat.pro؛ الواجهة القديمة ما تتغيّر؛ 6 أزرار مهام تُرسل لنفس مسار الإرسال (CSRF + نص مهروب)."""
        w = lambda chat: P.assistant_widget("c<x>", chat)
        old = w({"pending": False, "messages": []})
        for frag in ("fab pro", "chat pro", "qk", "emp", "موظف الترويج"): self.assertNotIn(frag, old, frag)
        pro = w({"pending": False, "messages": [], "pro": True})
        for frag in ('class="fab pro"', 'class="c chat pro"', "موظف الترويج الذكي", "متصل وجاهز للعمل", 'data-idle=', 'class="qk"', 'class="emp"', 'class="hero"', '/static/emp-full.webp', 'id="ai-st"', "/static/chat.js"): self.assertIn(frag, pro, frag)
        self.assertEqual(pro.count('class="say"'), 6); self.assertEqual(pro.count('action="/assistant/send"'), 7)
        for lab in ("افحص حملاتي", "ارفع حملة جديدة", "تقارير اليوم", "افحص حساباتي الإعلانية", "حل مشاكل الحملات", "شنو تقترح عليّ اليوم؟"): self.assertIn(lab, pro, lab)
        self.assertNotIn("c<x>", pro); self.assertIn("c&lt;x&gt;", pro)
        self.assertIn("st-work", w({"pending": True, "messages": [], "pro": True})); self.assertNotIn("متصل وجاهز للعمل</span>", w({"pending": True, "messages": [], "pro": True}))      # الحالة الخاملة فقط «متصل وجاهز»
        self.assertNotIn("<script>", pro.replace('<script src="/static/chat.js" defer></script>', ""))
        from service import app as A
        self.assertFalse(A.agent_pro_on("", {"email": "a@x.co"})); self.assertFalse(A.agent_pro_on("0", {"email": "a@x.co"})); self.assertTrue(A.agent_pro_on("*", None))
        self.assertTrue(A.agent_pro_on("a@x.co, B@y.co", {"email": "b@Y.co"})); self.assertFalse(A.agent_pro_on("a@x.co", {"email": "c@x.co"})); self.assertFalse(A.agent_pro_on("a@x.co", None))

    def test_07_dashboard_tiles_show_only_confirmed_connection_state(self):
        h = P.dashboard_page("c", {"name": "a", "email": "a@x.co", "status": "READY"}, ACC, [], links={})
        self.assertIn('<span class="tc">متصل</span>', h); self.assertIn('<span class="tc w2">1 غير مفعّل</span>', h)                                   # تيك توك مفعّل، ميتا معطّل
        self.assertNotIn("يحتاج إعادة ربط", h)                                                                                                      # ما نعرض حالة غير مؤكدة
        self.assertEqual(P.dashboard_page("c", {"name": "a", "email": "a@x.co", "status": "READY"}, [], [], links={}).count('class="tc'), 0)

    def test_07b_unlinked_dashboard_shows_link_block_with_sized_logos_for_every_status(self):
        for st in ("TESTING", "READY"):
            h = P.dashboard_page("c", {"name": "a", "email": "a@x.co", "status": st}, [], [], links={"meta_share": "/link/facebook-share", "snapchat": "/link/snapchat"})
            self.assertIn('class="two plats"', h)                                                                                                 # الشعارات بحجم محدد (كانت تطلع ضخمة)
        self.assertRegex(ui.UI_CSS, r"\.plats svg\{width:38px")

    def test_08_preview_page_buttons_keep_actions(self):
        plan = {"card": [["الحساب", "x"], ["الهدف", "y"]], "kind": "tiktok_launch"}; h = P.preview_page("C" * 40, {"external_id": "111"}, plan, UID, TOK)
        self.assertIn('action="/launch/confirm"', h); self.assertIn('class="go"', h); self.assertIn("تأكيد وارفع", h); self.assertRegex(h, r'<a class="b neutral" href="/account/tiktok/111">إلغاء وتعديل</a>')

    def test_09_sched_card_states_and_escape(self):
        for st, cls, lab in (("scheduled", "s-sched", "مجدولة"), ("running", "s-run", "قيد التنفيذ"), ("done", "s-done", "مكتملة"), ("canceled", "s-cancel", "ملغاة"), ("failed", "s-fail", "فشلت")):
            h = ui.sched_card("حملة <b>", "تيك توك", "٢٢:٠٠", "٠٧:٠٠", st, "3 ساعات"); self.assertIn(cls, h); self.assertIn(lab, h); self.assertIn("&lt;b&gt;", h); self.assertNotIn("<b>", h.replace("<b>حملة", ""))
        self.assertNotIn("الإيقاف", ui.sched_card("n", "p", "t", "", "done")); self.assertIn("s-cancel", ui.sched_card("n", "p", "t", "", "weird"))


class TMsgLabel(unittest.TestCase):
    def test_campaign_card_labels_whatsapp_messages_and_keeps_results_for_others(self):
        from service import pages
        st = {"status": "done", "result": {"updated": "2026-12-04T10:00:00Z", "currency": "IQD", "total": 2, "on": 2, "off": 0, "other": 0, "metrics": True, "truncated": False, "gone": [], "items": [
            {"id": "1000001", "name": "حسن", "code": "on", "label": "شغّالة", "spend": 28811.0, "results": 166.0, "results_kind": "messages", "cpr": 173.56},
            {"id": "1000002", "name": "زيارات", "code": "on", "label": "شغّالة", "spend": 900.0, "results": 0.0, "results_kind": "results", "cpr": None}]}}
        h = pages.campaigns_card(st, "IQD", "7593807340588253185")
        self.assertIn("رسائل واتساب 166", h); self.assertIn("سعر الرسالة 174", h); self.assertIn("النتائج 0", h)


if __name__ == "__main__": unittest.main()
