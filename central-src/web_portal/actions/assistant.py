# -*- coding: utf-8 -*-
"""الموظف الذكي (مساعد المحادثة بالموقع): محلل عربي ثابت (بدون LLM، فما في مفتاح ولا حقن أوامر) يفهم «ارفع حملة…» و«طفّي حملة…» ويكمل الناقص بأسئلة.
وحدة نقية (بدون شبكة/قاعدة): handle(text, accounts, opts, state) → {state, reply, launch|pause|None}. التنفيذ والتأكيد يتم خارجها بنفس مسار الموقع:
الرفع يمر ببطاقة مراجعة وزر تأكيد (service/launch.py + web.actions)، والإيقاف ينفّذ مباشرة (يقلّل الصرف) عبر tiktok.pause_by_name الموجودة ببوتات تليجرام."""
import re
from service import launch as L, objectives as O
from . import campaign_nlu      # v140: is_info_q

AR = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
DAYS_W = {"واحد": 1, "يوم": 1, "يومين": 2, "يومان": 2, "ثلاثه": 3, "ثلاث": 3, "اربعه": 4, "اربع": 4, "خمسه": 5, "خمس": 5, "سته": 6, "ست": 6, "سبعه": 7, "سبع": 7, "اسبوع": 7, "عشره": 10, "عشر": 10}
OBJ_W = (("whatsapp", r"واتس|whats|محادث|رسائل|رسايل|مراسل"), ("traffic", r"زيار|ترافيك|traffic|نقرات|كليك"), ("leads", r"عميل محتمل|عملاء محتمل|ليد|lead|تسجيل"), ("sales", r"مبيع|بيع|sales|شراء"),
         ("awareness", r"وعي|وصول|انتشار|reach|awareness"), ("engagement", r"تفاعل|لايك|engagement"),
         ("video_views", r"مشاهد|views|فيو?ز"), ("conversions", r"تحويل|conversion"), ("live", r"لايف|live|بث مباشر|بث"))      # v48: أهداف موحدة بلا مسار حالي (تُرفض بسبب واضح من الكتالوج إن لم تُدعم)
FB_WORDS = r"فيس ?بوك|facebook|انستغرام|انستا|instagram|ميتا|\bfb\b|\bmeta\b"
TT_WORDS = r"تيك ?توك|tiktok"
HELP = ("أنا الموظف الذكي 👋 أرفع حملات تيك توك وفيسبوك، وأتابعها وأطفّيها.\n"
        "• ارفع حملة: «ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد» ثم الصق كود Spark (كل كود بسطر).\n"
        "• فيسبوك: «ارفع حملة على فيسبوك بحساب محمد جديد 1 رابط https://fb.watch/xxxx الرقم 07701234567 ميزانية 10 دولار يوم واحد».\n"
        "• طفّي حملة: «طفّي حملة زوز» (أو «طفّي حملة زوز بحساب boostpro13»).\n"
        "• اسألني عن أي حملة بالاسم: «شلون حملة جوان؟» «شكد صرفت جوان؟» «شنو حملاتي الشغالة؟» وأرد عليك بالصرف والنتائج وحالتها ووقت انتهائها.\n"
        "• اكتب بأي طريقة تحبها: «ليش فشلت آخر حملة؟» «شنو وضع الربط؟» «كم صرفت؟» وأفهمك وأجيبك بأرقام حقيقية من حساباتك.\n"
        "• تقدر تكتب كل التفاصيل برسالة وحدة (الدول، العمر، الجنس، الاهتمامات، المدة، الميزانية…) أو سطراً سطراً، وأي تعديل بعدها اكتبه بس.\n"
        "• الدولة أنت تحددها (العراق أو غيرها)، ما أفترضها.\n"
        "• أي شي ناقص أسألك عنه. وقبل أي صرف أعرض لك بطاقة مراجعة وتأكد بزر.")


def norm(s):
    s = str(s or "").translate(AR).lower()
    s = re.sub("[ً-ٟـ]", "", s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")): s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def _looks_like_code(tok):
    t = tok.lstrip("#")
    if re.match(r"(?i)act_", t) or re.fullmatch(r"[0-9_\-.]+", t): return False      # رقم حساب إعلاني/أرقام فقط مو كود Spark
    return bool(L.CODE_RE.fullmatch(t)) and bool(re.search(r"[A-Za-z]", t)) and bool(re.search(r"[0-9+/=_\-.]", t)) and not t.lower().startswith("http") and not re.fullmatch(r"[0-9]+", t)


def _find_account(text, accounts):
    """الاسم الصريح يغلب الرقم الشارد: نفضّل أطول اسم حساب مذكور، وبعدها فقط رقم الحساب."""
    nt = norm(text); best = None
    for a in accounts:
        nm = norm(a.get("name"))
        if len(nm) >= 3 and nm in nt and (best is None or len(nm) > len(norm(best.get("name")))): best = a
    if best: return best
    flat = nt.replace(" ", "")
    for a in accounts:
        if str(a.get("id")).lower() in flat: return a
    return None


def _budget(text):
    """(المبلغ، العملة، مستنتجة؟) — قواعد المالك: وحدة صريحة تغلب؛ رقم بلا وحدة: ≥1000 دينار، أقل دولار (تظهر بالبطاقة قبل التأكيد)."""
    t = re.sub(r"https?://\S+", " ", text); t = re.sub(r"(?:\+?964|0)?7[3-9][0-9]{8}", " ", t.translate(AR).replace(" ", " "))
    t = re.sub(r"[A-Za-z0-9+/=_\-.#]{12,}", " ", t)
    t = re.sub(r"\d+\s*(?:يوم|ايام|أيام)|(?:عمر|اعمار|أعمار)[^\d]{0,12}\d+\s*(?:الى|إلى|لين|حتى|-)?\s*\d*", " ", t)
    m = re.search(r"(?:ميزاني[ةه]|بميزاني[ةه])\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)?\s*(دولار|\$|usd|دينار|iqd|د\.ع)?", t, re.I) or re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)?\s*(دولار|\$|usd|دينار|iqd|د\.ع)", t, re.I) or re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)\b()", t, re.I)
    if not m:
        m2 = re.search(r"(?<![0-9.])([0-9]{1,9}(?:\.[0-9]{1,2})?)(?![0-9.])", t)
        if not m2: return None
        v = float(m2.group(1)); return (v, "IQD" if v >= 1000 else "USD", True)
    v = float(m.group(1)); thousand = bool(m.group(2)); unit = (m.group(3) or "").lower()
    if thousand: v *= 1000
    if unit in ("دولار", "$", "usd"): return (v, "USD", False)
    if unit in ("دينار", "iqd", "د.ع") or thousand: return (v, "IQD", False)
    return (v, "IQD" if v >= 1000 else "USD", True)


DAY_PHRASES = (("يوم واحد", 1), ("يومين", 2), ("يومان", 2), ("ثلاثه ايام", 3), ("ثلاث ايام", 3), ("اربعه ايام", 4), ("اربع ايام", 4), ("خمسه ايام", 5), ("خمس ايام", 5), ("سته ايام", 6), ("ست ايام", 6),
               ("سبعه ايام", 7), ("سبع ايام", 7), ("اسبوع", 7), ("عشره ايام", 10), ("عشر ايام", 10))


def _days(text):
    t = norm(text)
    m = re.search(r"(?<![a-z0-9_])(\d{1,2})[ \t]*(?:يوم|ايام)", t)     # الرقم ما يكون جزء من كلمة/اسم حساب (boostpro13) ولا يمتد لسطر ثاني
    if m: return int(m.group(1))
    if re.search(r"اسبوعين", t): return 14
    for ph, v in DAY_PHRASES:
        if ph in t: return v
    m = re.search(r"(?<!\d)(24|48|72)\s*ساع", t)                      # «24 ساعة» = يوم، 48 = يومين، 72 = 3 ايام
    if m: return int(m.group(1)) // 24
    if re.search(r"(?<![ء-ي])كل\s+يوم", t): return None               # «كل يوم» = تكرار، مو مدة: نسأل
    if re.search(r"(?<![ء-ي])(?:ل|لمده\s+|مده\s+)?يوم(?:\s*(?:واحد|واحده|وحد|وحده|1))?(?![ء-ي0-9])", t): return 1    # «يوم» / «لمدة يوم» / «ليوم» / «يوم وحده»
    return None


def _objective(text):
    t = norm(text)
    for k, rx in OBJ_W:
        if re.search(rx, t): return k
    return None


def _nz(s):
    """تطبيع عربي مثل norm لكن يحافظ على الأسطر (للتحليل سطراً بسطر)."""
    s = str(s or "").translate(AR).lower()
    s = re.sub("[ً-ٟـ]", "", s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")): s = s.replace(a, b)
    return s


# ---- v106: فهم الدول (مع النفي «بدون العراق» وبادئة «و») والاهتمامات والعمر من رسائل العملاء المنظمة ----
GULF = ["SA", "KW", "AE", "QA", "BH", "OM"]
ARAB = ["IQ"] + GULF + ["JO", "EG", "LB", "SY", "YE", "LY", "MA", "DZ", "TN", "SD", "PS", "MR", "SO", "DJ", "KM"]
_C_EXTRA = {"SA": ("سعوديه",), "AE": ("امارات",), "OM": ("سلطنه",)}      # بدون «ال»؛ «سلطنه عمان» تتحول لـ«عمان» بالعبارات أدناه
_C_PHRASES = (("المملكه العربيه السعوديه", "السعوديه"), ("الامارات العربيه المتحده", "الامارات"), ("سلطنه عمان", "عمان"), ("جزر القمر", "جزرالقمر"), ("الدول العربيه", "الدولالعربيه"), ("الوطن العربي", "الدولالعربيه"),
              ("كل الدول", "الدولالعربيه"), ("جميع الدول", "الدولالعربيه"), ("دول الخليج", "الخليج"), ("الدول الخليجيه", "الخليج"), ("دول خليجيه", "الخليج"))
_C_TOK = {}
for _iso, _nm in L.COUNTRY_AR.items():
    _k = _nz(_nm).replace(" ", ""); _C_TOK[_k] = _iso
    if _k.startswith("ال"): _C_TOK[_k[2:]] = _iso
for _iso, _xs in _C_EXTRA.items():
    for _x in _xs: _C_TOK[_x] = _iso
_C_TOK["جزرالقمر"] = "KM"
_GROUPS = {"الخليج": GULF, "الخليجيه": GULF, "خليجي": GULF, "الدولالعربيه": ARAB}
_NEG = {"بدون", "ماعدا", "عدا", "غير", "باستثناء", "استثناء", "بلا", "الا", "عدم"}
_KEEP = {"و", "دوله", "دول", "الدول", "الدوله", "بلد", "بلدان", "فقط", "هذا", "هذه", "هاي", "هذي", "كل", "جميع", "ال"}
_UNSUP = {"الهند": "الهند", "هند": "الهند", "باكستان": "باكستان", "افغانستان": "أفغانستان", "بنغلاديش": "بنغلاديش", "اندونيسيا": "إندونيسيا", "ماليزيا": "ماليزيا", "امريكا": "أمريكا", "بريطانيا": "بريطانيا",
          "المانيا": "ألمانيا", "فرنسا": "فرنسا", "روسيا": "روسيا", "الصين": "الصين", "اليابان": "اليابان", "نيجيريا": "نيجيريا", "اثيوبيا": "إثيوبيا", "ايطاليا": "إيطاليا", "اسبانيا": "إسبانيا"}


def _country_of(tok):
    for t in (tok, tok[1:] if tok[:1] in "وبلفك" else None, ("ال" + tok[2:]) if tok.startswith("لل") else None, tok[2:] if tok[:2] in ("وب", "ول", "وف") else None):
        if t and t in _C_TOK: return _C_TOK[t]
        if t and t in _GROUPS: return t
    return None


def parse_countries(text):
    """(شاملة بالترتيب، مستثناة، غير مدعومة) من نص حر: «الدول: السعودية، الكويت وقطر» + «بدون العراق». النفي يمتد بين الدول المربوطة بـ«و» فقط ويتوقف عند الفاصلة/السطر."""
    t = _nz(text)
    for a, b in _C_PHRASES: t = t.replace(a, " " + b + " ")
    incl, excl, unsup, neg = [], [], [], False
    for tok in re.findall(r"[ء-ي]+|[a-z]+|[،,.;:؛\n]", t):
        if tok in _NEG: neg = True; continue
        if re.fullmatch(r"[،,.;:؛\n]", tok): neg = False; continue
        iso = _country_of(tok)
        if iso:
            lst = _GROUPS[iso] if iso in _GROUPS else [iso]
            for c in lst:
                if neg:
                    if c not in excl: excl.append(c)
                elif c not in incl: incl.append(c)
            continue
        u = _UNSUP.get(tok) or _UNSUP.get(tok[1:] if tok[:1] == "و" else "")
        if u and not neg and u not in unsup: unsup.append(u); continue
        if tok not in _KEEP and not tok.startswith("ال"): neg = False
    return [c for c in incl if c not in excl], excl, unsup


def parse_interests(raw):
    """أسماء الاهتمامات من سطر «الاهتمامات: PUBG, Shooter (إذا متوفر)…» (أو أسطر تحته). يرجع (قائمة أسماء، «بدون»؟). ما نخمّن: اللي ما انكتب ما ينضاف."""
    names, skip, lines = [], False, str(raw or "").replace("\r", "").split("\n")
    if re.search(r"(?:بدون|بلا|ما\s*اريد|ماريد)\s+(?:ال)?[اأإ]هتمام|استهداف\s+عام", _nz(raw)): skip = True
    for i, ln in enumerate(lines):
        m = re.match(r"^\s*[-•*·]*\s*(?:ال)?[اأإ]هتمام(?:ات)?[^:：\n]{0,25}?\s*[:：]\s*(.*)$", ln) or re.match(r"^\s*(?:ال)?[اأإ]هتمام(?:ات)?\s+(\S.*)$", ln)
        if not m: continue
        chunks = [m.group(1)]
        j = i + 1
        while j < len(lines):
            nl = lines[j].strip()
            if not nl or re.search(r"[:：]", nl): break
            if m.group(1).strip() and not re.match(r"^[-•*·]", nl): break       # السطر الأول فيه قائمة: نكمل بس مع النقاط
            if len(nl) > 40: break
            chunks.append(nl); j += 1
        for ch in chunks:
            for it in re.split(r"[,،;؛|\n]+", ch):
                it = re.sub(r"\([^)]*\)|（[^）]*）", "", it)
                it = re.sub(r"^[\s\-•*·#\"'«»“”]+|[\s\-•*·.…\"'«»“”]+$", "", it)
                if not 2 <= len(it) <= 40 or re.fullmatch(r"[\W\d_]*", it) or re.search(r"https?://", it): continue
                if re.search(r"^(?:و?اهم|مهم|ملاحظ|اذا|إذا)", _nz(it)): continue
                if it.lower() not in [x.lower() for x in names]: names.append(it)
        break      # أول سطر اهتمامات فقط
    return names[:20], skip


def _age_of(raw):
    t = str(raw or "").translate(AR)
    m = re.search(r"(?:عمر|اعمار|أعمار|فئ[ةه]\s*عمري[ةه])[^\d\n]{0,14}?([0-9]{2})[^\d\n]{0,14}?([0-9]{2})(?![0-9])", t) or re.search(r"(?<![0-9])([0-9]{2})\s*(?:الى|إلى|لين|حتى|-)\s*([0-9]{2})\s*سن", t)
    if m: return m.group(1), m.group(2)
    m = re.search(r"(?:عمر|اعمار|أعمار)[^\d\n]{0,14}?([0-9]{2})(?![0-9])", t)
    return (m.group(1), None) if m else (None, None)


def extract(text, accounts, opts):
    """يطلع كل الحقول المفهومة من رسالة واحدة (قاموس بالحقول الموجودة فقط)."""
    out = {}; raw = str(text or "")
    toks = [x for x in re.split(r"[\s,;،]+", raw) if x]
    ids = {str(a.get("id")) for a in accounts}
    codes = [x for x in toks if _looks_like_code(x) and x.lstrip("#") not in ids]       # الكود يُرسل مثل ما انلصق (مع # الأولى)
    if codes:
        uniq = []
        for c in codes:
            if c.lstrip("#") not in [u.lstrip("#") for u in uniq]: uniq.append(c)
        out["codes"] = uniq
    for x in toks:
        wa = L.wa_local(x)
        if wa and "whatsapp" not in out: out["whatsapp"] = wa
        if L.POST_RE.fullmatch(x.rstrip("?.,)»")) and "post" not in out: out["post"] = x.rstrip("?.,)»"); continue
        if re.fullmatch(r"https://\S{4,900}", x.rstrip("?.,)»")) and "url" not in out: out["url"] = x.rstrip("?.,)»")
    rawb = raw
    for ac in accounts:
        for tok in (ac.get("name"), ac.get("id")):
            if tok and len(str(tok)) >= 2: rawb = re.sub(re.escape(str(tok)), " ", rawb, flags=re.I)
    b = _budget(rawb)
    if b: out["budget"], out["currency"], out["inferred"] = b[0], b[1], b[2]
    d = _days(raw)
    if d: out["days"] = d
    ml = re.search(r"(?:هدف\s*الحمل[ةه]|نوع\s*الحمل[ةه])\s*[:：]\s*([^\n]+)", raw)
    o = (_objective(ml.group(1)) if ml else None) or _objective(raw)
    if o: out["objective"] = o
    a = _find_account(raw, accounts)
    if a: out["account_id"] = a["id"]; out["platform"] = "meta" if a.get("platform") == "meta" else "tiktok"
    nn = norm(raw)
    if "platform" not in out:
        if re.search(FB_WORDS, nn) or "post" in out: out["platform"] = "meta"
        elif re.search(TT_WORDS, nn) or "codes" in out: out["platform"] = "tiktok"
    m = re.search(r"(?:سمي(?:ها|ه)?|اسم(?: الحمل[ةه])?)[ \t]*[:=]?[ \t]*([^\n]+?)(?:\s+(?:بحساب|ميزاني|يوم|ايام|واتس|محادث|زيار)|\n|$)", raw.translate(AR))
    if m:
        keep = [w for w in re.split(r"\s+", m.group(1).strip()) if w and not _looks_like_code(w) and not re.match(r"https?://|(?i:act_)", w) and not L.wa_local(w) and w.lstrip("#") not in ids]
        nm = L.clean_text(" ".join(keep), 120)
        if nm: out["name"] = nm
    amin, amax = _age_of(raw)
    if amin: out["age_min"] = amin
    if amax: out["age_max"] = amax
    n = norm(raw)
    if "حارس" in n and not re.search(r"(?:بدون|بلا|ما اريد|لا تفعل|لا تشغل|مو)\s*(?:ال)?حارس", n): out["guard"] = "1"      # p362: الحارس الذكي اختياري، يتفعّل فقط لو العميل طلبه
    mg = re.search(r"(?:الجنس|جنس)\s*[:：]\s*([^\n]+)", raw)
    gv = norm(mg.group(1)) if mg else n
    if re.search(r"الجميع|الكل|كلا|ذكور واناث|رجال ونساء|مختلط", gv) and mg: out["gender"] = "all"
    elif re.search(r"(?<![ء-ي])(?:ذكور|رجال|شباب)(?![ء-ي])", gv): out["gender"] = "male"
    elif re.search(r"(?<![ء-ي])(?:اناث|نساء|بنات|حريم)(?![ء-ي])", gv): out["gender"] = "female"
    ctext = re.sub(r"https?://\S+", " ", rawb)
    ctext = re.sub(r"(?:سمي(?:ها|ه)?|اسم(?: الحمل[ةه])?)[ \t]*[:=]?[ \t]*[^\n]+", " ", ctext)      # اسم الحملة ما يُقرأ دول
    ctext = re.sub(r"[A-Za-z0-9+/=_\-.#]{12,}", " ", ctext)
    cs, ex, unsup = parse_countries(ctext)
    if cs: out["countries"] = cs
    elif ex: out["countries_excl"] = ex
    if unsup: out["countries_unsup"] = unsup
    names, skip = parse_interests(raw)
    if names: out["interest_names"] = names
    elif skip: out["interest_names"] = []; out["no_interests"] = True
    return out


def _merge(state, got):
    f = dict(state.get("form") or {})
    for k, v in got.items():
        if k == "codes":
            cur = list(f.get("codes") or [])
            for c in v:
                if c.lstrip("#") not in [u.lstrip("#") for u in cur]: cur.append(c)
            f["codes"] = cur[: L.MAX_CODES + 5]
        elif k == "countries_excl":      # «شيل الكويت» / «بدون العراق» لحاله: يُشال من المحفوظ (ما يضيف شي)
            f["countries"] = [c for c in (f.get("countries") or []) if c not in v]
            if not f["countries"]: f.pop("countries", None)
        elif k in ("countries_unsup", "no_interests"): continue
        else: f[k] = v
    return f


MISSING_Q = (("objective", "هدف الحملة: محادثات واتساب / زيارات / عملاء محتملين / مبيعات؟"), ("codes", "كود Spark (الصقه، كل كود بسطر)"), ("budget", "الميزانية الإجمالية (مثل 25000 دينار أو 20 دولار)"), ("days", "كم يوم؟ اكتب مثل «يوم واحد» أو «3 ايام»"))


QUESTION_RX = re.compile(r"[؟?]|^\s*(?:شنو|شلون|شكد|ليش|كيف|وين|منو|متى|هل|لماذا|شنهي|شني)\b|\b(?:شنو|شلون|ليش)\b")
FAKE_RX = re.compile(r"استلمت وحفظت|جهّ?زتلك|جهزتلك|كليش[ةه]|انسخها واكتبها|صار عندي خربطة|حفظت لك")


def form_status(state, accounts):
    """سطر قصير بحالة الحملة قيد التجهيز (من الحالة الحقيقية المحفوظة، مو من الذكاء الاصطناعي)."""
    f = (state or {}).get("form") if isinstance(state, dict) else None
    if not isinstance(f, dict) or not f: return ""
    acct = next((a for a in accounts or [] if str(a.get("id")) == str(f.get("account_id"))), None)
    have = []
    if acct: have.append("الحساب «%s»" % (acct.get("name") or acct.get("id")))
    if f.get("platform"): have.append("المنصة " + ("فيسبوك" if f["platform"] == "meta" else "تيك توك"))
    if f.get("objective"): have.append("الهدف " + str(f["objective"]))
    if f.get("budget"): have.append("الميزانية %s %s" % (f["budget"], f.get("currency") or ""))
    if f.get("days"): have.append("%s يوم" % f["days"])
    if f.get("codes"): have.append("%d كود Spark" % len(f["codes"]))
    if f.get("post"): have.append("رابط المنشور")
    if f.get("countries"): have.append("الدول " + "، ".join(L.COUNTRY_AR.get(c, c) for c in f["countries"]))
    if f.get("interest_names"): have.append("%d اهتمام" % len(f["interest_names"]))
    if f.get("whatsapp"): have.append("رقم واتساب")
    if f.get("name"): have.append("الاسم «%s»" % str(f["name"])[:30])
    return ("، ".join(have) or "بلا تفاصيل بعد")[:300]


def sanitize_assist(t):
    """جواب الذكاء الاصطناعي للعرض فقط: نشيل ماركداون **، ونرفضه (None) إذا ادّعى «استلمت/حفظت/جهّزت» لأن الحفظ والرفع من النظام فقط (صدق: ما نسمح بنجاح مزيّف)."""
    t = str(t or "").replace("**", "").strip()
    return None if (not t or FAKE_RX.search(t)) else t


def handle(text, accounts, opts, state):
    """accounts: [{id,name,currency}] تيك توك المفعّلة. state: حالة المحادثة السابقة. يرجع {state, reply, launch?:{form,acct}, pause?:{name,accounts}}"""
    state = dict(state or {}); txt = str(text or "").strip()
    n = norm(txt)
    if re.search(r"^(?:الغاء|الغي|الغ|كنسل|cancel|لا تكمل|خلاص|انسى)\b", n):
        return {"state": {}, "reply": "تمام، ألغيت. كل شي ينقال من جديد 👍"}
    if not accounts: return {"state": {}, "reply": "ما لقيت حساب إعلاني مفعّل بحسابك. اربط حسابك من اللوحة (زر الربط) وارجع."}
    m = re.search(r"(?:طف[يى]|اطف[يى]|أطف[يى]|وقف|أوقف|ايقاف|إيقاف)\s+(?:لي\s+|لنا\s+)?(?:ال)?حمل[ةه]\s+(.+)", re.sub("[ً-ٟـ]", "", txt), re.S)      # بدون تشكيل: «طفّي» بالشدّة (مثل نص المساعدة) كانت ما تنقرى
    if m and not state.get("form") and re.search(FB_WORDS, n) and not re.search(TT_WORDS, n):
        return {"state": {}, "reply": "إيقاف حملات فيسبوك من الموقع ما انبنى بعد. تقدر توقفها من Ads Manager أو بوت تليجرام (/fbactivate…). إيقاف تيك توك شغّال."}
    if m and not state.get("form"):
        name = re.split(r"\s+(?:بحساب|على حساب|في حساب)\s+", m.group(1).strip(), 1)[0].strip().strip("«»\"'")[:80]
        acc = _find_account(m.group(1), accounts) if re.search(r"(?:بحساب|حساب)", m.group(1)) else None
        if not name: return {"state": {}, "reply": "اكتب اسم الحملة اللي تريد أطفيها، مثل: «طفّي حملة زوز»."}
        return {"state": {}, "reply": "ثواني، أدور على الحملة «%s» وأطفيها…" % name, "pause": {"name": name, "accounts": [acc["id"]] if acc and acc.get("platform", "tiktok") != "meta" else [a["id"] for a in accounts if a.get("platform", "tiktok") != "meta"][:40]}}
    launch_words = re.search(r"(?:ارفع|رفع|روج|روّج|اسوي|سوي|سوّي|انشئ|أنشئ|اريد|أريد|ابي|أبي)\b[^\n]{0,30}(?:حمل[ةه]|اعلان|إعلان)|(?:حمل[ةه]|اعلان)\s+(?:جديد|على)", txt)
    got = extract(txt, accounts, opts)
    if not state.get("form") and not launch_words and not ({"codes", "budget", "post"} & set(got)): return {"state": {}, "reply": HELP, "unknown": True}     # ما فهمت نيّة: ما أخمّن (العامل يحوّلها للذكاء الاصطناعي لو مفعّل)
    nothing = bool(state.get("form")) and not got      # v69: حملة قيد التجهيز ورسالة ما طلع منها أي حقل
    if nothing and (QUESTION_RX.search(txt) or campaign_nlu.is_info_q(txt)): return {"state": state, "reply": HELP, "unknown": True}      # v140: سؤال/استفسار (كم/عدد/ملخص/مصطلح…) ما ينبلع بالنموذج/البطاقة المفتوحة      # سؤال: للذكاء الاصطناعي (والحالة محفوظة)
    drafted = bool(state.get("drafted"))
    fresh = drafted and ("codes" in got or bool(re.search(r"(?:حمل[ةه]|اعلان)\s+(?:جديد|ثاني|اخر|اخرى)", n)))      # بعد البطاقة: كود جديد أو «حملة جديدة» = حملة ثانية (ما نخلط بالقديمة)
    if fresh: state = {}
    elif drafted and nothing and not got: return {"state": state, "soft_unknown": True, "reply": "ما لقيت بالرسالة شي أعدّله بالحملة. اكتب التعديل (مثل: «ميزانية 30 دولار»، «الدول السعودية والكويت»، «العمر من 20 إلى 40»)، أو اكتب «إلغاء»."}
    form = _merge(state, got)
    if "interest_names" in got: form.pop("_ipick", None)
    tt = [a for a in accounts if a.get("platform", "tiktok") != "meta"]; fb = [a for a in accounts if a.get("platform") == "meta"]
    plat = form.get("platform") or ("tiktok" if tt and not fb else "meta" if fb and not tt else None)
    if plat is None:
        return {"state": {"form": form}, "reply": "على أي منصة تريد ترفع الحملة؟ اكتب «تيك توك» أو «فيسبوك»."}
    form["platform"] = plat
    if plat == "meta" and not fb: return {"state": {}, "reply": "ما لقيت حساب فيسبوك مفعّل بحسابك. اربط حساب فيسبوك من اللوحة وارجع."}
    if plat == "tiktok" and not tt: return {"state": {}, "reply": "ما لقيت حساب تيك توك مفعّل بحسابك. اربط حساب تيك توك من اللوحة وارجع."}
    pool = fb if plat == "meta" else tt
    if form.get("account_id") and not any(a["id"] == form["account_id"] for a in pool): form.pop("account_id", None)
    if "account_id" not in form and len(pool) == 1: form["account_id"] = pool[0]["id"]
    acct = next((a for a in pool if a["id"] == form.get("account_id")), None)
    obj = form.get("objective"); bad_obj = False; pk = "meta" if plat == "meta" else "tiktok"; en = O.parse_enabled(opts.get("obj_enabled")); sup = "، ".join(O.supported_list(pk, en))
    if obj:       # كتالوج الأهداف الموحد: غير مدعوم/مخفي ← سبب واضح + المتاح، بدون fallback صامت ولا بناء خطة
        c_, u_, e_ = O.resolve(pk, obj, en)
        if not c_:
            obj = None; bad_obj = True; form.pop("objective", None); form["_note"] = (e_ if e_ != "هدف غير معروف." else "ما فهمت الهدف.") + " المتاح هنا: " + sup + "."
        else: obj = form["objective"] = c_["key"]
    if plat == "meta" and not obj and not bad_obj: obj = form["objective"] = "whatsapp"
    allowed = [c for c in ((opts or {}).get("countries") or ["IQ"]) if re.fullmatch(r"[A-Z]{2}", str(c))] or ["IQ"]
    cn = lambda cs: "، ".join(L.COUNTRY_AR.get(c, c) for c in cs)
    notes = []
    if got.get("countries_unsup"): notes.append("الدول (%s) مو متاحة بالنظام بعد (المتاح دول عربية وتركيا)." % "، ".join(got["countries_unsup"]))
    badc = [c for c in (form.get("countries") or []) if c not in allowed]
    if badc:
        form["countries"] = [c for c in form["countries"] if c in allowed]
        if not form["countries"]: form.pop("countries", None)
        notes.append("هذي الدول غير مسموحة لحسابك: %s. المسموح: %s." % (cn(badc), cn(allowed)))
    ccs = form.get("countries") or (list(allowed) if len(allowed) == 1 else [])      # حساب مقفل على دولة وحدة: ما في شي نسأله (تظهر بالبطاقة) وما نخزّنها بالحالة
    missing = []
    if not acct: missing.append("الحساب: " + "، ".join((a["name"] or a["id"]) for a in pool[:8]))
    if plat == "tiktok":
        for k, q in MISSING_Q:
            if not form.get(k): missing.append(q)
    else:
        if not form.get("post"): missing.append("رابط منشور الفيديو/الريل من فيسبوك (fb.watch أو facebook.com)")
        if not form.get("budget"): missing.append("الميزانية الإجمالية (مثل 10 دولار أو 15000 دينار)")
        if not form.get("days"): missing.append("كم يوم؟")
    if not obj and plat == "meta": missing.append("الهدف: " + sup)
    if obj == "whatsapp" and not form.get("whatsapp"): missing.append("رقم الواتساب (07XXXXXXXXX)" + (" المربوط بحساب الإعلان" if plat == "tiktok" else ""))
    if obj == "traffic" and not form.get("url"): missing.append("رابط الوجهة (يبدأ بـ https://)")
    if not ccs: missing.append("الدولة: وين تريد الحملة تطلع؟ العراق أو غيرها؟ اكتب الدول (مثل «العراق» أو «السعودية والكويت»). المتاح لحسابك: " + cn(allowed[:14]) + ". أنت تحدد، ما أفترض العراق.")
    note = " ".join([x for x in [form.pop("_note", "")] + notes if x])
    new_state = {"form": form}
    if missing:
        have = []
        if acct: have.append("الحساب «%s»" % (acct["name"] or acct["id"]))
        have.append("المنصة: " + ("فيسبوك" if plat == "meta" else "تيك توك"))
        if obj: have.append((L.META_OBJECTIVES if plat == "meta" else L.OBJECTIVES)[obj])
        if form.get("budget"): have.append("%s %s%s" % ("{:,}".format(int(form["budget"])) if form["budget"] == int(form["budget"]) else form["budget"], "دولار" if form["currency"] == "USD" else "دينار", " (فهمتها هيج، راح تتأكد منها بالبطاقة)" if form.get("inferred") else ""))
        if form.get("days"): have.append("%s يوم" % form["days"])
        if form.get("codes"): have.append("%d كود Spark" % len(form["codes"]))
        if form.get("post"): have.append("رابط المنشور")
        if form.get("countries"): have.append("الدول: " + cn(form["countries"]))
        if form.get("age_min"): have.append("العمر %s-%s" % (form["age_min"], form.get("age_max") or "65"))
        if form.get("interest_names"): have.append("%d اهتمام (أبحث عنها عند تيك توك قبل البطاقة)" % len(form["interest_names"]))
        return {"state": new_state, "reply": (("🤔 ما فهمت «%s»: ما لقيت بيها شي أقدر أسجله بالحملة. اكتبها بشكل ثاني (مثلاً: «الميزانية 25000 دينار»، «يوم واحد»، «محادثات واتساب»).\n" % txt[:50]) if nothing else "") + (note + "\n" if note else "") + ("📌 المحفوظ عندي لحد الآن: " if nothing else "✅ استلمت وحفظت: ") + "، ".join(have) + ".\n" + ("ناقصني شي واحد بس:\n" if len(missing) == 1 else "ناقصني:\n") + "\n".join("• " + q for q in missing) + "\n↩️ جاوبني على الناقص فقط، لا تعيد إرسال الباقي. (أو اكتب «إلغاء»)", "soft_unknown": bool(nothing)}
    names = list(form.get("interest_names") or [])[:20]; imiss = []; popts = opts
    if names and plat == "meta": note = (note + " " if note else "") + "اهتمامات فيسبوك اختارها من نموذج حساب فيسبوك (هنا ما أقدر أضيفها)."; names = []
    if names:      # v106: نبحث كل اسم عند تيك توك (قراءة فقط) ونقبل فقط المطابق حرفياً؛ اللي ما انلقى ننبّه عليه ولا نخمّن
        cache = form.get("_ipick") if isinstance(form.get("_ipick"), dict) and form["_ipick"].get("names") == names else None
        if cache is None:
            lk = (opts or {}).get("interest_lookup")
            if not callable(lk): return {"state": new_state, "reply": "ما كدرت أبحث الاهتمامات هسه. اكتب «بدون اهتمامات» لأرفعها باستهداف عام، أو جرّب بعد شوي."}
            try: res = lk(acct["id"], names)
            except Exception as e: return {"state": new_state, "reply": "ما كدرت أبحث الاهتمامات عند تيك توك (%s). جرّب بعد شوي، أو اكتب «بدون اهتمامات» لأرفعها باستهداف عام." % L.clean_text(str(e), 80)}
            cache = form["_ipick"] = {"names": names, "found": [{"id": str(x["id"]), "name": x.get("name", "")} for x in (res.get("found") or [])][:50], "missing": list(res.get("missing") or [])}
        if not cache["found"]: return {"state": new_state, "reply": "ما لقيت ولا اهتمام من (%s) عند تيك توك. اكتب أسماء ثانية (بالإنكليزي غالباً أدق)، أو اكتب «بدون اهتمامات» لاستهداف عام." % "، ".join(names[:8])}
        popts = {**opts, "picked": cache["found"]}; imiss = cache["missing"]
    amt = ("%d" % form["budget"]) if float(form["budget"]) == int(form["budget"]) else ("%.2f" % form["budget"])
    f = {"objective": obj, "budget": amt, "currency": form["currency"], "days": form["days"], "name": form.get("name", ""), "whatsapp": form.get("whatsapp", ""), "url": form.get("url", ""),
         "age_min": form.get("age_min", ""), "age_max": form.get("age_max", ""), "gender": form.get("gender", "all"), "countries": ccs}
    if form.get("guard"): f["guard"] = "1"
    if names: f["interest_pick"] = [x["id"] for x in popts["picked"]]
    a_ = {"id": acct["id"], "name": acct.get("name"), "currency": acct.get("currency")}
    if plat == "meta": f["post"] = form["post"]; plan, err = L.build_meta_plan(f, a_, popts)
    else: f["codes"] = "\n".join(form["codes"]); plan, err = L.build_plan(f, a_, popts)
    if err: return {"state": new_state, "reply": "⚠️ " + err + "\nصحّحها واكتبها لي، أو اكتب «إلغاء»."}
    plan.setdefault("kind", "tiktok_launch")
    upd = bool(state.get("drafted")) and not fresh
    extra = ("\n(الميزانية فهمتها «%s» لأنك ما كتبت العملة؛ تأكد منها بالبطاقة)" % ("دينار" if form["currency"] == "IQD" else "دولار")) if form.get("inferred") else ""
    if imiss: extra += "\n⚠️ ما لقيت عند تيك توك: %s (ما انضافت للاستهداف)." % "، ".join(imiss[:10])
    if note: extra += "\n" + note
    if re.search(r"(?:لغ[ةه]|نظام\s*الجهاز|مكان\s*ظهور|توسع|expansion|زر\s*الدعوه|زر\s*الدعوة|placement)", _nz(txt)): extra += "\nℹ️ اللغة (العربية)، الحملة اليدوية بدون توسّع تلقائي، ومكان الظهور ونظام الجهاز: النظام يثبّتها حسب إعداده، ما أقدر أغيّرها من هنا."
    keep = {k: v for k, v in form.items() if not k.startswith("_") or k == "_ipick"}
    return {"state": {"form": keep, "drafted": 1}, "reply": ("عدّلتها وجهّزت بطاقة جديدة، أكّد الجديدة بالزر 👇 (لا تضغط على القديمة)" if upd else "جهّزت الحملة، راجع البطاقة وأكّد بالزر 👇") + extra + "\n✏️ تريد تعدّل شي؟ اكتبه بس (مثل: «ميزانية 30 دولار»، «الدول السعودية»، «العمر من 20 إلى 40»).",
            "launch": {"plan": plan, "account": acct["id"]}}
