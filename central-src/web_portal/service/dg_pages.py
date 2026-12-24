# -*- coding: utf-8 -*-
"""صفحات «الوكيل» (v122): واجهة العميل (/d/*) ولوحة المالك (/agents). كل نص متغيّر يمر عبر esc().
واجهة الوكيل تعرض حساباً واحداً فقط، وما تعرض شي من حساب المالك (لا إيميل ولا قائمته ولا حساباته الثانية)."""
import re
from . import delegate as dgm
from .pages import esc, page, LOGO, ACT_STAT, _money, _ago


def _m(kind, text): return "<p class=\"%s\">%s</p>" % ("e" if kind == "e" else "o", esc(text)) if text else ""


def _hid(csrf, **kv): return "<input type=\"hidden\" name=\"csrf\" value=\"%s\">" % esc(csrf) + "".join("<input type=\"hidden\" name=\"%s\" value=\"%s\">" % (esc(k), esc(v)) for k, v in kv.items())


def invalid_page(state="none"):
    t = {"revoked": "تم إلغاء هذا الرابط من صاحب الحساب.", "expired": "انتهت صلاحية هذا الرابط.", "locked": "محاولات خاطئة كثيرة. جرّب بعد 15 دقيقة."}.get(state, "الرابط غير صحيح أو ملغى. اطلب رابطاً جديداً من صاحب الحساب.")
    return page("الرابط غير متاح", "<div class=\"c\"><h1>🔒 الرابط غير متاح</h1><p>%s</p></div>" % esc(t))


def pwd_page(csrf, token, label, error=""):
    return page("كلمة السر", "<div class=\"c\"><h1>🔐 %s</h1><p class=\"m\">هذا الرابط محمي بكلمة سر. اكتبها للدخول.</p>%s<form method=\"post\" action=\"/d/login\" autocomplete=\"off\">%s"
                "<label>كلمة السر</label><input type=\"password\" name=\"password\" maxlength=\"64\" required autocomplete=\"current-password\"><button>دخول</button></form></div>"
                % (esc(label), _m("e", error), _hid(csrf, t=token)))


def menu_html(w, csrf):
    """قائمة الوكيل المصغّرة: اسمه ودوره فقط + خروج. ما تكشف أي شي عن حساب المالك."""
    out = "<form method=\"post\" action=\"/d/logout\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">خروج</button></form>" % esc(csrf)
    kv = "<dl class=\"kv\"><dt>الاسم</dt><dd>%s</dd><dt>الصلاحية</dt><dd>%s</dd></dl>" % (esc(w.get("label")), esc(dgm.ROLE_AR.get(w.get("role"), "")))
    return ("<a class=\"burger\" href=\"#menu\" aria-label=\"القائمة\"><i></i><i></i><i></i></a><div class=\"menu\" id=\"menu\"><a class=\"back\" href=\"#\" aria-label=\"إغلاق\"></a><div class=\"sheet\">"
            "<div class=\"hd\"><b>القائمة</b><a href=\"#\" aria-label=\"إغلاق\">×</a></div><h3>تنقّل</h3><nav class=\"mnav\"><a class=\"ni k-pink\" href=\"/d\"><span>اللوحة</span></a>%s</nav><h3>حسابي</h3>%s%s</div></div>"
            % ("<a class=\"ni k-blue\" href=\"/d/launch\"><span>ارفع حملة</span></a>" if w.get("role") == "admin" else "", kv, out))


def _allow_line(d):
    if d.get("role") != "admin": return ""
    md = dgm.mode_of(d)
    if md == "open": return "<span class=\"chip\">رصيد الرفع: مفتوح بلا سقف</span>"
    left = max(0.0, float(d.get("allowance") or 0) - float(d.get("spent") or 0))
    return "<span class=\"chip\">متاح للرفع %s: %s$ من %s$</span>" % ("اليوم" if md == "daily" else "", esc("%g" % round(left, 2)), esc("%g" % float(d.get("allowance") or 0)))


_APPR = {"submitted": ("", "📨 تم الرفع"), "review": ("", "⏳ قيد المراجعة"), "rejected": ("off", "🚫 تم رفض الحملة"), "active": ("ok", "✅ تم التنشيط — نشطة حالياً"), "scheduled": ("ok", "✅ تم التنشيط — تبدأ بموعدها"), "approved": ("ok", "✅ تم التنشيط")}


def _state_of(x, rv):
    """v153.3: حالة الحملة الحقيقية (تم الرفع / قيد المراجعة / نشطة / مرفوضة) = قراءة الحملات الحية أولاً، وإلا ما حفظه العامل بـreviews. None = غير معروفة (ما نخمّن)."""
    s = x.get("review")
    if s in _APPR: return s, x.get("review_reason")
    v = (rv or {}).get(str(x.get("id") or "")) if isinstance(rv, dict) else None
    if isinstance(v, dict) and v.get("state") in _APPR: return v["state"], v.get("reason")
    return None, None


def _appr_chip(x, rv=None):
    """v146/v153.3: حالة الموافقة الحقيقية من تيك توك. شغّالة ≠ معتمدة: الحملة النشطة بتشغيلها بس بدون حالة مراجعة معروفة تظهر «تم الرفع — حالة المراجعة غير متاحة» (بلا تخمين). المتوقفة/المنتهية = ما نعرض شي."""
    if x.get("code") not in ("on", "warn", "wait"): return ""
    state, reason = _state_of(x, rv)
    k = _APPR.get(state)
    if not k: return "<br><span class=\"chip\">📨 تم الرفع — حالة المراجعة غير متاحة الآن</span>"
    why = (" — " + esc(reason)) if state == "rejected" and reason else ""
    return "<br><span class=\"chip %s\">%s%s</span>" % (k[0], k[1], why)


def _verdict_chip(v): return "<span class=\"chip %s\">%s %s</span>" % ("ok" if v == "strong" else "off" if v == "weak" else "", dgm.EMOJI.get(v, ""), esc(dgm.VERDICT_AR.get(v, v)))


def _camp_rows(csrf, st, cur, f="all", acct="", rv=None):
    if not isinstance(st, dict): return "<div class=\"c\"><h2>حملات الحساب</h2><p class=\"m\">قراءة الحملات غير متاحة حالياً. حاول بعد شوي.</p></div>", None
    s = st.get("status")
    if s in ("pending", "processing"):
        return "<div class=\"c\"><h2>حملات الحساب</h2><p class=\"m\">جاري قراءة الحملات من تيك توك… ثواني.</p><span class=\"dots\"><i></i><i></i><i></i></span></div>", None
    if s != "done" or not isinstance(st.get("result"), dict):
        return "<div class=\"c\"><h2>حملات الحساب</h2><div class=\"warn\">ما قدرت أقرأ الحملات: %s</div><p><a href=\"/d?refresh=1\">تحديث</a></p></div>" % esc(st.get("message") or "خطأ"), None
    r = st["result"]; cur = (r.get("currency") or cur or "USD")[:3]; kept, hidden = dgm.visible(r.get("items")); summ = dgm.summarize(kept, cur); summ["hidden"] = hidden
    if not summ["rows"] and hidden: return "<div class=\"c\"><h2>حملات الحساب</h2><div class=\"empty\">ما في حملات شغّالة أو متوقفة حديثاً.</div><p class=\"m\">أُخفيت %d حملة متوقفة من أكثر من يومين.</p></div>" % hidden, summ
    if not summ["rows"]: return "<div class=\"c\"><h2>حملات الحساب</h2><div class=\"empty\">تيك توك رجّع 0 حملة لهذا الحساب%s.</div><p class=\"m\">إذا تتوقع حملات هنا، تأكد من رقم الحساب مع صاحب الرابط.</p></div>" % ((" (%s)" % esc(acct)) if acct else ""), summ
    allr = summ["rows"]; act = [x for x in allr if x.get("code") in ("on", "wait")]; ina = [x for x in allr if x.get("code") not in ("on", "wait")]
    f = f if f in ("on", "off") else "all"; shown = act if f == "on" else ina if f == "off" else allr
    tabs = "<p class=\"btns\">%s</p>" % " ".join("<a class=\"b%s\" href=\"/d%s\">%s</a>" % ("" if f == k else " g", "" if k == "all" else "?f=" + k, esc(t)) for k, t in (("all", "الكل (%d)" % len(allr)), ("on", "النشطة (%d)" % len(act)), ("off", "غير النشطة (%d)" % len(ina))))
    rows = []
    for i, x in enumerate(shown):
        cid = str(x.get("id") or "")
        if not re.fullmatch(r"[0-9]{5,25}", cid): continue
        on = x.get("code") in ("on", "warn", "wait")
        btn = "<form method=\"post\" action=\"/d/status\" class=\"inl\">%s<button class=\"%s\" type=\"submit\">%s</button></form>" % (_hid(csrf, cid=cid, to="pause" if on else "resume"), "no" if on else "go", "⏸ إيقاف" if on else "▶ تشغيل")
        det = "الصرف %s%s%s · %s %s%s" % (_money(x.get("spend"), cur), (" (اليوم %s)" % _money(x.get("spend_today"), cur)) if x.get("spend_today") is not None else "", (" · مشاهدات %s · نقرات %s" % (int(x.get("impressions") or 0), int(x.get("clicks") or 0))) if x.get("impressions") is not None else "", "رسائل" if x.get("results_kind") == "messages" else "النتائج", "—" if x.get("results") is None else int(x["results"]),
                                       (" · سعر %s %s" % ("الرسالة" if x.get("results_kind") == "messages" else "النتيجة", _money(x.get("cpr"), cur))) if x.get("cpr") is not None else "")
        rows.append("<div class=\"row\" style=\"--i:%d\">%s<div class=\"nm\"><b>%s</b><small>%s</small>%s</div>%s%s%s</div>" % (min(i, 14), LOGO["camp"], esc(x.get("name")), esc(det), _appr_chip(x, rv), "" if x.get("v") in ("learning", "nodata") else _verdict_chip(x["v"]), ("" if x.get("code") in ("on", "warn", "wait") else "<span class=\"chip\">%s</span>" % esc(x.get("label"))), btn))
    c = summ["counts"]
    chips = " ".join("<span class=\"chip %s\">%s %d %s</span>" % ("ok" if k == "strong" else "off" if k == "weak" else "", dgm.EMOJI[k], c[k], esc(dgm.VERDICT_AR[k])) for k in ("strong", "ok", "weak", "learning", "paused") if c.get(k))
    note = "" if r.get("metrics") else "<p class=\"m\">أرقام الصرف والنتائج غير متوفرة حالياً من تيك توك.</p>"
    hid_note = ("<p class=\"m\">أُخفيت %d حملة متوقفة من أكثر من يومين.</p>" % hidden) if hidden else ""
    html = ("<div class=\"c\"><h2>حملات الحساب</h2><p class=\"m\"><b>%d حملة</b> (✅ نشطة %d · ⏸ غير نشطة %d) · صرف الحملات الكلي %s$</p><p>%s</p>%s%s%s%s<p class=\"m\">الصرف من بداية الحملة · آخر تحديث: %s · <a href=\"/d?refresh=1\">تحديث</a></p></div>"
            % (len(allr), len(act), len(ina), esc("%g" % summ["spend_usd"]), chips, tabs, "".join(rows), note, hid_note, esc(_ago(r.get("updated")))))
    return html, summ


def _report(summ):
    """تقرير «الموظف الذكي» للحساب: ملخص بالكود (بلا ذكاء اصطناعي) عن الناجحة والضعيفة."""
    if not summ or not summ["rows"]: return ""
    c = summ["counts"]; L = []
    if summ.get("best"): L.append("✅ أفضل حملة: «%s» (%s نتيجة)" % (summ["best"].get("name"), int(summ["best"].get("results") or 0)))
    if summ.get("worst"): L.append("⚠️ تحتاج انتباه: «%s» صرفت بلا نتائج" % summ["worst"].get("name"))
    if not L: L.append("ما في حملات ناجحة أو ضعيفة واضحة لحد الآن (أغلبها جديدة وبياناتها قليلة أو متوقفة).")
    tail = "الحكم بنفس قواعد الموظف الذكي: ضعيفة = صرف 0.50$ أو أكثر بلا أي نتيجة. الحملة الجديدة تحتاج وقت حتى تتجمّع بياناتها."
    return "<div class=\"c\"><h2>🤖 تقرير الموظف الذكي</h2>%s<p class=\"m\">%s</p></div>" % ("".join("<p>%s</p>" % esc(x) for x in L), esc(tail))


_ACT_DONE = ("done", "failed", "expired")


def _acts(rows, csrf=""):
    """آخر العمليات. v153.4: العملية المنتهية (تمت/فشلت/انتهت) تنمسح من واجهة المعلن بـ«✕» (إخفاء فقط، السجل الأصلي يبقى)، و«مسح الكل» بخطوتين (بدون JS)."""
    if not rows: return ""
    out = []
    for r in rows:
        lab = "إيقاف/تشغيل" if r.get("kind") == "campaign_status" else "رفع حملة"
        row = "<a class=\"row lk\" style=\"flex:1;margin:0\" href=\"/d/action/%s\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip %s\">%s</span></a>" % (
            esc(r.get("action_id")), LOGO["camp"], esc(r.get("name") or lab), esc(str(r.get("created_at") or "")[:16]), "ok" if r.get("status") == "done" else "off" if r.get("status") == "failed" else "", esc(ACT_STAT.get(r.get("status"), r.get("status"))))
        x = ("<form method=\"post\" action=\"/d/actions/hide\" class=\"inl\">%s<button class=\"g\" type=\"submit\" title=\"مسح من القائمة\" aria-label=\"مسح\">✕</button></form>" % _hid(csrf, aid=r.get("action_id"))) if r.get("status") in _ACT_DONE else ""
        out.append("<div style=\"display:flex;align-items:center;gap:8px;margin:9px 0\">%s%s</div>" % (row, x))
    n = sum(1 for r in rows if r.get("status") in _ACT_DONE)
    allb = ("<details style=\"margin-bottom:6px\"><summary class=\"m\">🗑 مسح كل العمليات المنتهية (%d)</summary><form method=\"post\" action=\"/d/actions/hide\">%s<p class=\"m\">يمسحها من هذي القائمة فقط؛ ما يلغي أي حملة ولا يرجّع فلوس.</p><button class=\"no\" type=\"submit\">تأكيد المسح</button></form></details>" % (n, _hid(csrf, all="1"))) if n > 1 else ""
    return "<div class=\"c\"><h2>آخر العمليات</h2>%s%s</div>" % (allb, "".join(out))


def _g(v): return "%g" % round(float(v or 0), 2)


def stat_html(d):
    """v144: بطاقة أرقام المعلن (من حارس الصرف كل 5 دقايق): صرف اليوم/الكلي، الرصيد المتبقي، الحملات، المشاهدات، النتائج. d = عنصر dg_list أو جلسة المعلن."""
    if d.get("role") != "admin": return ""
    stt = d.get("stat") if isinstance(d.get("stat"), dict) else None; allow = float(d.get("allowance") or 0)
    if not stt: return "<p class=\"m\">📊 الأرقام تظهر بعد أول حملة (تتحدّث كل 5 دقايق).</p>"
    md = dgm.mode_of(d); tot = float(stt.get("spend_total") or 0); cur = esc(stt.get("currency") or "USD")
    left = max(0.0, allow - (float(stt.get("spend_today") or 0) if md == "daily" else tot))
    dl = int(d.get("daily_limit") or 0)
    usd = (stt.get("currency") or "USD") == "USD"
    rows = [("صرف اليوم", "%s %s" % (_g(stt.get("spend_today")), cur)), ("الصرف الكلي", ("%s من %s %s" % (_g(tot), _g(allow), cur)) if usd and md == "total" else "%s %s" % (_g(tot), cur))] + ([("المتبقي من رصيد اليوم" if md == "daily" else "المتبقي من الرصيد", "%s %s" % (_g(left), cur))] if usd and md != "open" else []) + [
            ("الحملات", "%d (نشطة %d)" % (int(stt.get("campaigns") or 0), int(stt.get("active") or 0))), ("المشاهدات", "{:,}".format(int(stt.get("impressions") or 0))), ("النتائج", "{:,}".format(int(stt.get("results") or 0)))]
    if dl: rows.append(("حملات اليوم", "%d من %d" % (int(d.get("today_used") or 0), dl)))
    return "<dl class=\"kv\">%s</dl><p class=\"cap\">آخر تحديث: %s</p>" % ("".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in rows), esc(str(stt.get("at") or "")[:16].replace("T", " ")))


_RV_CSS = ("<style>.rv{border:1px solid rgba(255,255,255,.14);border-radius:14px;padding:12px;margin:10px 0;background:rgba(255,255,255,.04)}.rv.r{border-color:#ff3d8b77;background:#ff3d8b14}.rv.a{border-color:#22c55e66;background:#22c55e12}"
           ".rv .t{display:flex;justify-content:space-between;gap:8px;align-items:center}.stp{display:flex;gap:6px;margin:10px 0 4px}.stp i{flex:1;font-style:normal;text-align:center;font-size:.74rem;padding:6px 2px;border-radius:9px;background:rgba(255,255,255,.07);color:#9aa3c7}"
           ".stp i.d{background:#22c55e26;color:#bbf7d0}.stp i.n{background:#f59e0b2e;color:#fde68a;animation:rvp 1.6s ease-in-out infinite}.stp i.x{background:#ff3d8b2e;color:#ffc2dc}@keyframes rvp{50%{opacity:.55}}</style>")
_RV_SUM = {"active": ("a", "✅", "نشطة حالياً"), "scheduled": ("a", "✅", "تم التنشيط"), "approved": ("a", "✅", "تم التنشيط"), "paused": ("", "⏸", "متوقفة"), "ended": ("", "🏁", "انتهت"), "rejected": ("r", "🚫", "تم رفض الحملة"),
           "review": ("", "⏳", "قيد المراجعة"), "submitted": ("", "📨", "تم الرفع"), "unknown": ("", "❔", "غير معروفة"), "gone": ("", "🗑", "محذوفة")}


def _ago(sec):
    try: n = int(sec)
    except Exception: return ""
    return "قبل %d دقيقة" % max(1, n // 60) if n < 3600 else "قبل %d ساعة" % (n // 3600) if n < 86400 else "قبل %d يوم" % (n // 86400)


def review_card(d, owner=False):
    """v145: حالة كل حملة رفعها المعلن: انرفعت ← قيد المراجعة ← نشطة/مرفوضة. تتحدّث بالعامل كل دقيقتين من حالة مجموعة الإعلان بتيك توك. owner=True: نسخة مختصرة لبطاقة المالك."""
    if d.get("role") != "admin": return ""
    rv = d.get("reviews") if isinstance(d.get("reviews"), dict) else {}
    items = sorted([v for v in rv.values() if isinstance(v, dict)], key=lambda v: str(v.get("since") or ""), reverse=True)[:8 if owner else 10]
    if not items: return "" if owner else "<div class=\"c\"><h2>📋 حالة حملاتي</h2><p class=\"m\">لما ترفع حملة، تظهر هنا حالتها: تم الرفع ← قيد المراجعة ← تم التنشيط أو تم الرفض. إذا رفعت حملة قبل لحظات، حدّث الصفحة بعد نصف دقيقة.</p></div>"
    out = []
    for v in items:
        stt = str(v.get("state") or "unknown"); cls, ic, short = _RV_SUM.get(stt, _RV_SUM["unknown"])
        s1, s2, s3 = ("d", "d", "d") if stt in ("active", "scheduled", "approved", "paused", "ended") else ("d", "d", "x") if stt == "rejected" else ("d", "n", "") if stt == "review" else ("d", "", "") if stt == "submitted" else ("d", "d", "")
        res = {"active": "③ تم التنشيط", "scheduled": "③ تم التنشيط", "approved": "③ تم التنشيط", "paused": "③ تم التنشيط", "ended": "③ انتهت", "rejected": "③ تم الرفض"}.get(stt, "③ التنشيط أو الرفض")
        steps = "<div class=\"stp\"><i class=\"%s\">① تم الرفع</i><i class=\"%s\">② قيد المراجعة</i><i class=\"%s\">%s</i></div>" % (s1, s2, s3, res)
        extra = {"submitted": "<p class=\"m\"><b>تم رفع الحملة.</b> بانتظار أن تبدأ المراجعة عند تيك توك.</p>", "review": "<p class=\"m\"><b>الحملة قيد المراجعة</b> عند تيك توك.</p>",
                 "active": "<p class=\"o\"><b>تم تنشيط الحملة — نشطة حالياً.</b></p>", "scheduled": "<p class=\"o\"><b>تم تنشيط الحملة</b> وتبدأ بموعدها.</p>", "approved": "<p class=\"o\"><b>تم تنشيط الحملة.</b></p>"}.get(stt, "")
        if owner: extra = ""
        if stt == "rejected":
            why = v.get("reason")
            extra = ("<p class=\"e\"><b>تم رفض الحملة.</b> السبب: %s</p>" % esc(why)) if why else "<p class=\"e\"><b>تم رفض الحملة.</b> تيك توك رفض الإعلان. ما رجّع السبب بالـAPI؛ افتح تيك توك ← إدارة الإعلانات ← الحملة ← الإعلان لتشوف السبب.</p>"
            if not owner: extra += "<p class=\"cap\">أسباب شائعة: كلام مبالغ/وعود مضمونة، منتج مقيّد، صورة أو فيديو مخالف، رابط أو رقم غير صالح. عدّل وارفع حملة جديدة.</p>"
        elif stt == "review" and not owner: extra += "<p class=\"cap\">المراجعة عادة من دقايق لساعات. حدّث الصفحة حتى تشوف النتيجة.</p>"
        elif stt == "approved" and v.get("label"): extra = "<p class=\"m\">%s</p>" % esc(v.get("label"))
        elif stt == "unknown": extra = "<p class=\"cap\">حالة تيك توك: %s</p>" % esc(v.get("raw") or v.get("label"))
        out.append("<div class=\"rv %s\"><div class=\"t\"><b>%s</b><span class=\"chip %s\">%s %s</span></div>%s%s<small class=\"m\">%s$ · %s</small></div>" % (
            cls, esc(v.get("name") or "حملة"), "ok" if cls == "a" else "off" if cls == "r" else "", ic, esc(short), steps, extra, esc(_g(v.get("usd"))), esc(str(v.get("since") or "")[:16].replace("T", " "))))
    if owner: return "<details><summary>📋 حالة حملاته</summary>%s%s</details>" % (_RV_CSS, "".join(out))
    return "<div class=\"c\"><h2>📋 حالة حملاتي</h2>%s%s</div>" % (_RV_CSS, "".join(out))


def _bal_bar(d):
    """v153.5: خط الرصيد: الأخضر = متاح للرفع، الكهرماني = محجوز لحملات انرفعت ولسا ما انصرفت ميزانيتها كاملة، الوردي = المصروف فعلياً (من حارس الصرف). كل سنت ينصرف الخط ينقص. المسح من «آخر العمليات» ما يحرّر المحجوز (الحملة تبقى بتيك توك)."""
    A = float(d.get("allowance") or 0); md = dgm.mode_of(d)
    if A <= 0 or md == "open": return ""
    stt = d.get("stat") if isinstance(d.get("stat"), dict) else {}
    S = float(stt.get("spend_today" if md == "daily" else "spend_total") or 0) if (stt.get("currency") or "USD") == "USD" else 0.0
    C = float(d.get("spent") or 0); S = min(S, A)
    res = max(0.0, C - S); free = max(0.0, A - max(C, S)); pct = lambda v: round(100.0 * v / A, 2)
    seg = lambda w, c: ("<i style=\"display:block;height:100%%;width:%s%%;background:%s\"></i>" % (w, c)) if w > 0 else ""
    bar = "<div dir=\"ltr\" style=\"display:flex;height:16px;border-radius:9px;overflow:hidden;background:rgba(255,255,255,.1);margin:6px 0\">%s%s%s</div>" % (seg(pct(free), "#22c55e"), seg(pct(res), "#f59e0b"), seg(pct(S), "#ff3d8b"))
    leg = ("<p class=\"m\">💰 رصيدك%s <b>%s$</b> · صرفت فعلياً <b>%s$</b> · محجوز لحملات انرفعت <b>%s$</b> · متاح للرفع <b>%s$</b></p>"
           % (" اليومي" if md == "daily" else "", esc(_g(A)), esc(_g(S)), esc(_g(res)), esc(_g(free))))
    return bar + leg


def stat_card(d):
    if d.get("role") != "admin": return ""
    dm = dgm.mode_of(d) == "daily"
    out = ("<div class=\"warn\">🛑 رصيدك خلص: صرفت %s$ من %s$ %s. حملاتك انوقفت وما تقدر ترفع حملة أو تشغّل حملة. %s</div>" % (esc(_g((d.get("stat") or {}).get("spend_today" if dm else "spend_total"))), esc(_g(d.get("allowance"))), "اليوم" if dm else "",
           "رصيدك يتجدد باجر وتقدر ترفع وتشغّل من جديد." if dm else "كلّم صاحب الحساب يزيد رصيدك.")) if d.get("spend_out") else ""
    return "<div class=\"c\"><h2>📊 رصيدي وصرفي</h2>%s%s%s</div>" % (_bal_bar(d), out, stat_html(d))


def home_page(csrf, d, st, acts, note="", ok="", f="all"):
    cur = "USD"
    camps, summ = _camp_rows(csrf, st, cur, f, d.get("ad_account"), d.get("reviews"))
    pending = isinstance(st, dict) and st.get("status") in ("pending", "processing")
    head = ("<div class=\"c top\"><div class=\"who\">%s<div><b>%s</b><div class=\"m\" dir=\"ltr\">%s</div></div></div><div><span class=\"chip\">%s</span> %s</div></div>"
            % (LOGO["tiktok"], esc(d.get("label")), esc(d.get("ad_account")), esc(dgm.ROLE_AR.get(d.get("role"), "")), _allow_line(d)))
    launch = "<div class=\"c\"><div class=\"btns\"><a class=\"b\" href=\"/d/launch\">🚀 ارفع حملة جديدة</a></div></div>" if d.get("role") == "admin" else ""
    if d.get("has_pwd"): pw = "<div class=\"c\"><p class=\"m\">🔐 رابطك محمي بكلمة سر.</p></div>"
    else:
        pw = ("<details class=\"c\"><summary>🔐 احمِ رابطك بكلمة سر (اختياري)</summary><form method=\"post\" action=\"/d/pwd\" autocomplete=\"off\">%s<p class=\"m\">بعدها أي واحد يفتح الرابط لازم يكتبها. حروف وأرقام إنكليزية فقط، 6 خانات فأكثر.</p>"
              "<label>كلمة السر</label><input type=\"password\" name=\"pwd\" maxlength=\"64\" required autocomplete=\"new-password\"><label>أعدها</label><input type=\"password\" name=\"pwd2\" maxlength=\"64\" required autocomplete=\"new-password\"><button>احفظ</button></form></details>" % _hid(csrf))
    body = head + _m("e", note) + _m("o", ok) + stat_card(d) + launch + review_card(d) + camps + _report(summ) + _acts(acts, csrf) + pw
    out = page("لوحة %s" % (d.get("label") or "الوكيل"), body)
    return out.replace("<title>", "<meta http-equiv=\"refresh\" content=\"3\"><title>", 1) if pending else out


def action_page(a):
    st = a.get("status"); res = a.get("result") or {}
    refresh = "<meta http-equiv=\"refresh\" content=\"3\">" if st in ("confirmed", "processing") else ""
    rows = "".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in (a.get("card") or []))
    kind = {"done": "o", "failed": "e"}.get(st, "m")
    stline = "<p class=\"%s\"><b>%s</b>%s</p>" % (kind, esc(ACT_STAT.get(st, st)), (" — " + esc(a.get("message"))) if a.get("message") else "")
    ver = "<dl><dt>رقم الحملة</dt><dd dir=\"ltr\">%s</dd></dl>" % esc(res.get("campaign_id")) if res.get("campaign_id") else ""
    if st == "done" and res.get("campaign_id") and a.get("kind") != "campaign_status":
        ver += "<div class=\"c\"><p>📨 انرفعت. الحين تيك توك يراجعها: <b>قيد المراجعة ← نشطة أو مرفوضة</b>. تابع حالتها ببطاقة «📋 حالة حملاتي» بلوحتك (تتحدّث كل دقيقتين).</p></div>"
    t = "إيقاف/تشغيل حملة" if a.get("kind") == "campaign_status" else "رفع الحملة"
    return page(t, "<div class=\"c card\"><h1>%s</h1>%s%s<dl>%s</dl><p><a href=\"/d\">‹ رجوع للوحة</a></p></div>" % (t, stline, ver, rows)).replace("<title>", refresh + "<title>", 1)


def _wallet_block(csrf, w):
    """محفظة صاحب الحساب: رصيد، رسم المعلن، طلب شحن (الموافقة يدوية من المدير)."""
    if not isinstance(w, dict) or not w: return ""
    bal = "%g" % round(float(w.get("balance") or 0), 2)
    fee = ("<p class=\"m\">رسم كل معلن: <b>%s$</b> كل %s يوم، ينخصم من رصيدك. لو الرصيد ما يكفي بوقت التجديد المعلن ينوقف.</p>" % ("%g" % float(w.get("fee") or 0), int(w.get("period_days") or 30))) if w.get("fee_on") else "<p class=\"m\">حالياً بدون رسم للمعلنين.</p>"
    pend = "".join("<li>طلب شحن %s$ بالانتظار</li>" % esc("%g" % float(p.get("amount") or 0)) for p in (w.get("pending") or []))
    tx = "".join("<li>%s · %s$ · %s</li>" % (esc(str(t.get("at") or "")[:16]), esc("%g" % float(t.get("amount") or 0)), esc(t.get("note") or "")) for t in (w.get("tx") or []))
    return ("<div class=\"c\"><h2>💳 محفظتي: %s$</h2>%s<form method=\"post\" action=\"/agents/topup\" autocomplete=\"off\">%s<div class=\"two\"><div><label>كم دولار تريد تشحن؟</label><input name=\"amount\" inputmode=\"decimal\" dir=\"ltr\" value=\"5\"></div>"
            "<div><label>رقم الحوالة (اختياري)</label><input name=\"note\" maxlength=\"200\"></div></div><button>اطلب شحن الرصيد</button></form>"
            "<p class=\"cap\">1) حوّل المبلغ للدعم (واتساب 07738222489) ← 2) اكتب المبلغ واضغط الزر ← 3) ينضاف الرصيد بعد التأكيد.</p>%s%s</div>") % (bal, fee, _hid(csrf), ("<ul>%s</ul>" % pend) if pend else "", ("<details><summary>آخر الحركات</summary><ul>%s</ul></details>" % tx) if tx else "")


def admin_topups_block(csrf, items):
    """المدير: طلبات شحن المحفظة بالانتظار (موافقة/رفض)."""
    rows = "".join("<li>#%s · %s (%s) · <b>%s$</b> · %s <form method=\"post\" action=\"/admin/topup\" style=\"display:inline\">%s<input type=\"hidden\" name=\"req\" value=\"%s\"><button name=\"action\" value=\"approve\">✅ وافق</button> <button class=\"no\" name=\"action\" value=\"reject\">❌ ارفض</button></form></li>"
                   % (esc(r.get("req_id")), esc(r.get("email")), esc(r.get("name")), esc("%g" % float(r.get("amount") or 0)), esc(r.get("note") or ""), _hid(csrf), esc(r.get("req_id"))) for r in (items or []) if isinstance(r, dict))
    return "<div class=\"c\" id=\"topups\"><h2>💳 طلبات شحن المحفظة</h2>%s</div>" % (("<ul>%s</ul>" % rows) if rows else "<p class=\"m\">ما في طلبات بالانتظار.</p>")


def agents_page(csrf, items, accounts, note="", ok="", fresh=None, wallet=None):
    """لوحة المالك: إضافة/تعديل/إلغاء الوكلاء. fresh = {'label','url'} الرابط الجديد (يظهر مرة وحدة فقط؛ ما يُخزَّن خام)."""
    new = ("<div class=\"c\"><h2>✅ تم. هذا رابط «%s»</h2><p class=\"warn\">انسخه الحين وأرسله له. ما راح يظهر مرة ثانية (إذا ضاع اضغط «رابط جديد»).</p>"
           "<input readonly dir=\"ltr\" value=\"%s\"></div>" % (esc(fresh.get("label")), esc(fresh.get("url")))) if fresh else ""
    opts = "".join("<option value=\"%s\">%s · %s</option>" % (esc(a.get("external_id")), esc(a.get("name") or a.get("external_id")), esc(a.get("external_id"))) for a in accounts)
    form = ("<div class=\"c\"><h2>➕ معلن جديد</h2>" + ("<form method=\"post\" action=\"/agents/create\" autocomplete=\"off\">%s"
            "<label>اسم المعلن (مثلاً: خالد)</label><input name=\"label\" maxlength=\"60\" required>"
            "<label>الحساب الإعلاني (تيك توك)</label><select name=\"account\" required>%s</select>"
            "<label>الصلاحية</label><div class=\"seg\"><input type=\"radio\" name=\"role\" id=\"r-v\" value=\"viewer\" checked><label for=\"r-v\">مشاهد (يشوف + إيقاف/تشغيل)</label><input type=\"radio\" name=\"role\" id=\"r-a\" value=\"admin\"><label for=\"r-a\">أدمن (يرفع حملات أيضاً)</label></div>"
            "<div class=\"two\"><div><label>رصيد الرفع بالدولار (للأدمن فقط)</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"20\"></div><div><label>كم حملة يرفع باليوم (1–50)</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"3\"></div></div>"
            "<label>ينتهي بعد (أيام، 0 = بلا انتهاء؛ لا تُستعمل مع المعلن المدفوع: ينتهي بعد 30 يوم ويتجدد من رصيدك)</label><input name=\"days\" inputmode=\"numeric\" dir=\"ltr\" value=\"0\">"
            "<p class=\"cap\">رصيد الرفع = أقصى ميزانية يقدر الأدمن يرفعها من حسابك (مجموع حملاته). لو وصل الحد ما يقدر يرفع أكثر إلا لما تزيده.</p><button>أنشئ الرابط</button></form>" % (_hid(csrf), opts) if accounts
            else "<p class=\"m\">ما عندك حسابات تيك توك مفعّلة. اربط تيك توك أول من لوحة التحكم.</p>") + "</div>")
    rows = []
    for x in items:
        did = str(x.get("delegate_id") or "")
        if not re.fullmatch(r"[0-9a-f-]{36}", did): continue
        state = "ملغى" if x.get("revoked") else "منتهي" if x.get("expired") else "فعّال"
        left = max(0.0, float(x.get("allowance") or 0) - float(x.get("spent") or 0))
        dl = ""
        if x.get("role") == "admin": dl = " · حملات اليوم %s من %s" % (int(x.get("today_used") or 0), int(x.get("daily_limit") or 0))
        if not x.get("fee_exempt") and x.get("expires_at"): dl += " · مدفوع لحد %s" % esc(str(x.get("expires_at"))[:10])
        info = "حساب %s · %s%s · آخر دخول: %s · دخل %s مرة%s" % (x.get("ad_account"), dgm.ROLE_AR.get(x.get("role"), "") + dl,
                (" · رصيد الرفع المتبقي %s$ من %s$" % ("%g" % round(left, 2), "%g" % float(x.get("allowance") or 0))) if x.get("role") == "admin" else "", _ago(x.get("last_seen_at")) or "ما دخل بعد", int(x.get("uses") or 0),
                " · 🔐 كلمة سر" if x.get("has_pwd") else "")
        log = "".join("<li>%s · %s %s</li>" % (esc(str(g.get("at") or "")[:16]), esc(g.get("event")), esc(g.get("detail") or "")) for g in (x.get("log") or []))
        act = ""
        if state == "فعّال":
            act = ("<details><summary>إدارة</summary><form method=\"post\" action=\"/agents/update\" autocomplete=\"off\">%s<div class=\"seg\"><input type=\"radio\" name=\"role\" id=\"u-v-%s\" value=\"viewer\"%s><label for=\"u-v-%s\">مشاهد</label><input type=\"radio\" name=\"role\" id=\"u-a-%s\" value=\"admin\"%s><label for=\"u-a-%s\">أدمن</label></div>"
                   "<div class=\"two\"><div><label>رصيد الرفع الكلي $</label><input name=\"allow\" inputmode=\"decimal\" dir=\"ltr\" value=\"%s\"></div><div><label>كم حملة يرفع باليوم</label><input name=\"daily\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\"></div></div>"
                   "<label>ينتهي بعد (أيام، فاضي = بدون تغيير)</label><input name=\"days\" inputmode=\"numeric\" dir=\"ltr\" value=\"\"><button>حفظ</button></form>"
                   "<div class=\"btns\"><form method=\"post\" action=\"/agents/rotate\">%s<button class=\"g\">🔄 رابط جديد (يبطل القديم)</button></form>%s<form method=\"post\" action=\"/agents/revoke\">%s<button class=\"no\">⛔ إيقاف المعلن</button></form></div></details>"
                   % (_hid(csrf, id=did), did[:8], " checked" if x.get("role") == "viewer" else "", did[:8], did[:8], " checked" if x.get("role") == "admin" else "", did[:8], esc("%g" % float(x.get("allowance") or 0)), int(x.get("daily_limit") or 3),
                      _hid(csrf, id=did), ("<form method=\"post\" action=\"/agents/pwdclear\">%s<button class=\"g\">🧹 امسح كلمة سره</button></form>" % _hid(csrf, id=did)) if x.get("has_pwd") else "", _hid(csrf, id=did)))
        if not x.get("revoked") and not x.get("fee_exempt"): act += "<form method=\"post\" action=\"/agents/renew\">%s<button class=\"g\">🔁 تجديد شهر (من رصيدك)</button></form>" % _hid(csrf, id=did)
        act += ("<details><summary>🗑 مسح المعلن</summary><form method=\"post\" action=\"/agents/delete\" onsubmit=\"return confirm('تمسح هذا المعلن نهائياً؟ ما ينرجع.')\">%s<button class=\"no\">🗑 امسح نهائياً</button></form></details>" % _hid(csrf, id=did))
        if x.get("role") == "admin": act += "<details open><summary>📊 صرف المعلن</summary>%s%s</details>" % ("<div class=\"warn\">🛑 وصل سقف الصرف وانوقفت حملاته. ارفع رصيده من «إدارة» ليرجع يشتغل.</div>" if x.get("spend_out") else "", stat_html(x))
        act += review_card(x, owner=True)
        rows.append("<div class=\"c\"><h2>%s <span class=\"chip %s\">%s</span></h2><p class=\"m\">%s</p>%s%s</div>" % (esc(x.get("label")), "ok" if state == "فعّال" else "off", esc(state), esc(info), ("<details><summary>آخر الأحداث</summary><ul>%s</ul></details>" % log) if log else "", act))
    head = ("<div class=\"c\"><h1>🤝 معلن على الحسابات الإعلانية</h1><p class=\"m\">أعطِ المعلن رابطاً يفتح بدون إيميل ولا رمز، ويشوف <b>حساب إعلاني واحد فقط</b> من حساباتك: حملاته، الناجحة والضعيفة، تقرير الموظف الذكي، ويوقف ويشغّل. "
            "«أدمن» يرفع حملات أيضاً بحدود رصيد الرفع اللي تحدده. الرابط مثل كلمة السر: لا تنشره، وتقدر تبطله أو تغيّره بأي وقت. <a href=\"/\">‹ رجوع</a></p><p><a class=\"b g\" href=\"/resellers\">🌍 الوكلاء (بغداد، دبي…)</a></p></div>")
    return page("معلن على الحسابات الإعلانية", head + _m("e", note) + _m("o", ok) + new + _wallet_block(csrf, wallet) + form + "".join(rows))
