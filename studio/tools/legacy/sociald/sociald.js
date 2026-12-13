/* sociald — local posting service for the studio.
 * Keeps one Chrome instance with a persistent profile (log in once), exposes:
 *   GET  /health                 -> { ok, browser }
 *   POST /login {platform}       -> opens instagram.com / facebook.com
 *   POST /post  {platform, path, caption, kind, dryRun, pageUrl}
 *
 * Usage: node tools/sociald.js [--port 8790] [--headless]
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const ROOT = path.join(__dirname, '..');
const PROFILE = path.join(ROOT, 'build', 'tmp', 'social-profile');
const SHOTS = path.join(ROOT, 'publish', 'shots');
const LOG = path.join(ROOT, 'publish', 'log.jsonl');
fs.mkdirSync(SHOTS, { recursive: true });
fs.mkdirSync(path.dirname(LOG), { recursive: true });

const argv = process.argv.slice(2);
const arg = (n, d) => { const i = argv.indexOf('--' + n); return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : d; };
const PORT = Number(arg('port', 8790));
const HEADLESS = argv.includes('--headless');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function log(obj) {
  try { fs.appendFileSync(LOG, JSON.stringify({ ts: new Date().toISOString(), ...obj }) + '\n'); } catch (e) {}
}

let browser = null;
function browserAlive() {
  if (!browser) return false;
  if (typeof browser.connected === 'boolean') return browser.connected;
  if (typeof browser.isConnected === 'function') return browser.isConnected();
  return true;
}
async function getBrowser() {
  if (browserAlive()) return browser;
  browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: HEADLESS,
    userDataDir: PROFILE,
    defaultViewport: { width: 1440, height: 900 },
    args: ['--no-first-run', '--no-default-browser-check', '--disable-blink-features=AutomationControlled', '--start-maximized'],
  });
  return browser;
}

async function shot(page, name) {
  const f = path.join(SHOTS, `${Date.now()}_${name}.png`);
  try { await page.screenshot({ path: f }); } catch (e) {}
  return f;
}

// evaluate with retries — SPAs sometimes swap the main frame mid-call
async function safeEval(page, fn, arg, tries = 4) {
  let last;
  for (let i = 0; i < tries; i++) {
    try { return await page.evaluate(fn, arg); }
    catch (e) { last = e; await sleep(700); }
  }
  throw last || new Error('evaluate failed');
}

// click the first element whose visible text matches (any element, prefer buttons/roles)
async function clickText(page, needles, { timeout = 15000 } = {}) {
  const want = needles.map((s) => s.toLowerCase());
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const clicked = await safeEval(page, (want) => {
      const nodes = Array.from(document.querySelectorAll('div[role="button"],button,a,[role="menuitem"],span'));
      const vis = (el) => { const r = el.getBoundingClientRect(); return r.width > 2 && r.height > 2; };
      for (const el of nodes) {
        const t = (el.innerText || el.textContent || '').trim().toLowerCase();
        if (!t || t.length > 40) continue;
        if (want.some((w) => t === w || t.includes(w)) && vis(el)) { el.click(); return t; }
      }
      return null;
    }, want).catch(() => null);
    if (clicked) return clicked;
    await sleep(400);
  }
  throw new Error(`button not found: ${needles.join(' / ')}`);
}

async function uploadFile(page, file, { timeout = 20000 } = {}) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const input = await page.$('input[type=file]');
    if (input) { await input.uploadFile(file); return; }
    await sleep(400);
  }
  throw new Error('file input not found');
}

async function typeCaption(page, caption) {
  const handle = await page.evaluateHandle(() => {
    const eds = Array.from(document.querySelectorAll('div[contenteditable="true"], textarea'));
    return eds.find((el) => {
      const r = el.getBoundingClientRect();
      const al = (el.getAttribute('aria-label') || '').toLowerCase();
      return r.width > 40 && (al.includes('caption') || al.includes('write a caption') || el.tagName === 'TEXTAREA');
    }) || eds[eds.length - 1] || null;
  });
  const el = handle.asElement();
  if (!el) throw new Error('caption box not found');
  await el.click();
  await sleep(300);
  // type line by line so emoji/hashtags are not swallowed
  for (const line of caption.split('\n')) {
    await page.keyboard.type(line, { delay: 8 });
    await page.keyboard.down('Shift'); await page.keyboard.press('Enter'); await page.keyboard.up('Shift');
  }
  await sleep(500);
}

async function dismissCookies(page) {
  for (const t of ['allow all cookies', 'accept all', 'decline optional cookies', 'only allow essential cookies', 'allow essential and optional cookies']) {
    try { await clickText(page, [t], { timeout: 1200 }); await sleep(500); return; } catch (e) {}
  }
}

async function requireLogin(page, platform) {
  const logged = await safeEval(page, (p) => {
    const txt = document.body.innerText || '';
    if (p === 'instagram') {
      if (document.querySelector('input[name="username"]')) return false;
      return !!document.querySelector('svg[aria-label="New post"], svg[aria-label="Create"]');
    }
    if (document.querySelector('input[name="email"]') && /log in|sign up/i.test(txt) && !/what's on your mind/i.test(txt)) return false;
    return !/log in to facebook|create new account/i.test(txt);
  }, platform).catch(() => true);
  if (!logged) {
    const err = new Error(`not logged in on ${platform} — open http://127.0.0.1:${PORT}/login and sign in`);
    err.code = 'LOGIN';
    throw err;
  }
}

async function postInstagram(page, { file, caption, kind, dryRun }) {
  await page.goto('https://www.instagram.com/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(3500);
  await dismissCookies(page);
  await shot(page, 'ig_home');
  await requireLogin(page, 'instagram');

  // open the create dialog
  const svg = await page.$('svg[aria-label="New post"], svg[aria-label="Create"]');
  if (svg) await svg.click(); else await clickText(page, ['create', 'new post']);
  await sleep(1200);
  await shot(page, 'ig_menu');

  // choose Post / Reel
  try {
    await clickText(page, kind === 'reel' ? ['reel'] : ['post'], { timeout: 6000 });
  } catch (e) {
    // menu may not appear (older UI) -> continue
  }
  await sleep(1200);

  await uploadFile(page, file);
  await sleep(5000);
  await shot(page, 'ig_uploaded');

  // Next -> Next
  for (let i = 0; i < 2; i++) {
    try { await clickText(page, ['next'], { timeout: 20000 }); } catch (e) {}
    await sleep(2500);
  }
  await shot(page, 'ig_caption');

  await typeCaption(page, caption);
  await shot(page, 'ig_caption_typed');

  if (dryRun) return { ok: true, dryRun: true, step: 'ready-to-share' };

  await clickText(page, ['share', 'post'], { timeout: 20000 });
  await sleep(9000);
  await shot(page, 'ig_shared');

  const ok = await page.evaluate(() => /shared|ανάρτηση/i.test(document.body.innerText));
  return { ok, step: 'shared', note: ok ? '' : 'check screenshot' };
}

async function postFacebook(page, { file, caption, pageUrl, dryRun }) {
  await page.goto(pageUrl || 'https://www.facebook.com/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(4500);
  await dismissCookies(page);
  await shot(page, 'fb_home');
  await requireLogin(page, 'facebook');

  const chooserPromise = page.waitForFileChooser({ timeout: 20000 }).catch(() => null);
  await clickText(page, ['photo/video', 'φωτογραφία/βίντεο'], { timeout: 20000 });
  const chooser = await chooserPromise;
  if (chooser) { await chooser.accept([file]); }
  else { await uploadFile(page, file); }
  await sleep(6000);
  await shot(page, 'fb_uploaded');

  await typeCaption(page, caption);
  await shot(page, 'fb_caption_typed');

  if (dryRun) return { ok: true, dryRun: true, step: 'ready-to-publish' };

  await clickText(page, ['publish', 'post', 'δημοσίευση'], { timeout: 25000 });
  await sleep(12000);
  await shot(page, 'fb_published');
  return { ok: true, step: 'published', note: 'check the page' };
}

let busy = false;

async function handlePost(body) {
  const { platform, path: file, caption = '', kind = 'post', dryRun = true, pageUrl = '' } = body;
  if (!platform || !file) throw new Error('platform and path are required');
  const abs = path.isAbsolute(file) ? file : path.join(ROOT, file);
  if (!fs.existsSync(abs)) throw new Error(`file not found: ${abs}`);

  const b = await getBrowser();
  const page = await b.newPage();
  page.setDefaultTimeout(30000);
  try {
    const res = platform === 'instagram'
      ? await postInstagram(page, { file: abs, caption, kind, dryRun })
      : platform === 'facebook'
        ? await postFacebook(page, { file: abs, caption, pageUrl, dryRun })
        : (() => { throw new Error(`unknown platform: ${platform}`); })();
    return res;
  } catch (e) {
    const s = page.isClosed() ? '' : await shot(page, 'error');
    return { ok: false, error: String(e.message || e), login: e.code === 'LOGIN', screenshot: s };
  } finally {
    await sleep(1500);
    await page.close().catch(() => {});
  }
}

const server = http.createServer((req, res) => {
  const send = (code, obj) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  const u = new URL(req.url, `http://127.0.0.1:${PORT}`);
  if (req.method === 'GET' && u.pathname === '/') {
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
    return res.end(`<!doctype html><meta charset="utf-8"><title>sociald</title>
      <style>body{font:15px system-ui;background:#0b0f16;color:#e6edf7;padding:40px}a{color:#fb923c}</style>
      <h1>sociald</h1><p>Άνοιξε το ένα από τα δύο, κάνε login στο παράθυρο του Chrome και κλείσε το tab.</p>
      <p><a href="/login?platform=instagram">Login Instagram</a> · <a href="/login?platform=facebook">Login Facebook</a></p>
      <p><a href="/health">health</a></p>`);
  }
  if (req.method === 'GET' && u.pathname === '/login') {
    const platform = u.searchParams.get('platform') || 'instagram';
    (async () => {
      try {
        const b = await getBrowser();
        const page = await b.newPage();
        await page.goto(platform === 'facebook' ? 'https://www.facebook.com/' : 'https://www.instagram.com/', { waitUntil: 'domcontentloaded' });
        res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
        res.end(`<meta charset="utf-8"><body style="font:15px system-ui;background:#0b0f16;color:#e6edf7;padding:40px">
          Άνοιξε το παράθυρο του Chrome — κάνε login στο ${platform} και μετά κλείσε αυτό το tab.</body>`);
      } catch (e) { send(500, { ok: false, error: String(e.message || e) }); }
    })();
    return;
  }
  if (req.method === 'GET' && u.pathname === '/health') {
    return send(200, { ok: true, browser: browserAlive(), headless: HEADLESS, profile: PROFILE });
  }
  if (req.method === 'POST' && req.url.startsWith('/login')) {
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', async () => {
      try {
        const { platform = 'instagram' } = raw ? JSON.parse(raw) : {};
        const b = await getBrowser();
        const page = await b.newPage();
        await page.goto(platform === 'facebook' ? 'https://www.facebook.com/' : 'https://www.instagram.com/', { waitUntil: 'domcontentloaded' });
        send(200, { ok: true, url: page.url() });
      } catch (e) { send(500, { ok: false, error: String(e.message || e) }); }
    });
    return;
  }
  if (req.method === 'POST' && req.url.startsWith('/post')) {
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', async () => {
      if (busy) return send(429, { ok: false, error: 'another post is running' });
      busy = true;
      try {
        const body = raw ? JSON.parse(raw) : {};
        const out = await handlePost(body);
        log({ platform: body.platform, file: body.path, dryRun: body.dryRun, ...out });
        send(200, out);
      } catch (e) {
        log({ error: String(e.message || e) });
        send(500, { ok: false, error: String(e.message || e) });
      } finally { busy = false; }
    });
    return;
  }
  send(404, { ok: false, error: 'not found' });
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`sociald on http://127.0.0.1:${PORT}  (profile ${PROFILE})`);
  console.log(`  GET  /health\n  POST /login {platform}\n  POST /post {platform,path,caption,kind,dryRun,pageUrl}`);
});
