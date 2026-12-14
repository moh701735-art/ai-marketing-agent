# -*- coding: utf-8 -*-
"""بوابة إرسال واتساب (v54). مزوّدان، الإعدادات بملف السيرفر wa.env (600) فقط، يقرأها العامل وقت الإرسال (بدون إعادة تشغيل)، والمفاتيح ما تطلع بأي رسالة خطأ:
  WAHA (مفتوح المصدر/مجاني، ربط QR؛ كان مستعمل بنظام n8n القديم): WA_PROVIDER=waha  WAHA_BASE=https://…  WAHA_API_KEY=…  [WAHA_SESSION=default]
     POST {WAHA_BASE}/api/sendText  هيدر X-Api-Key  جسم {session, chatId: 9647…@c.us, text}
  Whapi.Cloud (مدفوع): WHAPI_TOKEN=…  [WHAPI_BASE=https://gate.whapi.cloud]   POST {BASE}/messages/text  Bearer
  Cloud API الرسمي من ميتا (v120؛ ما يتحظر): WA_PROVIDER=cloud  WA_CLOUD_TOKEN=…(توكن System User دائم)  WA_CLOUD_PHONE_ID=…  WA_CLOUD_TPL=report_alert  WA_CLOUD_TPL_CODE=verify_code  [WA_CLOUD_LANG=ar]  [WA_CLOUD_CODE_BTN=1]
     POST https://graph.facebook.com/v21.0/{PHONE_ID}/messages  Bearer  جسم {messaging_product:"whatsapp", to, type:"template", template:{name, language, components}}
     الرسائل من الشركة للعميل (تقارير/تنبيهات) لازم تنرسل بقالب معتمد؛ النص يُسطَّح لمتغير واحد {{1}}. قبول ميتا ≠ وصول (التسليم يحتاج webhook = مرحلة 2).
بدون WA_PROVIDER: يُختار المزوّد المضبوط (WAHA إذا مفتاحه موجود، وإلا Whapi، وإلا Cloud)."""
import json, os, re, urllib.error, urllib.request

ENV_PATH = os.environ.get("WEB_WA_ENV", "/opt/central/web_portal/wa.env")
BASE = "https://gate.whapi.cloud"


class WaError(RuntimeError): pass


def load(path=None):
    d = {}
    try:
        for l in open(path or ENV_PATH, encoding="utf-8").read().splitlines():
            if "=" in l and not l.startswith("#"): k, v = l.split("=", 1); d[k.strip()] = v.strip()
    except OSError: pass
    return d


TOK_RE = re.compile(r"[A-Za-z0-9_.~-]{16,200}")
WAHA_BASE_RE = re.compile(r"https://[a-z0-9.-]+(:[0-9]{2,5})?|http://(127\.0\.0\.1|localhost|[a-z0-9-]+)(:[0-9]{2,5})?")      # https لأي عنوان؛ http فقط للجهاز نفسه أو اسم داخلي (docker) بدون نقاط
SESSION_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")


CLOUD_TOK_RE = re.compile(r"[A-Za-z0-9_.~-]{16,600}")
CLOUD_PHONE_RE = re.compile(r"[0-9]{5,20}")
CLOUD_TPL_RE = re.compile(r"[a-z0-9_]{1,100}")
CLOUD_LANG_RE = re.compile(r"[a-z]{2}(_[A-Z]{2})?")
CLOUD_GRAPH = "https://graph.facebook.com/v21.0"


def cloud_ok(c):
    """كل مفاتيح Cloud API موجودة وصالحة (غير كذا = غير مفعّل بصدق)."""
    return bool(CLOUD_TOK_RE.fullmatch(c.get("WA_CLOUD_TOKEN", "")) and CLOUD_PHONE_RE.fullmatch(c.get("WA_CLOUD_PHONE_ID", "")) and CLOUD_TPL_RE.fullmatch(c.get("WA_CLOUD_TPL", ""))
                and CLOUD_TPL_RE.fullmatch(c.get("WA_CLOUD_TPL_CODE") or "verify_code") and CLOUD_LANG_RE.fullmatch(c.get("WA_CLOUD_LANG") or "ar"))


def provider(path=None):
    """المزوّد المضبوط فعلاً ('waha' | 'whapi' | 'cloud' | None)."""
    c = load(path); want = (c.get("WA_PROVIDER") or "").lower()
    waha = bool(TOK_RE.fullmatch(c.get("WAHA_API_KEY", "")) and WAHA_BASE_RE.fullmatch(c.get("WAHA_BASE", "").rstrip("/")))
    whapi = bool(TOK_RE.fullmatch(c.get("WHAPI_TOKEN", "")))
    cloud = cloud_ok(c)
    if want == "waha": return "waha" if waha else None
    if want == "whapi": return "whapi" if whapi else None
    if want == "cloud": return "cloud" if cloud else None
    return "waha" if waha else "whapi" if whapi else "cloud" if cloud else None


def configured(path=None): return provider(path) is not None


def intl(phone):
    """07xxxxxxxxx → 9647xxxxxxxxx (أرقام فقط). غير عراقي/غلط = None."""
    p = re.sub(r"\D", "", str(phone or ""))
    return "964" + p[1:] if re.fullmatch(r"07[3-9][0-9]{8}", p) else None


def _post(url, headers, payload, secret, urlopen, timeout, ok_status, errmap=None, need=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={**headers, "Content-Type": "application/json", "Accept": "application/json"})
    safe = lambda m: str(m).replace(secret, "***")[:200]
    try:
        with urlopen(req, timeout=timeout) as r: st, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read() or b"{}"); msg = ((j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else None) or (j.get("message") if isinstance(j.get("message"), str) else "") or ""
            code = (j.get("error") or {}).get("code") if isinstance(j.get("error"), dict) else None
        except Exception: msg = ""; code = None
        if errmap and code in errmap: raise WaError("ميتا رفضت (كود %s): %s" % (code, errmap[code]))      # شرح عربي للأخطاء المعروفة
        raise WaError("البوابة رفضت (http %s) %s" % (e.code, safe(msg)))
    except Exception as e: raise WaError("تعذّر الاتصال بالبوابة: %s" % safe(type(e).__name__))
    try: j = json.loads(raw or b"{}")
    except Exception: j = {}
    bad = isinstance(j, dict) and (j.get("error") or j.get("sent") is False or (isinstance(j.get("statusCode"), int) and j["statusCode"] >= 400))
    if need and st in ok_status and not bad and not need(j): raise WaError("البوابة ما أكدت الإرسال (ما رجع معرّف رسالة).")      # ما نعلن نجاح بدون معرّف
    if st not in ok_status or bad: raise WaError("البوابة ما أكدت الإرسال (http %s) %s" % (st, safe(json.dumps(j.get("error") or j.get("message"), ensure_ascii=False) if isinstance(j, dict) else "")))
    return True


CLOUD_ERR = {131047: "خارج نافذة 24 ساعة: لازم قالب معتمد", 132001: "القالب غير موجود أو غير معتمد بهذي اللغة", 132000: "عدد متغيرات القالب غير مطابق", 132005: "نص القالب بعد التعبئة غير مقبول", 132007: "القالب مخالف لسياسة ميتا",
             131026: "الرقم ما عنده واتساب أو ما يقدر يستلم", 131030: "الرقم غير مسموح بقائمة التجربة", 131042: "مشكلة بدفع حساب واتساب للأعمال بميتا", 130429: "تجاوزنا حد المعدل، حاول بعد شوي", 131056: "كثرة رسائل لنفس الرقم، حاول بعد شوي",
             190: "التوكن منتهي أو غير صالح (أعد install-wa --provider cloud)", 100: "طلب غير صالح (تأكد من Phone number ID)", 10: "التوكن ما عنده صلاحية whatsapp_business_messaging", 200: "التوكن ما عنده صلاحية على هذا الرقم/الحساب"}
CODE_RE = re.compile(r"^رمز التحقق من الموقع: ([0-9]{4,8})\n")      # نص process_wa لرموز التحقق (قالب Authentication)


def flat(text, limit=1000):
    """متغيرات قوالب ميتا ما تقبل أسطر جديدة/تاب/مسافات متتالية. نسطّح ونقصّ."""
    t = re.sub(r"\s*\n+\s*", " | ", str(text or "")); t = re.sub(r"[ \t]{2,}", " ", t).strip()
    return t[:limit]


def _cloud_payload(to, text, cfg):
    lang = cfg.get("WA_CLOUD_LANG") or "ar"; m = CODE_RE.match(text)
    if m:
        comps = [{"type": "body", "parameters": [{"type": "text", "text": m.group(1)}]}]
        if (cfg.get("WA_CLOUD_CODE_BTN") or "1") != "0": comps.append({"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": m.group(1)}]})      # قالب Authentication فيه زر نسخ الرمز
        name = cfg.get("WA_CLOUD_TPL_CODE") or "verify_code"
    else:
        comps = [{"type": "body", "parameters": [{"type": "text", "text": flat(text) or "-"}]}]; name = cfg["WA_CLOUD_TPL"]
    return {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "template", "template": {"name": name, "language": {"code": lang}, "components": comps}}


def send_text(phone, body, path=None, urlopen=urllib.request.urlopen, timeout=20):
    """يرسل رسالة نصية عبر المزوّد المضبوط. يرجع True أو يرفع WaError برسالة آمنة (بدون المفتاح). ما في إعادة محاولة تلقائية (حتى ما تنرسل مرتين)."""
    prov = provider(path); cfg = load(path)
    if not prov: raise WaError("بوابة الواتساب غير مفعّلة على السيرفر (install-wa).")
    to = intl(phone)
    if not to: raise WaError("رقم الهاتف غير صالح.")
    text = str(body or "").strip()
    if not 1 <= len(text) <= 3500: raise WaError("طول الرسالة غير صالح.")
    if prov == "waha":
        sess = cfg.get("WAHA_SESSION") or "default"
        if not SESSION_RE.fullmatch(sess): raise WaError("اسم الجلسة غير صالح.")
        return _post(cfg["WAHA_BASE"].rstrip("/") + "/api/sendText", {"X-Api-Key": cfg["WAHA_API_KEY"]}, {"session": sess, "chatId": to + "@c.us", "text": text}, cfg["WAHA_API_KEY"], urlopen, timeout, (200, 201))
    if prov == "cloud":
        ok = lambda j: isinstance(j, dict) and isinstance(j.get("messages"), list) and bool(j["messages"]) and bool((j["messages"][0] or {}).get("id"))
        return _post("%s/%s/messages" % (CLOUD_GRAPH, cfg["WA_CLOUD_PHONE_ID"]), {"Authorization": "Bearer " + cfg["WA_CLOUD_TOKEN"]}, _cloud_payload(to, text, cfg), cfg["WA_CLOUD_TOKEN"], urlopen, timeout, (200,), CLOUD_ERR, ok)
    base = cfg.get("WHAPI_BASE") or BASE
    if not re.fullmatch(r"https://[a-z0-9.-]+", base): raise WaError("عنوان البوابة غير صالح.")
    return _post(base + "/messages/text", {"Authorization": "Bearer " + cfg["WHAPI_TOKEN"]}, {"to": to, "body": text}, cfg["WHAPI_TOKEN"], urlopen, timeout, (200,))
