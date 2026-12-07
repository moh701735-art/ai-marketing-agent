# -*- coding: utf-8 -*-
"""يبني صفحات الفحص المجاني (نموذج، تقرير صاحب التحليل، التقرير العام، الباقات، مركز النمو) كملفات HTML للفحص البصري: node tests/smoke_growth.cjs <مجلد>
الاستعمال: python3 tests/smoke_growth.py <مجلد>"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from service import growth_analyze as ga, growth_digest as gd, growth_pages as gp, pages as P

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/growth"; os.makedirs(OUT, exist_ok=True); TOK = "b" * 43; SH = "c" * 48
INP, _ = ga.parse_form({"platform": "tiktok", "objective": "messages", "currency": "IQD", "spend": "25000", "messages": "30", "impressions": "40000", "clicks": "300", "visits": "150", "days": "2"})
FULL, PUB = ga.analyze(INP, True), ga.analyze(INP, False)
OWN = {"platform": "tiktok", "objective": "messages", "input": INP, "result": FULL, "show_nums": False, "ai_status": "done", "ai_text": "حملتك تمشي بشكل مقبول بس تحتاج صبر شوي. جرّب تغيّر الفيديو وخلّ الباقي ثابت.", "png_status": "pending", "reports_on": True, "created_at": "2026-12-06", "age_s": 400}
OV = {"cfg": {"analyzer_on": True, "reports_on": True, "ai_on": True, "referrals_on": False, "digest_on": False, "free_per_day": 3, "global_per_day": 500, "ai_per_day": 100, "ai_per_hour": 20, "ai_cost_usd": 0.01},
      "checks_7d": 42, "checks_30d": 130, "ai_done_7d": 30, "ai_capped_7d": 2, "ai_failed_7d": 1, "ai_calls_30d": 120, "visitors_7d": 77, "events_7d": {"check_view": 90, "check_done": 42, "cta_signup": 9, "share_click": 6, "landing_view": 300},
      "daily": [{"d": "2026-11-%02d" % (23 + i) if i < 8 else "2026-12-%02d" % (i - 7), "views": (i * 7) % 11, "starts": 3, "done": (i * 5) % 7} for i in range(14)], "audit": [{"actor": "x", "action": "cfg_set", "at": "2026-12-06T10:00"}]}


REFD = {"code": "ab12cd34", "registered": 5, "qualified": 2, "pending": 1, "granted": 1, "rule": {"days": 30, "credit_usd": 5, "discount_pct": 10, "hold_days": 7},
        "rewards": [{"status": "pending", "days": 30, "credit_usd": 5, "discount_pct": 10, "at": "2026-12-06"}, {"status": "granted", "days": 30, "credit_usd": 0, "discount_pct": 0, "at": "2026-11-20"}],
        "history": [{"n": i, "status": "qualified" if i % 3 == 0 else "registered", "at": "2026-12-0%d" % (i % 9 + 1)} for i in range(5, 0, -1)]}
OV["ref"] = {"attr": {"registered": 5, "qualified": 2, "rejected": 1}, "rewards": {"pending": 1, "approved": 1, "granted": 1}, "rejected": {"same_phone": 1},
             "queue": [{"reward_id": "11111111-1111-1111-1111-111111111111", "status": "pending", "days": 30, "credit_usd": 5, "discount_pct": 10, "referrer": "boss@x.co", "referred": "friend@x.co", "flags": ["same_ip"], "created_at": "2026-12-06", "days_applied": False, "manual_done": False},
                       {"reward_id": "22222222-2222-2222-2222-222222222222", "status": "approved", "days": 30, "credit_usd": 5, "discount_pct": 0, "referrer": "a@x.co", "referred": "b@x.co", "flags": [], "created_at": "2026-12-05", "days_applied": True, "manual_done": False}]}
OV["cfg"].update({"ref_days": 30, "ref_credit_usd": 5, "ref_discount_pct": 10, "ref_hold_days": 7, "ref_per_ip_day": 3, "ref_max_per_user": 100, "referrals_on": True})
OV["stats"] = {"days": 30, "visitors": 320, "check_view": 140, "check_start": 90, "check_done": 70, "shares": 21, "report_views": 33, "report_visitors": 25, "ref_clicks": 12, "signups": 31, "paid": 6,
               "sources": [{"src": "check", "signups": 14, "paid": 4}, {"src": "referral", "signups": 8, "paid": 2}, {"src": "report", "signups": 5, "paid": 0}, {"src": "other", "signups": 4, "paid": 0}], "retention": {"eligible": 4, "active": 3}, "ref": {}}


def _digest():
    from web_portal.actions import review
    C = lambda n, v, sp, rs, co: review.card({"name": n, "plat": "tiktok", "v": v, "obj": "whatsapp", "cur": "IQD", "spend_usd": sp, "results": rs, "cost": co, "impressions": 20000, "clicks": 200, "spend_today_usd": 3})
    return gd.build({"age_s": 1500, "cards": [C("عبايات نسائية", "strong", 20, 80, 0.25), C("حملة الأحذية", "weak", 9, 3, 3.0), C("منتج جديد", "learning", 1.5, 1, 1.5)]},
                    {"gap_s": 24 * 3600, "cards": [C("عبايات نسائية", "ok", 12, 40, 0.30), C("حملة الأحذية", "ok", 5, 3, 1.67)]}, 3)


def build():
    P.CTX.__dict__.clear(); P.CTX.csrf = TOK; P.CTX.path = "/check"
    pages = {"form": gp.form_page(TOK), "form_error": gp.form_page(TOK, gp.err_text("spend"), {"platform": "snapchat", "spend": "0"}), "report": gp.report_page(OWN, "a" * 43, SH, "https://app.example.test", TOK),
             "public": gp.public_page({"platform": "tiktok", "objective": "messages", "result": PUB, "ai_text": OWN["ai_text"], "png_status": "done", "created_at": "2026-12-06"}, SH, "https://app.example.test", TOK), "plans": gp.plans_public(),
             "weak": gp.report_page({**OWN, "result": ga.analyze(ga.parse_form({"platform": "facebook", "objective": "traffic", "currency": "USD", "spend": "8", "clicks": "50", "visits": "20", "impressions": "90000"})[0], True), "ai_status": "capped"}, "a" * 43, SH, "https://app.example.test", TOK)}
    P.CTX.who = {"name": "محمد", "email": "m@x.co", "status": "READY", "user_id": "u1"}; P.CTX.path = "/referrals"; pages["referrals"] = gp.referrals_page(REFD, "https://app.example.test/ref/ab12cd34"); P.CTX.path = "/"; pages["digest"] = P.page("لوحة", gp.CSS + gp.digest_card(_digest())); P.CTX.path = "/admin/growth"; pages["admin"] = gp.admin_page(TOK, OV, "ok")
    for k, h in pages.items(): open(os.path.join(OUT, k + ".html"), "w", encoding="utf-8").write(h)
    return pages


if __name__ == "__main__": print(sorted(build()))
