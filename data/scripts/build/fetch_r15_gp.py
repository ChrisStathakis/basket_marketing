"""Dump games-played per player for the active 2026-27 season from the local
Django/Postgres DB. Read-only. The reels use this only for sample-size notes.
"""
import json
import os
import sys
from pathlib import Path

VIDEOS_ROOT = Path(__file__).resolve().parents[3]
SERVER = Path("D:/projects/euroleague_ecosystem/server")
OUT = VIDEOS_ROOT / "data" / "players" / "raw" / "r15_gp_map.json"

if not SERVER.exists():
    raise SystemExit(f"Server not found: {SERVER}")

os.chdir(SERVER)
sys.path.insert(0, str(SERVER))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "euroleague_server.settings")

import django  # noqa: E402

django.setup()

from django.db.models import Count  # noqa: E402
from players.models import PlayerGameStats  # noqa: E402

rows = (
    PlayerGameStats.objects.filter(team__season_id=6)
    .values("player_id")
    .annotate(gp=Count("game_id", distinct=True))
    .order_by("player_id")
)
gp_map = {str(row["player_id"]): int(row["gp"]) for row in rows}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(gp_map, indent=2, sort_keys=True), encoding="utf-8")
print(f"wrote {OUT} ({len(gp_map)} players)")
