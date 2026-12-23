# -*- coding: utf-8 -*-
"""ملخص الموظف الذكي اليومي (v84d): وحدة نقية بدون شبكة/قاعدة/ذكاء اصطناعي. يُبنى فقط من بطاقات التقرير الساعي اللي أنتجها الموظف أصلاً (review.card)، يعني بيانات فعلية حديثة؛
أي اتجاه (ارتفاع التكلفة/ما في نتائج جديدة) يُحسب بمقارنة تقريرين مخزّنين بفارق 12–36 ساعة، وإذا ما في تقرير سابق ما ندّعي اتجاهاً. بيانات قديمة (>3 ساعات) ← ما في ملخص ولا تنبيه.
أي اقتراح تغيير على حملة/ميزانية/حساب يمر بمسار الموظف الحالي (بطاقة مراجعة + تأكيد)، وهذا الملخص ما ينفّذ شي."""
import re

FRESH_H = 3.0                     # أقدم من هذا ← ما في ملخص
COST_UP = 1.20                    # ارتفاع تكلفة النتيجة ≥20% بين التقريرين (عتبة إرشادية)
STALL_SPEND = 1.0                 # صرف ≥1$ بين التقريرين بدون نتيجة جديدة = «ما جابت نتائج»
EVAL = ("strong", "ok", "weak", "learning")
TESTS = ("جرّب فيديوين بنفس الميزانية والجمهور: واحد يبدأ بالعرض مكتوب بأول ثانيتين والثاني بدونه، وقارن بعد يوم كامل.",
         "جرّب جمهوراً بعمر أو جنس مختلف لنفس الإعلان بميزانية صغيرة، وقارن سعر النتيجة.",
         "غيّر أول 3 ثواني من الفيديو فقط (وجه شخص يتكلم مقابل لقطة المنتج) وخلّ الباقي ثابت.",
         "جرّب نص إعلان بسؤال مباشر مقابل عرض خاص، وقارن عدد النتائج.")
_USD = re.compile(r"\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)")
_NUM = re.compile(r"([0-9][0-9,]*(?:\.[0-9]+)?)")


def _f(m): return float(m.group(1).replace(",", "")) if m else None


def parse_card(c):
    """بطاقة rcard (من review.card) ← {name, plat, v, spend, results, cost, label} أو None. الأرقام تُقرأ من نصوص منسّقة بالكود (دولار بين $…)."""
    if not isinstance(c, dict) or not c.get("name"): return None
    d = {"name": str(c["name"])[:50], "plat": str(c.get("plat") or ""), "v": str(c.get("v") or ""), "spend": None, "results": None, "cost": None, "label": "نتيجة"}
    for r in c.get("rows") or []:
        if not (isinstance(r, (list, tuple)) and len(r) == 2): continue
        lab, val = str(r[0]), str(r[1])
        if lab == "الصرف الكلي": d["spend"] = _f(_USD.search(val))
        elif lab == "النتائج":
            d["results"] = _f(_NUM.search(val)); d["label"] = " ".join(val.split()[1:]) or "نتيجة"
        elif lab.startswith("سعر ال"): d["cost"] = _f(_USD.search(val))
    return d


def _key(d): return (d["plat"], d["name"])


def build(now, prev, day_index=0):
    """now/prev = {"age_s": ثواني، "cards": [rcard…]} أو None. ترجع dict الملخص أو None (بيانات قديمة/ناقصة = لا ملخص). day_index يختار فكرة الاختبار (ثابتة لليوم)."""
    if not isinstance(now, dict) or not now.get("cards") or float(now.get("age_s") or 1e9) > FRESH_H * 3600: return None
    cur = [d for d in (parse_card(c) for c in now["cards"]) if d]; act = [d for d in cur if d["v"] in EVAL]
    if not act: return None
    pm = {}
    if isinstance(prev, dict) and prev.get("cards") and 12 * 3600 <= float(prev.get("gap_s") or 0) <= 36 * 3600:      # gap_s = الفارق بين آخر تقرير والسابق (تحسبه القاعدة)
        pm = {_key(d): d for d in (parse_card(c) for c in prev["cards"]) if d}
    best = None
    ranked = [d for d in act if d["v"] in ("strong", "ok") and d["results"] and d["cost"] is not None]
    if ranked: best = min(ranked, key=lambda d: (0 if d["v"] == "strong" else 1, d["cost"]))
    weak = [d for d in act if d["v"] == "weak"]
    cost_up, stalled = [], []
    for d in act:
        p = pm.get(_key(d))
        if not p: continue
        if d["cost"] is not None and p["cost"] is not None and p["cost"] > 0 and d["cost"] >= p["cost"] * COST_UP: cost_up.append({"name": d["name"], "was": p["cost"], "now": d["cost"], "label": d["label"]})
        if d["spend"] is not None and p["spend"] is not None and d["results"] is not None and p["results"] is not None and d["spend"] - p["spend"] >= STALL_SPEND and d["results"] <= p["results"]:
            stalled.append({"name": d["name"], "spend": round(d["spend"] - p["spend"], 2)})
    sp = [d["spend"] for d in act if d["spend"] is not None]; rs = [d["results"] for d in act if d["results"] is not None]
    spend_total = round(sum(sp), 2) if sp else None; delta = None
    if pm:
        pairs = [(d["spend"], pm[_key(d)]["spend"]) for d in act if _key(d) in pm and d["spend"] is not None and pm[_key(d)]["spend"] is not None]
        if pairs: delta = round(sum(a - b for a, b in pairs), 2)
    tips = []
    if weak: tips.append("راجع الجمهور وجرّب تصميماً جديداً للحملات الضعيفة، وإذا تريد إيقافها قول لي «طفّي …».")
    if cost_up: tips.append("ارتفاع تكلفة النتيجة غالباً إشارة تعب بالتصميم أو الجمهور: جرّب فيديو جديد بجمهور قريب.")
    if stalled: tips.append("حملة صرفت بدون نتائج جديدة: افتح التقرير وقرر تطفيها أو تغيّر الجمهور، وأنا أجهّز لك البديل لو طلبت.")
    if best and best["v"] == "strong": tips.append("حملتك الناجحة تستاهل التكرار: اطلب مني «كرر» بميزانية قريبة وخلّ الأصلية شغالة للمقارنة.")
    if not tips: tips.append("الأمور مستقرة؛ لا تغيّر شي بدون سبب، وتابع الأرقام.")
    parts = ["أهلاً بك، راجعت نتائج حملاتك."]
    if best: parts.append("أفضل حملة عندك «%s» وسعر ال%s فيها $%s." % (best["name"], best["label"], round(best["cost"], 2)))
    if weak: parts.append("عندك %d حملة تحتاج مراجعة: %s." % (len(weak), "، ".join("«%s»" % d["name"] for d in weak[:3])))
    if cost_up: parts.append("ارتفعت تكلفة «%s» من $%s إلى $%s." % (cost_up[0]["name"], round(cost_up[0]["was"], 2), round(cost_up[0]["now"], 2)))
    if stalled: parts.append("«%s» صرفت $%s بدون نتائج جديدة." % (stalled[0]["name"], stalled[0]["spend"]))
    if not (best or weak or cost_up or stalled): parts.append("ما في شي يحتاج تدخل الحين، وبعض الحملات جديدة وبياناتها قليلة.")
    return {"text": " ".join(parts), "best": best, "review": [{"name": d["name"]} for d in weak], "cost_up": cost_up, "stalled": stalled, "spend_total": spend_total, "spend_delta": delta,
            "results_total": round(sum(rs)) if rs else None, "campaigns": len(act), "compared": bool(pm), "tips": tips[:3], "test_idea": TESTS[int(day_index) % len(TESTS)], "age_min": int(float(now["age_s"]) // 60)}
