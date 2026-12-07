# -*- coding: utf-8 -*-
import importlib.util, os, re, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H)
def load():
    spec = importlib.util.spec_from_file_location("binv", os.path.join(MOD, "ops", "backup_inventory.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


class Inv(unittest.TestCase):
    def setUp(self):
        self.m = load(); self.calls = []; self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "deploy", ".secrets")); os.makedirs(os.path.join(self.root, "web_portal"))
        open(os.path.join(self.root, "deploy", ".env"), "w").write("N8N_ENCRYPTION_KEY=SUPERSECRETVALUE12345678901234567890\nPOSTGRES_PASSWORD=hunter2hunter2\n# c\nexport X_Y=1\n")
        open(os.path.join(self.root, "deploy", ".secrets", "broker_secrets.json"), "w").write('{"k":"TOPSECRETTOPSECRETTOPSECRETTOPSECRET99"}')
        open(os.path.join(self.root, "web_portal", "web.env"), "w").write("WEB_SECRET=zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n")
        open(os.path.join(self.root, "x.pre305"), "w").write("a")
        self.m.ROOT = self.root; self.m.OUT.clear()
        def fake(cmd, timeout=25):
            self.calls.append(cmd)
            j = " ".join(cmd)
            if cmd[0] == "docker" and cmd[1] == "ps": return "central-stg-pg|postgres:16|Up\ncentral-stg-n8n|n8n|Up\n"
            if "pg_database_size" in j: return "central|52428800\nvault|1048576\n"
            if "pg_roles" in j: return "app_owner|f|f\nweb_rt|t|f\n"
            if cmd[0] == "du": return "1024\t" + cmd[-1]
            if cmd[0] == "which": return "/usr/bin/" + cmd[1] if cmd[1] != "rclone" else "ERR: not installed (which)"
            return "ok line password=hunter2hunter2hunter2hunter2hunter2\n"
        self.m.run = fake

    def out(self):
        import io, contextlib
        b = io.StringIO()
        with contextlib.redirect_stdout(b): self.m.main()
        return b.getvalue()

    def test_no_secret_values_in_output(self):
        o = self.out()
        for bad in ("SUPERSECRETVALUE", "hunter2", "TOPSECRETTOPSECRET", "zzzzzzzz"): self.assertNotIn(bad, o)

    def test_env_key_names_listed(self):
        o = self.out(); self.assertIn("N8N_ENCRYPTION_KEY", o); self.assertIn("POSTGRES_PASSWORD", o); self.assertIn("X_Y", o); self.assertIn("WEB_SECRET", o)

    def test_output_is_ascii_and_has_sections(self):
        o = self.out(); self.assertTrue(all(ord(c) < 128 for c in o))
        for s in ("## HOST", "## CPU TOP", "## CONTAINERS", "## VOLUMES", "## POSTGRES", "## SYSTEMD", "## TOOLS", "## SUMMARY"): self.assertIn(s, o)
        self.assertIn("pg_total_mb=51", o); self.assertIn("rclone=MISSING", o); self.assertIn("openssl=/usr/bin/openssl", o); self.assertIn("patch-backup files (.preNNN) under root: 1", o)

    def test_every_command_read_only(self):
        self.out()
        for c in self.calls: self.assertFalse(self.m.FORBID.search(" ".join(c)), c)

    def test_guard_refuses_write_words(self):
        m = load()
        for bad in (["rm", "-rf", "/x"], ["docker", "restart", "c"], ["docker", "exec", "-i", "pg", "psql", "-c", "drop table x"], ["systemctl", "stop", "web"]): self.assertTrue(m.run(bad).startswith("REFUSED"), bad)

    def test_clean_hides_tokens_and_nonascii(self):
        m = load(); self.assertNotIn("A" * 40, m.clean("x " + "A" * 40)); self.assertEqual(m.clean("aبc"), "a?c")

    def test_docker_error_text_is_not_treated_as_volume_names(self):
        orig = self.m.run
        self.m.run = lambda cmd, timeout=25: "failed to connect to the docker API at unix:///x" if cmd[:3] == ["docker", "volume", "ls"] else orig(cmd, timeout)
        o = self.out(); self.assertNotIn("failed ?", o); self.assertNotIn("to ?", o)

    def test_unreadable_root_does_not_crash(self):
        self.m.ROOT = "/nonexistent-root-xyz"; o = self.out(); self.assertIn("ERR: cannot list", o)

    def test_real_run_on_this_machine_never_raises(self):
        r = subprocess.run([sys.executable, os.path.join(MOD, "ops", "backup_inventory.py")], capture_output=True, text=True, timeout=120, env={**os.environ, "CENTRAL_ROOT": self.root})
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("## SUMMARY", r.stdout)


if __name__ == "__main__": unittest.main()
