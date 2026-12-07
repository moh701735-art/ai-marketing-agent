# -*- coding: utf-8 -*-
"""عرض صفحة الهبوط (HTML يُولَّد بالخادم، كل نص متغيّر escape). مصدر واحد تستعمله البوابة (معاينة صاحب الصفحة/الأدمن) والخدمة العامة (pages_relay)
حتى «اللي تشوفه بالمعاينة = اللي ينعرض للزبون». بدون أي اعتماد خارجي."""
import html

SRC_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "ttclid", "fbclid", "ScCid")
THEMES = {1: ("#ffffff", "#1a1a1a", "#e11d48", "#f8fafc", "#64748b"), 2: ("#0f172a", "#f1f5f9", "#22c55e", "#1e293b", "#94a3b8"), 3: ("#fffbeb", "#292524", "#ea580c", "#ffffff", "#78716c")}

E = lambda v: html.escape(str(v), quote=True)
def money(n): return "{:,}".format(int(n)) + " د.ع"


# ---- بكسل تيك توك (v79c): يُحقن فقط بالصفحة العامة (relay) للصفحات اللي فيها tt_pixel؛ المعاينة بالبوابة ما تحقنه حتى ما تنرسل أحداث مزيفة.
PX_RE = __import__("re").compile(r"[A-Z0-9]{8,32}")
# سماح محدود لنطاقات تيك توك فقط للصفحات اللي فيها بكسل (النطاقات من توثيق تيك توك العام؛ غير مجرّبة حياً من هنا، تُعدَّل بعد أول تجربة بـTikTok Pixel Helper)
PX_CSP = ("default-src 'none'; img-src 'self' https://*.tiktok.com https://*.tiktokv.com https://*.tiktokw.com; script-src 'self' https://analytics.tiktok.com; "
          "connect-src https://analytics.tiktok.com https://*.tiktok.com https://*.tiktokv.com https://*.tiktokw.com; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
PX_JS = r"""(function () {
  var s = document.currentScript; if (!s) return;
  var code = s.getAttribute('data-code') || ''; if (!/^[A-Z0-9]{8,32}$/.test(code)) return;
  var evt = s.getAttribute('data-evt') || 'view', oid = (s.getAttribute('data-oid') || '').replace(/[^a-z0-9]/gi, '').slice(0, 40);
  var w = window, t = 'ttq', q = w[t] = w[t] || []; w.TiktokAnalyticsObject = t;
  var M = ['page', 'track', 'identify', 'instances', 'debug', 'on', 'off', 'once', 'ready', 'alias', 'group', 'enableCookie', 'disableCookie', 'holdConsent', 'revokeConsent', 'grantConsent'];
  q.methods = M;
  q.setAndDefer = function (o, m) { o[m] = function () { o.push([m].concat(Array.prototype.slice.call(arguments, 0))); }; };
  for (var i = 0; i < M.length; i++) q.setAndDefer(q, M[i]);
  q.instance = function (c) { var e = q._i[c] || []; for (var n = 0; n < M.length; n++) q.setAndDefer(e, M[n]); return e; };
  q.load = function (c, o) {
    var u = 'https://analytics.tiktok.com/i18n/pixel/events.js'; q._i = q._i || {}; q._i[c] = []; q._i[c]._u = u; q._t = q._t || {}; q._t[c] = +new Date; q._o = q._o || {}; q._o[c] = o || {};
    var n = document.createElement('script'); n.type = 'text/javascript'; n.async = true; n.src = u + '?sdkid=' + c + '&lib=' + t; var f = document.getElementsByTagName('script')[0]; f.parentNode.insertBefore(n, f);
  };
  q.load(code); q.page();
  var cid = (s.getAttribute('data-cid') || '').replace(/[^a-z0-9-]/gi, '').slice(0, 40), val = parseInt(s.getAttribute('data-val') || '0', 10) || 0, cur = (s.getAttribute('data-cur') || 'IQD').replace(/[^A-Z]/g, '').slice(0, 3) || 'IQD';
  var ev = { content_type: 'product' }; if (cid) { ev.content_id = cid; ev.contents = [{ content_id: cid, content_type: 'product' }]; } if (val > 0) { ev.value = val; ev.currency = cur; }
  if (evt === 'order') q.track('PlaceAnOrder', ev, oid ? { event_id: oid } : undefined); else q.track('ViewContent', ev);
})();
"""


def gallery_html(urls, alt=""):
    """معرض صور المنتج (v85) بدون سكربت: منصة تقلب الصور تلقائياً (الصورة كاملة contain) + شريط مصغّرات تبيّن كل الصور + ضغطة تفتح العارض بكامل الشاشة (CSS :target) بأسهم. صورة وحدة = بلا مصغّرات وبلا قلب."""
    urls = [str(u) for u in (urls or [])][:4]; n = len(urls); a = E(alt)
    if not n: return ""
    css = ("#gl{position:relative}#gl .gs{position:relative;width:100%;aspect-ratio:3/4;max-height:72vh;overflow:hidden;background:#00000012}"
           "#gl .gs a{position:absolute;inset:0;display:block;opacity:0;visibility:hidden}#gl .gs img{width:100%;height:100%;object-fit:contain;display:block}#gl .gs.one a{opacity:1;visibility:visible}"
           "#gl .gt{display:grid;gap:6px;padding:8px 12px 0;grid-template-columns:repeat(" + str(n) + ",1fr)}#gl .gt a{display:block;border-radius:8px;overflow:hidden;border:1px solid #00000022;background:#00000012}#gl .gt img{display:block;width:100%;aspect-ratio:3/4;object-fit:contain}"
           "#gl .lb{display:none;position:fixed;inset:0;z-index:99;background:#000000fa;align-items:center;justify-content:center}#gl .lb:target{display:flex}#gl .lb img{max-width:100vw;max-height:100vh;object-fit:contain;display:block}"
           "#gl .lb .x,#gl .lb .pv,#gl .lb .nx{position:absolute;color:#fff;text-decoration:none;font-size:2.4rem;line-height:1;padding:12px 16px;background:#00000066;border-radius:12px}"
           "#gl .lb .x{top:10px;right:10px}#gl .lb .pv{right:6px;top:50%;transform:translateY(-50%)}#gl .lb .nx{left:6px;top:50%;transform:translateY(-50%)}")
    if n > 1:
        p = 100.0 / n
        css += ("@keyframes glf{0%%{opacity:0;visibility:visible}3%%{opacity:1;visibility:visible}%.2f%%{opacity:1;visibility:visible}%.2f%%{opacity:0;visibility:hidden}100%%{opacity:0;visibility:hidden}}"
                "#gl .gs a{animation:glf %ds infinite}" % (p - 3, p, 3 * n)
                + "".join("#gl .gs a:nth-child(%d){animation-delay:%ds}" % (i + 1, 3 * i) for i in range(n))
                + "@media (prefers-reduced-motion:reduce){#gl .gs a{animation:none}#gl .gs a:first-child{opacity:1;visibility:visible}}")
    stage = "".join('<a href="#gz%d"><img src="%s" alt="%s" loading="%s"></a>' % (i + 1, E(u), a, "eager" if i == 0 else "lazy") for i, u in enumerate(urls))
    thumbs = ('<div class="gt">%s</div>' % "".join('<a href="#gz%d"><img src="%s" alt="%s" loading="lazy"></a>' % (i + 1, E(u), a) for i, u in enumerate(urls))) if n > 1 else ""
    boxes = "".join('<div class="lb" id="gz%d"><a class="x" href="#gl" aria-label="إغلاق">×</a>%s<img src="%s" alt="%s" loading="lazy">%s</div>' % (
        i + 1, ('<a class="pv" href="#gz%d" aria-label="السابقة">›</a>' % (n if i == 0 else i)) if n > 1 else "", E(u), a, ('<a class="nx" href="#gz%d" aria-label="التالية">‹</a>' % (1 if i == n - 1 else i + 2)) if n > 1 else "") for i, u in enumerate(urls))
    return '<style>%s</style><div id="gl"><div class="gs%s">%s</div>%s%s</div>' % (css, " one" if n == 1 else "", stage, thumbs, boxes)


def px_tag(code, evt="view", oid="", cid="", val=0):
    """وسم سكربت البكسل (ملف من نفس الموقع /_px.js؛ الكود يتحقق منه الشكل). بلا كود صالح = نص فاضي (الصفحة بلا أي سكربت). cid = slug الصفحة (معرّف المحتوى)، val = قيمة بالدينار (من السعر المخزّن). لا نرسل أي بيانات شخصية للبكسل."""
    c = str(code or "")
    if not PX_RE.fullmatch(c): return ""
    cid = str(cid or ""); cid = cid if __import__("re").fullmatch(r"[a-z0-9-]{4,40}", cid) else ""
    try: val = int(val)
    except (TypeError, ValueError): val = 0
    val = val if 0 < val <= 999_999_999_999 else 0
    return '<script src="/_px.js" data-code="%s" data-evt="%s"%s%s%s defer></script>' % (c, "order" if evt == "order" else "view", (' data-oid="%s"' % E(str(oid)[:40])) if oid and evt == "order" else "",
                                                                                   (' data-cid="%s"' % cid) if cid else "", (' data-val="%d" data-cur="IQD"' % val) if val else "")


def render_page(slug, page, params=None, ref="", host="", img_base=None, action=None, banner="", px=False):
    c, params = page["content"], params or {}
    bg, fg, ac, card, mu = THEMES.get(c.get("tpl", 1), THEMES[1]); v = page.get("v", 0)
    base = img_base if img_base is not None else "/%s/img/" % slug
    imgs = gallery_html(["%s%d?v=%s" % (base, m["idx"], v) for m in page["images"]], c["title"])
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
            '.b{padding:16px}h1{font-size:1.4rem;margin:.2em 0}.p{font-size:1.5rem;font-weight:800;color:%(ac)s}.old{color:%(mu)s;font-size:1rem;font-weight:400}.off{background:%(ac)s;color:#fff;border-radius:6px;padding:1px 8px;font-size:.85rem}'
            'ul{padding-inline-start:20px}.d{color:%(mu)s}.f{margin:18px 16px;background:%(card)s;border:1px solid %(mu)s33;border-radius:14px;padding:16px}'
            'label{display:block;margin:10px 0 4px;font-size:.92rem}input,select,textarea{width:100%%;padding:12px;border-radius:10px;border:1px solid %(mu)s66;font:inherit;background:%(bg)s;color:%(fg)s}'
            'button{width:100%%;margin-top:16px;padding:14px;border:0;border-radius:12px;background:%(ac)s;color:#fff;font:inherit;font-weight:800;font-size:1.1rem;cursor:pointer}'
            '.hp{position:absolute;opacity:0;width:0;height:0;padding:0;border:0;pointer-events:none}.fo{text-align:center;color:%(mu)s;font-size:.85rem;padding:0 16px}.wa{display:inline-block;margin:8px 0;color:%(ac)s}.cod{font-size:.9rem;color:%(mu)s;margin-top:8px}</style></head><body><div class="w">'
            '%(banner)s<div class="top">%(biz)s</div>%(imgs)s<div class="b"><h1>%(title)s</h1><div class="p">%(price)s %(disc)s</div>'
            '%(bul)s<p>%(desc)s</p><p class="d">%(delivery)s</p></div>'
            '<form class="f" method="post" action="%(action)s" id="order"><b>%(cta)s</b>%(hidden)s<input class="hp" name="website" tabindex="-1" autocomplete="off">'
            '<label>الاسم الكامل<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label>'
            '<label>رقم الهاتف<input name="phone" required type="tel" inputmode="numeric" pattern="[0-9٠-٩]{10,11}" placeholder="07XXXXXXXXX" dir="ltr" autocomplete="tel"></label>'
            '<label>المحافظة<select name="gov" required>%(govs)s</select></label>%(dist)s%(notes)s'
            '<label>الكمية<select name="qty"><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>'
            '<button type="submit">%(cta)s</button><div class="cod">الدفع عند الاستلام</div></form>'
            '<div class="fo">%(biz)s %(wa)s<br>بياناتك تُستخدم لتوصيل الطلب فقط · <a href="/privacy" style="color:inherit">الخصوصية</a></div></div>%(pxs)s</body></html>') % {
        "title": E(c["title"]), "descm": E(c["desc"][:150]), "ogimg": ogimg, "bg": bg, "fg": fg, "ac": ac, "card": card, "mu": mu, "biz": E(c["business"]), "imgs": imgs,
        "price": money(c["price"]), "disc": disc, "bul": ("<ul>%s</ul>" % bullets) if bullets else "", "desc": E(c["desc"]).replace("\n", "<br>"), "delivery": E(c["delivery"]),
        "action": E(action if action is not None else "/%s/order" % slug), "cta": E(c["cta"]), "hidden": hidden, "govs": govs, "dist": dist, "notes": notes, "wa": wa, "banner": banner, "pxs": px_tag(c.get("tt_pixel"), "view", cid=slug, val=c.get("price")) if px else ""}


def simple_page(title, msg, status_style="", extra=""):
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>%s</title>'
            '<style>body{font-family:system-ui,Tahoma,sans-serif;background:#f8fafc;color:#1a1a1a;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0;padding:16px}'
            '.c{max-width:460px;background:#fff;border-radius:16px;padding:28px;box-shadow:0 4px 20px #0001;text-align:center;line-height:1.8}</style></head><body><div class="c"><h2>%s</h2><p>%s</p></div>%s</body></html>') % (E(title), E(title), msg, extra)


