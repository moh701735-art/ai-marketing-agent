# -*- coding: utf-8 -*-
"""v118 «الموظف الذكي كوكيل»: وحدة نقية (بدون I/O) لبناء سياق الوكيل، فحص خطته، وحل أسماء الحملات.
القاعدة: الذكاء الاصطناعي (Broker llm.agent) يخطّط فقط (رد + نداءات أدوات من قائمة بيضاء)، والتنفيذ والأرقام والفلوس كلها من كود web_actions.
أي خطة غير صالحة تُرمى ويرجع الموقع للسلوك القديم (ask_assist)."""
import re
from . import campaign_nlu

CTX_MAX, RES_MAX = 7000, 4000
READ_TOOLS = ("list_campaigns", "campaign_status", "report", "why_failed", "connection_status", "howto")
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


def resolve(name, camps, fallback_text="", strict=False):
    """اسم الحملة من الوكيل ← ('one', camp) | ('many', [camp..]) | ('none', None). المقارنة على قائمة الحملات الحقيقية فقط."""
    names = [{"name": c["name"], "c": c} for c in camps]
    ms = campaign_nlu.match(name or "", names, strict=strict) if campaign_nlu.toks(name or "") else []
    if not ms and fallback_text: ms = campaign_nlu.match(fallback_text, names, strict=strict)
    if not ms: return "none", None
    if len(ms) > 1: return "many", [m["c"] for m in ms]
    return "one", ms[0]["c"]


def results_text(blocks):
    """حقائق الأدوات (من الكود) للنداء الثاني: ≤4000 حرف."""
    return "\n\n".join(b for b in blocks if b)[:RES_MAX]


def ask_many(cs, what="أي وحدة؟"):
    return "عندي أكثر من حملة تشبه هذا الاسم: %s. %s اكتب الاسم كامل." % ("، ".join("%d) «%s»" % (i + 1, c["name"]) for i, c in enumerate(cs[:6])), what)


def pick(calls):
    """أول أداة تغيير (واحدة بالرد كحد أقصى)، وكل أدوات القراءة. ask_user وحدها تنهي الدور."""
    reads = [c for c in calls if c["tool"] in READ_TOOLS]
    mut = next((c for c in calls if c["tool"] in MUTATING), None)
    ask = next((c for c in calls if c["tool"] == "ask_user"), None)
    return reads, mut, ask
