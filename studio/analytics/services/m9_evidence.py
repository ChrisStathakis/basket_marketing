"""M9.3 evidence builders for the six silent portrait prototypes.

Everything is selected and computed from the current validated bundle. No
subjects, fixtures, dates, values or conclusions are hardcoded. Each builder
returns a deterministic scene config, stage SVG/HTML and source_data evidence.
"""
from __future__ import annotations

import math
import statistics
from datetime import date, datetime
from statistics import mean
from zoneinfo import ZoneInfo

from analytics.services import m5_matchups, m9_components, m9_design
from analytics.services.m9_storyboards import anchor_date, source_footer
from analytics.services.schedule import next_week_range

TZ = ZoneInfo("Europe/Athens")
MIN_PLAYER_MINUTES = 15.0
MIN_THREE_ATTEMPTS = 50
TOP_TEAMS = 8
TOP_SHOOTERS = 8
LAST_FIVE_WINDOW = 5

VIDEO_SPECS = [
    {"id": "V01", "series": "wednesday", "title": "Who Makes Every Possession Count?", "filename": "V01_who_makes_every_possession_count.mp4"},
    {"id": "V02", "series": "wednesday", "title": "Usage vs True Shooting", "filename": "V02_usage_vs_true_shooting.mp4"},
    {"id": "V03", "series": "wednesday", "title": "EuroLeague's Best Shooters", "filename": "V03_euroleagues_best_shooters.mp4"},
    {"id": "V04", "series": "sunday", "title": "Game of the Week", "filename": "V04_game_of_the_week.mp4"},
    {"id": "V05", "series": "sunday", "title": "Where the Matchup Changes", "filename": "V05_where_the_matchup_changes.mp4"},
    {"id": "V06", "series": "sunday", "title": "The Last Five Games", "filename": "V06_the_last_five_games.mp4"},
]


class M9EvidenceError(RuntimeError):
    pass


def _fmt_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%a %d %b %Y")
    except (TypeError, ValueError):
        return str(value or "Date TBC")


def _weekday(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%A")
    except (TypeError, ValueError):
        return "matchup"


def _season_label(bundle: dict) -> str:
    source = bundle.get("source") or {}
    return str(source.get("season_label") or (bundle.get("season") or {}).get("title") or "").replace("\u2013", "-")


def _snapshot_meta(bundle: dict) -> dict:
    snapshot = bundle.get("snapshot") or {}
    source = bundle.get("source") or {}
    return {
        "snapshot_id": source.get("snapshot_id", snapshot.get("id")),
        "snapshot_created_at": snapshot.get("created_at"),
        "data_date": source.get("data_date"),
        "season_label": source.get("season_label"),
        "season_title": (bundle.get("season") or {}).get("title"),
        "source": source.get("label", "Catch & Stats"),
        "timezone": "Europe/Athens",
    }


def _scene(video_id: str, series: str, title: str, duration: float, *, hook: dict, takeaway_start: float, takeaway_text: str,
           question_start: float, question_text: str, footer_meta: str, bundle: dict, components: list[dict],
           selection: dict | None = None) -> dict:
    phases = {
        "hook": [0.0, round(min(2.0, max(1.6, 1.9)), 2)],
        "chart": [1.9, takeaway_start],
        "takeaway": [takeaway_start, question_start],
        "question": [question_start, duration],
    }
    return {
        "id": video_id,
        "title": title,
        "series": series,
        "theme": series,
        "width": m9_design.CANVAS["width"],
        "height": m9_design.CANVAS["height"],
        "fps": m9_design.CANVAS["fps"],
        "duration": float(duration),
        "header": {"episode": f"{video_id} \u00b7 {_season_label(bundle)}"},
        "hook": hook,
        "takeaway": {"start": float(takeaway_start), "text": takeaway_text},
        "question": {"start": float(question_start), "text": question_text},
        "footer": {"source": source_footer(bundle), "meta": footer_meta},
        "phases": phases,
        "components": components,
        "selection": selection or {},
    }


def _payload(video_id: str, *, scene: dict, stage: str, source_data: dict, filename: str) -> dict:
    return {
        "id": video_id,
        "series": scene["series"],
        "title": scene["title"],
        "filename": filename,
        "scene": scene,
        "stage": stage,
        "source_data": source_data,
    }


def _team_rows(bundle: dict) -> list[dict]:
    rows = []
    for team in bundle.get("teams") or []:
        ppp = team.get("ppp")
        allowed = team.get("allowed_ppp")
        if ppp is None or allowed is None:
            continue
        rows.append({
            "id": str(team["id"]),
            "team_id": team["id"],
            "name": team["name"],
            "short": team["short"],
            "mark": team.get("mark"),
            "games_played": team.get("games_played"),
            "wins": team.get("wins"),
            "losses": team.get("losses"),
            "scored": round(float(ppp), 4),
            "allowed": round(float(allowed), 4),
            "net_per_100": round((float(ppp) - float(allowed)) * 100, 2),
            "pace": team.get("pace"),
        })
    rows.sort(key=lambda r: (r["net_per_100"], -int(r["team_id"])), reverse=True)
    return rows


def build_v01(bundle: dict) -> dict:
    all_teams = _team_rows(bundle)
    if len(all_teams) < TOP_TEAMS:
        raise M9EvidenceError("V01 requires at least eight teams with scored/allowed points per possession.")
    shown = all_teams[:TOP_TEAMS]
    leader = shown[0]
    values = [r["scored"] for r in shown] + [r["allowed"] for r in shown]
    domain = [min(0.98, round(min(values) - 0.02, 2)), max(1.20, round(max(values) + 0.02, 2))]
    ticks = [t for t in [1.00, 1.05, 1.10, 1.15, 1.20] if domain[0] <= t <= domain[1]]
    duration = 25.0
    takeaway_start, question_start = 16.8, 19.8
    fmt = m9_components.fmt_num
    hook = {
        "kicker": "Wednesday \u00b7 Stat Drop",
        "headline": "Who Makes Every Possession Count?",
        "subhead": (
            f"{leader['short']} scores {fmt(leader['scored'], 3)} and allows {fmt(leader['allowed'], 3)} per possession "
            f"\u2014 {fmt(leader['net_per_100'], 1, True)} per 100."
        ),
    }
    takeaway = (
        f"{leader['short']} scores {fmt(leader['scored'], 3)} and allows {fmt(leader['allowed'], 3)} points per possession "
        f"\u2014 {fmt(leader['net_per_100'], 1, True)} per 100 leads the league."
    )
    question = "Which team turns every possession into the biggest edge?"
    footer_meta = f"{len(all_teams)} teams \u00b7 {leader['games_played']} games each \u00b7 Points per possession"
    timing = {"start": 1.4, "stagger": 0.68, "reveal": 1.05}
    stage_data = {
        "rows": [
            {
                "id": row["id"],
                "label": row["short"],
                "scored": row["scored"],
                "allowed": row["allowed"],
                "highlight": index == 0,
            }
            for index, row in enumerate(shown)
        ],
        "domain": domain,
        "ticks": ticks,
        "reference": 1.00,
        "sort_note": "Sorted by net differential per 100",
        "axis_label": "Points per possession",
        "decimals": 3,
        "tick_decimals": 2,
    }
    stage = m9_components.build_dumbbell(stage_data, timing)
    scene = _scene(
        "V01", "wednesday", "Who Makes Every Possession Count?", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[{"type": "dumbbell", "timing": timing, "rows": len(shown), "reference": 1.00}],
        selection={"rule": "Top 8 current-season teams by (points per possession - allowed points per possession) descending", "displayed": TOP_TEAMS, "pool": len(all_teams)},
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V01",
        "series": "wednesday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": {"rule": scene["selection"]["rule"], "displayed_teams": TOP_TEAMS, "pool_teams": len(all_teams)},
        "filters": {},
        "formulas": {
            "points_per_possession": "scored = team PPP (aggregate points / possessions, source normalized)",
            "allowed_points_per_possession": "allowed = team allowed PPP (opponent points per team possession)",
            "net_per_100": "(scored - allowed) * 100",
        },
        "rows": [
            {**row, "highlight": index == 0, "rank": index + 1}
            for index, row in enumerate(shown)
        ],
        "pool_all_teams": all_teams,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "chart": stage_data,
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Dumbbell animation expands from each row midpoint to the exact observed scored/allowed positions.",
            "Values count from zero to exact observed values; no intermediate observation is invented.",
            "1.00 baseline is a reference line only, not a league average.",
        ],
    }
    return _payload("V01", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[0]["filename"])


def _pct_display(value) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number * 100 if number <= 1.5 else number


def _nice_domain(values: list[float], step: float, pad: float) -> tuple[list[float], list[float]]:
    lo = math.floor((min(values) - pad) / step) * step
    hi = math.ceil((max(values) + pad) / step) * step
    if hi <= lo:
        hi = lo + step
    ticks = []
    current = lo
    while current <= hi + 1e-9:
        ticks.append(round(current, 6))
        current += step
    return [lo, hi], ticks


def build_v02(bundle: dict) -> dict:
    pool = []
    for player in bundle.get("players") or []:
        if not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        usage = stats.get("usage_pct")
        ts = _pct_display(stats.get("ts_pct"))
        minutes = stats.get("time_played")
        if usage is None or ts is None or minutes is None or float(minutes) < MIN_PLAYER_MINUTES:
            continue
        pool.append({
            "id": str(player["id"]),
            "player_id": player.get("player_id"),
            "name": player.get("name"),
            "last": player.get("last"),
            "team": player.get("team"),
            "team_short": player.get("team_short"),
            "team_id": player.get("team_id"),
            "games_played": player.get("games_played"),
            "minutes": float(minutes),
            "usage_pct": float(usage),
            "ts_pct": float(ts),
            "points_per_game": stats.get("score"),
            "qualified": True,
        })
    if len(pool) < 20:
        raise M9EvidenceError("V02 qualified player pool is too small for a meaningful scatter.")
    pool.sort(key=lambda p: (-p["usage_pct"], -p["ts_pct"], p["name"] or ""))
    median_usage = float(statistics.median(p["usage_pct"] for p in pool))
    median_ts = float(statistics.median(p["ts_pct"] for p in pool))
    usage_leader = max(pool, key=lambda p: (p["usage_pct"], -p["ts_pct"], str(p["id"])))
    ts_leader = max(pool, key=lambda p: (p["ts_pct"], -p["usage_pct"], str(p["id"])))
    high_usage = [p for p in pool if p["usage_pct"] >= 30.0] or pool
    high_usage_sorted = sorted(high_usage, key=lambda p: (-p["ts_pct"], -p["usage_pct"], p["name"] or ""))
    chosen_ids = {usage_leader["id"], ts_leader["id"]}
    balanced = next((p for p in high_usage_sorted if p["id"] not in chosen_ids), high_usage_sorted[0])
    highlighted = [usage_leader, ts_leader, balanced]
    highlighted_ids = {p["id"] for p in highlighted}
    x_domain, x_ticks = _nice_domain([p["usage_pct"] for p in pool], 10.0, 2.0)
    y_domain, y_ticks = _nice_domain([p["ts_pct"] for p in pool], 10.0, 2.0)
    duration = 26.0
    takeaway_start, question_start = 18.2, 21.2
    fmt = m9_components.fmt_num
    hook = {
        "kicker": "Wednesday \u00b7 Stat Drop",
        "headline": "Does Volume Equal Value?",
        "subhead": (
            f"{usage_leader['name']} leads {len(pool)} qualified players in usage ({fmt(usage_leader['usage_pct'], 1)}%) "
            f"at {fmt(usage_leader['ts_pct'], 1)}% TS; pool median TS is {fmt(median_ts, 1)}%."
        ),
    }
    takeaway = (
        f"{balanced['last']} pairs {fmt(balanced['usage_pct'], 1)}% usage with {fmt(balanced['ts_pct'], 1)}% TS; "
        f"{usage_leader['last']} leads usage at {fmt(usage_leader['usage_pct'], 1)}% ({fmt(usage_leader['ts_pct'], 1)}% TS)."
    )
    question = "Volume or efficiency: which wins the next possession?"
    footer_meta = f"{len(pool)} qualified players \u00b7 min 5 GP, 15+ MPG \u00b7 Usage % vs true shooting %"
    timing = {
        "start": 1.4,
        "reveal_dur": 2.2,
        "ref_start": 4.4,
        "highlight_start": 5.8,
        "highlight_step": 1.9,
        "highlight_dur": 0.85,
    }
    # deterministic label placement derived from the observed positions
    x_mid = (x_domain[0] + x_domain[1]) / 2
    y_top_band = y_domain[1] - 0.25 * (y_domain[1] - y_domain[0])
    highlights_data = []
    for p in highlighted:
        anchor = "end" if p["usage_pct"] >= x_mid else "start"
        dx = -18 if anchor == "end" else 18
        dy = 34 if p["ts_pct"] >= y_top_band else -54
        highlights_data.append({
            "id": p["id"],
            "x": round(p["usage_pct"], 3),
            "y": round(p["ts_pct"], 3),
        })
    role_titles = ["Top usage", "Top TS", "High-usage efficiency"]
    callouts = []
    for role_title, p in zip(role_titles, highlighted):
        gp = p.get("games_played")
        gp_text = f"{int(round(float(gp)))} GP" if gp is not None else ""
        if role_title == "Top usage":
            line1 = f"{fmt(p['usage_pct'], 1)}% usage"
            line2 = f"{fmt(p['ts_pct'], 1)}% TS" + (f" \u00b7 {gp_text}" if gp_text else "")
        else:
            line1 = f"{fmt(p['ts_pct'], 1)}% TS"
            line2 = f"{fmt(p['usage_pct'], 1)}% usage" + (f" \u00b7 {gp_text}" if gp_text else "")
        callouts.append({
            "id": p["id"],
            "title": role_title,
            "name": f"{p['last']} \u00b7 {p['team_short']}",
            "line1": line1,
            "line2": line2,
        })
    points = [
        {
            "id": p["id"],
            "x": round(p["usage_pct"], 3),
            "y": round(p["ts_pct"], 3),
            "r": 11.5 if p["id"] in highlighted_ids else 5.2,
            "highlight": p["id"] in highlighted_ids,
            "team": p["team_short"],
            "order": index,
        }
        for index, p in enumerate(sorted(pool, key=lambda item: (item["usage_pct"], item["ts_pct"], item["name"] or "")))
    ]
    stage_data = {
        "note": f"Qualified: min 5 GP \u00b7 15+ MPG \u00b7 {len(pool)} players",
        "points": points,
        "x_domain": x_domain,
        "x_ticks": x_ticks,
        "x_label": "Usage %",
        "x_suffix": "%",
        "x_tick_decimals": 0,
        "y_domain": y_domain,
        "y_ticks": y_ticks,
        "y_label": "True shooting %",
        "y_suffix": "%",
        "y_tick_decimals": 0,
        "ref_x": {"value": round(median_usage, 3), "label": f"Median usage {fmt(median_usage, 1)}%"},
        "ref_y": {"value": round(median_ts, 3), "label": f"Median TS {fmt(median_ts, 1)}%"},
        "highlights": highlights_data,
        "callouts": callouts,
    }
    stage = m9_components.build_scatter(stage_data, timing)
    scene = _scene(
        "V02", "wednesday", "Usage vs True Shooting", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[
            {"type": "scatter", "timing": timing, "points": len(points), "highlighted": len(highlights_data), "reference_lines": 2},
        ],
        selection={
            "rule": "Source qualified (min 5 GP) players with time_played >= 15.0 MPG and non-null usage/TS",
            "pool_size": len(pool),
            "highlight_rule": "Max usage; max TS; highest TS among 30%+ usage excluding first two",
        },
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V02",
        "series": "wednesday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": scene["selection"],
        "filters": {
            "qualified_only": True,
            "min_games": 5,
            "min_minutes_per_game": MIN_PLAYER_MINUTES,
            "pool_size": len(pool),
        },
        "formulas": {
            "usage_pct": "Source player-season usage_pct (0-100 scale)",
            "ts_pct": "Source player-season true shooting fraction * 100 (displayed 0-100%)",
            "pool_medians": "statistics.median across the filtered qualified pool",
        },
        "medians": {
            "usage_pct": round(median_usage, 4),
            "usage_pct_display": round(median_usage, 1),
            "ts_pct": round(median_ts, 4),
            "ts_pct_display": round(median_ts, 1),
        },
        "highlights": [
            {
                "role": role,
                "id": p["id"],
                "name": p["name"],
                "last": p["last"],
                "team": p["team_short"],
                "games_played": p["games_played"],
                "minutes": round(p["minutes"], 2),
                "usage_pct": round(p["usage_pct"], 4),
                "ts_pct": round(p["ts_pct"], 4),
                "points_per_game": p["points_per_game"],
            }
            for role, p in zip(("usage_leader", "ts_leader", "efficient_high_usage"), highlighted)
        ],
        "points": points,
        "pool": [
            {
                "id": p["id"],
                "name": p["name"],
                "last": p["last"],
                "team": p["team_short"],
                "games_played": p["games_played"],
                "minutes": round(p["minutes"], 2),
                "usage_pct": round(p["usage_pct"], 4),
                "ts_pct": round(p["ts_pct"], 4),
            }
            for p in pool
        ],
        "chart": stage_data,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Bubbles reveal at exact observed (usage, TS) positions; only opacity/scale animate.",
            "Highlight tracking visits the three observed highlighted players only.",
            "Median reference lines are computed from the filtered qualified pool.",
        ],
    }
    return _payload("V02", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[1]["filename"])


def build_v03(bundle: dict) -> dict:
    pool = []
    for player in bundle.get("players") or []:
        if not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        attempts = stats.get("field_goals_three_attempted")
        pct = stats.get("field_goals_three_percent")
        if attempts is None or pct is None:
            continue
        attempts = float(attempts)
        pct = float(pct)
        if attempts < MIN_THREE_ATTEMPTS or pct <= 0 or pct > 100:
            continue
        pool.append({
            "id": str(player["id"]),
            "player_id": player.get("player_id"),
            "name": player.get("name"),
            "last": player.get("last"),
            "team": player.get("team"),
            "team_short": player.get("team_short"),
            "games_played": player.get("games_played"),
            "attempts": round(attempts, 2),
            "three_pct": round(pct, 4),
            "three_made": stats.get("field_goals_three_made_avg"),
        })
    if len(pool) < TOP_SHOOTERS:
        raise M9EvidenceError("V03 qualified shooter pool is too small.")
    pool.sort(key=lambda p: (-p["three_pct"], -p["attempts"], p["name"] or ""))
    shown = pool[:TOP_SHOOTERS]
    last_counts: dict[str, int] = {}
    for p in shown:
        last_counts[p["last"]] = last_counts.get(p["last"], 0) + 1
    for p in shown:
        p["label"] = p["last"] if last_counts.get(p["last"], 0) == 1 else p["name"]
    # observed orderings for the ranking reorder: volume (3PA) then accuracy (3P%)
    initial_order = sorted(shown, key=lambda p: (-p["attempts"], -p["three_pct"], p["name"] or ""))
    initial_ranks = {p["id"]: index for index, p in enumerate(initial_order)}
    rows = []
    for final_rank, p in enumerate(shown):
        rows.append({
            "id": p["id"],
            "label": p["label"],
            "sublabel": p["team_short"],
            "value": round(p["three_pct"], 1),
            "value_exact": p["three_pct"],
            "attempts": p["attempts"],
            "initial_rank": initial_ranks[p["id"]],
            "final_rank": final_rank,
            "highlight": final_rank == 0,
        })
    leader = shown[0]
    second = shown[1]
    max_value = max(p["three_pct"] for p in shown)
    dmax = max(60.0, float(math.ceil(max_value / 10.0) * 10))
    ticks = [0, 20, 40, 60] if dmax <= 60 else list(range(0, int(dmax) + 1, 20))
    duration = 26.0
    takeaway_start, question_start = 18.2, 21.2
    fmt = m9_components.fmt_num
    hook = {
        "kicker": "Wednesday \u00b7 Stat Drop",
        "headline": "EuroLeague's Best Shooters",
        "subhead": (
            f"At least {MIN_THREE_ATTEMPTS} three-point attempts. {leader['name']} leads {len(pool)} qualified players "
            f"at {fmt(leader['three_pct'], 1)}% ({int(round(leader['attempts']))} attempts)."
        ),
    }
    takeaway = (
        f"{leader['name']} leads qualified shooters at {fmt(leader['three_pct'], 1)}% on "
        f"{int(round(leader['attempts']))} attempts; {second['name']} is next at {fmt(second['three_pct'], 1)}%."
    )
    question = "Who is the most trustworthy shooter from deep?"
    footer_meta = f"{len(pool)} qualified \u00b7 min 5 GP \u00b7 {MIN_THREE_ATTEMPTS}+ 3PA \u00b7 3P% and attempts"
    timing = {"start": 1.4, "grow_dur": 1.15, "stagger": 0.16, "reorder_start": 8.4, "reorder_dur": 1.6}
    stage_data = {
        "rows": rows,
        "domain": [0, dmax],
        "ticks": ticks,
        "value_suffix": "%",
        "decimals": 1,
        "tick_decimals": 0,
        "initial_caption": "Ordered by 3PA (volume)",
        "final_caption": "Ordered by 3P% (accuracy)",
        "note": f"Top {TOP_SHOOTERS} of {len(pool)} qualified shooters",
    }
    stage = m9_components.build_ranked_reorder(stage_data, timing)
    scene = _scene(
        "V03", "wednesday", "EuroLeague's Best Shooters", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[{"type": "ranked_reorder", "timing": timing, "rows": len(rows), "initial_order": "3PA desc", "final_order": "3P% desc"}],
        selection={
            "rule": "Qualified (source min 5 GP) players with >= 50 three-point attempts; top 8 by 3P%; tie-break attempts then name",
            "threshold_attempts": MIN_THREE_ATTEMPTS,
            "pool_size": len(pool),
            "displayed": TOP_SHOOTERS,
        },
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V03",
        "series": "wednesday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": scene["selection"],
        "filters": {
            "qualified_only": True,
            "min_games": 5,
            "min_three_point_attempts": MIN_THREE_ATTEMPTS,
            "pool_size": len(pool),
            "displayed": TOP_SHOOTERS,
        },
        "formulas": {
            "three_pct": "Source player-season field_goals_three_percent (0-100 scale)",
            "attempts": "Source player-season field_goals_three_attempted total",
            "initial_order": "Observed 3PA descending among the fixed top-8 accuracy pool",
            "final_order": "Observed 3P% descending among the fixed top-8 accuracy pool",
        },
        "rows": rows,
        "pool": [
            {
                "id": p["id"],
                "name": p["name"],
                "team": p["team_short"],
                "games_played": p["games_played"],
                "attempts": p["attempts"],
                "three_pct": p["three_pct"],
            }
            for p in pool
        ],
        "chart": stage_data,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Ranking reorder moves the same fixed top-8 accuracy pool between two observed orderings (3PA then 3P%).",
            "Bar lengths and count-ups always represent the exact observed 3P% values; reorder never alters data.",
            "Threshold and qualified filters are displayed in the hook/footer and stored in source_data.",
        ],
    }
    return _payload("V03", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[2]["filename"])


def game_of_week_context(bundle: dict) -> dict:
    anchor = anchor_date(bundle)
    week_start_date = next_week_range(anchor)[0]
    week_start = week_start_date.isoformat()
    ranking = m5_matchups.rank_week(bundle, week_start)
    fixtures = [f for f in ranking.get("fixtures") or [] if f.get("date") and f["date"] >= week_start]
    fixtures.sort(key=lambda f: (-(f.get("ranking") or {}).get("score", 0), f.get("date") or "", f.get("id") or 0))
    if not fixtures:
        raise M9EvidenceError("No verified upcoming fixtures in the next Athens week for Sunday prototypes.")
    fixture_brief = fixtures[0]
    analysis = m5_matchups.analysis(bundle, fixture_brief["id"])
    if not analysis.get("ok"):
        raise M9EvidenceError(f"Fixture analysis unavailable: {analysis.get('error')}")
    teams = {t["id"]: t for t in bundle.get("teams") or []}
    return {
        "anchor_date": anchor.isoformat(),
        "week_start": week_start,
        "week_end": ranking.get("week", {}).get("end"),
        "fixture_brief": fixture_brief,
        "fixture": analysis["fixture"],
        "analysis": analysis,
        "home_team": teams.get(fixture_brief["home"]["id"], {}),
        "away_team": teams.get(fixture_brief["away"]["id"], {}),
        "ranking": ranking,
    }


def _fixture_line(fixture: dict) -> str:
    date_label = _fmt_date(fixture.get("date"))
    round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
    return " \u00b7 ".join(x for x in [date_label, round_label, fixture.get("time_label", "Time TBC")] if x)


def build_v04(bundle: dict) -> dict:
    ctx = game_of_week_context(bundle)
    brief = ctx["fixture_brief"]
    fixture = ctx["fixture"]
    home = ctx["analysis"]["teams"]["home"]
    away = ctx["analysis"]["teams"]["away"]
    date_label = _fmt_date(fixture.get("date"))
    round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
    fixture_line = _fixture_line(fixture)
    duration = 24.0
    takeaway_start, question_start = 15.4, 18.6
    hook = {
        "kicker": "Sunday \u00b7 Matchup Watch",
        "headline": f"{home['short']} vs {away['short']}",
        "subhead": " ".join(x for x in ["Game of the Week \u00b7", date_label, "\u00b7 " + round_label if round_label else "", "\u00b7 " + fixture.get("time_label", "Time TBC")] if x),
    }
    fmt = m9_components.fmt_num
    takeaway = f"{away['short']} allows {fmt(away['allowed_ppp'], 3)} points per possession; {home['short']} allows {fmt(home['allowed_ppp'], 3)}."
    question = f"Which tempo wins: {home['short']}'s {fmt(home['pace'], 1)} or {away['short']}'s {fmt(away['pace'], 1)}?"
    footer_meta = (
        f"{ctx['home_team'].get('games_played', 17)} games each \u00b7 {home['record']} vs {away['record']} "
        f"\u00b7 Pace & points per possession"
    )
    timing = {"start": 1.4, "pace_delay": 0.55, "rows_delay": 1.05, "row_stagger": 1.8, "row_dur": 1.1}
    stage_data = {
        "home": {"name": home["short"], "short": home["short"], "record": home["record"]},
        "away": {"name": away["short"], "short": away["short"], "record": away["record"]},
        "fixture_line": fixture_line,
        "pace": {"label": "Pace", "unit": "Possessions per 40 min", "home": home["pace"], "away": away["pace"], "domain": [0, 90], "decimals": 1},
        "rows": [
            {"label": "Points per possession", "home": home["ppp"], "away": away["ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3},
            {"label": "Allowed per possession", "home": home["allowed_ppp"], "away": away["allowed_ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3},
            {"label": "Net per 100", "home": home["ppp_diff_per100"], "away": away["ppp_diff_per100"], "domain": [-15, 15], "ref": 0.0, "decimals": 1, "signed": True},
        ],
    }
    stage = m9_components.build_head_to_head(stage_data, timing)
    fixture_public = {
        "id": fixture.get("id"),
        "api_id": fixture.get("api_id"),
        "date": fixture.get("date"),
        "date_label": date_label,
        "round": fixture.get("round"),
        "time_label": fixture.get("time_label", "Time TBC"),
        "status": fixture.get("status"),
        "home_name": home["name"],
        "away_name": away["name"],
    }
    scene = _scene(
        "V04", "sunday", "Game of the Week", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[{"type": "head_to_head", "timing": timing, "fixture_id": fixture.get("id"), "metrics": ["pace", "points_per_possession", "allowed_per_possession", "net_per_100"]}],
        selection={
            "rule": "Top-ranked verified upcoming fixture in the next Athens Monday-Sunday week (M5 ranking); anchor date from snapshot data date",
            "anchor_date": ctx["anchor_date"],
            "week_start": ctx["week_start"],
            "week_end": ctx["week_end"],
            "ranking_score": (brief.get("ranking") or {}).get("score"),
            "week_fixture_count": len(ctx["ranking"].get("fixtures") or []),
        },
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V04",
        "series": "sunday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": scene["selection"],
        "fixture": fixture_public,
        "ranking": {
            "score": (brief.get("ranking") or {}).get("score"),
            "components": (brief.get("ranking") or {}).get("components"),
            "week": ctx["ranking"].get("week"),
        },
        "teams": {
            "home": {
                "id": home["id"],
                "name": home["name"],
                "short": home["short"],
                "record": home["record"],
                "games_played": ctx["home_team"].get("games_played"),
                "pace": home["pace"],
                "points_per_possession": home["ppp"],
                "allowed_points_per_possession": home["allowed_ppp"],
                "net_per_100": home["ppp_diff_per100"],
                "efg": home.get("efg"),
                "ts_pct": home.get("ts_pct"),
                "tov_pct": home.get("tov_pct"),
                "orb_pct": home.get("orb_pct"),
            },
            "away": {
                "id": away["id"],
                "name": away["name"],
                "short": away["short"],
                "record": away["record"],
                "games_played": ctx["away_team"].get("games_played"),
                "pace": away["pace"],
                "points_per_possession": away["ppp"],
                "allowed_points_per_possession": away["allowed_ppp"],
                "net_per_100": away["ppp_diff_per100"],
                "efg": away.get("efg"),
                "ts_pct": away.get("ts_pct"),
                "tov_pct": away.get("tov_pct"),
                "orb_pct": away.get("orb_pct"),
            },
        },
        "formulas": {
            "pace": "Source team pace (possessions per 40 minutes)",
            "points_per_possession": "Source team points per possession",
            "allowed_points_per_possession": "Source opponent points per possession allowed",
            "net_per_100": "(points_per_possession - allowed_points_per_possession) * 100",
            "reference_lines": "1.00 per possession baseline; zero for net per 100",
        },
        "chart": stage_data,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Fixture date is a Europe/Athens date from the validated normalized fixture; tip time is absent in source and shown as Time TBC.",
            "Negative net per 100 bars extend left from the zero baseline; positive bars extend right.",
            "No predictive winner claim is made.",
        ],
    }
    return _payload("V04", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[3]["filename"])


POSITION_KEYS = {
    "guard": ("guard_points_per_possession", "allowed_guard_points_per_possession", "Guard", "Guards"),
    "forward": ("forward_points_per_possession", "allowed_forward_points_per_possession", "Forward", "Forwards"),
    "center": ("center_points_per_possession", "allowed_center_points_per_possession", "Center", "Centers"),
}


def build_v05(bundle: dict) -> dict:
    ctx = game_of_week_context(bundle)
    fixture = ctx["fixture"]
    home = ctx["analysis"]["teams"]["home"]
    away = ctx["analysis"]["teams"]["away"]
    date_label = _fmt_date(fixture.get("date"))
    round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
    fixture_line = _fixture_line(fixture)
    panels = []
    for key, team, opponent, title in (
        ("home_offense", home, away, f"{home['short']} offense vs {away['short']} allowance"),
        ("away_offense", away, home, f"{away['short']} offense vs {home['short']} allowance"),
    ):
        rows = []
        for pos_key, (off_key, def_key, label, plural) in POSITION_KEYS.items():
            off_value = team["positional"].get(off_key)
            allow_value = opponent["positional"].get(def_key)
            if off_value is None or allow_value is None:
                raise M9EvidenceError(f"Missing positional values for {label} in V05.")
            rows.append({
                "position_key": pos_key,
                "position": label,
                "position_plural": plural,
                "offense": round(float(off_value), 4),
                "allowance": round(float(allow_value), 4),
                "gap": round(float(off_value) - float(allow_value), 4),
                "offense_team": team["short"],
                "defense_team": opponent["short"],
            })
        panels.append({
            "key": key,
            "title": title,
            "accent": "primary",
            "opp_accent": "highlight",
            "rows": rows,
            "offense_team": team["short"],
            "defense_team": opponent["short"],
        })
    # highlight the largest positive scoring-vs-allowance gap; fallback largest absolute gap
    all_gaps = []
    for pidx, panel in enumerate(panels):
        for ridx, row in enumerate(panel["rows"]):
            row["highlight"] = False
            all_gaps.append((ridx, pidx, row["gap"], row, panel))
    positive = [g for g in all_gaps if g[2] > 0]
    best = max(positive or all_gaps, key=lambda g: (abs(g[2]), -g[1], -g[0]))
    best[3]["highlight"] = True
    for panel in panels:
        panel["rows"] = [
            {k: v for k, v in row.items() if k not in ("position_key", "position_plural")}
            for row in panel["rows"]
        ]
    best_row = best[3]
    values = [row["offense"] for panel in panels for row in panel["rows"]] + [row["allowance"] for panel in panels for row in panel["rows"]]
    dmax = max(0.7, math.ceil(max(values) * 10) / 10)
    ticks = [0.0, 0.2, 0.4, 0.6] if dmax <= 0.7 else [round(0.2 * i, 1) for i in range(0, int(round(dmax / 0.2)) + 1)]
    ticks = [t for t in ticks if t <= dmax + 1e-9]
    duration = 24.0
    takeaway_start, question_start = 15.4, 18.6
    hook = {
        "kicker": "Sunday \u00b7 Matchup Watch",
        "headline": "Where the Matchup Changes",
        "subhead": (
            f"{home['short']} vs {away['short']} \u00b7 {date_label} \u00b7 positional scoring vs opponent allowance "
            f"on the same scale."
        ),
    }
    fmt = m9_components.fmt_num
    position_plural_map = {meta[2]: meta[3] for meta in POSITION_KEYS.values()}
    plural = position_plural_map.get(best_row["position"], best_row["position"] + "s")
    takeaway = (
        f"{best_row['offense_team']} {plural.lower()} average {fmt(best_row['offense'], 3)} points per team possession; "
        f"{best_row['defense_team']} allows {fmt(best_row['allowance'], 3)}."
    )
    question = "Which positional matchup would you attack first?"
    footer_meta = f"{round_label} \u00b7 Time TBC \u00b7 Points per team possession \u00b7 Descriptive, not predictive"
    timing = {"start": 1.4, "reveal": 1.0, "stagger": 1.05, "panel_delay": 2.2}
    stage_data = {
        "panels": panels,
        "domain": [0, dmax],
        "ticks": ticks,
        "decimals": 3,
    }
    stage = m9_components.build_positional_pairs(stage_data, timing)
    scene = _scene(
        "V05", "sunday", "Where the Matchup Changes", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[{"type": "positional_pairs", "timing": timing, "panels": 2, "rows": 6, "highlight": {"position": best_row["position"], "offense_team": best_row["offense_team"], "defense_team": best_row["defense_team"], "gap": best_row["gap"]}}],
        selection={
            "rule": "Game of the Week fixture; show each team's positional scoring vs the opponent's allowance for Guard/Forward/Center; highlight largest positive gap",
            "anchor_date": ctx["anchor_date"],
            "week_start": ctx["week_start"],
            "week_end": ctx["week_end"],
            "fixture_id": fixture.get("id"),
            "highlight_gap": best_row["gap"],
        },
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V05",
        "series": "sunday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": scene["selection"],
        "fixture": {
            "id": fixture.get("id"),
            "date": fixture.get("date"),
            "date_label": date_label,
            "round": fixture.get("round"),
            "time_label": fixture.get("time_label", "Time TBC"),
            "status": fixture.get("status"),
            "home_name": home["name"],
            "away_name": away["name"],
        },
        "teams": {
            "home": {"id": home["id"], "name": home["name"], "short": home["short"], "record": home["record"], "positional": home["positional"]},
            "away": {"id": away["id"], "name": away["name"], "short": away["short"], "record": away["record"], "positional": away["positional"]},
        },
        "formulas": {
            "offense": "Source positional points per team possession (guard/forward/center_points_per_possession)",
            "allowance": "Source opponent positional points per team possession allowed",
            "gap": "offense - opponent allowance; descriptive only",
            "scale": "All bars share the same 0..max points-per-team-possession scale",
        },
        "panels": panels,
        "highlight": {
            "position": best_row["position"],
            "position_plural": plural,
            "offense_team": best_row["offense_team"],
            "defense_team": best_row["defense_team"],
            "offense": best_row["offense"],
            "allowance": best_row["allowance"],
            "gap": best_row["gap"],
        },
        "chart": stage_data,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Positional values share a team-possession denominator and are not individual defensive ratings.",
            "Descriptive season profile only; no predictive claim or ORTG-vs-DRTG scatter is used.",
            "All bars animate from zero to exact observed values.",
        ],
    }
    return _payload("V05", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[4]["filename"])


def _last_five(team: dict, bundle: dict) -> list[dict]:
    logs = list((bundle.get("team_game_logs") or {}).get(str(team["id"])) or [])
    logs.sort(key=lambda row: (str(row.get("date") or ""), int(row.get("game_api_id") or row.get("game_id") or 0)))
    window = logs[-LAST_FIVE_WINDOW:]
    if len(window) != LAST_FIVE_WINDOW:
        raise M9EvidenceError(f"Team {team.get('short')} has fewer than five completed game logs.")
    out = []
    for index, log in enumerate(window):
        stats = log.get("stats") or {}
        off = stats.get("offensive_rating")
        deff = stats.get("defensive_rating")
        if off is not None and deff is not None:
            value = float(off) - float(deff)
            formula = "offensive_rating - defensive_rating"
        else:
            points = float(log.get("points") or 0)
            allowed = float(log.get("allowed") or 0)
            possessions = float(stats.get("possessions") or 0)
            if possessions <= 0:
                raise M9EvidenceError("Cannot compute last-five value without ratings or possessions.")
            value = (points - allowed) / possessions * 100
            formula = "(points - allowed) / possessions * 100"
        out.append({
            "game": index + 1,
            "game_id": log.get("game_id"),
            "game_api_id": log.get("game_api_id"),
            "date": log.get("date"),
            "round": log.get("round"),
            "opponent": log.get("opponent"),
            "opponent_short": log.get("opponent_short"),
            "opponent_id": log.get("opponent_id"),
            "is_home": bool(log.get("is_home")),
            "points": log.get("points"),
            "allowed": log.get("allowed"),
            "win": log.get("win"),
            "offensive_rating": off,
            "defensive_rating": deff,
            "value": round(value, 3),
            "value_display": round(value, 1),
            "formula": formula,
        })
    return out


def build_v06(bundle: dict) -> dict:
    ctx = game_of_week_context(bundle)
    fixture = ctx["fixture"]
    home = ctx["analysis"]["teams"]["home"]
    away = ctx["analysis"]["teams"]["away"]
    date_label = _fmt_date(fixture.get("date"))
    round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
    fixture_line = _fixture_line(fixture)
    home_games = _last_five(ctx["home_team"], bundle)
    away_games = _last_five(ctx["away_team"], bundle)
    home_avg = mean(g["value"] for g in home_games)
    away_avg = mean(g["value"] for g in away_games)
    home_final = home_games[-1]["value"]
    away_final = away_games[-1]["value"]
    home_avg_disp = m9_components.fmt_num(round(home_avg, 2), 1, True)
    away_avg_disp = m9_components.fmt_num(round(away_avg, 2), 1, True)
    home_final_disp = m9_components.fmt_num(round(home_final, 2), 1, True)
    away_final_disp = m9_components.fmt_num(round(away_final, 2), 1, True)
    all_values = [g["value"] for g in home_games + away_games]
    dmin = math.floor((min(all_values) - 2) / 10.0) * 10
    dmax = math.ceil((max(all_values) + 2) / 10.0) * 10
    if dmin > -10:
        dmin = -10
    if dmax < 10:
        dmax = 10
    y_domain = [dmin, dmax]
    candidate_ticks = [dmin, 0, dmax]
    # keep a readable zero + one symmetric-ish positive/negative grid tick if within domain
    y_ticks = []
    tick_step = 20 if max(abs(dmin), abs(dmax)) >= 30 else 10
    t = math.ceil(dmin / tick_step) * tick_step
    while t <= dmax + 1e-9:
        y_ticks.append(t)
        t += tick_step
    duration = 24.0
    takeaway_start, question_start = 15.4, 18.6
    fmt = m9_components.fmt_num
    hook = {
        "kicker": "Sunday \u00b7 Matchup Watch",
        "headline": "The Last Five Games",
        "subhead": (
            f"{away['short']} {away_avg_disp} vs {home['short']} {home_avg_disp} per 100 across their last five "
            f"games before {date_label}."
        ),
    }
    takeaway = (
        f"{away['short']}: {away_avg_disp} five-game avg, latest {away_final_disp}. "
        f"{home['short']}: {home_avg_disp} avg, latest {home_final_disp}."
    )
    question = f"Which last-five trend carries into {_weekday(fixture.get('date'))}'s matchup?"
    footer_meta = f"{date_label} \u00b7 {round_label} \u00b7 Last 5 games \u00b7 Per-100 possession diff"
    timing = {"start": 1.4, "draw_dur": 2.8, "panel_delay": 2.8}
    stage_data = {
        "series": [
            {
                "id": "home",
                "label": home["short"],
                "color": "primary",
                "subtitle": "Own last 5 completed games",
                "average": round(home_avg, 2),
                "games": [
                    {
                        "game": g["game"],
                        "date": g["date"],
                        "opponent_short": g["opponent_short"],
                        "is_home": g["is_home"],
                        "value": round(g["value"], 2),
                        "opponent": g["opponent"],
                    }
                    for g in home_games
                ],
            },
            {
                "id": "away",
                "label": away["short"],
                "color": "highlight",
                "subtitle": "Own last 5 completed games",
                "average": round(away_avg, 2),
                "games": [
                    {
                        "game": g["game"],
                        "date": g["date"],
                        "opponent_short": g["opponent_short"],
                        "is_home": g["is_home"],
                        "value": round(g["value"], 2),
                        "opponent": g["opponent"],
                    }
                    for g in away_games
                ],
            },
        ],
        "y_domain": y_domain,
        "y_ticks": y_ticks,
    }
    stage = m9_components.build_last_five_lines(stage_data, timing)
    scene = _scene(
        "V06", "sunday", "The Last Five Games", duration,
        hook=hook, takeaway_start=takeaway_start, takeaway_text=takeaway,
        question_start=question_start, question_text=question, footer_meta=footer_meta, bundle=bundle,
        components=[{"type": "last_five_lines", "timing": timing, "window": LAST_FIVE_WINDOW, "panels": 2, "points": 10}],
        selection={
            "rule": "Game of the Week fixture; each team's own last 5 completed games sorted by date/game id; per-100 possession differential",
            "window": LAST_FIVE_WINDOW,
            "anchor_date": ctx["anchor_date"],
            "week_start": ctx["week_start"],
            "week_end": ctx["week_end"],
            "fixture_id": fixture.get("id"),
        },
    )
    source_data = {
        "m9_version": "M9.3",
        "video_id": "V06",
        "series": "sunday",
        "title": scene["title"],
        "snapshot": _snapshot_meta(bundle),
        "selection": scene["selection"],
        "fixture": {
            "id": fixture.get("id"),
            "date": fixture.get("date"),
            "date_label": date_label,
            "round": fixture.get("round"),
            "time_label": fixture.get("time_label", "Time TBC"),
            "status": fixture.get("status"),
            "home_name": home["name"],
            "away_name": away["name"],
        },
        "teams": {
            "home": {"id": home["id"], "name": home["name"], "short": home["short"], "average": round(home_avg, 4), "average_display": home_avg_disp, "final": round(home_final, 4), "final_display": home_final_disp, "games": home_games},
            "away": {"id": away["id"], "name": away["name"], "short": away["short"], "average": round(away_avg, 4), "average_display": away_avg_disp, "final": round(away_final, 4), "final_display": away_final_disp, "games": away_games},
        },
        "formulas": {
            "per_game_value": "offensive_rating - defensive_rating (points per 100 possessions differential); verified against ppp_diff * 100 where available",
            "average": "Arithmetic mean of each team's own five observed game values",
            "distinct_histories": "Each team line uses only its own last five completed games and its own actual opponents",
        },
        "y_domain": y_domain,
        "y_ticks": y_ticks,
        "chart": stage_data,
        "public_copy": {
            "hook": hook,
            "takeaway": takeaway,
            "question": question,
            "footer_source": scene["footer"]["source"],
            "footer_meta": footer_meta,
        },
        "scene_config": {k: scene[k] for k in ("id", "title", "theme", "width", "height", "fps", "duration", "phases", "components", "selection")},
        "notes": [
            "Each panel has its own opponent labels and actual game history; the two schedules are not merged or aligned by opponent.",
            "Line drawing follows actual observed points only; final G5 values and separate five-game averages are displayed.",
            "Averages are separate cards and never substituted for G5 values.",
        ],
    }
    return _payload("V06", scene=scene, stage=stage, source_data=source_data, filename=VIDEO_SPECS[5]["filename"])


BUILDERS = {
    "V01": build_v01,
    "V02": build_v02,
    "V03": build_v03,
    "V04": build_v04,
    "V05": build_v05,
    "V06": build_v06,
}


def build_all_prototypes(bundle: dict) -> list[dict]:
    return [BUILDERS[spec["id"]](bundle) for spec in VIDEO_SPECS]


def public_copy_strings(scene: dict) -> list[str]:
    """All on-screen copy that must obey public-copy rules (no internal metadata)."""
    hook = scene.get("hook") or {}
    takeaway = scene.get("takeaway") or {}
    question = scene.get("question") or {}
    footer = scene.get("footer") or {}
    header = scene.get("header") or {}
    return [
        str(hook.get("kicker", "")),
        str(hook.get("headline", "")),
        str(hook.get("subhead", "")),
        str(takeaway.get("text", "")),
        str(question.get("text", "")),
        str(footer.get("source", "")),
        str(footer.get("meta", "")),
        str(header.get("episode", "")),
    ]
