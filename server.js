import express from 'express';
import QRCode from 'qrcode';
import { DatabaseSync } from 'node:sqlite';
import { randomBytes, randomInt, timingSafeEqual } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = process.env.PORT || 3000;
const AGENT_PASSWORD = process.env.AGENT_PASSWORD || 'barnda123';
const DB_PATH = process.env.DB_PATH || path.join(__dirname, 'data', 'barnda.db');

mkdirSync(path.dirname(DB_PATH), { recursive: true });
const db = new DatabaseSync(DB_PATH);
db.exec(`
  CREATE TABLE IF NOT EXISTS shops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#5b3a29',
    stamps_goal INTEGER NOT NULL DEFAULT 10,
    reward TEXT NOT NULL DEFAULT 'مكافأة مجانية',
    message TEXT NOT NULL DEFAULT 'مرّيت جنبنا؟ مكافأتك تنتظرك',
    logo TEXT,
    lat REAL,
    lng REAL,
    pin TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    shop_id INTEGER NOT NULL REFERENCES shops(id),
    stamps INTEGER NOT NULL DEFAULT 0,
    redeemed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id INTEGER NOT NULL,
    card_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
`);

const agentTokens = new Set();
const app = express();
app.use(express.json({ limit: '1mb' }));
app.use(express.static(path.join(__dirname, 'public')));

const safeEqual = (a, b) => {
  const x = Buffer.from(String(a));
  const y = Buffer.from(String(b));
  return x.length === y.length && timingSafeEqual(x, y);
};
const cookie = (req, name) =>
  (req.headers.cookie || '').split(/;\s*/).map((c) => c.split('=')).find(([k]) => k === name)?.[1];
const requireAgent = (req, res, next) =>
  agentTokens.has(cookie(req, 'agent')) ? next() : res.status(401).json({ error: 'غير مصرح' });

const shopBySlug = (slug) => db.prepare('SELECT * FROM shops WHERE slug = ?').get(slug);
const publicShop = ({ pin, id, ...s }) => s;
const isColor = (c) => /^#[0-9a-fA-F]{6}$/.test(c);
const isLogo = (l) => l == null || (/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(l) && l.length < 600_000);
const isCoord = (v, max) => v == null || (typeof v === 'number' && Math.abs(v) <= max);

const makeSlug = (name) => {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'shop';
  return `${base}-${randomBytes(2).toString('hex')}`;
};
const baseUrl = (req) => process.env.BASE_URL || `${req.protocol}://${req.get('host')}`;

function shopAuth(req, res, next) {
  const shop = shopBySlug(req.params.slug);
  if (!shop) return res.status(404).json({ error: 'المحل غير موجود' });
  if (!safeEqual(req.body?.pin ?? '', shop.pin)) return res.status(403).json({ error: 'الرمز غير صحيح' });
  req.shop = shop;
  next();
}

function validateShopFields(b, partial = false) {
  const errors = [];
  if (!partial || b.name !== undefined) if (!b.name || String(b.name).length > 60) errors.push('اسم المحل مطلوب (حد أقصى 60 حرف)');
  if (b.color !== undefined && !isColor(b.color)) errors.push('اللون غير صحيح');
  if (b.stamps_goal !== undefined && !(Number.isInteger(b.stamps_goal) && b.stamps_goal >= 2 && b.stamps_goal <= 30)) errors.push('عدد الأختام لازم بين 2 و30');
  if (b.reward !== undefined && (!b.reward || String(b.reward).length > 80)) errors.push('نص المكافأة مطلوب');
  if (b.message !== undefined && String(b.message).length > 120) errors.push('الرسالة طويلة');
  if (b.logo !== undefined && !isLogo(b.logo)) errors.push('الشعار غير صالح أو كبير');
  if (!isCoord(b.lat, 90) || !isCoord(b.lng, 180)) errors.push('الموقع غير صحيح');
  return errors;
}

// ---- agent ----
app.post('/api/agent/login', (req, res) => {
  if (!safeEqual(req.body?.password ?? '', AGENT_PASSWORD)) return res.status(403).json({ error: 'كلمة السر غير صحيحة' });
  const token = randomBytes(24).toString('hex');
  agentTokens.add(token);
  res.setHeader('Set-Cookie', `agent=${token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000`);
  res.json({ ok: true });
});

app.get('/api/agent/shops', requireAgent, (req, res) => {
  const rows = db.prepare(`
    SELECT s.*, (SELECT COUNT(*) FROM cards c WHERE c.shop_id = s.id) AS cards
    FROM shops s ORDER BY s.id DESC`).all();
  res.json(rows.map((r) => ({ ...r, logo: undefined, has_logo: !!r.logo })));
});

app.post('/api/agent/shops', requireAgent, (req, res) => {
  const b = req.body ?? {};
  const errors = validateShopFields(b);
  if (errors.length) return res.status(400).json({ error: errors.join('، ') });
  const slug = makeSlug(b.name);
  const pin = String(randomInt(1000, 10000));
  db.prepare(`INSERT INTO shops (slug, name, color, stamps_goal, reward, message, logo, lat, lng, pin)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).run(
    slug, String(b.name).trim(), b.color ?? '#5b3a29', b.stamps_goal ?? 10,
    String(b.reward ?? 'مكافأة مجانية').trim(), String(b.message ?? 'مرّيت جنبنا؟ مكافأتك تنتظرك').trim(),
    b.logo ?? null, b.lat ?? null, b.lng ?? null, pin);
  const base = baseUrl(req);
  res.status(201).json({
    slug, pin,
    customer_url: `${base}/c.html?s=${slug}`,
    cashier_url: `${base}/cashier.html?s=${slug}`,
    dashboard_url: `${base}/shop.html?s=${slug}`,
    qr: `${base}/qr/${slug}.svg`,
  });
});

// ---- public shop / customer ----
app.get('/api/shop/:slug', (req, res) => {
  const shop = shopBySlug(req.params.slug);
  if (!shop) return res.status(404).json({ error: 'المحل غير موجود' });
  res.json(publicShop(shop));
});

app.get('/qr/:file', async (req, res) => {
  const slug = req.params.file.replace(/\.svg$/, '');
  if (!shopBySlug(slug)) return res.status(404).end();
  const svg = await QRCode.toString(`${baseUrl(req)}/c.html?s=${slug}`, { type: 'svg', margin: 1 });
  res.type('image/svg+xml').send(svg);
});

app.post('/api/shop/:slug/card', (req, res) => {
  const shop = shopBySlug(req.params.slug);
  if (!shop) return res.status(404).json({ error: 'المحل غير موجود' });
  const code = String(randomInt(10_000_000, 100_000_000));
  db.prepare('INSERT INTO cards (code, shop_id) VALUES (?, ?)').run(code, shop.id);
  res.status(201).json({ code });
});

app.get('/api/card/:code', async (req, res) => {
  const card = db.prepare('SELECT * FROM cards WHERE code = ?').get(req.params.code);
  if (!card) return res.status(404).json({ error: 'البطاقة غير موجودة' });
  const shop = db.prepare('SELECT * FROM shops WHERE id = ?').get(card.shop_id);
  const qr = await QRCode.toString(card.code, { type: 'svg', margin: 1 });
  res.json({ code: card.code, stamps: card.stamps, redeemed: card.redeemed, qr, shop: publicShop(shop) });
});

// ---- cashier / shop owner (need shop PIN) ----
const findCard = (shop, code) => db.prepare('SELECT * FROM cards WHERE code = ? AND shop_id = ?').get(String(code ?? ''), shop.id);

app.post('/api/shop/:slug/stamp', shopAuth, (req, res) => {
  const card = findCard(req.shop, req.body.code);
  if (!card) return res.status(404).json({ error: 'بطاقة غير موجودة لهذا المحل' });
  if (card.stamps >= req.shop.stamps_goal) return res.status(409).json({ error: 'اكتملت الأختام، سلّم المكافأة أول', stamps: card.stamps, goal: req.shop.stamps_goal, reward_ready: true });
  db.prepare('UPDATE cards SET stamps = stamps + 1 WHERE id = ?').run(card.id);
  db.prepare("INSERT INTO events (shop_id, card_id, type) VALUES (?, ?, 'stamp')").run(req.shop.id, card.id);
  const stamps = card.stamps + 1;
  res.json({ stamps, goal: req.shop.stamps_goal, reward_ready: stamps >= req.shop.stamps_goal });
});

app.post('/api/shop/:slug/redeem', shopAuth, (req, res) => {
  const card = findCard(req.shop, req.body.code);
  if (!card) return res.status(404).json({ error: 'بطاقة غير موجودة لهذا المحل' });
  if (card.stamps < req.shop.stamps_goal) return res.status(409).json({ error: `ناقص ${req.shop.stamps_goal - card.stamps} أختام`, stamps: card.stamps });
  db.prepare('UPDATE cards SET stamps = 0, redeemed = redeemed + 1 WHERE id = ?').run(card.id);
  db.prepare("INSERT INTO events (shop_id, card_id, type) VALUES (?, ?, 'redeem')").run(req.shop.id, card.id);
  res.json({ ok: true, reward: req.shop.reward });
});

app.post('/api/shop/:slug/stats', shopAuth, (req, res) => {
  const id = req.shop.id;
  const one = (sql) => db.prepare(sql).get(id).n;
  res.json({
    shop: publicShop(req.shop),
    cards: one('SELECT COUNT(*) n FROM cards WHERE shop_id = ?'),
    stamps_total: one("SELECT COUNT(*) n FROM events WHERE shop_id = ? AND type = 'stamp'"),
    stamps_today: one("SELECT COUNT(*) n FROM events WHERE shop_id = ? AND type = 'stamp' AND date(at) = date('now')"),
    rewards: one("SELECT COUNT(*) n FROM events WHERE shop_id = ? AND type = 'redeem'"),
  });
});

app.put('/api/shop/:slug', shopAuth, (req, res) => {
  const { pin, ...b } = req.body;
  const errors = validateShopFields(b, true);
  if (errors.length) return res.status(400).json({ error: errors.join('، ') });
  const s = req.shop;
  db.prepare(`UPDATE shops SET name=?, color=?, stamps_goal=?, reward=?, message=?, logo=?, lat=?, lng=? WHERE id=?`).run(
    b.name ? String(b.name).trim() : s.name, b.color ?? s.color, b.stamps_goal ?? s.stamps_goal,
    b.reward ? String(b.reward).trim() : s.reward, b.message ?? s.message,
    b.logo !== undefined ? b.logo : s.logo, b.lat !== undefined ? b.lat : s.lat, b.lng !== undefined ? b.lng : s.lng, s.id);
  res.json({ ok: true });
});

app.use('/api', (req, res) => res.status(404).json({ error: 'غير موجود' }));

export { app };
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  app.listen(PORT, () => console.log(`Barnda demo on http://localhost:${PORT}`));
}
