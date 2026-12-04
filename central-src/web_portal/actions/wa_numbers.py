# -*- coding: utf-8 -*-
"""v62: فحص أرقام واتساب (مدير الأرقام). قراءة فقط عبر Broker: tiktok.read_message_event_set. ما نكتب شي بتيك توك ولا ننشئ مصدر بيانات.
الحقيقة الوحيدة: الرقم «مربوط» إذا رجع تيك توك مصدر رسائل (message_event_set) لهذا الرقم بنفس الحساب الإعلاني. غير هذا = ما ندّعي ربط.
الخصوصية: ما ينطبع رقم بأي سطر سجل؛ ما نخزّن/نقرأ رموز تحقق أو كلمات مرور واتساب أبداً."""
import json, re

CLAIM_SQL = "SELECT web.wa_checks_claim(5);"
APPLY_SQL = "SELECT web.wa_check_apply(:'nid'::uuid, :'st', :'dt');"
UUID_RE = re.compile(r"[0-9a-fA-F-]{36}")
E164_RE = re.compile(r"\+[1-9][0-9]{7,14}")
ACCT_RE = re.compile(r"[0-9]{5,25}")

MSG = {
    "linked": "مربوط بتيك توك (مصدر رسائل موجود لهذا الرقم)",
    "not_linked": "ما لقينا مصدر رسائل لهذا الرقم بهذا الحساب الإعلاني. اربطه من تيك توك: Events Manager ← Data sources ← Messaging (واتساب Business API فقط)، وبعدها اضغط «إعادة فحص».",
    "unsupported": "تيك توك ما يسمح بقراءة مصادر الرسائل لهذا الحساب أو الصلاحية ناقصة (قد يحتاج موافقة من تيك توك). ما نقدر نربط الرقم بالحملة.",
    "expired": "انتهى ربط حسابك بتيك توك. أعد ربط الحساب ثم اضغط «إعادة فحص».",
    "not_ready": "حسابك لسا مو جاهز للقراءة (يتجهّز خلال دقائق). أعد الفحص بعدها.",
}


def digits_variants(phone):
    """صيغ الرقم الممكنة لـmessaging_app_account_id: الدولية بدون + ثم المحلية للعراق (نجرّب الثانية فقط لو الأولى رجعت فاضي)."""
    d = re.sub(r"\D", "", phone or "")
    v = [d] if d else []
    if d.startswith("9647") and len(d) == 13: v.append("0" + d[3:])
    return v


def classify_error(text):
    t = str(text or "").lower()
    if any(k in t for k in ("auth_expired", "expired", "token", "unauthor", "not_ready", "tenant_not_ready")): return "check_failed", MSG["expired"] if "not_ready" not in t else MSG["not_ready"]
    if any(k in t for k in ("permission", "not allowed", "not support", "unsupported", "forbidden", "access", "40001", "40002", "40100")): return "unsupported", MSG["unsupported"]
    return "check_failed", "تعذّر الفحص الآن: " + re.sub(r"\d{6,}", "…", re.sub(r"\s+", " ", str(text or "خطأ غير معروف")))[:120] + ". حاول بعد دقائق."


def has_event_set(body, digits_list):
    """هل رجع تيك توك مصدر رسائل؟ نقرأ message_event_set_list فقط. ما نفترض شي لو الشكل غريب."""
    items = body.get("message_event_set_list") if isinstance(body, dict) else None
    if not isinstance(items, list): return False
    for x in items:
        if not isinstance(x, dict) or not x.get("message_event_set_id"): continue
        name = re.sub(r"\D", "", str(x.get("message_event_name") or ""))
        if not name or any(d and d in name for d in digits_variants_all(digits_list)): return True
    return False


def digits_variants_all(digits_list):
    out = []
    for d in digits_list:
        out.append(d)
        if d.startswith("0") and len(d) == 11: out.append(d[1:])       # 07… ← أحياناً الاسم بدون الصفر
    return out


def check_one(job, ctx_of, call):
    """يرجع (status, detail). call(ctx, op, acct, params) → جسم رد تيك توك (يرمي RuntimeError)."""
    acct, phone = str(job.get("ad_account") or ""), str(job.get("phone") or "")
    if not (ACCT_RE.fullmatch(acct) and E164_RE.fullmatch(phone)): return "check_failed", "بيانات الرقم غير صالحة"
    try: ctx = ctx_of(str(job.get("tenant_id") or ""))
    except Exception as e: return "check_failed", MSG["not_ready"] if "جاهز" in str(e) else classify_error(e)[1]
    variants = digits_variants(phone); last_ok = False
    for d in variants:
        try: body = call(ctx, "tiktok.read_message_event_set", acct, {"messaging_app_type": "WHATSAPP", "messaging_app_account_id": d})
        except Exception as e: return classify_error(e)
        last_ok = True
        if has_event_set(body, variants): return "linked", MSG["linked"]
    return ("not_linked", MSG["not_linked"]) if last_ok else ("check_failed", MSG["not_ready"])


def process(deps, out, ctx_of, call):
    """دورة وحدة: يلتقط حتى 5 أرقام مطلوب فحصها ويسجّل نتيجة كل رقم. True لو كان في شغل."""
    raw = deps.psql(CLAIM_SQL)
    try: jobs = json.loads(raw or "[]")
    except Exception: out("wa claim parse failed"); return False
    if not isinstance(jobs, list) or not jobs: return False
    for j in jobs:
        nid = str(j.get("num_id") or "")
        if not UUID_RE.fullmatch(nid): continue
        try: st, dt = check_one(j, ctx_of, call)
        except Exception: st, dt = "check_failed", "تعذّر الفحص الآن. حاول بعد دقائق."
        try: deps.psql(APPLY_SQL, {"nid": nid, "st": st, "dt": dt}); out("wa check %s %s" % (nid[:8], st))
        except Exception as e: out("wa apply failed %s" % nid[:8])
    return True
