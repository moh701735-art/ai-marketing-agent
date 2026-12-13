import importlib.util, os, unittest
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..")
spec = importlib.util.spec_from_file_location("nlu", os.path.join(ROOT, "actions", "campaign_nlu.py")); N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)
CS = [{"name": "جوان"}, {"name": "عبايه 2353"}, {"name": "رفلون 4785"}, {"name": "إنشاء عميل محتمل 20261210221342"}, {"name": "فستان صيفي"}, {"name": "فستان شتوي"}]
P = lambda t: (N.parse(t) or {}).get("intent")
M = lambda t: [c["name"] for c in N.match(t, CS)]


class T(unittest.TestCase):
    def test_01_status_phrases_iraqi(self):
        for t in ("شلون حملة جوان؟", "شكد صرفت جوان", "حملة جوان وضعها شنو", "تنتهي متى حملة جوان", "وين وصلت حملة جوآن؟", "كم رسالة جابت رفلون", "كم صرفت عبايه", "٥٠ رسالة جابت جوان شلون الوضع"):
            self.assertEqual(P(t), "status", t)

    def test_02_list_extend_pause_resume(self):
        for t in ("شنو حملاتي الشغالة", "اعرض حملاتي", "شلون كل حملاتي"): self.assertEqual(P(t), "list", t)
        self.assertEqual(P("مدد لي حملة جوان 6 ساعات"), "extend"); self.assertEqual(P("زيد جوان يومين"), "extend")
        self.assertEqual(P("وقف جوان"), "pause"); self.assertEqual(P("شغل حملة جوان"), "resume")

    def test_03_launch_and_chat_are_not_intercepted(self):
        for t in ("ارفع حملة جديدة 20 دولار كود AbCdEf123456", "اسوي حملة تيك توك", "مرحبا", "شكراً", "https://vt.tiktok.com/abc", "شلون ارفع حملة", "طفي حملة جوان"):      # «طفي حملة X» للمسار القديم
            self.assertIsNone(N.parse(t), t)

    def test_04_match_and_ambiguity(self):
        self.assertEqual(M("شلون حملة جوان؟"), ["جوان"]); self.assertEqual(M("وين وصلت حملة جوآن"), ["جوان"]); self.assertEqual(M("كم صرفت عبايه"), ["عبايه 2353"])
        self.assertEqual(sorted(M("وضع حملة فستان")), ["فستان شتوي", "فستان صيفي"])          # غامض ← المنادي يسأل
        self.assertEqual(M("وضع حملة فستان صيفي"), ["فستان صيفي"]); self.assertEqual(M("وضع حملة غير موجودة"), [])

    def test_05_hours(self):
        for t, h in (("مدد جوان 6 ساعات", 6), ("مدد جوان ساعتين", 2), ("مدد جوان يومين", 48), ("مدد جوان ٣ ايام", 72), ("مدد جوان ثلاث ساعات", 3), ("مدد جوان ساعة", 1), ("مدد جوان يوم", 24), ("مدد جوان", None), ("مدد جوان 1000 ساعة", 168)):
            self.assertEqual(N.parse_hours(t), h, t)

    def test_06_bare_name_only_short(self):
        self.assertEqual([c["name"] for c in N.bare_name("جوان", CS)], ["جوان"]); self.assertEqual(N.bare_name("مرحبا يا جوان كيفك اليوم شلونكم", CS), []); self.assertEqual(N.bare_name("ارفع جوان", CS), [])

    def test_07_remaining_text(self):
        self.assertIn("~6 ساعة", N.remaining_text(18, 1)[0]); self.assertIn("يوم", N.remaining_text(24, 3)[0]); self.assertIn("المدة المحددة", N.remaining_text(30, 1)[0]); self.assertIsNone(N.remaining_text("x", None)[1])
        self.assertIn("أقل من ساعة", N.remaining_text(23.5, 1)[0])


if __name__ == "__main__": unittest.main()
