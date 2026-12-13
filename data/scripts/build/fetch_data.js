/* Fetch Catch & Stats team-advanced data (2026-27) and derive the metrics used
 * by every graphic, carousel and reel.
 *
 * Source page : https://www.catchandstats.com/team-advanced-stats
 * Public API  : https://www.catchandstats.com/api/...
 *
 * Outputs
 *   data/research/source_data/*.json            raw API payloads (timestamped)
 *   data/research/statistical_validation/*.csv  derived 20-team table
 *   data/scripts/build/tmp/derived.json         renderer input
 */
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..', '..');
const SRC = path.join(ROOT, 'data', 'research', 'source_data');
const VAL = path.join(ROOT, 'data', 'research', 'statistical_validation');
const TMP = path.join(__dirname, 'tmp');
for (const d of [SRC, VAL, TMP]) fs.mkdirSync(d, { recursive: true });

const BASE = 'https://www.catchandstats.com';
const STAMP = new Date().toISOString().slice(0, 10);
const SEASON = 6;
const PREV_SEASON = 5;

const SHORT = {
  'Olympiacos Piraeus': 'Olympiacos',
  'Panathinaikos AKTOR Athens': 'Panathinaikos',
  'Valencia Basket': 'Valencia',
  'Dubai Basketball': 'Dubai',
  'Fenerbahce Tarfin Istanbul': 'Fenerbahce',
  'Crvena Zvezda Meridianbet Belgrade': 'Crvena Zvezda',
  'FC Barcelona': 'Barcelona',
  'Paris Basketball': 'Paris',
  'Partizan Mozzart Bet Belgrade': 'Partizan',
  'Real Madrid': 'Real Madrid',
  'Zalgiris Kaunas': 'Zalgiris',
  'Hapoel IBI Tel Aviv': 'Hapoel Tel Aviv',
  'Anadolu Efes Istanbul': 'Anadolu Efes',
  'Besiktas Fuzul Istanbul': 'Besiktas',
  'Virtus Bologna': 'Virtus Bologna',
  'Armani Olimpia Milan': 'Milan',
  'FC Bayern Munich': 'Bayern Munich',
  'LDLC ASVEL Villeurbanne': 'ASVEL',
  'Maccabi Rapyd Tel Aviv': 'Maccabi Tel Aviv',
  'Kosner Baskonia Vitoria-Gasteiz': 'Baskonia',
};

async function get(url) {
  const res = await fetch(BASE + url, { headers: { accept: 'application/json' } });
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return res.json();
}
const write = (p, o) => fs.writeFileSync(p, JSON.stringify(o, null, 2), 'utf8');
const round = (n, d = 2) => +Number(n).toFixed(d);

function ranks(rows, key, dir) {
  return ranksBy(rows, (r) => r[key], dir);
}
function ranksBy(rows, getter, dir) {
  const sorted = [...rows].sort((a, b) =>
    dir === 'desc' ? getter(b) - getter(a) : getter(a) - getter(b)
  );
  const map = new Map();
  sorted.forEach((r, i) => map.set(r.id, i + 1));
  return map;
}
function pearson(xs, ys) {
  const mx = xs.reduce((a, b) => a + b, 0) / xs.length;
  const my = ys.reduce((a, b) => a + b, 0) / ys.length;
  const num = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0);
  const den = Math.sqrt(
    xs.reduce((a, x) => a + (x - mx) ** 2, 0) * ys.reduce((a, y) => a + (y - my) ** 2, 0)
  );
  return num / den;
}

(async () => {
  const seasons = await get('/api/teams/seasons/list/');
  const teamIndex = await get('/api/teams/team/list/?page_size=200');
  const current = await get(`/api/teams/team-season/list/?season=${SEASON}&page_size=200`);
  const previous = await get(`/api/teams/team-season/list/?season=${PREV_SEASON}&page_size=200`);

  write(path.join(SRC, `seasons_raw_${STAMP}.json`), seasons);
  write(path.join(SRC, `teams_meta_raw_${STAMP}.json`), teamIndex);
  write(path.join(SRC, `team_advanced_2026-27_raw_${STAMP}.json`), current);
  write(path.join(SRC, `team_advanced_2025-26_raw_${STAMP}.json`), previous);

  const codes = new Map(teamIndex.results.map((t) => [t.id, t.code]));
  const records = {};
  for (const t of current.results) {
    const hist = await get(`/api/teams/team/${t.team}/season-history/`);
    const row = (hist.results || []).find((r) => r.season === SEASON);
    if (!row) throw new Error(`No 2026-27 history row for ${t.team_title}`);
    records[t.team] = {
      gp: row.games,
      wins: row.wins,
      losses: row.losses,
      record: `${row.wins}-${row.losses}`,
    };
  }
  write(path.join(SRC, `team_records_${STAMP}.json`), records);

  const prevByTeam = new Map(previous.results.map((t) => [t.team, t]));
  const teams = current.results.map((t) => {
    const rec = records[t.team];
    const sum =
      t.guard_points_per_possession +
      t.forward_points_per_possession +
      t.center_points_per_possession;
    const defSum =
      t.allowed_guard_points_per_possession +
      t.allowed_forward_points_per_possession +
      t.allowed_center_points_per_possession;
    const prev = prevByTeam.get(t.team);
    const prevSum = prev
      ? prev.guard_points_per_possession +
        prev.forward_points_per_possession +
        prev.center_points_per_possession
      : null;
    return {
      id: t.team,
      code: codes.get(t.team) || '',
      name: t.team_title,
      short: SHORT[t.team_title] || t.team_title,
      seasonId: t.id,
      gp: rec.gp,
      wins: rec.wins,
      losses: rec.losses,
      record: rec.record,
      ortg: round(t.offensive_rating, 2),
      drtg: round(t.defensive_rating, 2),
      net: round(t.offensive_rating - t.defensive_rating, 2),
      pace: round(t.avg_pace, 1),
      poss: round(t.avg_possessions, 1),
      possAllowed: round(t.avg_opponent_possessions, 1),
      grades: {
        offense: t.offense_grade,
        defense: t.defense_grade,
        offenseGuard: t.offense_grade_guard,
        offenseForward: t.offense_grade_forward,
        offenseCenter: t.offense_grade_center,
        defenseGuard: t.defense_grade_guard,
        defenseForward: t.defense_grade_forward,
        defenseCenter: t.defense_grade_center,
      },
      off: {
        guard: round(t.guard_points_per_possession, 4),
        forward: round(t.forward_points_per_possession, 4),
        center: round(t.center_points_per_possession, 4),
        sum: round(sum, 4),
      },
      def: {
        guard: round(t.allowed_guard_points_per_possession, 4),
        forward: round(t.allowed_forward_points_per_possession, 4),
        center: round(t.allowed_center_points_per_possession, 4),
        sum: round(defSum, 4),
      },
      share: {
        guard: round(t.guard_points_per_possession / sum, 4),
        forward: round(t.forward_points_per_possession / sum, 4),
        center: round(t.center_points_per_possession / sum, 4),
      },
      prev: prev
        ? {
            ortg: round(prev.offensive_rating, 2),
            drtg: round(prev.defensive_rating, 2),
            net: round(prev.offensive_rating - prev.defensive_rating, 2),
            share: {
              guard: round(prev.guard_points_per_possession / prevSum, 4),
              forward: round(prev.forward_points_per_possession / prevSum, 4),
              center: round(prev.center_points_per_possession / prevSum, 4),
            },
            gp: null,
          }
        : null,
    };
  });

  const offensiveRank = ranks(teams, 'ortg', 'desc');
  const defensiveRank = ranks(teams, 'drtg', 'asc');
  const netRank = ranks(teams, 'net', 'desc');
  const rankOff = {
    guard: ranksBy(teams, (t) => t.off.guard, 'desc'),
    forward: ranksBy(teams, (t) => t.off.forward, 'desc'),
    center: ranksBy(teams, (t) => t.off.center, 'desc'),
  };
  const rankDef = {
    guard: ranksBy(teams, (t) => t.def.guard, 'asc'),
    forward: ranksBy(teams, (t) => t.def.forward, 'asc'),
    center: ranksBy(teams, (t) => t.def.center, 'asc'),
  };

  for (const t of teams) {
    t.rank = netRank.get(t.id);
    t.rankOrtg = offensiveRank.get(t.id);
    t.rankDrtg = defensiveRank.get(t.id);
    t.rankOff = {
      guard: rankOff.guard.get(t.id),
      forward: rankOff.forward.get(t.id),
      center: rankOff.center.get(t.id),
    };
    t.rankDef = {
      guard: rankDef.guard.get(t.id),
      forward: rankDef.forward.get(t.id),
      center: rankDef.center.get(t.id),
    };
  }
  teams.sort((a, b) => a.rank - b.rank);

  const mean = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length;
  const league = {
    teams: teams.length,
    gp: teams[0].gp,
    share: {
      guard: round(mean(teams.map((t) => t.share.guard)), 4),
      forward: round(mean(teams.map((t) => t.share.forward)), 4),
      center: round(mean(teams.map((t) => t.share.center)), 4),
    },
    off: {
      guard: round(mean(teams.map((t) => t.off.guard)), 4),
      forward: round(mean(teams.map((t) => t.off.forward)), 4),
      center: round(mean(teams.map((t) => t.off.center)), 4),
    },
    def: {
      guard: round(mean(teams.map((t) => t.def.guard)), 4),
      forward: round(mean(teams.map((t) => t.def.forward)), 4),
      center: round(mean(teams.map((t) => t.def.center)), 4),
    },
    ortg: round(mean(teams.map((t) => t.ortg)), 2),
    drtg: round(mean(teams.map((t) => t.drtg)), 2),
    net: round(mean(teams.map((t) => t.net)), 2),
    pace: round(mean(teams.map((t) => t.pace)), 1),
  };

  const correlations = {
    centerShareNet: round(pearson(teams.map((t) => t.share.center), teams.map((t) => t.net)), 3),
    guardShareNet: round(pearson(teams.map((t) => t.share.guard), teams.map((t) => t.net)), 3),
    forwardShareNet: round(pearson(teams.map((t) => t.share.forward), teams.map((t) => t.net)), 3),
  };

  const byShort = (s) => teams.find((t) => t.short === s);
  const focus = {};
  for (const s of ['Olympiacos', 'Valencia', 'Crvena Zvezda', 'Besiktas', 'Panathinaikos', 'Fenerbahce', 'Paris', 'Hapoel Tel Aviv', 'Baskonia', 'Partizan']) {
    const t = byShort(s);
    if (t) focus[s] = t;
  }

  const payload = {
    meta: {
      generatedAt: new Date().toISOString(),
      sourcePage: 'https://www.catchandstats.com/team-advanced-stats',
      sourceApi: {
        seasons: '/api/teams/seasons/list/',
        teams: '/api/teams/team/list/?page_size=200',
        current: `/api/teams/team-season/list/?season=${SEASON}&page_size=200`,
        previous: `/api/teams/team-season/list/?season=${PREV_SEASON}&page_size=200`,
        records: '/api/teams/team/{id}/season-history/',
      },
      season: '2026-2027',
      previousSeason: '2025-2026',
      seasonId: SEASON,
      games: teams[0].gp,
      netDefinition: 'Net = ORtg − DRtg (computed; the site NET column renders +0.0)',
      positionDefinition:
        'Points per possession generated / allowed by the guard, forward and center position groups. Shares are each group divided by the three-group sum.',
      sampleNote: `2026-27 regular season, ${teams[0].gp} completed games per team as of ${STAMP}. Small-sample snapshot, not a season verdict.`,
    },
    league,
    correlations,
    teams,
    focus,
  };

  write(path.join(TMP, 'derived.json'), payload);

  const csvHead = [
    'rank', 'team', 'code', 'gp', 'wins', 'losses', 'record',
    'ortg', 'drtg', 'net', 'pace', 'poss', 'poss_allowed',
    'guard_pts_per_poss', 'forward_pts_per_poss', 'center_pts_per_poss',
    'guard_share', 'forward_share', 'center_share',
    'guard_def_pts_per_poss', 'forward_def_pts_per_poss', 'center_def_pts_per_poss',
    'rank_guard_off', 'rank_forward_off', 'rank_center_off',
    'rank_guard_def', 'rank_forward_def', 'rank_center_def',
    'grade_offense', 'grade_defense',
  ];
  const csvRows = teams.map((t) => [
    t.rank, t.name, t.code, t.gp, t.wins, t.losses, t.record,
    t.ortg, t.drtg, t.net, t.pace, t.poss, t.possAllowed,
    t.off.guard, t.off.forward, t.off.center,
    t.share.guard, t.share.forward, t.share.center,
    t.def.guard, t.def.forward, t.def.center,
    t.rankOff.guard, t.rankOff.forward, t.rankOff.center,
    t.rankDef.guard, t.rankDef.forward, t.rankDef.center,
    t.grades.offense, t.grades.defense,
  ]);
  const csv = [csvHead, ...csvRows]
    .map((r) => r.map((v) => (typeof v === 'string' && v.includes(',') ? `"${v}"` : v)).join(','))
    .join('\n');
  fs.writeFileSync(path.join(VAL, `derived_team_metrics_2026-27_${STAMP}.csv`), csv + '\n', 'utf8');

  console.log(`Fetched ${teams.length} teams, ${teams[0].gp} games each.`);
  console.log(`League shares G/F/C: ${(league.share.guard * 100).toFixed(1)} / ${(league.share.forward * 100).toFixed(1)} / ${(league.share.center * 100).toFixed(1)}`);
  console.log(`Correlation center share vs net: ${correlations.centerShareNet}`);
  console.log(`Wrote derived.json and CSV.`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
