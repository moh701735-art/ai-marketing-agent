import argparse, importlib.util, os, shutil, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("ctl", os.path.join(ROOT, "deploy", "web_portal_ctl.py")); ctl = importlib.util.module_from_spec(spec); spec.loader.exec_module(ctl)


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.root = self.d + "/web_portal"; os.makedirs(self.root + "/service"); os.makedirs(self.d + "/ops"); ctl.ROOT = self.root; ctl.ENV = self.root + "/web.env"; ctl.ACTIONS_UNIT = self.d + "/web-actions.service"
        self.cmds = []; self.psql_out = "mohm\n"; self.active = (0, "active\n", "")
        def run(cmd, input=None, check=True, timeout=300):
            self.cmds.append((list(cmd), input))
            if cmd[0] == "systemctl" and cmd[1] == "is-active": return self.active
            if cmd[:2] == ["docker", "inspect"]: return 0, "net1 net2 ", ""
            if "psql" in cmd: return 0, self.psql_out, ""
            return 0, "", ""
        ctl.run = run; self.out = []; self.o = lambda *a: self.out.append(" ".join(map(str, a)))
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def ns(self, **k): return argparse.Namespace(**k)

    def test_01_enable_launch_targets_one_tenant_and_validates(self):
        ctl.cmd_enable_launch(self.ns(slug="mohm", off=False), self.o); (cmd, sql), = [c for c in self.cmds if "psql" in c[0]]
        self.assertIn("slug = :'slug'", sql); self.assertIn("'web_launch'", sql); self.assertIn("slug=mohm", " ".join(cmd)); self.assertIn("val=true", " ".join(cmd)); self.assertTrue(any("مفعّل" in x for x in self.out))
        self.cmds.clear(); ctl.cmd_enable_launch(self.ns(slug="mohm", off=True), self.o); self.assertIn("val=false", " ".join(" ".join(c[0]) for c in self.cmds))
        for bad in ("", "Bad Slug", "a;b", "x"): 
            with self.assertRaises(SystemExit): ctl.cmd_enable_launch(self.ns(slug=bad, off=False), self.o)
        self.psql_out = ""
        with self.assertRaises(SystemExit): ctl.cmd_enable_launch(self.ns(slug="nobody", off=False), self.o)

    def test_01b_set_countries(self):
        ctl.cmd_set_countries(self.ns(slug="mohm", all=True, list=None), self.o); (cmd, sql), = [c for c in self.cmds if "psql" in c[0]]
        self.assertIn("allowed_countries", sql); self.assertIn("cs=", " ".join(cmd)); self.assertIn('"IQ"', " ".join(cmd)); self.assertIn('"KM"', " ".join(cmd))
        self.cmds.clear(); ctl.cmd_set_countries(self.ns(slug="mohm", all=False, list="iq, sa"), self.o); self.assertIn('["IQ", "SA"]', " ".join(" ".join(c[0]) for c in self.cmds))
        for bad in (dict(slug="mohm", all=False, list=""), dict(slug="mohm", all=False, list="IQ,ZZ"), dict(slug="Bad;", all=True, list=None)):
            with self.assertRaises(SystemExit): ctl.cmd_set_countries(self.ns(**bad), self.o)

    def test_01c_set_countries_all_web(self):      # v103
        self.psql_out = "t-aaaaaaaaaa\nt-bbbbbbbbbb\nUPDATE 2"; self.cmds.clear(); lines = []
        ctl.cmd_set_countries(self.ns(slug=None, all_web=True, all=True, list=None), lines.append); sql = " ".join(" ".join(c[0]) + " " + str(c[1]) for c in self.cmds)
        self.assertIn("web_only", sql); self.assertNotIn("slug =", sql); self.assertIn('"KM"', sql); self.assertIn("2 عميل", lines[0])
        for bad in (dict(slug="mohm", all_web=True, all=True, list=None), dict(slug=None, all_web=False, all=True, list=None)):
            with self.assertRaises(SystemExit): ctl.cmd_set_countries(self.ns(**bad), self.o)

    def test_02_install_actions_needs_package_then_writes_unit_and_restarts(self):
        with self.assertRaises(SystemExit): ctl.cmd_install_actions(None, self.o)
        open(self.d + "/ops/web-actions.py", "w").write("x")
        with self.assertRaises(SystemExit): ctl.cmd_install_actions(None, self.o)       # launch.py مفقود
        open(self.root + "/service/launch.py", "w").write("x")
        with self.assertRaises(SystemExit): ctl.cmd_install_actions(None, self.o)       # assistant.py مفقود
        os.makedirs(self.root + "/actions"); open(self.root + "/actions/assistant.py", "w").write("x"); ctl.cmd_install_actions(None, self.o)
        unit = open(ctl.ACTIONS_UNIT).read(); self.assertIn("WEB_ACTIONS_ROOT=" + self.d, unit); self.assertIn(self.d + "/ops/web-actions.py", unit); self.assertIn("Restart=always", unit)
        sc = [c[0][1:] for c in self.cmds if c[0][0] == "systemctl"]; self.assertIn(["daemon-reload"], sc); self.assertIn(["enable", "--now", "web-actions.service"], sc); self.assertIn(["restart", "web-actions.service"], sc)
        self.assertTrue(any("active" in x for x in self.out))

    def test_03_status_and_down(self):
        ctl.cmd_actions_status(None, self.o); self.assertTrue(any("web-actions: active" in x for x in self.out)); ctl.cmd_actions_down(None, self.o)
        self.assertIn(["disable", "--now", "web-actions.service"], [c[0][1:] for c in self.cmds if c[0][0] == "systemctl"])

    def test_04_install_applies_migration_84(self):
        for f, t in (("Dockerfile", "FROM x"), ("service/app.py", "x"), ("db/81_web_portal.sql", "-- 81"), ("db/83_web_links.sql", "-- 83"), ("db/84_web_actions.sql", "-- 84 migration")):
            os.makedirs(os.path.dirname(os.path.join(self.root, f)), exist_ok=True); open(os.path.join(self.root, f), "w").write(t)
        ctl.healthy = lambda seconds=40: True; ctl.CF = self.d + "/Caddyfile"; open(ctl.CF, "w").write("x {\n}\n")
        try: ctl.cmd_install(self.ns(), self.o)
        except SystemExit: pass
        sqls = [c[1] for c in self.cmds if c[1] and "psql" in c[0]]; self.assertTrue(any("-- 84 migration" in s for s in sqls))
        sc = [c[0][1:] for c in self.cmds if c[0][0] == "systemctl"]; self.assertIn(["restart", "web-linker.service"], sc); self.assertIn(["restart", "web-actions.service"], sc)     # العمال الشغّالين ينعاد تشغيلهم
        self.cmds.clear(); self.active = (3, "inactive\n", "")
        try: ctl.cmd_install(self.ns(), self.o)
        except SystemExit: pass
        self.assertNotIn(["restart", "web-actions.service"], [c[0][1:] for c in self.cmds if c[0][0] == "systemctl"])                    # غير الشغّال ما ينلمس


if __name__ == "__main__": unittest.main()
