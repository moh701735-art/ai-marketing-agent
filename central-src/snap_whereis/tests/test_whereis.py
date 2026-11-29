import importlib.util, os, unittest
spec = importlib.util.spec_from_file_location("sw", os.path.join(os.path.dirname(__file__), "..", "..", "ops", "snap-whereis.py")); sw = importlib.util.module_from_spec(spec); spec.loader.exec_module(sw)
ORG = "ea884c73-2a55-4790-b8c1-e80dc38d3920"; ACC = "6a7427d7-65a2-4afa-b756-aae4224b3111"; OTH = "11111111-2222-4333-8444-555555555555"
ME = {"ok": True, "data": {"me": {"display_name": "Mohammed", "email": "secret@x.com", "id": "u1"}}}
ORGS = {"ok": True, "data": {"organizations": [{"organization": {"id": ORG, "name": "محمد أمين"}}, {"organization": {"id": "bad id", "name": "x"}}]}}


class T(unittest.TestCase):
    def test_match_and_no_email(self):
        det = {ACC: {"ok": True, "data": {"adaccounts": [{"adaccount": {"id": ACC, "name": "محمد Self Service", "status": "ACTIVE", "currency": "USD", "timezone": "America/Los_Angeles", "organization_id": ORG}}]}}}
        txt = "\n".join(sw.report([(ACC, "x")], ME, ORGS, det)); self.assertIn("organization_id=" + ORG, txt); self.assertIn("ORG MATCH: محمد أمين", txt); self.assertIn("status=ACTIVE", txt); self.assertNotIn("secret@x.com", txt); self.assertNotIn("bad id", txt)

    def test_org_not_visible_and_errors(self):
        det = {ACC: {"ok": True, "data": {"adaccounts": [{"adaccount": {"organization_id": OTH, "status": "ACTIVE"}}]}}, OTH: {"ok": False, "error": {"message": "E1001 not authorized"}}}
        txt = "\n".join(sw.report([(ACC, "a"), (OTH, "b")], {"ok": False, "error": {"message": "down"}}, {"ok": False, "error": {"message": "nope"}}, det))
        self.assertIn("not in the orgs list", txt); self.assertIn("E1001", txt); self.assertIn("ERR", txt)
        self.assertTrue(sw.report([(ACC, "a")], ME, ORGS, {})[-1].startswith("  ERR"))

    def test_read_only_guard(self):
        self.assertEqual(sw.ALLOWED, ("snapchat.me", "snapchat.orgs", "snapchat.adaccount", "snapchat.campaigns"))
        self.assertIn('job["allowed"]', sw.PY); self.assertFalse([w for w in ("create_", "update_", "delete", "launch", "status\"") if w in "".join(sw.ALLOWED)])

    def test_campaign_list_printed(self):
        det = {ACC: {"ok": True, "data": {"adaccounts": [{"adaccount": {"organization_id": ORG, "status": "ACTIVE"}}]}}}
        cp = {ACC: {"ok": True, "data": {"campaigns": [{"campaign": {"id": "1d6030f6-67ab", "name": "حملة", "status": "PAUSED", "created_at": "2026-11-29T18:44:03.000Z"}}, {"campaign": {"id": "old-1", "name": "قديمة", "status": "ACTIVE", "created_at": "2026-01-01T00:00:00Z"}}]}}}
        txt = "\n".join(sw.report([(ACC, "x")], ME, ORGS, det, cp)); self.assertIn("(snap says): 2", txt); self.assertIn("CAMP 1d6030f6-67ab  حملة  status=PAUSED", txt); self.assertLess(txt.index("1d6030f6"), txt.index("old-1"))
        txt = "\n".join(sw.report([(ACC, "x")], ME, ORGS, det, {ACC: {"ok": False, "error": {"message": "E1002"}}})); self.assertIn("campaigns: ERR", txt)


if __name__ == "__main__": unittest.main()
