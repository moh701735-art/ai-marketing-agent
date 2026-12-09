import importlib.util, os, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("wl", os.path.join(ROOT, "linker", "web_linker.py")); wl = importlib.util.module_from_spec(spec); spec.loader.exec_module(wl)
TK = "ab" * 32; CODE = "AQDcodeSECRETvalue1234567890"; SECRET = "s3cr3tAppSecretValue99"
CFG = {"TIKTOK_APP_ID": "7688235455380193301", "TIKTOK_APP_SECRET": "supersecretvalue123", "META_APP_ID": "1960985577901430", "META_APP_SECRET": SECRET, "META_LOGIN_REDIRECT": "https://app.example.com/auth/facebook/callback"}


class D:
    def __init__(self, claim="%s|%s" % (TK, CODE), resolve="done"): self.claim = claim; self.resolve = resolve; self.log = []
    def psql(self, sql, v=None):
        self.log.append((sql, dict(v or {})))
        if "fb_auth_claim" in sql: return self.claim
        if "fb_auth_resolve" in sql: return self.resolve
        return ""


def graph(token_resp=(200, {"access_token": "EAAGtokenvalue1234567890"}), me=(200, {"id": "1234567890", "name": "Ali", "email": "ali@x.co"})):
    calls = []
    def call(path, params, timeout=30):
        calls.append((path, dict(params)))
        return token_resp if path == "/oauth/access_token" else me
    call.calls = calls; return call


class T(unittest.TestCase):
    def go(self, d, g, cfg=CFG):
        out = []; r = wl.process_fb_login(d, cfg, out=out.append, call=g); return r, out

    def test_no_request_is_idle(self):
        d = D(claim=""); g = graph(); r, _ = self.go(d, g); self.assertFalse(r); self.assertEqual(g.calls, [])

    def test_success_exchanges_code_reads_me_and_resolves_with_graph_values_only(self):
        d = D(); g = graph(); r, out = self.go(d, g); self.assertTrue(r)
        self.assertEqual(g.calls[0], ("/oauth/access_token", {"client_id": CFG["META_APP_ID"], "redirect_uri": CFG["META_LOGIN_REDIRECT"], "client_secret": SECRET, "code": CODE}))
        self.assertEqual(g.calls[1][0], "/me"); self.assertEqual(g.calls[1][1]["fields"], "id,name,email")
        res = [v for s, v in d.log if "fb_auth_resolve" in s]; self.assertEqual(res, [{"tk": TK, "fb": "1234567890", "nm": "Ali", "em": "ali@x.co"}])
        blob = " ".join(out) + repr([v for s, v in d.log if "fb_auth_resolve" in s]); self.assertNotIn("EAAGtoken", blob); self.assertNotIn(SECRET, blob); self.assertNotIn(CODE, blob)      # التوكن/السر/الرمز ما يظهرون بسجل ولا بالقاعدة

    def failure(self, d, g, cfg=CFG):
        r, out = self.go(d, g, cfg); self.assertTrue(r); f = [v["msg"] for s, v in d.log if "fb_auth_fail" in s]; self.assertEqual(len(f), 1); self.assertFalse([1 for s, v in d.log if "fb_auth_resolve" in s]); return f[0], out

    def test_code_rejected_me_failed_bad_id_and_not_configured_fail_with_short_codes(self):
        self.assertEqual(self.failure(D(), graph(token_resp=(400, {"error": {"message": "bad code " + CODE}})))[0], "code_rejected")
        self.assertEqual(self.failure(D(), graph(token_resp=(-1, {})))[0], "code_rejected")
        self.assertEqual(self.failure(D(), graph(me=(400, {})))[0], "me_failed")
        self.assertEqual(self.failure(D(), graph(me=(200, {"id": "abc"})))[0], "me_failed")
        self.assertEqual(self.failure(D(), graph(), {k: v for k, v in CFG.items() if k != "META_LOGIN_REDIRECT"})[0], "not_configured")

    def test_unexpected_exception_marks_failed_without_leaking(self):
        def boom(path, params, timeout=30): raise ValueError(CODE + SECRET)
        d = D(); r, out = self.go(d, boom); self.assertTrue(r); self.assertEqual([v["msg"] for s, v in d.log if "fb_auth_fail" in s], ["error"]); self.assertNotIn(CODE, " ".join(out)); self.assertNotIn(SECRET, " ".join(out))

    def test_bad_claim_row_is_ignored(self):
        d = D(claim="zzz|" + CODE); g = graph(); r, _ = self.go(d, g); self.assertTrue(r); self.assertEqual(g.calls, [])

    def test_main_loop_runs_it_after_share(self):
        s = open(os.path.join(ROOT, "linker", "web_linker.py"), encoding="utf-8").read(); self.assertIn("busy = process_fb_login(deps, cfg", s)

if __name__ == "__main__": unittest.main()
