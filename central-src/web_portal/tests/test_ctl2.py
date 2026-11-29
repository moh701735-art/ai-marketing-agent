import importlib.util, os, shutil, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("ctl2", os.path.join(ROOT, "deploy", "web_portal_ctl.py")); ctl = importlib.util.module_from_spec(spec); spec.loader.exec_module(ctl)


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
if __name__ == "__main__": unittest.main()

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

    def test_03_parser_has_install_snap_and_extend(self):
        src = open(os.path.join(ROOT, "deploy", "web_portal_ctl.py"), encoding="utf-8").read(); self.assertIn('"install-snap": cmd_install_snap', src); self.assertIn('"extend": cmd_extend', src); self.assertIn('"install-meta": cmd_install_meta', src)

