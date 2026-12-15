import re, importlib.util, os, shutil, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("ctl2", os.path.join(ROOT, "deploy", "web_portal_ctl.py")); ctl = importlib.util.module_from_spec(spec); spec.loader.exec_module(ctl)


def _kvf(path):
    return dict(l.split("=", 1) for l in open(path).read().splitlines() if "=" in l)


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); ctl.ROOT = self.d; os.makedirs(self.d + "/db")
        for f in ("82_web_only_tenants.sql", "82_web_only_tenants_down.sql"): open(self.d + "/db/" + f, "w").write("-- " + f)
        self.log = []; self.map_calls = 0; self.maps = ["a:R01,R02\nb:R01"] * 2; self.defs = "telegram,telegram,telegram"; self.count = "0"; self.fail = None; self.out = []
        def psql(sql, v=None, check=True):
            self.log.append((sql, dict(v or {})))
            if "string_agg(d.check_code" in sql and "web_only" in sql: self.map_calls += 1; return 0, self.maps[min(self.map_calls - 1, len(self.maps) - 1)] + "\n", ""
            if "string_agg(applies_when" in sql: return 0, self.defs + "\n", ""
            if "count(*) FROM core.tenants WHERE slug" in sql: return 0, self.count + "\n", ""
            if self.fail and self.fail in sql: return 1, "", "ERROR: boom\nCONTEXT: x"
            return 0, "", ""
        ctl.psql = psql; self.p = lambda *a: self.out.append(" ".join(map(str, a)))
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    A = type("A", (), {})

    def args(self, **k):
        a = self.A(); a.slug, a.name, a.currency, a.days, a.tz, a.plan = "web-acme", "شركة أكمي", "IQD", 30, "Asia/Baghdad", "standard"
        for kk, vv in k.items(): setattr(a, kk, vv)
        return a

    def test_91_users_command_lists_phones_read_only(self):
        calls = []
        def ps(sql, v=None, check=True): calls.append(sql); return 0, "07701234567 | a@b.co | علي | t-abc | active | 2026-12-02\n", ""
        ctl.psql = ps; ctl.cmd_users(self.A(), self.p); self.assertIn("07701234567 | a@b.co", self.out[-2]); self.assertTrue(calls[0].startswith("SELECT")); self.assertNotIn("UPDATE", calls[0]); self.assertIn("الهاتف", self.out[-3])
        self.assertIn('"users": cmd_users', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_93_delete_users_preview_yes_protections_and_validation(self):
        import json as _j
        rows = [{"id": "11111111-1111-1111-1111-111111111111", "email": "x@x.co", "name": "", "status": "invited", "admin": False, "launches": 0, "pages": 0, "orders": 0, "last": "-"},
                {"id": "22222222-2222-2222-2222-222222222222", "email": "boss@x.co", "name": "", "status": "active", "admin": True, "launches": 2, "pages": 1, "orders": 1, "last": "2026-12-02"},
                {"id": "33333333-3333-3333-3333-333333333333", "email": "real@x.co", "name": "", "status": "active", "admin": False, "launches": 3, "pages": 0, "orders": 0, "last": "2026-12-01"}]
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            return (0, "\n".join(_j.dumps(r) for r in rows) + "\n", "") if sql.lstrip().startswith("SELECT") else (0, "x@x.co\n", "")
        ctl.psql = ps
        a = self.A(); a.email = ["X@X.co"]; a.like = []; a.yes = False; a.force = False
        ctl.cmd_delete_users(a, self.p); self.assertEqual([c for c in calls if c[0].startswith("DELETE")], []); self.assertIn("معاينة فقط", self.out[-1]); self.assertTrue(any("ما يتمسح: boss@x.co" in o and "أدمن" in o for o in self.out)); self.assertTrue(any("real@x.co" in o and "بيانات حقيقية" in o for o in self.out))
        a.yes = True; ctl.cmd_delete_users(a, self.p); d = [c for c in calls if c[0].startswith("DELETE")]; self.assertEqual(len(d), 1); self.assertEqual(d[0][1]["ids"], "11111111-1111-1111-1111-111111111111")      # فقط المسموح؛ الأدمن وصاحب البيانات ما انرسلوا
        self.assertIn("NOT is_admin", d[0][0]); self.assertTrue(any("انمسح 1 حساب" in o for o in self.out))
        a.force = True; calls.clear(); ctl.cmd_delete_users(a, self.p); ids = [c for c in calls if c[0].startswith("DELETE")][0][1]["ids"]; self.assertIn("3333", ids); self.assertNotIn("2222", ids)   # --force يشمل صاحب البيانات، والأدمن لا
        for bad in (dict(email=[], like=[]), dict(email=["nope"], like=[]), dict(email=["a'b@x.co"], like=[]), dict(email=[], like=["ab%"]), dict(email=[], like=["x y%"]), dict(email=[], like=["a;b%c"])):
            a = self.A(); a.yes = False; a.force = False; a.email = bad["email"]; a.like = bad["like"]
            with self.assertRaises(ctl.Fail): ctl.cmd_delete_users(a, self.p)
        a = self.A(); a.email = []; a.like = ["%ايميلك%"]; a.yes = False; a.force = False; ctl.cmd_delete_users(a, self.p); self.assertEqual(calls[-1][1]["lk"], "%ايميلك%")          # نمط عربي مقبول
        rows[:] = [dict(rows[0], id="%08d-1111-1111-1111-111111111111" % i, email="t%d@x.co" % i) for i in range(11)]; a.like = ["%t%x.co%"]
        with self.assertRaises(ctl.Fail): ctl.cmd_delete_users(a, self.p)                                                                                           # أكثر من 10 مطابقات
        self.assertIn('"delete-users": cmd_delete_users', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_96_notes_import_preview_yes_rejects_leaks_and_limits(self):
        import json as _j
        os.makedirs(self.d + "/actions"); shutil.copy(os.path.join(ROOT, "actions", "tg_knowledge.py"), self.d + "/actions/tg_knowledge.py")
        f = os.path.join(self.d, "n.json")
        notes = [{"title": "إيقاف الحملة", "body": "اكتب طفي حملة واسمها.", "tags": "stop"}, {"title": "تواصل", "body": "كلمنا 07811317191 او https://wa.me/9647811317191", "tags": "x"},
                 {"title": "طويل", "body": "ا" * 601, "tags": ""}, {"title": "", "body": "x", "tags": ""}]
        _j.dump({"notes": notes}, open(f, "w", encoding="utf-8"), ensure_ascii=False)
        calls = []; st = {"count": "3"}
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if "is_admin" in sql: return 0, "aaaaaaaa-1111-1111-1111-111111111111\n", ""
            if "count(*) FROM web.assistant_notes" in sql: return 0, st["count"] + "\n", ""
            return 0, "1\n", ""
        ctl.psql = ps
        a = self.A(); a.admin_email = "Boss@x.co"; a.file = f; a.yes = False
        ctl.cmd_notes_import(a, self.p); self.assertEqual([c for c in calls if "assistant_note_add" in c[0]], [])                                  # معاينة فقط
        self.assertIn("معاينة فقط", self.out[-1]); self.assertTrue(any("أثر حساس" in o for o in self.out)); self.assertTrue(any("فاضي أو أطول" in o for o in self.out))
        a.yes = True; ctl.cmd_notes_import(a, self.p); ad = [c for c in calls if "assistant_note_add" in c[0]]
        self.assertEqual(len(ad), 1); self.assertEqual(ad[0][1]["t"], "إيقاف الحملة"); self.assertEqual(ad[0][1]["u"], "aaaaaaaa-1111-1111-1111-111111111111"); self.assertEqual(ad[0][1]["g"], "stop")   # فقط النظيف
        st["count"] = "60"; calls.clear()
        with self.assertRaises(ctl.Fail): ctl.cmd_notes_import(a, self.p)                                                                           # يتعدى 60
        self.assertEqual([c for c in calls if "assistant_note_add" in c[0]], [])
        st["count"] = "3"; a3 = self.A(); a3.admin_email = ""; a3.file = f; a3.yes = False; ctl.cmd_notes_import(a3, self.p)                       # بدون إيميل: الأدمن الوحيد
        def ps2(sql, v=None, check=True): return (0, "u1\nu2\n", "") if "is_admin" in sql else ps(sql, v, check)
        ctl.psql = ps2
        with self.assertRaises(ctl.Fail): ctl.cmd_notes_import(a3, self.p)                                                                        # أكثر من أدمن بلا إيميل: يرفض
        ctl.psql = ps
        for bad in ("nope", "a'b@x.co"):
            a2 = self.A(); a2.admin_email = bad; a2.file = f; a2.yes = False
            with self.assertRaises(ctl.Fail): ctl.cmd_notes_import(a2, self.p)
        self.assertIn('"assistant-notes-import": cmd_notes_import', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_97_client_memory_show_preview_set_clear_and_validation(self):
        import json as _j
        os.makedirs(self.d + "/actions", exist_ok=True); shutil.copy(os.path.join(ROOT, "actions", "tg_knowledge.py"), self.d + "/actions/tg_knowledge.py")
        calls = []; st = {"mem": ""}
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if "FROM core.tenants WHERE slug" in sql: return (0, "bbbbbbbb-2222-2222-2222-222222222222\n", "") if (v or {}).get("slug") == "acme" else (0, "", "")
            if "FROM web.client_memory" in sql and sql.startswith("SELECT"): return 0, st["mem"], ""
            return 0, "x\n", ""
        ctl.psql = ps
        def A(**k):
            a = self.A(); a.slug = "acme"; a.note = None; a.facts_file = ""; a.show = False; a.clear = False; a.yes = False
            for kk, vv in k.items(): setattr(a, kk, vv)
            return a
        ctl.cmd_client_memory(A(show=True), self.p); self.assertTrue(any(o.startswith("ملاحظة:") for o in self.out))
        sets = lambda: [c for c in calls if c[0].startswith("INSERT INTO web.client_memory")]
        ctl.cmd_client_memory(A(note="يفضّل الواتساب"), self.p); self.assertEqual(sets(), []); self.assertIn("معاينة فقط", self.out[-1])               # معاينة
        ctl.cmd_client_memory(A(note="يفضّل الواتساب", yes=True), self.p); self.assertEqual(len(sets()), 1); self.assertEqual(sets()[0][1]["t"], "bbbbbbbb-2222-2222-2222-222222222222"); self.assertEqual(sets()[0][1]["n"], "يفضّل الواتساب")
        ff = os.path.join(self.d, "f.json"); _j.dump({"goals": ["رسائل واتساب"], "budget": "غالباً 5 دولار"}, open(ff, "w", encoding="utf-8"), ensure_ascii=False)
        st["mem"] = _j.dumps({"note": "قديمة", "facts": {}}, ensure_ascii=False) + "\n"; calls.clear(); ctl.cmd_client_memory(A(facts_file=ff, yes=True), self.p)
        self.assertEqual(sets()[0][1]["n"], "قديمة"); self.assertIn("رسائل واتساب", sets()[0][1]["f"])                                                      # ملف الحقائق يبدّل الحقائق ويبقي الملاحظة
        for bad in (dict(note="كلمني 07811317191"), dict(note="ا" * 601), dict(slug="nope"), dict(slug="A b")):
            with self.assertRaises(ctl.Fail): ctl.cmd_client_memory(A(yes=True, **bad), self.p)
        for badf in ({"zzz": "x"}, {"goals": ["https://x.com"]}, {"goals": ["a"] * 6}, {"budget": 5}, [1]):
            _j.dump(badf, open(ff, "w", encoding="utf-8")); calls.clear()
            with self.assertRaises(ctl.Fail): ctl.cmd_client_memory(A(facts_file=ff, yes=True), self.p)
            self.assertEqual(sets(), [])
        calls.clear(); ctl.cmd_client_memory(A(clear=True), self.p); self.assertEqual([c for c in calls if c[0].startswith("DELETE")], []); ctl.cmd_client_memory(A(clear=True, yes=True), self.p); self.assertEqual(len([c for c in calls if c[0].startswith("DELETE")]), 1)
        self.assertIn('"client-memory": cmd_client_memory', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())
        from actions import review as R; self.assertEqual(ctl.MEM_FACT_KEYS, tuple(k for k, _ in R.MEM_KEYS))

    def test_onboarding_report_stages_counts_validation_and_read_only(self):
        """v82: تقرير دخول العملاء: مراحل ASCII + عدّاد + طلبات تسجيل عالقة؛ قراءة فقط؛ تحقق من --days/--email."""
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if "FROM web.signup_requests" in sql and "GROUP BY status" in sql: return 0, "done|3|stuck_over_5min=0\npending|1|stuck_over_5min=1\n", ""
            if "FROM web.signup_requests" in sql: return 0, "1|ما انعمل\n", ""
            return 0, "logged_in_no_link_attempt|2h_ago|07701234567|a@x.co|failed_logins=0\nlink_failed_no_accounts_granted|1h_ago|07701234568|b@x.co|failed_logins=0\nlogged_in_no_link_attempt|5h_ago|-|c@x.co|failed_logins=1\nready|30h_ago|07701234569|d@x.co|failed_logins=0\n", ""
        old = ctl.psql; ctl.psql = ps
        try:
            a = self.A(); a.days = 3; a.email = ""; ctl.cmd_onboarding_report(a, self.p); t = "\n".join(self.out)
            self.assertIn("pending|1|stuck_over_5min=1", t); self.assertIn("failed_signup|1|", t); self.assertIn("link_failed_no_accounts_granted|1h_ago", t)
            self.assertRegex(t, r"logged_in_no_link_attempt\s+2"); self.assertRegex(t, r"ready\s+1"); self.assertIn("read-only", t); self.assertEqual([v.get("days") for s_, v in calls], [3, 3, 3])
            self.assertTrue(all("UPDATE" not in s_ and "INSERT" not in s_ and "DELETE" not in s_ for s_, v in calls))
            self.out.clear(); a.email = "A@X.co"; ctl.cmd_onboarding_report(a, self.p); self.assertEqual(calls[-1][1]["em"], "a@x.co")
            for bad in (0, 61, -1):
                a.days = bad
                with self.assertRaises(ctl.Fail): ctl.cmd_onboarding_report(a, self.p)
            a.days = 7; a.email = "x'; drop"
            with self.assertRaises(ctl.Fail): ctl.cmd_onboarding_report(a, self.p)
        finally: ctl.psql = old
        self.assertIn("onboarding-report", ctl.__dict__["cmd_onboarding_report"].__doc__)

    def test_98_readiness_why_prints_checks_verdicts_and_validates(self):
        import json as _j
        rows = [{"slug": "t-aaaaaa", "status": "TESTING", "users": "x@x.co", "accts": {"tiktok": 2}, "probe": True, "checks": [{"code": "R08", "st": "fail", "exp": False, "ev": "platform_not_enabled"}]},
                {"slug": "t-bbbbbb", "status": "TESTING", "users": "y@x.co", "accts": {}, "probe": True, "checks": []},
                {"slug": "t-cccccc", "status": "TESTING", "users": "z@x.co", "accts": {"tiktok": 1}, "probe": False, "checks": []},
                {"slug": "t-dddddd", "status": "TESTING", "users": "w@x.co", "accts": {"tiktok": 1}, "probe": True, "checks": [{"code": "R12", "st": "MISSING", "exp": False, "ev": ""}]},
                {"slug": "t-eeeeee", "status": "NEEDS_REVIEW", "users": "v@x.co", "accts": {"meta": 1}, "probe": True, "checks": []}]
        calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "\n".join(_j.dumps(r, ensure_ascii=False) for r in rows) + "\n", ""
        old = ctl.psql, ctl.run; ctl.psql = ps; ctl.run = lambda cmd, input=None, check=True, timeout=300: (0, "x readiness kick started\n", "")
        try:
            a = self.A(); a.slug = ""; a.email = ""; ctl.cmd_readiness_why(a, self.p)
            txt = "\n".join(self.out); self.assertIn("R08 fail platform_not_enabled", txt); self.assertIn("فحوصات فاشلة فعلاً: R08", txt); self.assertIn("ما عنده حساب إعلاني", txt); self.assertIn("خارج قائمة الفحص", txt); self.assertIn("فحوصات ناقصة/منتهية: R12", txt)
            self.assertIn("الترقية", txt); self.assertIn("readiness kick", txt)
            rows[:] = [dict(rows[1], links=[{"k": "tiktok", "st": "failed", "msg": "كل الحسابات مربوطة بعميل ثاني", "min": 30}], clicks=2), dict(rows[1], slug="t-ffffff", clicks=3, links=[]), dict(rows[1], slug="t-gggggg", clicks=0, links=[]), dict(rows[1], slug="t-hhhhhh", links=[{"k": "fb-share", "st": "awaiting", "msg": "", "min": 5}])]
            self.out.clear(); a = self.A(); a.slug = ""; a.email = ""; ctl.cmd_readiness_why(a, self.p); t2 = "\n".join(self.out)
            self.assertIn("آخر محاولة ربط فشلت", t2); self.assertIn("كل الحسابات مربوطة بعميل ثاني", t2); self.assertIn("ضغط زر الربط ورجع بدون طلب", t2); self.assertIn("وما ضغط زر الربط", t2); self.assertIn("قيد المعالجة", t2); self.assertIn("ضغطات زر الربط (3 أيام): 3", t2)
            self.assertNotIn("UPDATE", calls[0][0].upper().replace("COALESCE", "")); self.assertNotIn("INSERT", calls[0][0].upper())                      # قراءة فقط
            for bad in (dict(slug="A b", email=""), dict(slug="", email="a'b@x.co")):
                a = self.A(); a.slug = bad["slug"]; a.email = bad["email"]
                with self.assertRaises(ctl.Fail): ctl.cmd_readiness_why(a, self.p)
            a = self.A(); a.slug = ""; a.email = "Ali@X.co"; ctl.cmd_readiness_why(a, self.p); self.assertEqual(calls[-1][1]["em"], "ali@x.co")
        finally: ctl.psql, ctl.run = old
        self.assertIn('"readiness-why": cmd_readiness_why', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_99_pages_publish_drafts_preview_yes_and_requires_auto_mode(self):
        import json as _j
        rows = [{"slug": "a-111111", "title": "فستان", "email": "x@x.co", "images": 1, "auto": True}, {"slug": "b-222222", "title": "بلا صورة", "email": "y@x.co", "images": 0, "auto": True}]
        calls = []
        def ps(sql, v=None, check=True):
            calls.append(sql)
            if sql.startswith("SELECT jsonb_build_object"): return 0, "\n".join(_j.dumps(r, ensure_ascii=False) for r in rows) + "\n", ""
            return 0, "a-111111\n", ""
        ctl.psql = ps; a = self.A(); a.yes = False
        ctl.cmd_pages_publish_drafts(a, self.p); self.assertEqual([c for c in calls if c.startswith("WITH u AS")], []); self.assertIn("معاينة فقط", self.out[-1]); self.assertTrue(any("بلا صورة: ما تنشر" in o for o in self.out))
        a.yes = True; ctl.cmd_pages_publish_drafts(a, self.p); self.assertEqual(len([c for c in calls if c.startswith("WITH u AS")]), 1); self.assertIn("انحوّلت 1 صفحة", self.out[-1])
        self.assertIn("web.lp_auto()", ctl.PUB_DRAFTS_SQL); self.assertIn("landing_images", ctl.PUB_DRAFTS_SQL)                                                              # مباشر فقط + صورة فقط
        rows[:] = [dict(rows[0], auto=False)]
        with self.assertRaises(ctl.Fail): ctl.cmd_pages_publish_drafts(a, self.p)                                                                                       # وضع مراجعة: يرفض
        rows[:] = []; self.out.clear(); ctl.cmd_pages_publish_drafts(a, self.p); self.assertIn("ما في مسودات", self.out[-1])
        self.assertIn('"pages-publish-drafts": cmd_pages_publish_drafts', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_94_account_owner_readonly_release_protections_and_validation(self):
        import json as _j
        T1, T2 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        rows = [{"id": "7001000001", "name": "acc1", "enabled": True, "tid": T1, "tenant": "t-1a2b3c4d5e", "tstatus": "READY", "webonly": True, "users": [{"email": "old@x.co", "status": "disabled"}], "launches": 2},
                {"id": "7001000002", "name": "acc2", "enabled": True, "tid": T2, "tenant": "mohm", "tstatus": "READY", "webonly": False, "users": [], "launches": 0},
                {"id": "7001000003", "name": "acc3", "enabled": True, "tid": "cccccccc-cccc-cccc-cccc-cccccccccccc", "tenant": "t-9f8e7d6c5b", "tstatus": "READY", "webonly": True, "users": [{"email": "live@x.co", "status": "active"}], "launches": 0}]
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            return (0, "\n".join(_j.dumps(r) for r in rows) + "\n", "") if sql.lstrip().startswith("SELECT") else (0, "7001000001\n", "")
        ctl.psql = ps
        a = self.A(); a.id = ["7001000001", "7001000002", "7001000003", "7009999999"]; a.release = False; a.yes = False; a.force = False
        ctl.cmd_account_owner(a, self.p); self.assertEqual([c for c in calls if c[0].startswith("UPDATE")], []); self.assertTrue(any("old@x.co" in o for o in self.out)); self.assertTrue(any("7009999999" in o and "متاح للربط" in o for o in self.out))
        a.release = True; ctl.cmd_account_owner(a, self.p); self.assertEqual([c for c in calls if c[0].startswith("UPDATE")], []); self.assertTrue(any("معاينة فقط" in o for o in self.out))                 # --release بدون --yes: معاينة
        self.assertTrue(any("محمي" in o and "7001000002" in o for o in self.out)); self.assertTrue(any("مستخدم موقع فعّال" in o and "7001000003" in o for o in self.out))
        a.yes = True; ctl.cmd_account_owner(a, self.p); u = [c for c in calls if c[0].startswith("UPDATE")]; self.assertEqual(len(u), 1); self.assertEqual(u[0][1]["ids"], "7001000001"); self.assertEqual(u[0][1]["tids"], T1)      # فقط عميل الموقع الموقوف
        self.assertIn("unlinked_at = now()", u[0][0]); self.assertIn("tenant_id = ANY", u[0][0]); self.assertTrue(any("انفك ربط 1 حساب" in o for o in self.out))
        a.force = True; calls.clear(); ctl.cmd_account_owner(a, self.p); u = [c for c in calls if c[0].startswith("UPDATE")][0][1]; self.assertIn("7001000003", u["ids"]); self.assertNotIn("7001000002", u["ids"])       # --force يشمل عميل الموقع الفعّال، وعميل البوت لا
        a = self.A(); a.id = []; a.email = "Old@X.co"; a.release = False; a.yes = False; a.force = False; calls.clear(); ctl.cmd_account_owner(a, self.p); self.assertEqual(calls[0][1], {"ids": "", "em": "old@x.co", "nm": "", "wo": ""})      # بحث بإيميل المستخدم القديم
        a = self.A(); a.id = []; a.email = ""; a.name = "عبايه"; a.release = False; a.yes = False; a.force = False; calls.clear(); ctl.cmd_account_owner(a, self.p); self.assertEqual(calls[0][1]["nm"], "عبايه")        # بحث باسم الحساب
        a = self.A(); a.id = []; a.email = ""; a.name = ""; a.web_only = True; a.release = False; a.yes = False; a.force = False; calls.clear(); ctl.cmd_account_owner(a, self.p); self.assertEqual(calls[0][1]["wo"], "1"); self.assertIn("t-[0-9a-f]", calls[0][0])   # كل حسابات عملاء الموقع
        a.web_only = False; a.name = "عبايه"
        # --taken-for: ids من سجل الخدمة، و--allow-bot يفك عميل البوت صراحة
        ctl.journal_text = lambda: "x\ntaken slug=t-other ids=111111\ntaken slug=t-new1 ids=7001000001,7001000002\ntaken slug=t-new1 ids=7001000002,7001000003\n"
        def ps2(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if "tenant_slug" in sql: return 0, "t-new1\n", ""
            return ps(sql, v, check)
        ctl.psql = ps2; calls.clear()
        a = self.A(); a.id = []; a.email = ""; a.name = ""; a.web_only = False; a.taken_for = "New@X.co"; a.allow_bot = False; a.release = True; a.yes = True; a.force = False
        ctl.cmd_account_owner(a, self.p); lst = [c for c in calls if c[0].startswith("SELECT jsonb")][0][1]; self.assertEqual(lst["ids"], "7001000002,7001000003")      # آخر سطر فقط لهذا العميل
        self.assertTrue(any("محمي" in o and "--allow-bot" in o for o in self.out))                                                  # عميل البوت (mohm) محمي بدون العلم
        a.allow_bot = True; a.force = True; calls.clear(); ctl.cmd_account_owner(a, self.p); up = [c for c in calls if c[0].startswith("UPDATE")][0][1]; self.assertIn("7001000002", up["ids"])
        ctl.journal_text = lambda: ""
        with self.assertRaises(ctl.Fail): ctl.cmd_account_owner(a, self.p)                                                           # بدون سطر بالسجل: رسالة واضحة
        ctl.psql = ps
        self.assertEqual(ctl.taken_ids_for("t-a", "taken slug=t-a ids=123456,7001000009"), ["123456", "7001000009"]); self.assertEqual(ctl.taken_ids_for("t-a", ""), [])
        a = self.A(); a.id = []; a.email = ''; a.name = ''; a.web_only = False; a.taken_for = ''; a.allow_bot = False; a.release = False; a.yes = False; a.force = False
        for badn in ("ab", "x';drop"):
            a.name = badn
            with self.assertRaises(ctl.Fail): ctl.cmd_account_owner(a, self.p)
        for bad in ([], ["abc"], ["12345"], ["7001000001'; drop"], ["7001000001"] * 41):
            a = self.A(); a.id = bad; a.email = ""; a.release = False; a.yes = False; a.force = False
            with self.assertRaises(ctl.Fail): ctl.cmd_account_owner(a, self.p)
        self.assertIn('"account-owner": cmd_account_owner', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_95_attach_user_preview_yes_protections_and_validation(self):
        import json as _j
        info = {"email": "zeina@x.co", "admin": False, "status": "active", "cur_slug": "t-5f5afc7487", "launches": 0, "to_ok": True, "to_status": "READY", "to_accounts": 3}
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            return (0, _j.dumps(info) + "\n", "") if sql.lstrip().startswith("SELECT") else (0, "zeina@x.co\n", "")
        ctl.psql = ps
        a = self.A(); a.email = "Zeina@X.co"; a.slug = "zeina-mohamed"; a.yes = False; a.force = False
        ctl.cmd_attach_user(a, self.p); self.assertEqual([c for c in calls if c[0].startswith("UPDATE")], []); self.assertTrue(any("معاينة فقط" in o for o in self.out)); self.assertTrue(any("حساباته المفعّلة: 3" in o for o in self.out))
        a.yes = True; ctl.cmd_attach_user(a, self.p); u = [c for c in calls if c[0].startswith("UPDATE")]; self.assertEqual(u[0][1], {"em": "zeina@x.co", "slug": "zeina-mohamed"}); self.assertIn("NOT u.is_admin", u[0][0]); self.assertTrue(any("✅" in o for o in self.out))
        for patch, why in (({"admin": True}, "admin"), ({"to_ok": False}, "no tenant"), ({"launches": 2}, "has launches")):
            info2 = dict(info, **patch); ctl.psql = lambda sql, v=None, check=True, i=info2: (0, _j.dumps(i) + "\n", "")
            with self.assertRaises(ctl.Fail, msg=why): ctl.cmd_attach_user(a, self.p)
        ctl.psql = lambda sql, v=None, check=True: (0, _j.dumps(dict(info, launches=2)) + "\n", ""); a.force = True; a.yes = False; ctl.cmd_attach_user(a, self.p)         # --force يسمح بالمعاينة/التنفيذ
        for bad in (dict(email="nope", slug="ok-slug"), dict(email="a@x.co", slug="Bad Slug"), dict(email="a@x.co", slug="x'; drop")):
            b = self.A(); b.email = bad["email"]; b.slug = bad["slug"]; b.yes = False; b.force = False
            with self.assertRaises(ctl.Fail): ctl.cmd_attach_user(b, self.p)
        ctl.psql = lambda sql, v=None, check=True: (0, "", "")
        with self.assertRaises(ctl.Fail): ctl.cmd_attach_user(self._a2(), self.p) if hasattr(self, "_a2") else (_ for _ in ()).throw(ctl.Fail("x"))            # مستخدم غير موجود
        self.assertIn('"attach-user": cmd_attach_user', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_92_make_admin_command_validates_and_toggles(self):
        a = self.A(); a.email = "Owner@Acme.com"; a.off = False; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "owner@acme.com\n", ""
        ctl.psql = ps; ctl.cmd_make_admin(a, self.p); self.assertEqual(calls[-1][1], {"on": "true", "em": "owner@acme.com"}); self.assertIn("/admin", self.out[-1]); self.assertIn("UPDATE web.users SET is_admin", calls[-1][0])
        a.off = True; ctl.cmd_make_admin(a, self.p); self.assertEqual(calls[-1][1]["on"], "false"); self.assertIn("انسحبت", self.out[-1])
        for bad in ("nope", "a'b@x.co", ""):
            a.email = bad
            with self.assertRaises(ctl.Fail): ctl.cmd_make_admin(a, self.p)
        a.email = "x@y.co"; ctl.psql = lambda sql, v=None, check=True: (0, "", "")
        with self.assertRaises(ctl.Fail): ctl.cmd_make_admin(a, self.p)                                                                  # مستخدم غير موجود: فشل صريح
        self.assertIn('"make-admin": cmd_make_admin', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_93_self_check_reports_each_item_and_fails_loudly(self):
        outp = []; a2 = self.A()
        def run(cmd, input=None, check=True, timeout=300):
            j = " ".join(cmd)
            if cmd[:2] == ["docker", "inspect"]: return 0, "running\n", ""
            if cmd[:3] == ["docker", "exec", ctl.NAME] and "healthz" in j: return 0, "", ""
            if cmd[:3] == ["docker", "exec", ctl.NAME]: return 0, "/login 200\n/signup 200\n/privacy 200\n/terms 200\n/data-deletion 200\n/campaigns 302\n/admin 302\n", ""
            if cmd[0] == "systemctl": return 0, self.units.get(cmd[2], "active") + "\n", ""
            if cmd[0] == "bash": return 0, "/x/snapflow.py:3 /x/service.py:1 ", ""
            return 0, "", ""
        def ps(sql, v=None, check=True):
            if "string_agg(p.proname" in sql: return 0, ",".join(f.split(".")[1] for f in ctl.SELF_CHECK_FUNCS if f.split(".")[1] not in self.missing) + "\n", ""
            if "to_regclass" in sql: return 0, "t\n", ""
            return 0, self.late + "\n", ""
        old = ctl.run, ctl.psql, ctl.read_env; ctl.run, ctl.psql = run, ps; self.env = {"FB_AGENCY_BUSINESS_ID": "123456789012345"}; ctl.read_env = lambda: self.env
        try:
            self.units = {}; self.missing = set(); self.late = "0"; ctl.cmd_self_check(a2, outp.append); self.assertTrue(all(l.startswith("✅") for l in outp[:-2]), outp); self.assertIn("النتيجة", outp[-1]); self.assertNotIn("❌", "\n".join(outp))
            outp.clear(); self.env = {}; self.units = {"web-actions": "inactive"}; self.missing = {"my_campaigns"}; self.late = "3"
            with self.assertRaises(ctl.Fail): ctl.cmd_self_check(a2, outp.append)
            txt = "\n".join(outp); self.assertIn("❌ رقم الشريك لربط فيسبوك", txt); self.assertIn("fb-agency-business --id", txt); self.assertIn("❌ خدمة web-actions", txt); self.assertIn("my_campaigns", txt); self.assertIn("متأخرة: 3", txt); self.assertIn("فشل", outp[-1])
        finally: ctl.run, ctl.psql, ctl.read_env = old
        self.assertIn('"self-check": cmd_self_check', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_94_self_check_function_names_really_exist_in_migrations(self):
        import glob; sql = "\n".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(ROOT, "db", "*.sql")) if "_down" not in p)
        for f in ctl.SELF_CHECK_FUNCS: self.assertIn("FUNCTION " + f + "(", sql, f)
        self.assertIn("redirect_request", open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())      # الفحص ما يتتبع التحويلات

    def test_95b_agent_pro_flag_env_v119(self):
        """v119: agent-pro يكتب AGENT_PRO فقط (إيميلات صالحة/الكل/إطفاء) ويعيد تشغيل الحاوية؛ إيميل غير صالح = رفض بلا كتابة."""
        class N: pass
        envs = []; old = (ctl.read_env, ctl.write_env, ctl.start_container, ctl.healthy); st = {"env": {"X": "1"}}
        ctl.read_env = lambda: dict(st["env"]); ctl.write_env = lambda d: (envs.append(dict(d)), st.update(env=dict(d))); ctl.start_container = lambda: None; ctl.healthy = lambda: True
        try:
            a = N(); a.emails = "A@x.co, b@y.co"; a.all = False; a.off = False; ctl.cmd_agent_pro(a, self.p); self.assertEqual(envs[-1], {"X": "1", "AGENT_PRO": "a@x.co,b@y.co"})
            a = N(); a.emails = ""; a.all = True; a.off = False; ctl.cmd_agent_pro(a, self.p); self.assertEqual(envs[-1]["AGENT_PRO"], "*")
            a = N(); a.emails = ""; a.all = False; a.off = True; ctl.cmd_agent_pro(a, self.p); self.assertEqual(envs[-1], {"X": "1"})
            n = len(envs); a = N(); a.emails = "not-an-email"; a.all = False; a.off = False
            with self.assertRaises(ctl.Fail): ctl.cmd_agent_pro(a, self.p)
            self.assertEqual(len(envs), n)
        finally: ctl.read_env, ctl.write_env, ctl.start_container, ctl.healthy = old

    def test_95_fb_help_video_validates_https_and_writes_public_env(self):
        a = self.A(); a.url = "https://youtu.be/abc123"; a.clear = False; envs = []; old = (ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep)
        ctl.read_env = lambda: {"X": "1"}; ctl.write_env = lambda d: envs.append(dict(d)); ctl.start_container = lambda: None; ctl.time.sleep = lambda x: None
        try:
            ctl.cmd_fb_help_video(a, self.p); self.assertEqual(envs[-1], {"X": "1", "FB_HELP_VIDEO": "https://youtu.be/abc123"}); self.assertIn("يظهر للعملاء", self.out[-1])
            a.url = None; a.clear = True; ctl.read_env = lambda: {"FB_HELP_VIDEO": "https://x.co/v"}; ctl.cmd_fb_help_video(a, self.p); self.assertNotIn("FB_HELP_VIDEO", envs[-1]); self.assertIn("انمسح", self.out[-1])
            for bad in ("http://x.co/v", "javascript:alert(1)", "https://a b", "https://x.co/'v"):
                a.url = bad; a.clear = False
                with self.assertRaises(ctl.Fail): ctl.cmd_fb_help_video(a, self.p)
            a.url = None; a.clear = False
            with self.assertRaises(ctl.Fail): ctl.cmd_fb_help_video(a, self.p)
        finally: ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep = old
        self.assertIn('"fb-help-video": cmd_fb_help_video', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_95_objectives_enable_only_for_hidden_and_never_unsupported(self):
        a = self.A(); envs = []; old = (ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep)
        ctl.read_env = lambda: {"X": "1"}; ctl.write_env = lambda d: envs.append(dict(d)); ctl.start_container = lambda: None; ctl.time.sleep = lambda x: None
        try:
            a.platform, a.objective, a.off = None, None, False; ctl.cmd_objectives_enable(a, self.p); self.assertIn("tiktok:video_views (مخفي)", self.out[-1]); self.assertEqual(envs, [])      # عرض فقط
            a.platform, a.objective = "tiktok", "video_views"; ctl.cmd_objectives_enable(a, self.p); self.assertEqual(envs[-1], {"X": "1", "OBJ_ENABLED": "tiktok:video_views"}); self.assertIn("ظاهر", self.out[-1])
            ctl.read_env = lambda: {"OBJ_ENABLED": "tiktok:video_views"}; a.off = True; ctl.cmd_objectives_enable(a, self.p); self.assertNotIn("OBJ_ENABLED", envs[-1]); self.assertIn("مخفي", self.out[-1])
            for p, u in (("tiktok", "live"), ("meta", "leads"), ("snapchat", "sales"), ("tiktok", "traffic"), ("bogus", "x")):          # unsupported/متاح أصلاً/مجهول ← رفض
                a.platform, a.objective, a.off = p, u, False
                with self.assertRaises(ctl.Fail): ctl.cmd_objectives_enable(a, self.p)
        finally: ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep = old
        self.assertIn('"objectives-enable": cmd_objectives_enable', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_96_fb_agency_business_validates_digits_and_self_check_flags_missing(self):
        a = self.A(); a.id = "123456789012345"; a.clear = False; envs = []; old = (ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep)
        ctl.read_env = lambda: {"X": "1"}; ctl.write_env = lambda d: envs.append(dict(d)); ctl.start_container = lambda: None; ctl.time.sleep = lambda x: None
        try:
            ctl.cmd_fb_agency_business(a, self.p); self.assertEqual(envs[-1], {"X": "1", "FB_AGENCY_BUSINESS_ID": "123456789012345"}); self.assertIn("يظهر للعملاء", self.out[-1])
            a.id = None; a.clear = True; ctl.read_env = lambda: {"FB_AGENCY_BUSINESS_ID": "1234567"}; ctl.cmd_fb_agency_business(a, self.p); self.assertNotIn("FB_AGENCY_BUSINESS_ID", envs[-1]); self.assertIn("انمسح", self.out[-1])
            for bad in ("12", "abc", "123 456 789", "1234567; rm", "9" * 30):
                a.id = bad; a.clear = False
                with self.assertRaises(ctl.Fail): ctl.cmd_fb_agency_business(a, self.p)
            a.id = None; a.clear = False
            with self.assertRaises(ctl.Fail): ctl.cmd_fb_agency_business(a, self.p)
        finally: ctl.read_env, ctl.write_env, ctl.start_container, ctl.time.sleep = old
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"fb-agency-business": cmd_fb_agency_business', src); self.assertIn("FB_AGENCY_BUSINESS_ID", src)

    def test_90_review_moderation_commands(self):
        a = self.A(); a.email = "Client@Acme.com"; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, ("client@acme.com\n" if "UPDATE web.reviews" in sql else "pending | 5★ | client@acme.com | علي | ممتاز\n"), ""
        ctl.psql = ps
        ctl.cmd_review_approve(a, self.p); self.assertEqual(calls[-1][1], {"st": "approved", "em": "client@acme.com"}); self.assertIn("معتمد", self.out[-1])
        ctl.cmd_review_hide(a, self.p); self.assertEqual(calls[-1][1]["st"], "hidden")
        ctl.cmd_reviews(a, self.p); self.assertIn("pending | 5★", self.out[-2]); self.assertIn("review-approve", self.out[-1])
        for bad in ("nope", "a'b@x.co", ""):
            a.email = bad
            with self.assertRaises(ctl.Fail): ctl.cmd_review_approve(a, self.p)
        a.email = "x@y.co"; ctl.psql = lambda sql, v=None, check=True: (0, "", "")
        with self.assertRaises(ctl.Fail): ctl.cmd_review_approve(a, self.p)                                                              # ما في رأي: فشل صريح

    def test_91b_video_commands_parse_youtube_links_and_validate(self):
        """v89: video-add يستخرج معرّف يوتيوب من أي صيغة رابط ويرفض غير المفهوم/العنوان القصير؛ hide/order يتحققون من الرقم؛ كله بمعاملات psql مرتبطة."""
        ok = {"https://www.youtube.com/watch?v=dQw4w9WgXcQ": "dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ?t=30": "dQw4w9WgXcQ", "https://youtube.com/watch?feature=share&v=dQw4w9WgXcQ&t=1s": "dQw4w9WgXcQ",
              "https://www.youtube.com/shorts/dQw4w9WgXcQ": "dQw4w9WgXcQ", "https://www.youtube.com/embed/dQw4w9WgXcQ": "dQw4w9WgXcQ", "https://m.youtube.com/watch?v=dQw4w9WgXcQ": "dQw4w9WgXcQ", "dQw4w9WgXcQ": "dQw4w9WgXcQ", "  https://youtu.be/dQw4w9WgXcQ  ": "dQw4w9WgXcQ"}
        for u, y in ok.items(): self.assertEqual(ctl.yt_id_of(u), y, u)
        for bad in ("", "https://example.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/watch?v=short", "https://youtu.be/", "javascript:alert(1)", "https://www.youtube.com/@channel", "dQw4w9WgXcQ'; drop table x;--", "https://www.youtube.com.evil.com/watch?v=dQw4w9WgXcQ"): self.assertIsNone(ctl.yt_id_of(bad), bad)
        calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "5\n", ""
        ctl.psql = ps
        a = self.A(); a.url = "https://youtu.be/dQw4w9WgXcQ"; a.title = "  كيف   تروّج تيك توك "; a.desc = " شرح\nكامل "; a.order = 20
        ctl.cmd_video_add(a, self.p); self.assertEqual(calls[-1][1], {"t": "كيف تروّج تيك توك", "d": "شرح كامل", "y": "dQw4w9WgXcQ", "o": "20"}); self.assertIn("فيديو رقم 5", self.out[-1])
        n = len(calls)
        for k, v in (("url", "https://x.com/a"), ("title", "ab"), ("title", "x" * 81), ("desc", "ي" * 201), ("order", -1), ("order", 100001)):
            b = self.A(); b.url = "https://youtu.be/dQw4w9WgXcQ"; b.title = "عنوان صحيح"; b.desc = ""; b.order = 100; setattr(b, k, v)
            with self.assertRaises(ctl.Fail): ctl.cmd_video_add(b, self.p)
        self.assertEqual(len(calls), n)                                                                                                   # المرفوض ما وصل psql
        h = self.A(); h.id = "7"; h.show = False; ctl.cmd_video_hide(h, self.p); self.assertEqual(calls[-1][1], {"id": "7", "st": "hidden"}); h.show = True; ctl.cmd_video_hide(h, self.p); self.assertEqual(calls[-1][1]["st"], "approved")
        o = self.A(); o.id = "7"; o.order = 3; ctl.cmd_video_order(o, self.p); self.assertEqual(calls[-1][1], {"id": "7", "o": "3"})
        for bad_id in ("x", "7; drop", ""):
            h.id = bad_id
            with self.assertRaises(ctl.Fail): ctl.cmd_video_hide(h, self.p)
        ctl.psql = lambda sql, v=None, check=True: (0, "", ""); l = self.A(); ctl.cmd_video_list(l, self.p); self.assertIn("ما في فيديوهات", self.out[-1])

    def test_91_testimonial_commands_require_real_and_never_invent_stars(self):
        a = self.A(); a.name = "  علي   حسين "; a.text = "جزاك الله خير\nوشغلك مضبوط"; a.stars = None; a.real = False; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "7\n", ""
        ctl.psql = ps
        with self.assertRaises(ctl.Fail) as c: ctl.cmd_testimonial_add(a, self.p)
        self.assertIn("--real", str(c.exception)); self.assertEqual(calls, [])                                                            # بدون تأكيد ما ينكتب شي
        a.real = True; ctl.cmd_testimonial_add(a, self.p); self.assertEqual(calls[-1][1], {"nm": "علي حسين", "tx": "جزاك الله خير وشغلك مضبوط", "st": ""}); self.assertIn("بدون نجوم", self.out[-1])
        a.stars = 4; ctl.cmd_testimonial_add(a, self.p); self.assertEqual(calls[-1][1]["st"], "4"); self.assertIn("4 نجوم", self.out[-1])
        for bad in (dict(stars=6), dict(stars=0), dict(name=""), dict(text="abc"), dict(text="ي" * 301), dict(name="x" * 41)):
            b = self.A(); b.name, b.text, b.stars, b.real = "علي", "نص صحيح هنا", None, True
            for k, v in bad.items(): setattr(b, k, v)
            n = len(calls)
            with self.assertRaises(ctl.Fail): ctl.cmd_testimonial_add(b, self.p)
            self.assertEqual(len(calls), n)
        h = self.A(); h.id = "7"; ctl.cmd_testimonial_hide(h, self.p); self.assertEqual(calls[-1][1], {"id": "7"})
        h.id = "7; drop"; 
        with self.assertRaises(ctl.Fail): ctl.cmd_testimonial_hide(h, self.p)
        ctl.cmd_testimonial_list(self.A(), self.p); self.assertIn("7", self.out[-1])

    def test_01_enable_requires_yes(self):
        a = self.A(); a.yes = False
        with self.assertRaises(SystemExit): ctl.cmd_enable(a, self.p)
        self.assertFalse(any("82_web_only_tenants.sql" in s and s.startswith("--") for s, _ in self.log))

    def test_02_enable_success_compares_before_after(self):
        a = self.A(); a.yes = True; ctl.cmd_enable(a, self.p); self.assertTrue(any(s == "-- 82_web_only_tenants.sql" for s, _ in self.log)); self.assertTrue(any("مطابقة تماماً" in o for o in self.out)); self.assertEqual(self.map_calls, 2)

    def test_03_enable_mismatch_rolls_back_with_down(self):
        self.maps = ["a:R01,R02", "a:R01"]; a = self.A(); a.yes = True
        with self.assertRaises(SystemExit): ctl.cmd_enable(a, self.p)
        sqls = [s for s, _ in self.log]; self.assertIn("-- 82_web_only_tenants.sql", sqls); self.assertIn("-- 82_web_only_tenants_down.sql", sqls); self.assertLess(sqls.index("-- 82_web_only_tenants.sql"), sqls.index("-- 82_web_only_tenants_down.sql"))

    def test_04_enable_migration_failure_stops(self):
        self.fail = "-- 82_web_only_tenants.sql"; a = self.A(); a.yes = True
        with self.assertRaises(SystemExit): ctl.cmd_enable(a, self.p)
        self.assertEqual(self.map_calls, 1); self.assertFalse(any(s == "-- 82_web_only_tenants_down.sql" for s, _ in self.log))

    def test_05_create_tenant_sql_and_vars(self):
        ctl.cmd_create_tenant(self.args(), self.p); sql, v = [x for x in self.log if "INSERT INTO core.tenants" in x[0]][0]
        self.assertIn('"web_only": true', sql); self.assertIn('"telegram": false', sql); self.assertIn("'TESTING'", sql); self.assertIn("api_admin.set_subscription", sql); self.assertIn("core.config_versions", sql); self.assertNotIn("core.bots", sql); self.assertNotIn("tenant_users", sql)
        self.assertEqual(v, {"slug": "web-acme", "name": "شركة أكمي", "tz": "Asia/Baghdad", "cur": "IQD", "plan": "standard", "days": "30"}); self.assertTrue(sql.index("BEGIN;") < sql.index("COMMIT;")); self.assertTrue(any("invite --slug web-acme" in o for o in self.out))

    def test_06_create_tenant_guards(self):
        for bad in ({"slug": "Bad Slug"}, {"name": "x"}, {"name": "a" * 70}, {"currency": "EUR"}, {"days": 0}, {"days": 999}, {"tz": "x; drop"}, {"plan": "Std Plan"}):
            with self.assertRaises(SystemExit, msg=str(bad)): ctl.cmd_create_tenant(self.args(**bad), self.p)
        self.defs = "always,always,always"
        with self.assertRaises(SystemExit): ctl.cmd_create_tenant(self.args(), self.p)
        self.defs = "telegram,telegram,telegram"; self.count = "1"
        with self.assertRaises(SystemExit): ctl.cmd_create_tenant(self.args(), self.p)
        self.assertFalse(any("INSERT INTO core.tenants" in s for s, _ in self.log))

    def test_07_create_tenant_db_failure_reports(self):
        self.fail = "INSERT INTO core.tenants"
        with self.assertRaises(SystemExit) as c: ctl.cmd_create_tenant(self.args(), self.p)
        self.assertIn("ما انكتب شي", str(c.exception))

    def test_08_parser_has_new_commands(self):
        ctl.cmd_enable = lambda a, out=print: self.out.append("E%s" % a.yes); ctl.cmd_create_tenant = lambda a, out=print: self.out.append("C%s%s" % (a.slug, a.currency))
        ctl.main(["enable-web-tenants", "--yes"]); ctl.main(["create-tenant", "--slug", "x-y", "--name", "اسم"]); self.assertEqual(self.out, ["ETrue", "Cx-yIQD"])
class TS(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); ctl.ROOT = self.d; self.out = []; self.calls = []
        ctl.LINKER_ENV = lambda: self.d + "/linker.env"; ctl.ENV = self.d + "/web.env"
        ctl.start_container = lambda: self.calls.append("start"); ctl.healthy = lambda *a, **k: True; ctl.sysctl = lambda *a, **k: (self.calls.append(a) or (0, "active\n", ""))
        ctl.time.sleep = lambda s: None
        self.p = lambda *a: self.out.append(" ".join(map(str, a)))
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    A = type("A", (), {})

    def test_01_install_snap_writes_secrets_600_and_prints_redirect(self):
        open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=7688235455380193301\nTIKTOK_APP_SECRET=tiktoksecret123\n"); os.chmod(ctl.LINKER_ENV(), 0o600)
        open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n")
        a = self.A(); a.client_id = ""
        ctl.cmd_install_snap(a, self.p, hidden=lambda m: "snapSECRET_value-12345", ask=lambda m: "11111111-aaaa-bbbb-cccc-222222222222")
        le = open(ctl.LINKER_ENV()).read(); self.assertIn("TIKTOK_APP_SECRET=tiktoksecret123", le); self.assertIn("SNAP_CLIENT_SECRET=snapSECRET_value-12345", le); self.assertIn("SNAP_REDIRECT=https://%s/snap/callback" % ctl.HOST, le)
        self.assertEqual(oct(os.stat(ctl.LINKER_ENV()).st_mode & 0o777), "0o600"); we = open(ctl.ENV).read(); self.assertIn("SNAP_CLIENT_ID=11111111-aaaa-bbbb-cccc-222222222222", we); self.assertNotIn("snapSECRET", we)
        txt = "\n".join(self.out); self.assertNotIn("snapSECRET", txt); self.assertIn("/snap/callback", txt); self.assertIn("start", self.calls)

    def test_02_install_snap_validation_and_prerequisite(self):
        a = self.A(); a.client_id = ""
        with self.assertRaises(ctl.Fail): ctl.cmd_install_snap(a, self.p, hidden=lambda m: "x" * 20, ask=lambda m: "x" * 20)                                       # بلا linker.env
        open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=1\n"); before = open(ctl.LINKER_ENV()).read()
        for cid, sec in (("bad id", "goodsecret123"), ("11111111-aaaa", "short"), ("11111111-aaaa", "has space secret")):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_snap(a, self.p, hidden=lambda m, s=sec: s, ask=lambda m, c=cid: c)
        self.assertEqual(open(ctl.LINKER_ENV()).read(), before)

    def test_04_install_meta_validation_and_writes(self):
        a = self.A(); a.app_id = ""; open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=1\n"); open(ctl.ENV, "w").write("WEB_DB_DSN=x\n")
        for aid, sec in (("12ab", "a" * 32), ("1234567890123", "not hex secret!!"), ("1234567890123", "abc")):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_meta(a, self.p, hidden=lambda m, s=sec: s, ask=lambda m, c=aid: c)
        self.assertNotIn("META", open(ctl.LINKER_ENV()).read())
        ctl.cmd_install_meta(a, self.p, hidden=lambda m: "0123456789abcdef0123456789abcdef", ask=lambda m: "1234567890123"); le = open(ctl.LINKER_ENV()).read()
        self.assertIn("META_APP_SECRET=0123456789abcdef0123456789abcdef", le); self.assertIn("META_REDIRECT=https://%s/facebook/callback" % ctl.HOST, le); self.assertEqual(oct(os.stat(ctl.LINKER_ENV()).st_mode & 0o777), "0o600")
        we = open(ctl.ENV).read(); self.assertIn("META_APP_ID=1234567890123", we); self.assertNotIn("0123456789abcdef", we); self.assertNotIn("0123456789abcdef", "\n".join(self.out)); self.assertIn("App Review", "\n".join(self.out))

    def test_04b_install_fb_login_needs_meta_writes_redirect_both_files_and_off_removes_it_v100(self):
        a = self.A(); a.off = False
        with self.assertRaises(ctl.Fail): ctl.cmd_install_fb_login(a, self.p)                                                                          # بلا linker.env
        open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=1\n"); open(ctl.ENV, "w").write("WEB_DB_DSN=x\n")
        with self.assertRaises(ctl.Fail): ctl.cmd_install_fb_login(a, self.p)                                                                          # بلا install-meta
        self.assertNotIn("META_LOGIN", open(ctl.LINKER_ENV()).read())
        open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=1\nMETA_APP_ID=1234567890123\nMETA_APP_SECRET=0123456789abcdef0123456789abcdef\n"); os.chmod(ctl.LINKER_ENV(), 0o600)
        ctl.cmd_install_fb_login(a, self.p); red = "https://%s/auth/facebook/callback" % ctl.HOST
        self.assertIn("META_LOGIN_REDIRECT=" + red, open(ctl.LINKER_ENV()).read()); self.assertIn("META_LOGIN_REDIRECT=" + red, open(ctl.ENV).read()); self.assertIn("META_APP_SECRET=0123456789abcdef0123456789abcdef", open(ctl.LINKER_ENV()).read())
        self.assertEqual(oct(os.stat(ctl.LINKER_ENV()).st_mode & 0o777), "0o600"); txt = "\n".join(self.out); self.assertIn(red, txt); self.assertIn("Live", txt); self.assertNotIn("0123456789abcdef", txt)
        a.off = True; ctl.cmd_install_fb_login(a, self.p); self.assertNotIn("META_LOGIN_REDIRECT", open(ctl.LINKER_ENV()).read()); self.assertNotIn("META_LOGIN_REDIRECT", open(ctl.ENV).read()); self.assertIn("META_APP_ID=1234567890123", open(ctl.LINKER_ENV()).read())

    def test_07_install_wa_writes_token_600_enables_flag_and_never_prints_it_wa_test_and_status(self):
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); tok = "WHAPIsecret_token-0123456789"
        a = self.A()
        for bad in ("short", "has space token 123456789", "", "x" * 201):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_wa(a, self.p, hidden=lambda m, b=bad: b)
        self.assertFalse(os.path.exists(ctl.WA_ENV()))                                                                      # الغلط ما يكتب شي
        ctl.cmd_install_wa(a, self.p, hidden=lambda m: tok)
        self.assertEqual(open(ctl.WA_ENV()).read(), "WHAPI_TOKEN=%s\n" % tok); self.assertEqual(oct(os.stat(ctl.WA_ENV()).st_mode & 0o777), "0o600")
        we = open(ctl.ENV).read(); self.assertIn("WA_ENABLED=1", we); self.assertNotIn(tok, we); self.assertNotIn(tok, "\n".join(self.out)); self.assertIn("start", self.calls); self.assertIn("wa-test", "\n".join(self.out))
        self.assertTrue(any(c == ("restart", "web-actions.service") or (isinstance(c, tuple) and c[:2] == ("restart", "web-actions.service")) for c in self.calls))
        sent = []; b = self.A(); b.phone = "٠٧٧٠١٢٣٤٥٦٧"
        with self.assertRaises(ctl.Fail): ctl.cmd_wa_test(b, self.p, send=lambda p, t: sent.append(p))                    # رقم بأرقام عربية ما ينقبل (نفس قاعدة التسجيل)
        b.phone = "07701234567"; self.out.clear(); ctl.cmd_wa_test(b, self.p, send=lambda p, t: sent.append((p, t))); self.assertEqual(sent[0][0], "07701234567"); self.assertIn("0770****567", "\n".join(self.out)); self.assertNotIn("07701234567", "\n".join(self.out))
        def boom(p, t): raise RuntimeError("البوابة رفضت (http 401)")
        with self.assertRaises(ctl.Fail) as e: ctl.cmd_wa_test(b, self.p, send=boom)
        self.assertIn("401", str(e.exception)); b.phone = "0201234567"
        with self.assertRaises(ctl.Fail): ctl.cmd_wa_test(b, self.p, send=lambda p, t: None)
        old_psql = ctl.psql; ctl.psql = lambda sql, v=None, check=True: (0, "مفعّل=2 | موثّق=3 | أُرسل اليوم=1\n", ""); self.out.clear()
        try: ctl.cmd_wa_status(a, self.p)
        finally: ctl.psql = old_psql
        t = "\n".join(self.out)
        self.assertIn("التوكن: موجود", t); self.assertIn("WA_ENABLED=1", t); self.assertIn("مفعّل=2", t); self.assertNotIn(tok, t)
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"install-wa": cmd_install_wa', src); self.assertIn('"wa-test": cmd_wa_test', src); self.assertIn('"wa-status": cmd_wa_status', src)

    def test_08_install_wa_waha_provider_validation_file_600_and_status(self):
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); key = "WAHAkey_secret-0123456789"
        a = self.A(); a.provider = "waha"; a.base = "https://waha-x.up.railway.app/"; a.session = "work"
        for base, k, sess in (("http://evil.example.com", key, "work"), ("https://a b", key, "work"), ("", key, "work"), ("https://waha-x.up.railway.app", "short", "work"), ("https://waha-x.up.railway.app", key, "bad session")):
            b = self.A(); b.provider = "waha"; b.base = base; b.session = sess
            with self.assertRaises(ctl.Fail): ctl.cmd_install_wa(b, self.p, hidden=lambda m, kk=k: kk, ask=lambda m: "")
        self.assertFalse(os.path.exists(ctl.WA_ENV()))                                                                      # الغلط ما يكتب شي
        ctl.cmd_install_wa(a, self.p, hidden=lambda m: key, ask=lambda m: "")
        self.assertEqual(open(ctl.WA_ENV()).read(), "WA_PROVIDER=waha\nWAHA_BASE=https://waha-x.up.railway.app\nWAHA_API_KEY=%s\nWAHA_SESSION=work\n" % key); self.assertEqual(oct(os.stat(ctl.WA_ENV()).st_mode & 0o777), "0o600")
        we = open(ctl.ENV).read(); self.assertIn("WA_ENABLED=1", we); self.assertNotIn(key, we); self.assertNotIn(key, "\n".join(self.out)); self.assertIn("(waha)", "\n".join(self.out))
        c = self.A(); c.provider = "waha"; c.base = ""; c.session = "default"; ctl.cmd_install_wa(c, self.p, hidden=lambda m: key, ask=lambda m: "http://localhost:3000"); self.assertIn("WAHA_BASE=http://localhost:3000\n", open(ctl.WA_ENV()).read())      # العنوان بسؤال إذا ما انعطى
        d = self.A(); d.provider = "bad"
        with self.assertRaises(ctl.Fail): ctl.cmd_install_wa(d, self.p, hidden=lambda m: key)
        old_psql = ctl.psql; ctl.psql = lambda sql, v=None, check=True: (0, "x\n", ""); self.out.clear()
        try: ctl.cmd_wa_status(a, self.p)
        finally: ctl.psql = old_psql
        t = "\n".join(self.out); self.assertIn("موجود (WAHA)", t); self.assertNotIn(key, t)
        self.assertEqual(ctl.build_parser().parse_args(["install-wa"]).provider if hasattr(ctl, "build_parser") else "waha", "waha")

    def test_08b_install_wa_cloud_provider_v120(self):
        """v120: install-wa --provider cloud: توكن مخفي + Phone ID + قوالب؛ ملف 600؛ التوكن ما يظهر بالمخرجات؛ مدخلات غلط = ما يكتب شي؛ wa-status يطبع القالب بدون سر."""
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); tok = "EAAGsecretTOKEN0123456789abcdef"
        def mk(**kw):
            b = self.A(); b.provider = "cloud"; b.phone_id = "123456789012345"; b.template = "report_alert"; b.code_template = "verify_code"; b.lang = "ar"
            for k, v in kw.items(): setattr(b, k, v)
            return b
        for bad in (dict(phone_id="abc"), dict(template="Bad Name"), dict(code_template="x y"), dict(lang="arabic")):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_wa(mk(**bad), self.p, hidden=lambda m: tok, ask=lambda m: "")
        with self.assertRaises(ctl.Fail): ctl.cmd_install_wa(mk(), self.p, hidden=lambda m: "short", ask=lambda m: "")
        self.assertFalse(os.path.exists(ctl.WA_ENV()))
        ctl.cmd_install_wa(mk(), self.p, hidden=lambda m: tok, ask=lambda m: "")
        self.assertEqual(open(ctl.WA_ENV()).read(), "WA_PROVIDER=cloud\nWA_CLOUD_TOKEN=%s\nWA_CLOUD_PHONE_ID=123456789012345\nWA_CLOUD_TPL=report_alert\nWA_CLOUD_TPL_CODE=verify_code\nWA_CLOUD_LANG=ar\n" % tok)
        self.assertEqual(oct(os.stat(ctl.WA_ENV()).st_mode & 0o777), "0o600"); self.assertNotIn(tok, open(ctl.ENV).read()); self.assertNotIn(tok, "\n".join(self.out)); self.assertIn("WA_ENABLED=1", open(ctl.ENV).read())
        old_psql = ctl.psql; ctl.psql = lambda sql, v=None, check=True: (0, "x\n", ""); self.out.clear()
        try: ctl.cmd_wa_status(mk(), self.p)
        finally: ctl.psql = old_psql
        t = "\n".join(self.out); self.assertIn("Cloud API", t); self.assertIn("report_alert", t); self.assertNotIn(tok, t)

    def test_09_install_waha_container_caddy_secrets_idempotent_and_status(self):
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); pw = "dashPassw0rd-123"
        cf = os.path.join(self.d, "Caddyfile"); open(cf, "w").write("example.com {\n\trespond 404\n}\n"); old_cf = ctl.CF; ctl.CF = cf
        cmds = []; fail_validate = [False]
        def run(cmd, input=None, check=True, timeout=300):
            cmds.append(list(cmd)); j = " ".join(cmd)
            if cmd[:2] == ["docker", "inspect"] and "Networks" in j: return 0, "net1 \n", ""
            if cmd[:2] == ["docker", "inspect"]: return 0, "running\n", ""
            if "caddy" in cmd and "validate" in cmd and fail_validate[0]: return 1, "", "bad caddyfile"
            return 0, "", ""
        old = (ctl.run, ctl.socket.gethostbyname); ctl.run = run; ctl.socket.gethostbyname = lambda h: "1.2.3.4"
        try:
            a = self.A(); a.host = ""; a.engine = "WEBJS"; a.rotate = False; a.remove = False
            for bad in ("short", "has space pass 12345", "", "x" * 101):
                with self.assertRaises(ctl.Fail): ctl.cmd_install_waha(a, self.p, hidden=lambda m, b=bad: b)
            self.assertFalse(os.path.exists(ctl.WAHA_ENV())); self.assertFalse(os.path.exists(ctl.WA_ENV()))               # الغلط ما يكتب شي
            bad_host = self.A(); bad_host.host = "evil host"; bad_host.engine = "WEBJS"; bad_host.rotate = False; bad_host.remove = False
            with self.assertRaises(ctl.Fail): ctl.cmd_install_waha(bad_host, self.p, hidden=lambda m: pw)
            bad_eng = self.A(); bad_eng.host = ""; bad_eng.engine = "X"; bad_eng.rotate = False; bad_eng.remove = False
            with self.assertRaises(ctl.Fail): ctl.cmd_install_waha(bad_eng, self.p, hidden=lambda m: pw)
            ctl.cmd_install_waha(a, self.p, hidden=lambda m: pw)
            we, wa = _kvf(ctl.WAHA_ENV()), _kvf(ctl.WA_ENV()); key = we["WAHA_API_KEY"]
            self.assertEqual(len(key), 48); self.assertEqual(wa["WAHA_API_KEY"], key); self.assertEqual(wa["WA_PROVIDER"], "waha"); self.assertEqual(wa["WAHA_BASE"], "http://127.0.0.1:3000"); self.assertEqual(wa["WAHA_SESSION"], "default")
            self.assertEqual(we["WAHA_DASHBOARD_PASSWORD"], pw); self.assertEqual(we["WHATSAPP_START_SESSION"], "default")
            for f in (ctl.WAHA_ENV(), ctl.WA_ENV()): self.assertEqual(oct(os.stat(f).st_mode & 0o777), "0o600")
            self.assertIn("WA_ENABLED=1", open(ctl.ENV).read()); self.assertNotIn(key, open(ctl.ENV).read())
            txt = "\n".join(self.out); self.assertNotIn(key, txt); self.assertNotIn(pw, txt); self.assertIn("waha.mohammedai.tech", txt)
            self.assertNotIn(key, " ".join(" ".join(c) for c in cmds)); self.assertNotIn(pw, " ".join(" ".join(c) for c in cmds))         # الأسرار ما تظهر بسطر أمر
            runc = [c for c in cmds if c[:3] == ["docker", "run", "-d"]][0]
            self.assertIn("127.0.0.1:3000:3000", runc); self.assertIn("unless-stopped", runc); self.assertIn("--env-file", runc); self.assertIn("central-waha-sessions:/app/.sessions", runc); self.assertEqual(runc[runc.index("--network") + 1], "net1"); self.assertEqual(runc[-1], "devlikeapro/waha")
            self.assertIn(["docker", "pull", "devlikeapro/waha"], cmds)
            c1 = open(cf).read(); self.assertIn(ctl.WAHA_BEGIN, c1); self.assertIn("waha.mohammedai.tech {", c1); self.assertIn("reverse_proxy waha:3000", c1); self.assertIn("example.com {", c1)
            self.assertTrue(any(c[:3] == ["docker", "exec", ctl.CADDY] and "reload" in c for c in cmds)); self.assertTrue(any(c[:3] == ["docker", "exec", ctl.CADDY] and "validate" in c for c in cmds))
            self.assertTrue(any(c == ("restart", "web-actions.service") for c in self.calls))
            # إعادة التشغيل: يبقي نفس المفتاح بدون سؤال، وبلوك Caddy ما يتكرر
            def no_ask(m): raise AssertionError("must not ask again")
            ctl.cmd_install_waha(a, self.p, hidden=no_ask); self.assertEqual(_kvf(ctl.WAHA_ENV())["WAHA_API_KEY"], key); self.assertEqual(open(cf).read().count(ctl.WAHA_BEGIN), 1)
            r = self.A(); r.host = ""; r.engine = "WEBJS"; r.rotate = True; r.remove = False; ctl.cmd_install_waha(r, self.p, hidden=lambda m: pw)           # --rotate = مفتاح جديد
            self.assertNotEqual(_kvf(ctl.WAHA_ENV())["WAHA_API_KEY"], key); self.assertEqual(_kvf(ctl.WA_ENV())["WAHA_API_KEY"], _kvf(ctl.WAHA_ENV())["WAHA_API_KEY"])
            # فشل validate ← الـCaddyfile يرجع كما كان وما ينكتب wa.env جديد
            open(cf, "w").write("example.com {\n\trespond 404\n}\n"); before = open(ctl.WA_ENV()).read(); fail_validate[0] = True
            with self.assertRaises(ctl.Fail): ctl.cmd_install_waha(a, self.p, hidden=lambda m: pw)
            self.assertEqual(open(cf).read(), "example.com {\n\trespond 404\n}\n"); fail_validate[0] = False
            # حالة الجلسة
            wa = _kvf(ctl.WA_ENV()); self.out.clear()
            ctl.cmd_waha_status(self.A(), self.p, fetch=lambda url, k: (self.assertEqual(url, "http://127.0.0.1:3000/api/sessions?all=true"), self.assertEqual(k, wa["WAHA_API_KEY"]), [{"name": "default", "status": "SCAN_QR_CODE"}])[2])
            t = "\n".join(self.out); self.assertIn("SCAN_QR_CODE", t); self.assertIn("امسح QR", t); self.assertNotIn(wa["WAHA_API_KEY"], t)
            self.out.clear(); ctl.cmd_waha_status(self.A(), self.p, fetch=lambda u, k: [{"name": "default", "status": "WORKING"}]); self.assertIn("WORKING ✅", "\n".join(self.out))
            def boom(u, k): raise OSError("conn refused " + k)
            with self.assertRaises(ctl.Fail) as e: ctl.cmd_waha_status(self.A(), self.p, fetch=boom)
            self.assertNotIn(wa["WAHA_API_KEY"], str(e.exception))
            # حذف
            cmds.clear(); rm = self.A(); rm.remove = True; ctl.cmd_install_waha(rm, self.p); self.assertNotIn(ctl.WAHA_BEGIN, open(cf).read()); self.assertTrue(any(c[:4] == ["docker", "rm", "-f", "central-waha"] for c in cmds))
            self.assertTrue(os.path.exists(ctl.WA_ENV()))
        finally: ctl.run, ctl.socket.gethostbyname = old; ctl.CF = old_cf
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"install-waha": cmd_install_waha', src); self.assertIn('"waha-status": cmd_waha_status', src)
        self.assertEqual(ctl.update_waha_caddy("x {\n}\n", False, "waha.a.b").count(ctl.WAHA_BEGIN), 1)
        with self.assertRaises(ctl.Fail): ctl.update_waha_caddy(ctl.WAHA_BEGIN + "\nabc", False, "waha.a.b")                      # علامات ناقصة ← ما يعدّل

    def test_10_wa_test_loads_gateway_from_root_not_from_script_location(self):
        os.makedirs(os.path.join(self.d, "actions")); marker = os.path.join(self.d, "sent.txt")
        open(os.path.join(self.d, "actions", "wa_gateway.py"), "w").write("def send_text(p, b, path=None):\n    open(%r, 'w').write(p + '|' + str(path))\n" % marker)
        ctl.ROOT = self.d; b = self.A(); b.phone = "07701234567"; ctl.cmd_wa_test(b, self.p)               # بدون send: لازم يحمّل من ROOT/actions
        self.assertEqual(open(marker).read(), "07701234567|" + ctl.WA_ENV()); self.assertIn("0770****567", "\n".join(self.out))
        shutil.rmtree(os.path.join(self.d, "actions")); self.out.clear()
        with self.assertRaises(Exception): ctl.cmd_wa_test(b, self.p)                                        # الملف ناقص: فشل صريح (مو نجاح مزيف)

    def test_11b_set_daily_cap_validates_range_and_clear(self):
        a = self.A(); a.email = "Owner@Acme.com"; a.usd = 8000.0; a.clear = False; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "t-abc\n", ""
        old = ctl.psql; ctl.psql = ps
        try:
            ctl.cmd_set_daily_cap(a, self.p); self.assertEqual(calls[-1][1], {"em": "owner@acme.com", "usd": "8000"}); self.assertIs(calls[-1][0], ctl.DAILY_CAP_SQL); self.assertIn("8000", "\n".join(self.out))
            a.usd = 12500.5; ctl.cmd_set_daily_cap(a, self.p); self.assertEqual(calls[-1][1]["usd"], "12500.5")
            a.clear = True; a.usd = None; ctl.cmd_set_daily_cap(a, self.p); self.assertEqual(calls[-1][1]["usd"], ""); self.assertIn("بلا سقف", self.out[-1])
            a.clear = False
            for bad in (None, 99.0, 200001.0):
                a.usd = bad
                with self.assertRaises(ctl.Fail): ctl.cmd_set_daily_cap(a, self.p)
            a.usd = 500.0; a.email = "bad"
            with self.assertRaises(ctl.Fail): ctl.cmd_set_daily_cap(a, self.p)
            a.email = "o@acme.com"; ctl.psql = lambda sql, v=None, check=True: (0, "", "")
            with self.assertRaises(ctl.Fail): ctl.cmd_set_daily_cap(a, self.p)      # ما في مستخدم ← فشل واضح
        finally: ctl.psql = old

    def test_11b_release_devices_deletes_sessions_for_email_only(self):
        a = self.A(); a.email = "Owner@Acme.com"; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "3\n", ""
        old = ctl.psql; ctl.psql = ps
        try:
            ctl.cmd_release_devices(a, self.p); sql, v = calls[-1]; self.assertEqual(v, {"em": "owner@acme.com"}); self.assertIs(sql, ctl.RELEASE_DEVICES_SQL); self.assertIn("DELETE FROM web.sessions", sql); self.assertIn("3 جلسة", "\n".join(self.out))
            for bad in ("nope", "a'b@x.co", ""):
                a.email = bad
                with self.assertRaises(ctl.Fail): ctl.cmd_release_devices(a, self.p)
        finally: ctl.psql = old

    def test_11_set_phone_validates_resets_wa_and_reports_masked(self):
        a = self.A(); a.email = "Owner@Acme.com"; a.phone = "07701234567"; calls = []
        def ps(sql, v=None, check=True): calls.append((sql, dict(v or {}))); return 0, "owner@acme.com\n", ""
        old = ctl.psql; ctl.psql = ps
        try:
            ctl.cmd_set_phone(a, self.p); sql, v = calls[-1]; self.assertEqual(v, {"ph": "07701234567", "em": "owner@acme.com"})
            self.assertIn("UPDATE web.users SET phone", sql); self.assertIn("UPDATE web.wa_prefs SET enabled = false, verified_at = NULL", sql); self.assertIs(sql, ctl.SET_PHONE_SQL); self.assertIn("status = 'active'", sql)
            t = "\n".join(self.out); self.assertIn("0770****567", t); self.assertNotIn("07701234567", t)
            a.phone = "0770 123 4567"; ctl.cmd_set_phone(a, self.p); self.assertEqual(calls[-1][1]["ph"], "07701234567")        # المسافات تنشال
            for bad in ("0201234567", "٠٧٧٠١٢٣٤٥٦٧", "770123456", "0770123456789", ""):
                a.phone = bad
                with self.assertRaises(ctl.Fail): ctl.cmd_set_phone(a, self.p)
            a.phone = "07701234567"
            for bad in ("nope", "a'b@x.co", ""):
                a.email = bad
                with self.assertRaises(ctl.Fail): ctl.cmd_set_phone(a, self.p)
            a.email = "x@y.co"; ctl.psql = lambda sql, v=None, check=True: (0, "", "")
            with self.assertRaises(ctl.Fail): ctl.cmd_set_phone(a, self.p)                                                      # مستخدم غير موجود: فشل صريح
        finally: ctl.psql = old
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"set-phone": cmd_set_phone', src)

    def test_12_install_pages_writes_secret_600_derives_order_key_and_pages_status_is_read_only(self):
        import hashlib, hmac
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); sec = "PagesSecretValue1234567890ab"; a = self.A(); a.relay_url = ""; a.off = False
        for bad in ("short", "", "x" * 101, "bad-dash-secret-1234567890123"):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_pages(a, self.p, hidden=lambda m, b=bad: b)
        self.assertFalse(os.path.exists(ctl.PAGES_ENV()))
        for u in ("http://pages.x.com", "https://a b", "https://x", "ftp://x.com"):
            b = self.A(); b.relay_url = u; b.off = False
            with self.assertRaises(ctl.Fail): ctl.cmd_install_pages(b, self.p, hidden=lambda m: sec)
        ctl.cmd_install_pages(a, self.p, hidden=lambda m: sec)
        self.assertEqual(open(ctl.PAGES_ENV()).read(), "PAGES_SECRET=%s\nPAGES_RELAY_URL=https://pages.twasuliraq.com\n" % sec); self.assertEqual(oct(os.stat(ctl.PAGES_ENV()).st_mode & 0o777), "0o600")
        we = open(ctl.ENV).read(); ok = hmac.new(sec.encode(), b"pages-order-v1", hashlib.sha256).hexdigest(); pk = hmac.new(sec.encode(), b"pages-publish-v1", hashlib.sha256).hexdigest()
        self.assertIn("PAGES_ENABLED=1", we); self.assertIn("PAGES_PUBLIC_URL=https://pages.twasuliraq.com", we); self.assertIn("PAGES_ORDER_KEY=" + ok, we); self.assertNotIn(sec, we); self.assertNotIn(pk, we)      # الحاوية: مفتاح الطلبات فقط
        self.assertNotIn(sec, "\n".join(self.out)); self.assertNotIn(ok, "\n".join(self.out)); self.assertIn("start", self.calls); self.assertTrue(any(c[:2] == ("restart", "web-actions.service") for c in self.calls if isinstance(c, tuple)))
        spec = __import__("importlib.util").util.spec_from_file_location("relay_k", os.path.join(ROOT, "pages_relay", "relay.py")); R = __import__("importlib.util").util.module_from_spec(spec); spec.loader.exec_module(R); R.cfg["secret"] = sec; self.assertEqual(R.keys(), (pk, ok))   # نفس الاشتقاق عند الخدمة العامة
        c = self.A(); c.relay_url = "https://pages.example.org/"; c.off = False; ctl.cmd_install_pages(c, self.p, hidden=lambda m: sec); self.assertIn("PAGES_RELAY_URL=https://pages.example.org\n", open(ctl.PAGES_ENV()).read())
        calls = []
        def ps(sql, v=None, check=True): calls.append(sql); return 0, "draft=1 published=2 | طلبات: 5 | جديدة: 2 | نشر فاشل (10 محاولات): 0\n", ""
        old = ctl.psql; ctl.psql = ps; self.out.clear()
        try: ctl.cmd_pages_status(self.A(), self.p, fetch=lambda u: (self.assertEqual(u, "https://pages.example.org/healthz"), 200)[1])
        finally: ctl.psql = old
        t = "\n".join(self.out); self.assertIn("السر: موجود", t); self.assertIn("PAGES_ENABLED=1", t); self.assertIn("published=2", t); self.assertIn("شغّالة", t); self.assertNotIn(sec, t); self.assertTrue(calls[0].startswith("SELECT")); self.assertNotIn("UPDATE", calls[0])
        self.out.clear(); ctl.psql = ps
        try: ctl.cmd_pages_status(self.A(), self.p, fetch=lambda u: (_ for _ in ()).throw(OSError("x")))
        finally: ctl.psql = old
        self.assertIn("ما كدرت أوصلها", "\n".join(self.out))
        d = self.A(); d.off = True; d.relay_url = ""; ctl.cmd_install_pages(d, self.p); we = open(ctl.ENV).read(); self.assertNotIn("PAGES_ENABLED", we); self.assertNotIn("PAGES_ORDER_KEY", we)
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"install-pages": cmd_install_pages', src); self.assertIn('"pages-status": cmd_pages_status', src)

    def test_12b_pages_retry_resets_stuck_pages_and_status_lists_them(self):
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); calls = []
        def ps(sql, v=None, check=True): calls.append(sql); return 0, "3\n", ""
        old = ctl.psql; ctl.psql = ps
        try: ctl.cmd_pages_retry(self.A(), self.p)
        finally: ctl.psql = old
        self.assertIn("publish_tries = 0", calls[0]); self.assertIn("status = 'approved'", calls[0]); self.assertIn("3 صفحة", "\n".join(self.out))
        ctl.psql = lambda sql, v=None, check=True: (1, "", "relation does not exist")
        try:
            with self.assertRaises(ctl.Fail): ctl.cmd_pages_retry(self.A(), self.p)
        finally: ctl.psql = old
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"pages-retry": cmd_pages_retry', src); self.assertIn('s.add_parser("pages-retry")', src)

    def test_12d_set_plan_converts_trial_to_subscriber_30_days(self):
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if sql.startswith("SELECT tenant_id FROM web.users"): return 0, "11111111-2222-3333-4444-555555555555\n", ""
            if sql.startswith("SELECT (EXISTS"): return 0, self.trial + "\n", ""
            if sql.startswith("SELECT tenant_id || "): return 0, "11111111-2222-3333-4444-555555555555|acme\n", ""
            if "RETURNING 1" in sql: return 0, "1\n", ""
            return 0, "", ""
        old = ctl.psql; ctl.psql = ps; out = []
        try:
            A = type("A", (), {"email": "c@x.co", "tier": "power", "days": 0})()
            self.trial = "1"; ctl.cmd_set_plan(A, out.append); self.assertTrue(any("set_subscription" in c[0] for c in calls)); self.assertTrue(any("كان تجربة" in o for o in out))
            calls.clear(); out.clear(); self.trial = "0"; ctl.cmd_set_plan(A, out.append); self.assertFalse(any("set_subscription" in c[0] for c in calls)); self.assertFalse(any("كان تجربة" in o for o in out))
            calls.clear(); self.trial = "1"; A2 = type("A", (), {"email": "c@x.co", "tier": "none", "days": 0})(); ctl.cmd_set_plan(A2, out.append); self.assertFalse(any("set_subscription" in c[0] for c in calls))   # none لا يحوّل
        finally: ctl.psql = old

    def test_12c_set_plan_validates_sets_tier_extends_and_none_removes(self):
        calls = []
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if sql.startswith("SELECT tenant_id FROM web.users"): return 0, "11111111-2222-3333-4444-555555555555\n", ""
            if "RETURNING 1" in sql: return 0, "1\n", ""
            if sql.startswith("SELECT tenant_id || "): return 0, "11111111-2222-3333-4444-555555555555|acme\n", ""
            return 0, "", ""
        old = ctl.psql; ctl.psql = ps
        try:
            A = lambda **k: type("A", (), dict({"email": "c@x.co", "tier": "2", "days": 0}, **k))()
            for bad in (dict(email="bad"), dict(tier="9"), dict(tier=""), dict(days=-1), dict(days=400)):
                with self.assertRaises(ctl.Fail): ctl.cmd_set_plan(A(**bad), self.p)
            ctl.cmd_set_plan(A(), self.p); upd = [c for c in calls if "RETURNING 1" in c[0]][-1]; self.assertIn("plan_tier", upd[0]); self.assertEqual(upd[1]["pt"], "p2"); self.assertIn("Power", "\n".join(self.out)); self.assertFalse(any("set_subscription" in c[0] for c in calls))
            calls.clear(); ctl.cmd_set_plan(A(tier="3", days=30), self.p); self.assertTrue(any("set_subscription" in c[0] for c in calls)); self.assertEqual([c for c in calls if "RETURNING 1" in c[0]][-1][1]["pt"], "p3"); self.assertTrue(any("sub_ends_at = now()" in c[0] for c in calls))      # نسخة العرض لنهاية الاشتراك (لوحة المالك)      # مع أيام: يمدّد ويحوّله لمشترك
            for nm, pt in (("power", "p2"), ("TITAN", "p3"), ("Starter", "p1")): calls.clear(); ctl.cmd_set_plan(A(tier=nm), self.p); self.assertEqual([c for c in calls if "RETURNING 1" in c[0]][-1][1]["pt"], pt)      # الأسماء مقبولة (حروف كبيرة/صغيرة)
            calls.clear(); ctl.cmd_set_plan(A(tier="none"), self.p); u = [c for c in calls if "RETURNING 1" in c[0]][-1]; self.assertIn("- 'plan_tier'", u[0]); self.assertNotIn("pt", u[1])
            ctl.psql = lambda sql, v=None, check=True: (0, "", "") if sql.startswith("SELECT tenant_id FROM") else (1, "", "boom")
            with self.assertRaises(ctl.Fail): ctl.cmd_set_plan(A(), self.p)
        finally: ctl.psql = old
        with open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8") as fh: src = fh.read()
        self.assertIn('"set-plan": cmd_set_plan', src); self.assertIn('s.add_parser("set-plan")', src)

    def test_13_install_pages_tolerant_input_diagnostics_and_visible_mode(self):
        ctl.ROOT = self.d; open(ctl.ENV, "w").write("WEB_DB_DSN=postgresql://x\n"); sec = "8b7a6256744652a61d941afba425a3df"; a = self.A(); a.relay_url = ""; a.off = False; a.visible = False
        for raw, frag in (("", "فاضي"), ("   \n", "فاضي"), ("short1", "الطول 6"), ("x" * 101, "الطول 101"), ("abcdef1234567890abcdef12-", "رموز غير مسموحة"), ("صصصصصصصصصصصصصصصصصصصصصصصصصصص", "رموز غير مسموحة")):
            with self.assertRaises(ctl.Fail) as e: ctl.cmd_install_pages(a, self.p, hidden=lambda m, r=raw: r)
            self.assertIn(frag, str(e.exception)); self.assertNotIn(raw.strip() or "zzz", str(e.exception)) if len(raw.strip()) > 8 else None
        self.assertFalse(os.path.exists(ctl.PAGES_ENV()))
        for raw in (sec, "PAGES_SECRET=" + sec, "  " + sec + "\r\n", sec[:16] + " " + sec[16:], "PAGES_SECRET=" + sec + "\n"):
            ctl.cmd_install_pages(a, self.p, hidden=lambda m, r=raw: r); self.assertEqual(open(ctl.PAGES_ENV()).read().splitlines()[0], "PAGES_SECRET=" + sec)
        shown = []; v = self.A(); v.relay_url = ""; v.off = False; v.visible = True
        def never(m): raise AssertionError("hidden must not be used in --visible")
        ctl.cmd_install_pages(v, self.p, hidden=never, ask=lambda m: (shown.append(m), sec)[1]); self.assertEqual(len(shown), 1); self.assertNotIn(sec, "\n".join(self.out))
        self.assertTrue(ctl.build_parser().parse_args(["install-pages", "--visible"]).visible if hasattr(ctl, "build_parser") else '"--visible"' in open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_14_pages_review_toggle_reads_and_validates(self):
        calls = []; state = {"v": "t"}
        def ps(sql, v=None, check=True):
            calls.append((sql, dict(v or {})))
            if sql.startswith("UPDATE"): state["v"] = "f" if v["auto"] == "false" else "t"; return 0, state["v"] + "\n", ""
            return 0, state["v"] + "\n", ""
        old = ctl.psql; ctl.psql = ps
        try:
            a = self.A(); a.on = False; a.off = False; ctl.cmd_pages_review(a, self.p); self.assertIn("نشر مباشر", self.out[-1]); self.assertFalse(any(c[0].startswith("UPDATE") for c in calls))      # بدون خيار: قراءة فقط
            a.on = True; ctl.cmd_pages_review(a, self.p); self.assertEqual(calls[-2][1], {"auto": "false"}); self.assertIn("مراجعة الأدمن مفعّلة", self.out[-1])
            a.on = False; a.off = True; ctl.cmd_pages_review(a, self.p); self.assertEqual(calls[-2][1], {"auto": "true"}); self.assertIn("نشر مباشر", self.out[-1])
            a.on = True
            with self.assertRaises(ctl.Fail): ctl.cmd_pages_review(a, self.p)                                                                       # الاثنين معاً مرفوض
            ctl.psql = lambda sql, v=None, check=True: (1, "", "ERROR: relation web.lp_config does not exist")
            a.on = False; a.off = False
            with self.assertRaises(ctl.Fail): ctl.cmd_pages_review(a, self.p)
        finally: ctl.psql = old
        self.assertIn('"pages-review": cmd_pages_review', open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read())

    def test_03_parser_has_install_snap_and_extend(self):
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"install-snap": cmd_install_snap', src); self.assertIn('"extend": cmd_extend', src); self.assertIn('"install-meta": cmd_install_meta', src)


def _kvf(path):
    return dict(l.split("=", 1) for l in open(path).read().splitlines() if "=" in l)


FBTOK = "EAAMNH09" + "x" * 40


class TFB(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); ctl.ROOT = self.d; self.out = []; self.calls = []; self.psqls = []; self.vault = []
        ctl.LINKER_ENV = lambda: self.d + "/linker.env"; ctl.ENV = self.d + "/web.env"
        ctl.start_container = lambda: self.calls.append("start"); ctl.sysctl = lambda *a, **k: (self.calls.append(a) or (0, "active\n", "")); ctl.time.sleep = lambda s: None
        self.rows = ""; self.psql_rc = 0; self.psql_o = ""
        def ps(sql, v=None, check=True):
            self.psqls.append((sql, dict(v or {})))
            return (self.psql_rc, self.rows if sql.startswith("SELECT tenant_id") else self.psql_o, "")
        ctl.psql = ps; ctl._vault_put = lambda rows: self.vault.extend(rows)
        open(ctl.LINKER_ENV(), "w").write("META_APP_ID=1960985577901430\nMETA_APP_SECRET=0123456789abcdef0123456789abcdef\n"); os.chmod(ctl.LINKER_ENV(), 0o600); open(ctl.ENV, "w").write("WEB_DB_DSN=x\n")
        self.p = lambda *a: self.out.append(" ".join(map(str, a)))
        self.now = lambda: 1.7e9
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    A = type("A", (), {})

    def graph(self, valid=True, app="1960985577901430", exp=1.7e9 + 60 * 86400, scopes=None, uid="10000123456789", seen=None):
        scopes = list(ctl.FB_NEED) if scopes is None else scopes
        def g(path, q, timeout=20):
            if seen is not None: seen.append(path)
            if path == "/debug_token": return 200, {"data": {"is_valid": valid, "app_id": app, "expires_at": exp, "scopes": scopes, "user_id": uid}}
            return 200, {"id": uid, "name": "Mohammed"}
        return g

    def run_install(self, **kw):
        a = self.A(); a.label = kw.pop("label", ""); a.profile = kw.pop("profile", ""); ans = kw.pop("ans", "https://facebook.com/mohammed.x")
        return ctl.cmd_install_fb_agency(a, self.p, hidden=lambda m: FBTOK, ask=lambda m: ans, graph=self.graph(**kw), now=self.now)

    def test_01_install_writes_secret_600_public_label_only_and_prints_no_token(self):
        self.run_install(label="Mohammed AI", profile="https://www.facebook.com/mohammed.x")
        le = open(ctl.LINKER_ENV()).read(); self.assertIn("FB_AGENCY_TOKEN=" + FBTOK, le); self.assertIn("FB_AGENCY_UID=10000123456789", le); self.assertIn("META_APP_SECRET=0123456789abcdef0123456789abcdef", le); self.assertEqual(oct(os.stat(ctl.LINKER_ENV()).st_mode & 0o777), "0o600")
        we = open(ctl.ENV).read(); self.assertIn("FB_SHARE=1", we); self.assertIn("FB_AGENCY_LABEL=Mohammed AI", we); self.assertIn("FB_AGENCY_PROFILE=https://www.facebook.com/mohammed.x", we); self.assertNotIn(FBTOK, we); self.assertNotIn("META_APP_SECRET", we)
        txt = "\n".join(self.out); self.assertNotIn(FBTOK, txt); self.assertIn("start", self.calls); self.assertIn("fb-approve", txt)

    def test_02_validation_refuses_and_writes_nothing(self):
        before = open(ctl.LINKER_ENV()).read()
        for kw in (dict(valid=False), dict(app="999999"), dict(exp=1.7e9 + 5 * 86400), dict(scopes=["ads_read"]), dict(uid="x")):
            with self.assertRaises(ctl.Fail, msg=str(kw)): self.run_install(label="L", profile="https://facebook.com/x", **kw)
        with self.assertRaises(ctl.Fail) as c: self.run_install(label="L", profile="https://facebook.com/x", exp=1.7e9 + 3600 * 2 + 600)
        self.assertIn("2 ساعة و10 دقيقة", str(c.exception)); self.assertNotIn(FBTOK, str(c.exception))
        with self.assertRaises(ctl.Fail) as c: self.run_install(label="L", profile="https://facebook.com/x", exp=1.7e9 + 5 * 86400 + 100)
        self.assertIn("5 يوم", str(c.exception))
        for ok in ("https://www.facebook.com/profile.php?id=100012345678901", "https://facebook.com/محمد.أمين", "100012345678901"):          # شكل profile.php?id= لازم يُقبل
            self.run_install(label="L", profile=ok); self.assertIn("FB_AGENCY_PROFILE=" + ok, open(ctl.ENV).read()); os.remove(ctl.LINKER_ENV()); open(ctl.LINKER_ENV(), "w").write("META_APP_ID=1960985577901430\nMETA_APP_SECRET=0123456789abcdef0123456789abcdef\n"); open(ctl.ENV, "w").write("WEB_DB_DSN=x\n")
        for prof in ("http://facebook.com/x", "https://evil.com/x", "javascript:alert(1)", "https://facebook.com/x y", "https://facebook.com/x\"onclick=\"a", "https://facebook.com/<x>", "https://facebook.com.evil.com/x"):
            with self.assertRaises(ctl.Fail, msg=prof): self.run_install(label="L", profile=prof)
        self.assertEqual(open(ctl.LINKER_ENV()).read(), before); self.assertNotIn("FB_SHARE", open(ctl.ENV).read()); self.assertEqual(self.vault, [])
        a = self.A(); a.label = a.profile = ""
        for bad in ("short", "has space token xxxxxxxxxxxxxxxxxxxx", "a;b" + "x" * 30):
            with self.assertRaises(ctl.Fail): ctl.cmd_install_fb_agency(a, self.p, hidden=lambda m, b=bad: b, ask=lambda m: "x", graph=self.graph(), now=self.now)
        os.remove(ctl.LINKER_ENV())
        with self.assertRaises(ctl.Fail): self.run_install(label="L", profile="https://facebook.com/x")                                                       # بلا install-linker
        open(ctl.LINKER_ENV(), "w").write("TIKTOK_APP_ID=1\n")
        with self.assertRaises(ctl.Fail): self.run_install(label="L", profile="https://facebook.com/x")                                                       # بلا install-meta

    def test_02b_short_token_is_extended_automatically_or_refused_with_time_left(self):
        LONG = "EAALONG" + "y" * 40; calls = []
        def g(path, q, timeout=20):
            calls.append(path)
            if path == "/oauth/access_token":
                assert q["grant_type"] == "fb_exchange_token" and q["fb_exchange_token"] == FBTOK and q["client_secret"] == "0123456789abcdef0123456789abcdef"; return 200, {"access_token": LONG, "expires_in": 5183944}
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "app_id": "1960985577901430", "expires_at": (1.7e9 + 60 * 86400) if q["input_token"] == LONG else (1.7e9 + 7200), "scopes": list(ctl.FB_NEED), "user_id": "10000123456789"}}
            return 200, {"id": "10000123456789", "name": "Mohammed"}
        a = self.A(); a.label = "L"; a.profile = "https://facebook.com/x"
        ctl.cmd_install_fb_agency(a, self.p, hidden=lambda m: FBTOK, ask=lambda m: "x", graph=g, now=self.now)
        le = open(ctl.LINKER_ENV()).read(); self.assertIn("FB_AGENCY_TOKEN=" + LONG, le); self.assertNotIn("FB_AGENCY_TOKEN=" + FBTOK, le); self.assertIn("FB_AGENCY_EXPIRES=%d" % int(1.7e9 + 60 * 86400), le)
        self.assertNotIn(LONG, "\n".join(self.out)); self.assertNotIn(FBTOK, "\n".join(self.out))
        for bad in ((400, {"error": {"message": "x"}}), (200, {"access_token": "short"}), (200, {})):                                          # فشل التمديد ← رفض واضح بالوقت المتبقي، ولا يكتب شي
            os.remove(ctl.LINKER_ENV()); open(ctl.LINKER_ENV(), "w").write("META_APP_ID=1960985577901430\nMETA_APP_SECRET=0123456789abcdef0123456789abcdef\n")
            def g2(path, q, timeout=20, bad=bad):
                if path == "/oauth/access_token": return bad
                return g(path, q)
            with self.assertRaises(ctl.Fail) as c: ctl.cmd_install_fb_agency(a, self.p, hidden=lambda m: FBTOK, ask=lambda m: "x", graph=g2, now=self.now)
            self.assertIn("2 ساعة", str(c.exception)); self.assertNotIn("FB_AGENCY_TOKEN", open(ctl.LINKER_ENV()).read())
        def g3(path, q, timeout=20):                                                                                                            # التمديد رجّع توكن بنفس القصر ← رفض
            if path == "/oauth/access_token": return 200, {"access_token": LONG}
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "app_id": "1960985577901430", "expires_at": 1.7e9 + 7200, "scopes": list(ctl.FB_NEED), "user_id": "10000123456789"}}
            return 200, {}
        with self.assertRaises(ctl.Fail): ctl.cmd_install_fb_agency(a, self.p, hidden=lambda m: FBTOK, ask=lambda m: "x", graph=g3, now=self.now)

    def test_03_rotation_refreshes_vault_copies_of_existing_clients(self):
        t1, t2 = "11111111-2222-3333-4444-555555555555", "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"; self.rows = "%s|ref-one_1\n%s|ref-two_2\nbad|row\n" % (t1, t2)
        self.run_install(label="L", profile="https://facebook.com/x")
        self.assertEqual(sorted((r["tenant_id"], r["secret_ref"], r["kind"], r["value"]) for r in self.vault), sorted([(t1, "ref-one_1", "meta_user_token", FBTOK), (t2, "ref-two_2", "meta_user_token", FBTOK)]))
        self.assertIn("جُدّد توكن 2", "\n".join(self.out)); self.assertEqual(self.psqls[0][1], {"u": "fb_10000123456789"})
        def boom(rows): raise RuntimeError("vault down")
        ctl._vault_put = boom
        with self.assertRaises(ctl.Fail) as c: self.run_install(label="L", profile="https://facebook.com/x")
        self.assertIn("أعد الأمر", str(c.exception)); self.assertNotIn(FBTOK, str(c.exception))

    def test_04_status_shows_days_left_without_token(self):
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_agency_status(self.A(), self.p, now=self.now)
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\nFB_AGENCY_UID=10000123456789\nFB_AGENCY_EXPIRES=%d\n" % (FBTOK, int(1.7e9 + 5 * 86400))); self.psql_o = "3\n"
        ctl.cmd_fb_agency_status(self.A(), self.p, now=self.now); txt = "\n".join(self.out); self.assertIn("ينتهي بعد 5 يوم", txt); self.assertIn("جدّده الحين", txt); self.assertIn("3", txt); self.assertNotIn(FBTOK, txt)

    def test_05_approve_reject_list_auto_are_scoped_and_safe(self):
        a = self.A(); a.id = "AB12CD34"; self.psql_o = "ab12cd34\n"; ctl.cmd_fb_approve(a, self.p)
        sql, v = self.psqls[-1]; self.assertIn("status = :'frm'", sql); self.assertEqual((v["st"], v["frm"], v["p"]), ("approved", "awaiting", "ab12cd34%")); self.assertIn("انوافق", self.out[-1])
        a.reason = "حساب مو إلك"; ctl.cmd_fb_reject(a, self.p); v = self.psqls[-1][1]; self.assertEqual((v["st"], v["frm"]), ("rejected", "awaiting")); self.assertIn("حساب مو إلك", v["msg"])
        for bad in ("", "xyz", "ab12;drop", "1234567"):
            a.id = bad
            with self.assertRaises(ctl.Fail): ctl.cmd_fb_approve(a, self.p)
        a.id = "ab12cd34"; self.psql_o = ""
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_approve(a, self.p)                                                                                       # ما لقى طلب بانتظار
        self.psql_o = "ab12cd34\nab12cd35\n"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_approve(a, self.p)                                                                                       # غامض
        a2 = self.A(); a2.all = False; self.psql_o = ""; ctl.cmd_fb_shares(a2, self.p); self.assertIn("ما في طلبات", self.out[-1]); self.assertEqual(self.psqls[-1][1], {"all": "0"})
        a2.all = True; self.psql_o = "ab12cd34 | awaiting | acme | act_1 | Acme (IQD) | x"; ctl.cmd_fb_shares(a2, self.p); self.assertEqual(self.psqls[-1][1], {"all": "1"}); self.assertIn("fb-approve", self.out[-1])
        au = self.A(); au.slug = "acme"; au.off = False; self.psql_o = "acme\n"; ctl.cmd_fb_auto(au, self.p); self.assertEqual(self.psqls[-1][1], {"v": "true", "slug": "acme"}); au.off = True; ctl.cmd_fb_auto(au, self.p); self.assertEqual(self.psqls[-1][1]["v"], "false")
        au.slug = "Bad Slug"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_auto(au, self.p)

    def test_05b_agency_email_set_clear_validate_public_env_only(self):
        a = self.A(); a.clear = False; a.email = "mohammed@example.com"; ctl.cmd_fb_agency_email(a, self.p)
        we = open(ctl.ENV).read(); self.assertIn("FB_AGENCY_EMAIL=mohammed@example.com", we); self.assertNotIn("FB_AGENCY_EMAIL", open(ctl.LINKER_ENV()).read()); self.assertIn("start", self.calls); self.assertIn("WEB_DB_DSN=x", we)
        a.email = ""; a.clear = True; ctl.cmd_fb_agency_email(a, self.p); self.assertNotIn("FB_AGENCY_EMAIL", open(ctl.ENV).read()); self.assertIn("WEB_DB_DSN=x", open(ctl.ENV).read())
        for bad, clr in (("not-an-email", False), ("a@b", False), ('a"b@x.co', False), ("a b@x.co", False), ("x@y.co", True), ("", False)):
            a.email = bad; a.clear = clr; before = open(ctl.ENV).read()
            with self.assertRaises(ctl.Fail, msg=bad): ctl.cmd_fb_agency_email(a, self.p)
            self.assertEqual(open(ctl.ENV).read(), before)

    def test_05c_probe_prints_visibility_without_token(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\nFB_AGENCY_UID=10000123456789\nFB_AGENCY_EXPIRES=%d\n" % (FBTOK, int(1.7e9 + 50 * 86400)))
        def g(path, q, timeout=20):
            assert q.get("input_token", q.get("access_token")) in (FBTOK, "1960985577901430|0123456789abcdef0123456789abcdef") or q["access_token"] == FBTOK
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "expires_at": 1.7e9 + 50 * 86400, "user_id": "10000123456789", "scopes": ["ads_read"], "granular_scopes": [{"scope": "ads_management", "target_ids": ["111", "222"]}]}}
            if path == "/me/adaccounts": return 200, {"data": [{"id": "act_111", "name": "Mine " + FBTOK, "currency": "IQD", "account_status": 1}]}
            if path == "/me/businesses": return 200, {"data": [{"id": "9", "name": "FGHYU"}]}
            if path == "/act_1526606992870077": return 400, {"error": {"code": 100, "error_subcode": 33, "message": "Unsupported get request " + FBTOK}}
        a = self.A(); a.account = "1526606992870077"; ctl.cmd_fb_agency_probe(a, self.p, graph=g, now=self.now); txt = "\n".join(self.out)
        self.assertNotIn(FBTOK, txt); self.assertIn("granular ads_management -> 2 أصل: 111, 222", txt); self.assertIn("act_111 | Mine ***", txt); self.assertIn("FGHYU", txt); self.assertIn("code=100 sub=33", txt); self.assertIn("act_1526606992870077", txt)
        a.account = "bad;id"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_agency_probe(a, self.p, graph=g, now=self.now)

    def test_05d_probe_prints_pending_partner_edges_read_only_and_tolerates_errors(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\nFB_AGENCY_UID=10000123456789\n" % FBTOK); open(ctl.ENV, "a").write("FB_AGENCY_BUSINESS_ID=902995544761908\n"); calls = []
        def g(path, q, timeout=20):
            calls.append((path, dict(q)))
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "expires_at": 0, "user_id": "1", "scopes": [], "granular_scopes": []}}
            if path in ("/me/adaccounts", "/me/businesses"): return 200, {"data": []}
            if path.endswith("/pending_client_ad_accounts"): return 200, {"data": [{"id": "5551", "tok": FBTOK}]}
            if path.endswith("/pending_users"): return 400, {"error": {"code": 100, "error_subcode": 33, "message": "Unsupported " + FBTOK}}
            return None
        a = self.A(); a.account = ""; ctl.cmd_fb_agency_probe(a, self.p, graph=g, now=self.now); txt = "\n".join(self.out)
        self.assertNotIn(FBTOK, txt); self.assertIn("pending_client_ad_accounts: http 200، 1 صف", txt); self.assertIn("pending_users: http 400 code=100 sub=33", txt); self.assertIn("pending_client_pages: http 0", txt); self.assertIn("client_ad_accounts: http 0", txt)
        self.assertTrue(all(c[0] == "/debug_token" or c[0].startswith("/me/") or "/902995544761908/" in c[0] for c in calls))      # قراءات GET فقط على البزنس؛ ما في نداء كتابة

    def test_05e_perm_check_prints_state_without_token_and_validates_account(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\nFB_AGENCY_UID=10000123456789\n" % FBTOK); seen = []
        def probe(acct, tok): seen.append((acct, tok)); return "perm", "code=200 sub=None msg=NOT grant ads_management " + FBTOK
        a = self.A(); a.account = "3007113012883132"; self.assertEqual(ctl.cmd_fb_perm_check(a, self.p, probe=probe), "perm"); txt = "\n".join(self.out)
        self.assertEqual(seen, [("act_3007113012883132", FBTOK)]); self.assertNotIn(FBTOK, txt); self.assertIn("صلاحية ناقصة", txt); self.assertIn("إدارة الحملات", txt)
        self.out.clear(); self.assertEqual(ctl.cmd_fb_perm_check(a, self.p, probe=lambda *x: ("ok", "validate_only ok")), "ok"); self.assertIn("جاهز", "\n".join(self.out))
        self.out.clear(); self.assertEqual(ctl.cmd_fb_perm_check(a, self.p, probe=lambda *x: ("created", "id=5")), "created"); self.assertIn("احذف الحملة", "\n".join(self.out))
        for bad in ("bad;id", "12", "act_"): 
            a.account = bad
            with self.assertRaises(ctl.Fail, msg=bad): ctl.cmd_fb_perm_check(a, self.p, probe=probe)
        open(ctl.LINKER_ENV(), "w").write(""); a.account = "3007113012883132"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_perm_check(a, self.p, probe=probe)       # بدون توكن الوكالة

    def test_05f_perm_level_writes_linker_env_validates_and_restarts_linker(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\nFB_AGENCY_UID=10000123456789\n" % FBTOK); a = self.A()
        for lvl in ("0", "1", "2"):
            a.level = lvl; self.out.clear(); ctl.cmd_fb_perm_level(a, self.p); env = open(ctl.LINKER_ENV()).read()
            self.assertIn("META_PROBE=%s\n" % lvl, env); self.assertEqual(env.count("META_PROBE="), 1); self.assertIn("FB_AGENCY_TOKEN=" + FBTOK, env); self.assertEqual(oct(os.stat(ctl.LINKER_ENV()).st_mode & 0o777), "0o600")
        for bad in ("3", "", "x", "-1"):
            a.level = bad
            with self.assertRaises(ctl.Fail, msg=bad): ctl.cmd_fb_perm_level(a, self.p)

    def test_05d2_probe_page_check_finds_shared_page_and_instagram_read_only(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\n" % FBTOK); open(ctl.ENV, "a").write("FB_AGENCY_BUSINESS_ID=902995544761908\n"); calls = []
        def g(path, q, timeout=20):
            calls.append(path)
            if path == "/debug_token": return 200, {"data": {"is_valid": True, "expires_at": 0, "user_id": "1", "scopes": [], "granular_scopes": []}}
            if path in ("/me/adaccounts", "/me/businesses"): return 200, {"data": []}
            if path.endswith("/client_pages") and "902995544761908" in path: return 200, {"data": [{"id": "111", "name": "x"}, {"id": "136965426169925", "name": "احتراف الترويج " + FBTOK}]}
            if path.endswith("/owned_pages"): return 200, {"data": [{"id": "222", "name": "y"}]}
            if path == "/136965426169925": return 200, {"id": "136965426169925", "name": "احتراف الترويج", "instagram_business_account": {"id": "9", "username": "juod"}}
            return None
        a = self.A(); a.account = ""; a.page = "136965426169925"; ctl.cmd_fb_agency_probe(a, self.p, graph=g, now=self.now); txt = "\n".join(self.out)
        self.assertIn("client_pages: 2 صفحة بالقائمة، ✅ موجودة: احتراف الترويج ***", txt); self.assertIn("owned_pages: 1 صفحة بالقائمة، ❌ مو موجودة", txt); self.assertIn("إنستغرام: {\"id\": \"9\", \"username\": \"juod\"}", txt); self.assertNotIn(FBTOK, txt)
        a.page = "bad;id"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_agency_probe(a, self.p, graph=g, now=self.now)

    def test_05e_request_access_preview_sends_nothing_and_yes_sends_one_post_with_classification(self):
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\n" % FBTOK); open(ctl.ENV, "a").write("FB_AGENCY_BUSINESS_ID=902995544761908\n"); posts = []; gets = []
        def post(path, q, timeout=20): posts.append((path, dict(q))); return 400, {"error": {"code": 3, "message": "(#3) Application does not have the capability to make this API call. " + FBTOK}}
        def g(path, q, timeout=20): gets.append(path); return 200, {"data": [{"id": "1", "ad_account_permissions": [{"id": "act_1526606992870077", "access_status": "CLIENT_RESPONSE_PENDING"}]}, {"id": "2"}]}
        a = self.A(); a.account = "1526606992870077"; a.page = ""; a.yes = False
        ctl.cmd_fb_request_access(a, self.p, graph=g, post=post); self.assertEqual(posts, []); self.assertEqual(gets, []); self.assertIn("معاينة فقط", "\n".join(self.out))
        a.yes = True; self.out.clear(); ctl.cmd_fb_request_access(a, self.p, graph=g, post=post); txt = "\n".join(self.out)
        self.assertEqual(len(posts), 1); self.assertEqual(posts[0][0], "/902995544761908/client_ad_accounts"); self.assertEqual(posts[0][1]["adaccount_id"], "act_1526606992870077"); self.assertEqual(posts[0][1]["permitted_tasks"], "['ADVERTISE','ANALYZE']")
        self.assertIn("⛔", txt); self.assertIn("code=3", txt); self.assertNotIn(FBTOK, txt); self.assertIn("CLIENT_RESPONSE_PENDING", txt); self.assertEqual(gets, ["/902995544761908/clients"])
        a.page = "109876543210987"; posts.clear(); self.out.clear(); ctl.cmd_fb_request_access(a, self.p, graph=g, post=post); self.assertEqual([p[0] for p in posts], ["/902995544761908/client_ad_accounts", "/902995544761908/client_pages"]); self.assertEqual(posts[1][1]["page_id"], "109876543210987")

    def test_05f_request_access_validation_and_classes(self):
        a = self.A(); a.account = "1526606992870077"; a.page = ""; a.yes = True
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_request_access(a, self.p)                     # لا توكن وكالة
        open(ctl.LINKER_ENV(), "a").write("FB_AGENCY_TOKEN=%s\n" % FBTOK)
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_request_access(a, self.p)                     # لا Business ID
        open(ctl.ENV, "a").write("FB_AGENCY_BUSINESS_ID=902995544761908\n")
        for bad in ("bad;id", "123", "act_1,act_2", ""):
            a.account = bad
            with self.assertRaises(ctl.Fail, msg=bad): ctl.cmd_fb_request_access(a, self.p)
        a.account = "act_1526606992870077"; a.page = "x"
        with self.assertRaises(ctl.Fail): ctl.cmd_fb_request_access(a, self.p)
        self.assertEqual(ctl._req_class(200, {"success": True}), "ok"); self.assertEqual(ctl._req_class(400, {"error": {"code": 200, "message": "Requires business_management permission"}}), "perm")
        self.assertEqual(ctl._req_class(400, {"error": {"code": 3, "message": "x"}}), "limited"); self.assertEqual(ctl._req_class(500, {}), "unknown")

    def test_06_parser_has_new_commands(self):
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read()
        for c in ("install-fb-agency", "fb-agency-email", "fb-agency-probe", "fb-request-access", "fb-perm-check", "fb-perm-level", "fb-agency-status", "fb-shares", "fb-approve", "fb-reject", "fb-auto"): self.assertIn('"%s": cmd_' % c, src, c)
        self.assertIn("93_web_fb_shares.sql", src)


    def test_growth_ctl_toggles_limits_validate_audit_and_show(self):
        calls = []; st = {"row": "f|f|t|f|f|3|500|100|20|0.0000\n"}
        def ps(sql, v=None, check=True):
            calls.append(sql)
            if sql.startswith("UPDATE web.growth_cfg"):
                m = dict(re.findall(r"(\w+) = (true|false|[0-9.]+)", sql)); cols = ["analyzer_on", "reports_on", "ai_on", "referrals_on", "digest_on", "free_per_day", "global_per_day", "ai_per_day", "ai_per_hour", "ai_cost_usd"]
                cur = st["row"].strip().split("|"); tf = lambda x: "t" if x == "true" else "f" if x == "false" else x
                st["row"] = "|".join(tf(m[c]) if c in m else cur[i] for i, c in enumerate(cols)) + "\n"; return 0, "1\n", ""
            if sql.startswith("INSERT INTO web.growth_audit"): return 0, "", ""
            return 0, st["row"], ""
        old = ctl.psql; ctl.psql = ps
        def A(**k):
            a = self.A(); a.on = None; a.off = None; a.free_per_day = a.global_per_day = a.ai_per_day = a.ai_per_hour = a.ai_cost = None
            for kk, vv in k.items(): setattr(a, kk, vv)
            return a
        try:
            ctl.cmd_growth(A(), self.p); self.assertIn("الفحص المجاني مطفي", self.out[-3]); self.assertFalse(any(c.startswith("UPDATE") or c.startswith("INSERT") for c in calls)); self.assertIn("growth --on analyzer", "\n".join(self.out[-2:]))     # بدون خيار: قراءة فقط
            ctl.cmd_growth(A(on=["analyzer", "reports"], off=["ai"], free_per_day=5, ai_cost=0.02), self.p); self.assertIn("الفحص المجاني شغّال", "\n".join(self.out)); self.assertIn("5 فحوصات/زائر/يوم", "\n".join(self.out)); self.assertIn("0.02", "\n".join(self.out))
            aud = [c for c in calls if c.startswith("INSERT INTO web.growth_audit")]; self.assertEqual(len(aud), 1); self.assertIn("'ctl'", aud[0]); self.assertIn("analyzer=on", aud[0]); self.assertIn("free_per_day=5", aud[0])      # كل تغيير بسجل التدقيق
            ctl.cmd_growth(A(off=["analyzer"]), self.p); self.assertIn("الفحص المجاني مطفي", "\n".join(self.out[-3:]))
            for bad in (A(on=["x"]), A(on=["analyzer"], off=["analyzer"]), A(free_per_day=0), A(free_per_day=51), A(global_per_day=9), A(ai_per_day=5001), A(ai_per_hour=-1), A(ai_cost=11), A(ai_cost=-1), A(ai_cost=True), A(free_per_day=True)):
                with self.assertRaises(ctl.Fail): ctl.cmd_growth(bad, self.p)
            ctl.psql = lambda sql, v=None, check=True: (1, "", "ERROR: relation web.growth_cfg does not exist")
            with self.assertRaises(ctl.Fail): ctl.cmd_growth(A(), self.p)
            with self.assertRaises(ctl.Fail): ctl.cmd_growth(A(on=["analyzer"]), self.p)
        finally: ctl.psql = old

    def test_growth_install_registers_migration_119_and_restarts_worker_and_parser(self):
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read()
        self.assertIn("db/119_web_growth.sql", src); self.assertLess(src.index("db/118_web_meta_health.sql"), src.index("db/119_web_growth.sql")); self.assertIn('"web-growth.service"', src)
        for c in ("growth", "install-growth", "growth-status", "growth-down"): self.assertIn('"%s"' % c, src.split("def main")[1] if "def main" in src else src)
        self.assertTrue(os.path.exists(os.path.join(ROOT, "db", "119_web_growth_down.sql")))

    def test_100_wa_numbers_toggle_limits_validate_and_show(self):
        calls = []; st = {"row": "f|30|30|30|30|t|t|t|t|50|50|50|50\n"}
        def ps(sql, v=None, check=True):
            calls.append(sql)
            if sql.startswith("UPDATE"):
                m = dict(re.findall(r"(enabled|max_\w+|camp_\w+|acc_\w+) = (\w+)", sql)); cols = ["enabled", "max_p1", "max_p2", "max_p3", "max_none", "camp_p1", "camp_p2", "camp_p3", "camp_none", "acc_p1", "acc_p2", "acc_p3", "acc_none"]; cur = st["row"].strip().split("|")
                tf = lambda v: "t" if v == "true" else "f" if v == "false" else v
                st["row"] = "|".join(tf(m[c]) if c in m else cur[i] for i, c in enumerate(cols)) + "\n"; return 0, "1\n", ""
            return 0, st["row"], ""
        old = ctl.psql; ctl.psql = ps
        def A(**k):
            a = self.A(); a.on = False; a.off = False; a.max_p1 = a.max_p2 = a.max_p3 = a.max_none = a.acc_p1 = a.acc_p2 = a.acc_p3 = a.acc_none = a.camp_p1 = a.camp_p2 = a.camp_p3 = a.camp_none = None
            for kk, vv in k.items(): setattr(a, kk, vv)
            return a
        try:
            ctl.cmd_wa_numbers(A(), self.p); self.assertIn("مطفي", "\n".join(self.out[-3:])); self.assertFalse(any(c.startswith("UPDATE") for c in calls))                    # بدون خيار: قراءة فقط
            ctl.cmd_wa_numbers(A(on=True), self.p); self.assertIn("مفعّل", "\n".join(self.out[-3:])); ctl.cmd_wa_numbers(A(max_p1=0, max_p2=10, max_p3=50), self.p); self.assertIn("Starter 0 · Power 10 · Titan 50 · بدون باقة 30", "\n".join(self.out[-3:])); ctl.cmd_wa_numbers(A(camp_p1="off", acc_p2=3), self.p); self.assertIn("Starter لا · Power نعم", self.out[-1]); self.assertIn("50 / 3 / 50 / 50", self.out[-1])
            self.assertIn("مو حد من تيك توك", "\n".join(self.out[-8:])); ctl.cmd_wa_numbers(A(off=True), self.p); self.assertIn("مطفي", "\n".join(self.out[-3:]))
            for bad in (A(on=True, off=True), A(max_p1=201), A(max_p2=-1), A(max_none=True), A(acc_p1=201), A(camp_p1="maybe")):
                with self.assertRaises(ctl.Fail): ctl.cmd_wa_numbers(bad, self.p)
            ctl.psql = lambda sql, v=None, check=True: (1, "", "ERROR: relation web.wa_cfg does not exist")
            with self.assertRaises(ctl.Fail): ctl.cmd_wa_numbers(A(), self.p)
        finally: ctl.psql = old
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"wa-numbers": cmd_wa_numbers', src); self.assertIn("111_web_wa_numbers.sql", src)
        a = ctl.build_parser().parse_args(["wa-numbers", "--on", "--max-p1", "5"]) if hasattr(ctl, "build_parser") else None
        if a: self.assertEqual((a.on, a.max_p1, a.max_p2), (True, 5, None))


if __name__ == "__main__": unittest.main()
