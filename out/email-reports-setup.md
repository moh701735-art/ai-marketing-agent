# تقارير الإيميل المجانية — إعداد السيرفر (مرة وحدة)

1. **مزوّد SMTP مجاني** (واحد منهم):
   - Brevo: 300 إيميل/يوم مجاناً (الأنسب). Host `smtp-relay.brevo.com`، Port `587`.
   - Resend: 100/يوم، 3000/شهر. Host `smtp.resend.com`، Port `587`، User `resend`.
   - Gmail بكلمة سر تطبيق: ~500/يوم (توصيله أضعف).
2. **دومين المرسِل**: فعّل SPF وDKIM من لوحة المزوّد وأضف سجلات DNS (مثل `reports@mohammedai.tech`). بدونها الرسائل تروح سبام.
3. على السيرفر (كلمة السر بسؤال مخفي، لا تلصقها بالشات):
   `cd /opt/central && python3 ops/web-portal.py install-mail --host HOST --port 587 --user USER --sender reports@mohammedai.tech`
4. جرّب: `python3 ops/web-portal.py mail-test --to إيميلك` ثم `mail-status`.
5. بعد لصق `p305s` و`install`: العميل يفتح الموقع ← «التقارير على الإيميل» ← فعّل واختار الساعة.

ملاحظة: عدد العملاء المفعّلين + التنبيهات يوميا لازم يبقى تحت حد المزوّد المجاني.
