/* v71: service worker «آمن»: ما يخزّن أي صفحة أو بيانات مستخدم (مالية/حساسة). فقط صفحة «لا يوجد اتصال» ثابتة تظهر لما ينقطع الإنترنت؛ كل شي ثاني من الشبكة مباشرة. */
var V = 'offline-v1';
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(V).then(function (c) { return c.add(new Request('/offline', { cache: 'reload', credentials: 'omit' })); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k !== V; }).map(function (k) { return caches.delete(k); })); }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var r = e.request;
  if (r.mode !== 'navigate' || r.method !== 'GET') return;      /* غير التنقّل (POST، fetch، صور…) ما نلمسه */
  e.respondWith(fetch(r).catch(function () { return caches.match('/offline').then(function (m) { return m || Response.error(); }); }));
});
/* v139: إشعارات الدفع من الموظف الذكي. الحمولة نص قصير فقط (عنوان + نص + رابط داخلي)؛ الضغط يفتح المحادثة. */
self.addEventListener('push', function (e) {
  var d = {}; try { d = e.data ? e.data.json() : {}; } catch (x) {}
  var title = String(d.title || 'الموظف الذكي').slice(0, 80), body = String(d.body || '').slice(0, 220), url = (typeof d.url === 'string' && d.url.charAt(0) === '/') ? d.url : '/#assistant';
  e.waitUntil(self.registration.showNotification(title, { body: body, icon: '/icons/apple-touch-icon.png', badge: '/icons/apple-touch-icon.png', lang: 'ar', dir: 'rtl', tag: 'emp-' + String(d.tag || 'msg'), renotify: true, data: { url: url } }));
});
self.addEventListener('notificationclick', function (e) {
  e.notification.close(); var url = (e.notification.data && e.notification.data.url) || '/#assistant';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (cs) {
    for (var i = 0; i < cs.length; i++) { if ('focus' in cs[i]) { cs[i].navigate(url).catch(function () {}); return cs[i].focus(); } }
    return self.clients.openWindow(url);
  }));
});
