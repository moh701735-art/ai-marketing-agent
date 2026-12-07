// اختيار بكسل تيك توك ببناء صفحة الهبوط (v79c): يقرأ بكسلات الحساب المختار (قراءة فقط عبر الطابور) ويعبّي خانة الكود. كل النص يُرسم بـtextContent فقط.
(function () {
  var b = document.getElementById('px-load'); if (!b) return;
  var sel = document.getElementById('px-acct'), list = document.getElementById('px-list'), msg = document.getElementById('px-msg'), inp = document.getElementById('tt_pixel'), busy = false;
  function say(t) { msg.textContent = t; }
  function done() { busy = false; b.disabled = false; }
  function draw(items) {
    list.textContent = '';
    items = items.filter(function (p) { return p && p.code; });      // صفحة الهبوط تحتاج الكود العام؛ البكسل بلا كود يظهر فقط بنموذج الحملة
    items.forEach(function (p) {
      var d = document.createElement('button'); d.type = 'button'; d.className = 'b g'; d.style.margin = '4px 4px 0 0';
      d.textContent = (p.name || 'بكسل') + ' · ' + p.code + (p.events && p.events.length ? ' (' + p.events.length + ' حدث)' : '');
      d.addEventListener('click', function () { inp.value = p.code; say('تم اختيار البكسل: ' + (p.name || p.code) + '. اضغط «حفظ» لتثبيته بالصفحة.'); });
      list.appendChild(d);
    });
  }
  function poll(id, n, t0) {
    if (n > 40 || Date.now() - t0 > 90000) { say('تأخّرت القراءة. حاول من جديد بعد شوي.'); done(); return; }
    fetch('/read/status?id=' + encodeURIComponent(id), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json(); }).then(function (j) {
      if (!j) return;
      if (j.status === 'done') {
        if (!j.items || !j.items.length) say('ما لقينا بكسل بهذا الحساب. أنشئ بكسل من تيك توك Events Manager أو الصق الكود يدوياً.'); else { draw(j.items); say('اختار بكسلك من القائمة (أو الصق الكود يدوياً).'); }
        done(); return;
      }
      if (j.status === 'failed') { say(j.message || 'تعذّرت قراءة البكسلات. الصق الكود يدوياً.'); done(); return; }
      setTimeout(function () { poll(id, n + 1, t0); }, n < 5 ? 700 : 1300);
    }).catch(function () { setTimeout(function () { poll(id, n + 1, t0); }, 1500); });
  }
  inp.addEventListener('input', function () { inp.value = inp.value.toUpperCase().replace(/[^A-Z0-9]/g, ''); });
  b.addEventListener('click', function () {
    if (busy) return; var a = sel ? sel.value : ''; if (!a) { say('اختار حساب تيك توك أول.'); return; }
    busy = true; b.disabled = true; list.textContent = ''; say('جاري قراءة البكسلات (ياخذ بحدود 10 ثواني)…');
    fetch('/pixels/search?acct=' + encodeURIComponent(a), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json().then(function (j) { return { s: r.status, j: j }; }); }).then(function (x) {
      if (!x) return; if (x.s === 200 && x.j.id) { poll(x.j.id, 0, Date.now()); return; }
      say(x.j.error || 'ما تم الطلب. حاول بعد شوي.'); done();
    }).catch(function () { say('تعذّر الاتصال بالموقع.'); done(); });
  });
})();
