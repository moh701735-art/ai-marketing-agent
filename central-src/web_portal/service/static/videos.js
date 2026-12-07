/* v89: تشغيل فيديوهات الشرح عند الضغط فقط (لا تحميل مسبق). بلا JS يبقى الرابط يفتح يوتيوب. */
(function () {
  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a.vp[data-vid]") : null;
    if (!a) return;
    var id = a.getAttribute("data-vid") || "";
    if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
    e.preventDefault();
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + id + "?rel=0&autoplay=1";
    f.setAttribute("allow", "autoplay; encrypted-media; picture-in-picture; fullscreen");
    f.setAttribute("allowfullscreen", "");
    f.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    f.setAttribute("title", a.getAttribute("aria-label") || "فيديو");
    var box = document.createElement("div"); box.className = "vf"; box.appendChild(f);
    a.parentNode.replaceChild(box, a);
  });
})();
