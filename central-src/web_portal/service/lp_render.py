# -*- coding: utf-8 -*-
"""عرض صفحة الهبوط (HTML يُولَّد بالخادم، كل نص متغيّر escape). مصدر واحد تستعمله البوابة (معاينة صاحب الصفحة/الأدمن) والخدمة العامة (pages_relay)
حتى «اللي تشوفه بالمعاينة = اللي ينعرض للزبون». بدون أي اعتماد خارجي."""
import html

SRC_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "ttclid", "fbclid", "ScCid")
THEMES = {1: ("#ffffff", "#1a1a1a", "#e11d48", "#f8fafc", "#64748b"), 2: ("#0f172a", "#f1f5f9", "#22c55e", "#1e293b", "#94a3b8"), 3: ("#fffbeb", "#292524", "#ea580c", "#ffffff", "#78716c")}

E = lambda v: html.escape(str(v), quote=True)
def money(n): return "{:,}".format(int(n)) + " د.ع"


def render_page(slug, page, params=None, ref="", host="", img_base=None, action=None, banner=""):
    c, params = page["content"], params or {}
    bg, fg, ac, card, mu = THEMES.get(c.get("tpl", 1), THEMES[1]); v = page.get("v", 0)
    base = img_base if img_base is not None else "/%s/img/" % slug
    imgs = "".join('<img src="%s%d?v=%s" alt="%s" loading="%s">' % (E(base), m["idx"], v, E(c["title"]), "eager" if m["idx"] == page["images"][0]["idx"] else "lazy") for m in page["images"])
    disc = ""
    if c.get("old_price"): disc = '<s class="old">%s</s> <b class="off">-%d%%</b>' % (money(c["old_price"]), round((c["old_price"] - c["price"]) * 100 / c["old_price"]))
    bullets = "".join("<li>%s</li>" % E(b) for b in c["bullets"])
    govs = "".join('<option value="%s">%s</option>' % (E(g), E(g)) for g in c["govs"])
    hidden = "".join('<input type="hidden" name="%s" value="%s">' % (k, E(params[k][:120])) for k in SRC_KEYS if params.get(k)) + ('<input type="hidden" name="ref" value="%s">' % E(ref[:120]) if ref else "")
    wa = ('<a class="wa" href="https://wa.me/964%s">واتساب المتجر</a>' % c["phone"][1:]) if c.get("phone") else ""
    dist = '<label>القضاء / المنطقة<input name="district" maxlength="80" autocomplete="off"></label>' if c.get("ask_district") else ""
    notes = '<label>ملاحظات<textarea name="notes" maxlength="300" rows="2"></textarea></label>' if c.get("ask_notes") else ""
    ogimg = ('<meta property="og:image" content="https://%s/%s/img/%d?v=%s">' % (E(host), E(slug), page["images"][0]["idx"], v)) if host else ""
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            '<title>%(title)s</title><meta property="og:title" content="%(title)s"><meta property="og:description" content="%(descm)s">%(ogimg)s'
            '<style>*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:%(bg)s;color:%(fg)s;line-height:1.7}'
            '.w{max-width:560px;margin:0 auto;padding:0 0 40px}.top{padding:14px 16px;font-weight:700;text-align:center;border-bottom:1px solid %(mu)s33}'
            '.g{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:0;background:%(card)s}.g img{flex:0 0 100%%;width:100%%;max-height:420px;object-fit:cover;scroll-snap-align:center}'
            '.b{padding:16px}h1{font-size:1.4rem;margin:.2em 0}.p{font-size:1.5rem;font-weight:800;color:%(ac)s}.old{color:%(mu)s;font-size:1rem;font-weight:400}.off{background:%(ac)s;color:#fff;border-radius:6px;padding:1px 8px;font-size:.85rem}'
            'ul{padding-inline-start:20px}.d{color:%(mu)s}.f{margin:18px 16px;background:%(card)s;border:1px solid %(mu)s33;border-radius:14px;padding:16px}'
            'label{display:block;margin:10px 0 4px;font-size:.92rem}input,select,textarea{width:100%%;padding:12px;border-radius:10px;border:1px solid %(mu)s66;font:inherit;background:%(bg)s;color:%(fg)s}'
            'button{width:100%%;margin-top:16px;padding:14px;border:0;border-radius:12px;background:%(ac)s;color:#fff;font:inherit;font-weight:800;font-size:1.1rem;cursor:pointer}'
            '.hp{position:absolute;opacity:0;width:0;height:0;padding:0;border:0;pointer-events:none}.fo{text-align:center;color:%(mu)s;font-size:.85rem;padding:0 16px}.wa{display:inline-block;margin:8px 0;color:%(ac)s}.cod{font-size:.9rem;color:%(mu)s;margin-top:8px}</style></head><body><div class="w">'
            '%(banner)s<div class="top">%(biz)s</div><div class="g">%(imgs)s</div><div class="b"><h1>%(title)s</h1><div class="p">%(price)s %(disc)s</div>'
            '%(bul)s<p>%(desc)s</p><p class="d">%(delivery)s</p></div>'
            '<form class="f" method="post" action="%(action)s" id="order"><b>%(cta)s</b>%(hidden)s<input class="hp" name="website" tabindex="-1" autocomplete="off">'
            '<label>الاسم الكامل<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label>'
            '<label>رقم الهاتف<input name="phone" required type="tel" inputmode="numeric" pattern="[0-9٠-٩]{10,11}" placeholder="07XXXXXXXXX" dir="ltr" autocomplete="tel"></label>'
            '<label>المحافظة<select name="gov" required>%(govs)s</select></label>%(dist)s%(notes)s'
            '<label>الكمية<select name="qty"><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>'
            '<button type="submit">%(cta)s</button><div class="cod">الدفع عند الاستلام</div></form>'
            '<div class="fo">%(biz)s %(wa)s<br>بياناتك تُستخدم لتوصيل الطلب فقط · <a href="/privacy" style="color:inherit">الخصوصية</a></div></div></body></html>') % {
        "title": E(c["title"]), "descm": E(c["desc"][:150]), "ogimg": ogimg, "bg": bg, "fg": fg, "ac": ac, "card": card, "mu": mu, "biz": E(c["business"]), "imgs": imgs,
        "price": money(c["price"]), "disc": disc, "bul": ("<ul>%s</ul>" % bullets) if bullets else "", "desc": E(c["desc"]).replace("\n", "<br>"), "delivery": E(c["delivery"]),
        "action": E(action if action is not None else "/%s/order" % slug), "cta": E(c["cta"]), "hidden": hidden, "govs": govs, "dist": dist, "notes": notes, "wa": wa, "banner": banner}


def simple_page(title, msg, status_style=""):
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>%s</title>'
            '<style>body{font-family:system-ui,Tahoma,sans-serif;background:#f8fafc;color:#1a1a1a;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0;padding:16px}'
            '.c{max-width:460px;background:#fff;border-radius:16px;padding:28px;box-shadow:0 4px 20px #0001;text-align:center;line-height:1.8}</style></head><body><div class="c"><h2>%s</h2><p>%s</p></div></body></html>') % (E(title), E(title), msg)


