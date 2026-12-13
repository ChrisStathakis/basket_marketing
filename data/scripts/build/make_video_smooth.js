/* Smooth reel assembly: browser-rendered subpixel motion, no ffmpeg zoompan.
 * The cards are unchanged; only the motion pipeline changes.
 * 1080x1920, 30fps, H.264, yuv420p, silent.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');
const { reels } = require('./reels');

const ROOT = path.join(__dirname, '..', '..', '..');
const CARDS = path.join(ROOT, 'data', 'videos', 'assets', 'cards');
const OUT = path.join(ROOT, 'data', 'videos', 'reels');
const TMP = path.join(__dirname, 'tmp', 'smooth');
const W = 1080, H = 1920, FPS = 30, XF = 0.45;
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(TMP, { recursive: true });

function run(args, tag) {
  const res = spawnSync(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', ...args], { encoding: 'utf8' });
  if (res.status !== 0) {
    console.error(`FFMPEG FAIL [${tag}]`);
    console.error(res.stderr);
    process.exit(1);
  }
}

function motionHtml(b64) {
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
  html,body{margin:0;width:${W}px;height:${H}px;overflow:hidden;background:#060a12}
  #wrap{position:absolute;inset:0;overflow:hidden;background:#060a12}
  img{display:block;width:${W}px;height:${H}px;transform-origin:50% 50%;will-change:transform}
  </style></head><body><div id="wrap"><img id="card" src="data:image/png;base64,${b64}"></div>
  <script>
  window.setT = function(p){ document.getElementById('card').style.transform = 'scale(' + (1 + 0.035 * p) + ')'; };
  window.setT(0);
  </script></body></html>`;
}

(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1.5 });

  for (const reel of reels) {
    console.log(`\n=== ${reel.id} ===`);
    const clipDir = path.join(TMP, reel.id, 'clips');
    fs.mkdirSync(clipDir, { recursive: true });
    const clips = [];

    for (let i = 0; i < reel.scenes.length; i++) {
      const s = reel.scenes[i];
      const card = path.join(CARDS, reel.id, `${s.file}.png`);
      if (!fs.existsSync(card)) throw new Error(`missing card ${card}`);
      const b64 = fs.readFileSync(card).toString('base64');
      await page.setContent(motionHtml(b64), { waitUntil: 'load', timeout: 60000 });
      await page.evaluate(() => new Promise((r) => {
        const im = document.getElementById('card');
        if (im.complete) r(); else im.onload = r;
      }));

      const L = s.dur + (i < reel.scenes.length - 1 ? XF : 0);
      const frames = Math.round(L * FPS);
      const fdir = path.join(TMP, reel.id, s.file);
      fs.mkdirSync(fdir, { recursive: true });
      for (let f = 0; f < frames; f++) {
        const p = f / Math.max(1, frames - 1);
        await page.evaluate((v) => window.setT(v), p);
        await page.screenshot({
          path: path.join(fdir, `f_${String(f).padStart(4, '0')}.jpg`),
          type: 'jpeg',
          quality: 95,
        });
      }
      console.log(`  ${s.file}: ${frames} frames`);

      const clip = path.join(clipDir, `${s.file}.mp4`);
      run([
        '-framerate', String(FPS), '-i', path.join(fdir, 'f_%04d.jpg'),
        '-vf', `scale=${W}:${H}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p`,
        '-frames:v', String(frames), '-r', String(FPS),
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-color_range', 'tv',
        clip,
      ], `${reel.id}-${s.file}`);
      clips.push(clip);
      fs.rmSync(fdir, { recursive: true, force: true });
    }

    const total = reel.scenes.reduce((a, s) => a + s.dur, 0);
    const offsets = [];
    let acc = 0;
    for (let i = 0; i < reel.scenes.length - 1; i++) {
      acc += reel.scenes[i].dur;
      offsets.push(acc);
    }
    const fc = [];
    let vlabel = '0:v';
    for (let i = 1; i < clips.length; i++) {
      const out = `v${i}`;
      fc.push(`[${vlabel}][${i}:v]xfade=transition=fade:duration=${XF}:offset=${offsets[i - 1].toFixed(3)}[${out}]`);
      vlabel = out;
    }
    fc.push(`[${vlabel}]fade=t=in:st=0:d=0.5,fade=t=out:st=${(total - 0.7).toFixed(2)}:d=0.7,format=yuv420p[vout]`);

    const inputs = [];
    for (const c of clips) inputs.push('-i', c);
    const file = path.join(OUT, `${reel.id}_9x16.mp4`);
    run([
      ...inputs,
      '-filter_complex', fc.join(';'),
      '-map', '[vout]', '-t', total.toFixed(3), '-an',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-color_range', 'tv',
      '-r', String(FPS), '-movflags', '+faststart', file,
    ], `${reel.id}-final`);

    const probe = spawnSync(ffprobe, ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt,color_range', '-of', 'json', file], { encoding: 'utf8' });
    console.log('FINAL', path.basename(file), probe.stdout.trim());
  }

  await browser.close();
  fs.rmSync(TMP, { recursive: true, force: true });
  console.log('\nDONE smooth reels');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
