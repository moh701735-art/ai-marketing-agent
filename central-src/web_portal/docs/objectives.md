# أهداف الحملات الموحّدة (v48)

المصدر الوحيد للحقيقة: `service/objectives.py` (`CAPS` = مصفوفة القدرات). كل هدف موحد يُترجم لمفتاح الهدف الداخلي لكل منصة
(نفس المفاتيح اللي تقبلها `launch.build_plan / build_meta_plan / build_snap_plan`)، والمسار ما تغيّر:
`المستخدم ← النموذج ← فحص الهدف (objectives.resolve) ← بناء الخطة والتحقق ← بطاقة المراجعة ← تأكيد ← إجراء ← عامل ← Broker ← المنصة ← قراءة راجعة ← الحالة النهائية`.

## الحالات
`ready` يعمل · `limited` يعمل بتحذير صريح · `hidden` مبني لكن غير مختبر حياً (مخفي عن العملاء حتى `objectives-enable`) · `unsupported` غير مدعوم (يظهر معطّلاً بسبب، ويُرفض بالخادم دون إرسال أي شيء للمنصة).

## المصفوفة (مبنية على الكود والـBroker الموجودين، مو من الذاكرة)
| الهدف | تيك توك | فيسبوك/إنستغرام | سناب شات |
|---|---|---|---|
| 💬 رسائل | ready (LEAD_GENERATION + رسائل واتساب، تحسين CONVERSATION/MESSAGE) | ready (WhatsApp، launch_whatsapp) | غير مدعوم |
| 🌐 زيارات | ready (TRAFFIC/CLICK + رابط) | ready (OUTCOME_TRAFFIC/LINK_CLICKS) | ready (SWIPES) |
| 🛒 مبيعات | **limited**: WEB_CONVERSIONS/CONVERT/BUTTON، يحسّن على ضغطة الزر وليس شراء فعلي (البكسل والرابط ما ينرسلون) | غير مدعوم (يحتاج بكسل/Dataset) | غير مدعوم (PIXEL_PURCHASE يرفضه سناب E3017 بدون أحداث Purchase) |
| 👥 عملاء محتملون | ready (LEAD_GENERATION، صفحة Instant) | غير مدعوم (Lead Form غير مبني) | غير مدعوم |
| 👁️ مشاهدات | **hidden** (p287: VIDEO_VIEWS/ENGAGED_VIEW من التوثيق، غير مجرّب حياً) | غير مدعوم (هدف «تفاعل» الحالي = تفاعل المنشور وليس مشاهدات) | ready (VIDEO_VIEWS، مسودة متوقفة) |
| 📈 تحويلات | غير مدعوم (يحتاج بكسل + حدث + رابط، لا أمر Broker لقراءة البكسل) | غير مدعوم | غير مدعوم |
| 🎥 لايف | غير مدعوم (لا قيم API مثبتة؛ الفحص لقى فقط أهداف تحسين مثل MT_LIVE_FOLLOW) | غير مدعوم | غير مدعوم |
| 📣 وعي (إضافي) | غير مدعوم | ready (OUTCOME_AWARENESS/REACH) | غير مدعوم |
| 👍 تفاعل (إضافي) | غير مدعوم | ready (OUTCOME_ENGAGEMENT/POST_ENGAGEMENT) | غير مدعوم |

«وعي» و«تفاعل» أضيفا كهدفين موحدين إضافيين حتى ما نحذف أهداف فيسبوك الشغّالة.

## ما يحتاج credentials/وصول API أو اختبار حي
- تفعيل أي خلية غير مدعومة = سطر بالكتالوج + باتش Broker مستقل + اختبار حي بحساب حقيقي: فيسبوك ليدز (Lead Form + صلاحيات الصفحة)، مبيعات/تحويلات (بكسل/Dataset + حدث)، لايف (حملة مرجعية يدوية لقراءة القيم).
- تيك توك «مشاهدات»: رفعة صغيرة تجريبية أولاً ثم `ops/web-portal.py objectives-enable --platform tiktok --objective video_views`.
- هذا الإصدار لم يتصل بأي منصة من بيئة التطوير: كل الاختبارات وحدات/تكامل بالمحاكاة.

## التنفيذ
`objectives.resolve(platform, objective)` ← (خلية، هدف موحد، خطأ) بدون fallback. المفاتيح القديمة (`whatsapp`, `trf`, …) تُقبل وتتحول لهدف موحد (توافق رجوعي).
بطاقة المراجعة تعرض «الهدف: 💬 رسائل» + «هذا الهدف سيتحوّل إلى إعدادات <المنصة> المناسبة»، مع تحذير الهدف إن وُجد. تفاصيل المنصة (platform_objective/optimization/event) تظهر بصفحة `/admin` فقط.
القاعدة: الهجرة `101_web_objectives.sql` تضيف أعمدة `obj_unified/obj_platform/obj_optimization/obj_event` (nullable) على `web.actions` ودالتين (`web.action_tag_objective`, `web.objective_usage` للمدير فقط). الإجراءات القديمة تبقى كما هي.
القراءة الراجعة: `web_actions.verify_readback` — بدون قراءة من المنصة تظهر «تم إرسال الطلب ولكن لم نتمكن من التحقق من الحملة» ويُسجَّل `verified=false`.
