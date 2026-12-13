/* Player reel 1 — Top 20 scorers by PPG, then the same 20 ranked by TS%.
 * Browser-rendered timeline (no ffmpeg zoompan), 1080x1920, 30fps, silent.
 *
 * Data: data/players/players_min5.json (Catch & Stats, 2026-27, min 5 games / 10 MPG)
 * Output: data/players/reels/reel1_top20_ppg_vs_ts.mp4
 *         data/players/reels/reel1_top20_ppg_vs_ts.txt
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

const ROOT = path.join(__dirname, '..', '..', '..');
const DATA = path.join(ROOT, 'data', 'players', 'players_min5.json');
const OUTDIR = path.join(ROOT, 'data', 'players', 'reels');
const OUT = path.join(OUTDIR, 'reel1_top20_ppg_vs_ts.mp4');
const TXT = path.join(OUTDIR, 'reel1_top20_ppg_vs_ts.txt');
const CSV = path.join(ROOT, 'data', 'players', 'reel1_fact_check.csv');
const TMP = path.join(__dirname, 'tmp', 'player_reel1');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const W = 1080, H = 1920, FPS = 30;
const DUR = { hook: 2.5, chart: 18.5, end: 3.0 };
const TOTAL = DUR.hook + DUR.chart + DUR.end;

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

const top = [...players]
  .sort((a, b) => (b.pts - a.pts) || (b.ts - a.ts) || (b.min - a.min))
  .slice(0, 20);
const tsSorted = [...top].sort((a, b) => (b.ts - a.ts) || (b.pts - a.pts) || (b.min - a.min));
const tsIndex = new Map(tsSorted.map((p, i) => [p.id, i]));

const rows = top.map((p, i) => {
  const tsRank = tsIndex.get(p.id) + 1;
  return {
    id: p.id,
    name: fmtName(p.player),
    team: short(p.team),
    ppg: +p.pts.toFixed(1),
    ts: +(p.ts * 100).toFixed(1),
    ppgRank: i + 1,
    tsRank,
    delta: tsRank - (i + 1),
    ppgIndex: i,
    tsIndex: tsIndex.get(p.id),
  };
});

const core = {
  bg: '#060a12',
  orange: '#f97316',
  orange2: '#fb923c',
  green: '#34d399',
  text: '#f8fafc',
  muted: '#94a3b8',
  dim: '#64748b',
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
             radial-gradient(700px 500px at -10% 110%,rgba(52,211,153,.07),transparent 60%),
             linear-gradient(165deg,#0a101c 0%,#060a12 48%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;
  background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);
  background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%)}
.court{position:absolute;right:-160px;bottom:-190px;width:760px;height:760px;opacity:.05;pointer-events:none}
.top{position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:${core.dim};margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:${core.orange2}}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:${core.dim};margin-top:6px}
.rule{position:relative;z-index:2;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:absolute;left:60px;right:60px;top:150px;z-index:3;height:200px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:${core.orange2}}
.h1{font-size:78px;line-height:.94;font-weight:900;letter-spacing:-3.6px;margin-top:12px}
.sub{font-size:16px;line-height:1.45;color:${core.muted};font-weight:500;margin-top:10px}
.axis{position:absolute;left:60px;right:60px;top:326px;z-index:3;display:flex;justify-content:space-between;
  font-size:9px;font-weight:800;letter-spacing:1.8px;color:${core.dim};pointer-events:none}
.chart{position:absolute;left:60px;right:60px;top:370px;height:1400px;z-index:2}
.row{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:10px}
.rank{width:44px;text-align:right;font-size:16px;font-weight:800;color:${core.orange2};font-variant-numeric:tabular-nums}
.who{width:280px;min-width:0}
.name{font-size:21px;font-weight:800;letter-spacing:-.2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#cbd5e1}
.team{font-size:11px;font-weight:600;color:${core.dim};margin-top:2px;white-space:nowrap;overflow:hidden}
.row.top .name{color:${core.text}}
.track{flex:1;height:18px;background:rgba(148,163,184,.10);border-radius:3px;overflow:hidden;position:relative}
.fill{height:100%;width:0;background:${core.orange};border-radius:3px}
.val{width:128px;height:30px;position:relative;text-align:right}
.v1,.v2{position:absolute;right:0;top:0;font-size:24px;font-weight:900;letter-spacing:-.6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.v2{opacity:0;color:${core.green}}
.badge{font-size:9px;font-weight:800;letter-spacing:.4px;margin-left:6px}
.overlay{position:absolute;inset:0;z-index:6;display:flex;align-items:center;justify-content:center;background:${core.bg};opacity:0;pointer-events:none}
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
.endInner{position:absolute;left:60px;right:60px;top:300px;z-index:3}
.endTitle{font-size:92px;line-height:.92;font-weight:900;letter-spacing:-5px;margin-top:18px}
.endSub{font-size:18px;line-height:1.5;color:${core.muted};font-weight:500;margin-top:24px;max-width:840px}
.endCards{display:flex;gap:12px;margin-top:34px}
.endCard{flex:1;padding:16px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:rgba(15,23,42,.5)}
.endName{font-size:9px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}
.endVal{font-size:24px;font-weight:900;letter-spacing:-.8px;margin-top:6px}
`;

const header = () => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">PLAYER LEADERBOARDS</div></div></div>
  <div class="season"><div class="a">2026-27</div><div class="b">MIN 5 GAMES · MIN 10 MPG</div></div>
</div><div class="rule"></div>`;

const footer = () => `<div class="foot"><span>MIN 5 GAMES · MIN 10 MPG</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>TS% = TRUE SHOOTING</span></div>`;

const pageShell = (body, cls = '') => `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${CSS}${cls}</style></head><body><div class="page">${body}</div></body></html>`;

function hookHtml() {
  return pageShell(`${header()}
  <div class="hookInner" id="hookInner">
    <div class="kicker">THE SAME 20 PLAYERS · TWO RANKINGS</div>
    <div class="hookTitle">20 SCORERS.<br><span style="color:${core.orange2}">TWO RANKINGS.</span></div>
    <div class="hookSub">Points per game vs true shooting. Volume first, efficiency second.</div>
    <div class="hookCards">
      <div class="hookCard"><div class="hookName">HIFI · PPG LEADER</div><div class="hookVal">20.4</div><div class="hookMeta">54.3% TS · 19TH</div></div>
      <div class="hookCard"><div class="hookName">VEZENKOV · PPG 2</div><div class="hookVal">20.2</div><div class="hookMeta">70.5% TS · 1ST</div></div>
      <div class="hookCard"><div class="hookName">MILLS · PPG 13</div><div class="hookVal">15.2</div><div class="hookMeta">69.8% TS · 2ND</div></div>
    </div>
  </div>
  ${footer()}
  <script>
  window.setFrame = function(p){ document.getElementById('hookInner').style.transform = 'scale(' + (1 + 0.012 * p) + ')'; };
  window.setFrame(0);
  </script>`);
}

function chartHtml() {
  const rowHtml = rows.map((r, i) => `
    <div class="row ${r.ppgRank <= 3 || r.tsRank <= 3 ? 'top' : ''}" id="row-${i}" style="transform:translateY(${i * 68}px)">
      <div class="rank" id="rank-${i}">${String(r.ppgRank).padStart(2, '0')}</div>
      <div class="who">
        <div class="name">${r.name}</div>
        <div class="team">${r.team}<span class="badge" id="badge-${i}"></span></div>
      </div>
      <div class="track"><div class="fill" id="fill-${i}"></div></div>
      <div class="val"><span class="v1" id="v1-${i}">0.0</span><span class="v2" id="v2-${i}">0.0%</span></div>
    </div>`).join('');

  return pageShell(`${header()}
  <div class="titleBlock" id="title1">
    <div class="kicker">CHART 01 · VOLUME</div>
    <div class="h1">POINTS PER GAME</div>
    <div class="sub">Top 20 · min 5 games / 10 MPG · 2026-27</div>
  </div>
  <div class="titleBlock" id="title2" style="opacity:0">
    <div class="kicker">CHART 02 · EFFICIENCY</div>
    <div class="h1">TRUE SHOOTING</div>
    <div class="sub">Same 20 players · min 5 games / 10 MPG</div>
  </div>
  <div class="axis" id="axis1"><span>0</span><span>22 PPG</span></div>
  <div class="axis" id="axis2" style="opacity:0"><span>0</span><span>80% TS</span></div>
  <div class="chart">${rowHtml}</div>
  <div class="overlay" id="overlay">
    <div style="text-align:center">
      <div class="kicker">SAME 20 PLAYERS</div>
      <div style="font-size:54px;line-height:.95;font-weight:900;letter-spacing:-2.8px;margin-top:14px">NOW RANKED BY<br><span style="color:${core.green}">TRUE SHOOTING</span></div>
    </div>
  </div>
  ${footer()}
  <script>
  const ROWS = ${JSON.stringify(rows)};
  const ROW_H = 68;
  const REVEAL_START = 0.8, REVEAL_STAGGER = 0.22, REVEAL_DUR = 0.8;
  const P1_END = 7.5, FADE_END = 8.0, P2_START = 8.8, P2_STAGGER = 0, P2_DUR = 0.5;

  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);

  const els = ROWS.map((r, i) => ({
    row: document.getElementById('row-' + i),
    rank: document.getElementById('rank-' + i),
    fill: document.getElementById('fill-' + i),
    v1: document.getElementById('v1-' + i),
    v2: document.getElementById('v2-' + i),
    badge: document.getElementById('badge-' + i),
  }));

  window.setFrame = function(t) {
    const t1 = document.getElementById('title1');
    const t2 = document.getElementById('title2');
    const ax1 = document.getElementById('axis1');
    const ax2 = document.getElementById('axis2');
    const ov = document.getElementById('overlay');

    let o1, o2, oo;
    if (t < P1_END) { o1 = 1; o2 = 0; oo = 0; }
    else if (t < FADE_END) { const f = clamp((t - P1_END) / 0.5); o1 = 1 - f; o2 = f; oo = 0; }
    else if (t < P2_START) { o1 = 0; o2 = 1; oo = 1; }
    else { o1 = 0; o2 = 1; oo = 1 - clamp((t - P2_START) / 0.35); }
    t1.style.opacity = o1; t2.style.opacity = o2; ax1.style.opacity = o1; ax2.style.opacity = o2; ov.style.opacity = oo;

    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i];
      const el = els[i];

      if (t < P1_END) {
        el.row.style.opacity = clamp((t - 0.15) / 0.45);
        el.row.style.transform = 'translateY(' + (r.ppgIndex * ROW_H) + 'px)';
        const start = REVEAL_START + (19 - r.ppgIndex) * REVEAL_STAGGER;
        const p = easeOutCubic(clamp((t - start) / REVEAL_DUR));
        el.fill.style.width = ((r.ppg / 22) * p * 100).toFixed(2) + '%';
        el.fill.style.background = '${core.orange}';
        el.v1.textContent = (r.ppg * p).toFixed(1);
        el.v1.style.opacity = 1;
        el.v2.style.opacity = 0;
        el.rank.textContent = String(r.ppgRank).padStart(2, '0');
        el.badge.textContent = '';
      } else if (t < FADE_END) {
        const f = clamp((t - P1_END) / 0.5);
        el.row.style.opacity = 1 - f;
      } else if (t < P2_START) {
        el.row.style.opacity = 0;
        el.row.style.transform = 'translateY(' + (r.tsIndex * ROW_H) + 'px)';
        el.rank.textContent = String(r.tsRank).padStart(2, '0');
        el.fill.style.width = '0%';
        el.fill.style.background = '${core.green}';
        el.v1.style.opacity = 0;
        el.v2.style.opacity = 1;
        el.v2.textContent = '0.0%';
        el.badge.textContent = '';
      } else {
        const start = P2_START + r.tsIndex * P2_STAGGER;
        const p = easeOutCubic(clamp((t - start) / P2_DUR));
        el.row.style.opacity = clamp((t - P2_START) / 0.3);
        el.row.style.transform = 'translateY(' + (r.tsIndex * ROW_H) + 'px)';
        el.fill.style.width = ((r.ts / 80) * p * 100).toFixed(2) + '%';
        el.fill.style.background = '${core.green}';
        el.v1.style.opacity = 0;
        el.v2.style.opacity = 1;
        el.v2.textContent = (r.ts * p).toFixed(1) + '%';
        el.rank.textContent = String(r.tsRank).padStart(2, '0');
        if (p > 0.9 && Math.abs(r.delta) >= 9) {
          el.badge.textContent = r.delta > 0 ? '▼' + r.delta : '▲' + Math.abs(r.delta);
          el.badge.style.color = r.delta > 0 ? '#f87171' : '${core.green}';
        } else {
          el.badge.textContent = '';
        }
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
    <div class="endTitle">VOLUME ISN'T<br><span style="color:${core.orange2}">EFFICIENCY.</span></div>
    <div class="endSub">Nadir Hifi leads the top 20 in points per game, but ranks 19th in true shooting. Sasha Vezenkov is the only player top-2 in both.</div>
    <div class="endCards">
      <div class="endCard"><div class="endName">HIFI · PPG LEADER</div><div class="endVal">20.4 → 54.3%</div><div class="hookMeta">PPG → TS% · 19TH</div></div>
      <div class="endCard"><div class="endName">MILLS · PPG 13</div><div class="endVal">15.2 → 69.8%</div><div class="hookMeta">PPG → TS% · 2ND</div></div>
      <div class="endCard"><div class="endName">PAYNE · PPG 19</div><div class="endVal">14.0 → 61.3%</div><div class="hookMeta">PPG → TS% · 10TH</div></div>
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

async function renderScene(page, html, dir, frames, isChart) {
  fs.mkdirSync(dir, { recursive: true });
  await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await new Promise((r) => setTimeout(r, 250));
  for (let f = 0; f < frames; f++) {
    const p = f / Math.max(1, frames - 1);
    const t = isChart ? f / FPS : p;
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
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1.5 });

  const hook = await renderScene(page, hookHtml(), path.join(TMP, 'hook'), Math.round(DUR.hook * FPS), false);
  console.log('hook done');
  const chart = await renderScene(page, chartHtml(), path.join(TMP, 'chart'), Math.round(DUR.chart * FPS), true);
  console.log('chart done');
  const end = await renderScene(page, endHtml(), path.join(TMP, 'end'), Math.round(DUR.end * FPS), false);
  console.log('end done');

  await browser.close();

  const list = path.join(TMP, 'list.txt');
  fs.writeFileSync(list, [hook, chart, end].map((c) => `file '${c.replace(/\\/g, '/')}'`).join('\n'), 'utf8');
  run([
    '-f', 'concat', '-safe', '0', '-i', list,
    '-vf', `fade=t=in:st=0:d=0.35,fade=t=out:st=${(TOTAL - 0.6).toFixed(2)}:d=0.6,format=yuv420p`,
    '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-r', String(FPS),
    '-movflags', '+faststart', OUT,
  ], 'final');

  // Caption + tags, 1 decimal.
  const txt = `Top 20 scorers by points per game — then the same 20 ranked by true shooting.

Nadir Hifi leads the group in scoring at 20.4 PPG, but his 54.3% TS ranks 19th of these 20.
Sasha Vezenkov is the only player top-2 in both: 20.2 PPG, 70.5% TS.
Patty Mills jumps from 13th in PPG to 2nd in TS% (15.2 PPG, 69.8%).
Antonio Blakeney: 18th in PPG → 6th in TS%.
Cameron Payne: 19th in PPG → 10th in TS%.

2026-27 · 14 games · min 5 games / 10 MPG · source: Catch & Stats
TS% = true shooting percentage. 60%+ is normal/elite, not an error.

#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #TrueShooting #BasketballData #DataViz #Scoring #Efficiency #NadirHifi #SashaVezenkov #PattyMills #AntonioBlakeney #CameronPayne
`;
  fs.writeFileSync(TXT, txt, 'utf8');

  const csv = ['ppg_rank,player,team,ppg,ts_pct,ts_rank,delta,min_games',
    ...rows.map((r) => `${r.ppgRank},"${r.name}","${r.team}",${r.ppg.toFixed(1)},${r.ts.toFixed(1)},${r.tsRank},${r.delta},5`)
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
