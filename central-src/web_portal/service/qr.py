# -*- coding: utf-8 -*-
"""مولّد QR بدون مكتبات (stdlib فقط): وضع البايت (UTF-8)، تصحيح M، إصدارات 1..10 (حتى 213 بايت)، اختيار القناع بنقاط الجزاء القياسية، خرج SVG.
المرجع: ISO/IEC 18004. يُتحقق منه باختبار يقارن المصفوفة بمكتبة qrcode لكل الأقنعة الثمانية (tests/test_qr.py)."""

# إصدار: (إجمالي الكلمات، كلمات التصحيح لكل كتلة، [(عدد الكتل، كلمات بيانات الكتلة), ...]) — مستوى M
_M = {1: (26, 10, [(1, 16)]), 2: (44, 16, [(1, 28)]), 3: (70, 26, [(1, 44)]), 4: (100, 18, [(2, 32)]), 5: (134, 24, [(2, 43)]),
      6: (172, 16, [(4, 27)]), 7: (196, 18, [(4, 31)]), 8: (242, 22, [(2, 38), (2, 39)]), 9: (292, 22, [(3, 36), (2, 37)]), 10: (346, 26, [(4, 43), (1, 44)])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}

_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x; _LOG[_x] = _i; _x <<= 1
    if _x & 0x100: _x ^= 0x11D
for _i in range(255, 512): _EXP[_i] = _EXP[_i - 255]


def _mul(a, b): return 0 if not a or not b else _EXP[_LOG[a] + _LOG[b]]


def _rs(data, n):
    gen = [1]
    for i in range(n):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g; nxt[j + 1] ^= _mul(g, _EXP[i])
        gen = nxt
    rem = [0] * n
    for b in data:
        f = b ^ rem[0]; rem = rem[1:] + [0]
        for i in range(n): rem[i] ^= _mul(gen[i + 1], f)
    return rem


def _bch(v, poly, deg):
    n = v << deg
    for i in range(n.bit_length() - 1, deg - 1, -1):
        if n >> i & 1: n ^= poly << (i - deg)
    return (v << deg) | n


_MASKS = [lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0, lambda r, c: (r + c) % 3 == 0,
          lambda r, c: (r // 2 + c // 3) % 2 == 0, lambda r, c: (r * c) % 2 + (r * c) % 3 == 0, lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0, lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0]


def _version_for(n):
    for v in range(1, 11):
        total, ec, groups = _M[v]
        cap = sum(b * d for b, d in groups)
        if n + 2 + (1 if v >= 10 else 0) <= cap: return v        # 4 بت وضع + 8/16 بت عدّاد + بيانات (بالبايتات تقريباً)
    raise ValueError("too long")


def _codewords(data, v):
    total, ec, groups = _M[v]; cap = sum(b * d for b, d in groups)
    bits = "0100" + format(len(data), "016b" if v >= 10 else "08b") + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, cap * 8 - len(bits)); bits += "0" * (-len(bits) % 8)
    cw = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(cw) < cap: cw.append(pad[(len(cw) - len(bits) // 8) % 2])
    blocks, i = [], 0
    for cnt, d in groups:
        for _ in range(cnt): blocks.append(cw[i:i + d]); i += d
    ecs = [_rs(b, ec) for b in blocks]
    out = []
    for k in range(max(len(b) for b in blocks)):
        for b in blocks:
            if k < len(b): out.append(b[k])
    for k in range(ec):
        for e in ecs: out.append(e[k])
    return out


def _penalty(m):
    n = len(m); p = 0
    for g in (m, [list(r) for r in zip(*m)]):
        for row in g:
            run, last = 1, row[0]
            for x in row[1:]:
                if x == last: run += 1
                else:
                    if run >= 5: p += run - 2
                    run, last = 1, x
            if run >= 5: p += run - 2
    for r in range(n - 1):
        for c in range(n - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]: p += 3
    pat1, pat2 = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for g in (m, [list(r) for r in zip(*m)]):
        for row in g:
            for i in range(n - 10):
                w = row[i:i + 11]
                if w == pat1 or w == pat2: p += 40
    dark = sum(sum(r) for r in m); p += 10 * (abs(dark * 100 // (n * n) - 50) // 5)
    return p


def matrix(text, mask=None):
    """مصفوفة QR (قائمة صفوف 0/1) للنص. mask=None ← أفضل قناع."""
    data = text.encode("utf-8"); v = _version_for(len(data)); n = 17 + 4 * v
    func = [[False] * n for _ in range(n)]; base = [[0] * n for _ in range(n)]

    def put(r, c, val, fn=True):
        if 0 <= r < n and 0 <= c < n: base[r][c] = 1 if val else 0; func[r][c] = fn
    for (r0, c0) in ((0, 0), (0, n - 7), (n - 7, 0)):                                   # محددات الموضع + فواصل
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < n and 0 <= c < n): continue
                inb = 0 <= dr <= 6 and 0 <= dc <= 6
                put(r, c, inb and (dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)))
    for i in range(8, n - 8): put(6, i, i % 2 == 0); put(i, 6, i % 2 == 0)              # التوقيت
    for r in _ALIGN[v]:
        for c in _ALIGN[v]:
            if (r < 9 and c < 9) or (r < 9 and c > n - 10) or (r > n - 10 and c < 9): continue      # تتقاطع مع محدد الموضع (غير ذلك يُرسم حتى فوق التوقيت)
            for dr in range(-2, 3):
                for dc in range(-2, 3): put(r + dr, c + dc, max(abs(dr), abs(dc)) != 1)
    put(n - 8, 8, 1)                                                                    # الوحدة الداكنة الثابتة
    for i in range(9):                                                                  # حجز مناطق الصيغة
        for (r, c) in ((8, i), (i, 8)):
            if not func[r][c]: func[r][c] = True
    for i in range(8): func[8][n - 1 - i] = True; func[n - 1 - i][8] = True
    if v >= 7:
        vi = _bch(v, 0x1F25, 12)
        for i in range(18):
            b = vi >> i & 1; a, c = i // 3, n - 11 + i % 3
            put(a, c, b); put(c, a, b)
    bits = [int(b) for cw in _codewords(data, v) for b in format(cw, "08b")]
    k = 0; up = True; c = n - 1
    cells = []
    while c > 0:
        if c == 6: c -= 1
        rows = range(n - 1, -1, -1) if up else range(n)
        for r in rows:
            for cc in (c, c - 1):
                if not func[r][cc]: cells.append((r, cc))
        up = not up; c -= 2
    for i, (r, cc) in enumerate(cells): base[r][cc] = bits[i] if i < len(bits) else 0

    def build(mk):
        m = [row[:] for row in base]
        for (r, cc) in cells:
            if _MASKS[mk](r, cc): m[r][cc] ^= 1
        f = _bch((0 << 3) | mk, 0x537, 10) ^ 0x5412                                      # مستوى M = 00 + القناع
        for i in range(15):
            b = f >> i & 1
            if i < 6: m[i][8] = b
            elif i < 8: m[i + 1][8] = b
            else: m[n - 15 + i][8] = b
            if i < 8: m[8][n - i - 1] = b
            elif i < 9: m[8][15 - i] = b
            else: m[8][15 - i - 1] = b
        m[n - 8][8] = 1
        return m
    if mask is not None: return build(mask)
    best = min(range(8), key=lambda mk: _penalty(build(mk)))
    return build(best)


def svg(text, border=4, scale=8, fg="#000000", bg="#ffffff"):
    m = matrix(text); n = len(m); size = (n + 2 * border) * scale
    path = "".join("M%d %dh%dv%dh-%dz" % ((c + border) * scale, (r + border) * scale, scale, scale, scale) for r in range(n) for c in range(n) if m[r][c])
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges"><rect width="100%%" height="100%%" fill="%s"/><path d="%s" fill="%s"/></svg>'
            % (size, size, size, size, bg, path, fg))
