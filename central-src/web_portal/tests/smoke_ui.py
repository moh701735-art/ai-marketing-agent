# -*- coding: utf-8 -*-
"""يبني صفحات حقيقية من pages.* (لوحة، موظف مفتوح ببطاقات، مراجعة، قائمة) كملفات HTML للفحص البصري. ثم: node tests/smoke_ui.cjs <نفس المجلد>  (Playwright: أحجام جوال/تابلت/كمبيوتر، تمرير أفقي، تداخل، أهداف لمس، لقطات PNG).
الاستعمال: python3 tests/smoke_ui.py <مجلد>"""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import pages as P
from service import wa_pages as WP

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ui"; os.makedirs(OUT, exist_ok=True)
UID = "11111111-2222-3333-4444-555555555555"; TOK = "b" * 32
ACC = [{"platform": "tiktok", "external_id": "7593807340588253185", "name": "boostpro13", "currency": "IQD", "enabled": True}, {"platform": "tiktok", "external_id": "7593807340588253186", "name": "حساب ثاني", "currency": "IQD", "enabled": True},
       {"platform": "meta", "external_id": "act_1143673748321865", "name": "Mohm FB", "currency": "USD", "enabled": True}, {"platform": "snapchat", "external_id": "6a7427d7-65a2-4afa-b756-aae4224b3111", "name": "Snap", "currency": "USD", "enabled": False}]
CAMP = [{"name": "حملة عبايه", "platform": "tiktok", "external_id": "1", "status": "ACTIVE", "created_at": "2026-12-03T10:00:00Z"}]
RC = lambda v, seq, **k: {"name": "حملة حسن — عبايات نسائية", "plat": "تيك توك", "v": v, "verdict": {"weak": "ضعيفة", "strong": "ناجحة", "ok": "عادية", "learning": "تتعلّم"}[v], "seq": seq, "hint": "اكتب «تبديل %d» أو «طفّي %d»" % (seq, seq),
                          "rows": [["صرف اليوم", "40,000 د.ع (≈$25.72)"], ["الصرف الكلي", "120,000 د.ع (≈$77.17)"], ["النتائج", "19 رسالة"], ["سعر الرسالة", "6,315 د.ع (≈$4.06)"], ["الظهور", "26,470"], ["CTR", "0.56%"]], **k}
CARD = [["الحساب", "boostpro13 (IQD)"], ["المنصة", "تيك توك"], ["الهدف", "محادثات واتساب"], ["الميزانية الإجمالية", "25,000 د.ع (≈$16.08)"], ["المدة", "يوم واحد"], ["الدول", "العراق"], ["العمر", "18–45"], ["الجنس", "نساء"], ["اللغة", "العربية"], ["التفاصيل", "جمهور محفوظ: جمهور 1 — 49 اهتمام"]]
MSGS = [{"role": "user", "msg_id": 1, "body": "ارفع حملة واتساب 20 الف بحساب boostpro13"}, {"role": "assistant", "msg_id": 2, "body": "جهّزت لك الحملة. راجعها وأكّد:", "payload": {"card": CARD, "confirm": {"action_id": UID, "token": TOK}}},
        {"role": "assistant", "msg_id": 3, "body": "📊 تقرير الساعة — عندك 3 حملة شغّالة\n✅ ناجحة 1 · ⚠️ ضعيفة 1 · ⏳ تتعلّم 1", "payload": {"kind": "report"}},
        {"role": "assistant", "msg_id": 4, "body": "x", "payload": {"kind": "report", "rcard": RC("weak", 1)}}, {"role": "assistant", "msg_id": 5, "body": "x", "payload": {"kind": "report", "rcard": RC("strong", 2, hint="ناجحة! اكتب «كرر 2»")}},
        {"role": "assistant", "msg_id": 6, "body": "⏸ توقفت حملة «عبايه»: صرفت 0.50$ بدون نتائج.", "payload": {"kind": "stop"}}]
LINKS = {"meta_share": "/link/facebook-share", "meta": "/link/facebook", "snapchat": "/link/snapchat"}
WHO = {"name": "محمد", "email": "m@x.co", "status": "READY", "user_id": UID, "new_orders": 2}


def build():
    P.CTX.__dict__.clear(); P.CTX.who = WHO; P.CTX.csrf = TOK; P.CTX.path = "/"
    pages = {"dashboard": P.dashboard_page(TOK, WHO, ACC, CAMP, chat={"pending": False, "messages": MSGS, "unread": 2}, links=LINKS),
             "dashboard_nolink": P.dashboard_page(TOK, {**WHO, "status": "TESTING"}, [], [], chat={"pending": True, "messages": MSGS[:1]}, links=LINKS),
             "preview": P.preview_page(TOK, {"external_id": "7593807340588253185"}, {"card": CARD, "kind": "tiktok_launch"}, UID, TOK)}
    P.CTX.path = "/wa-numbers"
    NUMS = [{"id": "11111111-0000-0000-0000-00000000000%d" % i, "name": n, "phone": "+96477012345%02d" % i, "country_code": "+964", "country": "العراق", "ad_account": "7593807340588253185", "status": st, "detail": d, "enabled": en, "note": "", "created_at": "2026-12-03T10:00:00", "checked_at": "2026-12-03T10:05:00", "checking": False, "campaigns": c}
            for i, (n, st, d, en, c) in enumerate((("خدمة العملاء", "linked", "مربوط بتيك توك (مصدر رسائل موجود لهذا الرقم)", True, 3), ("المبيعات", "not_linked", "ما لقينا مصدر رسائل لهذا الرقم بهذا الحساب الإعلاني. اربطه من تيك توك.", True, 0), ("رقم قديم", "unsupported", "تيك توك ما يسمح بقراءة مصادر الرسائل لهذا الحساب.", False, 0), ("جديد", "checking", "", True, 0)), 1)]
    pages["wa_numbers"] = WP.wa_numbers_page(TOK, {"enabled": True, "max": 30, "used": 4}, NUMS, ACC[:2])
    pages["wa_picker"] = P.account_page(TOK, WHO, ACC[0], True, [], opts={"countries": ["IQ"], "audiences": [], "wa_numbers": [{"id": NUMS[0]["id"], "name": NUMS[0]["name"], "phone": NUMS[0]["phone"]}]})
    pages["meta_form"] = P.meta_account_page(TOK, WHO, ACC[2], True, [], pgs=[{"id": "12345678901", "name": "صفحة المتجر", "ig": True}], countries=["IQ", "SA", "KW", "AE", "QA"])
    P.CTX.path = "/campaigns"; pages["menu"] = pages["dashboard"]
    for k, h in pages.items(): open(os.path.join(OUT, k + ".html"), "w", encoding="utf-8").write(h)
    return pages


def main():
    build(); print("built", OUT); return 0


if __name__ == "__main__": sys.exit(main())
