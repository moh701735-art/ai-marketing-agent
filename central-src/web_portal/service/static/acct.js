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

/* بحث اهتمامات تيك توك بالنموذج: اكتب اسم المنتج (كوزمتيك، ملابس، عطور…) ← اقتراحات قريبة من تيك توك ← اضغط اهتمام يروح للمربع المختار ويطلع بمكانه اقتراح ثاني ← تنرسل كحقول interest_pick (السيرفر يقبل فقط اللي ظهر بنتائج بحثك). textContent فقط. */
(function () {
  var q = document.getElementById('iq'), btn = document.getElementById('ib'), res = document.getElementById('ires'), sel = document.getElementById('isel'), msg = document.getElementById('imsg'), cnt = document.getElementById('icnt');
  if (!q || !btn || !res || !sel || !window.fetch) return;
  var meta = q.getAttribute('data-plat') === 'meta', MAX = meta ? 150 : 50, SHOW = meta ? 30 : 15, picked = {}, pool = [], busy = false;
  function fmt(n) { n = Number(n) || 0; return n >= 1e6 ? (Math.round(n / 1e5) / 10 + ' مليون') : n >= 1e3 ? (Math.round(n / 100) / 10 + ' ألف') : String(n); }
  function nPicked() { return Object.keys(picked).length; }
  function drawSel() {
    sel.textContent = '';
    Object.keys(picked).forEach(function (id) {
      var c = document.createElement('span'); c.className = 'chip'; c.textContent = picked[id] + ' ×'; c.title = 'إزالة';
      c.addEventListener('click', function () { delete picked[id]; drawSel(); drawRes(); });
      var h = document.createElement('input'); h.type = 'hidden'; h.name = 'interest_pick'; h.value = id; c.appendChild(h); sel.appendChild(c);
    });
  }
  function drawRes() {
    res.textContent = ''; var free = pool.filter(function (it) { return !picked[it.id]; });
    free.slice(0, SHOW).forEach(function (it) {
      var c = document.createElement('span'); c.className = 'chip'; c.textContent = '+ ' + it.name + (it.size ? ('  (' + fmt(it.size) + ')') : '');
      c.addEventListener('click', function () { if (nPicked() >= MAX) { msg.textContent = 'الحد الأقصى ' + MAX + ' اهتمام.'; return; } picked[it.id] = it.name; drawSel(); drawRes(); });
      res.appendChild(c);
    });
    var n = nPicked(); cnt.textContent = (n ? ('المختار: ' + n + ' من ' + MAX + ' (اضغط على المختار لإزالته). ') : '') + (free.length > SHOW ? ('و' + (free.length - SHOW) + ' اقتراح ثاني يظهر بمكان اللي تختاره.') : '');
  }
  function poll(id, n, t0) {
    if (Date.now() - t0 > 90000) { msg.textContent = 'تأخر البحث. جرّب من جديد.'; busy = false; btn.disabled = false; return; }
    fetch('/read/status?id=' + encodeURIComponent(id), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.ok ? r.json() : null; }).then(function (j) {
      if (j && (j.status === 'done' || j.status === 'failed')) {
        busy = false; btn.disabled = false;
        if (j.status === 'failed') { msg.textContent = 'ما قدرت أبحث: ' + (j.message || 'خطأ'); return; }
        pool = j.items || []; drawRes();
        msg.textContent = pool.length ? ('لقيت ' + pool.length + ' اهتمام' + (j.market ? (' قريب من «' + j.market + '»') : '') + '. اضغط على اللي تريده:') : 'ما لقيت اهتمامات. اكتب اسم المنتج (كوزمتيك، ملابس، عطور، سيارات…) أو كلمة إنكليزية.';
        return;
      }
      setTimeout(function () { poll(id, n + 1, t0); }, n < 5 ? 700 : 1300);
    }).catch(function () { setTimeout(function () { poll(id, n + 1, t0); }, 1500); });
  }
  function go() {
    var v = (q.value || '').trim(); if (busy) return;
    if (v.length < 2) { msg.textContent = 'اكتب اسم المنتج (حرفين أو أكثر).'; return; }
    busy = true; btn.disabled = true; msg.textContent = meta ? 'جاري البحث بفيسبوك (ياخذ بحدود 15 ثانية)…' : 'جاري البحث بتيك توك (ياخذ بحدود 10 ثواني)…';
    fetch('/interests/search?q=' + encodeURIComponent(v) + (meta ? '&p=meta' : ''), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json().then(function (j) { return { s: r.status, j: j || {} }; }); }).then(function (x) {
      if (!x) return; if (x.s === 200 && x.j.id) { poll(x.j.id, 0, Date.now()); return; }
      msg.textContent = x.j.error || 'ما تم البحث. حاول بعد شوي.'; busy = false; btn.disabled = false;
    }).catch(function () { msg.textContent = 'تعذّر الاتصال بالموقع.'; busy = false; btn.disabled = false; });
  }
  btn.addEventListener('click', go);
  q.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); go(); } });
})();

/* v64: خيارات إنستغرام (إنستغرام فقط / الاثنين) تظهر دائماً وتتعطّل بسبب واضح إذا الصفحة المختارة عندها حساب إنستغرام مربوط. الخادم يتحقق بنفس القاعدة. */
(function () {
  var sel = document.querySelector('select[name="page_id"]'), seg = document.getElementById('plseg');
  if (!sel || !seg) return;
  var touched = false;
  seg.addEventListener('click', function (e) { if (e.target && e.target.name === 'placement') touched = true; });
  var cap = document.getElementById('plcap');
  function apply() {
    var o = sel.options[sel.selectedIndex], plan = cap && cap.getAttribute('data-plan') === '1', ig = !!o && o.getAttribute('data-ig') === '1' && !plan, can = !plan;      /* v66: يتعطّل فقط إذا الباقة ما تشمل إنستغرام؛ عدم الاكتشاف = تحذير */
    ['ig', 'both'].forEach(function (k) {
      var r = document.getElementById('pl-' + k), l = seg.querySelector('label[for="pl-' + k + '"]');
      if (r) r.disabled = !can;
      if (l) l.style.opacity = can ? '' : '.45';
      if (r && !can && r.checked) { var f = document.getElementById('pl-fb'); if (f) f.checked = true; }
    });
    if (cap && !plan) cap.textContent = ig ? cap.getAttribute('data-ok') : cap.getAttribute('data-noig');
    if (ig && !touched) { var b = document.getElementById('pl-both'); if (b) b.checked = true; }      /* صفحة بإنستغرام ولسا ما اخترت: الافتراضي «الاثنين» */
  }
  sel.addEventListener('change', apply); apply();
})();


/* v67: «اختر الفيديو من صفحتك» بنموذج فيسبوك: يقرأ آخر فيديوهات الصفحة المختارة (قراءة فقط عبر الطابور) وكل فيديو يعبّي حقل الرابط برابطه الصريح، بدل لصق رابط منشور عادي. textContent فقط. */
(function () {
  var vb = document.getElementById('vb'), vres = document.getElementById('vres'), vmsg = document.getElementById('vmsg'), post = document.querySelector('input[name="post"]'), sel = document.querySelector('select[name="page_id"]');
  if (!vb || !vres || !vmsg || !post || !window.fetch) return;
  var busy = false;
  function done() { busy = false; vb.disabled = false; }
  function draw(items) {
    vres.textContent = '';
    items.forEach(function (it) {
      var b = document.createElement('button'); b.type = 'button'; b.className = 'g vi'; b.textContent = '🎬 ' + (it.title || ('فيديو ' + it.id.slice(-6))) + (it.created ? ('  · ' + it.created) : '');
      b.addEventListener('click', function () { post.value = it.url; Array.prototype.forEach.call(vres.children, function (c) { c.classList.remove('on'); }); b.classList.add('on'); vmsg.textContent = 'تم اختيار الفيديو. كمّل باقي الحقول.'; });
      vres.appendChild(b);
    });
  }
  function poll(id, n, t0) {
    if (Date.now() - t0 > 90000) { vmsg.textContent = 'تأخرت القراءة. جرّب من جديد.'; done(); return; }
    fetch('/read/status?id=' + encodeURIComponent(id), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.ok ? r.json() : null; }).then(function (j) {
      if (j && (j.status === 'done' || j.status === 'failed')) {
        done();
        if (j.status === 'failed') { vmsg.textContent = 'ما قدرت أقرأ فيديوهات الصفحة: ' + (j.message || 'خطأ') + '. تقدر تلصق رابط الريل يدوياً.'; return; }
        var items = j.items || []; draw(items);
        vmsg.textContent = items.length ? ('لقيت ' + items.length + ' فيديو. اضغط على الفيديو اللي تريد تروّجه:') : 'ما لقيت فيديوهات بهذي الصفحة (الريلز تنحسب فيديوهات؛ إذا ما بيها شي انشر فيديو أول أو الصق رابطه يدوياً).';
        return;
      }
      setTimeout(function () { poll(id, n + 1, t0); }, n < 5 ? 700 : 1300);
    }).catch(function () { setTimeout(function () { poll(id, n + 1, t0); }, 1500); });
  }
  vb.addEventListener('click', function () {
    if (busy) return; var pg = sel ? sel.value : ''; if (!pg) { vmsg.textContent = 'اختار الصفحة أول.'; return; }
    busy = true; vb.disabled = true; vmsg.textContent = 'جاري قراءة فيديوهات الصفحة (ياخذ بحدود 10 ثواني)…'; vres.textContent = '';
    fetch('/videos/search?page=' + encodeURIComponent(pg), { credentials: 'same-origin', headers: { 'X-Chat': '1' } }).then(function (r) { if (r.status === 401) { location.href = '/login'; return null; } return r.json().then(function (j) { return { s: r.status, j: j }; }); }).then(function (x) {
      if (!x) return; if (x.s === 200 && x.j.id) { poll(x.j.id, 0, Date.now()); return; }
      vmsg.textContent = x.j.error || 'ما تم الطلب. حاول بعد شوي.'; done();
    }).catch(function () { vmsg.textContent = 'تعذّر الاتصال بالموقع.'; done(); });
  });
})();
