/* صفحة الحساب: قراءة حملات الحساب من تيك توك بدون إعادة تحميل (ما نمسح اللي كتبه المستخدم بنموذج الرفع). سكربت خارجي من نفس الدومين (CSP: script-src 'self')، بدون inline. */
(function () {
  var box = document.getElementById('camps');
  if (!box || box.getAttribute('data-state') !== 'pending' || !window.fetch) return;
  var id = box.getAttribute('data-read'), t0 = Date.now();
  if (!/^[0-9a-f-]{36}$/.test(id || '')) return;
  function poll(n) {
    if (Date.now() - t0 > 90000) { box.querySelector('.rd') && (box.querySelector('.rd').textContent = 'تأخرت القراءة. حدّث الصفحة وحاول من جديد.'); return; }
    fetch('/read/status?id=' + encodeURIComponent(id) + '&a=' + encodeURIComponent(box.getAttribute('data-acct') || ''), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) {
      if (r.status === 401) { location.href = '/login'; return null; }
      return r.ok ? r.json() : null;
    }).then(function (j) {
      if (j && j.html && (j.status === 'done' || j.status === 'failed')) { var d = document.createElement('div'); d.innerHTML = j.html; if (d.firstChild) box.replaceWith(d.firstChild); return; }
      setTimeout(function () { poll(n + 1); }, n < 5 ? 700 : 1500);
    }).catch(function () { setTimeout(function () { poll(n + 1); }, 2000); });
  }
  poll(0);
})();
