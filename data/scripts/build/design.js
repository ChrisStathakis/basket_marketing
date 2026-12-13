/* CATCH & STATS — editorial design system for the 2026-27 team-advanced drop.
 * All layouts are original HTML/CSS; no site UI is reproduced.
 */
const fs = require('fs');
const path = require('path');

const DATA = require('./tmp/derived.json');
const T = DATA.teams;
const F = DATA.focus;
const LG = DATA.league;
const CORR = DATA.correlations;
const STAMP = DATA.meta.generatedAt.slice(0, 10);

const C = {
  bg: '#060a12',
  panel: '#0b1220',
  text: '#f8fafc',
  muted: '#94a3b8',
  dim: '#64748b',
  faint: '#334155',
  orange: '#f97316',
  orange2: '#fb923c',
  sky: '#38bdf8',
  green: '#34d399',
  red: '#f87171',
  gold: '#fbbf24',
};
const POS = { guard: C.orange2, forward: C.sky, center: C.green };
const POS_LABEL = { guard: 'GUARDS', forward: 'FORWARDS', center: 'CENTERS' };

const LOGO = `<svg viewBox="0 0 64 64" width="46" height="46" aria-hidden="true">
<defs><linearGradient id="csg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#ea580c"/></linearGradient></defs>
<rect x="2" y="2" width="60" height="60" rx="14" fill="url(#csg)"/>
<circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="2.5"/>
<path d="M12 32 H52 M32 12 V52 M18 18 Q32 32 18 46 M46 18 Q32 32 46 46" fill="none" stroke="#fff" stroke-width="2"/>
<rect x="38" y="38" width="14" height="14" rx="3" fill="#0f172a"/>
<rect x="41" y="44" width="2.5" height="6" rx="1" fill="#fff"/><rect x="45.5" y="41" width="2.5" height="9" rx="1" fill="#fff"/>
</svg>`;

const css = (W, H) => `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden;background:${C.bg};}
body{font-family:'Inter','Segoe UI',Arial,sans-serif;color:${C.text};-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1,"ss01" 1;}
.page{position:relative;width:${W}px;height:${H}px;padding:56px 68px 44px;display:flex;flex-direction:column;
background:radial-gradient(900px 620px at 88% -12%,rgba(249,115,22,.12),transparent 62%),
radial-gradient(720px 540px at -12% 112%,rgba(56,189,248,.08),transparent 62%),
linear-gradient(165deg,#0a101c 0%,#060a12 48%,#080d16 100%);}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;
background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);
background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);}
.court{position:absolute;right:-160px;bottom:-190px;width:760px;height:760px;opacity:.055;pointer-events:none}
.top{display:flex;align-items:center;justify-content:space-between;position:relative;z-index:2}
.brand{display:flex;align-items:center;gap:14px}
.brand .word{font-size:17px;font-weight:900;letter-spacing:2.2px;line-height:1}
.brand .tag{font-size:8.5px;font-weight:700;letter-spacing:2.6px;color:${C.dim};margin-top:7px}
.season{text-align:right}
.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:${C.orange2}}
.season .b{font-size:10px;font-weight:700;letter-spacing:2px;color:${C.dim};margin-top:6px}
.rule{height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0;position:relative;z-index:2}
.hero{position:relative;z-index:2;margin-top:30px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:${C.orange2};text-transform:uppercase}
.h1{font-size:74px;line-height:.96;font-weight:900;letter-spacing:-3.6px;margin-top:14px;text-wrap:balance}
.h1.sm{font-size:60px;letter-spacing:-2.8px}
.h1.xs{font-size:50px;letter-spacing:-2px}
.sub{font-size:17px;line-height:1.45;color:${C.muted};font-weight:500;margin-top:16px;max-width:840px}
.body{flex:1;display:flex;flex-direction:column;justify-content:center;position:relative;z-index:2;padding:14px 0}
.foot{display:flex;align-items:center;justify-content:space-between;font-size:9.5px;font-weight:700;letter-spacing:1.7px;color:${C.faint};position:relative;z-index:2;border-top:1px solid rgba(148,163,184,.10);padding-top:14px}
.foot b{color:${C.dim};font-weight:700}
.orange{color:${C.orange2}} .green{color:${C.green}} .red{color:${C.red}} .sky{color:${C.sky}} .muted{color:${C.muted}} .dim{color:${C.dim}}
.num{font-variant-numeric:tabular-nums}
.card{background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.52));border:1px solid rgba(148,163,184,.14);border-radius:18px}
.legend{display:flex;gap:18px;align-items:center;font-size:9.5px;font-weight:800;letter-spacing:1.8px;color:${C.muted}}
.legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:7px;vertical-align:middle}
.note{font-size:11px;line-height:1.45;color:${C.dim};font-weight:600;letter-spacing:.2px}
`;

const courtSvg = `<svg class="court" viewBox="0 0 400 400" fill="none" stroke="#94a3b8" stroke-width="1.2">
<rect x="40" y="40" width="320" height="320" rx="4"/><circle cx="200" cy="200" r="64"/><path d="M200 40v320M40 200h320"/>
<path d="M40 120h96v160H40M360 120h-96v160h96"/><circle cx="200" cy="200" r="6"/></svg>`;

function shell(W, H, body, extraClass = '') {
  return `<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>${css(W, H)}${extraClass}</style></head><body><div class="page">${courtSvg}${body}</div></body></html>`;
}

const top = (label = 'TEAM ADVANCED') => `<div class="top">
  <div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">INDEPENDENT EUROLEAGUE ANALYTICS</div></div></div>
  <div class="season"><div class="a">${label}</div><div class="b">2026-27 · ${LG.gp} GAMES</div></div>
</div><div class="rule"></div>`;

const foot = (left = `2026-27 · ${LG.gp} GAMES`) => `<div class="foot"><span>${left}</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>NET = ORTG − DRtg</span></div>`;

const signed = (n, d = 2) => `${n > 0 ? '+' : ''}${n.toFixed(d)}`;
const pct = (n, d = 1) => `${(n * 100).toFixed(d)}%`;
const p3 = (n) => n.toFixed(3);
const rec = (t) => `${t.wins}-${t.losses}`;

function hero(kicker, title, sub, opts = {}) {
  return `<div class="hero"><div class="kicker">${kicker}</div>
  <div class="h1 ${opts.size || ''}">${title}</div>
  ${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
}

function netColor(n) {
  return n >= 0 ? C.green : C.red;
}

/* ────────────────────────────── charts ────────────────────────────── */

function stackedChart(rows, opts = {}) {
  const rowH = opts.rowH || 38;
  const barW = opts.barW || 500;
  const fs = opts.fs || 17;
  const showRank = opts.showRank !== false;
  return `<div style="display:flex;flex-direction:column;gap:${opts.gap || 0}px">
  ${rows.map((t) => {
    const seg = ['guard', 'forward', 'center'].map((k) => {
      const w = t.share[k] * barW;
      return `<div style="width:${w}px;background:${POS[k]};height:100%;display:flex;align-items:center;justify-content:center;overflow:hidden">${w > 54 ? `<span style="font-size:${fs - 5}px;font-weight:800;color:#071018;letter-spacing:0">${(t.share[k] * 100).toFixed(1)}</span>` : ''}</div>`;
    }).join('');
    return `<div style="display:flex;align-items:center;height:${rowH}px;gap:12px;border-bottom:1px solid rgba(148,163,184,.055)">
      ${showRank ? `<span style="width:24px;text-align:right;font-size:${fs - 4}px;font-weight:800;color:${C.faint}">${t.rank}</span>` : ''}
      <span style="width:${opts.nameW || 172}px;font-size:${fs}px;font-weight:700;color:${t.rank <= 4 ? C.text : '#cbd5e1'};white-space:nowrap;overflow:hidden">${t.short}</span>
      <div style="width:${barW}px;height:${opts.barH || 18}px;display:flex;border-radius:3px;overflow:hidden;background:rgba(148,163,184,.07)">${seg}</div>
      <span style="width:64px;text-align:right;font-size:${fs - 1}px;font-weight:800;color:${netColor(t.net)}">${signed(t.net, 1)}</span>
    </div>`;
  }).join('')}</div>`;
}

function netLadder(rows, opts = {}) {
  const W = opts.barW || 560;
  const min = -16, max = 14;
  const zero = ((0 - min) / (max - min)) * W;
  return `<div style="display:flex;flex-direction:column;gap:${opts.gap || 4}px">
  ${rows.map((t) => {
    const x = ((t.net - min) / (max - min)) * W;
    const left = Math.min(zero, x);
    const width = Math.abs(x - zero);
    const pos = t.net >= 0;
    return `<div style="display:flex;align-items:center;gap:12px;height:${opts.rowH || 34}px">
      <span style="width:24px;text-align:right;font-size:12px;font-weight:800;color:${C.faint}">${t.rank}</span>
      <span style="width:${opts.nameW || 150}px;font-size:${opts.fs || 15}px;font-weight:700;color:#e2e8f0;white-space:nowrap;overflow:hidden">${t.short}</span>
      <div style="position:relative;width:${W}px;height:${opts.barH || 14}px;background:rgba(148,163,184,.06);border-radius:3px">
        <div style="position:absolute;left:${zero}px;top:-3px;bottom:-3px;width:1px;background:rgba(148,163,184,.24)"></div>
        <div style="position:absolute;left:${left}px;width:${Math.max(width, 2)}px;top:0;bottom:0;border-radius:3px;background:${pos ? 'linear-gradient(90deg,#fb923c,#f97316)' : 'linear-gradient(90deg,#ef4444,#f87171)'};opacity:.92"></div>
      </div>
      <span style="width:58px;text-align:right;font-size:${opts.fs || 15}px;font-weight:900;color:${netColor(t.net)}">${signed(t.net, 1)}</span>
      <span style="width:46px;text-align:right;font-size:12px;font-weight:700;color:${C.dim}">${rec(t)}</span>
    </div>`;
  }).join('')}</div>`;
}

function scatterCenter(opts = {}) {
  const W = opts.w || 860, H = opts.h || 690;
  const padL = 66, padR = 26, padT = 26, padB = 58;
  const iw = W - padL - padR, ih = H - padT - padB;
  const xmin = 5, xmax = 40, ymin = -16, ymax = 14;
  const X = (v) => padL + ((v - xmin) / (xmax - xmin)) * iw;
  const Y = (v) => padT + ((ymax - v) / (ymax - ymin)) * ih;
  const gridX = [10, 15, 20, 25, 30, 35];
  const gridY = [-15, -10, -5, 0, 5, 10];
  const labelPos = {
    Valencia: [10, -16, 'start'],
    'Crvena Zvezda': [10, 24, 'start'],
    Besiktas: [-12, -14, 'end'],
    Olympiacos: [12, -16, 'start'],
    Baskonia: [12, -16, 'start'],
  };
  const dots = T.map((t) => {
    const focus = !!labelPos[t.short];
    const cx = X(t.share.center * 100), cy = Y(t.net);
    const lp = labelPos[t.short];
    const label = lp
      ? `<div style="position:absolute;left:${cx + lp[0]}px;top:${cy + lp[1]}px;transform:translateY(-50%);font-size:12px;font-weight:800;letter-spacing:.4px;color:${C.text};white-space:nowrap;text-align:${lp[2]}">${t.short}</div>`
      : '';
    return `<div style="position:absolute;left:${cx}px;top:${cy}px;width:${focus ? 13 : 8}px;height:${focus ? 13 : 8}px;border-radius:50%;background:${focus ? C.orange2 : 'rgba(148,163,184,.55)'};transform:translate(-50%,-50%);${focus ? `box-shadow:0 0 0 4px rgba(249,115,22,.16)` : ''}"></div>${label}`;
  }).join('');
  return `<div style="position:relative;width:${W}px;height:${H}px">
    <svg width="${W}" height="${H}" style="position:absolute;inset:0">
      ${gridY.map((v) => `<line x1="${padL}" x2="${W - padR}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v === 0 ? 'rgba(148,163,184,.34)' : 'rgba(148,163,184,.11)'}" stroke-width="1"/>`).join('')}
      ${gridX.map((v) => `<line x1="${X(v)}" x2="${X(v)}" y1="${padT}" y2="${H - padB}" stroke="rgba(148,163,184,.09)" stroke-width="1"/>`).join('')}
      <line x1="${padL}" x2="${padL}" y1="${padT}" y2="${H - padB}" stroke="rgba(148,163,184,.28)"/>
      <line x1="${padL}" x2="${W - padR}" y1="${H - padB}" y2="${H - padB}" stroke="rgba(148,163,184,.28)"/>
    </svg>
    ${dots}
    ${gridY.map((v) => `<div style="position:absolute;left:0;top:${Y(v)}px;transform:translateY(-50%);width:${padL - 10}px;text-align:right;font-size:10px;font-weight:700;color:${C.dim}">${v > 0 ? '+' : ''}${v}</div>`).join('')}
    ${gridX.map((v) => `<div style="position:absolute;left:${X(v)}px;top:${H - padB + 12}px;transform:translateX(-50%);font-size:10px;font-weight:700;color:${C.dim}">${v}%</div>`).join('')}
    <div style="position:absolute;left:${padL + iw / 2}px;bottom:2px;transform:translateX(-50%);font-size:10px;font-weight:800;letter-spacing:2px;color:${C.dim}">CENTER SHARE OF OFFENSE</div>
    <div style="position:absolute;left:12px;top:${padT + ih / 2}px;transform:translate(-50%,-50%) rotate(-90deg);font-size:10px;font-weight:800;letter-spacing:2px;color:${C.dim};white-space:nowrap">NET RATING</div>
  </div>`;
}

function heatColor(v, min, max, invert = true) {
  let t = (v - min) / (max - min);
  if (!invert) t = 1 - t;
  // 0 = green (best), 1 = red (worst)
  const hue = 158 - 158 * t;
  return `hsla(${hue},68%,45%,${0.16 + 0.26 * t})`;
}

function defHeatmap(opts = {}) {
  const cols = ['guard', 'forward', 'center'];
  const ranges = {};
  for (const k of cols) {
    const vals = T.map((t) => t.def[k]);
    ranges[k] = [Math.min(...vals), Math.max(...vals)];
  }
  const rows = opts.rows || T;
  return `<div style="display:flex;flex-direction:column">
    <div style="display:flex;align-items:flex-end;gap:10px;padding-bottom:10px;border-bottom:1px solid rgba(148,163,184,.18)">
      <span style="width:26px"></span>
      <span style="width:${opts.nameW || 196}px;font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.dim}">TEAM</span>
      ${cols.map((k) => `<span style="flex:1;text-align:center;font-size:9px;font-weight:800;letter-spacing:1.8px;color:${POS[k]}">${POS_LABEL[k]}</span>`).join('')}
      <span style="width:58px;text-align:right;font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.dim}">NET</span>
    </div>
    ${rows.map((t) => `<div style="display:flex;align-items:center;gap:10px;height:${opts.rowH || 40}px;border-bottom:1px solid rgba(148,163,184,.055)">
      <span style="width:26px;text-align:right;font-size:10px;font-weight:800;color:${C.faint}">${t.rank}</span>
      <span style="width:${opts.nameW || 196}px;font-size:${opts.fs || 15}px;font-weight:700;color:${opts.highlight && opts.highlight.includes(t.short) ? C.orange2 : '#e2e8f0'};white-space:nowrap;overflow:hidden">${t.short}</span>
      ${cols.map((k) => {
        const [mn, mx] = ranges[k];
        return `<span style="flex:1;height:${(opts.cellH || 30)}px;display:flex;align-items:center;justify-content:center;gap:7px;background:${heatColor(t.def[k], mn, mx)};border-radius:4px">
          <b style="font-size:${opts.fs ? opts.fs - 2 : 13}px;font-weight:800;color:#f8fafc">${p3(t.def[k])}</b>
          <span style="font-size:9px;font-weight:800;color:rgba(248,250,252,.55)">#${t.rankDef[k]}</span>
        </span>`;
      }).join('')}
      <span style="width:58px;text-align:right;font-size:${opts.fs || 15}px;font-weight:900;color:${netColor(t.net)}">${signed(t.net, 1)}</span>
    </div>`).join('')}
  </div>`;
}

function guardQuadrant(opts = {}) {
  const W = opts.w || 860, H = opts.h || 690;
  const padL = 70, padR = 28, padT = 26, padB = 58;
  const iw = W - padL - padR, ih = H - padT - padB;
  const xmin = 20, xmax = 66, ymin = 0.445, ymax = 0.58;
  const X = (v) => padL + ((v - xmin) / (xmax - xmin)) * iw;
  // Invert the defensive axis: lower points allowed sits higher (better).
  const Y = (v) => padT + ((v - ymin) / (ymax - ymin)) * ih;
  const gmean = LG.share.guard * 100;
  const dmean = LG.def.guard;
  const gridX = [20, 30, 40, 50, 60];
  const gridY = [0.46, 0.48, 0.50, 0.52, 0.54, 0.56];
  const labelPos = {
    Paris: [-14, -18, 'end'],
    'Hapoel Tel Aviv': [12, -18, 'start'],
    Baskonia: [12, -18, 'start'],
    Olympiacos: [12, 26, 'start'],
  };
  return `<div style="position:relative;width:${W}px;height:${H}px">
    <svg width="${W}" height="${H}" style="position:absolute;inset:0">
      ${gridY.map((v) => `<line x1="${padL}" x2="${W - padR}" y1="${Y(v)}" y2="${Y(v)}" stroke="rgba(148,163,184,.10)"/>`).join('')}
      ${gridX.map((v) => `<line x1="${X(v)}" x2="${X(v)}" y1="${padT}" y2="${H - padB}" stroke="rgba(148,163,184,.08)"/>`).join('')}
      <line x1="${X(gmean)}" x2="${X(gmean)}" y1="${padT}" y2="${H - padB}" stroke="rgba(249,115,22,.45)" stroke-dasharray="5 5"/>
      <line x1="${padL}" x2="${W - padR}" y1="${Y(dmean)}" y2="${Y(dmean)}" stroke="rgba(56,189,248,.45)" stroke-dasharray="5 5"/>
    </svg>
    ${T.map((t) => {
      const focus = !!labelPos[t.short];
      const cx = X(t.share.guard * 100), cy = Y(t.def.guard);
      const lp = labelPos[t.short];
      const label = lp ? `<div style="position:absolute;left:${cx + lp[0]}px;top:${cy + lp[1]}px;transform:translateY(-50%);font-size:12px;font-weight:800;color:${C.text};white-space:nowrap;text-align:${lp[2]}">${t.short}</div>` : '';
      return `<div style="position:absolute;left:${cx}px;top:${cy}px;width:${focus ? 13 : 8}px;height:${focus ? 13 : 8}px;border-radius:50%;background:${focus ? C.orange2 : 'rgba(148,163,184,.55)'};transform:translate(-50%,-50%);${focus ? 'box-shadow:0 0 0 4px rgba(249,115,22,.16)' : ''}"></div>${label}`;
    }).join('')}
    ${gridY.map((v) => `<div style="position:absolute;left:0;top:${Y(v)}px;transform:translateY(-50%);width:${padL - 10}px;text-align:right;font-size:10px;font-weight:700;color:${C.dim}">${v.toFixed(2)}</div>`).join('')}
    ${gridX.map((v) => `<div style="position:absolute;left:${X(v)}px;top:${H - padB + 12}px;transform:translateX(-50%);font-size:10px;font-weight:700;color:${C.dim}">${v}%</div>`).join('')}
    <div style="position:absolute;left:${padL + iw / 2}px;bottom:2px;transform:translateX(-50%);font-size:10px;font-weight:800;letter-spacing:2px;color:${C.dim}">GUARD SHARE OF OFFENSE</div>
    <div style="position:absolute;left:12px;top:${padT + ih / 2}px;transform:translate(-50%,-50%) rotate(-90deg);font-size:10px;font-weight:800;letter-spacing:2px;color:${C.dim};white-space:nowrap">GUARD PTS ALLOWED / POSS</div>
    <div style="position:absolute;left:${X(gmean) + 8}px;top:${padT + 6}px;font-size:9px;font-weight:800;color:${C.orange2};letter-spacing:1px">LEAGUE AVG ${gmean.toFixed(1)}%</div>
    <div style="position:absolute;right:${padR + 2}px;top:${Y(dmean) - 16}px;font-size:9px;font-weight:800;color:${C.sky};letter-spacing:1px">LEAGUE AVG ${dmean.toFixed(3)}</div>
  </div>`;
}

function centerLadder(rows, opts = {}) {
  const max = 0.30;
  rows = [...rows].sort((a, b) => a.def.center - b.def.center);
  return `<div style="display:flex;flex-direction:column;gap:${opts.gap || 8}px">
    ${rows.map((t) => {
      const w = (t.def.center / max) * (opts.w || 470);
      const good = t.rankDef.center <= 5;
      const bad = t.rankDef.center >= 13;
      return `<div style="display:flex;align-items:center;gap:12px">
        <span style="width:${opts.nameW || 170}px;font-size:${opts.fs || 17}px;font-weight:700;color:${bad ? '#fecaca' : good ? '#bbf7d0' : '#e2e8f0'};text-align:right;white-space:nowrap">${t.short}</span>
        <div style="width:${opts.w || 470}px;height:${opts.barH || 24}px;background:rgba(148,163,184,.07);border-radius:4px;overflow:hidden">
          <div style="width:${w}px;height:100%;background:${good ? 'linear-gradient(90deg,#059669,#34d399)' : bad ? 'linear-gradient(90deg,#b91c1c,#f87171)' : 'linear-gradient(90deg,#475569,#94a3b8)'};border-radius:4px"></div>
        </div>
        <span style="width:64px;font-size:${opts.fs || 17}px;font-weight:900;color:${C.text}">${p3(t.def.center)}</span>
        <span style="width:34px;font-size:11px;font-weight:800;color:${C.faint}">#${t.rankDef.center}</span>
      </div>`;
    }).join('')}
  </div>`;
}

function matrixCard(t) {
  const cells = ['guard', 'forward', 'center'].map((k) => {
    const r = t.rankDef[k];
    const col = r <= 3 ? C.green : r >= 13 ? C.red : C.gold;
    return `<div style="flex:1;text-align:center;padding:18px 6px;background:rgba(148,163,184,.035);border:1px solid rgba(148,163,184,.10);border-radius:10px">
      <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${POS[k]}">${POS_LABEL[k]}</div>
      <div style="font-size:54px;font-weight:900;line-height:1;margin-top:8px;color:${col}">#${r}</div>
      <div style="font-size:12px;font-weight:700;color:${C.dim};margin-top:6px">${p3(t.def[k])} allowed</div>
    </div>`;
  }).join('');
  return `<div style="padding:18px 20px 20px;border:1px solid rgba(148,163,184,.14);border-radius:16px;background:linear-gradient(180deg,rgba(15,23,42,.7),rgba(11,18,32,.4))">
    <div style="display:flex;align-items:baseline;justify-content:space-between;margin-bottom:14px">
      <div style="font-size:24px;font-weight:900;letter-spacing:-.6px">${t.name}</div>
      <div style="font-size:12px;font-weight:800;color:${C.dim}">${rec(t)} · NET <span style="color:${netColor(t.net)}">${signed(t.net)}</span></div>
    </div>
    <div style="display:flex;gap:10px">${cells}</div>
  </div>`;
}

/* ────────────────────────────── static graphics ────────────────────────────── */

function positionMix() {
  return shell(1080, 1350, `${top()}
  ${hero('THE LEAGUE, SORTED BY NET RATING', 'NO SINGLE<br>BLUEPRINT.', 'Where each team gets its offense — guard, forward or center. Twenty teams, twenty different shapes.')}
  <div class="body">
    <div style="display:flex;align-items:center;justify-content:space-between;margin:2px 0 10px">
      <div class="legend">
        <span><i style="background:${POS.guard}"></i>GUARDS</span>
        <span><i style="background:${POS.forward}"></i>FORWARDS</span>
        <span><i style="background:${POS.center}"></i>CENTERS</span>
      </div>
      <div style="font-size:9.5px;font-weight:800;letter-spacing:1.8px;color:${C.dim}">SHARE OF OFFENSE · %</div>
    </div>
    ${stackedChart(T, { rowH: 41, barW: 500, barH: 18, nameW: 176, fs: 17 })}
  </div>
  ${foot()}`);
}

function netLadderGraphic() {
  return shell(1080, 1350, `${top()}
  ${hero('2026-27 · POINT DIFFERENTIAL PER 100', 'THE NET<br>LADDER.', 'Net rating = ORtg − DRtg. Fourteen games in, the gap at the top is already wide.')}
  <div class="body" style="justify-content:flex-start;padding-top:20px">
    ${netLadder(T, { barW: 520, nameW: 152, rowH: 38, barH: 13, fs: 15, gap: 2 })}
    <div style="display:flex;gap:26px;margin-top:18px;font-size:10px;font-weight:700;color:${C.dim}">
      <span><span style="color:${C.orange2}">■</span> POSITIVE NET</span>
      <span><span style="color:${C.red}">■</span> NEGATIVE NET</span>
      <span>RECORD AT RIGHT</span>
    </div>
  </div>
  ${foot()}`);
}

function centerScatterGraphic() {
  return shell(1080, 1350, `${top()}
  ${hero('CENTER SHARE OF OFFENSE VS NET RATING', 'THE CENTER<br>DOESN\'T DECIDE.', 'The spread is 28.5 percentage points wide. The relationship with winning is essentially flat.')}
  <div class="body" style="justify-content:flex-start;padding-top:14px">
    ${scatterCenter({ w: 920, h: 690 })}
    <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px">
      <div class="note">Each dot is one team · 2026-27 · 14 games</div>
      <div style="font-size:13px;font-weight:800;letter-spacing:1px;color:${C.orange2}">r = ${CORR.centerShareNet.toFixed(2)}</div>
    </div>
  </div>
  ${foot()}`);
}

function defHeatmapGraphic() {
  return shell(1080, 1350, `${top()}
  ${hero('POINTS ALLOWED PER POSSESSION BY POSITION', 'WHERE THE<br>ELITE LEAK.', 'Lower is better. Green is a wall. Red is an invitation. The rank in each cell is league position.')}
  <div class="body" style="justify-content:flex-start;padding-top:10px">
    ${defHeatmap({ rowH: 43, nameW: 190, fs: 15, highlight: ['Panathinaikos', 'Fenerbahce'] })}
    <div style="display:flex;justify-content:space-between;margin-top:14px;align-items:center">
      <div class="note">Highlighted: Panathinaikos and Fenerbahce — the two best defensive teams by DRtg.</div>
      <div class="legend" style="font-size:8.5px"><span><i style="background:#34d399"></i>BEST</span><span><i style="background:#fbbf24"></i>MID</span><span><i style="background:#f87171"></i>WORST</span></div>
    </div>
  </div>
  ${foot()}`);
}

function guardTrapGraphic() {
  return shell(1080, 1350, `${top()}
  ${hero('GUARD SHARE OF OFFENSE VS GUARD DEFENSE', 'THE GUARD<br>TRAP.', 'Paris builds the league\'s most guard-heavy attack — and gives it back on the other end.')}
  <div class="body" style="justify-content:flex-start;padding-top:14px">
    ${guardQuadrant({ w: 920, h: 690 })}
    <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px">
      <div class="note">Dashed lines = league averages. Top-right is the ideal quadrant.</div>
      <div style="font-size:13px;font-weight:800;color:${C.orange2}">PARIS: 62.3% / 0.567</div>
    </div>
  </div>
  ${foot()}`);
}

function centerParadoxCard() {
  const v = F.Valencia, z = F['Crvena Zvezda'], b = F.Besiktas;
  const col = (t, tag, color) => `<div style="flex:1;padding:26px 22px;border:1px solid rgba(148,163,184,.14);border-radius:16px;background:linear-gradient(180deg,rgba(15,23,42,.66),rgba(11,18,32,.38))">
    <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${color}">${tag}</div>
    <div style="font-size:28px;font-weight:900;letter-spacing:-.8px;margin-top:10px;white-space:nowrap">${t.short}</div>
    <div style="font-size:72px;font-weight:900;letter-spacing:-4px;line-height:1;margin-top:18px;color:${color}">${pct(t.share.center)}</div>
    <div style="font-size:10px;font-weight:800;letter-spacing:1.6px;color:${C.dim};margin-top:6px">CENTER SHARE</div>
    <div style="height:1px;background:rgba(148,163,184,.14);margin:18px 0"></div>
    <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:${C.muted}"><span>C DEF RANK</span><span style="color:${C.text}">#${t.rankDef.center}</span></div>
    <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:${C.muted};margin-top:8px"><span>NET</span><span style="color:${netColor(t.net)}">${signed(t.net)}</span></div>
    <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:${C.muted};margin-top:8px"><span>RECORD</span><span style="color:${C.text}">${rec(t)}</span></div>
  </div>`;
  return shell(1080, 1350, `${top()}
  ${hero('THREE TEAMS · THREE OPPOSITE CENTER STRATEGIES', '8.2% vs 36.7%.', 'Valencia and Crvena Zvezda barely score through centers - and own the two best center defenses in the league. Besiktas does the opposite.')}
  <div class="body" style="justify-content:center;padding-top:8px">
    <div style="display:flex;gap:16px">
      ${col(v, 'LOW CENTER USE · WINNING', C.green)}
      ${col(z, 'LOW CENTER USE · WINNING', C.sky)}
      ${col(b, 'LEAGUE-HIGH CENTER USE · LOSING', C.red)}
    </div>
    <div style="display:flex;gap:14px;margin-top:18px">
      <div style="flex:1.65;padding:18px 22px;border-left:4px solid ${C.green};background:linear-gradient(90deg,rgba(52,211,153,.09),transparent);border-radius:0 10px 10px 0">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.green}">THE PATTERN</div>
        <div style="font-size:18px;font-weight:700;color:#e2e8f0;margin-top:6px">Low center use + elite center defense = <b style="color:${C.green}">+5.45</b> and <b style="color:${C.green}">+3.64</b>.</div>
      </div>
      <div style="flex:1;padding:18px 22px;border-left:4px solid ${C.red};background:linear-gradient(90deg,rgba(248,113,113,.08),transparent);border-radius:0 10px 10px 0">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.red}">THE OUTLIER</div>
        <div style="font-size:18px;font-weight:700;color:#e2e8f0;margin-top:6px">League-high center use, same defense: <b style="color:${C.red}">−4.12</b>.</div>
      </div>
    </div>
    <div class="note" style="margin-top:14px">Center share = share of total points per possession generated by the center group. Center defense rank = points allowed per possession at the 5 (1 = best).</div>
  </div>
  ${foot()}`);
}

function eliteHoleCard() {
  const pao = F.Panathinaikos, fen = F.Fenerbahce;
  const elite = [F['Crvena Zvezda'], F.Valencia, F.Partizan];
  return shell(1080, 1350, `${top()}
  ${hero('DEFENSIVE RANK BY POSITION · 1 = BEST', 'THE 5 IS OPEN.', 'Panathinaikos and Fenerbahce own the perimeter. At center, they drop to 13th and 14th — the one place a matchup can breathe.')}
  <div class="body" style="justify-content:center;padding-top:10px">
    ${matrixCard(pao)}
    <div style="height:12px"></div>
    ${matrixCard(fen)}
    <div style="margin-top:22px;padding:20px 24px;border-left:4px solid ${C.orange};background:linear-gradient(90deg,rgba(249,115,22,.10),rgba(249,115,22,.015));border-radius:0 12px 12px 0">
      <div style="display:flex;align-items:center;justify-content:space-between">
        <div>
          <div style="font-size:10px;font-weight:800;letter-spacing:2px;color:${C.orange2}">THE BENCHMARK</div>
          <div style="font-size:17px;font-weight:700;color:${C.text};margin-top:8px">${elite.map((t) => `${t.short} <b style="color:${C.green}">${p3(t.def.center)}</b>`).join(' · ')}</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:38px;font-weight:900;letter-spacing:-1.6px;color:${C.orange2}">3.3–3.6</div>
          <div style="font-size:9px;font-weight:800;letter-spacing:1.6px;color:${C.dim};margin-top:2px">PTS / GAME</div>
        </div>
      </div>
    </div>
    <div class="note" style="margin-top:14px">Gap vs the league-best center defense (0.1728) applied to ~75 possessions per game.</div>
  </div>
  ${foot()}`);
}

function leagueAveragesGraphic() {
  const bars = ['guard', 'forward', 'center'].map((k) => `<div style="flex:1;display:flex;flex-direction:column;justify-content:flex-end">
    <div style="font-size:76px;font-weight:900;letter-spacing:-4px;line-height:1;color:${POS[k]}">${(LG.share[k] * 100).toFixed(1)}<span style="font-size:30px;letter-spacing:-1px">%</span></div>
    <div style="font-size:10px;font-weight:800;letter-spacing:2.2px;color:${C.dim};margin-top:8px">${POS_LABEL[k]}</div>
    <div style="height:10px;background:rgba(148,163,184,.10);border-radius:2px;margin-top:12px;overflow:hidden"><div style="width:${LG.share[k] * 100}%;height:100%;background:${POS[k]}"></div></div>
    <div style="font-size:11px;font-weight:700;color:${C.muted};margin-top:10px">${p3(LG.off[k])} pts / poss</div>
  </div>`).join('');
  return shell(1080, 1350, `${top()}
  ${hero('LEAGUE AVERAGES · 2026-27', '46 / 35 / 19.', 'The average EuroLeague offense runs through guards. But the range around that average is the story.')}
  <div class="body" style="justify-content:center;padding-top:26px">
    <div style="display:flex;gap:26px;padding:34px 30px;border:1px solid rgba(148,163,184,.14);border-radius:18px;background:linear-gradient(180deg,rgba(15,23,42,.62),rgba(11,18,32,.34))">${bars}</div>
    <div style="display:flex;gap:16px;margin-top:22px">
      <div style="flex:1;padding:18px 20px;border-radius:12px;background:rgba(249,115,22,.07);border:1px solid rgba(249,115,22,.18)">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.orange2}">GUARD RANGE</div>
        <div style="font-size:26px;font-weight:900;margin-top:6px">23.5% – 62.3%</div>
      </div>
      <div style="flex:1;padding:18px 20px;border-radius:12px;background:rgba(56,189,248,.07);border:1px solid rgba(56,189,248,.18)">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.sky}">FORWARD RANGE</div>
        <div style="font-size:26px;font-weight:900;margin-top:6px">14.2% – 57.8%</div>
      </div>
      <div style="flex:1;padding:18px 20px;border-radius:12px;background:rgba(52,211,153,.07);border:1px solid rgba(52,211,153,.18)">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.green}">CENTER RANGE</div>
        <div style="font-size:26px;font-weight:900;margin-top:6px">8.2% – 36.7%</div>
      </div>
    </div>
    <div class="note" style="margin-top:18px">Shares are each position group's points per possession divided by the three-group sum. 20 teams · 14 games.</div>
  </div>
  ${foot()}`);
}

/* ────────────────────────────── carousel slides ────────────────────────────── */

function slideHookA() {
  return shell(1080, 1350, `${top('TEAM ADVANCED')}
  <div class="body" style="justify-content:flex-start;padding-top:64px">
    <div class="kicker">2026-27 · THE POSITION MIX</div>
    <div style="font-size:104px;line-height:.9;font-weight:900;letter-spacing:-6px;margin-top:22px">THE CENTER<br>ISN\'T THE<br><span style="color:${C.orange2}">ANSWER.</span></div>
    <div style="font-size:20px;line-height:1.45;color:${C.muted};font-weight:500;margin-top:28px;max-width:760px">Three teams. Three opposite center strategies. Only one of them is losing.</div>
    <div style="display:flex;gap:12px;margin-top:40px">
      <span style="padding:9px 14px;border:1px solid rgba(148,163,184,.22);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">20 TEAMS</span>
      <span style="padding:9px 14px;border:1px solid rgba(148,163,184,.22);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">14 GAMES</span>
      <span style="padding:9px 14px;border:1px solid rgba(249,115,22,.35);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">SWIPE →</span>
    </div>
  </div>
  ${foot()}`);
}

function slideLeagueA() {
  const bars = ['guard', 'forward', 'center'].map((k) => `<div style="flex:1;text-align:center">
    <div style="font-size:78px;font-weight:900;letter-spacing:-4px;line-height:1;color:${POS[k]}">${(LG.share[k] * 100).toFixed(1)}<span style="font-size:26px">%</span></div>
    <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.dim};margin-top:8px">${POS_LABEL[k]}</div>
    <div style="height:74px;display:flex;align-items:flex-end;justify-content:center;margin-top:14px"><div style="width:38px;height:${LG.share[k] * 120}px;background:${POS[k]};border-radius:3px 3px 0 0"></div></div>
  </div>`).join('');
  return shell(1080, 1350, `${top('THE LEAGUE MAP')}
  ${hero('LEAGUE AVERAGES · 2026-27', 'GUARDS RUN<br>THE LEAGUE.', 'Almost half of all offense starts and ends with guards. But the extremes are nowhere near the average.')}
  <div class="body" style="justify-content:center;padding-top:14px">
    <div style="display:flex;gap:12px;align-items:flex-end;border-bottom:1px solid rgba(148,163,184,.18);padding-bottom:10px">${bars}</div>
    <div style="display:flex;gap:14px;margin-top:26px">
      <div style="flex:1;padding:18px 20px;border-radius:12px;background:rgba(249,115,22,.07);border:1px solid rgba(249,115,22,.18)">
        <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">HIGHEST GUARD SHARE</div>
        <div style="font-size:24px;font-weight:900;margin-top:6px">Paris · 62.3%</div>
      </div>
      <div style="flex:1;padding:18px 20px;border-radius:12px;background:rgba(52,211,153,.07);border:1px solid rgba(52,211,153,.18)">
        <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.green}">HIGHEST CENTER SHARE</div>
        <div style="font-size:24px;font-weight:900;margin-top:6px">Besiktas · 36.7%</div>
      </div>
    </div>
    <div class="note" style="margin-top:20px">The center share range is 8.2% to 36.7% — a 28.5-point spread across 20 teams.</div>
  </div>
  ${foot()}`);
}

function slideScatterA() {
  return shell(1080, 1350, `${top('THE TEST')}
  ${hero('CENTER SHARE VS NET RATING', 'NO RELATIONSHIP.', 'If center scoring drove winning, this cloud would tilt. It doesn\'t.')}
  <div class="body" style="justify-content:flex-start;padding-top:8px">
    ${scatterCenter({ w: 920, h: 640 })}
    <div style="display:flex;justify-content:space-between;margin-top:8px">
      <div class="note">Each dot is one team · 2026-27 · 14 games</div>
      <div style="padding:7px 12px;border-radius:8px;background:rgba(249,115,22,.10);border:1px solid rgba(249,115,22,.25);font-size:12px;font-weight:800;color:${C.orange2}">r = ${CORR.centerShareNet.toFixed(2)}</div>
    </div>
  </div>
  ${foot()}`);
}

function slideCasesA() {
  const v = F.Valencia, z = F['Crvena Zvezda'], b = F.Besiktas;
  const row = (t, color) => `<div style="display:flex;align-items:center;gap:16px;padding:18px 20px;border:1px solid rgba(148,163,184,.13);border-radius:14px;background:linear-gradient(90deg,rgba(15,23,42,.6),rgba(11,18,32,.28))">
    <div style="width:7px;height:54px;border-radius:4px;background:${color}"></div>
    <div style="flex:1">
      <div style="font-size:21px;font-weight:900;letter-spacing:-.4px">${t.short}</div>
      <div style="font-size:11px;font-weight:700;color:${C.dim};margin-top:4px">${rec(t)} · CENTER DEFENSE #${t.rankDef.center}</div>
    </div>
    <div style="text-align:right">
      <div style="font-size:34px;font-weight:900;letter-spacing:-1.4px;color:${color}">${pct(t.share.center)}</div>
      <div style="font-size:9px;font-weight:800;letter-spacing:1.4px;color:${C.dim}">CENTER SHARE</div>
    </div>
    <div style="width:78px;text-align:right;font-size:19px;font-weight:900;color:${netColor(t.net)}">${signed(t.net, 1)}</div>
  </div>`;
  return shell(1080, 1350, `${top('THREE CASES')}
  ${hero('SAME LEAGUE · OPPOSITE PLANS', 'THE MIX IS<br>IDENTITY.', 'Valencia and Crvena Zvezda barely use centers to score. Besiktas leans on them more than anyone.')}
  <div class="body" style="justify-content:center;padding-top:12px">
    <div style="display:flex;flex-direction:column;gap:14px">
      ${row(v, C.green)}
      ${row(z, C.sky)}
      ${row(b, C.red)}
    </div>
    <div style="margin-top:24px;padding:20px 22px;border-left:4px solid ${C.orange};background:linear-gradient(90deg,rgba(249,115,22,.10),transparent);border-radius:0 10px 10px 0">
      <div style="font-size:17px;line-height:1.45;font-weight:600;color:#e2e8f0">The two low-center teams pair it with the <b style="color:${C.green}">#1 and #2 center defense</b> in the league. The high-center team is <b style="color:${C.red}">6-8</b>.</div>
    </div>
  </div>
  ${foot()}`);
}

function slideTakeawayA() {
  return shell(1080, 1350, `${top('THE TAKEAWAY')}
  <div class="body" style="justify-content:flex-start;padding-top:74px">
    <div class="kicker">WHAT THE DATA SAYS</div>
    <div style="font-size:82px;line-height:.94;font-weight:900;letter-spacing:-4.5px;margin-top:20px">POSITION MIX<br>IS IDENTITY.<br><span style="color:${C.orange2}">NOT DESTINY.</span></div>
    <div style="font-size:18px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:28px;max-width:800px">Across 20 teams, center scoring share has essentially no relationship with net rating (r = ${CORR.centerShareNet.toFixed(2)}). What travels is the ability to defend the position you choose to ignore.</div>
    <div style="margin-top:36px;display:flex;align-items:center;gap:14px">
      ${LOGO}<div><div style="font-size:14px;font-weight:900;letter-spacing:1.6px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:4px">TEAM ADVANCED · 2026-27</div></div>
    </div>
    <div style="display:flex;gap:10px;margin-top:28px">
      <span style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(148,163,184,.16);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.6px;color:${C.muted}">20 TEAMS</span>
      <span style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(249,115,22,.28);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.6px;color:${C.orange2}">r = ${CORR.centerShareNet.toFixed(2)}</span>
      <span style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(148,163,184,.16);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.6px;color:${C.muted}">14 GAMES</span>
    </div>
  </div>
  ${foot()}`);
}

function slideHookB() {
  return shell(1080, 1350, `${top('THE MATCHUP')}
  <div class="body" style="justify-content:flex-start;padding-top:64px">
    <div class="kicker">DEFENSIVE RANK BY POSITION</div>
    <div style="font-size:96px;line-height:.92;font-weight:900;letter-spacing:-5.4px;margin-top:22px">THE BEST<br>DEFENSES<br>HAVE A <span style="color:${C.orange2}">HOLE.</span></div>
    <div style="font-size:20px;line-height:1.45;color:${C.muted};font-weight:500;margin-top:28px;max-width:780px">Panathinaikos and Fenerbahce lock down guards and wings. At center, they rank 13th and 14th.</div>
    <div style="display:flex;gap:12px;margin-top:40px">
      <span style="padding:9px 14px;border:1px solid rgba(148,163,184,.22);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">PAO · FENER</span>
      <span style="padding:9px 14px;border:1px solid rgba(249,115,22,.35);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">SWIPE →</span>
    </div>
  </div>
  ${foot()}`);
}

function slideMatrixB() {
  return shell(1080, 1350, `${top('THE PERIMETER WALL')}
  ${hero('DEFENSIVE RANK BY POSITION · 1 = BEST', 'GUARDS? LOCKED.<br>WINGS? LOCKED.', 'The two best defensive teams by DRtg are built to erase the perimeter.')}
  <div class="body" style="justify-content:center;padding-top:10px">
    ${matrixCard(F.Panathinaikos)}
    <div style="height:12px"></div>
    ${matrixCard(F.Fenerbahce)}
    <div class="note" style="margin-top:16px">Cell values = points allowed per possession by that position group. Rank is among 20 teams.</div>
  </div>
  ${foot()}`);
}

function slideCenterLadderB() {
  const top6 = T.filter((t) => t.rankDef.center <= 5);
  const pao = F.Panathinaikos, fen = F.Fenerbahce, bas = F.Baskonia;
  return shell(1080, 1350, `${top('THE PAINT')}
  ${hero('CENTER DEFENSE · POINTS ALLOWED PER POSSESSION', 'THEN THERE\'S<br>THE 5.', 'The best center defenses concede ~0.173. Panathinaikos and Fenerbahce concede ~0.22.')}
  <div class="body" style="justify-content:center;padding-top:8px">
    <div style="display:flex;flex-direction:column;gap:10px">
      ${centerLadder(top6, { w: 460, nameW: 186, fs: 18, barH: 26, gap: 10 })}
      <div style="display:flex;align-items:center;gap:12px;margin:4px 0"><div style="flex:1;height:1px;background:rgba(148,163,184,.16)"></div><span style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.faint}">THE GAP</span><div style="flex:1;height:1px;background:rgba(148,163,184,.16)"></div></div>
      ${centerLadder([pao, fen, bas], { w: 460, nameW: 186, fs: 18, barH: 26, gap: 10 })}
    </div>
    <div style="display:flex;align-items:center;justify-content:space-between;margin-top:20px;padding:18px 22px;border:1px solid rgba(249,115,22,.22);border-radius:12px;background:rgba(124,45,18,.10)">
      <div>
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${C.orange2}">THE MATCHUP EDGE</div>
        <div style="font-size:17px;font-weight:700;color:#e2e8f0;margin-top:6px">Gap vs the league-best center defense, per 75 possessions.</div>
      </div>
      <div style="font-size:40px;font-weight:900;letter-spacing:-1.8px;color:${C.orange2};white-space:nowrap">3.3–3.6 <span style="font-size:11px;letter-spacing:1.6px;color:${C.dim}">PTS</span></div>
    </div>
    <div class="note" style="margin-top:12px">Ranks: ${pao.short} #${pao.rankDef.center}, ${fen.short} #${fen.rankDef.center}, ${bas.short} #${bas.rankDef.center}. Values = points allowed per possession.</div>
  </div>
  ${foot()}`);
}

function slideMathB() {
  const gapPao = F.Panathinaikos.def.center - F['Crvena Zvezda'].def.center;
  const gapFen = F.Fenerbahce.def.center - F['Crvena Zvezda'].def.center;
  const lo = (gapPao * 75).toFixed(1), hi = (gapFen * 75).toFixed(1);
  return shell(1080, 1350, `${top('THE MATH')}
  <div class="body" style="justify-content:center">
    <div class="kicker">WHY IT MATTERS</div>
    <div style="display:flex;align-items:flex-end;gap:18px;margin-top:18px">
      <div style="font-size:150px;font-weight:900;letter-spacing:-9px;line-height:.82;color:${C.orange2}">${lo}–${hi}</div>
      <div style="font-size:18px;font-weight:800;letter-spacing:2px;color:${C.muted};padding-bottom:18px">PTS / GAME</div>
    </div>
    <div style="font-size:22px;line-height:1.45;color:#e2e8f0;font-weight:600;margin-top:28px;max-width:840px">That\'s the gap between the league-best center defense and what Panathinaikos and Fenerbahce allow at the 5, applied to a 75-possession game.</div>
    <div style="display:flex;flex-direction:column;gap:16px;margin-top:32px">
      ${[
        ['League-best (Crvena Zvezda)', 0.1728, C.green],
        ['Panathinaikos', 0.2165, C.orange2],
        ['Fenerbahce', 0.2203, C.orange2],
      ].map(([label, val, color]) => `<div style="display:flex;align-items:center;gap:14px">
        <span style="width:250px;font-size:14px;font-weight:700;color:${C.muted}">${label}</span>
        <div style="flex:1;height:22px;background:rgba(148,163,184,.08);border-radius:4px;overflow:hidden"><div style="width:${(val / 0.30) * 100}%;height:100%;background:${color};border-radius:4px"></div></div>
        <b style="width:58px;text-align:right;font-size:20px;font-weight:900;color:${color}">${val.toFixed(3)}</b>
      </div>`).join('')}
    </div>
  </div>
  ${foot()}`);
}

function slideTakeawayB() {
  return shell(1080, 1350, `${top('THE BLUEPRINT')}
  <div class="body" style="justify-content:flex-start;padding-top:74px">
    <div class="kicker">MATCHUP EDGE</div>
    <div style="font-size:96px;line-height:.9;font-weight:900;letter-spacing:-5.4px;margin-top:20px">ATTACK<br><span style="color:${C.orange2}">THE FIVE.</span></div>
    <div style="font-size:19px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:28px;max-width:800px">You are not going to beat Panathinaikos or Fenerbahce on the perimeter. If you have a scoring big, make them defend the rim — the numbers say that is where the points are.</div>
    <div style="margin-top:36px;display:flex;align-items:center;gap:14px">
      ${LOGO}<div><div style="font-size:14px;font-weight:900;letter-spacing:1.6px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:4px">TEAM ADVANCED · 2026-27</div></div>
    </div>
    <div style="display:flex;gap:10px;margin-top:28px">
      <span style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(148,163,184,.16);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.6px;color:${C.muted}">PAO / FENER C RANK #13 / #14</span>
      <span style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(249,115,22,.28);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.6px;color:${C.orange2}">3.3–3.6 PTS</span>
    </div>
  </div>
  ${foot()}`);
}

/* ────────────────────────────── 9:16 reel cards ────────────────────────────── */

function verticalShell(body) {
  return shell(1080, 1920, body);
}

function reelHook(kicker, title, sub, tag) {
  return verticalShell(`${top()}
  <div class="body" style="justify-content:center;padding-bottom:40px">
    <div class="kicker">${kicker}</div>
    <div style="font-size:112px;line-height:.88;font-weight:900;letter-spacing:-6.4px;margin-top:26px">${title}</div>
    <div style="font-size:23px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:34px;max-width:840px">${sub}</div>
    <div style="display:flex;gap:12px;margin-top:44px">
      <span style="padding:10px 16px;border:1px solid rgba(148,163,184,.22);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">${tag}</span>
      <span style="padding:10px 16px;border:1px solid rgba(249,115,22,.35);border-radius:999px;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">2026-27</span>
    </div>
  </div>
  ${foot()}`);
}

function reelEnd(line, sub) {
  return verticalShell(`${top()}
  <div class="body" style="justify-content:center;padding-bottom:40px">
    <div class="kicker">THE FINAL READ</div>
    <div style="font-size:96px;line-height:.92;font-weight:900;letter-spacing:-5.2px;margin-top:24px">${line}</div>
    <div style="font-size:18px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:30px;max-width:820px">${sub}</div>
    <div style="margin-top:44px;display:flex;align-items:center;gap:14px">${LOGO}<div><div style="font-size:15px;font-weight:900;letter-spacing:1.8px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:5px">INDEPENDENT EUROLEAGUE ANALYTICS</div></div></div>
  </div>
  ${foot()}`);
}

function reelLeagueBars() {
  const bars = ['guard', 'forward', 'center'].map((k) => `<div style="flex:1;display:flex;flex-direction:column;justify-content:flex-end;text-align:center">
    <div style="font-size:88px;font-weight:900;letter-spacing:-5px;line-height:1;color:${POS[k]}">${(LG.share[k] * 100).toFixed(1)}<span style="font-size:30px;letter-spacing:-1px">%</span></div>
    <div style="font-size:9px;font-weight:800;letter-spacing:2.2px;color:${C.dim};margin-top:10px">${POS_LABEL[k]}</div>
    <div style="height:180px;display:flex;align-items:flex-end;justify-content:center;margin-top:18px"><div style="width:62px;height:${LG.share[k] * 330}px;background:${POS[k]};border-radius:4px 4px 0 0;opacity:.92"></div></div>
  </div>`).join('');
  return verticalShell(`${top('THE LEAGUE MAP')}
  ${hero('LEAGUE AVERAGES · 2026-27', '46 / 35 / 19.', 'League-average share of offense: guards, forwards, centers.')}
  <div class="body" style="justify-content:flex-start;padding-top:34px">
    <div style="display:flex;gap:18px;align-items:flex-end;border-bottom:1px solid rgba(148,163,184,.18);padding-bottom:12px">${bars}</div>
    <div style="margin-top:44px;padding:24px 26px;border-left:4px solid ${C.orange};background:linear-gradient(90deg,rgba(249,115,22,.10),transparent);border-radius:0 12px 12px 0">
      <div style="font-size:13px;font-weight:800;letter-spacing:2px;color:${C.orange2}">THE SPREAD</div>
      <div style="font-size:28px;font-weight:900;letter-spacing:-1px;margin-top:8px">Center share: 8.2% → 36.7%</div>
    </div>
  </div>
  ${foot()}`);
}

function reelExtremes() {
  const cards = [
    { t: F.Paris, label: 'GUARD-LED', color: C.orange2, stat: pct(F.Paris.share.guard), sub: `${p3(F.Paris.off.guard)} pts/poss · #1`, net: F.Paris.net, record: rec(F.Paris) },
    { t: F.Olympiacos, label: 'FORWARD-LED', color: C.sky, stat: pct(F.Olympiacos.share.forward), sub: `${p3(F.Olympiacos.off.forward)} pts/poss · #1`, net: F.Olympiacos.net, record: rec(F.Olympiacos) },
    { t: F.Besiktas, label: 'CENTER-LED', color: C.green, stat: pct(F.Besiktas.share.center), sub: `${p3(F.Besiktas.off.center)} pts/poss · #1`, net: F.Besiktas.net, record: rec(F.Besiktas) },
  ];
  return verticalShell(`${top('THREE SHAPES')}
  ${hero('THE EXTREMES', 'GUARDS. WINGS.<br>BIGS.', 'Three teams, three completely different sources of offense.')}
  <div class="body" style="justify-content:flex-start;padding-top:22px">
    ${cards.map((c) => `<div style="display:flex;align-items:center;gap:22px;padding:24px 24px;margin-bottom:16px;border:1px solid rgba(148,163,184,.13);border-radius:16px;background:linear-gradient(90deg,rgba(15,23,42,.66),rgba(11,18,32,.3))">
      <div style="width:8px;height:96px;border-radius:4px;background:${c.color}"></div>
      <div style="flex:1">
        <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${c.color}">${c.label}</div>
        <div style="font-size:30px;font-weight:900;letter-spacing:-.8px;margin-top:7px">${c.t.short}</div>
        <div style="font-size:12px;font-weight:700;color:${C.dim};margin-top:6px">${c.sub}</div>
      </div>
      <div style="text-align:right">
        <div style="font-size:48px;font-weight:900;letter-spacing:-2.4px;color:${c.color}">${c.stat}</div>
        <div style="font-size:10px;font-weight:800;letter-spacing:1.4px;color:${C.dim}">SHARE</div>
        <div style="font-size:15px;font-weight:800;color:${netColor(c.net)};margin-top:10px">${signed(c.net)} <span style="color:${C.dim};font-size:11px">· ${c.record}</span></div>
      </div>
    </div>`).join('')}
  </div>
  ${foot()}`);
}

function reelWinners() {
  const v = F.Valencia, z = F['Crvena Zvezda'], b = F.Besiktas;
  return verticalShell(`${top('THE KICKER')}
  ${hero('LOW CENTER USE · HIGH RETURNS', 'THE EXTREMES<br>DON\'T DECIDE.', 'Valencia and Crvena Zvezda barely score through centers — and own the two best center defenses in the league.')}
  <div class="body" style="justify-content:flex-start;padding-top:26px">
    ${[v, z].map((t, i) => `<div style="display:flex;align-items:center;gap:18px;padding:22px 24px;margin-bottom:14px;border:1px solid rgba(148,163,184,.13);border-radius:14px;background:rgba(15,23,42,.5)">
      <div style="font-size:11px;font-weight:900;color:${i === 0 ? C.green : C.sky};width:36px">#${t.rankDef.center}</div>
      <div style="flex:1"><div style="font-size:24px;font-weight:900">${t.short}</div><div style="font-size:11px;font-weight:700;color:${C.dim};margin-top:3px">${rec(t)} · CENTER DEFENSE</div></div>
      <div style="text-align:right"><div style="font-size:26px;font-weight:900;color:${C.text}">${pct(t.share.center)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">CENTER SHARE</div></div>
      <div style="width:70px;text-align:right;font-size:20px;font-weight:900;color:${C.green}">${signed(t.net, 1)}</div>
    </div>`).join('')}
    <div style="display:flex;align-items:center;gap:18px;padding:22px 24px;border:1px solid rgba(248,113,113,.22);border-radius:14px;background:rgba(127,29,29,.12)">
      <div style="font-size:11px;font-weight:900;color:${C.red};width:36px">#${b.rankDef.center}</div>
      <div style="flex:1"><div style="font-size:24px;font-weight:900">${b.short}</div><div style="font-size:11px;font-weight:700;color:${C.dim};margin-top:3px">${rec(b)} · CENTER DEFENSE</div></div>
      <div style="text-align:right"><div style="font-size:26px;font-weight:900;color:${C.text}">${pct(b.share.center)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">CENTER SHARE</div></div>
      <div style="width:70px;text-align:right;font-size:20px;font-weight:900;color:${C.red}">${signed(b.net, 1)}</div>
    </div>
    <div class="note" style="margin-top:24px;font-size:13px">The mix is identity. The defense of the position you neglect is the tell.</div>
  </div>
  ${foot()}`);
}

function reelMatrix() {
  return verticalShell(`${top('THE PERIMETER WALL')}
  ${hero('DEFENSIVE RANK BY POSITION', 'GUARDS? LOCKED.<br>WINGS? LOCKED.', 'Panathinaikos and Fenerbahce erase the perimeter.')}
  <div class="body" style="justify-content:flex-start;padding-top:16px">
    ${matrixCard(F.Panathinaikos)}
    <div style="height:14px"></div>
    ${matrixCard(F.Fenerbahce)}
    <div class="note" style="margin-top:18px;font-size:13px">Rank among 20 teams. 1 = fewest points allowed per possession at that position.</div>
  </div>
  ${foot()}`);
}

function reelLadder() {
  const rows = T.filter((t) => t.rankDef.center <= 5).concat([F.Panathinaikos, F.Fenerbahce, F.Baskonia]);
  return verticalShell(`${top('THE PAINT')}
  ${hero('CENTER DEFENSE · POINTS ALLOWED PER POSSESSION', 'THEN THERE\'S<br>THE 5.', 'The elite concede ~0.173. Panathinaikos and Fenerbahce concede ~0.22.')}
  <div class="body" style="justify-content:flex-start;padding-top:24px">
    ${centerLadder(rows, { w: 400, nameW: 208, fs: 19, barH: 28, gap: 12 })}
    <div class="note" style="margin-top:24px;font-size:12px">Green = top-5 center defense · red = bottom-3. Values are points allowed per possession.</div>
  </div>
  ${foot()}`);
}

function reelMath() {
  const lo = ((F.Panathinaikos.def.center - F['Crvena Zvezda'].def.center) * 75).toFixed(1);
  const hi = ((F.Fenerbahce.def.center - F['Crvena Zvezda'].def.center) * 75).toFixed(1);
  return verticalShell(`${top('THE MATH')}
  <div class="body" style="justify-content:center">
    <div class="kicker">WHY IT MATTERS</div>
    <div style="display:flex;align-items:flex-end;gap:14px;margin-top:20px">
      <div style="font-size:152px;font-weight:900;letter-spacing:-9px;line-height:.82;color:${C.orange2}">${lo}–${hi}</div>
      <div style="font-size:17px;font-weight:800;letter-spacing:2px;color:${C.muted};padding-bottom:20px">PTS / GAME</div>
    </div>
    <div style="font-size:23px;line-height:1.5;color:#e2e8f0;font-weight:600;margin-top:36px;max-width:860px">The gap between the league-best center defense and what PAO and Fener allow at the 5, applied to a 75-possession game.</div>
    <div style="display:flex;gap:14px;margin-top:36px">
      <div style="flex:1;padding:18px;border:1px solid rgba(52,211,153,.24);border-radius:12px;background:rgba(6,78,59,.16)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.green}">BEST</div><div style="font-size:30px;font-weight:900;margin-top:6px">0.173</div></div>
      <div style="flex:1;padding:18px;border:1px solid rgba(249,115,22,.24);border-radius:12px;background:rgba(124,45,18,.14)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">PAO</div><div style="font-size:30px;font-weight:900;margin-top:6px">0.217</div></div>
      <div style="flex:1;padding:18px;border:1px solid rgba(249,115,22,.24);border-radius:12px;background:rgba(124,45,18,.14)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">FENER</div><div style="font-size:30px;font-weight:900;margin-top:6px">0.220</div></div>
    </div>
  </div>
  ${foot()}`);
}

function reelParis() {
  return verticalShell(`${top('THE GUARD TRAP')}
  ${hero('PARIS BASKETBALL · 2026-27', 'THE BEST<br>GUARD OFFENSE<br>IN EUROPE.', '62.3% of Paris\'s offense comes from guards — the highest share in the league.')}
  <div class="body" style="justify-content:flex-start;padding-top:22px">
    <div style="display:flex;gap:14px">
      <div style="flex:1;padding:26px 22px;border:1px solid rgba(249,115,22,.22);border-radius:16px;background:rgba(124,45,18,.10)">
        <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">GUARD SHARE</div>
        <div style="font-size:58px;font-weight:900;letter-spacing:-3px;margin-top:8px">62.3%</div>
      </div>
      <div style="flex:1;padding:26px 22px;border:1px solid rgba(249,115,22,.22);border-radius:16px;background:rgba(124,45,18,.10)">
        <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">GUARD PTS / POSS</div>
        <div style="font-size:58px;font-weight:900;letter-spacing:-3px;margin-top:8px">0.707</div>
        <div style="font-size:9px;font-weight:800;color:${C.dim};margin-top:4px">#1 IN THE LEAGUE</div>
      </div>
    </div>
    <div style="margin-top:16px;display:flex;justify-content:space-between;padding:18px 22px;border:1px solid rgba(148,163,184,.13);border-radius:12px;background:rgba(15,23,42,.5)">
      <span style="font-size:12px;font-weight:700;color:${C.muted}">RECORD · NET</span><b style="font-size:16px;color:${C.text}">8-6 · <span style="color:${C.red}">−1.21</span></b>
    </div>
    <div class="note" style="margin-top:20px;font-size:13px">The offense is elite. The record is .500. Something is being given back.</div>
  </div>
  ${foot()}`);
}

function reelGuardTrapChart() {
  return verticalShell(`${top('THE OTHER END')}
  ${hero('GUARD SHARE VS GUARD DEFENSE', 'THE SAME<br>POSITION<br>HURTS THEM.', 'Paris allows 0.567 points per possession to guards — 18th in the league.')}
  <div class="body" style="justify-content:flex-start;padding-top:8px">
    ${guardQuadrant({ w: 900, h: 660 })}
    <div style="display:flex;gap:12px;margin-top:18px">
      <div style="flex:1;padding:16px 18px;border:1px solid rgba(248,113,113,.22);border-radius:12px;background:rgba(127,29,29,.12)"><div style="font-size:9px;font-weight:800;letter-spacing:1.6px;color:${C.red}">PARIS GUARD DEF</div><div style="font-size:24px;font-weight:900;margin-top:4px">0.567 · #18</div></div>
      <div style="flex:1;padding:16px 18px;border:1px solid rgba(148,163,184,.16);border-radius:12px;background:rgba(15,23,42,.5)"><div style="font-size:9px;font-weight:800;letter-spacing:1.6px;color:${C.dim}">LEAGUE AVG</div><div style="font-size:24px;font-weight:900;margin-top:4px">${p3(LG.def.guard)}</div></div>
    </div>
  </div>
  ${foot()}`);
}

function reelMirror() {
  const h = F['Hapoel Tel Aviv'], b = F.Baskonia;
  return verticalShell(`${top('THE MIRROR')}
  ${hero('TWO MORE EXTREMES', 'GUARD-HEAVY.<br>GUARD-EMPTY.', 'Hapoel builds the same way as Paris. Baskonia is the exact opposite.')}
  <div class="body" style="justify-content:flex-start;padding-top:24px">
    <div style="padding:26px 24px;margin-bottom:16px;border:1px solid rgba(56,189,248,.20);border-radius:16px;background:rgba(8,47,73,.14)">
      <div style="display:flex;justify-content:space-between;align-items:baseline"><div style="font-size:27px;font-weight:900">${h.short}</div><div style="font-size:14px;font-weight:800;color:${C.green}">${signed(h.net)} · ${rec(h)}</div></div>
      <div style="display:flex;gap:18px;margin-top:18px">
        <div><div style="font-size:40px;font-weight:900;color:${C.orange2}">${pct(h.share.guard)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD SHARE</div></div>
        <div><div style="font-size:40px;font-weight:900;color:${C.orange2}">0.686</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD PTS/POSS · #2</div></div>
        <div><div style="font-size:40px;font-weight:900;color:${C.red}">0.217</div><div style="font-size:9px;font-weight:800;color:${C.dim}">FORWARD PTS/POSS · #18</div></div>
      </div>
    </div>
    <div style="padding:26px 24px;border:1px solid rgba(248,113,113,.22);border-radius:16px;background:rgba(127,29,29,.10)">
      <div style="display:flex;justify-content:space-between;align-items:baseline"><div style="font-size:27px;font-weight:900">${b.short}</div><div style="font-size:14px;font-weight:800;color:${C.red}">${signed(b.net)} · ${rec(b)}</div></div>
      <div style="display:flex;gap:18px;margin-top:18px">
        <div><div style="font-size:40px;font-weight:900;color:${C.red}">${pct(b.share.guard)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD SHARE</div></div>
        <div><div style="font-size:40px;font-weight:900;color:${C.red}">0.243</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD PTS/POSS · #20</div></div>
        <div><div style="font-size:40px;font-weight:900;color:${C.sky}">57.8%</div><div style="font-size:9px;font-weight:800;color:${C.dim}">FORWARD SHARE · #1</div></div>
      </div>
    </div>
    <div class="note" style="margin-top:22px;font-size:13px">The same position can be a foundation or a void. The league has room for both.</div>
  </div>
  ${foot()}`);
}

/* ────────────────────────────── 9:16 scene system (final) ────────────────────────────── */

function vscene({ label, kicker, title, sub, main, band, ghost = '', titleSize = 96, topPad = 14 }) {
  return verticalShell(`${top(label)}
  <div class="body" style="justify-content:flex-start;padding-top:${topPad}px">
    ${ghost ? `<div style="position:absolute;right:-46px;bottom:150px;font-size:720px;font-weight:900;letter-spacing:-54px;line-height:.7;color:rgba(148,163,184,.035);pointer-events:none">${ghost}</div>` : ''}
    <div style="position:relative">
      <div class="kicker">${kicker}</div>
      <div style="font-size:${titleSize}px;line-height:.9;font-weight:900;letter-spacing:-5.4px;margin-top:18px">${title}</div>
      ${sub ? `<div style="font-size:20px;line-height:1.5;color:${C.muted};font-weight:500;margin-top:20px;max-width:900px">${sub}</div>` : ''}
    </div>
    <div style="flex:1;display:flex;flex-direction:column;justify-content:flex-start;padding:36px 0 8px">${main || ''}</div>
    ${band ? `<div style="padding-top:16px;border-top:1px solid rgba(148,163,184,.12)">${band}</div>` : ''}
  </div>${foot()}`);
}

function bandLine(label, value, note, color = C.orange2) {
  return `<div style="display:flex;align-items:center;justify-content:space-between;gap:20px">
    <div style="min-width:0">
      <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${color}">${label}</div>
      <div style="font-size:17px;line-height:1.4;font-weight:600;color:#cbd5e1;margin-top:6px">${note}</div>
    </div>
    <div style="font-size:44px;font-weight:900;letter-spacing:-2px;color:${color};white-space:nowrap">${value}</div>
  </div>`;
}

function miniStat(label, value, note, color) {
  return `<div style="flex:1;padding:22px 20px;border:1px solid rgba(148,163,184,.13);border-radius:14px;background:linear-gradient(180deg,rgba(15,23,42,.62),rgba(11,18,32,.32))">
    <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${color}">${label}</div>
    <div style="font-size:46px;font-weight:900;letter-spacing:-2.4px;line-height:1;margin-top:10px;color:${color}">${value}</div>
    <div style="font-size:11px;font-weight:700;color:${C.dim};margin-top:8px">${note}</div>
  </div>`;
}

function vBar() {
  return `<div>
    <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:12px">
      <div style="font-size:9px;font-weight:800;letter-spacing:2.2px;color:${C.dim}">LEAGUE-AVERAGE SHARE OF OFFENSE</div>
      <div style="font-size:9px;font-weight:800;letter-spacing:2.2px;color:${C.orange2}">RANGE: 8.2% → 36.7%</div>
    </div>
    <div style="display:flex;height:230px;border-radius:10px;overflow:hidden;border:1px solid rgba(148,163,184,.12)">
      ${['guard', 'forward', 'center'].map((k) => `<div style="width:${LG.share[k] * 100}%;height:100%;background:${POS[k]};display:flex;flex-direction:column;align-items:center;justify-content:center">
        <span style="font-size:44px;font-weight:900;letter-spacing:-2px;color:#071018">${(LG.share[k] * 100).toFixed(1)}%</span>
        <span style="font-size:10px;font-weight:800;letter-spacing:1.8px;color:rgba(7,16,24,.66);margin-top:4px">${POS_LABEL[k]}</span>
      </div>`).join('')}
    </div>
  </div>`;
}

function sceneHook1() {
  return vscene({
    label: 'THE POSITION MIX', ghost: '3',
    kicker: 'TEAM ADVANCED · 2026-27',
    title: 'THERE IS NO<br>WINNING<br>POSITION.',
    sub: '20 teams. 14 games. Three completely different ways to build an offense.',
    titleSize: 108,
    main: `<div style="margin-top:8px">${vBar()}</div>`,
    band: `<div style="display:flex;gap:12px">
      <div style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(148,163,184,.14);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">20 TEAMS</div>
      <div style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(148,163,184,.14);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">14 GAMES</div>
      <div style="flex:1;text-align:center;padding:14px 8px;border:1px solid rgba(249,115,22,.30);border-radius:10px;font-size:11px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">3 SHAPES</div>
    </div>`,
  });
}

function sceneLeague1() {
  const bars = ['guard', 'forward', 'center'].map((k) => `<div style="flex:1;text-align:center">
    <div style="font-size:112px;font-weight:900;letter-spacing:-5px;line-height:1;color:${POS[k]}">${(LG.share[k] * 100).toFixed(1)}<span style="font-size:36px;letter-spacing:-1px">%</span></div>
    <div style="font-size:9px;font-weight:800;letter-spacing:2.2px;color:${C.dim};margin-top:10px">${POS_LABEL[k]}</div>
    <div style="height:390px;display:flex;align-items:flex-end;justify-content:center;margin-top:18px">
      <div style="width:112px;height:${LG.share[k] * 700}px;background:${POS[k]};border-radius:6px 6px 0 0;opacity:.92"></div>
    </div>
  </div>`).join('');
  return vscene({
    label: 'THE LEAGUE MAP', ghost: '46',
    kicker: 'LEAGUE AVERAGES · 2026-27',
    title: '46 / 35 / 19.',
    sub: 'League-average share of offense: guards, forwards, centers.',
    main: `<div style="display:flex;gap:20px;align-items:flex-end;border-bottom:1px solid rgba(148,163,184,.18);padding-bottom:14px">${bars}</div>`,
    band: bandLine('THE SPREAD', '8.2% → 36.7%', 'The center share range across 20 teams.'),
  });
}

function sceneShapes1() {
  const cards = [
    { t: F.Paris, label: 'GUARD-LED', color: C.orange2, stat: pct(F.Paris.share.guard), sub: '0.707 pts/poss · #1' },
    { t: F.Olympiacos, label: 'FORWARD-LED', color: C.sky, stat: pct(F.Olympiacos.share.forward), sub: '0.661 pts/poss · #1' },
    { t: F.Besiktas, label: 'CENTER-LED', color: C.green, stat: pct(F.Besiktas.share.center), sub: '0.411 pts/poss · #1' },
  ];
  return vscene({
    label: 'THREE SHAPES', ghost: '3',
    kicker: 'THE EXTREMES',
    title: 'GUARDS. WINGS.<br>BIGS.',
    sub: 'Three teams, three completely different sources of offense.',
    main: `<div style="display:flex;flex-direction:column;gap:16px">
      ${cards.map((c) => `<div style="display:flex;align-items:center;gap:20px;padding:38px 26px;border:1px solid rgba(148,163,184,.13);border-radius:16px;background:linear-gradient(90deg,rgba(15,23,42,.68),rgba(11,18,32,.3))">
        <div style="width:8px;height:150px;border-radius:4px;background:${c.color}"></div>
        <div style="flex:1">
          <div style="font-size:9px;font-weight:800;letter-spacing:2px;color:${c.color}">${c.label}</div>
          <div style="font-size:36px;font-weight:900;letter-spacing:-.8px;margin-top:7px">${c.t.short}</div>
          <div style="font-size:13px;font-weight:700;color:${C.dim};margin-top:6px">${c.sub} · ${rec(c.t)}</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:72px;font-weight:900;letter-spacing:-4px;color:${c.color}">${c.stat}</div>
          <div style="font-size:10px;font-weight:800;letter-spacing:1.4px;color:${C.dim}">SHARE</div>
          <div style="font-size:19px;font-weight:800;color:${netColor(c.t.net)};margin-top:10px">${signed(c.t.net)} NET</div>
        </div>
      </div>`).join('')}
    </div>`,
    band: bandLine('THE COMMON THREAD', 'ALL #1', 'Each leads the league in scoring at its own position group.', C.sky),
  });
}

function sceneWinners1() {
  const v = F.Valencia, z = F['Crvena Zvezda'], b = F.Besiktas;
  const row = (t, color, bad) => `<div style="display:flex;align-items:center;gap:18px;padding:34px 26px;border:1px solid ${bad ? 'rgba(248,113,113,.22)' : 'rgba(148,163,184,.13)'};border-radius:14px;background:${bad ? 'rgba(127,29,29,.12)' : 'rgba(15,23,42,.52)'}">
    <div style="font-size:12px;font-weight:900;color:${color};width:40px">#${t.rankDef.center}</div>
    <div style="flex:1"><div style="font-size:31px;font-weight:900">${t.short}</div><div style="font-size:12px;font-weight:700;color:${C.dim};margin-top:3px">${rec(t)} · CENTER DEFENSE</div></div>
    <div style="text-align:right"><div style="font-size:40px;font-weight:900;color:${C.text}">${pct(t.share.center)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">CENTER SHARE</div></div>
    <div style="width:90px;text-align:right;font-size:26px;font-weight:900;color:${netColor(t.net)}">${signed(t.net, 1)}</div>
  </div>`;
  return vscene({
    label: 'THE KICKER', ghost: '8',
    kicker: 'LOW CENTER USE · HIGH RETURNS',
    title: 'THE EXTREMES<br>DON\'T DECIDE.',
    sub: 'Valencia and Crvena Zvezda barely score through centers — and own the two best center defenses in the league.',
    main: `<div style="display:flex;flex-direction:column;gap:14px">${row(v, C.green)}${row(z, C.sky)}${row(b, C.red, true)}</div>`,
    band: bandLine('THE PATTERN', '+5.45 / +3.64', 'Low center use plus elite center defense. The high-use outlier is 6-8.', C.green),
  });
}

function sceneEnd1() {
  return vscene({
    label: 'THE FINAL READ', ghost: 'r',
    kicker: 'WHAT THE DATA SAYS',
    title: 'THE MIX IS<br>IDENTITY.<br>NOT DESTINY.',
    sub: 'Center scoring share has essentially no relationship with net rating. What travels is the defense of the position you choose to ignore.',
    main: `<div>
      <div style="display:flex;align-items:flex-end;gap:20px">
        <div style="font-size:170px;font-weight:900;letter-spacing:-10px;line-height:.8;color:${C.orange2}">−0.14</div>
        <div style="padding-bottom:20px"><div style="font-size:11px;font-weight:800;letter-spacing:2px;color:${C.dim}">CORRELATION</div><div style="font-size:15px;font-weight:700;color:${C.muted};margin-top:6px">center share vs net rating</div></div>
      </div>
      <div style="display:flex;gap:12px;margin-top:34px">
        ${miniStat('CENTER RANGE', '8.2–36.7%', 'across 20 teams', C.green)}
        ${miniStat('BEST NET', '+12.10', 'Olympiacos, 11-3', C.orange2)}
        ${miniStat('WORST NET', '−14.36', 'Baskonia, 2-12', C.red)}
      </div>
    </div>`,
    band: `<div style="display:flex;align-items:center;gap:14px">${LOGO}<div><div style="font-size:15px;font-weight:900;letter-spacing:1.8px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:5px">TEAM ADVANCED · 2026-27 · 14 GAMES</div></div></div>`,
  });
}

function sceneHook2() {
  return vscene({
    label: 'THE MATCHUP', ghost: '13',
    kicker: 'DEFENSIVE RANK BY POSITION',
    title: 'THE BEST<br>DEFENSES<br>HAVE A HOLE.',
    sub: 'Panathinaikos and Fenerbahce lock down guards and wings. At center, they rank 13th and 14th.',
    titleSize: 106,
    main: `<div style="display:flex;flex-direction:column;gap:14px">
      ${[F.Panathinaikos, F.Fenerbahce].map((t) => `<div style="display:flex;align-items:center;gap:14px;padding:18px 20px;border:1px solid rgba(148,163,184,.13);border-radius:14px;background:rgba(15,23,42,.5)">
        <div style="width:180px;font-size:22px;font-weight:900">${t.short}</div>
        ${['guard', 'forward', 'center'].map((k) => `<div style="flex:1;text-align:center;padding:10px 6px;border-radius:8px;background:${k === 'center' ? 'rgba(248,113,113,.12)' : 'rgba(52,211,153,.10)'}">
          <div style="font-size:8px;font-weight:800;letter-spacing:1.4px;color:${POS[k]}">${POS_LABEL[k]}</div>
          <div style="font-size:30px;font-weight:900;line-height:1;margin-top:4px;color:${k === 'center' ? C.red : C.green}">#${t.rankDef[k]}</div>
        </div>`).join('')}
      </div>`).join('')}
    </div>`,
    band: bandLine('THE HOLE', '#13 / #14', 'PAO and Fener vs centers. They are 1-2 against guards.', C.red),
  });
}

function sceneMatrix2() {
  return vscene({
    label: 'THE PERIMETER WALL', ghost: '5',
    kicker: 'DEFENSIVE RANK BY POSITION',
    title: 'GUARDS? LOCKED.<br>WINGS? LOCKED.',
    sub: 'The two best defensive teams by DRtg are built to erase the perimeter.',
    main: `<div style="display:flex;flex-direction:column;gap:16px">${matrixCard(F.Panathinaikos)}${matrixCard(F.Fenerbahce)}</div>`,
    band: bandLine('THE ONLY DOOR', '#13 / #14', 'At center, both fall outside the top 12.', C.orange2),
  });
}

function sceneLadder2() {
  const rows = T.filter((t) => t.rankDef.center <= 5).concat([F.Panathinaikos, F.Fenerbahce, F.Baskonia]);
  return vscene({
    label: 'THE PAINT', ghost: '5',
    kicker: 'CENTER DEFENSE · POINTS ALLOWED PER POSSESSION',
    title: 'THEN THERE\'S<br>THE 5.',
    sub: 'The elite concede ~0.173. Panathinaikos and Fenerbahce concede ~0.22.',
    titleSize: 100,
    main: `<div style="padding:18px 0 4px">${centerLadder(rows, { w: 440, nameW: 200, fs: 20, barH: 30, gap: 12 })}</div>`,
    band: bandLine('THE GAP', '0.044–0.048', 'Points per possession vs the league-best center defense.', C.orange2),
  });
}

function sceneMath2() {
  const lo = ((F.Panathinaikos.def.center - F['Crvena Zvezda'].def.center) * 75).toFixed(1);
  const hi = ((F.Fenerbahce.def.center - F['Crvena Zvezda'].def.center) * 75).toFixed(1);
  return vscene({
    label: 'THE MATH', ghost: '75',
    kicker: 'WHY IT MATTERS',
    title: `${lo}–${hi}<br>PTS / GAME.`,
    sub: 'The gap between the league-best center defense and what PAO and Fener allow at the 5, applied to a 75-possession game.',
    titleSize: 108,
    main: `<div>
      <div style="display:flex;gap:14px">
        <div style="flex:1;padding:22px;border:1px solid rgba(52,211,153,.26);border-radius:12px;background:rgba(6,78,59,.16)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.green}">BEST · CRVENA</div><div style="font-size:40px;font-weight:900;margin-top:6px">0.173</div></div>
        <div style="flex:1;padding:22px;border:1px solid rgba(249,115,22,.26);border-radius:12px;background:rgba(124,45,18,.14)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">PANATHINAIKOS</div><div style="font-size:40px;font-weight:900;margin-top:6px">0.217</div></div>
        <div style="flex:1;padding:22px;border:1px solid rgba(249,115,22,.26);border-radius:12px;background:rgba(124,45,18,.14)"><div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">FENERBAHCE</div><div style="font-size:40px;font-weight:900;margin-top:6px">0.220</div></div>
      </div>
      <div style="margin-top:22px;padding:18px 22px;border-left:4px solid ${C.orange};background:linear-gradient(90deg,rgba(249,115,22,.10),transparent);border-radius:0 10px 10px 0;font-size:17px;line-height:1.45;font-weight:600;color:#e2e8f0">
        That is roughly one made three per game — conceded at the one position the elite defenses do not lock down.
      </div>
    </div>`,
    band: bandLine('THE ASSUMPTION', '~75 POSS', 'Average possessions per team per game in this sample.', C.dim),
  });
}

function sceneEnd2() {
  return vscene({
    label: 'THE BLUEPRINT', ghost: '5',
    kicker: 'MATCHUP EDGE',
    title: 'ATTACK<br>THE FIVE.',
    sub: 'You are not going to beat Panathinaikos or Fenerbahce on the perimeter. If you have a scoring big, make them defend the rim.',
    titleSize: 112,
    main: `<div>
      <div style="display:flex;align-items:flex-end;gap:20px">
        <div style="font-size:150px;font-weight:900;letter-spacing:-8px;line-height:.8;color:${C.orange2}">3.3–3.6</div>
        <div style="padding-bottom:18px"><div style="font-size:11px;font-weight:800;letter-spacing:2px;color:${C.dim}">POINTS PER GAME</div><div style="font-size:15px;font-weight:700;color:${C.muted};margin-top:6px">the edge at the 5</div></div>
      </div>
      <div style="display:flex;gap:12px;margin-top:34px">
        ${miniStat('CRVENA', '0.173', 'best center defense', C.green)}
        ${miniStat('PANATHINAIKOS', '0.217', '13th at the 5', C.orange2)}
        ${miniStat('FENERBAHCE', '0.220', '14th at the 5', C.orange2)}
      </div>
    </div>`,
    band: `<div style="display:flex;align-items:center;gap:14px">${LOGO}<div><div style="font-size:15px;font-weight:900;letter-spacing:1.8px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:5px">TEAM ADVANCED · 2026-27 · 14 GAMES</div></div></div>`,
  });
}

function sceneHook3() {
  return vscene({
    label: 'THE GUARD TRAP', ghost: '62',
    kicker: 'PARIS BASKETBALL · 2026-27',
    title: 'THE BEST<br>GUARD OFFENSE<br>IN EUROPE.',
    sub: '62.3% of Paris’s offense comes from guards — the highest share in the league.',
    titleSize: 106,
    main: `<div style="display:flex;gap:14px">
      ${miniStat('GUARD SHARE', '62.3%', 'league high', C.orange2)}
      ${miniStat('GUARD PTS / POSS', '0.707', '#1 in the league', C.orange2)}
      ${miniStat('RECORD · NET', '8-6', '−1.21 net rating', C.red)}
    </div>`,
    band: bandLine('THE QUESTION', 'ELITE?', 'If the offense is this good, why is the record .500?', C.orange2),
  });
}

function sceneParis3() {
  return vscene({
    label: 'THE NUMBERS', ghost: '62',
    kicker: 'PARIS BASKETBALL · 2026-27',
    title: '62.3% OF THEIR<br>OFFENSE COMES<br>FROM GUARDS.',
    sub: 'The highest guard share in the league — and the most efficient guard scoring.',
    titleSize: 88,
    main: `<div>
      <div style="display:flex;gap:14px">
        <div style="flex:1;padding:28px 24px;border:1px solid rgba(249,115,22,.24);border-radius:16px;background:rgba(124,45,18,.10)">
          <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">GUARD SHARE</div>
          <div style="font-size:72px;font-weight:900;letter-spacing:-4px;margin-top:8px">62.3%</div>
        </div>
        <div style="flex:1;padding:28px 24px;border:1px solid rgba(249,115,22,.24);border-radius:16px;background:rgba(124,45,18,.10)">
          <div style="font-size:9px;font-weight:800;letter-spacing:1.8px;color:${C.orange2}">GUARD PTS / POSS</div>
          <div style="font-size:72px;font-weight:900;letter-spacing:-4px;margin-top:8px">0.707</div>
          <div style="font-size:9px;font-weight:800;color:${C.dim};margin-top:6px">#1 IN THE LEAGUE</div>
        </div>
      </div>
      <div style="margin-top:16px;display:flex;justify-content:space-between;padding:20px 24px;border:1px solid rgba(148,163,184,.13);border-radius:12px;background:rgba(15,23,42,.5)">
        <span style="font-size:12px;font-weight:700;color:${C.muted}">RECORD · NET RATING</span><b style="font-size:18px;color:${C.text}">8-6 · <span style="color:${C.red}">−1.21</span></b>
      </div>
    </div>`,
    band: bandLine('THE PROBLEM', '.500', 'The offense is elite. The record is not.', C.red),
  });
}

function sceneChart3() {
  return vscene({
    label: 'THE OTHER END', ghost: '18',
    kicker: 'GUARD SHARE VS GUARD DEFENSE',
    title: 'THE SAME<br>POSITION<br>HURTS THEM.',
    sub: 'Paris allows 0.567 points per possession to guards — 18th in the league.',
    titleSize: 100,
    main: `<div>
      ${guardQuadrant({ w: 900, h: 690 })}
      <div style="display:flex;gap:12px;margin-top:14px">
        <div style="flex:1;padding:18px 20px;border:1px solid rgba(248,113,113,.24);border-radius:12px;background:rgba(127,29,29,.12)"><div style="font-size:9px;font-weight:800;letter-spacing:1.6px;color:${C.red}">PARIS GUARD DEFENSE</div><div style="font-size:30px;font-weight:900;margin-top:4px">0.567 · #18</div></div>
        <div style="flex:1;padding:18px 20px;border:1px solid rgba(148,163,184,.16);border-radius:12px;background:rgba(15,23,42,.5)"><div style="font-size:9px;font-weight:800;letter-spacing:1.6px;color:${C.dim}">LEAGUE AVERAGE</div><div style="font-size:30px;font-weight:900;margin-top:4px">${p3(LG.def.guard)}</div></div>
      </div>
    </div>`,
    band: bandLine('THE COST', '−1.21', 'Paris gives back at the top what it creates at the top.', C.red),
  });
}

function sceneMirror3() {
  const h = F['Hapoel Tel Aviv'], b = F.Baskonia;
  return vscene({
    label: 'THE MIRROR', ghost: '59',
    kicker: 'TWO MORE EXTREMES',
    title: 'GUARD-HEAVY.<br>GUARD-EMPTY.',
    sub: 'Hapoel builds the same way as Paris. Baskonia is the exact opposite.',
    main: `<div style="display:flex;flex-direction:column;gap:16px">
      <div style="padding:26px 24px;border:1px solid rgba(56,189,248,.20);border-radius:16px;background:rgba(8,47,73,.14)">
        <div style="display:flex;justify-content:space-between;align-items:baseline"><div style="font-size:30px;font-weight:900">${h.short}</div><div style="font-size:16px;font-weight:800;color:${C.green}">${signed(h.net)} · ${rec(h)}</div></div>
        <div style="display:flex;gap:22px;margin-top:18px">
          <div><div style="font-size:46px;font-weight:900;color:${C.orange2}">${pct(h.share.guard)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD SHARE</div></div>
          <div><div style="font-size:46px;font-weight:900;color:${C.orange2}">0.686</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD PTS/POSS · #2</div></div>
          <div><div style="font-size:46px;font-weight:900;color:${C.red}">0.217</div><div style="font-size:9px;font-weight:800;color:${C.dim}">FORWARD PTS/POSS · #18</div></div>
        </div>
      </div>
      <div style="padding:26px 24px;border:1px solid rgba(248,113,113,.22);border-radius:16px;background:rgba(127,29,29,.10)">
        <div style="display:flex;justify-content:space-between;align-items:baseline"><div style="font-size:30px;font-weight:900">${b.short}</div><div style="font-size:16px;font-weight:800;color:${C.red}">${signed(b.net)} · ${rec(b)}</div></div>
        <div style="display:flex;gap:22px;margin-top:18px">
          <div><div style="font-size:46px;font-weight:900;color:${C.red}">${pct(b.share.guard)}</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD SHARE</div></div>
          <div><div style="font-size:46px;font-weight:900;color:${C.red}">0.243</div><div style="font-size:9px;font-weight:800;color:${C.dim}">GUARD PTS/POSS · #20</div></div>
          <div><div style="font-size:46px;font-weight:900;color:${C.sky}">57.8%</div><div style="font-size:9px;font-weight:800;color:${C.dim}">FORWARD SHARE · #1</div></div>
        </div>
      </div>
    </div>`,
    band: bandLine('THE READ', 'IDENTITY', 'The same position can be a foundation or a void. The league has room for both.', C.sky),
  });
}

function sceneEnd3() {
  return vscene({
    label: 'THE FINAL READ', ghost: '62',
    kicker: 'BALANCE IS THE EDGE',
    title: 'THE SAME<br>POSITION<br>CAN WIN OR LOSE.',
    sub: 'Paris and Hapoel build everything through guards. Baskonia has the league’s lowest guard share — and the worst record. Identity is not the problem.',
    titleSize: 94,
    main: `<div>
      <div style="display:flex;align-items:flex-end;gap:18px">
        <div style="font-size:132px;font-weight:900;letter-spacing:-7px;line-height:.8;color:${C.orange2}">62.3%</div>
        <div style="padding-bottom:16px"><div style="font-size:11px;font-weight:800;letter-spacing:2px;color:${C.dim}">PARIS GUARD SHARE</div><div style="font-size:15px;font-weight:700;color:${C.muted};margin-top:6px">vs 23.5% for Baskonia</div></div>
      </div>
      <div style="display:flex;gap:12px;margin-top:32px">
        ${miniStat('PARIS', '62.3%', 'guards · −1.21 net', C.orange2)}
        ${miniStat('HAPOEL', '59.1%', 'guards · +2.06 net', C.sky)}
        ${miniStat('BASKONIA', '23.5%', 'guards · −14.36 net', C.red)}
      </div>
    </div>`,
    band: `<div style="display:flex;align-items:center;gap:14px">${LOGO}<div><div style="font-size:15px;font-weight:900;letter-spacing:1.8px">CATCH &amp; STATS</div><div style="font-size:10px;font-weight:700;letter-spacing:1.6px;color:${C.dim};margin-top:5px">TEAM ADVANCED · 2026-27 · 14 GAMES</div></div></div>`,
  });
}

/* ────────────────────────────── animation page ────────────────────────────── */

function animPage() {
  const rows = T.map((t) => ({ ...t }));
  return verticalShell(`${top('ANIMATED · POSITION MIX')}
  <div class="hero"><div class="kicker">2026-27 · SORTED BY NET RATING</div>
  <div class="h1 sm" style="font-size:58px">WHERE THE<br>OFFENSE LIVES.</div></div>
  <div style="display:flex;justify-content:flex-end;align-items:center;gap:22px;margin-top:8px;position:relative;z-index:2;font-size:10px;font-weight:800;letter-spacing:1.8px;color:${C.muted}">
    <span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${POS.guard};margin-right:7px;vertical-align:middle"></i>GUARDS</span>
    <span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${POS.forward};margin-right:7px;vertical-align:middle"></i>FORWARDS</span>
    <span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${POS.center};margin-right:7px;vertical-align:middle"></i>CENTERS</span>
  </div>
  <div class="body" id="stage" style="justify-content:flex-start;padding-top:12px"></div>
  <div class="foot"><span>2026-27 · ${LG.gp} GAMES</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>NET = ORTG − DRtg</span></div>
  <script>
  window.ANIM_ROWS = ${JSON.stringify(rows.map((t) => ({ short: t.short, rank: t.rank, share: t.share, net: t.net })))};
  const POS = ${JSON.stringify(POS)};
  window.setFrame = function(p) {
    const rows = window.ANIM_ROWS;
    const stage = document.getElementById('stage');
    const n = rows.length;
    const intro = 0.16;
    const rowDelay = 0.016;
    let html = '<div style="display:flex;flex-direction:column;gap:2px">';
    for (let i = 0; i < n; i++) {
      const t = rows[i];
      const local = Math.max(0, Math.min(1, (p - i * rowDelay - intro) / 0.28));
      const ease = 1 - Math.pow(1 - local, 3);
      const shares = { guard: t.share.guard * ease, forward: t.share.forward * ease, center: t.share.center * ease };
      const segs = ['guard','forward','center'].map(k => {
        const w = shares[k] * 640;
        return '<div style="width:' + w + 'px;height:100%;background:' + POS[k] + ';display:flex;align-items:center;justify-content:center">' + (w > 62 ? '<span style="font-size:11px;font-weight:800;color:#071018">' + (shares[k]*100).toFixed(1) + '</span>' : '') + '</div>';
      }).join('');
      html += '<div style="display:flex;align-items:center;height:62px;gap:14px;opacity:' + (0.25 + 0.75*ease) + '">'
        + '<span style="width:30px;text-align:right;font-size:15px;font-weight:800;color:#334155">' + t.rank + '</span>'
        + '<span style="width:220px;font-size:19px;font-weight:700;color:' + (t.rank <= 4 ? '#f8fafc' : '#cbd5e1') + '">' + t.short + '</span>'
        + '<div style="width:640px;height:24px;display:flex;border-radius:3px;overflow:hidden;background:rgba(148,163,184,.07)">' + segs + '</div>'
        + '<span style="width:80px;text-align:right;font-size:17px;font-weight:900;color:' + (t.net >= 0 ? '#34d399' : '#f87171') + '">' + (t.net>0?'+':'') + t.net.toFixed(1) + '</span>'
        + '</div>';
    }
    html += '</div>';
    stage.innerHTML = html;
  };
  window.setFrame(1);
  </script>`);
}

module.exports = {
  DATA, T, F, LG, CORR, C, POS,
  positionMix, netLadderGraphic, centerScatterGraphic, defHeatmapGraphic,
  guardTrapGraphic, centerParadoxCard, eliteHoleCard, leagueAveragesGraphic,
  slideHookA, slideLeagueA, slideScatterA, slideCasesA, slideTakeawayA,
  slideHookB, slideMatrixB, slideCenterLadderB, slideMathB, slideTakeawayB,
  reelHook, reelEnd, reelLeagueBars, reelExtremes, reelWinners, reelMatrix,
  reelLadder, reelMath, reelParis, reelGuardTrapChart, reelMirror,
  sceneHook1, sceneLeague1, sceneShapes1, sceneWinners1, sceneEnd1,
  sceneHook2, sceneMatrix2, sceneLadder2, sceneMath2, sceneEnd2,
  sceneHook3, sceneParis3, sceneChart3, sceneMirror3, sceneEnd3,
  animPage,
};
