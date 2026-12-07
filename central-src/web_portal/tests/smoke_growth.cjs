// فحص بصري آلي لصفحات الفحص المجاني: node tests/smoke_growth.cjs <مجلد فيه html من smoke_growth.py>  (يحفظ لقطات PNG بنفس المجلد)
const { chromium } = require('playwright'); const path = require('path');
const OUT = process.argv[2] || '/tmp/growth';
const CHECK = () => { const vw = innerWidth, r = {}; r.hscroll = document.documentElement.scrollWidth > vw + 1;
  const bad = []; document.querySelectorAll('.w button,.w a.b,.w select,.w input:not([type=hidden]):not([type=radio]):not([type=checkbox])').forEach(e => { const b = e.getBoundingClientRect(); if (b.width && b.height && b.height < 38) bad.push((e.textContent || e.name || e.tagName).trim().slice(0, 18)); });
  r.small = bad.slice(0, 6); r.bigsvg = [...document.querySelectorAll('.w svg')].filter(e => { const b = e.getBoundingClientRect(); return (b.width > 130 || b.height > 130) && !e.closest('.chart'); }).length; r.dir = document.documentElement.dir;
  r.scripts = [...document.querySelectorAll('script')].filter(s => !s.src).length; return r; };
const VIEWS = [['android-360', 360, 740, 2, true], ['iphone-390', 390, 844, 3, true], ['tablet-768', 768, 1024, 2, false], ['desktop-1440', 1440, 900, 1, false]];
const PAGES = ['form', 'form_error', 'report', 'weak', 'public', 'plans', 'admin', 'referrals', 'digest'];
(async () => { const br = await chromium.launch(), problems = [];
  for (const [vn, w, h, sc, mob] of VIEWS) { const ctx = await br.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: sc, locale: 'ar', isMobile: mob, hasTouch: w < 800 }); const pg = await ctx.newPage();
    for (const name of PAGES) { await pg.goto('file://' + path.join(OUT, name + '.html')); await pg.waitForTimeout(250); const r = await pg.evaluate(CHECK), tag = vn + '/' + name;
      if (r.hscroll) problems.push(tag + ': تمرير أفقي'); if (r.small.length) problems.push(tag + ': أهداف لمس صغيرة ' + r.small.join(',')); if (r.bigsvg) problems.push(tag + ': أيقونة ضخمة'); if (r.dir !== 'rtl') problems.push(tag + ': مو RTL'); if (r.scripts) problems.push(tag + ': سكربت inline');
      if (vn === 'iphone-390' || vn === 'desktop-1440') await pg.screenshot({ path: path.join(OUT, vn + '-' + name + '.png'), fullPage: true }); }
    await ctx.close(); }
  await br.close(); console.log(problems.length ? 'PROBLEMS:\n' + problems.join('\n') : 'SMOKE OK (' + VIEWS.length * PAGES.length + ' views)'); process.exit(problems.length ? 1 : 0); })();
