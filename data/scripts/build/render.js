/* Render every raster asset at 2x in headless Chrome, then Lanczos-downscale
 * to the exact delivery size. No screenshots of the website are used.
 *
 *   data/images/**            1080x1350
 *   data/carousels/**         1080x1350
 *   data/videos/assets/cards  1080x1920
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const puppeteer = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/node_modules/puppeteer-core');
const { ffmpeg } = require('D:/projects/potential_projects/videos/archive/2026-12-13/projects/catchandstats_promo/build/ff');
const D = require('./design');
const { reels } = require('./reels');

const ROOT = path.join(__dirname, '..', '..', '..');
const TMP = path.join(__dirname, 'tmp', 'render');
fs.mkdirSync(TMP, { recursive: true });
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const jobs = [];
const add = (out, html, w = 1080, h = 1350) => jobs.push({ out: path.join(ROOT, out), html, w, h });

/* statics */
add('data/images/team_analysis/position_mix_stacked_2026-27.png', D.positionMix());
add('data/images/team_analysis/net_rating_ladder_2026-27.png', D.netLadderGraphic());
add('data/images/statistical_insights/center_share_vs_net.png', D.centerScatterGraphic());
add('data/images/statistical_insights/defensive_allowance_heatmap.png', D.defHeatmapGraphic());
add('data/images/statistical_insights/guard_share_vs_guard_defense.png', D.guardTrapGraphic());
add('data/images/statistical_insights/league_position_averages.png', D.leagueAveragesGraphic());
add('data/images/comparisons/center_paradox_card.png', D.centerParadoxCard());
add('data/images/comparisons/elite_defense_center_hole.png', D.eliteHoleCard());

/* carousel A — no winning position mix */
const cA = 'data/carousels/team_analysis/no_winning_position_mix';
add(`${cA}/01_hook.png`, D.slideHookA());
add(`${cA}/02_league_map.png`, D.slideLeagueA());
add(`${cA}/03_no_relationship.png`, D.slideScatterA());
add(`${cA}/04_three_cases.png`, D.slideCasesA());
add(`${cA}/05_takeaway.png`, D.slideTakeawayA());

/* carousel B — attack the five */
const cB = 'data/carousels/matchups/attack_the_five';
add(`${cB}/01_hook.png`, D.slideHookB());
add(`${cB}/02_perimeter_wall.png`, D.slideMatrixB());
add(`${cB}/03_center_ladder.png`, D.slideCenterLadderB());
add(`${cB}/04_the_math.png`, D.slideMathB());
add(`${cB}/05_blueprint.png`, D.slideTakeawayB());

/* reel cards */
for (const reel of reels) {
  for (const scene of reel.scenes) {
    add(`data/videos/assets/cards/${reel.id}/${scene.file}.png`, scene.html, 1080, 1920);
  }
}

(function main() {
  (async () => {
    const browser = await puppeteer.launch({
      executablePath: CHROME,
      headless: 'new',
      args: ['--no-sandbox', '--font-render-hinting=none', '--disable-dev-shm-usage'],
    });
    const page = await browser.newPage();
    let lastW = 0, lastH = 0;
    for (let i = 0; i < jobs.length; i++) {
      const j = jobs[i];
      if (j.w !== lastW || j.h !== lastH) {
        await page.setViewport({ width: j.w, height: j.h, deviceScaleFactor: 2 });
        lastW = j.w; lastH = j.h;
      }
      await page.setContent(j.html, { waitUntil: 'load', timeout: 60000 });
      await page.evaluate(() => document.fonts.ready);
      await new Promise((r) => setTimeout(r, 180));
      const raw = path.join(TMP, `raw_${i}.png`);
      await page.screenshot({ path: raw });
      fs.mkdirSync(path.dirname(j.out), { recursive: true });
      const res = spawnSync(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', '-i', raw, '-vf', `scale=${j.w}:${j.h}:flags=lanczos`, '-frames:v', '1', j.out], { encoding: 'utf8' });
      fs.unlinkSync(raw);
      if (res.status !== 0) {
        console.error(res.stderr);
        throw new Error(`scale failed ${j.out}`);
      }
      console.log(`[${String(i + 1).padStart(2, '0')}/${jobs.length}] ${path.relative(ROOT, j.out)}`);
    }
    await browser.close();
    console.log('DONE render');
  })().catch((e) => {
    console.error(e);
    process.exit(1);
  });
})();
