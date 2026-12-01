// يُشغَّل من smoke_browser.py: node smoke_browser.js <base> <outdir> <snap-account-uuid>
const { chromium } = require('playwright'); const [base, out, snid] = process.argv.slice(2); const errs = []; const steps = [];
(async () => {
  const b = await chromium.launch(); const pg = await b.newPage({ viewport: { width: 390, height: 844 } });
  pg.on('console', m => { if (m.type() === 'error') errs.push(m.text()); }); pg.on('pageerror', e => errs.push(String(e)));
  const go = async (path, name, expect) => { const r = await pg.goto(base + path, { waitUntil: 'load' }); const ok = r.status() === 200 && (await pg.content()).includes(expect); await pg.waitForTimeout(1200); await pg.screenshot({ path: `${out}/${name}.png`, fullPage: name === 'fbshare' }); steps.push([path, ok, r.status()]); };
  await go('/login', 'login', 'كيف يشتغل؟'); await go('/signup', 'signup', 'رقم الهاتف');
  await pg.goto(base + '/login'); await pg.fill('input[name=email]', 'client@acme.com'); await pg.fill('input[name=password]', 'correct-horse-9'); await Promise.all([pg.waitForNavigation(), pg.click('button')]);
  steps.push(['login', new URL(pg.url()).pathname === '/', 200]); await pg.screenshot({ path: `${out}/dashboard.png` });
  await pg.goto(base + '/#menu'); await pg.waitForTimeout(400); steps.push(['menu: topup button disabled with coming-soon', await pg.evaluate(() => { const e = document.querySelector('.menu .topup'); return !!e && e.getAttribute('href') === '/topup' && /قيد التحديث/.test(e.textContent); }), 200]); await pg.screenshot({ path: `${out}/menu.png` }); await go('/topup', 'topup1', 'تعبئة رصيد'); await go('/topup/snapchat', 'topup2', 'تعبئة رصيد سناب شات'); await pg.screenshot({ path: `${out}/topup_snap.png`, fullPage: true });
  await go('/campaigns', 'campaigns', 'حملاتي'); await go('/launch', 'launch1', 'على أي منصة'); await go('/launch?p=tiktok', 'launch2', 'اختر الحساب'); await go('/account/tiktok/7593807340588253185', 'tiktok', 'تيك توك'); await go('/account/meta/act_1419858500253406', 'meta', 'فيسبوك'); await go('/account/meta/act_1419858500253406', 'meta2', 'فيسبوك'); await pg.selectOption('select[name=page_id]', '109876543210'); await pg.waitForTimeout(200);
  const vis = async (sel) => pg.evaluate((q) => { const e = document.querySelector(q); return !!e && getComputedStyle(e).display !== 'none'; }, sel);
  steps.push(['placements: no-instagram page hides ig/both', !(await vis('label[for=pl-ig]')) && !(await vis('label[for=pl-both]')) && await vis('label[for=pl-fb]'), 200]);
  await pg.selectOption('select[name=page_id]', '209876543210'); await pg.waitForTimeout(200);
  steps.push(['placements: instagram page shows all three', (await vis('label[for=pl-ig]')) && (await vis('label[for=pl-both]')) && (await vis('label[for=pl-fb]')), 200]);
  steps.push(['placements: ig page defaults to both', await pg.evaluate(() => document.getElementById('pl-both').checked), 200]);
  steps.push(['meta interest search box', await vis('#iq[data-plat=meta]') && await vis('#ib'), 200]); await pg.screenshot({ path: `${out}/meta_form.png`, fullPage: true });
  await go('/account/snapchat/' + snid, 'snapchat', 'سناب'); await go('/privacy', 'privacy', 'الخصوصية'); await go('/link/facebook-share', 'fbshare', 'اربط فيسبوك خطوة خطوة');
  await b.close();
  for (const s of steps) console.log((s[1] ? 'OK  ' : 'BAD ') + s[0] + ' ' + s[2]); console.log('console errors:', errs.slice(0, 5).length ? errs.slice(0, 5) : 'none');
  process.exit(steps.some(s => !s[1]) || errs.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
