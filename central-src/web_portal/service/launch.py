# -*- coding: utf-8 -*-
"""رفع حملة تيك توك من الموقع: تحقق صارم + بطاقة مراجعة. وحدة نقية (بدون شبكة/قاعدة) تستعملها الخدمة والعامل معاً.
القواعد المالية (نفس بوتات تليجرام): الميزانية «إجمالية» (budget_mode=total)، FX=1555 دينار/دولار، سقف الموقع 300$ لكل رفع،
المبلغ يُكتب مع عملته صراحةً (بلا تخمين) ويُحوَّل لعملة حساب الإعلان، والوجهات: واتساب/زيارات/عملاء محتملين/مبيعات.
الاستهداف (العراق + العربية...) يُفرض داخل Broker (spark.validate) ولا نعيد تنفيذه هنا."""
import re
import unicodedata
try: from . import prevalidate as _pre
except ImportError:      # تشغيل من خارج الحزمة
    import prevalidate as _pre

FX = 1555
CAP_USD = 300        # سقف الموقع لكل رفع (Broker سقفه 1000$؛ تليجرام يطلب تأكيداً فوق 300$)
TRIAL_CAP_USD = 50   # سقف الرفعة الواحدة لحسابات التجربة المجانية (والسقف اليومي 100$ بقاعدة البيانات)
MIN_USD = 1
MAX_CODES = 5            # حد Broker (spark.validate): 1..5 أكواد
OBJECTIVES = {"whatsapp": "محادثات واتساب", "traffic": "زيارات للموقع", "leads": "عملاء محتملين", "sales": "مبيعات", "views": "مشاهدات فيديو", "web": "تحويلات موقع ويب"}
ADV_RE = re.compile(r"^[0-9]{5,25}$")
CTRL = re.compile(r"[\x00-\x1f\x7f‎‏‪-‮]+")
CODE_RE = re.compile(r"[A-Za-z0-9+/=_\-#.]{12,300}")   # نفس CODE_RE الحي بـbroker/app/spark.py (كود Spark طويل ويحتوي + / =)
NUM_RE = re.compile(r"[0-9]{1,9}(\.[0-9]{1,2})?")
URL_RE = re.compile(r"^https://[^\s<>\"'`]{4,900}$")
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# المفاتيح المسموح بها فقط بطلب Broker (العامل يرفض غيرها)
WEB_EVENTS = ("SHOPPING", "ON_WEB_ORDER", "ON_WEB_DETAIL", "LANDING_PAGE_VIEW", "ENGAGED_SESSION", "ON_WEB_SUBSCRIBE", "ADD_PAYMENT_INFO", "PAGE_VISIT")      # أحداث تحويل الويب اللي يقبلها Broker (v86، من أحداث بكسل حقيقي)
WEB_UTM = "utm_source=tiktok&utm_id=__CAMPAIGN_ID__&utm_campaign=__CAMPAIGN_NAME__&utm_medium=paid"      # ماكروهات تيك توك (نفس رابط الحملة المرجعية)
PAGE_HOST_RE = re.compile(r"(^|\.)(tiktok\.com|facebook\.com|fb\.watch|fb\.com|instagram\.com|youtube\.com|youtu\.be|snapchat\.com|t\.me|twitter\.com|x\.com)$", re.I)   # v108b: روابط صفحات/منشورات مو ملفات فيديو
WA_HOST_RE = re.compile(r"^(wa\..+|api\.whatsapp\.com|whatsapp\.com|www\.whatsapp\.com|wa\.me)$", re.I)
ALLOWED_PARAMS = {"objective", "budget", "budget_mode", "days", "spark_codes", "campaign_name", "activate_now", "whatsapp_number", "landing_url",
                  "countries", "age_min", "age_max", "gender", "interest_ids", "interest_names", "use_interests", "page_name", "smart", "pixel_id", "optimization_event", "allow_plain_video", "video_url", "guard"}
COUNTRY_AR = {"IQ": "العراق", "SA": "السعودية", "KW": "الكويت", "AE": "الإمارات", "QA": "قطر", "BH": "البحرين", "OM": "عُمان", "JO": "الأردن", "EG": "مصر", "SY": "سوريا", "LB": "لبنان", "YE": "اليمن", "TR": "تركيا", "IR": "إيران", "PS": "فلسطين", "LY": "ليبيا", "TN": "تونس", "DZ": "الجزائر", "MA": "المغرب", "SD": "السودان", "MR": "موريتانيا", "SO": "الصومال", "DJ": "جيبوتي", "KM": "جزر القمر"}
GENDERS = {"all": "الكل", "male": "ذكور", "female": "إناث"}


def cap_of(opts):
    """سقف الرفعة بالدولار: التجربة 50$، المشتركون 300$."""
    return TRIAL_CAP_USD if (opts or {}).get("trial") else CAP_USD


CONT_DG_DAYS, CONT_OWNER_DAYS, CONT_OWNER_RESERVE, CONT_DG_RESERVE = 30, 90, 7, 1      # v153.6 «مستمر»: ميزانية يومية بدون نهاية فعلية (نافذة طويلة تنتهي أو توقفها يدوياً). المالك سقف الرفعة يُقاس على 7 أيام.
# v164: المعلن يحجز يوم واحد فقط من رصيده (مو 30)؛ الحماية الفعلية = حارس الصرف الحقيقي (كل 5 دقايق) يوقف حملاته لما صرفه الكلي يوصل سقفه، ويمنعه من الرفع لين المالك يزيد رصيده.


def cont_days(opts):
    o = opts or {}      # opts من الخادم فقط (مو من النموذج): cont_days يحافظ على نافذة الحملة الأصلية عند إعادة البناء
    return o["cont_days"] if o.get("cont_days") in (CONT_DG_DAYS, CONT_OWNER_DAYS) else (CONT_DG_DAYS if o.get("dg") else CONT_OWNER_DAYS)


def cont_reserve(days):
    return CONT_DG_RESERVE if days == CONT_DG_DAYS else CONT_OWNER_RESERVE


def over_cap_msg(usd, opts):
    cap = cap_of(opts)
    if (opts or {}).get("trial"): return "الميزانية (%.2f$ تقريباً) فوق حد التجربة المجانية %d$ للرفعة الواحدة. اشترك لترفع حتى %d$." % (usd, cap, CAP_USD)
    return "الميزانية (%.2f$ تقريباً) فوق حد الموقع %d$ للرفعة الواحدة. للمبالغ الأكبر استعمل بوت تليجرام." % (usd, cap)


def clean_text(v, n):
    return CTRL.sub(" ", str(v or "")).strip()[:n]


def split_codes(raw):
    """يقسّم حسب الأسطر/المسافات/الفواصل (مو حسب نوع الحرف: الكود الحقيقي فيه + / = ولازم ما ينكسر). ما يعدّل الكود أبداً (علامة # الأولى تبقى)."""
    out = []
    for tok in re.split(r"[\s,;،]+", str(raw or "")):
        tok = tok.strip()                     # بدون أي تعديل: كود Spark يبدأ بـ# وCODE_RE الحي يسمح بيه، فنرسله مثل ما انلصق
        if tok and tok.lstrip("#") not in [x.lstrip("#") for x in out]: out.append(tok)      # نفس الكود بـ# وبدونها = كود واحد
    return out


def parse_codes(raw):
    """الأكواد الصالحة فقط (للتوافق)"""
    return [c for c in split_codes(raw) if CODE_RE.fullmatch(c)]


def mask(c):
    return c if len(c) <= 10 else c[:4] + "…" + c[-4:]


def wa_local(raw):
    """07XXXXXXXXX من أي شكل عراقي (+964 7XX / 9647XX / 07XX)، أو None"""
    s = re.sub(r"[^0-9]", "", unicodedata.normalize("NFKC", str(raw or "")).translate(AR_DIGITS))      # v163: يشيل أي رمز (فواصل/رموز غير مرئية من اللصق) ويقبل +964 07… و 00964…
    m = re.fullmatch(r"(?:00964|964|0)?0?(7[3-9][0-9]{8})", s)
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


def _audience(opts, aid):
    """يرجع (interest_ids, interest_names, اسم، عدد) من الجماهير المحفوظة للعميل (مو من الطلب)، أو None، أو ("bad",...)"""
    for a in (opts or {}).get("audiences") or []:
        if str(a.get("id")) == str(aid):
            ids, names = [], []
            for x in a.get("interests") or []:
                if isinstance(x, (list, tuple)): i, n = x[0], (x[1] if len(x) > 1 else "")
                elif isinstance(x, dict): i, n = x.get("id"), x.get("name")
                else: continue
                if i is not None and re.fullmatch(r"[0-9]{1,20}", str(i)) and str(i) not in ids: ids.append(str(i)); names.append(clean_text(n, 60))
            if 1 <= len(ids) <= 50: return ids, [n for n in names if n][:8], clean_text(a.get("name"), 40), len(ids)
            return "bad", None, None, None
    return None


def want_guard(form):
    """p362: الحارس الذكي اختياري؛ يتفعّل فقط لو العميل علّم الخانة (أو كتب «فعّل الحارس» للموظف الذكي)."""
    return str((form or {}).get("guard") or "").strip().lower() in ("1", "on", "yes", "true")


def guard_row(on):
    return ("الحارس الذكي", "مفعّل: تنبيه عند 0.30$ ثم 0.40$ وإيقاف تلقائي عند 0.50$" if on else "مطفأ (اختياري): ما في إيقاف تلقائي، راقب الصرف بنفسك")


def build_plan(form, acct, opts=None):
    """form: dict حقول النموذج. acct: {'id','name','currency'} حساب تيك توك للمستخدم. يرجع (plan, error) حيث plan = {params, usd, card}."""
    if not acct or not ADV_RE.fullmatch(str(acct.get("id") or "")): return None, "حساب غير صالح."
    acur = str(acct.get("currency") or "").upper()
    if acur not in ("USD", "IQD"): return None, "عملة هذا الحساب (%s) غير مدعومة للرفع من الموقع." % (acur or "؟")
    obj = str(form.get("objective") or "")
    if obj not in OBJECTIVES: return None, "اختار هدف الحملة."
    codes = split_codes(form.get("codes")); vurl = str(form.get("video_url") or "").strip(); vsrc = str(form.get("vsrc") or "")
    if vsrc == "link": codes = []                 # v108: العميل يختار مصدر الفيديو: كود Spark أو رابط فيديو (واحد منهم)؛ المصدر المختار هو المعتمد
    elif vsrc == "code": vurl = ""
    elif codes and vurl: return None, "اختار واحد بس: كود Spark أو رابط فيديو (مو الاثنين)."
    if vurl:
        if not URL_RE.fullmatch(vurl): return None, "رابط الفيديو لازم يبدأ بـ https:// ويكون رابط مباشر لملف الفيديو."
        vhost = vurl.split("://", 1)[1].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].split("@")[-1].split(":", 1)[0]
        if WA_HOST_RE.match(vhost): return None, "هذا رابط واتساب مو رابط فيديو."
        if PAGE_HOST_RE.search(vhost): return None, "هذا رابط صفحة/منشور (تيك توك، فيسبوك، يوتيوب…) مو ملف فيديو، وتيك توك يرفضه. استعمل رابط مباشر لملف الفيديو (ينتهي غالباً بـ .mp4) أو كود Spark للمنشور."
    elif not codes: return None, "ألصق كود Spark، أو اختار «رابط فيديو» وحط رابط الفيديو."
    if len(codes) > MAX_CODES: return None, "الحد %d أكواد بالرفعة الواحدة (عندك %d)." % (MAX_CODES, len(codes))
    for i, c in enumerate(codes, 1):
        if not CODE_RE.fullmatch(c): return None, "الكود رقم %d (%s) غير صالح: لازم 12 إلى 300 حرف من الحروف والأرقام و + / = _ - . بدون مسافات. الصق كل كود بسطر لحاله." % (i, mask(c))
    v, err = money(form.get("budget"), form.get("currency"))
    if err: return None, err
    ucur = str(form.get("currency")).upper()
    usd = usd_of(v, ucur)
    if usd < MIN_USD: return None, "الميزانية أقل من الحد الأدنى (%d دولار تقريباً)." % MIN_USD
    cont = str(form.get("cont") or "").strip().lower() in ("1", "on", "yes", "true")      # v153.6: مستمر = ميزانية يومية
    if cont:
        days = cont_days(opts); usd_day = usd; usd = round(usd_day * cont_reserve(days), 2)      # usd = أقصى تعرّض محجوز (يومية × أيام الحجز)
        if usd > cap_of(opts): return None, "ميزانية «مستمر» اليومية %.2f$ تحجز %.2f$ (%d يوم) وهذا أكثر من السقف %d$ للرفعة. صغّر الميزانية اليومية." % (usd_day, usd, cont_reserve(days), cap_of(opts))
    else:
        if usd > cap_of(opts): return None, over_cap_msg(usd, opts)
        try: days = int(str(form.get("days") or "").strip().translate(AR_DIGITS))
        except Exception: return None, "عدد الأيام لازم رقم (1 إلى 30)."
        if not 1 <= days <= 30: return None, "عدد الأيام لازم بين 1 و 30."
    name = clean_text(form.get("name"), 120) or "حملة موقع"
    # ميزانية بعملة الحساب (Broker يتوقع عملة الحساب): نفس تحويل تليجرام
    if ucur == acur: budget = round(v) if acur == "IQD" else round(v, 2)
    elif acur == "IQD": budget = round((usd_day if cont else usd) * FX)      # المبلغ بالدولار ← حساب دينار
    else: budget = round(v / FX, 2)                   # المبلغ بالدينار ← حساب دولار
    params = {"objective": obj, "budget": budget, "budget_mode": "daily" if cont else "total", "days": days, "campaign_name": name, "activate_now": True,
              "allow_plain_video": form.get("allow_plain_video") is True}      # v107: التحويل لفيديو عادي (عند رفض تيك توك للإضافات التفاعلية) فقط بموافقة صريحة من العميل؛ الافتراضي False صراحةً
    if vurl: params["video_url"] = vurl
    else: params["spark_codes"] = codes
    extra = ""
    if obj == "whatsapp":
        wa = wa_local(form.get("whatsapp"))
        if not wa: return None, "اكتب رقم واتساب عراقي صحيح (مثل 0770XXXXXXX) لازم يكون مربوط بحساب الإعلان."
        params["whatsapp_number"] = wa; extra = "الرقم: " + wa
    elif obj == "traffic":
        u = str(form.get("url") or "").strip()
        if not URL_RE.fullmatch(u): return None, "اكتب رابط الوجهة كاملاً يبدأ بـ https://"
        params["landing_url"] = u; extra = "الرابط: " + u
    elif obj in ("sales", "leads"):
        pg = clean_text(form.get("page_name"), 80)       # صفحة الهبوط (Instant Page) من صفحات الحساب؛ الـBroker يختارها بالاسم ويرفض لو غير موجودة/متعددة بدون اسم
        if pg: params["page_name"] = pg; extra = "صفحة الهبوط: " + pg
    elif obj == "web":      # v86: تحويلات موقع ويب (بكسل + حدث + رابط). البكسل/الحدث يتحقق منهم الخادم من قراءة المستخدم نفسه (opts["pixel"]) مو من نص النموذج
        u = str(form.get("url") or "").strip()
        if not URL_RE.fullmatch(u): return None, "اكتب رابط موقعك كاملاً يبدأ بـ https://"
        if WA_HOST_RE.match(u.split("://", 1)[1].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].split("@")[-1].split(":", 1)[0]): return None, "رابط واتساب ما يصلح لتحويلات الموقع: اختار «محادثات واتساب» لو تريد رسائل."
        px = str(form.get("pixel_id") or "").strip(); ev = str(form.get("event") or "").strip(); pxo = (opts or {}).get("pixel")
        if not re.fullmatch(r"[0-9]{5,25}", px) or not isinstance(pxo, dict) or str(pxo.get("id")) != px: return None, "اختار بكسل من القائمة (إذا ما ظهر بكسل اضغط «حدّث البكسلات»؛ وإذا ما عندك بكسل أنشئ واحد من تيك توك Events Manager وركّبه بموقعك)."
        if ev in [str(e) for e in (pxo.get("unmade") or [])]: return None, "حدث «%s» مو منشأ فعلياً بهذا البكسل (تيك توك يعتبره بلا بيانات). اختار حدث له بيانات حقيقية (مثل SHOPPING) أو أنشئه من تيك توك Events Manager وبعدها اضغط «حدّث البكسلات»." % ev   # p356
        if ev not in WEB_EVENTS or ev not in [str(e) for e in (pxo.get("events") or [])]: return None, "اختار حدث تحويل من أحداث هذا البكسل (مثل SHOPPING)؛ إذا القائمة فاضية فالبكسل ما استلم أحداث بعد."
        if "utm_source=" not in u: u += ("&" if "?" in u else "?") + WEB_UTM
        params.update(landing_url=u, pixel_id=px, optimization_event=ev); extra = "البكسل: %s · الحدث: %s" % (clean_text(pxo.get("name") or px, 40), ev)
    elif obj == "views":
        extra = "تحسين على مشاهدات الفيديو (بدون رابط)"
    elif form.get("whatsapp") or form.get("url"):
        pass   # حقول زائدة لهدف ما يستعملها: نتجاهلها (ما تروح للـBroker)
    # ---- الاستهداف (نفس معاملات بوتات تليجرام؛ Broker يفرض قفل الدول والباقي)
    allowed = [c for c in ((opts or {}).get("countries") or ["IQ"]) if re.fullmatch(r"[A-Z]{2}", str(c))] or ["IQ"]
    cs = form.get("countries") or []
    cs = [cs] if isinstance(cs, str) else list(cs)
    cs = list(dict.fromkeys(str(c).upper() for c in cs if str(c).strip()))
    bad = [c for c in cs if c not in allowed]
    if bad: return None, "الدولة (%s) غير مسموحة لحسابك. المسموح: %s." % ("، ".join(bad)[:30], "، ".join(COUNTRY_AR.get(c, c) for c in allowed))
    if cs: params["countries"] = cs
    ages = {}
    for k in ("age_min", "age_max"):
        raw = str(form.get(k) or "").strip().translate(AR_DIGITS)
        if raw:
            if not re.fullmatch(r"[0-9]{2}", raw) or not 18 <= int(raw) <= 65: return None, "العمر لازم بين 18 و 65."
            ages[k] = int(raw)
    if len(ages) == 1: ages.setdefault("age_min", 18); ages.setdefault("age_max", 65)   # p353: الـBroker يطلب الحدين معاً (age_min/age_max: both ints 18..65)
    if len(ages) == 2 and ages["age_min"] > ages["age_max"]: return None, "العمر «من» لازم يكون أصغر أو يساوي «إلى»."
    params.update(ages)
    gender = str(form.get("gender") or "all")
    if gender not in GENDERS: return None, "اختيار الجنس غير صالح."
    if gender != "all": params["gender"] = gender
    aud = None
    pick = form.get("interest_pick") or []
    pick = [pick] if isinstance(pick, str) else list(pick)
    pick = list(dict.fromkeys(str(x).strip() for x in pick if str(x).strip()))
    picked = {str(x.get("id")): clean_text(x.get("name"), 60) for x in ((opts or {}).get("picked") or []) if isinstance(x, dict)}
    if pick:      # الاستهداف التفصيلي: اهتمامات اخترتها من نتائج بحث تيك توك الخاصة بك فقط (الأسماء من الكاش، مو من النموذج)
        if len(pick) > 50: return None, "الحد الأقصى 50 اهتمام بالحملة (اخترت %d)." % len(pick)
        if any(not re.fullmatch(r"[0-9]{1,20}", i) or i not in picked for i in pick): return None, "بعض الاهتمامات المختارة انتهت صلاحيتها (أكثر من 24 ساعة) أو غير صالحة. ابحث عنها من جديد."
        names = [picked[i] for i in pick if picked[i]]
        params["interest_ids"], params["interest_names"], params["use_interests"] = pick, names[:8], True
        aud = (None, None, "%d اهتمام" % len(pick), len(pick))
    elif str(form.get("audience") or "").strip():
        aud = _audience(opts, str(form.get("audience")).strip())
        if aud is None: return None, "الجمهور المحفوظ ما انلقى (يمكن انحذف). اختار من القائمة من جديد."
        if aud[0] == "bad": return None, "هذا الجمهور المحفوظ غير صالح للرفع (لازم من 1 إلى 50 اهتمام)."
        params["interest_ids"], params["interest_names"], params["use_interests"] = aud[0], aud[1], True
    mode = str(form.get("mode") or "manual")
    if mode not in ("manual", "smart"): return None, "نوع الحملة غير صالح."
    smart = mode == "smart" and obj == "whatsapp"      # سمارت فقط لمحادثات واتساب (Broker ما يدعمه لغيرها)؛ غير هيك نتجاهله ونرفعها يدوية
    if smart:
        if cont: return None, "«مستمر» ما يدعم سمارت. اختار حملة يدوية."
        if usd < 2: return None, "سمارت يحتاج ميزانية 2$ أو أكثر."
        params["smart"] = True
    card = [
        ("الحساب", "%s (%s)" % (clean_text(acct.get("name"), 60) or acct["id"], acur)),
        ("الهدف", OBJECTIVES[obj]),
        (("الميزانية اليومية 🔁", "%s %s ≈ %.2f$ كل يوم (مستمر)" % (("{:,}".format(int(round(v))) if ucur == "IQD" else "%.2f" % v), "دينار" if ucur == "IQD" else "دولار", usd_day)) if cont else ("الميزانية الإجمالية", "%s %s ≈ %.2f$ (إجمالي، مو يومي)" % (("{:,}".format(int(round(v))) if ucur == "IQD" else "%.2f" % v), "دينار" if ucur == "IQD" else "دولار", usd))),
        ("بعملة الحساب", "%s %s%s" % (("{:,}".format(int(budget)) if acur == "IQD" else "%.2f" % budget), acur, " يومياً" if cont else "")),
        (("المدة", ("مستمرة: تصرف يومياً (%.2f$ باليوم) لين توقفها بنفسك أو لين يوصل صرفك الكلي لرصيدك فتتوقف حملاتك تلقائياً (نافذة %d يوم). ينحسب من رصيد الرفع يوم واحد، والباقي حسب الصرف الفعلي." % (usd, days)) if (opts or {}).get("dg") else ("مستمرة: تصرف يومياً لين توقفها بنفسك (أو لين تنتهي نافذة %d يوم). أقصى تعرّض محجوز %.2f$ (%d يوم)." % (days, usd, cont_reserve(days)))) if cont else ("المدة", "%d يوم" % days)),
        (("رابط الفيديو", clean_text(vurl, 120)) if vurl else ("أكواد Spark", "%d: %s" % (len(codes), "، ".join(mask(c) for c in codes)))),
        ("الاسم", name),
    ]
    if extra: card.append(("التفاصيل", extra))
    if obj == "web": card.append(("شرط التحويل", "يشتغل لما يكون البكسل مركّب بموقعك ويرسل الحدث المختار (نتائج الحملة تبدأ بعد أول تحويلات)."))      # بدون تحذيرات مخيفة للعميل (قرار المالك)
    card.append(("نوع الحملة", ("سمارت (هجين): نصف الميزانية حملة يدوية بالاستهداف المختار، والنصف الثاني حملة سمارت+ منفصلة (تيك توك يوسّع الجمهور؛ ما يحترم العمر ولا الجنس ولا الاهتمامات، والعراق فقط)") if smart else "يدوية (استهدافك المختار بالضبط)"))
    card.append(("الدول", "، ".join(COUNTRY_AR.get(c, c) for c in (params.get("countries") or ["IQ"])) + ("" if params.get("countries") else " (الافتراضي)")))
    card.append(("العمر", (("من %s" % ages["age_min"] if "age_min" in ages else "") + (" إلى %s" % ages["age_max"] if "age_max" in ages else "")).strip() if ages else "كل الأعمار"))
    card.append(("الجنس", GENDERS[gender]))
    if pick: card.append(("الاستهداف التفصيلي", "%d اهتمام من تيك توك: %s%s" % (len(pick), "، ".join(clean_text(n, 40) for n in names[:5]), " …" if len(pick) > 5 else "")))
    else: card.append(("الجمهور", ("%s (%d اهتمام)" % (aud[2], aud[3])) if aud else "بدون اهتمامات (استهداف عام)"))
    card.append(("الفحص المسبق", _pre.summary_line(_pre.static_checks(params))))
    if params["allow_plain_video"]: card.append(("الفيديو", "بموافقتك: يُرفع كفيديو عادي (بدون لايكات وتعليقات وإضافات المنشور الأصلي) بدل منشور Spark"))
    if want_guard(form): params["guard"] = True
    card.append(guard_row(bool(params.get("guard"))))
    card.append(("بعد التأكيد", "تنرفع الحملة وتنفعّل مباشرة وتبدأ تصرف. اللغة: العربية (يفرضها النظام)."))
    return {"params": params, "usd": usd, "currency": acur, "card": card}, None


def validate_params(params, usd, acct_currency):
    """فحص ثاني (العامل قبل الـBroker): مفاتيح مسموحة فقط، أنواع وحدود صحيحة، الميزانية متسقة مع السقف."""
    if not isinstance(params, dict): return "معاملات غير صالحة"
    extra = sorted(set(params) - ALLOWED_PARAMS)
    if extra: return "مفاتيح غير مسموحة: " + "، ".join(str(k)[:30] for k in extra[:5])
    if "guard" in params and params["guard"] is not True: return "guard"
    if params.get("objective") not in OBJECTIVES: return "هدف غير معروف"
    if params.get("budget_mode") not in ("total", "daily"): return "budget_mode لازم total أو daily"
    cont = params.get("budget_mode") == "daily"      # v153.6: daily مسموح فقط لـ«مستمر» (نافذة 30 للمعلن / 90 للمالك) بدون سمارت
    if params.get("activate_now") is not True: return "activate_now"
    try: usd = float(usd)
    except Exception: return "usd"
    if not MIN_USD <= usd <= CAP_USD: return "المبلغ خارج الحدود"
    b = params.get("budget")
    if not isinstance(b, (int, float)) or isinstance(b, bool) or b <= 0: return "budget"
    if cont:
        dd = params.get("days")
        if isinstance(dd, bool) or dd not in (CONT_DG_DAYS, CONT_OWNER_DAYS) or params.get("smart"): return "مستمر"
        usd = usd / cont_reserve(dd)      # الميزانية اليومية بالدولار = المحجوز ÷ أيام الحجز
    if acct_currency == "IQD" and not 0.8 * usd * FX <= b <= 1.2 * usd * FX: return "الميزانية لا تطابق المبلغ"
    if acct_currency == "USD" and not 0.8 * usd <= b <= 1.2 * usd: return "الميزانية لا تطابق المبلغ"
    if acct_currency not in ("USD", "IQD"): return "عملة"
    d = params.get("days")
    if not isinstance(d, int) or isinstance(d, bool) or not 1 <= d <= (CONT_OWNER_DAYS if cont else 30): return "days"
    c = params.get("spark_codes"); vu = params.get("video_url")
    if vu is not None:      # v108: رابط فيديو بدل كود Spark (حصرياً)
        if c is not None or not isinstance(vu, str) or not URL_RE.fullmatch(vu): return "video_url"
    elif not isinstance(c, list) or not 1 <= len(c) <= MAX_CODES or any(not isinstance(x, str) or not CODE_RE.fullmatch(x) for x in c): return "spark_codes"
    if not isinstance(params.get("campaign_name"), str) or not 1 <= len(params["campaign_name"]) <= 120 or CTRL.search(params["campaign_name"]): return "campaign_name"
    if params["objective"] == "whatsapp" and not re.fullmatch(r"07[3-9][0-9]{8}", str(params.get("whatsapp_number") or "")): return "whatsapp_number"
    if params["objective"] == "traffic" and not URL_RE.fullmatch(str(params.get("landing_url") or "")): return "landing_url"
    if params["objective"] == "web" and (not URL_RE.fullmatch(str(params.get("landing_url") or "")) or not re.fullmatch(r"[0-9]{5,25}", str(params.get("pixel_id") or "")) or params.get("optimization_event") not in WEB_EVENTS): return "web"
    if params["objective"] not in ("traffic", "web") and "landing_url" in params: return "landing_url"      # الرابط للزيارات وتحويلات الموقع فقط (Broker يرفضه لغيرها)
    if params["objective"] != "web" and ("pixel_id" in params or "optimization_event" in params): return "pixel"
    if "smart" in params and (params["smart"] is not True or params["objective"] != "whatsapp"): return "smart"
    if "allow_plain_video" in params and not isinstance(params["allow_plain_video"], bool): return "allow_plain_video"
    if "page_name" in params and (params["objective"] not in ("sales", "leads") or not isinstance(params["page_name"], str) or not 1 <= len(params["page_name"]) <= 80 or CTRL.search(params["page_name"])): return "page_name"
    cs = params.get("countries")
    if cs is not None and (not isinstance(cs, list) or not 1 <= len(cs) <= 12 or any(not isinstance(c, str) or not re.fullmatch(r"[A-Z]{2}", c) for c in cs)): return "countries"
    for k in ("age_min", "age_max"):
        if k in params and (not isinstance(params[k], int) or isinstance(params[k], bool) or not 18 <= params[k] <= 65): return k
    if "age_min" in params and "age_max" in params and params["age_min"] > params["age_max"]: return "age_range"
    if ("age_min" in params) != ("age_max" in params): return "age_range"   # p353: حد واحد يرفضه الـBroker
    if "gender" in params and params["gender"] not in ("male", "female"): return "gender"
    ids, names, ui = params.get("interest_ids"), params.get("interest_names"), params.get("use_interests")
    if ids is not None or names is not None or ui is not None:
        if ui is not True or not isinstance(ids, list) or not 1 <= len(ids) <= 50 or any(not isinstance(i, str) or not re.fullmatch(r"[0-9]{1,20}", i) for i in ids): return "interest_ids"
        if names is not None and (not isinstance(names, list) or len(names) > 8 or any(not isinstance(n, str) or len(n) > 60 or CTRL.search(n) for n in names)): return "interest_names"
    return None


# ---------------- فيسبوك/إنستغرام: نفس الشكل اللي ترسله بوتات تليجرام لـmeta.launch_whatsapp (رابط منشور فيديو/ريل من صفحة الحساب) ----------------
META_OBJECTIVES = {"whatsapp": "رسائل واتساب", "traffic": "زيارات للموقع", "awareness": "وعي (وصول)", "engagement": "تفاعل مع المنشور"}
ACT_RE = re.compile(r"^act_[0-9]{5,25}$")
POST_RE = re.compile(r"^https://(?:www\.|m\.|web\.|mbasic\.)?(?:facebook\.com|fb\.watch|fb\.com)/\S{3,800}$")
PLAIN_POST_RE = re.compile(r"facebook\.com/(?:share/p/|[^/?#]+/posts/|permalink|photo|story\.php)", re.I)
PHOTO_POST_RE = re.compile(r"facebook\.com/(?:photo(?:\.php)?(?:[/?#]|$)|[^/?#]+/photos/)", re.I)       # منشور صورة: الـBroker يرفضه (photo_post_not_supported) فنرفضه قبل الإجراء
PHOTO_POST_MSG = "هذا رابط صورة. الحملة تحتاج رابط فيديو أو ريل: افتح الريل/الفيديو من صفحتك ← مشاركة ← نسخ الرابط (/reel أو /videos أو /share/r أو fb.watch)، أو اختره من «اعرض فيديوهات الصفحة»."
PLAIN_POST_NOTE = "هذا رابط منشور عادي (مو فيديو/ريل). فيسبوك يرفض الحملة إذا المنشور بدون فيديو: انسخ رابط الريل/الفيديو نفسه (/reel أو /videos أو /share/r أو /share/v أو fb.watch)."


META_ALLOWED = {"objective_key", "post_url", "budget_usd", "days", "name", "budget_mode", "countries", "activate_now", "whatsapp", "link_url", "age_min", "age_max", "genders", "gender", "page_id", "provinces", "placements", "interests", "guard"}
IQ_PROVINCES = ("بغداد", "البصرة", "نينوى", "أربيل", "السليمانية", "دهوك", "كركوك", "الأنبار", "ديالى", "صلاح الدين", "بابل", "كربلاء", "النجف", "القادسية", "ذي قار", "ميسان", "المثنى", "واسط")
GENDER_META = {"male": ["1"], "female": ["2"]}
# v53: أماكن عرض فيسبوك/إنستغرام (قيم Broker: facebook_feed/reels/stories، instagram_feed/reels/stories). Messenger/Audience Network/الباقي خارج الاختيار.
META_PLACE = {"fb": ["facebook_feed", "facebook_reels", "facebook_stories"], "ig": ["instagram_feed", "instagram_reels", "instagram_stories"]}
META_PLACE["both"] = META_PLACE["fb"] + META_PLACE["ig"]
META_PLACE_AR = {"fb": "فيسبوك فقط (فيد، ريلز، ستوري)", "ig": "إنستغرام فقط (فيد، ريلز، ستوري)", "both": "فيسبوك + إنستغرام (فيد، ريلز، ستوري)"}
META_PLACE_TOKENS = frozenset(META_PLACE["both"])
META_MAX_INTERESTS = 150      # v135: كان 50؛ البروكر لازم يقبل 150 قبل نشر الموقع


def build_meta_plan(form, acct, opts=None):
    """form: objective(whatsapp|traffic|awareness|engagement) post budget currency days name whatsapp url [countries age_min age_max gender]. acct: {'id':'act_…','name','currency'}.
    يرجع (plan, error) حيث plan = {kind:'meta_launch', params, usd, currency, card}."""
    if not acct or not ACT_RE.fullmatch(str(acct.get("id") or "")): return None, "حساب فيسبوك غير صالح."
    acur = str(acct.get("currency") or "").upper()
    if acur not in ("USD", "IQD"): return None, "عملة هذا الحساب (%s) غير مدعومة للرفع من الموقع." % (acur or "؟")
    obj = str(form.get("objective") or "whatsapp")
    if obj not in META_OBJECTIVES: return None, "اختار هدف الحملة."
    post = str(form.get("post") or "").strip()
    if not POST_RE.fullmatch(post): return None, "ألصق رابط منشور الفيديو/الريل من فيسبوك (يبدأ بـ https://fb.watch أو https://www.facebook.com)."
    if PHOTO_POST_RE.search(post): return None, PHOTO_POST_MSG
    v, err = money(form.get("budget"), form.get("currency"))
    if err: return None, err
    ucur = str(form.get("currency")).upper(); usd = usd_of(v, ucur)
    if usd < MIN_USD: return None, "الميزانية أقل من الحد الأدنى (%d دولار تقريباً)." % MIN_USD
    if usd > cap_of(opts): return None, over_cap_msg(usd, opts)
    try: days = int(str(form.get("days") or "").strip().translate(AR_DIGITS))
    except Exception: return None, "عدد الأيام لازم رقم (1 إلى 30)."
    if not 1 <= days <= 30: return None, "عدد الأيام لازم بين 1 و 30."
    name = clean_text(form.get("name"), 120) or "حملة موقع"
    allowed_c = [c for c in ((opts or {}).get("countries") or ["IQ"]) if re.fullmatch(r"[A-Z]{2}", str(c))] or ["IQ"]      # الدول المسموحة للعميل (الافتراضي العراق فقط)
    rawc = form.get("countries") or []; rawc = [rawc] if isinstance(rawc, str) else list(rawc)
    cs = list(dict.fromkeys(str(c).upper() for c in rawc if str(c).strip())) or (["IQ"] if "IQ" in allowed_c else [allowed_c[0]])
    badc = [c for c in cs if c not in allowed_c]
    if badc: return None, "الدولة (%s) غير مسموحة لحسابك. المسموح: %s." % ("، ".join(badc)[:30], "، ".join(COUNTRY_AR.get(c, c) for c in allowed_c))
    if len(cs) > 12: return None, "الحد الأقصى 12 دولة بالحملة."
    params = {"post_url": post, "budget_usd": usd, "days": days, "name": name, "budget_mode": "total", "countries": cs, "activate_now": True}
    extra = ""; page_name = ""; provs = []
    pgs = (opts or {}).get("pages")
    if pgs is not None:                                                    # نموذج الموقع: الصفحة إلزامية ومن صفحات العميل المربوطة فقط (المنشور لازم يكون منها)
        known = {str(p.get("id")): str(p.get("name") or p.get("id")) for p in pgs if isinstance(p, dict) and re.fullmatch(r"[0-9]{5,25}", str(p.get("id") or ""))}
        if not known: return None, "ما في صفحة فيسبوك مربوطة بحسابك. اربط صفحة أول (صفحة «ربط فيسبوك بالمشاركة»: اكتب رقم الصفحة)."
        pid = str(form.get("page_id") or "").strip() or (next(iter(known)) if len(known) == 1 else "")
        if pid not in known: return None, "اختار الصفحة اللي منها المنشور."
        params["page_id"] = pid; page_name = clean_text(known[pid], 60)
        page_ig = any(str(p.get("id")) == pid and p.get("ig") is True for p in pgs if isinstance(p, dict))
    else: page_ig = False
    ig_unverified = False
    place = str(form.get("placement") or "").strip()
    if place:      # v53: فيسبوك فقط / إنستغرام فقط / الاثنين (إنستغرام يتطلب حساب إنستغرام مربوط بالصفحة المختارة)
        if place not in META_PLACE: return None, "اختيار أماكن العرض غير صالح."
        ig_unverified = place in ("ig", "both") and not page_ig      # v66: ما كشفنا إنستغرام: ما نرفض؛ تنبيه بالبطاقة وميتا تقرر (رفضها يظهر حرفياً)
        params["placements"] = list(META_PLACE[place])
    mpick = form.get("interest_pick") or []
    mpick = [mpick] if isinstance(mpick, str) else list(mpick)
    mpick = list(dict.fromkeys(str(x).strip() for x in mpick if str(x).strip()))
    mnames = {str(x.get("id")): clean_text(x.get("name"), 80) for x in ((opts or {}).get("meta_picked") or []) if isinstance(x, dict)}
    if mpick:      # الاستهداف التفصيلي: اهتمامات من نتائج بحث فيسبوك الخاصة بك فقط (آخر 24 ساعة)؛ الأسماء من الكاش مو من النموذج
        if len(mpick) > META_MAX_INTERESTS: return None, "الحد الأقصى %d اهتمام بالحملة (اخترت %d)." % (META_MAX_INTERESTS, len(mpick))
        if any(not re.fullmatch(r"[0-9]{4,25}", i) or i not in mnames for i in mpick): return None, "بعض الاهتمامات المختارة انتهت صلاحيتها (أكثر من 24 ساعة) أو غير صالحة. ابحث عنها من جديد."
        params["interests"] = mpick
    if obj == "whatsapp":
        wa = wa_local(form.get("whatsapp"))
        if not wa: return None, "اكتب رقم واتساب عراقي صحيح (مثل 0770XXXXXXX) لحملة الرسائل."
        params["whatsapp"] = wa; extra = "الرقم: " + wa
        if pgs is not None:
            raw = form.get("provinces") or []; raw = [raw] if isinstance(raw, str) else list(raw)
            provs = [x for x in dict.fromkeys(str(r).strip() for r in raw) if x]
            if any(x not in IQ_PROVINCES for x in provs): return None, "محافظة غير صالحة."
            if provs and cs != ["IQ"]: return None, "المحافظات تنطبق فقط لما تختار العراق وحده (بدون دول ثانية)."
            if provs: params["provinces"] = provs
    else:
        params["objective_key"] = obj
        if obj == "traffic":
            u = str(form.get("url") or "").strip()
            if not URL_RE.fullmatch(u): return None, "اكتب رابط الموقع كاملاً يبدأ بـ https://"
            params["link_url"] = u; extra = "الرابط: " + u
    ages = {}      # v135: الجنس والعمر لكل الأهداف (قبل كانت لغير الرسائل فقط)؛ البروكر يقبلها أصلاً بعملية الرسائل (gender|age_min|age_max)
    for k in ("age_min", "age_max"):
        raw = str(form.get(k) or "").strip().translate(AR_DIGITS)
        if raw:
            if not re.fullmatch(r"[0-9]{2}", raw) or not 18 <= int(raw) <= 65: return None, "العمر لازم بين 18 و 65."
            ages[k] = int(raw)
    if len(ages) == 2 and ages["age_min"] > ages["age_max"]: return None, "العمر «من» لازم يكون أصغر أو يساوي «إلى»."
    params.update(ages)
    if form.get("gender") in GENDER_META:      # رسائل: مفتاح البروكر الأصلي gender=male|female؛ بقية الأهداف: genders=["1"|"2"]
        if obj == "whatsapp": params["gender"] = form["gender"]
        else: params["genders"] = GENDER_META[form["gender"]]
    card = [("الحساب", "%s (%s)" % (clean_text(acct.get("name"), 60) or acct["id"], acur)), ("المنصة", "فيسبوك/إنستغرام"), ("الهدف", META_OBJECTIVES[obj])] + ([("الصفحة", page_name)] if page_name else []) + [
            ("الميزانية الإجمالية", "%s %s ≈ %.2f$ (إجمالي، مو يومي)" % (("{:,}".format(int(round(v))) if ucur == "IQD" else "%.2f" % v), "دينار" if ucur == "IQD" else "دولار", usd)),
            ("المدة", "%d يوم" % days), ("المنشور", post[:80]), ("الاسم", name)]
    if extra: card.append(("التفاصيل", extra))
    card.append(("الدول", "، ".join(COUNTRY_AR.get(c, c) for c in cs) + ((" — " + "، ".join(provs)) if provs else "")))
    if ages: card.append(("العمر", (("من %s" % ages["age_min"] if "age_min" in ages else "") + (" إلى %s" % ages["age_max"] if "age_max" in ages else "")).strip()))      # v135
    if params.get("gender") or params.get("genders"): card.append(("الجنس", GENDERS["male" if (params.get("gender") == "male" or params.get("genders") == ["1"]) else "female"]))
    if PLAIN_POST_RE.search(post): card.append(("⚠️ تنبيه", PLAIN_POST_NOTE))
    if place: card.append(("أماكن العرض", META_PLACE_AR[place]))
    if ig_unverified: card.append(("⚠️ إنستغرام غير مؤكد", "ما كشفنا حساب إنستغرام مربوط بهذي الصفحة. إذا ما كان مربوط، ميتا ترفض الحملة وتظهر لك السبب؛ ما ينصرف شي."))
    if mpick:
        shown = [mnames[i] for i in mpick if mnames.get(i) and mnames[i] != i][:6]
        card.append(("الاستهداف التفصيلي", "%d اهتمام%s" % (len(mpick), (": " + "، ".join(shown) + (" …" if len(mpick) > len(shown) else "")) if shown else "")))
    if want_guard(form): params["guard"] = True
    card.append(guard_row(bool(params.get("guard"))))
    card.append(("بعد التأكيد", "تنرفع الحملة وتنفعّل مباشرة وتبدأ تصرف." + (" حارس الصرف يراقبها كل 5 دقايق: تنبيه عند سعر رسالة 0.30$ ثم 0.40$، وإيقاف تلقائي عند 0.50$ أو صرف 0.50$ بدون نتائج، ويوصلك إشعار هنا." if params.get("guard") else " بدون حارس صرف (اختياري، ما فعّلته).") + " المنشور لازم من صفحة مربوطة بالحساب."))
    return {"kind": "meta_launch", "params": params, "usd": usd, "currency": acur, "card": card}, None


def validate_meta_params(params, usd, acct_currency):
    """فحص ثاني للعامل قبل الـBroker."""
    if not isinstance(params, dict): return "معاملات غير صالحة"
    extra = sorted(set(params) - META_ALLOWED)
    if extra: return "مفاتيح غير مسموحة: " + "، ".join(str(k)[:30] for k in extra[:5])
    if "guard" in params and params["guard"] is not True: return "guard"
    try: usd = float(usd)
    except Exception: return "usd"
    if not MIN_USD <= usd <= CAP_USD: return "المبلغ خارج الحدود"
    b = params.get("budget_usd")
    if not isinstance(b, (int, float)) or isinstance(b, bool) or abs(b - usd) > 0.02 * max(usd, 1): return "الميزانية لا تطابق المبلغ"
    if acct_currency not in ("USD", "IQD"): return "عملة"
    if params.get("budget_mode") != "total" or params.get("activate_now") is not True: return "budget_mode/activate_now"
    d = params.get("days")
    if not isinstance(d, int) or isinstance(d, bool) or not 1 <= d <= 30: return "days"
    if not POST_RE.fullmatch(str(params.get("post_url") or "")): return "post_url"
    if not isinstance(params.get("name"), str) or not 1 <= len(params["name"]) <= 120 or CTRL.search(params["name"]): return "name"
    cc = params.get("countries")
    if not isinstance(cc, list) or not 1 <= len(cc) <= 12 or len(set(cc)) != len(cc) or any(not isinstance(c, str) or not re.fullmatch(r"[A-Z]{2}", c) for c in cc): return "countries"
    if "provinces" in params and cc != ["IQ"]: return "provinces"
    if "page_id" in params and not re.fullmatch(r"[0-9]{5,25}", str(params["page_id"])): return "page_id"
    if "provinces" in params:
        pv = params["provinces"]
        if not isinstance(pv, list) or not 1 <= len(pv) <= 18 or any(not isinstance(x, str) or x not in IQ_PROVINCES for x in pv) or len(set(pv)) != len(pv): return "provinces"
        if params.get("objective_key") is not None: return "provinces"
    if "placements" in params:
        pl = params["placements"]
        if not isinstance(pl, list) or not 1 <= len(pl) <= 6 or len(set(pl)) != len(pl) or any(x not in META_PLACE_TOKENS for x in pl): return "placements"
    if "interests" in params:
        it = params["interests"]
        if not isinstance(it, list) or not 1 <= len(it) <= META_MAX_INTERESTS or len(set(it)) != len(it) or any(not isinstance(x, str) or not re.fullmatch(r"[0-9]{4,25}", x) for x in it): return "interests"
    key = params.get("objective_key")
    if key is None:
        if not re.fullmatch(r"07[3-9][0-9]{8}", str(params.get("whatsapp") or "")): return "whatsapp"
        if set(params) & {"link_url", "genders"}: return "مفاتيح غير متوافقة مع الرسائل"      # v135: gender/age_min/age_max مسموحة للرسائل
    else:
        if key not in ("traffic", "awareness", "engagement"): return "objective_key"
        if key == "traffic" and not URL_RE.fullmatch(str(params.get("link_url") or "")): return "link_url"
        if "whatsapp" in params: return "whatsapp"
    for k in ("age_min", "age_max"):
        if k in params and (not isinstance(params[k], int) or isinstance(params[k], bool) or not 18 <= params[k] <= 65): return k
    if "genders" in params and params["genders"] not in (["1"], ["2"]): return "genders"
    if "gender" in params and (key is not None or params["gender"] not in ("male", "female")): return "gender"
    if "age_min" in params and "age_max" in params and params["age_min"] > params["age_max"]: return "age_min"
    return None


# ---------------- سناب شات: مسودة حملة كاملة (حملة + مجموعة + إعلان) عبر snapchat.launch_draft ----------------
# الـBroker يفرض PAUSED على كل شي ولا في عملية تفعيل لسناب: الموقع يرفع «مسودة متوقفة» فقط ويقول هذا بصراحة (ما نجاح وهمي).
# الأهداف: زيارات (trf) ومشاهدات فيديو (vid). المبيعات تحتاج بكسل بأحداث شراء (سناب يرفض E3017)، والعملاء المحتملون يحتاجون نموذج عملاء: مو مدعومين هنا.
SNAP_OBJECTIVES = {"trf": "زيارات للرابط", "vid": "مشاهدات فيديو"}
SNAP_CTAS = {"MORE": "المزيد", "LEARN_MORE": "اعرف أكثر", "SHOP_NOW": "تسوق الآن", "ORDER_NOW": "اطلب الآن", "SIGN_UP": "سجّل", "BOOK_NOW": "احجز الآن", "WATCH": "شاهد", "VIEW": "اعرض", "VISIT": "زيارة"}
SNAP_LANGS = {"ar": "العربية", "en": "English", "ku": "کوردی", "": "كل اللغات"}
SNAP_GENDER = {"all": "a", "male": "m", "female": "f"}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SNAP_REGION_RE = re.compile(r"^[0-9]{1,12}$")
SNAP_INT_RE = re.compile(r"^SLC_[0-9]{1,6}$")
SNAP_ALLOWED = {"account_id", "name", "objective", "budget", "days", "regions", "min_age", "max_age", "gender", "lang", "interests", "landing_url", "headline", "brand_name", "cta", "media_id", "guard"}
SNAP_MAX_REGIONS, SNAP_MAX_INTERESTS = 25, 10


def _many(v):
    v = v or []
    return [v] if isinstance(v, str) else list(v)


def build_snap_plan(form, acct, opts=None):
    """form: objective(trf|vid) url budget currency days name headline brand cta media_id regions[] interests[] age_min age_max gender lang. acct: {'id': UUID, 'name','currency'}.
    opts (من قراءات الموقع الموثوقة، مو من النموذج): snap_regions [{id,name}], snap_interests [{id,name}], snap_media [{id,name}]. يرجع (plan, error) حيث plan = {kind:'snap_launch', params, usd, currency, card}."""
    opts = opts or {}
    if not acct or not UUID_RE.fullmatch(str(acct.get("id") or "")): return None, "حساب سناب غير صالح."
    acur = str(acct.get("currency") or "").upper()
    if acur not in ("USD", "IQD"): return None, "عملة هذا الحساب (%s) غير مدعومة للرفع من الموقع." % (acur or "؟")
    obj = str(form.get("objective") or "trf")
    if obj not in SNAP_OBJECTIVES: return None, "اختار هدف الحملة (زيارات أو مشاهدات فيديو)."
    v, err = money(form.get("budget"), form.get("currency"))
    if err: return None, err
    ucur = str(form.get("currency")).upper(); usd = usd_of(v, ucur)
    if usd < MIN_USD: return None, "الميزانية أقل من الحد الأدنى (%d دولار تقريباً)." % MIN_USD
    if usd > cap_of(opts): return None, over_cap_msg(usd, opts)
    try: days = int(str(form.get("days") or "").strip().translate(AR_DIGITS))
    except Exception: return None, "عدد الأيام لازم رقم (1 إلى 30)."
    if not 1 <= days <= 30: return None, "عدد الأيام لازم بين 1 و 30."
    if ucur == acur: budget = round(v) if acur == "IQD" else round(v, 2)
    elif acur == "IQD": budget = round(usd * FX)
    else: budget = round(v / FX, 2)
    name = clean_text(form.get("name"), 120) or "حملة موقع"
    # ---- الفيديو: لازم من مكتبة حسابك (قراءة سناب الأخيرة للمستخدم نفسه)
    media = {str(m.get("id")): clean_text(m.get("name"), 60) for m in (opts.get("snap_media") or []) if isinstance(m, dict) and UUID_RE.fullmatch(str(m.get("id") or ""))}
    mid = str(form.get("media_id") or "").strip()
    if not media: return None, "ما لقيت فيديوات جاهزة بمكتبة حسابك بسناب. ارفع الفيديو من Snap Ads Manager (Creative Library / Media) وارجع، وبعدين اضغط «تحديث القائمة»."
    if mid not in media: return None, "اختار الفيديو من القائمة (من مكتبة حسابك)."
    # ---- النص
    headline = clean_text(form.get("headline"), 60); brand = clean_text(form.get("brand_name"), 40) or clean_text(acct.get("name"), 25)
    if re.search(r"[<>]", headline + brand): return None, "العنوان واسم البراند بدون رموز < >."
    if len(headline) > 34: return None, "عنوان الإعلان حتى 34 حرف (عندك %d)." % len(headline)
    if len(brand) > 25: return None, "اسم البراند حتى 25 حرف (عندك %d). اكتب اسم أقصر." % len(brand)
    if not headline: headline = name[:34]
    if not brand: return None, "اكتب اسم البراند (حتى 25 حرف)."
    cta = str(form.get("cta") or "MORE")
    if cta not in SNAP_CTAS: return None, "اختيار زر الإجراء غير صالح."
    params = {"account_id": str(acct["id"]), "name": name, "objective": obj, "budget": budget, "days": days, "headline": headline, "brand_name": brand, "media_id": mid}
    extra = ""
    if obj == "trf":
        u = str(form.get("url") or "").strip()
        if not URL_RE.fullmatch(u): return None, "اكتب رابط الوجهة كاملاً يبدأ بـ https://"
        params["landing_url"] = u; params["cta"] = cta; extra = "الرابط: " + u
    # ---- الاستهداف (العراق فقط يفرضه Broker؛ المحافظات والاهتمامات لازم من قوائم سناب المقروءة)
    regs = {str(x.get("id")): clean_text(x.get("name"), 40) for x in (opts.get("snap_regions") or []) if isinstance(x, dict) and SNAP_REGION_RE.fullmatch(str(x.get("id") or ""))}
    pick = list(dict.fromkeys(str(x).strip() for x in _many(form.get("regions")) if str(x).strip()))
    if len(pick) > SNAP_MAX_REGIONS: return None, "حد المحافظات %d." % SNAP_MAX_REGIONS
    if any(r not in regs for r in pick): return None, "محافظة غير صالحة أو انتهت قائمتها. حدّث الصفحة واختار من جديد."
    if pick: params["regions"] = pick
    ints = {str(x.get("id")): clean_text(x.get("name"), 60) for x in (opts.get("snap_interests") or []) if isinstance(x, dict) and SNAP_INT_RE.fullmatch(str(x.get("id") or ""))}
    ipick = list(dict.fromkeys(str(x).strip() for x in _many(form.get("interests")) if str(x).strip()))
    if len(ipick) > SNAP_MAX_INTERESTS: return None, "الحد الأقصى %d اهتمامات بسناب (اخترت %d)." % (SNAP_MAX_INTERESTS, len(ipick))
    if any(i not in ints for i in ipick): return None, "بعض الاهتمامات المختارة غير صالحة أو انتهت قائمتها. حدّث الصفحة واختار من جديد."
    if ipick: params["interests"] = ipick
    ages = {}
    for k in ("age_min", "age_max"):
        raw = str(form.get(k) or "").strip().translate(AR_DIGITS)
        if raw:
            if not re.fullmatch(r"[0-9]{2}", raw) or not 18 <= int(raw) <= 50: return None, "العمر لازم بين 18 و 50 (سناب ما يدعم أعلى من 50 كحد)."
            ages[k] = int(raw)
    if len(ages) == 2 and ages["age_min"] > ages["age_max"]: return None, "العمر «من» لازم يكون أصغر أو يساوي «إلى»."
    if "age_min" in ages: params["min_age"] = ages["age_min"]
    if "age_max" in ages: params["max_age"] = ages["age_max"]
    gender = str(form.get("gender") or "all")
    if gender not in SNAP_GENDER: return None, "اختيار الجنس غير صالح."
    if gender != "all": params["gender"] = SNAP_GENDER[gender]
    lang = str(form.get("lang") if form.get("lang") is not None else "ar")
    if lang not in SNAP_LANGS: return None, "اختيار اللغة غير صالح."
    params["lang"] = lang
    card = [
        ("الحساب", "%s (%s)" % (clean_text(acct.get("name"), 60) or acct["id"], acur)), ("المنصة", "سناب شات"), ("الهدف", SNAP_OBJECTIVES[obj]),
        ("الميزانية الإجمالية", "%s %s ≈ %.2f$ (إجمالي، مو يومي)" % (("{:,}".format(int(round(v))) if ucur == "IQD" else "%.2f" % v), "دينار" if ucur == "IQD" else "دولار", usd)),
        ("بعملة الحساب", "%s %s" % (("{:,}".format(int(budget)) if acur == "IQD" else "%.2f" % budget), acur)),
        ("المدة", "%d يوم" % days), ("الاسم", name), ("الفيديو", media[mid] or mid[:8]), ("العنوان", headline + " | البراند: " + brand)]
    if extra: card.append(("التفاصيل", extra + " | الزر: " + SNAP_CTAS[cta]))
    card.append(("الدول", "العراق" + ((" — " + "، ".join(regs[r] for r in pick[:8]) + (" …" if len(pick) > 8 else "")) if pick else " (كل المحافظات)")))
    card.append(("العمر", (("من %s" % ages["age_min"] if "age_min" in ages else "") + (" إلى %s" % ages["age_max"] if "age_max" in ages else "")).strip() if ages else "كل الأعمار"))
    card.append(("الجنس", {"all": "الكل", "male": "ذكور", "female": "إناث"}[gender])); card.append(("اللغة", SNAP_LANGS[lang]))
    card.append(("الاهتمامات", ("%d: %s%s" % (len(ipick), "، ".join(ints[i] for i in ipick[:5]), " …" if len(ipick) > 5 else "")) if ipick else "بدون (استهداف عام)"))
    if want_guard(form): params["guard"] = True
    card.append(guard_row(bool(params.get("guard"))))
    card.append(("بعد التأكيد", "تنرفع الحملة والمجموعة والإعلان كلها «متوقفة» (سناب ما عنده تفعيل من الموقع). ما في أي صرف قبل ما تفعّلها بنفسك من Snap Ads Manager بعد ما تراجع الإعلان."))
    return {"kind": "snap_launch", "params": params, "usd": usd, "currency": acur, "card": card}, None


def validate_snap_params(params, usd, acct_currency):
    """فحص ثاني للعامل قبل الـBroker (الشكل فقط؛ القوائم مفحوصة وقت المراجعة من قراءات المستخدم)."""
    if not isinstance(params, dict): return "معاملات غير صالحة"
    extra = sorted(set(params) - SNAP_ALLOWED)
    if extra: return "مفاتيح غير مسموحة: " + "، ".join(str(k)[:30] for k in extra[:5])
    if "guard" in params and params["guard"] is not True: return "guard"
    if "activate_now" in params: return "activate_now"
    try: usd = float(usd)
    except Exception: return "usd"
    if not MIN_USD <= usd <= CAP_USD: return "المبلغ خارج الحدود"
    if acct_currency not in ("USD", "IQD"): return "عملة"
    b = params.get("budget")
    if not isinstance(b, (int, float)) or isinstance(b, bool) or b <= 0: return "budget"
    if acct_currency == "IQD" and not 0.8 * usd * FX <= b <= 1.2 * usd * FX: return "الميزانية لا تطابق المبلغ"
    if acct_currency == "USD" and not 0.8 * usd <= b <= 1.2 * usd: return "الميزانية لا تطابق المبلغ"
    if not UUID_RE.fullmatch(str(params.get("account_id") or "")): return "account_id"
    if params.get("objective") not in SNAP_OBJECTIVES: return "objective"
    d = params.get("days")
    if not isinstance(d, int) or isinstance(d, bool) or not 1 <= d <= 30: return "days"
    if not isinstance(params.get("name"), str) or not 1 <= len(params["name"]) <= 120 or CTRL.search(params["name"]): return "name"
    if not UUID_RE.fullmatch(str(params.get("media_id") or "")): return "media_id"
    hd, br = params.get("headline"), params.get("brand_name")
    if not isinstance(hd, str) or not 1 <= len(hd) <= 34 or CTRL.search(hd) or re.search(r"[<>]", hd): return "headline"
    if not isinstance(br, str) or not 1 <= len(br) <= 25 or CTRL.search(br) or re.search(r"[<>]", br): return "brand_name"
    if params["objective"] == "trf":
        if not URL_RE.fullmatch(str(params.get("landing_url") or "")): return "landing_url"
        if params.get("cta") not in SNAP_CTAS: return "cta"
    elif "landing_url" in params or "cta" in params: return "مفاتيح غير متوافقة مع المشاهدات"
    rg = params.get("regions")
    if rg is not None and (not isinstance(rg, list) or not 1 <= len(rg) <= SNAP_MAX_REGIONS or any(not isinstance(x, str) or not SNAP_REGION_RE.fullmatch(x) for x in rg) or len(set(rg)) != len(rg)): return "regions"
    it = params.get("interests")
    if it is not None and (not isinstance(it, list) or not 1 <= len(it) <= SNAP_MAX_INTERESTS or any(not isinstance(x, str) or not SNAP_INT_RE.fullmatch(x) for x in it) or len(set(it)) != len(it)): return "interests"
    for k in ("min_age", "max_age"):
        if k in params and (not isinstance(params[k], int) or isinstance(params[k], bool) or not 18 <= params[k] <= 50): return k
    if "min_age" in params and "max_age" in params and params["min_age"] > params["max_age"]: return "age_range"
    if "gender" in params and params["gender"] not in ("m", "f"): return "gender"
    if params.get("lang") not in SNAP_LANGS: return "lang"
    return None


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def fb_account_input(text):
    """رقم الحساب الإعلاني من أي صيغة يلصقها العميل: 1234…، act_1234…، أو رابط مدير الإعلانات (act=1234…). يرجّع أرقام فقط (5-25) أو ''."""
    t = str(text or "").translate(_AR_DIGITS)[:600]
    m = re.search(r"act[=_]\s*([0-9]{5,25})", t, re.I) or re.search(r"(?<![0-9])([0-9]{5,25})(?![0-9])", re.sub(r"[\s,._-]+", "", t) if re.fullmatch(r"[0-9\s,._-]+", t.strip()) else t)
    return m.group(1) if m else ""


def fb_page_inputs(text, limit=5):
    """أرقام صفحات من نص حر (فواصل/أسطر/روابط فيها id=…). فقط الأرقام الصالحة (5-25)، بدون تكرار، حتى limit."""
    t = str(text or "").translate(_AR_DIGITS)[:400]; out = []
    for x in re.findall(r"(?<![0-9])([0-9]{5,25})(?![0-9])", t):
        if x not in out: out.append(x)
    return out[:limit]



# ---------- v51: إعادة بناء النموذج من معاملات إجراء سابق (للموظف الذكي: «كرّر» و«بدّل الجمهور») ----------
# المعاملات المخزّنة سبق ومرّت بفحوص build_*_plan، فنعيد بناء الخطة بنفس البناة (نفس السقوف والبطاقة والتحقق) بدل تعديل المعاملات يدوياً.
_INV_GENDER_SNAP = {v: k for k, v in SNAP_GENDER.items()}
_INV_GENDER_META = {tuple(v): k for k, v in GENDER_META.items()}
_INV_PLACE = {frozenset(v): k for k, v in META_PLACE.items()}


def form_from_params(kind, params, acur):
    """(form, opts_extra) تُمرَّر لـ build_plan/build_meta_plan/build_snap_plan. acur = عملة حساب الإعلان (عملة الميزانية المخزّنة بتيك توك/سناب؛ فيسبوك دولار)."""
    p = params if isinstance(params, dict) else {}; s = lambda k: ("" if p.get(k) is None else str(p.get(k)))
    if kind == "meta_launch":
        form = {"objective": p.get("objective_key") or "whatsapp", "post": s("post_url"), "budget": s("budget_usd"), "currency": "USD", "days": s("days"), "name": s("name"), "whatsapp": s("whatsapp"), "url": s("link_url"),
                "age_min": s("age_min"), "age_max": s("age_max"), "gender": (p.get("gender") if p.get("gender") in GENDER_META else _INV_GENDER_META.get(tuple(p.get("genders") or []), "all")), "page_id": s("page_id"), "provinces": list(p.get("provinces") or []),
                "placement": _INV_PLACE.get(frozenset(p.get("placements") or []), ""), "interest_pick": [str(x) for x in (p.get("interests") or [])]}
        ig = any(str(x).startswith("instagram_") for x in (p.get("placements") or []))
        return form, {"pages": [{"id": s("page_id"), "name": s("page_id"), "ig": ig}] if p.get("page_id") else None, "meta_picked": [{"id": str(x), "name": str(x)} for x in (p.get("interests") or [])]}
    if kind == "snap_launch":
        form = {"objective": s("objective") or "trf", "url": s("landing_url"), "budget": s("budget"), "currency": acur, "days": s("days"), "name": s("name"), "headline": s("headline"), "brand_name": s("brand_name"),
                "cta": s("cta") or "MORE", "media_id": s("media_id"), "regions": list(p.get("regions") or []), "interests": list(p.get("interests") or []), "age_min": s("min_age"), "age_max": s("max_age"),
                "gender": _INV_GENDER_SNAP.get(p.get("gender"), "all"), "lang": s("lang")}
        return form, {"snap_media": [{"id": s("media_id"), "name": "v"}], "snap_regions": [{"id": r, "name": r} for r in (p.get("regions") or [])], "snap_interests": [{"id": i, "name": i} for i in (p.get("interests") or [])]}
    ids = [str(x) for x in (p.get("interest_ids") or [])]; names = [str(x) for x in (p.get("interest_names") or [])]
    form = {"objective": s("objective"), "codes": "\n".join(str(c) for c in (p.get("spark_codes") or [])), "video_url": s("video_url"), "vsrc": "link" if p.get("video_url") else "code", "budget": s("budget"), "currency": acur, "days": s("days"), "name": s("campaign_name"),
            "whatsapp": s("whatsapp_number"), "url": s("landing_url"), "page_name": s("page_name"), "countries": list(p.get("countries") or []), "age_min": s("age_min"), "age_max": s("age_max"),
            "gender": s("gender") or "all", "mode": "smart" if p.get("smart") else "manual", "interest_pick": ids, "allow_plain_video": p.get("allow_plain_video") is True}
    if p.get("budget_mode") == "daily": form["cont"] = "1"      # v153.6: «مستمر» يبقى مستمر عند إعادة البناء بنفس نافذته
    return form, {"picked": [{"id": i, "name": names[k] if k < len(names) else ""} for k, i in enumerate(ids)], "cont_days": p.get("days") if p.get("budget_mode") == "daily" else None}


def rebuild_plan(kind, params, acct, opts=None, delta=None):
    """يبني خطة جديدة من معاملات إجراء سابق + تعديل اختياري (age_min/age_max/gender/provinces…). يرجّع (plan, error) من نفس البناة."""
    acur = str((acct or {}).get("currency") or "").upper()
    form, extra = form_from_params(kind, params, acur)
    if isinstance(params, dict) and params.get("guard") is True: form["guard"] = "1"      # p362: إعادة البناء تحافظ على اختيار الحارس
    form.update(delta or {}); o = {**(opts or {})}
    for k, v in extra.items():
        if v is not None: o[k] = v
    if kind == "meta_launch": return build_meta_plan(form, acct, o)
    if kind == "snap_launch": return build_snap_plan(form, acct, o)
    return build_plan(form, acct, o)
