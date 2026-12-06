import importlib.util, os, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
P333 = os.path.join(ROOT, "ops", "p333-meta-page-posts-external.py.txt")
CATALOG = '''
import dataclasses
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Op:
    name: str; platform: str; method: str; path: str; needs_account: bool = True; write: bool = False; params: dict = field(default_factory=dict)
def P(kind, **k): return (kind, k)
OPS = {o.name: o for o in [
    Op("meta.read_account", "meta", "GET", "/{oid}", needs_account=False, params={"oid": P("safe", required=True)}),
    Op("meta.create_campaign", "meta", "POST", "/{ad_account}/campaigns", write=True),
]}
INTERNAL_OPS = {o.name: o for o in [
    Op("meta.list_page_videos", "meta", "GET", "/{oid}/videos", needs_account=False, params={"oid": P("safe", required=True), "fields": P("safe", required=True), "limit": P("int", lo=1, hi=25)}),
    Op("meta.list_page_posts", "meta", "GET", "/{oid}/published_posts", needs_account=False, params={"oid": P("safe", required=True), "fields": P("safe", required=True), "limit": P("int", lo=1, hi=100)}),
]}
'''
def tree(cat=CATALOG):
    d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); open(d + "/broker/app/catalog.py", "w", encoding="utf-8").write(cat); return d
def ap(d): return subprocess.run([sys.executable, P333], env={**os.environ, "P333_BASE": d + "/"}, capture_output=True, text=True)
def load(d):
    s = importlib.util.spec_from_file_location("cat%d" % id(d), d + "/broker/app/catalog.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def resolve(m, name, internal=False):      # نفس سطر service.py:349
    return m.OPS.get(name) or (m.INTERNAL_OPS.get(name) if internal else None)


class T(unittest.TestCase):
    def test_before_and_after_external_resolution(self):
        d = tree(); m = load(d); self.assertIsNone(resolve(m, "meta.list_page_posts"))      # الوضع الحي قبل الباتش: unknown_op
        r = ap(d); self.assertIn("APPLY333_OK catalog", r.stdout, r.stdout + r.stderr)
        m = load(d); o = resolve(m, "meta.list_page_posts"); self.assertIsNotNone(o); self.assertEqual((o.method, o.write, o.platform, o.path), ("GET", False, "meta", "/{oid}/published_posts"))
        self.assertIsNone(resolve(m, "meta.list_page_videos")); self.assertIsNotNone(resolve(m, "meta.list_page_videos", internal=True))      # باقي الداخلي يبقى داخلي
        self.assertIsNotNone(resolve(m, "meta.read_account")); self.assertTrue(m.OPS["meta.create_campaign"].write)
        self.assertEqual(sorted(m.OPS), ["meta.create_campaign", "meta.list_page_posts", "meta.read_account"])      # أضفنا عملية وحدة فقط
        self.assertTrue(os.path.exists(d + "/broker/app/catalog.py.pre333")); self.assertEqual(m.INTERNAL_OPS["meta.list_page_posts"], o)

    def test_idempotent(self):
        d = tree(); ap(d); once = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); r = ap(d); self.assertIn("changed=0", r.stdout); self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read(), once)
        self.assertGreaterEqual(once.count("p333"), 2)

    def test_fail_closed_missing_or_duplicate_anchor(self):
        no = CATALOG.replace('Op("meta.list_page_posts"', 'Op("meta.list_page_pst"'); d = tree(no); before = open(d + "/broker/app/catalog.py", encoding="utf-8").read(); r = ap(d)
        self.assertIn("PATCH FAIL (nothing written)", r.stderr + r.stdout); self.assertIn("count=0", r.stderr + r.stdout); self.assertEqual(open(d + "/broker/app/catalog.py", encoding="utf-8").read(), before); self.assertFalse(os.path.exists(d + "/broker/app/catalog.py.pre333"))
        dup = CATALOG + '\nINTERNAL_OPS["x"] = Op("meta.list_page_posts", "meta", "GET", "/y")\n'; r = ap(tree(dup)); self.assertIn("count=2", r.stderr + r.stdout)
        d = tempfile.mkdtemp(); os.makedirs(d + "/broker/app"); self.assertIn("PATCH FAIL", ap(d).stderr + ap(d).stdout)
        r = ap(tree(CATALOG.replace("OPS = {o.name", "XOPS = {o.name", 1).replace("INTERNAL_OPS", "INTERNAL_X"))); self.assertIn("PATCH FAIL", r.stderr + r.stdout)

    def test_never_exposes_a_write_or_non_get_or_other_platform_op(self):
        for repl in ('write=True', 'method="POST"'):
            cat = CATALOG.replace('needs_account=False, params={"oid": P("safe", required=True), "fields"', 'needs_account=False, %s, params={"oid": P("safe", required=True), "fields"' % repl) if repl == 'write=True' else CATALOG.replace('Op("meta.list_page_posts", "meta", "GET"', 'Op("meta.list_page_posts", "meta", "POST"')
            d = tree(cat); r = ap(d if repl == 'write=True' else d)
            if repl == 'method="POST"': self.assertIn("PATCH FAIL", r.stderr + r.stdout); continue      # المرساة تطلب GET
            m = load(d); self.assertIsNone(resolve(m, "meta.list_page_posts"), repl)                     # كتابة: ما تنفتح
        cat = CATALOG.replace('Op("meta.list_page_posts", "meta"', 'Op("meta.list_page_posts", "tiktok"'); r = ap(tree(cat)); self.assertIn("PATCH FAIL", r.stderr + r.stdout)

    def test_register_failure_keeps_catalog_loadable(self):
        cat = CATALOG.replace("INTERNAL_OPS = {o.name: o for o in [", "INTERNAL_OPS = {}\n_UNUSED = {o.name: o for o in [")      # INTERNAL_OPS فاضي: ما يكسر الاستيراد
        d = tree(cat + 'INTERNAL_OPS = {}\n')
        r = ap(d)
        if "PATCH FAIL" not in r.stderr + r.stdout: self.assertIsNotNone(load(d))

    def test_oneliner_and_syntax(self):
        compile(open(P333, encoding="utf-8").read(), "p333", "exec")
        line = open(os.path.join(ROOT, "..", "out", "p333s.txt"), encoding="utf-8").read(); self.assertTrue(line.startswith("echo '")); self.assertEqual(line.count("\n"), 1)
        for frag in ("base64 -d | xz -d | python3", "bash deploy/update.sh", "p333 verify", "central-stg-broker", "(expect 3)"): self.assertIn(frag, line)
        r = subprocess.run(["bash", "-n"], input=line, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)      # صياغة bash سليمة (خطأ اقتباس سابق كسر السطر بالسيرفر)
        import shlex; toks = shlex.split("echo" + line.split("&& echo", 1)[1])
        k = toks.index("docker"); self.assertEqual(toks[k:k + 5], ["docker", "exec", "central-stg-broker", "python", "-c"]); self.assertTrue(toks[k + 5].startswith("from app import catalog")); self.assertIn("print('p333 verify", toks[k + 5]); self.assertEqual(len(toks), k + 6)
        import base64, lzma, re; b = re.match(r"echo '([^']+)'", line).group(1); self.assertEqual(lzma.decompress(base64.b64decode(b)).decode(), open(P333, encoding="utf-8").read())


if __name__ == "__main__": unittest.main()
