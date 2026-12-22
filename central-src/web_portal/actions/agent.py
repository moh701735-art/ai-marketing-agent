# -*- coding: utf-8 -*-
"""v118 «الموظف الذكي كوكيل»: وحدة نقية (بدون I/O) لبناء سياق الوكيل، فحص خطته، وحل أسماء الحملات.
القاعدة: الذكاء الاصطناعي (Broker llm.agent) يخطّط فقط (رد + نداءات أدوات من قائمة بيضاء)، والتنفيذ والأرقام والفلوس كلها من كود web_actions.
أي خطة غير صالحة تُرمى ويرجع الموقع للسلوك القديم (ask_assist)."""
import re
from . import campaign_nlu

CTX_MAX, RES_MAX = 7000, 4000
READ_TOOLS = ("list_campaigns", "campaign_status", "report", "why_failed", "connection_status", "howto", "accounts_overview")
MUTATING = ("pause_campaign", "resume_campaign", "extend_campaign", "launch_campaign")
LIST_STATES = {"active", "paused", "ended", "waiting", "all"}

HOWTO = {
    "link": "ربط تيك توك: لوحة التحكم ← «ربط تيك توك» ← فوّض بنفس حساب الوكالة ← اختر كل حساباتك. إذا انتهى الربط اضغط «🔄 جدّد الربط» (بدون فسخ).",
    "meta": "ربط فيسبوك: لوحة التحكم ← «ربط فيسبوك» ← اختر الصفحة والحساب الإعلاني وأعطِ صلاحية «إدارة الحملات (تحكم كامل)».",
    "spark": "كود Spark: من تيك توك ← الفيديو ← «⋯» ← الإعلانات ← «Ad settings» ← فعّل «Ads authorization» وانسخ الكود. الكود يلصق بالمحادثة عند الرفع.",
    "launch": "الرفع: اكتب مثلاً «ارفع حملة على حساب X محادثات واتساب 07701234567 ميزانية 25 دولار يومين» وألصق كود Spark، وأعرض لك بطاقة تأكيد قبل الصرف.",
    "pause": "الإيقاف: اكتب «طفّي حملة اسمها» أو افتح «حملاتي» واضغط ⏸.",
    "whatsapp": "تقارير واتساب: الموقع ← «تقارير واتساب» ← أدخل رقمك وفعّل الرمز.",
}


def howto_text(topic):
    t = campaign_nlu.norm(topic or "")
    for k, rx in (("link", r"ربط|اربط|تيك|tiktok|وكال"), ("meta", r"فيس|ميتا|meta|facebook|انستا"), ("spark", r"spark|سبارك|كود"), ("launch", r"رفع|ارفع|حمل|launch"), ("pause", r"ايقاف|طفي|وقف"), ("whatsapp", r"واتس|whats|تقرير")):
        if re.search(rx, t): return HOWTO[k]
    return None


def build_context(base, now_line, camp_lines, fail_lines, conn_line, form_line, limit=CTX_MAX):
    """سياق الوكيل ≤7000 حرف. الأولوية: الأساس + وقت + اتصال + حالة الرفع الجارية + الحملات + الإخفاقات (الحملات تُقصّ أولاً)."""
    head = [x for x in (base, now_line, conn_line, form_line) if x]
    tail = ["آخر رفعات فشلت: " + " | ".join(fail_lines)] if fail_lines else []
    h = "\n".join(head); t = "\n".join(tail)
    room = limit - len(h) - len(t) - 80
    L, used = [], 0
    for ln in camp_lines:
        if used + len(ln) + 1 > room: break
        L.append(ln); used += len(ln) + 1
    body = ("حملاتك (من الموقع، الاسم بين « » انسخه بالضبط): \n" + "\n".join(L)) if L else "حملاتك: لا توجد حملات مرفوعة من الموقع بآخر 14 يوم (أو تعذّرت القراءة)."
    if len(L) < len(camp_lines): body += "\n… و%d حملة أخرى" % (len(camp_lines) - len(L))
    return "\n".join(x for x in (h, body, t) if x)[:limit]


def plan_from(resp):
    """رد Broker ← (plan|None, error_class). plan = {'say': str, 'calls': [..]}؛ نتحقق مرة ثانية بجهتنا (القائمة البيضاء)."""
    if not isinstance(resp, dict): return None, "bad_response"
    if resp.get("ok") is not True:
        e = resp.get("error") if isinstance(resp.get("error"), dict) else {}
        return None, str(e.get("class") or "error")[:40]
    d = resp.get("data") if isinstance(resp.get("data"), dict) else {}
    say = d.get("say") if isinstance(d.get("say"), str) else ""
    calls = []
    for c in d.get("calls") if isinstance(d.get("calls"), list) else []:
        if isinstance(c, dict) and c.get("tool") in READ_TOOLS + MUTATING + ("ask_user",) and isinstance(c.get("args"), dict): calls.append({"tool": c["tool"], "args": c["args"]})
    if not say.strip() and not calls: return None, "bad_response"
    return {"say": say.strip(), "calls": calls[:3]}, ""


def narrow(cs, texts):
    """v125: أسماء حملات متطابقة بحسابات إعلانية مختلفة. نصفّي باسم الحساب المذكور بالرسالة/المحادثة («بحساب بنين وداليا»)؛ بدون ذكر حساب أو بدون فرق ← القائمة نفسها (ما نخمّن)."""
    mt = []
    for t in texts or (): mt += campaign_nlu.toks(t)
    if len(cs) < 2 or not mt: return cs
    best, hit = 0, []
    for c in cs:
        at = campaign_nlu.toks(c.get("acct") or "")
        if at and campaign_nlu._cover(at, mt) >= 0.8:
            if len(at) > best: best, hit = len(at), [c]
            elif len(at) == best: hit.append(c)
    return hit if hit and len(hit) < len(cs) else cs


def resolve(name, camps, fallback_text="", strict=False, texts=(), prefer=None, pick=None):
    """اسم الحملة من الوكيل ← ('one', camp) | ('many', [camp..]) | ('none', None). المقارنة على قائمة الحملات الحقيقية فقط.
    v125: عند التطابق المتعدد: narrow (اسم الحساب بالنص) ثم prefer (الحملة النشطة الوحيدة)؛ وإلا يبقى «many» ويُسأل العميل.
    v137: «الأحدث/آخر وحدة/الأقدم» أو رقم من القائمة (pick) يحسم بعد السؤال."""
    names = [{"name": c["name"], "c": c} for c in camps]
    ms = campaign_nlu.match(name or "", names, strict=strict) if campaign_nlu.toks(name or "") else []
    if not ms and fallback_text: ms = campaign_nlu.match(fallback_text, names, strict=strict)
    if not ms: return "none", None
    cs = [m["c"] for m in ms]
    if len(cs) > 1: cs = narrow(cs, list(texts) or [fallback_text])
    if len(cs) > 1 and prefer and len({campaign_nlu.norm(c["name"]) for c in cs}) == 1:      # تفضيل النشطة فقط لو الاسم نفسه حرفياً (إعادة رفع/حسابات)؛ أسماء مختلفة تُسأل
        pf = [c for c in cs if prefer(c)]
        if len(pf) == 1: cs = pf
    if len(cs) > 1:
        ch = campaign_nlu.choose(cs, " ".join(list(texts) or [fallback_text]) if pick is None else "", pick)      # «الأحدث/الأقدم» أو رقم القائمة
        if ch: cs = [ch]
    if len(cs) > 1: return "many", cs
    return "one", cs[0]


# رسائل «أسألك قبل ما أنفّذ»: الرد القصير اللي بعدها (حساب/رقم/آخر وحدة/المدة) يكمّل الأمر الأصلي بدل ما يُعامل كرسالة جديدة (v137)
ASK_MARKS = ("عندي أكثر من حملة تشبه هذا الاسم", "كم تريد أمدّد")


def is_ask(t):
    t = str(t or "").lstrip()
    return any(t.startswith(m) for m in ASK_MARKS)


_MGMT = re.compile("(?:%s|%s|%s)" % (campaign_nlu._EXTEND, campaign_nlu._PAUSE, campaign_nlu._RESUME))


def free_ask(a, u):
    """سؤال حر من الموظف (ينتهي بـ؟) على أمر إدارة حملة (تمديد/إيقاف/تشغيل) ← الرد القصير بعده يكمّل الأمر."""
    a = str(a or "").rstrip()
    return ("؟" in a[-90:] or "?" in a[-90:]) and bool(_MGMT.search(str(u or "")) or _MGMT.search(campaign_nlu.norm(u or "")))


def ask_context(a):
    """أسماء الحملات بين «» + «الأحدث» من نص السؤال: تدخل بالأمر المُعاد بناؤه (مثل «مددها» ← «مددها نور 17 الأحدث يومين»)."""
    names = re.findall("«([^»]{1,80})»", str(a or ""))
    return " ".join(names) + (" الأحدث" if "الأحدث" in str(a or "") else "")


def clarify(hist, text, max_depth=3):
    """hist: [{r:'u'|'a', t}] من الأقدم للأحدث (ما قبل الرسالة الحالية). لو آخر رد للموظف كان سؤال توضيح والرسالة الحالية رد قصير ← يرجع
    {'text': الأمر الأصلي + الردود, 'pick': رقم القائمة|None}؛ وإلا None. الرد برقم/ترتيب يختار من القائمة المعروضة (نبني القائمة من الأمر الأصلي بدون الرد)."""
    t = str(text or "").strip()
    if not t or not isinstance(hist, list) or len(hist) < 2: return None
    n = campaign_nlu.norm(t)
    if len(campaign_nlu.toks(t)) > 8 or re.search(campaign_nlu._LAUNCH, n) or campaign_nlu.parse(t): return None      # أمر جديد قائم بذاته
    chain, i, depth = [], len(hist) - 1, 0
    while i >= 1 and depth < max_depth and isinstance(hist[i], dict) and hist[i].get("r") == "a" and isinstance(hist[i - 1], dict) and hist[i - 1].get("r") == "u":
        a_t, u_t = str(hist[i].get("t") or ""), str(hist[i - 1].get("t") or "")
        if is_ask(a_t): chain.insert(0, u_t)
        elif free_ask(a_t, u_t): chain.insert(0, u_t + " " + ask_context(a_t))      # سؤال بصياغة حرة من الذكاء الاصطناعي («شكد تريد أمدد لك «نور 17»؟»)
        else: break
        i -= 2; depth += 1
    if not depth: return None
    pk = campaign_nlu.ordinal(t)
    if pk is not None: return {"text": " ".join(chain), "pick": pk}
    return {"text": " ".join(chain + [t]), "pick": None}


def results_text(blocks):
    """حقائق الأدوات (من الكود) للنداء الثاني: ≤4000 حرف."""
    return "\n\n".join(b for b in blocks if b)[:RES_MAX]


def ask_many(cs, what="أي وحدة؟"):
    import time as _t
    def lab(i, c):
        a = c.get("act") or {}; w = campaign_nlu.fmt_when(a.get("created")) if a.get("created") else ""
        return "%d) «%s»%s%s" % (i + 1, c["name"], (" — حساب %s" % c["acct"]) if c.get("acct") else "", (" — رُفعت %s" % w) if w else "")
    diff = len({c.get("acct") for c in cs}) > 1
    return "عندي أكثر من حملة تشبه هذا الاسم:\n%s\n%s %s" % ("\n".join(lab(i, c) for i, c in enumerate(cs[:6])), what, "اكتب «بحساب <اسم الحساب>» (أو «الأحدث»)." if diff else "اكتب «الأحدث» لو تقصد آخر وحدة.")


def pick(calls):
    """أول أداة تغيير (واحدة بالرد كحد أقصى)، وكل أدوات القراءة. ask_user وحدها تنهي الدور."""
    reads = [c for c in calls if c["tool"] in READ_TOOLS]
    mut = next((c for c in calls if c["tool"] in MUTATING), None)
    ask = next((c for c in calls if c["tool"] == "ask_user"), None)
    return reads, mut, ask
