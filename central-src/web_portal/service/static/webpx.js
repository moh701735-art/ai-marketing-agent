// بكسل وحدث «تحويلات موقع ويب» بنموذج تيك توك (v86): يقرأ بكسلات الحساب (قراءة فقط عبر الطابور) ويعبّي القائمتين. كل النص يُرسم بـtextContent فقط؛ الخادم يتحقق بالقاعدة عند المراجعة.
(function () {
  var box = document.getElementById('wp'); if (!box) return;
  var sel = document.getElementById('wpx'), ev = document.getElementById('wev'), msg = document.getElementById('wmsg'), btn = document.getElementById('wref');
  var acct = box.getAttribute('data-acct') || '', want = box.getAttribute('data-px') || '', wantEv = box.getAttribute('data-ev') || '';
  var EVENTS = ['SHOPPING', 'ON_WEB_ORDER', 'ON_WEB_DETAIL', 'LANDING_PAGE_VIEW', 'ENGAGED_SESSION', 'ON_WEB_SUBSCRIBE', 'ADD_PAYMENT_INFO', 'PAGE_VISIT'];
  var items = [], busy = false, loaded = false;
  function say(t) { msg.textContent = t; }
  function opt(v, t) { var o = document.createElement('option'); o.value = v; o.textContent = t; return o; }
  function drawEvents() {
    var p = null; items.forEach(function (x) { if (x.id === sel.value) p = x; });
    ev.textContent = '';
    if (!p) { ev.appendChild(opt('', 'اختار البكسل أول')); return; }
    var bad = p.unmade || [];   // p356: أحداث event_id=0 غير منشأة فعلياً (تيك توك يرفضها)
    var list = EVENTS.filter(function (e) { return (p.events || []).indexOf(e) >= 0 && bad.indexOf(e) < 0; });
    if (!list.length) { ev.appendChild(opt('', 'ما فيه حدث تحويل صالح بهذا البكسل')); say(bad.length ? 'أحداث هذا البكسل (' + bad.join('، ') + ') غير منشأة فعلياً بتيك توك. أنشئ حدث له بيانات (مثل SHOPPING) من Events Manager، وبعدها اضغط «حدّث البكسلات».' : 'هذا البكسل ما استلم أحداث تحويل بعد: ركّبه بموقعك وخلّي موقعك يرسل الحدث أول.'); return; }
    list.forEach(function (e) { ev.appendChild(opt(e, e)); });
    ev.value = list.indexOf(wantEv) >= 0 ? wantEv : list[0];
    say('اختار حدث التحويل المناسب (مثل SHOPPING للشراء). لازم موقعك يرسل هذا الحدث.');
    if (/^DEVELOP/i.test(p.mode || '')) say('⚠️ هذا بكسل بوضع المطوّر (Developer Mode): تيك توك رفض أحداثه سابقاً بخطأ «حدث البكسل غير موجود». الأفضل بكسل بوضع عادي (Standard) له أحداث فعلية بـEvents Manager.');   // p355
  }
  function draw() {
    sel.textContent = '';
    if (!items.length) { sel.appendChild(opt('', 'ما لقينا بكسل')); say('ما لقينا بكسل بحسابك: أنشئ بكسل من تيك توك Events Manager وركّبه بموقعك، وبعدها اضغط «حدّث البكسلات».'); drawEvents(); return; }
    items.forEach(function (p) { sel.appendChild(opt(p.id, (p.name || 'بكسل') + ' · ' + p.id + (/^DEVELOP/i.test(p.mode || '') ? ' ⚠️ وضع مطوّر' : ''))); });   // p355
    if (want) sel.value = want; if (!sel.value) sel.selectedIndex = 0;
    say('اختار البكسل وحدث التحويل. لازم يكون البكسل مركّب بموقعك ويرسل الحدث.'); drawEvents();
  }
  function done() { busy = false; btn.disabled = false; }
  function poll(id, n, t0) {
    if (n > 40 || Date.now() - t0 > 90000) { say('تأخّرت القراءة. اضغط «حدّث البكسلات» من جديد.'); done(); return; }
    fetch('/read/status?id=' + encodeURIComponent(id), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json(); }).then(function (j) {
      if (!j) return;
      if (j.status === 'done') { items = (j.items || []).filter(function (x) { return x && /^[0-9]{5,25}$/.test(x.id || ''); }); loaded = true; draw(); done(); return; }
      if (j.status === 'failed') { say(j.message || 'تعذّرت قراءة البكسلات. حاول بعد شوي.'); done(); return; }
      setTimeout(function () { poll(id, n + 1, t0); }, n < 5 ? 700 : 1300);
    }).catch(function () { setTimeout(function () { poll(id, n + 1, t0); }, 1500); });
  }
  function load() {
    if (busy || !/^[0-9]{5,25}$/.test(acct)) return; busy = true; btn.disabled = true; say('جاري قراءة البكسلات (ياخذ بحدود 10 ثواني)…');
    fetch('/pixels/search?acct=' + encodeURIComponent(acct), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json().then(function (j) { return { s: r.status, j: j }; }); }).then(function (x) {
      if (!x) return; if (x.s === 200 && x.j.id) { poll(x.j.id, 0, Date.now()); return; }
      say(x.j.error || 'ما تم الطلب. حاول بعد شوي.'); done();
    }).catch(function () { say('تعذّر الاتصال بالموقع.'); done(); });
  }
  sel.addEventListener('change', function () { wantEv = ''; drawEvents(); });
  btn.addEventListener('click', load);
  var radio = document.getElementById('o-web');
  function maybe() { if (radio && radio.checked && !loaded && !busy) load(); }
  if (radio) { document.querySelectorAll('input[name=objective]').forEach(function (r) { r.addEventListener('change', maybe); }); maybe(); }
})();
