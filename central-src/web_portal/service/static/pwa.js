/* v71: تثبيت الموقع كتطبيق: يسجّل الـservice worker، ويعرض شريط «ثبّت التطبيق» (أندرويد/كروم: زر مباشر، آيفون: خطوات Safari)، ويختفي إذا كان مثبّت أو أغلقه المستخدم. textContent فقط. */
(function () {
  if ('serviceWorker' in navigator) { window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () {}); }); }
  var standalone = (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true;
  if (standalone) return;
  var KEY = 'pwa_dismissed', dismissed = false;
  try { dismissed = localStorage.getItem(KEY) === '1'; } catch (e) {}
  if (dismissed) return;
  var ua = navigator.userAgent || '', ios = /iPad|iPhone|iPod/.test(ua) && !window.MSStream, safari = /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS/.test(ua), evt = null, bar = null;
  function build(text, btnText, onBtn) {
    if (bar) return; bar = document.createElement('div'); bar.className = 'pwa-bar'; bar.setAttribute('role', 'region');
    var t = document.createElement('span'); t.textContent = text; bar.appendChild(t);
    if (btnText) { var b = document.createElement('button'); b.type = 'button'; b.textContent = btnText; b.addEventListener('click', onBtn); bar.appendChild(b); }
    var x = document.createElement('button'); x.type = 'button'; x.className = 'pwa-x'; x.setAttribute('aria-label', 'إغلاق'); x.textContent = '✕';
    x.addEventListener('click', function () { try { localStorage.setItem(KEY, '1'); } catch (e) {} bar.remove(); });
    bar.appendChild(x); document.body.appendChild(bar);
  }
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault(); evt = e;
    build('ثبّت الموقع كتطبيق على هاتفك للدخول السريع.', 'تثبيت', function () { if (!evt) return; evt.prompt(); evt.userChoice.then(function () { evt = null; if (bar) { bar.remove(); bar = null; } }); });
  });
  window.addEventListener('appinstalled', function () { if (bar) { bar.remove(); bar = null; } });
  if (ios && safari) window.addEventListener('load', function () { setTimeout(function () { build('لتثبيت التطبيق: اضغط زر المشاركة ⬆️ بالأسفل ثم «إضافة إلى الشاشة الرئيسية».'); }, 1500); });
})();
