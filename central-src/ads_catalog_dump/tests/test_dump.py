import importlib.util, os, unittest
spec = importlib.util.spec_from_file_location("acd", os.path.join(os.path.dirname(__file__), "..", "..", "ops", "ads-catalog-dump.py")); acd = importlib.util.module_from_spec(spec); spec.loader.exec_module(acd)


class T(unittest.TestCase):
    def test_render_ascii_and_missing_ops(self):
        d = {"snap_ops": ["snapchat.stats"], "meta_ops": ["meta.set_status"], "ops": {"meta.set_status": {"write": True, "method": "POST", "path": "/{oid}", "needs_account": True, "defaults": {}, "params": {"oid": {"kind": "safe", "required": True}, "status": {"kind": "enum", "choices": ["PAUSED", "ACTIVE"]}, "ملاحظة": {"kind": "text"}}}}}
        L = acd.render(d); txt = "\n".join(L); self.assertIn("OP meta.set_status write=True POST /{oid}", txt); self.assertIn('"choices": ["PAUSED", "ACTIVE"]', txt); self.assertIn("OP meta.read_insights : NOT IN CATALOG", txt)
        self.assertTrue(all(all(32 <= ord(c) < 127 for c in l) for l in L))
        self.assertEqual(acd.render({"error": "catalog import failed"})[0], "ERROR catalog import failed")

    def test_offline_and_read_only(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "..", "ops", "ads-catalog-dump.py"), encoding="utf-8").read()
        self.assertIn('"--network", "none"', src); self.assertNotIn("/v1/call", src); self.assertNotIn("hmac", src.lower())


if __name__ == "__main__": unittest.main()
