/* Animated position-mix chart: 10s, 1080x1920, 30fps, silent.
 * Frames are produced by the same HTML/CSS system as the static cards, then
 * encoded with ffmpeg.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');
const D = require('./design');

const ROOT = path.join(__dirname, '..', '..', '..');
const TMP = path.join(__dirname, 'tmp', 'anim');
const OUT = path.join(ROOT, 'data', 'videos', 'shorts', 'position_mix_animated_9x16.mp4');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const FPS = 30;
const DUR = 10;
const FRAMES = FPS * DUR;

fs.mkdirSync(TMP, { recursive: true });
fs.mkdirSync(path.dirname(OUT), { recursive: true });

(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1.5 });
  await page.setContent(D.animPage(), { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await new Promise((r) => setTimeout(r, 300));

  for (let f = 0; f < FRAMES; f++) {
    const t = f / FPS;
    const p = Math.min(1, t / 6.5);
    await page.evaluate((v) => window.setFrame(v), p);
    const file = path.join(TMP, `f_${String(f).padStart(4, '0')}.jpg`);
    await page.screenshot({ path: file, type: 'jpeg', quality: 94 });
    if (f % 60 === 0) console.log(`frame ${f}/${FRAMES}`);
  }
  await browser.close();

  const res = spawnSync(ffmpeg, [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-framerate', String(FPS), '-i', path.join(TMP, 'f_%04d.jpg'),
    '-vf', 'scale=1080:1920:flags=lanczos:in_range=full:out_range=tv,fade=t=in:st=0:d=0.5,fade=t=out:st=9.2:d=0.8,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
    '-r', String(FPS), '-an', '-movflags', '+faststart',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv',
    OUT,
  ], { encoding: 'utf8' });
  if (res.status !== 0) {
    console.error(res.stderr);
    process.exit(1);
  }
  console.log('DONE', OUT);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
