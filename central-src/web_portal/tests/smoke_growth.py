# -*- coding: utf-8 -*-
"""يبني صفحات الفحص المجاني (نموذج، تقرير صاحب التحليل، التقرير العام، الباقات، مركز النمو) كملفات HTML للفحص البصري: node tests/smoke_growth.cjs <مجلد>
الاستعمال: python3 tests/smoke_growth.py <مجلد>"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from service import growth_analyze as ga, growth_pages as gp, pages as P

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/growth"; os.makedirs(OUT, exist_ok=True); TOK = "b" * 43; SH = "c" * 48
INP, _ = ga.parse_form({"platform": "tiktok", "objective": "messages", "currency": "IQD", "spend": "25000", "messages": "30", "impressions": "40000", "clicks": "300", "visits": "150", "days": "2"})
FULL, PUB = ga.analyze(INP, True), ga.analyze(INP, False)
OWN = {"platform": "tiktok", "objective": "messages", "input": INP, "result": FULL, "show_nums": False, "ai_status": "done", "ai_text": "حملتك تمشي بشكل مقبول بس تحتاج صبر شوي. جرّب تغيّر الفيديو وخلّ الباقي ثابت.", "png_status": "pending", "reports_on": True, "created_at": "2026-12-06", "age_s": 400}
OV = {"cfg": {"analyzer_on": True, "reports_on": True, "ai_on": True, "referrals_on": False, "digest_on": False, "free_per_day": 3, "global_per_day": 500, "ai_per_day": 100, "ai_per_hour": 20, "ai_cost_usd": 0.01},
      "checks_7d": 42, "checks_30d": 130, "ai_done_7d": 30, "ai_capped_7d": 2, "ai_failed_7d": 1, "ai_calls_30d": 120, "visitors_7d": 77, "events_7d": {"check_view": 90, "check_done": 42, "cta_signup": 9, "share_click": 6, "landing_view": 300},
      "daily": [{"d": "2026-11-%02d" % (23 + i) if i < 8 else "2026-12-%02d" % (i - 7), "views": (i * 7) % 11, "starts": 3, "done": (i * 5) % 7} for i in range(14)], "audit": [{"actor": "x", "action": "cfg_set", "at": "2026-12-06T10:00"}]}


def build():
    P.CTX.__dict__.clear(); P.CTX.csrf = TOK; P.CTX.path = "/check"
    pages = {"form": gp.form_page(TOK), "form_error": gp.form_page(TOK, gp.err_text("spend"), {"platform": "snapchat", "spend": "0"}), "report": gp.report_page(OWN, "a" * 43, SH, "https://app.example.test", TOK),
             "public": gp.public_page({"platform": "tiktok", "objective": "messages", "result": PUB, "ai_text": OWN["ai_text"], "png_status": "done", "created_at": "2026-12-06"}, SH, "https://app.example.test", TOK), "plans": gp.plans_public(),
             "weak": gp.report_page({**OWN, "result": ga.analyze(ga.parse_form({"platform": "facebook", "objective": "traffic", "currency": "USD", "spend": "8", "clicks": "50", "visits": "20", "impressions": "90000"})[0], True), "ai_status": "capped"}, "a" * 43, SH, "https://app.example.test", TOK)}
    P.CTX.who = {"name": "محمد", "email": "m@x.co", "status": "READY", "user_id": "u1"}; P.CTX.path = "/admin/growth"; pages["admin"] = gp.admin_page(TOK, OV, "ok")
    for k, h in pages.items(): open(os.path.join(OUT, k + ".html"), "w", encoding="utf-8").write(h)
    return pages


if __name__ == "__main__": print(sorted(build()))
