/* Player reel 1 — Top 20 scorers by PPG, rank change, then the same 20 by TS%.
 * Browser-rendered timeline (no zoompan), 1080x1920, 30fps, silent.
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
const OUT = path.join(OUTDIR, 'reel1_top20_ppg_vs_ts.mp4');
const TXT = path.join(OUTDIR, 'reel1_top20_ppg_vs_ts.txt');
const CSV = path.join(ROOT, 'data', 'players', 'reel1_fact_check.csv');
const TMP = path.join(__dirname, 'tmp', 'player_reel1_v2');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const W = 1080, H = 1920, FPS = 30;
const DUR = { hook: 2.0, ppg: 10.0, rank: 4.0, ts: 10.0, end: 2.0 };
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

const top = [...players]
  .sort((a, b) => (b.pts - a.pts) || (b.ts - a.ts) || (b.min - a.min))
  .slice(0, 20);
const tsSorted = [...top].sort((a, b) => (b.ts - a.ts) || (b.pts - a.pts) || (b.min - a.min));
const tsIndex = new Map(tsSorted.map((p, i) => [p.id, i]));

const rows = top.map((p, i) => ({
  id: p.id,
  name: fmtName(p.player),
  team: short(p.team),
  ppg: +p.pts.toFixed(1),
  ts: +(p.ts * 100).toFixed(1),
  ppgRank: i + 1,
  tsRank: tsIndex.get(p.id) + 1,
  delta: tsIndex.get(p.id) + 1 - (i + 1),
  ppgIndex: i,
  tsIndex: tsIndex.get(p.id),
}));
const tsRows = [...rows].sort((a, b) => a.tsIndex - b.tsIndex);
const HIGHLIGHT = new Set(['Nadir Hifi', 'Patty Mills', 'Antonio Blakeney', 'Cameron Payne', 'Sasha Vezenkov']);

const core = {
  bg: '#060a12', orange: '#f97316', orange2: '#fb923c',
  green: '#34d399', text: '#f8fafc', muted: '#94a3b8', dim: '#64748b',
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
.titleBlock{position:absolute;left:60px;right:60px;top:150px;z-index:3;height:190px}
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
.rcWrap{position:absolute;left:60px;right:60px;top:390px;height:1400px;z-index:2}
.rcCol{position:absolute;top:0;width:240px;height:1400px}
.rcLeft{left:0}
.rcRight{right:0}
.rcHead{font-size:9px;font-weight:800;letter-spacing:2px;margin-bottom:8px}
.rcRow{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:7px}
.rcRank{width:24px;text-align:right;font-size:12px;font-weight:800;font-variant-numeric:tabular-nums}
.rcName{flex:1;min-width:0;font-size:15px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#94a3b8}
.rcName.hot{color:${core.text}}
.rcDelta{font-size:9px;font-weight:800;margin-left:3px;white-space:nowrap}
.rcLines{position:absolute;left:240px;top:0;width:460px;height:1400px;overflow:visible}
.rcLegend{position:absolute;left:0;right:0;bottom:6px;display:flex;justify-content:center;gap:22px;
  font-size:9px;font-weight:800;letter-spacing:2px;color:${core.dim}}
`;

const header = () => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">PLAYER LEADERBOARDS</div></div></div>
  <div class="season"><div class="a">2026-27</div><div class="b">MIN 5 GAMES · THROUGH R14</div></div>
</div><div class="rule"></div>`;

const footer = () => `<div class="foot"><span>MIN 5 GAMES · MIN 10 MPG · THROUGH R14</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>TS% = TRUE SHOOTING</span></div>`;

const pageShell = (body) => `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body><div class="page">${body}</div></body></html>`;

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
    <div class="hookNote">DATA THROUGH ROUND 14 · SNAPSHOT 2026-12-04</div>
  </div>
  ${footer()}
  <script>window.setFrame = function(p){ document.getElementById('hookInner').style.transform = 'scale(' + (1 + 0.012 * p) + ')'; }; window.setFrame(0);</script>`);
}

function chartHtml(mode) {
  const isPpg = mode === 'ppg';
  const list = isPpg ? rows : tsRows;
  const title = isPpg ? 'POINTS PER GAME' : 'TRUE SHOOTING';
  const kicker = isPpg ? 'CHART 01 · VOLUME' : 'CHART 02 · EFFICIENCY';
  const sub = isPpg
    ? 'Top 20 · min 5 games / 10 MPG · through R14'
    : 'Same 20 players · min 5 games / 10 MPG · through R14';
  const axis = isPpg ? '22 PPG' : '80% TS';

  const rowHtml = list.map((r, i) => `
    <div class="row ${r.ppgRank <= 3 || r.tsRank <= 3 ? 'top' : ''}" id="row-${i}" style="transform:translateY(${i * 68}px)">
      <div class="rank" id="rank-${i}">${String(isPpg ? r.ppgRank : r.tsRank).padStart(2, '0')}</div>
      <div class="who">
        <div class="name">${r.name}</div>
        <div class="team">${r.team}<span class="badge" id="badge-${i}"></span></div>
      </div>
      <div class="track"><div class="fill" id="fill-${i}"></div></div>
      <div class="val"><span class="v1" id="v1-${i}">0.0</span><span class="v2" id="v2-${i}">0.0%</span></div>
    </div>`).join('');

  return pageShell(`${header()}
  <div class="titleBlock">
    <div class="kicker">${kicker}</div>
    <div class="h1">${title}</div>
    <div class="sub">${sub}</div>
  </div>
  <div class="axis"><span>0</span><span>${axis}</span></div>
  <div class="chart">${rowHtml}</div>
  ${footer()}
  <script>
  const MODE = '${mode}';
  const ROWS = ${JSON.stringify(list)};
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
    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i];
      const el = els[i];
      if (MODE === 'ppg') {
        el.row.style.opacity = clamp((t - 0.1) / 0.45);
        const start = 0.6 + (19 - r.ppgIndex) * 0.22;
        const p = easeOutCubic(clamp((t - start) / 0.8));
        el.fill.style.width = ((r.ppg / 22) * p * 100).toFixed(2) + '%';
        el.fill.style.background = '${core.orange}';
        el.v1.textContent = (r.ppg * p).toFixed(1);
        el.v1.style.opacity = 1;
        el.v2.style.opacity = 0;
        el.rank.textContent = String(r.ppgRank).padStart(2, '0');
        el.badge.textContent = '';
      } else {
        el.row.style.opacity = clamp((t - 0.1) / 0.3);
        const p = easeOutCubic(clamp((t - 0.3) / 0.7));
        el.fill.style.width = ((r.ts / 80) * p * 100).toFixed(2) + '%';
        el.fill.style.background = '${core.green}';
        el.v1.style.opacity = 0;
        el.v2.style.opacity = 1;
        el.v2.textContent = (r.ts * p).toFixed(1) + '%';
        el.rank.textContent = String(r.tsRank).padStart(2, '0');
        if (t > 1.1 && Math.abs(r.delta) >= 9) {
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

function rankHtml() {
  const RC_TOP = 40, ROW_H = 64;
  const leftRows = rows.map((r, i) => `
    <div class="rcRow" style="top:${RC_TOP + i * ROW_H}px">
      <div class="rcRank" style="color:${core.orange2}">${String(r.ppgRank).padStart(2, '0')}</div>
      <div class="rcName ${HIGHLIGHT.has(r.name) ? 'hot' : ''}">${r.name}</div>
    </div>`).join('');

  const rightRows = tsRows.map((r, i) => {
    const hot = HIGHLIGHT.has(r.name);
    const delta = r.delta;
    const col = delta > 0 ? '#f87171' : core.green;
    const badge = hot ? `<span class="rcDelta" style="color:${col}">${delta > 0 ? '▼' + delta : '▲' + Math.abs(delta)}</span>` : '';
    return `<div class="rcRow" style="top:${RC_TOP + i * ROW_H}px">
      <div class="rcRank" style="color:${core.green}">${String(r.tsRank).padStart(2, '0')}</div>
      <div class="rcName ${hot ? 'hot' : ''}">${r.name}</div>${badge}
    </div>`;
  }).join('');

  const paths = rows.map((r, i) => {
    const y1 = RC_TOP + r.ppgIndex * ROW_H + 30;
    const y2 = RC_TOP + r.tsIndex * ROW_H + 30;
    const hot = HIGHLIGHT.has(r.name);
    const col = r.name === 'Nadir Hifi' ? '#f87171' : core.green;
    const stroke = hot ? col : 'rgba(148,163,184,.20)';
    const width = hot ? 3.2 : 1.6;
    return `<path class="rcLine" d="M 0 ${y1} C 110 ${y1}, 350 ${y2}, 460 ${y2}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="round" data-hot="${hot ? 1 : 0}" />`;
  }).join('');

  return pageShell(`${header()}
  <div class="titleBlock">
    <div class="kicker">THE RANK CHANGE</div>
    <div class="h1">SAME 20.<br>NEW ORDER.</div>
    <div class="sub">How the top 20 move when the metric changes · min 5 games / 10 MPG · through R14</div>
  </div>
  <div class="rcWrap">
    <div class="rcCol rcLeft">
      <div class="rcHead" style="color:${core.orange2}">POINTS PER GAME</div>
      ${leftRows}
    </div>
    <svg class="rcLines" viewBox="0 0 460 1400" preserveAspectRatio="none">${paths}</svg>
    <div class="rcCol rcRight">
      <div class="rcHead" style="color:${core.green}">TRUE SHOOTING</div>
      ${rightRows}
    </div>
    <div class="rcLegend"><span>▼ DROP</span><span>▲ RISE</span></div>
  </div>
  ${footer()}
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

function endHtml() {
  return pageShell(`${header()}
  <div class="endInner">
    <div class="kicker">THE READ</div>
    <div class="endTitle">VOLUME ISN'T<br><span style="color:${core.orange2}">EFFICIENCY.</span></div>
    <div class="endSub">Nadir Hifi leads the top 20 in points per game, but ranks 19th in true shooting. Sasha Vezenkov is the only player top-2 in both. Data through Round 14.</div>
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

async function renderScene(browser, html, dir, frames, isTimeline) {
  fs.mkdirSync(dir, { recursive: true });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGEERROR', path.basename(dir), e.message));
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await new Promise((r) => setTimeout(r, 250));
  console.log(path.basename(dir), 'setFrame=', await page.evaluate(() => typeof window.setFrame));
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
  clips.push(await renderScene(browser, chartHtml('ppg'), path.join(TMP, 'ppg'), Math.round(DUR.ppg * FPS), true));
  console.log('ppg done');
  clips.push(await renderScene(browser, rankHtml(), path.join(TMP, 'rank'), Math.round(DUR.rank * FPS), true));
  console.log('rank done');
  clips.push(await renderScene(browser, chartHtml('ts'), path.join(TMP, 'ts'), Math.round(DUR.ts * FPS), true));
  console.log('ts done');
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

  const txt = `Top 20 scorers by points per game — then the same 20 ranked by true shooting.

Nadir Hifi leads the group in scoring at 20.4 PPG, but his 54.3% TS ranks 19th of these 20.
Sasha Vezenkov is the only player top-2 in both: 20.2 PPG, 70.5% TS.
Patty Mills jumps from 13th in PPG to 2nd in TS% (15.2 PPG, 69.8%).
Antonio Blakeney: 18th in PPG → 6th in TS%.
Cameron Payne: 19th in PPG → 10th in TS%.

2026-27 · through Round 14 · min 5 games / 10 MPG · source: Catch & Stats
TS% = true shooting percentage. 60%+ is normal/elite, not an error.

#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #TrueShooting #BasketballData #DataViz #Scoring #Efficiency #NadirHifi #SashaVezenkov #PattyMills #AntonioBlakeney #CameronPayne
`;
  fs.writeFileSync(TXT, txt, 'utf8');

  const csv = ['ppg_rank,player,team,ppg,ts_pct,ts_rank,delta,min_games,through_round',
    ...rows.map((r) => `${r.ppgRank},"${r.name}","${r.team}",${r.ppg.toFixed(1)},${r.ts.toFixed(1)},${r.tsRank},${r.delta},5,14`)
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
