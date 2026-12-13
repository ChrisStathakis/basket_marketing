/* Derby BARS v2 — same design/animation system as player_reel3.js.
 * 2 rows (PAO/OSFP), 23 stats morph, hook + end. 1080x1920, 30fps, silent.
 * Data: catchandstats.com API 15GP snapshot 2026-12-07 (hardcoded, verified).
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');

(async () => {
const ROOT = path.join(__dirname, '..', '..', '..');
const OUT = path.join(ROOT, 'data', 'videos', 'reels', 'derby_bars_9x16.mp4');
const TXT = path.join(ROOT, 'data', 'videos', 'reels', 'derby_bars_9x16.txt');
const TMP = path.join(__dirname, 'tmp', 'derby_bars_v2');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const W = 1080, H = 1920, FPS = 30;
const SEG = 1.6;
const STATS = [
  { label: 'RECORD', sub: 'wins minus losses after 15', unit: '', pao: 11, osfp: 12, max: 15, dec: 0, fmt: (v) => String(Math.round(v)), lower: false, note: '12-3 vs 11-4' },
  { label: 'POINTS', sub: 'points per game', unit: 'PPG', pao: 85.7, osfp: 90.9, max: 95, dec: 1, lower: false },
  { label: 'POINTS ALLOWED', sub: 'lower wins', unit: 'PPG', pao: 78.3, osfp: 81.3, max: 85, dec: 1, lower: true },
  { label: 'MARGIN', sub: 'points per game', unit: 'PPG', pao: 7.5, osfp: 9.6, max: 10, dec: 1, lower: false },
  { label: 'REBOUNDS', sub: 'per game', unit: 'RPG', pao: 33.1, osfp: 32.6, max: 35, dec: 1, lower: false },
  { label: 'OFF. REBOUNDS', sub: 'per game', unit: 'RPG', pao: 9.4, osfp: 10.4, max: 11, dec: 1, lower: false },
  { label: 'ASSISTS', sub: 'per game', unit: 'APG', pao: 18.3, osfp: 21.0, max: 22, dec: 1, lower: false },
  { label: 'STEALS', sub: 'per game', unit: 'SPG', pao: 6.8, osfp: 7.5, max: 8, dec: 1, lower: false },
  { label: 'TURNOVERS', sub: 'lower wins', unit: 'TOPG', pao: 12.7, osfp: 11.9, max: 13.5, dec: 1, lower: true },
  { label: 'BLOCKS', sub: 'per game', unit: 'BPG', pao: 3.3, osfp: 2.5, max: 3.5, dec: 1, lower: false },
  { label: 'FIELD GOALS', sub: 'all shots', unit: '%', pao: 47.5, osfp: 50.2, max: 52, dec: 1, lower: false },
  { label: '2-POINTERS', sub: 'inside the arc', unit: '%', pao: 56.3, osfp: 60.6, max: 63, dec: 1, lower: false },
  { label: '3-POINTERS', sub: 'beyond the arc', unit: '%', pao: 35.7, osfp: 34.6, max: 38, dec: 1, lower: false },
  { label: 'FREE THROWS', sub: 'almost even', unit: '%', pao: 74.4, osfp: 75.4, max: 78, dec: 1, lower: false },
  { label: 'TRUE SHOOTING', sub: 'all-in scoring', unit: '%', pao: 59.2, osfp: 60.4, max: 63, dec: 1, lower: false },
  { label: 'EFFECTIVE FG', sub: 'FG adjusted for threes', unit: '%', pao: 55.2, osfp: 57.0, max: 60, dec: 1, lower: false },
  { label: 'TURNOVER RATE', sub: 'lower wins', unit: '%', pao: 16.7, osfp: 15.6, max: 18, dec: 1, lower: true },
  { label: 'OFF. REB %', sub: 'share of own misses', unit: '%', pao: 31.3, osfp: 33.7, max: 36, dec: 1, lower: false },
  { label: 'FT RATE', sub: 'FTA / FGA', unit: '%', pao: 36.3, osfp: 30.5, max: 38, dec: 1, lower: false },
  { label: '3-POINT RATE', sub: '3PA / FGA', unit: '%', pao: 42.8, osfp: 40.1, max: 45, dec: 1, lower: false },
  { label: 'POINTS / POSS', sub: 'per possession', unit: '', pao: 1.132, osfp: 1.185, max: 1.25, dec: 3, lower: false },
  { label: 'PACE', sub: 'possessions - almost even', unit: '', pao: 75.2, osfp: 74.8, max: 78, dec: 1, lower: false },
  { label: 'ASSIST / TO', sub: 'ball control', unit: '', pao: 1.45, osfp: 1.76, max: 1.9, dec: 2, lower: false },
];
const DUR = { hook: 2.0, morph: STATS.length * SEG, end: 2.4 };
const XF = 0.6;
const TOTAL = DUR.hook + DUR.morph + DUR.end;
fs.mkdirSync(TMP, { recursive: true });

const core = { bg: '#060a12', orange: '#f97316', orange2: '#fb923c', green: '#34d399', gold: '#fbbf24', text: '#f8fafc', muted: '#94a3b8', dim: '#64748b' };
const LOGO = `<svg viewBox="0 0 64 64" width="46" height="46" aria-hidden="true"><defs><linearGradient id="csg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#ea580c"/></linearGradient></defs><rect x="2" y="2" width="60" height="60" rx="14" fill="url(#csg)"/><circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="2.5"/><path d="M12 32 H52 M32 12 V52 M18 18 Q32 32 18 46 M46 18 Q32 32 46 46" fill="none" stroke="#fff" stroke-width="2"/><rect x="38" y="38" width="14" height="14" rx="3" fill="#0f172a"/><rect x="41" y="44" width="2.5" height="6" rx="1" fill="#fff"/><rect x="45.5" y="41" width="2.5" height="9" rx="1" fill="#fff"/></svg>`;
const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden;background:${core.bg};color:${core.text};font-family:'Inter','Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
.page{position:relative;width:${W}px;height:${H}px;padding:56px 60px 44px;background:radial-gradient(900px 600px at 88% -10%,rgba(249,115,22,.13),transparent 62%),radial-gradient(700px 500px at -10% 110%,rgba(56,189,248,.08),transparent 60%),linear-gradient(165deg,#0a101c 0%,#060a12 48%,#080d16 100%)}
.page:before{content:'';position:absolute;inset:0;pointer-events:none;background-image:linear-gradient(rgba(148,163,184,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.045) 1px,transparent 1px);background-size:72px 72px;-webkit-mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%);mask-image:radial-gradient(circle at 52% 38%,#000 10%,transparent 78%)}
.top{position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:14px}
.word{font-size:16px;font-weight:900;letter-spacing:2.2px;line-height:1}
.tag{font-size:8px;font-weight:700;letter-spacing:2.6px;color:${core.dim};margin-top:7px}
.season{text-align:right}.season .a{font-size:11px;font-weight:800;letter-spacing:2.6px;color:${core.orange2}}.season .b{font-size:9px;font-weight:700;letter-spacing:2px;color:${core.dim};margin-top:6px}
.rule{position:relative;z-index:2;height:1px;background:linear-gradient(90deg,rgba(148,163,184,.28),rgba(148,163,184,.04));margin:18px 0 0}
.titleBlock{position:absolute;left:60px;right:60px;top:150px;z-index:3;height:210px}
.kicker{font-size:11px;font-weight:800;letter-spacing:3.4px;color:${core.orange2}}
.h1{font-size:72px;line-height:.94;font-weight:900;letter-spacing:-3px;margin-top:12px}
.sub{font-size:16px;line-height:1.45;color:${core.muted};font-weight:500;margin-top:10px}
.axis{position:absolute;left:60px;right:60px;top:360px;z-index:3;display:flex;justify-content:space-between;font-size:9px;font-weight:800;letter-spacing:1.8px;color:${core.dim}}
.chart{position:absolute;left:60px;right:60px;top:410px;height:300px;z-index:2}
.row{position:absolute;left:0;right:0;height:110px;display:flex;align-items:center;gap:14px}
.rank{width:44px;text-align:right;font-size:16px;font-weight:800;color:${core.orange2};font-variant-numeric:tabular-nums}
.who{width:300px;min-width:0}.name{font-size:24px;font-weight:800;letter-spacing:-.2px;white-space:nowrap;color:#cbd5e1}.team{font-size:11px;font-weight:600;color:${core.dim};margin-top:4px}
.track{flex:1;height:30px;background:rgba(148,163,184,.10);border-radius:4px;overflow:hidden;position:relative}
.fill{height:100%;width:0;border-radius:4px}
.val{width:170px;text-align:right;font-size:40px;font-weight:900;letter-spacing:-1px;white-space:nowrap;font-variant-numeric:tabular-nums}
.delta{position:absolute;left:60px;right:60px;top:760px;z-index:3;display:flex;gap:12px}
.dcard{flex:1;padding:20px 18px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.dname{font-size:10px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}.dval{font-size:34px;font-weight:900;letter-spacing:-1px;margin-top:8px}.dmeta{font-size:11px;font-weight:700;color:${core.dim};margin-top:4px}
.insight{position:absolute;left:60px;right:60px;top:1050px;z-index:3;padding:26px 28px;border:1px solid rgba(148,163,184,.14);border-radius:14px;background:rgba(15,23,42,.55);border-left:6px solid ${core.orange}}
.insight .t{font-size:26px;font-weight:900}.insight .s{font-size:16px;color:${core.muted};margin-top:8px;line-height:1.5}
.count{position:absolute;left:60px;right:60px;top:1400px;z-index:3;text-align:center;font-size:12px;font-weight:800;letter-spacing:3px;color:${core.dim}}
.foot{position:absolute;left:60px;right:60px;bottom:44px;z-index:3;display:flex;justify-content:space-between;font-size:9px;font-weight:700;letter-spacing:1.7px;color:#334155;border-top:1px solid rgba(148,163,184,.10);padding-top:14px}
.foot b{color:${core.dim}}
.hookInner{position:absolute;left:60px;right:60px;top:250px;z-index:3}
.hookTitle{font-size:104px;line-height:.9;font-weight:900;letter-spacing:-6px;margin-top:18px}
.hookSub{font-size:21px;line-height:1.45;color:${core.muted};font-weight:500;margin-top:24px;max-width:820px}
.hookCards{display:flex;gap:12px;margin-top:38px}
.hookCard{flex:1;padding:18px 16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:linear-gradient(180deg,rgba(15,23,42,.72),rgba(11,18,32,.4))}
.hookName{font-size:10px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}.hookVal{font-size:30px;font-weight:900;letter-spacing:-1px;margin-top:8px}.hookMeta{font-size:10px;font-weight:700;color:${core.dim};margin-top:4px}
.hookNote{margin-top:22px;font-size:9px;font-weight:800;letter-spacing:2px;color:${core.dim}}
.endInner{position:absolute;left:60px;right:60px;top:300px;z-index:3}
.endTitle{font-size:92px;line-height:.92;font-weight:900;letter-spacing:-5px;margin-top:18px}
.endSub{font-size:18px;line-height:1.5;color:${core.muted};font-weight:500;margin-top:24px;max-width:840px}
.endCards{display:flex;gap:12px;margin-top:34px}
.endCard{flex:1;padding:16px;border:1px solid rgba(148,163,184,.14);border-radius:12px;background:rgba(15,23,42,.5)}
.endName{font-size:9px;font-weight:800;letter-spacing:1.4px;color:${core.orange2}}.endVal{font-size:24px;font-weight:900;letter-spacing:-.8px;margin-top:6px}
`;
const header = () => `<div class="top"><div class="brand">${LOGO}<div><div class="word">CATCH &amp; STATS</div><div class="tag">TEAM COMPARISON · 15 GAMES</div></div></div><div class="season"><div class="a">2026-27</div><div class="b">PAO vs OSFP · 15GP</div></div></div><div class="rule"></div>`;
const footer = (right) => `<div class="foot"><span>15 GAMES · SEASON 2026-27</span><span>SOURCE: <b>CATCH &amp; STATS</b></span><span>${right}</span></div>`;
const shell = (body) => `<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"><style>${CSS}</style></head><body><div class="page">${body}</div></body></html>`;

function hookHtml() {
  return shell(`${header()}<div class="hookInner" id="hookInner"><div class="kicker">THE DERBY · 15 GAMES</div><div class="hookTitle">90.9<br>vs 85.7<span style="color:${core.orange2}">.</span></div><div class="hookSub">Olympiacos scores more. Panathinaikos allows less. 23 stats, one screen each.</div><div class="hookCards"><div class="hookCard"><div class="hookName">RECORD</div><div class="hookVal">12-3 vs 11-4</div><div class="hookMeta">Olympiacos leads</div></div><div class="hookCard"><div class="hookName">MARGIN</div><div class="hookVal">+9.6 vs +7.5</div><div class="hookMeta">per game</div></div><div class="hookCard"><div class="hookName">TRUE SHOOTING</div><div class="hookVal">60.4 vs 59.2</div><div class="hookMeta">percent</div></div></div><div class="hookNote">SOURCE: CATCH &amp; STATS · 15GP · 7 DEC 2026</div></div>${footer('CATCHANDSTATS.COM')}<script>window.setFrame=function(p){document.getElementById('hookInner').style.transform='scale('+(1+0.012*p)+')'};window.setFrame(0);</script>`);
}
function morphHtml() {
  return shell(`${header()}
  <div class="titleBlock"><div class="kicker" id="k">TEAM COMPARISON · <span id="idx">01</span> / 23</div><div class="h1" id="title">RECORD</div><div class="sub" id="sub">wins minus losses after 15</div></div>
  <div class="axis"><span>0</span><span id="axis">15</span></div>
  <div class="chart">
    <div class="row" style="transform:translateY(0px)"><div class="rank">01</div><div class="who"><div class="name">Panathinaikos</div><div class="team">PAO · 11-4</div></div><div class="track"><div class="fill" id="fill0" style="background:${core.green}"></div></div><div class="val" id="val0" style="color:${core.green}">0</div></div>
    <div class="row" style="transform:translateY(130px)"><div class="rank">02</div><div class="who"><div class="name">Olympiacos</div><div class="team">OSFP · 12-3</div></div><div class="track"><div class="fill" id="fill1" style="background:${core.gold}"></div></div><div class="val" id="val1" style="color:${core.gold}">0</div></div>
  </div>
  <div class="delta"><div class="dcard"><div class="dname" id="dname">LEADER</div><div class="dval" id="dval">—</div><div class="dmeta" id="dmeta">—</div></div><div class="dcard"><div class="dname">GAP</div><div class="dval" id="gval">—</div><div class="dmeta" id="gmeta">absolute difference</div></div></div>
  <div class="insight"><div class="t" id="it">—</div><div class="s" id="is">—</div></div>
  <div class="count" id="count">01 / 23</div>
  ${footer('1 STAT PER SCREEN')}
  <script>
  const STATS = ${JSON.stringify(STATS)};
  const SEG = ${SEG};
  const clamp=(x)=>Math.max(0,Math.min(1,x));
  const easeOutCubic=(x)=>1-Math.pow(1-x,3);
  const title=document.getElementById('title'),sub=document.getElementById('sub'),axis=document.getElementById('axis'),idx=document.getElementById('idx'),count=document.getElementById('count');
  const f0=document.getElementById('fill0'),f1=document.getElementById('fill1'),v0=document.getElementById('val0'),v1=document.getElementById('val1');
  const dname=document.getElementById('dname'),dval=document.getElementById('dval'),dmeta=document.getElementById('dmeta'),gval=document.getElementById('gval'),it=document.getElementById('it'),is=document.getElementById('is');
  const fmt=(v,dec)=>dec===0?String(Math.round(v)):dec===3?v.toFixed(3):v.toFixed(dec);
  window.setFrame=function(t){
    const i=Math.min(STATS.length-1,Math.floor(t/SEG));
    const s=STATS[i];
    const local=clamp((t-i*SEG)/0.9);
    const p=easeOutCubic(local);
    title.textContent=s.label; sub.textContent=s.sub;
    const nn=String(i+1).padStart(2,'0');
    idx.textContent=nn; count.textContent=nn+' / '+STATS.length;
    axis.textContent=s.max+(s.unit?' '+s.unit:'');
    f0.style.width=((s.pao/s.max)*p*100).toFixed(2)+'%';
    f1.style.width=((s.osfp/s.max)*p*100).toFixed(2)+'%';
    v0.textContent=fmt(s.pao*p,s.dec); v1.textContent=fmt(s.osfp*p,s.dec);
    const diff=Math.abs(s.osfp-s.pao);
    const leader=s.pao===s.osfp?'EVEN':((s.lower?s.pao<s.osfp:s.pao>s.osfp)?'PANATHINAIKOS':'OLYMPIACOS');
    dname.textContent='LEADER'; dval.textContent=leader; dmeta.textContent=s.note||s.label;
    gval.textContent=(s.dec===0?String(Math.round(diff)):s.dec===3?diff.toFixed(3):diff.toFixed(s.dec))+(s.unit?' '+s.unit:'');
    it.textContent=leader==='EVEN'?'Too close to call':(leader+' leads '+s.label.toLowerCase());
    is.textContent='PAO '+fmt(s.pao,s.dec)+' vs OSFP '+fmt(s.osfp,s.dec)+(s.unit?' '+s.unit:'')+' · gap '+gval.textContent;
  };
  window.setFrame(0);
  </script>`);
}
function endHtml() {
  return shell(`${header()}<div class="endInner"><div class="kicker">THE READ</div><div class="endTitle">23 stats.<br><span style="color:${core.orange2}">One derby.</span></div><div class="endSub">Olympiacos scores more (90.9) and shoots better inside. Panathinaikos allows less (78.3), shoots more threes and lives at the line.</div><div class="endCards"><div class="endCard"><div class="endName">BIGGEST GAP · 2P%</div><div class="endVal">60.6 vs 56.3</div></div><div class="endCard"><div class="endName">PAO EDGE · FT RATE</div><div class="endVal">36.3 vs 30.5</div></div><div class="endCard"><div class="endName">PASSING · AST/TO</div><div class="endVal">1.76 vs 1.45</div></div></div></div>${footer('CATCHANDSTATS.COM')}<script>window.setFrame=function(p){document.querySelector('.endInner').style.transform='scale('+(1+0.008*p)+')'};window.setFrame(0);</script>`);
}
const run = (args, tag) => { const r = spawnSync(ffmpeg, ['-y','-hide_banner','-loglevel','error',...args], { encoding:'utf8' }); if (r.status!==0){ console.error('FFMPEG FAIL ['+tag+']'); console.error(r.stderr); process.exit(1);} };
async function renderScene(browser, html, dir, clipDur, isTimeline) {
  const frames = Math.round(clipDur * FPS);
  fs.mkdirSync(dir, { recursive: true });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGEERROR', path.basename(dir), e.message));
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  await page.setContent(html, { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await new Promise((r) => setTimeout(r, 400));
  for (let f = 0; f < frames; f++) {
    const t = isTimeline ? f / FPS : f / Math.max(1, frames - 1);
    await page.evaluate((v) => window.setFrame(v), t);
    await page.screenshot({ path: path.join(dir, `f_${String(f).padStart(4,'0')}.jpg`), type: 'jpeg', quality: 92 });
  }
  const clip = path.join(TMP, `${path.basename(dir)}.mp4`);
  run(['-framerate', String(FPS), '-i', path.join(dir, 'f_%04d.jpg'), '-vf', `scale=${W}:${H}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p`, '-frames:v', String(frames), '-r', String(FPS), '-c:v','libx264','-preset','medium','-crf','16','-pix_fmt','yuv420p','-color_range','tv', clip], path.basename(dir));
  fs.rmSync(dir, { recursive: true, force: true });
  return clip;
}
(async () => {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox','--font-render-hinting=none','--disable-dev-shm-usage'] });
  const scenes = [
    { html: hookHtml(), dir: 'hook', dur: DUR.hook, timeline: false },
    { html: morphHtml(), dir: 'morph', dur: DUR.morph, timeline: true },
    { html: endHtml(), dir: 'end', dur: DUR.end, timeline: false },
  ];
  const clips = [];
  for (const s of scenes) {
    const clipDur = s.dur + (s !== scenes[scenes.length-1] ? XF : 0);
    clips.push(await renderScene(browser, s.html, path.join(TMP, s.dir), clipDur, s.timeline));
    console.log(s.dir + ' done');
  }
  await browser.close();
  const offsets = [DUR.hook, DUR.hook + DUR.morph];
  const fc = [`[0:v][1:v]xfade=transition=fade:duration=${XF}:offset=${offsets[0].toFixed(3)}[v1]`, `[v1][2:v]xfade=transition=fade:duration=${XF}:offset=${offsets[1].toFixed(3)}[v2]`, `[v2]fade=t=in:st=0:d=0.35,fade=t=out:st=${(TOTAL-0.6).toFixed(2)}:d=0.6,format=yuv420p[vout]`];
  const inputs = []; for (const c of clips) inputs.push('-i', c);
  run([...inputs, '-filter_complex', fc.join(';'), '-map','[vout]','-t',TOTAL.toFixed(3),'-an','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-color_range','tv','-r',String(FPS),'-movflags','+faststart',OUT], 'final');
  fs.writeFileSync(TXT, 'PAO vs OSFP — 23 stats, 1 per screen. Hook + morph + end. Same system as reel3. 15 games each. Full table free at catchandstats.com.\n#EuroLeague #Panathinaikos #Olympiacos #Derby #BasketballStats #CatchAndStats\n', 'utf8');
  const probe = spawnSync(ffprobe, ['-v','error','-show_entries','format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt','-of','json',OUT], { encoding:'utf8' });
  console.log('FINAL', OUT); console.log(probe.stdout.trim());
  fs.rmSync(TMP, { recursive: true, force: true });
})().catch((e) => { console.error(e); process.exit(1); });
})();
