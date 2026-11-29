// قائمة الموقع: أرصدة المنصات الثلاث (فيسبوك/تيك توك/سناب) بقراءة حية بالطابور. textContent فقط، بلا HTML من السيرفر.
(function () {
  var box = document.querySelector('.mrows[data-read]');
  if (!box || !window.fetch) return;
  var rid = box.getAttribute('data-read'), tries = 0;
  if (!/^[0-9a-f-]{36}$/.test(rid)) return;
  function fill(res, fallback) {
    Array.prototype.forEach.call(box.querySelectorAll('.bv[data-p]'), function (el) { el.textContent = (res && res[el.getAttribute('data-p')]) || fallback; });
  }
  function poll() {
    tries++;
    fetch('/read/status?id=' + encodeURIComponent(rid), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      if (j.status === 'done') { fill(j.res, 'غير متاح'); return; }
      if (j.status === 'failed') { fill(null, 'غير متاح'); return; }
      if (tries < 30) setTimeout(poll, 1500); else fill(null, 'تأخر الرد');
    }).catch(function () { if (tries < 30) setTimeout(poll, 3000); else fill(null, 'غير متاح'); });
  }
  poll();
})();
