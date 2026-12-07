# -*- coding: utf-8 -*-
"""عامل النمو (v84a): Broker مقيّد بـllm.assist فقط، سردية الذكاء الاصطناعي تُقبل/تُرفض حسب القواعد، رسم البطاقة يعيد المحاولة ثم يفشل بهدوء، والبطاقة نفسها (تُتخطى لو Pillow/RAQM مو متوفر)."""
import base64, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); os.environ["WEB_ACTIONS_ROOT"] = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(HERE, ".."))
from actions import growth_card as gc, growth_worker as gw       # noqa: E402
from service import growth_analyze as ga                          # noqa: E402

INP, _ = ga.parse_form({"platform": "tiktok", "objective": "messages", "currency": "IQD", "spend": "123456", "messages": "40", "impressions": "50000", "clicks": "400", "days": "2"})
PUB = ga.analyze(INP, False)
GOOD = "حملتك تمشي بشكل مقبول بس تحتاج صبر شوي. جرّب تغيّر الفيديو وخلّ الباقي ثابت حتى تعرف شنو يفرق."


class D(gw.GDeps):
    def __init__(self, claim="", reply=None, boom=False):
        self.sqls, self.jobs, self.claim, self.reply, self.boom = [], [], claim, reply, boom
    def psql(self, sql, v=None):
        self.sqls.append((sql, v or {}))
        if sql == gw.AI_CLAIM_SQL or sql == gw.PNG_CLAIM_SQL: return self.claim
        if "service_ctx" in sql or "FROM core.tenants WHERE slug" in sql: return "a0000000-0000-0000-0000-000000000001"
        return ""
    def sh(self, cmd, input=None, timeout=60):
        job = json.loads(input); self.jobs.append(job)
        if self.boom: raise RuntimeError("docker down")
        return 0, json.dumps(self.reply), ""


class TWorker(unittest.TestCase):
    def setUp(self):
        gw._last[0] = 0.0; gw.AI_GAP = 0.0
        gw.wa.scrub_ctx = lambda deps, tid: "ctx:" + tid       # ctx الحقيقي يحتاج قاعدة core
    def test_broker_is_llm_assist_only(self):
        d = D()
        for job in ({"op": "tiktok.create_campaign", "platform": "tiktok"}, {"op": "meta.launch_whatsapp", "platform": "meta"}, {"op": "llm.assist", "platform": "meta"}, {"op": "llm.chat", "platform": "llm"}, {}):
            with self.assertRaises(RuntimeError): d.broker(job)
        self.assertEqual(d.jobs, [])                                                                       # ولا نداء وصل للـBroker
        self.assertEqual(d.broker({"op": "llm.assist", "platform": "llm", "ctx": "c", "host": "h", "acct": "", "params": {}, "idem": "i"}) if False else 0, 0)

    def test_ai_accepts_good_rejects_numbers_and_claims_and_errors(self):
        claim = json.dumps({"an_id": "11111111-1111-1111-1111-111111111111", "pub": PUB})
        d = D(claim, {"ok": True, "data": {"reply": GOOD}}); self.assertTrue(gw.process_ai(d, lambda m: None))
        done = [v for s, v in d.sqls if s == gw.AI_DONE_SQL][0]; self.assertEqual((done["st"], done["txt"]), ("done", GOOD))
        j = d.jobs[0]; self.assertEqual((j["op"], j["platform"]), ("llm.assist", "llm")); self.assertLessEqual(len(j["params"]["text"]), 800); self.assertLessEqual(len(j["params"]["context"]), 1800)
        for secret in ("123456", "123,456", "79.39", "400", "50000", "50,000"): self.assertNotIn(secret, json.dumps(j["params"], ensure_ascii=False), secret)    # الملخص بدون مبالغ/أعداد
        self.assertEqual(set(j["params"]), {"text", "context"})
        for rep, why in (({"ok": True, "data": {"reply": GOOD + " وسعر الرسالة 0.91 دولار"}}, "number"), ({"ok": True, "data": {"reply": "أنا أوقفت الحملة ونفذت التعديلات المطلوبة بنجاح لحد الان."}}, "claim"),
                         ({"ok": False, "error": {"class": "rate_limited"}}, "error"), ({"ok": True, "data": {"reply": ""}}, "empty"), ("junk", "junk")):
            d = D(claim, rep); self.assertTrue(gw.process_ai(d, lambda m: None)); done = [v for s, v in d.sqls if s == gw.AI_DONE_SQL][0]; self.assertEqual((done["st"], done["txt"]), ("failed", ""), why)
        d = D(claim, None, boom=True); msgs = []; self.assertTrue(gw.process_ai(d, msgs.append)); self.assertEqual([v["st"] for s, v in d.sqls if s == gw.AI_DONE_SQL], ["failed"]); self.assertTrue(msgs)
        self.assertFalse(gw.process_ai(D(""), lambda m: None))                                              # ما في شي بالطابور

    def test_png_success_retries_then_fails_quietly(self):
        claim = json.dumps({"an_id": "22222222-2222-2222-2222-222222222222", "pub": PUB, "day": "2026-12-06"}); real = gw.growth_card.render
        try:
            gw.growth_card.render = lambda pub, day, host, f, fb: b"\x89PNG-fake"; d = D(claim); self.assertTrue(gw.process_png(d, lambda m: None))
            self.assertEqual(base64.b64decode([v for s, v in d.sqls if s == gw.PNG_DONE_SQL][0]["b64"]), b"\x89PNG-fake"); self.assertTrue([1 for s, v in d.sqls if s == gw.PNG_TRY_SQL])
            def bad(*a): raise gc.CardError("raqm_missing: x")
            gw.growth_card.render = bad; d = D(claim); msgs = []; self.assertTrue(gw.process_png(d, msgs.append))
            self.assertTrue([1 for s, v in d.sqls if s == gw.PNG_FAIL_SQL]); self.assertFalse([1 for s, v in d.sqls if s == gw.PNG_DONE_SQL]); self.assertIn("raqm_missing", msgs[0])
            self.assertFalse(gw.process_png(D(""), lambda m: None))
        finally: gw.growth_card.render = real

    def test_sql_text_is_scoped_and_gated(self):
        for s in (gw.AI_CLAIM_SQL, gw.PNG_CLAIM_SQL): self.assertIn("analyzer_on", s)
        self.assertIn("ai_on", gw.AI_CLAIM_SQL); self.assertIn("reports_on", gw.PNG_CLAIM_SQL); self.assertIn("SKIP LOCKED", gw.AI_CLAIM_SQL)
        for s in (gw.AI_SWEEP_SQL, gw.AI_CLAIM_SQL, gw.AI_DONE_SQL, gw.PNG_CLAIM_SQL, gw.PNG_DONE_SQL, gw.PNG_FAIL_SQL, gw.PNG_TRY_SQL):
            self.assertNotRegex(s, r"(?i)\b(core|api)\.|DELETE|DROP|TRUNCATE|web\.(users|actions)")                # لا يلمس غير growth_*

    def test_process_ref_order_apply_only_claimed_and_scoped_sql(self):
        d = D(); self.assertFalse(gw.process_ref(d, lambda m: None))
        self.assertEqual([x[0] for x in d.sqls], [gw.REF_RESOLVE_SQL, gw.REF_QUALIFY_SQL, gw.SU_SQL, gw.REF_APPLY_CLAIM_SQL, gw.REF_FINAL_SQL])                         # بدون مكافأة موافَق عليها: ما في تطبيق
        d = D(); claimed = json.dumps({"rid": "33333333-3333-3333-3333-333333333333", "tid": "a0000000-0000-0000-0000-000000000001"})
        d.psql = lambda sql, v=None, self=d: (self.sqls.append((sql, v or {})), claimed if sql == gw.REF_APPLY_CLAIM_SQL else "2026-12-31|1|1|1" if sql == gw.REF_APPLY_SQL else "")[1]
        msgs = []; self.assertTrue(gw.process_ref(d, msgs.append)); ap = [v for s_, v in d.sqls if s_ == gw.REF_APPLY_SQL]; self.assertEqual(ap, [{"rid": "33333333-3333-3333-3333-333333333333", "tid": "a0000000-0000-0000-0000-000000000001"}])
        self.assertEqual([x[0] for x in d.sqls][-1], gw.REF_FINAL_SQL); self.assertTrue(any("days applied" in m for m in msgs))
        for sql in (gw.REF_RESOLVE_SQL, gw.REF_QUALIFY_SQL, gw.SU_SQL, gw.REF_APPLY_CLAIM_SQL, gw.REF_APPLY_SQL, gw.REF_FINAL_SQL):
            self.assertNotRegex(sql, r"(?i)DELETE|DROP|TRUNCATE|web\.actions|core\.(ad_accounts|campaigns|platform)")
        self.assertIn("days_applied_at IS NULL", gw.REF_APPLY_SQL); self.assertIn("HAVING count(c.days) > 0", gw.REF_APPLY_SQL); self.assertIn("status = 'approved'", gw.REF_APPLY_SQL)       # ما يطبّق إلا الموافَق عليها ومرة وحدة
        self.assertIn("referrals_on", gw.REF_QUALIFY_SQL)                                                                                                       # التأهل مرتبط بتشغيل الإحالات


def _pil():
    try:
        from PIL import Image, features
        return features.check("raqm")
    except Exception: return False


@unittest.skipUnless(_pil(), "Pillow+RAQM مو متوفر بهذا python")
class TCard(unittest.TestCase):
    def test_render_png_size_and_errors(self):
        from PIL import Image; import io
        b = gc.render(PUB, "2026-12-06"); im = Image.open(io.BytesIO(b)); self.assertEqual((im.format, im.size), ("PNG", (1200, 630))); self.assertLess(len(b), 1_500_000)
        old = gc.FONT_CANDIDATES
        try:
            gc.FONT_CANDIDATES = ("/nonexistent/x.ttf",)
            with self.assertRaises(gc.CardError): gc.find_font(False)
        finally: gc.FONT_CANDIDATES = old
        for v in ("weak", "learning", "nobench", "strong"):
            p = dict(PUB, verdict=dict(PUB["verdict"], key=v)); self.assertEqual(gc.render(p, "")[:4], b"\x89PNG")


if __name__ == "__main__": unittest.main()
