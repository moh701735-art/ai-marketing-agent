# -*- coding: utf-8 -*-
"""v150/v151: صفحات «الوكيل» (موقع منفصل بتصميم الصور الستة): واجهة الوكيل (/ag/*) عبر service/ag_ui، ولوحة المالك (/resellers) بواجهة الموقع العادية.
الوكيل يدير معلنيه فقط على حسابات خصّصها له المالك. كل نص متغيّر يمر عبر esc(). ما تعرض أي شي من حساب المالك (لا إيميل ولا رصيد ولا حسابات ثانية)؛ الأرقام من حارس الصرف/المراجعة المخزّنة (تتحدّث كل 2-5 دقايق)."""
import re
from . import delegate as dgm
from . import ag_ui as U
from .pages import esc, page, LOGO, _ago
from .dg_pages import _m, _hid, _g, invalid_page, ACT_STAT

RS_BADGE = "شريك معتمد"      # v168: لقب ثابت لكل الوكلاء بهيدر الرئيسية
_FILT = (("all", "الكل"), ("on", "نشط"), ("off", "متوقف"), ("att", "يحتاج متابعة"))


def _dt(v):
    import datetime
    try:
        d = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
    except Exception: return None


def attn(x, now=None):
    """v167: أسباب «يحتاج متابعة» (مراقبة المدير لموظفيه) من بيانات المعلن الموجودة أصلاً بلا استعلام جديد؛ قائمة فاضية = كل شي تمام."""
    import datetime
    now = now or datetime.datetime.now(datetime.timezone.utc); r = []
    if x.get("spend_out"): r.append("وصل سقف الصرف وانوقفت حملاته")
    n = _rv_counts(x, now)
    if n["rejected"]: r.append("%d حملة مرفوضة" % n["rejected"])
    try:
        if int(x.get("daily_limit") or 0) > 0 and int(x.get("today_used") or 0) >= int(x.get("daily_limit")): r.append("وصل حد حملات اليوم")
    except (TypeError, ValueError): pass
    if x.get("expired"): r.append("رابطه منتهي")
    ls, cr = _dt(x.get("last_seen_at")), _dt(x.get("created_at"))
    if ls is None:
        if cr is not None and (now - cr).total_seconds() > 86400 and not int(x.get("uses") or 0): r.append("ما دخل أبداً")
    elif (now - ls).total_seconds() >= 3 * 86400: r.append("ما دخل من %d يوم" % int((now - ls).total_seconds() // 86400))
    return r


def _since_age(v, now=None):
    """عمر آخر تغيّر حالة بالساعات؛ None = ما في وقت صالح (نعتبرها حديثة، ما نخمّن قِدمها)."""
    import datetime
    try: t = datetime.datetime.strptime(str((v or {}).get("since") or ""), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except Exception: return None
    return ((now or datetime.datetime.now(datetime.timezone.utc)) - t).total_seconds() / 3600.0


def _rv_counts(x, now=None, hrs=24):
    """v153.9: عدّاد حملات آخر 24 ساعة من حالات المراجعة (review/rejected) + عدد النشطة «الفعلية»:
    النشطة = الحملات الشغّالة بتيك توك (stat.act) ما عدا اللي مجموعتها الإعلانية مرفوضة/قيد المراجعة (تيك توك يعرض الحملة ENABLE حتى لو انرفضت)."""
    rv = x.get("reviews") if isinstance(x.get("reviews"), dict) else {}
    stt = x.get("stat") if isinstance(x.get("stat"), dict) else {}
    n = {"review": 0, "rejected": 0, "active": 0}
    for v in rv.values():
        if not isinstance(v, dict): continue
        age = _since_age(v, now)
        if age is not None and age > hrs: continue
        st = str(v.get("state") or "")
        if st in ("review", "submitted"): n["review"] += 1
        elif st == "rejected": n["rejected"] += 1
    act = stt.get("act")
    if isinstance(act, list):
        n["active"] = len([c for c in act if str((rv.get(str(c)) or {}).get("state") or "") not in ("rejected", "review", "submitted")])
    else: n["active"] = int(stt.get("active") or 0)          # قراءة قديمة بلا قائمة معرّفات: نستعمل العدد كما هو لحد التحديث القادم
    return n


def adv_state(x, now=None):
    """(كود, فئة badge, نص): كود on|off|att. ما نخمّن: بلا أرقام = «جديد». v153.9: نشط لو في حملات تشتغل فعلاً (مو مرفوضة)، وإلا قيد المراجعة، وإلا «حملات مرفوضة» لو رفع بآخر 24 ساعة وانرفض، وإلا «ماكو حملات نشطة»."""
    n = _rv_counts(x, now); stt = x.get("stat") if isinstance(x.get("stat"), dict) else None
    if x.get("spend_out"): return "att", "bad", "رصيده خلص"
    if x.get("expired"): return "off", "idle", "منتهي"
    if n["active"] > 0: return "on", "ok", "نشط"
    if n["review"]: return "on", "wt", "قيد المراجعة"
    if n["rejected"]: return "att", "bad", "حملات مرفوضة"
    return "off", "idle", "ماكو حملات نشطة" if stt else "جديد"


def _n(v):
    try: return "{:,}".format(int(float(v or 0)))
    except Exception: return "0"


def _tile(cls, icon, label, val):
    return "<div class=\"tile %s\"><small>%s%s</small><b>%s</b></div>" % (cls, U.ic(icon, 16), esc(label), val)


def _sm(v, stt):
    """v165: مبلغ بعملة حساب المعلن (دولار → X$، غيره → X IQD) — كان كله يُطبع بعلامة $ حتى لحسابات الدينار."""
    return _money(v, (stt or {}).get("currency"))


def _tiles(t):
    t = t or {}
    return "<div class=\"tiles\">%s%s%s</div>" % (
        _tile("p", "users", "معلن", _n(t.get("n"))), _tile("c", "spend", "الصرف اليوم", "%s$" % esc(_g(t.get("spend_today")))),
        _tile("g", "wa", "رسائل واتساب", _n(t.get("results"))))


def _card(x):
    did = str(x.get("delegate_id") or "")
    if not re.fullmatch(r"[0-9a-f-]{36}", did): return ""
    _, cls, txt = adv_state(x); stt = x.get("stat") if isinstance(x.get("stat"), dict) else None
    nm = str(x.get("label") or "؟").strip() or "؟"
    if stt:
        try: _r = float(stt.get("results") or 0); _cpm = _sm(round(float(stt.get("spend_total") or 0) / _r, 2), stt) if _r > 0 and stt.get("spend_total") is not None else "—"
        except (TypeError, ValueError): _cpm = "—"
        st = ("<span>%s صرف اليوم <b>%s</b></span><span>%s حملات <b>%d</b> (نشطة %d)</span><span>%s رسائل <b>%s</b></span><span>%s سعر الرسالة <b>%s</b></span>"
              % (U.ic("spend", 15), esc(_sm(stt.get("spend_today"), stt)), U.ic("mega", 15), int(stt.get("campaigns") or 0), _rv_counts(x)["active"], U.ic("wa", 15), _n(stt.get("results")), U.ic("spend", 15), esc(_cpm)))
    else: st = "<span>ما في أرقام بعد (تتحدّث كل 5 دقايق)</span>"
    n = _rv_counts(x); bits = (["مرفوضة %d" % n["rejected"]] if n["rejected"] else []) + (["قيد المراجعة %d" % n["review"]] if n["review"] else [])
    if stt: st += "<span class=\"cap\" style=\"flex-basis:100%%\">%s</span>" % esc(("آخر 24 ساعة: " + " · ".join(bits)) if bits else ("ما رفع حملات جديدة بآخر 24 ساعة" if not n["active"] else "ما في مرفوضة بآخر 24 ساعة"))
    why = attn(x)
    if why: st += "<span class=\"cap\" style=\"flex-basis:100%%;color:#ffb86b\">⚠️ %s</span>" % esc(" · ".join(why))
    return ("<div class=\"advw\"><a class=\"adv\" href=\"/ag/a/%s\"><div class=\"h\"><div class=\"av\">%s</div><div class=\"nm\"><b>%s</b><span>#%s</span></div><span class=\"bdg %s\">%s</span></div><div class=\"st\">%s</div></a>"
            "<a class=\"btn\" href=\"/ag/a/%s/view\" style=\"margin:-4px 0 14px;padding:13px;background:linear-gradient(90deg,#1c9d55,#2fd47a);box-shadow:none\">%s الدخول إلى المعلن</a></div>"
            % (esc(did), esc(nm[:1]), esc(nm), esc(x.get("ad_account")), cls, esc(txt), st, esc(did), U.ic("eye", 18)))


def menu_html(w, csrf):
    """الموقع الجديد له شريط تنقّل خاص (ag_ui)؛ ما نحقن قائمة الموقع العادي بأي صفحة وكيل."""
    return ""


def pwd_page(csrf, token, name, error=""):
    return U.shell("الدخول", U.hero(name or "الوكيل", "هذا الرابط محمي بكلمة سر. اكتبها للدخول.") + U.note("e", error) +
                   "<form class=\"card\" method=\"post\" action=\"/ag/login\" autocomplete=\"off\">%s<label>كلمة السر</label><input type=\"password\" name=\"password\" maxlength=\"64\" required autocomplete=\"current-password\"><button class=\"btn\">دخول</button></form>" % _hid(csrf, t=token))


def home_page(csrf, rs, items, note="", ok="", f="all", q="", fresh=None, camps=None):
    f = f if f in dict(_FILT) else "all"; q = (q or "").strip()[:40]
    counts = {"all": len(items), "on": 0, "off": 0, "att": 0}
    for x in items:
        counts["on" if adv_state(x)[0] == "on" else "off"] += 1
        if attn(x): counts["att"] += 1
    shown = [x for x in items if (f == "all" or (bool(attn(x)) if f == "att" else (adv_state(x)[0] == "on") == (f == "on"))) and (not q or q.lower() in str(x.get("label") or "").lower() or q in str(x.get("ad_account") or ""))]
    cards = "".join(_card(x) for x in shown[:200])
    seg = "<div class=\"seg\">%s</div>" % "".join("<a class=\"%s\" href=\"/ag%s\">%s (%d)</a>" % ("on" if f == k else "", "" if k == "all" else "?f=" + k, esc(t), counts[k]) for k, t in _FILT)
    srch = ("<form class=\"srch\" method=\"get\" action=\"/ag\">%s<input name=\"q\" value=\"%s\" placeholder=\"ابحث عن معلن أو حساب إعلاني\" maxlength=\"40\">%s<button>بحث</button></form>"
            % (U.ic("search", 20), esc(q), ("<input type=\"hidden\" name=\"f\" value=\"%s\">" % esc(f)) if f != "all" else ""))
    new = ("<div class=\"card\"><h2>%s تم. هذا رابط «%s»</h2><p class=\"warn m\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية (إذا ضاع اضغط «رابط جديد» من تفاصيله).</p><input readonly dir=\"ltr\" value=\"%s\"></div>"
           % (U.ic("check", 18), esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    quick = "<div class=\"row2\" style=\"margin:0 0 10px\"><a class=\"btn\" href=\"/ag/launch\">%s ارفع حملة</a><a class=\"btn g\" href=\"/ag/campaigns\">%s حملاتي</a></div>" % (U.ic("mega", 18), U.ic("check", 18))      # v155
    body = (U.note("e", note) + U.note("o", ok) + new + quick + direct_summary(camps) + _tiles(rs.get("totals")) + _watch(items) + srch + seg + (cards or "<div class=\"empty\">ما في معلنين بهذا الفلتر.</div>") +
            ("<p class=\"cap\">يُعرض أول 200 فقط؛ استعمل البحث.</p>" if len(shown) > 200 else "") +
            "<p class=\"cap\">الأرقام تتحدّث تلقائياً كل 2–5 دقايق من تيك توك. «رسائل واتساب» = نتائج الحملات كما يرجعها تيك توك.</p>"
            "<a class=\"fab\" href=\"/ag/add\">%s إضافة معلن</a>" % U.ic("plus", 20))
    return U.shell("لوحة وكيل %s" % (rs.get("name") or ""), body, tab="home", name=rs.get("name") or "الوكيل", sub=rs.get("city") or "", badge=RS_BADGE)


def _watch(items):
    """v167: شريط «يحتاج متابعة» أعلى صفحة الوكيل: أول 6 معلنين عندهم سبب، كل سطر رابط لواجهته (الدخول إلى المعلن)."""
    rows = []
    for x in items or []:
        did = str(x.get("delegate_id") or ""); why = attn(x)
        if why and re.fullmatch(r"[0-9a-f-]{36}", did): rows.append("<a href=\"/ag/a/%s/view\" style=\"display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid rgba(255,255,255,.07);color:inherit\"><div><b>%s</b><br><span class=\"cap\">%s</span></div></a>" % (esc(did), esc(x.get("label") or "؟"), esc(" · ".join(why))))
    if not rows: return ""
    return "<div class=\"card\"><h2>⚠️ يحتاج متابعة (%d)</h2>%s%s</div>" % (len(rows), "".join(rows[:6]), "<p class=\"m\"><a href=\"/ag?f=att\">اعرض الكل</a></p>" if len(rows) > 6 else "")


def view_banner(x):
    """v167: شريط «وضع المراقبة» أعلى واجهة المعلن اللي يشوفها الوكيل."""
    did = esc(x.get("delegate_id"))
    return ("<div class=\"c\" style=\"border:1px solid #2fd47a\"><p>👁️ <b>وضع المراقبة</b> — هذي واجهة «%s» بالضبط كما يشوفها. مشاهدة فقط (الأزرار معطّلة).</p>"
            "<div class=\"btns\"><a class=\"b\" href=\"/ag/a/%s/log\">📋 سجل نشاطه</a> <a class=\"b\" href=\"/ag/a/%s\">⚙️ إدارة المعلن</a> <a class=\"b\" href=\"/ag\">↩ رجوع</a></div></div>" % (esc(x.get("label")), did, did))


_RO_TAG = re.compile(r"<(input|select|textarea|button)\b", re.I)


def view_html(html, did):
    """v167: يحوّل صفحة المعلن لنسخة مراقبة: يعطّل كل حقل/زر ونماذج بلا إرسال، ويحوّل روابط /d/* لمسارات الوكيل (/ag/a/<id>/…)."""
    d = esc(did); h = _RO_TAG.sub(lambda m: "<%s disabled" % m.group(1), html)
    h = re.sub(r'(<form\b[^>]*?)\saction="[^"]*"', r'\1 action="#"', h).replace("<form ", "<form onsubmit=\"return false\" ")
    h = re.sub(r'href="/d/action/([0-9a-f-]{36})"', lambda m: 'href="/ag/a/%s/log#a%s"' % (d, m.group(1)), h)
    h = h.replace('href="/d/launch"', 'href="/ag/a/%s/view/launch"' % d)
    return re.sub(r'href="/d(\?[^"]*)?"', lambda m: 'href="/ag/a/%s/view%s"' % (d, m.group(1) or ""), h)


_KIND_AR = {"tiktok_launch": "رفع حملة", "campaign_status": "إيقاف/تشغيل حملة"}


def activity_page(rs, x, rows):
    """v167: سجل نشاط المعلن كاملاً (حتى اللي مسحها من واجهته)."""
    import datetime
    did = str(x.get("delegate_id") or ""); now = datetime.datetime.now(datetime.timezone.utc); rows = rows or []
    day = [r for r in rows if (_dt(r.get("created_at")) or now - datetime.timedelta(days=9)) > now - datetime.timedelta(days=1)]
    fail = sum(1 for r in day if r.get("status") == "failed"); usd = sum(float(r.get("usd_total") or 0) for r in day if r.get("kind") == "tiktok_launch" and r.get("status") in ("confirmed", "processing", "done"))
    tl = "<div class=\"tiles\">%s%s%s</div>" % (_tile("c", "mega", "عمليات 24 ساعة", _n(len(day))), _tile("p", "x", "فاشلة 24 ساعة", _n(fail)), _tile("g", "spend", "مرفوع 24 ساعة", "%s$" % esc(_g(usd))))
    info = "<p class=\"m\">آخر دخول: %s · دخل %d مرة · حد حملات اليوم %d (استعمل %d)</p>" % (esc(_ago(x.get("last_seen_at")) if x.get("last_seen_at") else "ما دخل"), int(x.get("uses") or 0), int(x.get("daily_limit") or 0), int(x.get("today_used") or 0))
    out = []
    for r in rows:
        aid = str(r.get("action_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", aid): continue
        st = str(r.get("status") or ""); msg = str(r.get("message") or "")
        out.append("<div id=\"a%s\" style=\"display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid rgba(255,255,255,.07);color:inherit\"><div><b>%s</b><br><span class=\"cap\">%s · %s%s%s</span>%s</div><span class=\"bdg %s\">%s</span></div>" % (
            esc(aid), esc(r.get("name") or _KIND_AR.get(r.get("kind"), str(r.get("kind") or ""))), esc(_KIND_AR.get(r.get("kind"), str(r.get("kind") or ""))), esc(str(r.get("created_at") or "")[:16].replace("T", " ")),
            (" · %s$" % esc(_g(r.get("usd_total")))) if float(r.get("usd_total") or 0) else "", " · 🗑 مسحها من واجهته" if r.get("hidden") else "",
            ("<br><span class=\"cap\" style=\"color:#ff9aa5\">%s</span>" % esc(msg)) if st == "failed" and msg else "", "ok" if st == "done" else "bad" if st == "failed" else "idle", esc(ACT_STAT.get(st, st))))
    body = U.hero(x.get("label") or "المعلن", "سجل نشاطه — كل عملياته حتى اللي مسحها من واجهته (آخر %d)" % len(rows)) + tl + "<div class=\"card\">%s%s</div>" % (info, "".join(out) or "<p class=\"m\">ما سوى أي عملية بعد.</p>")
    body += "<div class=\"row2\"><a class=\"btn\" href=\"/ag/a/%s/view\">%s الدخول إلى المعلن</a><a class=\"btn g\" href=\"/ag/a/%s\">إدارة المعلن</a></div>" % (esc(did), U.ic("eye", 18), esc(did))
    return U.shell("نشاط %s" % (x.get("label") or ""), body, tab="home", name=x.get("label") or "المعلن", sub=rs.get("name") or "", back="/ag/a/%s" % did)


def add_page(csrf, rs, names, note=""):
    accts = [a for a in (rs.get("accounts") or []) if re.fullmatch(r"[0-9]{5,25}", str(a))]
    opts = "".join("<option value=\"%s\">%s · ID: %s</option>" % (esc(a), esc(names.get(a) or "حساب تيك توك إعلاني"), esc(a)) for a in accts)
    if not accts:
        return U.shell("إضافة معلن", U.note("e", "ما عندك حسابات إعلانية مخصّصة. كلّم صاحب الحساب يخصّص لك حسابات."), tab="add", name="إضافة معلن لحساب إعلاني", back="/ag")
    body = (U.note("e", note) + "<form method=\"post\" action=\"/ag/create\" autocomplete=\"off\">%s"
            "<div class=\"field\"><label>اسم المعلن</label><input name=\"label\" maxlength=\"60\" required placeholder=\"مثال: وكالة النور الإعلانية\"></div>"
            "<div class=\"field\"><label>رقم هاتف المعلن (اختياري)</label><input name=\"phone\" inputmode=\"tel\" dir=\"ltr\" maxlength=\"20\" placeholder=\"07701234567\"><p class=\"cap\">للاتصال به أو مراسلته واتساب من صفحتك.</p></div>"
            "<div class=\"field\"><label>الحساب الإعلاني</label><select name=\"account\" required>%s</select></div>"
            "<div class=\"field\"><label>الصلاحية</label><div class=\"pick\"><input type=\"radio\" name=\"role\" id=\"r-a\" value=\"admin\" checked><label for=\"r-a\">رفع حملات (أدمن)</label>"
            "<input type=\"radio\" name=\"role\" id=\"r-v\" value=\"viewer\"><label for=\"r-v\">مشاهدة وإيقاف فقط</label></div></div>"
            "<div class=\"field\"><label>نوع الرصيد</label><div class=\"pick\"><input type=\"radio\" name=\"mode\" id=\"m-t\" value=\"total\" checked><label for=\"m-t\">كلي</label>"
            "<input type=\"radio\" name=\"mode\" id=\"m-d\" value=\"daily\"><label for=\"m-d\">يومي (يتجدد)</label><input type=\"radio\" name=\"mode\" id=\"m-o\" value=\"open\"><label for=\"m-o\">مفتوح</label></div>"
            "<p class=\"cap\">كلي: مبلغ واحد يخلص. يومي: المبلغ يتجدد كل يوم (لو خلص ينتظر باجر). مفتوح: بلا سقف.</p></div>"
            "<div class=\"row2\"><div class=\"field\"><label>المبلغ ($) — الكلي أو اليومي</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"100\"><p class=\"cap\">لحد %s$ (مو للمفتوح)</p></div>"
            "<div class=\"field\"><label>حملات مسموحة باليوم</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"3\"><p class=\"cap\">من 1 إلى 50</p></div></div>"
            "<p class=\"cap\">لو وصل صرفه الحد (الكلي أو اليومي)، تتوقف حملاته تلقائياً ويطلع له «رصيدك خلص». الإنشاء بدون رسم.</p>"
            "<button class=\"btn\">%s إنشاء رابط المعلن</button></form>" % (_hid(csrf), opts, esc(_g(rs.get("max_allow_usd"))), U.ic("back", 20)))
    return U.shell("إضافة معلن", body, tab="add", name="إضافة معلن لحساب إعلاني", sub=rs.get("name") or "", back="/ag")


_STEP = {"active": (3, "ok"), "scheduled": (3, "ok"), "approved": (3, "ok"), "paused": (3, "ok"), "ended": (3, "ok"), "rejected": (3, "bad"), "review": (2, "wt"), "submitted": (1, "wt")}
_LAB = {"ok": "نشطة", "bad": "مرفوضة", "wt": "قيد المراجعة"}


def _camps(x):
    rv = x.get("reviews") if isinstance(x.get("reviews"), dict) else {}
    items = sorted([v for v in rv.values() if isinstance(v, dict)], key=lambda v: str(v.get("since") or ""), reverse=True)[:10]
    if not items: return "<p class=\"m\">لما يرفع المعلن حملة، تظهر هنا حالتها: انرفعت ← قيد المراجعة ← نشطة أو مرفوضة.</p>"
    out = []
    for v in items:
        st = str(v.get("state") or ""); step, cls = _STEP.get(st, (1, "idle"))
        def dot(i, lab):
            if cls == "bad" and i == 3: k, icn = "bad", "x"
            elif i < step or (i == step and cls == "ok") or (i == 3 and cls == "bad"): k, icn = "done", "check"
            elif i == step: k, icn = "now", ""
            else: k, icn = "", ""
            return "<div class=\"s %s\"><div class=\"dot\">%s</div>%s</div>" % (k, U.ic(icn, 16) if icn else "", esc(lab))
        l3 = "مرفوضة" if cls == "bad" else "نشطة"
        tl = "<div class=\"tl\">%s<div class=\"ln%s\"></div>%s<div class=\"ln%s\"></div>%s</div>" % (dot(1, "انرفعت"), " done" if step >= 2 else "", dot(2, "قيد المراجعة"), " done" if step >= 3 else "", dot(3, l3))
        why = ""
        if cls == "bad": why = "<div class=\"why\">%s سبب الرفض: %s</div>" % (U.ic("x", 16), esc(v.get("reason") or "تيك توك ما رجّع السبب بالـAPI؛ شوفه من إدارة الإعلانات."))
        out.append("<div class=\"camp\"><div class=\"t\"><b>%s</b><span class=\"bdg %s\">%s</span></div>%s%s<p class=\"cap\">%s$ · %s</p></div>"
                   % (esc(v.get("name") or "حملة"), cls, _LAB.get(cls, "غير معروفة"), tl, why, esc(_g(v.get("usd"))), esc(str(v.get("since") or "")[:16].replace("T", " "))))
    return "".join(out)


def _phone_row(csrf, x, back=""):
    """v154: رقم المعلن: أزرار اتصال/واتساب + فورم حفظ/مسح. الرقم يتخزّن دولي أرقام فقط."""
    did = str(x.get("delegate_id") or ""); ph = str(x.get("phone") or "")
    if not re.fullmatch(r"[0-9]{7,15}", ph): ph = ""
    btns = ("<div class=\"row2\" style=\"margin:8px 0\"><a class=\"btn\" href=\"tel:+%s\">%s اتصال</a><a class=\"btn g\" href=\"https://wa.me/%s\" rel=\"noopener\">%s واتساب</a></div>"
            % (ph, U.ic("phone", 18), ph, U.ic("wa", 18))) if ph else ""
    num = "<div dir=\"ltr\" style=\"font-size:1.05rem;font-weight:700;text-align:right\">+%s</div>" % esc(ph) if ph else "<p class=\"cap\">ما مسجّل رقم لهذا المعلن.</p>"
    frm = ("<form method=\"post\" action=\"/ag/phone\" autocomplete=\"off\">%s%s<input name=\"phone\" inputmode=\"tel\" dir=\"ltr\" maxlength=\"20\" value=\"%s\" placeholder=\"07701234567 أو +9647701234567\">"
           "<button class=\"btn g\" style=\"margin-top:6px\">%s</button></form>" % (_hid(csrf, id=did), ("<input type=\"hidden\" name=\"back\" value=\"%s\">" % esc(back)) if back else "", esc(ph), "حفظ الرقم" if ph else "إضافة رقم"))
    return num + btns + frm


def contacts_page(csrf, rs, items, note="", ok=""):
    """v154: «جهات اتصال المعلنين» (من أيقونة الثلاث خطوط): اسم كل معلن + رقمه + اتصال/واتساب."""
    rows = []
    for x in sorted(items or [], key=lambda v: str(v.get("label") or "")):
        did = str(x.get("delegate_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", did): continue
        rows.append("<div class=\"card\"><h2><a href=\"/ag/a/%s\" style=\"color:inherit\">%s</a></h2><p class=\"cap\">حساب <span dir=\"ltr\">%s</span></p>%s</div>"
                    % (esc(did), esc(x.get("label") or "معلن"), esc(x.get("ad_account")), _phone_row(csrf, x, "c")))
    body = (U.note("e", note) + U.note("o", ok) + "".join(rows)) if rows else (U.note("e", note) + U.note("o", ok) + "<div class=\"empty\">ما عندك معلنين بعد.</div>")
    return U.shell("جهات الاتصال", body, tab="", name="جهات اتصال المعلنين", sub=rs.get("name") or "", back="/ag")


def advertiser_page(csrf, rs, x, note="", ok="", fresh=None):
    did = str(x.get("delegate_id") or ""); _, cls, txt = adv_state(x)
    stt = x.get("stat") if isinstance(x.get("stat"), dict) else None; allow = float(x.get("allowance") or 0); md = dgm.mode_of(x)
    new = ("<div class=\"card\"><h2>%s هذا رابط «%s» الجديد</h2><p class=\"warn m\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية.</p><input readonly dir=\"ltr\" value=\"%s\"></div>" % (U.ic("check", 18), esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    info = "<p class=\"m\">حساب <span dir=\"ltr\">%s</span> · %s · آخر دخول: %s · دخل %d مرة%s</p>" % (esc(x.get("ad_account")), esc(dgm.ROLE_AR.get(x.get("role"), "")), esc(_ago(x.get("last_seen_at")) or "ما دخل بعد"), int(x.get("uses") or 0), " · 🔐 كلمة سر" if x.get("has_pwd") else "")
    head = "<div class=\"card\"><h2>%s <span class=\"bdg %s\">%s</span></h2>%s</div>" % (esc(x.get("label")), cls, esc(txt), info)
    head += "<div class=\"card\"><h2>%s هاتف المعلن</h2>%s</div>" % (U.ic("phone", 20), _phone_row(csrf, x))
    if x.get("role") == "admin" and stt:
        tot = float(stt.get("spend_today" if md == "daily" else "spend_total") or 0); pct = int(min(100, round(100 * tot / allow))) if allow > 0 and md != "open" else 0; left = max(0.0, allow - tot)
        tl = ("<div class=\"tiles\">%s%s%s</div>" % (_tile("c", "spend", "الصرف اليوم", esc(_sm(stt.get("spend_today"), stt))), _tile("p", "eye", "المشاهدات", _n(stt.get("impressions"))), _tile("g", "wa", "رسائل واتساب", _n(stt.get("results")))))
        bal = ("<div class=\"card\"><h2>%s رصيده وصرفه</h2><div class=\"big\">%s <small>%s</small></div>%s<p class=\"m\">%s · حملات اليوم %d من %d · آخر تحديث %s</p>%s</div>"
               % (U.ic("spend", 20), ("%s$ صرف اليوم" % esc(_g(tot))) if md == "open" else ("تم صرف %s$ %s" % (esc(_g(tot)), "اليوم" if md == "daily" else "")), ("· رصيده مفتوح بلا سقف" if md == "open" else "من %s$%s" % (esc(_g(allow)), " باليوم" if md == "daily" else "")),
                  "" if md == "open" else "<div class=\"bar%s\"><i style=\"width:%d%%\"></i></div>" % (" low" if pct >= 90 else "", pct),
                  "نوع الرصيد: مفتوح" if md == "open" else ("المتبقي: %s$ · %d%%%s" % (esc(_g(left)), pct, " · يتجدد باجر" if md == "daily" else "")), int(x.get("today_used") or 0), int(x.get("daily_limit") or 0), esc(str(stt.get("at") or "")[:16].replace("T", " ")),
                  ("<div class=\"err-box\">وصل سقف الصرف اليومي وانوقفت حملاته. يرجع يشتغل باجر (تشغّلها من جديد) أو غيّر له الرصيد.</div>" if md == "daily" else "<div class=\"err-box\">وصل سقف الصرف وانوقفت حملاته. ارفع الصرف المسموح أو خلّيه مفتوح ليرجع يشتغل.</div>") if x.get("spend_out") else ""))
        if str(stt.get("currency") or "USD")[:3] != "USD":      # v165: حساب بغير الدولار: الصرف بعملته، والرصيد المسموح بالدولار بدون نسبة/متبقٍ (ما نخلط عملتين)
            bal = ("<div class=\"card\"><h2>%s رصيده وصرفه</h2><div class=\"big\">تم صرف %s <small>(%s)</small></div><p class=\"m\">رصيده المسموح %s$ (بالدولار) · حساب بعملة %s، فالنسبة والمتبقي ما تنحسب هنا · حملات اليوم %d من %d · آخر تحديث %s</p></div>"
                   % (U.ic("spend", 20), esc(_sm(stt.get("spend_total"), stt)), "اليوم %s" % esc(_sm(stt.get("spend_today"), stt)), esc(_g(allow)), esc(str(stt.get("currency"))[:3]), int(x.get("today_used") or 0), int(x.get("daily_limit") or 0), esc(str(stt.get("at") or "")[:16].replace("T", " "))))
        mid = tl + bal + "<div class=\"card\"><h2>%s حالة حملاته (%d)</h2>%s</div>" % (U.ic("mega", 20), int(stt.get("campaigns") or 0), _camps(x))
    elif x.get("role") == "admin": mid = "<div class=\"card\"><p class=\"m\">الأرقام تظهر بعد أول حملة (تتحدّث كل 5 دقايق).</p></div>" + "<div class=\"card\"><h2>%s حالة حملاته</h2>%s</div>" % (U.ic("mega", 20), _camps(x))
    else: mid = "<div class=\"card\"><h2>معلن مشاهد</h2><p class=\"m\">يشوف حملات حسابه ويوقف/يشغّل فقط، بلا رفع حملات.</p></div>"
    sel = lambda r: " checked" if x.get("role") == r else ""
    mng = ("<div class=\"card\"><h2>إدارة المعلن</h2><form method=\"post\" action=\"/ag/update\" autocomplete=\"off\">%s<label>الصلاحية</label><div class=\"pick\"><input type=\"radio\" name=\"role\" id=\"u-a\" value=\"admin\"%s><label for=\"u-a\">أدمن</label>"
           "<input type=\"radio\" name=\"role\" id=\"u-v\" value=\"viewer\"%s><label for=\"u-v\">مشاهد</label></div><label style=\"margin-top:12px\">نوع الرصيد</label><div class=\"pick\"><input type=\"radio\" name=\"mode\" id=\"x-t\" value=\"total\"%s><label for=\"x-t\">كلي</label><input type=\"radio\" name=\"mode\" id=\"x-d\" value=\"daily\"%s><label for=\"x-d\">يومي</label><input type=\"radio\" name=\"mode\" id=\"x-o\" value=\"open\"%s><label for=\"x-o\">مفتوح</label></div><div class=\"row2\" style=\"margin-top:12px\"><div><label>المبلغ $ كلي/يومي (لحد %s$)</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\"></div>"
           "<div><label>حملات باليوم</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"%d\"></div></div><button class=\"btn\">حفظ</button></form>"
           "<form method=\"post\" action=\"/ag/rotate\">%s<button class=\"btn g\">رابط جديد (يبطل القديم)</button></form>%s<form method=\"post\" action=\"/ag/revoke\">%s<button class=\"btn no\">إيقاف المعلن</button></form>"
           "<details class=\"dz\"><summary>مسح المعلن</summary><form method=\"post\" action=\"/ag/delete\" onsubmit=\"return confirm('تمسح هذا المعلن نهائياً؟ ما ينرجع.')\">%s<button class=\"btn no\">امسح نهائياً</button></form></details></div>"
           % (_hid(csrf, id=did), sel("admin"), sel("viewer"), " checked" if md == "total" else "", " checked" if md == "daily" else "", " checked" if md == "open" else "", esc(_g(rs.get("max_allow_usd"))), esc("%g" % (0 if md == "open" else allow)), int(x.get("daily_limit") or 3), _hid(csrf, id=did),
              ("<form method=\"post\" action=\"/ag/pwdclear\">%s<button class=\"btn g\">امسح كلمة سره</button></form>" % _hid(csrf, id=did)) if x.get("has_pwd") else "", _hid(csrf, id=did), _hid(csrf, id=did)))
    return U.shell("المعلن %s" % (x.get("label") or ""), U.note("e", note) + U.note("o", ok) + new + head + mid + mng, tab="home", name=x.get("label") or "المعلن", sub=rs.get("name") or "", back="/ag")


def _money_by_cur(d):
    return " + ".join("%s %s" % (esc(_g(v)), esc(c)) for c, v in sorted(d.items())) or "—"


def go_page(url, agency=""):
    """v153: تحويل لتفويض تيك توك. الموقع يمنع form-action لغير نفسه (CSP) فتحويل POST لدومين تيك توك ينحظر بالمتصفح؛
    نرجّع صفحة 200 فيها meta refresh + رابط عادي (تنقّل عادي ما يخضع لـform-action)."""
    return page("تحويل لتيك توك", "<meta http-equiv=\"refresh\" content=\"0;url=%s\"><div class=\"c\"><h1>جاري التحويل لتيك توك…</h1><p>وكالة «%s»: سجّل بحساب الوكالة وعلّم على حساباتها ووافق.</p><p><a class=\"btn\" href=\"%s\" rel=\"noopener\">إذا ما تحوّلت، اضغط هنا</a></p></div>" % (esc(url), esc(agency), esc(url)))


def eff_bal(b):
    """v159: الرصيد الفعّال للحساب: رصيد الـBusiness Center (الوكالة) إذا انقرأ، وإلا رصيد الحساب نفسه. (القيمة، العملة، معرّف BC أو None)؛ ما انقرأ = (None, '', None)."""
    if not isinstance(b, dict): return None, "", None
    try:
        if b.get("bc_balance") is not None: return float(b["bc_balance"]), str(b.get("bc_currency") or b.get("currency") or "USD")[:3], (str(b.get("bc_id") or "") or None)
        if b.get("balance") is not None: return float(b["balance"]), str(b.get("currency") or "USD")[:3], None
    except Exception: pass
    return None, "", None


def wallet_page(csrf, rs, rows, names, info=None, note="", ok="", advs=None):
    """v153: «الوكالات»: الوكيل يربط وكالات تيك توك بنفسه (حتى max_agencies، كل وحدة حتى max_agency_accounts حساب) ويشوف رصيد كل وكالة والمجموع الكلي لكل عملة.
    الرصيد قراءة من تيك توك (يتحدّث كل 10 دقايق)؛ الحساب اللي ما انقرأ رصيده يظهر «غير متاح» ولا يدخل بالمجموع."""
    info = info if isinstance(info, dict) else {}
    sp = {}      # v153.9: صرف معلني الوكيل لكل حساب إعلاني {حساب: {عملة: [اليوم, الكلي]}} (من أرقام تيك توك المخزّنة لحملات معلنيه فقط)
    for x in advs or []:
        t = x.get("stat") if isinstance(x, dict) and isinstance(x.get("stat"), dict) else None
        if not t: continue
        try: d = sp.setdefault(str(x.get("ad_account") or ""), {}).setdefault(str(t.get("currency") or "USD")[:3], [0.0, 0.0]); d[0] += float(t.get("spend_today") or 0); d[1] += float(t.get("spend_total") or 0)
        except Exception: continue
    mx = int(info.get("max_agencies") or 10); mc = int(info.get("max_agency_accounts") or 30); n_ag = int(info.get("agencies") or 0)
    groups, order = {}, []
    for r in rows or []:
        ag = (str(r.get("agency") or "").strip() or None); k = ag or "\0"
        if k not in groups: groups[k] = {"name": ag or "حسابات خصّصتها الإدارة", "rows": [], "sum": {}, "n": 0, "ok": 0}; order.append(k)
        g = groups[k]; g["rows"].append(r); g["n"] += 1
        for c, v in sp.get(str(r.get("account") or ""), {}).items():
            q = g.setdefault("sp", {}).setdefault(c, [0.0, 0.0]); q[0] += v[0]; q[1] += v[1]
        v, c, bcid = eff_bal(r.get("bal"))
        if v is not None:      # v159: حسابات نفس الـBC تشارك نفس الرصيد: نجمعه مرة وحدة للـBC (مو لكل حساب)
            g["ok"] += 1
            if bcid:
                if bcid not in g.setdefault("bcs", set()): g["bcs"].add(bcid); g["sum"][c] = g["sum"].get(c, 0.0) + v
            else: g["sum"][c] = g["sum"].get(c, 0.0) + v
    order.sort(key=lambda k: (k == "\0", groups[k]["name"]))
    grand = {}
    for g in groups.values():
        for c, v in g["sum"].items(): grand[c] = grand.get(c, 0.0) + v
    tot = sum(g["n"] for g in groups.values()); okn = sum(g["ok"] for g in groups.values())
    top = ("<div class=\"grand\"><div class=\"m\">مجموع رصيد كل الوكالات</div><div class=\"amt\">%s</div><p class=\"cap\">%d وكالة · %d حساب إعلاني (انقرأ رصيد %d)</p></div>" % (_money_by_cur(grand), n_ag, tot, okn))
    last = info.get("last") if isinstance(info.get("last"), dict) else None; st = ""
    if last and last.get("status") in ("pending", "processing"):
        st = U.note("o", "جاري ربط وكالة «%s» من تيك توك… (دقيقة تقريباً) حدّث الصفحة." % (last.get("agency") or ""))
    elif last and last.get("status") == "done" and ok == "": st = U.note("o", "آخر ربط (%s): %s" % (last.get("agency") or "", last.get("message") or "تم"))
    elif last and last.get("status") in ("failed", "expired") and note == "": st = U.note("e", "آخر ربط (%s) ما نجح: %s" % (last.get("agency") or "", last.get("message") or ""))
    busy = bool(last and last.get("status") in ("pending", "processing"))
    if n_ag >= mx: add = "<div class=\"agc\"><div class=\"sub\">وصلت أقصى عدد وكالات (%d). شيل وكالة لو تبي تضيف ثانية.</div></div>" % mx
    else:
        add = ("<form class=\"agc\" method=\"post\" action=\"/ag/agency/start\" autocomplete=\"off\">%s<div class=\"h\"><b>＋ ربط وكالة تيك توك</b><span class=\"sub\">%d من %d</span></div>"
               "<label>اسم الوكالة (مثلاً: نور)</label><input name=\"agency\" maxlength=\"40\" required><p class=\"cap\">تفتح لك صفحة تيك توك: سجّل بحساب الوكالة، علّم على حساباتها الإعلانية (%s، دولار أو دينار) ووافق. بعدها ترجع هنا وتنربط تلقائياً.</p>"
               "<button class=\"btn\"%s>اربط الوكالة بتيك توك</button></form>" % (_hid(csrf), n_ag, mx, ("كل حسابات الوكالة" if mc >= 1000 else "حتى %d حساب" % mc), " disabled" if busy else ""))
    cards = []
    for k in order:
        g = groups[k]; lines = []
        for r in g["rows"]:
            a = str(r.get("account") or ""); ev, ec, ebc = eff_bal(r.get("bal"))
            val = (("%s %s" % (esc(_g(ev)), esc(ec))) + (" <span class=\"cap\">(رصيد الوكالة)</span>" if ebc else "")) if ev is not None else "غير متاح"
            spl = " · ".join("%s %s (اليوم %s)" % (esc(_g(v[1])), esc(c), esc(_g(v[0]))) for c, v in sorted(sp.get(a, {}).items()))
            lines.append("<div class=\"ac\"><span>%s <span dir=\"ltr\" class=\"cap\">#%s</span>%s</span><b>%s</b></div>" % (esc(names.get(a) or "حساب تيك توك"), esc(a), ("<div class=\"cap\">الصرف: %s</div>" % spl) if spl else "", val))
        rm = "" if k == "\0" else ("<form method=\"post\" action=\"/ag/agency/remove\" onsubmit=\"return confirm('تشيل هذي الوكالة من موقعك؟ الحسابات تبقى مربوطة والمعلنون القدامى ما يتأثرون.')\">%s<input type=\"hidden\" name=\"agency\" value=\"%s\"><button class=\"btn no\">🗑 إزالة الوكالة</button></form>" % (_hid(csrf), esc(g["name"])))
        cap = (" · %d من %d" % (g["n"], mc)) if k != "\0" and mc < 1000 else ""
        cards.append("<div class=\"agc\"><div class=\"h\"><div><b>%s</b><div class=\"sub\">%d حساب%s · انقرأ رصيد %d</div><div class=\"sub\">الصرف: %s</div></div><div class=\"amt\">%s</div></div><details><summary class=\"cap\" style=\"cursor:pointer;margin-top:8px\">تفاصيل الحسابات</summary>%s%s</details></div>"
                     % (esc(g["name"]), g["n"], cap, g["ok"], (" + ".join("%s %s (اليوم %s)" % (esc(_g(v[1])), esc(c), esc(_g(v[0]))) for c, v in sorted((g.get("sp") or {}).items())) or "ما في صرف مسجّل"), _money_by_cur(g["sum"]), "".join(lines), rm))
    body = (U.note("e", note) + U.note("o", ok) + st + top + add + ("".join(cards) or "<div class=\"empty\">ما عندك وكالات بعد. اربط أول وكالة من فوق.</div>") +
            "<p class=\"cap\">الرصيد قراءة من تيك توك لكل حساب إعلاني ويتحدّث كل 10 دقايق تقريباً. «الصرف» = صرف حملات معلنيك على هذي الحسابات (اليوم / الكلي). المجاميع تنفصل حسب العملة (ما نجمع دولار مع دينار).</p>")
    return U.shell("الوكالات", body, tab="wallet", name="الوكالات", sub=rs.get("name") or "")


def _bal_txt(r):
    v, c, bcid = eff_bal(r.get("bal"))
    return (("%s %s" % (_g(v), c)) + (" (رصيد الوكالة)" if bcid else "")) if v is not None else "غير متاح"


def launch_pick_page(csrf, rs, rows, names):
    """v155: اختيار الوكالة (حساب إعلاني) اللي يرفع عليها الوكيل حملة. السقف رصيد الوكالة المقروء من تيك توك."""
    groups = {}
    for r in sorted(rows or [], key=lambda v: (str(v.get("agency") or "\uffff"), str(v.get("account")))):
        a = str(r.get("account") or "")
        if not re.fullmatch(r"[0-9]{5,25}", a): continue
        groups.setdefault(str(r.get("agency") or "بدون وكالة"), []).append(r)
    cards = []
    for g, lst in groups.items():
        items = "".join("<a class=\"card\" href=\"/ag/launch/%s\" style=\"display:block;color:inherit;text-decoration:none\"><b>%s</b><div class=\"sub\" dir=\"ltr\" style=\"text-align:right\">%s</div><p class=\"cap\">الرصيد: %s</p></a>"
                        % (esc(r["account"]), esc(names.get(str(r["account"])) or r["account"]), esc(r["account"]), esc(_bal_txt(r))) for r in lst)
        cards.append("<h2 style=\"margin:14px 0 6px\">%s</h2>%s" % (esc(g), items))
    body = "".join(cards) or "<div class=\"empty\">ما عندك وكالات مخصّصة بعد.</div>"
    return U.shell("ارفع حملة", "<p class=\"cap\">اختار الوكالة اللي تريد ترفع عليها. الميزانية ما تتقيّد برصيد الوكالة، والصرف الفعلي ينوقف لما يخلص رصيدها.</p>" + body, tab="", name="ارفع حملة", sub=rs.get("name") or "", back="/ag")


def _dc_rows(camps):
    """v158: حملات الوكيل المباشرة (من عامل القراءة) كقائمة مسطّحة: النشطة أول ثم الأكثر صرفاً."""
    rows = []
    for g in camps or []:
        if not isinstance(g, dict): continue
        for c in g.get("camps") or []:
            if isinstance(c, dict) and re.fullmatch(r"[0-9]{4,25}", str(c.get("id") or "")): rows.append({**c, "_agency": g.get("agency"), "_account": g.get("account")})
    rows.sort(key=lambda c: (0 if c.get("code") == "on" else 1, -float(c.get("spend") or 0)))
    return rows


def _dc_status(c):
    rv = str(c.get("review") or "")
    if rv == "rejected": return "bad", "مرفوضة", str(c.get("review_reason") or "")
    if rv == "review": return "", "قيد المراجعة", ""
    return ("ok" if c.get("code") == "on" else ""), (str(c.get("label") or "") or "غير معروفة"), ""


def _money(v, cur):
    if v is None: return "—"
    cur = str(cur or "USD")[:3]
    return ("%s$" % _g(v)) if cur == "USD" else ("%s %s" % (_g(v), cur))


def _dc_verdict(c):
    """v160: حكم النجاح بنفس قواعد المعلن (dgm.verdict): ناجحة / تجيب نتائج / ضعيفة / جديدة / متوقفة. المرفوضة/قيد المراجعة بدون حكم."""
    if str(c.get("review") or "") in ("rejected", "review"): return ""
    try: v = dgm.verdict(c, c.get("currency") or "USD")
    except Exception: return ""
    return "<span class=\"bdg %s\">%s %s</span>" % ("ok" if v == "strong" else "bad" if v == "weak" else "", dgm.EMOJI.get(v, ""), esc(dgm.VERDICT_AR.get(v, v)))


def _dc_btns(csrf, c):
    """v160: ⏸ إيقاف (نشطة/قيد الانتظار) أو ▶ تشغيل (متوقفة غير مرفوضة) + 🗑 مسح (يوقف الحملة ويخفيها من لوحة الوكيل)."""
    cid = str(c.get("id") or ""); rv = str(c.get("review") or "")
    on = c.get("code") in ("on", "warn", "wait")
    b = ""
    if rv != "rejected" or on:
        b += "<form method=\"post\" action=\"/ag/camp/status\" style=\"flex:1;margin:0\">%s<button class=\"btn %s\" style=\"margin-top:10px;padding:12px;font-size:.95rem\" type=\"submit\">%s</button></form> " % (_hid(csrf, cid=cid, to="pause" if on else "resume"), "g" if on else "", "⏸ إيقاف" if on else "▶ تشغيل")
    b += ("<form method=\"post\" action=\"/ag/camp/hide\" style=\"flex:1;margin:0\" onsubmit=\"return confirm('توقّف الحملة وتختفي من لوحتك؟ ما تنحذف من تيك توك.')\">%s<button class=\"btn no\" style=\"margin-top:10px;padding:12px;font-size:.95rem\" type=\"submit\">🗑 مسح</button></form>" % _hid(csrf, cid=cid))
    return "<div style=\"display:flex;gap:8px\">%s</div>" % b


def _dc_card(c, csrf=""):
    cls, lab, why = _dc_status(c); cur = c.get("currency") or "USD"; msg = c.get("results_kind") == "messages"
    tl = "<div class=\"tiles\">%s%s%s%s</div>" % (_tile("c", "spend", "صرف اليوم", esc(_money(c.get("spend_today"), cur))), _tile("p", "spend", "الصرف الكلي", esc(_money(c.get("spend"), cur))),
                                                  _tile("p", "eye", "المشاهدات", _n(c.get("impressions"))), _tile("g", "wa", "رسائل واتساب" if msg else "النتائج", _n(c.get("results"))))
    wh = ("<div class=\"why\">%s سبب الرفض: %s</div>" % (U.ic("x", 16), esc(why or "تيك توك ما رجّع السبب بالـAPI؛ شوفه من إدارة الإعلانات."))) if cls == "bad" else ""
    return ("<div class=\"card\"><div class=\"t\"><b>%s</b><span class=\"bdg %s\">%s</span> %s</div><p class=\"cap\"><span class=\"bdg ok\">🏷️ حملة الوكيل</span> %s · <span dir=\"ltr\">%s</span></p>%s%s"
            "<p class=\"cap\">%s · آخر تحديث: %s</p>%s</div>"
            % (esc(c.get("name") or "حملة"), cls, esc(lab), _dc_verdict(c), esc(c.get("_agency") or ""), esc(c.get("_account") or ""), tl, wh,
               ("سعر الرسالة: %s" % esc(_money(c.get("cpr"), cur))) if c.get("cpr") is not None else "سعر النتيجة: —", esc(str(c.get("at") or "")[:16].replace("T", " ") or "—"), _dc_btns(csrf, c) if csrf else ""))


def direct_summary(camps):
    """v158: بطاقة ملخص «حملاتي المباشرة» للرئيسية (تظهر فقط لما في حملات مقروءة)."""
    rows = _dc_rows(camps)
    if not rows: return ""
    sp, tot, res = {}, {}, 0.0
    for c in rows:
        cur = str(c.get("currency") or "USD")[:3]
        sp[cur] = sp.get(cur, 0.0) + float(c.get("spend_today") or 0); tot[cur] = tot.get(cur, 0.0) + float(c.get("spend") or 0); res += float(c.get("results") or 0)
    f = lambda d: " + ".join(_money(round(v, 2), k) for k, v in sorted(d.items()))
    on = len([c for c in rows if _dc_status(c)[0] == "ok"])
    return ("<a class=\"card\" href=\"/ag/campaigns\" style=\"display:block;color:inherit;text-decoration:none\"><h2>🏷️ حملاتي المباشرة (حملة الوكيل)</h2><div class=\"tiles\">%s%s%s</div>"
            "<p class=\"cap\">%d حملة (%d نشطة) · الصرف الكلي %s · اضغط للتفاصيل</p></a>"
            % (_tile("c", "spend", "صرف اليوم", esc(f(sp))), _tile("p", "mega", "الحملات", _n(len(rows))), _tile("g", "wa", "نتائج/رسائل", _n(res)), len(rows), on, esc(f(tot))))


def campaigns_page(csrf, rs, items, names, note="", ok="", camps=None):
    """v155: «حملاتي»: الحملات اللي رفعها الوكيل مباشرة (الحالة من تيك توك بعد المراجعة، مو نجاح مزيف)."""
    from .pages import ACT_STAT
    rows = []
    for r in items or []:
        aid = str(r.get("action_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", aid): continue
        st = str(r.get("status") or ""); cls = "ok" if st == "done" else "bad" if st == "failed" else ""
        rows.append("<a class=\"card\" href=\"/ag/action/%s\" style=\"display:block;color:inherit;text-decoration:none\"><b>%s</b> <span class=\"bdg %s\">%s</span><p class=\"cap\">%s · %s %s · %s</p></a>"
                    % (esc(aid), esc(r.get("name") or "حملة"), cls, esc(ACT_STAT.get(st, st)), esc(r.get("agency") or names.get(str(r.get("ad_account"))) or r.get("ad_account")), esc(_g(r.get("usd_total"))), esc(r.get("currency") or "USD"), esc(str(r.get("created_at") or "")[:16])))
    dc = _dc_rows(camps)
    top = ("<h2 style=\"margin:6px 0\">🏷️ حملاتي المباشرة</h2>" + "".join(_dc_card(c, csrf) for c in dc[:60]) + "<p class=\"cap\">الأرقام من تيك توك وتتحدّث كل ≤5 دقايق. «رسائل واتساب» = النتائج كما يرجعها تيك توك.</p>") if dc else (
        "<p class=\"cap\">🏷️ أرقام حملاتك المباشرة (صرف/مشاهدات/رسائل) تظهر هنا بعد أول قراءة من تيك توك (≤5 دقايق من انتهاء الرفع).</p>" if rows else "")
    body = U.note("e", note) + U.note("o", ok) + top + (("<h2 style=\"margin:14px 0 6px\">سجل عمليات الرفع</h2>" if dc else "") + ("".join(rows) or "<div class=\"empty\">ما رفعت حملات مباشرة بعد.</div>")) + "<a class=\"fab\" href=\"/ag/launch\">%s ارفع حملة</a>" % U.ic("plus", 20)
    return U.shell("حملاتي", body, tab="", name="حملاتي", sub=rs.get("name") or "", back="/ag")


def mail_card(csrf, mail):
    """v169: «التقارير على الإيميل». mail = None (ما انقرأت) | {} (ما سجّل) | {email,verified,pending,enabled,hours,alerts}."""
    from . import rs_mail as M
    if mail is None: return ""
    mail = mail or {}; em = str(mail.get("email") or "")
    newf = ("<form method=\"post\" action=\"/ag/mail/req\" autocomplete=\"off\">%s<label>إيميلك</label><input type=\"email\" name=\"email\" maxlength=\"120\" dir=\"ltr\" required value=\"%s\">"
            "<button class=\"btn\">أرسل رمز التأكيد</button></form>" % (_hid(csrf), esc(em)))
    head = "<h2>📧 التقارير على الإيميل</h2>"
    if mail.get("verified"):
        hrs = set(int(h) for h in (mail.get("hours") or []))
        boxes = "".join("<label class=\"cb\"><input type=\"checkbox\" name=\"h\" value=\"%d\"%s> %s</label>" % (h, " checked" if h in hrs else "", esc(M.SLOT_AR[h])) for h in M.SLOTS)
        body = ("<p class=\"m\">✅ الإيميل مؤكَّد: <b dir=\"ltr\">%s</b></p><form method=\"post\" action=\"/ag/mail/prefs\">%s"
                "<label class=\"cb\"><input type=\"checkbox\" name=\"on\" value=\"1\"%s> فعّل التقارير</label><label style=\"margin-top:10px\">أوقات التقرير (بتوقيت بغداد)</label>%s"
                "<label class=\"cb\" style=\"margin-top:10px\"><input type=\"checkbox\" name=\"al\" value=\"1\"%s> تنبيه فوري (سقف صرف، حملة مرفوضة، حد حملات اليوم)</label>"
                "<button class=\"btn\">احفظ</button></form><details style=\"margin-top:12px\"><summary style=\"cursor:pointer\">غيّر الإيميل</summary>%s</details>"
                % (esc(em), _hid(csrf), " checked" if mail.get("enabled") else "", boxes, " checked" if mail.get("alerts") else "", newf.replace(esc(em), "")))
    elif mail.get("pending"):
        body = ("<p class=\"m\">انرسل رمز من 6 أرقام إلى <b dir=\"ltr\">%s</b> (يوصل خلال دقيقة، شوف الـSpam). اكتبه هنا:</p>"
                "<form method=\"post\" action=\"/ag/mail/verify\" autocomplete=\"off\">%s<input name=\"code\" inputmode=\"numeric\" maxlength=\"6\" dir=\"ltr\" required><button class=\"btn\">أكّد</button></form>"
                "<details style=\"margin-top:12px\"><summary style=\"cursor:pointer\">إيميل غلط؟ غيّره</summary>%s</details>" % (esc(em), _hid(csrf), newf))
    else:
        body = "<p class=\"m\">استلم تقرير بحالة معلنيك على إيميلك عدة مرات باليوم (10 ص، 2 ظ، 5 ع، 8 م، 10 م) + تنبيه فوري لو صار شي يحتاج تدخل.</p>" + newf
    return "<div class=\"card\">%s%s</div>" % (head, body)


def me_page(csrf, rs, ok="", note="", mail=None):
    t = rs.get("totals") or {}
    pw = ("<p class=\"m\">رابطك محمي بكلمة سر.</p>" if rs.get("has_pwd") else
          "<details><summary style=\"cursor:pointer;font-weight:700\">احمِ رابطك بكلمة سر (اختياري)</summary><form method=\"post\" action=\"/ag/pwd\" autocomplete=\"off\">%s<label style=\"margin-top:12px\">كلمة السر</label><input type=\"password\" name=\"pwd\" maxlength=\"64\" required autocomplete=\"new-password\">"
          "<label style=\"margin-top:10px\">أعدها</label><input type=\"password\" name=\"pwd2\" maxlength=\"64\" required autocomplete=\"new-password\"><button class=\"btn\">احفظ</button></form></details>" % _hid(csrf))
    kv = ("<dl class=\"kv\"><dt>الوكيل</dt><dd>%s</dd><dt>المدينة</dt><dd>%s</dd><dt>المعلنون</dt><dd>%s</dd><dt>الصرف اليوم</dt><dd>%s$</dd><dt>الحسابات المخصّصة لك</dt><dd>%d</dd></dl>"
          % (esc(rs.get("name")), esc(rs.get("city") or "—"), _n(t.get("n")), esc(_g(t.get("spend_today"))), len(rs.get("accounts") or [])))
    out = "<form method=\"post\" action=\"/ag/logout\">%s<button class=\"btn g\">تسجيل الخروج</button></form>" % _hid(csrf)
    return U.shell("حسابي", U.note("e", note) + U.note("o", ok) + "<div class=\"card\"><h2>%s حسابي</h2>%s</div><div class=\"card\">%s</div>%s%s" % (U.ic("user", 20), kv, pw, mail_card(csrf, mail), out), tab="me", name="حسابي", sub=rs.get("name") or "")


def owner_page(csrf, items, accounts, note="", ok="", fresh=None, agmap=None):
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
        info = "المعلنون %d (فعّال %d) · صرف اليوم %s$ · حملات %d · وكالات %d من %d · آخر دخول: %s%s" % (int(t.get("n") or 0), int(t.get("active") or 0), _g(t.get("spend_today")), int(float(t.get("campaigns") or 0)), int(x.get("agencies") or 0), int(x.get("max_agencies") or 10), _ago(x.get("last_seen_at")) or "ما دخل بعد", " · 🔐 كلمة سر" if x.get("has_pwd") else "")
        act = ""
        if not x.get("revoked"):
            act = ("<details><summary>إدارة</summary><form method=\"post\" action=\"/resellers/update\" autocomplete=\"off\">%s<label>الاسم</label><input name=\"name\" maxlength=\"60\" value=\"%s\" required><label>المدينة</label><input name=\"city\" maxlength=\"40\" value=\"%s\">"
                   "<label>الحسابات المخصّصة</label>%s<div class=\"two\"><div><label>أقصى عدد معلنين</label><input name=\"mx\" inputmode=\"numeric\" dir=\"ltr\" value=\"%d\"></div><div><label>أقصى صرف لكل معلن $</label><input name=\"mxa\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\"></div></div><button>حفظ</button></form>"
                   "<div class=\"btns\"><form method=\"post\" action=\"/resellers/rotate\">%s<button class=\"g\">🔄 رابط جديد</button></form>%s<form method=\"post\" action=\"/resellers/revoke\" onsubmit=\"return confirm('توقف الوكيل؟ معلنوه يبقون شغالين.')\">%s<button class=\"no\">⛔ إيقاف الوكيل</button></form></div></details>"
                   % (_hid(csrf, id=rid), esc(x.get("name")), esc(x.get("city")), boxes(sel), int(x.get("max_advertisers") or 50), esc(_g(x.get("max_allow_usd"))), _hid(csrf, id=rid),
                      ("<form method=\"post\" action=\"/resellers/pwdclear\">%s<button class=\"g\">🧹 امسح كلمة سره</button></form>" % _hid(csrf, id=rid)) if x.get("has_pwd") else "", _hid(csrf, id=rid)))
        if not x.get("revoked"):
            act += ("<details><summary>🏢 حدود الوكالات</summary><form method=\"post\" action=\"/resellers/limits\" autocomplete=\"off\">%s<div class=\"two\"><div><label>أقصى عدد وكالات</label><input name=\"ma\" inputmode=\"numeric\" dir=\"ltr\" value=\"%d\"></div>"
                    "<div><label>أقصى حسابات لكل وكالة</label><input name=\"mc\" inputmode=\"numeric\" dir=\"ltr\" value=\"%d\"></div></div><button>حفظ الحدود</button></form></details>"
                    % (_hid(csrf, id=rid), int(x.get("max_agencies") or 10), int(x.get("max_agency_accounts") or 30)))
        if not x.get("revoked"):
            adbox = "".join("<label class=\"cb\"><input type=\"checkbox\" name=\"ad_%s\" value=\"1\"%s> %s · %s%s</label>" % (esc(a.get("external_id")), " checked" if a.get("external_id") in sel and not ((agmap or {}).get(rid) or {}).get(a.get("external_id")) else "",
                            esc(a.get("name") or a.get("external_id")), esc(a.get("external_id")), (" · " + esc(a.get("currency"))) if a.get("currency") else "") for a in accounts)
            act += ("<details><summary>🔗 ربط وكالة موجودة بهذا الوكيل</summary><form method=\"post\" action=\"/resellers/adopt\" autocomplete=\"off\">%s<label>اسم الوكالة</label><input name=\"agency\" maxlength=\"40\" required placeholder=\"مثلاً: نور\">"
                    "<label>حسابات هذي الوكالة (المعلّمة تنخصّص له وتنسمّى)</label>%s<button>اربط الوكالة بالوكيل</button></form></details>" % (_hid(csrf, id=rid), adbox))
        if not x.get("revoked") and sel:
            mp = (agmap or {}).get(rid) or {}; nm = {str(a.get("external_id")): str(a.get("name") or "") for a in accounts}
            ins = "".join("<label>%s · <span dir=\"ltr\">%s</span></label><input name=\"ag_%s\" maxlength=\"40\" list=\"agl\" value=\"%s\" placeholder=\"اسم الوكالة (مثلاً: نور)\">" % (esc(nm.get(a) or "حساب"), esc(a), esc(a), esc(mp.get(a) or "")) for a in sorted(sel))
            act += ("<details><summary>🏷 أسماء الوكالات (لصفحة الرصيد)</summary><form method=\"post\" action=\"/resellers/agency\" autocomplete=\"off\">%s%s<datalist id=\"agl\">%s</datalist><button>حفظ الأسماء</button></form></details>"
                    % (_hid(csrf, id=rid), ins, "".join("<option value=\"%s\">" % esc(v) for v in sorted({v for m in (agmap or {}).values() for v in m.values() if v}))))
        rows.append("<div class=\"c\"><h2>%s <span class=\"chip %s\">%s</span></h2><p class=\"m\">%s · %d حساب مخصّص</p><p class=\"m\">%s</p>%s</div>" % (esc(x.get("name")), "off" if x.get("revoked") else "ok", "موقوف" if x.get("revoked") else esc(x.get("city") or "فعّال"), esc(info), len(sel), "", act))
    head = ("<div class=\"c\"><h1>🌍 الوكلاء</h1><p class=\"m\">كل وكيل (بغداد، دبي…) عنده رابط وكلمة سر، يضيف معلنين <b>على الحسابات اللي تخصّصها له فقط</b> ويشوف معلنيه وأرقامهم. أنت تشوف كل شي. "
            "<a href=\"/agents\">‹ المعلنون المباشرون</a></p></div>")
    return page("الوكلاء", head + _m("e", note) + _m("o", ok) + new + form + "".join(rows))
