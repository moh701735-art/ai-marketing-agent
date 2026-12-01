# -*- coding: utf-8 -*-
"""بوابة إرسال واتساب (v54). مزوّدان، الإعدادات بملف السيرفر wa.env (600) فقط، يقرأها العامل وقت الإرسال (بدون إعادة تشغيل)، والمفاتيح ما تطلع بأي رسالة خطأ:
  WAHA (مفتوح المصدر/مجاني، ربط QR؛ كان مستعمل بنظام n8n القديم): WA_PROVIDER=waha  WAHA_BASE=https://…  WAHA_API_KEY=…  [WAHA_SESSION=default]
     POST {WAHA_BASE}/api/sendText  هيدر X-Api-Key  جسم {session, chatId: 9647…@c.us, text}
  Whapi.Cloud (مدفوع): WHAPI_TOKEN=…  [WHAPI_BASE=https://gate.whapi.cloud]   POST {BASE}/messages/text  Bearer
بدون WA_PROVIDER: يُختار المزوّد المضبوط (WAHA إذا مفتاحه موجود، وإلا Whapi)."""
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


def provider(path=None):
    """المزوّد المضبوط فعلاً ('waha' | 'whapi' | None)."""
    c = load(path); want = (c.get("WA_PROVIDER") or "").lower()
    waha = bool(TOK_RE.fullmatch(c.get("WAHA_API_KEY", "")) and WAHA_BASE_RE.fullmatch(c.get("WAHA_BASE", "").rstrip("/")))
    whapi = bool(TOK_RE.fullmatch(c.get("WHAPI_TOKEN", "")))
    if want == "waha": return "waha" if waha else None
    if want == "whapi": return "whapi" if whapi else None
    return "waha" if waha else "whapi" if whapi else None


def configured(path=None): return provider(path) is not None


def intl(phone):
    """07xxxxxxxxx → 9647xxxxxxxxx (أرقام فقط). غير عراقي/غلط = None."""
    p = re.sub(r"\D", "", str(phone or ""))
    return "964" + p[1:] if re.fullmatch(r"07[3-9][0-9]{8}", p) else None


def _post(url, headers, payload, secret, urlopen, timeout, ok_status):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={**headers, "Content-Type": "application/json", "Accept": "application/json"})
    safe = lambda m: str(m).replace(secret, "***")[:200]
    try:
        with urlopen(req, timeout=timeout) as r: st, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read() or b"{}"); msg = ((j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else None) or (j.get("message") if isinstance(j.get("message"), str) else "") or ""
        except Exception: msg = ""
        raise WaError("البوابة رفضت (http %s) %s" % (e.code, safe(msg)))
    except Exception as e: raise WaError("تعذّر الاتصال بالبوابة: %s" % safe(type(e).__name__))
    try: j = json.loads(raw or b"{}")
    except Exception: j = {}
    bad = isinstance(j, dict) and (j.get("error") or j.get("sent") is False or (isinstance(j.get("statusCode"), int) and j["statusCode"] >= 400))
    if st not in ok_status or bad: raise WaError("البوابة ما أكدت الإرسال (http %s) %s" % (st, safe(json.dumps(j.get("error") or j.get("message"), ensure_ascii=False) if isinstance(j, dict) else "")))
    return True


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
    base = cfg.get("WHAPI_BASE") or BASE
    if not re.fullmatch(r"https://[a-z0-9.-]+", base): raise WaError("عنوان البوابة غير صالح.")
    return _post(base + "/messages/text", {"Authorization": "Bearer " + cfg["WHAPI_TOKEN"]}, {"to": to, "body": text}, cfg["WHAPI_TOKEN"], urlopen, timeout, (200,))
