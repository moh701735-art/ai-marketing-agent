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


INTENTS = (  # (مفتاح، عنوان، regex على كلام صاحب الرسالة، «معناه/شنو يسوي الموظف» — ثابت من عندنا، العبارات تُؤخذ من كلام المالك نفسه)
    ("stop", "عبارات «إيقاف حملة»", r"طفي|اطفي|اقاف|ايقاف|وقف|(?:^|\s)احذف", "العميل يقصد إيقاف حملة. إذا ما ذكر اسمها اسأله عن اسم الحملة. الإيقاف فقط (ما نشغّل ولا نحذف: إذا قال احذف قل له نوقفها)، وتنفيذه يتم من «حملاتي»."),
    ("status", "عبارات «شلون الحملة / كم صرفت»", r"شخبار|شلون حمل|شكد صارف|كم صرف|صرف حمل|شتغلت لحد", "العميل يسأل عن حال حملة أو صرفها. جاوبه من أرقام «حملاتي»/التقرير فقط، وإذا الحملة جديدة قل إنها تتعلّم وما تنحكم عليها بالساعات الأولى."),
    ("report", "عبارات «تقرير»", r"تقرير|تقارير", "العميل يريد تقرير الأداء. وجّهه لصفحة «حملاتي» وللتقرير الساعي بالمحادثة، وإذا حدد منصة (مثل تيك توك) خصّص الجواب لها."),
    ("active", "عبارات «الحملات الشغالة»", r"حملات.*(?:نشط|شغال)|(?:نشط|شغال).*حملات", "العميل يسأل عن حملاته الشغالة حالياً. اعرض الشغالة فقط وقل كم حملة متوقفة."),
    ("launch", "عبارات «ارفع حملة»", r"ارفع|اريد اروج|اريد حمل|اريد عملاء|نزل|روج|ترويج", "العميل يريد حملة جديدة. ناقصك عادةً: المنصة، الحساب، الهدف، الميزانية (20 الف = دينار، 20 دولار = دولار)، عدد الأيام، المحتوى (كود Spark أو رابط منشور). اسأله عن الناقص فقط، ولا تنشئ شي قبل بطاقة المراجعة وزر التأكيد."),
    ("topup", "عبارات «تعبئة رصيد»", r"اعبي|تعبئ|شحن", "العميل يريد تعبئة رصيد. تعبئة الرصيد من الموقع غير متاحة حالياً: قل له بصراحة وانصحه يتواصل مع الإدارة، ولا تعده بشي."),
    ("accounts", "عبارات «كم حساب / الرصيد»", r"كم حساب|شكد اكو رصيد|شكد رصيد", "العميل يسأل عن حساباته المربوطة أو رصيدها. جاوبه من قائمة حساباته المربوطة، والرصيد يشوفه من المنصة نفسها."),
    ("orders", "عبارات «الطلبات»", r"(?:^|\s)طلبات|دزلي الطلبات", "الكلمة «طلبات» تحتمل: طلبات صفحات الهبوط (صفحة «طلباتي») أو استمارات العملاء المحتملين. اسأله أيهما يقصد قبل ما تجاوب."),
)
KW_RX = re.compile(r"^[\u0600-\u06FF ]{2,22}$")


def owner_phrasebook(msgs, owner, min_len=4, per_intent=6, skip=()):
    """«قاموس عبارات»: من رسائل المالك نفسه فقط (عربي طبيعي، بدون أوامر /، بدون إنجليزي/روابط/أرقام) نصنّف حسب النية ونطلع ملاحظات (≤600 حرف) بعباراته الفعلية + معنى ثابت من عندنا.
    وتطلع كلماته القصيرة (مثل «ستائر»، «عبايه») كمنتجات يستعملها (حقيقة للذاكرة). -> (ملاحظات، منتجات، إحصاءات)"""
    mine, seen = [], set()
    for m in msgs:
        if m["from"] != owner: continue
        t = m["text"].strip()
        if t.startswith("/") or len(t) > 90 or "\n" in t or re.search(r"[A-Za-z]", t): continue
        c, hit = redact(t)
        if hit or "<" in c or leaks(c) or len(re.findall(r"[\u0600-\u06FF]", c)) < min_len: continue
        c = re.sub(r"\s+", " ", re.sub(r"\s*بحساب\b.*$", "", c)).strip()                        # أسماء حسابات العملاء ما تدخل
        if len(c) < 4 or re.search(r"(?:^|\s)ام\s", c) or any(w in c for w in skip): continue    # أسماء أشخاص/حملات معينة: يحددها المالك بـ--skip
        if c not in seen: seen.add(c); mine.append(c)
    notes, used = [], set()
    for key, title, rx, meaning in INTENTS:
        ex = [t for t in mine if re.search(rx, t) and t not in used]
        if not ex: continue
        ex = sorted(ex, key=len)[:per_intent]; used.update(ex)
        body = "العميل ممكن يكتب مثلاً: " + "، ".join("«%s»" % e for e in ex) + ". " + meaning
        if len(body) > MAX_BODY: body = _clip(body)
        if not leaks(body): notes.append({"title": title[:MAX_TITLE], "body": body, "tags": key})
    STOP = {"اوامر", "محمد", "ستارت", "تقرير", "ترويج", "طلبات", "احذف", "وجه", "فيس", "حمله", "حملة", "الكل", "مبيض", "وبردات", "حيدر", "تسويق", "وترويج", "اومر", "رررر", "يوم", "اوامر", "واحد", "حسن", "باش"}
    prods = []
    for t in mine:
        if t in used or not KW_RX.match(t) or len(t.split()) > 2: continue
        for w in t.split():
            if len(w) >= 3 and w not in STOP and w not in prods: prods.append(w)
    return notes, prods[:12], {"owner_msgs": sum(1 for m in msgs if m["from"] == owner), "kept": len(mine), "notes": len(notes)}


def build(path, bot_names=None, min_pairs=2):
    msgs = load_export(path)
    notes, st = draft_notes(split_pairs(msgs, bot_names), min_pairs=min_pairs)
    st["messages"] = len(msgs); st["notes"] = len(notes)
    return {"notes": notes, "stats": st}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="مسودات ملاحظات الموظف الذكي من تصدير تيليجرام (مجهّلة، بلا إدخال)")
    p.add_argument("file"); p.add_argument("--bot", action="append", default=[], help="جزء من اسم البوت (متكرر)"); p.add_argument("--min", type=int, default=2); p.add_argument("--out", default="")
    p.add_argument("--owner", default="", help="اسم المرسل (صاحبك) لقاموس العبارات: يكتب مسودات من كلامه فقط بالملف --out")
    p.add_argument("--skip", action="append", default=[], help="كلمة/اسم يُستبعد (أسماء عملاء/حملات) من قاموس العبارات")
    p.add_argument("--facts", default="", help="يكتب حقائق عميل واحد (من رسائله فقط) بهذا الملف لذاكرة العميل")
    a = p.parse_args(argv)
    if a.owner:
        nt, pr, st = owner_phrasebook(load_export(a.file), a.owner, skip=a.skip)
        print("رسائل صاحبك: %(owner_msgs)s · نظيفة بعد الفلتر: %(kept)s · ملاحظات: %(notes)s" % st)
        for i, n in enumerate(nt, 1): print("\n%d) %s\n   %s" % (i, n["title"], n["body"]))
        print("\nكلماته (منتجات): " + "، ".join(pr))
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f: json.dump({"notes": nt, "products": pr}, f, ensure_ascii=False, indent=1)
        return 0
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
