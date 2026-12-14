/* الموظف الذكي: رد فوري بدون إعادة تحميل الصفحة. سكربت خارجي من نفس الدومين (CSP: script-src 'self')، بدون inline. */
(function () {
  var f = document.querySelector('#assistant form.send'), box = document.querySelector('#assistant .msgs');
  if (!f || !box || !window.fetch || !window.URLSearchParams) return;
  var ta = f.querySelector('textarea'), btn = f.querySelector('button'), busy = false, t0 = 0;

  function lastId() { var m = 0; box.querySelectorAll('[data-id]').forEach(function (e) { var v = parseInt(e.getAttribute('data-id'), 10); if (v > m) m = v; }); return m; }
  function first(node) { box.insertBefore(node, box.firstChild); }                       // الأحدث أول عنصر (CSS column-reverse)
  function dots(on) {
    var d = box.querySelector('.bub.wait');
    if (on) setSt('st-work', 'يحلل ويجهّز طلبك…');
    if (on && !d) { d = document.createElement('div'); d.className = 'bub a wait'; d.innerHTML = '<span class="dots"><i></i><i></i><i></i></span>'; first(d); }
    if (!on && d) d.remove();
  }
  function note(t) { var e = document.createElement('div'); e.className = 'bub a'; e.textContent = t; first(e); }
  /* حالة الموظف بالرأس: فقط من إشارات حقيقية (إرسال، انتظار الرد، وجود بطاقة تأكيد، فشل اتصال) */
  var stEl = document.getElementById('ai-st'), idle = (stEl && stEl.getAttribute('data-idle')) || 'جاهز';
  function setSt(cls, txt) { if (!stEl) return; stEl.className = 'st ' + cls; stEl.textContent = txt; }
  function idleSt() { var n = box.firstElementChild; if (n && n.querySelector && n.querySelector('.rvbtns')) setSt('st-wait', 'ينتظر موافقتك'); else setSt('', idle); }
  function release() { busy = false; btn.disabled = false; dots(false); idleSt(); ta.focus(); }

  function poll(n) {
    if (Date.now() - t0 > 90000) { note('تأخر الرد. حدّث الصفحة وشوف المحادثة.'); return release(); }
    fetch('/assistant/poll?after=' + lastId(), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) {
      if (r.status === 401) { location.href = '/login'; return null; }
      return r.ok ? r.json() : null;
    }).then(function (j) {
      if (j === null) return;
      if (j && j.items) j.items.forEach(function (it) { dots(false); var d = document.createElement('div'); d.innerHTML = it.html; if (d.firstChild) first(d.firstChild); });
      if (j && j.pending) { dots(true); setTimeout(function () { poll(n + 1); }, n < 5 ? 350 : n < 15 ? 700 : 1100); }
      else release();
    }).catch(function () { setTimeout(function () { poll(n + 1); }, 1500); });
  }

  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var t = ta.value.trim(); if (!t || busy) return;
    busy = true; btn.disabled = true; t0 = Date.now(); setSt('st-work', 'يستقبل طلبك…');
    fetch('/assistant/send', { method: 'POST', credentials: 'same-origin', headers: { 'X-Chat': '1', 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(new FormData(f)).toString() })
      .then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j || {} }; }); })
      .then(function (x) {
        if (x.s === 200 && x.j.id) {
          var u = document.createElement('div'); u.className = 'bub u'; u.setAttribute('data-id', x.j.id); u.textContent = t; first(u);
          ta.value = ''; dots(true); poll(0);
        } else if (x.s === 401) { location.href = '/login'; }
        else { note(x.j.error || 'ما تم الإرسال. حاول بعد شوي.'); release(); }
      }).catch(function () { note('تعذّر الاتصال بالموقع.'); release(); setSt('st-err', 'حدث خطأ بالاتصال'); });
  });
  /* أزرار الاقتراحات (تبديل/طفّي/خليها/كرر/إلغاء): تعبّي نفس نص الدردشة وترسله بنفس المسار (بدون JS تشتغل كنموذج عادي) */
  box.addEventListener('submit', function (e) {
    var fm = e.target; if (!fm || !fm.classList || !fm.classList.contains('say')) return;
    var tx = fm.querySelector('input[name=text]'); if (!tx || busy) { e.preventDefault(); return; }
    e.preventDefault(); ta.value = tx.value; f.requestSubmit ? f.requestSubmit() : btn.click();
  });
  var qk = document.querySelector('#assistant .qk');                                       /* v119: أزرار المهام السريعة (نفس مسار form.say) */
  if (qk) qk.addEventListener('submit', function (e) {
    var fm = e.target; if (!fm || !fm.querySelector) return; var tx = fm.querySelector('input[name=text]'); if (!tx || busy) { e.preventDefault(); return; }
    e.preventDefault(); ta.value = tx.value; f.requestSubmit ? f.requestSubmit() : btn.click();
  });
  ta.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); f.requestSubmit ? f.requestSubmit() : btn.click(); } });
  /* رسائل الحارس/التقرير التلقائية: فحص هادئ كل 45 ثانية (والصفحة ظاهرة) + نقطة حمراء بعدد غير المقروء؛ فتح المحادثة = مقروء. */
  var fab = document.querySelector('a.fab'), baseTitle = document.title;
  function badge(n) {
    if (!fab) return; var d = fab.querySelector('.dot');
    if (!n) { if (d) d.remove(); document.title = baseTitle; return; }
    if (!d) { d = document.createElement('b'); d.className = 'dot'; fab.appendChild(d); }
    d.textContent = n > 99 ? '99' : String(n); document.title = '(' + n + ') ' + baseTitle;
  }
  function isOpen() { return location.hash === '#assistant'; }
  function quiet(seen) {
    if (busy || document.hidden) return;
    fetch('/assistant/poll?after=' + lastId() + (seen ? '&seen=1' : ''), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j) return;
      if (j.items) j.items.forEach(function (it) { var d = document.createElement('div'); d.innerHTML = it.html; if (d.firstChild) first(d.firstChild); });
      badge(seen || isOpen() ? 0 : (j.unread || 0));
    }).catch(function () {});
  }
  setInterval(function () { quiet(isOpen()); }, 45000);
  window.addEventListener('hashchange', function () { if (isOpen()) quiet(true); });
  if (isOpen()) quiet(true);
  if (box.querySelector('.bub.wait')) { busy = true; btn.disabled = true; t0 = Date.now(); poll(0); }   // صفحة انفتحت والرد لسا ما وصل
})();
