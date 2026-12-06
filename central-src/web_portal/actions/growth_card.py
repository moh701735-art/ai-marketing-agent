# -*- coding: utf-8 -*-
"""بطاقة صورة التقرير (v84a): PNG 1200×630 تُرسم على المضيف بـPillow. تشكيل الحروف العربية عبر RAQM (جزء من Pillow، بدون مكتبات ثانية). تأخذ النسخة الآمنة فقط (بلا ميزانية ولا أعداد).
أي نقص (Pillow/RAQM/خط عربي) = خطأ واضح؛ العامل يعلّم البطاقة failed والتقرير والرابط يشتغلون بدونها (ما نرسم صورة مكسورة أبداً)."""
import base64, io, os, re, sys

W, H = 1200, 630
FONT_CANDIDATES = ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
                   "/usr/share/fonts/opentype/noto/NotoNaskhArabic-Regular.ttf", "/usr/share/fonts/truetype/freefont/FreeSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf")
BOLD_CANDIDATES = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf", "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf")
VCOL = {"strong": (22, 168, 121), "ok": (37, 133, 232), "weak": (227, 75, 89), "learning": (116, 56, 200), "nobench": (86, 96, 127), "nodata": (86, 96, 127)}


class CardError(Exception): pass


def _imports():
    try:
        from PIL import Image, ImageDraw, ImageFont, features
    except Exception as e: raise CardError("pillow_missing: %s" % type(e).__name__)
    if not features.check("raqm"): raise CardError("raqm_missing: Pillow بدون دعم تشكيل العربي (libraqm)")
    return Image, ImageDraw, ImageFont


def find_font(bold=False, override=None):
    for p in ([override] if override else []) + list(BOLD_CANDIDATES if bold else FONT_CANDIDATES):
        if p and os.path.exists(p): return p
    raise CardError("font_missing: ما لقيت خط يدعم العربي (ثبّت fonts-dejavu-core أو اضبط GROWTH_FONT)")


def _logo(Image):
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        from service.pwa_assets import ICONS_B64
        return Image.open(io.BytesIO(base64.b64decode(ICONS_B64["icon-192.png"]))).convert("RGBA").resize((92, 92))
    except Exception: return None


def render(pub, date_txt="", host="app.mohammedai.tech", font=None, font_bold=None):
    """pub: نتيجة growth_analyze.analyze(nums=False). يرجع bytes (PNG). يرفع CardError عند نقص بالبيئة."""
    Image, ImageDraw, ImageFont = _imports()
    fp, fb = find_font(False, font), find_font(True, font_bold)
    F = lambda size, bold=False: ImageFont.truetype(fb if bold else fp, size, layout_engine=ImageFont.Layout.RAQM)
    img = Image.new("RGB", (W, H), (17, 27, 69)); d = ImageDraw.Draw(img)
    for y in range(H):                                                                 # تدرج كحلي → بنفسجي هادئ
        t = y / H; d.line([(0, y), (W, y)], fill=(int(17 + 40 * t), int(27 + 10 * t), int(69 + 60 * t)))
    d.rectangle([0, 0, W, 8], fill=(232, 62, 170))
    lg = _logo(Image)
    if lg: img.paste(lg, (W - 60 - 92, 40), lg)
    ar = lambda x, y, s, f, fill, anchor="ra": d.text((x, y), s, font=f, fill=fill, anchor=anchor, direction="rtl", language="ar")
    ar(W - 170, 52, "Mohammed AI", F(40, True), (255, 255, 255)); ar(W - 170, 100, "فحص إعلاني بالذكاء الاصطناعي", F(26), (190, 198, 235))
    ar(60, 56, str(date_txt or "")[:10], F(26), (190, 198, 235), "la")
    v = pub["verdict"]; col = VCOL.get(v["key"], (86, 96, 127))
    ar(W - 60, 190, "%s · %s" % (pub["plat_ar"], pub["obj_ar"]), F(36, True), (255, 255, 255))
    badge = "التقييم: " + v["label"]; bw = int(d.textlength(badge, font=F(40, True), direction="rtl", language="ar")) + 56
    d.rounded_rectangle([W - 60 - bw, 250, W - 60, 322], radius=36, fill=col); ar(W - 60 - 28, 262, badge, F(40, True), (255, 255, 255))
    f2 = F(34); y = 360
    for ln in _wrap(d, "أهم توصية: " + pub["top_tip"], f2, W - 120)[:4]:
        ar(W - 60, y, ln, f2, (235, 238, 255)); y += 54
    ar(W - 60, H - 64, host + "  ·  تحليل أولي بالأرقام اللي دخلها صاحب الإعلان", F(24), (150, 160, 205), "rs")
    out = io.BytesIO(); img.save(out, "PNG", optimize=True); return out.getvalue()


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font, direction="rtl", language="ar") <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines
