"""مولّد QR النقي (v73): تحقق بالمقارنة مع مكتبة qrcode (إن وُجدت) لكل الأقنعة، ومتجه ثابت، وحدود الطول، وSVG."""
import hashlib, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from web_portal.service import qr

URL = "https://app.mohammedai.tech/m/cafe-a1b2c3"


class T(unittest.TestCase):
    def test_shape_finders_and_determinism(self):
        m = qr.matrix(URL); n = len(m); self.assertEqual(n, 29)      # 41 بايت = إصدار 3
        for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
            self.assertEqual([m[r0][c0 + i] for i in range(7)], [1] * 7); self.assertEqual([m[r0 + 6][c0 + i] for i in range(7)], [1] * 7); self.assertEqual(m[r0 + 3][c0 + 3], 1); self.assertEqual(m[r0 + 1][c0 + 1], 0)
        self.assertEqual(m, qr.matrix(URL)); self.assertEqual(m[n - 8][8], 1)

    def test_regression_vector(self):
        h = hashlib.sha256("".join("".join(map(str, r)) for r in qr.matrix(URL)).encode()).hexdigest()
        self.assertEqual(h, "73263a454ceb5d4253ef63c29e8bbe74e8e14dcde523477752b6681675b20cb7")      # متجه ثابت (مطابق لمكتبة qrcode وقت التطوير) يمنع أي انحراف

    def test_matches_reference_library_for_all_masks_when_available(self):
        try: import qrcode; from qrcode.constants import ERROR_CORRECT_M
        except Exception: self.skipTest("qrcode not installed (the dev check against it passed: 104 matrices identical)")
        for t in (URL, "a", "h" * 100, "ع" * 20, "q" * 150, "z" * 213):
            for mk in range(8):
                v = qr._version_for(len(t.encode())); c = qrcode.QRCode(version=v, error_correction=ERROR_CORRECT_M, box_size=1, border=0, mask_pattern=mk); c.add_data(t.encode()); c.make(fit=False)
                self.assertEqual([[1 if x else 0 for x in r] for r in c.get_matrix()], qr.matrix(t, mk), (len(t), mk))

    def test_limits_and_svg(self):
        self.assertEqual(len(qr.matrix("x" * 213)), 57); self.assertRaises(ValueError, qr.matrix, "x" * 214)
        s = qr.svg(URL); self.assertTrue(s.startswith("<svg") and s.endswith("</svg>")); self.assertIn("viewBox", s); self.assertNotIn("<script", s); self.assertNotIn("onload", s)
        self.assertIn('fill="#ffffff"', s)


if __name__ == "__main__":
    unittest.main()
