/* Player reel 3 — Assists → Turnovers → AST/TO.
 * Browser-rendered, 1080x1920, 30fps, silent.
 * Data: local player-season API (min 5 games, min 10 MPG)
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

(async () => {
const ROOT = path.join(__dirname, '..', '..', '..');
const API = 'http://127.0.0.1:8000/api/players/player-team-season/?season=6&active=true&min_games=5&min_minutes=10&max_minutes=40&min_usage=0&max_usage=60&page=1&page_size=500';
const OUTDIR = path.join(ROOT, 'data', 'players', 'reels');
const OUT = path.join(OUTDIR, 'reel3_assists_turnovers_ratio.mp4');
const TXT = path.join(OUTDIR, 'reel3_assists_turnovers_ratio.txt');
const CSV = path.join(ROOT, 'data', 'players', 'reel3_fact_check.csv');
const TMP = path.join(__dirname, 'tmp', 'player_reel3');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const W = 1080, H = 1920, FPS = 30;
const DUR = { hook: 2.0, morph: 22.0, end: 2.0 };
const XF = 0.6;
const TOTAL = Object.values(DUR).reduce((a, b) => a + b, 0);

fs.mkdirSync(TMP, { recursive: true });
fs.mkdirSync(OUTDIR, { recursive: true });

const apiResponse = await fetch(API);
if (!apiResponse.ok) throw new Error(`Local player API returned ${apiResponse.status}`);
const apiData = await apiResponse.json();
const players = apiData.results.map((p) => ({
  id: p.id,
  player: p.player_name,
  team: p.team_name,
  min: Number(p.time_played),
  ast: Number(p.assistances),
  tov: Number(p.turnovers),
  astTo: Number(p.ast_to_ratio),
})).filter((p) => p.min >= 10);
if (players.length < 20) throw new Error(`Local player API returned only ${players.length} eligible players`);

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
const r1 = (x) => (Math.round(x * 10) / 10).toFixed(1);

const top = [...players]
  .sort((a, b) => (b.ast - a.ast) || (b.min - a.min) || a.player.localeCompare(b.player))
  .slice(0, 20);
const tovOrder = [...top].sort((a, b) => (b.tov - a.tov) || (b.ast - a.ast) || a.player.localeCompare(b.player));
const ratioOrder = [...top].sort((a, b) => (b.astTo - a.astTo) || (b.ast - a.ast) || a.player.localeCompare(b.player));
const tovIndex = new Map(tovOrder.map((p, i) => [p.id, i]));
const ratioIndex = new Map(ratioOrder.map((p, i) => [p.id, i]));

const rows = top.map((p, i) => ({
  id: p.id,
  name: fmtName(p.player),
  team: short(p.team),
  ast: p.ast,
  tov: p.tov,
  ratio: p.astTo,
  astRank: i + 1,
  tovRank: tovIndex.get(p.id) + 1,
  ratioRank: ratioIndex.get(p.id) + 1,
  astIndex: i,
  tovIndex: tovIndex.get(p.id),
  ratioIndex: ratioIndex.get(p.id),
  astText: r1(p.ast),
  tovText: r1(p.tov),
  ratioText: r1(p.astTo),
}));
const byAst = rows;
const byTov = [...rows].sort((a, b) => a.tovRank - b.tovRank);
const byRatio = [...rows].sort((a, b) => a.ratioRank - b.ratioRank);

const HIGHLIGHT = new Set(['TJ Shorts', 'Carlik Jones', 'Nadir Hifi', 'Tomas Satoransky', 'Facundo Campazzo']);
const LINE_COLOR = {
  'Nadir Hifi': '#f87171',
  'Tomas Satoransky': '#34d399',
  'TJ Shorts': '#38bdf8',
  'Carlik Jones': '#fbbf24',
};

const core = {
  bg: '#060a12', orange: '#f97316', orange2: '#fb923c',
  green: '#34d399', sky: '#38bdf8', red: '#f87171', gold: '#fbbf24',
  text: '#f8fafc', muted: '#94a3b8', dim: '#64748b',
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
.fill{height:100%;width:0;border-radius:3px}
.val{width:128px;text-align:right;font-size:24px;font-weight:900;letter-spacing:-.6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.camViewport{position:absolute;left:60px;right:60px;top:390px;height:1400px;overflow:hidden;z-index:2}
.camCanvas{position:absolute;left:0;top:0;width:3360px;height:1400px;will-change:transform}
.camPanel{position:absolute;top:0;width:960px;height:1400px}
.camHeadRow{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px}
.camHead{font-size:9px;font-weight:800;letter-spacing:2px}
.camUnit{font-size:8px;font-weight:800;letter-spacing:1.5px;white-space:nowrap}
.camRow{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:12px}
.camRank{width:40px;text-align:right;font-size:14px;font-weight:800;font-variant-numeric:tabular-nums}
.camWho{flex:1;min-width:0}
.camName{font-size:19px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#cbd5e1}
.camName.hot{color:${core.text}}
.camTeam{font-size:11px;font-weight:600;color:${core.dim};margin-top:2px;white-space:nowrap;overflow:hidden}
.camVal{width:90px;text-align:right;font-size:20px;font-weight:900;font-variant-numeric:tabular-nums}
.camLines{position:absolute;left:0;top:0;width:3360px;height:1400px;overflow:visible}
.camNote{position:absolute;left:0;right:0;bottom:18px;text-align:center;font-size:10px;font-weight:800;letter-spacing:1.4px;color:${core.muted};opacity:0}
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
.bumpWrap{position:absolute;left:60px;right:60px;top:390px;height:1400px;z-index:2}
.bumpCol{position:absolute;top:0;width:240px;height:1400px}
.bumpLeft{left:0}
.bumpMid{left:360px}
.bumpRight{left:720px}
.bumpHead{font-size:8px;font-weight:800;letter-spacing:1.5px;margin-bottom:8px;white-space:nowrap}
.bumpRow{position:absolute;left:0;right:0;height:60px;display:flex;align-items:center;gap:6px}
.bumpRank{width:22px;text-align:right;font-size:11px;font-weight:800;font-variant-numeric:tabular-nums}
.bumpName{flex:1;min-width:0;font-size:14px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#94a3b8}
.bumpName.hot{color:${core.text}}
.bumpVal{width:42px;text-align:right;font-size:13px;font-weight:800;font-variant-numeric:tabular-nums}
.bumpLines{position:absolute;left:0;top:0;width:960px;height:1400px;overflow:visible}
.bumpNote{position:absolute;left:0;right:0;bottom:18px;text-align:center;font-size:10px;font-weight:800;letter-spacing:1.4px;color:${core.muted};opacity:0}
`;

const header = () => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">PLAYMAKING LEADERBOARDS</div></div></div>
  <div class="season"><div class="a">2026-27</div><div class="b">MIN 5 GAMES · SEASON 2026-27</div></div>
</div><div class="rule"></div>`;

const footer = () => `<div class="foot"><span>MIN 5 GAMES · MIN 10 MPG · SEASON 2026-27</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>AST/TO = ASSISTS / TURNOVERS</span></div>`;

const pageShell = (body) => `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body><div class="page">${body}</div></body></html>`;

function hookHtml() {
  return pageShell(`${header()}
  <div class="hookInner" id="hookInner">
    <div class="kicker">THE SAME 20 · THREE RANKINGS</div>
    <div class="hookTitle">ASSISTS.<br>TURNOVERS.<br><span style="color:${core.orange2}">RATIO.</span></div>
    <div class="hookSub">The top 20 assist leaders, ranked by assists, turnovers and AST/TO.</div>
    <div class="hookCards">
      <div class="hookCard"><div class="hookName">${rows[0].name} · AST LEADER</div><div class="hookVal">${rows[0].astText}</div><div class="hookMeta">${rows[0].team}</div></div>
      <div class="hookCard"><div class="hookName">${byTov[0].name} · TOV LEADER</div><div class="hookVal">${byTov[0].tovText}</div><div class="hookMeta">${byTov[0].team}</div></div>
      <div class="hookCard"><div class="hookName">${byRatio[0].name} · AST/TO LEADER</div><div class="hookVal">${byRatio[0].ratioText}</div><div class="hookMeta">${byRatio[0].team}</div></div>
    </div>
    <div class="hookNote">LOCAL API · SEASON 2026-27 · MIN 5 GAMES · MIN 10 MPG</div>
  </div>
  ${footer()}
  <script>window.setFrame = function(p){ document.getElementById('hookInner').style.transform = 'scale(' + (1 + 0.012 * p) + ')'; }; window.setFrame(0);</script>`);
}
function metricHtml(cfg) {
  const max = cfg.key === 'ast' ? 6.5 : cfg.key === 'tov' ? 3.0 : 4.5;
  const color = cfg.key === 'ast' ? core.sky : cfg.key === 'tov' ? core.red : core.green;
  const rowHtml = cfg.rows.map((r, i) => `
    <div class="row ${r.rank <= 3 ? 'top' : ''}" id="row-${i}" style="transform:translateY(${i * 68}px)">
      <div class="rank">${String(r.rank).padStart(2, '0')}</div>
      <div class="who"><div class="name">${r.name}</div><div class="team">${r.team}</div></div>
      <div class="track"><div class="fill" id="fill-${i}" style="background:${color}"></div></div>
      <div class="val" id="val-${i}" style="color:${color}">0.0</div>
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
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const r1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
  const els = ROWS.map((r, i) => ({
    row: document.getElementById('row-' + i),
    fill: document.getElementById('fill-' + i),
    val: document.getElementById('val-' + i),
  }));
  window.setFrame = function(t) {
    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i], el = els[i];
      el.row.style.opacity = clamp((t - 0.1) / 0.4);
      const start = 0.6 + (19 - i) * 0.18;
      const p = easeOutCubic(clamp((t - start) / 0.7));
      el.fill.style.width = ((r.value / MAX) * p * 100).toFixed(2) + '%';
      el.val.textContent = r1(r.value * p);
    }
  };
  window.setFrame(0);
  </script>`);
}

function bumpHtml() {
  const PANEL_W = 960, GAP = 240, TOP = 40, ROW_H = 64;

  const panel = (list, kind, x) => {
    const color = kind === 'ast' ? core.sky : kind === 'tov' ? core.red : core.green;
    const head = kind === 'ast' ? 'ASSISTS' : kind === 'tov' ? 'TURNOVERS · MOST FIRST' : 'AST/TO · BEST FIRST';
    const unit = kind === 'ast' ? 'AST · PER GAME' : kind === 'tov' ? 'TOV · PER GAME' : 'AST/TO';
    const rowsHtml = list.map((r, i) => {
      const hot = HIGHLIGHT.has(r.name);
      const rank = kind === 'ast' ? r.astRank : kind === 'tov' ? r.tovRank : r.ratioRank;
      const value = kind === 'ast' ? r.astText : kind === 'tov' ? r.tovText : r.ratioText;
      return `<div class="camRow" style="top:${TOP + i * ROW_H}px">
        <div class="camRank" style="color:${color}">${String(rank).padStart(2, '0')}</div>
        <div class="camWho">
          <div class="camName ${hot ? 'hot' : ''}">${r.name}</div>
          <div class="camTeam">${r.team}</div>
        </div>
        <div class="camVal" style="color:${color}">${value}</div>
      </div>`;
    }).join('');
    return `<div class="camPanel" style="left:${x}px">
      <div class="camHeadRow">
        <div class="camHead" style="color:${color}">${head}</div>
        <div class="camUnit" style="color:${color}">${unit}</div>
      </div>
      ${rowsHtml}
    </div>`;
  };

  const lines = [];
  rows.forEach((r) => {
    const y1 = TOP + (r.astRank - 1) * ROW_H + 30;
    const y2 = TOP + (r.tovRank - 1) * ROW_H + 30;
    const y3 = TOP + (r.ratioRank - 1) * ROW_H + 30;
    const hot = HIGHLIGHT.has(r.name);
    const color = hot ? LINE_COLOR[r.name] : 'rgba(148,163,184,.16)';
    const width = hot ? 3 : 1.3;
    lines.push(`<path class="g1" data-hot="${hot ? 1 : 0}" d="M ${PANEL_W} ${y1} C ${PANEL_W + 60} ${y1}, ${PANEL_W + 180} ${y2}, ${PANEL_W + GAP} ${y2}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round"/>`);
    lines.push(`<path class="g2" data-hot="${hot ? 1 : 0}" d="M ${PANEL_W * 2 + GAP} ${y2} C ${PANEL_W * 2 + GAP + 60} ${y2}, ${PANEL_W * 2 + GAP + 180} ${y3}, ${PANEL_W * 2 + GAP * 2} ${y3}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round"/>`);
  });

  return pageShell(`${header()}
  <div class="titleBlock">
    <div class="kicker">THE RANK CHANGE · LEFT TO RIGHT</div>
    <div class="h1" id="camTitle">ASSISTS</div>
    <div class="sub">Assists → turnovers → AST/TO · min 5 games / 10 MPG · season 2026-27</div>
  </div>
  <div class="camViewport">
    <div class="camCanvas" id="camCanvas">
      ${panel(byAst, 'ast', 0)}
      ${panel(byTov, 'tov', PANEL_W + GAP)}
      ${panel(byRatio, 'ratio', 2 * (PANEL_W + GAP))}
      <svg class="camLines" viewBox="0 0 3360 1400" preserveAspectRatio="none">${lines.join('')}</svg>
    </div>
    <div class="camNote" id="camNote">SATORANSKY 19 → 1 · HIFI 17 → 20</div>
  </div>
  ${footer()}
  <script>
  const camera = document.getElementById('camCanvas');
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeInOutCubic = (x) => x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const g1 = [...document.querySelectorAll('.g1')].map((el, i) => ({ el, i, len: el.getTotalLength() }));
  const g2 = [...document.querySelectorAll('.g2')].map((el, i) => ({ el, i, len: el.getTotalLength() }));
  [...g1, ...g2].forEach((l) => { l.el.style.strokeDasharray = l.len; l.el.style.strokeDashoffset = l.len; });
  window.setFrame = function(t) {
    const titleEl = document.getElementById('camTitle');
    const titleText = t < 2.5 ? 'ASSISTS' : t < 7.5 ? 'TURNOVERS' : 'AST/TO';
    if (titleEl.textContent !== titleText) titleEl.textContent = titleText;
    let x = 0;
    if (t < 1.0) x = 0;
    else if (t < 4.0) x = 1200 * easeInOutCubic((t - 1.0) / 3.0);
    else if (t < 6.0) x = 1200;
    else if (t < 9.0) x = 1200 + 1200 * easeInOutCubic((t - 6.0) / 3.0);
    else x = 2400;
    camera.style.transform = 'translateX(' + (-x) + 'px)';
    const p1 = easeOutCubic(clamp((t - 1.0) / 3.0));
    g1.forEach((l) => {
      l.el.style.strokeDashoffset = l.len * (1 - p1);
      l.el.style.opacity = l.el.dataset.hot === '1' ? 1 : 0.16;
    });
    const p2 = easeOutCubic(clamp((t - 6.0) / 3.0));
    g2.forEach((l) => {
      l.el.style.strokeDashoffset = l.len * (1 - p2);
      l.el.style.opacity = l.el.dataset.hot === '1' ? 1 : 0.16;
    });
    document.getElementById('camNote').style.opacity = clamp((t - 9.0) / 0.5);
  };
  window.setFrame(0);
  </script>`);
}


function morphHtml() {
  const rowHtml = rows.map((r, i) => `
    <div class="row" id="mrow-${i}" style="transform:translateY(${r.astIndex * 68}px)">
      <div class="rank" id="mrank-${i}">${String(r.astRank).padStart(2, '0')}</div>
      <div class="who">
        <div class="name" id="mname-${i}">${r.name}</div>
        <div class="team">${r.team}</div>
      </div>
      <div class="track"><div class="fill" id="mfill-${i}"></div></div>
      <div class="val" id="mval-${i}">0.0</div>
    </div>`).join('');

  return pageShell(`${header()}
  <div class="titleBlock">
    <div class="kicker">THE RANK CHANGE · FIXED FRAME</div>
    <div class="h1" id="morphTitle">ASSISTS</div>
    <div class="sub">Assists → turnovers → AST/TO · min 5 games / 10 MPG · season 2026-27</div>
  </div>
  <div class="axis"><span>0</span><span id="morphAxis">6.5 AST</span></div>
  <div class="chart">${rowHtml}</div>
  ${footer()}
  <script>
  const ROWS = ${JSON.stringify(rows)};
  const HOT = ${JSON.stringify([...HIGHLIGHT])};
  const ROW_H = 68;
  const SKY = '${core.sky}', RED = '${core.red}', GREEN = '${core.green}';
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - x, 3);
  const easeInOutCubic = (x) => x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const lerp = (a, b, t) => a + (b - a) * t;
  const r1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
  const els = ROWS.map((r, i) => ({
    row: document.getElementById('mrow-' + i),
      text: document.querySelectorAll('#mrow-' + i + ' .rank, #mrow-' + i + ' .who, #mrow-' + i + ' .val'),
      rank: document.getElementById('mrank-' + i),
    name: document.getElementById('mname-' + i),
    fill: document.getElementById('mfill-' + i),
    val: document.getElementById('mval-' + i),
  }));
  const title = document.getElementById('morphTitle');
  const axis = document.getElementById('morphAxis');

  window.setFrame = function(t) {
    const isAst = t < 6.8;
    const isTov = t >= 6.8 && t < 14.8;
    title.textContent = isAst ? 'ASSISTS' : isTov ? 'TURNOVERS' : 'AST/TO';
    axis.textContent = isAst ? '6.5 AST' : isTov ? '3.0 TOV' : '4.5 AST/TO';

    for (let i = 0; i < ROWS.length; i++) {
      const r = ROWS[i];
      const el = els[i];
      let y, width = 0, val = '0.0', valOp = 0, color = SKY, rank = r.astRank;

      if (t < 6.0) {
        const start = 0.6 + (19 - r.astIndex) * 0.18;
        const p = easeOutCubic(clamp((t - start) / 0.7));
        y = r.astIndex * ROW_H;
        width = (r.ast / 6.5) * p;
        val = r1(r.ast * p);
        valOp = 1;
        color = SKY;
        rank = r.astRank;
      } else if (t < 8.0) {
        const m = easeInOutCubic(clamp((t - 6.0) / 1.6));
        y = lerp(r.astIndex * ROW_H, r.tovIndex * ROW_H, m);
        color = RED;
        rank = t < 6.8 ? r.astRank : r.tovRank;
      } else if (t < 14.0) {
        const start = 8.0 + (19 - r.tovIndex) * 0.18;
        const p = easeOutCubic(clamp((t - start) / 0.7));
        y = r.tovIndex * ROW_H;
        width = (r.tov / 3.0) * p;
        val = r1(r.tov * p);
        valOp = 1;
        color = RED;
        rank = r.tovRank;
      } else if (t < 16.0) {
        const m = easeInOutCubic(clamp((t - 14.0) / 1.6));
        y = lerp(r.tovIndex * ROW_H, r.ratioIndex * ROW_H, m);
        color = GREEN;
        rank = t < 14.8 ? r.tovRank : r.ratioRank;
      } else {
        const start = 16.0 + (19 - r.ratioIndex) * 0.18;
        const p = easeOutCubic(clamp((t - start) / 0.7));
        y = r.ratioIndex * ROW_H;
        width = (r.ratio / 4.5) * p;
        val = r1(r.ratio * p);
        valOp = 1;
        color = GREEN;
        rank = r.ratioRank;
      }

      const hot = HOT.includes(r.name);
      let textOpacity = clamp((t - 0.1) / 0.4);
      if (t >= 6.0 && t < 8.0) {
        const elapsed = t - 6.0;
        textOpacity *= elapsed < 0.25 ? 1 - elapsed / 0.25 : elapsed >= 1.45 ? clamp((elapsed - 1.45) / 0.3) : 0;
      } else if (t >= 14.0 && t < 16.0) {
        const elapsed = t - 14.0;
        textOpacity *= elapsed < 0.25 ? 1 - elapsed / 0.25 : elapsed >= 1.45 ? clamp((elapsed - 1.45) / 0.3) : 0;
      }
      el.text.forEach((node) => { node.style.opacity = textOpacity; });
      el.row.style.transform = 'translateY(' + y.toFixed(2) + 'px)';
      el.fill.style.width = (width * 100).toFixed(2) + '%';
      el.fill.style.background = color;
      el.val.textContent = val;
      el.val.style.opacity = valOp;
      el.val.style.color = color;
      el.rank.textContent = String(rank).padStart(2, '0');
      el.name.style.color = (hot || rank <= 3) ? '${core.text}' : '#cbd5e1';
    }
  };
  window.setFrame(0);
  </script>`);
}


function endHtml() {
  return pageShell(`${header()}
  <div class="endInner">
    <div class="kicker">THE READ</div>
    <div class="endTitle">SAME 20.<br><span style="color:${core.orange2}">THREE RANKINGS.</span></div>
    <div class="endSub">Current 2026-27 local API data · minimum 5 games and 10 minutes per game.</div>
    <div class="endCards">
      ${byRatio.slice(0, 3).map((r) => `<div class="endCard"><div class="endName">${r.name} · AST/TO</div><div class="endVal">${r.ratioText}</div><div class="hookMeta">AST ${String(r.astRank).padStart(2, '0')} → ratio ${String(r.ratioRank).padStart(2, '0')}</div></div>`).join('')}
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

async function renderScene(browser, html, dir, clipDur, isTimeline) {
  const frames = Math.round(clipDur * FPS);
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

  const scenes = [
    { html: hookHtml(), dir: 'hook', dur: DUR.hook, timeline: false, tag: 'hook' },
    { html: morphHtml(), dir: 'morph', dur: DUR.morph, timeline: true, tag: 'morph' },
    { html: endHtml(), dir: 'end', dur: DUR.end, timeline: false, tag: 'end' },
  ];

  const clips = [];
  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    const clipDur = s.dur + (i < scenes.length - 1 ? XF : 0);
    clips.push(await renderScene(browser, s.html, path.join(TMP, s.dir), clipDur, s.timeline));
    console.log(`${s.tag} done`);
  }

  await browser.close();

  const offsets = [];
  let acc = 0;
  for (let i = 0; i < scenes.length - 1; i++) {
    acc += scenes[i].dur;
    offsets.push(acc);
  }

  const fc = [];
  let vlabel = '0:v';
  for (let i = 1; i < clips.length; i++) {
    const out = `v${i}`;
    fc.push(`[${vlabel}][${i}:v]xfade=transition=fade:duration=${XF}:offset=${offsets[i - 1].toFixed(3)}[${out}]`);
    vlabel = out;
  }
  fc.push(`[${vlabel}]fade=t=in:st=0:d=0.35,fade=t=out:st=${(TOTAL - 0.6).toFixed(2)}:d=0.6,format=yuv420p[vout]`);

  const inputs = [];
  for (const c of clips) inputs.push('-i', c);
  run([
    ...inputs,
    '-filter_complex', fc.join(';'),
    '-map', '[vout]', '-t', TOTAL.toFixed(3), '-an',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-r', String(FPS),
    '-movflags', '+faststart', OUT,
  ], 'final');

  const leaders = (items, valueKey, count = 3) => items.slice(0, count).map((r, i) => `${i + 1}. ${r.name} ${r[`${valueKey}Text`]}`).join('\n');
  const txt = `The same 20 assist leaders, ranked three ways.\n\nASSISTS (per game):\n${leaders(rows, 'ast')}\n\nTURNOVERS (most first):\n${leaders(byTov, 'tov')}\n\nAST/TO (best first):\n${leaders(byRatio, 'ratio')}\n\nSeason 2026-27 · current local API data · min 5 games / 10 MPG · source: Catch & Stats local API\n\n#EuroLeague #BasketballAnalytics #CatchAndStats #EuroLeagueStats #Assists #Turnovers #BasketballData #DataViz`;
  fs.writeFileSync(TXT, txt, 'utf8');

  const csvEscape = (value) => `"${String(value).replace(/"/g, '""')}"`;
  const csv = ['ast_rank,player,team,ast,tov_rank,tov,ratio_rank,ast_to,min_games,min_minutes,season',
    ...rows.map((r) => [r.astRank, csvEscape(r.name), csvEscape(r.team), r.astText, r.tovRank, r.tovText, r.ratioRank, r.ratioText, 5, 10, '2026-27'].join(','))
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

})();
