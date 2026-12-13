/* CATCH & STATS — Usage vs Efficiency reel (9:16, 20s, silent)
 * Reads the snapshot written by usage_efficiency.js; renders with puppeteer + ffmpeg.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

const ROOT = path.join(__dirname, '..', '..', '..');
const SNAP = path.join(ROOT, 'data', 'research', 'source_data', 'usage_efficiency_2026-12-09.json');
const OUT = path.join(ROOT, 'data', 'videos', 'reels', 'usage_vs_efficiency_9x16.mp4');
const TXT = path.join(ROOT, 'data', 'videos', 'reels', 'usage_vs_efficiency_9x16.txt');
const TMP = path.join(__dirname, 'tmp', 'usage_efficiency_reel');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const W = 1080, H = 1920, FPS = 24, TOTAL = 20.0;

const TEAM_COLORS = { PAO: '#22c55e', OSFP: '#f43f5e', EFES: '#38bdf8', FENER: '#fbbf24' };
const TEAM_LABELS = { PAO: 'PANATHINAIKOS', OSFP: 'OLYMPIACOS', EFES: 'ANADOLU EFES', FENER: 'FENERBAHCE' };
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

const snap = JSON.parse(fs.readFileSync(SNAP, 'utf8'));
const players = snap.players;
const meds = snap.meta.medians;
const byName = (needle) => players.find((p) => p.name.includes(needle));

function svgMarkup() {
  const Wd = 960, Hd = 1100;
  const L = 92, R = 920, T = 48, B = Hd - 88;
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

  const dots = players.map((p, i) => {
    const lab = LABELS.find((l) => p.name.includes(l.match));
    const c = p.teamKey ? TEAM_COLORS[p.teamKey] : '#64748b';
    const isTeam = !!p.teamKey;
    const r = lab ? 7 : isTeam ? 5.2 : 4.1;
    const op = isTeam ? 0.92 : 0.42;
    const stroke = lab ? 'stroke="#f8fafc" stroke-width="1.7"' : '';
    return `<circle class="dot" data-i="${i}" data-name="${p.name}" data-team="${p.teamKey || ''}" data-op="${op}" data-r="${r}" data-s="${lab ? '#f8fafc' : 'none'}" cx="${X(p.usg).toFixed(1)}" cy="${Y(p.ts).toFixed(1)}" r="${r}" fill="${c}" opacity="0" ${stroke}/>`;
  }).join('');

  const labels = LABELS.map((l) => {
    const p = players.find((x) => x.name.includes(l.match));
    if (!p) return '';
    return `<text class="plabel" x="${X(p.usg) + l.dx}" y="${Y(p.ts) + l.dy}" fill="#f1f5f9" font-size="12.5" font-weight="800" letter-spacing=".7" text-anchor="${l.anchor}" stroke="#060a12" stroke-width="4" paint-order="stroke" stroke-linejoin="round">${p.name.split(',')[0]}</text>`;
  }).join('');

  const nunn = byName('NUNN'), hifi = byName('HIFI'), vez = byName('VEZENKOV');
  const ring = (p, id) => `<circle id="${id}" cx="${X(p.usg).toFixed(1)}" cy="${Y(p.ts).toFixed(1)}" r="10" fill="none" stroke="#fb923c" stroke-width="2.5" opacity="0"/>`;

  return `
  <svg id="chartSvg" viewBox="0 0 ${Wd} ${Hd}" style="width:${Wd}px;height:${Hd}px" xmlns="http://www.w3.org/2000/svg" font-family="Inter, 'Segoe UI', Arial, sans-serif">
    <rect x="${L}" y="${T}" width="${R - L}" height="${B - T}" fill="rgba(15,23,42,.35)" rx="10"/>
    ${grid}
    ${xLabels}${yLabels}
    <text x="${R}" y="${B + 52}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="end">USAGE %</text>
    <text x="${L - 62}" y="${(T + B) / 2}" fill="#94a3b8" font-size="11" font-weight="800" letter-spacing="2.4" text-anchor="middle" transform="rotate(-90 ${L - 62} ${(T + B) / 2})">TRUE SHOOTING %</text>

    <g id="medians" opacity="0">
      <line x1="${X(meds.usg)}" y1="${T}" x2="${X(meds.usg)}" y2="${B}" stroke="rgba(249,115,22,.55)" stroke-width="1.4" stroke-dasharray="6 6"/>
      <line x1="${L}" y1="${Y(meds.ts)}" x2="${R}" y2="${Y(meds.ts)}" stroke="rgba(249,115,22,.55)" stroke-width="1.4" stroke-dasharray="6 6"/>
      <text x="${X(meds.usg) + 9}" y="${T + 16}" fill="#fb923c" font-size="10" font-weight="800" letter-spacing="1.4" stroke="#060a12" stroke-width="4" paint-order="stroke">MEDIAN ${meds.usg.toFixed(1)}%</text>
      <text x="${L + 10}" y="${Y(meds.ts) - 9}" fill="#fb923c" font-size="10" font-weight="800" letter-spacing="1.4" stroke="#060a12" stroke-width="4" paint-order="stroke">MEDIAN ${meds.ts.toFixed(1)}%</text>
    </g>

    <g id="quadLabels" opacity="0">
      <text x="${L + 14}" y="${T + 26}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2">EFFICIENT, LOW LOAD</text>
      <text x="${R - 14}" y="${T + 26}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2" text-anchor="end">EFFICIENT ENGINES</text>
      <text x="${R - 14}" y="${B - 46}" fill="#475569" font-size="9.5" font-weight="800" letter-spacing="2" text-anchor="end">VOLUME TAX</text>
    </g>

    ${dots}
    <g id="labels" opacity="0">${labels}</g>
    ${ring(nunn, 'ringNunn')}
    ${ring(hifi, 'ringHifi')}
    ${ring(vez, 'ringVez')}
  </svg>`;
}

const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden;background:#060a12;color:#f8fafc;font-family:Inter,'Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;width:${W}px;height:${H}px;overflow:hidden;background:radial-gradient(900px 620px at 92% -8%,rgba(249,115,22,.13),transparent 62%),radial-gradient(760px 520px at -8% 108%,rgba(56,189,248,.08),transparent 60%),linear-gradient(168deg,#0a101c 0%,#060a12 50%,#080d16 100%)}
.progress{position:absolute;top:0;left:0;height:3px;background:#f97316;z-index:20}
.top{position:absolute;left:60px;right:60px;top:52px;z-index:5;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:#64748b;margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:#fb923c}
.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:#64748b;margin-top:6px}
.rule{position:absolute;left:60px;right:60px;top:130px;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));z-index:5}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:#fb923c}
.h1{font-size:66px;line-height:.94;font-weight:900;letter-spacing:-3.2px;margin-top:12px}
.h1 em{font-style:normal;color:#fb923c}
.lead{position:absolute;left:60px;right:60px;top:168px;z-index:6;transition:opacity .35s}
.chartWrap{position:absolute;left:60px;top:392px;z-index:4}
.legend{position:absolute;left:60px;right:60px;top:1500px;z-index:4;display:flex;align-items:center;gap:18px}
.leg{display:flex;align-items:center;gap:7px;font-size:10px;font-weight:800;letter-spacing:1.1px;color:#94a3b8}
.leg i{width:9px;height:9px;border-radius:50%;display:block}
.leg.other i{background:#64748b;opacity:.55}
.legline{margin-left:auto;font-size:9px;font-weight:700;letter-spacing:1.4px;color:#475569}
.foot{position:absolute;left:60px;right:60px;bottom:34px;z-index:5;display:flex;justify-content:space-between;font-size:9px;font-weight:700;letter-spacing:1.6px;color:#334155;border-top:1px solid rgba(148,163,184,.10);padding-top:12px}
.foot b{color:#64748b}.foot .cta{color:#fb923c}

.rStrip{position:absolute;left:60px;right:60px;top:1540px;z-index:6;display:flex;gap:12px}
.rStrip .rc{flex:1;padding:13px 15px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.82),rgba(11,18,32,.6))}
.rStrip .k{font-size:8px;font-weight:800;letter-spacing:1.6px;color:#64748b}
.rStrip .v{font-size:19px;font-weight:900;letter-spacing:-.5px;margin-top:5px}
.rStrip .v span{font-size:9.5px;font-weight:800;color:#94a3b8;letter-spacing:.8px}

.hook{position:absolute;left:60px;right:60px;top:210px;z-index:10}
.hook .k{font-size:11px;font-weight:800;letter-spacing:3.4px;color:#fb923c}
.hook .hh{font-size:118px;line-height:.88;font-weight:900;letter-spacing:-6px;margin-top:20px}
.hook .hh span{color:#fb923c}
.hook .hs{font-size:22px;line-height:1.5;color:#94a3b8;font-weight:500;margin-top:26px;max-width:850px}
.hookChips{display:flex;gap:12px;margin-top:38px}
.hookChips .c{flex:1;padding:18px 18px;border:1px solid rgba(148,163,184,.14);border-radius:14px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.hookChips .k{font-size:9px;font-weight:800;letter-spacing:1.7px;color:#fb923c}
.hookChips .v{font-size:32px;font-weight:900;letter-spacing:-1px;margin-top:6px}
.hookChips .m{font-size:9px;font-weight:700;letter-spacing:1.2px;color:#64748b;margin-top:5px}

.hl{position:absolute;left:60px;right:60px;top:1540px;z-index:8;opacity:0;transition:opacity .25s}
.hlCard{padding:26px 28px;border:1px solid rgba(249,115,22,.28);border-radius:16px;background:linear-gradient(180deg,rgba(15,23,42,.94),rgba(11,18,32,.9))}
.hlCard .who{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
.hlCard .nm{font-size:12px;font-weight:900;letter-spacing:1.8px;color:#fb923c}
.hlCard .val{font-size:42px;font-weight:900;letter-spacing:-1.4px}
.hlCard .val span{font-size:15px;font-weight:800;color:#64748b;letter-spacing:0}
.hlCard .read{font-size:13.5px;line-height:1.5;color:#94a3b8;font-weight:500;margin-top:12px}
.hlCard .read b{color:#e2e8f0;font-weight:800}

.end{position:absolute;inset:0;z-index:15;opacity:0;display:flex;flex-direction:column;justify-content:center;padding:0 60px;background:radial-gradient(700px 500px at 50% 38%,rgba(249,115,22,.12),transparent 65%),#060a12}
.end .k{font-size:11px;font-weight:800;letter-spacing:3.4px;color:#fb923c}
.end .t{font-size:96px;line-height:.9;font-weight:900;letter-spacing:-5px;margin-top:18px}
.end .t span{color:#fb923c}
.end .s{font-size:19px;line-height:1.5;color:#94a3b8;font-weight:500;margin-top:26px;max-width:820px}
.end .cta{margin-top:44px;display:inline-flex;align-items:center;gap:12px;font-size:15px;font-weight:900;letter-spacing:1.4px;color:#0b1220;background:#f97316;padding:16px 22px;border-radius:12px;width:max-content}
.end .url{font-size:10px;font-weight:800;letter-spacing:2.4px;color:#475569;margin-top:18px}
`;

function html() {
  return `<!DOCTYPE html><html><head><meta charset="utf-8">${FONT_LINK}<style>${CSS}</style></head><body>
  <div class="page">
    <div class="progress" id="progress" style="width:0"></div>
    <div class="top"><div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">PLAYER ANALYTICS · EUROLEAGUE</div></div></div><div class="season"><div class="a">2026-27</div><div class="b">THROUGH 15 GAMES</div></div></div>
    <div class="rule"></div>

    <div class="lead" id="lead" style="opacity:0"><div class="kicker">USAGE vs EFFICIENCY · 2026-27</div><div class="h1">Volume isn't <em>value.</em></div></div>

    <div class="hook" id="hook">
      <div class="k">USAGE vs EFFICIENCY · 2026-27</div>
      <div class="hh">38.4%<br>usage.<br><span>53.5% TS.</span></div>
      <div class="hs">The heaviest load in the league — and a true-shooting mark below the 58.2% median.</div>
      <div class="hookChips">
        <div class="c"><div class="k">MOST POSSESSIONS</div><div class="v">Hifi</div><div class="m">38.4% USAGE</div></div>
        <div class="c"><div class="k">HIS TRUE SHOOTING</div><div class="v">53.5%</div><div class="m">UNDER THE MEDIAN</div></div>
        <div class="c"><div class="k">LEAGUE MEDIAN</div><div class="v">58.2%</div><div class="m">181 ROTATION PLAYERS</div></div>
      </div>
    </div>

    <div class="chartWrap" id="chartWrap">${svgMarkup()}</div>
    <div class="legend" id="legend" style="opacity:0"><div class="leg"><i style="background:${TEAM_COLORS.PAO}"></i>PANATHINAIKOS</div><div class="leg"><i style="background:${TEAM_COLORS.OSFP}"></i>OLYMPIACOS</div><div class="leg"><i style="background:${TEAM_COLORS.EFES}"></i>ANADOLU EFES</div><div class="leg"><i style="background:${TEAM_COLORS.FENER}"></i>FENERBAHCE</div><div class="leg other"><i></i>OTHER CLUBS</div></div>
    <div class="rStrip" id="rStrip" style="opacity:0">
      <div class="rc"><div class="k">MOST POSSESSIONS</div><div class="v">38.4% <span>HIFI</span></div></div>
      <div class="rc"><div class="k">BEST AT VOLUME</div><div class="v">70.5% <span>VEZENKOV</span></div></div>
      <div class="rc"><div class="k">THE UNICORN</div><div class="v">33.3 / 67.8 <span>NUNN</span></div></div>
    </div>

    <div class="hl" id="hlNunn"><div class="hlCard"><div class="who"><div class="nm">KENDRICK NUNN · PANATHINAIKOS</div><div class="val">67.8<span>% TS</span></div></div><div class="read">33.3% usage. The only 30%+ usage player above 65% true shooting. <b>Elite volume, elite efficiency.</b></div></div></div>
    <div class="hl" id="hlHifi"><div class="hlCard"><div class="who"><div class="nm">NADIR HIFI · PARIS</div><div class="val">53.5<span>% TS</span></div></div><div class="read">38.4% usage — the most possessions in the league. Below the 58.2% median. <b>Volume is not value.</b></div></div></div>
    <div class="hl" id="hlVez"><div class="hlCard"><div class="who"><div class="nm">SASHA VEZENKOV · OLYMPIACOS</div><div class="val">70.5<span>% TS</span></div></div><div class="read">25.9% usage, 1.623 points per shot attempt. <b>The efficiency ceiling at real volume.</b></div></div></div>

    <div class="end" id="end"><div class="k">THE READ</div><div class="t">Volume<br>isn't <span>value.</span></div><div class="s">Only two players clear 30% usage and 60% true shooting: Nunn and Maledon. The rest of the heavy load pays the tax.</div><div class="cta">FULL BOARD → CATCHANDSTATS.COM</div><div class="url">181 PLAYERS · MIN 5 GP, 10 MPG · SOURCE: CATCH &amp; STATS</div></div>

    <div class="foot"><span>181 ROTATION PLAYERS · MIN 5 GP, 10 MPG, 15% USG</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span class="cta">CATCHANDSTATS.COM</span></div>
  </div>
  <script>
  const TOTAL = ${TOTAL};
  const dots = [...document.querySelectorAll('.dot')];
  const medians = document.getElementById('medians');
  const quadLabels = document.getElementById('quadLabels');
  const labels = document.getElementById('labels');
  const hook = document.getElementById('hook');
  const lead = document.getElementById('lead');
  const legend = document.getElementById('legend');
  const chartWrap = document.getElementById('chartWrap');
  const progress = document.getElementById('progress');
  const end = document.getElementById('end');
  const cards = { nunn: document.getElementById('hlNunn'), hifi: document.getElementById('hlHifi'), vez: document.getElementById('hlVez') };
  const rings = { nunn: ['ringNunn', 'NUNN, KENDRICK'], hifi: ['ringHifi', 'HIFI, NADIR'], vez: ['ringVez', 'VEZENKOV, SASHA'] };
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => 1 - Math.pow(1 - x, 3);

  // reveal order: left to right
  const order = dots.map((d, i) => ({ i, x: parseFloat(d.getAttribute('cx')) })).sort((a, b) => a.x - b.x);
  const revealRank = new Map(order.map((o, r) => [o.i, r]));

  window.setFrame = function (t) {
    progress.style.width = (clamp(t / TOTAL) * 100).toFixed(2) + '%';

    // Hook 0 - 2.8
    hook.style.opacity = t < 2.6 ? 1 : t < 2.95 ? String(1 - (t - 2.6) / 0.35) : 0;

    // Chart reveal 2.8 - 9.6
    const ghost = t < 2.8;
    const chartIn = clamp((t - 2.8) / 0.6);
    chartWrap.style.opacity = ghost ? '0.18' : String(chartIn);
    lead.style.opacity = String(t < 2.9 ? 0 : clamp((t - 2.9) / 0.5));
    legend.style.opacity = String(t < 3.4 ? 0 : clamp((t - 3.4) / 0.5));
    const strip = document.getElementById('rStrip');
    strip.style.opacity = String(t < 3.8 ? 0 : clamp((t - 3.8) / 0.5));

    const revealStart = 3.0;
    dots.forEach((d, i) => {
      const rank = revealRank.get(i);
      const p = clamp((t - revealStart - rank * 0.006) / 0.34);
      const base = parseFloat(d.getAttribute('data-op'));
      const val = ghost ? base * 0.45 : base * (0.45 + 0.55 * ease(p));
      d.setAttribute('opacity', String(val));
    });
    medians.setAttribute('opacity', String(clamp((t - 4.6) / 0.5)));
    labels.setAttribute('opacity', String(clamp((t - 5.5) / 0.5)));
    quadLabels.setAttribute('opacity', String(clamp((t - 6.2) / 0.5) * 0.9));

    // Highlight phases
    const phases = [
      { key: 'nunn', from: 9.8, to: 12.8 },
      { key: 'hifi', from: 12.8, to: 15.6 },
      { key: 'vez', from: 15.6, to: 18.2 },
    ];
    let active = null;
    for (const ph of phases) if (t >= ph.from && t < ph.to) active = ph;

    Object.entries(cards).forEach(([k, el]) => {
      const ph = phases.find((p) => p.key === k);
      const on = active && active.key === k;
      el.style.opacity = on ? '1' : '0';
    });
    if (active || t > 18.2) strip.style.opacity = '0';

    if (active) {
      Object.values(rings).forEach(([id]) => document.getElementById(id).setAttribute('opacity', '0'));
      const target = rings[active.key][1];
      dots.forEach((d) => {
        const match = d.getAttribute('data-name').includes(target);
        const base = parseFloat(d.getAttribute('data-op'));
        d.setAttribute('opacity', String(match ? 2 : base * 0.30));
        d.setAttribute('r', match ? '9' : d.getAttribute('data-r'));
        const s = match ? '#fff' : d.getAttribute('data-s');
        d.setAttribute('stroke', s);
        d.setAttribute('stroke-width', s === 'none' ? '0' : (match ? '2.5' : '1.7'));
      });
      const ring = document.getElementById(rings[active.key][0]);
      const local = (t - active.from) % 0.9;
      const rp = local / 0.9;
      ring.setAttribute('r', String(9 + rp * 26));
      ring.setAttribute('opacity', String((1 - rp) * 0.9));
    } else {
      Object.keys(rings).forEach((k) => document.getElementById(rings[k][0]).setAttribute('opacity', '0'));
      dots.forEach((d) => {
        d.setAttribute('r', d.getAttribute('data-r'));
        const s = d.getAttribute('data-s');
        d.setAttribute('stroke', s);
        d.setAttribute('stroke-width', s === 'none' ? '0' : '1.7');
      });
    }

    // End 18.2 - 20
    end.style.opacity = String(clamp((t - 18.2) / 0.45));
  };
  window.setFrame(0);
  </script></body></html>`;
}

function run(args) {
  const r = spawnSync(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', ...args], { encoding: 'utf8' });
  if (r.status !== 0) {
    console.error('FFMPEG FAIL');
    console.error(r.stderr);
    process.exit(1);
  }
}

(async () => {
  fs.rmSync(TMP, { recursive: true, force: true });
  fs.mkdirSync(TMP, { recursive: true });
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', protocolTimeout: 600000, args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage', '--disable-gpu'] });

  const WORKERS = +(process.env.WORKERS || 2);
  const pages = [];
  for (let w = 0; w < WORKERS; w++) {
    const p = await browser.newPage();
    await p.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
    await p.setContent(html(), { waitUntil: 'load', timeout: 60000 });
    await p.evaluate(() => document.fonts.ready);
    pages.push(p);
    console.log('page', w, 'ready');
  }
  await new Promise((r) => setTimeout(r, 600));

  const frames = Math.round(TOTAL * FPS);
  const LIMIT = process.env.LIMIT ? Math.min(frames, +process.env.LIMIT) : frames;
  let done = 0;
  const t0 = Date.now();
  await Promise.all(pages.map((page, wi) => (async () => {
    for (let f = wi; f < LIMIT; f += WORKERS) {
      const t = f / FPS;
      const st = Date.now();
      await page.evaluate((v) => window.setFrame(v), t);
      await page.screenshot({ path: path.join(TMP, `f_${String(f).padStart(4, '0')}.jpg`), type: 'jpeg', quality: 85 });
      done++;
      if (process.env.LIMIT) console.log('f', f, Date.now() - st + 'ms');
      if (done % 60 === 0) console.log('frame', done, '/', LIMIT, (((Date.now() - t0) / done) | 0) + 'ms/frame');
    }
  })()));
  if (process.env.LIMIT) {
    await browser.close();
    console.log('TEST DONE', done, 'frames in', ((Date.now() - t0) / 1000).toFixed(1) + 's');
    return;
  }
  await browser.close();

  run(['-framerate', String(FPS), '-i', path.join(TMP, 'f_%04d.jpg'), '-vf', 'scale=1080:1920:flags=lanczos,format=yuv420p', '-frames:v', String(frames), '-r', String(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT]);

  fs.writeFileSync(TXT, 'Usage vs efficiency, 2026-27. 181 rotation players. Only two clear 30% usage and 60% TS: Kendrick Nunn (33.3% USG, 67.8% TS) and Theo Maledon (30.3%, 64.2%). Nadir Hifi has the heaviest load in the league (38.4%) at 53.5% TS, below the 58.2% median. Sasha Vezenkov is the efficiency ceiling at volume (25.9% USG, 70.5% TS, 1.623 PPS). Full board: catchandstats.com/advanced-stats\n#EuroLeague #CatchAndStats #BasketballStats #NBA #EuroLeagueFantasy #DataViz #Panathinaikos #Olympiacos #Fenerbahce #AnadoluEfes\n', 'utf8');

  const probe = spawnSync(ffprobe, ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_name,width,height,r_frame_rate', '-of', 'json', OUT], { encoding: 'utf8' });
  console.log('FINAL', OUT);
  console.log(probe.stdout.trim());
  fs.rmSync(TMP, { recursive: true, force: true });
})().catch((e) => { console.error(e); process.exit(1); });
