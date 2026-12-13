"""Fetch the player-season leaderboard with min 5 games and min 10 minutes,
then write the compact players_min5.json used by the player reel.
"""
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "players" / "players_min5.json"
RAW = ROOT / "data" / "players" / "raw" / "player-team-season_min_games_5.json"
API = (
    "https://www.catchandstats.com/api/players/player-team-season/"
    "?season=6&active=true&min_games=5&min_minutes=10&max_minutes=40"
    "&min_usage=0&max_usage=60&page=1&page_size=500"
)

req = urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0", "accept": "application/json"})
data = json.load(urllib.request.urlopen(req, timeout=90))
RAW.parent.mkdir(parents=True, exist_ok=True)
RAW.write_text(json.dumps(data, indent=2), encoding="utf-8")


def f(v):
    return float(v) if v is not None else 0.0


players = []
for p in data["results"]:
    mn = f(p.get("time_played"))
    pts = f(p.get("score"))
    ast = f(p.get("assistances"))
    tov = f(p.get("turnovers"))
    stl = f(p.get("steal"))
    blk = f(p.get("blocks_favour"))
    players.append({
        "id": p["id"],
        "player": p["player_name"],
        "team": p["team_name"],
        "min": mn,
        "pts": pts,
        "ast": ast,
        "tov": tov,
        "stl": stl,
        "blk": blk,
        "stocks": stl + blk,
        "ts": f(p.get("ts_pct")),
        "efg": f(p.get("efg_pct")),
        "astTo": f(p.get("ast_to_ratio")),
        "usg": f(p.get("usage_pct") or p.get("usage_rate")),
        "per": f(p.get("per")),
        "ptsPm": pts / mn if mn else 0.0,
        "astPm": ast / mn if mn else 0.0,
        "tovPm": tov / mn if mn else 0.0,
        "stlPm": stl / mn if mn else 0.0,
        "blkPm": blk / mn if mn else 0.0,
        "stocksPm": (stl + blk) / mn if mn else 0.0,
    })

payload = {
    "meta": {
        "source": "https://www.catchandstats.com/advanced-stats",
        "api": API,
        "season": "2026-27",
        "min_minutes": 10,
        "min_games": 5,
        "count": len(players),
        "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    },
    "players": players,
}
OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
print(f"wrote {OUT} ({len(players)} players, min 5 games, min 10 MPG)")
