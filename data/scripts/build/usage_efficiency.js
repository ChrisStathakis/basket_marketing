/* CATCH & STATS — Usage vs Efficiency (2026-27, through 15 GP)
 * Source: catchandstats.com public API only.
 * Outputs: 1080x1350 feed PNG, 1080x1920 story PNG, data snapshot JSON.
 */
const fs = require('fs');
const path = require('path');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');

const ROOT = path.join(__dirname, '..', '..', '..');
const OUT_IMAGES = path.join(ROOT, 'data', 'images', 'statistical_insights');
const OUT_DATA = path.join(ROOT, 'data', 'research', 'source_data');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const API = 'https://www.catchandstats.com/api/players/player-team-season/?season=6&active=true&min_games=5&page_size=500';

const TEAM_COLORS = { PAO: '#22c55e', OSFP: '#f43f5e', EFES: '#38bdf8', FENER: '#fbbf24' };
const TEAM_KEYS = [
  ['Panathinaikos', 'PAO'],
  ['Olympiacos', 'OSFP'],
  ['Anadolu Efes', 'EFES'],
  ['Fenerbahce', 'FENER'],
];
const teamKey = (name = '') => {
  for (const [needle, key] of TEAM_KEYS) if (name.includes(needle)) return key;
  return null;
};

const LABELS = [
  { match: 'NUNN, KENDRICK', dx: 14, dy: 4, anchor: 'start' },
  { match: 'MALEDON, THEO', dx: -13, dy: -6, anchor: 'end' },
  { match: 'VEZENKOV, SASHA', dx: 14, dy: -4, anchor: 'start' },
  { match: 'HIFI, NADIR', dx: -12, dy: -14, anchor: 'end' },
  { match: 'FRANCISCO, SYLVAIN', dx: 14, dy: 16, anchor: 'start' },
  { match: 'FOURNIER, EVAN', dx: -13, dy: 4, anchor: 'end' },
  { match: 'CROWDER, JAE', dx: 14, dy: -6, anchor: 'start' },
];

const FONT_LINK = '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">';
const LOGO = `<svg viewBox="0 0 64 64" width="44" height="44" aria-hidden="true"><defs><linearGradient id="csg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#ea580c"/></linearGradient></defs><rect x="2" y="2" width="60" height="60" rx="14" fill="url(#csg)"/><circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="2.5"/><path d="M12 32 H52 M32 12 V52 M18 18 Q32 32 18 46 M46 18 Q32 32 46 46" fill="none" stroke="#fff" stroke-width="2"/><rect x="38" y="38" width="14" height="14" rx="3" fill="#0f172a"/><rect x="41" y="44" width="2.5" height="6" rx="1" fill="#fff"/><rect x="45.5" y="41" width="2.5" height="9" rx="1" fill="#fff"/></svg>`;

const median = (arr) => {
  const s = [...arr].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
};

async function getPlayers() {
  const res = await fetch(API, { headers: { accept: 'application/json' } });
  if (!res.ok) throw new Error('API ' + res.status);
  const body = await res.json();
  const rows = (body.results || []).filter(
    (p) => Number(p.time_played) >= 10 && Number(p.usage_pct) >= 15
      && Number(p.ts_pct) * 100 >= 45 && Number(p.ts_pct) * 100 <= 75
  );
  return rows.map((p) => ({
    id: p.id,
    name: p.player_name,
    team: p.team_name,
    teamKey: teamKey(p.team_name),
    pos: p.position_title,
    mpg: +Number(p.time_played).toFixed(1),
    usg: +Number(p.usage_pct).toFixed(2),
    ts: +(Number(p.ts_pct) * 100).toFixed(1),
    pps: +Number(p.pps).toFixed(3),
  }));
}

function svgMarkup(players, meds, H = 760) {
  const W = 960;
  const L = 92, R = 920, T = 48, B = H - 88;
  const XD = [14, 40], YD = [45, 75];
  const X = (v) => L + ((v - XD[0]) / (XD[1] - XD[0])) * (R - L);
  const Y = (v) => B - ((v - YD[0]) / (YD[1] - YD[0])) * (B - T);
  const xTicks = [15, 20, 25, 30, 35, 40];
  const yTicks = [45, 50, 55, 60, 65, 70, 75];

  const grid = [
    ...xTicks.map((v) => `<line x1="${X(v)}" y1="${T}" x2="${X(v)}" y2="${B}" stroke="rgba(148,163,184,.10)" stroke-width="1"/>`),
    ...yTicks.map((v) => `<line x1="${L}" y1="${Y(v)}" x2="${R}" y2="${Y(v)}" stroke="rgba(148,163,184,.10)" stroke-width="1"/>`),
  ].join('');
  const xLabels = xTicks.map((v) => `<text x="${X(v)}" y="${B + 26}" fill="#64748b" font-size="12" font-weight="700" text-anchor="middle">${v}%</text>`).join('');
  const yLabels = yTicks.map((v) => `<text x="${L - 16}" y="${Y(v) + 4}" fill="#64748b" font-size="12" font-weight="700" text-anchor="end">${v}%</text>`).join('');

  const dots = players.map((p) => {
    const lab = LABELS.find((l) => p.name.includes(l.match));
    const c = p.teamKey ? TEAM_COLORS[p.teamKey] : '#64748b';
    const isTeam = !!p.teamKey;
    const r = lab ? 7 : isTeam ? 5.2 : 4.1;
    const op = isTeam ? 0.92 : 0.42;
    const stroke = lab ? 'stroke="#f8fafc" stroke-width="1.7"' : '';
    return `<circle class="dot" data-name="${p.name}" cx="${X(p.usg).toFixed(1)}" cy="${Y(p.ts).toFixed(1)}" r="${r}" fill="${c}" opacity="${op}" ${stroke}/>`;
  }).join('');

  const labels = LABELS.map((l) => {
    const p = players.find((x) => x.name.includes(l.match));
    if (!p) return '';
    return `<text x="${X(p.usg) + l.dx}" y="${Y(p.ts) + l.dy}" fill="#f1f5f9" font-size="12.5" font-weight="800" letter-spacing=".7" text-anchor="${l.anchor}" stroke="#060a12" stroke-width="4" paint-order="stroke" stroke-linejoin="round">${p.name.split(',')[0]}</text>`;
  }).join('');

  return `
  <svg class="scatter" viewBox="0 0 ${W} ${H}" style="width:${W}px;height:${H}px" xmlns="http://www.w3.org/2000/svg" font-family="Inter, 'Segoe UI', Arial, sans-serif">
    <rect x="${L}" y="${T}" width="${R - L}" height="${B - T}" fill="rgba(15,23,42,.35)" rx="10"/>
    ${grid}
    ${xLabels}${yLabels}
    <text x="${R}" y="${B + 52}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="end">USAGE %</text>
    <text x="${L - 62}" y="${(T + B) / 2}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="middle" transform="rotate(-90 ${L - 62} ${(T + B) / 2})">TRUE SHOOTING %</text>

    <line class="med" x1="${X(meds.usg)}" y1="${T}" x2="${X(meds.usg)}" y2="${B}" stroke="rgba(249,115,22,.55)" stroke-width="1.4" stroke-dasharray="6 6"/>
    <line class="med" x1="${L}" y1="${Y(meds.ts)}" x2="${R}" y2="${Y(meds.ts)}" stroke="rgba(249,115,22,.55)" stroke-width="1.4" stroke-dasharray="6 6"/>
    <text x="${X(meds.usg) + 9}" y="${T + 16}" fill="#fb923c" font-size="10" font-weight="800" letter-spacing="1.4" stroke="#060a12" stroke-width="4" paint-order="stroke" stroke-linejoin="round">MEDIAN ${meds.usg.toFixed(1)}%</text>
    <text x="${L + 10}" y="${Y(meds.ts) - 9}" fill="#fb923c" font-size="10" font-weight="800" letter-spacing="1.4" stroke="#060a12" stroke-width="4" paint-order="stroke" stroke-linejoin="round">MEDIAN ${meds.ts.toFixed(1)}%</text>

    <text x="${L + 14}" y="${T + 26}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2">EFFICIENT, LOW LOAD</text>
    <text x="${R - 14}" y="${T + 26}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2" text-anchor="end">EFFICIENT ENGINES</text>
    <text x="${R - 14}" y="${B - 46}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2" text-anchor="end">VOLUME TAX</text>

    ${dots}
    ${labels}
  </svg>`;
}

const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#060a12;color:#f8fafc;font-family:Inter,'Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;overflow:hidden;background:radial-gradient(900px 620px at 92% -8%,rgba(249,115,22,.13),transparent 62%),radial-gradient(760px 520px at -8% 108%,rgba(56,189,248,.08),transparent 60%),linear-gradient(168deg,#0a101c 0%,#060a12 50%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 50% 42%,#000 8%,transparent 80%);mask-image:radial-gradient(circle at 50% 42%,#000 8%,transparent 80%)}
.feed{width:1080px;height:1350px;padding:52px 60px 42px;display:flex;flex-direction:column}
.story{width:1080px;height:1920px;padding:56px 60px 46px;display:flex;flex-direction:column}
.story>*{flex-shrink:0}
.story .titleBlock{margin-top:18px}
.top{position:relative;z-index:3;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:#64748b;margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:#fb923c}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:#64748b;margin-top:6px}
.rule{position:relative;z-index:3;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:relative;z-index:3;margin-top:26px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:#fb923c}
.h1{font-size:72px;line-height:.95;font-weight:900;letter-spacing:-3.4px;margin-top:12px}
.h1 em{font-style:normal;color:#fb923c}
.sub{font-size:15px;line-height:1.55;color:#94a3b8;font-weight:500;margin-top:14px;max-width:900px}
.sub b{color:#e2e8f0;font-weight:800}
.chartWrap{position:relative;z-index:2;margin-top:10px}
.scatter{display:block}
.legend{position:relative;z-index:3;display:flex;align-items:center;gap:18px;margin-top:2px}
.leg{display:flex;align-items:center;gap:7px;font-size:10px;font-weight:800;letter-spacing:1.1px;color:#94a3b8}
.leg i{width:9px;height:9px;border-radius:50%;display:block}
.leg.other i{background:#64748b;opacity:.55}
.legline{margin-left:auto;font-size:9px;font-weight:700;letter-spacing:1.4px;color:#475569}
.strip{position:relative;z-index:3;display:flex;gap:12px;margin-top:14px}
.chip{flex:1;padding:12px 14px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.chip .k{font-size:9px;font-weight:800;letter-spacing:1.8px;color:#64748b}
.chip .v{font-size:21px;font-weight:900;letter-spacing:-.5px;margin-top:4px}
.chip .v span{font-size:10px;font-weight:700;color:#94a3b8;letter-spacing:.2px}
.rows{position:relative;z-index:3;display:flex;flex-direction:column;gap:8px;margin-top:12px}
.row{display:flex;align-items:center;gap:16px;padding:13px 16px;border:1px solid rgba(148,163,184,.14);border-radius:14px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.row .nm{width:238px;flex:none}
.row .nm b{display:block;font-size:11px;font-weight:800;letter-spacing:1.3px;color:#fb923c}
.row .nm i{display:block;font-style:normal;font-size:10px;font-weight:700;letter-spacing:1px;color:#64748b;margin-top:4px}
.row .big{width:196px;flex:none;font-size:33px;font-weight:900;letter-spacing:-1.2px}
.row .big span{color:#475569;font-weight:700;font-size:22px}
.row .read{flex:1;font-size:12px;line-height:1.45;color:#94a3b8;font-weight:500}
.row .read b{color:#e2e8f0}
.method{position:relative;z-index:3;margin-top:12px;border-left:2px solid rgba(249,115,22,.7);padding:10px 16px;font-size:10px;line-height:1.6;color:#64748b;font-weight:500}
.method b{color:#94a3b8;font-weight:800}
.quadGrid{position:relative;z-index:3;display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:12px}
.qcard{padding:12px 13px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.qcard .qk{font-size:8.5px;font-weight:800;letter-spacing:1.5px;color:#64748b}
.qcard .qh{font-size:11.5px;font-weight:800;color:#e2e8f0;margin-top:7px;line-height:1.25}
.qcard .qb{font-size:9px;line-height:1.4;color:#64748b;margin-top:5px;font-weight:500}
.foot{position:relative;z-index:3;display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:14px;border-top:1px solid rgba(148,163,184,.10);font-size:9px;font-weight:700;letter-spacing:1.6px;color:#334155}
.foot b{color:#64748b}
.foot .cta{color:#fb923c}
`;

const header = () => `<div class="top"><div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">PLAYER ANALYTICS · EUROLEAGUE</div></div></div><div class="season"><div class="a">2026-27</div><div class="b">THROUGH 15 GAMES</div></div></div><div class="rule"></div>`;
const footer = () => `<div class="foot"><span>181 ROTATION PLAYERS · MIN 5 GP, 10 MPG, 15% USG</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span class="cta">CATCHANDSTATS.COM</span></div>`;
const legend = () => `<div class="legend"><div class="leg"><i style="background:${TEAM_COLORS.PAO}"></i>PANATHINAIKOS</div><div class="leg"><i style="background:${TEAM_COLORS.OSFP}"></i>OLYMPIACOS</div><div class="leg"><i style="background:${TEAM_COLORS.EFES}"></i>ANADOLU EFES</div><div class="leg"><i style="background:${TEAM_COLORS.FENER}"></i>FENERBAHCE</div><div class="leg other"><i></i>OTHER CLUBS</div><div class="legline">MEDIANS: 20.9% USG · 58.2% TS</div></div>`;

const doc = (body, cls) => `<!DOCTYPE html><html><head><meta charset="utf-8">${FONT_LINK}<style>${CSS}</style></head><body><div class="page ${cls}">${body}</div></body></html>`;

function feedHtml(players, meds, stats) {
  return doc(`${header()}
  <div class="titleBlock">
    <div class="kicker">USAGE vs EFFICIENCY · 2026-27</div>
    <div class="h1">Volume<br>isn't <em>value.</em></div>
    <div class="sub">181 rotation players, one chart. <b>Only two clear 30% usage and 60% true shooting</b> — Kendrick Nunn and Théo Maledon. The league's heaviest load, Nadir Hifi, sits below the efficiency line.</div>
  </div>
  <div class="chartWrap">${svgMarkup(players, meds, 810)}</div>
  ${legend()}
  <div class="strip">
    <div class="chip"><div class="k">PLAYERS AT 30%+ USAGE</div><div class="v">${stats.heavy} <span>of 181</span></div></div>
    <div class="chip"><div class="k">OF THEM, 60%+ TRUE SHOOTING</div><div class="v">${stats.heavyEff} <span>Nunn · Maledon</span></div></div>
    <div class="chip"><div class="k">BEST TS AT 25%+ USAGE</div><div class="v">${stats.bestTs.ts}% <span>${stats.bestTs.name}</span></div></div>
  </div>
  ${footer()}`, 'feed');
}

function storyHtml(players, meds, stats) {
  return doc(`${header()}
  <div class="titleBlock">
    <div class="kicker">USAGE vs EFFICIENCY · 2026-27</div>
    <div class="h1" style="font-size:64px">Volume<br>isn't <em>value.</em></div>
    <div class="sub" style="font-size:14px">181 rotation players. Two clear 30% usage and 60% TS. The heaviest load in the league is below the line.</div>
  </div>
  <div class="chartWrap">${svgMarkup(players, meds, 1020)}</div>
  ${legend()}
  <div class="rows">
    <div class="row"><div class="nm"><b>KENDRICK NUNN · PAO</b><i>33.3% USG · 1.545 PPS</i></div><div class="big">67.8<span>% TS</span></div><div class="read">The only 30%+ usage player above 65% true shooting. <b>Elite volume, elite efficiency.</b></div></div>
    <div class="row"><div class="nm"><b>NADIR HIFI · PARIS</b><i>38.4% USG · 1.259 PPS</i></div><div class="big">53.5<span>% TS</span></div><div class="read">The most possessions in the league — and a true-shooting mark below the 58.2% median. <b>The volume tax.</b></div></div>
    <div class="row"><div class="nm"><b>SASHA VEZENKOV · OSFP</b><i>25.9% USG · 1.623 PPS</i></div><div class="big">70.5<span>% TS</span></div><div class="read">Best true shooting of any player above 25% usage. <b>The efficiency ceiling at real volume.</b></div></div>
  </div>
  <div class="quadGrid">
    <div class="qcard"><div class="qk">TOP RIGHT</div><div class="qh">Efficient engines</div><div class="qb">Above-median usage and TS. Nunn, Maledon, Vezenkov.</div></div>
    <div class="qcard"><div class="qk">TOP LEFT</div><div class="qh">Efficient, low load</div><div class="qb">Below-median usage, above-median TS. Larkin, Lessort, Jones.</div></div>
    <div class="qcard"><div class="qk">BOTTOM RIGHT</div><div class="qh">Volume tax</div><div class="qb">Above-median usage, below-median TS. Hifi, Francisco, Fournier.</div></div>
    <div class="qcard"><div class="qk">BOTTOM LEFT</div><div class="qh">Low load, low yield</div><div class="qb">Below-median usage and TS. Possessions that don't move the needle.</div></div>
  </div>
  <div class="method"><b>How to read it:</b> usage = share of team possessions a player finishes; TS% = points per shooting possession, free-throw adjusted. Sample: 181 players, min 5 games, 10 MPG, 15% usage, 45–75 TS%. Four players above 75 TS% are off the plot (Rogkavopoulos 87.3). Data: catchandstats.com, 9 Dec 2026.</div>
  ${footer()}`, 'story');
}

(async () => {
  fs.mkdirSync(OUT_IMAGES, { recursive: true });
  fs.mkdirSync(OUT_DATA, { recursive: true });
  const players = await getPlayers();
  const meds = {
    usg: +median(players.map((p) => p.usg)).toFixed(1),
    ts: +median(players.map((p) => p.ts)).toFixed(1),
  };
  const heavy = players.filter((p) => p.usg >= 30);
  const heavyEff = heavy.filter((p) => p.ts >= 60);
  const bestTs = players.filter((p) => p.usg >= 25).sort((a, b) => b.ts - a.ts)[0];
  const stats = { heavy: heavy.length, heavyEff: heavyEff.length, bestTs: { ts: bestTs.ts, name: bestTs.name.split(',')[0] } };

  const snapshot = {
    meta: {
      source: 'https://www.catchandstats.com/api/players/player-team-season/',
      query: 'season=6&active=true&min_games=5&page_size=500',
      filter: 'time_played >= 10, usage_pct >= 15, 45 <= ts_pct*100 <= 75',
      fetched_at: new Date().toISOString(),
      season: '2026-2027',
      season_id: 6,
      count: players.length,
      medians: meds,
      stats,
      note: '4 players above 75 TS% and 8 below 45 TS% omitted from the plot; see site for full board.',
    },
    players,
  };
  fs.writeFileSync(path.join(OUT_DATA, 'usage_efficiency_2026-12-09.json'), JSON.stringify(snapshot, null, 1), 'utf8');

  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox', '--font-render-hinting=none'] });
  const page = await browser.newPage();

  async function shot(html, w, h, file) {
    await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
    await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
    await page.evaluate(() => document.fonts.ready);
    await new Promise((r) => setTimeout(r, 500));
    await page.screenshot({ path: file, type: 'png' });
    console.log('WROTE', file);
  }

  await shot(feedHtml(players, meds, stats), 1080, 1350, path.join(OUT_IMAGES, 'usage_vs_efficiency_2026-27_1080x1350.png'));
  await shot(storyHtml(players, meds, stats), 1080, 1920, path.join(OUT_IMAGES, 'usage_vs_efficiency_2026-27_1080x1920.png'));

  await browser.close();
  console.log('MEDIANS', meds, 'N', players.length, 'HEAVY', stats);
})().catch((e) => { console.error(e); process.exit(1); });
