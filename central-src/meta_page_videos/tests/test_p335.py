# -*- coding: utf-8 -*-
import asyncio, json, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H); ROOT = os.path.dirname(os.path.dirname(MOD)); OPS = os.path.join(os.path.dirname(MOD), "ops")
P = os.path.join(OPS, "p335-meta-page-media.py.txt"); P240 = os.path.join(OPS, "p240a-pause-by-name.py.txt")
rd = lambda p: open(p, encoding="utf-8").read()
SERVICE = '''import asyncio, json, time
class Op:
    def __init__(self, write=False): self.write = write
class _Cat:
    OPS = {"meta.list_page_videos": Op()}
    INTERNAL_OPS = {"meta.get_object": Op(), "meta.list_page_posts": Op()}
catalog = _Cat
class _Err:
    def __init__(self, cls, message, code=None, retryable=False): self.cls, self.message, self.platform_code, self.retryable = cls, message, code, retryable
class classify:
    @staticmethod
    def classify(platform, status, raw):
        b = json.loads(raw or b"{}")
        if isinstance(b, dict) and b.get("error"): return _Err(b["error"].get("cls", "permission_denied"), b["error"].get("message", ""), str(b["error"].get("code", "")))
        return None
    @staticmethod
    def parse_body(raw): return json.loads(raw)
class redact:
    KNOWN = set()
def scrub(x): return x

class Svc:
    async def call(self, ctx, platform, op_name, ad_account, params, idem, internal=False):
        if platform == "meta" and op_name in ("meta.resolve_post", "meta.x"):
            from . import metaflow
            return await metaflow.run(self, op_name, ctx, ad_account, params or {}, idem)
        return 200, {"ok": True, "data": {"plain": op_name}}

    async def _send(self, op, ad_account, params, token):
        return 200, b"{}", 1, None

    async def _legacy(self, ctx, op_name, raw):
        o = catalog.OPS.get(op_name)
        az = await self.central.authorize(ctx, "meta", None, "read")
        _, _, tok = await self.store.open_latest(az["tenant_id"], az["secret_ref"])
        err = classify.classify("meta", 200, raw)
        return redact.KNOWN, scrub(classify.parse_body(raw)), o, err

    async def _find_campaign(self, ctx, params):
        return 200, {"ok": True}
'''


def mk(service=SERVICE):
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "broker/app")); open(os.path.join(d, "broker/app/service.py"), "w", encoding="utf-8").write(service); return d
def apply(d, p=P, env="P335_BASE"): return subprocess.run([sys.executable, p], env={**os.environ, env: d + "/"}, capture_output=True, text=True)
def load(d):
    ns = {}; exec(compile(rd(os.path.join(d, "broker/app/service.py")), "service.py", "exec"), ns); return ns
PTOK = "EAAB" + "x" * 40; UTOK = "USERTOKEN" + "u" * 30
IDEM = "tgupd-1-2-pagemedia"


class W:
    """Svc حيّ مزيّف: central/store/_send مبرمجة."""
    def __init__(s, ns, step1=None, step2=None, flag=None, authz_raises=False):
        s.ns = ns; s.sent = []; s.logs = []; s.step1 = step1 if step1 is not None else {"id": "1", "access_token": PTOK}; s.step2 = step2 if step2 is not None else {"data": [{"id": "55"}]}; s.flag = flag or {}
        w = s

        class Central:
            async def authorize(self, ctx, platform, acct, mode):
                if authz_raises: raise RuntimeError("denied")
                return {"tenant_id": "T1", "secret_ref": "ref1"}
        class Store:
            async def open_latest(self, tenant, ref): return 1, "meta_token", UTOK
            async def log_call(self, *a): w.logs.append(a)
        class S(ns["Svc"]):
            central = Central(); store = Store()
            async def _send(self, op, acct, params, token):
                w.sent.append((op, acct, dict(params), token)); n = len(w.sent)
                fl = w.flag.get(n)
                if fl: return None, b"", 1, fl
                body = w.step1 if n == 1 else w.step2
                return 200, json.dumps(body).encode(), 1, None
        s.svc = S()
    def run(s, params, acct="act_1234567", **kw):
        return asyncio.run(s.svc._page_media("ctx", acct, params, IDEM)) if not kw else None


def prm(**o): return {**{"oid": "136965426169925", "kind": "videos", "fields": "id,description", "limit": 10}, **o}


class Patch(unittest.TestCase):
    def test_applies_and_compiles(self):
        d = mk(); r = apply(d); self.assertIn("APPLY335_OK", r.stdout, r.stdout + r.stderr); s = rd(d + "/broker/app/service.py"); self.assertEqual(s.count("p335"), 2)
        self.assertEqual(rd(d + "/broker/app/service.py.pre335"), SERVICE); load(d)
        self.assertLess(s.index('"meta.page_media"'), s.index('"meta.resolve_post"'))
    def test_idempotent(self): d = mk(); apply(d); self.assertIn("changed=0", apply(d).stdout)
    def test_fail_closed(self):
        for svc in (SERVICE.replace("async def _find_campaign", "async def _other"), SERVICE.replace('"meta.resolve_post"', '"meta.zzz"'), SERVICE.replace("import asyncio, json, time", "import asyncio, json"), SERVICE.replace("scrub(", "scrub2(")):
            d = mk(svc); before = rd(d + "/broker/app/service.py"); r = apply(d); self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr); self.assertEqual(rd(d + "/broker/app/service.py"), before); self.assertFalse(os.path.exists(d + "/broker/app/service.py.pre335"))
    def test_coexists_with_p240a(self):
        d = mk(); r1 = subprocess.run([sys.executable, P240], env={**os.environ, "P240A_BASE": d + "/"}, capture_output=True, text=True); self.assertIn("APPLY240A_OK", r1.stdout + r1.stderr)
        r2 = apply(d); self.assertIn("APPLY335_OK", r2.stdout, r2.stdout + r2.stderr); ns = load(d); s = rd(d + "/broker/app/service.py"); self.assertIn("meta.page_media", s); self.assertIn("tiktok.pause_by_name", s)
    def test_oneliner(self):
        s = rd(os.path.join(ROOT, "out", "p335s.txt")); self.assertEqual(s.count("\n"), 1); self.assertIn("update.sh", s)


class Behavior(unittest.TestCase):
    def setUp(self): self.d = mk(); apply(self.d); self.ns = load(self.d)
    def w(self, **k): return W(self.ns, **k)
    def test_happy_path_uses_page_token_and_never_leaks_it(self):
        w = self.w(); st, env = w.run(prm()); self.assertEqual(st, 200); self.assertTrue(env["ok"]); self.assertEqual(env["data"], {"data": [{"id": "55"}]})
        (o1, a1, p1, t1), (o2, a2, p2, t2) = w.sent; self.assertEqual((p1, t1), ({"oid": "136965426169925", "fields": "access_token"}, UTOK)); self.assertEqual(t2, PTOK)
        self.assertEqual(p2, {"oid": "136965426169925", "fields": "id,description", "limit": 10}); self.assertIs(o2, self.ns["catalog"].OPS["meta.list_page_videos"])
        self.assertNotIn(PTOK, json.dumps(env)); self.assertNotIn(UTOK, json.dumps(env)); self.assertIn(PTOK, self.ns["redact"].KNOWN)
        self.assertEqual(len(w.logs), 1); self.assertNotIn(PTOK, json.dumps(w.logs, default=str)); self.assertEqual(w.logs[0][:4], ("T1", "meta", "meta.page_media", 200))
    def test_posts_kind_uses_posts_op(self):
        w = self.w(); st, env = w.run(prm(kind="posts", fields="id,attachments", limit=25)); self.assertTrue(env["ok"]); self.assertIs(w.sent[1][0], self.ns["catalog"].INTERNAL_OPS["meta.list_page_posts"])
    def test_no_page_token_is_explicit_permission_error(self):
        for body in ({"id": "1"}, {"id": "1", "access_token": "short"}, {"access_token": 5}):
            w = self.w(step1=body); st, env = w.run(prm()); self.assertFalse(env["ok"]); self.assertEqual(env["error"]["class"], "permission_denied"); self.assertEqual(len(w.sent), 1); self.assertIn("page access token", env["error"]["message"])
    def test_meta_error_on_token_step_is_passed_with_prefix(self):
        w = self.w(step1={"error": {"cls": "permission_denied", "message": "(#200) nope", "code": 200}}); st, env = w.run(prm()); self.assertFalse(env["ok"]); self.assertEqual(env["error"]["platform_code"], "200"); self.assertTrue(env["error"]["message"].startswith("page token: "))
        self.assertEqual(len(w.sent), 1)
    def test_meta_error_on_list_step_is_returned_not_hidden(self):
        w = self.w(step2={"error": {"cls": "permission_denied", "message": "(#210) A page access token is required", "code": 210}}); st, env = w.run(prm()); self.assertFalse(env["ok"]); self.assertIn("#210", env["error"]["message"]); self.assertEqual(len(w.logs), 1); self.assertEqual(w.logs[0][5], "permission_denied")
    def test_network_flags_are_transient(self):
        for n in (1, 2):
            w = self.w(flag={n: "network_error"}); st, env = w.run(prm()); self.assertFalse(env["ok"]); self.assertEqual(env["error"]["class"], "transient"); self.assertTrue(env["error"]["retryable"])
    def test_validation_table(self):
        w = self.w()
        for bad in (prm(oid="12"), prm(oid="abc12345"), prm(kind="x"), prm(fields="a b"), prm(fields="x" * 201), prm(limit=0), prm(limit=51), prm(limit=True), prm(limit="5"), {**prm(), "extra": 1}):
            st, env = w.run(bad); self.assertEqual(st, 400, bad); self.assertEqual(env["error"]["class"], "invalid_params")
        for acct in (None, "123", "act_1", "act_1; drop"):
            st, env = asyncio.run(w.svc._page_media("c", acct, prm(), IDEM)); self.assertEqual(st, 400)
        self.assertEqual(w.sent, [])
    def test_authorize_failure_is_403_and_no_graph_call(self):
        w = self.w(authz_raises=True); st, env = w.run(prm()); self.assertEqual(st, 403); self.assertEqual(w.sent, [])
    def test_refuses_write_ops(self):
        self.ns["catalog"].INTERNAL_OPS["meta.get_object"].write = True; w = self.w(); st, env = w.run(prm()); self.assertFalse(env["ok"]); self.assertEqual(w.sent, [])
    def test_dispatch_through_call_and_other_ops_unchanged(self):
        w = self.w(); st, env = asyncio.run(w.svc.call("ctx", "meta", "meta.page_media", "act_1234567", prm(), IDEM)); self.assertTrue(env["ok"]); self.assertEqual(len(w.sent), 2)
        st, env = asyncio.run(w.svc.call("ctx", "meta", "meta.other", "act_1234567", {}, IDEM)); self.assertEqual(env["data"], {"plain": "meta.other"})


if __name__ == "__main__": unittest.main()
