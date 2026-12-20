# -*- coding: utf-8 -*-
"""v129: كل منصة بمسارها: منصة مغلقة لعميل (features.<p>=false) تظهر معطّلة بسبب واضح من البداية، والأخرى ما تتأثر؛ وكارد الفشل حسب المنصة."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from service import pages as P, errdiag as E

ACC = [{"platform": "tiktok", "external_id": "7593807340588253185", "name": "tt", "currency": "USD"},
       {"platform": "meta", "external_id": "act_123456789", "name": "fb", "currency": "USD"}]


class T(unittest.TestCase):
    def setUp(self): P.CTX.__dict__.clear(); P.CTX.who = {"name": "علي", "status": "READY", "plan": {}}; P.CTX.csrf = "tok"; P.CTX.path = "/launch"

    def test_meta_blocked_tiktok_open(self):
        h = P.launch_platforms_page(ACC, {"tiktok": True, "meta": False, "snapchat": True})
        self.assertIn("موقوف مؤقتاً", h); self.assertIn("مربوط وظاهر عندنا", h); self.assertIn("إدارة الحملات", h); self.assertIn("wa.me/", h)
        self.assertIn('href="/launch?p=tiktok"', h); self.assertNotIn('href="/launch?p=meta"', h)

    def test_tiktok_blocked_meta_open(self):
        h = P.launch_platforms_page(ACC, {"tiktok": False, "meta": True})
        self.assertIn("تيك توك موقوف مؤقتاً", h); self.assertIn('href="/launch?p=meta"', h); self.assertNotIn('href="/launch?p=tiktok"', h)

    def test_no_flags_is_unchanged(self):
        for fl in (None, {}, {"meta": True, "tiktok": True}):
            h = P.launch_platforms_page(ACC, fl); self.assertNotIn("موقوف مؤقتاً", h); self.assertIn('href="/launch?p=meta"', h)

    def test_blocked_page(self):
        h = P.blocked_page("meta"); self.assertIn("موقوف مؤقتاً", h); self.assertIn("ما انخلق شي", h); self.assertIn('href="/launch"', h)

    def test_errdiag_per_platform(self):
        m = "رفض: platform_not_enabled [forbidden]"
        fb = E.diagnose(m, {"stage": "account"}, "meta_launch"); tt = E.diagnose(m, {}, "tiktok_launch"); sn = E.diagnose(m, {}, "snap_launch"); un = E.diagnose(m, {})
        self.assertTrue(all(d["cat"] == "not_enabled" for d in (fb, tt, sn, un)))
        self.assertIn("فيسبوك", fb["title"]); self.assertIn("ميتا", fb["why"]); self.assertNotIn("تيك توك (أو المنصة", fb["why"])
        self.assertIn("تيك توك", tt["title"]); self.assertIn("سناب", sn["title"]); self.assertIn("المنصة المطلوبة", un["why"])


if __name__ == "__main__": unittest.main()
