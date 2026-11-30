// نسخ للحافظة بضغطة زر (بدون inline script: CSP يسمح بنفس الأصل فقط). بدون JS يبقى النص قابل للتحديد.
(function () {
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button[data-copy]"); if (!b) return;
    var t = b.getAttribute("data-copy") || ""; var old = b.getAttribute("data-label") || b.textContent;
    b.setAttribute("data-label", old);
    function ok() { b.textContent = "✓ اننسخ"; setTimeout(function () { b.textContent = old; }, 1800); }
    function fallback() { var a = document.createElement("textarea"); a.value = t; a.style.position = "fixed"; a.style.opacity = "0"; document.body.appendChild(a); a.select(); try { document.execCommand("copy"); ok(); } catch (x) { b.textContent = "انسخه يدوياً"; } document.body.removeChild(a); }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(ok, fallback); else fallback();
  });
})();
