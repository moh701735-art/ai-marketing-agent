import importlib.util, json, os, shutil, sys, tempfile, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("pages_pub", os.path.join(ROOT, "actions", "pages_pub.py")); P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
PID = "11111111-2222-3333-4444-555555555555"; UID = "99999999-2222-3333-4444-555555555555"; O1 = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"; O2 = "bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee"
SECRET = "S3cretSecretValue1234567890abcd"


class Deps:
    def __init__(self, **k): self.calls = []; self.res = {}; self.fail = set(); self.res.update(k)
    def psql(self, sql, v=None):
        self.calls.append((sql, dict(v or {})))
        for key, out in list(self.res.items()):
            if sql.startswith(key) or key in sql[:60]:
                if key in self.fail: raise RuntimeError("psql: boom")
                return out.pop(0) if isinstance(out, list) else out
        return ""


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.env = os.path.join(self.d, "pages.env"); open(self.env, "w").write("PAGES_SECRET=%s\nPAGES_RELAY_URL=https://pages.example.com\n" % SECRET); P.ENV_PATH = self.env; self.out = []; self.log = lambda m: self.out.append(m)
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def claim(self, imgs=None, upd="2026-12-01 10:00:00+00"):
        return json.dumps({"page_id": PID, "slug": "dress-abc123", "upd": upd, "content": {"title": "ف", "price": 5}, "images": imgs if imgs is not None else [{"idx": 1, "mime": "image/jpeg", "b64": "AAAA\nBBBB\n"}]})

    def test_01_configured_requires_secret_and_https_url(self):
        self.assertTrue(P.configured()); open(self.env, "w").write("PAGES_SECRET=short\nPAGES_RELAY_URL=https://x.com\n"); self.assertFalse(P.configured())
        open(self.env, "w").write("PAGES_SECRET=%s\nPAGES_RELAY_URL=http://x.com\n" % SECRET); self.assertFalse(P.configured()); os.remove(self.env); self.assertFalse(P.configured()); self.assertEqual(P.process(Deps(), self.log), False)

    def test_02_publish_signed_put_marks_published_only_on_200(self):
        sent = []
        def req(m, slug, body=None): sent.append((m, slug, body)); return 200, "ok"
        d = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]}); self.assertTrue(P.process(d, self.log, request=req))
        m, slug, body = sent[0]; self.assertEqual((m, slug, body["images"], body["content"]["price"]), ("PUT", "dress-abc123", [{"idx": 1, "mime": "image/jpeg", "b64": "AAAABBBB"}], 5))      # فواصل base64 تنشال
        done = [c for c in d.calls if c[0] == P.PUB_DONE_SQL]; self.assertEqual(done[0][1], {"pid": PID, "upd": "2026-12-01 10:00:00+00"})
        sent.clear(); d2 = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]})
        for st in (500, 401, 400):
            d2.res["SELECT jsonb_build_object('page_id'"] = [self.claim(), ""]; d2.calls.clear(); self.assertFalse(P.process(d2, self.log, request=lambda m, s, b=None, st=st: (st, "x")))
            self.assertTrue(any(c[0] == P.PUB_FAIL_SQL for c in d2.calls)); self.assertFalse(any(c[0] == P.PUB_DONE_SQL for c in d2.calls))
        d3 = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]})
        def boom(m, s, b=None): raise RuntimeError("relay unreachable: URLError")
        self.assertFalse(P.process(d3, self.log, request=boom)); self.assertTrue(any(c[0] == P.PUB_FAIL_SQL for c in d3.calls)); self.assertIn("relay unreachable", "\n".join(self.out))

    def test_02b_failures_record_reason_never_stop_forever_and_warn_once_when_unconfigured(self):
        d = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]}); P.process(d, self.log, request=lambda m, s, b=None: (401, "x"))
        f = [c for c in d.calls if c[0] == P.PUB_FAIL_SQL][0]; self.assertIn("http 401", f[1]["err"]); self.assertIn("سر", f[1]["err"]); self.assertNotIn(SECRET, f[1]["err"])
        d2 = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]}); P.process(d2, self.log, request=lambda m, s, b=None: (_ for _ in ()).throw(RuntimeError("relay unreachable: URLError")))
        self.assertIn("relay unreachable", [c for c in d2.calls if c[0] == P.PUB_FAIL_SQL][0][1]["err"])
        self.assertIn("publish_try_at < now() - interval '5 minutes'", P.PUB_CLAIM_SQL); self.assertIn("publish_tries < 10", P.PUB_CLAIM_SQL)             # بعد 10 فشلات: مرة كل 5 دقائق، مو توقف نهائي
        self.assertIn("publish_error = NULL", P.PUB_DONE_SQL); self.assertIn("publish_error = left(:'err', 200)", P.PUB_FAIL_SQL)
        os.remove(self.env); P._WARNED.clear(); self.out.clear(); P.process(Deps(), self.log); P.process(Deps(), self.log); self.assertEqual(len([m for m in self.out if "غير مضبوطين" in m]), 1)

    def test_03_unpublish_delete_and_404_counts_as_done(self):
        sent = []
        def req(m, slug, body=None): sent.append((m, slug)); return (404 if slug == "gone-abc123" else 200), ""
        rows = json.dumps([{"page_id": PID, "slug": "dress-abc123"}, {"page_id": O1, "slug": "gone-abc123"}, {"page_id": "bad", "slug": "x"}, {"page_id": O2, "slug": "../etc"}])
        d = Deps(**{"SELECT coalesce(jsonb_agg(jsonb_build_object('page_id'": rows}); self.assertTrue(P.process(d, self.log, request=req))
        self.assertEqual(sent, [("DELETE", "dress-abc123"), ("DELETE", "gone-abc123")]); self.assertEqual([c[1]["pid"] for c in d.calls if c[0] == P.UNPUB_DONE_SQL], [PID, O1])
        d2 = Deps(**{"SELECT coalesce(jsonb_agg(jsonb_build_object('page_id'": rows}); P.process(d2, self.log, request=lambda m, s, b=None: (500, ""))
        self.assertFalse(any(c[0] == P.UNPUB_DONE_SQL for c in d2.calls))                                                                              # فشل الحذف ← تبقى حيّة وتنعاد

    def test_04_order_notifications_grouped_marked_and_texts(self):
        rows = json.dumps([{"uid": UID, "n": 2, "title": "فستان", "src": "tiktok,facebook", "ids": [O1, O2, "bad"]}, {"uid": "bad", "n": 1, "title": "x", "src": "", "ids": [O1]}, {"uid": UID, "n": 1, "title": "x", "src": "", "ids": []}])
        d = Deps(**{"SELECT coalesce(jsonb_agg(x)": rows}); self.assertTrue(P.process(d, self.log, request=lambda *a, **k: (200, "")))
        sends = [c for c in d.calls if c[0] == P.ORD_SEND_SQL]; self.assertEqual(len(sends), 1); v = sends[0][1]
        self.assertEqual((v["uid"], json.loads(v["ids"])), (UID, [O1, O2])); self.assertEqual(json.loads(v["payload"]), {"kind": "order", "orders": 2}); self.assertIn("2 طلبات جديدة", v["body"]); self.assertIn("تيك توك، فيسبوك", v["body"]); self.assertIn("«فستان»", v["body"])
        self.assertIn(P.ORD_SWEEP_SQL, [c[0] for c in d.calls]); self.assertIn("طلب جديد", P.order_text(1, "ب", "direct")); self.assertIn("مباشر", P.order_text(1, "ب", "direct")); self.assertNotIn("المصدر", P.order_text(1, "ب", ""))
        d2 = Deps(**{"SELECT coalesce(jsonb_agg(x)": rows}); d2.fail.add("BEGIN; INSERT"); d3 = Deps(**{"SELECT coalesce(jsonb_agg(x)": rows})
        self.assertIn("BEGIN; INSERT INTO web.chat_messages", P.ORD_SEND_SQL); self.assertTrue(P.ORD_SEND_SQL.rstrip().endswith("COMMIT;")); self.assertIn("notified_at IS NULL", P.ORD_SEND_SQL)

    def test_05_signing_matches_relay_and_no_secret_in_logs(self):
        spec2 = importlib.util.spec_from_file_location("relay", os.path.join(ROOT, "pages_relay", "relay.py")); R = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(R); R.cfg["secret"] = SECRET
        captured = {}
        class Resp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n=0): return b"ok"
        def fake_open(req, timeout=0): captured["req"] = req; return Resp()
        st, _ = P.call("PUT", "dress-abc123", {"content": {"a": 1}, "images": []}, urlopen=fake_open); r = captured["req"]
        self.assertEqual((st, r.method, r.full_url), (200, "PUT", "https://pages.example.com/internal/pages/dress-abc123")); h = {k.lower(): v for k, v in r.header_items()}
        self.assertTrue(R.verify(R.keys()[0], h["x-ts"], r.data, h["x-sig"])); self.assertFalse(R.verify(R.keys()[1], h["x-ts"], r.data, h["x-sig"]))     # مفتاح النشر فقط
        P.call("DELETE", "dress-abc123", urlopen=fake_open); r = captured["req"]; h = {k.lower(): v for k, v in r.header_items()}; self.assertEqual(r.method, "DELETE"); self.assertTrue(R.verify(R.keys()[0], h["x-ts"], b"", h["x-sig"]))
        def leak(req, timeout=0): raise OSError("connect failed %s" % SECRET)
        with self.assertRaises(RuntimeError) as e: P.call("PUT", "dress-abc123", {}, urlopen=leak)
        self.assertNotIn(SECRET, str(e.exception)); self.assertEqual(P._scrub("a %s b\n c" % SECRET, 50, SECRET), "a *** b c")
        d = Deps(**{"SELECT jsonb_build_object('page_id'": [self.claim(), ""]}); P.process(d, self.log, request=lambda m, s, b=None: (_ for _ in ()).throw(RuntimeError("x " + SECRET)))
        self.assertNotIn(SECRET, "\n".join(self.out))

    def test_06_psql_failures_are_logged_not_raised_and_wired_into_main(self):
        d = Deps(); d.fail = {"SELECT jsonb_build_object('page_id'", "SELECT coalesce(jsonb_agg(jsonb_build_object('page_id'", "UPDATE web.orders"}
        d.res = {"SELECT jsonb_build_object('page_id'": "", "SELECT coalesce(jsonb_agg(jsonb_build_object('page_id'": "", "UPDATE web.orders": ""}
        self.assertFalse(P.process(d, self.log, request=lambda *a, **k: (200, "")))
        src = open(os.path.join(ROOT, "actions", "web_actions.py"), encoding="utf-8").read(); self.assertIn("pages_pub.process", src); self.assertRegex(src, r"from actions import [^\n]*assistant,[^\n]*pages_pub")


if __name__ == "__main__": unittest.main()
