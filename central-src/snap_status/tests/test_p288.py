import asyncio, base64, importlib.util, lzma, os, re, shutil, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", ".."); PATCH = os.path.join(ROOT, "ops", "p288-snap-status.py.txt"); LINE = os.path.join(ROOT, "..", "out", "p288s.txt")
BASE_SF = subprocess.run(["git", "show", "6e50d91:central-src/broker_snap/snapflow.py"], capture_output=True, text=True, cwd=ROOT).stdout
CATALOG = '''from dataclasses import dataclass
def P(*a, **k): return (a, k)
OPS = [
    Op("snapchat.media_list", "snapchat", "GET", "/adaccounts/{oid}/media", needs_account=False, bearer=True, params={"oid": P("safe", required=True)}),
    Op("snapchat.create_ad", "snapchat", "POST", "/adsquads/{oid}/ads", needs_account=False, write=True, bearer=True, params={"oid": P("safe", required=True), "payload_json": P("text", required=True, max_len=4000)}),   # p197b
    Op("snapchat.stats", "snapchat", "GET", "/campaigns/{oid}/stats", needs_account=False, bearer=True, params={"oid": P("safe", required=True)}),
]
'''
SERVICE = '''class S:
    async def call(self, ctx, platform, op_name, ad_account, params, idem=None, internal=False):
        if plat == "snapchat" and opn in ("snapchat.launch_draft",):   # p195a
            from . import snapflow
            return await snapflow.run(self, op_name, ctx, ad_account, params, idem)
        r = await self.client.request(op.method, url, headers=h, json=p)
        return r
'''


LIVE_SERVICE = '''class S:
    @staticmethod
    def _build(op, ad_account, params):
        if op.method == "GET":
            q = {}
            return op.method, op.path, q, None
        return op.method, op.path, None, params
    async def call(self, ctx, platform, op_name, ad_account, params, idem=None, internal=False):
        if plat == "snapchat" and opn in ("snapchat.launch_draft",):   # p195a
            from . import snapflow
            return await snapflow.run(self, op_name, ctx, ad_account, params, idem)
        method, url, q, body = self._build(op, ad_account, params)
        r = await self.client.request(method, url, headers=headers, params=q, json=body, timeout=self.s.request_timeout)
        return r
'''
HARD_SERVICE = LIVE_SERVICE.replace("return op.method, op.path, q, None", 'return "GET", op.path, q, None').replace("return op.method, op.path, None, params", 'return "POST", op.path, None, params')


def tree(sf=None, ct=None, sv=None):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app")
    for n, t in (("snapflow.py", sf if sf is not None else BASE_SF), ("catalog.py", ct if ct is not None else CATALOG), ("service.py", sv if sv is not None else SERVICE)): open(d + "/broker/app/" + n, "w", encoding="utf-8").write(t)
    return d


def ap(d, patch=PATCH): return subprocess.run([sys.executable, patch], env={**os.environ, "P288_BASE": d + "/"}, capture_output=True, text=True)


class T(unittest.TestCase):
    def test_01_applies_idempotent_with_backups_and_working_code(self):
        self.assertTrue("class SS" not in BASE_SF and "set_status" not in BASE_SF and BASE_SF.strip()); d = tree(); r = ap(d); self.assertIn("APPLY288_OK changed=3", r.stdout, r.stdout + r.stderr)
        sf = open(d + "/broker/app/snapflow.py", encoding="utf-8").read(); ct = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); sv = open(d + "/broker/app/service.py", encoding="utf-8").read()
        self.assertEqual((sf.count("p288"), ct.count("# p288")), (3, 6)); self.assertIn('in ("snapchat.launch_draft", "snapchat.set_status")', sv)
        for n in ("snapflow.py", "catalog.py", "service.py"): self.assertTrue(os.path.exists(d + "/broker/app/%s.pre288" % n))
        self.assertEqual(open(d + "/broker/app/snapflow.py.pre288", encoding="utf-8").read(), BASE_SF)
        r2 = ap(d); self.assertIn("changed=0", r2.stdout); self.assertEqual(open(d + "/broker/app/snapflow.py", encoding="utf-8").read(), sf)
        spec = importlib.util.spec_from_file_location("sfp", d + "/broker/app/snapflow.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        b = m.body("snapchat.update_ad", {"oid": "sq", "payload_json": '{"id":"a1","status":"PAUSED","updated_at":"z"}', "status": "ACTIVE"}); self.assertEqual(b, {"ads": [{"id": "a1", "status": "ACTIVE"}]})
        for st in ("DELETED", "", "active"): self.assertEqual(asyncio.run(m.set_status(None, "c", "", {"account_id": "acc-1111-aaaa", "campaign_id": "6a7427d7-65a2-4afa-b756-aae4224b3111", "status": st}, "idem-0123456789abcdef"))[0], 400)
        for line in ("snapchat.update_campaign", "snapchat.update_adsquad", "snapchat.update_ad"):
            row = [l for l in ct.split("\n") if '"%s"' % line in l][0]; self.assertIn('"PUT"', row); self.assertIn("write=True", row); self.assertIn('values=("ACTIVE", "PAUSED")', row)
        for line in ("snapchat.campaign_get", "snapchat.adsquads_of", "snapchat.ads_of"): row = [l for l in ct.split("\n") if '"%s"' % line in l][0]; self.assertIn('"GET"', row); self.assertNotIn("write=True", row)
        self.assertEqual(len([l for l in ct.split("\n") if '"PUT"' in l and "write=True" not in l]), 0)

    def test_02_fail_closed_nothing_written(self):
        for kw, why in ((dict(sf=BASE_SF.replace("    raise ValueError(op_name)\n", "    pass\n")), "body anchor"), (dict(ct=CATALOG.replace("snapchat.create_ad", "snapchat.other")), "create_ad"), (dict(sv=SERVICE.replace('("snapchat.launch_draft",)', '("x",)')), "dispatch"),
                        (dict(sv=SERVICE.replace("op.method", '"POST"')), "no PUT"), (dict(ct=CATALOG + '\nif method not in ("GET", "POST"): pass\n'), "method whitelist"), (dict(ct=CATALOG + '\n    Op("snapchat.update_ad", "snapchat", "POST", "/x"),\n'), "exists")):
            d = tree(**kw); before = {n: open(d + "/broker/app/" + n, encoding="utf-8").read() for n in ("snapflow.py", "catalog.py", "service.py")}; r = ap(d)
            self.assertNotEqual(r.returncode, 0, why); self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout, why)
            for n, t in before.items(): self.assertEqual(open(d + "/broker/app/" + n, encoding="utf-8").read(), t, why); self.assertFalse(os.path.exists(d + "/broker/app/%s.pre288" % n))

    def test_02b_live_layout_variable_method_is_accepted_and_hardcoded_is_refused(self):
        d = tree(sv=LIVE_SERVICE); r = ap(d); self.assertIn("APPLY288_OK changed=3", r.stdout, r.stdout + r.stderr); self.assertIn('("snapchat.launch_draft", "snapchat.set_status")', open(d + "/broker/app/service.py", encoding="utf-8").read())
        d = tree(sv=HARD_SERVICE); r = ap(d); self.assertNotEqual(r.returncode, 0); self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout); self.assertIn("PUT unsupported", r.stderr + r.stdout); self.assertFalse(os.path.exists(d + "/broker/app/service.py.pre288"))

    def test_03_one_liner_matches_patch_and_has_marker_check(self):
        line = open(LINE).read().strip(); m = re.match(r"echo '([A-Za-z0-9+/=]+)' \| base64 -d \| xz -d \| python3 && cd /opt/central && bash deploy/update.sh && echo ", line); self.assertTrue(m)
        self.assertEqual(lzma.decompress(base64.b64decode(m.group(1))).decode("utf-8"), open(PATCH, encoding="utf-8").read()); self.assertNotIn("\n", line)
        self.assertNotRegex(open(PATCH, encoding="utf-8").read(), r"@@[A-Z]+@@")

    def test_04_live_repo_snapflow_equals_patched_baseline(self):
        d = tree(); ap(d); self.assertEqual(open(d + "/broker/app/snapflow.py", encoding="utf-8").read(), open(os.path.join(ROOT, "broker_snap", "snapflow.py"), encoding="utf-8").read())


if __name__ == "__main__": unittest.main()
