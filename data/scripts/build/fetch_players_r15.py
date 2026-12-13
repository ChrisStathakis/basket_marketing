"""Fetch the 2026-27 player-season leaderboard through Round 15.

Source: local Catch & Stats frontend/API (localhost:5173 -> /api -> backend).
The API snapshot is saved raw, then a compact JSON is written for the reels.
Games played (GP) is enriched from the local server SQLite DB so every video
can show a real sample-size note instead of guessing.
"""
import json
import sqlite3
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "data" / "players"
RAW_DIR = OUT_DIR / "raw"
OUT = OUT_DIR / "players_r15.json"
RAW = RAW_DIR / "player-team-season_r15.json"

API_BASES = ["http://localhost:5173/api", "http://localhost:8000/api"]
PLAYER_PATH = (
    "/players/player-team-season/"
    "?season=6&active=true&min_games=5&min_minutes=10&max_minutes=40"
    "&min_usage=0&max_usage=60&page=1&page_size=500"
)
GAME_PATH = "/games/game-list/?season=6&page=1&page_size=500"
GP_MAP_PATH = OUT_DIR / "raw" / "r15_gp_map.json"


def get_json(path):
    last_error = None
    for base in API_BASES:
        try:
            req = urllib.request.Request(
                base + path,
                headers={"User-Agent": "Mozilla/5.0", "accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.load(resp), base + path
        except Exception as exc:  # try the next base
            last_error = exc
    raise RuntimeError(f"Could not fetch {path}: {last_error}")


def f(value):
    if value is None or value == "":
        return 0.0
    return float(value)


def games_played_map():
    # Primary path: GP map dumped from the live Django/Postgres DB by
    # fetch_r15_gp.py. Fallback: the local SQLite file when it is current.
    if GP_MAP_PATH.exists():
        raw_map = json.loads(GP_MAP_PATH.read_text(encoding="utf-8"))
        return {int(player_id): int(gp) for player_id, gp in raw_map.items()}

    db_path = Path("D:/projects/euroleague_ecosystem/server/db.sqlite3")
    if not db_path.exists():
        print(f"WARNING: no GP map and no DB at {db_path}; GP will be null")
        return {}
    con = sqlite3.connect(str(db_path))
    try:
        rows = con.execute(
            """
            SELECT pgs.player_id, COUNT(DISTINCT pgs.game_id)
            FROM players_playergamestats pgs
            JOIN games_game g ON pgs.game_id = g.id
            WHERE g.season_id = 6
            GROUP BY pgs.player_id
            """
        ).fetchall()
    finally:
        con.close()
    return {int(player_id): int(gp) for player_id, gp in rows}


def main():
    data, used_url = get_json(PLAYER_PATH)
    games_data, _ = get_json(GAME_PATH)
    gp_map = games_played_map()

    played = [g for g in games_data.get("results", []) if g.get("is_played")]
    rounds = sorted({int(g["round_title"]) for g in played if str(g.get("round_title", "")).isdigit()})
    through_round = rounds[-1] if rounds else None
    last_date = max((g.get("date_played") or "" for g in played), default="")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    RAW.write_text(json.dumps(data, indent=2), encoding="utf-8")

    players = []
    for p in data["results"]:
        mn = f(p.get("time_played"))
        pts = f(p.get("score"))
        ast = f(p.get("assistances"))
        tov = f(p.get("turnovers"))
        stl = f(p.get("steal"))
        blk = f(p.get("blocks_favour"))
        tpa = f(p.get("field_goals_three_attempted_avg"))
        players.append({
            "id": p["id"],
            "playerId": p.get("player"),
            "player": p["player_name"],
            "team": p["team_name"],
            "pos": p.get("position_title"),
            "gp": gp_map.get(int(p.get("player") or 0)),
            "min": mn,
            "pts": pts,
            "reb": f(p.get("total_rebounds")),
            "ast": ast,
            "tov": tov,
            "stl": stl,
            "blk": blk,
            "stocks": f(p.get("stocks")),
            "ts": f(p.get("ts_pct")) * 100.0,
            "efg": f(p.get("efg_pct")) * 100.0,
            "usg": f(p.get("usage_pct")),
            "astTo": f(p.get("ast_to_ratio")),
            "per": f(p.get("per")),
            "ortg": f(p.get("offensive_rating")),
            "drtg": f(p.get("defensive_rating")),
            "net": f(p.get("net_rating")),
            "cons": f(p.get("consistency_score")),
            "cv": f(p.get("cv")),
            "tpa": tpa,
            "tpp": f(p.get("field_goals_three_percent")),
            "fta": f(p.get("free_throws_attempted_avg")),
            "ftp": f(p.get("free_throws_percent")),
            "twoP": f(p.get("field_goals_two_percent")),
            "age": p.get("age"),
            "height": f(p.get("height")),
            "fantasy": f(p.get("fantasy_average_points")),
        })

    payload = {
        "meta": {
            "source": used_url,
            "snapshot": "2026-12-05",
            "season": "2026-27",
            "through_round": through_round,
            "games_played": len(played),
            "last_game_date": last_date,
            "min_games": 5,
            "min_minutes": 10,
            "count": len(players),
            "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
        "players": players,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"wrote {OUT} ({len(players)} players) | through R{through_round} | "
        f"{len(played)} games | last {last_date} | GP map {len(gp_map)} players"
    )


if __name__ == "__main__":
    main()
