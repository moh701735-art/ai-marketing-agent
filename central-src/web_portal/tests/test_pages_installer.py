import base64, importlib.util, os, re, shutil, subprocess, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("bi", os.path.join(ROOT, "pages_relay", "build_installer.py")); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
SECRET = "InstallSecretValue1234567890x"


class T(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); os.makedirs(self.d + "/stub"); self.log = self.d + "/calls.log"
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def run_script(self, secret, extra_env=None):
        for c in ("docker", "apt-get", "systemctl", "sleep", "curl"):
            with open(self.d + "/stub/" + c, "w") as f: f.write('#!/bin/bash\necho "[%s $*]" >> %s\n%s' % (c, self.log, "echo 200\n" if c == "curl" else "exit 0\n"))
            os.chmod(self.d + "/stub/" + c, 0o755)
        with open(self.d + "/in.txt", "w") as f: f.write(secret + "\n")
        body = B.build_script().replace("</dev/tty", "<&3").replace("/opt/pages", self.d + "/opt")
        with open(self.d + "/t.sh", "w") as f: f.write(body)
        env = dict(os.environ, PATH=self.d + "/stub:" + os.environ["PATH"], **(extra_env or {}))
        return subprocess.run(["bash", "-c", "exec 3<%s/in.txt; bash %s/t.sh" % (self.d, self.d)], capture_output=True, text=True, env=env)

    def read(self, p, mode="r"):
        with open(p, mode) as f: return f.read()

    def test_01_script_validates_inputs_and_writes_nothing_on_bad_secret(self):
        for bad in ("short", "has space secret 12345678901234", "dash-secret-1234567890123456789", ""):
            r = self.run_script(bad); self.assertNotEqual(r.returncode, 0); self.assertIn("BAD_SECRET", r.stdout); self.assertFalse(os.path.exists(self.d + "/opt/pages.env"))
        for k, v in (("PAGES_CENTRAL_URL", "http://x.com"), ("PAGES_HOST", "bad host!")):
            r = self.run_script(SECRET, {k: v}); self.assertNotEqual(r.returncode, 0); self.assertFalse(os.path.exists(self.d + "/opt/pages.env"))

    def test_02_installs_extracts_builds_and_runs_locked_down_container(self):
        r = self.run_script(SECRET); self.assertEqual(r.returncode, 0, r.stderr); env = self.read(self.d + "/opt/pages.env")
        self.assertEqual(env, "PAGES_SECRET=%s\nPAGES_CENTRAL_URL=https://app.mohammedai.tech\nPAGES_HOST=pages.twasuliraq.com\nPAGES_DATA=/data\nPAGES_PORT=3100\n" % SECRET); self.assertEqual(oct(os.stat(self.d + "/opt/pages.env").st_mode & 0o777), "0o600")
        calls = self.read(self.log); self.assertNotIn(SECRET, r.stdout + r.stderr); self.assertNotIn(SECRET, calls)                                      # السر ما يطلع بالشاشة ولا بسطر أمر
        for f in ("relay.py", "lp_render.py", "Dockerfile"): self.assertTrue(os.path.exists(self.d + "/opt/app/" + f), f)
        self.assertEqual(self.read(self.d + "/opt/app/lp_render.py", "rb"), self.read(os.path.join(ROOT, "service", "lp_render.py"), "rb"))                  # نفس مصدر البوابة
        self.assertEqual(self.read(self.d + "/opt/app/relay.py", "rb"), self.read(os.path.join(ROOT, "pages_relay", "relay.py"), "rb"))
        self.assertIn("docker build -q -t pages-relay:1", calls); run = [l for l in calls.splitlines() if "docker run" in l][0]
        for flag in ("--read-only", "--cap-drop ALL", "no-new-privileges", "--memory 256m", "-p 127.0.0.1:3100:3100", "--restart unless-stopped", "--env-file", "pages-data:/data", "pages-relay:1"): self.assertIn(flag, run)
        self.assertIn("200", r.stdout); self.assertIn("Let's Encrypt", r.stdout)
        r2 = self.run_script(SECRET, {"PAGES_HOST": "pages.example.org", "PAGES_CENTRAL_URL": "https://c.example.org"}); self.assertEqual(r2.returncode, 0); self.assertIn("PAGES_HOST=pages.example.org", self.read(self.d + "/opt/pages.env"))   # إعادة التشغيل آمنة وقابلة للتخصيص

    def test_03_one_liner_roundtrips_to_the_exact_script(self):
        line = B.build_line("/tmp/x.sh"); m = re.fullmatch(r"echo '([A-Za-z0-9+/=]+)' \| base64 -d > /tmp/x.sh && bash /tmp/x.sh\n", line); self.assertTrue(m)
        self.assertEqual(base64.b64decode(m.group(1)).decode("utf-8"), B.build_script()); self.assertLess(len(line), 60000)

    def test_04_dockerfile_copies_both_files_and_runs_unprivileged(self):
        d = self.read(os.path.join(ROOT, "pages_relay", "Dockerfile")); self.assertIn("COPY relay.py lp_render.py /app/", d); self.assertIn("USER pages", d); self.assertNotIn("pip", d)


if __name__ == "__main__": unittest.main()
