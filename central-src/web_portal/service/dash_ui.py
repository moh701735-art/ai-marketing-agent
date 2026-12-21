# -*- coding: utf-8 -*-
"""v126: واجهة الموبايل (Mobile First) للوحة العميل: رأس العلامة، بطاقة ترحيب الموظف الذكي، مهام سريعة، نظرة سريعة، آخر الحملات، وشريط تنقل سفلي ثابت.
وحدة نقية (HTML/CSS فقط) بلا I/O ولا منطق عمل: كل رقم/حالة يأتي من بيانات اللوحة الحقيقية الممرَّرة، وكل زر يشير لمسار موجود فعلاً. ما نخترع أرقام (لا صرف/نتائج وهمية)."""
import datetime, html, re
from . import ui

esc = lambda v: html.escape(str(v if v is not None else ""), quote=True)

# ألوان الهوية (من ui.COLORS): Navy #111B45 · Purple #7438C8 · Pink #E83EAA · Blue #2585E8 · Green #16A879 · Red #E34B59

LOGO_M = ("<svg class=\"dlogo\" viewBox=\"0 0 48 48\" role=\"img\" aria-label=\"Mohammed AI\"><defs><linearGradient id=\"gM\" x1=\"0\" y1=\"1\" x2=\"1\" y2=\"0\"><stop offset=\"0\" stop-color=\"#2585E8\"/><stop offset=\".55\" stop-color=\"#7438C8\"/><stop offset=\"1\" stop-color=\"#E83EAA\"/></linearGradient></defs>"
          "<path d=\"M5 40 16 9h6l-6 31zM19 40 29 9h6L25 40zM33 40l6-20 4 10-3 10z\" fill=\"url(#gM)\"/></svg>")

# أيقونات إضافية للشريط السفلي والمهام (خطية 24×24؛ تُرسم عبر ui.icon إذا موجودة، وإلا هنا)
_X = {
    "home": "<path d=\"m3 11 9-8 9 8\"/><path d=\"M5 10v10h5v-6h4v6h5V10\"/>",
    "layers": "<path d=\"m12 3 9 5-9 5-9-5z\"/><path d=\"m3 13 9 5 9-5\"/>",
    "plus": "<path d=\"M12 5v14M5 12h14\"/>",
    "bars": "<path d=\"M5 20V11M12 20V4M19 20v-7\"/>",
    "user": "<circle cx=\"12\" cy=\"8\" r=\"4\"/><path d=\"M4 21a8 8 0 0 1 16 0\"/>",
    "search": "<circle cx=\"11\" cy=\"11\" r=\"7\"/><path d=\"m20 20-3.5-3.5\"/>",
    "report": "<path d=\"M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z\"/><path d=\"M9 8h6M9 12h6M9 16h3\"/>",
}


def _ic(name, cls=""):
    p = _X.get(name)
    if not p: return ui.icon(name, cls)
    return "<svg class=\"ic%s\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\" focusable=\"false\">%s</svg>" % ((" " + cls) if cls else "", p)


def agent_state(chat):
    """حالة الموظف من الخادم فقط (نفس منطق نافذة المحادثة): (class, نص). chat=None ← الميزة مطفية = ما نعرض حالة."""
    if chat is None: return None
    allm = chat.get("messages") or []; last = allm[-1] if allm else None
    awaiting = bool(last and last.get("role") != "user" and isinstance(last.get("payload"), dict) and last["payload"].get("confirm"))
    if chat.get("pending"): return ("work", "يحلل ويجهّز طلبك…")
    if awaiting: return ("wait", "ينتظر موافقتك")
    return ("ok", "متصل وجاهز للعمل")


def proactive_card(chat):
    """v138: بطاقة أعلى الصفحة (مثل إشعار الهاتف) لما الموظف الذكي يبادر ويراسل العميل (تفقّد/رصيد منخفض) ولسه ما قراه. من بيانات الخادم فقط؛ تختفي بعد فتح المحادثة (يصير مقروء)."""
    import html as _h
    try: n = max(0, int((chat or {}).get("unread") or 0))
    except (TypeError, ValueError): n = 0
    if not n: return ""
    msgs = [m for m in ((chat or {}).get("messages") or []) if isinstance(m, dict) and m.get("role") == "assistant" and isinstance(m.get("payload"), dict) and m["payload"].get("kind") in ("alert", "stop", "report")][-n:]
    pick = next((m for m in reversed(msgs) if m["payload"].get("sub") in ("checkin", "lowbal")), None)
    if not pick: return ""
    low = pick["payload"].get("sub") == "lowbal"; body = " ".join(str(pick.get("body") or "").split())[:120]
    return ("<a class=\"dchatcard%s\" href=\"#assistant\"><span class=\"dchatav\">%s</span><span class=\"dchattx\"><b>%s</b><small>%s</small></span><span class=\"dchatgo\">افتح المحادثة</span></a>"
            % (" low" if low else "", "⚠️" if low else "🤖", "تنبيه من الموظف الذكي" if low else "الموظف الذكي يسلّم عليك", _h.escape(body)))


def header(unread=0, chat_on=False):
    """رأس العلامة: الشعار + الاسم (وسط الصف بين زرّي القائمة والدعم الثابتين) + جرس: يفتح المحادثة (مع عدد غير المقروء) أو تقارير الإيميل."""
    href, lab = ("#assistant", "رسائل الموظف الذكي") if chat_on else ("/email-reports", "التقارير")
    try: n = max(0, int(unread or 0))
    except (TypeError, ValueError): n = 0
    dot = ("<b class=\"bdot\">%d</b>" % min(n, 99)) if n else ""
    return ("<header class=\"dh\"><div class=\"dbrand\">%s<div><b>Mohammed AI</b><small>منصة إدارة الإعلانات بالذكاء الاصطناعي</small></div></div>"
            "<a class=\"dbell\" href=\"%s\" aria-label=\"%s\">%s%s</a></header>" % (LOGO_M, href, lab, ui.icon("bell"), dot))


def hero(name, chip, state, chat_on):
    """بطاقة ترحيب الموظف الذكي: صورته أمام اللابتوب + حالة الاتصال الحقيقية + زر محادثة واضح (يفتح نافذة المحادثة الموجودة)."""
    pill = ("<span class=\"dpill %s\" role=\"status\"><i></i>%s</span>" % (state[0], esc(state[1]))) if state else ""
    btn = ("<a class=\"dchat\" href=\"#assistant\">%s<span>شنو تريد نسوي اليوم؟</span></a>" % ui.icon("sparkles")) if chat_on else ""
    return ("<section class=\"dhero\"><img class=\"dimg\" src=\"/static/emp-hero.webp\" alt=\"الموظف الذكي أمام اللابتوب\" width=\"450\" height=\"314\" decoding=\"async\" fetchpriority=\"high\">"
            "<div class=\"dtx\">%s<h1>مرحباً <span>%s</span> <em aria-hidden=\"true\">👋</em></h1><p>أنا موظفك الذكي لإدارة حملاتك الإعلانية</p>%s%s</div></section>" % (pill, esc(name), chip, btn))


def quick(csrf, chat_on, has_accounts):
    """مهام سريعة: إنشاء حملة (رابط)، وفحص/تقارير/اقتراحات = نفس جمل المهام السريعة لنافذة الموظف (قراءة حقيقية أو بطاقة مراجعة؛ ما ينفّذ شي مباشرة).
    بدون موظف: فحص حملاتي ← /campaigns، التقارير ← /email-reports، والاقتراحات تختفي."""
    def say(text, label, ic, k):
        return ("<form class=\"dq k-%s\" method=\"post\" action=\"/assistant/send\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"text\" value=\"%s\">"
                "<button type=\"submit\"><span class=\"qi\">%s</span><span class=\"ql\">%s</span></button></form>" % (k, esc(csrf), esc(text), _ic(ic), esc(label)))
    def lnk(href, label, ic, k): return "<a class=\"dq k-%s\" href=\"%s\"><span class=\"qi\">%s</span><span class=\"ql\">%s</span></a>" % (k, href, _ic(ic), esc(label))
    new = lnk("/launch" if has_accounts else "/link", "إنشاء حملة", "plus", "violet")
    if chat_on:
        rest = say("شنو تقترح عليّ أسوي اليوم؟", "اقتراحات ذكية", "sparkles", "pink") + say("كم صرفت اليوم وشنو نتائج حملاتي؟", "تقارير اليوم", "report", "blue") + say("شنو وضع حملاتي؟", "فحص حملاتي", "search", "green")
    else:
        rest = lnk("/email-reports", "تقارير اليوم", "report", "blue") + lnk("/campaigns", "فحص حملاتي", "search", "green")
    return "<nav class=\"dqs\" aria-label=\"مهام سريعة\">%s%s</nav>" % (rest, new)


def perf_summary(items):
    """ملخص أداء حقيقي من سجل الحارس (guard.spend_usd/results لحملات رفعها المستخدم من الموقع، آخر فحص للنظام): مجموع الصرف بالدولار والنتائج وتكلفة النتيجة. بلا حملة عليها قراءة = None (ما نعرض أصفاراً مخترعة)."""
    sp = rs = 0.0; n = 0; last = None
    for c in (items or []):
        g = (c or {}).get("guard") if isinstance(c, dict) else None
        if not isinstance(g, dict) or g.get("spend_usd") is None: continue
        try: v = float(g.get("spend_usd"))
        except (TypeError, ValueError): continue
        n += 1; sp += v
        try: rs += float(g.get("results") or 0)
        except (TypeError, ValueError): pass
        t = str(g.get("checked_at") or "")
        if t and (last is None or t > last): last = t
    if not n: return None
    ago = None
    if last:
        try:
            dt = datetime.datetime.fromisoformat(last.replace("Z", "+00:00"))
            if dt.tzinfo is None: dt = dt.replace(tzinfo=datetime.timezone.utc)
            ago = max(0, int((datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() // 60))
        except ValueError: ago = None
    return {"spend": round(sp, 2), "results": int(rs), "cost": (round(sp / rs, 2) if rs > 0 else None), "n": n, "ago": ago}


def perf_card(perf):
    if not perf: return ""
    def ago(m):
        if m is None: return ""
        return "قبل لحظات" if m < 2 else "قبل %d دقيقة" % m if m < 60 else "قبل %d ساعة" % (m // 60) if m < 1440 else "قبل %d يوم" % (m // 1440)
    cell = lambda lab, val, k: "<div class=\"pf k-%s\"><b>%s</b><small>%s</small></div>" % (k, val, esc(lab))
    cost = ("$%.2f" % perf["cost"]) if perf.get("cost") is not None else "-"
    note = "حملاتك اللي رفعتها من الموقع (%d)، إجمالي صرفها لحد آخر فحص%s. «نتيجة» = رسالة أو نقرة أو تفاعل حسب هدف كل حملة." % (perf["n"], (" " + ago(perf.get("ago"))) if perf.get("ago") is not None else "")
    return ("<section class=\"dperf\" aria-label=\"الصرف والنتائج\"><div class=\"pfs\">%s%s%s</div><p>%s</p></section>" % (
        cell("إجمالي الصرف", "$%.2f" % perf["spend"], "pink"), cell("النتائج", "%d" % perf["results"], "green"), cell("تكلفة النتيجة", cost, "blue"), esc(note)))


def fb_card(f):
    """بطاقة «فيسبوك»: صرف + رسائل + سعر الرسالة (اليوم وآخر 7 أيام) من قراءة ميتا الحية لكل حسابك الإعلاني (مو بس حملات الموقع). f = None (ما في حساب فيسبوك) | {'pending':True} | {'unavailable':True} | {'n','today','d7'} (فترة None = غير متاحة). ما نعرض أصفار مخترعة."""
    if not f: return ""
    head = "<h3>%s فيسبوك</h3>" % ui.icon("chart")
    if f.get("pending"): body = "<p class=\"fbm\">جاري قراءة أرقام فيسبوك من ميتا… حدّث الصفحة بعد ثواني.</p>"
    elif f.get("unavailable"): body = "<p class=\"fbm\">أرقام فيسبوك غير متاحة حالياً. نعيد المحاولة تلقائياً.</p>"
    else:
        cell = lambda lab, val, k: "<div class=\"pf k-%s\"><b>%s</b><small>%s</small></div>" % (k, val, esc(lab))
        rows = []
        for lab, key in (("اليوم", "today"), ("آخر 7 أيام", "d7")):
            v = f.get(key)
            if not v: rows.append("<div class=\"fbr\"><span>%s</span><p class=\"fbm\">غير متاح</p></div>" % esc(lab)); continue
            rows.append("<div class=\"fbr\"><span>%s</span><div class=\"pfs\">%s%s%s</div></div>" % (esc(lab), cell("الصرف", "$%.2f" % v["spend"], "pink"), cell("الرسائل", "%d" % v["msgs"], "green"), cell("سعر الرسالة", ("$%.2f" % v["cost"]) if v.get("cost") is not None else "-", "blue")))
        body = "".join(rows) + "<p class=\"fbm\">كل حملات حسابك الإعلاني بفيسبوك (من الموقع ومن Ads Manager). «رسالة» = محادثة جديدة بدأت من الإعلان. القراءة من ميتا مباشرة وتتحدّث كل 5 دقايق تقريباً.</p>"
    return "<section class=\"dperf dfb\" aria-label=\"أرقام فيسبوك\">%s%s</section>" % (head, body)


def stats(on, off, manage=False, perf=None, fb=None):
    """نظرة سريعة من بيانات اللوحة نفسها: حملات نشطة وغير نشطة + (إن وُجد سجل حارس حقيقي) الصرف والنتائج وتكلفة النتيجة + رابط «حملاتي»."""
    card = lambda n, lab, ic, k: "<div class=\"ds k-%s\"><span class=\"si\">%s</span><b>%s</b><small>%s</small></div>" % (k, ui.icon(ic), n, esc(lab))
    mg = ("<a class=\"dall\" href=\"/campaigns\">%s حملاتي: متابعة وإيقاف وتشغيل <span aria-hidden=\"true\">‹</span></a>" % ui.icon("chart")) if manage else ""
    return "<section class=\"dstats\" aria-label=\"نظرة سريعة\">%s%s%s%s</section>" % (card(on, "حملات نشطة", "rocket", "green"), card(off, "حملات غير نشطة", "clock", "blue"), perf_card(perf) + fb_card(fb), mg)


def recent(camps, active_states, plat_logo):
    """آخر الحملات (أول 3 من سجل النظام) مع حالتها الحقيقية؛ بلا حملات = ما يظهر القسم. «عرض الكل» ← /campaigns."""
    items = [c for c in (camps or []) if isinstance(c, dict)][:3]
    if not items: return ""
    rows = []
    for c in items:
        stt = str(c.get("status") or "-"); live = stt.upper() in active_states
        rows.append("<li><span class=\"rl\">%s</span><div class=\"rn\"><b>%s</b><small dir=\"ltr\">%s</small></div><span class=\"rs %s\">%s</span></li>" % (
            plat_logo.get(str(c.get("platform") or ""), plat_logo.get("camp", "")), esc(c.get("name") or "-"), esc(str(c.get("created_at") or "")[:16].replace("T", " ")), "on" if live else "off", "نشطة" if live else esc(stt)))
    return ("<section class=\"drec\"><div class=\"drh\"><h2>آخر الحملات</h2><a href=\"/campaigns\">عرض الكل ‹</a></div><ul>%s</ul></section>" % "".join(rows))


def bottom_nav(path):
    """شريط تنقل سفلي ثابت: الرئيسية · الحملات · (+ إنشاء حملة بالمنتصف) · حملة مزدوجة · الحساب (يفتح لوحة الحساب/الأرصدة/الخروج). كلها صفحات موجودة."""
    p = str(path or "")
    on = lambda href: (p == "/") if href == "/" else (p == href or p.startswith(href + "/"))
    def it(href, label, ic):
        return "<a class=\"bi%s\" href=\"%s\"%s>%s<span>%s</span></a>" % (" on" if on(href) else "", href, " aria-current=\"page\"" if on(href) else "", _ic(ic), label)
    return ("<nav class=\"bnav\" aria-label=\"التنقل السفلي\">%s%s<a class=\"bplus\" href=\"/launch\" aria-label=\"إنشاء حملة\">%s</a>%s<a class=\"bi\" href=\"#menu\">%s<span>الحساب</span></a></nav>"
            % (it("/", "الرئيسية", "home"), it("/campaigns", "الحملات", "layers"), _ic("plus"), it("/launch/dual", "مزدوجة", "rocket"), _ic("user")))


DASH_CSS = """
/* ===== v126: واجهة موبايل أولاً (تُحقن آخر شي بعد UI_CSS). كل قواعد اللوحة تحت .dv2 فما تأثر بقية الصفحات؛ الشريط السفلي .bnav مستقل ===== */
.dv2{--g:12px;display:block}
.dv2 .dh{display:flex;align-items:center;justify-content:center;min-height:56px;margin:0 0 6px;position:relative}
.dbrand{display:flex;align-items:center;gap:9px;min-width:0}.dlogo{width:38px;height:38px;flex:none;filter:drop-shadow(0 4px 10px #7438C8aa)}
.dbrand b{display:block;font-size:1.12rem;line-height:1.15;letter-spacing:.2px}.dbrand small{display:block;font-size:.66rem;color:var(--mut);line-height:1.3;max-width:150px}
.dchatcard{display:flex;align-items:center;gap:10px;margin:8px 0;padding:10px 12px;border-radius:16px;background:#fff;color:#0f172a;text-decoration:none;box-shadow:0 6px 22px rgba(15,23,42,.22);border:1px solid #cbd5e1;animation:dchatin .45s ease-out}.dchatcard.low{border-color:#e11d48}.dchatav{font-size:26px}.dchattx{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}.dchattx b{font-size:14px}.dchattx small{font-size:12.5px;color:#475569;line-height:1.5;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}.dchatgo{font-size:12px;font-weight:700;color:#2563eb;white-space:nowrap}@keyframes dchatin{from{transform:translateY(-14px);opacity:0}to{transform:none;opacity:1}}.dbell{display:none;text-decoration:none}.bdot{position:absolute;top:-6px;left:-6px;min-width:18px;padding:1px 5px;border-radius:99px;background:#e11d48;color:#fff;font:700 11px/16px system-ui,sans-serif;text-align:center;box-shadow:0 0 0 2px #0b1220}
.dhero{position:relative;display:block;min-height:232px;overflow:hidden;border-radius:24px;margin:8px 0 var(--g);background:linear-gradient(135deg,#5b2bb0,#7438C8 45%,#2c2f9a);border:1px solid rgba(255,255,255,.2);box-shadow:0 22px 46px -22px #7438C8cc;isolation:isolate}
.dimg{position:absolute;z-index:0;left:0;bottom:0;height:100%;width:auto;max-width:55%;object-fit:cover;object-position:left bottom;-webkit-mask-image:linear-gradient(to right,#000 62%,transparent 100%);mask-image:linear-gradient(to right,#000 62%,transparent 100%)}
.dtx{position:relative;z-index:1;width:57%;padding:16px 16px 16px 4px;box-sizing:border-box}
.dtx h1{font-size:1.3rem;margin:.5rem 0 .15rem;line-height:1.3}.dtx h1 span{background:none;-webkit-text-fill-color:#fff;color:#fff}.dtx h1 em{font-style:normal}
.dtx p{margin:0 0 .7rem;color:#e6dcff;font-size:.84rem;line-height:1.5}
.dpill{display:inline-flex;align-items:center;gap:7px;padding:4px 12px;border-radius:99px;font-size:.78rem;font-weight:700;background:#16A87922;border:1px solid #16A87988;color:#b8f3df}
.dpill i{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 0 3px #16A87944}
.dpill.work{background:#7438C833;border-color:#c9a8ff88;color:#eadcff}.dpill.work i{background:#c9a8ff;animation:fabp 1.2s ease-in-out infinite}.dpill.wait{background:#2585E833;border-color:#2585E899;color:#cfe4ff}.dpill.wait i{background:var(--blue)}
.dhero .chip{margin:0 0 .6rem;display:inline-block}
.dchat{display:flex;align-items:center;justify-content:center;gap:7px;min-height:48px;padding:0 8px;font-size:.84rem;border-radius:16px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.4);color:#fff;font-weight:700;text-decoration:none;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);margin-top:4px}
.dchat:hover{background:rgba(255,255,255,.24)}.dchat:active{transform:scale(.98)}.dchat .ic{width:20px;height:20px}
.dv2 .dqs{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:0 0 var(--g)}
.dq{margin:0;min-width:0}.dq>button,a.dq{width:100%;min-height:84px;padding:10px 4px;margin:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:7px;border-radius:18px;background:rgba(255,255,255,.93);color:#111B45;border:1px solid rgba(255,255,255,.6);box-shadow:0 12px 26px -16px #000c;font-weight:700;text-decoration:none;text-align:center}
.dq>button:hover,a.dq:hover{background:#fff;box-shadow:0 16px 30px -16px #000d}.dq .qi{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;color:#fff;background:var(--k,#7438C8)}.dq .qi .ic{width:20px;height:20px}
.dq .ql{font-size:.74rem;line-height:1.25;font-weight:700}
.dq.k-violet{--k:#7438C8}.dq.k-pink{--k:#E83EAA}.dq.k-blue{--k:#2585E8}.dq.k-green{--k:#16A879}
.dperf{grid-column:1/-1;margin:0;padding:14px;border-radius:20px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12)}
.dperf .pfs{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.dperf .pf{text-align:center;padding:10px 4px;border-radius:14px;background:rgba(17,27,69,.55);border:1px solid var(--k,rgba(255,255,255,.12))}
.dperf .pf b{display:block;font-size:1.05rem;line-height:1.3;color:#fff;direction:ltr}.dperf .pf small{display:block;font-size:.7rem;opacity:.8;margin-top:2px}
.dperf .pf.k-pink{--k:#E83EAA}.dperf .pf.k-green{--k:#16A879}.dperf .pf.k-blue{--k:#2585E8}
.dperf p{margin:10px 2px 0;font-size:.72rem;line-height:1.5;opacity:.7}
.dperf.dfb{display:grid;gap:10px}.dperf h3{margin:0;font-size:.95rem;display:flex;align-items:center;gap:6px}.dperf .fbr>span{display:block;font-size:.78rem;opacity:.85;margin:0 2px 6px}.dperf p.fbm{margin:0}
.dstats{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:0 0 var(--g)}
.dall{grid-column:1/-1;display:flex;align-items:center;justify-content:center;gap:8px;min-height:48px;padding:0 14px;border-radius:16px;background:rgba(37,133,232,.9);color:#fff;font-weight:700;font-size:.9rem;text-decoration:none;box-shadow:0 12px 26px -16px #2585E8}.dall .ic{width:20px;height:20px}.dall:active{transform:scale(.98)}
.ds{background:rgba(255,255,255,.94);color:#111B45;border-radius:18px;padding:12px 8px 10px;text-align:center;box-shadow:0 12px 26px -18px #000c;min-width:0}
.ds .si{width:34px;height:34px;border-radius:11px;margin:0 auto 4px;display:grid;place-items:center;color:#fff;background:var(--k,#7438C8)}.ds .si .ic{width:18px;height:18px}
.ds b{display:block;font-size:1.55rem;line-height:1.1}.ds small{display:block;color:#4b5688;font-size:.72rem;margin-top:2px}
.ds.k-green{--k:#16A879}.ds.k-blue{--k:#2585E8}.ds.k-red{--k:#E34B59}
.dv2 .tiles{grid-template-columns:repeat(3,1fr);gap:10px;margin:0 0 var(--g)}
.dv2 .tile{padding:14px 6px 12px;gap:5px;border-radius:18px}.dv2 .tile svg{width:38px;height:38px}.dv2 .tile b{font-size:1.45rem}.dv2 .tile small{font-size:.74rem}
.dv2 .tile .tc{font-size:.62rem;padding:1px 8px}
.dv2 .c{margin:var(--g) 0;padding:16px}
.drec{background:rgba(255,255,255,.94);color:#111B45;border-radius:20px;padding:14px 14px 6px;margin:var(--g) 0;box-shadow:0 14px 30px -20px #000c}
.drh{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:4px}.drh h2{margin:0;font-size:1.05rem;color:#111B45}.drh a{color:#7438C8;font-weight:700;font-size:.85rem;text-decoration:none;min-height:40px;display:inline-flex;align-items:center}
.drec ul{list-style:none;margin:0;padding:0}.drec li{display:flex;align-items:center;gap:11px;padding:11px 0;border-top:1px solid #e3e7f5}.drec li:first-child{border-top:0}
.rl svg{width:36px;height:36px;flex:none;display:block}.rn{flex:1;min-width:0}.rn b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.95rem}.rn small{display:block;color:#5a6595;font-size:.72rem;text-align:right}
.rs{font-size:.74rem;font-weight:700;padding:4px 11px;border-radius:99px;white-space:nowrap;max-width:42%;overflow:hidden;text-overflow:ellipsis}.rs.on{background:#16A87922;color:#0b7a58;border:1px solid #16A87966}.rs.off{background:#e8ebf7;color:#4b5688;border:1px solid #cfd5ea}
/* ---- الشريط السفلي الثابت (كل صفحات المستخدم المسجّل) ---- */
.bnav{position:fixed;z-index:55;inset-inline:0;bottom:0;display:grid;grid-template-columns:1fr 1fr 74px 1fr 1fr;align-items:end;padding:6px max(8px,env(safe-area-inset-right)) calc(6px + env(safe-area-inset-bottom)) max(8px,env(safe-area-inset-left));background:rgba(17,27,69,.96);border-top:1px solid rgba(169,184,232,.28);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);box-shadow:0 -14px 34px -18px #000d}
.bi{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:54px;color:#A9B8E8;text-decoration:none;font-size:.7rem;font-weight:700;-webkit-tap-highlight-color:transparent;border-radius:14px}
.bi .ic{width:23px;height:23px}.bi.on{color:#fff}.bi.on .ic{color:var(--pink2,#F58BCB)}.bi:active{transform:scale(.94)}.bi:focus-visible,.bplus:focus-visible{outline:3px solid #fff;outline-offset:2px}
.bplus{justify-self:center;width:62px;height:62px;margin-top:-30px;border-radius:50%;display:grid;place-items:center;color:#fff;text-decoration:none;background:linear-gradient(135deg,#7438C8,#E83EAA);border:4px solid #111B45;box-shadow:0 12px 28px -8px #E83EAAcc}.bplus .ic{width:30px;height:30px;stroke-width:2.3}.bplus:active{transform:scale(.94)}
body:has(.bnav) .w{padding-bottom:calc(128px + env(safe-area-inset-bottom))}
body:has(.bnav) .fab{width:56px;height:56px;bottom:calc(104px + env(safe-area-inset-bottom))}body:has(.bnav) .fab .botg,body:has(.bnav) .fab.pro .emp{width:100%}
body:has(.bnav) .pwa-bar{bottom:calc(84px + env(safe-area-inset-bottom))}
@media (max-width:380px){.dbrand small{display:none}.dtx h1{font-size:1.3rem}.dq .ql{font-size:.68rem}.dv2 .dqs,.dstats,.dv2 .tiles{gap:8px}.ds b{font-size:1.35rem}.rs{max-width:38%}}
/* ---- تابلت: توزيع متوازن ---- */
@media (min-width:768px){
 body:has(.dv2) .w{max-width:1120px}
 .dv2{--g:16px}.dv2 .dh{justify-content:flex-start}.dbrand small{max-width:none;font-size:.78rem}.dbrand b{font-size:1.3rem}
 .dhero{min-height:260px}.dimg{max-width:48%;-webkit-mask-image:linear-gradient(to right,#000 70%,transparent 100%);mask-image:linear-gradient(to right,#000 70%,transparent 100%)}.dtx{width:52%;padding:30px 34px 30px 10px}
 .dtx h1{font-size:2rem}.dtx p{font-size:1.05rem}.dchat{display:inline-flex;min-width:260px;font-size:.95rem;padding:0 20px}
 .dq>button,a.dq{min-height:104px}.dq .qi{width:42px;height:42px}.dq .ql{font-size:.88rem}
 .ds b{font-size:1.9rem}.ds small{font-size:.82rem}
 .dv2 .tiles{grid-template-columns:repeat(6,1fr)}
 .dbell{display:grid;place-items:center;position:absolute;inset-inline-end:62px;top:5px;width:46px;height:46px;border-radius:14px;background:#0b1a3acc;border:1px solid rgba(255,255,255,.28);color:#fff}.dbell .ic{width:22px;height:22px}
 .bnav{inset-inline:auto;left:50%;right:auto;transform:translateX(-50%);width:min(560px,calc(100vw - 32px));bottom:16px;border:1px solid rgba(169,184,232,.32);border-radius:26px;padding-bottom:6px}
 body:has(.bnav) .fab{bottom:96px}
}
/* ---- ديسكتوب: لوحة تحكم واسعة ---- */
@media (min-width:1100px){
 body:has(.dv2) .w{max-width:1240px}
 .dv2{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);column-gap:22px;align-items:start}
 .dv2>*{grid-column:1/-1}
 .dv2>.dhero{grid-column:1;grid-row:2/4;margin-top:0}.dv2>.dqs{grid-column:2;grid-row:2;margin-top:0}.dv2>.dstats{grid-column:2;grid-row:3;margin-top:0}
 .dv2>.dhero{min-height:100%}
 .dq>button,a.dq{min-height:116px}
 .drec ul{display:grid;grid-template-columns:1fr 1fr;column-gap:26px}.drec li:nth-child(2){border-top:0}
}
@media (prefers-reduced-motion:reduce){.dpill i,.dpill.work i{animation:none}}
"""
