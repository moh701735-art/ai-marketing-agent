import importlib.util, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
P = os.path.join(ROOT, "ops", "p367-meta-status-external.py.txt")
CATALOG = '''
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Pm:
    kind: str; required: bool = False; values: tuple = ()
@dataclass(frozen=True)
class Op:
    name: str; platform: str; method: str; path: str; needs_account: bool = True; write: bool = False; params: dict = field(default_factory=dict)
OPS = {o.name: o for o in [
    Op("meta.read_account", "meta", "GET", "/{oid}", needs_account=False, params={"oid": Pm("safe", True)}),
    Op("meta.create_campaign", "meta", "POST", "/{ad_account}/campaigns", write=True),
]}
INTERNAL_OPS = {o.name: o for o in [
    Op("meta.get_object", "meta", "GET", "/{oid}", needs_account=False, params={"oid": Pm("safe", True), "fields": Pm("safe")}),
    Op("meta.set_status", "meta", "POST", "/{oid}", write=True, params={"oid": Pm("id", True), "status": Pm("enum", True, ("ACTIVE", "PAUSED"))}),
    Op("meta.create_ad", "meta", "POST", "/{ad_account}/ads", write=True),
]}
'''
def tree(cat=CATALOG):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); open(d + "/broker/app/catalog.py", "w", encoding="utf-8").write(cat); return d
def ap(d): return subprocess.run([sys.executable, P], env={**os.environ, "P367_BASE": d + "/"}, capture_output=True, text=True)
def load(d):
    s = importlib.util.spec_from_file_location("cat%d" % id(d), d + "/broker/app/catalog.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


class T(unittest.TestCase):
    def test_before_after(self):
        d = tree(); m = load(d); self.assertNotIn("meta.set_status", m.OPS); self.assertNotIn("meta.get_object", m.OPS)
        r = ap(d); self.assertIn("APPLY367_OK catalog", r.stdout, r.stdout + r.stderr)
        m = load(d); self.assertTrue(m.OPS["meta.set_status"].write); self.assertFalse(m.OPS["meta.get_object"].write)
        self.assertNotIn("meta.create_ad", m.OPS)                                             # باقي الداخلي يبقى داخلي
        self.assertEqual(sorted(m.OPS), ["meta.create_campaign", "meta.get_object", "meta.read_account", "meta.set_status"])
        self.assertTrue(os.path.exists(d + "/broker/app/catalog.py.pre367"))

    def test_idempotent(self):
        d = tree(); ap(d); once = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); r = ap(d)
        self.assertIn("changed=0", r.stdout); self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read(), once)

    def test_fail_closed_anchor(self):
        d = tree(CATALOG.replace('Op("meta.set_status"', 'Op("meta.set_stat"')); before = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); r = ap(d)
        self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout); self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read(), before)

    def test_set_status_not_opened_if_shape_widened(self):
        for old, new in (('("ACTIVE", "PAUSED")', '("ACTIVE", "PAUSED", "DELETED")'), ('"oid": Pm("id", True), "status"', '"oid": Pm("id", True), "x": Pm("safe"), "status"'), ('Pm("id", True)', 'Pm("safe", True)')):
            cat = CATALOG.replace(old, new, 1) if old != '("ACTIVE", "PAUSED")' else CATALOG.replace(old, new)
            d = tree(cat); r = ap(d); self.assertIn("APPLY367_OK", r.stdout, r.stdout + r.stderr); m = load(d)
            self.assertNotIn("meta.set_status", m.OPS, new)                                    # شكل غير آمن ← ما ينفتح

    def test_get_object_not_opened_if_write(self):
        d = tree(CATALOG.replace('Op("meta.get_object", "meta", "GET", "/{oid}", needs_account=False,', 'Op("meta.get_object", "meta", "GET", "/{oid}", write=True, needs_account=False,')); ap(d)
        self.assertNotIn("meta.get_object", load(d).OPS)

    def test_syntax(self): compile(open(P, encoding="utf-8").read(), "p367", "exec")


if __name__ == "__main__": unittest.main()
