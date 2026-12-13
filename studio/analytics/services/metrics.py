"""Transparent metric helpers used by the M2 prototypes.

Definitions follow the Catch & Stats source fields. Percentages are stored in
the same scale as the source; the formatter is explicit at the point of display.
"""
from __future__ import annotations

from statistics import mean, pstdev
from typing import Iterable


def safe_float(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default=None):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def ppp(offensive_rating):
    value = safe_float(offensive_rating)
    return value / 100.0 if value is not None else None


def ppp_diff(offensive_rating, defensive_rating):
    off = safe_float(offensive_rating)
    deff = safe_float(defensive_rating)
    return (off - deff) / 100.0 if off is not None and deff is not None else None


def positional_share(guard, forward, center):
    g, f, c = safe_float(guard, 0.0), safe_float(forward, 0.0), safe_float(center, 0.0)
    total = g + f + c
    if total <= 0:
        return {"guard": None, "forward": None, "center": None}
    return {"guard": g / total, "forward": f / total, "center": c / total}


def team_record(team_games: Iterable) -> dict:
    rows = [row for row in team_games if row.points is not None and row.allowed_points is not None]
    wins = sum(1 for row in rows if row.points > row.allowed_points)
    return {"games": len(rows), "wins": wins, "losses": len(rows) - wins}


def recent_form(team_games: Iterable, limit: int = 5) -> list[dict]:
    rows = sorted(
        [row for row in team_games if row.game.is_played and row.points is not None and row.allowed_points is not None],
        key=lambda row: (row.game.date_played, row.game.api_id),
    )
    rows = rows[-limit:]
    out = []
    for row in rows:
        stats = row.stats or {}
        diff = ppp_diff(stats.get("offensive_rating"), stats.get("defensive_rating"))
        opponent = row.game.away_team if row.is_home else row.game.home_team
        out.append({
            "date": row.game.date_played.isoformat() if row.game.date_played else "",
            "round": row.game.round_title,
            "opponent": opponent.name if opponent else "",
            "opponent_mark": opponent.mark if opponent else "",
            "points": row.points,
            "allowed": row.allowed_points,
            "ppp_diff": diff,
        })
    return out


def mean_or_none(values):
    vals = [v for v in values if v is not None]
    return mean(vals) if vals else None


def stdev_or_none(values):
    vals = [v for v in values if v is not None]
    return pstdev(vals) if len(vals) > 1 else None


def fmt_pct(value, digits=1):
    if value is None:
        return "N/A"
    return f"{value * 100:.{digits}f}%"


def fmt_num(value, digits=2):
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"
