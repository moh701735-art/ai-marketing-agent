# -*- coding: utf-8 -*-
"""v107: الفحص المسبق قبل رفع تيك توك + موافقة العميل على الفيديو العادي. لكل نوع حملة مدعوم: كود نظيف يمر، إضافات مكتشفة تمنع قبل أي كتابة، والتحويل بموافقة فقط."""
import json, os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, ".."))
from service import launch as L, prevalidate as PV, errdiag
from tests import test_actions as TA

CODE = "AbCdEf1234567890xyz=="
ACCT = {"id": "7593807340588253185", "name": "x", "currency": "IQD"}
FORMS = {
    "whatsapp": {"objective": "whatsapp", "whatsapp": "07701234567"},
    "traffic": {"objective": "traffic", "url": "https://t.me/+abcdefgh"},
    "leads": {"objective": "leads"},
    "sales": {"objective": "sales"},
    "views": {"objective": "views"},
}


def plan(obj, **extra):
    f = {"codes": CODE, "budget": "25000", "currency": "IQD", "days": "1", "name": "t", **FORMS[obj], **extra}
    p, err = L.build_plan(f, ACCT, {"countries": ["IQ"]}); assert not err, err; return p


class Static(unittest.TestCase):
    def test_01_params_never_carry_interactive_fields_and_flag_is_explicit_false(self):
        for obj in FORMS:
            p = plan(obj)["params"]
            for k in PV.FORBIDDEN_KEYS: self.assertNotIn(k, p, obj)
            self.assertIs(p["allow_plain_video"], False, obj); self.assertIsNone(L.validate_params(p, plan(obj)["usd"], "IQD"), obj)
        self.assertIs(plan("whatsapp", allow_plain_video=True)["params"]["allow_plain_video"], True)

    def test_02_card_shows_prechecks_and_consent_line_only_with_consent(self):
        c = dict(plan("whatsapp")["card"]); self.assertIn("الفحص المسبق", c); self.assertNotIn("الفيديو", c)
        c2 = dict(plan("whatsapp", allow_plain_video=True)["card"]); self.assertIn("بموافقتك", c2["الفيديو"])

    def test_03_forbidden_keys_fail_static_and_validate(self):
        p = dict(plan("whatsapp")["params"]); p["card_id"] = "1"
        self.assertEqual(PV.blocking(PV.static_checks(p))[0]["name"], "توافق الإعلان (CTA/الإضافات)")
        self.assertIsNotNone(L.validate_params(p, 16.0, "IQD"))
        q = dict(plan("whatsapp")["params"]); q["allow_plain_video"] = "yes"; self.assertEqual(L.validate_params(q, 16.0, "IQD"), "allow_plain_video")

    def test_04_addon_signal_levels(self):
        s, l = PV.addon_signal({"video_info": {"interactive_add_on_list": [{"id": 1}]}}); self.assertTrue(s)
        s, l = PV.addon_signal({"video_info": {"interactive_add_on_list": []}}); self.assertFalse(s)
        s, l = PV.addon_signal({"video_info": {"sticker_list": ["a"]}}); self.assertFalse(s); self.assertTrue(l)
        s, l = PV.addon_signal({"video_info": {"video_id": "v"}}); self.assertEqual((s, l), ([], []))

    def test_05_video_check_matrix(self):
        clean = [(CODE, {"video_info": {"video_id": "v"}}, "")]
        addon = [(CODE, {"video_info": {"interactive_add_on_list": [{"id": 1}]}}, "")]
        for obj in PV.MSG_OBJECTIVES:       # رسائل/نماذج + إضافات مكتشفة = منع
            ch = PV.video_check({"objective": obj}, addon); self.assertTrue(PV.blocking(ch), obj); self.assertIn("Interactive add-ons", PV.failure_text(ch))
        ch = PV.video_check({"objective": "traffic"}, addon); self.assertFalse(PV.blocking(ch)); self.assertTrue([c for c in ch if c["status"] == "warn"])      # زيارات: ما نمنع (تيك توك يقرر)
        for obj in FORMS:
            ch = PV.video_check({"objective": obj}, clean); self.assertFalse(PV.blocking(ch), obj); self.assertEqual([c["status"] for c in ch if c["name"] == "الإضافات التفاعلية"], ["unknown"])      # ما ندّعي «نظيف»
        ch = PV.video_check({"objective": "whatsapp"}, [(CODE, None, "Authorization expired")]); self.assertTrue(PV.blocking(ch)); self.assertIn("تفويض", PV.failure_text(ch))
        ch = PV.video_check({"objective": "whatsapp"}, [(CODE, None, "timeout reading")]); self.assertFalse(PV.blocking(ch)); self.assertEqual(ch[0]["status"], "unknown")


class Worker(unittest.TestCase):
    def go(self, obj, **k):
        pl = plan(obj); d = TA.Deps(**k); d.k["claim"] = d.row(pl["params"], usd=pl["usd"]); out = []; TA.wa.process_one(d, out.append); return d

    def test_10_clean_code_every_objective_reaches_broker_once(self):
        for obj in FORMS:
            d = self.go(obj); self.assertEqual(len(d.jobs), 1, obj); self.assertEqual(d.jobs[0]["op"], "tiktok.launch_spark"); self.assertEqual(len(d.reads), 1)
            self.assertIs(d.jobs[0]["params"]["allow_plain_video"], False); self.assertEqual(d.finished()[0][0], "done", obj)

    def test_11_addons_on_message_goal_block_before_any_write(self):
        vi = {"ok": True, "data": {"video_info": {"interactive_add_on_list": [{"id": 1}]}}}
        for obj in ("whatsapp", "leads"):
            d = self.go(obj, vinfo=vi); self.assertEqual(d.jobs, [], obj)
            (st, msg, res), = d.finished(); self.assertEqual(st, "failed"); self.assertIn("ما انخلق شي", msg); self.assertTrue(res["addons"])
            dg = errdiag.diagnose(msg, res, "tiktok_launch"); self.assertEqual(dg["cat"], "spark"); self.assertTrue(dg["plain_ok"])
        d = self.go("traffic", vinfo=vi); self.assertEqual(len(d.jobs), 1)      # زيارات: تيك توك يقرر والفشل الحرفي يظهر لو رفض

    def test_12_expired_authorization_blocks_and_read_failures_do_not(self):
        d = self.go("whatsapp", vinfo=RuntimeError("code expired")); self.assertEqual(d.jobs, [])      # _call يحوّل الاستثناء لرسالة، فيها «expired»
        d = self.go("whatsapp", vinfo={"ok": False, "error": {"class": "x", "message": "authorization expired"}}); self.assertEqual(d.jobs, []); self.assertIn("تفويض", d.finished()[0][1])
        d = self.go("whatsapp", vinfo={"ok": False, "error": {"class": "x", "message": "temporary glitch"}}); self.assertEqual(len(d.jobs), 1)

    def test_13_consent_param_reaches_broker_and_meta_snap_untouched(self):
        pl = plan("whatsapp", allow_plain_video=True); d = TA.Deps(); d.k["claim"] = d.row(pl["params"], usd=pl["usd"]); TA.wa.process_one(d, lambda m: None)
        self.assertIs(d.jobs[0]["params"]["allow_plain_video"], True)
        d = TA.Deps(); d.k["claim"] = d.row(TA.MP["params"], kind="meta_launch", ad_account=TA.FB["id"], currency="USD", usd=TA.MP["usd"]); TA.wa.process_one(d, lambda m: None)
        self.assertFalse(getattr(d, "reads", []))      # فيسبوك: ما في فحص تيك توك


class Isolation(unittest.TestCase):
    def test_20_errdiag_plain_ok_only_for_addons(self):
        self.assertFalse(errdiag.diagnose("كود Spark غير صالح", {}, "tiktok_launch")["plain_ok"])
        self.assertTrue(errdiag.diagnose("Optimization location doesn't support interactive add-ons", {}, "tiktok_launch")["plain_ok"])

    def test_21_rebuild_with_consent_keeps_everything_else(self):
        src = plan("whatsapp")["params"]; p2, err = L.rebuild_plan("tiktok_launch", src, ACCT, {"countries": ["IQ"]}, {"allow_plain_video": True}); self.assertIsNone(err)
        a = dict(p2["params"]); b = dict(src); self.assertIs(a.pop("allow_plain_video"), True); b.pop("allow_plain_video"); self.assertEqual(a, b)


class VideoLink(unittest.TestCase):
    """v108: مصدر الفيديو = كود Spark أو رابط فيديو (حصرياً)."""
    F = {"budget": "25000", "currency": "IQD", "days": "1", "name": "t", "objective": "traffic", "url": "https://t.me/+abcdefgh"}

    def build(self, **k):
        return L.build_plan({**self.F, **k}, ACCT, {"countries": ["IQ"]})

    def test_30_link_only_builds_plan_without_codes(self):
        pl, err = self.build(video_url="https://cdn.example.com/v/ad.mp4"); self.assertIsNone(err, err); p = pl["params"]
        self.assertEqual(p["video_url"], "https://cdn.example.com/v/ad.mp4"); self.assertNotIn("spark_codes", p); self.assertIsNone(L.validate_params(p, pl["usd"], "IQD"))
        c = dict(pl["card"]); self.assertIn("رابط الفيديو", c); self.assertNotIn("أكواد Spark", c)

    def test_31_code_only_unchanged(self):
        pl, err = self.build(codes=CODE); self.assertIsNone(err); self.assertEqual(pl["params"]["spark_codes"], [CODE]); self.assertNotIn("video_url", pl["params"])

    def test_32_both_or_neither_refused_unless_source_selected(self):
        _, err = self.build(codes=CODE, video_url="https://cdn.example.com/a.mp4"); self.assertIn("واحد بس", err)
        _, err = self.build(); self.assertIn("كود Spark", err)
        pl, err = self.build(codes=CODE, video_url="https://cdn.example.com/a.mp4", vsrc="link"); self.assertIsNone(err); self.assertIn("video_url", pl["params"]); self.assertNotIn("spark_codes", pl["params"])      # الراديو المختار هو المعتمد
        pl, err = self.build(codes=CODE, video_url="https://cdn.example.com/a.mp4", vsrc="code"); self.assertIsNone(err); self.assertIn("spark_codes", pl["params"]); self.assertNotIn("video_url", pl["params"])

    def test_33_bad_links_refused(self):
        for u in ("http://cdn.example.com/a.mp4", "ftp://x/a.mp4", "https://wa.me/9647701234567", "javascript:alert(1)", "https://x y.com/a.mp4"):
            _, err = self.build(video_url=u, vsrc="link"); self.assertTrue(err, u)

    def test_33b_page_links_refused_with_clear_reason(self):       # v108b: رابط vt.tiktok.com رفضه تيك توك «text-based media» حياً
        for u in ("https://vt.tiktok.com/ZSG2GMFMH/", "https://www.tiktok.com/@a/video/1", "https://www.facebook.com/reel/1", "https://fb.watch/abc/", "https://youtu.be/abcdefghijk", "https://www.instagram.com/reel/x/"):
            _, err = self.build(video_url=u, vsrc="link"); self.assertIn("مو ملف فيديو", err or "", u)
        _, err = self.build(video_url="https://cdn.example.com/x.mp4", vsrc="link"); self.assertIsNone(err)       # الروابط المباشرة تمر

    def test_34_validate_params_exclusive(self):
        pl, _ = self.build(video_url="https://cdn.example.com/a.mp4", vsrc="link"); p = dict(pl["params"])
        p["spark_codes"] = [CODE]; self.assertEqual(L.validate_params(p, pl["usd"], "IQD"), "video_url")
        p = dict(pl["params"]); p["video_url"] = "http://x/a.mp4"; self.assertEqual(L.validate_params(p, pl["usd"], "IQD"), "video_url")

    def test_35_worker_link_launch_skips_spark_precheck_and_reaches_broker(self):
        pl, _ = self.build(video_url="https://cdn.example.com/a.mp4", vsrc="link"); d = TA.Deps(); d.k["claim"] = d.row(pl["params"], usd=pl["usd"]); TA.wa.process_one(d, lambda m: None)
        self.assertEqual(len(d.jobs), 1); self.assertEqual(d.jobs[0]["params"]["video_url"], "https://cdn.example.com/a.mp4"); self.assertNotIn("spark_codes", d.jobs[0]["params"]); self.assertFalse(getattr(d, "reads", []))

    def test_36_rebuild_keeps_link_source(self):
        pl, _ = self.build(video_url="https://cdn.example.com/a.mp4", vsrc="link")
        p2, err = L.rebuild_plan("tiktok_launch", pl["params"], ACCT, {"countries": ["IQ"]}, {"allow_plain_video": True}); self.assertIsNone(err, err); self.assertEqual(p2["params"]["video_url"], "https://cdn.example.com/a.mp4"); self.assertNotIn("spark_codes", p2["params"])


class T124(unittest.TestCase):
    def test_split_codes(self):
        flag = {"data": {"item_info": {"interactive_add_on_list": [{"t": "POLL"}]}}}; ok = {"data": {"item_info": {"interactive_add_on_list": []}}}
        infos = [("a" * 12, ok, ""), ("b" * 12, flag, ""), ("c" * 12, None, "boom")]
        msg = {"objective": "whatsapp", "spark_codes": ["a" * 12, "b" * 12, "c" * 12]}
        self.assertEqual(PV.split_codes(msg, infos), (["a" * 12, "c" * 12], [2]))
        self.assertEqual(PV.split_codes({**msg, "objective": "traffic"}, infos), (msg["spark_codes"], []))
        self.assertEqual(PV.split_codes({**msg, "spark_codes": ["a" * 12, "b" * 12]}, [("a" * 12, flag, ""), ("b" * 12, flag, "")])[1], [])      # كله بإضافات: ما نتجاهل شي
        self.assertEqual(PV.split_codes(msg, [("a" * 12, flag, "x")] + infos[1:])[1], [2])      # فشل قراءة = يبقى

if __name__ == "__main__": unittest.main()
