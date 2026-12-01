// يُشغَّل من smoke_landing.py: node smoke_landing.cjs <portal> <relay> <outdir> <page-id> <png>
const { chromium } = require('playwright'); const [portal, relay, out, pid, png] = process.argv.slice(2); const errs = []; const steps = [];
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, permissions: ['clipboard-read', 'clipboard-write'] }); const pg = await ctx.newPage();
  pg.on('console', m => { if (m.type() === 'error') errs.push(m.text()); }); pg.on('pageerror', e => errs.push(String(e)));
  const ok = (name, cond) => steps.push([name, !!cond]);
  // ---- بوابة العميل
  await pg.goto(portal + '/login'); await pg.fill('input[name=email]', 'client@acme.com'); await pg.fill('input[name=password]', 'correct-horse-9'); await Promise.all([pg.waitForNavigation(), pg.click('button')]);
  await pg.goto(portal + '/pages'); ok('list page', (await pg.content()).includes('صفحات الهبوط') && (await pg.content()).includes('فستان صيفي')); await pg.screenshot({ path: `${out}/pages_list.png`, fullPage: true });
  await pg.goto(portal + '/pages/new'); ok('new form has 18 governorates + templates', (await pg.locator('input[name=govs]').count()) === 18 && (await pg.locator('input[name=tpl]').count()) === 3); await pg.screenshot({ path: `${out}/pages_new.png`, fullPage: true });
  await pg.goto(portal + '/pages/' + pid); ok('edit page shows uploader', (await pg.locator('#lp-up input[type=file]').count()) === 4);
  await pg.setInputFiles('#lp-up input[data-lp-idx="1"]', png); await pg.waitForNavigation({ timeout: 8000 }).catch(() => {}); await pg.waitForTimeout(500);
  ok('real image upload via canvas+fetch then reload shows thumbnail', (await pg.locator('#lp-up img').count()) === 1 && await pg.evaluate(() => { const i = document.querySelector('#lp-up img'); return i && i.naturalWidth > 100; }));
  await pg.screenshot({ path: `${out}/pages_edit.png`, fullPage: true });
  await pg.goto(portal + '/pages/' + pid + '/preview'); ok('preview renders with image + banner', (await pg.content()).includes('معاينة فقط') && await pg.evaluate(() => { const i = document.querySelector('.g img'); return i && i.naturalWidth > 100; })); await pg.screenshot({ path: `${out}/pages_preview.png` });
  // ---- شعار عدد الطلبات + تحديد/نسخ/تنزيل
  await pg.goto(portal + '/orders'); ok('orders badge shows exact count on burger + link', (await pg.locator('.burger .nb').innerText()) === '7' && (await pg.locator('.menu .nb').innerText()) === '7');
  ok('badge is visible and round (not clipped)', await pg.evaluate(() => { const r = document.querySelector('.burger .nb').getBoundingClientRect(); return r.width >= 12 && r.height >= 12 && r.left >= -12 && r.top >= -12; })); await pg.screenshot({ path: `${out}/orders_badge.png` });
  ok('orders table has select-all + copy + excel', (await pg.locator('#o-all').count()) === 1 && (await pg.locator('#o-copy').count()) === 1 && (await pg.locator('a[href^="/orders.csv"]').count()) === 1 && (await pg.locator('.o-sel').count()) === 1);
  await pg.click('#o-copy'); await pg.waitForTimeout(300); let clip = await pg.evaluate(() => navigator.clipboard.readText()); let ln = clip.split('\n');
  ok('copy with no selection = header + all rows, tab separated', ln.length === 2 && ln[0].split('\t').length === 12 && ln[1].split('\t').length === 12 && ln[1].includes('07701234567') && (await pg.locator('#o-msg').innerText()).includes('1'));
  await pg.check('#o-all'); ok('select-all ticks every row + counter', (await pg.locator('.o-sel:checked').count()) === 1 && (await pg.locator('#o-n').innerText()).includes('1 محدد'));
  await pg.uncheck('#o-all'); ok('uncheck all resets counter', (await pg.locator('.o-sel:checked').count()) === 0 && (await pg.locator('#o-n').innerText()).includes('الكل'));
  const csv = await pg.evaluate(async () => { const r = await fetch('/orders.csv'); return { s: r.status, ct: r.headers.get('content-type'), cd: r.headers.get('content-disposition'), b: Array.from(new Uint8Array(await r.clone().arrayBuffer()).slice(0, 3)), t: await r.text() }; });
  ok('csv download = attachment with BOM + header', csv.s === 200 && csv.ct.startsWith('text/csv') && csv.cd.includes('attachment') && csv.b.join() === '239,187,191' && csv.t.includes('المحافظة'));
  await pg.screenshot({ path: `${out}/orders_page.png`, fullPage: true });
  // ---- صفحة الباقات
  await pg.goto(portal + '/plans'); ok('plans page shows 3 cards with monthly prices', (await pg.locator('.plan').count()) === 3 && (await pg.content()).includes('15$') && (await pg.content()).includes('25$'));
  ok('plans: subscribe buttons open whatsapp with plan text', (await pg.locator('.plan a.b[href^="https://wa.me/9647811317191?text="]').count()) === 3 && decodeURIComponent(await pg.locator('.plan a.b').first().getAttribute('href')).includes('أريد الاشتراك بباقة Starter'));
  ok('plans: no horizontal scroll at phone width', await pg.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)); await pg.screenshot({ path: `${out}/plans.png`, fullPage: true });
  // ---- الصفحة العامة (الخدمة المنفصلة)
  await pg.goto(relay + '/dress-abc123?utm_source=tiktok&utm_campaign=dress&ttclid=T1'); await pg.waitForLoadState('load');
  ok('public page loads with image (CSP img-src self)', await pg.evaluate(() => { const i = document.querySelector('.g img'); return i && i.complete && i.naturalWidth > 100; }));
  ok('no horizontal scroll at phone width', await pg.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
  ok('hidden source fields captured', (await pg.locator('input[name=utm_source]').inputValue()) === 'tiktok' && (await pg.locator('input[name=ttclid]').inputValue()) === 'T1');
  await pg.screenshot({ path: `${out}/public_top.png` }); await pg.screenshot({ path: `${out}/public_full.png`, fullPage: true });
  await pg.fill('input[name=name]', 'علي أحمد'); await pg.fill('input[name=phone]', '07701234567'); await pg.selectOption('select[name=gov]', 'بغداد'); await pg.fill('input[name=district]', 'الكرادة');
  await Promise.all([pg.waitForNavigation(), pg.click('form#order button[type=submit]')]); const t = await pg.content();
  ok('order submit shows thanks (queued: central offline in smoke)', t.includes('تم استلام طلبك')); await pg.screenshot({ path: `${out}/public_thanks.png` });
  const before = errs.length; const r = await pg.goto(relay + '/nope-123456'); ok('unknown slug 404', r.status() === 404); errs.splice(before);      // خطأ تحميل 404 متوقّع هنا
  await b.close();
  for (const s of steps) console.log((s[1] ? 'OK  ' : 'BAD ') + s[0]); console.log('console errors:', errs.slice(0, 5).length ? errs.slice(0, 5) : 'none');
  process.exit(steps.some(s => !s[1]) || errs.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
