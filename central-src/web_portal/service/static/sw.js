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
