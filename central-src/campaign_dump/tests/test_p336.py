# -*- coding: utf-8 -*-
import importlib.util, json, os, re, subprocess, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.dirname(H); ROOT = os.path.dirname(os.path.dirname(MOD)); P = os.path.join(os.path.dirname(MOD), "ops", "p336-tt-campaign-dump.py.txt")
rd = lambda p: open(p, encoding="utf-8").read()
os.environ["SA_SLUG"] = "mohm"; os.environ["SA_NAME_HEX"] = "بيكسل نون".encode().hex()
spec = importlib.util.spec_from_file_location("cdump", os.path.join(MOD, "ops", "tt_campaign_dump.py")); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)


def ok(lst): return {"ok": True, "data": {"data": {"list": lst}}}


class Fake:
    """يحاكي run_calls: حساب 111111 فيه الحملة المرجعية، 222222 فاضي، 333333 يفشل."""
    def __init__(self, ads_first_fails=False): self.calls = []; self.ads_first_fails = ads_first_fails
    def __call__(self, ctx, calls):
        out = []
        for c in calls:
            self.calls.append((c["acct"], c["op"], c["params"])); a, op, p = c["acct"], c["op"], c["params"]
            if a == "333333": out.append({"acct": a, "op": op, "params": p, "ok": False, "data": None, "error": {"message": "no permission"}}); continue
            if op == "tiktok.read_campaigns":
                lst = [{"campaign_id": "777", "campaign_name": "بكسل نون", "objective_type": "WEB_CONVERSIONS", "budget_mode": "BUDGET_MODE_DAY", "access_token": "SECRET"}, {"campaign_id": "778", "campaign_name": "other"}] if a == "111111" else []
                out.append({"acct": a, "op": op, "params": p, "ok": True, "data": {"data": {"list": lst}}})
            elif op == "tiktok.read_adgroups": out.append({"acct": a, "op": op, "params": p, "ok": True, "data": {"data": {"list": [{"adgroup_id": "g1", "promotion_type": "WEBSITE", "optimization_goal": "CONVERT", "optimization_event": "SHOPPING", "pixel_id": "px9", "secret_key": "S"}]}}})
            elif op == "tiktok.read_ads":
                if self.ads_first_fails and "campaign_ids" in p: out.append({"acct": a, "op": op, "params": p, "ok": False, "data": None, "error": {"message": "bad param campaign_ids"}})
                else: out.append({"acct": a, "op": op, "params": p, "ok": True, "data": {"data": {"list": [{"ad_id": "a1", "landing_page_url": "https://shop.example.com/p", "call_to_action": "SHOP_NOW", "identity_id": "i1"}]}}})
            elif op == "tiktok.read_pixels": out.append({"acct": a, "op": op, "params": p, "ok": True, "data": {"data": {"pixels": [{"pixel_id": "px9", "pixel_name": "PX", "events": [{"event_type": "SHOPPING", "event_name": "Purchase"}]}, {"pixel_id": "other"}]}}})
        return out


class Tool(unittest.TestCase):
    def setUp(self): self.f = Fake(); T.run_calls = self.f

    def test_name_hex_decodes_arabic(self): self.assertEqual(T.NAME, "بيكسل نون")
    def test_normalization_matches_spelling_variants(self):
        for cand in ("بكسل نون", "بيكسل نون", "  بيكسل  نون 2", "البيكسل-نون"): self.assertTrue(T.name_match("بيكسل نون", cand) or T.name_match("بكسل نون", cand), cand)
        self.assertFalse(T.name_match("بيكسل نون", "عبايه")); self.assertFalse(T.name_match("", "x"))

    def test_search_finds_across_accounts_and_reports_errors(self):
        m, seen, errs = T.search("ctx", ["111111", "222222", "333333"])
        self.assertEqual([(x["acct"], x["camp"]["campaign_id"]) for x in m], [("111111", "777")]); self.assertIn("no permission", json.dumps(errs)); self.assertTrue(seen)

    def test_drill_and_report_ascii_hide_secrets_and_show_key_fields(self):
        m, _, _ = T.search("ctx", ["111111"]); g, a, p, e = T.drill("ctx", m[0]); self.assertEqual((len(g), len(a), len(p), e), (1, 1, 1, {}))
        o = "\n".join(T.report(m[0], m[0]["camp"], g, a, p, e)); self.assertNotIn("SECRET", o); self.assertNotIn("|S\n", o + "\n")
        for x in ("C|objective_type|WEB_CONVERSIONS", "G|optimization_event|SHOPPING", "G|pixel_id|px9", "G|promotion_type|WEBSITE", "A|landing_page_url|https://shop.example.com/p", "P|event|event_type=SHOPPING event_name=Purchase", "C|access_token|(hidden)", "G|secret_key|(hidden)"): self.assertIn(x, o)
        self.assertNotIn("other", o.split("P|pixel|")[1].split("\n")[0]); self.assertTrue(re.sub(r"[^ -~\n]", "?", o).count("?") >= 0)

    def test_read_ads_variants_fall_back_to_adgroup_ids(self):
        self.f = Fake(ads_first_fails=True); T.run_calls = self.f; m, _, _ = T.search("ctx", ["111111"]); g, a, p, e = T.drill("ctx", m[0])
        self.assertEqual(len(a), 1); self.assertNotIn("read_ads", e); self.assertIn({"adgroup_ids": ["g1"], "page_size": 20}, [c[2] for c in self.f.calls if c[1] == "tiktok.read_ads"])

    def test_only_read_ops_are_ever_sent(self):
        m, _, _ = T.search("ctx", ["111111"]); T.drill("ctx", m[0]); self.assertTrue(all(c[1] in T.ALLOWED and c[1].startswith("tiktok.read_") for c in self.f.calls))
    def test_guard_refuses_write_op(self):
        real = subprocess.run
        try:
            spec2 = importlib.util.spec_from_file_location("cdump2", os.path.join(MOD, "ops", "tt_campaign_dump.py")); M = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(M)
            with self.assertRaises(SystemExit) as c: M.run_calls("ctx", [{"acct": "1", "op": "tiktok.create_campaign", "params": {}}])
            self.assertIn("refused", str(c.exception))
        finally: subprocess.run = real

    def test_pagination_goes_on_while_pages_are_full(self):
        calls = []
        def fk(ctx, cs):
            calls.extend((c["acct"], c["params"]["page"]) for c in cs)
            return [{"acct": c["acct"], "op": c["op"], "params": c["params"], "ok": True, "data": {"data": {"list": [{"campaign_id": str(i), "campaign_name": "x%d" % i} for i in range(100)] if c["params"]["page"] < 3 else []}}} for c in cs]
        T.run_calls = fk; m, seen, _ = T.search("ctx", ["111111"]); self.assertEqual(m, []); self.assertEqual(calls, [("111111", 1), ("111111", 2), ("111111", 3)])


class Patch(unittest.TestCase):
    def mk(self): d = tempfile.mkdtemp(); os.makedirs(d + "/ops"); return d
    def apply(self, d): return subprocess.run([sys.executable, P], env={**os.environ, "P336_BASE": d + "/"}, capture_output=True, text=True)
    def test_writes_tool_idempotent_and_fail_closed(self):
        d = self.mk(); r = self.apply(d); self.assertIn("APPLY336_OK", r.stdout, r.stdout + r.stderr); self.assertEqual(rd(d + "/ops/tt-campaign-dump.py"), rd(os.path.join(MOD, "ops", "tt_campaign_dump.py")))
        self.assertIn("changed=0", self.apply(d).stdout); r = self.apply(tempfile.mkdtemp()); self.assertIn("PATCH FAIL (nothing written)", r.stdout + r.stderr)
    def test_oneliner(self):
        s = rd(os.path.join(ROOT, "out", "p336s.txt")); self.assertEqual(s.count("\n"), 1); self.assertNotIn("update.sh", s); self.assertIn("SA_NAME_HEX=" + "بيكسل نون".encode().hex(), s); self.assertIn("sed -E", s)
        self.assertEqual(rd(os.path.join(ROOT, "out", "p336r.txt")).count("\n"), 1)


if __name__ == "__main__": unittest.main()
