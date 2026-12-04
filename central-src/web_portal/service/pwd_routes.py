# -*- coding: utf-8 -*-
"""مسارات «نسيت كلمة السر» (v74). الرد محايد بكل الحالات؛ الرمز 6 أرقام عبر secrets؛ الهاش فقط يوصل القاعدة؛ حدود الطلب/المحاولات/الانتهاء بالقاعدة (هجرة 115)."""
import hashlib, re, secrets, sys, urllib.parse

from . import launch, pages, pwd_pages, security as sec

EMAIL_RE = re.compile(r"[^@\s]{1,64}@[^@\s]{1,60}\.[^@\s]{2,20}")


def log(m): sys.stderr.write(m + "\n"); sys.stderr.flush()


def code_hash(email, code): return hashlib.sha256(("pwdreset:%s:%s" % (email, code)).encode()).hexdigest()


def get(h, store, path):
    csrf, ck = h.csrf_cookie()
    if path == "/forgot": return h.send(200, pwd_pages.forgot_page(csrf), cookies=ck)
    if path == "/forgot/reset":                                              # رابط طوارئ من الأدمن (توكن لمرة وحدة) أو العودة لنفس الصفحة
        t = (urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query, max_num_fields=4).get("t") or [""])[0]
        try: ok = sec.valid_token(t) and store.pwd_reset_token_ok(sec.token_hash(t))
        except Exception as e: log("pwd_token_error %s" % type(e).__name__); return h.send(503, pages.message_page("خطأ مؤقت", "حاول بعد قليل."))
        if not ok: return h.send(400, pages.message_page("الرابط غير صالح", "الرابط انتهى أو انستعمل. اطلب رمز جديد من «نسيت كلمة السر؟»."))
        return h.send(200, pwd_pages.reset_page(csrf, t), cookies=ck)
    return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))


def post(h, store, path, f):
    csrf = h.cookies().get("csrf") or ""
    email = str(f.get("email", "")).strip().lower()[:120]
    if path == "/forgot":
        if not EMAIL_RE.fullmatch(email): return h.send(400, pwd_pages.forgot_page(csrf, email, "اكتب إيميلاً صالحاً."))
        code = "%06d" % secrets.randbelow(10 ** 6)
        try: store.pwd_reset_request(email, code, code_hash(email, code), sec.ip_hash(h.client_ip()))
        except Exception as e: log("pwd_request_error %s" % type(e).__name__); return h.send(503, pwd_pages.forgot_page(csrf, email, "خطأ مؤقت، حاول بعد قليل."))
        log("pwd_reset_requested")                                           # بدون إيميل ولا رمز بالسجل
        return h.send(200, pwd_pages.code_page(csrf, email))
    if path == "/forgot/verify":
        code = re.sub(r"\s", "", str(f.get("code", "")).translate(launch.AR_DIGITS))
        if not EMAIL_RE.fullmatch(email) or not re.fullmatch(r"[0-9]{6}", code): return h.send(400, pwd_pages.code_page(csrf, email, "اكتب الرمز: 6 أرقام."))
        tok = sec.new_token()
        try: ok = store.pwd_reset_verify(email, code_hash(email, code), sec.token_hash(tok))
        except Exception as e: log("pwd_verify_error %s" % type(e).__name__); return h.send(503, pwd_pages.code_page(csrf, email, "خطأ مؤقت، حاول بعد قليل."))
        if not ok: log("pwd_verify_refused"); return h.send(400, pwd_pages.code_page(csrf, email, "الرمز غلط أو منتهي. بعد 5 محاولات غلط اطلب رمز جديد."))
        return h.send(200, pwd_pages.reset_page(csrf, tok))
    if path == "/forgot/reset":
        tok = str(f.get("token", ""))
        if not sec.valid_token(tok): return h.send(400, pages.message_page("الرابط غير صالح", "الرابط انتهى أو انستعمل. اطلب رمز جديد من «نسيت كلمة السر؟»."))
        pwd, conf = str(f.get("password", ""))[:sec.MAX_PWD], str(f.get("confirm", ""))[:sec.MAX_PWD]
        problem = sec.password_problem(pwd, conf)
        if problem: return h.send(400, pwd_pages.reset_page(csrf, tok, problem))
        try: ok = store.pwd_reset_apply(sec.token_hash(tok), sec.hash_password(pwd))
        except Exception as e: log("pwd_apply_error %s" % type(e).__name__); return h.send(503, pwd_pages.reset_page(csrf, tok, "خطأ مؤقت، حاول بعد قليل."))
        if not ok: log("pwd_apply_refused"); return h.send(400, pages.message_page("الرابط انتهى", "انتهت صلاحية الرابط أو انستعمل. اطلب رمز جديد من «نسيت كلمة السر؟»."))
        log("pwd_reset_done")
        return h.send(200, pages.login_page(csrf, "", "انحفظت كلمة السر الجديدة. سجّل دخولك الآن."), cookies=["sid=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax"])
    return h.send(404, pages.message_page("غير موجود", "هذي الصفحة غير موجودة."))
