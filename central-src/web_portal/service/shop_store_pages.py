# -*- coding: utf-8 -*-
"""صفحة المنتج + نموذج الشراء + صفحة الشكر لمحلات «المتجر» (v75). HTML بالخادم، كل نص متغيّر escape، بدون سكربتات (المعرض CSS scroll-snap، الراديو CSS).
الدفع عند الاستلام، منتج واحد بكل طلب. «اللي تشوفه بالمعاينة = اللي يشوفه الزبون» (action="#" بالمعاينة)."""
import re

from .lp_render import E, money, SRC_KEYS
from .shop_render import COLOR_RE, _shade

QTY_MAX = 10


def _css(c, d):
    return ("*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;background:#faf7f2;color:#22170f;line-height:1.65}"
            ".w{max-width:560px;margin:0 auto;padding-bottom:36px}.top{display:flex;align-items:center;gap:10px;padding:12px 16px;background:linear-gradient(135deg,%(c)s,%(d)s);color:#fff}"
            ".top a{color:#fff;text-decoration:none;font-weight:700}.top .sn{opacity:.9;font-size:.9rem}"
            ".g{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;background:#efe5d5}.g img,.g .ph{flex:0 0 100%%;width:100%%;height:420px;object-fit:cover;scroll-snap-align:center}"
            ".ph{display:grid;place-items:center;font-size:4rem;font-weight:800;color:%(c)s}.dots{text-align:center;color:#8a7d70;font-size:.8rem;margin-top:4px}"
            ".b{padding:14px 16px 4px}h1{font-size:1.4rem;margin:.1em 0}.p{font-size:1.5rem;font-weight:800;color:%(c)s}.p s{color:#8a7d70;font-size:1rem;font-weight:400}"
            ".off{background:%(c)s;color:#fff;border-radius:6px;padding:1px 8px;font-size:.85rem}.dt{color:#4a3d31;white-space:pre-line;margin-top:8px}.sub{color:#6b5d50;font-size:.92rem}"
            ".f{margin:14px 16px;background:#fff;border:1px solid #eadfcf;border-radius:14px;padding:16px}.f b.h{display:block;font-size:1.05rem;margin-bottom:4px}"
            "label{display:block;margin:12px 0 4px;font-size:.92rem}input:not([type=radio]),select,textarea{width:100%%;padding:12px;border-radius:10px;border:1px solid #d9ccb8;font:inherit;background:#fff;color:inherit}"
            ".ch{display:flex;flex-wrap:wrap;gap:8px}.ch label{margin:0;position:relative}.ch input{position:absolute;opacity:0;pointer-events:none}"
            ".ch span{display:inline-block;min-width:46px;text-align:center;padding:8px 14px;border:1px solid #d9ccb8;border-radius:99px;background:#fff;cursor:pointer;font-weight:700}"
            ".ch input:checked+span{background:%(c)s;color:#fff;border-color:%(c)s}.ch input:focus-visible+span{outline:2px solid %(c)s;outline-offset:2px}"
            "button{width:100%%;margin-top:16px;padding:14px;border:0;border-radius:12px;background:%(c)s;color:#fff;font:inherit;font-weight:800;font-size:1.1rem;cursor:pointer}"
            ".f .hp{position:absolute;opacity:0;width:0!important;height:0!important;padding:0!important;border:0!important;pointer-events:none;left:-9999px}.cod{font-size:.9rem;color:#6b5d50;text-align:center;margin-top:8px}"
            ".er{background:#fee2e2;color:#991b1b;border-radius:10px;padding:10px 12px;margin:12px 16px 0;font-weight:700}.na{background:#f3ede3;border-radius:14px;margin:14px 16px;padding:16px;text-align:center;color:#6b5d50}"
            ".bn{background:#fde68a;color:#111;padding:8px;text-align:center;font-size:.9rem}.ft{text-align:center;color:#8a7d70;font-size:.8rem;padding:6px 16px 0}.ft a{color:inherit}"
            ".ok{margin:30px 16px;background:#fff;border:1px solid #eadfcf;border-radius:16px;padding:26px 18px;text-align:center}.ok .ck{font-size:3rem}.ok .rf{display:inline-block;margin:8px 0;padding:4px 16px;border-radius:99px;background:#f3ede3;font-weight:800;letter-spacing:1px;direction:ltr}"
            ".ok a.bt{display:inline-block;margin:6px 4px;padding:11px 20px;border-radius:12px;background:%(c)s;color:#fff;text-decoration:none;font-weight:700}.ok a.bt.o{background:#fff;color:%(c)s;border:1px solid %(c)s}") % {"c": c, "d": d}


def _head(title, c, css, extra=""):
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            '<title>%s</title>%s<meta name="theme-color" content="%s"><style>%s</style></head><body>' % (E(title), extra, c, css))


def _colors(shop):
    c = shop.get("color") if COLOR_RE.fullmatch(shop.get("color") or "") else "#3b2417"
    return c, _shade(c, 0.45)


def product_page(shop, item, img_base, shop_url, action, govs, ref, params=None, values=None, error="", preview=False, banner="", host=""):
    """صفحة منتج واحد. values = قيم النموذج المعاد ملؤها عند الخطأ. params = UTM/معرّفات إعلان من رابط الزائر (تنزل بحقول مخفية)."""
    c, d = _colors(shop); params = params or {}; values = values or {}; v = shop.get("v", 0)
    refs = [r for r in (item.get("imgs") or []) if re.fullmatch(r"[0-9a-f-]{36}(:[2-4])?", str(r))][:4]
    gal = "".join('<img src="%s%s?v=%s" alt="%s" loading="%s">' % (E(img_base), E(r), v, E(item.get("name", "")), "eager" if n == 0 else "lazy") for n, r in enumerate(refs)) or '<div class="ph">%s</div>' % E((item.get("name") or "؟")[:1])
    dots = ('<div class="dots">%s</div>' % ("● " * len(refs)).strip()) if len(refs) > 1 else ""
    price = money(item["price"]); sub = ""
    if item.get("old_price") and item["old_price"] > item["price"]: price += ' <s>%s</s> <b class="off">-%d%%</b>' % (money(item["old_price"]), round((item["old_price"] - item["price"]) * 100 / item["old_price"]))
    det = ('<div class="dt">%s</div>' % E(item["details"])) if item.get("details") else ""
    if item.get("descr"): sub = '<div class="sub">%s</div>' % E(item["descr"])
    chips = lambda nm, lst, cur: '<div class="ch">%s</div>' % "".join('<label><input type="radio" name="%s" value="%s" required%s><span>%s</span></label>' % (nm, E(x), " checked" if x == cur else "", E(x)) for x in lst)
    opts = ""
    if item.get("sizes"): opts += '<label>القياس</label>' + chips("size", item["sizes"], values.get("size"))
    if item.get("colors"): opts += '<label>اللون</label>' + chips("color", item["colors"], values.get("color"))
    qsel = "".join('<option%s>%d</option>' % (" selected" if str(values.get("qty") or "1") == str(n) else "", n) for n in range(1, QTY_MAX + 1))
    gsel = '<option value="">اختار المحافظة</option>' + "".join('<option%s>%s</option>' % (" selected" if values.get("gov") == g else "", E(g)) for g in govs)
    hidden = "".join('<input type="hidden" name="%s" value="%s">' % (k, E(str(params[k])[:120])) for k in SRC_KEYS if params.get(k))
    val = lambda k: E(values.get(k, ""))
    if item.get("available", True):
        form = ('<form class="f" method="post" action="%(a)s" id="order"><b class="h">اطلب هذا المنتج</b>%(opts)s<input type="hidden" name="item" value="%(it)s"><input type="hidden" name="ref" value="%(ref)s">%(hid)s'
                '<input class="hp" name="website" tabindex="-1" autocomplete="off">'
                '<label>الاسم الكامل<input name="name" required minlength="2" maxlength="80" autocomplete="name" value="%(n)s"></label>'
                '<label>رقم الهاتف<input name="phone" required type="tel" inputmode="numeric" pattern="[0-9٠-٩]{10,11}" placeholder="07XXXXXXXXX" dir="ltr" autocomplete="tel" value="%(p)s"></label>'
                '<label>المحافظة<select name="gov" required>%(g)s</select></label>'
                '<label>المنطقة / العنوان<input name="district" required maxlength="80" autocomplete="off" placeholder="الحي، أقرب نقطة دالة" value="%(di)s"></label>'
                '<label>ملاحظات (اختياري)<textarea name="notes" maxlength="300" rows="2">%(no)s</textarea></label>'
                '<label>الكمية<select name="qty">%(q)s</select></label>'
                '<button type="submit"%(dis)s>اطلب الآن — الدفع عند الاستلام</button><div class="cod">الدفع عند الاستلام · بياناتك تُستخدم لتوصيل الطلب فقط</div></form>') % {
            "a": E(action), "opts": opts, "it": E(item["item_id"]), "ref": E(ref), "hid": hidden, "n": val("name"), "p": val("phone"), "g": gsel, "di": val("district"), "no": val("notes"), "q": qsel,
            "dis": " disabled" if preview else ""}
    else:
        form = '<div class="na">هذا المنتج غير متوفر حالياً. شوف باقي المنتجات من الصفحة الرئيسية.</div>'
    wa = ('<a href="https://wa.me/964%s" rel="noopener" style="color:inherit">واتساب المحل</a>' % E(shop["phone"][1:])) if re.fullmatch(r"07[3-9][0-9]{8}", shop.get("phone") or "") else ""
    ogimg = ('<meta property="og:image" content="https://%s%s%s?v=%s">' % (E(host), E(img_base), E(refs[0]), v)) if host and refs and not preview else ""
    title = "%s · %s" % (item.get("name", ""), shop.get("name", ""))
    extra = '<meta property="og:title" content="%s"><meta property="og:description" content="%s">%s' % (E(title), E(item.get("descr") or item.get("details") or "اطلب الآن، الدفع عند الاستلام")[:150], ogimg)
    return _head(title, c, _css(c, d), extra) + ('%s<div class="w"><div class="top"><a href="%s">→ %s</a></div><div class="g">%s</div>%s<div class="b"><h1>%s</h1><div class="p">%s</div>%s%s</div>%s%s'
            '<div class="ft">%s · <a href="/">اصنع صفحة لمحلك</a></div></div></body></html>') % (
        ('<div class="bn">%s</div>' % banner) if banner else "", E(shop_url), E(shop.get("name", "")), gal, dots, E(item.get("name", "")), price, sub, det,
        ('<div class="er">%s</div>' % E(error)) if error else "", form, wa)


def thanks_page(shop, shop_url, ref_short, item_name="", variant="", qty=1):
    c, d = _colors(shop)
    wa = ('<a class="bt" href="https://wa.me/964%s" rel="noopener">راسل المحل واتساب</a>' % E(shop["phone"][1:])) if re.fullmatch(r"07[3-9][0-9]{8}", shop.get("phone") or "") else ""
    what = ""
    if item_name: what = '<p>%s%s%s</p>' % (E(item_name), (" — " + E(variant)) if variant else "", (" × %d" % qty) if qty and qty > 1 else "")
    return _head("تم استلام طلبك", c, _css(c, d)) + ('<div class="w"><div class="top"><a href="%s">→ %s</a></div><div class="ok"><div class="ck">✅</div><h2>تم استلام طلبك</h2>%s'
            '<div>رقم الطلب</div><div class="rf">%s</div><p>راح يتواصل وياك %s قريباً لتأكيد الطلب والتوصيل. الدفع عند الاستلام.</p>%s<a class="bt o" href="%s">رجوع للمحل</a></div></div></body></html>') % (
        E(shop_url), E(shop.get("name", "")), what, E(ref_short), E(shop.get("name", "المحل")), wa, E(shop_url))


def error_page(msg):
    from .lp_render import simple_page
    return simple_page("ما تم الطلب", E(msg))
