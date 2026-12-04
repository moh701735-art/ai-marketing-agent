# -*- coding: utf-8 -*-
"""يولّد أيقونات التطبيق (PWA) بتدرج الهوية + روبوت أبيض محايد (بدون شعارات منصات) ويكتبها كنص base64 بـservice/pwa_assets.py
(حتى تنتقل بحزمة النص الموجودة بدون ملفات ثنائية). تشغيل: python3 tools/make_pwa_icons.py (يحتاج Pillow محلياً فقط، مو بالسيرفر)."""
import base64, io, os
from PIL import Image, ImageDraw

A, B = (116, 56, 200), (232, 62, 170)      # بنفسجي → وردي (الهوية)
BG = (17, 27, 69)


def grad(n):
    im = Image.new("RGB", (n, n)); px = im.load()
    for y in range(n):
        for x in range(n):
            t = (x + y) / (2.0 * (n - 1)); px[x, y] = tuple(int(A[i] + (B[i] - A[i]) * t) for i in range(3))
    return im


def robot(d, n, s):
    """روبوت بسيط مرسوم داخل مربع الأمان s (نسبة من n) وسط الصورة."""
    c = n / 2.0; r = n * s / 2.0
    W = (255, 255, 255)
    d.rounded_rectangle([c - r, c - r * 0.62, c + r, c + r * 0.78], radius=r * 0.34, fill=W)                    # الرأس
    d.line([c, c - r * 0.62, c, c - r * 0.98], fill=W, width=max(2, int(n * 0.022)))                              # الهوائي
    d.ellipse([c - r * 0.12, c - r * 1.1, c + r * 0.12, c - r * 0.86], fill=W)
    ex = r * 0.4; ey = c - r * 0.02; er = r * 0.17
    for sx in (-1, 1): d.ellipse([c + sx * ex - er, ey - er, c + sx * ex + er, ey + er], fill=BG)                # العينين
    d.rounded_rectangle([c - r * 0.34, c + r * 0.38, c + r * 0.34, c + r * 0.5], radius=r * 0.06, fill=BG)       # الفم


def make(n, maskable=False, rounded=False):
    k = 4; N = n * k
    im = grad(N)
    if rounded:      # أيقونة عادية: زوايا مدوّرة بخلفية شفافة (iOS يدوّر لحاله فيأخذ المربع الكامل)
        m = Image.new("L", (N, N), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, N - 1, N - 1], radius=int(N * 0.22), fill=255)
        out = Image.new("RGBA", (N, N), (0, 0, 0, 0)); out.paste(im, (0, 0), m); im = out
    d = ImageDraw.Draw(im); robot(d, N, 0.42 if maskable else 0.56)      # maskable: داخل المنطقة الآمنة (80% دايرة)
    return im.resize((n, n), Image.LANCZOS)


def b64(im):
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return base64.b64encode(b.getvalue()).decode()


ICONS = {"icon-192.png": make(192, rounded=True), "icon-512.png": make(512, rounded=True), "icon-maskable-512.png": make(512, maskable=True), "apple-touch-icon.png": make(180).convert("RGB")}
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "service", "pwa_assets.py")
with open(out, "w", encoding="utf-8") as f:
    f.write("# -*- coding: utf-8 -*-\n# مولّد آلياً بـtools/make_pwa_icons.py (لا تعدّله يدوياً): أيقونات PNG بصيغة base64.\nICONS_B64 = {\n")
    for k, v in ICONS.items(): f.write("    %r: %r,\n" % (k, b64(v)))
    f.write("}\n")
print("wrote", out, {k: len(b64(v)) for k, v in ICONS.items()})
