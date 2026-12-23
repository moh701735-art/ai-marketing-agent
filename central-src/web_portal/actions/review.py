# -*- coding: utf-8 -*-
"""مراجعة الحملات الساعية للموظف الذكي (v51): وحدة نقية بدون شبكة/قاعدة.

- evaluate: حكم كل حملة (قوية/عادية/ضعيفة/تتعلّم/…) بقواعد ثابتة (نفس عتبات الحارس: رسالة ≤0.40$ قوية، ≤0.60$ عادية، أغلى أو صرف بلا نتائج = ضعيفة).
  الذكاء الاصطناعي ما يدخل بأي رقم هنا. أهداف غير الرسائل: ما نحكم بالسعر (النتيجة ضغطات/أحداث)، فقط «صرف بلا نتائج» = ضعيفة.
- make_variants: خيارات «جمهور غير» ثابتة (قائمة محدودة) تُجرَّب كاختبار؛ ما ندّعي إنها أفضل، وما فيه محسّن تلقائي.
- build_report: نص التقرير الساعي (≤2900 حرف للرسالة، يتقسّم لو طويل) مع اقتراحات مرقّمة.
- parse_reply: فهم رد العميل (نعم/طفّي/بدّل/كرّر/لا + رقم + خيار) على الاقتراحات المفتوحة. بدون تنفيذ: التنفيذ بالعامل وبنفس مسارات الأمان.
"""
import re

FX = 1555.0
GOOD_COST, OK_COST = 0.40, 0.60           # $ لكل رسالة (نفس حدود تقرير تيليجرام/الحارس)
LEARN_HOURS, MIN_SPEND = 6.0, 1.0         # قبلها نعتبرها «جديدة»
ZERO_SPEND, ZERO_HOURS = 0.50, 3.0        # صرف ≥0.50$ بعد ≥3 ساعات بلا أي نتيجة = ضعيفة
MAX_MSG = 2900
PLAT_AR = {"tiktok": "تيك توك", "meta": "فيسبوك/إنستغرام", "snapchat": "سناب شات"}
RES_LABEL = {"whatsapp": "رسالة", "traffic": "نقرة", "leads": "عميل محتمل", "sales": "نتيجة", "views": "مشاهدة", "awareness": "وصول", "engagement": "تفاعل", "trf": "سحبة", "vid": "مشاهدة فيديو"}
EMOJI = {"strong": "✅", "ok": "🟡", "weak": "⚠️", "learning": "⏳", "paused": "⏸", "stopped": "⛔", "nodata": "❔"}
VERDICT_AR = {"strong": "قوية", "ok": "عادية", "weak": "ضعيفة", "learning": "جديدة", "paused": "متوقفة", "stopped": "أوقفها الحارس", "nodata": "ما قدرت أقرأها"}


def usd(spend, cur):
    try: x = float(spend)
    except Exception: return None
    return round(x / FX, 2) if str(cur).upper() == "IQD" else round(x, 2)


def evaluate(c):
    """c: {obj, spend_usd, results, age_h, running(bool|None), stopped_by(str|None)} ← {v, cost, why}. v ∈ strong|ok|weak|learning|paused|stopped|nodata."""
    sp, rs, age = c.get("spend_usd"), c.get("results"), float(c.get("age_h") or 0)
    if c.get("stopped_by"): return {"v": "stopped", "cost": None, "why": str(c.get("stopped_by"))[:120]}
    if c.get("running") is False: return {"v": "paused", "cost": None, "why": ""}
    if sp is None: return {"v": "nodata", "cost": None, "why": ""}
    if rs is not None and rs == 0 and sp >= ZERO_SPEND and age >= ZERO_HOURS:
        return {"v": "weak", "cost": None, "why": "صرفت %.2f$ بدون أي نتيجة" % sp}
    if age < LEARN_HOURS or sp < MIN_SPEND: return {"v": "learning", "cost": None, "why": ""}
    if rs is None or rs <= 0: return {"v": "learning", "cost": None, "why": ""}
    cost = round(sp / rs, 2)
    if c.get("obj") != "whatsapp": return {"v": "ok", "cost": cost, "why": ""}                      # بدون حكم بالسعر لغير الرسائل
    if cost <= GOOD_COST: return {"v": "strong", "cost": cost, "why": "سعر الرسالة %.2f$" % cost}
    if cost <= OK_COST: return {"v": "ok", "cost": cost, "why": ""}
    return {"v": "weak", "cost": cost, "why": "سعر الرسالة %.2f$ (أعلى من %.2f$)" % (cost, OK_COST)}


def _pc(p, key): return p.get(key) if isinstance(p, dict) else None


def make_variants(kind, obj, params):
    """حتى 3 خيارات «جمهور غير» ثابتة: [{label, delta}] (delta = تعديل على نموذج الرفع). فيسبوك رسائل: محافظات فقط (ما فيها عمر/جنس)."""
    p = params if isinstance(params, dict) else {}; out = []
    if kind == "meta_launch" and (p.get("objective_key") in (None, "", "whatsapp")):
        cur = tuple(p.get("provinces") or ())
        for provs in (("بغداد",), ("البصرة", "نينوى", "أربيل"), ("النجف", "كربلاء", "بابل")):
            if tuple(provs) != cur: out.append({"label": "محافظات: " + "، ".join(provs), "delta": {"provinces": list(provs)}})
        return out[:3]
    if kind == "meta_launch": g = {"1": "male", "2": "female"}.get((p.get("genders") or [None])[0], "all"); amin, amax = p.get("age_min"), p.get("age_max")
    elif kind == "snap_launch": g = {"m": "male", "f": "female"}.get(p.get("gender"), "all"); amin, amax = p.get("min_age"), p.get("max_age")
    else: g = p.get("gender") if p.get("gender") in ("male", "female") else "all"; amin, amax = p.get("age_min"), p.get("age_max")
    for gen, lab in (("female", "نساء فقط"), ("male", "رجال فقط")):
        if g != gen: out.append({"label": lab, "delta": {"gender": gen}}); break
    for lo, hi in ((18, 34), (25, 44)):
        if (amin, amax) != (lo, hi): out.append({"label": "أعمار %d–%d" % (lo, hi), "delta": {"age_min": str(lo), "age_max": str(hi)}})
    return out[:3]


def _num(x): return ("%g" % round(float(x), 2)) if x is not None else "؟"


def line(c):
    v = c["v"]; nm = (c.get("name") or "حملة")[:50]; lab = RES_LABEL.get(c.get("obj"), "نتيجة")
    if v == "paused": return "%s «%s» — %s" % (EMOJI[v], nm, VERDICT_AR[v])
    if v == "nodata":
        s = "%s «%s» — %s: %s" % (EMOJI[v], nm, VERDICT_AR[v], c.get("why_nodata") or "ما رجع رد من المنصة")
        return s + (("\n   🔎 حساب %s · رقم الحملة %s" % (c.get("acct"), c.get("cid"))) if c.get("cid") and c.get("acct") else "")
    if v == "stopped": return "%s «%s» — %s: %s" % (EMOJI[v], nm, VERDICT_AR[v], c.get("why") or "")
    s = "%s «%s» — صرف %s$ · %s %s" % (EMOJI[v], nm, _num(c.get("spend_usd")), _num(c.get("results")), lab)
    if c.get("cost") is not None: s += " · سعر ال%s %s$" % (lab, _num(c["cost"]))
    s += (" (%s)" % VERDICT_AR[v] if v in ("strong", "weak", "learning") else "")
    im, ck = c.get("impressions"), c.get("clicks")
    if im is not None or ck is not None:
        s += "\n   📈 ظهور %s · نقرات %s" % (_num(im) if im is not None else "؟", _num(ck) if ck is not None else "؟")
        if im and ck is not None and im > 0: s += " · CTR %.2f%%" % (100.0 * ck / im)
    return s


def build_report(items, hello=""):
    """items: حملات بعد evaluate (+ seq للاقتراحات، variants labels). يرجّع قائمة رسائل ≤2900 حرف؛ التقسيم على مستوى الحملة (ما نقصّ حملة ولا نخفيها)."""
    by = {}
    for c in items: by.setdefault(c.get("plat"), []).append(c)
    n_act = sum(1 for c in items if c["v"] in ("strong", "ok", "weak", "learning"))
    head = "📊 تقرير الساعة%s\nعندك %d حملة شغّالة." % (hello, n_act)
    units = []
    for plat in ("tiktok", "meta", "snapchat"):
        for k, c in enumerate(by.get(plat) or []):
            b = [line(c)]
            if c.get("seq") and c["v"] == "weak":
                letters = "أبج"
                vs = "  ".join("%s) %s" % (letters[i], x) for i, x in enumerate(c.get("variants") or [])) if c.get("variants") else ""
                b.append("   اقتراحي: نطفيها ونعيدها بجمهور غير%s.\n   اكتب «بدّل %d أ» أو «طفّي %d» أو «خليها»." % ((" — " + vs) if vs else "", c["seq"], c["seq"]))
            elif c.get("seq") and c["v"] == "strong": b.append("   ناجحة! تريد نكررها؟ اكتب «كرر %d»." % c["seq"])
            units.append((plat, "\n".join(b)[:900]))
    foot = "\nأي سؤال أو نصيحة؟ اسألني." if units else ""
    msgs, cur, last = [], head, None
    for plat, u in units:
        hdr = "" if plat == last else "\n\n◾ %s" % PLAT_AR[plat]
        if len(cur) + len(hdr) + len(u) + 1 > MAX_MSG - len(foot) and cur not in (head, "📊 تكملة التقرير"):
            msgs.append(cur); cur = "📊 تكملة التقرير"; hdr = "\n\n◾ %s" % PLAT_AR[plat]
        cur += hdr + "\n" + u; last = plat
    msgs.append(cur + foot)
    return msgs


# ---------- بطاقات التقرير (v60): بطاقة لكل حملة بدل نص طويل. الأرقام كلها بالكود؛ المنسّق هنا يجهّز نصوص جاهزة (الواجهة تهرب كل شي) ----------
CARD_LIMIT = 12
V_ORDER = {"weak": 0, "strong": 1, "ok": 2, "learning": 3, "nodata": 4, "stopped": 5, "paused": 6}


def money2(usd_val, cur, raw=None):
    """«40,000 د.ع (≈$25.7)» لحساب دينار، «$25.7 (≈40,000 د.ع)» لغيره. raw = الرقم الأصلي بعملة الحساب إن توفر؛ بدونه نحوّل من الدولار بـ1555. None ← «—»."""
    if usd_val is None and raw is None: return "—"
    cur = str(cur or "USD").upper()
    if cur == "IQD":
        iqd = float(raw) if raw is not None else float(usd_val) * FX; d = (float(raw) / FX) if raw is not None else float(usd_val)
        return "{:,.0f} د.ع (≈${})".format(iqd, _num(d))
    d = float(usd_val) if usd_val is not None else float(raw)
    return "${} (≈{:,.0f} د.ع)".format(_num(d), d * FX)


def card(c):
    """dict بطاقة حملة وحدة للواجهة: name/plat/v/verdict/rows[(label,value)]/hint. ما فيه أي معرّف حساب ولا رقم حملة."""
    v = c["v"]; lab = RES_LABEL.get(c.get("obj"), "نتيجة"); cur = c.get("cur") or "USD"; rows = []
    if v in ("strong", "ok", "weak", "learning"):
        today = c.get("spend_today_usd")
        rows.append(("صرف اليوم", money2(today, cur, c.get("spend_today_raw")) if today is not None else "غير متوفر"))
        rows.append(("الصرف الكلي", money2(c.get("spend_usd"), cur, c.get("spend_raw"))))
        rows.append(("النتائج", ("%s %s" % (_num(c.get("results")), lab)) if c.get("results") is not None else "؟"))
        rows.append(("سعر ال%s" % lab, money2(c.get("cost"), cur) if c.get("cost") is not None else "—"))
        im, ck = c.get("impressions"), c.get("clicks")
        rows.append(("الظهور", _num(im) if im is not None else "؟"))
        rows.append(("CTR", ("%.2f%%" % (100.0 * ck / im)) if (im and ck is not None and im > 0) else "—"))
    seq = c.get("seq")
    hint = {"weak": ("اكتب «تبديل %d» أو «طفّي %d»" % (seq, seq)) if seq else "حملة ضعيفة: راجعها أو طفّها من «حملاتي».",
            "strong": ("ناجحة! اكتب «كرر %d» لو تريد نكررها" % seq) if seq else "ناجحة ✅",
            "learning": "حملة جديدة وبياناتها قليلة: لا تحكم عليها بالساعات الأولى.",
            "ok": "أداء عادي: خليها وتابع.",
            "nodata": c.get("why_nodata") or "ما رجع رد من المنصة.", "stopped": c.get("why") or "أوقفها الحارس.", "paused": "متوقفة."}.get(v, "")
    if v == "weak" and seq and c.get("variants"):
        hint += "\nالجمهور البديل: " + " · ".join("%s) %s" % ("أبج"[i], x) for i, x in enumerate(c["variants"][:3])) + " — «تبديل %d» يختار أ، أو اكتب «تبديل %d ب»" % (seq, seq)
    return {"name": (c.get("name") or "حملة")[:50], "plat": PLAT_AR.get(c.get("plat"), ""), "v": v, "verdict": VERDICT_AR.get(v, ""), "rows": rows, "hint": hint, "seq": seq}


def build_cards(items, limit=CARD_LIMIT):
    """التقرير كبطاقات: [(body, payload)] — أول رسالة ملخص نصي، بعدها بطاقة لكل حملة (الضعيفة أولاً ثم الأعلى صرفاً، حتى limit) + سطر «و N أخرى». body = نص احتياطي (digest/لوحة/الموظف يقرؤونه)؛ payload فيه rcard للعرض."""
    act = [c for c in items if c["v"] in ("strong", "ok", "weak", "learning")]
    cnt = lambda k: sum(1 for c in items if c["v"] == k)
    tdy = [c.get("spend_today_usd") for c in act if c.get("spend_today_usd") is not None]
    head = "📊 تقرير الساعة — عندك %d حملة شغّالة\n✅ ناجحة %d · 🟡 عادية %d · ⚠️ ضعيفة %d · ⏳ تتعلّم %d" % (len(act), cnt("strong"), cnt("ok"), cnt("weak"), cnt("learning"))
    if tdy: head += "\n💰 صرف اليوم (تيك توك): " + money2(sum(tdy), "USD")
    if cnt("weak"): head += "\n\nالضعيفة أولاً. اكتب «تبديل رقمها» أو «طفّي رقمها» (يعني الرقم اللي بالبطاقة)."
    order = sorted(items, key=lambda c: (V_ORDER.get(c["v"], 9), -(c.get("spend_usd") or 0)))
    out = [(head, {"kind": "report"})]
    for c in order[:limit]:
        k = card(c); body = line(c) + (("\n   " + k["hint"].replace("\n", "\n   ")) if k["hint"] and c["v"] in ("weak", "strong") else "")
        out.append((body[:900], {"kind": "report", "rcard": k}))
    if len(order) > limit: out.append(("و %d حملة أخرى ما انعرضت هنا. افتح «حملاتي» تشوفها كلها." % (len(order) - limit), {"kind": "report"}))
    return out


_YES = r"(?:نعم|ايه|أيه|إيه|اي|أي|ايوه|أيوه|تمام|اوكي|أوكي|ok|okay|yes|موافق|ماشي)"
_NO = r"(?:لا|لاء|كلا|خليها|خلها|ما اريد|ما أريد|مو الحين|بعدين|no)"
_PAUSE = r"(?:طفي|طفّي|اطفي|أطفي|اطفيها|أطفيها|طفيها|وقف|أوقف|اوقف|وقّف)"
_REPEAT = r"(?:كرر|كرّر|كررها|كرّرها|عيد|أعد|اعد|اعيد)"
_CHANGE = r"(?:بدل|بدّل|بدلها|بدّلها|تبديل|تبدّل|غير|غيّر|غيرها|غيّرها)"
_LET = {"أ": 0, "ا": 0, "a": 0, "1": 0, "ب": 1, "b": 1, "2": 1, "ج": 2, "c": 2, "3": 2}


def _norm(t):
    t = str(t or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")).strip().lower()
    return re.sub(r"[ـً-ْ]", "", re.sub(r"\s+", " ", t))


def parse_reply(text, open_props, in_form=False):
    """open_props: [{seq, kind(relaunch|repeat|pause), variants:int}]. يرجّع None (مو رد على اقتراح) أو {act: accept|decline|pause|repeat|change|ask, seq, variant, why}.
    رد قصير غامض مع أكثر من اقتراح مفتوح ← ask (نسأل أي رقم) بدل التخمين."""
    t = _norm(text)
    if not open_props or not t or len(t) > 60: return None
    seqs = [int(p["seq"]) for p in open_props]; m = re.search(r"\b(\d{1,3})\b", t); n = int(m.group(1)) if m else None
    only = seqs[0] if len(seqs) == 1 else None
    seq = n if n is not None else only
    word = re.sub(r"\b\d{1,3}\b", " ", t); word = re.sub(r"\s+", " ", word).strip()
    letter = None
    mm = re.search(r"(?:^|\s)(أ|ا|ب|ج|[abc])$", word)
    if mm: letter = _LET.get(mm.group(1)); word = word[:mm.start()].strip()
    act = None
    if re.fullmatch(_NO + r"(?: .*)?", word): act = "decline"
    elif re.match(_PAUSE, word): act = "pause"
    elif re.match(_REPEAT, word): act = "repeat"
    elif re.match(_CHANGE, word): act = "change"
    elif re.fullmatch(_YES + r"(?: .*)?", word): act = "accept"
    if not act: return None      # v69: رقم بلا كلمة أمر (مثل «ميزانية 30 الف») ما هو رد على اقتراح: كان يخطف رسائل الحملة الجارية
    if in_form and n is None: return None      # حملة قيد التجهيز: «نعم/لا» بلا رقم ما نعتبرها ردّ على اقتراح (نخلي المحادثة بمسارها)
    if n is not None and n not in seqs: return {"act": "ask", "seq": None, "variant": None, "why": "unknown_seq"}
    if seq is None: return {"act": "ask", "seq": None, "variant": None, "why": "ambiguous"}
    return {"act": act, "seq": seq, "variant": letter}


# ---------- سياق الموظف الذكي (Broker llm.assist: context ≤1800 حرف) + «تعليم الموظف» (ملاحظات المالك) ----------
CTX_MAX = 1800


def digest(items):
    """ملخص قصير لآخر مراجعة (≤450 حرف) يُمرَّر للذكاء الاصطناعي ليجاوب «شلون حملاتي؟» من حقائق نظامنا."""
    if not items: return ""
    parts = []
    for c in items[:12]:
        s = "%s «%s» %s" % (PLAT_AR.get(c.get("plat"), ""), (c.get("name") or "حملة")[:24], VERDICT_AR.get(c.get("v"), ""))
        if c.get("spend_usd") is not None: s += " صرف %s$" % _num(c["spend_usd"])
        if c.get("cost") is not None: s += " سعر %s$" % _num(c["cost"])
        parts.append(s)
    return ("آخر مراجعة: " + "؛ ".join(parts))[:450]


def _stem(w):
    w = w.translate(str.maketrans("ةأإآى", "هاااي"))
    return w[2:] if w.startswith("ال") and len(w) > 4 else w


def _words(t): return {_stem(w) for w in re.findall(r"[\u0600-\u06FFa-zA-Z0-9]{3,}", _norm(t))}      # تطبيع خفيف: ة/ه، أ/ا، «ال» التعريف


def pick_notes(notes, text, limit=450):
    """ملاحظات المالك الأقرب لسؤال العميل (تقاطع كلمات بالعنوان/الوسوم/النص)؛ حتى limit حرف. بدون تطابق ← أول ملاحظة عامة (tags فيها «عام») إن وجدت."""
    q = _words(text); scored = []
    for n in notes or []:
        if not isinstance(n, dict) or not n.get("body"): continue
        w = _words("%s %s %s" % (n.get("title", ""), n.get("tags", ""), n.get("body", ""))); sc = len(q & w) + 2 * len(q & _words(n.get("tags", "") + " " + n.get("title", "")))
        if "عام" in str(n.get("tags", "")): sc += 0.5
        if sc > 0: scored.append((sc, n))
    out, used = [], 0
    for sc, n in sorted(scored, key=lambda x: -x[0]):
        t = "- %s: %s" % (str(n.get("title", ""))[:40], str(n.get("body", ""))[:300])
        if used + len(t) + 1 > limit: continue
        out.append(t); used += len(t) + 1
        if len(out) >= 3: break
    return "\n".join(out)


MEM_KEYS = (("goals", "أهدافه"), ("products", "منتجاته"), ("budget", "ميزانيته المعتادة"), ("countries", "دوله"), ("audience", "جمهوره"), ("platforms", "منصاته"), ("tone", "أسلوبه"), ("topics", "يسأل عادة عن"))


def memory_line(mem, limit=350):
    """سطر «ذاكرة هذا العميل» (≤limit) من ملاحظة + حقائق منقّحة لعميل واحد. دفاع ثاني: ينقّح كل نص هنا (أرقام طويلة/روابط/إيميل/أكواد) ويُسقط أي شي بقي فيه أثر.
    يُستعمل للصياغة والاقتراح فقط؛ ما فيه أي رقم حساب/هاتف. أي خلل بالاستيراد/الشكل -> سطر فاضي (ما نحقن شي)."""
    try: from actions import tg_knowledge as tk
    except Exception: return ""
    if not isinstance(mem, dict): return ""
    parts = []
    note = mem.get("note")
    if isinstance(note, str) and note.strip():
        t, _ = tk.redact(note); t = t.strip()[:200]
        if t and not tk.leaks(t): parts.append(t)
    f = mem.get("facts") if isinstance(mem.get("facts"), dict) else {}
    for k, lab in MEM_KEYS:
        v = f.get(k)
        v = "، ".join(str(x) for x in v[:5]) if isinstance(v, list) else (str(v) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else "")
        if not v.strip(): continue
        t, _ = tk.redact(v); t = t.strip()[:70]
        if t and not tk.leaks(t): parts.append("%s: %s" % (lab, t))
    if not parts: return ""
    out = "ذاكرة هذا العميل (للصياغة فقط): " + " · ".join(parts)
    return out[:limit]


def compose_context(base, dig="", notes="", memory=""):
    """base (حسابات/قواعد) + ملخص المراجعة + ذاكرة العميل + نصائح المالك ضمن حد Broker (1800). الأولوية للأحدث: نقصّ base أول."""
    tail = "\n".join(x for x in (dig, memory, ("نصائح مالك النظام (اتبعها بصياغتك):\n" + notes) if notes else "") if x)
    room = max(0, CTX_MAX - len(tail) - 1)
    return ((base or "")[:room] + ("\n" if base and tail else "") + tail)[:CTX_MAX]
