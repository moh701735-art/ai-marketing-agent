/* v139: إشعارات الهاتف من الموظف الذكي (Web Push). تظهر دعوة صغيرة فقط داخل الحساب (لما توجد المحادثة) وبعد ضغط المستخدم؛ الإذن ما يُطلب تلقائياً.
   آيفون: يشتغل فقط بعد «إضافة إلى الشاشة الرئيسية» (يعالجها شريط التثبيت). textContent فقط، سكربت خارجي (CSP). */
(function () {
  if (!document.getElementById('assistant') || !('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window) || !window.fetch) return;
  var csrfEl = document.querySelector('#assistant form.send input[name=csrf]'), KEY = 'push_dismissed', bar = null;
  if (!csrfEl) return;
  function b2u(s) { var p = '='.repeat((4 - s.length % 4) % 4), b = (s + p).replace(/-/g, '+').replace(/_/g, '/'), r = atob(b), o = new Uint8Array(r.length); for (var i = 0; i < r.length; i++) o[i] = r.charCodeAt(i); return o; }
  function save(sub) {
    var j = sub.toJSON(), k = j.keys || {};
    return fetch('/push/sub', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'X-Chat': '1' }, body: new URLSearchParams({ csrf: csrfEl.value, endpoint: j.endpoint || '', p256dh: k.p256dh || '', auth: k.auth || '' }).toString() }).then(function (r) { return r.ok; });
  }
  function subscribe() {
    return fetch('/push/key', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || !j.key) return false;
      return navigator.serviceWorker.ready.then(function (reg) {
        return reg.pushManager.getSubscription().then(function (s) { return s || reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b2u(j.key) }); });
      }).then(save);
    }).catch(function () { return false; });
  }
  function done() { if (bar) { bar.remove(); bar = null; } }
  function ask() {
    Notification.requestPermission().then(function (p) { if (p === 'granted') subscribe().then(done); else done(); });
  }
  function build() {
    if (bar) return; bar = document.createElement('div'); bar.className = 'pwa-bar'; bar.style.bottom = 'auto'; bar.style.top = 'calc(10px + env(safe-area-inset-top,0px))'; bar.setAttribute('role', 'region');
    var t = document.createElement('span'); t.textContent = '🔔 فعّل إشعارات الهاتف حتى ينبّهك الموظف الذكي فوراً (رصيد قليل، إيقاف حملة، رسالة منه).'; bar.appendChild(t);
    var b = document.createElement('button'); b.type = 'button'; b.textContent = 'تفعيل'; b.addEventListener('click', ask); bar.appendChild(b);
    var x = document.createElement('button'); x.type = 'button'; x.className = 'pwa-x'; x.setAttribute('aria-label', 'إغلاق'); x.textContent = '✕';
    x.addEventListener('click', function () { try { localStorage.setItem(KEY, '1'); } catch (e) {} done(); });
    bar.appendChild(x); document.body.appendChild(bar);
  }
  window.addEventListener('load', function () {
    if (Notification.permission === 'granted') { subscribe(); return; }      /* مسموح من قبل: نجدد الاشتراك بهدوء (جهاز جديد/انتهى) */
    if (Notification.permission !== 'default') return;
    var d = false; try { d = localStorage.getItem(KEY) === '1'; } catch (e) {}
    if (!d) setTimeout(build, 2500);
  });
})();
