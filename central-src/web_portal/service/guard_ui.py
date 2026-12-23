# -*- coding: utf-8 -*-
"""v148: «سجل الحارس الذكي» — يظهر لصفحة المدير (/admin) فقط. لا يُعرض للمشتركين ولا للوكلاء ولا للمعلنين. كل نص متغيّر يمر عبر esc()."""
from .pages import esc, _ago

EVENTS = {"guard_paused": ("🛑", "وقف الحارس الحملات"), "guard_pause_failed": ("⚠️", "فشل الإيقاف"), "spend_cleared": ("✅", "رجع تحت السقف"),
          "camp_review": ("⏳", "قيد المراجعة"), "camp_ok": ("✅", "انقبلت"), "camp_rejected": ("🚫", "مرفوضة"), "camp_state": ("ℹ️", "تغيّرت الحالة")}


def admin_block(events):
    """events = web.guard_events_admin (NULL/غير قائمة = ما نعرض شي). تسجيل فقط: ما فيه أزرار ولا قرارات."""
    if not isinstance(events, list): return ""
    rows = []
    for e in events[:40]:
        if not isinstance(e, dict): continue
        ic, tt = EVENTS.get(str(e.get("event") or ""), ("•", str(e.get("event") or "")))
        who = " · ".join(x for x in (str(e.get("owner") or ""), str(e.get("label") or ""), ("وكيل: " + str(e.get("reseller"))) if e.get("reseller") else "") if x)
        rows.append("<li><span>%s <b>%s</b></span> <small>%s</small><div class=\"m\">%s</div><div class=\"cap\" dir=\"ltr\">%s · %s</div></li>"
                    % (ic, esc(tt), esc(who), esc(e.get("detail") or ""), esc(e.get("ad_account") or ""), esc(_ago(e.get("at")) or str(e.get("at") or "")[:16])))
    return ("<div class=\"c\"><h2>🛡️ سجل الحارس الذكي (المعلنون)</h2><p class=\"m\">آخر ما سجّله الحارس: إيقاف عند سقف الصرف، قبول/رفض تيك توك. للمدير فقط.</p>"
            "<ul class=\"log\">%s</ul>%s</div>" % ("".join(rows), "" if rows else "<p class=\"m\">لا يوجد أحداث بعد.</p>"))
