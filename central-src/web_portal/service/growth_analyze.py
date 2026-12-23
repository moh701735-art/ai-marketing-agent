# -*- coding: utf-8 -*-
"""الفحص الإعلاني المجاني (v84a): وحدة نقية بدون شبكة/قاعدة. كل الأرقام تُحسب هنا بالكود؛ الذكاء الاصطناعي (لاحقاً) يكتب سردية فقط من ملخص بدون مبالغ مطلقة، ولا يُقبل نصه إذا فيه رقم مو من الملخص.
القواعد الصارمة: لا نخترع نتائج، البيانات الناقصة تُذكر صراحة، «رسائل ≠ مبيعات»، ولا حكم بالسعر إلا للرسائل (نفس عتبات الموظف الذكي actions/review.py). المؤشرات الإرشادية الأخرى تُوصف إرشادية (مو معيار رسمي)."""
import re

FX = 1555.0
GOOD_COST, OK_COST, ZERO_SPEND, MIN_SPEND = 0.40, 0.60, 0.50, 1.0      # نفس review.GOOD_COST/OK_COST/ZERO_SPEND/MIN_SPEND (يتحقق منها test_growth)
LOW_CTR, LOW_VISIT_RATE = 0.5, 60.0                                    # مؤشرات إرشادية %: ظهور→نقر أقل من 0.5%، نقر→زيارة أقل من 60% (مو معيار رسمي)
PLATFORMS = {"tiktok": "تيك توك", "facebook": "فيسبوك", "instagram": "إنستغرام", "snapchat": "سناب شات"}
OBJECTIVES = {"messages": "رسائل / محادثات", "traffic": "زيارات للموقع", "views": "مشاهدات فيديو", "engagement": "تفاعل", "sales": "مبيعات", "leads": "عملاء محتملين", "other": "هدف آخر"}
COUNT_KEYS = ("impressions", "views", "clicks", "visits", "messages", "leads", "sales")
COUNT_AR = {"impressions": "مرات الظهور", "views": "المشاهدات", "clicks": "النقرات", "visits": "الزيارات", "messages": "الرسائل", "leads": "العملاء المحتملين", "sales": "المبيعات"}
RES_KEY = {"messages": "messages", "traffic": "visits", "views": "views", "sales": "sales", "leads": "leads"}      # النتيجة الأساسية لكل هدف
RES_AR = {"messages": "رسالة", "visits": "زيارة", "clicks": "نقرة", "views": "مشاهدة", "sales": "عملية بيع", "leads": "عميل محتمل"}
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")
VERDICT = {"strong": ("قوية", "✅"), "ok": ("مقبولة", "🟡"), "weak": ("ضعيفة", "⚠️"), "learning": ("جديدة (بيانات قليلة)", "⏳"), "nobench": ("بدون معيار", "➖"), "nodata": ("بيانات ناقصة", "❔")}
DISCLAIMER = "هذا تحليل أولي بالأرقام اللي دخلتها فقط، وما يضمن نتيجة. عدد الرسائل مو عدد المبيعات."
TEST_IDEAS = {
    "messages": "جرّب فيديوين بنفس الميزانية والجمهور: واحد يبدأ بالعرض/السعر مكتوب بأول ثانيتين، والثاني بدون سعر. قارن سعر الرسالة بعد يوم كامل.",
    "traffic": "جرّب عنوانين مختلفين لنفس الإعلان (واحد بفائدة والثاني بعرض)، وقارن نسبة النقر ونسبة من وصل لصفحتك فعلاً.",
    "views": "جرّب أول 3 ثواني بشكلين: وجه شخص يتكلم مباشرة مقابل لقطة المنتج، وقارن نسبة من كمّل المشاهدة.",
    "engagement": "جرّب سؤالاً مباشراً بأول الإعلان مقابل عرض خاص، وقارن عدد التفاعلات بنفس الميزانية.",
    "sales": "جرّب عرضاً بضمان/توصيل مجاني مكتوب بوضوح مقابل نفس الإعلان بدونه، وقارن سعر البيع بعد ما تتجمع بيانات كافية.",
    "leads": "جرّب نموذجاً أقصر (حقلين فقط) مقابل نموذجك الحالي، وقارن عدد العملاء المحتملين وجودتهم.",
    "other": "غيّر عنصراً واحداً فقط (الصورة أو العنوان أو الجمهور) وخلّ الباقي ثابت، حتى تعرف شنو اللي أثّر.",
}
PLAT_TIPS = {"tiktok": "فيديو عمودي 9:16 بصوت أو نص واضح من أول ثانية.", "facebook": "نص قصير فوق الفيديو + صورة/فيديو واضح على الموبايل.", "instagram": "ريلز عمودي أول ثانيتين قوية، ونص قليل على الشاشة.", "snapchat": "فيديو قصير عمودي كامل الشاشة وفكرة وحدة واضحة."}


def _digits(v): return str(v if v is not None else "").translate(AR_DIGITS).replace(",", "").replace(" ", "").strip()


def _num(v, mx):
    s = _digits(v)
    if not re.fullmatch(r"\d{1,12}(\.\d{1,4})?", s): return None
    x = float(s); return x if 0 <= x <= mx else None


def parse_form(f):
    """f: dict من النموذج ← (inp, err). err ∈ platform|objective|currency|spend|number:<key>|days. المدخلات أرقام فقط (لا اسم/هاتف/رابط)."""
    g = lambda k: " ".join(str((f or {}).get(k, "") or "").split())[:40]
    plat, obj, cur = g("platform"), g("objective"), g("currency").upper()
    if plat not in PLATFORMS: return None, "platform"
    if obj not in OBJECTIVES: return None, "objective"
    if cur not in ("IQD", "USD"): return None, "currency"
    sp = _num(g("spend"), 1e12)
    if sp is None or sp <= 0: return None, "spend"
    spend_usd = round(sp / FX, 2) if cur == "IQD" else round(sp, 2)
    if spend_usd <= 0 or spend_usd > 1_000_000: return None, "spend"
    inp = {"platform": plat, "objective": obj, "currency": cur, "spend": int(sp) if sp == int(sp) else sp, "spend_usd": spend_usd}
    for k in COUNT_KEYS:
        raw = _digits(g(k))
        if not raw: continue
        x = _num(raw, 2e9)
        if x is None or x != int(x): return None, "number:" + k
        inp[k] = int(x)
    raw = _digits(g("days"))
    if raw:
        d = _num(raw, 365)
        if d is None or d != int(d) or d < 1: return None, "days"
        inp["days"] = int(d)
    return inp, None


def _r(x, n=2): return None if x is None else round(x, n)


def metrics(inp):
    """كل النسب من المدخلات فقط؛ None لو ما تكفي البيانات."""
    sp = inp["spend_usd"]; im, ck, vs, ms, sl = (inp.get(k) for k in ("impressions", "clicks", "visits", "messages", "sales"))
    key = RES_KEY.get(inp["objective"]); res = inp.get(key) if key else None
    if inp["objective"] == "traffic" and res is None and ck is not None: key, res = "clicks", ck       # بدون زيارات نستعمل النقرات (ونذكرها)
    m = {"result_key": key, "result": res, "cpr": _r(sp / res) if res else None,
         "cpm": _r(sp / im * 1000) if im else None, "ctr": _r(ck / im * 100) if (im and ck is not None) else None, "cpc": _r(sp / ck) if ck else None,
         "visit_rate": _r(vs / ck * 100, 1) if (ck and vs is not None) else None, "msg_rate": _r(ms / ck * 100, 1) if (ck and ms is not None) else None,
         "sale_per_msg": _r(sl / ms * 100, 1) if (ms and sl is not None) else None, "sale_per_visit": _r(sl / vs * 100, 1) if (vs and sl is not None) else None,
         "cost_per_sale": _r(sp / sl) if sl else None}
    return m


def verdict(inp, m):
    sp, res, key = inp["spend_usd"], m["result"], m["result_key"]
    if key is None: return "nobench", "هذا الهدف ما إله رقم نتيجة واحد ومعيار سعر موثوق، فنعرض لك الأرقام والملاحظات فقط."
    if res is None: return "nodata", "ما دخلت عدد النتائج الأساسية لهذا الهدف، فما نقدر نحكم."
    if res == 0 and sp >= ZERO_SPEND: return "weak", "الصرف تجاوز %.2f$ بدون أي نتيجة." % ZERO_SPEND
    if sp < MIN_SPEND: return "learning", "الصرف قليل (أقل من %.0f$) فما نكدر نحكم عليها بعد." % MIN_SPEND
    if res <= 0: return "learning", "ما في نتائج بعد."
    if inp["objective"] == "messages":
        c = m["cpr"]
        if c <= GOOD_COST: return "strong", "سعر الرسالة ضمن النطاق الممتاز (حتى %.2f$)." % GOOD_COST
        if c <= OK_COST: return "ok", "سعر الرسالة مقبول (بين %.2f$ و%.2f$)." % (GOOD_COST, OK_COST)
        return "weak", "سعر الرسالة أعلى من %.2f$." % OK_COST
    return "nobench", "ما عندنا معيار موثوق لسعر هذا الهدف، فنعرض لك الأرقام والملاحظات فقط."


def _money(x): return "%.2f$" % x


def analyze(inp, nums=True):
    """التقرير الحتمي. nums=False ← نسخة آمنة للمشاركة: بلا ميزانية ولا أعداد مطلقة (نسب فقط)."""
    m = metrics(inp); vk, why = verdict(inp, m); lab, emo = VERDICT[vk]; obj = inp["objective"]
    strengths, weaknesses, errors, missing, sugg = [], [], [], [], []
    rk = m["result_key"]; rn = RES_AR.get(rk, "نتيجة"); cpr = m["cpr"]
    # ---- نقاط القوة/الضعف (بالقواعد فقط)
    if vk == "strong": strengths.append("سعر الرسالة ممتاز" + ((" (%s)" % _money(cpr)) if nums else "") + ".")
    if vk == "ok": strengths.append("سعر الرسالة ضمن الحد المقبول" + ((" (%s)" % _money(cpr)) if nums else "") + ".")
    if m["ctr"] is not None and m["ctr"] >= LOW_CTR: strengths.append("نسبة النقر على الإعلان (%.2f%%) فوق الحد الإرشادي (%.1f%%)، يعني الإعلان يلفت الانتباه." % (m["ctr"], LOW_CTR))
    if m["visit_rate"] is not None and m["visit_rate"] >= LOW_VISIT_RATE: strengths.append("أغلب من نقر وصل لصفحتك فعلاً (%.0f%%)." % m["visit_rate"])
    if m["sale_per_msg"] is not None and m["sale_per_msg"] > 0 and nums: strengths.append("%.1f%% من الرسائل انتهت بيع حسب أرقامك." % m["sale_per_msg"])
    if vk == "weak" and res_zero(m): weaknesses.append("ما حققت أي %s رغم الصرف." % rn)
    if vk == "weak" and not res_zero(m): weaknesses.append("سعر الرسالة" + ((" (%s)" % _money(cpr)) if nums else "") + " أعلى من الحد المقبول %.2f$." % OK_COST)
    if m["ctr"] is not None and m["ctr"] < LOW_CTR: weaknesses.append("نسبة النقر (%.2f%%) أقل من الحد الإرشادي (%.1f%%): الإعلان غالباً ما يشد الجمهور بما يكفي." % (m["ctr"], LOW_CTR))
    if m["visit_rate"] is not None and m["visit_rate"] < LOW_VISIT_RATE: weaknesses.append("كثير ناس ينقرون ولا يوصلون للصفحة (%.0f%% فقط وصلوا)." % m["visit_rate"])
    if m["sale_per_msg"] is not None and inp.get("messages", 0) >= 20 and not inp.get("sales"): weaknesses.append("وصلتك رسائل بدون أي بيع مسجّل حسب أرقامك.")
    # ---- أخطاء محتملة (احتمالات، مو تأكيد)
    if m["visit_rate"] is not None and m["visit_rate"] < LOW_VISIT_RATE: errors.append("احتمال: الرابط بطيء أو يفتح غلط على الموبايل، أو فيه مشكلة بتتبع الزيارات. جرّب الرابط بنفسك.")
    if vk == "weak" and res_zero(m): errors.append("احتمال: العرض أو الفيديو ما يوصل الفكرة بأول ثواني، أو الجمهور مو مناسب، أو الرابط/الرقم المربوط بالإعلان فيه مشكلة.")
    if obj == "messages" and m["ctr"] is not None and m["ctr"] < LOW_CTR: errors.append("احتمال: الإعلان يظهر لناس مو مهتمين (الجمهور واسع/غلط).")
    # ---- بيانات ناقصة (صدق)
    if inp.get("impressions") is None: missing.append("ما دخلت مرات الظهور، فما نكدر نحسب نسبة النقر ولا سعر الألف ظهور.")
    if inp.get("clicks") is None: missing.append("ما دخلت النقرات، فما نكدر نحسب سعر النقرة.")
    if rk is None: missing.append("هذا الهدف ما إله رقم نتيجة واحد معتمد؛ اخترنا نعرض لك الأرقام اللي دخلتها فقط.")
    elif m["result"] is None: missing.append("ما دخلت عدد %s، فما نكدر نحسب تكلفة النتيجة." % COUNT_AR.get(rk, "النتائج"))
    if obj == "traffic" and rk == "clicks": missing.append("ما دخلت الزيارات، فاستعملنا النقرات كنتيجة (مو نفس الزيارات الفعلية).")
    if obj in ("messages", "sales") and inp.get("sales") is None: missing.append("ما نعرف المبيعات الفعلية: عدد الرسائل لا يعني عدد المبيعات. سجّل مبيعاتك حتى نحسب تكلفة البيع الحقيقية.")
    if inp.get("days") is None: missing.append("ما دخلت مدة الحملة، فالحكم على سرعة الصرف تقريبي.")
    # ---- اقتراحات عملية (≥3 دائماً)
    if vk == "weak": sugg.append("أوقف الحملة أو قلّل صرفها، وراجع الفيديو/الصورة والعرض والجمهور قبل ما تصرف أكثر.")
    if vk in ("learning", "nodata"): sugg.append("لا تغيّر الميزانية أو الجمهور الحين؛ خلّ الحملة تجمع بيانات كافية (غالباً يوم كامل على الأقل) ثم قيّم.")
    if m["ctr"] is not None and m["ctr"] < LOW_CTR: sugg.append("حسّن أول 3 ثواني من الفيديو أو عنوان الصورة؛ غيّر عنصراً واحداً بالمرة وقارن.")
    if m["visit_rate"] is not None and m["visit_rate"] < LOW_VISIT_RATE: sugg.append("افتح رابط الإعلان من موبايلك وتأكد إنه يفتح بسرعة وبدون أخطاء، وإن البكسل/التتبع مركّب صح.")
    if vk in ("strong", "ok"): sugg.append("إذا النتيجة تعجبك: كرّر نفس الحملة بميزانية قريبة وجرّب جمهور أو فيديو ثاني، وخلّ الأصلية شغالة للمقارنة.")
    if obj == "messages": sugg.append("رد على الرسائل بسرعة (بدقايق)، لأن تأخير الرد يضيّع زبائن حتى لو سعر الرسالة ممتاز.")
    if obj in ("messages", "sales") and inp.get("sales") is None: sugg.append("سجّل مبيعاتك الفعلية (حتى يدوياً) بجنب عدد الرسائل لتعرف تكلفة البيع الحقيقية.")
    sugg.append("قارن الحملة بحملة ثانية بنفس الميزانية والمدة بدل ما تحكم برقم واحد، وسجّل نتيجة كل تجربة.")
    sugg.append("خلّ كل اختبار يغيّر شي واحد فقط (الفيديو أو العرض أو الجمهور) حتى تعرف شنو اللي أثّر.")
    sugg.append("نصيحة منصة: " + PLAT_TIPS[inp["platform"]])
    seen, out = set(), []
    for s in sugg:
        if s not in seen: seen.add(s); out.append(s)
    sugg = out[:6]
    # ---- جدول الأرقام (المطلقة تظهر فقط بـnums)
    rows = []
    if nums:
        rows.append(("الصرف", _money(inp["spend_usd"]) + (" (%s د.ع)" % format(int(inp["spend"]), ",") if inp["currency"] == "IQD" else "")))
        for k in COUNT_KEYS:
            if inp.get(k) is not None: rows.append((COUNT_AR[k], format(inp[k], ",")))
        if cpr is not None: rows.append(("سعر ال" + rn, _money(cpr)))
        if m["cost_per_sale"] is not None: rows.append(("سعر البيع الواحد", _money(m["cost_per_sale"])))
        if m["cpm"] is not None: rows.append(("سعر الألف ظهور", _money(m["cpm"])))
        if m["cpc"] is not None: rows.append(("سعر النقرة", _money(m["cpc"])))
    for lab2, k, suf in (("نسبة النقر", "ctr", "%"), ("وصول الزيارات من النقرات", "visit_rate", "%"), ("رسائل من النقرات", "msg_rate", "%"), ("مبيعات من الرسائل (حسب أرقامك)", "sale_per_msg", "%"), ("مبيعات من الزيارات", "sale_per_visit", "%")):
        if m[k] is not None: rows.append((lab2, "%s%s" % (m[k], suf)))
    head = {"strong": "حملة قوية بحسب الأرقام اللي دخلتها.", "ok": "حملة بنتيجة مقبولة وتقدر تتحسن.", "weak": "حملة ضعيفة وتحتاج مراجعة قبل ما تصرف أكثر.", "learning": "الحملة لسا بمرحلة التعلّم أو الصرف قليل للحكم.", "nobench": "تحليل بالأرقام فقط (ما عندنا معيار سعر لهذا الهدف).", "nodata": "ما كملت بيانات كافية للحكم، لكن هذي أهم الملاحظات."}[vk]
    return {"v": 1, "platform": inp["platform"], "plat_ar": PLATFORMS[inp["platform"]], "objective": obj, "obj_ar": OBJECTIVES[obj], "verdict": {"key": vk, "label": lab, "emoji": emo, "why": why},
            "headline": head, "rows": rows, "strengths": strengths, "weaknesses": weaknesses, "errors": errors, "missing": missing, "suggestions": sugg, "test_idea": TEST_IDEAS[obj],
            "top_tip": sugg[0], "disclaimer": DISCLAIMER, "nums": bool(nums)}


def res_zero(m): return m["result"] == 0


# ---------- الذكاء الاصطناعي: ملخص بدون مبالغ + فحص النص قبل عرضه ----------
def facts_text(pub):
    """ملخص عربي ≤1600 حرف من النسخة الآمنة فقط (بلا ميزانية/أعداد مطلقة)."""
    L = ["المنصة: %s. الهدف: %s. التقييم: %s (%s)." % (pub["plat_ar"], pub["obj_ar"], pub["verdict"]["label"], pub["verdict"]["why"])]
    for t, k in (("نقاط القوة", "strengths"), ("نقاط الضعف", "weaknesses"), ("بيانات ناقصة", "missing")):
        if pub.get(k): L.append(t + ": " + " | ".join(pub[k]))
    L.append("الاقتراحات: " + " | ".join(pub["suggestions"][:3]))
    return " ".join(L)[:1600]


AI_ASK = "اكتب لصاحب الإعلان 3 جمل قصيرة بلهجة عراقية مبسطة: قيّم وضع حملته وانصحه بخطوة واحدة عملية، اعتماداً فقط على الملخص بالسياق. لا تذكر أي رقم ولا تدّعي إنك نفّذت شي."
FAKE_RX = re.compile(r"(حفظت|نفذت|نفّذت|غيّرت|عدّلت|أوقفت|طفيت|شغّلت|رفعت|I (have )?(saved|launched|paused|changed))")


def ai_ok(text, facts=""):
    """نقبل نص الذكاء الاصطناعي فقط إذا: غير فارغ، ≤1200 حرف، بلا أي رقم جديد (أرقام الملخص بس)، بلا ادعاء تنفيذ. غير هيك ← يُرفض ويبقى التقرير الحتمي."""
    t = " ".join(str(text or "").split())
    if len(t) < 20 or len(t) > 1200 or FAKE_RX.search(t): return None
    allowed = set(re.findall(r"\d+(?:\.\d+)?", _digits_all(facts)))
    for n in re.findall(r"\d+(?:\.\d+)?", _digits_all(t)):
        if n not in allowed: return None
    return t


def _digits_all(s): return str(s or "").translate(AR_DIGITS)
