import importlib.util, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
P366 = os.path.join(ROOT, "ops", "p366-tt-extend-adgroup.py.txt")
CAT = '''from dataclasses import dataclass, field
from typing import Optional
@dataclass(frozen=True)
class P:
    kind: str
    required: bool = False
    values: tuple = ()
    lo: Optional[float] = None
    hi: Optional[float] = None
    max_len: int = 200
@dataclass(frozen=True)
class Op:
    name: str
    platform: str
    method: str
    path: str
    write: bool = False
    params: dict = field(default_factory=dict)
    advertiser_param: Optional[str] = None
    bearer: bool = True
OPS = {o.name: o for o in [
    Op("tiktok.set_campaign_status", "tiktok", "POST", "/campaign/status/update/", write=True, bearer=False, advertiser_param="advertiser_id",
       params={"campaign_ids": P("idlist", required=True)}),
    Op("tiktok.update_adgroup", "tiktok", "POST", "/adgroup/update/", write=True, bearer=False, advertiser_param="advertiser_id",
       params={"adgroup_id": P("id", required=True), "search_result_enabled": P("bool", required=True)}),
    Op("tiktok.read_adgroups", "tiktok", "GET", "/adgroup/get/", bearer=False, advertiser_param="advertiser_id",
       params={"campaign_ids": P("idlist", required=True)}),
]}
'''
def tree(cat=CAT):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); open(d + "/broker/app/catalog.py", "w", encoding="utf-8").write(cat); return d
def ap(d): return subprocess.run([sys.executable, P366], env={**os.environ, "P366_BASE": d + "/"}, capture_output=True, text=True)
def load(path):
    s = importlib.util.spec_from_file_location("cat%d" % id(path), path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
class T(unittest.TestCase):
    def test_apply_adds_only_the_new_op_and_is_idempotent(self):
        d = tree(); before = load(d + "/broker/app/catalog.py").OPS; r = ap(d); self.assertIn("APPLY366_OK tiktok.extend_adgroup added", r.stdout, r.stdout + r.stderr)
        m = load(d + "/broker/app/catalog.py"); op = m.OPS["tiktok.extend_adgroup"]
        self.assertEqual((op.platform, op.method, op.path, op.write, op.bearer, op.advertiser_param), ("tiktok", "POST", "/adgroup/update/", True, False, "advertiser_id"))
        self.assertEqual(set(op.params), {"adgroup_id", "schedule_type", "schedule_end_time", "schedule_start_time"})      # لا ميزانية ولا حالة
        self.assertEqual(op.params["schedule_type"].values, ("SCHEDULE_START_END",)); self.assertTrue(op.params["schedule_end_time"].required); self.assertFalse(op.params["schedule_start_time"].required)
        for k, v in before.items(): self.assertEqual(repr(m.OPS[k]), repr(v))                                                         # القديم ما تغيّر
        self.assertEqual(set(m.OPS) - set(before), {"tiktok.extend_adgroup"}); self.assertTrue(os.path.exists(d + "/broker/app/catalog.py.pre366"))
        self.assertIn("changed=0", ap(d).stdout); self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read().count("tiktok.extend_adgroup"), 1)
    def test_fail_closed(self):
        d = tree(CAT.replace('"search_result_enabled": P("bool", required=True)', '"x": P("bool")')); before = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); r = ap(d)
        self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr); self.assertIn("count=0", r.stdout + r.stderr)
        self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read(), before); self.assertFalse(os.path.exists(d + "/broker/app/catalog.py.pre366"))
        d = tree(CAT + '\n# dup\n' + CAT.split("OPS = ")[1].split("    Op(\"tiktok.read_adgroups\"")[0].split("\n", 1)[1]); self.assertIn("PATCH FAIL", ap(d).stdout + ap(d).stderr)
        d = tree(CAT.replace('Op("tiktok.read_adgroups"', 'Op("tiktok.extend_adgroup", "tiktok", "POST", "/x", params={}),\n    Op("tiktok.read_adgroups"')); self.assertIn("already present without p366 marker", ap(d).stdout + ap(d).stderr)
    def test_missing_file(self):
        d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); self.assertIn("PATCH FAIL", ap(d).stdout + ap(d).stderr)
    def test_oneliner_is_self_contained(self):
        line = open(os.path.join(ROOT, "..", "out", "p366s.txt")).read(); self.assertIn("deploy/update.sh", line); self.assertIn("xz -d | python3", line); self.assertLess(len(line), 4000)
if __name__ == "__main__": unittest.main()
