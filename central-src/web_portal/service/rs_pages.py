# -*- coding: utf-8 -*-
"""v147: صفحات «الوكيل» (بغداد/دبي/…): واجهة الوكيل (/ag/*) ولوحة المالك (/resellers). الوكيل يدير معلنيه فقط على حسابات خصّصها له المالك.
كل نص متغيّر يمر عبر esc(). ما تعرض أي شي من حساب المالك (لا إيميل ولا رصيد ولا حسابات ثانية)؛ الأرقام من حارس الصرف/المراجعة المخزّنة (تتحدّث كل 2-5 دقايق)."""
import re
from . import delegate as dgm
from .pages import esc, page, LOGO, _ago
from .dg_pages import _m, _hid, _g, stat_html, review_card, invalid_page

_CSS = ("<style>.rsk{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:10px 0}.rsk div{border:1px solid rgba(255,255,255,.14);border-radius:14px;padding:10px 12px;background:rgba(255,255,255,.05)}"
        ".rsk b{display:block;font-size:1.25rem}.rsk small{opacity:.75}.rr{border:1px solid rgba(255,255,255,.14);border-radius:14px;padding:12px;margin:10px 0;background:rgba(255,255,255,.04)}"
        ".rr .t{display:flex;justify-content:space-between;gap:8px;align-items:center}.rr .s{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:.85rem;margin-top:6px;opacity:.9}.rr a.b{margin-top:8px;display:inline-block}</style>")
_FILT = (("all", "الكل"), ("on", "نشط"), ("off", "متوقف"), ("att", "يحتاج انتباه"))


def menu_html(w, csrf):
    out = "<form method=\"post\" action=\"/ag/logout\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">خروج</button></form>" % esc(csrf)
    kv = "<dl class=\"kv\"><dt>الوكيل</dt><dd>%s</dd></dl>" % esc(w.get("label"))
    return ("<a class=\"burger\" href=\"#menu\" aria-label=\"القائمة\"><i></i><i></i><i></i></a><div class=\"menu\" id=\"menu\"><a class=\"back\" href=\"#\" aria-label=\"إغلاق\"></a><div class=\"sheet\">"
            "<div class=\"hd\"><b>القائمة</b><a href=\"#\" aria-label=\"إغلاق\">×</a></div><h3>تنقّل</h3><nav class=\"mnav\"><a class=\"ni k-pink\" href=\"/ag\"><span>معلنيّ</span></a>"
            "<a class=\"ni k-blue\" href=\"/ag/add\"><span>إضافة معلن</span></a></nav><h3>حسابي</h3>%s%s</div></div>" % (kv, out))


def pwd_page(csrf, token, name, error=""):
    return page("كلمة السر", "<div class=\"c\"><h1>🔐 %s</h1><p class=\"m\">هذا الرابط محمي بكلمة سر. اكتبها للدخول.</p>%s<form method=\"post\" action=\"/ag/login\" autocomplete=\"off\">%s"
                "<label>كلمة السر</label><input type=\"password\" name=\"password\" maxlength=\"64\" required autocomplete=\"current-password\"><button>دخول</button></form></div>"
                % (esc(name), _m("e", error), _hid(csrf, t=token)))


def _rv_counts(x):
    rv = x.get("reviews") if isinstance(x.get("reviews"), dict) else {}
    n = {"review": 0, "rejected": 0, "active": 0}
    for v in rv.values():
        st = str((v or {}).get("state") or "")
        if st in ("review", "submitted"): n["review"] += 1
        elif st == "rejected": n["rejected"] += 1
        elif st in ("active", "scheduled", "approved"): n["active"] += 1
    return n


def adv_state(x):
    """(كود, فئة chip, نص): كود on|off|att. ما نخمّن: بلا أرقام = «جديد»."""
    n = _rv_counts(x); stt = x.get("stat") if isinstance(x.get("stat"), dict) else None
    if x.get("spend_out"): return "att", "off", "🛑 رصيده خلص"
    if x.get("expired"): return "off", "off", "⏰ منتهي"
    if n["rejected"]: return "att", "off", "🚫 حملة مرفوضة"
    if n["review"]: return "on", "", "⏳ قيد المراجعة"
    if stt and int(stt.get("active") or 0) > 0: return "on", "ok", "✅ نشط"
    return "off", "", "⏸ بلا حملات شغّالة" if stt else "🆕 جديد"


def _stat_line(x):
    stt = x.get("stat") if isinstance(x.get("stat"), dict) else None
    if not stt: return "<span>ما في أرقام بعد</span>"
    cur = esc(stt.get("currency") or "USD")
    return ("<span>صرف اليوم: <b>%s %s</b></span><span>الحملات: <b>%d</b> (نشطة %d)</span><span>النتائج: <b>%s</b></span>"
            % (esc(_g(stt.get("spend_today"))), cur, int(stt.get("campaigns") or 0), int(stt.get("active") or 0), "{:,}".format(int(stt.get("results") or 0))))


def _tiles(t):
    t = t or {}
    return ("<div class=\"rsk\"><div><small>المعلنون</small><b>%d</b></div><div><small>الصرف اليوم (دولار)</small><b>%s$</b></div>"
            "<div><small>الحملات (نشطة)</small><b>%d (%d)</b></div><div><small>النتائج / رسائل</small><b>%s</b></div></div>"
            % (int(t.get("n") or 0), esc(_g(t.get("spend_today"))), int(float(t.get("campaigns") or 0)), int(float(t.get("live") or 0)), "{:,}".format(int(float(t.get("results") or 0)))))


def home_page(csrf, rs, items, note="", ok="", f="all", q="", fresh=None):
    f = f if f in dict(_FILT) else "all"; q = (q or "").strip()[:40]
    rows = []; counts = {"all": len(items), "on": 0, "off": 0, "att": 0}
    for x in items:
        c = adv_state(x)[0]; counts[c] += 1
    shown = [x for x in items if (f == "all" or adv_state(x)[0] == f) and (not q or q.lower() in str(x.get("label") or "").lower() or q in str(x.get("ad_account") or ""))]
    for x in shown[:200]:
        did = str(x.get("delegate_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", did): continue
        _, cls, txt = adv_state(x)
        rows.append("<div class=\"rr\"><div class=\"t\"><b>%s</b><span class=\"chip %s\">%s</span></div><div class=\"m\" dir=\"ltr\">%s · %s</div><div class=\"s\">%s</div><a class=\"b g\" href=\"/ag/a/%s\">تفاصيل ←</a></div>"
                    % (esc(x.get("label")), cls, esc(txt), esc(x.get("ad_account")), esc(dgm.ROLE_AR.get(x.get("role"), "")), _stat_line(x), esc(did)))
    tabs = "<p class=\"btns\">%s</p>" % " ".join("<a class=\"b%s\" href=\"/ag%s\">%s (%d)</a>" % ("" if f == k else " g", "" if k == "all" else "?f=" + k, esc(t), counts[k]) for k, t in _FILT)
    srch = "<form method=\"get\" action=\"/ag\"><input name=\"q\" value=\"%s\" placeholder=\"ابحث باسم المعلن أو رقم الحساب\" maxlength=\"40\">%s<button>بحث</button></form>" % (esc(q), ("<input type=\"hidden\" name=\"f\" value=\"%s\">" % esc(f)) if f != "all" else "")
    new = ("<div class=\"c\"><h2>✅ تم. هذا رابط «%s»</h2><p class=\"warn\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية (إذا ضاع اضغط «رابط جديد» من تفاصيله).</p><input readonly dir=\"ltr\" value=\"%s\"></div>"
           % (esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    head = ("<div class=\"c top\"><div class=\"who\">%s<div><b>%s</b><div class=\"m\">%s</div></div></div><div><a class=\"b\" href=\"/ag/add\">➕ إضافة معلن</a></div></div>"
            % (LOGO["tiktok"], esc(rs.get("name")), esc(rs.get("city") or "")))
    pw = ("<div class=\"c\"><p class=\"m\">🔐 رابطك محمي بكلمة سر.</p></div>" if rs.get("has_pwd") else
          "<details class=\"c\"><summary>🔐 احمِ رابطك بكلمة سر (اختياري)</summary><form method=\"post\" action=\"/ag/pwd\" autocomplete=\"off\">%s<label>كلمة السر</label><input type=\"password\" name=\"pwd\" maxlength=\"64\" required autocomplete=\"new-password\">"
          "<label>أعدها</label><input type=\"password\" name=\"pwd2\" maxlength=\"64\" required autocomplete=\"new-password\"><button>احفظ</button></form></details>" % _hid(csrf))
    body = _CSS + head + _m("e", note) + _m("o", ok) + new + _tiles(rs.get("totals")) + "<div class=\"c\">" + srch + tabs + ("".join(rows) or "<div class=\"empty\">ما في معلنين بهذا الفلتر.</div>") + (
        "<p class=\"m\">يُعرض أول 200 فقط؛ استعمل البحث.</p>" if len(shown) > 200 else "") + "<p class=\"cap\">الأرقام تتحدّث تلقائياً كل 2–5 دقايق من تيك توك. «النتائج» = نتائج الحملات (رسائل أو تحويلات) كما يرجعها تيك توك.</p></div>" + pw
    return page("لوحة وكيل %s" % (rs.get("name") or ""), body)


def add_page(csrf, rs, names, note=""):
    accts = [a for a in (rs.get("accounts") or []) if re.fullmatch(r"[0-9]{5,25}", str(a))]
    opts = "".join("<option value=\"%s\">%s · %s</option>" % (esc(a), esc(names.get(a) or a), esc(a)) for a in accts)
    if not accts: return page("إضافة معلن", "<div class=\"c\"><h1>➕ إضافة معلن</h1><p class=\"warn\">ما عندك حسابات إعلانية مخصّصة. كلّم صاحب الحساب يخصّص لك حسابات.</p><a class=\"b g\" href=\"/ag\">‹ رجوع</a></div>")
    body = ("<div class=\"c\"><h1>➕ إضافة معلن</h1>" + _m("e", note) + "<form method=\"post\" action=\"/ag/create\" autocomplete=\"off\">%s"
            "<label>اسم المعلن</label><input name=\"label\" maxlength=\"60\" required>"
            "<label>الحساب الإعلاني (من حساباتك المخصّصة)</label><select name=\"account\" required>%s</select>"
            "<label>الصلاحية</label><div class=\"seg\"><input type=\"radio\" name=\"role\" id=\"r-v\" value=\"viewer\" checked><label for=\"r-v\">مشاهد (يشوف + إيقاف/تشغيل)</label><input type=\"radio\" name=\"role\" id=\"r-a\" value=\"admin\"><label for=\"r-a\">أدمن (يرفع حملات)</label></div>"
            "<div class=\"two\"><div><label>الصرف الكلي المسموح $ (للأدمن، لحد %s$)</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"20\"></div>"
            "<div><label>كم حملة يرفع باليوم (1–50)</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"3\"></div></div>"
            "<p class=\"cap\">لو وصل صرفه الحد المسموح، تتوقف حملاته تلقائياً ويطلع له «رصيدك خلص».</p><button>أنشئ رابط المعلن</button></form><p><a href=\"/ag\">‹ رجوع</a></p></div>"
            % (_hid(csrf), opts, esc(_g(rs.get("max_allow_usd")))))
    return page("إضافة معلن", body)


def advertiser_page(csrf, rs, x, note="", ok="", fresh=None):
    did = str(x.get("delegate_id") or ""); _, cls, txt = adv_state(x)
    new = ("<div class=\"c\"><h2>✅ هذا رابط «%s» الجديد</h2><p class=\"warn\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية.</p><input readonly dir=\"ltr\" value=\"%s\"></div>" % (esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    info = "حساب %s · %s · آخر دخول: %s · دخل %s مرة%s" % (x.get("ad_account"), dgm.ROLE_AR.get(x.get("role"), ""), _ago(x.get("last_seen_at")) or "ما دخل بعد", int(x.get("uses") or 0), " · 🔐 كلمة سر" if x.get("has_pwd") else "")
    head = "<div class=\"c\"><h2>%s <span class=\"chip %s\">%s</span></h2><p class=\"m\" dir=\"rtl\">%s</p><p><a href=\"/ag\">‹ كل المعلنين</a></p></div>" % (esc(x.get("label")), cls, esc(txt), esc(info))
    stat = ("<div class=\"c\"><h2>📊 الأرقام</h2>%s%s%s</div>" % ("<div class=\"warn\">🛑 وصل سقف الصرف وانوقفت حملاته. ارفع الصرف المسموح ليرجع يشتغل.</div>" if x.get("spend_out") else "", stat_html(x), "")) if x.get("role") == "admin" else ""
    stat = stat or "<div class=\"c\"><h2>👁 معلن مشاهد</h2><p class=\"m\">يشوف حملات حسابه ويوقف/يشغّل فقط، بلا رفع حملات.</p></div>"
    rv = review_card(x) or ""
    mng = ("<div class=\"c\"><h2>⚙️ إدارة</h2><form method=\"post\" action=\"/ag/update\" autocomplete=\"off\">%s<div class=\"seg\"><input type=\"radio\" name=\"role\" id=\"u-v\" value=\"viewer\"%s><label for=\"u-v\">مشاهد</label>"
           "<input type=\"radio\" name=\"role\" id=\"u-a\" value=\"admin\"%s><label for=\"u-a\">أدمن</label></div><div class=\"two\"><div><label>الصرف الكلي المسموح $ (لحد %s$)</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\"></div>"
           "<div><label>حملات باليوم</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div></div><button>حفظ</button></form>"
           "<div class=\"btns\"><form method=\"post\" action=\"/ag/rotate\">%s<button class=\"g\">🔄 رابط جديد (يبطل القديم)</button></form>%s"
           "<form method=\"post\" action=\"/ag/revoke\">%s<button class=\"no\">⛔ إيقاف المعلن</button></form></div>"
           "<details><summary>🗑 مسح المعلن</summary><form method=\"post\" action=\"/ag/delete\" onsubmit=\"return confirm('تمسح هذا المعلن نهائياً؟ ما ينرجع.')\">%s<button class=\"no\">🗑 امسح نهائياً</button></form></details></div>"
           % (_hid(csrf, id=did), " checked" if x.get("role") == "viewer" else "", " checked" if x.get("role") == "admin" else "", esc(_g(rs.get("max_allow_usd"))), esc("%g" % float(x.get("allowance") or 0)), int(x.get("daily_limit") or 3),
              _hid(csrf, id=did), ("<form method=\"post\" action=\"/ag/pwdclear\">%s<button class=\"g\">🧹 امسح كلمة سره</button></form>" % _hid(csrf, id=did)) if x.get("has_pwd") else "", _hid(csrf, id=did), _hid(csrf, id=did)))
    return page("المعلن %s" % (x.get("label") or ""), _CSS + _m("e", note) + _m("o", ok) + new + head + stat + rv + mng)


def owner_page(csrf, items, accounts, note="", ok="", fresh=None):
    """لوحة المالك: إنشاء الوكلاء وتخصيص حساباتهم ومجاميعهم. fresh = {'label','url'} رابط جديد (يظهر مرة وحدة)."""
    new = ("<div class=\"c\"><h2>✅ تم. هذا رابط «%s»</h2><p class=\"warn\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية (إذا ضاع اضغط «رابط جديد»).</p><input readonly dir=\"ltr\" value=\"%s\"></div>"
           % (esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    boxes = lambda sel: "".join("<label class=\"cb\"><input type=\"checkbox\" name=\"accts\" value=\"%s\"%s> %s · %s</label>" % (esc(a.get("external_id")), " checked" if a.get("external_id") in sel else "", esc(a.get("name") or a.get("external_id")), esc(a.get("external_id"))) for a in accounts)
    form = ("<div class=\"c\"><h2>➕ وكيل جديد (بغداد، دبي…)</h2>" + ("<form method=\"post\" action=\"/resellers/create\" autocomplete=\"off\">%s<label>اسم الوكيل (مثلاً: وكيل بغداد)</label><input name=\"name\" maxlength=\"60\" required>"
            "<label>المدينة / الدولة</label><input name=\"city\" maxlength=\"40\"><label>الحسابات الإعلانية اللي يقدر يستعملها</label>%s<div class=\"two\"><div><label>أقصى عدد معلنين</label><input name=\"mx\" inputmode=\"numeric\" dir=\"ltr\" value=\"50\"></div>"
            "<div><label>أقصى صرف لكل معلن $</label><input name=\"mxa\" inputmode=\"decimal\" dir=\"ltr\" value=\"200\"></div></div><button>أنشئ رابط الوكيل</button></form>" % (_hid(csrf), boxes(set()))
            if accounts else "<p class=\"m\">ما عندك حسابات تيك توك مفعّلة. اربط تيك توك أول.</p>") + "</div>")
    rows = []
    for x in items:
        rid = str(x.get("reseller_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", rid): continue
        t = x.get("totals") or {}; sel = set(str(a) for a in (x.get("accounts") or []))
        info = "المعلنون %d (فعّال %d) · صرف اليوم %s$ · حملات %d · آخر دخول: %s%s" % (int(t.get("n") or 0), int(t.get("active") or 0), _g(t.get("spend_today")), int(float(t.get("campaigns") or 0)), _ago(x.get("last_seen_at")) or "ما دخل بعد", " · 🔐 كلمة سر" if x.get("has_pwd") else "")
        act = ""
        if not x.get("revoked"):
            act = ("<details><summary>إدارة</summary><form method=\"post\" action=\"/resellers/update\" autocomplete=\"off\">%s<label>الاسم</label><input name=\"name\" maxlength=\"60\" value=\"%s\" required><label>المدينة</label><input name=\"city\" maxlength=\"40\" value=\"%s\">"
                   "<label>الحسابات المخصّصة</label>%s<div class=\"two\"><div><label>أقصى عدد معلنين</label><input name=\"mx\" inputmode=\"numeric\" dir=\"ltr\" value=\"%d\"></div><div><label>أقصى صرف لكل معلن $</label><input name=\"mxa\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\"></div></div><button>حفظ</button></form>"
                   "<div class=\"btns\"><form method=\"post\" action=\"/resellers/rotate\">%s<button class=\"g\">🔄 رابط جديد</button></form>%s<form method=\"post\" action=\"/resellers/revoke\" onsubmit=\"return confirm('توقف الوكيل؟ معلنوه يبقون شغالين.')\">%s<button class=\"no\">⛔ إيقاف الوكيل</button></form></div></details>"
                   % (_hid(csrf, id=rid), esc(x.get("name")), esc(x.get("city")), boxes(sel), int(x.get("max_advertisers") or 50), esc(_g(x.get("max_allow_usd"))), _hid(csrf, id=rid),
                      ("<form method=\"post\" action=\"/resellers/pwdclear\">%s<button class=\"g\">🧹 امسح كلمة سره</button></form>" % _hid(csrf, id=rid)) if x.get("has_pwd") else "", _hid(csrf, id=rid)))
        rows.append("<div class=\"c\"><h2>%s <span class=\"chip %s\">%s</span></h2><p class=\"m\">%s · %d حساب مخصّص</p><p class=\"m\">%s</p>%s</div>" % (esc(x.get("name")), "off" if x.get("revoked") else "ok", "موقوف" if x.get("revoked") else esc(x.get("city") or "فعّال"), esc(info), len(sel), "", act))
    head = ("<div class=\"c\"><h1>🌍 الوكلاء</h1><p class=\"m\">كل وكيل (بغداد، دبي…) عنده رابط وكلمة سر، يضيف معلنين <b>على الحسابات اللي تخصّصها له فقط</b> ويشوف معلنيه وأرقامهم. أنت تشوف كل شي. "
            "<a href=\"/agents\">‹ المعلنون المباشرون</a></p></div>")
    return page("الوكلاء", head + _m("e", note) + _m("o", ok) + new + form + "".join(rows))
