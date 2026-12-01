// صفحة الطلبات: تحديد الكل + نسخ (TSV يلصق بإكسل/Google Sheets كأعمدة). بدون تحديد = كل الصفوف الظاهرة. CSP: سكربت من نفس الموقع.
(function () {
  var tb = document.getElementById('o-tbl'); if (!tb) return;
  var all = document.getElementById('o-all'), btn = document.getElementById('o-copy'), msg = document.getElementById('o-msg'), n = document.getElementById('o-n'), head = tb.getAttribute('data-head');
  function boxes() { return [].slice.call(tb.querySelectorAll('.o-sel')); }
  function picked() { var s = boxes().filter(function (c) { return c.checked; }); return (s.length ? s : boxes()).map(function (c) { return c.closest('tr').getAttribute('data-tsv'); }); }
  function upd() { var k = boxes().filter(function (c) { return c.checked; }).length; n.textContent = k ? '(' + k + ' محدد)' : '(الكل)'; }
  function copy(t) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(t);
    return new Promise(function (res, rej) { var a = document.createElement('textarea'); a.value = t; a.style.position = 'fixed'; a.style.opacity = '0'; document.body.appendChild(a); a.select(); var ok = false; try { ok = document.execCommand('copy'); } catch (e) {} document.body.removeChild(a); ok ? res() : rej(); });
  }
  all.addEventListener('change', function () { boxes().forEach(function (c) { c.checked = all.checked; }); upd(); });
  tb.addEventListener('change', function (e) { if (e.target.classList.contains('o-sel')) upd(); });
  btn.addEventListener('click', function () { var rows = picked(); copy([head].concat(rows).join('\n')).then(function () { msg.textContent = 'اننسخت ' + rows.length + ' طلب. الصقها بإكسل أو Google Sheets.'; }).catch(function () { msg.textContent = 'تعذّر النسخ، استعمل تنزيل Excel.'; }); });
  upd();
})();
