/* صفحة الحساب: قراءة حية من تيك توك (حملات الحساب + صفحات الهبوط) بدون إعادة تحميل، وما نمسح اللي كتبه المستخدم بنموذج الرفع. سكربت خارجي من نفس الدومين (CSP: script-src 'self')، بدون inline. */
(function () {
  if (!window.fetch) return;
  var boxes = document.querySelectorAll('[data-read][data-state="pending"]');
  Array.prototype.forEach.call(boxes, function (box) {
    var id = box.getAttribute('data-read') || '', t0 = Date.now();
    if (!/^[0-9a-f-]{36}$/.test(id)) return;
    function poll(n) {
      if (Date.now() - t0 > 90000) { var r = box.querySelector('.rd, .m'); if (r) r.textContent = 'تأخرت القراءة. حدّث الصفحة وحاول من جديد.'; return; }
      fetch('/read/status?id=' + encodeURIComponent(id) + '&a=' + encodeURIComponent(box.getAttribute('data-acct') || ''), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) {
        if (r.status === 401) { location.href = '/login'; return null; }
        return r.ok ? r.json() : null;
      }).then(function (j) {
        if (j && j.html && (j.status === 'done' || j.status === 'failed')) { var d = document.createElement('div'); d.innerHTML = j.html; if (d.firstChild) box.replaceWith(d.firstChild); return; }
        setTimeout(function () { poll(n + 1); }, n < 5 ? 700 : 1500);
      }).catch(function () { setTimeout(function () { poll(n + 1); }, 2000); });
    }
    poll(0);
  });
})();

/* بحث اهتمامات تيك توك بالنموذج: ابحث → نتائج من تيك توك (textContent فقط) → اختر حتى 50 → تنرسل كحقول interest_pick (السيرفر يقبل فقط اللي ظهر بنتائج بحثك). */
(function () {
  var q = document.getElementById('iq'), btn = document.getElementById('ib'), res = document.getElementById('ires'), sel = document.getElementById('isel'), msg = document.getElementById('imsg'), cnt = document.getElementById('icnt');
  if (!q || !btn || !res || !sel || !window.fetch) return;
  var MAX = 50, picked = {}, busy = false;
  function count() { var n = Object.keys(picked).length; cnt.textContent = n ? ('المختار: ' + n + ' من ' + MAX + ' (اضغط على اهتمام مختار لإزالته)') : ''; }
  function drawSel() {
    sel.textContent = '';
    Object.keys(picked).forEach(function (id) {
      var c = document.createElement('span'); c.className = 'chip'; c.textContent = picked[id] + ' ×'; c.title = 'إزالة';
      c.addEventListener('click', function () { delete picked[id]; drawSel(); var cb = res.querySelector('input[data-id="' + id + '"]'); if (cb) cb.checked = false; });
      var h = document.createElement('input'); h.type = 'hidden'; h.name = 'interest_pick'; h.value = id; c.appendChild(h); sel.appendChild(c);
    });
    count();
  }
  function drawRes(items) {
    res.textContent = '';
    items.forEach(function (it) {
      var l = document.createElement('label'); l.className = 'ck'; var cb = document.createElement('input'); cb.type = 'checkbox'; cb.setAttribute('data-id', it.id); cb.checked = !!picked[it.id];
      cb.addEventListener('change', function () {
        if (cb.checked) { if (Object.keys(picked).length >= MAX) { cb.checked = false; msg.textContent = 'الحد الأقصى ' + MAX + ' اهتمام.'; return; } picked[it.id] = it.name; } else delete picked[it.id];
        drawSel();
      });
      var t = document.createElement('span'); t.textContent = it.name; l.appendChild(cb); l.appendChild(t); res.appendChild(l);
    });
  }
  function poll(id, n, t0) {
    if (Date.now() - t0 > 60000) { msg.textContent = 'تأخر البحث. جرّب من جديد.'; busy = false; btn.disabled = false; return; }
    fetch('/read/status?id=' + encodeURIComponent(id), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.ok ? r.json() : null; }).then(function (j) {
      if (j && (j.status === 'done' || j.status === 'failed')) {
        busy = false; btn.disabled = false;
        if (j.status === 'failed') { msg.textContent = 'ما قدرت أبحث: ' + (j.message || 'خطأ'); return; }
        drawRes(j.items || []); msg.textContent = (j.items && j.items.length) ? ('لقيت ' + j.items.length + ' اهتمام. اختر منها:') : 'ما لقيت اهتمامات بهالكلمة. جرّب كلمة إنكليزية (مثل fashion أو abaya).'; return;
      }
      setTimeout(function () { poll(id, n + 1, t0); }, n < 5 ? 600 : 1200);
    }).catch(function () { setTimeout(function () { poll(id, n + 1, t0); }, 1500); });
  }
  function go() {
    var v = (q.value || '').trim(); if (busy) return;
    if (v.length < 2) { msg.textContent = 'اكتب كلمة (حرفين أو أكثر).'; return; }
    busy = true; btn.disabled = true; msg.textContent = 'جاري البحث بتيك توك…';
    fetch('/interests/search?q=' + encodeURIComponent(v), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json().then(function (j) { return { s: r.status, j: j || {} }; }); }).then(function (x) {
      if (!x) return; if (x.s === 200 && x.j.id) { poll(x.j.id, 0, Date.now()); return; }
      msg.textContent = x.j.error || 'ما تم البحث. حاول بعد شوي.'; busy = false; btn.disabled = false;
    }).catch(function () { msg.textContent = 'تعذّر الاتصال بالموقع.'; busy = false; btn.disabled = false; });
  }
  btn.addEventListener('click', go);
  q.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); go(); } });
})();
