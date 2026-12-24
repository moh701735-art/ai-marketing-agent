# -*- coding: utf-8 -*-
"""«الوكيل» (v122): وحدة نقية بدون شبكة/قاعدة: حكم الحملات (ناجحة/فاشلة) لتقرير الوكيل، وتنظيف/تحقق الإدخال.
الأحكام بنفس عتبات الموظف الذكي (actions/review.py؛ اختبار يضمن التطابق، لأن صورة الخدمة ما فيها مجلد actions). عمر الحملة غير معروف من القراءة الحية فنفترضه كافياً؛
لذلك «ضعيفة» تعني صرف ≥0.50$ بلا أي نتيجة. الأرقام كلها من القراءة الحية بالكود؛ ما في ذكاء اصطناعي بهذا التقرير."""
import re, datetime

FX = 1555.0
GOOD_COST, OK_COST = 0.40, 0.60      # $ لكل رسالة (= review.GOOD_COST/OK_COST)
MIN_SPEND, ZERO_SPEND = 1.0, 0.50    # (= review.MIN_SPEND/ZERO_SPEND)
ROLES = ("viewer", "admin")
ROLE_AR = {"viewer": "مشاهد", "admin": "أدمن"}
VERDICT_AR = {"strong": "ناجحة", "ok": "تجيب نتائج", "weak": "ضعيفة (صرف بلا نتائج)", "learning": "جديدة (بيانات قليلة)", "paused": "متوقفة", "nodata": "بلا بيانات"}
EMOJI = {"strong": "✅", "ok": "🟡", "weak": "⚠️", "learning": "⏳", "paused": "⏸", "nodata": "❔"}


def usd(spend, cur):
    try: x = float(spend)
    except Exception: return None
    return round(x / FX, 2) if str(cur).upper() == "IQD" else round(x, 2)


def clean_label(t, limit=60):
    """اسم الوكيل: يشيل المحارف التحكمية والأقواس الزاوية ويقصّ؛ فاضي = ''."""
    return re.sub(r"[\x00-\x1f\x7f<>]+", " ", str(t or "")).strip()[:limit].strip()


def clean_phone(t):
    """رقم هاتف بصيغة دولية أرقام فقط (بلا +). '' = فاضي (مسح)، None = غير صالح. أرقام عراقية محلية (07xxxxxxxxx أو 7xxxxxxxxx) تتحوّل لـ964."""
    v = str(t or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789."))
    v = re.sub(r"[\s\-().]", "", v)
    if v == "": return ""
    if v.startswith("+"): v = v[1:]
    elif v.startswith("00"): v = v[2:]
    elif re.fullmatch(r"07[0-9]{9}", v): v = "964" + v[1:]
    elif re.fullmatch(r"7[0-9]{9}", v): v = "964" + v
    return v if re.fullmatch(r"[0-9]{7,15}", v) else None


def parse_money(t, lo=0.0, hi=100000.0):
    """مبلغ دولار (أرقام عربية/إنكليزية، فاصلة أو نقطة). None لو غير صالح أو خارج الحد."""
    s = str(t or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")).replace(",", "").replace("٬", "").replace("$", "")
    if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,2})?", s): return None
    v = float(s); return round(v, 2) if lo <= v <= hi else None


def parse_days(t, default=0):
    s = str(t or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    if s == "": return default
    return int(s) if re.fullmatch(r"[0-9]{1,3}", s) and 0 <= int(s) <= 365 else None


OPEN_ALLOW = 100000      # v156: «مفتوح» = بلا سقف (الحد الأعلى بالقاعدة)
MODES = ("total", "daily", "open")
MODE_AR = {"total": "رصيد كلي", "daily": "رصيد يومي", "open": "مفتوح بلا سقف"}


def parse_mode(t, default="total"):
    """نوع رصيد المعلن: total (كلي) | daily (يتجدد كل يوم) | open (بلا سقف). فاضي = default. غير صالح = None."""
    s = str(t or "").strip().lower()
    return default if s == "" else (s if s in MODES else None)


def mode_of(d):
    """نوع الرصيد من عنصر القائمة/الجلسة: open لو السقف = الحد الأعلى، daily لو daily_mode."""
    if d.get("role") == "admin" and float(d.get("allowance") or 0) >= OPEN_ALLOW: return "open"
    return "daily" if d.get("daily_mode") else "total"


def parse_daily(t, default=3):
    """حد الحملات اليومي للمعلن: 1–50. فاضي = default. غير صالح = None."""
    s = str(t or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    if s == "": return default
    return int(s) if re.fullmatch(r"[0-9]{1,2}", s) and 1 <= int(s) <= 50 else None


def verdict(item, cur):
    """item = عنصر قراءة الحملات (code, spend, results, results_kind) ← strong|ok|weak|learning|paused|nodata."""
    code = item.get("code")
    if code in ("off", "done"): return "paused"
    sp = usd(item.get("spend"), cur) if item.get("spend") is not None else None
    rs = item.get("results"); msgs = item.get("results_kind") == "messages"
    if sp is None: return "nodata"
    if isinstance(rs, (int, float)) and rs == 0 and sp >= ZERO_SPEND: return "weak"
    if sp < MIN_SPEND or not isinstance(rs, (int, float)) or rs <= 0: return "learning"
    if not msgs: return "strong"                     # غير الرسائل: نتائج حقيقية بصرف معقول (بلا حكم بالسعر)
    cost = sp / rs
    return "strong" if cost <= GOOD_COST else "ok" if cost <= OK_COST else "weak"


def summarize(items, cur):
    """ملخص الحساب: عدد كل حكم + مجموع الصرف (دولار) + أفضل/أضعف حملة. ← {'counts','rows','spend_usd','best','worst'}."""
    rows, counts, tot = [], {k: 0 for k in VERDICT_AR}, 0.0
    for it in [x for x in (items or []) if isinstance(x, dict)]:
        v = verdict(it, cur); counts[v] += 1; tot += usd(it.get("spend"), cur) or 0.0
        rows.append({**it, "v": v})
    ok = [r for r in rows if r["v"] == "strong"]; bad = [r for r in rows if r["v"] == "weak"]
    best = max(ok, key=lambda r: (r.get("results") or 0), default=None); worst = max(bad, key=lambda r: (usd(r.get("spend"), cur) or 0), default=None)
    return {"counts": counts, "rows": rows, "spend_usd": round(tot, 2), "best": best, "worst": worst}


HIDE_HOURS = 48          # حملة غير نشطة عدّى عليها أكثر من 48 ساعة منذ آخر تعديل (إيقاف) تختفي من صفحة الوكيل
ACTIVE_CODES = ("on", "wait")


def visible(items, now=None, hours=HIDE_HOURS):
    """يخفي من واجهة الوكيل الحملات غير النشطة اللي تعدّلت آخر مرة قبل أكثر من `hours` ساعة. الشغّالة (on) وما بدت (wait) تبقى دايماً.
    بلا تاريخ مقروء (`modified`) = تبقى ظاهرة (ما نخفي بالتخمين). ← (القائمة المتبقية، عدد المخفي)."""
    now = now or datetime.datetime.now(datetime.timezone.utc); cut = now - datetime.timedelta(hours=hours); keep, hid = [], 0
    for it in [x for x in (items or []) if isinstance(x, dict)]:
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})Z", str(it.get("modified") or ""))
        try: t = datetime.datetime.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc) if m else None
        except Exception: t = None
        if it.get("code") not in ACTIVE_CODES and t is not None and t < cut: hid += 1
        else: keep.append(it)
    return keep, hid
