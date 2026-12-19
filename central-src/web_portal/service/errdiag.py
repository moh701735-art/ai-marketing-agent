# -*- coding: utf-8 -*-
"""تشخيص فشل رفع الحملة بالعربي للعميل: نوع الخطأ + معناه + شنو يسوي. نقي (بدون I/O).
المصدر: نص الرد المخزّن بـweb.actions.message/result (من actions/web_actions.interpret). مطابقة بالكلمات المفتاحية بترتيب الأولوية؛ غير المصنّف = «غير مصنّف» (ما نخمّن سبب)."""
import json, re

try: from . import launch as _L
except Exception:                                                   # تشغيل الاختبارات من خارج الحزمة
    _L = None
COUNTRY_AR = getattr(_L, "COUNTRY_AR", {}) if _L else {}

# (تصنيف، أيقونة، عنوان، المعنى، الحل، رابط الإجراء: edit|plans|link|none، regex على النص الصغير)
RULES = [
    ("spark_gone", "🚫", "منشور Spark انحذف من تيك توك", "تيك توك يقول إن المنشور اللي عليه الكود انحذف لأنه خالف سياسات المجتمع، فما نقدر نقرأ الفيديو ولا نستعمله بالإعلان. إذا انخلقت حملة ومجموعة فهي ناقصة (متوقفة) وما انصرف شي.", "ولّد كود Spark من منشور ثاني سليم (مو محذوف ولا مخالف)، أو استعمل «رابط فيديو» مباشر لفيديو ثاني. وافتح «حملاتي» واحذف الحملة الناقصة.", "edit", r"post has been deleted|violated community guidelines"),
    ("video_link", "🔗", "رابط الفيديو مو ملف فيديو مباشر", "تيك توك استلم من الرابط صفحة (نص) بدل ملف فيديو، فرفض الرفع. هذا يصير لما يكون الرابط منشور أو رابط مشاركة (مثل vt.tiktok.com أو فيسبوك). ما انخلقت حملة ولا انصرف شي.", "استعمل رابط مباشر لملف الفيديو نفسه (ينفتح الفيديو لحاله بالمتصفح، وغالباً ينتهي بـ .mp4)، أو ارفع كود Spark للمنشور بدل الرابط.", "edit", r"text-based media|invalid media format"),
    ("spark", "🎬", "الفيديو عليه إضافات تفاعلية (Interactive add-ons)", "تيك توك رفض إنشاء الإعلان لأن فيديو كود Spark عليه إضافات تفاعلية، وهدف الحملة (رسائل/واتساب) ما يدعمها. الحملة والمجموعة انخلقوا متوقفين بس الإعلان ما انخلق، وما انصرف شي.", "استعمل فيديو بدون إضافات تفاعلية: افتح المنشور بتيك توك وشيل الإضافة التفاعلية منه (أو انشر نسخة نظيفة)، ثم ولّد كود Spark جديد وأعد الرفع. وافتح «حملاتي» وأطفئ/احذف الحملة الناقصة.", "edit", r"interactive add-?ons?|interactive_add_on"),
    ("spark_unusable", "🎬", "الفيديو/كود Spark غير صالح لهذا الحساب", "تيك توك ما لقى فيديو صالح للإعلان: الكود منتهي، أو المنشور خاص، أو الفيديو غير مفوَّض لهذا الحساب الإعلاني. ما انخلقت حملة ولا انصرف شي.", "ولّد كود Spark جديد من تيك توك (مدة 30 يوم أو أكثر) من منشور عام، وتأكد إنك تفوّض الحساب الإعلاني نفسه المختار بالنموذج، أو استعمل «رابط فيديو» مباشر.", "edit", r"no usable video|private, expired code"),
    ("tt_page", "📄", "صفحة الهبوط مطلوبة (تيك توك)", "هدف الحملة (مبيعات/عملاء محتملين) يحتاج صفحة هبوط (Instant Page) منشورة بحسابك الإعلاني عند تيك توك. هذا مو منشور فيسبوك. ما انخلقت حملة ولا انصرف شي.", "اختر صفحة الهبوط من القائمة بنموذج الحساب (زر «حدّث» لو القائمة فاضية)، أو أنشئ صفحة من TikTok Ads Manager ← Tools ← Instant Page وارجع، أو غيّر الهدف لرسائل/زيارات.", "edit", r"page_required"),
    ("pixel_event", "📈", "حدث البكسل غير موجود", "تيك توك يقول إن الحدث اللي اخترته مو منشأ لهذا البكسل بـEvents Manager. بعض البكسلات (وضع المطوّر) تعرض أحداثاً جاهزة بس تيك توك ما يقبلها للتحسين. الحملة والمجموعة ما اكتملوا ولا انصرف شي.", "اختر بكسل ثاني (مثل البكسل اللي نجح معك قبل) أو حدث ثاني، أو أنشئ الحدث من TikTok Events Manager ← بكسلك ← Events، بعدها اضغط «حدّث» بالنموذج وأعد الرفع. وافتح «حملاتي» واحذف الحملة الناقصة.", "edit", r"pixel event type does not exist|created the pixel event|pixel_event_not"),
    ("plan", "💎", "حد الباقة", "هذا الإجراء مو ضمن باقتك الحالية أو وصلت حدها.", "افتح صفحة «الباقات» وقارن، أو تواصل مع الدعم للترقية.", "plans", r"plan_platform|plan_instagram|plan_pages|plan_wa|trial_limit|وصلت الحد"),
    ("adperm", "🔐", "صلاحية الحساب الإعلاني ناقصة", "ميتا رفضت إنشاء الإعلان لأن حسابك الإعلاني مشارك معنا بصلاحية ما تكفي للإنشاء (قراءة فقط، أو الصلاحية ما اكتملت). الرابط والصفحة سليمين، والمشكلة بصلاحيات الحساب نفسه عند ميتا. ما انخلقت حملة ولا انصرف شي.", "افتح إعدادات الأعمال بميتا ← الحسابات ← الحسابات الإعلانية ← اختر حسابك ← الشركاء، وأعطِ شريكنا صلاحية «إدارة الحملات» (تحكم كامل) على الحساب، ونفس الشي للصفحة. بعدها أعد الرفع. إذا نفس الخطأ تكرر، ابعث رقم الرفعة للدعم.", "none", r"ad account owner has not grant|has not grant ads_management|ads_read permission|permissions error|permission_denied|ensure api token includes ads_management|دور \"?معلن"),
    ("photo", "🖼️", "الرابط منشور صورة", "الحملة من الموقع تحتاج منشور فيديو أو ريل، وفيسبوك ما يقبل ترويج منشور صورة بهذا الشكل. ما انخلقت حملة ولا انصرف شي.", "افتح الريل أو الفيديو من صفحتك، اضغط مشاركة ← نسخ الرابط (يبدأ بـ facebook.com/reel أو /videos أو /share/r أو fb.watch)، أو استعمل زر «اعرض فيديوهات الصفحة» واختر منه.", "edit", r"photo_post_not_supported|photo post"),
    ("not_ready", "🛡️", "حسابك قيد المراجعة الأمنية (مو انقطاع ربط)", "فحص الأمان الدوري للنظام أوقف الرفع مؤقتاً لحسابك لأن أحد الفحوص ما نجح أو انتهت صلاحيته (مثلاً صلاحية حساب فيسبوك ناقصة أو فحص ما اتجدد). ربط تيك توك نفسه غالباً سليم، وما انصرف ولا انخلق شي.", "لا تعيد الربط. كلّم الدعم برقم الرفعة حتى نشوف الفحص الفاشل ونصلحه، وغالباً يرجع حسابك جاهز خلال دقائق.", "none", r"tenant_not_ready"),
    ("not_enabled", "⚙️", "المنصة مو مفعّلة لحسابك", "تيك توك (أو المنصة المطلوبة) مو مفعّلة لحسابك بالنظام حالياً، فما نقدر ننشئ حملة عليها. ما انصرف ولا انخلق شي.", "كلّم الدعم برقم الرفعة حتى نفعّلها لحسابك بعد ما نتأكد من ربطك.", "none", r"platform_not_enabled"),
    ("auth", "🔌", "الحساب غير مربوط أو انتهى الربط", "المنصة رفضت الصلاحية: الربط منتهي أو الحساب مو مفعّل لهذا العمل.", "اربط حسابك من جديد من لوحة الحسابات، وبعدها جرّب الرفع.", "link", r"auth_expired|tenant_not_ready|platform_not_enabled|token.*expired|access token|oauth|invalid_token|session has expired|no permission|permission denied|not authorized"),
    ("country", "🌍", "الدولة غير متاحة", "", "", "edit", r"country_not_available|provinces_not_available|الاستهداف مسموح فقط للدول|الاستهداف مقفل|not.*available.*country"),
    ("whatsapp", "💬", "مشكلة بواتساب", "رقم الواتساب غير مربوط بحساب الإعلانات أو غير صالح للرسائل.", "تأكد إن الرقم عراقي صحيح (07xxxxxxxxx) ومربوط بالحساب الإعلاني بتيك توك، أو أضفه من إعدادات الرسائل ثم أعد المحاولة.", "edit", r"whatsapp_not_linked|message_event_set|messaging_app|phone_number|رقم واتساب|واتساب.*(غير|ما)"),
    ("page", "📄", "مشكلة بصفحة فيسبوك أو المنشور", "المنشور ما فيه فيديو/ريل، أو مو من صفحة مربوطة بحسابك، أو المنشور مو من الصفحة المختارة، أو رابطه غير مفهوم، أو الصفحة ما تعطي صلاحية قراءته.", "اختر الصفحة الصحيحة، وانسخ رابط المنشور كاملاً (facebook.com/reel/… أو /videos/… أو /share/r|v/…) من نفس الصفحة، وتأكد إنها مربوطة بالحساب. رابط /share/p/ أو /posts/ غالباً منشور بدون فيديو.", "edit", r"post_has_no_video|not_on_your_pages|post_not_from_selected_page|page_required|post_link_unrecognized|video.*subcode 33|subcode.{0,6}33|\(#10\)|pages_read_engagement|object does not exist|رابط المنشور"),
    ("spark", "🎬", "مشكلة بكود Spark أو الفيديو", "كود Spark غير صالح أو منتهي، أو الفيديو غير جاهز/غير مسموح للإعلان.", "ولّد كود Spark جديد من تيك توك (مدة 30 يوم أو أكثر) وتأكد إن المنشور عام ومسموح بالترويج.", "edit", r"spark|authorize_video|auth_code|video_id|read_video|item_id|الفيديو.*(غير|ما)"),
    ("account", "🏦", "مشكلة بالحساب الإعلاني أو الرصيد", "الحساب الإعلاني مقيّد أو غير مسدّد أو رصيده ما يكفي.", "افتح حسابك الإعلاني بمنصة الإعلانات وراجع الحالة والفوترة (Billing)، وبعدما يرجع نشط أعد المحاولة.", "none", r"account_punish|advertiser_account|1885316|unsettled|disabled.*account|insufficient|not_enough|balance|funding|billing|e3017|ineligible for pixel|pixel.*purchase|رصيد"),
    ("budget", "💰", "مشكلة بالميزانية أو العملة", "الميزانية خارج الحد المسموح أو لا تناسب المدة أو العملة.", "غيّر الميزانية (أكثر من الحد الأدنى وأقل من السقف) أو المدة. ميزانية يومية على يوم واحد ترفضها فيسبوك: اختر ميزانية إجمالية.", "edit", r"1487793|budget|cap_exceeded|exceeds|minimum|min_budget|usd_total|ميزاني|سقف|عملة"),
    ("targeting", "🎯", "مشكلة بالاستهداف", "الاهتمامات أو العمر أو اللغة غير مقبولة عند المنصة.", "أزل الاهتمامات اللي ما عادت متوفرة أو اختر استهداف أوسع، وتأكد إن العمر واللغة مدعومين.", "edit", r"interest|no longer available|age_|language|targeting|اهتمام|location_ids"),
    ("temp", "⏳", "خطأ مؤقت من المنصة", "المنصة مشغولة أو بصيانة. ما انصرف شي من حسابك.", "انتظر دقايق وأعد المحاولة. إذا تكرر أكثر من مرة، ابعث رقم الرفعة للدعم.", "edit", r"system maintenance|maintenance|rate_limit|rate limit|too many|timeout|timed out|temporar|service unavailable|http[ _:]*5\d\d|status[ _:]*5\d\d|retryable.{0,6}true|رد غير مفهوم"),
]

# p361: نطاق المنصة لكل فئة: فيسبوك/إنستغرام فقط (meta) أو تيك توك فقط (tiktok)؛ غير مذكور = مشترك. kind غير معروف (None) = كل القواعد (سلوك قديم).
SCOPE = {"photo": "meta", "page": "meta", "adperm": "meta",
         "spark_gone": "tiktok", "video_link": "tiktok", "spark": "tiktok", "spark_unusable": "tiktok", "tt_page": "tiktok", "pixel_event": "tiktok"}
KIND_PLAT = {"tiktok_launch": "tiktok", "meta_launch": "meta", "snap_launch": "snap"}
NOT_ENABLED = {"meta": ("⚙️", "فيسبوك/إنستغرام موقوف مؤقتاً عندك", "النظام أوقف فيسبوك على حسابك لأن صلاحية حسابك الإعلاني بميتا ناقصة (ما تكفي لإنشاء الحملات)، فما نقدر ننشئ حملة عليه. ما انصرف ولا انخلق شي. تيك توك ما يتأثر.",
                         "افتح إعدادات الأعمال بميتا ← الحسابات الإعلانية ← اختر حسابك ← الشركاء، وأعطِ شريكنا صلاحية «إدارة الحملات»، وبعدها كلّم الدعم برقم الرفعة حتى نرجّع فيسبوك لحسابك."),
               "tiktok": ("⚙️", "تيك توك موقوف مؤقتاً عندك", "تيك توك مو مفعّل لحسابك بالنظام حالياً (الربط يحتاج مراجعة)، فما نقدر ننشئ حملة عليه. ما انصرف ولا انخلق شي. فيسبوك وسناب ما يتأثران.", "كلّم الدعم برقم الرفعة حتى نفعّله لحسابك بعد ما نتأكد من ربطك."),
               "snap": ("⚙️", "سناب شات موقوف مؤقتاً عندك", "سناب شات مو مفعّل لحسابك بالنظام حالياً (الربط يحتاج مراجعة)، فما نقدر ننشئ حملة عليه. ما انصرف ولا انخلق شي. باقي المنصات ما تتأثر.", "كلّم الدعم برقم الرفعة حتى نفعّله لحسابك بعد ما نتأكد من ربطك.")}
NOT_READY_TT = ("🛡️", "حسابك قيد المراجعة الأمنية (مو انقطاع ربط)", "فحص الأمان الدوري للنظام أوقف الرفع مؤقتاً لحسابك لأن أحد الفحوص ما نجح أو انتهت صلاحيته. ربط تيك توك نفسه غالباً سليم، وما انصرف ولا انخلق شي.")
OTHER = ("other", "❓", "خطأ غير مصنّف", "المنصة رفضت الطلب وما قدرنا نحدد السبب بالضبط من ردّها.", "جرّب مرة ثانية، وإذا نفس الشي ابعث رقم الرفعة للدعم حتى نراجعها.", "none")


def _vals(o, d=0):
    """p354: قيم النتيجة فقط (مو أسماء مفاتيحها): مفتاح مثل location_ids/age_min بالنتيجة ما لازم يخلّي الخطأ «مشكلة استهداف»."""
    if d > 4: return []
    if isinstance(o, dict): return [x for v in o.values() for x in _vals(v, d + 1)]
    if isinstance(o, (list, tuple)): return [x for v in list(o)[:40] for x in _vals(v, d + 1)]
    return [] if o is None or isinstance(o, bool) else [str(o)]


def _hay(message, result):
    try: r = " ".join(_vals(result)) if result else ""
    except Exception: r = str(result)
    return ("%s %s" % (message or "", r)).lower()


def _country_text(result):
    miss = result.get("missing") if isinstance(result, dict) else None
    names = "، ".join(COUNTRY_AR.get(str(c), str(c)) for c in miss) if isinstance(miss, list) and miss else ""
    why = ("تيك توك ما يوفّر %s للاستهداف بهذا الحساب الإعلاني (الرد من المنصة نفسها، مو من الموقع)." % names) if names else "الدولة أو المحافظة اللي اخترتها غير متاحة للاستهداف بحسابك عند المنصة."
    fix = "اختر دولة ثانية من الدول المتاحة لحسابك، أو جرّب حساب إعلاني ثاني. ما انخلقت حملة ولا انصرف شي."
    if isinstance(result, dict) and isinstance(result.get("countries_available"), (int, str)) and str(result.get("countries_available")).isdigit():
        why += " المتاح لحسابك %s دولة." % result["countries_available"]
    return why, fix


def _page_text(result, why, fix):
    """v68: لو الـBroker رجّع رقم صفحة المنشور (post_ids.page) نوضّح السبب الدقيق: المنشور تابع لصفحة مو من صفحات حسابه."""
    ids = result.get("post_ids") if isinstance(result, dict) else None
    pg = str((ids or {}).get("page") or "") if isinstance(ids, dict) else ""
    if not re.fullmatch(r"[0-9]{5,25}", pg): return why, fix
    n = str(result.get("pages_n") or "").strip(); n = n if n.isdigit() else ""
    why = "المنشور تابع لصفحة رقمها %s، وهي مو من الصفحات المربوطة بحسابك%s. ما انخلقت حملة ولا انصرف شي." % (pg, (" (نشوف %s صفحات فقط)" % n) if n else "")
    fix = "اختر الصفحة الصح واضغط «اعرض فيديوهات الصفحة» وانتقِ الفيديو منها. أو إذا تريد تروّج من الصفحة %s اربطها من «ربط فيسبوك بالمشاركة» (اكتب رقمها) وشاركها مع حساب الإدارة، وبعدها أعد المحاولة." % pg
    return why, fix


def _page_id(result):
    """v80: رقم صفحة المنشور (post_ids.page) لو الـBroker رجّعه وصيغته سليمة، وإلا فارغ (يُستعمل لزر «اربط هذي الصفحة»)."""
    ids = result.get("post_ids") if isinstance(result, dict) else None
    pg = str((ids or {}).get("page") or "") if isinstance(ids, dict) else ""
    return pg if re.fullmatch(r"[0-9]{5,25}", pg) else ""


def diagnose(message, result=None, kind=None):
    """-> {cat, icon, title, why, fix, action, partial}. partial: انخلق جزء من الحملة قبل الفشل."""
    result = result if isinstance(result, dict) else {}
    hay = _hay(message, result)
    plat = KIND_PLAT.get(str(kind or ""))
    for cat, icon, title, why, fix, action, rx in RULES:
        if plat and SCOPE.get(cat) not in (None, plat): continue      # p361: قاعدة منصة ثانية ما تنطبق (خطأ تيك توك ما يطلع «صفحة فيسبوك» ولا العكس)
        if re.search(rx, hay, re.I):
            if cat == "not_ready" and plat == "tiktok": icon, title, why = NOT_READY_TT
            if cat == "not_enabled" and plat in NOT_ENABLED: icon, title, why, fix = NOT_ENABLED[plat]      # v129: نص حسب المنصة (مو «تيك توك أو المنصة المطلوبة» لفشل فيسبوك)
            if cat == "country": why, fix = _country_text(result)
            if cat == "page": why, fix = _page_text(result, why, fix)
            return {"cat": cat, "icon": icon, "title": title, "why": why, "fix": fix, "action": action, "partial": _partial(message, result), "page_id": _page_id(result) if cat == "page" else "", "plain_ok": cat == "spark" and "Interactive" in title}      # v107: يعرض زر «ارفعها كفيديو عادي» (بموافقة العميل)
    cat, icon, title, why, fix, action = OTHER
    return {"cat": cat, "icon": icon, "title": title, "why": why, "fix": fix, "action": action, "partial": _partial(message, result), "page_id": "", "plain_ok": False}


def _partial(message, result):
    made = result.get("created_before_failure") if isinstance(result, dict) else None
    return bool(made) or "انخلق جزء من الحملة" in str(message or "")


def one_line(message, result=None, kind=None):
    d = diagnose(message, result, kind)
    return "%s %s: %s" % (d["icon"], d["title"], d["fix"])
