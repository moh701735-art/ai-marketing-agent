# -*- coding: utf-8 -*-
"""v150: واجهة «موقع الوكيل» المنفصلة (تصميم الصور الستة): ثيم داكن بنفسجي، بطاقات زجاجية، شريط تنقّل سفلي، بدون أي JS (CSP).
كل نص متغيّر يمر عبر esc(). هذي الوحدة تعرض فقط؛ ما تلمس بيانات ولا صلاحيات."""
from .pages import esc

_IC = {
    "home": "<path d=\"M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z\"/>",
    "users": "<circle cx=\"9\" cy=\"8\" r=\"3.2\"/><path d=\"M2.5 20c.4-3.6 3-5.5 6.5-5.5s6.1 1.9 6.5 5.5\"/><circle cx=\"17\" cy=\"9\" r=\"2.4\"/><path d=\"M17.5 14.2c2.2.3 3.7 1.8 4 4.3\"/>",
    "menu": "<path d=\"M4 7h16M4 12h16M4 17h16\"/>",
    "phone": "<path d=\"M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z\"/>",
    "plus": "<path d=\"M12 5v14M5 12h14\"/>",
    "user": "<circle cx=\"12\" cy=\"8\" r=\"4\"/><path d=\"M4 21c.6-4.2 3.8-6.5 8-6.5s7.4 2.3 8 6.5\"/>",
    "search": "<circle cx=\"11\" cy=\"11\" r=\"6.5\"/><path d=\"M20 20l-4.2-4.2\"/>",
    "wa": "<path d=\"M4 20l1.3-4.2A8 8 0 1 1 8.4 19z\"/><path d=\"M9 9c.2 2.8 2.2 4.8 5 5l1.2-1.3-1.8-1-.8.6c-.8-.4-1.5-1.1-1.9-1.9l.6-.8-1-1.8z\"/>",
    "spend": "<ellipse cx=\"12\" cy=\"6\" rx=\"7\" ry=\"3\"/><path d=\"M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6\"/>",
    "mega": "<path d=\"M3 10v4a1 1 0 0 0 1 1h3l8 4V5L7 9H4a1 1 0 0 0-1 1z\"/><path d=\"M19 9a4 4 0 0 1 0 6\"/>",
    "eye": "<path d=\"M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>",
    "back": "<path d=\"M9 5l7 7-7 7\"/>",
    "badge": "<path d=\"M12 2l2.4 2 3.1-.3 1 3 2.6 1.7-1 3 1 3-2.6 1.7-1 3-3.1-.3L12 22l-2.4-2-3.1.3-1-3L2.9 15.6l1-3-1-3 2.6-1.7 1-3 3.1.3z\"/><path d=\"M8.5 12.2l2.5 2.5 4.5-4.8\"/>",
    "check": "<path d=\"M5 12.5l4.5 4.5L19 7.5\"/>",
    "x": "<path d=\"M6 6l12 12M18 6L6 18\"/>",
}


def ic(name, size=20):
    return "<svg class=\"ic\" width=\"%d\" height=\"%d\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">%s</svg>" % (size, size, _IC.get(name, ""))


CSS = """
:root{--bg:#090920;--card:rgba(255,255,255,.055);--bd:rgba(150,130,255,.22);--tx:#eef0ff;--mut:#9aa0c8;--ac1:#6c4cf6;--ac2:#a23ce8;--ok:#35d07f;--wt:#ffb02e;--bad:#ff5a6a;--bl:#4ea1ff}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html{background:var(--bg)}
body{margin:0;min-height:100vh;color:var(--tx);font-family:-apple-system,"SF Arabic","Segoe UI",Tahoma,"Noto Sans Arabic",Arial,sans-serif;line-height:1.55;
background:radial-gradient(900px 500px at 85% -5%,rgba(120,70,255,.38),transparent 60%),radial-gradient(700px 500px at -10% 40%,rgba(40,90,220,.22),transparent 60%),var(--bg);background-attachment:fixed;padding-bottom:96px}
a{color:inherit;text-decoration:none}
.top{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:max(14px,env(safe-area-inset-top)) 18px 10px;position:sticky;top:0;z-index:5;background:linear-gradient(180deg,rgba(9,9,32,.96),rgba(9,9,32,.78));backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-bottom:1px solid rgba(255,255,255,.06)}
.top h1{margin:0;font-size:1.15rem;display:flex;align-items:center;gap:8px}.top h1 .ic{color:#9b8cff}.top h1 .pt{font-size:.68rem;font-weight:700;color:#ffd978;border:1px solid rgba(255,217,120,.55);background:rgba(255,217,120,.1);border-radius:10px;padding:3px 9px;white-space:nowrap}
.top .sub{font-size:.8rem;color:var(--mut)}
.wrap{max-width:560px;margin:0 auto;padding:6px 16px 90px;overflow-x:hidden}.wrap *{min-width:0}form,.field,.card{max-width:100%}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:14px 0}
.tile{background:var(--card);border:1px solid var(--bd);border-radius:18px;padding:12px 10px;box-shadow:0 10px 30px -18px #000,inset 0 1px 0 rgba(255,255,255,.07)}
.tile small{display:flex;align-items:center;gap:6px;color:var(--mut);font-size:.78rem}.tile b{display:block;font-size:1.35rem;margin-top:4px;letter-spacing:.2px}
.tile.g b{color:#5ee59b}.tile.c b{color:#58d3ee}.tile.p b{color:#c0aaff}
.card{background:var(--card);border:1px solid var(--bd);border-radius:22px;padding:16px;margin:14px 0;box-shadow:0 14px 40px -22px #000,inset 0 1px 0 rgba(255,255,255,.06)}
.card h2{margin:0 0 8px;font-size:1.05rem;display:flex;align-items:center;gap:8px}
.m{color:var(--mut);font-size:.86rem}.cap{color:var(--mut);font-size:.78rem}
.srch{display:flex;align-items:center;gap:10px;background:rgba(255,255,255,.06);border:1px solid var(--bd);border-radius:16px;padding:4px 14px;margin:6px 0 12px}
.srch input{flex:1;background:transparent;border:0;color:var(--tx);font-size:1rem;padding:12px 0;outline:none;min-width:0}.srch .ic{color:var(--mut)}
.srch button{display:none}
.seg{display:flex;background:rgba(255,255,255,.06);border:1px solid var(--bd);border-radius:16px;padding:4px;gap:4px;margin:0 0 14px}
.seg a{flex:1;text-align:center;padding:10px 4px;border-radius:12px;color:var(--mut);font-size:.92rem;font-weight:600}
.seg a.on{color:#fff;background:linear-gradient(90deg,rgba(108,76,246,.55),rgba(162,60,232,.45));box-shadow:0 0 0 1px rgba(170,140,255,.5) inset}
.adv{display:block;background:var(--card);border:1px solid var(--bd);border-radius:22px;padding:14px 14px 12px;margin:12px 0;box-shadow:0 14px 36px -22px #000,inset 0 1px 0 rgba(255,255,255,.06)}
.adv .h{display:flex;align-items:center;gap:12px}
.av{width:46px;height:46px;border-radius:50%;flex:none;display:grid;place-items:center;font-weight:800;font-size:1.1rem;background:linear-gradient(135deg,#3fa5c9,#9a4fe0 60%,#d85fb0);box-shadow:0 6px 18px -6px #8a5cff}
.adv .nm{flex:1;min-width:0}.adv .nm b{display:block;font-size:1.05rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.adv .nm span{color:var(--mut);font-size:.82rem;direction:ltr;unicode-bidi:embed}
.bdg{flex:none;font-size:.78rem;font-weight:700;border-radius:10px;padding:4px 10px;border:1px solid}
.bdg.ok{color:var(--ok);border-color:rgba(53,208,127,.55);background:rgba(53,208,127,.1)}.bdg.wt{color:var(--wt);border-color:rgba(255,176,46,.55);background:rgba(255,176,46,.1)}
.bdg.bad{color:var(--bad);border-color:rgba(255,90,106,.55);background:rgba(255,90,106,.1)}.bdg.idle{color:var(--mut);border-color:rgba(154,160,200,.4);background:rgba(154,160,200,.08)}
.adv .st{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:12px;padding-top:10px;border-top:1px solid rgba(255,255,255,.07);font-size:.86rem;color:#d6d9f5}
.adv .st span{display:inline-flex;align-items:center;gap:6px}.adv .st .ic{color:var(--mut)}
.fab{position:fixed;inset-inline-start:16px;bottom:92px;z-index:6;background:linear-gradient(90deg,var(--ac1),var(--ac2));color:#fff;border-radius:999px;padding:14px 22px;font-weight:700;display:flex;align-items:center;gap:8px;box-shadow:0 14px 34px -10px #7c4dff}
.nav{position:fixed;bottom:0;left:0;right:0;z-index:7;display:flex;justify-content:space-around;align-items:flex-end;padding:8px 10px max(10px,env(safe-area-inset-bottom));background:linear-gradient(180deg,rgba(14,14,42,.92),rgba(9,9,32,.98));border-top:1px solid rgba(255,255,255,.08);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.nav a{flex:1;max-width:120px;text-align:center;color:var(--mut);font-size:.78rem;display:flex;flex-direction:column;align-items:center;gap:3px;padding:6px 0;position:relative}
.nav a.on{color:#b8a4ff}.nav a.on::before{content:"";position:absolute;top:-9px;width:42px;height:3px;border-radius:3px;background:linear-gradient(90deg,var(--ac1),var(--ac2))}
.nav a.mid{margin-top:-30px}.nav a.mid span.pl{width:56px;height:56px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(135deg,var(--ac1),var(--ac2));color:#fff;box-shadow:0 12px 28px -8px #8a5cff,0 0 0 5px rgba(9,9,32,.95)}
label{display:block;color:#c9cdf0;font-size:.9rem;margin:2px 0 8px;font-weight:600}
input,select{width:100%;max-width:100%;text-overflow:ellipsis;background:rgba(255,255,255,.07);border:1px solid var(--bd);color:var(--tx);border-radius:14px;padding:14px;font-size:1rem;outline:none;font-family:inherit}
input:focus,select:focus{border-color:#8f78ff;box-shadow:0 0 0 3px rgba(143,120,255,.25)}
select option{color:#111}
input[readonly]{direction:ltr;text-align:left;font-size:.9rem}
.field{background:var(--card);border:1px solid var(--bd);border-radius:20px;padding:14px;margin:12px 0}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.pick{display:flex;gap:8px;position:relative}.pick input{position:absolute;opacity:0;pointer-events:none;width:1px;height:1px;padding:0;border:0}.pick label{flex:1;margin:0;text-align:center;padding:13px 6px;border-radius:14px;border:1px solid var(--bd);background:rgba(255,255,255,.05);cursor:pointer;color:var(--mut)}
.pick input:checked+label{color:#fff;background:linear-gradient(90deg,rgba(108,76,246,.6),rgba(162,60,232,.5));border-color:#9b86ff}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;border:0;border-radius:16px;padding:16px;font-size:1.05rem;font-weight:700;color:#fff;cursor:pointer;margin-top:14px;font-family:inherit;background:linear-gradient(90deg,var(--ac1),var(--ac2));box-shadow:0 14px 34px -14px #7c4dff}
.btn.g{background:rgba(255,255,255,.08);border:1px solid var(--bd);box-shadow:none}.btn.no{background:rgba(255,90,106,.14);border:1px solid rgba(255,90,106,.5);color:#ff9aa5;box-shadow:none}
.ok-box{background:rgba(53,208,127,.1);border:1px solid rgba(53,208,127,.45);border-radius:16px;padding:12px 14px;margin:12px 0;color:#9af0c4}
.err-box{background:rgba(255,90,106,.1);border:1px solid rgba(255,90,106,.45);border-radius:16px;padding:12px 14px;margin:12px 0;color:#ffb0b8}
.warn{color:#ffd28a}
.bar{height:12px;border-radius:10px;background:rgba(255,255,255,.09);overflow:hidden;margin:10px 0 6px}.bar i{display:block;height:100%;border-radius:10px;background:linear-gradient(90deg,#8b5cf6,#38d4f0)}
.bar.low i{background:linear-gradient(90deg,#ff9d3d,#ff5a6a)}
.big{font-size:1.5rem;font-weight:800}.big small{font-size:.9rem;font-weight:500;color:var(--mut)}
.camp{padding:14px 0;border-top:1px solid rgba(255,255,255,.07)}.camp:first-of-type{border-top:0}
.camp .t{display:flex;align-items:center;justify-content:space-between;gap:8px}.camp .t b{font-size:1rem}
.tl{display:flex;align-items:center;margin:14px 6px 4px}
.tl .s{display:flex;flex-direction:column;align-items:center;gap:6px;font-size:.74rem;color:var(--mut);width:64px;flex:none}
.tl .dot{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:2px solid rgba(154,160,200,.4);color:#fff}
.tl .dot .ic{width:16px;height:16px}
.tl .ln{flex:1;height:2px;background:rgba(154,160,200,.3)}
.tl .done .dot{background:var(--ok);border-color:var(--ok)}.tl .now .dot{border-color:var(--wt);background:rgba(255,176,46,.18);box-shadow:0 0 14px rgba(255,176,46,.5)}.tl .bad .dot{background:var(--bad);border-color:var(--bad)}
.tl .ln.done{background:var(--ok)}
.why{color:#ff9aa5;font-size:.85rem;margin-top:8px;display:flex;gap:6px;align-items:flex-start}
dl.kv{margin:0;display:grid;grid-template-columns:auto 1fr;gap:8px 14px;font-size:.92rem}dl.kv dt{color:var(--mut)}dl.kv dd{margin:0;text-align:end}
details.dz{margin-top:14px;border:1px dashed rgba(255,90,106,.45);border-radius:16px;padding:10px 14px}details.dz summary{cursor:pointer;color:#ff9aa5;font-weight:700}
.empty{text-align:center;color:var(--mut);padding:34px 8px}
.agc{display:block;background:var(--card);border:1px solid var(--bd);border-radius:22px;padding:14px;margin:12px 0}.agc .h{display:flex;align-items:center;justify-content:space-between;gap:10px}.agc .h b{font-size:1.1rem}.agc .amt{font-size:1.5rem;font-weight:800;color:#58d3ee}.agc .sub{color:var(--mut);font-size:.82rem}.agc .ac{display:flex;justify-content:space-between;gap:8px;padding:9px 0;border-top:1px solid rgba(255,255,255,.07);font-size:.9rem}.agc .ac span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis}.agc .ac b{white-space:nowrap}.grand{background:linear-gradient(135deg,rgba(108,76,246,.35),rgba(56,212,240,.18));border:1px solid rgba(170,140,255,.5);border-radius:24px;padding:18px;margin:14px 0;text-align:center}.grand .amt{font-size:2rem;font-weight:800}.hero{text-align:center;padding:60px 18px 20px}.hero .lg{width:74px;height:74px;border-radius:24px;margin:0 auto 14px;display:grid;place-items:center;background:linear-gradient(135deg,var(--ac1),var(--ac2));box-shadow:0 18px 40px -12px #8a5cff}
@media(max-width:380px){.tiles{gap:6px}.tile b{font-size:1.1rem}.row2{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""

_TABS = (("home", "/ag", "المعلنون", "users"), ("wallet", "/ag/agencies", "الوكالات", "spend"), ("add", "/ag/add", "إضافة", "plus"), ("me", "/ag/me", "حسابي", "user"))


def shell(title, body, tab="", name="", sub="", back="", badge=""):
    """وثيقة HTML كاملة: ترويسة (اسم الوكيل) + محتوى + شريط تنقّل سفلي. tab: home|add|me أو '' بدون شريط (دخول/خطأ)."""
    hd = ("<header class=\"top\"><div><h1>%s %s%s</h1>%s</div>%s</header>"
          % (ic("badge", 22) if name else "", esc(name or title), ("<span class=\"pt\">%s</span>" % esc(badge)) if badge else "", ("<div class=\"sub\">%s</div>" % esc(sub)) if sub else "",
             ("<a href=\"%s\" aria-label=\"رجوع\" style=\"color:#b8a4ff\">%s</a>" % (esc(back), ic("back", 24))) if back else
             ("<a href=\"/ag/contacts\" aria-label=\"جهات اتصال المعلنين\" style=\"color:#b8a4ff\">%s</a>" % ic("menu", 26)) if tab in ("home", "wallet", "me") else ""))
    nav = ""
    if tab:
        items = []
        for k, href, lab, icn in _TABS:
            if k == "add": items.append("<a class=\"mid%s\" href=\"%s\"><span class=\"pl\">%s</span>%s</a>" % (" on" if tab == k else "", href, ic(icn, 26), esc(lab)))
            else: items.append("<a class=\"%s\" href=\"%s\">%s%s</a>" % ("on" if tab == k else "", href, ic(icn, 22), esc(lab)))
        nav = "<nav class=\"nav\">%s</nav>" % "".join(items)
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">"
            "<meta name=\"theme-color\" content=\"#090920\"><meta name=\"robots\" content=\"noindex,nofollow\"><title>%s</title><style>%s</style></head><body>%s<main class=\"wrap\">%s</main>%s</body></html>"
            % (esc(title), CSS, hd if tab or back or name else "", body, nav))


def note(kind, text):
    return "<div class=\"%s\">%s</div>" % ("err-box" if kind == "e" else "ok-box", esc(text)) if text else ""


def hero(title, text, extra=""):
    return "<div class=\"hero\"><div class=\"lg\">%s</div><h1 style=\"margin:0 0 8px\">%s</h1><p class=\"m\">%s</p>%s</div>" % (ic("badge", 38), esc(title), esc(text), extra)
