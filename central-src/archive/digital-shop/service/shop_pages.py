# -*- coding: utf-8 -*-
"""واجهة «المحل الرقمي» لصاحب المحل (v73): قائمة المحلات، لوحة المحل (إعدادات، شعار، أقسام، أصناف بصور، عروض بتواريخ، نشر، QR). كل نص متغيّر escape."""
from . import pages, shop_render
from .pages import esc, page

HOURS = [(h, shop_render.HOUR_TXT(h)) for h in range(24)]
TYPES = (("restaurant", "مطعم"), ("cafe", "كوفي"), ("fashion", "ملابس وفساتين / منتجات"), ("shop", "محل"), ("other", "غيره"))
MSG = {"saved": ("", "انحفظ."), "published": ("", "صارت صفحتك شغّالة ✅ شاركها أو اطبع الـQR."), "stopped": ("", "أوقفنا الصفحة. ما يشوفها أحد لحد ما تنشرها من جديد."),
       "bad": ("تحقق من الحقول: الاسم 2–60 حرف، الأسعار أرقام صحيحة، والسعر القديم لازم يكون أكبر من الجديد، القياسات حتى 12 (كل واحد ≤12 حرف) والألوان حتى 12 (≤20 حرف)، والتفاصيل ≤600 حرف، وتاريخ النهاية بعد البداية.", ""),
       "limit": ("وصلت الحد الأقصى (محلات: حسب باقتك، 12 قسم، 80 صنف، 20 عرض، وحجم الصور 12MB). شوف «الباقات» للترقية.", ""),
       "empty": ("أضف صنف أو عرض واحد على الأقل قبل النشر.", ""), "adminoff": ("أوقفت الإدارة هذا المحل. تواصل معنا.", ""),
       "err": ("صار خطأ مؤقت. حاول بعد قليل.", ""), "nf": ("غير موجود.", ""), "del": ("", "انحذف.")}
CSS = ("<style>.sp{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.sp>*{margin:0}.sh-url{direction:ltr;text-align:left;word-break:break-all;background:#0003;padding:8px 10px;border-radius:10px;font-size:.85rem}"
       ".sh-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:10px 0;border-top:1px solid #ffffff22}.acts{display:flex;gap:6px;flex-wrap:wrap;width:100%;align-items:center}.acts .b{margin:0}.sh-row img,.sh-row .ph{width:54px;height:54px;border-radius:10px;object-fit:cover;flex:none;background:#ffffff1f;display:grid;place-items:center;font-weight:800}"
       ".sh-row .nm{flex:1;min-width:0}.sh-row .nm small{display:block;color:var(--mut)}.sh-row form{margin:0}.sh-row button{padding:6px 12px;font-size:.82rem;margin:0}"
       ".sh-types label{display:inline-flex;gap:6px;align-items:center;margin:0 0 6px 10px}.sh-types input{width:auto}.two3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}"
       "@media(max-width:480px){.two3{grid-template-columns:1fr 1fr}}.up{display:inline-block;background:#ffffff1f;border:1px dashed #ffffff66;border-radius:10px;padding:6px 12px;cursor:pointer;font-size:.82rem}.up input{display:none}</style>")
STAT = {"draft": ("مسودة", "m"), "live": ("شغّال ✅", "ok"), "disabled": ("موقوف", "off")}


def _note(m):
    e, o = MSG.get(m, ("", ""))
    return ("<p class=\"e\">%s</p>" % esc(e) if e else "") + ("<p class=\"o\">%s</p>" % esc(o) if o else "")


def _csrf(c): return "<input type=\"hidden\" name=\"csrf\" value=\"%s\">" % esc(c)


def shops_list_page(csrf, shops, note="", base=""):
    rows = []
    for s in shops or []:
        st, cls = STAT.get(s.get("status"), (s.get("status"), "m"))
        if s.get("admin_off"): st, cls = "موقوف من الإدارة", "off"
        link = ("<div class=\"sh-url\">%s/m/%s</div>" % (esc(base.rstrip("/")), esc(s.get("slug")))) if s.get("status") == "live" else ""
        rows.append("<div class=\"c\"><div class=\"sp\"><h2 style=\"margin:0;flex:1\">%s</h2><span class=\"chip %s\">%s</span></div><p class=\"m\">أصناف/منتجات: <b>%s</b> · عروض: <b>%s</b></p>%s<p><a class=\"b\" href=\"/shops/%s\">إدارة المحل</a></p></div>"
                    % (esc(s.get("name")), cls, esc(st), esc(s.get("items") or 0), esc(s.get("offers") or 0), link, esc(s.get("shop_id"))))
    types = "".join("<label><input type=\"radio\" name=\"biz_type\" value=\"%s\"%s> %s</label>" % (k, " checked" if k == "restaurant" else "", n) for k, n in TYPES)
    new = ("<div class=\"c\"><h2>+ محل جديد</h2><form method=\"post\" action=\"/shops/new\" autocomplete=\"off\">%s<label>اسم المحل</label><input name=\"name\" required minlength=\"2\" maxlength=\"60\" placeholder=\"قهوة الدار\">"
           "<label>النوع</label><div class=\"sh-types\">%s</div><label>المدينة / المنطقة (اختياري)</label><input name=\"city\" maxlength=\"40\" placeholder=\"بغداد · الكرادة\">"
           "<label>اسم الرابط بالإنجليزي (اختياري)</label><input name=\"hint\" maxlength=\"20\" dir=\"ltr\" placeholder=\"dar-cafe\"><button>إنشاء</button></form></div>") % (_csrf(csrf), types)
    head = ("<div class=\"c\"><h1>🏪 المحل الرقمي</h1><p class=\"m\">أنشئ صفحة لمطعمك أو محلك: منيو بالصور وعروض بتواريخ، وQR تطبعه وتلصقه. الزبون يصوّره ويشوف كل شي بدون تطبيق.</p>%s<p><a href=\"/\">‹ رجوع للوحة</a></p></div>" % _note(note))
    return page("المحل الرقمي", CSS + head + "".join(rows) + new)


def _opt(sel, vals): return "".join("<option value=\"%s\"%s>%s</option>" % (esc(v), " selected" if str(v) == str(sel) else "", esc(n)) for v, n in vals)


def shop_panel_page(csrf, s, base="", note="", edit_item=None, edit_offer=None):
    sid = esc(s["shop_id"]); today = s.get("today") or ""
    st, cls = STAT.get(s.get("status"), (s.get("status"), "m"))
    if s.get("admin_off"): st, cls = "موقوف من الإدارة", "off"
    live = s.get("status") == "live"
    url = "%s/m/%s" % (base.rstrip("/"), s["slug"])
    pub = ("<form method=\"post\" action=\"/shops/%s/publish\" class=\"inl\">%s<input type=\"hidden\" name=\"live\" value=\"0\"><button class=\"g\">إيقاف الصفحة</button></form>" % (sid, _csrf(csrf))) if live else \
          ("<form method=\"post\" action=\"/shops/%s/publish\" class=\"inl\">%s<input type=\"hidden\" name=\"live\" value=\"1\"><button>نشر الصفحة</button></form>" % (sid, _csrf(csrf)) if not s.get("admin_off") else "")
    nn = int(s.get("new_orders") or 0)
    olink = ("<p><a class=\"b yes\" href=\"/orders\">📦 الطلبات%s</a></p>" % ((" (%d جديد)" % nn) if nn else "")) if s.get("orders_on") else ""
    top = ("<div class=\"c\"><div class=\"sp\"><h1 style=\"margin:0;flex:1\">%s</h1><span class=\"chip %s\">%s</span></div>%s"
           "<p class=\"m\">رابط صفحتك (للزبائن): %s</p><div class=\"sh-url\">%s</div>"
           "<div class=\"sp\" style=\"margin-top:10px\">%s<a class=\"b yes\" href=\"/shops/%s/preview\" target=\"_blank\" rel=\"noopener\">شوف صفحتي</a><a class=\"b\" href=\"/shops/%s/qr\" target=\"_blank\" rel=\"noopener\">🖨 QR للطباعة</a></div>"
           "%s<p><a href=\"/shops\">‹ كل محلاتي</a></p></div>") % (esc(s["name"]), cls, esc(st), _note(note), "تشتغل الحين" if live else "ما تشتغل لحد ما تنشرها", esc(url), pub, sid, sid, olink)
    # الإعدادات
    types = "".join("<label><input type=\"radio\" name=\"biz_type\" value=\"%s\"%s> %s</label>" % (k, " checked" if s.get("biz_type") == k else "", n) for k, n in TYPES)
    hrs = (_opt(s.get("open_h") if s.get("open_h") is not None else "", [("", "—")] + HOURS), _opt(s.get("close_h") if s.get("close_h") is not None else "", [("", "—")] + HOURS))
    logo = ("<img src=\"/shops/%s/img/logo\" alt=\"\" style=\"width:64px;height:64px;border-radius:14px;object-fit:cover\">" % sid) if s.get("logo") else ""
    store = bool(s.get("orders_on"))
    otog = ("<label>استقبال طلبات شراء من الصفحة</label><div class=\"sh-types\"><label><input type=\"radio\" name=\"orders_on\" value=\"true\"%s> شغّال: الزبون يضغط «اطلب الآن» ويكتب بياناته</label>"
            "<label><input type=\"radio\" name=\"orders_on\" value=\"false\"%s> مطفّى: عرض فقط (منيو)</label></div><p class=\"m\">الدفع عند الاستلام، منتج واحد بكل طلب. الطلبات توصلك بصفحة «📦 الطلبات».</p>") % (" checked" if store else "", "" if store else " checked")
    settings = ("<div class=\"c\"><h2>معلومات المحل</h2><form method=\"post\" action=\"/shops/%s/save\" autocomplete=\"off\">%s<label>اسم المحل</label><input name=\"name\" required minlength=\"2\" maxlength=\"60\" value=\"%s\">"
                "<label>النوع</label><div class=\"sh-types\">%s</div><label>جملة تعريفية (اختياري)</label><input name=\"tagline\" maxlength=\"80\" value=\"%s\" placeholder=\"أطيب قهوة مختصة بالكرادة\">"
                "<div class=\"two\"><div><label>المدينة / المنطقة</label><input name=\"city\" maxlength=\"40\" value=\"%s\"></div><div><label>لون المحل</label><input type=\"color\" name=\"color\" value=\"%s\" style=\"height:46px;padding:4px\"></div></div>"
                "<label>رقم واتساب المحل (اختياري)</label><input name=\"phone\" inputmode=\"numeric\" dir=\"ltr\" maxlength=\"11\" value=\"%s\" placeholder=\"07XXXXXXXXX\">"
                "<div class=\"two\"><div><label>يفتح الساعة</label><select name=\"open_h\">%s</select></div><div><label>يسكّر الساعة</label><select name=\"close_h\">%s</select></div></div>"
                "<p class=\"m\">إذا حددت الدوام تطلع شارة «مفتوح الآن / مغلق». نفس الساعة = 24 ساعة.</p>%s<button>حفظ</button></form>"
                "<h3>الشعار</h3><div class=\"sp\">%s<label class=\"up\">ارفع الشعار<input type=\"file\" accept=\"image/*\" data-shop=\"%s\" data-ref=\"logo\"></label></div><p class=\"m\" id=\"sh-msg\"></p></div>"
                ) % (sid, _csrf(csrf), esc(s["name"]), types, esc(s.get("tagline") or ""), esc(s.get("city") or ""), esc(s.get("color") or "#3b2417"), esc(s.get("phone") or ""), hrs[0], hrs[1], otog, logo, sid)
    # الأقسام
    secs = s.get("sections") or []
    srows = "".join("<div class=\"sh-row\"><div class=\"nm\"><b>%s</b></div><form method=\"post\" action=\"/shops/%s/section/del\">%s<input type=\"hidden\" name=\"section_id\" value=\"%s\"><button class=\"g\">حذف</button></form></div>"
                    % (esc(x["name"]), sid, _csrf(csrf), esc(x["section_id"])) for x in secs)
    sections = ("<div class=\"c\"><h2>الأقسام</h2><p class=\"m\">مثل: مشروبات ساخنة، حلويات، وجبات. حذف القسم ما يحذف أصنافه.</p>%s<form method=\"post\" action=\"/shops/%s/section\" class=\"sp\" style=\"margin-top:10px\">%s"
                "<input name=\"name\" required maxlength=\"40\" placeholder=\"اسم القسم\" style=\"flex:1\"><button>+ إضافة</button></form></div>") % (srows, sid, _csrf(csrf))
    # الأصناف
    ei = edit_item or {}
    secopts = _opt(ei.get("section_id") or "", [("", "بدون قسم")] + [(x["section_id"], x["name"]) for x in secs])
    iform = ("<form method=\"post\" action=\"/shops/%s/item\" id=\"item-form\" autocomplete=\"off\" data-shop=\"%s\">%s<input type=\"hidden\" name=\"item_id\" value=\"%s\">"
             "<label>اسم الصنف</label><input name=\"name\" required maxlength=\"60\" value=\"%s\" placeholder=\"لاتيه بالكراميل\">"
             "<div class=\"two\"><div><label>السعر (دينار)</label><input name=\"price\" required inputmode=\"numeric\" dir=\"ltr\" value=\"%s\" placeholder=\"4500\"></div><div><label>القسم</label><select name=\"section_id\">%s</select></div></div>"
             "<label>وصف قصير (اختياري)</label><input name=\"descr\" maxlength=\"120\" value=\"%s\"><div class=\"sp\" style=\"margin-top:8px\"><label class=\"up\">📷 صورة الصنف<input type=\"file\" accept=\"image/*\" id=\"item-img\"></label><span class=\"m\" id=\"item-img-n\"></span></div>"
             "<button>%s</button>%s</form>") % (sid, sid, _csrf(csrf), esc(ei.get("item_id") or ""), esc(ei.get("name") or ""), esc(ei.get("price") or ""), secopts, esc(ei.get("descr") or ""),
                                              "حفظ التعديل" if ei else "+ إضافة الصنف", ("<p><a href=\"/shops/%s\">إلغاء التعديل</a></p>" % sid) if ei else "")
    if store:
        iform = iform.replace("<label>اسم الصنف</label>", "<label>اسم المنتج</label>", 1).replace("placeholder=\"لاتيه بالكراميل\"", "placeholder=\"فستان سهرة أحمر\"", 1)
        extra = ("<div class=\"two\"><div><label>السعر قبل الخصم (اختياري)</label><input name=\"old_price\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\" placeholder=\"60000\"></div><div></div></div>"
                 "<label>التفاصيل الكاملة (اختياري)</label><textarea name=\"details\" maxlength=\"600\" rows=\"4\" placeholder=\"القماش، الموديل، العناية بالغسل، التوصيل…\">%s</textarea>"
                 "<div class=\"two\"><div><label>القياسات (افصل بفاصلة)</label><input name=\"sizes\" maxlength=\"150\" value=\"%s\" placeholder=\"S, M, L, XL\"></div>"
                 "<div><label>الألوان (افصل بفاصلة)</label><input name=\"colors\" maxlength=\"250\" value=\"%s\" placeholder=\"أحمر, أسود, كحلي\"></div></div>"
                 "<p class=\"m\">الزبون لازم يختار القياس واللون قبل الطلب إذا كتبتهم. تقدر ترفع لين 4 صور للمنتج بعد الحفظ (من قائمة المنتجات تحت).</p>") % (
            esc(ei.get("old_price") or ""), esc(ei.get("details") or ""), esc(", ".join(ei.get("sizes") or [])), esc(", ".join(ei.get("colors") or [])))
        iform = iform.replace("<label>وصف قصير (اختياري)</label>", extra + "<label>وصف قصير (اختياري)</label>", 1)
    irows = []
    for it in s.get("items") or []:
        th = ("<img src=\"/shops/%s/img/%s\" alt=\"\" loading=\"lazy\">" % (sid, esc(it["item_id"]))) if it.get("img") else "<div class=\"ph\">%s</div>" % esc((it["name"] or "؟")[:1])
        irows.append("<div class=\"sh-row\">%s<div class=\"nm\"><b>%s</b><small>%s · %s%s</small></div>"
                     "<div class=\"acts\"><label class=\"up\">%s<input type=\"file\" accept=\"image/*\" data-shop=\"%s\" data-ref=\"%s\"></label>"
                     "<form method=\"post\" action=\"/shops/%s/item/set\">%s<input type=\"hidden\" name=\"item_id\" value=\"%s\"><input type=\"hidden\" name=\"available\" value=\"%s\"><button class=\"g\">%s</button></form>"
                     "<a class=\"b g\" href=\"/shops/%s?item=%s#item-form\" style=\"padding:6px 12px;font-size:.82rem\">تعديل</a>"
                     "<form method=\"post\" action=\"/shops/%s/item/del\" data-confirm=\"1\">%s<input type=\"hidden\" name=\"item_id\" value=\"%s\"><button class=\"g\">حذف</button></form></div></div>"
                     % (th, esc(it["name"]), esc("{:,}".format(int(it["price"]))) + " د.ع", esc(next((x["name"] for x in secs if x["section_id"] == it.get("section_id")), "بدون قسم")), "" if it.get("available", True) else " · غير متوفر",
                        "صورة" if it.get("img") else "+ صورة", sid, esc(it["item_id"]), sid, _csrf(csrf), esc(it["item_id"]), "0" if it.get("available", True) else "1", "غير متوفر" if it.get("available", True) else "متوفر",
                        sid, esc(it["item_id"]), sid, _csrf(csrf), esc(it["item_id"])))
        if store:
            have = set(it.get("imgs") or [])
            ups = "".join("<label class=\"up\">%s صورة %d<input type=\"file\" accept=\"image/*\" data-shop=\"%s\" data-ref=\"%s:%d\"></label>" % ("✓" if "%s:%d" % (it["item_id"], n) in have else "+", n, sid, esc(it["item_id"]), n) for n in (2, 3, 4))
            var = " · ".join(x for x in (("قياسات: " + "، ".join(it["sizes"])) if it.get("sizes") else "", ("ألوان: " + "، ".join(it["colors"])) if it.get("colors") else "",
                                         ("قبل الخصم: " + "{:,}".format(int(it["old_price"]))) if it.get("old_price") else "") if x)
            irows[-1] = irows[-1].replace("</small></div><div class=\"acts\">", "</small>%s</div><div class=\"acts\">%s<a class=\"b g\" href=\"/shops/%s/preview/p/%s\" target=\"_blank\" rel=\"noopener\" style=\"padding:6px 12px;font-size:.82rem\">معاينة</a>" % (
                ("<small>%s</small>" % esc(var)) if var else "", ups, sid, esc(it["item_id"])), 1)
    items = "<div class=\"c\"><h2>%s</h2>%s%s%s</div>" % ("تعديل منتج" if (ei and store) else "تعديل صنف" if ei else "المنتجات" if store else "الأصناف (المنيو)", iform, ("<h3>منتجاتك (%d)</h3>" if store else "<h3>أصنافك (%d)</h3>") % len(s.get("items") or []), "".join(irows) or ("<p class=\"m\">ما أضفت منتجات بعد.</p>" if store else "<p class=\"m\">ما أضفت أصناف بعد.</p>"))
    # العروض
    eo = edit_offer or {}
    oform = ("<form method=\"post\" action=\"/shops/%s/offer\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"offer_id\" value=\"%s\"><label>عنوان العرض</label><input name=\"title\" required maxlength=\"60\" value=\"%s\" placeholder=\"كوب V60 + كليجة\">"
             "<label>تفاصيل (اختياري)</label><input name=\"detail\" maxlength=\"160\" value=\"%s\"><div class=\"two\"><div><label>سعر العرض (اختياري)</label><input name=\"price\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div>"
             "<div><label>السعر قبل الخصم (اختياري)</label><input name=\"old_price\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div></div>"
             "<div class=\"two\"><div><label>يبدأ من (اختياري)</label><input type=\"date\" name=\"starts_on\" value=\"%s\"></div><div><label>ينتهي بتاريخ (اختياري)</label><input type=\"date\" name=\"ends_on\" value=\"%s\"></div></div>"
             "<button>%s</button>%s</form>") % (sid, _csrf(csrf), esc(eo.get("offer_id") or ""), esc(eo.get("title") or ""), esc(eo.get("detail") or ""), esc(eo.get("price") or ""), esc(eo.get("old_price") or ""),
                                              esc(eo.get("starts_on") or ""), esc(eo.get("ends_on") or ""), "حفظ التعديل" if eo else "+ إضافة العرض", ("<p><a href=\"/shops/%s\">إلغاء التعديل</a></p>" % sid) if eo else "")
    orows = []
    for o in s.get("offers") or []:
        t, k = shop_render.offer_status(o, today)
        pr = (" · " + "{:,}".format(int(o["price"])) + " د.ع") if o.get("price") else ""
        orows.append("<div class=\"sh-row\"><div class=\"nm\"><b>%s</b><small>%s%s</small></div><span class=\"chip %s\">%s</span><div class=\"acts\">"
                     "<form method=\"post\" action=\"/shops/%s/offer/set\">%s<input type=\"hidden\" name=\"offer_id\" value=\"%s\"><input type=\"hidden\" name=\"active\" value=\"%s\"><button class=\"g\">%s</button></form>"
                     "<a class=\"b g\" href=\"/shops/%s?offer=%s#offer-form\" style=\"padding:6px 12px;font-size:.82rem\">تعديل</a>"
                     "<form method=\"post\" action=\"/shops/%s/offer/set\" data-confirm=\"1\">%s<input type=\"hidden\" name=\"offer_id\" value=\"%s\"><input type=\"hidden\" name=\"delete\" value=\"1\"><button class=\"g\">حذف</button></form></div></div>"
                     % (esc(o["title"]), esc(o.get("detail") or ""), esc(pr), "ok" if k == "ok" else "off" if k == "no" else "", esc(t), sid, _csrf(csrf), esc(o["offer_id"]), "0" if o.get("active", True) else "1",
                        "إيقاف" if o.get("active", True) else "تشغيل", sid, esc(o["offer_id"]), sid, _csrf(csrf), esc(o["offer_id"])))
    offers = "<div class=\"c\" id=\"offer-form\"><h2>%s</h2><p class=\"m\">العروض تظهر أول شي للزبون وتتبدل لحالها حسب التواريخ (بتوقيت بغداد).</p>%s<h3>عروضك (%d)</h3>%s</div>" % (
        "تعديل عرض" if eo else "العروض", oform, len(s.get("offers") or []), "".join(orows) or "<p class=\"m\">ما أضفت عروض بعد.</p>")
    js = "<script src=\"/static/shop.js\" defer></script>"
    return page(s["name"], CSS + top + settings + sections + items + offers + js)


def qr_print_page(shop_name, url, svg_markup, color="#3b2417"):
    """صفحة طباعة للستيكر/الحامل: اسم المحل + QR كبير + جملة. @media print تخفي كل شي ثاني."""
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex\"><title>QR %s</title>"
            "<style>body{margin:0;font-family:system-ui,Tahoma,sans-serif;background:#f3efe8;color:#22170f;text-align:center}.sheet{max-width:420px;margin:18px auto;background:#fff;border-radius:22px;padding:26px 20px;box-shadow:0 6px 30px #0002;border-top:12px solid %s}"
            "h1{margin:.2em 0;font-size:1.7rem}.cta{font-size:1.2rem;font-weight:800;margin:8px 0 14px}svg{width:76%%;height:auto}.u{direction:ltr;font-size:.85rem;color:#6b5d50;word-break:break-all;margin-top:8px}"
            ".tool{margin:14px}.tool a{display:inline-block;padding:10px 22px;background:%s;color:#fff;border-radius:12px;text-decoration:none;font-weight:700;margin:4px}"
            "@media print{.tool{display:none}body{background:#fff}.sheet{box-shadow:none;margin:0 auto}}</style></head><body><div class=\"tool\"><a href=\"#\" id=\"pr\">🖨 طباعة</a><a href=\"/shops\">رجوع</a></div>"
            "<div class=\"sheet\"><h1>%s</h1><div class=\"cta\">صوّر وشوف المنيو والعروض</div>%s<div class=\"u\">%s</div></div><script src=\"/static/shop.js\" defer></script></body></html>") % (esc(shop_name), esc(color), esc(color), esc(shop_name), svg_markup, esc(url))


def admin_shops_page(csrf, rows, base=""):
    """صفحة الأدمن: كل المحلات (آخر 100) مع إيقاف/إرجاع. الإيقاف يخفي الصفحة العامة فوراً ويمنع صاحبها من نشرها."""
    out = []
    for r in rows:
        st, cls = STAT.get(r.get("status"), (r.get("status"), "m"))
        if r.get("admin_off"): st, cls = "موقوف من الإدارة", "off"
        link = ("<a href=\"%s/m/%s\" dir=\"ltr\" target=\"_blank\" rel=\"noopener noreferrer\">/m/%s</a>" % (esc(base.rstrip("/")), esc(r.get("slug")), esc(r.get("slug")))) if r.get("status") == "live" else ""
        out.append("<div class=\"sh-row\"><div class=\"nm\"><b>%s</b><small dir=\"ltr\">%s · أصناف: %s</small>%s</div><span class=\"chip %s\">%s</span>"
                   "<form method=\"post\" action=\"/admin/shops/off\">%s<input type=\"hidden\" name=\"shop_id\" value=\"%s\"><input type=\"hidden\" name=\"off\" value=\"%s\"><button class=\"g\">%s</button></form></div>"
                   % (esc(r.get("name")), esc(r.get("email")), esc(r.get("items") or 0), link, cls, esc(st), _csrf(csrf), esc(r.get("shop_id")), "0" if r.get("admin_off") else "1", "إرجاع" if r.get("admin_off") else "إيقاف"))
    return page("المحلات (أدمن)", CSS + "<div class=\"c\"><h1>🏪 المحلات الرقمية</h1><p class=\"m\">آخر 100 محل. الإيقاف يخفي صفحة المحل العامة فوراً.</p>%s<p><a href=\"/admin\">‹ لوحة الأدمن</a></p></div>" % ("".join(out) or "<p class=\"m\">ما كو محلات.</p>"))
