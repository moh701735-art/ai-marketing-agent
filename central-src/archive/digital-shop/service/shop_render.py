# -*- coding: utf-8 -*-
"""عرض صفحة «المحل الرقمي» العامة (/m/<slug>) والمعاينة لصاحب المحل. HTML يُولَّد بالخادم، كل نص متغيّر escape، بدون سكربتات (تبويبات العروض/المنيو CSS فقط).
مصدر واحد للعامة والمعاينة: «اللي تشوفه بالمعاينة = اللي يشوفه الزبون»."""
import re

from .lp_render import E, money

COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")
TYPE_AR = {"restaurant": "مطعم", "cafe": "كوفي", "shop": "محل", "fashion": "ملابس وفساتين", "other": "نشاط تجاري"}
HOUR_TXT = lambda h: ("%d %s" % ((h % 12) or 12, "ص" if h < 12 else "م"))


def _shade(hexc, k):
    """يغمّق اللون بنسبة k (0..1)."""
    c = hexc if COLOR_RE.fullmatch(hexc or "") else "#3b2417"
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * (1 - k)), int(g * (1 - k)), int(b * (1 - k)))


def is_open(open_h, close_h, hour):
    """مفتوح الآن؟ None لو الدوام غير محدد."""
    if open_h is None or close_h is None or hour is None: return None
    if open_h == close_h: return True            # 24 ساعة
    return open_h <= hour < close_h if open_h < close_h else (hour >= open_h or hour < close_h)


def active_offers(offers, today=None):
    """العروض الفعّالة اليوم (active + ضمن التاريخين). today نص YYYY-MM-DD أو None (بدون فلترة بالتاريخ: العامة تفلتر بالقاعدة)."""
    out = []
    for o in offers or []:
        if o.get("active") is False: continue
        if today:
            if o.get("starts_on") and str(o["starts_on"]) > str(today): continue
            if o.get("ends_on") and str(o["ends_on"]) < str(today): continue
        out.append(o)
    return out


def offer_status(o, today):
    """نص حالة العرض لصاحب المحل: (نص، صنف) كلاس: ok/wait/no."""
    if o.get("active") is False: return "موقوف", "no"
    if o.get("starts_on") and str(o["starts_on"]) > str(today): return "يبدأ %s" % o["starts_on"], "wait"
    if o.get("ends_on") and str(o["ends_on"]) < str(today): return "منتهي", "no"
    return "شغّال", "ok"


def render_shop(shop, img_base, preview=False, banner="", host="", today=None, prod_base=None):
    c = shop.get("color") if COLOR_RE.fullmatch(shop.get("color") or "") else "#3b2417"
    dark = _shade(c, 0.45); v = shop.get("v", 0); name = E(shop.get("name", ""))
    sections = shop.get("sections") or []; items = shop.get("items") or []
    offers = active_offers(shop.get("offers"), today)
    op = is_open(shop.get("open_h"), shop.get("close_h"), shop.get("hour"))
    img = lambda ref: "%s%s?v=%s" % (E(img_base), E(ref), v)
    logo = ('<img class="lg" src="%s" alt="">' % img("logo")) if shop.get("logo") else '<div class="lg ini">%s</div>' % E((shop.get("name") or "؟")[:1])
    meta = " · ".join(x for x in (TYPE_AR.get(shop.get("biz_type"), ""), shop.get("city") or "") if x)
    hours = ("%s – %s" % (HOUR_TXT(shop["open_h"]), HOUR_TXT(shop["close_h"]))) if shop.get("open_h") is not None and shop.get("close_h") is not None and shop["open_h"] != shop["close_h"] else ("مفتوح 24 ساعة" if op else "")
    pill = ('<span class="pl %s">%s</span>' % ("ok" if op else "no", "مفتوح الآن" if op else "مغلق الآن")) if op is not None else ""
    wa = ('<a class="wa" href="https://wa.me/964%s" rel="noopener">واتساب</a><a class="tl" href="tel:%s">اتصال</a>' % (E(shop["phone"][1:]), E(shop["phone"]))) if re.fullmatch(r"07[3-9][0-9]{8}", shop.get("phone") or "") else ""
    # العروض
    ocards = []
    for o in offers:
        pr = ""
        if o.get("price"):
            pr = '<div class="pr">%s' % money(o["price"])
            if o.get("old_price"): pr += ' <s>%s</s> <b class="off">-%d%%</b>' % (money(o["old_price"]), round((o["old_price"] - o["price"]) * 100 / o["old_price"]))
            pr += "</div>"
        until = ('<div class="un">حتى %s</div>' % E(o["ends_on"])) if o.get("ends_on") else ""
        ocards.append('<div class="cd"><b>%s</b>%s%s%s</div>' % (E(o.get("title", "")), ('<div class="dt">%s</div>' % E(o["detail"])) if o.get("detail") else "", pr, until))
    offers_html = "".join(ocards) or ('<p class="em">ما في عروض حالياً. شوف المنتجات 👇</p>' if shop.get("orders_on") else '<p class="em">ما في عروض حالياً. شوف المنيو 👇</p>')
    # المنيو
    groups, seen = [], set()
    for s in sections:
        its = [i for i in items if i.get("section_id") == s.get("section_id")]
        if its: groups.append((s.get("name", ""), its)); seen.update(i["item_id"] for i in its)
    rest = [i for i in items if i["item_id"] not in seen]
    if rest: groups.append(("أخرى" if groups else "", rest))
    chips = "".join('<a class="ch" href="#s%d">%s</a>' % (n, E(g[0])) for n, g in enumerate(groups) if g[0]) if len([g for g in groups if g[0]]) > 1 else ""
    menu = []; store_on = bool(shop.get("orders_on")) and bool(prod_base)
    for n, (gname, its) in enumerate(groups):
        cells = []
        for i in its:
            ph = ('<img src="%s" alt="%s" loading="lazy">' % (img(i["item_id"]), E(i.get("name", "")))) if i.get("img") else '<div class="ph">%s</div>' % E((i.get("name") or "؟")[:1])
            pr = money(i["price"])
            if i.get("old_price") and i["old_price"] > i["price"]: pr += '<br><s>%s</s> <b class="off">-%d%%</b>' % (money(i["old_price"]), round((i["old_price"] - i["price"]) * 100 / i["old_price"]))
            body = '%s<div class="in"><b>%s</b>%s<div class="pr">%s</div>%s%s</div>' % (ph, E(i.get("name", "")), ('<div class="dt">%s</div>' % E(i["descr"])) if i.get("descr") else "", pr,
                    '<div class="nv">غير متوفر حالياً</div>' if not i.get("available", True) else "", '<div class="by">اطلب الآن ←</div>' if store_on and i.get("available", True) else "")
            cls = "it" + ("" if i.get("available", True) else " na")
            cells.append(('<a class="%s lk" href="%s%s">%s</a>' % (cls, E(prod_base), E(i["item_id"]), body)) if store_on else '<div class="%s">%s</div>' % (cls, body))
        menu.append('<h3 id="s%d">%s</h3><div class="gr">%s</div>' % (n, E(gname), "".join(cells)) if gname else '<div class="gr">%s</div>' % "".join(cells))
    menu_html = "".join(menu) or ('<p class="em">المنتجات قيد الإضافة.</p>' if store_on else '<p class="em">المنيو قيد الإعداد.</p>')
    title = "%s%s" % (name, (" · " + E(meta)) if meta else "")
    ogimg = ('<meta property="og:image" content="https://%s%s">' % (E(host), img("logo").replace("&amp;", "&"))) if host and shop.get("logo") and not preview else ""
    css = ("*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;background:#faf7f2;color:#22170f;line-height:1.65}"
           ".w{max-width:560px;margin:0 auto;padding-bottom:36px}.cv{background:linear-gradient(135deg,%(c)s,%(d)s);color:#fff;padding:26px 16px 18px;text-align:center}"
           ".lg{width:76px;height:76px;border-radius:20px;object-fit:cover;border:3px solid #ffffffcc;background:#fff;display:block;margin:0 auto 8px}.ini{display:grid;place-items:center;font-size:2rem;font-weight:800;color:%(c)s}"
           "h1{margin:.1em 0;font-size:1.55rem}.mt{opacity:.9;font-size:.92rem}.hr{opacity:.85;font-size:.85rem;margin-top:4px}"
           ".pl{display:inline-block;border-radius:99px;padding:1px 12px;font-size:.8rem;font-weight:700;margin-top:6px}.pl.ok{background:#d1fae5;color:#065f46}.pl.no{background:#fee2e2;color:#991b1b}"
           ".ac{display:flex;gap:8px;justify-content:center;margin-top:12px}.ac a{background:#ffffff26;color:#fff;border:1px solid #ffffff66;border-radius:12px;padding:8px 18px;text-decoration:none;font-weight:700;font-size:.9rem}"
           ".tb{display:flex;gap:8px;padding:12px 16px 0;position:sticky;top:0;background:#faf7f2;z-index:2}.tb label{flex:1;text-align:center;padding:10px;border-radius:12px;border:1px solid #e5dccd;font-weight:700;cursor:pointer;background:#fff}"
           "#t1,#t2{position:absolute;opacity:0;pointer-events:none}#t1:checked~.tb label[for=t1],#t2:checked~.tb label[for=t2]{background:%(c)s;color:#fff;border-color:%(c)s}"
           "#t1:focus-visible~.tb label[for=t1],#t2:focus-visible~.tb label[for=t2]{outline:2px solid %(c)s;outline-offset:2px}"
           ".pn{display:none;padding:14px 16px}#t1:checked~#p1,#t2:checked~#p2{display:block}"
           ".cd{background:#fff;border:1px solid #eadfcf;border-radius:14px;padding:14px;margin-bottom:10px}.dt{color:#6b5d50;font-size:.9rem}.pr{font-weight:800;color:%(c)s;margin-top:4px}"
           ".pr s{color:#8a7d70;font-weight:400;font-size:.85rem}.off{background:%(c)s;color:#fff;border-radius:6px;padding:0 7px;font-size:.78rem}.un{color:#8a7d70;font-size:.8rem;margin-top:2px}"
           "h3{margin:18px 0 8px;font-size:1.05rem}.gr{display:grid;grid-template-columns:1fr 1fr;gap:10px}.it{background:#fff;border:1px solid #eadfcf;border-radius:14px;overflow:hidden}"
           ".it img,.ph{width:100%%;height:104px;object-fit:cover;display:block}.ph{display:grid;place-items:center;background:#efe5d5;color:%(c)s;font-size:1.8rem;font-weight:800}"
           ".in{padding:8px 10px}.na{opacity:.55}.nv{color:#991b1b;font-size:.78rem}.ch{display:inline-block;border:1px solid #e5dccd;border-radius:99px;padding:3px 12px;margin:0 0 6px 6px;text-decoration:none;color:inherit;font-size:.88rem;background:#fff}"
           ".em{color:#8a7d70;text-align:center;padding:20px 0}.lk{display:block;color:inherit;text-decoration:none}.by{color:%(c)s;font-weight:700;font-size:.82rem;margin-top:4px}.ft{text-align:center;color:#8a7d70;font-size:.8rem;padding:18px 16px 0}.ft a{color:inherit}"
           ".bn{background:#fde68a;color:#111;padding:8px;text-align:center;font-size:.9rem}") % {"c": c, "d": dark}
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            '<title>%(title)s</title><meta property="og:title" content="%(title)s"><meta property="og:description" content="%(desc)s">%(og)s<meta name="theme-color" content="%(c)s"><style>%(css)s</style></head><body>'
            '%(banner)s<div class="w"><div class="cv">%(logo)s<h1>%(name)s</h1><div class="mt">%(meta)s%(tag)s</div>%(pill)s<div class="hr">%(hours)s</div><div class="ac">%(wa)s</div></div>'
            '<input type="radio" name="t" id="t1" checked><input type="radio" name="t" id="t2"><div class="tb"><label for="t1">العروض%(oc)s</label><label for="t2">%(mlabel)s</label></div>'
            '<div class="pn" id="p1">%(offers)s</div><div class="pn" id="p2">%(chips)s%(menu)s</div>'
            '<div class="ft">%(foot)s · <a href="/">اصنع صفحة لمحلك</a></div></div></body></html>') % {
        "title": title, "desc": E(shop.get("tagline") or ("منيو وعروض %s" % (shop.get("name") or ""))), "og": ogimg, "c": c, "css": css, "banner": ('<div class="bn">%s</div>' % banner) if banner else "",
        "logo": logo, "name": name, "meta": E(meta), "tag": (" · " + E(shop["tagline"])) if shop.get("tagline") else "", "pill": pill, "hours": E(hours), "wa": wa,
        "mlabel": "المنتجات" if store_on or shop.get("biz_type") == "fashion" else "المنيو", "foot": "متجر رقمي" if store_on else "منيو رقمي", "oc": (" (%d)" % len(offers)) if offers else "", "offers": offers_html, "chips": ('<p>%s</p>' % chips) if chips else "", "menu": menu_html}


def not_found_page():
    from .lp_render import simple_page
    return simple_page("الصفحة غير متاحة", "الرابط غير صحيح أو المحل غير متاح حالياً.")
