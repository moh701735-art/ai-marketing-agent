# -*- coding: utf-8 -*-
"""كتالوج أهداف الحملات الموحّد (مصدر الحقيقة الوحيد) + مصفوفة قدرات المنصات.

الفكرة: المستخدم يختار هدفاً موحداً (رسائل/زيارات/مبيعات/…) والنظام يترجمه لمفتاح الهدف الداخلي لكل منصة
(نفس المفاتيح اللي تقبلها بُناة الخطط launch.build_plan / build_meta_plan / build_snap_plan، ولا شي جديد يُرسل للـBroker).

قواعد صارمة:
- ما نخترع قيم API: كل خلية ready/limited مبنية على مسار موجود فعلاً بالمشروع (انظر حقل `basis`). غير المدعوم = unsupported مع سبب،
  وما نرسل شي للمنصة ولا نعمل fallback صامت.
- الحالات: ready (يشتغل)، limited (يشتغل مع تحذير صريح)، hidden (مبني لكن ما انختبر حياً: مخفي عن العملاء لحد تفعيله من الإدارة)،
  unsupported (غير مدعوم: يظهر معطّلاً مع السبب).
- هذا الملف بدون I/O وبدون أسرار. القراءة من web.env (OBJ_ENABLED) تتم بالمستدعي وتُمرَّر `enabled`.
"""
CATALOG_UPDATED = "2026-11-30"

PLATFORMS = ("tiktok", "meta", "snapchat")
PLAT_AR = {"tiktok": "تيك توك", "meta": "فيسبوك/إنستغرام", "snapchat": "سناب شات"}
READY, LIMITED, HIDDEN, UNSUPPORTED = "ready", "limited", "hidden", "unsupported"
STATUS_AR = {READY: "متاح", LIMITED: "متاح بتحذير", HIDDEN: "مخفي (قيد الاختبار)", UNSUPPORTED: "غير متاح"}

# الأهداف الموحّدة بترتيب العرض. المطلوبة السبعة + هدفين إضافيين (وعي/تفاعل) حتى ما نحذف أهداف فيسبوك الشغّالة.
INFO = {
    "messages":    {"ar": "رسائل", "icon": "💬", "desc": "احصل على محادثات أكثر"},
    "traffic":     {"ar": "زيارات", "icon": "🌐", "desc": "اجلب زواراً إلى موقعك"},
    "sales":       {"ar": "مبيعات", "icon": "🛒", "desc": "زد المبيعات"},
    "leads":       {"ar": "عملاء محتملون", "icon": "👥", "desc": "اجمع عملاء محتملين"},
    "video_views": {"ar": "مشاهدات", "icon": "👁️", "desc": "زد مشاهدات الفيديو"},
    "conversions": {"ar": "تحويلات موقع ويب", "icon": "📈", "desc": "طلبات حقيقية على موقعك (بكسل)"},
    "live":        {"ar": "لايف", "icon": "🎥", "desc": "روّج للبث المباشر"},
    "awareness":   {"ar": "وعي (وصول)", "icon": "📣", "desc": "وصّل إعلانك لأكبر عدد"},
    "engagement":  {"ar": "تفاعل", "icon": "👍", "desc": "زد التفاعل على المنشور"},
}
ORDER = tuple(INFO)


def _c(status, key=None, objective="", optimization="", event="", required=(), basis="", reason="", warn=""):
    return {"status": status, "key": key, "platform_objective": objective, "optimization": optimization, "event": event,
            "required": tuple(required), "basis": basis, "reason": reason, "warn": warn}


def _no(reason): return _c(UNSUPPORTED, reason=reason)


_TT_COMMON = ("spark_codes", "budget", "days")
_ME_COMMON = ("post", "budget", "days")
_SN_COMMON = ("media", "budget", "days")

CAPS = {
    "tiktok": {
        "messages": _c(READY, "whatsapp", "LEAD_GENERATION (رسائل واتساب)", "CONVERSATION", "MESSAGE", _TT_COMMON + ("whatsapp_number",),
                       "spark.OBJECTIVES whatsapp + adgroup messaging (مستعمل حياً)"),
        "traffic": _c(READY, "traffic", "TRAFFIC", "CLICK", "", _TT_COMMON + ("landing_url",), "spark.OBJECTIVES traffic (p176، landing_url)"),
        "sales": _c(LIMITED, "sales", "WEB_CONVERSIONS", "CONVERT", "BUTTON", _TT_COMMON, "spark.OBJECTIVES sales",
                    warn="هذا الهدف يحسّن على ضغطات الزر بصفحة تيك توك، مو على عمليات شراء فعلية (البكسل ورابط موقعك ما ينرسلون). النتائج المعروضة ضغطات وليست مبيعات."),
        "leads": _c(READY, "leads", "LEAD_GENERATION", "LEAD_GENERATION", "", _TT_COMMON, "spark.OBJECTIVES leads (Instant Page)"),
        "video_views": _c(HIDDEN, "views", "VIDEO_VIEWS", "ENGAGED_VIEW", "", _TT_COMMON, "p287: من توثيق تيك توك وقوائم الفحص، غير مجرّب حياً",
                          reason="مبني لكن لم يُختبر حياً بعد. يُفعَّل من الإدارة بعد أول رفعة تجريبية ناجحة."),
        "conversions": _c(HIDDEN, "web", "WEB_CONVERSIONS", "CONVERT", "SHOPPING / ON_WEB_ORDER", _TT_COMMON + ("pixel_id", "optimization_event", "landing_url"), "p337: قيم من حملة مرجعية حقيقية (بيكسل نون)، يحتاج باتش Broker p337",
                          reason="مبني لكن يحتاج تطبيق باتش الـBroker (p337) أول، وبعدها يُفعَّل من الإدارة (objectives-enable) لتجربة حية صغيرة."),
        "live": _no("ترويج البث المباشر ما انثبتت له قيم API مع تيك توك (الفحص لقى فقط أهداف تحسين مثل MT_LIVE_FOLLOW بدون قيم الإعلان)، ويحتاج حملة مرجعية يدوية أول."),
        "awareness": _no("الوعي (الوصول) غير مبني لتيك توك بالموقع."),
        "engagement": _no("التفاعل غير مبني لتيك توك بالموقع."),
    },
    "meta": {
        "messages": _c(READY, "whatsapp", "رسائل واتساب (Meta launch_whatsapp)", "محادثات واتساب", "", _ME_COMMON + ("whatsapp_number",), "meta.launch_whatsapp (legacy، مستعمل حياً)"),
        "traffic": _c(READY, "traffic", "OUTCOME_TRAFFIC", "LINK_CLICKS", "", _ME_COMMON + ("link_url",), "meta flow _OBJ_META traffic (p286)"),
        "sales": _no("مبيعات فيسبوك تحتاج بكسل/Dataset وحدث شراء، وهذا غير مبني بالـBroker."),
        "leads": _no("عملاء محتملون بفيسبوك يحتاجون نموذج Lead Form وصلاحيات الصفحة، وهذا غير مبني بالـBroker."),
        "video_views": _no("فيسبوك: هدف «تفاعل» الموجود يحسّن على تفاعل المنشور وليس مشاهدات الفيديو، وهدف مشاهدات الفيديو غير مبني."),
        "conversions": _no("تحويلات فيسبوك تحتاج بكسل/Dataset وحدث تحويل، وهذا غير مبني بالـBroker."),
        "live": _no("ترويج البث المباشر غير مبني لفيسبوك."),
        "awareness": _c(READY, "awareness", "OUTCOME_AWARENESS", "REACH", "", _ME_COMMON, "meta flow _OBJ_META awareness (p286)"),
        "engagement": _c(READY, "engagement", "OUTCOME_ENGAGEMENT", "POST_ENGAGEMENT", "", _ME_COMMON, "meta flow _OBJ_META engagement (p286)"),
    },
    "snapchat": {
        "messages": _no("سناب شات: ما فيه هدف رسائل مبني بالـBroker."),
        "traffic": _c(READY, "trf", "بدون هدف بالحملة (يُحدَّد بمجموعة الإعلان)", "SWIPES", "", _SN_COMMON + ("landing_url",), "snapflow GOALS trf"),
        "sales": _no("مبيعات سناب تحتاج بكسل يستلم أحداث Purchase (سناب يرفض غيره بخطأ E3017)."),
        "leads": _no("عملاء محتملون بسناب يحتاجون Lead Form، وهذا غير مبني."),
        "video_views": _c(READY, "vid", "بدون هدف بالحملة (يُحدَّد بمجموعة الإعلان)", "VIDEO_VIEWS", "", _SN_COMMON, "snapflow GOALS vid",
                          warn="تنرفع الحملة كمسودة متوقفة وتفعّلها بعدها من الموقع."),
        "conversions": _no("تحويلات سناب تحتاج بكسل + حدث، وهذا غير مبني."),
        "live": _no("ترويج البث المباشر غير مبني لسناب."),
        "awareness": _no("الوعي (الوصول) غير مبني لسناب بالموقع."),
        "engagement": _no("التفاعل غير مبني لسناب بالموقع."),
    },
}
for _p in PLATFORMS:      # سلامة الكتالوج: كل خلية موجودة لكل هدف
    assert set(CAPS[_p]) == set(INFO), _p

LEGACY = {p: {c["key"]: u for u, c in CAPS[p].items() if c["key"]} for p in PLATFORMS}      # مفتاح المنصة القديم ← الهدف الموحد


def parse_enabled(raw):
    """OBJ_ENABLED مثل «tiktok:video_views,meta:sales» ← مجموعة صالحة فقط (hidden يقدر يتفعّل؛ unsupported ما يتفعّل أبداً)."""
    out = set()
    for tok in str(raw or "").split(","):
        p, _, u = tok.strip().partition(":")
        if p in CAPS and u in INFO and CAPS[p][u]["status"] == HIDDEN: out.add((p, u))
    return frozenset(out)


def cell(platform, unified):
    return (CAPS.get(platform) or {}).get(unified)


def effective_status(platform, unified, enabled=frozenset()):
    c = cell(platform, unified)
    if not c: return None
    return READY if (c["status"] == HIDDEN and (platform, unified) in enabled) else c["status"]


def available(platform, enabled=frozenset(), include_unsupported=True, include_hidden=False):
    """قائمة بطاقات الأهداف لمنصة: [{unified, ar, icon, desc, status, warn, reason}] بترتيب العرض.
    hidden لا يظهر للعميل (إلا إذا فُعّل أو include_hidden للإدارة)، unsupported يظهر معطّلاً مع السبب."""
    out = []
    for u in ORDER:
        c = cell(platform, u)
        if not c: continue
        st = effective_status(platform, u, enabled)
        if st == HIDDEN and not include_hidden: continue
        if st == UNSUPPORTED and not include_unsupported: continue
        out.append({"unified": u, "ar": INFO[u]["ar"], "icon": INFO[u]["icon"], "desc": INFO[u]["desc"], "status": st,
                    "key": c["key"], "warn": c["warn"], "reason": c["reason"]})
    return out


def resolve(platform, objective, enabled=frozenset()):
    """يحوّل (منصة، هدف موحد أو مفتاح قديم) ← (cell, unified, error). بدون أي fallback صامت: غير مدعوم/مخفي/مجهول = خطأ بسبب واضح."""
    if platform not in CAPS: return None, None, "منصة غير معروفة."
    o = str(objective or "").strip()
    u = o if o in INFO else LEGACY[platform].get(o)
    if not u:
        return None, None, "هدف غير معروف."
    c = CAPS[platform][u]; st = effective_status(platform, u, enabled)
    if st == UNSUPPORTED: return None, u, "هدف «%s» غير متاح على %s حالياً: %s" % (INFO[u]["ar"], PLAT_AR[platform], c["reason"])
    if st == HIDDEN: return None, u, "هدف «%s» على %s غير مفعّل بعد. %s" % (INFO[u]["ar"], PLAT_AR[platform], c["reason"])
    return c, u, ""


def supported_list(platform, enabled=frozenset()):
    return [INFO[x["unified"]]["ar"] for x in available(platform, enabled, include_unsupported=False)]


def describe(platform, unified, enabled=frozenset()):
    """سطر الواجهة بالمعاينة: الاسم الموحد + ملاحظة التحويل + تحذير الهدف (إن وُجد). لا تفاصيل API."""
    c = cell(platform, unified)
    if not c: return None
    i = INFO[unified]
    return {"label": "%s %s" % (i["icon"], i["ar"]), "note": "هذا الهدف سيتحوّل إلى إعدادات %s المناسبة." % PLAT_AR[platform], "warn": c["warn"],
            "debug": "%s · %s · %s" % (c["platform_objective"], c["optimization"], c["event"] or "-")}


def matrix(enabled=frozenset()):
    """للمالك/الاختبارات: {unified: {platform: status}}."""
    return {u: {p: effective_status(p, u, enabled) for p in PLATFORMS} for u in ORDER}


def apply_to_plan(plan, platform, unified):
    """بعد بناء الخطة: بطاقة المراجعة تعرض الهدف الموحد (بدل نص المنصة) + ملاحظة التحويل + تحذير الهدف. ويُسجَّل `plan['obj']` للحفظ بقاعدة البيانات."""
    c = cell(platform, unified); d = describe(platform, unified)
    if not (plan and c and d): return plan
    card = [list(r) for r in plan.get("card") or []]; done = False
    for r in card:
        if r[0] == "الهدف": r[1] = d["label"]; done = True
    if not done: card.insert(0, ["الهدف", d["label"]])
    card.append(["ملاحظة", d["note"]])
    plan["card"] = [tuple(r) for r in card]
    plan["obj"] = {"unified": unified, "platform_key": c["key"], "platform_objective": c["platform_objective"], "optimization": c["optimization"], "event": c["event"], "status": c["status"]}
    return plan
