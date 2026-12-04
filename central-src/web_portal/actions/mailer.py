# -*- coding: utf-8 -*-
"""مرسِل الإيميل (v74): SMTP بـstdlib فقط. الإعدادات بملف السيرفر mail.env (600) يقرأه العامل وقت الإرسال (بدون إعادة تشغيل)، وكلمة SMTP ما تنطبع ولا تدخل أي سجل.
  SMTP_HOST=smtp.gmail.com  SMTP_PORT=587 (STARTTLS) أو 465 (SSL)  SMTP_USER=...  SMTP_PASS=...  SMTP_FROM=عنوان المرسِل  [SMTP_FROM_NAME=اسم العرض]
أي مزوّد SMTP يشتغل (Gmail بكلمة سر تطبيق، Brevo، Resend، Zoho...)."""
import os, re, smtplib, ssl
from email.header import Header
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

ENV_PATH = os.environ.get("WEB_MAIL_ENV", "/opt/central/web_portal/mail.env")
HOST_RE = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,200}\.[A-Za-z]{2,20}")
NAME_RE = re.compile(r"[^\x00-\x1f\x7f<>\"]{1,60}")


class MailError(RuntimeError): pass


def load(path=None):
    d = {}
    try:
        with open(path or ENV_PATH, encoding="utf-8") as f:
            for l in f.read().splitlines():
                if "=" in l and not l.startswith("#"): k, v = l.split("=", 1); d[k.strip()] = v.strip()
    except OSError: pass
    return d


def valid(c):
    """(ok, سبب). نفحص الإعدادات قبل أي اتصال."""
    if not HOST_RE.fullmatch(c.get("SMTP_HOST", "")): return False, "SMTP_HOST غير صالح"
    if not (c.get("SMTP_PORT", "").isdigit() and 1 <= int(c["SMTP_PORT"]) <= 65535): return False, "SMTP_PORT غير صالح"
    if not EMAIL_RE.fullmatch(c.get("SMTP_FROM", "")): return False, "SMTP_FROM غير صالح"
    if c.get("SMTP_USER") and not c.get("SMTP_PASS"): return False, "SMTP_PASS ناقص"
    if c.get("SMTP_FROM_NAME") and not NAME_RE.fullmatch(c["SMTP_FROM_NAME"]): return False, "SMTP_FROM_NAME غير صالح"
    return True, ""


def configured(path=None): return valid(load(path))[0]


def build(to, subject, body, c):
    """رسالة UTF-8 نص عادي (RTL يعتمد على قارئ الإيميل)."""
    if not EMAIL_RE.fullmatch(str(to or "")): raise MailError("إيميل المستلم غير صالح.")
    text = str(body or "").strip()
    if not 1 <= len(text) <= 5000 or not 1 <= len(str(subject or "")) <= 120: raise MailError("طول الرسالة غير صالح.")
    m = EmailMessage(); dom = c["SMTP_FROM"].split("@", 1)[1]
    m["From"] = formataddr((str(Header(c.get("SMTP_FROM_NAME") or "", "utf-8")) if c.get("SMTP_FROM_NAME") else "", c["SMTP_FROM"]))
    m["To"] = to; m["Subject"] = str(subject); m["Date"] = formatdate(localtime=False); m["Message-ID"] = make_msgid(domain=dom)
    m["Auto-Submitted"] = "auto-generated"
    m.set_content(text, charset="utf-8")
    return m


def send_mail(to, subject, body, path=None, smtp_cls=smtplib.SMTP, smtp_ssl_cls=smtplib.SMTP_SSL, timeout=20):
    """يرسل إيميل. يرجع True أو يرفع MailError برسالة آمنة (بدون كلمة السر). بدون إعادة محاولة تلقائية."""
    c = load(path); ok, why = valid(c)
    if not ok: raise MailError("إعدادات الإيميل غير مكتملة (%s). شغّل install-mail." % why)
    msg = build(to, subject, body, c); port = int(c["SMTP_PORT"]); secret = c.get("SMTP_PASS", "")
    safe = lambda e: str(e).replace(secret, "***")[:160] if secret else str(e)[:160]
    try:
        ctx = ssl.create_default_context()
        if port == 465: srv = smtp_ssl_cls(c["SMTP_HOST"], port, timeout=timeout, context=ctx)
        else: srv = smtp_cls(c["SMTP_HOST"], port, timeout=timeout)
        with srv as s:
            if port != 465: s.ehlo(); s.starttls(context=ctx); s.ehlo()
            if c.get("SMTP_USER"): s.login(c["SMTP_USER"], secret)
            refused = s.send_message(msg)
        if refused: raise MailError("المزوّد رفض المستلم.")
    except MailError: raise
    except smtplib.SMTPAuthenticationError: raise MailError("المزوّد رفض اسم المستخدم/كلمة السر (SMTP). راجع install-mail.")
    except smtplib.SMTPRecipientsRefused: raise MailError("المزوّد رفض إيميل المستلم.")
    except (smtplib.SMTPException, OSError) as e: raise MailError("تعذّر الإرسال: %s %s" % (type(e).__name__, safe(e)))
    return True


def reset_text(code):
    return ("رمز استعادة كلمة السر لحسابك بالموقع:\n\n        %s\n\nالرمز صالح 15 دقيقة. إذا ما طلبته أنت تجاهل هذي الرسالة وحسابك يبقى آمن.\nلا تشارك الرمز مع أي شخص." % code)


NOTICE_TEXT = "تم تغيير كلمة السر لحسابك بالموقع. إذا ما كنت أنت اللي غيّرها، تواصل معنا فوراً."
RESET_SUBJECT = "رمز استعادة كلمة السر"
NOTICE_SUBJECT = "تم تغيير كلمة سر حسابك"
