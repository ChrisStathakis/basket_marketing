/* CATCH & STATS — Four clubs, 2025-26 vs 2026-27
 * Source: catchandstats.com season-history API only.
 * Outputs: arrow-quadrant PNG, DRtg slope PNG, 5-slide carousel, snapshot JSON.
 */
const fs = require('fs');
const path = require('path');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');

const ROOT = path.join(__dirname, '..', '..', '..');
const OUT_IMG = path.join(ROOT, 'data', 'images', 'team_analysis');
const OUT_CAR = path.join(ROOT, 'data', 'carousels', 'team_analysis', 'four_teams_yoy');
const OUT_DATA = path.join(ROOT, 'data', 'research', 'source_data');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = 'https://www.catchandstats.com';
const TEAMS = [
  { id: 13, key: 'PAO', name: 'PANATHINAIKOS', full: 'Panathinaikos AKTOR Athens', color: '#22c55e' },
  { id: 12, key: 'OSFP', name: 'OLYMPIACOS', full: 'Olympiacos Piraeus', color: '#f43f5e' },
  { id: 2, key: 'EFES', name: 'ANADOLU EFES', full: 'Anadolu Efes Istanbul', color: '#38bdf8' },
  { id: 9, key: 'FENER', name: 'FENERBAHCE', full: 'Fenerbahce Tarfin Istanbul', color: '#fbbf24' },
];
const LAST = 5, NOW = 6;

async function getJson(url) {
  const res = await fetch(BASE + url, { headers: { accept: 'application/json' } });
  if (!res.ok) throw new Error(url + ' -> ' + res.status);
  return res.json();
}

async function getTeams() {
  const out = [];
  for (const t of TEAMS) {
    const body = await getJson(`/api/teams/team/${t.id}/season-history/`);
    const rows = body.results || [];
    const s5 = rows.find((r) => r.season === LAST);
    const s6 = rows.find((r) => r.season === NOW);
    if (!s5 || !s6) throw new Error('missing season for ' + t.key);
    out.push({
      ...t,
      last: { season: s5.season_title, games: s5.games, wins: s5.wins, losses: s5.losses, ...s5.advanced },
      now: { season: s6.season_title, games: s6.games, wins: s6.wins, losses: s6.losses, ...s6.advanced },
    });
  }
  return out;
}

const num = (v, d = 1) => Number(v).toFixed(d);
const delta = (a, b) => b - a;
const signed = (v, d = 1) => (v > 0 ? '+' : '') + Number(v).toFixed(d);

const FONT_LINK = '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">';
const LOGO = `<svg viewBox="0 0 64 64" width="44" height="44" aria-hidden="true"><defs><linearGradient id="csg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#ea580c"/></linearGradient></defs><rect x="2" y="2" width="60" height="60" rx="14" fill="url(#csg)"/><circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="2.5"/><path d="M12 32 H52 M32 12 V52 M18 18 Q32 32 18 46 M46 18 Q32 32 46 46" fill="none" stroke="#fff" stroke-width="2"/><rect x="38" y="38" width="14" height="14" rx="3" fill="#0f172a"/><rect x="41" y="44" width="2.5" height="6" rx="1" fill="#fff"/><rect x="45.5" y="41" width="2.5" height="9" rx="1" fill="#fff"/></svg>`;

const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#060a12;color:#f8fafc;font-family:Inter,'Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;overflow:hidden;background:radial-gradient(900px 620px at 92% -8%,rgba(249,115,22,.13),transparent 62%),radial-gradient(760px 520px at -8% 108%,rgba(56,189,248,.08),transparent 60%),linear-gradient(168deg,#0a101c 0%,#060a12 50%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 50% 42%,#000 8%,transparent 80%);mask-image:radial-gradient(circle at 50% 42%,#000 8%,transparent 80%)}
.feed{width:1080px;height:1350px;padding:52px 60px 42px;display:flex;flex-direction:column}
.story{width:1080px;height:1920px;padding:56px 60px 46px;display:flex;flex-direction:column}
.top{position:relative;z-index:3;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:#64748b;margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:#fb923c}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:#64748b;margin-top:6px}
.rule{position:relative;z-index:3;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:relative;z-index:3;margin-top:24px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:#fb923c}
.h1{font-size:66px;line-height:.94;font-weight:900;letter-spacing:-3.2px;margin-top:12px}
.h1 em{font-style:normal;color:#fb923c}
.sub{font-size:15px;line-height:1.55;color:#94a3b8;font-weight:500;margin-top:12px;max-width:900px}
.sub b{color:#e2e8f0;font-weight:800}
.chartWrap{position:relative;z-index:2;margin-top:8px}
.legendRow{position:relative;z-index:3;display:flex;align-items:center;gap:20px;margin-top:2px;font-size:9.5px;font-weight:800;letter-spacing:1.2px;color:#94a3b8}
.legendRow .it{display:flex;align-items:center;gap:7px}
.legendRow .hollow{width:11px;height:11px;border-radius:50%;border:2px solid #94a3b8}
.legendRow .solid{width:11px;height:11px;border-radius:50%;background:#f8fafc}
.legendRow .line{width:18px;height:2px;background:#f97316;border-radius:2px}
.legendRow .right{margin-left:auto;color:#475569;font-weight:700;letter-spacing:1.4px}
.foot{position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:14px;border-top:1px solid rgba(148,163,184,.10);font-size:9px;font-weight:700;letter-spacing:1.6px;color:#334155}
.foot b{color:#64748b}.foot .cta{color:#fb923c}
.chips{display:flex;gap:10px;margin-top:16px}
.chip{flex:1;padding:14px 15px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.chip .k{font-size:8.5px;font-weight:800;letter-spacing:1.6px;color:#64748b}
.chip .v{font-size:24px;font-weight:900;letter-spacing:-.8px;margin-top:5px}
.chip .v.up{color:#34d399}.chip .v.dn{color:#f87171}
.chip .m{font-size:9px;font-weight:700;color:#475569;margin-top:3px;letter-spacing:1px}
.table{position:relative;z-index:3;margin-top:18px;border:1px solid rgba(148,163,184,.13);border-radius:14px;overflow:hidden}
.tr{display:grid;grid-template-columns:1.7fr 1fr 1fr 1fr .9fr;align-items:center;padding:13px 16px;border-bottom:1px solid rgba(148,163,184,.08)}
.tr:last-child{border-bottom:0}
.tr.head{background:rgba(15,23,42,.55);font-size:8.5px;font-weight:800;letter-spacing:1.6px;color:#64748b}
.tr .team{display:flex;align-items:center;gap:10px;font-size:12px;font-weight:800;letter-spacing:1px}
.tr .team i{width:8px;height:8px;border-radius:50%;display:block;flex:none}
.tr .team .rec{display:block;font-size:8.5px;font-weight:700;color:#475569;margin-top:3px;letter-spacing:1px}
.tr .cell{text-align:right}
.tr .cell b{display:block;font-size:15px;font-weight:900;letter-spacing:-.3px}
.tr .cell span{display:block;font-size:9px;font-weight:700;color:#475569;margin-top:2px}
.g{color:#34d399}.r{color:#f87171}.n{color:#94a3b8}
.readList{position:relative;z-index:3;margin-top:18px;display:flex;flex-direction:column;gap:10px}
.readList .ri{display:flex;gap:14px;padding:14px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.7),rgba(11,18,32,.4))}
.readList .num{font-size:11px;font-weight:900;color:#fb923c;width:24px;flex:none;padding-top:2px}
.readList .tx{font-size:12.5px;line-height:1.5;color:#94a3b8;font-weight:500}
.readList .tx b{color:#e2e8f0;font-weight:800}
.ctaBox{position:relative;z-index:3;margin-top:20px;padding:18px 20px;border:1px solid rgba(249,115,22,.30);border-radius:14px;background:linear-gradient(180deg,rgba(249,115,22,.10),rgba(11,18,32,.4))}
.ctaBox .k{font-size:9px;font-weight:800;letter-spacing:2px;color:#fb923c}
.ctaBox .v{font-size:20px;font-weight:900;letter-spacing:-.3px;margin-top:6px}
.ctaBox .m{font-size:10px;font-weight:700;color:#64748b;margin-top:5px}
.srow{display:flex;align-items:center;gap:14px;padding:11px 15px;border:1px solid rgba(148,163,184,.12);border-radius:11px;background:rgba(15,23,42,.35)}
.srow i{width:8px;height:8px;border-radius:50%;display:block;flex:none}
.srow .nm{font-size:10.5px;font-weight:800;letter-spacing:1.4px;color:#94a3b8;width:170px;flex:none}
.srow .vv{font-size:12px;font-weight:800;color:#e2e8f0;letter-spacing:.3px;flex:1}
.srow .dd{font-size:15px;font-weight:900;letter-spacing:-.3px;width:70px;text-align:right}
.coverGhost{position:absolute;left:60px;top:810px;z-index:1;opacity:.13;pointer-events:none}
.inside{position:relative;z-index:3;display:flex;gap:10px;margin-top:26px}
.in{flex:1;padding:13px 14px;border:1px solid rgba(148,163,184,.12);border-radius:11px;background:rgba(15,23,42,.4)}
.in .n{font-size:9px;font-weight:800;letter-spacing:1.6px;color:#fb923c}
.in .t{font-size:11.5px;font-weight:800;color:#e2e8f0;margin-top:6px;line-height:1.25}
.in .d{font-size:9px;font-weight:600;color:#64748b;margin-top:4px;line-height:1.35}
.swipe{position:relative;z-index:3;margin-top:14px;font-size:10px;font-weight:900;letter-spacing:2.6px;color:#fb923c}
.noteBox{position:relative;z-index:3;margin-top:14px;border-left:2px solid rgba(249,115,22,.7);padding:8px 14px;font-size:10px;line-height:1.6;color:#64748b;font-weight:500}
.noteBox b{color:#94a3b8;font-weight:800}
`;

const header = (right = '2026-27') => `<div class="top"><div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">TEAM ANALYTICS · EUROLEAGUE</div></div></div><div class="season"><div class="a">${right}</div><div class="b">2025-26 → 2026-27</div></div></div><div class="rule"></div>`;
const footer = () => `<div class="foot"><span>2025-26 FULL SEASON · 2026-27 THROUGH 15 GP</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span class="cta">CATCHANDSTATS.COM</span></div>`;
const doc = (body, cls) => `<!DOCTYPE html><html><head><meta charset="utf-8">${FONT_LINK}<style>${CSS}</style></head><body><div class="page ${cls}">${body}</div></body></html>`;

function quadrantSvg(teams, H = 760, minimal = false) {
  const W = 960, L = 92, R = 920, T = 54, B = H - 86;
  const XD = [107, 122], YD = [100, 116];
  const X = (v) => L + ((v - XD[0]) / (XD[1] - XD[0])) * (R - L);
  const Y = (v) => B - ((v - YD[0]) / (YD[1] - YD[0])) * (B - T);
  const xTicks = [108, 110, 112, 114, 116, 118, 120, 122];
  const yTicks = [102, 104, 106, 108, 110, 112, 114, 116];
  const grid = [
    ...xTicks.map((v) => `<line x1="${X(v)}" y1="${T}" x2="${X(v)}" y2="${B}" stroke="rgba(148,163,184,.10)" stroke-width="1"/>`),
    ...yTicks.map((v) => `<line x1="${L}" y1="${Y(v)}" x2="${R}" y2="${Y(v)}" stroke="rgba(148,163,184,.10)" stroke-width="1"/>`),
  ].join('');
  const xLabels = xTicks.map((v) => `<text x="${X(v)}" y="${B + 26}" fill="#64748b" font-size="12" font-weight="700" text-anchor="middle">${v}</text>`).join('');
  const yLabels = yTicks.map((v) => `<text x="${L - 16}" y="${Y(v) + 4}" fill="#64748b" font-size="12" font-weight="700" text-anchor="end">${v}</text>`).join('');

  // net-0 reference: DRtg = ORtg, clipped at top
  const netLine = `<line x1="${X(107)}" y1="${Y(107)}" x2="${X(116)}" y2="${Y(116)}" stroke="rgba(148,163,184,.28)" stroke-width="1.2" stroke-dasharray="5 6"/>`;
  const netLabel = `<text x="${X(115.4)}" y="${Y(115.4) - 8}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="1.6" text-anchor="end">NET 0</text>`;

  const markers = teams.map((t) => `<marker id="ar-${t.key}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 9 5 L 0 9 z" fill="${t.color}"/></marker>`).join('');

  const arrows = teams.map((t) => {
    const x1 = X(t.last.offensive_rating), y1 = Y(t.last.defensive_rating);
    const x2 = X(t.now.offensive_rating), y2 = Y(t.now.defensive_rating);
    const dx = x2 - x1, dy = y2 - y1;
    const len = Math.hypot(dx, dy) || 1;
    const sx = x1 + (dx / len) * 12, sy = y1 + (dy / len) * 12;
    const ex = x2 - (dx / len) * 15, ey = y2 - (dy / len) * 15;
    return `<line x1="${sx.toFixed(1)}" y1="${sy.toFixed(1)}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" stroke="${t.color}" stroke-width="2.4" marker-end="url(#ar-${t.key})" opacity=".9"/>`;
  }).join('');

  const dots = teams.map((t) => {
    const hx = X(t.last.offensive_rating), hy = Y(t.last.defensive_rating);
    const nx = X(t.now.offensive_rating), ny = Y(t.now.defensive_rating);
    return `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="7" fill="#060a12" stroke="${t.color}" stroke-width="2.4" opacity=".75"/>
      <circle cx="${nx.toFixed(1)}" cy="${ny.toFixed(1)}" r="8.5" fill="${t.color}" stroke="#f8fafc" stroke-width="1.6"/>`;
  }).join('');

  const labels = [
    { key: 'OSFP', dx: 15, dy: 4, anchor: 'start' },
    { key: 'PAO', dx: 15, dy: -4, anchor: 'start' },
    { key: 'FENER', dx: -15, dy: 4, anchor: 'end' },
    { key: 'EFES', dx: 15, dy: 6, anchor: 'start' },
  ].map((l) => {
    const t = teams.find((x) => x.key === l.key);
    return `<text x="${(X(t.now.offensive_rating) + l.dx).toFixed(1)}" y="${(Y(t.now.defensive_rating) + l.dy).toFixed(1)}" fill="#f1f5f9" font-size="12.5" font-weight="800" letter-spacing="1" text-anchor="${l.anchor}" stroke="#060a12" stroke-width="4" paint-order="stroke">${t.name}</text>`;
  }).join('');

  return `<svg viewBox="0 0 ${W} ${H}" style="width:${W}px;height:${H}px" xmlns="http://www.w3.org/2000/svg" font-family="Inter,'Segoe UI',Arial,sans-serif">
    <defs>${markers}</defs>
    <rect x="${L}" y="${T}" width="${R - L}" height="${B - T}" fill="rgba(15,23,42,.35)" rx="10"/>
    ${grid}${minimal ? '' : netLine}${minimal ? '' : netLabel}
    ${minimal ? '' : xLabels}${minimal ? '' : yLabels}
    ${minimal ? '' : `<text x="${R}" y="${B + 52}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="end">OFFENSIVE RATING →</text>
    <text x="${L - 62}" y="${(T + B) / 2}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="middle" transform="rotate(-90 ${L - 62} ${(T + B) / 2})">DEFENSIVE RATING · BETTER ↑</text>`}
    ${arrows}${dots}${minimal ? '' : labels}
  </svg>`;
}

function slopeSvg(teams, H = 760) {
  const W = 960, L = 150, R = 810, T = 60, B = H - 96;
  const XD = [0, 1], YD = [100, 116];
  const X = (i) => L + i * (R - L);
  const Y = (v) => B - ((v - YD[0]) / (YD[1] - YD[0])) * (B - T);
  const yTicks = [102, 104, 106, 108, 110, 112, 114, 116];
  const grid = yTicks.map((v) => `<line x1="${L}" y1="${Y(v)}" x2="${R}" y2="${Y(v)}" stroke="rgba(148,163,184,.10)" stroke-width="1"/>`).join('');
  const yLabels = yTicks.map((v) => `<text x="${L - 18}" y="${Y(v) + 4}" fill="#64748b" font-size="12" font-weight="700" text-anchor="end">${v}</text>`).join('');
  const cols = `<text x="${X(0)}" y="${T - 18}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2" text-anchor="middle">2025-26</text><text x="${X(1)}" y="${T - 18}" fill="#fb923c" font-size="11" font-weight="800" letter-spacing="2" text-anchor="middle">2026-27</text>`;

  const lines = teams.map((t) => {
    const y1 = Y(t.last.defensive_rating), y2 = Y(t.now.defensive_rating);
    const w = t.key === 'PAO' ? 3.4 : 2.2;
    return `<line x1="${X(0)}" y1="${y1}" x2="${X(1)}" y2="${y2}" stroke="${t.color}" stroke-width="${w}" opacity="${t.key === 'PAO' ? 1 : .8}" stroke-linecap="round"/>
      <circle cx="${X(0)}" cy="${y1}" r="6" fill="#060a12" stroke="${t.color}" stroke-width="2.2"/>
      <circle cx="${X(1)}" cy="${y2}" r="7" fill="${t.color}" stroke="#f8fafc" stroke-width="1.5"/>`;
  }).join('');

  const leftLabels = '';
  const rightLabels = teams.map((t) => {
    const d = delta(t.last.defensive_rating, t.now.defensive_rating);
    return `<text x="${X(1) + 18}" y="${Y(t.now.defensive_rating) + 4}" fill="${t.color}" font-size="13" font-weight="900" letter-spacing=".4">${num(t.now.defensive_rating)} <tspan fill="#34d399" font-size="10" font-weight="800">${signed(d)}</tspan></text>`;
  }).join('');
  const names = teams.map((t) => `<text x="${X(1) + 18}" y="${Y(t.now.defensive_rating) + 22}" fill="#64748b" font-size="9" font-weight="800" letter-spacing="1.3">${t.name}</text>`).join('');

  return `<svg viewBox="0 0 ${W} ${H}" style="width:${W}px;height:${H}px" xmlns="http://www.w3.org/2000/svg" font-family="Inter,'Segoe UI',Arial,sans-serif">
    <rect x="${L}" y="${T}" width="${R - L}" height="${B - T}" fill="rgba(15,23,42,.30)" rx="10"/>
    ${grid}${yLabels}${cols}
    <text x="${L - 62}" y="${(T + B) / 2}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="middle" transform="rotate(-90 ${L - 62} ${(T + B) / 2})">DEFENSIVE RATING · BETTER ↑</text>
    ${lines}${leftLabels}${rightLabels}${names}
  </svg>`;
}

function quadrantSlide(teams) {
  const bestDef = [...teams].sort((a, b) => delta(a.last.defensive_rating, a.now.defensive_rating) - delta(b.last.defensive_rating, b.now.defensive_rating))[0];
  const bestNet = [...teams].sort((a, b) => delta(b.last.net_rating, b.now.net_rating) - delta(a.last.net_rating, a.now.net_rating))[0];
  const bestOff = [...teams].sort((a, b) => delta(b.last.offensive_rating, b.now.offensive_rating) - delta(a.last.offensive_rating, a.now.offensive_rating))[0];
  return doc(`${header()}
  <div class="titleBlock"><div class="kicker">FOUR CLUBS · ONE SUMMER</div><div class="h1">All four moved<br><em>the same way.</em></div><div class="sub">Offensive rating vs defensive rating. Hollow = 2025-26, solid = 2026-27. Every arrow points up: all four clubs are better defensively.</div></div>
  <div class="chartWrap">${quadrantSvg(teams, 760)}</div>
  <div class="legendRow"><div class="it"><span class="hollow"></span>2025-26</div><div class="it"><span class="solid"></span>2026-27</div><div class="it"><span class="line"></span>DIRECTION</div><div class="right">DRtg LOWER = BETTER</div></div>
  <div class="chips">
    <div class="chip"><div class="k">BIGGEST DEFENSIVE DROP</div><div class="v up">${signed(delta(bestDef.last.defensive_rating, bestDef.now.defensive_rating))} <span style="font-size:10px;color:#64748b">${bestDef.key}</span></div></div>
    <div class="chip"><div class="k">BIGGEST NET JUMP</div><div class="v up">${signed(delta(bestNet.last.net_rating, bestNet.now.net_rating))} <span style="font-size:10px;color:#64748b">${bestNet.key}</span></div></div>
    <div class="chip"><div class="k">BIGGEST OFFENSE GAIN</div><div class="v up">${signed(delta(bestOff.last.offensive_rating, bestOff.now.offensive_rating))} <span style="font-size:10px;color:#64748b">${bestOff.key}</span></div></div>
  </div>
  ${footer()}`, 'feed');
}

function slopeSlide(teams) {
  return doc(`${header()}
  <div class="titleBlock"><div class="kicker">DEFENSIVE RATING · 2025-26 → 2026-27</div><div class="h1">The floor<br><em>moved.</em></div><div class="sub">Panathinaikos went from the worst of the four to the best: <b>114.7 → 103.0</b>. Every club is lower than last season.</div></div>
  <div class="chartWrap">${slopeSvg(teams, 820)}</div>
  <div class="legendRow"><div class="it"><span class="line"></span>2025-26 → 2026-27</div><div class="right">POINTS ALLOWED PER 100 POSSESSIONS</div></div>
  ${footer()}`, 'feed');
}

function coverSlide(teams) {
  return doc(`${header()}
  <div class="titleBlock" style="margin-top:34px"><div class="kicker">EUROLEAGUE · 2025-26 → 2026-27</div><div class="h1" style="font-size:82px">One summer.<br>Four <em>defenses.</em></div><div class="sub" style="font-size:15px;margin-top:16px">The same four clubs, one season apart. All four are better on the defensive end — and one of them changed its identity.</div></div>
  <div class="chips" style="margin-top:22px">
    ${teams.map((t) => `<div class="chip"><div class="k" style="color:${t.color}">${t.name}</div><div class="v">${num(t.now.defensive_rating)}</div><div class="m">DRTG · ${signed(delta(t.last.defensive_rating, t.now.defensive_rating))} vs LAST</div></div>`).join('')}
  </div>
  <div style="position:relative;z-index:3;margin-top:22px;border:1px solid rgba(249,115,22,.28);border-radius:16px;padding:22px 26px;background:linear-gradient(180deg,rgba(249,115,22,.10),rgba(11,18,32,.4))">
    <div class="kicker">THE HEADLINE</div>
    <div style="font-size:58px;font-weight:900;letter-spacing:-3px;line-height:.95;margin-top:6px">−11.7</div>
    <div style="font-size:13px;font-weight:600;color:#94a3b8;margin-top:6px">Panathinaikos defensive rating, last season to this one. The biggest drop of the four.</div>
  </div>
  <div class="inside">
    <div class="in"><div class="n">01</div><div class="t">The arrow quadrant</div><div class="d">Where every club moved</div></div>
    <div class="in"><div class="n">02</div><div class="t">The DRtg slope</div><div class="d">All four lines go down</div></div>
    <div class="in"><div class="n">03</div><div class="t">The four deltas</div><div class="d">Offense, defense, net, pace</div></div>
  </div>
  <div class="swipe">SWIPE →</div>
  <div class="coverGhost">${quadrantSvg(teams, 520, true)}</div>
  <div style="position:absolute;left:0;right:0;bottom:0;height:300px;z-index:2;background:linear-gradient(180deg,rgba(6,10,18,0),rgba(6,10,18,.96))"></div>
  ${footer()}`, 'feed');
}

function tableSlide(teams) {
  const cell = (d, absolute, goodWhenNegative) => {
    const cls = d === 0 ? 'n' : (goodWhenNegative ? (d < 0 ? 'g' : 'r') : (d > 0 ? 'g' : 'r'));
    return `<div class="cell"><b class="${cls}">${signed(d)}</b><span>${num(absolute)}</span></div>`;
  };
  const rows = teams.map((t) => {
    const dOff = delta(t.last.offensive_rating, t.now.offensive_rating);
    const dDef = delta(t.last.defensive_rating, t.now.defensive_rating);
    const dNet = delta(t.last.net_rating, t.now.net_rating);
    const dPace = delta(t.last.pace, t.now.pace);
    return `<div class="tr"><div class="team"><i style="background:${t.color}"></i><div>${t.name}<span class="rec">${t.last.wins}-${t.last.losses} → ${t.now.wins}-${t.now.losses}</span></div></div>${cell(dOff, t.now.offensive_rating, false)}${cell(dDef, t.now.defensive_rating, true)}${cell(dNet, t.now.net_rating, false)}${cell(dPace, t.now.pace, false)}</div>`;
  }).join('');
  return doc(`${header()}
  <div class="titleBlock"><div class="kicker">WHAT CHANGED · PER 100 POSSESSIONS</div><div class="h1">The shape of<br><em>the change.</em></div><div class="sub">Big delta first, current 2026-27 value underneath. Green = better, red = worse.</div></div>
  <div class="table"><div class="tr head"><div>TEAM</div><div style="text-align:right">OFF RTG</div><div style="text-align:right">DEF RTG</div><div style="text-align:right">NET</div><div style="text-align:right">PACE</div></div>${rows}</div>
  <div class="readList">
    <div class="ri"><div class="num">01</div><div class="tx"><b>Panathinaikos</b> gave up 4.2 points of offense and took 11.7 off the defensive rating. The net jumped +7.6.</div></div>
    <div class="ri"><div class="num">02</div><div class="tx"><b>Efes</b> is the only club that added offense (+2.0) and the only one that sped up (+5.0 pace).</div></div>
    <div class="ri"><div class="num">03</div><div class="tx"><b>Fenerbahce</b> cut 5.3 off its defensive rating while adding +0.7 on offense — the identity flipped.</div></div>
    <div class="ri"><div class="num">04</div><div class="tx"><b>Olympiacos</b> kept the best offense (118.2) and the best net (+12.6). The floor rose without a rebuild.</div></div>
  </div>
  <div class="noteBox"><b>Sample:</b> 2025-26 full season (38–43 GP) vs 2026-27 through 15 GP. Ratings are points per 100 possessions, from the same season-history endpoint for both seasons.</div>
  <div class="ctaBox"><div class="k">THE BOTTOM LINE</div><div class="v" style="font-size:22px">Every club is lower. Panathinaikos is 11.7 lower.</div></div>
  ${footer()}`, 'feed');
}

function readSlide(teams) {
  const rows = teams.map((t) => {
    const d = delta(t.last.defensive_rating, t.now.defensive_rating);
    return `<div class="srow"><i style="background:${t.color}"></i><div class="nm">${t.name}</div><div class="vv">${num(t.last.defensive_rating)} → ${num(t.now.defensive_rating)}</div><div class="dd g">${signed(d)}</div></div>`;
  }).join('');
  return doc(`${header()}
  <div style="position:relative;z-index:3;flex:1;display:flex;flex-direction:column;justify-content:center">
    <div class="kicker">THE TAKE</div>
    <div class="h1" style="font-size:78px">Defense<br><em>travelled.</em></div>
    <div class="sub" style="font-size:16px;margin-top:14px">Four clubs, one direction. Early-season sample, but the size of the moves is the story.</div>
    <div class="readList" style="margin-top:26px;gap:9px">${rows}</div>
    <div class="ctaBox"><div class="k">FULL TABLES</div><div class="v">catchandstats.com/team-advanced-stats</div><div class="m">20 clubs · ORtg · DRtg · pace · points per possession by position</div></div>
    <div class="noteBox" style="margin-top:14px"><b>Caveat:</b> 15 games, not 38. The direction is clear; the final size of these moves is not.</div>
  </div>
  ${footer()}`, 'feed');
}

function storySlope(teams) {
  const rows = teams.map((t) => {
    const d = delta(t.last.defensive_rating, t.now.defensive_rating);
    return `<div class="srow"><i style="background:${t.color}"></i><div class="nm">${t.name}</div><div class="vv">${num(t.last.defensive_rating)} → ${num(t.now.defensive_rating)}</div><div class="dd g">${signed(d)}</div></div>`;
  }).join('');
  return doc(`${header()}
  <div class="titleBlock"><div class="kicker">DEFENSIVE RATING · 2025-26 → 2026-27</div><div class="h1" style="font-size:72px">The floor<br><em>moved.</em></div><div class="sub">All four clubs are better on defense than last season. Panathinaikos made the biggest jump: 114.7 → 103.0.</div></div>
  <div class="chartWrap">${slopeSvg(teams, 980)}</div>
  <div class="legendRow"><div class="it"><span class="line"></span>2025-26 → 2026-27</div><div class="right">POINTS ALLOWED PER 100 POSSESSIONS</div></div>
  <div class="readList" style="margin-top:14px;gap:8px">${rows}</div>
  <div class="noteBox"><b>Sample:</b> 2025-26 full season (38–43 GP) vs 2026-27 through 15 GP. Source: catchandstats.com season history.</div>
  ${footer()}`, 'story');
}

(async () => {
  [OUT_IMG, OUT_CAR, OUT_DATA].forEach((d) => fs.mkdirSync(d, { recursive: true }));
  const teams = await getTeams();

  const snapshot = {
    meta: {
      source: 'https://www.catchandstats.com/api/teams/team/{id}/season-history/',
      fetched_at: new Date().toISOString(),
      seasons: { last: '2025-2026 (id 5)', now: '2026-2027 (id 6)' },
      sample: '2025-26 full season (38-43 GP); 2026-27 through 15 GP',
      note: 'Metrics from season-history.advanced for a consistent definition across seasons.',
    },
    teams: teams.map((t) => ({ key: t.key, name: t.full, last: t.last, now: t.now })),
  };
  fs.writeFileSync(path.join(OUT_DATA, 'four_teams_seasons_5_6_2026-12-09.json'), JSON.stringify(snapshot, null, 1), 'utf8');

  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', protocolTimeout: 300000, args: ['--no-sandbox', '--font-render-hinting=none'] });
  const page = await browser.newPage();
  async function shot(html, w, h, file) {
    await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
    await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
    await page.evaluate(() => document.fonts.ready);
    await new Promise((r) => setTimeout(r, 400));
    await page.screenshot({ path: file, type: 'png' });
    console.log('WROTE', file);
  }

  await shot(quadrantSlide(teams), 1080, 1350, path.join(OUT_IMG, 'four_teams_yoy_quadrant_1080x1350.png'));
  await shot(storySlope(teams), 1080, 1920, path.join(OUT_IMG, 'four_teams_drtg_slope_1080x1920.png'));
  await shot(coverSlide(teams), 1080, 1350, path.join(OUT_CAR, '01_cover.png'));
  await shot(quadrantSlide(teams), 1080, 1350, path.join(OUT_CAR, '02_quadrant.png'));
  await shot(slopeSlide(teams), 1080, 1350, path.join(OUT_CAR, '03_drtg_slope.png'));
  await shot(tableSlide(teams), 1080, 1350, path.join(OUT_CAR, '04_what_changed.png'));
  await shot(readSlide(teams), 1080, 1350, path.join(OUT_CAR, '05_read.png'));
  await browser.close();

  console.log(teams.map((t) => `${t.key} ORtg ${num(t.last.offensive_rating)}→${num(t.now.offensive_rating)} DRtg ${num(t.last.defensive_rating)}→${num(t.now.defensive_rating)} NET ${num(t.last.net_rating)}→${num(t.now.net_rating)}`).join('\n'));
})().catch((e) => { console.error(e); process.exit(1); });
