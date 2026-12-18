import importlib.util, json, os, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("ttg", os.path.join(ROOT, "actions", "tt_guardian.py")); G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
T1, C1 = "11111111-2222-3333-4444-555555555551", "aaaaaaaa-bbbb-cccc-dddd-000000000001"
T2, C2 = "11111111-2222-3333-4444-555555555552", "aaaaaaaa-bbbb-cccc-dddd-000000000002"


def row(**k):
    r = {"tid": T1, "slug": "t-aaa", "name": "علي", "status": "READY", "web": True, "tt": "true", "meta": "true", "cid": C1, "cst": "active", "acct": "7622018343582679047", "prev": None, "alerted_age": None}
    r.update(k); return r


class Deps:
    def __init__(self, rows, fails=None):
        self.rows = rows; self.fails = fails or []; self.log = []
    def psql(self, sql, v=None):
        self.log.append((sql, dict(v or {})))
        if sql is G.ROWS_SQL: return json.dumps(self.rows)
        if sql is G.FAILS_SQL: return json.dumps(self.fails)
        return ""
    def upserts(self): return [v for s, v in self.log if s is G.UPSERT_SQL]
    def feats(self): return [v for s, v in self.log if s is G.FEATURE_SQL]
    def owners(self): return [v["body"] for s, v in self.log if s is G.OWNER_SQL]


def mk(rows, probe=lambda tid, a: "STATUS_ENABLE", fails=None, now=lambda: 10 ** 7):
    d = Deps(rows, fails); posts = []; kicks = []
    g = G.Guardian(d, probe, lambda tid, body: posts.append((tid, body)), kick=lambda: kicks.append(1), out=lambda m: None, now=now)
    return g, d, posts, kicks


class T(unittest.TestCase):
    def test_01_healthy_connection_written_ok_no_alert(self):
        g, d, posts, k = mk([row()]); self.assertTrue(g.run()); u = d.upserts(); self.assertEqual((u[0]["st"], u[0]["al"]), ("ok", "0")); self.assertEqual((d.owners(), posts), ([], []))

    def test_02_limit_is_recorded_not_alerted(self):
        g, d, posts, k = mk([row()], probe=lambda t, a: "STATUS_LIMIT"); g.run(); self.assertEqual((d.upserts()[0]["st"], d.owners(), posts), ("limit", [], []))

    def test_03_expired_connection_alerts_owner_and_client_once_then_every_24h(self):
        g, d, posts, k = mk([row(cst="expired")]); g.run(); self.assertEqual((d.upserts()[0]["st"], d.upserts()[0]["al"]), ("auth", "1")); self.assertEqual(len(d.owners()), 1); self.assertEqual(len(posts), 1); self.assertIn("ربط تيك توك", posts[0][1])
        g, d, posts, k = mk([row(cst="expired", prev="auth", alerted_age=600)]); g.run(); self.assertEqual((d.upserts()[0]["al"], d.owners(), posts), ("0", [], []))      # نفس الحالة وتنبيه حديث ← صامت
        g, d, posts, k = mk([row(cst="expired", prev="auth", alerted_age=90000)]); g.run(); self.assertEqual((d.upserts()[0]["al"], len(d.owners()), len(posts)), ("1", 1, 1))      # بعد 24 ساعة ← تذكير

    def test_04_probe_errors_classified(self):
        def boom(m):
            def f(t, a): raise RuntimeError(m)
            return f
        for msg, st in (("No permission to operate advertiser: 770", "noperm"), ("auth_expired", "auth"), ("platform_not_enabled", "disabled"), ("tenant_not_ready", "not_ready"), ("timeout", "error")):
            g, d, posts, k = mk([row()], probe=boom(msg)); g.run(); self.assertEqual(d.upserts()[0]["st"], st, msg)
        g, d, posts, k = mk([row()], probe=boom("timeout")); g.run(); self.assertEqual((d.owners(), posts), ([], []))      # خطأ مؤقت ما ينبّه

    def test_05_noperm_alerts_client_with_fix(self):
        def f(t, a): raise RuntimeError("No permission to operate advertiser: 770")
        g, d, posts, k = mk([row()], probe=f); g.run(); self.assertIn("فوّض", posts[0][1]); self.assertEqual(len(d.owners()), 1)

    def test_06_silently_disabled_tiktok_is_reenabled_only_with_active_connection(self):
        g, d, posts, k = mk([row(tt="false")]); g.run(); self.assertEqual([(f["feat"], f["val"], f["src"]) for f in d.feats()], [("tiktok", "true", "tt-guardian-reconcile")]); self.assertEqual(d.upserts()[0]["st"], "ok")
        g, d, posts, k = mk([row(tt="false", cst="expired")]); g.run(); self.assertEqual(d.feats(), []); self.assertEqual(d.upserts()[0]["st"], "auth")      # اتصال منتهي ← ما نفعّل، تنبيه
        g, d, posts, k = mk([row(tt="false", web=False)]); g.run(); self.assertEqual(d.feats(), []); self.assertEqual((d.upserts()[0]["st"], d.owners(), posts), ("disabled", [], []))      # عميل بوت: مقصود، لا تفعيل ولا تنبيه

    def test_07_recovery_notice_after_bad_state(self):
        g, d, posts, k = mk([row(prev="auth", alerted_age=500)]); g.run(); self.assertEqual(d.upserts()[0]["st"], "ok"); self.assertIn("رجع", d.owners()[0]); self.assertIn("رجع", posts[0][1])

    def test_08_meta_only_failures_isolate_meta_and_kick(self):
        fails = [{"code": "R08", "st": "fail", "ev": '{"failed": ["(#200) Ad account owner has NOT grant ads_management"]}'}, {"code": "R12", "st": "fail", "ev": '{"failed": ["(#200) Ad account owner has NOT grant ads_management"]}'}]
        g, d, posts, k = mk([row(status="NEEDS_REVIEW")], fails=fails); g.run()
        self.assertEqual([(f["feat"], f["val"], f["src"]) for f in d.feats()], [("meta", "false", "tt-guardian-isolate")]); self.assertEqual(k, [1]); self.assertEqual(len(posts), 1); self.assertIn("فيسبوك", posts[0][1]); self.assertTrue(any("عزلت" in o for o in d.owners()))

    def test_09_isolation_refused_when_evidence_unclear_or_tiktok_related(self):
        cases = ([{"code": "R08", "st": "fail", "ev": "{}"}], [{"code": "R08", "st": "MISSING", "ev": ""}], [{"code": "R08", "st": "fail", "ev": "No permission to operate advertiser (#200) act_123456"}],
                 [{"code": "R05", "st": "fail", "ev": "(#200) act_123456"}], [{"code": "R08", "st": "fail", "ev": "(#200) act_123456"}, {"code": "R03", "st": "fail", "ev": "webhook"}], [])
        for fails in cases:
            g, d, posts, k = mk([row(status="NEEDS_REVIEW")], fails=fails); g.run(); self.assertEqual((d.feats(), k), ([], []), fails)
        g, d, posts, k = mk([row(status="TESTING")], fails=[{"code": "R08", "st": "fail", "ev": "(#200) act_123456"}]); g.run(); self.assertEqual(d.feats(), [])      # TESTING ما يُعزل
        g, d, posts, k = mk([row(status="NEEDS_REVIEW", meta="false")], fails=[{"code": "R08", "st": "fail", "ev": "(#200) act_123456"}]); g.run(); self.assertEqual(d.feats(), [])
        g, d, posts, k = mk([row(status="NEEDS_REVIEW", cst="expired")], fails=[{"code": "R08", "st": "fail", "ev": "(#200) act_123456"}]); g.run(); self.assertEqual(d.feats(), [])      # تيك توك نفسه مكسور ← لا عزل

    def test_10_hourly_throttle_and_bad_rows_skipped_and_failure_isolated(self):
        t = [10 ** 6]; g, d, posts, k = mk([row(), row(tid="not-a-uuid"), row(tid=T2, cid=C2, slug="t-b", acct="abc")], now=lambda: t[0]); self.assertTrue(g.run()); n = len(d.upserts()); self.assertEqual(n, 1)
        t[0] += 100; self.assertFalse(g.run()); t[0] += 4000; self.assertTrue(g.run()); self.assertEqual(len(d.upserts()), 2)
        def boom(tid, a): raise ValueError("x")
        g, d, posts, k = mk([row(), row(tid=T2, cid=C2, slug="t-b")], probe=lambda tid, a: (_ for _ in ()).throw(RuntimeError("timeout")) if tid == T1 else "STATUS_ENABLE"); g.run(); self.assertEqual([u["st"] for u in d.upserts()], ["error", "ok"])

    def test_12_fast_pass_isolates_between_hourly_runs(self):
        fails = [{"code": "R08", "st": "fail", "ev": '{"failed": ["(#200) Ad account owner has NOT grant ads_management"]}'}]
        t = [10 ** 6]; g, d, posts, k = mk([row(status="NEEDS_REVIEW")], fails=fails, now=lambda: t[0])
        g.last = t[0] - 100                                    # الساعية لسا ما حان وقتها
        self.assertFalse(g.run()); self.assertEqual([(f["feat"], f["val"]) for f in d.feats()], [("meta", "false")]); self.assertEqual(k, [1])
        self.assertEqual(d.upserts(), [])                      # التمريرة السريعة ما تكتب صحة ولا تنبّه عن تيك توك
        n = len(d.feats()); t[0] += 30; g.run(); self.assertEqual(len(d.feats()), n)            # مخنوقة (FAST_EVERY)
        g, d, posts, k = mk([row(status="READY"), row(status="NEEDS_REVIEW", meta="false", tid=T2, cid=C2, slug="t-b")], fails=fails, now=lambda: t[0]); g.last = t[0] - 100; g.run(); self.assertEqual((d.feats(), k), ([], []))
        g, d, posts, k = mk([row(status="NEEDS_REVIEW")], fails=[{"code": "R08", "st": "fail", "ev": "No permission to operate advertiser (#200) act_123456"}], now=lambda: t[0]); g.last = t[0] - 100; g.run(); self.assertEqual((d.feats(), k), ([], []))

    def test_11_no_secrets_in_alert_text_and_sql_is_parametrized(self):
        for s in (G.UPSERT_SQL, G.FEATURE_SQL, G.OWNER_SQL): self.assertNotIn("%s", s)
        for o, c in (v for v in G.MSG.values()): self.assertNotRegex(o + (c or ""), r"[A-Za-z0-9]{32,}")


if __name__ == "__main__": unittest.main()
