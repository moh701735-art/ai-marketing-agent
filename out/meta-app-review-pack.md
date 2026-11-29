# حزمة مراجعة تطبيق فيسبوك (mnh09) — الحل النهائي لتسجيل دخول العملاء بفيسبوك

> مرجع أساسي: لوحة المطورين ← تطبيقك ← **App Review ← Permissions and Features**. تفاصيل Meta (الأسماء، الحدود، المتطلبات) تتغيّر؛ اللي مكتوب هنا مبني على وثائق Meta العامة وما هو مضمون القبول ولا المدة. تحقق من الأرقام الحية بالصفحة قبل التقديم.

## 0) الفكرة بسطرين
- **الحل المؤقت (أيام):** تضيف كل عميل **Tester** بالتطبيق. ما يحتاج حساب مطورين ولا يسوي تطبيق.
- **الحل النهائي:** تقديم **App Review** للصلاحيات الخمس + **Business Verification** + تحويل التطبيق إلى **Live**. بعدها أي عميل يضغط «سجّل بفيسبوك» مثل تيك توك (مرة وحدة بس، مو لكل عميل).

## 1) الحل المؤقت: إضافة عميل Tester (دقيقتان لكل عميل)
1. العميل يدزّ لك رابط حسابه بفيسبوك (مثل `facebook.com/اسمه` أو `profile.php?id=123456`). خذ الاسم المستعار (username) أو الرقم (id) من الرابط.
2. بموقع المطورين (`developers.facebook.com`) ← **My Apps** ← التطبيق **mnh09**.
3. القائمة اليمين: **App roles (الأدوار)** ← **Roles**.
4. زر **Add People (إضافة أشخاص)** ← اختر **Testers** ← اكتب اسم العميل أو الـusername أو الـid ← **Submit** ← تأكيد كلمة سر فيسبوك مالتك.
5. العميل يجيه إشعار بفيسبوك: يقبله، أو يفتح `developers.facebook.com/requests` وهو داخل بحسابه ويضغط **Accept**.
6. العميل يدخل الموقع ويضغط «سجّل بفيسبوك».
ملاحظات: بدون قبول الدعوة يظل يطلع «الميزة غير متوفرة». الحساب الإعلاني لازم يطابق عملة حساب الموقع (دينار/دولار) وغير مربوط بعميل ثاني وغير متوقف بسبب الدفع.

## 2) الحل النهائي: قائمة التحضير (قبل التقديم)
| البند | أين | الحالة |
|---|---|---|
| سياسة الخصوصية / الشروط / تعليمات حذف البيانات | Settings → Basic | تمت: `https://app.mohammedai.tech/privacy` `/terms` `/data-deletion` |
| أيقونة 1024×1024 حقيقية + الفئة + إيميل التواصل | Settings → Basic | تأكد إن الأيقونة مو صورة فاضية |
| App Domains = `mohammedai.tech` | Settings → Basic | تمت |
| ربط التطبيق بـ**Business Portfolio** (إدارة أعمال) مالتك | Settings → Basic → Business account | تحقق |
| **Business Verification** للـPortfolio (اسم الشركة القانوني، عنوان، رقم هاتف، مستند رسمي، تحقق بالإيميل/الهاتف) | Business Settings → Security Center | لازم قبل Advanced access |
| Data Use Checkup (يظهر سنوياً) | لوحة التطبيق | نفّذه إذا طلبه |
| مراجعة المتطلبات الحالية لـ**Advanced access** لـ`ads_management` / `ads_read` (Meta أعاد تسمية المستويات وغيّر حدود الاستدعاءات: تحقق بالصفحة) | App Review → Permissions and Features | تحقق |

## 3) الصلاحيات المطلوبة (اطلب فقط اللي نحتاجه: الزائد سبب رفض شائع)
`ads_management` · `ads_read` · `business_management` · `pages_show_list` · `pages_read_engagement`

### نصوص التبرير (الصقها بحقل «How will your app use this permission» لكل صلاحية)
**ads_read**
> Our web platform (https://app.mohammedai.tech) lets advertisers connect their own Meta ad accounts through Facebook Login and view their ad accounts, campaigns, spend and results in one dashboard. We call ads_read to list the ad accounts the user selected during login and read campaign status and insights (spend, results, cost per result) so the user can monitor performance. Data is shown only to the account owner.

**ads_management**
> After the advertiser connects their ad account, the platform lets them create and pause campaigns on their own ad account from our web form. Every launch shows a review card (objective, budget, targeting, destination) and requires an explicit confirmation click by the user. We call ads_management only to create campaigns, ad sets and ads that the user confirmed, and to pause campaigns at the user's request.

**business_management**
> Many of our users manage several ad accounts through Meta Business Portfolios. We use business_management to list the ad accounts and pages the user can access through their business portfolios (owned and client ad accounts) so the user can choose which ones to connect.

**pages_show_list**
> Campaigns promote a post of the user's Facebook Page (e.g. message ads to WhatsApp). We use pages_show_list to list the Pages the user manages so they can select the Page whose post will be promoted.

**pages_read_engagement**
> To create an ad from an existing Page post, we read the Page post (video/reel) the user selected, to verify it belongs to the selected Page and to read its basic engagement data. We do not read private messages.

## 4) فيديو الشرح (Screencast) — سيناريو مقترح (3 إلى 5 دقائق، صوت أو تعليق مكتوب بالإنكليزي)
اظهر **اسم الموقع بشريط العنوان** (app.mohammedai.tech) طول الفيديو.
1. الصفحة الرئيسية ← **تسجيل الدخول** ← لوحة التحكم.
2. زر **«سجّل بفيسبوك»** ← شاشة موافقة فيسبوك تظهر الصلاحيات (اترك الفيديو واقف عليها) ← **Continue**.
3. صفحة «ربط الحساب» تنتهي بـ«انربط N حساب إعلاني وM صفحة» ← ترجع للوحة وتظهر الحسابات المربوطة (**ads_read / business_management / pages_show_list**).
4. افتح حساب إعلاني ← بطاقة «حملات هذا الحساب» (الحالة والصرف والنتائج) (**ads_read**).
5. نموذج رفع الحملة ← اختيار الصفحة والمنشور ← **مراجعة الحملة** ← بطاقة المراجعة ← **تأكيد** ← الحملة تظهر بـAds Manager (**ads_management / pages_read_engagement**).
6. إيقاف الحملة من الموقع ثم إظهار حالتها (**ads_management**).
7. صفحة حذف البيانات (`/data-deletion`) وإزالة الربط.
تنبيه: اعرض بيانات حساب حقيقي لك (أخفِ أرقام حساسة). Meta تحتاج أن يشوف المراجع كل صلاحية مستعملة فعلاً.

## 5) تعليمات للمراجع (Test instructions)
اكتب:
> Open https://app.mohammedai.tech/login. Test account: <email> / <password> (a demo account created for review; it is read-only for launches until the reviewer connects an ad account). Click "Connect Facebook" and log in with the Facebook test user listed in App roles → Test users. Ad accounts and pages will be listed after login.
(أنشئ حساب موقع تجريبي بـ`ops/web-portal.py invite` أو من `/signup`، وأعطه عملة حساب الاختبار. لازم يقدر المراجع يدخل ويشوف الدورة كاملة؛ إذا يحتاج Meta مستخدم اختبار بحساب إعلاني، اتبع إرشادات Test Users بالصفحة.)

## 6) أسباب الرفض الشائعة (تجنبها)
- فيديو ما يوضح صلاحية معينة، أو ما يظهر الموقع الحقيقي.
- صلاحية مطلوبة وما نستعملها بالتدفق الظاهر.
- رابط الخصوصية/الحذف ما يفتح، أو التطبيق مو مربوط بـBusiness Portfolio موثّق.
- بيانات دخول المراجع ما تشتغل.
- حدود استدعاءات Marketing API أقل من المطلوب (تحقق من الرقم الحالي).

## 7) المدة
عادةً أيام إلى أسابيع، ويمكن يرجع بطلبات تعديل. الرفض ممكن؛ نعدّل ونعيد. بعد القبول: حوّل التطبيق إلى **Live** (المفتاح أعلى اللوحة «App Mode»)، وبعدها ينتهي شرط Tester.

## 8) بديل بدون تطبيق (مو مجرّب، يحتاج تجربة على عميل وحد)
العميل يشارك حسابه الإعلاني وصفحته مع إدارة الأعمال مالتك (Business Settings → Partners)، ونستعمل توكن System User مالك. لا يحتاج مراجعة لكنه يتطلب خطوات يدوية من العميل ولسا غير مؤكد أن Standard access يغطي أصول شريك. نجرّبه على عميل واحد قبل الاعتماد عليه.
