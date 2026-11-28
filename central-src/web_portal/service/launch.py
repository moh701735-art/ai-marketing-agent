# -*- coding: utf-8 -*-
"""رفع حملة تيك توك من الموقع: تحقق صارم + بطاقة مراجعة. وحدة نقية (بدون شبكة/قاعدة) تستعملها الخدمة والعامل معاً.
القواعد المالية (نفس بوتات تليجرام): الميزانية «إجمالية» (budget_mode=total)، FX=1555 دينار/دولار، سقف الموقع 300$ لكل رفع،
المبلغ يُكتب مع عملته صراحةً (بلا تخمين) ويُحوَّل لعملة حساب الإعلان، والوجهات: واتساب/زيارات/عملاء محتملين/مبيعات.
الاستهداف (العراق + العربية...) يُفرض داخل Broker (spark.validate) ولا نعيد تنفيذه هنا."""
import re

FX = 1555
CAP_USD = 300        # سقف الموقع لكل رفع (Broker سقفه 1000$؛ تليجرام يطلب تأكيداً فوق 300$)
MIN_USD = 1
MAX_CODES = 10
OBJECTIVES = {"whatsapp": "محادثات واتساب", "traffic": "زيارات للموقع", "leads": "عملاء محتملين", "sales": "مبيعات"}
ADV_RE = re.compile(r"^[0-9]{5,25}$")
CTRL = re.compile(r"[\x00-\x1f\x7f‎‏‪-‮]+")
CODE_RE = re.compile(r"[A-Za-z0-9_#\-]{6,64}")
NUM_RE = re.compile(r"[0-9]{1,9}(\.[0-9]{1,2})?")
URL_RE = re.compile(r"^https://[^\s<>\"'`]{4,900}$")
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# المفاتيح المسموح بها فقط بطلب Broker (العامل يرفض غيرها)
ALLOWED_PARAMS = {"objective", "budget", "budget_mode", "days", "spark_codes", "campaign_name", "activate_now", "whatsapp_number", "landing_url"}


def clean_text(v, n):
    return CTRL.sub(" ", str(v or "")).strip()[:n]


def parse_codes(raw):
    out = []
    for c in CODE_RE.findall(str(raw or "")):
        c = c.lstrip("#")
        if len(c) >= 6 and c not in out: out.append(c)
    return out


def wa_local(raw):
    """07XXXXXXXXX من أي شكل عراقي (+964 7XX / 9647XX / 07XX)، أو None"""
    s = re.sub(r"[\s\-+()]", "", str(raw or "").translate(AR_DIGITS))
    m = re.fullmatch(r"(?:964|0)?(7[3-9][0-9]{8})", s)
    return "0" + m.group(1) if m else None


def money(amount_raw, currency):
    """يرجع (القيمة كرقم، خطأ). المبلغ أرقام فقط بلا فواصل (فاصلة «5,000» غامضة: ألف أو خمسة؟)؛ العملة مطلوبة صراحةً."""
    cur = str(currency or "").upper()
    if cur not in ("USD", "IQD"): return None, "اختار عملة الميزانية (دولار أو دينار)."
    s = str(amount_raw or "").strip().translate(AR_DIGITS).replace("٫", ".")
    if re.search(r"[,٬،]", s): return None, "اكتب الرقم بدون فواصل (مثل 25000)."
    if not NUM_RE.fullmatch(s): return None, "الميزانية لازم تكون رقماً فقط (بدون رموز ولا حروف)."
    v = float(s)
    if v <= 0: return None, "الميزانية لازم تكون أكبر من صفر."
    return v, None


def usd_of(v, cur):
    return round(v / FX, 2) if cur == "IQD" else round(v, 2)


def build_plan(form, acct):
    """form: dict حقول النموذج. acct: {'id','name','currency'} حساب تيك توك للمستخدم. يرجع (plan, error) حيث plan = {params, usd, card}."""
    if not acct or not ADV_RE.fullmatch(str(acct.get("id") or "")): return None, "حساب غير صالح."
    acur = str(acct.get("currency") or "").upper()
    if acur not in ("USD", "IQD"): return None, "عملة هذا الحساب (%s) غير مدعومة للرفع من الموقع." % (acur or "؟")
    obj = str(form.get("objective") or "")
    if obj not in OBJECTIVES: return None, "اختار هدف الحملة."
    codes = parse_codes(form.get("codes"))
    if not codes: return None, "ألصق كود Spark واحد على الأقل (كود المنشور من تيك توك)."
    if len(codes) > MAX_CODES: return None, "الحد %d أكواد بالرفعة الواحدة." % MAX_CODES
    v, err = money(form.get("budget"), form.get("currency"))
    if err: return None, err
    ucur = str(form.get("currency")).upper()
    usd = usd_of(v, ucur)
    if usd < MIN_USD: return None, "الميزانية أقل من الحد الأدنى (%d دولار تقريباً)." % MIN_USD
    if usd > CAP_USD: return None, "الميزانية (%.2f$ تقريباً) فوق حد الموقع %d$ للرفعة الواحدة. للمبالغ الأكبر استعمل بوت تليجرام." % (usd, CAP_USD)
    try: days = int(str(form.get("days") or "").strip().translate(AR_DIGITS))
    except Exception: return None, "عدد الأيام لازم رقم (1 إلى 30)."
    if not 1 <= days <= 30: return None, "عدد الأيام لازم بين 1 و 30."
    name = clean_text(form.get("name"), 120) or "حملة موقع"
    # ميزانية بعملة الحساب (Broker يتوقع عملة الحساب): نفس تحويل تليجرام
    if ucur == acur: budget = round(v) if acur == "IQD" else round(v, 2)
    elif acur == "IQD": budget = round(usd * FX)      # المبلغ بالدولار ← حساب دينار
    else: budget = round(v / FX, 2)                   # المبلغ بالدينار ← حساب دولار
    params = {"objective": obj, "budget": budget, "budget_mode": "total", "days": days, "spark_codes": codes, "campaign_name": name, "activate_now": True}
    extra = ""
    if obj == "whatsapp":
        wa = wa_local(form.get("whatsapp"))
        if not wa: return None, "اكتب رقم واتساب عراقي صحيح (مثل 0770XXXXXXX) لازم يكون مربوط بحساب الإعلان."
        params["whatsapp_number"] = wa; extra = "الرقم: " + wa
    elif obj == "traffic":
        u = str(form.get("url") or "").strip()
        if not URL_RE.fullmatch(u): return None, "اكتب رابط الوجهة كاملاً يبدأ بـ https://"
        params["landing_url"] = u; extra = "الرابط: " + u
    elif form.get("whatsapp") or form.get("url"):
        pass   # حقول زائدة لهدف ما يستعملها: نتجاهلها (ما تروح للـBroker)
    card = [
        ("الحساب", "%s (%s)" % (clean_text(acct.get("name"), 60) or acct["id"], acur)),
        ("الهدف", OBJECTIVES[obj]),
        ("الميزانية الإجمالية", "%s %s ≈ %.2f$ (إجمالي، مو يومي)" % (("{:,}".format(int(round(v))) if ucur == "IQD" else "%.2f" % v), "دينار" if ucur == "IQD" else "دولار", usd)),
        ("بعملة الحساب", "%s %s" % (("{:,}".format(int(budget)) if acur == "IQD" else "%.2f" % budget), acur)),
        ("المدة", "%d يوم" % days),
        ("أكواد Spark", "%d كود" % len(codes)),
        ("الاسم", name),
    ]
    if extra: card.append(("التفاصيل", extra))
    card.append(("بعد التأكيد", "تنرفع الحملة وتنفعّل مباشرة وتبدأ تصرف. الاستهداف: العراق، العربية، بدون اهتمامات."))
    return {"params": params, "usd": usd, "currency": acur, "card": card}, None


def validate_params(params, usd, acct_currency):
    """فحص ثاني (العامل قبل الـBroker): مفاتيح مسموحة فقط، أنواع وحدود صحيحة، الميزانية متسقة مع السقف."""
    if not isinstance(params, dict) or set(params) - ALLOWED_PARAMS: return "مفاتيح غير مسموحة"
    if params.get("objective") not in OBJECTIVES: return "هدف غير معروف"
    if params.get("budget_mode") != "total": return "budget_mode لازم total"
    if params.get("activate_now") is not True: return "activate_now"
    try: usd = float(usd)
    except Exception: return "usd"
    if not MIN_USD <= usd <= CAP_USD: return "المبلغ خارج الحدود"
    b = params.get("budget")
    if not isinstance(b, (int, float)) or isinstance(b, bool) or b <= 0: return "budget"
    if acct_currency == "IQD" and not 0.8 * usd * FX <= b <= 1.2 * usd * FX: return "الميزانية لا تطابق المبلغ"
    if acct_currency == "USD" and not 0.8 * usd <= b <= 1.2 * usd: return "الميزانية لا تطابق المبلغ"
    if acct_currency not in ("USD", "IQD"): return "عملة"
    d = params.get("days")
    if not isinstance(d, int) or isinstance(d, bool) or not 1 <= d <= 30: return "days"
    c = params.get("spark_codes")
    if not isinstance(c, list) or not 1 <= len(c) <= MAX_CODES or any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{6,64}", x) for x in c): return "spark_codes"
    if not isinstance(params.get("campaign_name"), str) or not 1 <= len(params["campaign_name"]) <= 120 or CTRL.search(params["campaign_name"]): return "campaign_name"
    if params["objective"] == "whatsapp" and not re.fullmatch(r"07[3-9][0-9]{8}", str(params.get("whatsapp_number") or "")): return "whatsapp_number"
    if params["objective"] == "traffic" and not URL_RE.fullmatch(str(params.get("landing_url") or "")): return "landing_url"
    return None
