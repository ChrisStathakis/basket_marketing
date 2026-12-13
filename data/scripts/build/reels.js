/* Reel scene definitions: card HTML + duration. Shared by the renderer and
 * the ffmpeg assembly step. 1080x1920, 30 fps, silent. */
const D = require('./design');

const reel1 = {
  id: 'reel_01_no_winning_position_mix',
  title: 'No winning position mix',
  scenes: [
    { file: '01_hook', dur: 5.5, html: D.sceneHook1() },
    { file: '02_league', dur: 5.5, html: D.sceneLeague1() },
    { file: '03_shapes', dur: 6.0, html: D.sceneShapes1() },
    { file: '04_kicker', dur: 6.5, html: D.sceneWinners1() },
    { file: '05_end', dur: 5.5, html: D.sceneEnd1() },
  ],
};

const reel2 = {
  id: 'reel_02_attack_the_five',
  title: 'Attack the five',
  scenes: [
    { file: '01_hook', dur: 5.5, html: D.sceneHook2() },
    { file: '02_matrix', dur: 6.0, html: D.sceneMatrix2() },
    { file: '03_ladder', dur: 6.5, html: D.sceneLadder2() },
    { file: '04_math', dur: 6.5, html: D.sceneMath2() },
    { file: '05_end', dur: 5.5, html: D.sceneEnd2() },
  ],
};

const reel3 = {
  id: 'reel_03_paris_guard_trap',
  title: 'The Paris guard trap',
  scenes: [
    { file: '01_hook', dur: 5.5, html: D.sceneHook3() },
    { file: '02_numbers', dur: 6.5, html: D.sceneParis3() },
    { file: '03_chart', dur: 6.5, html: D.sceneChart3() },
    { file: '04_mirror', dur: 7.0, html: D.sceneMirror3() },
    { file: '05_end', dur: 5.5, html: D.sceneEnd3() },
  ],
};

module.exports = { reels: [reel1, reel2, reel3] };
