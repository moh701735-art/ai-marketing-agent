"""v138: الموظف الذكي يبادر — تنبيه رصيد منخفض، رسالة تفقّد للعميل الخامل، وفهم سؤال الرصيد / «لا تراسلني». دوال نقية بلا شبكة ولا DB (قابلة للاختبار).
القرارات بالكود: الأرقام من قراءة الحساب فقط (ما نخترع رصيد)، والنص قوالب ثابتة."""
import re
from . import campaign_nlu

LOW_USD, LOW_IQD = 5.0, 10000.0          # حد تنبيه رصيد تيك توك: 5 دولار أو 10,000 دينار
LOWBAL_GAP_H = 12                         # نفس التنبيه ما يتكرر قبل 12 ساعة (لحد ما يشحن)
BAL_CHECK_GAP_S = 3600                    # قراءة الرصيد لكل عميل مرة بالساعة كحد أقصى
IDLE_H, CHECKIN_GAP_H = 5, 24             # خمول 5 ساعات، ومرة باليوم
OPEN_HOUR, CLOSE_HOUR = 9, 22             # 9 صباحاً .. 10 مساءً بتوقيت بغداد
SUBS = ("checkin", "lowbal", "optout", "optin")


def is_low(balance, cur):
    """True لو الرصيد تحت الحد. عملة غير USD/IQD أو رصيد غير معروف ← False (ما ننبّه على تخمين)."""
    try: b = float(balance)
    except (TypeError, ValueError): return False
    c = str(cur or "").upper()
    return (c == "USD" and b < LOW_USD) or (c == "IQD" and b < LOW_IQD)


def money(v, cur):
    return ("{:,.0f} دينار" if str(cur).upper() == "IQD" else "{:,.2f} دولار").format(float(v))


def low_items(rows):
    """rows: [{label, balance, currency}] ← اللي تحت الحد فقط."""
    return [r for r in rows or [] if isinstance(r, dict) and is_low(r.get("balance"), r.get("currency"))]


def lowbal_text(items):
    lines = ["• %s: باقي %s فقط" % (r.get("label") or "حساب تيك توك", money(r["balance"], r["currency"])) for r in items[:4]]
    return ("⚠️ تنبيه رصيد تيك توك: رصيدك قرب يخلص (الحد %d دولار أو %s دينار).\n%s\nاشحن حتى ما تتوقف حملاتك. وتكدر تسألني بأي وقت: «شكد رصيدي؟»"
            % (LOW_USD, "{:,.0f}".format(LOW_IQD), "\n".join(lines)))


def checkin_due(now_ts, last_activity, last_checkin, hour, optout):
    """أرسل تفقّد؟ آخر نشاط للعميل (رسالة/دخول) قبل ≥5 ساعات، ما انرسل تفقّد قبل 24 ساعة، الساعة 9ص–10م بغداد، والعميل ما ألغى المبادرة."""
    if optout or not (OPEN_HOUR <= int(hour) < CLOSE_HOUR): return False
    return now_ts - float(last_activity or 0) >= IDLE_H * 3600 and now_ts - float(last_checkin or 0) >= CHECKIN_GAP_H * 3600


_CHECKINS = (
    "هلا والله 👋 شلونك؟ شخبارك وشلون صحتك؟\nعندك حملات نرفعها اليوم؟ لو ماكو حملات اليوم عادي، وإذا عندك دزّها لي (رابط المنشور أو كود Spark) وأرفعها لك على تيك توك أو فيسبوك أو انستغرام أو سناب شات.",
    "صباح/مساء الخير 🌷 اني الموظف الذكي، شفتك مو متواجد من فترة. شلونك واخبارك؟\nشنو اللي تحتاجه اليوم؟ نرفع حملة جديدة؟ لو عندك مشكلة بحساب أو حملة اكتبها لي وأحاول أحلها.",
    "السلام عليكم 🌟 شلونك؟ يومك سعيد.\nاليوم عندك حملات نرفعها؟ تيك توك، فيسبوك، انستغرام، سناب شات؟ لو ماكو شي بس تفقّدتك، وإذا واقع بأي مشكلة دزّلي وأنا أساعدك.",
    "هلا بيك 👋 ما شفتك اليوم فقلت أسأل عنك: شلونك؟ شلون الشغل؟\nتحب نرفع حملات اليوم؟ اكتب لي شنو تريد وأنا أجهّزها. ولو ماكو شي اليوم، أنا موجود إذا احتجت أي شي.",
)


def checkin_text(uid, day):
    """نص متنوّع: يتبدّل باليوم وبالعميل (ثابت بنفس اليوم)."""
    return _CHECKINS[(sum(ord(c) for c in str(uid)) + int(day)) % len(_CHECKINS)]


_BAL_Q = re.compile(r"(?:رصيد|الرصيد|باقي\s+(?:ب|بال)?(?:حساب|بزنس|البزنس)|شكد\s+باقي|كم\s+باقي)")
_BAL_NOT = re.compile(r"(?:شحن|اشحن|حوّ?ل|تحويل|اضاف|أضف|ضيف|زيد|ارفع|ارفعلي|ميزاني|اريد\s+ارفع)")
_OPTOUT = re.compile(r"(?:لا\s+(?:تراسل|تبادر|ترسل|تدز|تكلم)\w*|بطّ?ل\s+(?:تراسل|تبادر|ترسل)\w*|(?:اوقف|ايقاف|وقف|طفّ?ي)\s+(?:ال)?(?:رسا\w+|مبادر\w*)\s*(?:ال)?(?:تلقا\w+)?)")
_OPTIN = re.compile(r"(?:^|\s)(?:(?:فعّ?ل|شغّ?ل|رجّ?ع|رجعي)\s+(?:ال)?(?:مبادر\w*|رسائل\s+تلقائي\w*)|راسلني|بادر\s+(?:بالرسائل|وراسلني))")


def is_balance_q(text):
    n = campaign_nlu.norm(text or "")
    return bool(_BAL_Q.search(n)) and not _BAL_NOT.search(n) and len(campaign_nlu.toks(text or "")) <= 8


def is_optout(text): return bool(_OPTOUT.search(campaign_nlu.norm(text or "")))
def is_optin(text): return bool(_OPTIN.search(campaign_nlu.norm(text or ""))) and not is_optout(text)


OPTOUT_REPLY = "تمام، ما أراسلك أنا أول بعد. التنبيهات المهمة (مثل نفاد الرصيد) تبقى، وأرد على أي شي تكتبه لي. لو تحب أرجع أراسلك اكتب «فعّل المبادرة»."
OPTIN_REPLY = "تمام ✅ رجّعت المبادرة: أتفقّدك لو غبت أكثر من 5 ساعات (مرة باليوم، بين 9 صباحاً و10 مساءً)."
