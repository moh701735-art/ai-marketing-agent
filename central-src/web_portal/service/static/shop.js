// المحل الرقمي: رفع صور الشعار/الأصناف (تصغير بالمتصفح أقصى 900px JPEG ≤ ~400KB) + إضافة صنف مع صورته بخطوة وحدة + تأكيد الحذف + زر الطباعة.
// CSP: سكربت من نفس الموقع فقط (بدون inline). بدون JS تشتغل كل النماذج عادي (الصورة تنرفع بعدها من القائمة).
(function () {
  var MAX = 400000, csrfEl = document.querySelector('input[name=csrf]');
  var csrf = csrfEl ? csrfEl.value : '', msg = document.getElementById('sh-msg');
  function say(t) { if (msg) msg.textContent = t; }
  function loadImg(f) { return new Promise(function (res, rej) { var i = new Image(); i.onload = function () { res(i); }; i.onerror = rej; i.src = URL.createObjectURL(f); }); }
  function toBlob(file) {
    return (window.createImageBitmap ? createImageBitmap(file) : loadImg(file)).then(function (img) {
      var w = img.width, h = img.height, m = Math.max(w, h), s = m > 900 ? 900 / m : 1, c = document.createElement('canvas');
      c.width = Math.round(w * s); c.height = Math.round(h * s);
      var x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height);
      return new Promise(function (res) { var q = 0.82; (function t() { c.toBlob(function (b) { if (b.size > MAX && q > 0.35) { q -= 0.12; t(); } else res(b); }, 'image/jpeg', q); })(); });
    });
  }
  function upload(shop, ref, file) {
    return toBlob(file).then(function (b) {
      if (b.size > 409000) throw new Error('big');
      return fetch('/shops/' + shop + '/img?ref=' + encodeURIComponent(ref), { method: 'POST', headers: { 'Content-Type': 'image/jpeg', 'X-CSRF': csrf }, body: b, credentials: 'same-origin' });
    }).then(function (r) { if (!r.ok) throw new Error('http'); });
  }
  document.addEventListener('change', function (e) {
    var inp = e.target;
    if (inp.dataset && inp.dataset.shop && inp.files && inp.files[0]) {
      say('جاري الرفع…');
      upload(inp.dataset.shop, inp.dataset.ref, inp.files[0]).then(function () { location.reload(); }).catch(function () { say('تعذّر رفع الصورة. جرّب صورة ثانية أو أصغر.'); });
    }
    if (inp.id === 'item-img') { var n = document.getElementById('item-img-n'); if (n) n.textContent = inp.files && inp.files[0] ? '✓ ' + inp.files[0].name : ''; }
  });
  var form = document.getElementById('item-form');
  if (form) form.addEventListener('submit', function (e) {
    var file = document.getElementById('item-img'); var has = file && file.files && file.files[0];
    if (!has || form.querySelector('[name=item_id]').value) return;      // بدون صورة أو تعديل: إرسال عادي
    e.preventDefault(); say('جاري الحفظ…');
    var body = new URLSearchParams(new FormData(form));
    fetch(form.action, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'X-Shop': '1' }, body: body.toString(), credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (j) { if (!j.ok) throw new Error(j.error || 'err'); return upload(form.dataset.shop, j.item_id, file.files[0]); })
      .then(function () { location.href = '/shops/' + form.dataset.shop + '?m=saved'; })
      .catch(function () { say('الصنف انحفظ أو فشل الحفظ. حدّث الصفحة وارفع الصورة من القائمة.'); });
  });
  document.addEventListener('submit', function (e) { var f = e.target; if (f.dataset && f.dataset.confirm === '1' && !window.confirm('متأكد من الحذف؟')) e.preventDefault(); });
  var pr = document.getElementById('pr'); if (pr) pr.addEventListener('click', function (e) { e.preventDefault(); window.print(); });
})();
