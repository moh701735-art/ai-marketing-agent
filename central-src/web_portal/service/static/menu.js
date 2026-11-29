// قائمة الموقع: يعرض أرصدة حسابات تيك توك (قراءة حية بالطابور). textContent فقط، بلا HTML من السيرفر.
(function () {
  var rows = document.querySelectorAll('.mrow[data-read]');
  if (!rows.length || !window.fetch) return;
  Array.prototype.forEach.call(rows, function (row) {
    var rid = row.getAttribute('data-read'), out = row.querySelector('.bv'), tries = 0;
    if (!out || !/^[0-9a-f-]{36}$/.test(rid)) return;
    function poll() {
      tries++;
      fetch('/read/status?id=' + encodeURIComponent(rid) + '&b=1', {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
        if (j.status === 'done') { out.textContent = j.text || 'غير متاح'; return; }
        if (j.status === 'failed') { out.textContent = 'غير متاح'; out.title = (j.message || '').slice(0, 120); return; }
        if (tries < 25) setTimeout(poll, 1500); else out.textContent = 'تأخر الرد';
      }).catch(function () { if (tries < 25) setTimeout(poll, 3000); else out.textContent = 'غير متاح'; });
    }
    if (out.getAttribute('data-done') !== '1') poll();
  });
})();
