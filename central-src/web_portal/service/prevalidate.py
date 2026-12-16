# -*- coding: utf-8 -*-
"""v107: فحص مسبق لرفع تيك توك (وحدة نقية، بدون شبكة/قاعدة). يرجع قائمة فحوص {name, status ok|warn|fail|unknown, msg} بالعربي.
الصدق: «unknown» يعني ما نقدر نتحقق قبل التنفيذ (ما ندّعي نظيف). الفشل الحقيقي من تيك توك يبقى يظهر حرفياً. ما نرسل أبداً حقول الإضافات التفاعلية (interactive_add_on_list/card_id/call_to_action_id)."""
import json, re

MSG_OBJECTIVES = ("whatsapp", "tiktok_dm", "leads")      # أهداف رسائل/نماذج: موقع التحسين ما يدعم إضافات المنشور التفاعلية (رد تيك توك: Optimization location doesn't support interactive add-ons)
FORBIDDEN_KEYS = ("interactive_add_on_list", "card_id", "call_to_action_id")
ADDON_STRICT = re.compile(r"interactive[\s_-]*add[\s_-]*on", re.I)       # المصطلح الموثّق عند تيك توك
ANCHOR = re.compile(r"(^|\.)anchor_list\[")      # v124: item_info.anchor_list غير فاضية (مرشح الإضافات؛ غير مثبت حياً بمنشور فيه إضافة، فما نمنع به الرفع كله: فقط نتجاهل الكود إذا بقي غيره)
ADDON_LOOSE = re.compile(r"add[\s_-]*on|sticker|poll|cta_card|card", re.I)
AUTH_BAD = re.compile(r"expired|invalid|not\s*found|unauthori[sz]ed|revoked|no\s*permission|منته|غير\s*صالح", re.I)
CTA = {"whatsapp": "SEND_MESSAGE", "leads": "CONTACT_US/SEND_MESSAGE (حسب الحساب)", "traffic": "CONTACT_US", "sales": "CONTACT_US", "web": "CONTACT_US", "views": "CONTACT_US"}


def _walk(o, pre="", out=None, depth=0):
    out = [] if out is None else out
    if depth > 6 or len(out) > 300: return out
    if isinstance(o, dict):
        for k, v in o.items(): _walk(v, pre + ("." if pre else "") + str(k), out, depth + 1)
    elif isinstance(o, list):
        for i, v in enumerate(o[:20]): _walk(v, "%s[%d]" % (pre, i), out, depth + 1)
    else: out.append((pre, o))
    return out


def addon_signal(info):
    """(strict, loose) من رد tiktok.read_video_info: حقول فيها «interactive add-on» وقيمتها غير فاضية = strict (نمنع). غيرها (sticker/card…) = loose (تحذير فقط، لأن اسم الحقل غير مثبت حياً)."""
    strict, loose = [], []
    for path, v in _walk(info if isinstance(info, (dict, list)) else {}):
        empty = v in (None, "", 0, False, [], {}) or str(v).strip().lower() in ("", "0", "false", "none", "null")
        if empty: continue
        if ADDON_STRICT.search(path): strict.append(path)
        elif ANCHOR.search(path): loose.append(path)
        elif ADDON_LOOSE.search(path.rsplit(".", 1)[-1]): loose.append(path)
    return strict[:3], loose[:3]


def split_codes(params, infos):
    """v124: لأهداف الرسائل فقط: (الأكواد المتبقية، أرقام المتجاهَلة 1-based). نتجاهل الكود فقط إذا قرأنا رده بنجاح وفيه إشارة إضافات (strict أو anchor_list). فشل القراءة/غير معروف = يبقى. ما نتجاهل إلا إذا بقي كود واحد على الأقل (وإلا الفحص القديم يقرر)."""
    p = params if isinstance(params, dict) else {}; codes = [c for c in (p.get("spark_codes") or []) if isinstance(c, str)]
    if str(p.get("objective") or "") not in MSG_OBJECTIVES or not infos: return codes, []
    flag = {}
    for code, info, err in infos:
        if err or info is None: continue
        s, l = addon_signal(info)
        if s or any(ANCHOR.search(x) for x in l): flag[code] = True
    skipped = [i for i, c in enumerate(codes, 1) if flag.get(c)]
    if not skipped or len(skipped) == len(codes): return codes, []
    return [c for c in codes if not flag.get(c)], skipped


SIG_KEYS = re.compile(r"anchor|item_type|status|add[_-]?on|interact|sticker|poll|card|cta", re.I)


def signal_summary(info):
    """v124.1: ملخص مقنّع (بلا روابط/معرفات) لحقول الدلالة بكود Spark، يُخزَّن بنتيجة الرفعة الفاشلة بخطأ الإضافات لتثبيت الإشارة الحقيقية."""
    out = []
    for path, v in _walk(info if isinstance(info, (dict, list)) else {}):
        if not SIG_KEYS.search(path.rsplit(".", 1)[-1]): continue
        t = re.sub(r"https?://\S+", "<url>", str(v))[:30]; out.append("%s=%s" % (path.replace("data.", "").replace("item_info.", "")[:50], t))
    if re.search(r"anchor_list", json.dumps(info) if isinstance(info, (dict, list)) else "") and not any("anchor_list" in x for x in out): out.append("anchor_list=[]")
    return out[:10]


def skip_note(skipped, kept):
    return "تجاهلنا الكود رقم %s لأن منشوره عليه إضافات تفاعلية (تيك توك ما يقبلها بحملات الرسائل)؛ انرفعت %d أكواد فقط. انشر نسخة نظيفة منه إذا تريده." % ("، ".join(str(i) for i in skipped), kept)


def static_checks(params):
    """فحوص بلا نداء خارجي (تُعرض ببطاقة المراجعة): الهدف/CTA/الكود/غياب حقول الإضافات."""
    p = params if isinstance(params, dict) else {}; obj = str(p.get("objective") or ""); out = []
    out.append({"name": "الهدف وموقع التحسين", "status": "warn" if obj in MSG_OBJECTIVES else "ok",
                "msg": ("هدف رسائل/نماذج: تيك توك ما يقبل منشور فيه إضافات تفاعلية بهذا الهدف (نتأكد من كودك قبل الرفع)" if obj in MSG_OBJECTIVES else "الهدف يدعمه النظام")})
    codes = p.get("spark_codes") or []
    if p.get("video_url"): out.append({"name": "مصدر الفيديو", "status": "ok", "msg": "رابط فيديو مباشر (بدون كود Spark؛ ما فيه إضافات منشور)"})
    else: out.append({"name": "كود Spark", "status": "ok" if codes and all(isinstance(c, str) and re.fullmatch(r"[A-Za-z0-9+/=_\-#.]{12,300}", c) for c in codes) else "fail", "msg": "شكل الكود سليم (%d)" % len(codes) if codes else "ما في كود"})
    bad = [k for k in FORBIDDEN_KEYS if k in p]
    out.append({"name": "توافق الإعلان (CTA/الإضافات)", "status": "fail" if bad else "ok", "msg": ("حقول غير مدعومة بالطلب: " + "، ".join(bad)) if bad else "زر الدعوة: %s، ولا نرسل أي إضافات تفاعلية بالطلب" % CTA.get(obj, "CONTACT_US")})
    return out


def video_check(params, infos):
    """infos: قائمة (كود، رد read_video_info أو None، رسالة خطأ أو ''). يرجع فحوصاً: تفويض Spark + الإضافات. أي حالة «fail» توقف الرفع قبل أي نداء كتابة (لا حملة يتيمة)."""
    obj = str((params or {}).get("objective") or ""); out = []; auth_fail = []; unk = 0; strict_all, loose_all = [], []
    for n, (code, info, err) in enumerate(infos, 1):
        if err:
            if AUTH_BAD.search(str(err)): auth_fail.append(n)
            else: unk += 1
            continue
        s, l = addon_signal(info); strict_all += [(n, x) for x in s]; loose_all += [(n, x) for x in l]
    if auth_fail: out.append({"name": "تفويض Spark", "status": "fail", "msg": "الكود رقم %s منتهي أو غير صالح أو ما إلك صلاحية عليه. ولّد كود جديد من تيك توك وارفع من جديد." % "، ".join(str(i) for i in auth_fail)})
    elif unk and unk == len(infos): out.append({"name": "تفويض Spark", "status": "unknown", "msg": "ما قدرت أقرأ معلومات الكود قبل الرفع (نكمل ونعرض ردّ تيك توك الحرفي إذا رفض)"})
    else: out.append({"name": "تفويض Spark", "status": "ok", "msg": "الكود مقروء من تيك توك"})
    if strict_all and obj in MSG_OBJECTIVES:
        out.append({"name": "الإضافات التفاعلية", "status": "fail", "msg": "تيك توك يبلّغ إن منشور الكود رقم %s عليه إضافات تفاعلية، وهدف الحملة (رسائل/واتساب) ما يدعمها." % "، ".join(sorted({str(n) for n, _ in strict_all}))})
    elif strict_all: out.append({"name": "الإضافات التفاعلية", "status": "warn", "msg": "منشور الكود رقم %s عليه إضافات تفاعلية؛ بهذا الهدف قد يقبلها تيك توك، وإذا رفض نعرض لك الحل." % "، ".join(sorted({str(n) for n, _ in strict_all}))})
    elif loose_all: out.append({"name": "الإضافات التفاعلية", "status": "warn", "msg": "في بيانات المنشور حقول قد تدل على إضافات (%s)؛ غير مؤكدة." % loose_all[0][1][:40]})
    else: out.append({"name": "الإضافات التفاعلية", "status": "unknown", "msg": "تيك توك ما يعطينا قبل الرفع معلومة مؤكدة عن إضافات المنشور؛ إذا رفضها بعد الإنشاء نعرض لك خيار الفيديو العادي (بموافقتك)."})
    return out


def blocking(checks):
    return [c for c in checks if c.get("status") == "fail"]


def summary_line(checks):
    ic = {"ok": "✅", "warn": "⚠️", "fail": "❌", "unknown": "❔"}
    return " · ".join("%s %s" % (ic.get(c["status"], "❔"), c["name"]) for c in checks)


def failure_text(checks):
    """نص فشل بالعامل (قبل أي نداء كتابة). يحتوي «interactive add-ons» لما السبب إضافات حتى يطابق errdiag قاعدة spark."""
    bad = blocking(checks)
    txt = " | ".join("%s: %s" % (c["name"], c["msg"]) for c in bad)
    if any(c["name"] == "الإضافات التفاعلية" for c in bad): txt = "Interactive add-ons — " + txt
    return "فحص مسبق: " + txt + " ما انخلق شي ولا انصرف شي."
