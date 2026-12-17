import importlib.util, os, sys, tempfile, textwrap, threading, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
os.environ["WEB_ACTIONS_ROOT"] = ROOT; sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("wa_ps", os.path.join(ROOT, "actions", "web_actions.py")); wa = importlib.util.module_from_spec(spec); spec.loader.exec_module(wa)

FAKE = textwrap.dedent('''
    import sys, time
    for line in sys.stdin:
        line = line.rstrip("\\n")
        if line == ";" or not line: continue
        if line.startswith("\\\\echo "): print(line[6:].strip(), flush=True); continue
        if line.startswith("select err"): sys.stderr.write("ERROR: boom\\n"); sys.stderr.flush(); sys.exit(3)
        if line.startswith("select sleep"): time.sleep(5); continue
        print("R:" + line, flush=True)
''')


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.f = os.path.join(cls.d, "fakepsql.py"); open(cls.f, "w").write(FAKE)
        cls.cmd = [sys.executable, cls.f]

    def test_01_reuse_and_output(self):
        s = wa.PSession(self.cmd)
        try:
            self.assertEqual(s.run("select 1"), "R:select 1")
            self.assertEqual(s.run("select 2;"), "R:select 2;")
            self.assertEqual(s.run("a\nb"), "R:a\nR:b")
            self.assertEqual(s.n, 3); self.assertTrue(s.alive())
        finally: s.close()

    def test_02_error_kills_session_and_raises(self):
        s = wa.PSession(self.cmd)
        with self.assertRaises(RuntimeError) as c: s.run("select err")
        self.assertIn("boom", str(c.exception)); self.assertFalse(s.alive())

    def test_03_timeout_kills_session(self):
        s = wa.PSession(self.cmd)
        with self.assertRaises(RuntimeError) as c: s.run("select sleep", timeout=0.5)
        self.assertIn("timeout", str(c.exception)); self.assertFalse(s.alive())

    def test_04_recycle(self):
        s = wa.PSession(self.cmd)
        try:
            s.n = wa.PSession.MAX_QUERIES; self.assertFalse(s.alive())
        finally: s.close()

    def test_05_meta_lines_and_vars_use_old_path(self):
        self.assertTrue(wa._META_LINE.search("select 1\n  \\gset"))
        self.assertFalse(wa._META_LINE.search("select '\\d'"))
        calls = []
        class D(wa.Deps):
            def sh(self, cmd, input=None, timeout=60): calls.append(cmd); return 0, "old\n", ""
            def _session(self): raise AssertionError("must not use session")
        d = D()
        self.assertEqual(d.psql("select 1", {"x": "1"}), "old")
        self.assertEqual(d.psql("select 1\n\\gset"), "old"); self.assertEqual(len(calls), 2)

    def test_06_deps_persist_per_thread_and_recover(self):
        cmd = self.cmd; made = []
        class D(wa.Deps):
            _tl = threading.local()
            def _session(self):
                ss = getattr(self._tl, "s", None)
                if ss is not None and not ss.alive(): ss.close(); ss = None
                if ss is None: ss = self._tl.s = wa.PSession(cmd); made.append(1)
                return ss
        d = D(); self.assertEqual(d.psql("select a"), "R:select a"); self.assertEqual(d.psql("select b"), "R:select b"); self.assertEqual(len(made), 1)
        with self.assertRaises(RuntimeError): d.psql("select err")
        self.assertEqual(d.psql("select c"), "R:select c"); self.assertEqual(len(made), 2)
        out = []
        def th(): out.append(d.psql("select t"))
        t = threading.Thread(target=th); t.start(); t.join(); self.assertEqual(out, ["R:select t"]); self.assertEqual(len(made), 3)


if __name__ == "__main__": unittest.main()
