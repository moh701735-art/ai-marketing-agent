# -*- coding: utf-8 -*-
"""بوابة إرسال واتساب (v54). الافتراضي Whapi.Cloud: POST {BASE}/messages/text بتوكن Bearer. التوكن بملف السيرفر wa.env (600) فقط:
  WHAPI_TOKEN=...   (اختياري: WHAPI_BASE=https://gate.whapi.cloud)
يقرأه العامل وقت الإرسال (ما يحتاج إعادة تشغيل). ما نطبع التوكن بأي رسالة خطأ. الاستبدال بمزوّد ثاني = تغيير send_text فقط."""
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


def configured(path=None): return bool(re.fullmatch(r"[A-Za-z0-9_.~-]{16,200}", load(path).get("WHAPI_TOKEN", "")))


def intl(phone):
    """07xxxxxxxxx → 9647xxxxxxxxx (أرقام فقط). غير عراقي/غلط = None."""
    p = re.sub(r"\D", "", str(phone or ""))
    return "964" + p[1:] if re.fullmatch(r"07[3-9][0-9]{8}", p) else None


def send_text(phone, body, path=None, urlopen=urllib.request.urlopen, timeout=20):
    """يرسل رسالة نصية. يرجع True أو يرفع WaError برسالة آمنة (بدون التوكن). ما في إعادة محاولة تلقائية (حتى ما تنرسل مرتين)."""
    cfg = load(path); tok = cfg.get("WHAPI_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_.~-]{16,200}", tok): raise WaError("بوابة الواتساب غير مفعّلة على السيرفر (install-wa).")
    to = intl(phone)
    if not to: raise WaError("رقم الهاتف غير صالح.")
    text = str(body or "").strip()
    if not 1 <= len(text) <= 3500: raise WaError("طول الرسالة غير صالح.")
    base = cfg.get("WHAPI_BASE") or BASE
    if not re.fullmatch(r"https://[a-z0-9.-]+", base): raise WaError("عنوان البوابة غير صالح.")
    req = urllib.request.Request(base + "/messages/text", data=json.dumps({"to": to, "body": text}).encode("utf-8"), method="POST",
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "Accept": "application/json"})
    safe = lambda m: str(m).replace(tok, "***")[:200]
    try:
        with urlopen(req, timeout=timeout) as r: st, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        try: msg = (json.loads(e.read() or b"{}").get("error") or {}).get("message") or ""
        except Exception: msg = ""
        raise WaError("البوابة رفضت (http %s) %s" % (e.code, safe(msg)))
    except Exception as e: raise WaError("تعذّر الاتصال بالبوابة: %s" % safe(type(e).__name__))
    try: j = json.loads(raw or b"{}")
    except Exception: j = {}
    if st != 200 or (isinstance(j, dict) and (j.get("error") or j.get("sent") is False)): raise WaError("البوابة ما أكدت الإرسال (http %s) %s" % (st, safe(json.dumps(j.get("error"), ensure_ascii=False) if isinstance(j, dict) else "")))
    return True
