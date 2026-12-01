// رفع صور صفحة الهبوط: تصغير بالمتصفح (أقصى 1280px، JPEG) ثم POST خام لـ/pages/<id>/image?idx=N (هيدر X-CSRF). CSP: سكربت من نفس الموقع فقط.
(function () {
  var box = document.getElementById('lp-up'); if (!box) return;
  var page = box.dataset.page, csrf = box.dataset.csrf, msg = document.getElementById('lp-msg');
  function say(t) { if (msg) msg.textContent = t; }
  function loadImg(f) { return new Promise(function (res, rej) { var i = new Image(); i.onload = function () { res(i); }; i.onerror = rej; i.src = URL.createObjectURL(f); }); }
  function toBlob(file) {
    return (window.createImageBitmap ? createImageBitmap(file) : loadImg(file)).then(function (img) {
      var w = img.width, h = img.height, m = Math.max(w, h), s = m > 1280 ? 1280 / m : 1, c = document.createElement('canvas');
      c.width = Math.round(w * s); c.height = Math.round(h * s);
      var x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height);
      return new Promise(function (res) { var q = 0.85; (function t() { c.toBlob(function (b) { if (b.size > 1000000 && q > 0.4) { q -= 0.15; t(); } else res(b); }, 'image/jpeg', q); })(); });
    });
  }
  box.addEventListener('change', function (e) {
    var inp = e.target; if (!inp.dataset.lpIdx || !inp.files || !inp.files[0]) return;
    say('جاري الرفع…');
    toBlob(inp.files[0]).then(function (b) {
      if (b.size > 1048000) throw new Error('big');
      return fetch('/pages/' + page + '/image?idx=' + inp.dataset.lpIdx, { method: 'POST', headers: { 'Content-Type': 'image/jpeg', 'X-CSRF': csrf }, body: b, credentials: 'same-origin' });
    }).then(function (r) { if (!r.ok) throw new Error('http'); location.reload(); }).catch(function () { say('تعذّر رفع الصورة. جرّب صورة ثانية.'); });
  });
})();
