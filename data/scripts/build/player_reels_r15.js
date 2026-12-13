/* Catch & Stats — 2026-27 player reels, Round 15 snapshot.
 *
 * Five videos, same visual/technical logic as the R14 player reels:
 *   hook -> bar chart -> rank change -> second bar chart -> end card
 *   (defense video: steals -> blocks -> stacked stocks)
 *
 * 1080x1920, 30fps, silent, H.264. Data: data/players/players_r15.json
 * Source: localhost:5173/api (season 6, through Round 15, 150 games).
 *
 * Usage:
 *   node data/scripts/build/player_reels_r15.js            # all 5
 *   node data/scripts/build/player_reels_r15.js scoring    # one video
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

const ROOT = path.join(__dirname, '..', '..', '..');
const DATA = path.join(ROOT, 'data', 'players', 'players_r15.json');
const OUTDIR = path.join(ROOT, 'data', 'players', 'reels');
const CSV_DIR = path.join(ROOT, 'data', 'players');
const TMP_ROOT = path.join(__dirname, 'tmp', 'player_r15');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const W = 1080, H = 1920, FPS = 30;
const ROUND_LABEL = 'R15';
const SNAPSHOT = '2026-12-05';

fs.mkdirSync(OUTDIR, { recursive: true });
fs.mkdirSync(CSV_DIR, { recursive: true });
fs.mkdirSync(TMP_ROOT, { recursive: true });

const raw = JSON.parse(fs.readFileSync(DATA, 'utf8'));
const META = raw.meta;
const players = raw.players;

const C = {
  bg: '#060a12', orange: '#f97316', orange2: '#fb923c',
  green: '#34d399', sky: '#38bdf8', red: '#f87171',
  text: '#f8fafc', muted: '#94a3b8', dim: '#64748b',
};

const r1 = (x) => (Math.round(Number(x) * 10) / 10).toFixed(1);
const r2 = (x) => (Math.round(Number(x) * 100) / 100).toFixed(2);
const pad2 = (n) => String(n).padStart(2, '0');
const ordinal = (n) => {
  const s = ['TH', 'ST', 'ND', 'RD'];
  const v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
};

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
const LOWERCASE_PARTICLES = new Set(['DA', 'DE', 'DI', 'LA', 'LE', 'DOS', 'DAS']);
const capPart = (w) => {
  if (!w) return w;
  const up = w.toUpperCase();
  if (ROMAN.test(up) || (w.length <= 2 && /^[A-Z]+$/.test(w) && !LOWERCASE_PARTICLES.has(up))) return up;
  let s = w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  if (/^mc/i.test(s) && s.length > 4) s = 'Mc' + s.charAt(2).toUpperCase() + s.slice(3);
  if (/^mac/i.test(s) && s.length > 5) s = 'Mac' + s.charAt(3).toUpperCase() + s.slice(4);
  s = s.replace(/'(\w)/g, (_, c) => "'" + c.toUpperCase());
  return s;
};
const capWord = (w) => String(w).split('-').map(capPart).join('-');
const fmtName = (n) => {
  if (!n.includes(',')) return n;
  const [last, first] = n.split(',');
  const t = (s) => s.trim().split(/\s+/).map(capWord).join(' ');
  return `${t(first)} ${t(last)}`;
};
const nameClass = (name) => {
  if (name.length > 22) return 'xlong';
  if (name.length > 17) return 'long';
  return '';
};

players.forEach((p) => { p.display = fmtName(p.player); p.teamShort = short(p.team); });

const cmp = (key, ties = []) => (a, b) => {
  let d = b[key] - a[key];
  if (d) return d;
  for (const k of ties) {
    d = b[k] - a[k];
    if (d) return d;
  }
  return a.display.localeCompare(b.display);
};

const topBy = (pool, key, n, ties = []) => [...pool].sort(cmp(key, ties)).slice(0, n);
const rankIn = (list, key, ties = []) => new Map(
  [...list].sort(cmp(key, ties)).map((p, i) => [p.id, i + 1])
);

function buildRankVideo(cfg) {
  const pool = players.filter(cfg.filter);
  const primary = topBy(pool, cfg.primary.key, cfg.n, cfg.primary.ties || []);
  const primaryRank = new Map(primary.map((p, i) => [p.id, i + 1]));
  const secondaryRank = rankIn(primary, cfg.secondary.key, cfg.secondary.ties || []);
  const primaryOrder = new Map(primary.map((p, i) => [p.id, i]));

  const rows = primary.map((p) => ({
    id: p.id, name: p.display, team: p.teamShort, gp: p.gp,
    primary: p[cfg.primary.key], secondary: p[cfg.secondary.key],
    primaryRank: primaryRank.get(p.id),
    secondaryRank: secondaryRank.get(p.id),
    primaryIndex: primaryOrder.get(p.id),
    secondaryIndex: secondaryRank.get(p.id) - 1,
    delta: secondaryRank.get(p.id) - primaryRank.get(p.id),
  }));
  const secondaryRows = [...rows].sort((a, b) => a.secondaryIndex - b.secondaryIndex);
  return { rows, secondaryRows, byName: new Map(rows.map((r) => [r.name, r])) };
}

function buildStocksVideo() {
  const steals = topBy(players, 'stl', 20, ['min']).map((p, i) => ({
    id: p.id, rank: i + 1, name: p.display, team: p.teamShort, gp: p.gp,
    value: p.stl, stl: p.stl, blk: p.blk, stocks: p.stocks,
  }));
  const blocks = topBy(players, 'blk', 20, ['min']).map((p, i) => ({
    id: p.id, rank: i + 1, name: p.display, team: p.teamShort, gp: p.gp,
    value: p.blk, stl: p.stl, blk: p.blk, stocks: p.stocks,
  }));
  const stocks = topBy(players, 'stocks', 20, ['min']).map((p, i) => ({
    id: p.id, rank: i + 1, name: p.display, team: p.teamShort, gp: p.gp,
    value: p.stocks, stl: p.stl, blk: p.blk, stocks: p.stocks,
  }));
  return { steals, blocks, stocks, byName: new Map(stocks.map((r) => [r.name, r])) };
}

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
html,body{width:${W}px;height:${H}px;overflow:hidden;background:${C.bg};color:${C.text};
  font-family:'Inter','Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;width:${W}px;height:${H}px;padding:56px 60px 44px;
  background:radial-gradient(900px 600px at 88% -10%,rgba(249,115,22,.13),transparent 62%),
             radial-gradient(700px 500px at -10% 110%,rgba(52,211,153,.07),transparent 60%),
             linear-gradient(165deg,#0a101c 0%,#060a12 48%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;
  background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);
  background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%)}
.top{position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:${C.dim};margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:${C.orange2}}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:${C.dim};margin-top:6px}
.rule{position:relative;z-index:2;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:absolute;left:60px;right:60px;top:150px;z-index:3;height:190px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:${C.orange2}}
.h1{font-size:78px;line-height:.94;font-weight:900;letter-spacing:-3.6px;margin-top:12px}
.sub{font-size:16px;line-height:1.45;color:${C.muted};font-weight:500;margin-top:10px}
.axis{position:absolute;left:60px;right:60px;top:326px;z-index:3;display:flex;justify-content:space-between;
  font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.dim};pointer-events:none}
.chart{position:absolute;left:60px;right:60px;top:370px;height:1400px;z-index:2}
.row{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:10px}
.rank{width:44px;text-align:right;font-size:16px;font-weight:800;color:${C.orange2};font-variant-numeric:tabular-nums}
.who{width:300px;min-width:0}
.name{font-size:21px;font-weight:800;letter-spacing:-.2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#cbd5e1}
.name.long{font-size:18px}
.name.xlong{font-size:16px}
.team{font-size:11px;font-weight:600;color:${C.dim};margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row.top .name{color:${C.text}}
.track{flex:1;height:18px;background:rgba(148,163,184,.10);border-radius:3px;overflow:hidden;position:relative}
.fill{position:absolute;left:0;top:0;bottom:0;width:0;border-radius:3px 0 0 3px}
.fill2{position:absolute;left:0;top:0;bottom:0;width:0;border-radius:0 3px 3px 0}
.val{width:128px;height:30px;position:relative;text-align:right}
.v1,.v2{position:absolute;right:0;top:0;font-size:24px;font-weight:900;letter-spacing:-.6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.badge{font-size:9px;font-weight:800;letter-spacing:.4px;margin-left:6px}
.foot{position:absolute;left:60px;right:60px;bottom:44px;z-index:3;display:flex;justify-content:space-between;
  font-size:9px;font-weight:700;letter-spacing:1.7px;color:#334155;border-top:1px solid rgba(148,163,184,.10);padding-top:14px}
.foot b{color:${C.dim}}
.hookInner{position:absolute;left:60px;right:60px;top:250px;z-index:3}
.hookTitle{font-size:104px;line-height:.9;font-weight:900;letter-spacing:-6px;margin-top:18px}
.hookSub{font-size:21px;line-height:1.45;color:${C.muted};font-weight:500;margin-top:24px;max-width:820px}
.hookCards{display:flex;gap:12px;margin-top:38px}
.hookCard{flex:1;padding:18px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.hookName{font-size:10px;font-weight:800;letter-spacing:1.4px;color:${C.orange2}}
.hookVal{font-size:30px;font-weight:900;letter-spacing:-1px;margin-top:8px}
.hookMeta{font-size:10px;font-weight:700;color:${C.dim};margin-top:4px}
.hookNote{margin-top:22px;font-size:9px;font-weight:800;letter-spacing:2px;color:${C.dim}}
.endInner{position:absolute;left:60px;right:60px;top:300px;z-index:3}
.endTitle{font-size:92px;line-height:.92;font-weight:900;letter-spacing:-5px;margin-top:18px}
.endSub{font-size:18px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:24px;max-width:840px}
.endCards{display:flex;gap:12px;margin-top:34px}
.endCard{flex:1;padding:16px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:rgba(15,23,42,.5)}
.endName{font-size:9px;font-weight:800;letter-spacing:1.4px;color:${C.orange2}}
.endVal{font-size:24px;font-weight:900;letter-spacing:-.8px;margin-top:6px}
.rcWrap{position:absolute;left:60px;right:60px;top:390px;height:1400px;z-index:2}
.rcCol{position:absolute;top:0;width:240px;height:1400px}
.rcLeft{left:0}
.rcRight{right:0}
.rcHead{font-size:9px;font-weight:800;letter-spacing:2px;margin-bottom:8px}
.rcRow{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:7px}
.rcRank{width:24px;text-align:right;font-size:12px;font-weight:800;font-variant-numeric:tabular-nums}
.rcName{flex:1;min-width:0;font-size:15px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#94a3b8}
.rcName.hot{color:${C.text}}
.rcDelta{font-size:9px;font-weight:800;margin-left:3px;white-space:nowrap}
.rcLines{position:absolute;left:240px;top:0;width:460px;height:1400px;overflow:visible}
.rcLegend{position:absolute;left:0;right:0;bottom:6px;display:flex;justify-content:center;gap:22px;
  font-size:9px;font-weight:800;letter-spacing:2px;color:${C.dim}}
`;

const header = (tag) => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">${tag}</div></div></div>
  <div class="season"><div class="a">2026-27</div><div class="b">MIN 5 GAMES · THROUGH ${ROUND_LABEL}</div></div>
</div><div class="rule"></div>`;

const footer = (left, right) => `<div class="foot"><span>${left}</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>${right}</span></div>`;

const pageShell = (body) => `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body><div class="page">${body}</div></body></html>`;

function hookHtml(cfg) {
  const cards = cfg.hook.cards.map((c) => `<div class="hookCard"><div class="hookName">${c.name}</div><div class="hookVal">${c.value}</div><div class="hookMeta">${c.meta}</div></div>`).join('');
  return pageShell(`${header(cfg.tag)}
  <div class="hookInner" id="hookInner">
    <div class="kicker">${cfg.hook.kicker}</div>
    <div class="hookTitle">${cfg.hook.title}</div>
    <div class="hookSub">${cfg.hook.sub}</div>
    <div class="hookCards">${cards}</div>
    <div class="hookNote">DATA THROUGH ROUND 15 · SNAPSHOT ${SNAPSHOT}</div>
  </div>
  ${footer(cfg.footerLeft, cfg.footerRight)}
  <script>window.setFrame = function(p){ document.getElementById('hookInner').style.transform = 'scale(' + (1 + 0.012 * p) + ')'; }; window.setFrame(0);</script>`);
}

function barChartHtml(cfg, scene) {
  const n = cfg.rows.length;
  const step = 68;
  const offset = Math.max(0, Math.round((1400 - n * step) / 2));
  const rowsHtml = cfg.rows.map((r, i) => `
    <div class="row ${i < 3 ? 'top' : ''}" id="row-${i}" style="top:${offset + i * step}px">
      <div class="rank">${pad2(r.rank)}</div>
      <div class="who">
        <div class="name ${nameClass(r.name)}">${r.name}</div>
        <div class="team">${r.team}<span class="badge" id="badge-${i}"></span></div>
      </div>
      <div class="track"><div class="fill" id="fill-${i}" style="background:${scene.color}"></div></div>
      <div class="val" id="val-${i}" style="color:${scene.color}">0.0</div>
    </div>`).join('');

  return pageShell(`${header(cfg.tag)}
  <div class="titleBlock">
    <div class="kicker">${scene.kicker}</div>
    <div class="h1">${scene.title}</div>
    <div class="sub">${scene.sub}</div>
  </div>
  <div class="axis"><span>0</span><span>${scene.axis}</span></div>
  <div class="chart">${rowsHtml}</div>
  ${footer(cfg.footerLeft, cfg.footerRight)}
  <script>
  const ROWS = ${JSON.stringify(cfg.rows)};
  const MAX = ${scene.max};
  const SUFFIX = ${JSON.stringify(scene.suffix || '')};
  const SHOW_BADGE = ${scene.showBadge ? 'true' : 'false'};
  const DELTA_MIN = ${scene.deltaMin || 5};
  const DEC = ${scene.decimals || 1};
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const rN = (x) => (Math.round(x * Math.pow(10, DEC)) / Math.pow(10, DEC)).toFixed(DEC);
  const els = ROWS.map((r, i) => ({
    row: document.getElementById('row-' + i),
    fill: document.getElementById('fill-' + i),
    val: document.getElementById('val-' + i),
    badge: document.getElementById('badge-' + i),
  }));
  window.setFrame = function(t) {
    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i];
      const el = els[i];
      el.row.style.opacity = clamp((t - 0.1) / 0.45);
      const start = 0.6 + (ROWS.length - 1 - i) * 0.18;
      const p = easeOutCubic(clamp((t - start) / 0.7));
      el.fill.style.width = ((r.value / MAX) * p * 100).toFixed(2) + '%';
      el.val.textContent = rN(r.value * p) + SUFFIX;
      if (SHOW_BADGE && r.delta !== undefined && Math.abs(r.delta) >= DELTA_MIN) {
        el.badge.textContent = r.delta > 0 ? '▼' + r.delta : '▲' + Math.abs(r.delta);
        el.badge.style.color = r.delta > 0 ? '${C.red}' : '${C.green}';
      }
    }
  };
  window.setFrame(0);
  </script>`);
}

function stackedStocksHtml(cfg, scene) {
  const n = cfg.rows.length;
  const step = 68;
  const offset = Math.max(0, Math.round((1400 - n * step) / 2));
  const rowsHtml = cfg.rows.map((r, i) => `
    <div class="row ${i < 3 ? 'top' : ''}" id="row-${i}" style="top:${offset + i * step}px">
      <div class="rank">${pad2(r.rank)}</div>
      <div class="who">
        <div class="name ${nameClass(r.name)}">${r.name}</div>
        <div class="team">${r.team}</div>
      </div>
      <div class="track">
        <div class="fill" id="fill-${i}" style="background:${C.sky}"></div>
        <div class="fill2" id="fill2-${i}" style="background:${C.orange}"></div>
      </div>
      <div class="val" id="val-${i}" style="color:${C.green}">0.0</div>
    </div>`).join('');

  return pageShell(`${header(cfg.tag)}
  <div class="titleBlock">
    <div class="kicker">${scene.kicker}</div>
    <div class="h1">${scene.title}</div>
    <div class="sub">${scene.sub}</div>
  </div>
  <div class="axis"><span>0</span><span>${scene.axis}</span></div>
  <div class="chart">${rowsHtml}</div>
  ${footer(cfg.footerLeft, cfg.footerRight)}
  <script>
  const ROWS = ${JSON.stringify(cfg.rows)};
  const MAX = ${scene.max};
  const DEC = ${scene.decimals || 2};
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const rN = (x) => (Math.round(x * Math.pow(10, DEC)) / Math.pow(10, DEC)).toFixed(DEC);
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
      const start = 0.6 + (ROWS.length - 1 - i) * 0.18;
      const p = easeOutCubic(clamp((t - start) / 0.7));
      const stlW = (r.stl / MAX) * p * 100;
      const blkW = (r.blk / MAX) * p * 100;
      el.fill.style.width = stlW.toFixed(2) + '%';
      el.fill2.style.left = stlW.toFixed(2) + '%';
      el.fill2.style.width = blkW.toFixed(2) + '%';
      el.val.textContent = rN(r.stocks * p);
    }
  };
  window.setFrame(0);
  </script>`);
}

function rankChangeHtml(cfg, scene) {
  const RC_H = 1400, ROW_H = 64;
  const rcTop = Math.max(40, Math.round((RC_H - cfg.rows.length * ROW_H) / 2));
  const highlight = new Set(cfg.highlight || []);
  const leftRows = cfg.rows.map((r, i) => `
    <div class="rcRow" style="top:${rcTop + i * ROW_H}px">
      <div class="rcRank" style="color:${C.orange2}">${pad2(r.primaryRank)}</div>
      <div class="rcName ${highlight.has(r.name) ? 'hot' : ''}">${r.name}</div>
    </div>`).join('');
  const rightRows = cfg.secondaryRows.map((r, i) => {
    const hot = highlight.has(r.name);
    const col = r.delta > 0 ? C.red : C.green;
    const badge = hot ? `<span class="rcDelta" style="color:${col}">${r.delta > 0 ? '▼' + r.delta : '▲' + Math.abs(r.delta)}</span>` : '';
    return `<div class="rcRow" style="top:${rcTop + i * ROW_H}px">
      <div class="rcRank" style="color:${C.green}">${pad2(r.secondaryRank)}</div>
      <div class="rcName ${hot ? 'hot' : ''}">${r.name}</div>${badge}
    </div>`;
  }).join('');
  const paths = cfg.rows.map((r) => {
    const y1 = rcTop + r.primaryIndex * ROW_H + 30;
    const y2 = rcTop + r.secondaryIndex * ROW_H + 30;
    const hot = highlight.has(r.name);
    const col = r.delta > 0 ? C.red : C.green;
    const stroke = hot ? col : 'rgba(148,163,184,.20)';
    const width = hot ? 3.2 : 1.6;
    return `<path class="rcLine" d="M 0 ${y1} C 110 ${y1}, 350 ${y2}, 460 ${y2}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="round" data-hot="${hot ? 1 : 0}" />`;
  }).join('');

  return pageShell(`${header(cfg.tag)}
  <div class="titleBlock">
    <div class="kicker">${scene.kicker}</div>
    <div class="h1">${scene.title}</div>
    <div class="sub">${scene.sub}</div>
  </div>
  <div class="rcWrap">
    <div class="rcCol rcLeft">
      <div class="rcHead" style="color:${C.orange2}">${scene.leftLabel}</div>
      ${leftRows}
    </div>
    <svg class="rcLines" viewBox="0 0 460 1400" preserveAspectRatio="none">${paths}</svg>
    <div class="rcCol rcRight">
      <div class="rcHead" style="color:${C.green}">${scene.rightLabel}</div>
      ${rightRows}
    </div>
    <div class="rcLegend"><span>▼ DROP</span><span>▲ RISE</span></div>
  </div>
  ${footer(cfg.footerLeft, cfg.footerRight)}
  <script>
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const lines = [...document.querySelectorAll('.rcLine')].map((el, i) => ({ el, i, len: el.getTotalLength(), hot: el.dataset.hot === '1' }));
  lines.forEach((l) => { l.el.style.strokeDasharray = l.len; l.el.style.strokeDashoffset = l.len; });
  window.setFrame = function(t) {
    document.querySelectorAll('.rcCol').forEach((el) => { el.style.opacity = clamp(t / 0.4); });
    lines.forEach((l) => {
      const p = easeOutCubic(clamp((t - 0.5 - l.i * 0.06) / 0.8));
      l.el.style.strokeDashoffset = l.len * (1 - p);
      l.el.style.opacity = l.hot ? 1 : 0.20;
    });
    document.querySelectorAll('.rcDelta').forEach((el) => { el.style.opacity = clamp((t - 2.1) / 0.4); });
  };
  window.setFrame(0);
  </script>`);
}

function endHtml(cfg) {
  const cards = cfg.end.cards.map((c) => `<div class="endCard"><div class="endName">${c.name}</div><div class="endVal">${c.value}</div><div class="hookMeta">${c.meta}</div></div>`).join('');
  return pageShell(`${header(cfg.tag)}
  <div class="endInner">
    <div class="kicker">THE READ</div>
    <div class="endTitle">${cfg.end.title}</div>
    <div class="endSub">${cfg.end.sub}</div>
    <div class="endCards">${cards}</div>
  </div>
  ${footer(cfg.footerLeft, cfg.footerRight)}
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
  const clip = path.join(path.dirname(dir), `${path.basename(dir)}.mp4`);
  run([
    '-framerate', String(FPS), '-i', path.join(dir, 'f_%04d.jpg'),
    '-vf', `scale=${W}:${H}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p`,
    '-frames:v', String(frames), '-r', String(FPS),
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', clip,
  ], path.basename(dir));
  fs.rmSync(dir, { recursive: true, force: true });
  await page.close();
  return clip;
}

function writeCaption(video, data) {
  const txtPath = path.join(OUTDIR, video.caption);
  fs.writeFileSync(txtPath, video.buildCaption(data) + '\n', 'utf8');
  return txtPath;
}

function writeFactCheck(video, data) {
  const csvPath = path.join(CSV_DIR, video.csv);
  fs.writeFileSync(csvPath, video.buildCsv(data) + '\n', 'utf8');
  return csvPath;
}

const VIDEOS = [
  {
    key: 'scoring',
    tag: 'PLAYER LEADERBOARDS',
    out: 'r15_reel1_scoring_volume_vs_efficiency.mp4',
    caption: 'r15_reel1_scoring_volume_vs_efficiency.txt',
    csv: 'r15_reel1_fact_check.csv',
    footerLeft: 'MIN 5 GAMES · MIN 10 MPG · THROUGH R15',
    footerRight: 'TS% = TRUE SHOOTING',
    filter: () => true,
    n: 20,
    primary: { key: 'pts', ties: ['ts', 'min'] },
    secondary: { key: 'ts', ties: ['pts', 'min'] },
    highlight: ['Nadir Hifi', 'Sasha Vezenkov', 'Patty Mills', 'Lonnie Walker IV', 'Carsen Edwards', 'Evan Fournier'],
    durations: { hook: 2, primary: 10, rank: 4, secondary: 10, end: 2 },
    primaryScene: {
      kicker: 'CHART 01 · VOLUME', title: 'POINTS PER GAME',
      sub: 'Top 20 · min 5 games / 10 MPG · through R15',
      axis: '22 PPG', max: 22, color: C.orange, suffix: '',
    },
    secondaryScene: {
      kicker: 'CHART 02 · EFFICIENCY', title: 'TRUE SHOOTING',
      sub: 'Same 20 players · min 5 games / 10 MPG · through R15',
      axis: '80% TS', max: 80, color: C.green, suffix: '%',
      showBadge: true, deltaMin: 5,
    },
    rankScene: {
      kicker: 'THE RANK CHANGE', title: 'SAME 20.<br>NEW ORDER.',
      sub: 'How the top 20 move when the metric changes · min 5 games / 10 MPG · through R15',
      leftLabel: 'POINTS PER GAME', rightLabel: 'TRUE SHOOTING',
    },
    hook: {
      kicker: 'THE SAME 20 PLAYERS · TWO RANKINGS',
      title: '20 SCORERS.<br><span style="color:' + C.orange2 + '">TWO RANKINGS.</span>',
      sub: 'Points per game vs true shooting. Volume first, efficiency second.',
      cards: [
        { name: 'HIFI · PPG LEADER', value: '20.3', meta: '53.5% TS · 20TH' },
        { name: 'VEZENKOV · PPG 2', value: '19.8', meta: '70.5% TS · 1ST' },
        { name: 'MILLS · PPG 13', value: '15.2', meta: '69.8% TS · 2ND' },
      ],
    },
    end: {
      title: 'VOLUME ISN\'T<br><span style="color:' + C.orange2 + '">EFFICIENCY.</span>',
      sub: 'Nadir Hifi leads the top 20 in points per game, but ranks 20th in true shooting. Sasha Vezenkov is the only player top-2 in both. Data through Round 15.',
      cards: [
        { name: 'HIFI · PPG LEADER', value: '20.3 → 53.5%', meta: 'PPG → TS% · 20TH' },
        { name: 'MILLS · PPG 13', value: '15.2 → 69.8%', meta: 'PPG → TS% · 2ND' },
        { name: 'VEZENKOV · PPG 2', value: '19.8 → 70.5%', meta: 'PPG → TS% · 1ST' },
      ],
    },
    buildCaption(d) {
      const by = d.byName;
      return `Top 20 scorers by points per game — then the same 20 ranked by true shooting.\n\n` +
        `${by.get('Nadir Hifi').name} leads the group in scoring at ${r1(by.get('Nadir Hifi').primary)} PPG, but his ${r1(by.get('Nadir Hifi').secondary)}% TS ranks ${ordinal(by.get('Nadir Hifi').secondaryRank)} of these 20.\n` +
        `${by.get('Sasha Vezenkov').name} is the only player top-2 in both: ${r1(by.get('Sasha Vezenkov').primary)} PPG, ${r1(by.get('Sasha Vezenkov').secondary)}% TS.\n` +
        `${by.get('Patty Mills').name} jumps from ${ordinal(by.get('Patty Mills').primaryRank)} in PPG to ${ordinal(by.get('Patty Mills').secondaryRank)} in TS% (${r1(by.get('Patty Mills').primary)} PPG, ${r1(by.get('Patty Mills').secondary)}%).\n` +
        `${by.get('Lonnie Walker IV').name}: ${ordinal(by.get('Lonnie Walker IV').primaryRank)} in PPG → ${ordinal(by.get('Lonnie Walker IV').secondaryRank)} in TS%.\n` +
        `${by.get('Carsen Edwards').name}: ${ordinal(by.get('Carsen Edwards').primaryRank)} in PPG → ${ordinal(by.get('Carsen Edwards').secondaryRank)} in TS%.\n\n` +
        `2026-27 · through Round 15 · min 5 games / 10 MPG · source: Catch & Stats\n` +
        `TS% = true shooting percentage. 60%+ is normal/elite, not an error.\n\n` +
        `#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #TrueShooting #BasketballData #DataViz #Scoring #Efficiency #NadirHifi #SashaVezenkov #PattyMills #LonnieWalkerIV`;
    },
    buildCsv(d) {
      const rows = [...d.rows].sort((a, b) => a.primaryRank - b.primaryRank);
      return ['primary_rank,player,team,ppg,ts_pct,ts_rank,delta,gp,through_round',
        ...rows.map((r) => `${r.primaryRank},"${r.name}","${r.team}",${r1(r.primary)},${r1(r.secondary)},${r.secondaryRank},${r.delta},${r.gp ?? ''},15`)].join('\n');
    },
  },
  {
    key: 'usage',
    tag: 'USAGE & EFFICIENCY',
    out: 'r15_reel2_usage_load_vs_efficiency.mp4',
    caption: 'r15_reel2_usage_load_vs_efficiency.txt',
    csv: 'r15_reel2_fact_check.csv',
    footerLeft: 'MIN 20 MPG · THROUGH R15 · MIN 5 GAMES',
    footerRight: 'USG% = USAGE RATE',
    filter: (p) => p.min >= 20,
    n: 15,
    primary: { key: 'usg', ties: ['min'] },
    secondary: { key: 'ts', ties: ['pts', 'min'] },
    highlight: ['Nadir Hifi', 'Kendrick Nunn', 'Theo Maledon', 'Sylvain Francisco', 'Carsen Edwards', 'Justin Robinson'],
    durations: { hook: 2, primary: 9, rank: 4, secondary: 9, end: 2 },
    primaryScene: {
      kicker: 'CHART 01 · LOAD', title: 'USAGE RATE',
      sub: 'Top 15 · min 20 MPG · through R15',
      axis: '40% USG', max: 40, color: C.orange, suffix: '%',
    },
    secondaryScene: {
      kicker: 'CHART 02 · EFFICIENCY', title: 'TRUE SHOOTING',
      sub: 'Same 15 players · min 20 MPG · through R15',
      axis: '70% TS', max: 70, color: C.green, suffix: '%',
      showBadge: true, deltaMin: 5,
    },
    rankScene: {
      kicker: 'THE RANK CHANGE', title: 'THE LOAD.<br>THE EFFICIENCY.',
      sub: 'Top 15 usage players, re-ranked by true shooting · min 20 MPG · through R15',
      leftLabel: 'USAGE RATE', rightLabel: 'TRUE SHOOTING',
    },
    hook: {
      kicker: 'THE LOAD VS THE EFFICIENCY',
      title: '38% USAGE.<br><span style="color:' + C.orange2 + '">53% TS.</span>',
      sub: 'The highest usage in the league is not the most efficient. Top 15 usage, min 20 MPG.',
      cards: [
        { name: 'HIFI · USAGE 1', value: '38.4%', meta: '53.5% TS · 14TH' },
        { name: 'NUNN · USAGE 4', value: '33.3%', meta: '67.8% TS · 1ST' },
        { name: 'MALEDON · USAGE 10', value: '30.3%', meta: '64.2% TS · 2ND' },
      ],
    },
    end: {
      title: 'USAGE ISN\'T<br><span style="color:' + C.orange2 + '">EFFICIENCY.</span>',
      sub: 'Nadir Hifi carries the biggest load in the league (38.4% usage) but ranks 14th of these 15 in true shooting. Kendrick Nunn and Theo Maledon turn heavy usage into efficient scoring. Data through Round 15.',
      cards: [
        { name: 'HIFI · USAGE 1', value: '38.4% → 53.5%', meta: 'USG% → TS% · 14TH' },
        { name: 'NUNN · USAGE 4', value: '33.3% → 67.8%', meta: 'USG% → TS% · 1ST' },
        { name: 'MALEDON · USAGE 10', value: '30.3% → 64.2%', meta: 'USG% → TS% · 2ND' },
      ],
    },
    buildCaption(d) {
      const by = d.byName;
      return `Top 15 usage players — then the same 15 ranked by true shooting.\n\n` +
        `${by.get('Nadir Hifi').name} has the highest usage in the group at ${r1(by.get('Nadir Hifi').primary)}%, but his ${r1(by.get('Nadir Hifi').secondary)}% TS ranks ${ordinal(by.get('Nadir Hifi').secondaryRank)} of 15.\n` +
        `${by.get('Kendrick Nunn').name}: ${r1(by.get('Kendrick Nunn').primary)}% usage, ${r1(by.get('Kendrick Nunn').secondary)}% TS — ${ordinal(by.get('Kendrick Nunn').secondaryRank)} in efficiency.\n` +
        `${by.get('Theo Maledon').name}: ${r1(by.get('Theo Maledon').primary)}% usage, ${r1(by.get('Theo Maledon').secondary)}% TS — ${ordinal(by.get('Theo Maledon').secondaryRank)} in efficiency.\n` +
        `${by.get('Sylvain Francisco').name}: ${r1(by.get('Sylvain Francisco').primary)}% usage, ${r1(by.get('Sylvain Francisco').secondary)}% TS — ${ordinal(by.get('Sylvain Francisco').secondaryRank)} in efficiency.\n\n` +
        `2026-27 · through Round 15 · min 5 games / 10 MPG · min 20 MPG for this chart · source: Catch & Stats\n` +
        `USG% = usage rate. TS% = true shooting percentage.\n\n` +
        `#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #UsageRate #TrueShooting #BasketballData #DataViz #NadirHifi #KendrickNunn #TheoMaledon`;
    },
    buildCsv(d) {
      const rows = [...d.rows].sort((a, b) => a.primaryRank - b.primaryRank);
      return ['usage_rank,player,team,usage_pct,ts_pct,ts_rank,delta,gp,through_round',
        ...rows.map((r) => `${r.primaryRank},"${r.name}","${r.team}",${r1(r.primary)},${r1(r.secondary)},${r.secondaryRank},${r.delta},${r.gp ?? ''},15`)].join('\n');
    },
  },
  {
    key: 'playmaking',
    tag: 'PLAYMAKING',
    out: 'r15_reel3_playmaking_assists_vs_care.mp4',
    caption: 'r15_reel3_playmaking_assists_vs_care.txt',
    csv: 'r15_reel3_fact_check.csv',
    footerLeft: 'MIN 5 GAMES · MIN 10 MPG · THROUGH R15',
    footerRight: 'AST/TO = ASSIST-TO-TURNOVER',
    filter: (p) => p.ast >= 3,
    n: 15,
    primary: { key: 'ast', ties: ['astTo', 'min'] },
    secondary: { key: 'astTo', ties: ['ast', 'min'] },
    highlight: ['TJ Shorts', 'Carlik Jones', 'Elie Okobo', 'Theo Maledon', 'Nadir Hifi', 'Facundo Campazzo'],
    durations: { hook: 2, primary: 9, rank: 4, secondary: 9, end: 2 },
    primaryScene: {
      kicker: 'CHART 01 · CREATION', title: 'ASSISTS',
      sub: 'Top 15 · min 3 AST · through R15',
      axis: '6.5 AST', max: 6.5, color: C.orange, suffix: '', decimals: 2,
    },
    secondaryScene: {
      kicker: 'CHART 02 · CARE', title: 'ASSIST / TURNOVER',
      sub: 'Same 15 players · min 3 AST · through R15',
      axis: '4.0 AST/TO', max: 4.0, color: C.green, suffix: '', decimals: 2,
      showBadge: true, deltaMin: 5,
    },
    rankScene: {
      kicker: 'THE RANK CHANGE', title: 'CREATION.<br>AND CARE.',
      sub: 'Top 15 assist men, re-ranked by assist-to-turnover ratio · through R15',
      leftLabel: 'ASSISTS', rightLabel: 'AST / TO',
    },
    hook: {
      kicker: 'THE CREATORS · 2026-27',
      title: 'ASSISTS.<br><span style="color:' + C.orange2 + '">AND CARE.</span>',
      sub: 'Top 15 assist men, then the same 15 ranked by assist-to-turnover ratio.',
      cards: [
        { name: 'SHORTS · AST 1', value: '5.93', meta: '2.97 AST/TO · 4TH' },
        { name: 'CARLIK · AST 2', value: '5.80', meta: '3.11 AST/TO · 2ND' },
        { name: 'OKOBO · AST 15', value: '4.47', meta: '3.35 AST/TO · 1ST' },
      ],
    },
    end: {
      title: 'CREATION<br><span style="color:' + C.orange2 + '">NEEDS CARE.</span>',
      sub: 'TJ Shorts leads the league in assists (5.93) and still ranks 4th in assist-to-turnover ratio. Elie Okobo jumps from 15th in assists to 1st in ratio. Data through Round 15.',
      cards: [
        { name: 'SHORTS · AST 1', value: '5.93 / 2.97', meta: 'AST · 1ST / AST-TO · 4TH' },
        { name: 'CARLIK · AST 2', value: '5.80 / 3.11', meta: 'AST · 2ND / AST-TO · 2ND' },
        { name: 'OKOBO · AST 15', value: '4.47 / 3.35', meta: 'AST · 15TH / AST-TO · 1ST' },
      ],
    },
    buildCaption(d) {
      const by = d.byName;
      return `Top 15 assist men — then the same 15 ranked by assist-to-turnover ratio.\n\n` +
        `${by.get('TJ Shorts').name} leads the group in assists at ${r2(by.get('TJ Shorts').primary)} and ranks ${ordinal(by.get('TJ Shorts').secondaryRank)} in AST/TO (${r2(by.get('TJ Shorts').secondary)}).\n` +
        `${by.get('Carlik Jones').name}: ${r2(by.get('Carlik Jones').primary)} AST, ${r2(by.get('Carlik Jones').secondary)} AST/TO — ${ordinal(by.get('Carlik Jones').secondaryRank)} in ratio.\n` +
        `${by.get('Elie Okobo').name} jumps from ${ordinal(by.get('Elie Okobo').primaryRank)} in assists to ${ordinal(by.get('Elie Okobo').secondaryRank)} in AST/TO (${r2(by.get('Elie Okobo').secondary)}).\n` +
        `${by.get('Theo Maledon').name}: ${ordinal(by.get('Theo Maledon').primaryRank)} in assists → ${ordinal(by.get('Theo Maledon').secondaryRank)} in AST/TO.\n\n` +
        `2026-27 · through Round 15 · min 5 games / 10 MPG · min 3 AST for this chart · source: Catch & Stats\n` +
        `AST/TO = assists divided by turnovers.\n\n` +
        `#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #Playmaking #Assists #AstTo #BasketballData #DataViz #TJShorts #CarlikJones #ElieOkobo`;
    },
    buildCsv(d) {
      const rows = [...d.rows].sort((a, b) => a.primaryRank - b.primaryRank);
      return ['ast_rank,player,team,ast,ast_to,ast_to_rank,delta,gp,through_round',
        ...rows.map((r) => `${r.primaryRank},"${r.name}","${r.team}",${r2(r.primary)},${r2(r.secondary)},${r.secondaryRank},${r.delta},${r.gp ?? ''},15`)].join('\n');
    },
  },
  {
    key: 'threes',
    tag: 'SHOOTING',
    out: 'r15_reel4_three_point_volume_vs_accuracy.mp4',
    caption: 'r15_reel4_three_point_volume_vs_accuracy.txt',
    csv: 'r15_reel4_fact_check.csv',
    footerLeft: 'MIN 5 GAMES · MIN 10 MPG · THROUGH R15',
    footerRight: '3P% = THREE-POINT PERCENTAGE',
    filter: (p) => p.tpa >= 3,
    n: 15,
    primary: { key: 'tpa', ties: ['tpp', 'min'] },
    secondary: { key: 'tpp', ties: ['tpa', 'min'] },
    highlight: ['Tyson Etienne', 'Lonnie Walker IV', 'Cameron Payne', 'Vasilije Micic', 'Evan Fournier', 'Scottie Wilbekin'],
    durations: { hook: 2, primary: 9, rank: 4, secondary: 9, end: 2 },
    primaryScene: {
      kicker: 'CHART 01 · VOLUME', title: 'THREE-POINT ATTEMPTS',
      sub: 'Top 15 · min 3 3PA · through R15',
      axis: '9.0 3PA', max: 9.0, color: C.orange, suffix: '', decimals: 2,
    },
    secondaryScene: {
      kicker: 'CHART 02 · ACCURACY', title: 'THREE-POINT ACCURACY',
      sub: 'Same 15 players · min 3 3PA · through R15',
      axis: '50% 3P', max: 50, color: C.green, suffix: '%',
      showBadge: true, deltaMin: 5,
    },
    rankScene: {
      kicker: 'THE RANK CHANGE', title: 'VOLUME.<br>ACCURACY.',
      sub: 'Top 15 three-point volume, re-ranked by three-point percentage · through R15',
      leftLabel: '3PA PER GAME', rightLabel: '3P%',
    },
    hook: {
      kicker: 'THE THREE-POINT ECONOMY',
      title: '8.7 ATTEMPTS.<br><span style="color:' + C.orange2 + '">35.6%.</span>',
      sub: 'Volume vs accuracy from deep. Top 15 three-point volume, min 3 attempts per game.',
      cards: [
        { name: 'ETIENNE · 3PA 1', value: '8.67', meta: '35.6% 3P · 10TH' },
        { name: 'WALKER IV · 3PA 7', value: '6.62', meta: '47.2% 3P · 1ST' },
        { name: 'PAYNE · 3PA 8', value: '6.50', meta: '42.3% 3P · 2ND' },
      ],
    },
    end: {
      title: 'VOLUME NEEDS<br><span style="color:' + C.orange2 + '">ACCURACY.</span>',
      sub: 'Tyson Etienne leads the league in three-point volume (8.67 per game) but ranks 10th of these 15 in accuracy. Lonnie Walker IV and Cameron Payne combine volume with efficiency. Data through Round 15.',
      cards: [
        { name: 'ETIENNE · 3PA 1', value: '8.67 → 35.6%', meta: '3PA · 1ST / 3P% · 10TH' },
        { name: 'WALKER IV · 3PA 7', value: '6.62 → 47.2%', meta: '3PA · 7TH / 3P% · 1ST' },
        { name: 'MICIC · 3PA 9', value: '6.50 → 29.7%', meta: '3PA · 9TH / 3P% · 15TH' },
      ],
    },
    buildCaption(d) {
      const by = d.byName;
      return `Top 15 three-point volume players — then the same 15 ranked by three-point percentage.\n\n` +
        `${by.get('Tyson Etienne').name} leads the group in attempts at ${r2(by.get('Tyson Etienne').primary)} 3PA per game, but his ${r1(by.get('Tyson Etienne').secondary)}% ranks ${ordinal(by.get('Tyson Etienne').secondaryRank)} of 15.\n` +
        `${by.get('Lonnie Walker IV').name}: ${r2(by.get('Lonnie Walker IV').primary)} 3PA, ${r1(by.get('Lonnie Walker IV').secondary)}% — ${ordinal(by.get('Lonnie Walker IV').secondaryRank)} in accuracy.\n` +
        `${by.get('Cameron Payne').name}: ${r2(by.get('Cameron Payne').primary)} 3PA, ${r1(by.get('Cameron Payne').secondary)}% — ${ordinal(by.get('Cameron Payne').secondaryRank)} in accuracy.\n` +
        `${by.get('Vasilije Micic').name}: ${r2(by.get('Vasilije Micic').primary)} 3PA, ${r1(by.get('Vasilije Micic').secondary)}% — ${ordinal(by.get('Vasilije Micic').secondaryRank)} in accuracy.\n\n` +
        `2026-27 · through Round 15 · min 5 games / 10 MPG · min 3 3PA for this chart · source: Catch & Stats\n` +
        `3P% = three-point percentage. Volume matters: always read attempts with the percentage.\n\n` +
        `#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #ThreePointShooting #3P #BasketballData #DataViz #TysonEtienne #LonnieWalkerIV #CameronPayne`;
    },
    buildCsv(d) {
      const rows = [...d.rows].sort((a, b) => a.primaryRank - b.primaryRank);
      return ['tpa_rank,player,team,three_pa,three_pct,tpp_rank,delta,gp,through_round',
        ...rows.map((r) => `${r.primaryRank},"${r.name}","${r.team}",${r2(r.primary)},${r1(r.secondary)},${r.secondaryRank},${r.delta},${r.gp ?? ''},15`)].join('\n');
    },
  },
  {
    key: 'defense',
    tag: 'DEFENSIVE LEADERBOARDS',
    type: 'stocks',
    out: 'r15_reel5_defense_steals_blocks_stocks.mp4',
    caption: 'r15_reel5_defense_steals_blocks_stocks.txt',
    csv: 'r15_reel5_fact_check.csv',
    footerLeft: 'MIN 5 GAMES · MIN 10 MPG · THROUGH R15',
    footerRight: 'STOCKS = STL + BLK',
    durations: { hook: 2, steals: 8, blocks: 8, stocks: 10, end: 2 },
    hook: {
      kicker: 'THE OTHER END · 2026-27',
      title: 'STEALS.<br>BLOCKS.<br><span style="color:' + C.orange2 + '">STOCKS.</span>',
      sub: 'Top 20 defensive leaders · per game · min 5 games / 10 MPG.',
      cards: [
        { name: 'KOLOKO · STOCKS 1', value: '2.62', meta: '0.88 STL + 1.75 BLK · 8 GP' },
        { name: 'DIARRA · STOCKS 2', value: '2.40', meta: '0.67 STL + 1.73 BLK' },
        { name: 'OTURU · STOCKS 3', value: '2.07', meta: '0.80 STL + 1.27 BLK' },
      ],
    },
    end: {
      title: 'DEFENSE IS<br><span style="color:' + C.orange2 + '">THE EDGE.</span>',
      sub: 'Stocks leaders: Christian Koloko 2.62, Aliou Diarra 2.40, Dan Oturu 2.07. Three different ways to disrupt a possession. Data through Round 15.',
      cards: [
        { name: 'KOLOKO · STOCKS', value: '2.62', meta: '0.88 STL + 1.75 BLK · 8 GP' },
        { name: 'DIARRA · STOCKS', value: '2.40', meta: '0.67 STL + 1.73 BLK' },
        { name: 'OTURU · STOCKS', value: '2.07', meta: '0.80 STL + 1.27 BLK' },
      ],
    },
    buildCaption(d) {
      const top = (arr) => arr.slice(0, 3).map((r, i) => `${i + 1}. ${r.name} ${r2(r.value)}`).join('\n');
      return `Steals, blocks and stocks — the other end of the EuroLeague.\n\n` +
        `STEALS (per game):\n${top(d.steals)}\n\n` +
        `BLOCKS (per game):\n${top(d.blocks)}\n\n` +
        `STOCKS = steals + blocks (per game):\n${top(d.stocks)}\n\n` +
        `2026-27 · through Round 15 · min 5 games / 10 MPG · source: Catch & Stats\n` +
        `STOCKS = steals + blocks. Blocks favor bigs; read the components.\n\n` +
        `#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #Defense #Steals #Blocks #Stocks #BasketballData #DataViz #ChristianKoloko #AliouDiarra #DanOturu`;
    },
    buildCsv(d) {
      const line = (metric, rows) => rows.map((r) => `${metric},${r.rank},"${r.name}","${r.team}",${r2(r.value)},${r2(r.stl)},${r2(r.blk)},${r.gp ?? ''},15`);
      return ['metric,rank,player,team,value,stl,blk,gp,through_round',
        ...line('steals', d.steals),
        ...line('blocks', d.blocks),
        ...line('stocks', d.stocks)].join('\n');
    },
  },
];

async function renderVideo(browser, video) {
  const data = video.type === 'stocks' ? buildStocksVideo() : buildRankVideo(video);
  const tmp = path.join(TMP_ROOT, video.key);
  fs.mkdirSync(tmp, { recursive: true });

  const clips = [];
  const D = video.durations;
  clips.push(await renderScene(browser, hookHtml(video), path.join(tmp, 'hook'), Math.round(D.hook * FPS), false));
  console.log(`[${video.key}] hook done`);

  if (video.type === 'stocks') {
    const stealsRows = data.steals.map((r) => ({ ...r, value: r.stl }));
    const blocksRows = data.blocks.map((r) => ({ ...r, value: r.blk }));
    clips.push(await renderScene(browser, barChartHtml({ ...video, rows: stealsRows }, {
      kicker: 'CHART 01 · PRESSURE', title: 'STEALS',
      sub: 'Top 20 · per game · min 5 games / 10 MPG · through R15',
      axis: '2.0 STL', max: 2.0, color: C.sky, suffix: '', decimals: 2,
    }), path.join(tmp, 'steals'), Math.round(D.steals * FPS), true));
    console.log(`[${video.key}] steals done`);

    clips.push(await renderScene(browser, barChartHtml({ ...video, rows: blocksRows }, {
      kicker: 'CHART 02 · RIM', title: 'BLOCKS',
      sub: 'Top 20 · per game · min 5 games / 10 MPG · through R15',
      axis: '2.0 BLK', max: 2.0, color: C.orange, suffix: '', decimals: 2,
    }), path.join(tmp, 'blocks'), Math.round(D.blocks * FPS), true));
    console.log(`[${video.key}] blocks done`);

    clips.push(await renderScene(browser, stackedStocksHtml({ ...video, rows: data.stocks }, {
      kicker: 'CHART 03 · TOTAL', title: 'STOCKS',
      sub: 'Steals + blocks · top 20 · per game · through R15',
      axis: '3.0 STK', max: 3.0, decimals: 2,
    }), path.join(tmp, 'stocks'), Math.round(D.stocks * FPS), true));
    console.log(`[${video.key}] stocks done`);
  } else {
    const primaryRows = data.rows.map((r) => ({
      ...r, rank: r.primaryRank, value: r.primary, delta: r.delta,
    }));
    clips.push(await renderScene(browser, barChartHtml({ ...video, rows: primaryRows }, video.primaryScene),
      path.join(tmp, 'primary'), Math.round(D.primary * FPS), true));
    console.log(`[${video.key}] primary done`);

    clips.push(await renderScene(browser, rankChangeHtml({ ...video, rows: data.rows, secondaryRows: data.secondaryRows }, video.rankScene),
      path.join(tmp, 'rank'), Math.round(D.rank * FPS), true));
    console.log(`[${video.key}] rank done`);

    const secondaryRows = data.secondaryRows.map((r) => ({
      ...r, rank: r.secondaryRank, value: r.secondary, delta: r.delta,
    }));
    clips.push(await renderScene(browser, barChartHtml({ ...video, rows: secondaryRows }, video.secondaryScene),
      path.join(tmp, 'secondary'), Math.round(D.secondary * FPS), true));
    console.log(`[${video.key}] secondary done`);
  }

  clips.push(await renderScene(browser, endHtml(video), path.join(tmp, 'end'), Math.round(D.end * FPS), false));
  console.log(`[${video.key}] end done`);

  const total = Object.values(D).reduce((a, b) => a + b, 0);
  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, clips.map((c) => `file '${c.replace(/\\/g, '/')}'`).join('\n'), 'utf8');
  const out = path.join(OUTDIR, video.out);
  run([
    '-f', 'concat', '-safe', '0', '-i', list,
    '-vf', `fade=t=in:st=0:d=0.35,fade=t=out:st=${(total - 0.6).toFixed(2)}:d=0.6,format=yuv420p`,
    '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-r', String(FPS),
    '-movflags', '+faststart', out,
  ], `${video.key}-final`);

  const captionPath = writeCaption(video, data);
  const csvPath = writeFactCheck(video, data);
  const probe = spawnSync(ffprobe, ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt,color_range', '-of', 'json', out], { encoding: 'utf8' });
  console.log(`FINAL ${out}`);
  console.log(probe.stdout.trim());
  console.log(`CAPTION ${captionPath}`);
  console.log(`CSV ${csvPath}`);
  fs.rmSync(tmp, { recursive: true, force: true });
  return { video, out, captionPath, csvPath, data, total };
}

(async () => {
  const only = process.argv[2];
  const selected = only ? VIDEOS.filter((v) => v.key === only) : VIDEOS;
  if (!selected.length) {
    console.error(`Unknown video key: ${only}`);
    process.exit(1);
  }

  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage', '--disable-gpu'],
  });

  const results = [];
  for (const video of selected) {
    console.log(`\n=== ${video.key} ===`);
    results.push(await renderVideo(browser, video));
  }
  await browser.close();

  const report = {
    meta: META,
    generated_at: new Date().toISOString(),
    videos: results.map((r) => ({
      key: r.video.key,
      file: r.out,
      caption: r.captionPath,
      fact_check: r.csvPath,
      duration_s: r.total,
      rows: r.data.rows ? r.data.rows.length : {
        steals: r.data.steals.length,
        blocks: r.data.blocks.length,
        stocks: r.data.stocks.length,
      },
    })),
  };
  fs.writeFileSync(path.join(CSV_DIR, 'r15_reels_manifest.json'), JSON.stringify(report, null, 2), 'utf8');
  console.log(`\nWrote manifest: ${path.join(CSV_DIR, 'r15_reels_manifest.json')}`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
