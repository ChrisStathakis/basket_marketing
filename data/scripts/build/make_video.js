/* DEPRECATED — kept for reference only.
 * This version uses ffmpeg `zoompan`, which quantizes motion to whole pixels
 * and makes text tremble. Use `make_video_smooth.js` instead.
 *
 * Assemble the three 9:16 reels from rendered cards.
 * 1080x1920, 30fps, H.264, yuv420p, no audio stream.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const { ffmpeg, ffprobe } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');
const { reels } = require('./reels');

const ROOT = path.join(__dirname, '..', '..', '..');
const CARDS = path.join(ROOT, 'data', 'videos', 'assets', 'cards');
const OUT = path.join(ROOT, 'data', 'videos', 'reels');
const TMP = path.join(__dirname, 'tmp', 'clips');
const W = 1080, H = 1920, FPS = 30, XF = 0.45;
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

for (const reel of reels) {
  console.log(`\n=== ${reel.id} ===`);
  const clips = [];
  const total = reel.scenes.reduce((a, s) => a + s.dur, 0);
  for (let i = 0; i < reel.scenes.length; i++) {
    const s = reel.scenes[i];
    const card = path.join(CARDS, reel.id, `${s.file}.png`);
    if (!fs.existsSync(card)) throw new Error(`missing card ${card}`);
    const L = s.dur + (i < reel.scenes.length - 1 ? XF : 0);
    const clip = path.join(TMP, `${reel.id}_${s.file}.mp4`);
    const z = `min(1+0.035*on/(${FPS}*${L.toFixed(2)}),1.035)`;
    run([
      '-loop', '1', '-framerate', String(FPS), '-t', L.toFixed(3), '-i', card,
      '-vf', `zoompan=z='${z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=${W}x${H}:fps=${FPS},fps=${FPS},format=yuv420p`,
      '-t', L.toFixed(3),
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
      clip,
    ], `${reel.id}-${s.file}`);
    clips.push(clip);
    console.log(`  clip ${s.file} ${L.toFixed(2)}s`);
  }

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

  const file = path.join(OUT, `${reel.id}_9x16.mp4`);
  const inputs = [];
  for (const c of clips) inputs.push('-i', c);
  run([
    ...inputs,
    '-filter_complex', fc.join(';'),
    '-map', '[vout]', '-t', total.toFixed(3), '-an',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
    '-r', String(FPS), '-movflags', '+faststart', file,
  ], `${reel.id}-final`);

  const probe = spawnSync(ffprobe, ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt', '-of', 'json', file], { encoding: 'utf8' });
  console.log('FINAL', path.basename(file), probe.stdout.trim());
}
console.log('\nDONE reels');
