# -*- coding: utf-8 -*-
import os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); PATCH = os.path.join(H, "p330-readiness-limit.py.txt")
LINE = '''ten = pg(w, "Probeable tenants", "SELECT tenant_id::text AS tenant_id, ctx FROM api.job_contexts_for_status(ARRAY['TESTING','NEEDS_REVIEW','READY'], 25)", None, CR)\\n'''


def run(root):
    r = subprocess.run([sys.executable, PATCH], env=dict(os.environ, P330_BASE=root + "/"), capture_output=True, text=True); return r.returncode, r.stdout + r.stderr


class T(unittest.TestCase):
    def tree(self, body):
        d = tempfile.mkdtemp(); os.makedirs(d + "/n8n"); open(d + "/n8n/wf_readiness.py", "w", encoding="utf-8").write(body); return d

    def test_applies_once_keeps_pre_is_idempotent_and_valid_python(self):
        d = self.tree("w = WF('x')\\n" + LINE + "other = pg(w, 'x', \\"SELECT 1 FROM api.job_contexts_for_status(ARRAY['TESTING','READY'],100)\\")\\n")
        rc, out = run(d); self.assertEqual(rc, 0, out); self.assertIn("APPLY330_OK sites=1", out)
        s = open(d + "/n8n/wf_readiness.py", encoding="utf-8").read(); self.assertIn("'READY'], 200)", s); self.assertNotIn("'READY'], 25)", s); self.assertIn("],100)", s); compile(s, "x", "exec")      # الثاني (100) ما انمس
        self.assertTrue(os.path.exists(d + "/n8n/wf_readiness.py.pre330"))
        rc, out = run(d); self.assertEqual(rc, 0); self.assertIn("changed=0", out)                                                                                        # idempotent

    def test_fails_closed_when_anchor_missing_or_ambiguous_and_writes_nothing(self):
        for body in ("w = WF('x')\\n", LINE + LINE):
            d = self.tree(body); rc, out = run(d); self.assertNotEqual(rc, 0); self.assertIn("PATCH FAIL (nothing written)", out)
            self.assertEqual(open(d + "/n8n/wf_readiness.py", encoding="utf-8").read(), body); self.assertFalse(os.path.exists(d + "/n8n/wf_readiness.py.pre330"))

    def test_build_failure_restores_original(self):
        d = self.tree(LINE); open(d + "/n8n/build.py", "w").write("import sys; sys.exit(1)\\n"); rc, out = run(d); self.assertNotEqual(rc, 0); self.assertIn("restored", out)
        self.assertEqual(open(d + "/n8n/wf_readiness.py", encoding="utf-8").read(), LINE)


if __name__ == "__main__": unittest.main()
