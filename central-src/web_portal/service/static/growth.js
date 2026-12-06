/* v84a: سكربت صفحات الفحص المجاني (same-origin، بدون inline): نسخ الرابط، طباعة/PDF، وقياس نقرات المشاركة بدون أي بيانات شخصية. */
(function () {
  var root = document.getElementById('gr'); if (!root) return;
  var csrf = root.getAttribute('data-csrf') || '';
  function ev(n) {
    try {
      var b = new URLSearchParams(); b.set('csrf', csrf); b.set('ev', n);
      if (navigator.sendBeacon) navigator.sendBeacon('/growth/ev', b);
      else fetch('/growth/ev', { method: 'POST', body: b, credentials: 'same-origin', keepalive: true });
    } catch (e) {}
  }
  function fallbackCopy(v, btn) {
    var i = document.createElement('input'); i.value = v; i.setAttribute('readonly', ''); i.style.position = 'fixed'; i.style.opacity = '0'; document.body.appendChild(i); i.select();
    try { document.execCommand('copy'); done(btn); } catch (e) {} document.body.removeChild(i);
  }
  function done(btn) { var t = btn.textContent; btn.textContent = '✅ اننسخ'; setTimeout(function () { btn.textContent = t; }, 1800); }
  document.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('[data-ev]') : null; if (t) ev(t.getAttribute('data-ev'));
    var c = e.target.closest ? e.target.closest('[data-copy]') : null;
    if (c) { var v = c.getAttribute('data-copy'); if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(v).then(function () { done(c); }, function () { fallbackCopy(v, c); }); else fallbackCopy(v, c); }
    var p = e.target.closest ? e.target.closest('[data-print]') : null; if (p) window.print();
  });
})();
