# -*- coding: utf-8 -*-
"""v62: «أرقام واتساب» (مدير الأرقام). صفحة واحدة: إضافة/بحث/فلترة/إعادة تسمية/تعطيل/حذف/إعادة فحص + شرح صادق للحالات.
الحقيقة: «محفوظ بالموقع» ≠ «مربوط بتيك توك». الحالة تعتمد على قراءة حية من تيك توك (message_event_set)، مو على ما نكتبه نحن.
كل نص مهروب؛ الأرقام ما تظهر لغير صاحبها (الصفحة تقرأ بـuid الجلسة فقط)."""
import re
from . import pages
from .pages import esc, page

CC = (("+964", "العراق"), ("+966", "السعودية"), ("+971", "الإمارات"), ("+965", "الكويت"), ("+974", "قطر"), ("+973", "البحرين"), ("+968", "عُمان"), ("+962", "الأردن"), ("+963", "سوريا"),
      ("+961", "لبنان"), ("+20", "مصر"), ("+212", "المغرب"), ("+213", "الجزائر"), ("+216", "تونس"), ("+218", "ليبيا"), ("+249", "السودان"), ("+967", "اليمن"), ("+970", "فلسطين"), ("+90", "تركيا"), ("+98", "إيران"))
CC_NAME = dict(CC)
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
STATUS = {"checking": ("قيد الفحص…", "m"), "saved": ("محفوظ بالموقع (غير مفحوص)", "m"), "linked": ("✅ مربوط بتيك توك — صالح للحملات", "o"),
          "not_linked": ("⚠️ محفوظ فقط — غير مربوط بتيك توك", "e"), "unsupported": ("⛔ غير مدعوم (يحتاج صلاحية/موافقة تيك توك)", "e"), "check_failed": ("تعذّر الفحص (حاول لاحقاً)", "e")}
MSG = {"added": ("", "انحفظ الرقم، وبدأنا نفحصه عند تيك توك. النتيجة تظهر خلال دقائق."), "edited": ("", "انحفظ التعديل."), "toggled": ("", "تغيّرت حالة الرقم."), "deleted": ("", "انحذف الرقم."),
       "recheck": ("", "طلبنا إعادة الفحص. النتيجة تظهر خلال دقائق."), "wait": ("اللي فحص قبل شوي. انتظر نص دقيقة وأعد المحاولة.", ""),
       "bad_phone": ("الرقم غير صالح. اكتب الرقم بصيغة صحيحة (مثال العراق: 07701234567).", ""), "bad_name": ("اكتب اسماً للرقم (حرف إلى 60 حرف).", ""),
       "bad_account": ("اختر حساباً إعلانياً مفعّلاً من حساباتك بتيك توك.", ""), "duplicate": ("هذا الرقم مضاف مسبقاً لنفس الحساب الإعلاني.", ""),
       "limit_reached": ("وصلت للحد الأقصى لعدد الأرقام لهذا الحساب الإعلاني. احذف رقماً أو تواصل مع الدعم.", ""), "accounts_limit": ("وصلت للحد الأقصى لعدد الحسابات الإعلانية المسموحة بباقتك لأرقام واتساب.", ""), "plan_locked": ("الميزة مو ضمن باقتك. افتح «الباقات» للترقية.", ""),
       "feature_off": ("الميزة غير مفعّلة بعد.", ""), "err": ("صار خطأ مؤقت. حاول بعد قليل.", ""), "nf": ("الرقم غير موجود.", "")}
PICK_ERR = {"plan_campaigns": "استخدام أرقام واتساب بالحملات مو ضمن باقتك. افتح «الباقات» للترقية.", "feature_off": "مدير الأرقام غير مفعّل.", "not_found": "الرقم المختار مو من أرقامك.", "account_mismatch": "الرقم المختار تابع لحساب إعلاني ثاني. اختر رقماً من هذا الحساب.",
            "disabled": "الرقم المختار معطّل. فعّله من «أرقام واتساب» أو اختر غيره.", "not_linked": "الرقم المختار لسا مو مربوط بتيك توك (حالته مو «مربوط»)، فما نقدر نرفع عليه حملة. افحصه من «أرقام واتساب».",
            "unsupported_country": "هذا الرقم خارج العراق، والرفع من الموقع حالياً يدعم أرقام العراق (07…) فقط.", "forbidden": "ما تقدر تستعمل هذا الرقم.", "error": "تعذّر التحقق من الرقم. حاول بعد قليل."}


def normalize(cc, raw):
    """يرجع (phone E.164, phone_local|None, country_name, خطأ). cc = رمز الدولة المختار ('+964'). ما نخمّن: غلط ← bad_phone."""
    cc = str(cc or "").strip()
    if cc not in CC_NAME: return None, None, "", "bad_phone"
    s = re.sub(r"[\s\-().]", "", str(raw or "").translate(AR_DIGITS))
    if not re.fullmatch(r"\+?[0-9]{6,16}", s): return None, None, "", "bad_phone"
    if s.startswith("+"): digits = s[1:]
    elif s.startswith("00"): digits = s[2:]
    elif s.startswith("0"): digits = cc[1:] + s[1:]
    elif s.startswith(cc[1:]): digits = s
    else: digits = cc[1:] + s
    if not digits.startswith(cc[1:]): return None, None, "", "bad_phone"          # مكتوب بدولة غير المختارة
    phone = "+" + digits
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone): return None, None, "", "bad_phone"
    local = None
    if cc == "+964":
        m = re.fullmatch(r"\+9647([3-9][0-9]{8})", phone)
        if not m: return None, None, "", "bad_phone"
        local = "07" + m.group(1)
    return phone, local, CC_NAME[cc], ""


def _note(m):
    e, o = MSG.get(m, ("", ""))
    return ("<p class=\"e\">%s</p>" % esc(e) if e else "") + ("<p class=\"o\">%s</p>" % esc(o) if o else "")


def _hidden(csrf, **kw): return "<input type=\"hidden\" name=\"csrf\" value=\"%s\">" % esc(csrf) + "".join("<input type=\"hidden\" name=\"%s\" value=\"%s\">" % (esc(k), esc(v)) for k, v in kw.items())


def filter_rows(rows, q="", st="", acct=""):
    q = str(q or "").strip().lower(); out = []
    for r in rows or []:
        if acct and str(r.get("ad_account")) != acct: continue
        if st == "off" and r.get("enabled"): continue
        if st and st != "off" and r.get("status") != st: continue
        if q and q not in " ".join(str(r.get(k) or "") for k in ("name", "phone", "note", "country")).lower(): continue
        out.append(r)
    return out


HOWTO = ("<details open><summary>كيف أربط هذا الرقم بتيك توك؟</summary><ol class=\"m\"><li>افتح <a href=\"https://ads.tiktok.com/\" target=\"_blank\" rel=\"noopener noreferrer\">TikTok Ads Manager</a> بنفس حسابك الإعلاني.</li>"
         "<li>Events Manager ← Data sources ← Messaging ← أضف مصدراً ← WhatsApp.</li><li>اختر رقم <b>WhatsApp Business API</b> (لازم رقم فريد غير مستعمل بتطبيق واتساب عادي) وأكمل التحقق من تيك توك أو من شريك المراسلة.</li>"
         "<li>ارجع هنا: نعيد الفحص تلقائياً كل 15 دقيقة (أول ساعتين)، أو اضغط «إعادة فحص».</li></ol><p class=\"cap\">الربط يتم عند تيك توك مو عندنا؛ نقرأ النتيجة فقط.</p></details>")


def wa_admin_block(ov):
    """لوحة المالك: عدّادات فقط (ما تظهر أرقام ولا رموز)."""
    if not isinstance(ov, dict): return ""
    bs = ov.get("by_status") or {}; mx = ov.get("max") or {}
    rl = "".join("<tr><td dir=\"ltr\">%s</td><td>%s</td><td>%s</td></tr>" % (esc(r.get("acct")), esc(r.get("failed")), esc(r.get("unsupported"))) for r in ov.get("review_list") or [])
    er = "".join("<li>%s <b>×%s</b></li>" % (esc(e.get("detail")), esc(e.get("n"))) for e in ov.get("errors") or [])
    review_html = (("<h3>حسابات تحتاج مراجعة</h3><table class=\"t\"><tr><th>الحساب</th><th>تعذّر الفحص</th><th>غير مدعوم</th></tr>%s</table>" % rl) if rl else "") + (("<h3>أخطاء تقنية شائعة</h3><ul>%s</ul>" % er) if er else "")
    per = "".join("<tr><td dir=\"ltr\">%s</td><td>%s</td><td>%s</td></tr>" % (esc(p.get("acct")), esc(p.get("n")), esc(p.get("linked"))) for p in (ov.get("per_account") or [])[:20])
    return ("<div class=\"c\"><h2>📱 أرقام واتساب (مدير الأرقام)</h2><p class=\"m\">الميزة: <b>%s</b> · الحد لكل حساب: Starter %s / Power %s / Titan %s / بدون باقة %s · إجمالي الأرقام: <b>%s</b></p>"
            "<p class=\"m\">مربوط: %s · غير مربوط: %s · غير مدعوم: %s · تعذّر الفحص: %s · قيد الفحص: %s · حسابات تحتاج مراجعة: <b>%s</b> · حملات واتساب منفّذة: <b>%s</b></p>"
            "<table class=\"t\"><tr><th>الحساب</th><th>الأرقام</th><th>مربوط</th></tr>%s</table>%s<p class=\"cap\">الحملات بواتساب حسب الباقة: Starter %s · Power %s · Titan %s · بدون باقة %s. أقصى حسابات إعلانية: %s / %s / %s / %s.<br>التفعيل/الحد: <code dir=\"ltr\">ops/web-portal.py wa-numbers --on|--off --max-p1 N --camp-p1 on|off --acc-p1 N …</code></p></div>"
            % ("مفعّلة" if ov.get("enabled") else "مطفية", esc(mx.get("p1")), esc(mx.get("p2")), esc(mx.get("p3")), esc(mx.get("none")), esc(ov.get("total")), esc(bs.get("linked", 0)), esc(bs.get("not_linked", 0)),
               esc(bs.get("unsupported", 0)), esc(bs.get("check_failed", 0)), esc(bs.get("checking", 0)), esc(ov.get("review")), esc(ov.get("campaigns_wa")), per, review_html, *[("نعم" if (ov.get("camp") or {}).get(k, True) else "لا") for k in ("p1", "p2", "p3", "none")], *[esc((ov.get("acc") or {}).get(k, "-")) for k in ("p1", "p2", "p3", "none")]))
