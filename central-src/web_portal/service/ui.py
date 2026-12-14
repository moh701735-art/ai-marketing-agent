# -*- coding: utf-8 -*-
"""Design System للموقع (v61): ثوابت الهوية + أيقونات SVG موحّدة + أنماط المكوّنات. وحدة نقية بدون I/O ولا منطق عمل.
UI_CSS يُحقن بعد CSS الأساسي بـpages.page() فيتبدّل شكل كل الصفحات بدون المساس بالـHTML أو المسارات؛ الأيقونات SVG inline (CSP: بلا موارد خارجية)."""

COLORS = {"navy": "#111B45", "violet": "#7438C8", "pink": "#E83EAA", "blue": "#2585E8", "green": "#16A879", "red": "#E34B59", "ink": "#FFFFFF", "mut": "#A9B8E8"}

_P = {  # أيقونات خطية 24×24 (stroke): اسم -> محتوى SVG
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "rocket": '<path d="M5 15c-1.5 1.3-2 5-2 5s3.7-.5 5-2c.7-.8.7-2.1-.1-2.9s-2.1-.8-2.9-.1z"/><path d="m12 15-3-3a22 22 0 0 1 2-4 13 13 0 0 1 11-5c0 3-1 8-5 12a22 22 0 0 1-4 2z"/><path d="M9 12H4s.6-3 2-4c1.6-1.1 5 0 5 0"/><path d="M12 15v5s3-.6 4-2c1.1-1.6 0-5 0-5"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M7 15v3"/><path d="M12 10v8"/><path d="M17 6v12"/>',
    "bot": '<rect x="4" y="8" width="16" height="12" rx="3.5"/><path d="M12 8V5"/><circle cx="12" cy="3.6" r="1.2"/><circle cx="9" cy="14" r="1.3"/><circle cx="15" cy="14" r="1.3"/><path d="M2 13.5v3M22 13.5v3"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "gem": '<path d="M6 3h12l4 6-10 12L2 9z"/><path d="M2 9h20"/><path d="m12 21-4-12 4-6 4 6z"/>',
    "package": '<path d="m21 8-9-5-9 5v8l9 5 9-5z"/><path d="m3 8 9 5 9-5"/><path d="M12 13v8"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/>',
    "panels": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    "headset": '<path d="M3 14v-2a9 9 0 0 1 18 0v2"/><path d="M21 15a2 2 0 0 1-2 2h-1v-6h1a2 2 0 0 1 2 2zM3 15a2 2 0 0 0 2 2h1v-6H5a2 2 0 0 0-2 2z"/><path d="M18 17v1a3 3 0 0 1-3 3h-2"/>',
    "bell": '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>', "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "pencil": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "wallet": '<path d="M3 7a2 2 0 0 1 2-2h13v4"/><path d="M3 7v11a2 2 0 0 0 2 2h14a1 1 0 0 0 1-1v-3"/><path d="M21 9h-5a2 2 0 0 0 0 4h5z"/>',
    "send": '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
    "alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "sparkles": '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 3v4M17 5h4"/>',
}
NAV_ICONS = ("dashboard", "rocket", "chart", "bot", "grid", "gem", "package", "file", "panels", "settings", "headset", "bell")


def icon(name, cls=""):
    """أيقونة SVG inline بلون النص الحالي. اسم غير معروف ← سلسلة فاضية (ما نكسر الصفحة)."""
    p = _P.get(name)
    if not p: return ""
    return "<svg class=\"ic%s\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\" focusable=\"false\">%s</svg>" % ((" " + cls) if cls else "", p)


def bot_glyph():
    """روبوت الموظف الذكي للزر العائم والرأس (أبيض على تدرج)."""
    return icon("bot", "botg")


EMP_SVG = ("<svg class=\"emp\" viewBox=\"0 0 120 120\" aria-hidden=\"true\" focusable=\"false\">"
           "<rect x=\"29\" y=\"36\" width=\"62\" height=\"62\" rx=\"18\" fill=\"#111B45\"/>"                                                    # ظهر الكرسي
           "<path d=\"M33 112V84q0-15 15-17h24q15 2 15 17v28z\" fill=\"#2B3C9A\"/>"                                                         # بدلة
           "<path d=\"M52 66l8 14 8-14z\" fill=\"#fff\"/><path d=\"M60 70l-3 5 3 11 3-11z\" fill=\"#E83EAA\"/>"                           # قميص + ربطة
           "<rect x=\"54\" y=\"56\" width=\"12\" height=\"11\" rx=\"4\" fill=\"#E8A97E\"/>"                                               # رقبة
           "<ellipse cx=\"60\" cy=\"44\" rx=\"15\" ry=\"17\" fill=\"#F2BC91\"/><ellipse cx=\"45\" cy=\"46\" rx=\"2.6\" ry=\"4\" fill=\"#E8A97E\"/><ellipse cx=\"75\" cy=\"46\" rx=\"2.6\" ry=\"4\" fill=\"#E8A97E\"/>"
           "<path d=\"M44 42q-1-21 16-21t16 21q-4-10-16-10t-16 10z\" fill=\"#2A1C1A\"/>"                                                    # شعر
           "<circle cx=\"54\" cy=\"46\" r=\"2\" fill=\"#111B45\"/><circle cx=\"66\" cy=\"46\" r=\"2\" fill=\"#111B45\"/>"
           "<path d=\"M54 53q6 5 12 0\" fill=\"none\" stroke=\"#A85A3C\" stroke-width=\"2\" stroke-linecap=\"round\"/>"                           # ابتسامة
           "<path d=\"M42 46q-1-25 18-25t18 25\" fill=\"none\" stroke=\"#E83EAA\" stroke-width=\"3\" stroke-linecap=\"round\"/><rect x=\"39.5\" y=\"43\" width=\"5\" height=\"11\" rx=\"2.5\" fill=\"#E83EAA\"/>"   # سماعة
           "<path d=\"M42 52q1 9 9 9\" fill=\"none\" stroke=\"#E83EAA\" stroke-width=\"2\" stroke-linecap=\"round\"/><circle cx=\"52\" cy=\"61\" r=\"2.3\" fill=\"#E83EAA\"/>"
           "<path d=\"M35 82Q31 100 44 104M85 82Q89 100 76 104\" fill=\"none\" stroke=\"#2B3C9A\" stroke-width=\"10\" stroke-linecap=\"round\"/>"      # الذراعين
           "<rect x=\"27\" y=\"94\" width=\"66\" height=\"20\" rx=\"5\" fill=\"#D4DAF2\"/><rect x=\"27\" y=\"94\" width=\"66\" height=\"5\" rx=\"2.5\" fill=\"#B8C0E6\"/>"   # اللابتوب (ظهر الشاشة)
           "<path d=\"M60 100l2 4 4 2-4 2-2 4-2-4-4-2 4-2z\" fill=\"#E83EAA\"/>"                                                           # شعار نجمة
           "</svg>")


def employee_glyph():
    """رسمة «موظف الترويج الذكي»: موظف جالس على كرسي أمام لابتوب (مو روبوت)، خلفية شفافة، ألوان الموقع، واضحة بحجم 28px."""
    return EMP_SVG


SCHED_STATES = {"scheduled": ("مجدولة", "s-sched"), "running": ("قيد التنفيذ", "s-run"), "done": ("مكتملة", "s-done"), "canceled": ("ملغاة", "s-cancel"), "failed": ("فشلت", "s-fail")}


def sched_card(name, platform_label, start, stop, state, remaining=""):
    """بطاقة حملة مجدولة: اسم، منصة، تشغيل، إيقاف، حالة ملوّنة، الوقت المتبقي. مكوّن فقط: يُستعمل حيث توجد بيانات فعلية (ما نخترع)."""
    import html
    e = lambda x: html.escape(str(x if x is not None else ""), quote=True)
    lab, cls = SCHED_STATES.get(state, ("—", "s-cancel"))
    row = lambda k, v: ("<div><dt>%s</dt><dd>%s</dd></div>" % (e(k), e(v))) if v else ""
    return ("<div class=\"sc %s\"><div class=\"sch\"><b>%s</b><span class=\"stt\">%s</span></div><p class=\"scp\">%s</p><dl class=\"scg\">%s%s%s</dl></div>"
            % (cls, e(name)[:80], e(lab), e(platform_label), row("التشغيل", start), row("الإيقاف", stop), row("المتبقي", remaining)))


UI_CSS = """
/* ===== v61: Design System (يتغلّب على الأساسي لأنه آخر CSS) ===== */
:root{--navy:#111B45;--violet:#7438C8;--pink:#E83EAA;--pink2:#F58BCB;--blue:#2585E8;--green:#16A879;--red:#E34B59;--ink:#fff;--mut:#A9B8E8;--card:rgba(17,27,69,.72);--line:rgba(169,184,232,.22);--r:16px}
body{background:linear-gradient(125deg,#0c1236,#111B45 36%,#1b2872 62%,#4a2a9a 86%,#7438C8);background-size:260% 260%;background-attachment:fixed}
.w{padding-bottom:110px}
.c{background:var(--card);border-color:var(--line)}
button,a.b{min-height:46px;display:inline-flex;align-items:center;justify-content:center;gap:8px;touch-action:manipulation;-webkit-tap-highlight-color:transparent;background:linear-gradient(90deg,var(--pink),#c336b8 70%,var(--violet));box-shadow:0 10px 26px -12px #E83EAAcc}
button:hover,a.b:hover{box-shadow:0 16px 34px -12px #E83EAAee}
button:active,a.b:active{transform:translateY(0) scale(.97)}
button:focus-visible,a.b:focus-visible,.ni:focus-visible{outline:3px solid #fff;outline-offset:2px}
button:disabled,a.b[aria-disabled=true]{opacity:.5;cursor:not-allowed;transform:none;box-shadow:none;filter:grayscale(.3)}
button.yes,a.b.yes,.b.yes{background:var(--blue);box-shadow:0 10px 24px -12px #2585E8e6}
button.no,a.b.no,.b.no{background:var(--red);box-shadow:0 10px 24px -12px #E34B59e6}
button.edit,a.b.edit,.b.edit{background:var(--violet);box-shadow:0 10px 24px -12px #7438C8e6}
button.go,a.b.go,.b.go{background:var(--green);box-shadow:0 10px 24px -12px #16A879e6}
button.neutral,a.b.neutral,.b.neutral{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.28);box-shadow:none}
button.loading{position:relative;color:transparent!important;pointer-events:none}
button.loading::after{content:"";position:absolute;width:18px;height:18px;border:3px solid #fff7;border-top-color:#fff;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.ic{width:20px;height:20px;flex:none}
.chip.ok,.stt.ok{background:#16A87926;border-color:#16A87977;color:#b8f3df}.chip.off{background:#E34B5926;border-color:#E34B5977;color:#ffc9cf}
/* ---- الموظف الذكي: الزر العائم + النافذة ---- */
.fab{left:max(14px,env(safe-area-inset-left));bottom:calc(18px + env(safe-area-inset-bottom));width:62px;height:62px;background:linear-gradient(135deg,var(--violet),var(--pink));box-shadow:0 14px 34px -8px #7438C8ee,0 0 0 4px #ffffff22}
.fab .botg{width:32px;height:32px;color:#fff;stroke-width:1.7}
.fab:has(.dot){animation:fabp 2.4s ease-in-out infinite}@keyframes fabp{0%,100%{box-shadow:0 14px 34px -8px #7438C8ee,0 0 0 4px #ffffff22}50%{box-shadow:0 14px 34px -8px #E83EAAff,0 0 0 10px #E83EAA33}}
.fab:active{transform:scale(.94)}.chat:target{animation:swap .45s cubic-bezier(.2,.7,.2,1) both}
.chat{left:max(12px,env(safe-area-inset-left));bottom:calc(92px + env(safe-area-inset-bottom));width:min(420px,calc(100vw - 24px));height:min(640px,calc(100dvh - 120px));background:rgba(14,22,58,.94);border-color:var(--line)}
.chat .hd{padding:12px 14px;background:linear-gradient(90deg,#7438C855,#E83EAA33);gap:10px}
.chat .hd .who{display:flex;align-items:center;gap:10px;min-width:0}.chat .hd .av{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,var(--violet),var(--pink));flex:none}.chat .hd .av .ic{width:24px;height:24px;color:#fff}
.chat .hd .who b{display:block;font-size:1rem;line-height:1.2}.chat .hd .x{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:rgba(255,255,255,.1);flex:none}
.st{display:inline-flex;align-items:center;gap:6px;font-size:.76rem;color:var(--mut)}.st::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--green)}
.st-work::before{background:var(--violet);animation:fabp 1.2s ease-in-out infinite}.st-wait::before{background:var(--blue)}.st-done::before{background:var(--green)}.st-err::before{background:var(--red)}
.msgs{padding:12px 12px 6px;gap:12px;overscroll-behavior:contain}
.bub{max-width:90%;line-height:1.7}
.bub.u{background:linear-gradient(135deg,#7438C8dd,#2585E8dd);border:0;border-radius:18px 18px 18px 6px}
.bub.a{background:rgba(255,255,255,.08);border:1px solid var(--line);border-radius:18px 18px 6px 18px}
.chat form.send{background:rgba(10,16,44,.7);padding:10px calc(10px + env(safe-area-inset-right)) calc(10px + env(safe-area-inset-bottom))}
.chat form.send textarea{min-height:48px;border-radius:14px}.chat form.send button{background:var(--blue);min-width:56px;margin:0;box-shadow:0 8px 20px -10px #2585E8}
.chat form.send button .ic{width:18px;height:18px;transform:scaleX(-1)}.rvt{margin:0 0 8px;padding:10px 13px;background:rgba(255,255,255,.08);border:1px solid var(--line);border-radius:18px 18px 6px 18px;white-space:pre-wrap;overflow-wrap:anywhere}.rvg .wide{grid-column:1/-1}
/* ---- بطاقة المراجعة (رفع حملة) ---- */
.bub.rvb{max-width:96%;padding:0;background:none;border:0}
.rv{border-radius:18px;overflow:hidden;background:rgba(17,27,69,.9);border:1px solid var(--line);min-width:250px;max-width:100%}
.rvh{display:flex;align-items:center;gap:10px;padding:12px 14px;background:linear-gradient(90deg,#7438C844,#2585E833)}
.rvh .pl{width:34px;height:34px;flex:none}.rvh .pl svg{width:34px;height:34px}.rvh .tt{flex:1;min-width:0}.rvh .tt b{display:block;font-size:1rem}.rvh .tt small{color:var(--mut)}
.rvs{font-size:.72rem;padding:3px 10px;border-radius:99px;background:#2585E833;border:1px solid #2585E888;color:#cfe4ff;white-space:nowrap}
.rvg{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0;padding:12px 14px}.rvg>div{background:rgba(255,255,255,.06);border-radius:12px;padding:8px 10px;min-width:0}
.rvg .pri{grid-column:1/-1}.rvg dt{font-size:.7rem;color:var(--mut)}.rvg dd{margin:2px 0 0;font-weight:700;font-size:.9rem;overflow-wrap:anywhere}.rvg .sec dd{font-weight:500;font-size:.8rem;color:#dbe4ff}
.rvbtns{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:4px 14px 14px}.rvbtns form{margin:0}.rvbtns button,.rvbtns a.b{width:100%;margin:0;min-height:50px}
.rvbtns.one{grid-template-columns:1fr}
.rc .ra{white-space:pre-wrap}.rc .acts{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:2px 12px 12px}.rc .acts form{margin:0}.rc .acts button{width:100%;margin:0;min-height:46px;font-size:.92rem}
.rc .acts{background:rgba(0,0,0,.22)}
/* ---- القائمة الرئيسية ---- */
.mnav{display:grid;gap:8px;margin:6px 0 10px}
.ni{display:flex;align-items:center;gap:12px;min-height:50px;padding:0 14px;border-radius:14px;background:rgba(255,255,255,.07);border:1px solid var(--line);color:#fff;text-decoration:none;font-weight:600;transition:transform .2s,background .2s}
.ni .ni-i{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;flex:none;background:var(--k,#7438C8)}.ni .ni-i .ic{width:19px;height:19px;color:#fff}
.ni:hover{background:rgba(255,255,255,.12)}.ni:active{transform:scale(.97)}
.ni[aria-current=page]{background:linear-gradient(90deg,#E83EAA33,#7438C833);border-color:#E83EAA99;box-shadow:inset 3px 0 0 var(--pink)}
.ni.k-pink{--k:#E83EAA}.ni.k-blue{--k:#2585E8}.ni.k-violet{--k:#7438C8}.ni.k-green{--k:#16A879}.ni.k-red{--k:#E34B59}
.ni .nb{margin-inline-start:auto}
/* ---- بلاطات اللوحة ---- */
.tile{background:var(--card);border-color:var(--line)}.tile b{font-size:2.1rem}.tile small{font-size:.82rem}
.tile .tc{font-size:.68rem;font-weight:700;padding:2px 9px;border-radius:99px;background:#16A87926;border:1px solid #16A87977;color:#b8f3df}.tile .tc.w2{background:#F5A62326;border-color:#F5A62377;color:#ffe2a8}
.hero .b .ic{width:20px}
/* ---- بطاقات الجدولة/الحالات ---- */
.sc{border-radius:16px;padding:12px 14px;margin:10px 0;background:var(--card);border:1px solid var(--line);border-inline-start:6px solid var(--blue)}
.sc .sch{display:flex;justify-content:space-between;gap:8px;align-items:center}.sc .scp{margin:2px 0 8px;color:var(--mut);font-size:.85rem}
.sc .stt{font-size:.74rem;padding:3px 10px;border-radius:99px;background:#2585E833;border:1px solid #2585E888}
.sc.s-run{border-inline-start-color:var(--violet)}.sc.s-run .stt{background:#7438C833;border-color:#7438C888}
.sc.s-done{border-inline-start-color:var(--green)}.sc.s-done .stt{background:#16A87933;border-color:#16A87988}
.sc.s-cancel{border-inline-start-color:#8a93b8}.sc.s-cancel .stt{background:#8a93b833;border-color:#8a93b888}
.sc.s-fail{border-inline-start-color:var(--red)}.sc.s-fail .stt{background:#E34B5933;border-color:#E34B5988}
.scg{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:0}.scg dt{font-size:.7rem;color:var(--mut)}.scg dd{margin:0;font-weight:700;font-size:.85rem}
button.yes,button.no,button.edit,button.go,a.b.yes,a.b.no,a.b.edit,a.b.go{color:#fff}
.plats svg{width:38px;height:38px;vertical-align:middle;margin-inline-end:6px}.plats br{display:none}.plats>div{display:flex;flex-direction:column;align-items:flex-start;gap:6px}
.btns{align-items:stretch;display:flex;flex-wrap:wrap;gap:10px}.btns button,.btns a{min-height:50px;display:inline-flex;align-items:center;justify-content:center}
.btns>*{flex:1 1 150px}.btns form{margin:0}.btns button,.btns a.b,.btns a{width:100%;text-align:center}
@media (max-width:600px){.chat{height:calc(100dvh - 200px);top:auto}}
@media (max-width:480px){.w{padding-inline:12px}.tiles{grid-template-columns:repeat(2,1fr)}.rvg{grid-template-columns:1fr}.chat{left:8px;right:8px;width:auto;bottom:calc(86px + env(safe-area-inset-bottom))}}
/* ---- v119: موظف الترويج الذكي (واجهة احترافية؛ تظهر فقط لمن فُعّل له AGENT_PRO) ---- */
.fab.pro{width:70px;height:70px}.fab.pro .emp{width:56px;height:56px;margin-top:3px}.fab.pro small{bottom:-21px;left:0;right:auto;transform:none;font-size:.68rem}
.chat.pro .hd .av{width:48px;height:48px;border-radius:50%;overflow:hidden;position:relative;flex:none}.chat.pro .hd .av .emp{width:46px;height:46px;margin-top:3px}
.chat.pro .hd .who i{display:block;font-style:normal;font-size:.72rem;color:var(--mut);margin:1px 0 2px}
.qk{display:flex;gap:6px;padding:8px 10px;overflow-x:auto;border-bottom:1px solid var(--line);scrollbar-width:none;-webkit-overflow-scrolling:touch}.qk::-webkit-scrollbar{display:none}
.qk form{margin:0;flex:none}.qk button{min-height:36px;padding:6px 13px;font-size:.82rem;border-radius:18px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.26);box-shadow:none;white-space:nowrap}
.qk button:hover{background:rgba(232,62,170,.28);box-shadow:none}.qk button:disabled{opacity:.5}
@media (prefers-reduced-motion:reduce){*{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
"""
