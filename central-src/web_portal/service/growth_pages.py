# -*- coding: utf-8 -*-
"""صفحات الفحص الإعلاني المجاني (v84a): نموذج الفحص، تقرير صاحب التحليل، التقرير العام القابل للمشاركة. HTML فقط بدون سكربت inline (CSP)."""
import urllib.parse

from . import growth_analyze as ga, pages
from .pages import esc, msg, page

CSS = ("<style>.gp{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:.4rem 0}.pl{position:relative;display:block}.pl input{position:absolute;opacity:0;inset:0}"
       ".pl span{display:flex;gap:8px;align-items:center;border:1px solid rgba(255,255,255,.18);padding:12px;border-radius:12px;cursor:pointer}.pl span svg{width:26px;height:26px;flex:none}"
       ".pl input:checked+span{border-color:var(--pink);background:rgba(232,62,170,.16)}.pl input:focus-visible+span{outline:2px solid #2585E8}"
       ".gn{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:.6rem 0}.gn div{border:1px solid rgba(255,255,255,.14);border-radius:12px;padding:10px;text-align:center}.gn b{display:block;font-size:1.15rem}.gn small{opacity:.75}"
       ".vd{display:inline-block;padding:6px 14px;border-radius:999px;font-weight:700;margin:.2rem 0}.vd.strong{background:#16A879}.vd.ok{background:#2585E8}.vd.weak{background:#E34B59}.vd.learning{background:#7438C8}.vd.nobench,.vd.nodata{background:#56607f}"
       ".gl{margin:.3rem 0;padding-inline-start:1.2rem}.gl li{margin:.35rem 0;line-height:1.7}.gs{border-inline-start:3px solid #16A879;padding-inline-start:.6rem}.gw{border-inline-start:3px solid #E34B59;padding-inline-start:.6rem}"
       ".gm{border-inline-start:3px solid #56607f;padding-inline-start:.6rem;opacity:.9}.gt{border:1px dashed var(--pink);border-radius:12px;padding:12px;margin:.6rem 0}.sh{display:flex;flex-wrap:wrap;gap:8px;margin:.6rem 0}"
       ".sh a,.sh button{flex:1 1 140px;text-align:center;margin:0}.lk{direction:ltr;text-align:left;width:100%}</style>")
VCLS = {"strong": "strong", "ok": "ok", "weak": "weak", "learning": "learning", "nobench": "nobench", "nodata": "nodata"}
ERR = {"platform": "اختر المنصة.", "objective": "اختر هدف الحملة.", "currency": "اختر العملة (دينار أو دولار).", "spend": "اكتب الميزانية المصروفة كرقم أكبر من صفر.", "days": "مدة الحملة لازم تكون بالأيام (1 إلى 365).",
       "rate_limited": "وصلت للحد المجاني لفحوصات اليوم. أنشئ حساباً مجانياً وكمّل، أو جرّب بكرة.", "growth_busy": "الفحص مشغول حالياً بسبب الضغط. جرّب بعد شوي.", "growth_off": "الفحص المجاني غير متاح حالياً.", "bad": "تأكد من الأرقام وحاول من جديد."}
FIELDS = (("impressions", "مرات الظهور (Impressions)"), ("clicks", "النقرات"), ("visits", "الزيارات لصفحتك/موقعك"), ("messages", "عدد الرسائل"), ("views", "المشاهدات"), ("leads", "العملاء المحتملين"), ("sales", "المبيعات الفعلية (إذا تعرفها)"))
PLAT_LOGO = {"tiktok": "tiktok", "facebook": "meta", "instagram": "instagram", "snapchat": "snapchat"}


def err_text(code):
    c = str(code or ""); return ERR.get(c) or ("اكتب %s كرقم صحيح (بدون فواصل غريبة)." % ga.COUNT_AR.get(c.split(":", 1)[1], "القيمة") if c.startswith("number:") else (ERR["bad"] if c else ""))


def form_page(csrf, error="", v=None):
    v = v or {}; val = lambda k: esc(v.get(k, ""))
    plats = "".join("<label class=\"pl\"><input type=\"radio\" name=\"platform\" value=\"%s\" required%s><span>%s %s</span></label>" % (k, " checked" if v.get("platform") == k else "", pages.LOGO.get(PLAT_LOGO[k], ""), esc(n)) for k, n in ga.PLATFORMS.items())
    objs = "".join("<option value=\"%s\"%s>%s</option>" % (k, " selected" if v.get("objective") == k else "", esc(n)) for k, n in ga.OBJECTIVES.items())
    cur = lambda c: " selected" if v.get("currency", "USD") == c else ""
    nums = "".join("<label>%s <small>(اختياري)</small></label><input name=\"%s\" inputmode=\"numeric\" dir=\"ltr\" maxlength=\"14\" value=\"%s\">" % (esc(n), k, val(k)) for k, n in FIELDS)
    body = (CSS + "<div class=\"c\"><h1>افحص إعلانك مجاناً بالذكاء الاصطناعي</h1><p class=\"m\">دخّل أرقام حملتك وخذ تقريراً بالعربي: التقييم، نقاط القوة والضعف، وشنو تسوي بعدها. بدون حساب وبدون اسم أو هاتف.</p>%s"
            "<form method=\"post\" action=\"/check\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">"
            "<label>1) المنصة</label><div class=\"gp\">%s</div>"
            "<label>2) هدف الحملة</label><select name=\"objective\" required>%s</select>"
            "<label>3) الميزانية المصروفة</label><div style=\"display:flex;gap:8px\"><input name=\"spend\" inputmode=\"decimal\" dir=\"ltr\" required maxlength=\"14\" value=\"%s\" placeholder=\"مثال: 25000 أو 20\" style=\"flex:2\">"
            "<select name=\"currency\" style=\"flex:1\"><option value=\"USD\"%s>دولار $</option><option value=\"IQD\"%s>دينار د.ع</option></select></div>"
            "<label>4) مدة الحملة بالأيام <small>(اختياري)</small></label><input name=\"days\" inputmode=\"numeric\" dir=\"ltr\" maxlength=\"3\" value=\"%s\">"
            "<p class=\"m\" style=\"margin:.8rem 0 0\">5) الأرقام المتوفرة عندك، دخّل اللي تعرفه فقط. كل ما زادت الأرقام زاد التحليل دقة:</p>%s"
            "<div class=\"hp\" aria-hidden=\"true\"><input name=\"hp_field\" tabindex=\"-1\" autocomplete=\"off\"></div>"
            "<button>حلّل إعلاني</button></form>"
            "<p class=\"m\" style=\"margin-top:.8rem\">ملاحظة: قراءة لقطة الشاشة (صورة النتائج) غير متاحة حالياً، دخّل الأرقام يدوياً. نحلل بالأرقام اللي تكتبها فقط ولا نخترع شي.</p></div>"
            % (msg("e", error), esc(csrf), plats, objs, val("spend"), cur("USD"), cur("IQD"), val("days"), nums))
    return page("افحص إعلانك مجاناً", body, public=True)


def _rep_body(rep, public):
    v = rep["verdict"]; rows = "".join("<div><b>%s</b><small>%s</small></div>" % (esc(val), esc(lab)) for lab, val in rep["rows"])
    li = lambda xs, cls, title: ("<div class=\"c %s\"><b>%s</b><ul class=\"gl\">%s</ul></div>" % (cls, title, "".join("<li>%s</li>" % esc(x) for x in xs))) if xs else ""
    head = "<div class=\"c\"><div class=\"m\">%s · %s</div><h1>%s</h1><span class=\"vd %s\">%s %s</span><p>%s</p><p class=\"m\">%s</p>%s</div>" % (
        esc(rep["plat_ar"]), esc(rep["obj_ar"]), esc("تحليل إعلان " + rep["plat_ar"]), VCLS.get(v["key"], "nodata"), v["emoji"], esc("التقييم: " + v["label"]), esc(rep["headline"]), esc(v["why"]), ("<div class=\"gn\">%s</div>" % rows) if rows else "")
    return (head + li(rep["strengths"], "gs", "👍 نقاط القوة") + li(rep["weaknesses"], "gw", "⚠️ نقاط الضعف") + li(rep["errors"], "gw", "🔎 أخطاء محتملة (احتمالات مو تأكيد)")
            + "<div class=\"c\"><b>💡 اقتراحات عملية</b><ol class=\"gl\">%s</ol><div class=\"gt\"><b>🧪 اختبار جديد تجربه:</b><br>%s</div></div>" % ("".join("<li>%s</li>" % esc(x) for x in rep["suggestions"]), esc(rep["test_idea"]))
            + li(rep["missing"], "gm", "ℹ️ بيانات ناقصة (وضّحناها بدل ما نخمّن)") + "<div class=\"c\"><p class=\"m\">%s</p></div>" % esc(rep["disclaimer"]))


def cta_block(public=False):
    return ("<div class=\"c\" style=\"text-align:center\"><h2>هذا تحليل أولي لإعلانك</h2><p>مع Mohammed AI تقدر تنشئ حملاتك وتديرها وتتابع نتائجها من مكان واحد باستخدام موظف ذكي.</p>"
            "<a class=\"b\" data-ev=\"cta_signup\" style=\"%s\" href=\"/signup\">✨ أنشئ حساباً مجانياً</a>"
            "<a class=\"b g\" data-ev=\"cta_plans\" style=\"%s\" href=\"/check/plans\">💎 شاهد الباقات</a>"
            "<a class=\"b g\" style=\"%s\" href=\"/login\">🚀 ابدأ استخدام Mohammed AI</a></div>" % (pages.BIG, pages.BIG, pages.BIG))


def _ai_block(r):
    st = r.get("ai_status")
    if st == "done" and r.get("ai_text"): return "<div class=\"c\"><b>🤖 رأي الموظف الذكي</b><p>%s</p></div>" % esc(r["ai_text"])
    if st in ("pending", "processing") and int(r.get("age_s") or 0) < 150: return "<div class=\"c\"><b>🤖 رأي الموظف الذكي</b><p class=\"m\">جاري كتابة التحليل الذكي… الصفحة تتحدّث لحالها.</p><span class=\"dots\"><i></i><i></i><i></i></span></div>"
    if st in ("pending", "processing", "capped", "failed"): return "<div class=\"c\"><p class=\"m\">التحليل الذكي الإضافي مو متاح الحين، وهذا تقريرك الكامل بالأرقام اللي دخلتها.</p></div>"
    return ""


def _share_block(r, tok_share, base, csrf, tok):
    if not r.get("reports_on"): return ""
    link = "%s/r/%s" % (base, tok_share); enc = urllib.parse.quote(link, safe="")
    wa = "https://wa.me/?text=" + urllib.parse.quote("شفت تحليل إعلاني بالذكاء الاصطناعي من Mohammed AI: " + link, safe="")
    png = ("<a class=\"b g\" data-ev=\"png_click\" href=\"/r/%s.png\" download=\"mohammed-ai-report.png\">⬇️ تحميل الصورة</a>" % esc(tok_share)) if r.get("png_status") == "done" else "<span class=\"m\" style=\"flex:1 1 140px\">⏳ بطاقة الصورة قيد التجهيز…</span>"
    return ("<div class=\"c\"><b>📤 شارك التقرير</b><p class=\"m\">الرابط العام يعرض النسب والتوصيات فقط، بدون اسمك وبدون ميزانيتك إلا إذا فعّلت الخيار تحت.</p>"
            "<input class=\"lk\" readonly value=\"%s\" aria-label=\"رابط التقرير\"><div class=\"sh\"><button type=\"button\" data-copy=\"%s\" data-ev=\"copy_click\">📋 نسخ الرابط</button>"
            "<a class=\"b\" target=\"_blank\" rel=\"noopener noreferrer\" data-ev=\"share_click\" href=\"%s\">WhatsApp</a>"
            "<a class=\"b g\" target=\"_blank\" rel=\"noopener noreferrer\" data-ev=\"share_click\" href=\"https://www.facebook.com/sharer/sharer.php?u=%s\">Facebook</a>%s"
            "<button type=\"button\" class=\"g\" data-print=\"1\">🖨️ طباعة / PDF</button></div>"
            "<form method=\"post\" action=\"/check/%s/share\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><label style=\"display:flex;gap:8px;align-items:center\"><input type=\"checkbox\" name=\"show\" value=\"1\"%s style=\"width:auto\"> أظهر الميزانية والأعداد بالرابط العام</label><button class=\"g\">حفظ الخيار</button></form></div>"
            % (esc(link), esc(link), esc(wa), enc, png, esc(tok), esc(csrf), " checked" if r.get("show_nums") else ""))


def report_page(r, tok, tok_share, base, csrf):
    refresh = r.get("ai_status") in ("pending", "processing") and int(r.get("age_s") or 0) < 150 or (r.get("reports_on") and r.get("png_status") == "pending" and int(r.get("age_s") or 0) < 150)
    body = (CSS + "<div id=\"gr\" data-csrf=\"%s\"></div>" % esc(csrf) + _rep_body(r["result"], False) + _ai_block(r) + cta_block() + _share_block(r, tok_share, base, csrf, tok)
            + "<div class=\"c\" style=\"text-align:center\"><a class=\"b g\" href=\"/check\">🔁 افحص إعلان ثاني</a></div><script src=\"/static/growth.js\" defer></script>")
    h = page("تقرير فحص إعلانك", body)
    return h.replace("<head>", "<head><meta http-equiv=\"refresh\" content=\"4\">", 1) if refresh else h


def public_page(r, tok_share, base, csrf):
    img = ("%s/r/%s.png" % (base, tok_share)) if r.get("png_status") == "done" else "%s/icons/icon-512.png" % base
    title = "تحليل إعلان %s: %s" % (r["result"]["plat_ar"], r["result"]["verdict"]["label"]); desc = r["result"]["headline"] + " · Mohammed AI"
    body = (CSS + "<div id=\"gr\" data-csrf=\"%s\"></div><div class=\"c\" style=\"text-align:center\"><b>Mohammed AI</b><br><span class=\"m\">تقرير فحص إعلاني بالذكاء الاصطناعي · %s</span></div>" % (esc(csrf), esc(str(r.get("created_at") or "")[:10]))
            + _rep_body(r["result"], True) + (("<div class=\"c\"><b>🤖 رأي الموظف الذكي</b><p>%s</p></div>" % esc(r["ai_text"])) if r.get("ai_text") else "")
            + "<div class=\"c\" style=\"text-align:center\"><h2>افحص إعلانك أنت مجاناً</h2><p>دخّل أرقام حملتك وخذ تقريرك بالعربي خلال دقيقة.</p><a class=\"b\" data-ev=\"cta_signup\" style=\"%s\" href=\"/check\">🔍 افحص إعلانك مجاناً</a>"
              "<a class=\"b g\" data-ev=\"cta_signup\" style=\"%s\" href=\"/signup\">✨ أنشئ حساباً مجانياً</a></div><script src=\"/static/growth.js\" defer></script>" % (pages.BIG, pages.BIG))
    og = ("<meta name=\"robots\" content=\"noindex,nofollow\"><meta property=\"og:type\" content=\"article\"><meta property=\"og:locale\" content=\"ar_AR\"><meta property=\"og:title\" content=\"%s\"><meta property=\"og:description\" content=\"%s\"><meta property=\"og:image\" content=\"%s\"><meta name=\"twitter:card\" content=\"summary_large_image\">"
          % (esc(title), esc(desc), esc(img)))
    h = page(title, body)
    return h.replace("<meta name=\"robots\" content=\"noindex,nofollow\">", og, 1)


def plans_public():
    return pages.plans_page("", "")


def not_found():
    return pages.message_page("غير موجود", "هذا الرابط غير صحيح أو انتهت صلاحيته.")


def landing_cta():
    """زر للصفحة الرئيسية للضيف (يظهر فقط والفحص المجاني مفعّل)."""
    return ("<div class=\"c\" style=\"text-align:center\"><h2>🔍 افحص إعلانك مجاناً بالذكاء الاصطناعي</h2><p class=\"m\">دخّل أرقام حملتك وخذ تقريراً بالعربي خلال دقيقة، بدون حساب.</p>"
            "<a class=\"b\" style=\"%s\" href=\"/check\">افحص إعلانك الآن</a></div>" % pages.BIG)


# ---------- لوحة المالك: مركز النمو (Growth Control Center) ----------
REF_NUMS = (("ref_days", "أيام اشتراك مجانية لصاحب الدعوة", "0-365"), ("ref_credit_usd", "رصيد إعلاني مستحق بالدولار (يُنفَّذ يدوياً)", "0-1000"), ("ref_discount_pct", "خصم تجديد % (يُطبَّق يدوياً)", "0-100"),
            ("ref_hold_days", "أيام انتظار بعد أول اشتراك مدفوع قبل التأهل", "0-90"), ("ref_per_ip_day", "تسجيلات بالإحالة لكل زائر باليوم", "1-50"), ("ref_max_per_user", "أقصى إحالات لكل مشترك", "1-10000"))
FLAGS = (("analyzer_on", "الفحص الإعلاني المجاني"), ("reports_on", "الروابط العامة وبطاقة الصورة"), ("ai_on", "سردية الذكاء الاصطناعي"), ("referrals_on", "نظام الإحالات (v84b)"), ("digest_on", "ملخص الموظف اليومي (v84d)"))
NUMS = (("free_per_day", "فحوصات مجانية لكل زائر باليوم", "1-50"), ("global_per_day", "سقف كل الزوار باليوم", "10-20000"), ("ai_per_day", "سقف استدعاءات الذكاء الاصطناعي باليوم", "0-5000"),
        ("ai_per_hour", "سقف استدعاءات الذكاء الاصطناعي بالساعة", "0-1000"), ("ai_cost_usd", "تكلفة تقديرية للاستدعاء بالدولار (تضبطها أنت)", "0-10"))
ADM_MSG = {"ok": ("o", "انحفظ."), "state": ("e", "هذي المكافأة تغيّرت حالتها (حدّث الصفحة)."), "bad": ("e", "قيمة غير صحيحة أو خارج الحد."), "err": ("e", "تعذّر الحفظ، حاول من جديد.")}


def bars(daily, w=560, h=120):
    """رسم أعمدة SVG بسيط (آخر 14 يوم): زوار الفحص (بنفسجي) ومكتملة (وردي). بدون مكتبة."""
    if not daily: return ""
    mx = max([1] + [max(int(d.get("views") or 0), int(d.get("done") or 0)) for d in daily]); n = len(daily); bw = w / n; out = []
    for i, d in enumerate(daily):
        v, k = int(d.get("views") or 0), int(d.get("done") or 0); x = i * bw
        out.append("<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" fill=\"#7438C8\"/><rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" fill=\"#E83EAA\"/><text x=\"%.1f\" y=\"%d\" font-size=\"9\" fill=\"#9aa3c7\" text-anchor=\"middle\">%s</text>"
                   % (x + 2, h - 14 - v / mx * (h - 24), bw / 2 - 3, v / mx * (h - 24), x + bw / 2 + 1, h - 14 - k / mx * (h - 24), bw / 2 - 3, k / mx * (h - 24), x + bw / 2, h - 2, esc(str(d.get("d", ""))[8:10])))
    return "<div class=\"chart\"><svg viewBox=\"0 0 %d %d\" role=\"img\" aria-label=\"زوار وفحوصات آخر 14 يوم\" style=\"width:100%%;height:auto\">%s</svg></div>" % (w, h, "".join(out))


def admin_page(csrf, ov, m=""):
    cfg = ov.get("cfg") or {}; ev = ov.get("events_7d") or {}
    flag = lambda k, n: ("<form method=\"post\" action=\"/admin/growth/set\" style=\"display:flex;gap:8px;align-items:center;margin:.4rem 0\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"key\" value=\"%s\">"
                         "<span style=\"flex:1\">%s <span class=\"chip %s\">%s</span></span><input type=\"hidden\" name=\"val\" value=\"%s\"><button class=\"%s\">%s</button></form>"
                         % (esc(csrf), k, esc(n), "ok" if cfg.get(k) else "off", "شغّال" if cfg.get(k) else "مطفي", "false" if cfg.get(k) else "true", "g" if cfg.get(k) else "", "إيقاف" if cfg.get(k) else "تشغيل"))
    num = lambda k, n, rng: ("<form method=\"post\" action=\"/admin/growth/set\" style=\"display:flex;gap:8px;align-items:center;margin:.4rem 0\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"key\" value=\"%s\">"
                             "<span style=\"flex:1\">%s <small class=\"m\">(%s)</small></span><input name=\"val\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\" style=\"width:90px\"><button class=\"g\">حفظ</button></form>" % (esc(csrf), k, esc(n), rng, esc(cfg.get(k, ""))))
    tile = lambda lab, val: "<div><b>%s</b><small>%s</small></div>" % (esc(val), esc(lab))
    done, views = int(ev.get("check_done") or 0), int(ev.get("check_view") or 0); calls = int(ov.get("ai_calls_30d") or 0); cost = round(calls * float(cfg.get("ai_cost_usd") or 0), 2)
    rate = ("%.0f%%" % (done / views * 100)) if views else "—"
    tiles = "".join((tile("فحوصات 7 أيام", ov.get("checks_7d", 0)), tile("فحوصات 30 يوم", ov.get("checks_30d", 0)), tile("زوار صفحة الفحص (7 أيام)", ov.get("visitors_7d", 0)), tile("من فتح الفحص إلى أكمل", rate),
                     tile("زيارات الرئيسية (7 أيام)", ev.get("landing_view", 0)), tile("ضغطات «أنشئ حساب»", ev.get("cta_signup", 0)), tile("مشاركات (واتساب/فيسبوك)", ev.get("share_click", 0)), tile("نسخ الرابط", ev.get("copy_click", 0)),
                     tile("فتح تقرير من رابط", ev.get("report_view", 0)), tile("سردية AI مكتملة (7 أيام)", ov.get("ai_done_7d", 0)), tile("AI محجوب بالسقف", ov.get("ai_capped_7d", 0)), tile("AI فشل", ov.get("ai_failed_7d", 0)),
                     tile("استدعاءات AI (30 يوم)", calls), tile("تكلفة AI التقديرية (30 يوم)", "%s$" % cost)))
    aud = "".join("<tr><td>%s</td><td>%s</td></tr>" % (esc(str(a.get("at", ""))[:16]), esc(a.get("action"))) for a in (ov.get("audit") or [])[:10])
    k, t = ADM_MSG.get(m, ("", ""))
    body = (CSS + "<div class=\"c\"><h1>📈 مركز النمو</h1>%s<p class=\"m\">كل الميزات مطفية افتراضياً. الإيقاف يخفي الصفحات العامة فوراً بدون restart.</p>%s</div>" % (msg(k, t) if k else "", "".join(flag(a, b) for a, b in FLAGS))
            + "<div class=\"c\"><b>الحدود</b>%s<p class=\"m\">تكلفة الذكاء الاصطناعي تقديرية: سجل Broker ما يقيس الدولار، فنضرب عدد الاستدعاءات بالسعر اللي تضبطه.</p></div>" % "".join(num(a, b, c) for a, b, c in NUMS)
            + "<div class=\"c\"><b>الأرقام</b><div class=\"gn\">%s</div>%s<p class=\"m\">بنفسجي: زوار صفحة الفحص · وردي: فحوصات مكتملة (آخر 14 يوم). التسجيل والاشتراك الناتج عن الفحص يظهر بمرحلة v84c.</p></div>" % (tiles, bars(ov.get("daily") or []))
            + stats_block(ov.get("stats"))
            + ref_admin_block(csrf, ov, cfg)
            + "<div class=\"c\"><b>آخر العمليات (تدقيق)</b><table>%s</table><p><a href=\"/admin\">⬅ لوحة الإدارة</a></p></div>" % (aud or "<tr><td class=\"m\">ما في عمليات بعد</td></tr>"))
    return page("مركز النمو", body)


# ---------- الإحالات (v84b) ----------
ATTR_AR = {"registered": "سجّل", "qualified": "اشترك (مؤهلة)"}
RW_AR = {"pending": "مستحقة، بانتظار موافقة الإدارة", "approved": "موافَق عليها، قيد التنفيذ", "granted": "انصرفت ✅", "rejected": "ملغاة"}
REJ_AR = {"ip_limit": "حد الجهاز/اليوم", "user_cap": "حد المشترك", "self": "إحالة ذاتية", "same_tenant": "نفس الحساب", "same_phone": "نفس الهاتف"}


def _rule_txt(rule):
    parts = []
    if rule.get("days"): parts.append("%s يوم اشتراك مجاني" % rule["days"])
    if rule.get("credit_usd") and float(rule["credit_usd"]) > 0: parts.append("رصيد إعلاني %s$" % rule["credit_usd"])
    if rule.get("discount_pct"): parts.append("خصم %s%% على التجديد" % rule["discount_pct"])
    return " + ".join(parts)


def check_card():
    return ("<a class=\"c\" href=\"/check\" style=\"display:block;text-decoration:none;color:inherit\"><div style=\"display:flex;gap:12px;align-items:center\"><span style=\"font-size:2rem\">🔍</span>"
            "<div><b>اختبر حملتك: ناجحة أم فاشلة؟</b><br><span class=\"m\">دخّل أرقام حملتك ونقيّمها لك بالأرقام</span></div></div></a>")


def ref_card():
    return ("<a class=\"c\" href=\"/referrals\" style=\"display:block;text-decoration:none;color:inherit\"><div style=\"display:flex;gap:12px;align-items:center\"><span style=\"font-size:2rem\">🎁</span>"
            "<div><b>ادعُ أصدقاءك واكسب مكافأة</b><br><span class=\"m\">رابطك الخاص + متابعة دعواتك</span></div></div></a>")


def referrals_page(d, link):
    rule = d.get("rule") or {}; rt = _rule_txt(rule)
    howto = ("المكافأة لكل صديق: <b>%s</b>. تُستحق بعد ما يشترك صديقك اشتراكاً مدفوعاً ويمر %s يوم، وتنصرف بعد موافقة الإدارة." % (esc(rt), esc(rule.get("hold_days", 0)))) if rt else "نظام الدعوات شغّال، لكن المكافأة لسا ما انحددت من الإدارة. دعواتك تنسجّل وتنحسب."
    tile = lambda lab, v: "<div><b>%s</b><small>%s</small></div>" % (esc(v), esc(lab))
    box = ("<input class=\"lk\" readonly value=\"%s\" aria-label=\"رابط الدعوة\"><div class=\"sh\"><button type=\"button\" data-copy=\"%s\">📋 نسخ الرابط</button>"
           "<a class=\"b\" target=\"_blank\" rel=\"noopener noreferrer\" href=\"https://wa.me/?text=%s\">WhatsApp</a></div>" % (esc(link), esc(link), urllib.parse.quote("جرّب Mohammed AI لإدارة حملاتك الإعلانية بمكان واحد: " + link, safe=""))) if link else "<p class=\"m\">رابطك قيد الإنشاء، حدّث الصفحة.</p>"
    rw = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (esc(str(r.get("at", ""))[:10]), esc(" + ".join(x for x in (("%s يوم" % r["days"]) if r.get("days") else "", ("%s$ رصيد" % r["credit_usd"]) if float(r.get("credit_usd") or 0) > 0 else "", ("خصم %s%%" % r["discount_pct"]) if r.get("discount_pct") else "") if x)), esc(RW_AR.get(r.get("status"), r.get("status")))) for r in (d.get("rewards") or []))
    hs = "".join("<tr><td>مدعو #%s</td><td>%s</td><td>%s</td></tr>" % (esc(h.get("n")), esc(str(h.get("at", ""))[:10]), esc(ATTR_AR.get(h.get("status"), h.get("status")))) for h in (d.get("history") or [])[:30])
    body = (CSS + "<div id=\"gr\" data-csrf=\"%s\"></div><div class=\"c\"><h1>🎁 ادعُ أصدقاءك</h1><p class=\"m\">%s</p>%s</div>" % (esc(pages.CTX.csrf or ""), howto, box)
            + "<div class=\"c\"><b>دعواتك</b><div class=\"gn\">%s</div><p class=\"m\">ما نعرض هوية المدعوين، فقط عددهم وحالتهم.</p></div>" % "".join((tile("سجّلوا", d.get("registered", 0)), tile("اشتركوا ومؤهلين", d.get("qualified", 0)), tile("مكافآت قيد المعالجة", d.get("pending", 0)), tile("مكافآت انصرفت", d.get("granted", 0))))
            + (("<div class=\"c\"><b>مكافآتك</b><table>%s</table></div>" % rw) if rw else "") + (("<div class=\"c\"><b>سجل الدعوات</b><table>%s</table></div>" % hs) if hs else "")
            + "<div class=\"c\"><p class=\"m\">لا تُحتسب الإحالة إذا كان الحساب نفسه أو نفس رقم الهاتف أو تجاوز الحد المسموح. القرار النهائي للإدارة.</p></div><script src=\"/static/growth.js\" defer></script>")
    return page("ادعُ أصدقاءك", body)


def ref_admin_block(csrf, ov, cfg):
    r = ov.get("ref")
    if r is None: return ""
    num = lambda k, n, rng: ("<form method=\"post\" action=\"/admin/growth/set\" style=\"display:flex;gap:8px;align-items:center;margin:.4rem 0\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"key\" value=\"%s\">"
                             "<span style=\"flex:1\">%s <small class=\"m\">(%s)</small></span><input name=\"val\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\" style=\"width:90px\"><button class=\"g\">حفظ</button></form>" % (esc(csrf), k, esc(n), rng, esc(cfg.get(k, ""))))
    st = lambda d, k: d.get(k, 0)
    tiles = "".join("<div><b>%s</b><small>%s</small></div>" % (esc(v), esc(l)) for l, v in (("سجّلوا (30 يوم)", st(r["attr"], "registered") + st(r["attr"], "qualified")), ("تأهلوا", st(r["attr"], "qualified")), ("مرفوضة تلقائياً", st(r["attr"], "rejected")),
                                                                                           ("مكافآت مستحقة", st(r["rewards"], "pending")), ("موافَق عليها", st(r["rewards"], "approved")), ("انصرفت", st(r["rewards"], "granted"))))
    btn = lambda rid, act, label, cls="": ("<form method=\"post\" action=\"/admin/growth/ref\" style=\"display:inline\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"reward_id\" value=\"%s\"><input type=\"hidden\" name=\"action\" value=\"%s\"><button class=\"%s\">%s</button></form>" % (esc(csrf), esc(rid), act, cls, label))
    rows = []
    for q in r.get("queue") or []:
        amt = " + ".join(x for x in (("%s يوم" % q["days"]) if q.get("days") else "", ("%s$ رصيد" % q["credit_usd"]) if float(q.get("credit_usd") or 0) > 0 else "", ("خصم %s%%" % q["discount_pct"]) if q.get("discount_pct") else "") if x)
        flags_ = ("⚠️ " + "، ".join(esc(f_) for f_ in q.get("flags") or [])) if q.get("flags") else ""
        manual = float(q.get("credit_usd") or 0) > 0 or q.get("discount_pct")
        if q["status"] == "pending": acts = btn(q["reward_id"], "approve", "✅ وافق") + " " + btn(q["reward_id"], "reject", "رفض", "g")
        else:
            ps = []
            if manual and not q.get("manual_done"): ps.append(btn(q["reward_id"], "done", "تم تنفيذ الرصيد/الخصم"))
            if q.get("days"): ps.append("<span class=\"m\">الأيام: %s</span>" % ("انطبقت" if q.get("days_applied") else "قيد التطبيق"))
            if not q.get("days_applied"): ps.append(btn(q["reward_id"], "reject", "إلغاء", "g"))
            acts = " ".join(ps)
        rows.append("<tr><td dir=\"ltr\">%s<br><small class=\"m\">← %s</small></td><td>%s<br><small class=\"m\">%s</small></td><td>%s %s</td></tr>" % (esc(q.get("referrer")), esc(q.get("referred") or "—"), esc(amt), flags_ or RW_AR.get(q["status"], ""), acts, ""))
    rej = "، ".join("%s: %s" % (esc(REJ_AR.get(k, k)), esc(v)) for k, v in (r.get("rejected") or {}).items())
    return ("<div class=\"c\" id=\"refs\"><b>🎁 الإحالات</b><p class=\"m\">المكافآت كلها صفر حتى تضبطها. التأهل: المُحال يصير مشتركاً مدفوعاً ويمر عدد أيام الانتظار. كل مكافأة تحتاج موافقتك. الأيام تُنفَّذ تلقائياً بعد موافقتك؛ الرصيد والخصم تنفّذهم أنت (ما في بوابة دفع) وتضغط «تم».</p>%s"
            "<div class=\"gn\">%s</div>%s%s</div>" % ("".join(num(a, b, c) for a, b, c in REF_NUMS), tiles, ("<table>%s</table>" % "".join(rows)) if rows else "<p class=\"m\">ما في مكافآت تنتظر قرارك.</p>", ("<p class=\"m\">مرفوضة (30 يوم): %s</p>" % rej) if rej else ""))


# ---------- القياس (v84c) + ملخص اليوم (v84d) ----------
SRC_AR = {"referral": "الإحالات", "report": "روابط التقارير المشاركة", "check": "الفحص المجاني", "other": "أخرى / مباشر"}


def _pct(a, b): return ("%.1f%%" % (100.0 * a / b)) if b else "—"


def stats_block(st):
    if not st: return ""
    d = st.get("days", 30); vis, su, pd_ = int(st.get("visitors") or 0), int(st.get("signups") or 0), int(st.get("paid") or 0)
    tile = lambda lab, v: "<div><b>%s</b><small>%s</small></div>" % (esc(v), esc(lab))
    tiles = "".join((tile("زوار", vis), tile("فتحوا الفحص", st.get("check_view", 0)), tile("بدأوا الفحص", st.get("check_start", 0)), tile("أكملوا الفحص", st.get("check_done", 0)), tile("مشاركات ونسخ", st.get("shares", 0)),
                     tile("فتحوا تقرير مشارَك", st.get("report_visitors", 0)), tile("ضغطات رابط دعوة", st.get("ref_clicks", 0)), tile("أنشأوا حساباً", su), tile("اشتركوا (مدفوع)", pd_),
                     tile("زائر ← تسجيل", _pct(su, vis)), tile("تسجيل ← مشترك", _pct(pd_, su))))
    src = st.get("sources") or []
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (esc(SRC_AR.get(x.get("src"), x.get("src"))), esc(x.get("signups")), esc(x.get("paid")), esc(_pct(int(x.get("paid") or 0), int(x.get("signups") or 0)))) for x in src)
    top = ""
    if src and int(src[0].get("paid") or 0) > 0: top = "<p>🏆 الأكثر جلباً لمشتركين مدفوعين: <b>%s</b> (%s).</p>" % (esc(SRC_AR.get(src[0]["src"], src[0]["src"])), esc(src[0]["paid"]))
    ret = st.get("retention") or {}; el, ac = int(ret.get("eligible") or 0), int(ret.get("active") or 0)
    rtxt = ("الاحتفاظ بعد 30 يوم من أول اشتراك: <b>%s</b> (%d من %d)." % (_pct(ac, el), ac, el)) if el else "الاحتفاظ بعد 30 يوم: ما في بيانات كافية بعد (يحتاج اشتراكات عمرها 30 يوم على الأقل)."
    nav = " ".join("<a class=\"b %s\" style=\"padding:6px 12px\" href=\"/admin/growth?d=%d#stats\">%d يوم</a>" % ("" if n == d else "g", n, n) for n in (7, 30, 90))
    return ("<div class=\"c\" id=\"stats\"><b>📊 القياس والتحويل (آخر %s يوم)</b><p>%s</p><div class=\"gn\">%s</div>%s%s<p class=\"m\">%s</p>"
            "<p class=\"m\">«اشترك» = أنت فعّلت اشتراكه (الدفع يدوي). المصدر يُصنَّف بالأولوية: إحالة ثم تقرير مشارَك ثم الفحص ثم غيره. بدون أي بيانات شخصية: معرّف زائر عشوائي فقط.</p></div>" % (esc(d), nav, tiles, top, ("<table><tr><th>المصدر</th><th>تسجيلات</th><th>اشتراكات</th><th>التحويل</th></tr>%s</table>" % rows) if rows else "<p class=\"m\">ما في تسجيلات بعد بالفترة هذي.</p>", rtxt))


def digest_card(d):
    tile = lambda lab, v: "<div><b>%s</b><small>%s</small></div>" % (esc(v), esc(lab))
    tiles = "".join((tile("حملات شغّالة", d.get("campaigns", 0)), tile("الصرف الكلي", ("$%s" % d["spend_total"]) if d.get("spend_total") is not None else "—"), tile("النتائج", d.get("results_total") if d.get("results_total") is not None else "—"),
                     tile("صرف منذ آخر مقارنة", ("$%s" % d["spend_delta"]) if d.get("spend_delta") is not None else "—")))
    li = lambda xs: "<ul class=\"gl\">%s</ul>" % "".join("<li>%s</li>" % esc(x) for x in xs)
    notes = []
    if d.get("review"): notes.append("⚠️ تحتاج مراجعة: " + "، ".join(x["name"] for x in d["review"][:5]))
    for c in d.get("cost_up") or []: notes.append("📈 ارتفعت تكلفة «%s» من $%s إلى $%s" % (c["name"], round(c["was"], 2), round(c["now"], 2)))
    for c in d.get("stalled") or []: notes.append("⏸ «%s» صرفت $%s بدون نتائج جديدة" % (c["name"], c["spend"]))
    if not d.get("compared"): notes.append("ما عندي تقرير من قبل 24 ساعة للمقارنة، فما أحكم على الاتجاه الحين.")
    return ("<div class=\"c\" style=\"border-inline-start:3px solid #7438C8\"><b>🤖 ملخص اليوم من الموظف الذكي</b><p>%s</p><div class=\"gn\">%s</div>%s<b>💡 اقتراحاتي</b>%s<p class=\"m\">🧪 فكرة اختبار: %s</p>"
            "<p class=\"m\">آخر تحديث للأرقام قبل %s دقيقة. أي تغيير على حملة أو ميزانية يحتاج موافقتك قبل التنفيذ.</p></div>" % (esc(d["text"]), tiles, li(notes) if notes else "", li(d.get("tips") or []), esc(d.get("test_idea", "")), esc(d.get("age_min", 0))))
