# -*- coding: utf-8 -*-
"""فهم أوامر الحملات للموظف الذكي (v116، نقي بلا I/O): «شلون حملة جوان؟»، «شكد صرفت جوان»، «شنو حملاتي الشغالة»، «مدد جوان 6 ساعات»، «وقف جوان».
المبدأ: نية بقواعد حتمية + مطابقة اسم حملة تقريبية على حملات العميل فقط. الغموض يُسأل عنه، والتخمين ممنوع بأي شي مالي. الأرقام كلها من الكود."""
import difflib, re

AR = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
STOP = set("""حمله حملة الحمله الحملة حملتي حملتنا لي لنا لك هذي هذا هاي هاذي هذه شنو شلون شلونها شكد كم شو وين متى هل ان انه انها
من على علي عن في الى الي مال مالت مالتي مالتنا بعد قبل لحد لين بس هسه الحين الان اليوم امس كل
وضع حاله حالة صرف صرفت صرفها نتائج نتيجه رسائل رسايل رساله تنتهي ينتهي تخلص خلصت باقي شغاله شغالة نشطه نشطة موقوفه موقوفة
مدد مدّد زيد اضف زود طول وقف اوقف طفي اطفي طفيها وقفها شغل فعل ساعه ساعة ساعات ساعتين يوم ايام يومين اسبوع
تقرير ملخص تفاصيل اريد أريد ابي أبي اعرف اعطيني دز دزلي
بابه بابا اخوي اخوك ياخوي ياخي عيوني حبيبي حبيبتي استاذ استاذه ممكن سمحت تكدر اكدر خوش يمعود يعني هلا تره ترا والله""".split())

_STATUS = (r"وين\s+وصل|وصل[تي]|وضع|حال[ةه]|شلون|شنو\s+صار|شو\s+صار|شكد|كم\s+(?:صرف|رسال|رساي|نتيج|نتاي|عميل|زيار|نقر)|صرف(?:ت|ها|نا)?|نتاي?ج|نتيج[ةه]|رس[اأ]ي?ل|تنته[يى]|ينته[يى]|تخلص|يخلص|خلص[ةه]|باقي|متى|شغال[ةه]|نشط[ةه]|ماشي[ةه]|تقرير|ملخص|تفاصيل|اداء|أداء|كفاءه|كفاءة")
_LIST = (r"(?:حملات[يى]|الحملات|كل\s+حملات|حملاتنا|اسماء\s+الحملات|أسماء\s+الحملات)")
_EXTEND = r"(?:م[دّ]+د|مدّد|تمديد|زيد[يى]?|اضف|أضف|ضيف|زود|طوّل|طول|امد)"
_PAUSE = r"(?:طف[يى]|اطف[يى]|أطف[يى]|وقف|وكف|أوقف|اوقف|وقّف|ايقاف|إيقاف|سكّ?ر|اقفل|بطّ?ل)"
_RESUME = r"(?:شغّ?ل|اشغل|شغلي|فعّ?ل|فعلي|رجّ?ع|رجعي|ارجع|أرجع|ابدي|ابدا)"
_LAUNCH = r"(?:ارفع|رفع|روّ?ج|سوّ?ي|اسوّ?ي|انشئ|أنشئ|اريد\s+ارفع|ابي\s+ارفع)"
HRS = {"ساعه": 1, "ساعة": 1, "ساعتين": 2, "ساعتان": 2, "يوم": 24, "يومين": 48, "يومان": 48, "ثلاث": 3, "ثلاثه": 3, "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7,
       "ثمان": 8, "ثمانيه": 8, "تسع": 9, "تسعه": 9, "عشر": 10, "عشره": 10}


def norm(s):
    s = str(s or "").translate(AR).lower(); s = re.sub("[ً-ٟـ]", "", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"\s+", " ", s).strip()


def toks(s):
    out = []
    for t in re.findall(r"[a-z0-9\u0621-\u064A]+", norm(s)):
        t = re.sub(r"^(?:و|ال)", "", t) if len(t) > 3 else t       # واو العطف/ال التعريف
        if len(t) >= 2 and t not in STOP and not t.isdigit(): out.append(t)
    return out


def _cover(a_toks, b_toks):
    """نسبة توكنات a الموجودة (أو المشابهة جداً) ضمن b."""
    if not a_toks or not b_toks: return 0.0
    hit = 0.0
    for n in a_toks:
        best = 0.0
        for m in b_toks:
            if n == m: best = 1.0; break
            if len(n) >= 3 and len(m) >= 3 and (n.startswith(m) or m.startswith(n)): best = max(best, 0.85)
            else: best = max(best, difflib.SequenceMatcher(None, n, m).ratio() if min(len(n), len(m)) >= 3 else 0.0)
        hit += best if best >= 0.8 else 0.0
    return hit / len(a_toks)


def score(msg_toks, name, strict=False):
    """0..1: strict = كل توكنات اسم الحملة لازم تكون بالرسالة (للإيقاف). غير strict = أو الرسالة كلها جزء من الاسم («فستان» ← «فستان صيفي»؛ غموض يُسأل عنه)."""
    nt = toks(name); a = _cover(nt, msg_toks)
    return a if strict else max(a, _cover(msg_toks, nt) if len(msg_toks) <= 3 else 0.0)


def nums(s):
    """أرقام الرسالة/الاسم (بعد توحيد الأرقام العربية): «نور 17» ← {'17'}. الأرقام تميّز الحملات المتسلسلة (نور 17/18/19)."""
    return set(re.findall(r"(?<!\d)\d{1,5}(?!\d)", norm(s)))


def match(text, campaigns, min_score=0.8, strict=False):
    """campaigns: [{name, ...}] ← (مطابقات بأعلى درجة، قد تكون أكثر من وحدة = غموض يسأل عنه المنادي). فارغة = ما لقى.
    v137: رقم الرسالة يحسم أسماء متسلسلة («نور 17» ما تطابق «نور 19»)؛ إذا ما طابق أي اسم رقم الرسالة نبقي الكل (ما نخمّن)."""
    mt = toks(text); scored = []
    for i, c in enumerate(campaigns):
        s = score(mt, c.get("name") or "", strict)
        if s >= min_score: scored.append((s, i))
    if not scored: return []
    mn = nums(text)
    if mn and len(scored) > 1:
        ex = [(s, i) for s, i in scored if nums(campaigns[i].get("name") or "") & mn]
        if ex: scored = ex
    top = max(s for s, _ in scored)
    return [campaigns[i] for s, i in sorted(scored, key=lambda x: -x[0]) if s >= top - 1e-9]


LATEST_RX = r"(?:^|\s)(?:الاحدث|احدث|الاخير[هة]?|اخر|آخر|اخرها|اخرهن|الجديد[هة]?|اجدد|الاجدد|اللي\s+(?:رفعتها\s+)?(?:اخر|هسه|توه|قبل شوي)|توها|اللي\s+توها)(?:\s|$)"
EARLIEST_RX = r"(?:^|\s)(?:الاقدم|اقدم|القديم[هة]?|اقدمها)(?:\s|$)"
ORD = {"الاول": 0, "الاولي": 0, "اول": 0, "الثاني": 1, "الثانيه": 1, "ثاني": 1, "الثالث": 2, "الثالثه": 2, "ثالث": 2, "الرابع": 3, "الرابعه": 3, "رابع": 3, "الخامس": 4, "الخامسه": 4, "خامس": 4, "السادس": 5, "السادسه": 5, "سادس": 5}


def ordinal(text):
    """«2» / «رقم 2» / «الثانية» ← فهرس (0..5) أو None. للرد على قائمة «عندي أكثر من حملة»."""
    n = norm(text)
    m = re.fullmatch(r"(?:رقم\s*)?([1-6])(?:\s*رقم)?|(?:الحمله\s+)?(?:رقم\s*)?([1-6])", n)
    if m: return int(m.group(1) or m.group(2)) - 1
    for w in re.findall(r"[\u0621-\u064A]+", n):
        if w in ORD: return ORD[w]
    return None


def created_of(c):
    try: return float(((c.get("act") or {}) if isinstance(c, dict) else {}).get("created") or 0)
    except Exception: return 0.0


def choose(cs, text="", pick=None):
    """يحسم قائمة مرشّحات متعددة: رقم صريح (pick) ← «الأحدث/آخر وحده» ← «الأقدم». يرجّع حملة وحدة أو None (يبقى السؤال)."""
    if len(cs) < 2: return cs[0] if cs else None
    if isinstance(pick, int) and 0 <= pick < min(len(cs), 6): return cs[pick]
    n = norm(text)
    if re.search(LATEST_RX, n): return max(cs, key=created_of)
    if re.search(EARLIEST_RX, n): return min(cs, key=created_of)
    return None


def parse_hours(text):
    """«6 ساعات»، «ساعتين»، «يومين»، «يوم»، «3 أيام»، «ثلاث ساعات» ← ساعات (1..168) أو None."""
    n = norm(text)
    m = re.search(r"(?<!\d)(\d{1,5})\s*(?:ساعه|ساعات|ساع)", n)
    if m: return min(max(int(m.group(1)), 1), 168)
    m = re.search(r"(?<!\d)(\d{1,4})\s*(?:ايام|يوم)", n)
    if m: return min(max(int(m.group(1)) * 24, 1), 168)
    for w, v in (("ساعتين", 2), ("ساعتان", 2), ("يومين", 48), ("يومان", 48)):
        if re.search(r"\b%s\b" % w, n): return v
    m = re.search(r"\b(ثلاث|ثلاثه|اربع|اربعه|خمس|خمسه|ست|سته|سبع|سبعه|ثمان|ثمانيه|تسع|تسعه|عشر|عشره)\s*(?:ساعات|ساعه)", n)
    if m: return HRS[m.group(1)]
    m = re.search(r"\b(?:ساعه|ساعة)\b", n)
    if m: return 1
    if re.search(r"\bيوم\b", n): return 24
    return None


def bare_name(text, campaigns):
    """رسالة قصيرة (≤3 كلمات مفيدة) هي اسم حملة معروفة بس («جوان») ← نعاملها كسؤال حالة. تُستدعى فقط لو parse رجّع None."""
    mt = toks(text)
    if not mt or len(mt) > 3 or re.search(_LAUNCH, norm(text)): return []
    return match(text, campaigns, 0.9)


_OV = (r"كم\s+(?:ال)?(?:حمل|اعلان)|عدد\s+(?:ال)?(?:حمل|اعلان)|(?:ال)?حمل[ةه]?\w*\s+(?:ال)?يوم|(?:ال)?حملات[يى]?\s+(?:ب|علي|عل|في|مال)?\s*(?:ال)?حساب|(?:وضع|اوضاع|ملخص|تقرير|كل|شنو|شكد)\s+(?:ال)?حسابات?\w*|حساباتي|(?:شكد|كم)\s+(?:عندي|عندنا|عندك)\s+(?:ال)?حمل|اكو\s+(?:ال)?حمل")
_OV_STATE = (("active", r"نشط|شغال|ماشي|تشتغل|فعال|جاري"), ("paused", r"موقوف|متوقف|واقف|طافي|مطفي|مطفا"), ("ended", r"منتهي|خلص|انتهت|منتهيه"))


def overview(text):
    """v140: أسئلة العدّ/الملخص على مستوى الحساب كله («كم حمله نشط»، «حملات اليوم»، «حملاتي بحساب بنين»، «وضع حساباتي») ← {state: active|paused|ended|today|all} أو None."""
    n = norm(text)
    if not n or not re.search(_OV, n): return None
    for st, rx in _OV_STATE:
        if re.search(rx, n): return {"state": st}
    return {"state": "today" if re.search(r"اليوم|الليله|هسه|الحين", n) else "all"}


_INFO = (r"[؟?]|\b(?:كم|عدد|اكو|شكو|شكد|وريني|ورني|اعرض|عرض|دزلي|اعطيني|ملخص|تقرير|احصا\w*|ليش|شنو|منو|وين|متى|هل|شلون|نتاي?ج|نتيج[ةه]|صرف\w*|رصيد\w*|اداء|حسابات\w*|حملات\w*)\b")


def is_info_q(text):
    """v140: رسالة معلومات/استفسار (مو تعديل نموذج): كم/عدد/اكو/وريني/ملخص/ليش/شنو… أو مصطلح ترويج. تُستعمل فقط لما الرسالة ما استخرجت أي حقل من نموذج الرفع."""
    n = norm(text)
    if not n: return False
    if re.search(_INFO, n): return True
    try:
        from . import promo_lexicon
        return promo_lexicon.is_term(text)
    except Exception: return False


def parse(text):
    """-> {intent, hours?} أو None. intent ∈ status | list | extend | pause | resume | overview. ما يرجع شي لرسائل رفع حملة جديدة (تمر للمنطق القديم)."""
    n = norm(text)
    if not n or re.search(_LAUNCH, n) or re.search(r"(?:spark|#|https?://)", n) and not re.search(_STATUS + "|" + _EXTEND, n): return None
    if re.search(_EXTEND, n) and (re.search(r"حمل[ةه]|ساع|يوم|ايام", n) or toks(n)): return {"intent": "extend", "hours": parse_hours(text)}
    if re.search(_RESUME, n) and re.search(r"حمل[ةه]|\bموقوف", n): return {"intent": "resume"}
    if re.search(_PAUSE, n) and re.search(r"حمل[ةه]", n) is None and toks(n): return {"intent": "pause"}      # «وقف جوان» (بدون كلمة حملة؛ «طفّي حملة X» يتولاها المسار القديم)
    ov = overview(text)
    if ov: return {"intent": "overview", **ov}
    if re.search(_LIST, n) and re.search(r"شنو|اعرض|وريني|ورني|كل|الشغال|النشط|دز|عندي|كم|قائم|قايم|شلون|وضع|اوضاع|أوضاع|اسماء|أسماء|منتهي|موقوف", n): return {"intent": "list"}
    if re.search(_STATUS, n) and (re.search(r"حمل[ةه]", n) or toks(n) or re.search(r"صرف|رس[اأ]ي?ل|نتاي?ج|نتيج|تقرير|ملخص|اداء|وضع|حال", n)): return {"intent": "status"}      # بلا اسم/كلمة حملة ← سؤال عام (شكد صرفت اليوم؟) يُجاب بقائمة الحملات
    return None


# ---------- صياغة الرد (حتمية) ----------
def remaining_text(age_h, days):
    """(نص «تنتهي بعد…»، ساعات|None) من مدة الرفع. تقدير حسب مدة الرفع (ما نقرأ نهاية الجدولة من المنصة بعد)."""
    try: d = float(days); a = float(age_h)
    except Exception: return "نهايتها غير معروفة", None
    left = d * 24.0 - a
    if left <= 0: return "المدة المحددة عند الرفع انتهت (المنصة تحدّث حالتها بعد قليل)", 0.0
    if left < 1: return "تنتهي خلال أقل من ساعة (تقريباً)", left
    if left < 48: return "تنتهي بعد ~%d ساعة (حسب مدة الرفع)" % round(left), left
    return "تنتهي بعد ~%.1f يوم (حسب مدة الرفع)" % (left / 24.0), left


def lifecycle(item):
    """دورة حياة الحملة من بيانات المنصة (ts_code/ts_label) + حارسنا + مدة الرفع: active | paused | ended | waiting | review | budget | stopped | unknown.
    «نشطة» فقط لو فعلاً تشتغل وما انتهت مدتها. حملة فعّالة بالمنصة لكن مدتها خلصت تعتبر منتهية (المنصة تحدّث حالتها بعد قليل)."""
    code = str(item.get("ts_code") or ""); label = str(item.get("ts_label") or "")
    if item.get("paused_by_user") or item.get("v") == "paused" and code in ("off", ""): return "paused"
    if item.get("v") == "stopped": return "stopped"
    if code == "done": return "ended"
    if code == "off": return "paused"
    if code == "warn" and "ميزاني" in label: return "budget"
    if code == "warn" and ("مراجع" in label or "مرفوض" in label): return "review"
    if code == "warn": return "review"
    if code == "wait" and "ما بدت" in label: return "waiting"
    if item.get("v") == "nodata": return "unknown"
    _, left = remaining_text(item.get("age_h"), item.get("days"))
    if left is not None and left <= 0: return "ended"
    return "active"


STATE_AR = {"active": ("🟢", "نشطة"), "paused": ("⏸", "موقوفة"), "ended": ("🏁", "منتهية"), "waiting": ("⏳", "لسا ما بدت"), "review": ("🟡", "معلّقة (قيد مراجعة المنصة)"),
            "budget": ("💸", "الميزانية خلصت"), "stopped": ("⛔", "أوقفها الحارس"), "unknown": ("❔", "حالتها غير معروفة")}


def state_word(item):
    e, w = STATE_AR.get(lifecycle(item), STATE_AR["unknown"]); return "%s %s" % (e, w)


def fmt_when(ts, tz_hours=3):
    """وقت الرفع بتوقيت بغداد: «13/12 20:15»."""
    import time as _t
    try: return _t.strftime("%d/%m %H:%M", _t.gmtime(float(ts) + tz_hours * 3600))
    except Exception: return ""
