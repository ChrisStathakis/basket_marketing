/* Player reel 2 — Steals, Blocks, Stocks.
 * Browser-rendered, 1080x1920, 30fps, silent.
 * Data: data/players/players_min5.json (min 5 games, min 10 MPG, through R14)
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

const ROOT = path.join(__dirname, '..', '..', '..');
const DATA = path.join(ROOT, 'data', 'players', 'players_min5.json');
const OUTDIR = path.join(ROOT, 'data', 'players', 'reels');
const OUT = path.join(OUTDIR, 'reel2_steals_blocks_stocks.mp4');
const TXT = path.join(OUTDIR, 'reel2_steals_blocks_stocks.txt');
const CSV = path.join(ROOT, 'data', 'players', 'reel2_fact_check.csv');
const TMP = path.join(__dirname, 'tmp', 'player_reel2');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const W = 1080, H = 1920, FPS = 30;
const DUR = { hook: 2.0, steals: 8.0, blocks: 8.0, stocks: 10.0, end: 2.0 };
const TOTAL = Object.values(DUR).reduce((a, b) => a + b, 0);

fs.mkdirSync(TMP, { recursive: true });
fs.mkdirSync(OUTDIR, { recursive: true });

const raw = JSON.parse(fs.readFileSync(DATA, 'utf8'));
const players = raw.players.filter((p) => p.min >= 10);

const short = (t) => String(t || '')
  .replace('Panathinaikos AKTOR Athens', 'Panathinaikos')
  .replace('Olympiacos Piraeus', 'Olympiacos')
  .replace('Kosner Baskonia Vitoria-Gasteiz', 'Baskonia')
  .replace('Crvena Zvezda Meridianbet Belgrade', 'Crvena Zvezda')
  .replace('Fenerbahce Tarfin Istanbul', 'Fenerbahce')
  .replace('Anadolu Efes Istanbul', 'Anadolu Efes')
  .replace('LDLC ASVEL Villeurbanne', 'ASVEL')
  .replace('Maccabi Rapyd Tel Aviv', 'Maccabi')
  .replace('Hapoel IBI Tel Aviv', 'Hapoel')
  .replace('Besiktas Fuzul Istanbul', 'Besiktas')
  .replace('Partizan Mozzart Bet Belgrade', 'Partizan')
  .replace('Paris Basketball', 'Paris')
  .replace('Valencia Basket', 'Valencia')
  .replace('Real Madrid', 'Real Madrid')
  .replace('FC Barcelona', 'Barcelona')
  .replace('FC Bayern Munich', 'Bayern')
  .replace('Virtus Bologna', 'Virtus')
  .replace('Zalgiris Kaunas', 'Zalgiris')
  .replace('Dubai Basketball', 'Dubai')
  .replace('Armani Olimpia Milan', 'Milano');

const ROMAN = /^(II|III|IV|V|JR|SR)$/;
const capPart = (w) => {
  if (!w) return w;
  const up = w.toUpperCase();
  if (ROMAN.test(up) || (w.length <= 2 && /^[A-Z]+$/.test(w))) return up;
  let s = w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  if (/^mc/i.test(s) && s.length > 4) s = 'Mc' + s.charAt(2).toUpperCase() + s.slice(3);
  if (/^mac/i.test(s) && s.length > 5) s = 'Mac' + s.charAt(3).toUpperCase() + s.slice(4);
  return s;
};
const capWord = (w) => String(w).split('-').map(capPart).join('-');
const fmtName = (n) => {
  if (!n.includes(',')) return n;
  const [last, first] = n.split(',');
  const t = (s) => s.trim().split(/\s+/).map(capWord).join(' ');
  return `${t(first)} ${t(last)}`;
};

const topBy = (key) => [...players]
  .sort((a, b) => (b[key] - a[key]) || (b.min - a.min) || a.player.localeCompare(b.player))
  .slice(0, 20);

const toRows = (list, key) => list.map((p, i) => ({
  rank: i + 1,
  name: fmtName(p.player),
  team: short(p.team),
  value: key === 'stl' ? p.stl : key === 'blk' ? p.blk : p.stocks,
  stl: p.stl,
  blk: p.blk,
  stocks: p.stocks,
  min: p.min,
}));

const steals = toRows(topBy('stl'), 'stl');
const blocks = toRows(topBy('blk'), 'blk');
const stocks = toRows(topBy('stocks'), 'stocks');

const core = {
  bg: '#060a12', orange: '#f97316', orange2: '#fb923c',
  green: '#34d399', sky: '#38bdf8', text: '#f8fafc', muted: '#94a3b8', dim: '#64748b',
};

const LOGO = `<svg viewBox="0 0 64 64" width="46" height="46" aria-hidden="true">
<defs><linearGradient id="csg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#ea580c"/></linearGradient></defs>
<rect x="2" y="2" width="60" height="60" rx="14" fill="url(#csg)"/>
<circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="2.5"/>
<path d="M12 32 H52 M32 12 V52 M18 18 Q32 32 18 46 M46 18 Q32 32 46 46" fill="none" stroke="#fff" stroke-width="2"/>
<rect x="38" y="38" width="14" height="14" rx="3" fill="#0f172a"/>
<rect x="41" y="44" width="2.5" height="6" rx="1" fill="#fff"/><rect x="45.5" y="41" width="2.5" height="9" rx="1" fill="#fff"/>
</svg>`;

const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden;background:${core.bg};color:${core.text};
  font-family:'Inter','Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;width:${W}px;height:${H}px;padding:56px 60px 44px;
  background:radial-gradient(900px 600px at 88% -10%,rgba(249,115,22,.13),transparent 62%),
             radial-gradient(700px 500px at -10% 110%,rgba(56,189,248,.08),transparent 60%),
             linear-gradient(165deg,#0a101c 0%,#060a12 48%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;
  background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);
  background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%)}
.top{position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:${core.dim};margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:${core.orange2}}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:${core.dim};margin-top:6px}
.rule{position:relative;z-index:2;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:absolute;left:60px;right:60px;top:150px;z-index:3;height:190px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:${core.orange2}}
.h1{font-size:78px;line-height:.94;font-weight:900;letter-spacing:-3.6px;margin-top:12px}
.sub{font-size:16px;line-height:1.45;color:${core.muted};font-weight:500;margin-top:10px}
.axis{position:absolute;left:60px;right:60px;top:326px;z-index:3;display:flex;justify-content:space-between;
  font-size:9px;font-weight:800;letter-spacing:1.8px;color:${core.dim}}
.chart{position:absolute;left:60px;right:60px;top:370px;height:1400px;z-index:2}
.row{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:10px}
.rank{width:44px;text-align:right;font-size:16px;font-weight:800;color:${core.orange2};font-variant-numeric:tabular-nums}
.who{width:280px;min-width:0}
.name{font-size:21px;font-weight:800;letter-spacing:-.2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#cbd5e1}
.team{font-size:11px;font-weight:600;color:${core.dim};margin-top:2px;white-space:nowrap;overflow:hidden}
.row.top .name{color:${core.text}}
.track{flex:1;height:18px;background:rgba(148,163,184,.10);border-radius:3px;overflow:hidden;position:relative}
.fill{position:absolute;left:0;top:0;bottom:0;width:0;border-radius:3px 0 0 3px}
.fill2{position:absolute;left:0;top:0;bottom:0;width:0;border-radius:0 3px 3px 0}
.val{width:128px;text-align:right;font-size:24px;font-weight:900;letter-spacing:-.6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.foot{position:absolute;left:60px;right:60px;bottom:44px;z-index:3;display:flex;justify-content:space-between;
  font-size:9px;font-weight:700;letter-spacing:1.7px;color:#334155;border-top:1px solid rgba(148,163,184,.10);padding-top:14px}
.foot b{color:${core.dim}}
.hookInner{position:absolute;left:60px;right:60px;top:250px;z-index:3}
.hookTitle{font-size:104px;line-height:.9;font-weight:900;letter-spacing:-6px;margin-top:18px}
.hookSub{font-size:21px;line-height:1.45;color:${core.muted};font-weight:500;margin-top:24px;max-width:820px}
.hookCards{display:flex;gap:12px;margin-top:38px}
.hookCard{flex:1;padding:18px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.hookName{font-size:10px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}
.hookVal{font-size:30px;font-weight:900;letter-spacing:-1px;margin-top:8px}
.hookMeta{font-size:10px;font-weight:700;color:${core.dim};margin-top:4px}
.hookNote{margin-top:22px;font-size:9px;font-weight:800;letter-spacing:2px;color:${core.dim}}
.endInner{position:absolute;left:60px;right:60px;top:300px;z-index:3}
.endTitle{font-size:92px;line-height:.92;font-weight:900;letter-spacing:-5px;margin-top:18px}
.endSub{font-size:18px;line-height:1.5;color:${core.muted};font-weight:500;margin-top:24px;max-width:840px}
.endCards{display:flex;gap:12px;margin-top:34px}
.endCard{flex:1;padding:16px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:rgba(15,23,42,.5)}
.endName{font-size:9px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}
.endVal{font-size:24px;font-weight:900;letter-spacing:-.8px;margin-top:6px}
`;

const header = () => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">DEFENSIVE LEADERBOARDS</div></div></div>
  <div class="season"><div class="a">2026-27</div><div class="b">MIN 5 GAMES · THROUGH R14</div></div>
</div><div class="rule"></div>`;

const footer = () => `<div class="foot"><span>MIN 5 GAMES · MIN 10 MPG · THROUGH R14</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>STOCKS = STL + BLK</span></div>`;

const pageShell = (body) => `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body><div class="page">${body}</div></body></html>`;

function hookHtml() {
  return pageShell(`${header()}
  <div class="hookInner" id="hookInner">
    <div class="kicker">THE OTHER END · 2026-27</div>
    <div class="hookTitle">STEALS.<br>BLOCKS.<br><span style="color:${core.orange2}">STOCKS.</span></div>
    <div class="hookSub">Top 20 defensive leaders · per game · min 5 games / 10 MPG.</div>
    <div class="hookCards">
      <div class="hookCard"><div class="hookName">VILDOZA · STL LEADER</div><div class="hookVal">1.8</div><div class="hookMeta">Partizan</div></div>
      <div class="hookCard"><div class="hookName">DIARRA · BLK LEADER</div><div class="hookVal">1.9</div><div class="hookMeta">Virtus</div></div>
      <div class="hookCard"><div class="hookName">KOLOKO · STOCKS LEADER</div><div class="hookVal">2.6</div><div class="hookMeta">Crvena Zvezda</div></div>
    </div>
    <div class="hookNote">DATA THROUGH ROUND 14 · SNAPSHOT 2026-12-05</div>
  </div>
  ${footer()}
  <script>window.setFrame = function(p){ document.getElementById('hookInner').style.transform = 'scale(' + (1 + 0.012 * p) + ')'; }; window.setFrame(0);</script>`);
}

function metricHtml(cfg) {
  const isStocks = cfg.key === 'stocks';
  const max = isStocks ? 3.0 : 2.0;
  const color = cfg.key === 'stl' ? core.sky : cfg.key === 'blk' ? core.orange : core.green;

  const rowHtml = cfg.rows.map((r, i) => `
    <div class="row ${r.rank <= 3 ? 'top' : ''}" id="row-${i}" style="transform:translateY(${i * 68}px)">
      <div class="rank">${String(r.rank).padStart(2, '0')}</div>
      <div class="who">
        <div class="name">${r.name}</div>
        <div class="team">${r.team}</div>
      </div>
      <div class="track">
        <div class="fill" id="fill-${i}" style="background:${isStocks ? core.sky : color}"></div>
        ${isStocks ? `<div class="fill2" id="fill2-${i}" style="background:${core.orange}"></div>` : ''}
      </div>
      <div class="val" id="val-${i}" style="color:${isStocks ? core.green : color}">0.0</div>
    </div>`).join('');

  return pageShell(`${header()}
  <div class="titleBlock">
    <div class="kicker">${cfg.kicker}</div>
    <div class="h1">${cfg.title}</div>
    <div class="sub">${cfg.sub}</div>
  </div>
  <div class="axis"><span>0</span><span>${max.toFixed(1)} ${cfg.unit}</span></div>
  <div class="chart">${rowHtml}</div>
  ${footer()}
  <script>
  const ROWS = ${JSON.stringify(cfg.rows)};
  const MAX = ${max};
  const IS_STOCKS = ${isStocks};
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const r1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
  const els = ROWS.map((r, i) => ({
    row: document.getElementById('row-' + i),
    fill: document.getElementById('fill-' + i),
    fill2: document.getElementById('fill2-' + i),
    val: document.getElementById('val-' + i),
  }));
  window.setFrame = function(t) {
    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i];
      const el = els[i];
      el.row.style.opacity = clamp((t - 0.1) / 0.4);
      const start = 0.6 + (19 - i) * 0.18;
      const p = easeOutCubic(clamp((t - start) / 0.7));
      if (IS_STOCKS) {
        const stlW = (r.stl / MAX) * p * 100;
        const blkW = (r.blk / MAX) * p * 100;
        el.fill.style.width = stlW.toFixed(2) + '%';
        el.fill2.style.left = stlW.toFixed(2) + '%';
        el.fill2.style.width = blkW.toFixed(2) + '%';
        el.val.textContent = r1(r.stocks * p);
      } else {
        el.fill.style.width = ((r.value / MAX) * p * 100).toFixed(2) + '%';
        el.val.textContent = r1(r.value * p);
      }
    }
  };
  window.setFrame(0);
  </script>`);
}

function endHtml() {
  return pageShell(`${header()}
  <div class="endInner">
    <div class="kicker">THE READ</div>
    <div class="endTitle">DEFENSE IS<br><span style="color:${core.orange2}">THE EDGE.</span></div>
    <div class="endSub">Stocks leaders: Christian Koloko 2.6, Aliou Diarra 2.5, Dan Oturu 2.2. Three different ways to disrupt a possession. Data through Round 14.</div>
    <div class="endCards">
      <div class="endCard"><div class="endName">KOLOKO · STOCKS</div><div class="endVal">2.6</div><div class="hookMeta">0.7 STL + 1.9 BLK</div></div>
      <div class="endCard"><div class="endName">DIARRA · STOCKS</div><div class="endVal">2.5</div><div class="hookMeta">0.6 STL + 1.9 BLK</div></div>
      <div class="endCard"><div class="endName">OTURU · STOCKS</div><div class="endVal">2.2</div><div class="hookMeta">0.9 STL + 1.3 BLK</div></div>
    </div>
  </div>
  ${footer()}
  <script>window.setFrame = function(p){ document.querySelector('.endInner').style.transform = 'scale(' + (1 + 0.008 * p) + ')'; }; window.setFrame(0);</script>`);
}

const run = (args, tag) => {
  const res = spawnSync(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', ...args], { encoding: 'utf8' });
  if (res.status !== 0) {
    console.error(`FFMPEG FAIL [${tag}]`);
    console.error(res.stderr);
    process.exit(1);
  }
};

async function renderScene(browser, html, dir, frames, isTimeline) {
  fs.mkdirSync(dir, { recursive: true });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGEERROR', path.basename(dir), e.message));
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await new Promise((r) => setTimeout(r, 250));
  for (let f = 0; f < frames; f++) {
    const p = f / Math.max(1, frames - 1);
    const t = isTimeline ? f / FPS : p;
    await page.evaluate((v) => window.setFrame(v), t);
    await page.screenshot({ path: path.join(dir, `f_${String(f).padStart(4, '0')}.jpg`), type: 'jpeg', quality: 95 });
  }
  const clip = path.join(TMP, `${path.basename(dir)}.mp4`);
  run([
    '-framerate', String(FPS), '-i', path.join(dir, 'f_%04d.jpg'),
    '-vf', `scale=${W}:${H}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p`,
    '-frames:v', String(frames), '-r', String(FPS),
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', clip,
  ], path.basename(dir));
  fs.rmSync(dir, { recursive: true, force: true });
  return clip;
}

(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage'],
  });

  const clips = [];
  clips.push(await renderScene(browser, hookHtml(), path.join(TMP, 'hook'), Math.round(DUR.hook * FPS), false));
  console.log('hook done');
  clips.push(await renderScene(browser, metricHtml({
    key: 'stl', kicker: 'CHART 01 · PRESSURE', title: 'STEALS',
    sub: 'Top 20 · per game · min 5 games / 10 MPG · through R14',
    unit: 'STL', rows: steals,
  }), path.join(TMP, 'steals'), Math.round(DUR.steals * FPS), true));
  console.log('steals done');
  clips.push(await renderScene(browser, metricHtml({
    key: 'blk', kicker: 'CHART 02 · RIM', title: 'BLOCKS',
    sub: 'Top 20 · per game · min 5 games / 10 MPG · through R14',
    unit: 'BLK', rows: blocks,
  }), path.join(TMP, 'blocks'), Math.round(DUR.blocks * FPS), true));
  console.log('blocks done');
  clips.push(await renderScene(browser, metricHtml({
    key: 'stocks', kicker: 'CHART 03 · TOTAL', title: 'STOCKS',
    sub: 'Steals + blocks · top 20 · per game · through R14',
    unit: 'STK', rows: stocks,
  }), path.join(TMP, 'stocks'), Math.round(DUR.stocks * FPS), true));
  console.log('stocks done');
  clips.push(await renderScene(browser, endHtml(), path.join(TMP, 'end'), Math.round(DUR.end * FPS), false));
  console.log('end done');

  await browser.close();

  const list = path.join(TMP, 'list.txt');
  fs.writeFileSync(list, clips.map((c) => `file '${c.replace(/\\/g, '/')}'`).join('\n'), 'utf8');
  run([
    '-f', 'concat', '-safe', '0', '-i', list,
    '-vf', `fade=t=in:st=0:d=0.35,fade=t=out:st=${(TOTAL - 0.6).toFixed(2)}:d=0.6,format=yuv420p`,
    '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-r', String(FPS),
    '-movflags', '+faststart', OUT,
  ], 'final');

  const txt = `Steals, blocks and stocks — the other end of the EuroLeague.

STEALS (per game):
1. Luca Vildoza 1.8
2. Tremont Waters 1.6
3. Alessandro Pajola 1.5

BLOCKS (per game):
1. Aliou Diarra 1.9
2. Christian Koloko 1.9
3. Austin Wiley 1.3

STOCKS = steals + blocks (per game):
1. Christian Koloko 2.6
2. Aliou Diarra 2.5
3. Dan Oturu 2.2

2026-27 · through Round 14 · min 5 games / 10 MPG · source: Catch & Stats

#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #Defense #Steals #Blocks #Stocks #BasketballData #DataViz #LucaVildoza #ChristianKoloko #AliouDiarra
`;
  fs.writeFileSync(TXT, txt, 'utf8');

  const r1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
  const csv = ['metric,rank,player,team,value,stl,blk,min_games,through_round',
    ...steals.map((r) => `steals,${r.rank},"${r.name}","${r.team}",${r1(r.value)},${r1(r.stl)},${r1(r.blk)},5,14`),
    ...blocks.map((r) => `blocks,${r.rank},"${r.name}","${r.team}",${r1(r.value)},${r1(r.stl)},${r1(r.blk)},5,14`),
    ...stocks.map((r) => `stocks,${r.rank},"${r.name}","${r.team}",${r1(r.value)},${r1(r.stl)},${r1(r.blk)},5,14`),
  ].join('\n');
  fs.writeFileSync(CSV, csv + '\n', 'utf8');

  const probe = spawnSync(ffprobe, ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt,color_range', '-of', 'json', OUT], { encoding: 'utf8' });
  console.log('FINAL', OUT);
  console.log(probe.stdout.trim());
  fs.rmSync(TMP, { recursive: true, force: true });
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
