# -*- coding: utf-8 -*-
"""v169: نصوص تقارير الوكيل على الإيميل (دالات نقية بلا شبكة/قاعدة). المصدر: web.rs_dg_list (نفس أرقام صفحة الوكيل بلا استعلام جديد).
التقرير = لقطة الحالة وقت الإرسال (يتكرر بعدة أوقات باليوم). التنبيه = أسباب خطيرة فقط (سقف صرف/مرفوضة/حد حملات اليوم)؛ الخمول بالتقرير فقط."""
import datetime
from . import rs_pages as R

SLOTS = (10, 14, 17, 20, 22)      # أوقات التقرير المتاحة (بتوقيت بغداد): 10 ص، 2 ظ، 5 ع، 8 م، 10 م
SLOT_AR = {10: "10 صباحاً", 14: "2 ظهراً", 17: "5 عصراً", 20: "8 مساءً", 22: "10 مساءً"}
MAX_LINES = 40
FOOT = "\n\n— لتغيير الأوقات أو الإيقاف: موقعك ← حسابي ← «التقارير على الإيميل»."


def _clip(v, n=40): return " ".join(str(v or "").split())[:n]


def _num(v):
    try: return float(v or 0)
    except (TypeError, ValueError): return 0.0


def alert_reasons(x, now=None):
    """أسباب التنبيه الفوري للمعلن (قائمة مفاتيح ثابتة + نص). مفتاح المرفوضة يحمل العدد حتى تغيّر العدد يرسل تنبيه جديد."""
    now = now or datetime.datetime.now(datetime.timezone.utc); r = []
    if x.get("spend_out"): r.append(("spend_out", "وصل سقف الصرف وانوقفت حملاته"))
    n = R._rv_counts(x, now)["rejected"]
    if n: r.append(("rej:%d" % n, "%d حملة مرفوضة" % n))
    try:
        if int(x.get("daily_limit") or 0) > 0 and int(x.get("today_used") or 0) >= int(x.get("daily_limit")): r.append(("dlim", "وصل حد حملات اليوم"))
    except (TypeError, ValueError): pass
    return r


def alert_state(items, now=None):
    """{ 'did|key': (اسم المعلن, نص السبب) } لكل المعلنين الفعّالين الحاليين."""
    out = {}
    for x in items or []:
        if x.get("revoked"): continue
        did = str(x.get("delegate_id") or "")
        for k, t in alert_reasons(x, now): out["%s|%s" % (did, k)] = (_clip(x.get("label") or "؟"), t)
    return out


def alert_text(name, new):
    """new = قائمة (اسم, سبب) الجديدة فقط."""
    by = {}
    for nm, t in new: by.setdefault(nm, []).append(t)
    lines = ["- %s: %s" % (nm, " · ".join(ts)) for nm, ts in list(by.items())[:15]]
    more = len(by) - 15
    return "⚠️ تنبيه%s: %d معلن يحتاج متابعة\n\n%s%s%s" % ((" · " + _clip(name, 30)) if name else "", len(by), "\n".join(lines), ("\n… و%d معلن غيرهم (شوفهم بالموقع)." % more) if more > 0 else "", FOOT)


def report_text(name, items, now=None, bagh_hhmm=""):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    live = [x for x in (items or []) if not x.get("revoked")]
    usd = [x for x in live if isinstance(x.get("stat"), dict) and str(x["stat"].get("currency") or "USD") == "USD"]
    spend = sum(_num(x["stat"].get("spend_today")) for x in usd); msgs = sum(_num((x.get("stat") or {}).get("results")) for x in live if isinstance(x.get("stat"), dict))
    act = sum(R._rv_counts(x, now)["active"] for x in live)
    head = ["📊 تقرير %s%s" % (_clip(name, 30) or "الوكيل", (" · " + bagh_hhmm) if bagh_hhmm else ""), "",
            "المعلنون: %d · حملات نشطة: %d · صرف اليوم: %s$ · رسائل: %d" % (len(live), act, R._g(round(spend, 2)), int(msgs))]
    att = [(_clip(x.get("label") or "؟"), R.attn(x, now)) for x in live]; att = [(n, w) for n, w in att if w]
    if att:
        head += ["", "⚠️ يحتاج متابعة (%d):" % len(att)] + ["- %s: %s" % (n, " · ".join(w)) for n, w in att[:MAX_LINES]]
    rows = []
    for x in sorted(live, key=lambda y: -_num((y.get("stat") or {}).get("spend_today") if isinstance(y.get("stat"), dict) else 0)):
        stt = x.get("stat") if isinstance(x.get("stat"), dict) else None
        if not stt: rows.append("- %s · ما في أرقام بعد" % _clip(x.get("label") or "؟")); continue
        res = _num(stt.get("results")); tot = stt.get("spend_total")
        cpm = R._money(round(_num(tot) / res, 2), stt.get("currency")) if res > 0 and tot is not None else "—"
        rv = R._rv_counts(x, now)
        rows.append("- %s · صرف اليوم %s · رسائل %d · سعر الرسالة %s · حملات %d (نشطة %d)%s" % (
            _clip(x.get("label") or "؟"), R._money(stt.get("spend_today"), stt.get("currency")), int(res), cpm, int(_num(stt.get("campaigns"))), rv["active"],
            (" · مرفوضة %d" % rv["rejected"]) if rv["rejected"] else ""))
    if rows: head += ["", "تفاصيل المعلنين (الأكثر صرفاً أول):"] + rows[:MAX_LINES] + (["… و%d غيرهم بالموقع." % (len(rows) - MAX_LINES)] if len(rows) > MAX_LINES else [])
    else: head += ["", "ما عندك معلنين فعّالين بعد."]
    return "\n".join(head) + FOOT


def code_text(code):
    return "رمز تأكيد إيميلك لتقارير الوكيل: %s\n\nيسري 15 دقيقة. اكتبه بصفحة «حسابي» بموقعك. إذا ما طلبته تجاهل هذي الرسالة." % code


def due_slot(hours, bagh_hour, sent_slots):
    """أحدث وقت مستحق ما انرسل اليوم، وفاته أقل من 3 ساعات (ما نرسل تقرير قديم متأخر). يرجع (slot|None, قائمة الأوقات اللي لازم تنعلّم مرسلة)."""
    sent = set(sent_slots or []); due = sorted(h for h in set(hours or []) if h <= bagh_hour and h not in sent)
    if not due: return None, []
    last = due[-1]
    return (last if bagh_hour - last < 3 else None), due
