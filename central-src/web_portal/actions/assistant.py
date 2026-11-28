# -*- coding: utf-8 -*-
"""الموظف الذكي (مساعد المحادثة بالموقع): محلل عربي ثابت (بدون LLM، فما في مفتاح ولا حقن أوامر) يفهم «ارفع حملة…» و«طفّي حملة…» ويكمل الناقص بأسئلة.
وحدة نقية (بدون شبكة/قاعدة): handle(text, accounts, opts, state) → {state, reply, launch|pause|None}. التنفيذ والتأكيد يتم خارجها بنفس مسار الموقع:
الرفع يمر ببطاقة مراجعة وزر تأكيد (service/launch.py + web.actions)، والإيقاف ينفّذ مباشرة (يقلّل الصرف) عبر tiktok.pause_by_name الموجودة ببوتات تليجرام."""
import re
from service import launch as L

AR = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
DAYS_W = {"واحد": 1, "يوم": 1, "يومين": 2, "يومان": 2, "ثلاثه": 3, "ثلاث": 3, "اربعه": 4, "اربع": 4, "خمسه": 5, "خمس": 5, "سته": 6, "ست": 6, "سبعه": 7, "سبع": 7, "اسبوع": 7, "عشره": 10, "عشر": 10}
OBJ_W = (("whatsapp", r"واتس|whats|محادث|رسائل|رسايل|مراسل"), ("traffic", r"زيار|ترافيك|traffic|نقرات|كليك"), ("leads", r"عملاء محتمل|ليد|lead|تسجيل"), ("sales", r"مبيع|بيع|sales|شراء"))
HELP = ("أنا الموظف الذكي 👋 أرفع وأطفّي حملات تيك توك لحسابك.\n"
        "• ارفع حملة: «ارفع حملة على حساب boostpro13 محادثات واتساب 07701234567 ميزانية 25000 دينار يوم واحد» ثم الصق كود Spark (كل كود بسطر).\n"
        "• طفّي حملة: «طفّي حملة زوز» (أو «طفّي حملة زوز بحساب boostpro13»).\n"
        "• أي شي ناقص أسألك عنه. وقبل أي صرف أعرض لك بطاقة مراجعة وتأكد بزر.")


def norm(s):
    s = str(s or "").translate(AR).lower()
    s = re.sub("[ً-ٟـ]", "", s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")): s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def _looks_like_code(tok):
    t = tok.lstrip("#")
    return bool(L.CODE_RE.fullmatch(t)) and bool(re.search(r"[A-Za-z]", t)) and bool(re.search(r"[0-9+/=_\-.]", t)) and not t.lower().startswith("http") and not re.fullmatch(r"[0-9]+", t)


def _find_account(text, accounts):
    nt = norm(text); best = None
    for a in accounts:
        nm = norm(a.get("name"))
        if len(nm) >= 3 and nm in nt and (best is None or len(nm) > len(norm(best.get("name")))): best = a
        if str(a.get("id")) in nt.replace(" ", ""): return a
    return best


def _budget(text):
    """(المبلغ، العملة، مستنتجة؟) — قواعد المالك: وحدة صريحة تغلب؛ رقم بلا وحدة: ≥1000 دينار، أقل دولار (تظهر بالبطاقة قبل التأكيد)."""
    t = re.sub(r"https?://\S+", " ", text); t = re.sub(r"(?:\+?964|0)?7[3-9][0-9]{8}", " ", t.translate(AR).replace(" ", " "))
    t = re.sub(r"[A-Za-z0-9+/=_\-.#]{12,}", " ", t)
    t = re.sub(r"\d+\s*(?:يوم|ايام|أيام)|(?:عمر|اعمار|أعمار)[^\d]{0,12}\d+\s*(?:الى|إلى|لين|حتى|-)?\s*\d*", " ", t)
    m = re.search(r"(?:ميزاني[ةه]|بميزاني[ةه])\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)?\s*(دولار|\$|usd|دينار|iqd|د\.ع)?", t, re.I) or re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)?\s*(دولار|\$|usd|دينار|iqd|د\.ع)", t, re.I) or re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(الف|ألف|k)\b", t, re.I)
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
    m = re.search(r"(?<!\d)(\d{1,2})\s*(?:يوم|ايام)", t)
    if m: return int(m.group(1))
    for ph, v in DAY_PHRASES:
        if ph in t: return v
    return None


def _objective(text):
    t = norm(text)
    for k, rx in OBJ_W:
        if re.search(rx, t): return k
    return None


def extract(text, accounts, opts):
    """يطلع كل الحقول المفهومة من رسالة واحدة (قاموس بالحقول الموجودة فقط)."""
    out = {}; raw = str(text or "")
    toks = [x for x in re.split(r"[\s,;،]+", raw) if x]
    codes = [x.lstrip("#") for x in toks if _looks_like_code(x)]
    if codes: out["codes"] = list(dict.fromkeys(codes))
    for x in toks:
        wa = L.wa_local(x)
        if wa and "whatsapp" not in out: out["whatsapp"] = wa
        if re.fullmatch(r"https://\S{4,900}", x) and "url" not in out: out["url"] = x
    rawb = raw
    for ac in accounts:
        for tok in (ac.get("name"), ac.get("id")):
            if tok and len(str(tok)) >= 2: rawb = re.sub(re.escape(str(tok)), " ", rawb, flags=re.I)
    b = _budget(rawb)
    if b: out["budget"], out["currency"], out["inferred"] = b[0], b[1], b[2]
    d = _days(raw)
    if d: out["days"] = d
    o = _objective(raw)
    if o: out["objective"] = o
    a = _find_account(raw, accounts)
    if a: out["account_id"] = a["id"]
    m = re.search(r"(?:سمي(?:ها|ه)?|اسم(?: الحمل[ةه])?)\s*[:=]?\s*(.+?)(?:\s+(?:بحساب|ميزاني|يوم|ايام|واتس|محادث|زيار)|$)", raw.translate(AR), re.S)
    if m and m.group(1).strip(): out["name"] = L.clean_text(m.group(1), 120)
    m = re.search(r"(?:عمر|اعمار|أعمار)\s*(?:من)?\s*([0-9]{2})\s*(?:الى|إلى|لين|حتى|-)\s*([0-9]{2})", raw.translate(AR))
    if m: out["age_min"], out["age_max"] = m.group(1), m.group(2)
    n = norm(raw)
    if re.search(r"\b(?:ذكور|رجال|شباب)\b", n): out["gender"] = "male"
    if re.search(r"\b(?:اناث|نساء|بنات|حريم)\b", n): out["gender"] = "female"
    cs = [iso for iso, nm in L.COUNTRY_AR.items() if iso in (opts or {}).get("countries", ["IQ"]) and re.search(r"(?<![^\W\d_])" + re.escape(norm(nm)) + r"(?![^\W\d_])", n)]
    if cs and re.search(r"دول", n): out["countries"] = cs
    return out


def _merge(state, got):
    f = dict(state.get("form") or {})
    for k, v in got.items():
        if k == "codes": f["codes"] = list(dict.fromkeys((f.get("codes") or []) + v))[: L.MAX_CODES + 5]
        else: f[k] = v
    return f


MISSING_Q = (("objective", "هدف الحملة: محادثات واتساب / زيارات / عملاء محتملين / مبيعات؟"), ("codes", "كود Spark (الصقه، كل كود بسطر)"), ("budget", "الميزانية الإجمالية (مثل 25000 دينار أو 20 دولار)"), ("days", "كم يوم؟"))


def handle(text, accounts, opts, state):
    """accounts: [{id,name,currency}] تيك توك المفعّلة. state: حالة المحادثة السابقة. يرجع {state, reply, launch?:{form,acct}, pause?:{name,accounts}}"""
    state = dict(state or {}); txt = str(text or "").strip()
    n = norm(txt)
    if re.search(r"^(?:الغاء|الغي|الغ|كنسل|cancel|لا تكمل|خلاص|انسى)\b", n):
        return {"state": {}, "reply": "تمام، ألغيت. كل شي ينقال من جديد 👍"}
    if not accounts: return {"state": {}, "reply": "ما لقيت حساب تيك توك مفعّل بحسابك. تواصل مع الإدارة."}
    m = re.search(r"(?:طف[يى]|اطف[يى]|أطف[يى]|وقف|أوقف|ايقاف|إيقاف)\s+(?:لي\s+|لنا\s+)?(?:ال)?حمل[ةه]\s+(.+)", txt, re.S)
    if m and not state.get("form"):
        name = re.split(r"\s+(?:بحساب|على حساب|في حساب)\s+", m.group(1).strip(), 1)[0].strip().strip("«»\"'")[:80]
        acc = _find_account(m.group(1), accounts) if re.search(r"(?:بحساب|حساب)", m.group(1)) else None
        if not name: return {"state": {}, "reply": "اكتب اسم الحملة اللي تريد أطفيها، مثل: «طفّي حملة زوز»."}
        return {"state": {}, "reply": "ثواني، أدور على الحملة «%s» وأطفيها…" % name, "pause": {"name": name, "accounts": [acc["id"]] if acc else [a["id"] for a in accounts][:40]}}
    launch_words = re.search(r"(?:ارفع|رفع|روج|روّج|اسوي|سوي|سوّي|انشئ|أنشئ|اريد|أريد|ابي|أبي)\b[^\n]{0,30}(?:حمل[ةه]|اعلان|إعلان)|(?:حمل[ةه]|اعلان)\s+(?:جديد|على)", txt)
    if not state.get("form") and not launch_words:
        got = extract(txt, accounts, opts)
        if not ({"codes", "budget"} & set(got)): return {"state": {}, "reply": HELP}     # ما فهمت نيّة: ما أخمّن
    got = extract(txt, accounts, opts)
    form = _merge(state, got)
    if "account_id" not in form and len(accounts) == 1: form["account_id"] = accounts[0]["id"]
    acct = next((a for a in accounts if a["id"] == form.get("account_id")), None)
    missing = []
    if not acct: missing.append("الحساب: " + "، ".join(a["name"] or a["id"] for a in accounts[:8]))
    for k, q in MISSING_Q:
        if not form.get(k): missing.append(q)
    obj = form.get("objective")
    if obj == "whatsapp" and not form.get("whatsapp"): missing.append("رقم الواتساب (07XXXXXXXXX) المربوط بحساب الإعلان")
    if obj == "traffic" and not form.get("url"): missing.append("رابط الوجهة (يبدأ بـ https://)")
    new_state = {"form": form}
    if missing:
        have = []
        if acct: have.append("الحساب «%s»" % (acct["name"] or acct["id"]))
        if obj: have.append(L.OBJECTIVES[obj])
        if form.get("budget"): have.append("%s %s%s" % ("{:,}".format(int(form["budget"])) if form["budget"] == int(form["budget"]) else form["budget"], "دولار" if form["currency"] == "USD" else "دينار", " (فهمتها هيج، راح تتأكد منها بالبطاقة)" if form.get("inferred") else ""))
        if form.get("days"): have.append("%s يوم" % form["days"])
        if form.get("codes"): have.append("%d كود Spark" % len(form["codes"]))
        return {"state": new_state, "reply": ("فهمت: " + "، ".join(have) + ".\n" if have else "") + "ناقصني:\n" + "\n".join("• " + q for q in missing) + "\n(أو اكتب «إلغاء»)"}
    f = {"objective": obj, "codes": "\n".join(form["codes"]), "budget": form["budget"], "currency": form["currency"], "days": form["days"], "name": form.get("name", ""),
         "whatsapp": form.get("whatsapp", ""), "url": form.get("url", ""), "age_min": form.get("age_min", ""), "age_max": form.get("age_max", ""), "gender": form.get("gender", "all"), "countries": form.get("countries", [])}
    f["budget"] = ("%d" % f["budget"]) if float(f["budget"]) == int(f["budget"]) else ("%.2f" % f["budget"])
    plan, err = L.build_plan(f, {"id": acct["id"], "name": acct.get("name"), "currency": acct.get("currency")}, opts)
    if err: return {"state": new_state, "reply": "⚠️ " + err + "\nصحّحها واكتبها لي، أو اكتب «إلغاء»."}
    return {"state": {}, "reply": "جهّزت الحملة، راجع البطاقة وأكّد بالزر 👇" + ("\n(الميزانية فهمتها «%s» لأنك ما كتبت العملة؛ تأكد منها بالبطاقة)" % ("دينار" if form["currency"] == "IQD" else "دولار") if form.get("inferred") else ""),
            "launch": {"plan": plan, "account": acct["id"]}}
