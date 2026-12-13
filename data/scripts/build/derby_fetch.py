"""Derby PAO vs OSFP builder — Catch & Stats API only, 15GP snapshot 2026-12-07.
Outputs everything under data/ (no external sources)."""
import json, urllib.request, os
from datetime import date

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
DATA = os.path.join(ROOT, "data")
BASE = "https://www.catchandstats.com"

def get(u):
    req = urllib.request.Request(BASE + u, headers={"accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

SEASON = 6
ts = get(f"/api/teams/team-season/list/?season={SEASON}&page_size=200")["results"]
T = {t["team"]: t for t in ts if t["team"] in (12, 13)}
recs = {}
for tid in (12, 13):
    h = get(f"/api/teams/team/{tid}/season-history/")["results"]
    recs[tid] = next(x for x in h if x["season"] == SEASON)

players = {}
for tid in (12, 13):
    d = get(f"/api/players/player-team-season/?team={tid}&season={SEASON}&page_size=100")["results"]
    players[tid] = d

def agg_games(tid):
    lst = get(f"/api/games/game-team-list/?team={tid}&season={SEASON}")["results"]
    played = [g for g in lst if sum(float(g.get(k) or 0) for k in ("partials1","partials2","partials3","partials4")) > 0]
    return played, lst

played_pao, all_pao = agg_games(13)
played_osfp, all_osfp = agg_games(12)

def team_totals(played):
    t = dict(pts=0, opp=0, fgm=0, fga=0, fg2m=0, fg2a=0, fg3m=0, fg3a=0, ftm=0, fta=0,
             reb=0, oreb=0, ast=0, stl=0, tov=0, blk=0, poss=0, pace=0, efgw=0, orb=0)
    for g in played:
        f = lambda k: float(g.get(k) or 0)
        t["pts"] += f("standingScore"); t["opp"] += f("allowed_points")
        t["fgm"] += f("field_goals_made_total"); t["fga"] += f("field_goals_attempted_total")
        t["fg2m"] += f("field_goals_made_two"); t["fg2a"] += f("field_goals_attempted_two")
        t["fg3m"] += f("field_goals_made_three"); t["fg3a"] += f("field_goals_attempted_three")
        t["ftm"] += f("free_throws_made"); t["fta"] += f("free_throws_attempted")
        t["reb"] += f("total_rebounds"); t["oreb"] += f("offensiverebounds")
        t["ast"] += f("assistances"); t["stl"] += f("steal"); t["tov"] += f("turnovers"); t["blk"] += f("blocks_favour")
        t["poss"] += f("possessions"); t["pace"] += f("pace")
        t["efgw"] += f("efg_pct") * f("field_goals_attempted_total"); t["orb"] += f("orb_pct")
    gp = len(played)
    return {
        "gp": gp, "ppg": t["pts"]/gp, "oppg": t["opp"]/gp, "margin": (t["pts"]-t["opp"])/gp,
        "rpg": t["reb"]/gp, "orpg": t["oreb"]/gp, "apg": t["ast"]/gp, "spg": t["stl"]/gp,
        "topg": t["tov"]/gp, "bpg": t["blk"]/gp,
        "fg": t["fgm"]/t["fga"], "fg2": t["fg2m"]/t["fg2a"], "fg3": t["fg3m"]/t["fg3a"], "ft": t["ftm"]/t["fta"],
        "ts": t["pts"]/(2*(t["fga"]+0.44*t["fta"])), "efg": t["efgw"]/t["fga"],
        "tov_rate": t["tov"]/t["poss"], "orb_pct": t["orb"]/gp, "ft_rate": t["fta"]/t["fga"],
        "r3": t["fg3a"]/t["fga"], "ppp": t["pts"]/t["poss"], "pace": t["pace"]/gp,
        "ast_tov": t["ast"]/t["tov"], "poss": t["poss"]/gp,
    }

tot_pao = team_totals(played_pao)
tot_osfp = team_totals(played_osfp)

snap = {
    "meta": {
        "generated": date.today().isoformat(),
        "source": "https://www.catchandstats.com/api (team-season, season-history, player-team-season, game-team-list)",
        "season": "2026-2027", "seasonId": SEASON,
        "gp_pao": recs[13]["games"], "gp_osfp": recs[12]["games"],
        "note": "15GP live snapshot 2026-12-07. Player rows are per-game averages; GP per player not exposed by endpoint. ast_pct returns 0 -> use APG/A-TO.",
    },
    "teams": {str(k): T[k] for k in T},
    "records": recs,
    "totals": {"13": tot_pao, "12": tot_osfp},
}
os.makedirs(os.path.join(DATA, "research", "source_data"), exist_ok=True)
with open(os.path.join(DATA, "research", "source_data", "derby_15gp_2026-12-07.json"), "w", encoding="utf-8") as f:
    json.dump(snap, f, ensure_ascii=False, indent=1)

print("PAO", recs[13], "OSFP", recs[12])
print("TOTALS PAO PPG %.1f TS %.3f eFG %.3f" % (tot_pao["ppg"], tot_pao["ts"], tot_pao["efg"]))
print("TOTALS OSFP PPG %.1f TS %.3f eFG %.3f" % (tot_osfp["ppg"], tot_osfp["ts"], tot_osfp["efg"]))
print("WROTE research/source_data/derby_15gp_2026-12-07.json")
