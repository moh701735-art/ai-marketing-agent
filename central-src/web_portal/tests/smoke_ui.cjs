// فحص بصري آلي (Playwright/Chromium بمحاكاة أحجام الجوال): node tests/smoke_ui.cjs <مجلد فيه html من smoke_ui.py>
const { chromium } = require('playwright'); const path = require('path');
const OUT = process.argv[2] || '/tmp/ui';
const CHECK = () => { const vw = innerWidth, r = {};
  r.hscroll = document.documentElement.scrollWidth > vw + 1;
  const bad = []; document.querySelectorAll('.chat button,.chat a.b,.rvbtns button,.rvbtns a,.acts button,.btns button,.btns a,.hero a.b,.ni,.dq>button,a.dq,.bi,.bplus,.dchat').forEach(e => { const b = e.getBoundingClientRect(); if (b.width && b.height && b.height < 44) bad.push((e.className || e.tagName) + ':' + Math.round(b.height)); });
  r.small = bad.slice(0, 6);
  const fab = document.querySelector('.fab'); r.fab = !!fab;
  if (fab) { const f = fab.getBoundingClientRect(); r.fab_in = f.left >= 0 && f.right <= vw && f.bottom <= innerHeight;
    r.overlap = [...document.querySelectorAll('.hero a.b, .c a.b')].filter(a => { const b = a.getBoundingClientRect(); return b.width && b.top < innerHeight && !(b.right < f.left || b.left > f.right || b.bottom < f.top || b.top > f.bottom); }).length; }
  const ch = document.querySelector('#assistant'); if (ch && getComputedStyle(ch).display !== 'none') { const c = ch.getBoundingClientRect(); r.chat_in = c.left >= -1 && c.right <= vw + 1 && c.top >= -1 && c.bottom <= innerHeight + 1; }
  if (ch && getComputedStyle(ch).display !== 'none') { const c = ch.getBoundingClientRect(); r.chat_hit = [...document.querySelectorAll('.burger,.support')].filter(e => { const b = e.getBoundingClientRect(); return !(b.right < c.left || b.left > c.right || b.bottom < c.top || b.top > c.bottom); }).length; }
  r.bigsvg = [...document.querySelectorAll('.w svg')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 130 || b.height > 130; }).length;
  r.dir = document.documentElement.dir; return r; };
const VIEWS = [['android-360', 360, 740, 2, true], ['iphone-375', 375, 812, 2, true], ['iphone-390', 390, 844, 3, true], ['iphone-430', 430, 932, 3, true], ['tablet-768', 768, 1024, 2, false], ['desktop-1440', 1440, 900, 1, false]];
const STATES = [['dashboard', ''], ['dashboard', '#assistant'], ['dashboard_nolink', ''], ['preview', ''], ['menu', '#menu'], ['wa_picker', ''], ['meta_form', '']];
(async () => {
  const br = await chromium.launch(), problems = [];
  for (const [vn, w, h, sc, mob] of VIEWS) {
    const ctx = await br.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: sc, locale: 'ar', isMobile: mob, hasTouch: w < 800 }); const pg = await ctx.newPage();
    for (const [name, hash] of STATES) {
      await pg.goto('file://' + path.join(OUT, name + '.html') + hash); await pg.waitForTimeout(300);
      const r = await pg.evaluate(CHECK), tag = vn + '/' + name + hash;
      if (r.hscroll) problems.push(tag + ': تمرير أفقي');
      if (r.small.length) problems.push(tag + ': أهداف لمس صغيرة ' + r.small.join(','));
      if (r.fab && !r.fab_in) problems.push(tag + ': الزر العائم خارج الشاشة');
      if (r.overlap && !hash) problems.push(tag + ': الزر العائم يغطي ' + r.overlap + ' زر رئيسي');
      if (r.chat_in === false) problems.push(tag + ': نافذة الموظف خارج الشاشة');
      if (r.chat_hit) problems.push(tag + ': نافذة الموظف تغطي زر ثابت (قائمة/دعم)');
      if (r.bigsvg) problems.push(tag + ': ' + r.bigsvg + ' أيقونة ضخمة (>130px)');
      if (r.dir !== 'rtl') problems.push(tag + ': اتجاه الصفحة مو RTL');
      await pg.screenshot({ path: path.join(OUT, vn + '__' + name + hash.replace('#', '_') + '.png'), fullPage: hash === '' });
    }
    await ctx.close();
  }
  await br.close(); console.log(JSON.stringify({ problems }, null, 1)); process.exit(problems.length ? 1 : 0);
})();
