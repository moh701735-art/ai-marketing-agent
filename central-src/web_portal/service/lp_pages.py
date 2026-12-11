# -*- coding: utf-8 -*-
"""واجهة «صفحات الهبوط» و«الطلبات» (v55): قائمة صفحاتي، المنشئ + رفع الصور، صندوق الطلبات، ومراجعة الأدمن. كل نص متغيّر escape."""
from . import pages
from .pages import esc, page

LP_STAT = {"draft": ("مسودة", "m"), "pending": ("قيد المراجعة", "m"), "approved": ("جاري النشر…", "m"), "published": ("منشورة ✅", "o"), "rejected": ("مرفوضة", "e"), "disabled": ("موقوفة", "m")}
ORD_STAT = {"new": "جديد", "confirmed": "مؤكد", "delivered": "تم التسليم", "canceled": "ملغي"}
SRC_AR = {"tiktok": "تيك توك", "facebook": "فيسبوك", "instagram": "إنستغرام", "snapchat": "سناب شات", "direct": "مباشر"}
MSG = {"saved": ("", "انحفظت الصفحة."), "submitted": ("", "انرسلت للمراجعة. نبلغك بعد الموافقة."), "published": ("", "انحفظت وجاري نشرها خلال ثواني. حدّث الصفحة وتلقى الرابط."), "disabled": ("", "انوقفت الصفحة."), "deleted": ("", "انحذفت الصفحة."),
       "bad": ("تحقق من الحقول: العنوان 2–80 حرف، السعر رقم صحيح، والسعر القديم لازم يكون أكبر من الجديد، واسم المتجر مطلوب.", ""), "limit": ("وصلت الحد الأقصى لعدد الصفحات (الحساب المجاني: صفحة هبوط واحدة). للترقية افتح «الباقات» من القائمة.", ""), "plan": ("صفحات الهبوط مو ضمن باقتك الحالية (متوفرة بباقة Power وTitan). للترقية افتح «الباقات» من القائمة.", ""),
       "noimg": ("أضف صورة وحدة على الأقل قبل الإرسال للمراجعة.", ""), "err": ("صار خطأ مؤقت. حاول بعد قليل.", ""), "nf": ("الصفحة غير موجودة.", ""), "state": ("ما تنفع هذي العملية بحالة الصفحة الحالية.", ""),
       "status": ("", "تحدّثت حالة الطلب."), "deleted": ("", "انحذف الطلب نهائياً."), "delfail": ("ما انحذف الطلب (غير موجود أو مو من طلباتك).", "")}
PRICE_FIELDS = (("price", "السعر (دينار)"), ("old_price", "السعر قبل الخصم (اختياري)"))


def _note(m):
    e, o = MSG.get(m, ("", ""))
    return ("<p class=\"e\">%s</p>" % esc(e) if e else "") + ("<p class=\"o\">%s</p>" % esc(o) if o else "")


def disabled_page(): return page("صفحات الهبوط", "<div class=\"c\"><h1>📄 صفحات الهبوط</h1><span class=\"soon-tag\">قيد التحديث · سيتم إضافته قريباً</span><p><a href=\"/\">‹ رجوع</a></p></div>")


LOCK_PAGES = "<span class=\"m\">صفحات الهبوط مو ضمن باقتك (متوفرة بباقة Power وTitan). <a href=\"/plans\">شوف الباقات</a></span>"


def lp_list_page(csrf, items, base="", note="", auto=False, locked=False):
    rows = []
    pub = "نشر الصفحة" if auto else "إرسال للمراجعة"
    for it in items or []:
        st, cls = LP_STAT.get(it.get("status"), (it.get("status"), "m")); pid = esc(it.get("page_id"))
        url = ("%s/%s" % (base.rstrip("/"), it.get("slug"))) if base and it.get("live") else ""
        link = ("<p class=\"m\"><a href=\"%s\" dir=\"ltr\" target=\"_blank\" rel=\"noopener noreferrer\">%s</a></p>" % (esc(url), esc(url))) if url else ""
        if it.get("status") == "approved" and it.get("publish_failing"): st, cls = "تعذّر النشر مؤقتاً — نعيد المحاولة تلقائياً", "e"
        rej = ("<p class=\"e\">سبب الرفض: %s</p>" % esc(it.get("reject_reason"))) if it.get("status") == "rejected" and it.get("reject_reason") else ""
        stop = ("<form method=\"post\" action=\"/pages/%s/disable\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">إيقاف</button></form>" % (pid, esc(csrf))) if it.get("status") in ("published", "approved", "pending") else ""
        sub = ("<form method=\"post\" action=\"/pages/%s/submit\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button>%s</button></form>" % (pid, esc(csrf), pub)) if it.get("status") in ("draft", "rejected", "disabled") else ""
        rows.append("<div class=\"c\"><h2>%s</h2><p><span class=\"%s\" style=\"padding:3px 10px;border-radius:10px\">%s</span> · طلبات: <b>%s</b> (جديد: %s)</p>%s%s<p><a class=\"b\" href=\"/pages/%s\">تعديل</a> <a class=\"b g\" href=\"/pages/%s/preview\" target=\"_blank\">معاينة</a> %s%s</p></div>"
                    % (esc(it.get("title") or "-"), cls, esc(st), esc(it.get("orders") or 0), esc(it.get("new_orders") or 0), link, rej, pid, pid, sub, stop))
    body = "<div class=\"c\"><h1>📄 صفحات الهبوط</h1><p class=\"m\">أنشئ صفحة منتج رسمية بصور ونموذج طلب (الدفع عند الاستلام)، %s والطلبات توصلك بصفحة «الطلبات» مع مصدر كل طلب.</p>%s<p>%s <a class=\"b g\" href=\"/orders\">📦 الطلبات</a> <a href=\"/\">‹ رجوع</a></p></div>" % ("تنتشر مباشرة بعد ما تضغط «نشر الصفحة»،" if auto else "نراجعها وننشرها،", _note(note), LOCK_PAGES if locked else "<a class=\"b\" href=\"/pages/new\">+ صفحة جديدة</a>")
    return page("صفحات الهبوط", body + ("".join(rows) if rows else "<div class=\"c\"><p class=\"m\">ما عندك صفحات بعد. اضغط «صفحة جديدة».</p></div>"))


def px_section(c, accts):
    """v79c: قسم «بكسل تيك توك» (اختياري) بمنشئ الصفحة: خانة الكود + قراءة بكسلات الحساب. الكود يتحقق منه الخادم والقاعدة (حروف كبيرة وأرقام 8–32). بدون بكسل = الصفحة بلا أي سكربت."""
    opts = "".join("<option value=\"%s\">%s · %s</option>" % (esc(i), esc(n or "حساب"), esc(i)) for i, n in (accts or []))
    pick = ("<div style=\"margin-top:8px\"><select id=\"px-acct\" style=\"width:auto;max-width:100%%\"><option value=\"\">اختار حساب تيك توك…</option>%s</select> <button type=\"button\" id=\"px-load\" class=\"b g\">اعرض بكسلاتي</button>"
            "<div id=\"px-list\"></div><p class=\"m\" id=\"px-msg\"></p></div><script src=\"/static/lppx.js\" defer></script>" % opts) if opts else ""
    return ("<div class=\"c\" style=\"margin:14px 0\"><label><b>بكسل تيك توك (اختياري)</b></label>"
            "<p class=\"m\">لو تروّج الصفحة من تيك توك: حط كود بكسلك هنا فتصير الصفحة ترسل لتيك توك حدث «طلب» حقيقي عند كل طلب، وتقدر تسوي حملة «تحويلات موقع ويب» وتحسّنها على الطلبات الفعلية. "
            "ما تحتاج تركّب أي سكربت: نركّبه نحن. الكود تلقاه بتيك توك Events Manager (Web events) واسمه يبدأ غالباً بحرف C ويكون حروف كبيرة وأرقام.</p>"
            "<input name=\"tt_pixel\" id=\"tt_pixel\" dir=\"ltr\" maxlength=\"32\" autocomplete=\"off\" placeholder=\"مثال: C1234ABCD5678EFGH90\" pattern=\"[A-Za-z0-9]{8,32}\" value=\"%s\">%s"
            "<p class=\"m\">بدون بكسل: الصفحة تشتغل مثل ما هي، والطلبات توصلك كالعادة. ما نرسل لتيك توك أي اسم أو هاتف أو عنوان، فقط حدث المشاهدة وحدث الطلب.</p></div>") % (esc(c.get("tt_pixel", "")), pick)


def lp_edit_page(csrf, pg=None, note="", form=None, auto=False, tt_accts=None):
    from .launch import IQ_PROVINCES
    c = dict((pg or {}).get("content") or {}); c.update(form or {})
    pid = (pg or {}).get("page_id") or ""; g = lambda k, d="": esc(c.get(k, d) if c.get(k) is not None else d)
    govs = set(c.get("govs") or IQ_PROVINCES)
    bul = list(c.get("bullets") or []) + [""] * 5
    tpl = int(c.get("tpl") or 1)
    tpls = "".join("<input type=\"radio\" name=\"tpl\" id=\"t%d\" value=\"%d\"%s><label for=\"t%d\">%s</label>" % (i, i, " checked" if tpl == i else "", i, n) for i, n in ((1, "فاتح"), (2, "داكن"), (3, "دافئ")))
    gv = "".join("<input type=\"checkbox\" name=\"govs\" id=\"g%d\" value=\"%s\"%s><label for=\"g%d\">%s</label>" % (i, esc(x), " checked" if x in govs else "", i, esc(x)) for i, x in enumerate(IQ_PROVINCES))
    chk = lambda k, d=True: " checked" if (c.get(k, d) in (True, "1", 1, "true")) else ""
    form_html = ("<form method=\"post\" action=\"/pages/save\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"page_id\" value=\"%s\">" % (esc(csrf), esc(pid))
        + ("" if pid else "<label>اسم الرابط بالإنجليزي (اختياري)</label><input name=\"hint\" maxlength=\"20\" dir=\"ltr\" placeholder=\"dress\">")
        + "<label>اسم المنتج</label><input name=\"title\" required minlength=\"2\" maxlength=\"80\" value=\"%s\">" % g("title")
        + "<label>اسم المتجر / الشركة</label><input name=\"business\" required minlength=\"2\" maxlength=\"60\" value=\"%s\">" % g("business")
        + "<div class=\"two\"><div><label>السعر (دينار)</label><input name=\"price\" required inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div><div><label>السعر قبل الخصم (اختياري)</label><input name=\"old_price\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div></div>" % (g("price"), g("old_price"))
        + "<label>وصف المنتج (حتى 600 حرف)</label><textarea name=\"desc\" maxlength=\"600\" rows=\"4\" style=\"width:100%%;padding:12px;border-radius:12px\">%s</textarea>" % g("desc")
        + "<label>مميزات (اختياري، حتى 5)</label>" + "".join("<input name=\"b%d\" maxlength=\"100\" value=\"%s\" style=\"margin-bottom:6px\">" % (i + 1, esc(bul[i])) for i in range(5))
        + "<label>ملاحظة التوصيل</label><input name=\"delivery\" maxlength=\"120\" placeholder=\"التوصيل لكل المحافظات خلال 2-4 أيام\" value=\"%s\">" % g("delivery")
        + "<label>رقم واتساب المتجر الظاهر بالصفحة (اختياري)</label><input name=\"phone\" inputmode=\"tel\" dir=\"ltr\" placeholder=\"07XXXXXXXXX\" value=\"%s\">" % g("phone")
        + "<label>نص زر الطلب</label><input name=\"cta\" maxlength=\"30\" value=\"%s\">" % g("cta", "اطلب الآن")
        + "<label>شكل الصفحة</label><div class=\"seg\">%s</div>" % tpls
        + "<label>المحافظات اللي توصّل لها</label><div class=\"seg\">%s</div>" % gv
        + "<label><input type=\"checkbox\" name=\"ask_district\" value=\"1\"%s> اسأل الزبون عن القضاء/المنطقة</label>" % chk("ask_district")
        + "<label><input type=\"checkbox\" name=\"ask_notes\" value=\"1\"%s> خانة ملاحظات للزبون</label>" % chk("ask_notes")
        + px_section(c, tt_accts)
        + "<button>حفظ</button></form>")
    imgs = ""
    if pid:
        slots = []
        have = {int(i["idx"]): i for i in (pg.get("images") or [])}
        for n in range(1, 5):
            if n in have:
                inner = ("<img src=\"/pages/%s/img/%d?v=%s\" alt=\"\" style=\"width:100%%;height:120px;object-fit:cover;border-radius:10px\"><form method=\"post\" action=\"/pages/%s/image/del\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"idx\" value=\"%d\"><button class=\"g\">حذف</button></form>"
                         % (esc(pid), n, esc(have[n].get("size")), esc(pid), esc(csrf), n))
            else: inner = "<div class=\"m\" style=\"height:120px;display:flex;align-items:center;justify-content:center\">فاضية</div>"
            slots.append("<div class=\"lp-slot\">%s<label class=\"b g\" style=\"cursor:pointer;text-align:center\">%s<input type=\"file\" accept=\"image/jpeg,image/png,image/webp\" data-lp-idx=\"%d\" style=\"display:none\"></label></div>" % (inner, "استبدال" if n in have else "رفع صورة", n))
        imgs = ("<div class=\"c\" id=\"lp-up\" data-page=\"%s\" data-csrf=\"%s\"><h2>الصور (1–4)</h2><p class=\"m\">الصورة الأولى هي الرئيسية. تنضغط تلقائياً قبل الرفع. JPG أو PNG أو WebP.%s</p><div class=\"two\">%s</div><p class=\"m\" id=\"lp-msg\"></p></div><script src=\"/static/lp.js\" defer></script>"
                % (esc(pid), esc(csrf), " أول ما ترفع صورة تنشر الصفحة تلقائياً." if auto and (pg or {}).get("status") == "draft" else "", "".join(slots)))
    actions = ""
    if pid:
        actions = "<div class=\"c\"><p><a class=\"b g\" href=\"/pages/%s/preview\" target=\"_blank\">معاينة</a> %s</p></div>" % (esc(pid), ("<form method=\"post\" action=\"/pages/%s/submit\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button>%s</button></form>" % (esc(pid), esc(csrf), "نشر الصفحة" if auto else "إرسال للمراجعة")) if (pg.get("status") in ("draft", "rejected", "disabled")) else "<span class=\"m\">الحالة: %s</span>" % esc(LP_STAT.get(pg.get("status"), ("", ""))[0]))
        if pg.get("status") == "rejected" and pg.get("reject_reason"): actions = "<div class=\"c\"><p class=\"e\">سبب الرفض: %s</p></div>" % esc(pg.get("reject_reason")) + actions
    body = "<div class=\"c\"><h1>%s</h1>%s%s</div>%s%s%s<p><a href=\"/pages\">‹ صفحاتي</a></p>" % ("تعديل الصفحة" if pid else "صفحة جديدة", _note(note) if not isinstance(note, tuple) else "", "" if pid else ("<p class=\"m\">احفظ المعلومات أول، وبعدها ترفع صورة وتنشر الصفحة تلقائياً.</p>" if auto else "<p class=\"m\">احفظ المعلومات أول، وبعدها تظهر خانة رفع الصور.</p>"), form_html, imgs, actions)
    return page("صفحة هبوط", body)


ORD_COLS = ("التاريخ", "المنتج", "الاسم", "الهاتف", "المحافظة", "القضاء", "ملاحظات", "الكمية", "الإجمالي (د.ع)", "المصدر", "الحملة", "الحالة")


def bgd(ts):
    """وقت الطلب بتوقيت بغداد (UTC+3) بصيغة YYYY-MM-DD HH:MM."""
    import datetime
    try: d = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00")); return (d.astimezone(datetime.timezone(datetime.timedelta(hours=3)))).strftime("%Y-%m-%d %H:%M")
    except (ValueError, TypeError): return str(ts or "")[:16].replace("T", " ")


def _safe(v):
    """نص من الزبون ← خلية آمنة بإكسل: نشيل التاب/الأسطر، ونمنع بداية =,+,-,@ (حقن صيغ)."""
    t = " ".join(str(v if v is not None else "").replace("\t", " ").replace("\r", " ").replace("\n", " ").split())
    return ("'" + t) if t[:1] in ("=", "+", "-", "@") else t


def order_cells(r, csv=False):
    ph = str(r.get("phone") or ""); ph = (ph if not csv else '="%s"' % ph) if ph.isdigit() else _safe(ph)      # الرقم نص (الصفر الأول ما يضيع بإكسل)؛ مقيّد بالقاعدة 07xxxxxxxxx
    if not csv and ph.isdigit(): ph = "'" + ph
    total = int(r.get("price") or 0) * int(r.get("qty") or 1)
    return [bgd(r.get("created_at")), _safe(" — ".join(x for x in (str(r.get("title") or ""), str(r.get("variant") or "")) if x)), _safe(r.get("name")), ph, _safe(r.get("gov")), _safe(r.get("district")), _safe(r.get("notes")), str(int(r.get("qty") or 1)), str(total),
            _safe(SRC_AR.get(r.get("src"), r.get("src"))), _safe(r.get("campaign")), ORD_STAT.get(r.get("status"), _safe(r.get("status")))]


def orders_csv(rows):
    """ملف CSV يفتح بإكسل بالعربي (UTF-8 مع BOM) + الصفر الأول للهاتف محفوظ + بدون حقن صيغ."""
    import csv, io
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\r\n"); w.writerow(ORD_COLS)
    for r in rows or []: w.writerow(order_cells(r, csv=True))
    return "\ufeff" + buf.getvalue()


def orders_page(csrf, data, f_status="", f_source="", note=""):
    d = data or {}; counts = d.get("counts") or {}; srcs = d.get("sources") or {}
    chips = "".join("<a class=\"b%s\" href=\"/orders?status=%s\">%s (%s)</a> " % ("" if f_status == k else " g", k, esc(v), esc(counts.get(k, 0))) for k, v in ORD_STAT.items())
    schips = "".join("<a class=\"b%s\" href=\"/orders?source=%s\">%s (%s)</a> " % ("" if f_source == k else " g", esc(k), esc(SRC_AR.get(k, k)), esc(n)) for k, n in sorted(srcs.items(), key=lambda x: -x[1]))
    rows = []
    for r in d.get("rows") or []:
        ph = str(r.get("phone") or ""); wa = ("https://wa.me/964" + ph[1:]) if ph.startswith("07") else ""
        total = (int(r.get("price") or 0)) * int(r.get("qty") or 1)
        opts = "".join("<option value=\"%s\"%s>%s</option>" % (k, " selected" if r.get("status") == k else "", esc(v)) for k, v in ORD_STAT.items())
        rows.append("<tr data-tsv=\"%s\"><td><input type=\"checkbox\" class=\"o-sel\" aria-label=\"تحديد\"></td><td>%s</td><td>%s<br><span class=\"m\">%s</span></td><td>%s<br><a href=\"%s\" dir=\"ltr\">%s</a></td><td>%s<br>%s</td><td>%s</td><td>%s × %s<br><b>%s</b></td><td>%s</td><td><form method=\"post\" action=\"/orders/status\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"order_id\" value=\"%s\"><select name=\"status\">%s</select><button class=\"g\">حفظ</button></form><details><summary class=\"m\">🗑 حذف</summary><form method=\"post\" action=\"/orders/delete\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"order_id\" value=\"%s\"><input type=\"hidden\" name=\"confirm\" value=\"1\"><button class=\"no\">تأكيد الحذف النهائي</button></form></details></td></tr>"
                    % (esc("\t".join(order_cells(r))), esc(bgd(r.get("created_at"))), esc(r.get("title")), esc(" · ".join(x for x in (str(r.get("variant") or ""), str(r.get("campaign") or "")) if x)), esc(r.get("name")), esc(wa), esc(ph), esc(r.get("gov")), esc(r.get("district")), esc(r.get("notes")),
                       esc(r.get("qty")), esc(r.get("price")), esc("{:,}".format(total)) + " د.ع", esc(SRC_AR.get(r.get("src"), r.get("src"))), esc(csrf), esc(r.get("order_id")), opts, esc(csrf), esc(r.get("order_id"))))
    qs = "&amp;".join(p for p in (("status=" + esc(f_status)) if f_status else "", ("source=" + esc(f_source)) if f_source else "") if p)
    tools = ("<p class=\"tb\"><label style=\"display:inline-block\"><input type=\"checkbox\" id=\"o-all\"> تحديد الكل</label> <button type=\"button\" id=\"o-copy\" class=\"g\">📋 نسخ <span id=\"o-n\"></span></button> "
             "<a class=\"b g\" href=\"/orders.csv%s\">⬇️ تنزيل Excel</a> <span class=\"m\" id=\"o-msg\"></span></p><p class=\"m\">النسخ يلصق بإكسل أو Google Sheets كأعمدة (بدون تحديد = كل الطلبات الظاهرة). تنزيل Excel يشمل لحد 5000 طلب بنفس الفلتر.</p>" % (("?" + qs) if qs else "")) if rows else ""
    table = ("%s<div style=\"overflow-x:auto\"><table id=\"o-tbl\" data-head=\"%s\"><thead><tr><th></th><th>الوقت</th><th>المنتج</th><th>الزبون</th><th>العنوان</th><th>ملاحظات</th><th>الكمية</th><th>المصدر</th><th>الحالة</th></tr></thead><tbody>%s</tbody></table></div><script src=\"/static/ord.js\" defer></script>"
             % (tools, esc("\t".join(ORD_COLS)), "".join(rows))) if rows else "<p class=\"m\">ما في طلبات بعد.</p>"
    body = ("<div class=\"c\"><h1>📦 الطلبات</h1>%s<p>%s<a class=\"b%s\" href=\"/orders\">الكل</a></p><p class=\"m\">حسب المصدر:</p><p>%s</p></div><div class=\"c\">%s</div><p><a href=\"/pages\">‹ صفحات الهبوط</a> · <a href=\"/\">اللوحة</a></p>"
            % (_note(note), chips, "" if (f_status or f_source) else " g", schips or "<span class=\"m\">لا يوجد</span>", table))
    return page("الطلبات", body)


def admin_pages_page(items, csrf="", auto=False):
    rows = "".join("<tr><td>%s</td><td dir=\"ltr\">%s</td><td>%s</td><td>%s</td><td>%s</td><td><a class=\"b\" href=\"/admin/pages/%s\">فتح</a></td></tr>" % (esc(it.get("title")), esc(it.get("email")), esc(LP_STAT.get(it.get("status"), (it.get("status"), ""))[0]), esc(it.get("images")), esc(it.get("orders")), esc(it.get("page_id"))) for it in items or [])
    return page("مراجعة الصفحات", "<div class=\"c\"><h1>📄 مراجعة صفحات الهبوط</h1>%s<div style=\"overflow-x:auto\"><table><thead><tr><th>المنتج</th><th>العميل</th><th>الحالة</th><th>صور</th><th>طلبات</th><th></th></tr></thead><tbody>%s</tbody></table></div><p><a href=\"/admin\">‹ لوحة المالك</a></p></div>" % (("<p class=\"m\">نشر مباشر: العميل ينشر صفحته بنفسه بدون موافقتك. «مسودة» = حفظها ولسا ما رفع صورة (أو صفحة مرفوضة/موقوفة). تقدر توقف أي صفحة.</p>" if auto else "<p class=\"m\">المعلّقة أولاً. افتح الصفحة، عاين، ثم وافق أو ارفض بسبب.</p>"), rows or "<tr><td colspan=\"6\" class=\"m\">لا صفحات.</td></tr>"))


def admin_page_view(pg, csrf, base="", note=""):
    c = (pg or {}).get("content") or {}; pid = esc(pg.get("page_id"))
    kv = [("المنتج", c.get("title")), ("المتجر", c.get("business")), ("العميل", pg.get("email")), ("السعر", "%s (قبل: %s)" % (c.get("price"), c.get("old_price") or "-")), ("الحالة", LP_STAT.get(pg.get("status"), (pg.get("status"), ""))[0]), ("الوصف", c.get("desc")),
          ("المميزات", " · ".join(c.get("bullets") or [])), ("التوصيل", c.get("delivery")), ("هاتف المتجر", c.get("phone") or "-"), ("المحافظات", "، ".join(c.get("govs") or [])), ("الصور", len(pg.get("images") or [])), ("الرابط", ("%s/%s" % (base.rstrip("/"), pg.get("slug"))) if base else pg.get("slug"))]
    det = "<table>%s</table>" % "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), esc(v)) for k, v in kv)
    forms = ("<form method=\"post\" action=\"/admin/pages/decide\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"page_id\" value=\"%s\"><button name=\"action\" value=\"approve\">✅ موافقة ونشر</button></form>"
             "<form method=\"post\" action=\"/admin/pages/decide\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"page_id\" value=\"%s\"><label>سبب الرفض / الإيقاف</label><input name=\"reason\" maxlength=\"200\"><button class=\"g\" name=\"action\" value=\"reject\">رفض</button> <button class=\"g\" name=\"action\" value=\"disable\">إيقاف</button></form>") % (esc(csrf), pid, esc(csrf), pid)
    return page("مراجعة صفحة", "<div class=\"c\"><h1>مراجعة صفحة</h1>%s%s<p><a class=\"b g\" href=\"/admin/pages/%s/preview\" target=\"_blank\">معاينة الصفحة</a></p>%s<p><a href=\"/admin/pages\">‹ القائمة</a></p></div>" % (_note(note), det, pid, forms))
