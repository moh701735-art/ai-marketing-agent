# -*- coding: utf-8 -*-
"""تحويل تصدير تيليجرام (result.json) لمسودات «ملاحظات الموظف الذكي» مجهّلة (v57). stdlib فقط، بلا شبكة، بلا DB.
القاعدة: أي رقم هاتف/إيميل/رابط/كود Spark/رقم حساب/يوزر يُشطب بالكود قبل ما يوصل لأي مسودة؛ وأي نص بقي فيه أثر يُرفض (`leaks`).
المخرجات مسودات يراجعها المالك قبل الإدخال؛ ما في إدخال تلقائي."""
import json, re, sys, os

RULES = [  # (اسم، regex، بديل) — الترتيب مهم: الروابط/الإيميل قبل الأرقام
    ("url", re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|net|io|me|tech|cloud|app|org|ly|tv)\b\S*", re.I), "<رابط>"),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<إيميل>"),
    ("handle", re.compile(r"(?<![\w])@[A-Za-z0-9_]{3,}"), "<يوزر>"),
    ("acct", re.compile(r"\bact_\d+\b", re.I), "<حساب>"),
    ("spark", re.compile(r"#[A-Za-z0-9+/=_\-]{6,}"), "<كود>"),
    ("blob", re.compile(r"(?<![A-Za-z0-9+/=_\-])[A-Za-z0-9+/=_\-]{24,}(?![A-Za-z0-9+/=_\-])"), "<كود>"),
    ("phone", re.compile(r"(?<!\d)(?:\+?964|0)?7\d{9}(?!\d)|\+?\d[\d \-]{8,}\d"), "<رقم>"),
    ("longnum", re.compile(r"(?<!\d)\d{6,}(?!\d)"), "<رقم>"),
]
TOPICS = [  # (مفتاح، عنوان الملاحظة، كلمات مفتاحية)
    ("budget", "الميزانية وكيف تنكتب", r"ميزاني|budget|دولار|دينار|\$|الف|ألف"),
    ("price", "سعر الرسالة والنتائج", r"سعر الرسال|سعر الرساله|الرسال|رسائل|محادث|نتيج|cpm|cpc|ctr"),
    ("stop", "إيقاف وتشغيل الحملة", r"طفي|اطفي|أطفي|وقف|ايقاف|إيقاف|شغل|فعل|pause|activate"),
    ("launch", "رفع حملة جديدة", r"ارفع|رفع|حمل[ةه]|campaign|spark|سبارك|روج|روّج"),
    ("audience", "الجمهور والاستهداف", r"جمهور|اهتمام|استهداف|عمر|جنس|دول[ةه]|محافظ"),
    ("link", "ربط الحسابات", r"ربط|اربط|توكن|link|تسجيل دخول|اضافة حساب|إضافة حساب"),
    ("error", "أخطاء شائعة وحلولها", r"خطأ|خطا|فشل|مرفوض|ما اشتغل|ما يشتغل|مشكل|error|failed"),
    ("report", "التقارير والنتائج", r"تقرير|صرف|نتائج|احصائ|إحصائ|report"),
    ("sub", "الاشتراك والتجديد", r"اشتراك|تجديد|باق[ةه]|سعر الاشتراك"),
    ("video", "الفيديو والسكربت", r"سكربت|فيديو|محتوى|تصميم"),
]
MAX_BODY, MAX_TITLE = 600, 80


def redact(text):
    """-> (نص منقّح، قائمة أنواع ما انشطب)"""
    t, hit = str(text or ""), []
    for name, rx, rep in RULES:
        t, n = rx.subn(rep, t)
        if n: hit.append(name)
    return re.sub(r"[ \t]+", " ", t).strip(), hit


def leaks(text):
    """أثر حساس باقي بالنص؟ -> قائمة أسباب (فاضية = نظيف). يُستعمل كبوابة أخيرة قبل أي إدخال."""
    t, why = str(text or ""), []
    if re.search(r"\d{6,}", t): why.append("digits>=6")
    if re.search(r"https?://|www\.|[\w-]+\.(?:com|net|io|me|tech|cloud|app|org)\b", t, re.I): why.append("url")
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t): why.append("email")
    if re.search(r"(?<![\w])@[A-Za-z0-9_]{3,}", t): why.append("handle")
    if re.search(r"\bact_\d+", t, re.I): why.append("acct")
    if re.search(r"#[A-Za-z0-9+/=_\-]{6,}", t) or re.search(r"[A-Za-z0-9+/=_\-]{24,}", t): why.append("code")
    return why


def _flat(x):
    if isinstance(x, str): return x
    if isinstance(x, list): return "".join(_flat(i) if isinstance(i, str) else _flat(i.get("text", "")) if isinstance(i, dict) else "" for i in x)
    return ""


def load_export(path):
    """result.json (محادثة وحدة أو تصدير كامل) -> قائمة رسائل [{from, date, text}] مرتبة. الخدمة/الوسائط بلا نص تُسقط."""
    with open(path, "r", encoding="utf-8") as f: d = json.load(f)
    chats = [d] if isinstance(d.get("messages"), list) else [c for c in ((d.get("chats") or {}).get("list") or []) if isinstance(c.get("messages"), list)]
    out = []
    for ci, c in enumerate(chats):
        for m in c["messages"]:
            if m.get("type") != "message": continue
            tx = _flat(m.get("text")).strip()
            if tx: out.append({"chat": ci, "from": str(m.get("from") or m.get("from_id") or ""), "date": str(m.get("date") or ""), "text": tx})
    return out


def split_pairs(msgs, bot_names=None, window_msgs=3):
    """(سؤال، جواب): رسالة من غير البوت يتبعها رد البوت خلال window_msgs رسائل بنفس المحادثة. البوت = اسم فيه كلمة من bot_names أو فيه «bot»."""
    names = [b.lower() for b in (bot_names or [])]
    isbot = lambda s: any(n in s.lower() for n in names) if names else "bot" in s.lower()
    pairs = []
    for i, m in enumerate(msgs):
        if isbot(m["from"]): continue
        for j in range(i + 1, min(len(msgs), i + 1 + window_msgs)):
            n = msgs[j]
            if n["chat"] != m["chat"]: break
            if isbot(n["from"]): pairs.append((m["text"], n["text"], n["date"])); break
            if not isbot(n["from"]) and n["from"] == m["from"]: continue
    return pairs


def topic_of(text):
    t = str(text or "").lower()
    best, bn = None, 0
    for key, _, kw in TOPICS:
        n = len(re.findall(kw, t))
        if n > bn: best, bn = key, n
    return best


def _clip(t, n=MAX_BODY):
    if len(t) <= n: return t
    cut = t[:n]; k = max(cut.rfind(". "), cut.rfind("\n"), cut.rfind("؟ "), cut.rfind("! "))
    return (cut[:k + 1] if k > n * 0.5 else cut).strip()


def draft_notes(pairs, min_pairs=2, max_notes=12):
    """يجمّع الأزواج بالموضوع، يختار أنسب جواب منقّح لكل موضوع (طول 80..600، بلا أثر حساس). -> (مسودات، إحصاءات)"""
    buckets, st = {}, {"pairs": len(pairs), "redacted": 0, "dropped_leak": 0}
    for q, a, d in pairs:
        key = topic_of(q + " " + a)
        if not key: continue
        qa, hq = redact(q); aa, ha = redact(a)
        if hq or ha: st["redacted"] += 1
        if leaks(aa) or len(aa) < 40: st["dropped_leak"] += 1 if leaks(aa) else 0; continue
        buckets.setdefault(key, []).append((qa, aa, d))
    notes = []
    for key, title, kw in TOPICS:
        items = buckets.get(key) or []
        if len(items) < min_pairs: continue
        def score(it): return (min(len(re.findall(kw, it[1].lower())), 5), 80 <= len(it[1]) <= MAX_BODY, it[2])
        qa, aa, _ = max(items, key=score)
        body = _clip(aa)
        if leaks(body) or leaks(title): continue
        notes.append({"title": title[:MAX_TITLE], "body": body, "tags": key, "count": len(items), "sample_q": qa[:160]})
    notes.sort(key=lambda n: -n["count"])
    return notes[:max_notes], st


COUNTRIES = (("العراق", r"عراق"), ("السعودية", r"سعودي"), ("الكويت", r"كويت"), ("الإمارات", r"[اإ]مارات"), ("قطر", r"قطر"), ("البحرين", r"بحرين"), ("عمان", r"(?<![\u0600-\u06FF])(?:ل|ب)?(?:ال)?عمان"),
             ("مصر", r"(?<![\u0600-\u06FF])(?:ل|ب)?(?:ال)?مصر"), ("الأردن", r"[اأ]ردن"), ("لبنان", r"لبنان"), ("سوريا", r"سوري"), ("المغرب", r"مغرب"), ("تركيا", r"تركي"))      # مطابقة الجذر: «للعراق/بالعراق/العراق»
GOALS = (("رسائل واتساب", r"واتس|رسائل|رسايل|محادث"), ("زيارات للموقع", r"زيارات|زيارة|موقع|ترافيك"), ("عملاء محتملين", r"عملاء محتملين|عميل محتمل|ليد|lead"),
         ("مبيعات", r"مبيعات|مبيع|بيع"), ("مشاهدات", r"مشاهدات|مشاهده|مشاهدة"))
FACT_KEYS = ("goals", "products", "budget", "countries", "audience", "platforms", "tone", "topics")     # لازم تطابق review.MEM_KEYS


def client_facts(msgs, bot_names=None):
    """حقائق مختصرة منقّحة عن عميل واحد من رسائله هو فقط (مو رد البوت): أهدافه المعتادة، ميزانية نموذجية، دول، أكثر المواضيع. ما فيها أي رقم طويل/رابط/اسم حساب. يطلعها المالك ويراجعها قبل الحفظ بذاكرة ذاك العميل."""
    names = [b.lower() for b in (bot_names or [])]
    mine = [m["text"] for m in msgs if not (any(n in m["from"].lower() for n in names) if names else "bot" in m["from"].lower())]
    blob = " ".join(mine); low = blob.lower(); f = {}
    g = [lab for lab, rx in GOALS if len(re.findall(rx, low)) >= 1]
    if g: f["goals"] = g[:3]
    usd = sorted(int(x) for x in re.findall(r"(\d{1,3})\s*(?:دولار|\$|usd)", low) if 1 <= int(x) <= 500)
    iqd = sorted(int(x) for x in re.findall(r"(\d{1,3})\s*(?:الف|ألف)", low) if 1 <= int(x) <= 999)
    if usd: f["budget"] = "غالباً %d دولار" % usd[len(usd) // 2]
    elif iqd: f["budget"] = "غالباً %d ألف دينار" % iqd[len(iqd) // 2]
    cs = sorted(((len(re.findall(rx, blob)), c) for c, rx in COUNTRIES if re.search(rx, blob)), reverse=True)
    if cs: f["countries"] = [c for _, c in cs[:3]]
    tc = {}
    for t in mine:
        k = topic_of(t)
        if k: tc[k] = tc.get(k, 0) + 1
    ttl = {k: ttl_ for k, ttl_, _ in TOPICS}
    if tc: f["topics"] = [ttl[k] for k, _ in sorted(tc.items(), key=lambda x: -x[1])[:3]]
    out = {}
    for k, v in f.items():
        vv = [redact(x)[0] for x in v] if isinstance(v, list) else redact(v)[0]
        if not leaks(" ".join(vv) if isinstance(vv, list) else vv): out[k] = vv
    return out


def build(path, bot_names=None, min_pairs=2):
    msgs = load_export(path)
    notes, st = draft_notes(split_pairs(msgs, bot_names), min_pairs=min_pairs)
    st["messages"] = len(msgs); st["notes"] = len(notes)
    return {"notes": notes, "stats": st}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="مسودات ملاحظات الموظف الذكي من تصدير تيليجرام (مجهّلة، بلا إدخال)")
    p.add_argument("file"); p.add_argument("--bot", action="append", default=[], help="جزء من اسم البوت (متكرر)"); p.add_argument("--min", type=int, default=2); p.add_argument("--out", default="")
    p.add_argument("--facts", default="", help="يكتب حقائق عميل واحد (من رسائله فقط) بهذا الملف لذاكرة العميل")
    a = p.parse_args(argv)
    if a.facts:
        fx = client_facts(load_export(a.file), a.bot)
        with open(a.facts, "w", encoding="utf-8") as f: json.dump(fx, f, ensure_ascii=False, indent=1)
        print("حقائق العميل:", json.dumps(fx, ensure_ascii=False)); return 0
    r = build(a.file, a.bot, a.min)
    s = r["stats"]; print("رسائل: %(messages)s · أزواج: %(pairs)s · انشطب منها شي: %(redacted)s · انرفض لأثر حساس: %(dropped_leak)s · مسودات: %(notes)s" % s)
    for i, n in enumerate(r["notes"], 1): print("\n%d) %s  [%d مرة]\n   %s" % (i, n["title"], n["count"], n["body"]))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f: json.dump({"notes": [{k: n[k] for k in ("title", "body", "tags")} for n in r["notes"]]}, f, ensure_ascii=False, indent=1)
        print("\nانكتب:", a.out)
    return 0


if __name__ == "__main__": sys.exit(main())
