# -*- coding: utf-8 -*-
"""صفحات «نسيت كلمة السر» (v74): إيميل ← رمز ← كلمة سر جديدة. كل نص متغيّر escape. الرد محايد: ما نقول أبداً إذا الإيميل مسجّل أو لا."""
from .pages import esc, msg, page


def _csrf(c): return "<input type=\"hidden\" name=\"csrf\" value=\"%s\">" % esc(c)


def forgot_page(csrf, email="", error=""):
    return page("نسيت كلمة السر", "<div class=\"c\"><h1>🔑 نسيت كلمة السر؟</h1><p class=\"m\">اكتب الإيميل اللي سجّلت بيه، ونرسل لك رمز من 6 أرقام لإيميلك. بعدها تحدد كلمة سر جديدة وتدخل الموقع.</p>%s"
                "<form method=\"post\" action=\"/forgot\" autocomplete=\"on\">%s<label>البريد الإلكتروني</label><input name=\"email\" type=\"email\" required maxlength=\"120\" value=\"%s\" autocomplete=\"username\" dir=\"ltr\"><button>أرسل الرمز</button></form>"
                "<p><a href=\"/login\">‹ رجوع لتسجيل الدخول</a></p></div>" % (msg("e", error), _csrf(csrf), esc(email)))


def code_page(csrf, email, error=""):
    return page("اكتب الرمز", "<div class=\"c\"><h1>📩 اكتب الرمز</h1><p class=\"m\">إذا هذا الإيميل مسجّل عندنا أرسلنا له رمز من 6 أرقام (يوصل خلال دقيقة تقريباً، شوف مجلد Spam/غير المرغوب فيه كمان). الرمز صالح 15 دقيقة.</p>%s"
                "<form method=\"post\" action=\"/forgot/verify\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"email\" value=\"%s\"><label>الرمز (6 أرقام)</label>"
                "<input name=\"code\" required inputmode=\"numeric\" pattern=\"[0-9٠-٩]{6}\" maxlength=\"6\" dir=\"ltr\" autocomplete=\"one-time-code\" style=\"letter-spacing:.4em;font-size:1.4rem;text-align:center\"><button>تأكيد الرمز</button></form>"
                "<form method=\"post\" action=\"/forgot\" style=\"margin-top:10px\">%s<input type=\"hidden\" name=\"email\" value=\"%s\"><button class=\"g\">ما وصل؟ أعد إرسال الرمز</button></form>"
                "<p class=\"m\">انتظر دقيقة قبل إعادة الإرسال. إذا ما وصلك شي بعد دقايق راسل الدعم من زر الواتساب.</p><p><a href=\"/login\">‹ رجوع لتسجيل الدخول</a></p></div>"
                % (msg("e", error), _csrf(csrf), esc(email), _csrf(csrf), esc(email)))


def reset_page(csrf, token, error=""):
    return page("كلمة سر جديدة", "<div class=\"c\"><h1>🔒 كلمة سر جديدة</h1><p class=\"m\">اختر كلمة سر جديدة: 6 خانات فأكثر، أرقام وحروف إنكليزية فقط، وفيها حرف ورقم (مثل gm2026x). بعد الحفظ تنقفل كل أجهزتك القديمة وتسجّل دخول بالجديدة.</p>%s"
                "<form method=\"post\" action=\"/forgot/reset\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"token\" value=\"%s\"><label>كلمة السر الجديدة</label>"
                "<input name=\"password\" type=\"password\" required minlength=\"6\" maxlength=\"64\" autocomplete=\"new-password\"><label>أعد كتابتها</label><input name=\"confirm\" type=\"password\" required minlength=\"6\" maxlength=\"64\" autocomplete=\"new-password\">"
                "<button>حفظ كلمة السر</button></form></div>" % (msg("e", error), _csrf(csrf), esc(token)))
