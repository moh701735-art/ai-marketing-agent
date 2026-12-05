# -*- coding: utf-8 -*-
"""p297: launch_objective يستعمل توقيعات الـBroker الحية (_call بـ8 معاملات، _fail(stage,msg,made,cls)، resolve_post(...,made,...)). الاختبارات تستعمل مساعدات بتوقيعها الحرفي."""
import os, subprocess, sys, unittest
from meta_objectives.tests import test_p286 as t
H = os.path.dirname(os.path.abspath(__file__)); P297 = t.P297


def ap(d): return subprocess.run([sys.executable, P297], env={**os.environ, "P297_BASE": d + "/"}, capture_output=True, text=True)


class T(unittest.TestCase):
    def test_old_p286_reproduces_live_typeerror_then_p297_fixes(self):
        d = t.tree(); r = t.apply(d, with297=False); self.assertIn("APPLY286_OK", r.stdout, r.stdout + r.stderr)
        with self.assertRaises(TypeError) as c: t.run_mf(d, t.GOOD(), t.Svc())
        self.assertIn("missing 3 required positional arguments", str(c.exception))             # نفس خطأ السيرفر الحي
        r = ap(d); self.assertIn("APPLY297_OK", r.stdout, r.stdout + r.stderr); self.assertTrue(os.path.exists(d + "/broker/app/metaflow.py.pre297"))
        svc = t.Svc(); res = t.run_mf(d, t.GOOD(), svc); self.assertTrue(res[1]["ok"], res)
        self.assertEqual([c[0] for c in svc.calls], ["meta.read_account", "resolve", "meta.create_campaign", "meta.create_adset_obj", "meta.create_adcreative_obj", "meta.create_ad", "meta.get_object"])
        self.assertIsNone(svc.calls[0][2]); self.assertTrue(svc.calls[2][2].endswith("-c") and svc.calls[3][2].endswith("-a"))

    def test_failures_carry_stage_and_made_and_account_checks_use_made(self):
        d = t.tree(); t.apply(d)
        for op, stage in (("meta.create_campaign", "campaign"), ("meta.create_adset_obj", "adset"), ("meta.create_adcreative_obj", "creative"), ("meta.create_ad", "ad")):
            svc = t.Svc(fail_at=op); res = t.run_mf(d, t.GOOD(), svc); self.assertFalse(res[1]["ok"], op); self.assertIn("Meta says no", res[1]["error"]["message"])
        for kw, msg in ((dict(status="2"), "account_not_active"), (dict(cur="EUR"), "currency_not_supported:EUR")):
            res = t.run_mf(d, t.GOOD(), t.Svc(**kw)); self.assertEqual((res[1]["ok"], res[1]["error"]["message"].startswith(msg), res[1]["data"]["stage"]), (False, True, "account"))
            self.assertEqual(res[1]["data"]["objective"], "traffic")                         # made دخل ببيانات الفشل
        res = t.run_mf(d, t.GOOD(post_url="https://www.facebook.com/bad/reel/12345678"), t.Svc()); self.assertEqual(res[1]["data"]["stage"], "post")

    def test_idempotent_and_fail_closed(self):
        d = t.tree(); t.apply(d); self.assertIn("changed=0", ap(d).stdout)
        d = t.tree(); r = t.apply(d, with297=False); mf = d + "/broker/app/metaflow.py"; s = t.rd(mf); open(mf, "w", encoding="utf-8").write(s.replace('"meta.create_ad", ad_account', '"meta.create_ad", ad_account '))
        s2 = t.rd(mf).replace(', idem + "-a")', ', idem + "-a", 1)'); open(mf, "w", encoding="utf-8").write(s2); r = ap(d)
        self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout); self.assertEqual(t.rd(mf), s2); self.assertFalse(os.path.exists(mf + ".pre297"))
        import tempfile; e = tempfile.mkdtemp(); os.makedirs(e + "/broker/app"); self.assertIn("PATCH FAIL", ap(e).stderr + ap(e).stdout)
        open(e + "/broker/app/metaflow.py", "w").write("x = 1\n"); self.assertIn("launch_objective count=0", ap(e).stderr + ap(e).stdout)

    def test_legacy_whatsapp_path_untouched_and_oneliner(self):
        d = t.tree(); before = t.rd(d + "/broker/app/metaflow.py"); t.apply(d, with297=False); mid = t.rd(d + "/broker/app/metaflow.py"); ap(d); after = t.rd(d + "/broker/app/metaflow.py")
        cut = lambda x: x[:x.index("async def launch_objective")]
        self.assertEqual(cut(mid), cut(after))                                                  # كل شي قبل launch_objective (منها launch_whatsapp) بدون تغيير
        s = open(os.path.join(os.path.dirname(os.path.dirname(H)), "..", "out", "p297s.txt"), encoding="utf-8").read(); self.assertEqual(s.count("\n"), 1); self.assertIn("bash deploy/update.sh", s); self.assertIn("p297", s)


if __name__ == "__main__": unittest.main()
