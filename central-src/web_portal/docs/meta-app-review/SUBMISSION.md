# Meta App Review — نصوص التقديم (انسخها كما هي بحقول Meta)
التطبيق: **mnh09** · الموقع: https://app.mohammedai.tech · الصلاحيات المطلوبة (Advanced access): `ads_management`, `ads_read`, `business_management`, `pages_show_list`, `pages_read_engagement`

## App description (عام)
Our web platform lets small businesses in Iraq connect their own Facebook/Instagram advertising accounts and Pages, view campaign statistics, and create, pause or resume ad campaigns only on their explicit request and confirmation. Each business sees only its own accounts. We never sell or share data. Privacy: https://app.mohammedai.tech/privacy · Terms: https://app.mohammedai.tech/terms · Data deletion: https://app.mohammedai.tech/data-deletion

## Per-permission use case (الصق كل فقرة بخانتها)
**pages_show_list** — After the user logs in with Facebook, we list the Pages they manage so they can choose which Page ads will run from. Without it the user cannot pick a Page and cannot create ads.

**pages_read_engagement** — We read the user's chosen Page (name, id, linked Instagram business account) and the Page post the user selects as the ad creative, to show a preview and validate that the post belongs to the selected Page before creating an ad. We never post on the user's behalf.

**ads_read** — We read the user's ad accounts (name, currency, status) and campaign insights (spend, results, cost per result) to show the dashboard "My campaigns" page and to run the spend guard that pauses a campaign when it spends without results.

**ads_management** — When the user reviews and confirms a campaign card, we create the campaign/ad set/ad in the user's own ad account (a WhatsApp-messages, traffic, engagement or awareness campaign), and we pause or resume campaigns when the user presses Pause/Resume (or automatically pause when the user-enabled spend guard threshold is hit). Every launch requires an explicit confirmation step with budget caps.

**business_management** — Users who own their ad accounts through a Business Portfolio need this permission so we can list those Business-owned ad accounts and Pages and let the user select which ones to connect. We only read the assets the user explicitly grants in the Facebook consent dialog.

## Data handling (Data Use Checkup)
Access tokens are stored server-side in an encrypted secrets store, never shown in the UI. Data is used only to display the user's accounts/campaigns and to act on their request. Users can disconnect and request deletion at any time (https://app.mohammedai.tech/data-deletion). No data is shared with third parties other than the platforms themselves.

## Platform / settings to fill
Category: Business and pages · Contact email: (your email) · Privacy Policy URL, Terms URL, User data deletion URL: the three links above · App domains: `app.mohammedai.tech` · Valid OAuth redirect URI: `https://app.mohammedai.tech/facebook/callback`
