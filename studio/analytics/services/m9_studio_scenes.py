"""M9.4 editable composition scenes, style validation and shared document builder.

A composition is a small deterministic scene graph. Each editable scene carries
its own copy, timing, transition/exit and theme tokens; chart scenes receive
template evidence resolved from the pinned compact dataset plus validated
controls. The resulting single HTML document is used identically for the live
preview iframe and the MP4 export.
"""
from __future__ import annotations

import copy
import html
import json
import math
import re
import statistics
import uuid
from datetime import datetime
from statistics import mean

from analytics.services import m9_components, m9_design
from analytics.services.m9_components import (
    bar_h_attrs,
    count_attrs,
    esc,
    fade_attrs,
    fmt_num,
    scale,
    svg_open,
    svg_text,
)
from analytics.services.m9_evidence import POSITION_KEYS
from analytics.services.m9_studio_data import (
    StudioConfigError,
    StudioDataError,
    get_template,
    resolve_template_data,
)

FPS = 30
WIDTH = 1080
HEIGHT = 1920
SCENE_KINDS = ["hook", "data", "close", "text"]
KIND_LABELS = {"hook": "Hook", "data": "Data Story", "close": "Takeaway & Question", "text": "Text Card"}
COPY_FIELDS = ["kicker", "headline", "subhead", "takeaway", "question", "footer_source", "footer_meta"]
COPY_LIMITS = {"kicker": 48, "headline": 92, "subhead": 190, "takeaway": 210, "question": 170, "footer_source": 140, "footer_meta": 170}
TRANSITIONS = ["cut", "fade", "slide-left", "slide-right", "slide-up", "zoom"]
EASINGS = ["ease-out-cubic", "ease-in-out-cubic", "ease-out-quint", "ease-in-out-quad", "linear"]
ANIMATIONS = ["stagger", "together"]
BACKGROUNDS = ["gradient", "solid", "grid"]
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _theme_style(series: str, kind: str) -> dict:
    t = m9_design.theme(series)
    sizes = {
        "hook": (82, 31, 29),
        "data": (56, 27, 27),
        "close": (60, 29, 30),
        "text": (76, 32, 31),
    }[kind]
    return {
        "bg_color": t["bg"],
        "surface_color": t["surface"],
        "primary_color": t["primary"],
        "highlight_color": t["highlight"],
        "secondary_color": t["secondary"],
        "text_color": t["text"],
        "muted_color": t["muted"],
        "grid_color": t["grid"],
        "background": "gradient",
        "logo_enabled": True,
        "font_scale": 1.0,
        "headline_size": sizes[0],
        "subtitle_size": sizes[1],
        "body_size": sizes[2],
    }


def _default_timing(kind: str) -> dict:
    return {
        "text_delay": 0.0,
        "visual_delay": 0.35 if kind == "hook" else (0.15 if kind == "data" else 0.0),
        "speed": 1.0,
        "easing": "ease-out-cubic",
        "animation": "stagger",
    }


def _default_transition(kind: str, index: int) -> dict:
    if index == 0:
        return {"transition": "cut", "transition_duration": 0.0, "exit": "fade", "exit_duration": 0.30}
    if kind == "close" or kind == "text":
        return {"transition": "slide-up", "transition_duration": 0.45, "exit": "fade", "exit_duration": 0.35}
    return {"transition": "fade", "transition_duration": 0.40, "exit": "fade", "exit_duration": 0.30}


# ---------------------------------------------------------------------------
# Data-driven copy and hero tiles
# ---------------------------------------------------------------------------

def _footer_source(source_meta: dict) -> str:
    return str(source_meta.get("footer_source") or "").strip() or "Source: Catch & Stats"


def _episode(template_key: str, source_meta: dict) -> str:
    season = str(source_meta.get("season_label") or source_meta.get("season_title") or "").replace("\u2013", "-").strip()
    return f"{template_key} \u00b7 {season}".strip(" \u00b7")


def _fixture_line(fixture: dict) -> str:
    date_label = fixture.get("date_label") or fixture.get("date") or "Date TBC"
    round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
    return " \u00b7 ".join(x for x in [date_label, round_label, fixture.get("time_label") or "Time TBC"] if x)


def _weekday(date_value: str) -> str:
    try:
        return datetime.fromisoformat(str(date_value)).strftime("%A")
    except (TypeError, ValueError):
        return "matchup"


def _v05_panels(home: dict, away: dict) -> list[dict]:
    panels = []
    for key, team, opponent, title in (
        ("home_offense", home, away, f"{home['short']} offense vs {away['short']} allowance"),
        ("away_offense", away, home, f"{away['short']} offense vs {home['short']} allowance"),
    ):
        rows = []
        for _pos_key, (off_key, def_key, label, plural) in POSITION_KEYS.items():
            off_value = (team.get("positional") or {}).get(off_key)
            allow_value = (opponent.get("positional") or {}).get(def_key)
            if off_value is None or allow_value is None:
                raise StudioDataError(f"V05 positional matchup is missing {label} scoring or allowance values for {team['short']} vs {opponent['short']} in the pinned dataset. Refresh data or choose another fixture.", details={"position": label, "offense_team": team["short"], "defense_team": opponent["short"]})
            rows.append({
                "position": label,
                "position_plural": plural,
                "offense": round(float(off_value), 4),
                "allowance": round(float(allow_value), 4),
                "gap": round(float(off_value) - float(allow_value), 4),
                "offense_team": team["short"],
                "defense_team": opponent["short"],
                "highlight": False,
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
    return panels


def _v05_highlight(panels: list[dict], highlight_position: str, highlight_team: str) -> dict:
    candidates = []
    for pidx, panel in enumerate(panels):
        if highlight_team == "home" and pidx != 0:
            continue
        if highlight_team == "away" and pidx != 1:
            continue
        for ridx, row in enumerate(panel["rows"]):
            if highlight_position != "auto" and row["position"] != highlight_position:
                continue
            candidates.append((pidx, ridx, row))
    if not candidates:
        raise StudioDataError(f"V05 highlight selection ({highlight_position}, {highlight_team}) matched no positional rows. Choose Auto or another combination.", details={"field": "highlight_position"})
    positive = [c for c in candidates if c[2]["gap"] > 0]
    chosen = max(positive or candidates, key=lambda c: (abs(c[2]["gap"]), -c[0], -c[1]))
    pidx, ridx, row = chosen
    row["highlight"] = True
    return {"panel_index": pidx, "row_index": ridx, "panel_key": panels[pidx]["key"], **{k: row[k] for k in ("position", "position_plural", "offense_team", "defense_team", "offense", "allowance", "gap")}}


def derive_copy_bundle(template_key: str, dataset: dict, controls: dict, source_meta: dict) -> dict:
    """Resolve evidence and derive all default public copy + hero tiles."""
    tpl = get_template(template_key)
    key = tpl["key"]
    resolved = resolve_template_data(key, dataset, controls)
    c = resolved["controls"]
    fmt = fmt_num
    source = _footer_source(source_meta)
    series_kicker = "Wednesday \u00b7 Stat Drop" if tpl["series"] == "wednesday" else "Sunday \u00b7 Matchup Watch"
    common = {"takeaway": "", "question": ""}
    if key == "V01":
        rows = resolved["rows"]
        leader = resolved["leader"]
        pool_size = resolved["pool_size"]
        leader_line = (
            f"{leader['short']} scores {fmt(leader['scored'], 3)} and allows {fmt(leader['allowed'], 3)} "
            f"points per possession \u2014 {fmt(leader['net_per_100'], 1, True)} per 100."
        )
        hook = {"kicker": series_kicker, "headline": tpl["title"], "subhead": leader_line, "takeaway": "", "question": "", "footer_source": source, "footer_meta": f"{len(rows)} of {pool_size} teams shown \u00b7 {leader['games_played']} games each \u00b7 Points per possession"}
        data = {"kicker": "Scored vs allowed", "headline": "Every possession, both ends", "subhead": f"{len(rows)} of {pool_size} teams shown \u00b7 {resolved['sort_note']} \u00b7 1.00 is a reference baseline, not a league average.", "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        close = {"kicker": series_kicker, "headline": tpl["title"], "subhead": f"{len(rows)} teams shown \u00b7 sorted by {c['sort_by'].replace('_', ' ')}", "takeaway": leader_line, "question": "Which team turns every possession into the biggest edge?", "footer_source": source, "footer_meta": hook["footer_meta"]}
        tiles = [
            {"label": "Highlighted team", "value": leader["short"], "sub": f"{leader['games_played']} GP \u00b7 {leader['wins']}-{leader['losses']}"},
            {"label": "Net per 100", "value": fmt(leader["net_per_100"], 1, True), "sub": "Scored minus allowed, per 100"},
            {"label": "Scored / possession", "value": fmt(leader["scored"], 3), "sub": "Points per possession"},
            {"label": "Allowed / possession", "value": fmt(leader["allowed"], 3), "sub": "Points allowed per possession"},
        ]
    elif key == "V02":
        pool = resolved["pool"]
        pool_size = resolved["pool_size"]
        median_usage = resolved["median_usage"]
        median_ts = resolved["median_ts"]
        highlights = resolved["highlights"]
        usage_leader = highlights[0][1]
        ts_leader = highlights[1][1]
        third = highlights[2][1]
        min_minutes = float(c["min_minutes"])
        hook = {
            "kicker": series_kicker,
            "headline": "Does Volume Equal Value?",
            "subhead": f"{usage_leader['name']} leads {pool_size} qualified players in usage ({fmt(usage_leader['usage_pct'], 1)}%) at {fmt(usage_leader['ts_pct'], 1)}% TS; pool median TS is {fmt(median_ts, 1)}%.",
            "takeaway": "", "question": "", "footer_source": source,
            "footer_meta": f"{pool_size} qualified players \u00b7 min 5 GP, {min_minutes:g}+ MPG \u00b7 Usage % vs true shooting %",
        }
        data = {"kicker": "Usage vs true shooting", "headline": "Usage vs True Shooting", "subhead": f"{pool_size} qualified players \u00b7 min 5 GP, {min_minutes:g}+ MPG \u00b7 reference lines are pool medians.", "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        close = {
            "kicker": series_kicker,
            "headline": "Does Volume Equal Value?",
            "subhead": f"{pool_size} qualified players \u00b7 min 5 GP, {min_minutes:g}+ MPG",
            "takeaway": f"{third['last']} pairs {fmt(third['usage_pct'], 1)}% usage with {fmt(third['ts_pct'], 1)}% TS; {usage_leader['last']} leads usage at {fmt(usage_leader['usage_pct'], 1)}% ({fmt(usage_leader['ts_pct'], 1)}% TS).",
            "question": "Volume or efficiency: which wins the next possession?",
            "footer_source": source, "footer_meta": hook["footer_meta"],
        }
        tiles = [
            {"label": "Qualified players", "value": str(pool_size), "sub": f"Min 5 GP \u00b7 {min_minutes:g}+ MPG"},
            {"label": "Median usage", "value": f"{fmt(median_usage, 1)}%", "sub": "Reference line from this pool"},
            {"label": "Median TS", "value": f"{fmt(median_ts, 1)}%", "sub": "Reference line from this pool"},
            {"label": "Top usage", "value": usage_leader["last"], "sub": f"{fmt(usage_leader['usage_pct'], 1)}% usage \u00b7 {fmt(usage_leader['ts_pct'], 1)}% TS"},
        ]
    elif key == "V03":
        pool = resolved["pool"]
        pool_size = resolved["pool_size"]
        shown = resolved["shown"]
        leader, second = shown[0], shown[1]
        threshold = int(c["min_attempts"])
        top_n = int(c["top_n"])
        hook = {
            "kicker": series_kicker,
            "headline": tpl["title"],
            "subhead": f"At least {threshold} three-point attempts. {leader['name']} leads {pool_size} qualified players at {fmt(leader['three_pct'], 1)}% ({int(round(leader['attempts']))} attempts).",
            "takeaway": "", "question": "", "footer_source": source,
            "footer_meta": f"{pool_size} qualified \u00b7 min 5 GP \u00b7 {threshold}+ 3PA \u00b7 3P% and attempts",
        }
        data = {"kicker": "Three-point accuracy", "headline": tpl["title"], "subhead": f"At least {threshold} three-point attempts \u00b7 top {top_n} of {pool_size} qualified shooters.", "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        close = {
            "kicker": series_kicker,
            "headline": tpl["title"],
            "subhead": f"Top {top_n} of {pool_size} qualified shooters \u00b7 {threshold}+ 3PA",
            "takeaway": f"{leader['name']} leads qualified shooters at {fmt(leader['three_pct'], 1)}% on {int(round(leader['attempts']))} attempts; {second['name']} is next at {fmt(second['three_pct'], 1)}%.",
            "question": "Who is the most trustworthy shooter from deep?",
            "footer_source": source, "footer_meta": hook["footer_meta"],
        }
        tiles = [
            {"label": "Attempt threshold", "value": f"{threshold}+ 3PA", "sub": "Explicit qualification filter"},
            {"label": "Qualified pool", "value": str(pool_size), "sub": "Min 5 GP source-qualified"},
            {"label": "Top shooter", "value": leader["last"], "sub": f"{leader['team_short']} \u00b7 {int(round(leader['attempts']))} 3PA"},
            {"label": "Best accuracy", "value": f"{fmt(leader['three_pct'], 1)}%", "sub": "Three-point percentage"},
        ]
    elif key == "V04":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        fixture_line = _fixture_line(fx)
        headline = f"{home['short']} vs {away['short']}"
        hook = {"kicker": series_kicker, "headline": headline, "subhead": f"Game of the Week \u00b7 {fixture_line}", "takeaway": "", "question": "", "footer_source": source, "footer_meta": f"{home['games_played']} / {away['games_played']} games \u00b7 {home['record']} vs {away['record']} \u00b7 Pace & points per possession"}
        data = {"kicker": "Game of the Week", "headline": headline, "subhead": fixture_line, "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        close = {
            "kicker": series_kicker, "headline": headline, "subhead": fixture_line,
            "takeaway": f"{away['short']} allows {fmt(away['allowed_ppp'], 3)} points per possession; {home['short']} allows {fmt(home['allowed_ppp'], 3)}.",
            "question": f"Which tempo wins: {home['short']}'s {fmt(home['pace'], 1)} or {away['short']}'s {fmt(away['pace'], 1)}?",
            "footer_source": source, "footer_meta": hook["footer_meta"],
        }
        tiles = [
            {"label": "Fixture", "value": headline, "sub": fixture_line},
            {"label": "Pace \u00b7 poss / 40", "value": f"{fmt(home['pace'], 1)} vs {fmt(away['pace'], 1)}", "sub": f"{home['short']} vs {away['short']}"},
            {"label": "Scored / possession", "value": f"{fmt(home['ppp'], 3)} vs {fmt(away['ppp'], 3)}", "sub": f"{home['short']} vs {away['short']}"},
            {"label": "Allowed / possession", "value": f"{fmt(home['allowed_ppp'], 3)} vs {fmt(away['allowed_ppp'], 3)}", "sub": f"{home['short']} vs {away['short']}"},
        ]
    elif key == "V05":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        panels = _v05_panels(home, away)
        hi = _v05_highlight(panels, c["highlight_position"], c["highlight_team"])
        fixture_line = _fixture_line(fx)
        headline = "Where the Matchup Changes"
        hook = {"kicker": series_kicker, "headline": headline, "subhead": f"{home['short']} vs {away['short']} \u00b7 {fx['date_label']} \u00b7 positional scoring vs opponent allowance on the same scale.", "takeaway": "", "question": "", "footer_source": source, "footer_meta": f"{fixture_line} \u00b7 Points per team possession \u00b7 Descriptive, not predictive"}
        data = {"kicker": "Positional matchup", "headline": headline, "subhead": f"{home['short']} vs {away['short']} \u00b7 {fixture_line} \u00b7 descriptive, not predictive", "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        takeaway = f"{hi['offense_team']} {hi['position_plural'].lower()} average {fmt(hi['offense'], 3)} points per team possession; {hi['defense_team']} allows {fmt(hi['allowance'], 3)}."
        close = {"kicker": series_kicker, "headline": headline, "subhead": f"{home['short']} vs {away['short']} \u00b7 {fx['date_label']}", "takeaway": takeaway, "question": "Which positional matchup would you attack first?", "footer_source": source, "footer_meta": hook["footer_meta"]}
        tiles = [
            {"label": "Fixture", "value": f"{home['short']} vs {away['short']}", "sub": fixture_line},
            {"label": "Emphasised gap", "value": fmt(hi["gap"], 3, True), "sub": f"{hi['offense_team']} {hi['position'].lower()} vs {hi['defense_team']} allowance"},
            {"label": f"{hi['offense_team']} {hi['position'].lower()} scoring", "value": fmt(hi["offense"], 3), "sub": "Points per team possession"},
            {"label": f"{hi['defense_team']} {hi['position'].lower()} allowed", "value": fmt(hi["allowance"], 3), "sub": "Points per team possession"},
        ]
    elif key == "V06":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        window = int(resolved["window"])
        word = {3: "Three", 4: "Four", 5: "Five"}[window]
        headline = f"The Last {word} Games"
        home_games, away_games = resolved["home_games"], resolved["away_games"]
        home_avg = mean(g["value"] for g in home_games)
        away_avg = mean(g["value"] for g in away_games)
        home_latest = home_games[-1]["value"]
        away_latest = away_games[-1]["value"]
        hd = fmt(round(home_avg, 2), 1, True)
        ad = fmt(round(away_avg, 2), 1, True)
        hl = fmt(round(home_latest, 2), 1, True)
        al = fmt(round(away_latest, 2), 1, True)
        fixture_line = _fixture_line(fx)
        hook = {"kicker": series_kicker, "headline": headline, "subhead": f"{away['short']} {ad} vs {home['short']} {hd} per 100 across their last {word.lower()} games before {fx['date_label']}.", "takeaway": "", "question": "", "footer_source": source, "footer_meta": f"{fixture_line} \u00b7 Last {window} completed games per team \u00b7 Per-100 possession differential"}
        data = {"kicker": "Recent form", "headline": headline, "subhead": f"Each team's own last {window} completed games \u00b7 points per 100 possessions differential", "takeaway": "", "question": "", "footer_source": source, "footer_meta": hook["footer_meta"]}
        close = {
            "kicker": series_kicker, "headline": headline, "subhead": f"{home['short']} vs {away['short']} \u00b7 {fx['date_label']}",
            "takeaway": f"{away['short']}: {ad} {word.lower()}-game avg, latest {al}. {home['short']}: {hd} avg, latest {hl}.",
            "question": f"Which recent trend carries into {_weekday(fx.get('date'))}'s matchup?",
            "footer_source": source, "footer_meta": hook["footer_meta"],
        }
        tiles = [
            {"label": f"{home['short']} \u00b7 {word.lower()}-game avg", "value": hd, "sub": f"Own last {window} completed games"},
            {"label": f"{away['short']} \u00b7 {word.lower()}-game avg", "value": ad, "sub": f"Own last {window} completed games"},
            {"label": f"{home['short']} \u00b7 latest", "value": hl, "sub": f"vs {home_games[-1]['opponent_short']} \u00b7 {home_games[-1]['date']}"},
            {"label": f"{away['short']} \u00b7 latest", "value": al, "sub": f"vs {away_games[-1]['opponent_short']} \u00b7 {away_games[-1]['date']}"},
        ]
    else:  # pragma: no cover - guarded by get_template
        raise StudioConfigError(f"Unsupported template: {key}")
    return {"template": tpl, "resolved": resolved, "hook": hook, "data": data, "close": close, "tiles": tiles}


def derived_copy_for_kind(copy_bundle: dict, kind: str, source_meta: dict) -> dict:
    if kind in ("hook", "data", "close"):
        return {f: copy_bundle[kind].get(f, "") for f in COPY_FIELDS}
    source = _footer_source(source_meta)
    return {
        "kicker": "Custom message",
        "headline": "Add your headline",
        "subhead": "Add supporting context here.",
        "takeaway": "",
        "question": "",
        "footer_source": source,
        "footer_meta": "Custom text scene",
    }


# ---------------------------------------------------------------------------
# Scene records / validation
# ---------------------------------------------------------------------------

def scene_frames(duration) -> int:
    try:
        number = float(duration)
    except (TypeError, ValueError):
        number = 0.0
    return max(1, int(round(number * FPS)))


def _scene_record(kind: str, copy_bundle: dict, source_meta: dict, template_key: str, index: int, duration: float | None = None, scene_id: str | None = None) -> dict:
    tpl = get_template(template_key)
    kind = kind if kind in SCENE_KINDS else "text"
    copy_data = derived_copy_for_kind(copy_bundle, kind, source_meta)
    return {
        "id": scene_id or f"sc-{kind}-{uuid.uuid4().hex[:8]}",
        "kind": kind,
        "label": KIND_LABELS[kind],
        "duration": float(duration if duration is not None else tpl["default_durations"].get(kind, 4.0 if kind == "text" else tpl["default_durations"]["data"])),
        "locked": False,
        "copy": copy_data,
        "manual_fields": [],
        "timing": _default_timing(kind),
        "transition": _default_transition(kind, index)["transition"],
        "transition_duration": _default_transition(kind, index)["transition_duration"],
        "exit": _default_transition(kind, index)["exit"],
        "exit_duration": _default_transition(kind, index)["exit_duration"],
        "style": _theme_style(tpl["series"], kind),
    }


def make_default_scenes(template_key: str, dataset: dict, controls: dict, source_meta: dict) -> list[dict]:
    bundle = derive_copy_bundle(template_key, dataset, controls, source_meta)
    kinds = ["hook", "data", "close"]
    return [_scene_record(kind, bundle, source_meta, template_key, i) for i, kind in enumerate(kinds)]


def make_scene_defaults(template_key: str, dataset: dict, controls: dict, source_meta: dict) -> dict:
    """Template defaults for adding a compatible scene of each kind."""
    bundle = derive_copy_bundle(template_key, dataset, controls, source_meta)
    tpl = get_template(template_key)
    out = {}
    for kind in SCENE_KINDS:
        sc = _scene_record(kind, bundle, source_meta, template_key, 1, scene_id=f"new-{kind}")
        if kind == "text":
            sc["label"] = "Text Card"
            sc["duration"] = 4.0
            sc["transition"] = "fade"
            sc["transition_duration"] = 0.4
            sc["exit"] = "fade"
            sc["exit_duration"] = 0.3
        elif kind == "data":
            sc["label"] = "Data Story 2"
        out[kind] = sc
    return out


SCENE_ALLOWED_KEYS = {"id", "kind", "label", "duration", "locked", "copy", "manual_fields", "timing", "transition", "transition_duration", "exit", "exit_duration", "style"}


def _num(value, default=None):
    if value is None or isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def normalize_style(raw: dict | None, series: str, kind: str) -> dict:
    base = _theme_style(series, kind)
    raw = raw if isinstance(raw, dict) else {}
    out = dict(base)
    for field in ("bg_color", "surface_color", "primary_color", "highlight_color", "secondary_color", "text_color", "muted_color", "grid_color"):
        value = raw.get(field, base[field])
        if not isinstance(value, str) or not HEX_RE.match(value.strip()):
            raise StudioConfigError(f"Style color {field} must be a 6-digit hex color such as #F97316 (got {value!r}).", field=f"style.{field}")
        out[field] = value.strip().upper()
    background = raw.get("background", base["background"])
    if background not in BACKGROUNDS:
        raise StudioConfigError(f"Background must be one of: {', '.join(BACKGROUNDS)} (got {background!r}).", field="style.background")
    out["background"] = background
    logo = raw.get("logo_enabled", base["logo_enabled"])
    if isinstance(logo, str):
        logo = logo.strip().lower() in ("1", "true", "yes", "on")
    if not isinstance(logo, bool):
        raise StudioConfigError("Logo visibility must be true or false.", field="style.logo_enabled")
    out["logo_enabled"] = logo
    for field, lo, hi, label in (
        ("font_scale", 0.8, 1.2, "Font scale"),
        ("headline_size", 40, 100, "Headline font size"),
        ("subtitle_size", 20, 40, "Subtitle font size"),
        ("body_size", 22, 38, "Body font size"),
    ):
        value = _num(raw.get(field, base[field]))
        if value is None or value < lo or value > hi:
            raise StudioConfigError(f"{label} must be between {lo:g} and {hi:g} (got {raw.get(field, base[field])!r}).", field=f"style.{field}")
        out[field] = round(value, 2)
    return out


def normalize_scene(raw: dict, template_key: str, index: int, *, series: str) -> dict:
    if not isinstance(raw, dict):
        raise StudioConfigError(f"Scene {index + 1} must be an object.", field="scenes")
    kind = str(raw.get("kind") or "").strip()
    if kind not in SCENE_KINDS:
        raise StudioConfigError(f"Scene {index + 1} kind must be one of: {', '.join(SCENE_KINDS)} (got {kind!r}).", field="scenes")
    sid = str(raw.get("id") or "").strip()
    if not sid or len(sid) > 64 or not re.match(r"^[A-Za-z0-9_-]+$", sid):
        raise StudioConfigError(f"Scene {index + 1} id must be a short stable identifier using letters, digits, '-' or '_'.", field="scenes")
    label = str(raw.get("label") or KIND_LABELS[kind]).strip()[:64] or KIND_LABELS[kind]
    duration = _num(raw.get("duration"))
    if duration is None or duration < 2.0 or duration > 20.0:
        raise StudioConfigError(f"Scene '{label}' duration must be between 2.0 and 20.0 seconds (got {raw.get('duration')!r}).", field="scenes")
    timing_raw = raw.get("timing") if isinstance(raw.get("timing"), dict) else {}
    timing = {}
    for field, lo, hi, label_txt in (("text_delay", 0.0, 3.0, "Text delay"), ("visual_delay", 0.0, 3.0, "Visual delay"), ("speed", 0.5, 2.0, "Animation speed")):
        value = _num(timing_raw.get(field, _default_timing(kind)[field]))
        if value is None or value < lo or value > hi:
            raise StudioConfigError(f"Scene '{label}' {label_txt} must be between {lo:g} and {hi:g} (got {timing_raw.get(field)!r}).", field="scenes")
        timing[field] = round(value, 2)
    easing = timing_raw.get("easing", "ease-out-cubic")
    if easing not in EASINGS:
        raise StudioConfigError(f"Scene '{label}' easing must be one of: {', '.join(EASINGS)}.", field="scenes")
    timing["easing"] = easing
    animation = timing_raw.get("animation", "stagger")
    if animation not in ANIMATIONS:
        raise StudioConfigError(f"Scene '{label}' animation must be one of: {', '.join(ANIMATIONS)}.", field="scenes")
    timing["animation"] = animation
    if kind == "hook" and timing["text_delay"] > 0.55:
        raise StudioConfigError(f"Scene '{label}' is the opening hook; text delay must be at most 0.55 seconds so the hook completes within 2 seconds.", field="scenes")
    max_delay = max(timing["text_delay"], timing["visual_delay"])
    if max_delay + 1.25 > duration:
        raise StudioConfigError(f"Scene '{label}' duration ({duration:g}s) is too short for its delay ({max_delay:g}s). Increase scene duration to at least {max_delay + 1.25:.2f}s or reduce the delay.", field="scenes")
    transition = str(raw.get("transition") or "cut")
    exit_name = str(raw.get("exit") or "cut")
    if transition not in TRANSITIONS:
        raise StudioConfigError(f"Scene '{label}' transition must be one of: {', '.join(TRANSITIONS)}.", field="scenes")
    if exit_name not in TRANSITIONS:
        raise StudioConfigError(f"Scene '{label}' exit must be one of: {', '.join(TRANSITIONS)}.", field="scenes")
    td = _num(raw.get("transition_duration", 0.0 if transition == "cut" else 0.4))
    ed = _num(raw.get("exit_duration", 0.0 if exit_name == "cut" else 0.3))
    if transition == "cut":
        td = 0.0
    elif td is None or td < 0.1 or td > 1.2:
        raise StudioConfigError(f"Scene '{label}' transition duration must be between 0.1 and 1.2 seconds.", field="scenes")
    if exit_name == "cut":
        ed = 0.0
    elif ed is None or ed < 0.1 or ed > 1.2:
        raise StudioConfigError(f"Scene '{label}' exit duration must be between 0.1 and 1.2 seconds.", field="scenes")
    if (td or 0) > duration / 2.0 + 1e-9 or (ed or 0) > duration / 2.0 + 1e-9:
        raise StudioConfigError(f"Scene '{label}' transition/exit duration cannot exceed half the scene duration ({duration / 2:.2f}s).", field="scenes")
    copy_raw = raw.get("copy") if isinstance(raw.get("copy"), dict) else {}
    copy_out = {}
    for field in COPY_FIELDS:
        value = copy_raw.get(field, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise StudioConfigError(f"Scene '{label}' copy field {field} must be text.", field="scenes")
        value = value.strip()
        limit = COPY_LIMITS[field]
        if len(value) > limit:
            raise StudioConfigError(f"Scene '{label}' {field.replace('_', ' ')} is {len(value)} characters; the limit is {limit} to keep the portrait layout readable. Shorten the copy.", field="scenes")
        copy_out[field] = value
    if not copy_out["headline"]:
        raise StudioConfigError(f"Scene '{label}' needs a non-empty headline/title.", field="scenes")
    if kind in ("data", "hook", "close", "text"):
        for field in ("kicker", "headline"):
            pass
    style = normalize_style(raw.get("style"), series, kind)
    locked = raw.get("locked", False)
    if isinstance(locked, str):
        locked = locked.strip().lower() in ("1", "true", "yes", "on")
    locked = bool(locked)
    manual_fields = raw.get("manual_fields", [])
    if not isinstance(manual_fields, list):
        manual_fields = []
    out = {
        "id": sid,
        "kind": kind,
        "label": label,
        "duration": round(duration, 3),
        "locked": locked,
        "copy": copy_out,
        "manual_fields": [f for f in manual_fields if f in COPY_FIELDS],
        "timing": timing,
        "transition": transition,
        "transition_duration": round(td or 0.0, 3),
        "exit": exit_name,
        "exit_duration": round(ed or 0.0, 3),
        "style": style,
    }
    source_key = raw.get("source_key")
    if source_key:
        key_text = str(source_key).strip()
        if len(key_text) > 80 or not re.match(r"^[A-Za-z0-9_-]+$", key_text):
            raise StudioConfigError(f"Scene '{label}' source_key must use letters, digits, '-' or '_' (max 80).", field="scenes")
        out["source_key"] = key_text
    return out


def normalize_scenes(raw_scenes, template_key: str, *, series: str | None = None) -> list[dict]:
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise StudioConfigError("A composition needs at least one scene.", field="scenes")
    if len(raw_scenes) > 12:
        raise StudioConfigError("A composition can contain at most 12 scenes.", field="scenes")
    if template_key == "CV" or re.match(r"^T(?:0[1-9]|1[0-9]|20)$", str(template_key or "")):
        if series not in ("wednesday", "sunday"):
            raise StudioConfigError("Stage-driven template compositions need a valid series (wednesday or sunday).", field="series")
        scene_series = series
    else:
        scene_series = get_template(template_key)["series"]
    scenes = []
    seen = set()
    for i, raw in enumerate(raw_scenes):
        sc = normalize_scene(raw, template_key, i, series=scene_series)
        if sc["id"] in seen:
            raise StudioConfigError(f"Scene id '{sc['id']}' is duplicated. Every scene needs a unique id.", field="scenes")
        seen.add(sc["id"])
        scenes.append(sc)
    total = sum(scene_frames(sc["duration"]) for sc in scenes) / FPS
    if total < 5.0 or total > 60.0:
        raise StudioConfigError(f"Total video duration must be between 5 and 60 seconds (got {total:.2f}s across {len(scenes)} scenes).", field="scenes")
    return scenes


def scenes_fingerprint(scenes: list[dict], controls: dict, editor_settings: dict | None = None) -> str:
    import hashlib
    payload = {"scenes": scenes, "controls": controls, "editor_settings": editor_settings or {}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def compute_manual_fields(scenes: list[dict], copy_bundle: dict, source_meta: dict) -> list[dict]:
    """Return scenes with manual_fields recomputed against current derived copy."""
    out = []
    for sc in scenes:
        sc2 = copy.deepcopy(sc)
        derived = derived_copy_for_kind(copy_bundle, sc["kind"], source_meta)
        if sc["kind"] == "text":
            sc2["manual_fields"] = [f for f in COPY_FIELDS if sc["copy"].get(f, "") != derived.get(f, "")]
        else:
            sc2["manual_fields"] = [f for f in COPY_FIELDS if sc["copy"].get(f, "") != derived.get(f, "")]
        out.append(sc2)
    return out


def reconcile_copy_fields(template_key: str, dataset: dict, source_meta: dict, new_controls: dict, old_controls: dict,
                          prev_scenes: list[dict] | None, scenes: list[dict], new_bundle: dict | None = None,
                          tracked: bool = False) -> list[dict]:
    """Separate auto-derived copy from genuine manual edits while controls change.

    If a copy field still equals the previous derived copy, it was not manually
    edited: it follows the new controls (e.g. a new fixture or threshold) and is
    updated automatically. Only fields that differ from the previous derived copy
    (or were already marked manual) stay manual and are preserved. Locked scenes
    are kept untouched in the same save.

    ``tracked=True`` is used by the Studio UI, which sends explicit
    ``manual_fields`` per scene (marking a field the moment the user edits it).
    That remains correct across multiple successive control changes where a
    previewed intermediate derived copy is already merged into the draft.
    """
    key = get_template(template_key)["key"]
    try:
        new_bundle = new_bundle or derive_copy_bundle(key, dataset, new_controls, source_meta)
    except Exception:  # noqa: BLE001
        new_bundle = None
    try:
        old_bundle = derive_copy_bundle(key, dataset, old_controls, source_meta)
    except Exception:  # noqa: BLE001
        old_bundle = new_bundle
    prev_by_id = {sc.get("id"): sc for sc in (prev_scenes or []) if isinstance(sc, dict) and sc.get("id")}
    out = []
    for sc in scenes:
        sc2 = copy.deepcopy(sc)
        kind = sc2.get("kind")
        prev = prev_by_id.get(sc2.get("id"))
        if kind == "text":
            sc2["manual_fields"] = [f for f in COPY_FIELDS if sc2["copy"].get(f, "") != derived_copy_for_kind(new_bundle, kind, source_meta).get(f, "")] if new_bundle else list(sc2.get("manual_fields") or [])
            out.append(sc2)
            continue
        if new_bundle is None:
            out.append(sc2)
            continue
        new_derived = derived_copy_for_kind(new_bundle, kind, source_meta)
        if prev is not None and prev.get("locked") and sc2.get("locked"):
            # A locked scene must remain byte-for-byte unchanged within the save.
            sc2["manual_fields"] = list(prev.get("manual_fields") or [])
            out.append(sc2)
            continue
        if prev is None or prev.get("kind") != kind:
            if tracked:
                manual = [f for f in COPY_FIELDS if f in set(sc2.get("manual_fields") or []) and sc2["copy"].get(f, "") != new_derived.get(f, "")]
                for field in COPY_FIELDS:
                    if field not in manual:
                        sc2["copy"][field] = new_derived.get(field, "")
            else:
                manual = [f for f in COPY_FIELDS if sc2["copy"].get(f, "") != new_derived.get(f, "")]
            sc2["manual_fields"] = manual
            out.append(sc2)
            continue
        old_derived = derived_copy_for_kind(old_bundle, kind, source_meta) if old_bundle else new_derived
        prev_manual = set(prev.get("manual_fields") or [])
        client_manual = set(sc2.get("manual_fields") or [])
        manual_fields: list[str] = []
        for field in COPY_FIELDS:
            val = sc2["copy"].get(field, "")
            new_val = new_derived.get(field, "")
            old_val = old_derived.get(field, "")
            if tracked:
                if field in client_manual:
                    if val == new_val:
                        sc2["copy"][field] = new_val
                    else:
                        manual_fields.append(field)
                else:
                    # Non-manual fields always follow the active evidence/controls,
                    # even if a prior preview merged an intermediate derived copy.
                    sc2["copy"][field] = new_val
                continue
            if field in prev_manual:
                if val == new_val:
                    sc2["copy"][field] = new_val
                else:
                    manual_fields.append(field)
            else:
                if val == old_val:
                    # Untouched generated copy follows the new data/fixture/threshold.
                    sc2["copy"][field] = new_val
                elif val == new_val:
                    pass
                else:
                    # Changed by the user since the last saved derived copy.
                    manual_fields.append(field)
        sc2["manual_fields"] = manual_fields
        out.append(sc2)
    return out


def sync_scenes_for_refresh(template_key: str, old_dataset: dict, new_dataset: dict, controls: dict, old_source_meta: dict, new_source_meta: dict, scenes: list[dict]) -> tuple[list[dict], list[dict]]:
    """Apply new derived copy to non-manual fields; keep manual edits and flag stale claims."""
    old_bundle = derive_copy_bundle(template_key, old_dataset, controls, old_source_meta)
    new_bundle = derive_copy_bundle(template_key, new_dataset, controls, new_source_meta)
    updated = []
    warnings = []
    for sc in scenes:
        sc2 = copy.deepcopy(sc)
        if sc["kind"] == "text":
            updated.append(sc2)
            continue
        old_copy = derived_copy_for_kind(old_bundle, sc["kind"], old_source_meta)
        new_copy = derived_copy_for_kind(new_bundle, sc["kind"], new_source_meta)
        manual = [f for f in COPY_FIELDS if sc["copy"].get(f, "") != old_copy.get(f, "")]
        for field in COPY_FIELDS:
            if field in manual:
                if old_copy.get(field) != new_copy.get(field):
                    warnings.append({
                        "scene_id": sc["id"],
                        "scene_label": sc.get("label") or sc["kind"],
                        "kind": sc["kind"],
                        "field": field,
                        "manual_value": sc["copy"].get(field, ""),
                        "old_derived": old_copy.get(field, ""),
                        "new_derived": new_copy.get(field, ""),
                        "message": f"Scene '{sc.get('label') or sc['kind']}' field '{field}' was manually edited to \u201c{sc['copy'].get(field, '')}\u201d. Refreshed evidence would now read: \u201c{new_copy.get(field, '')}\u201d. Your manual text was preserved \u2014 review it for stale claims.",
                    })
            else:
                sc2["copy"][field] = new_copy.get(field, sc["copy"].get(field, ""))
        sc2["manual_fields"] = manual
        updated.append(sc2)
    return updated, warnings


# ---------------------------------------------------------------------------
# Stage builders (template + controls + scene timing)
# ---------------------------------------------------------------------------

def _timing(scene: dict, dur: float, data_resolved: dict) -> dict:
    tm = scene["timing"]
    speed = max(0.5, min(2.0, float(tm["speed"])))
    visual_delay = float(tm["visual_delay"])
    together = tm["animation"] == "together"
    return {"speed": speed, "visual_delay": visual_delay, "together": together, "dur": dur, "scene": scene}


def _nice_domain(values: list[float], step: float, pad: float) -> tuple[list[float], list[float]]:
    lo = math.floor((min(values) - pad) / step) * step
    hi = math.ceil((max(values) + pad) / step) * step
    if hi <= lo:
        hi = lo + step
    ticks = []
    cur = lo
    while cur <= hi + 1e-9:
        ticks.append(round(cur, 6))
        cur += step
    return [lo, hi], ticks


def build_paired_bars_v01(data: dict, timing: dict) -> str:
    """Honest paired bars from a zero baseline for the V01 alternate chart type."""
    rows = data.get("rows") or []
    if not rows:
        raise StudioDataError("V01 paired bars require at least one team row.")
    dmin, dmax = float(data["domain"][0]), float(data["domain"][1])
    ticks = data.get("ticks") or [dmin, (dmin + dmax) / 2, dmax]
    start = float(timing.get("start", 0.6))
    stagger = float(timing.get("stagger", 0.5))
    reveal = float(timing.get("reveal", 0.9))
    decimals = int(data.get("decimals", 3))
    plot_l, plot_r = 204, 618
    vx1, vx2 = 688, 806
    top, bottom = 86, 640
    row_h = (bottom - top) / len(rows)
    parts = [svg_open()]
    parts.append(
        f'<g {fade_attrs(start, 0.45)}>'
        f'<circle cx="10" cy="21" r="8" fill="var(--m9-primary)"/>{svg_text(26, 30, "Scored", size=23, weight=700)}'
        f'<circle cx="164" cy="21" r="8" fill="var(--m9-highlight)"/>{svg_text(180, 30, "Allowed", size=23, weight=700, fill="#CBD5E1")}'
        f'{svg_text(868, 30, data.get("sort_note", "Sorted by net differential per 100"), size=20, weight=600, fill="var(--m9-muted)", anchor="end")}</g>'
    )
    parts.append(f'<g {fade_attrs(start + 0.15, 0.5)}>{svg_text(vx1, 66, "SCORED", size=18, weight=800, fill="var(--m9-primary)", anchor="middle")}{svg_text(vx2, 66, "ALLOWED", size=18, weight=800, fill="var(--m9-highlight)", anchor="middle")}</g>')
    grid = [f'<g {fade_attrs(start + 0.2, 0.5)}>']
    for tick in ticks:
        x = scale(tick, dmin, dmax, plot_l, plot_r)
        grid.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{top - 6}" x2="{x:.2f}" y2="{bottom + 4}"/>')
        grid.append(svg_text(x, bottom + 32, fmt_num(tick, data.get("tick_decimals", 2)), size=21, fill="var(--m9-muted)", weight=600, anchor="middle"))
    grid.append(svg_text(plot_r, bottom + 62, data.get("axis_label", "Points per possession"), size=22, weight=700, fill="var(--m9-muted)", anchor="end"))
    grid.append("</g>")
    parts.extend(grid)
    for i, row in enumerate(rows):
        y = top + i * row_h
        rst = start + 0.35 + i * stagger
        x1 = scale(row["scored"], dmin, dmax, plot_l, plot_r)
        x2 = scale(row["allowed"], dmin, dmax, plot_l, plot_r)
        hl = bool(row.get("highlight"))
        parts.append(f'<g data-row-id="{esc(row["id"])}" data-scored="{row["scored"]}" data-allowed="{row["allowed"]}">')
        if hl:
            parts.append(f'<rect x="0" y="{y + 2:.2f}" width="868" height="{row_h - 6:.2f}" rx="13" fill="rgba(var(--m9-primary-rgb),.10)" stroke="rgba(var(--m9-primary-rgb),.36)" stroke-width="1.5" {fade_attrs(rst, 0.4)}/>')
        parts.append(svg_text(8, y + row_h / 2 + 10, row["label"], size=27, weight=700, cls="m9-disp", attrs=fade_attrs(rst, 0.4)))
        by1 = y + row_h / 2 - 27
        by2 = y + row_h / 2 + 3
        parts.append(f'<rect x="{plot_l}" y="{by1:.2f}" width="{plot_r - plot_l}" height="19" rx="9.5" fill="rgba(255,255,255,.05)"/>')
        parts.append(f'<rect x="{plot_l}" y="{by1:.2f}" width="0" height="19" rx="9.5" fill="var(--m9-primary)" {bar_h_attrs(plot_l, x1, by1, 19, rst + 0.12, reveal)}/>')
        parts.append(f'<rect x="{plot_l}" y="{by2:.2f}" width="{plot_r - plot_l}" height="19" rx="9.5" fill="rgba(255,255,255,.05)"/>')
        parts.append(f'<rect x="{plot_l}" y="{by2:.2f}" width="0" height="19" rx="9.5" fill="var(--m9-highlight)" {bar_h_attrs(plot_l, x2, by2, 19, rst + 0.22, reveal)}/>')
        parts.append(f'<text x="{vx1}" y="{by1 + 17:.1f}" text-anchor="middle" font-size="28" font-weight="700" fill="var(--m9-text)" class="m9-disp" {count_attrs(row["scored"], decimals, rst + 0.15, reveal)}>{esc(fmt_num(row["scored"], decimals))}</text>')
        parts.append(f'<text x="{vx2}" y="{by2 + 17:.1f}" text-anchor="middle" font-size="28" font-weight="700" fill="#E2E8F0" class="m9-disp" {count_attrs(row["allowed"], decimals, rst + 0.25, reveal)}>{esc(fmt_num(row["allowed"], decimals))}</text>')
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def build_stage_html(template_key: str, resolved: dict, scene: dict) -> tuple[str, dict]:
    """Build the deterministic SVG stage for the resolved evidence + controls."""
    key = get_template(template_key)["key"]
    fmt = fmt_num
    dur = scene_frames(scene["duration"]) / FPS
    tm = _timing(scene, dur, resolved)
    speed, vd, together = tm["speed"], tm["visual_delay"], tm["together"]
    c = resolved["controls"]
    start = 0.50 + vd
    spare = max(0.8, dur - 0.65)  # leave a short reading beat at the end of the scene
    if key == "V01":
        rows = resolved["rows"]
        highlight_id = resolved["highlight_id"]
        values = [r["scored"] for r in rows] + [r["allowed"] for r in rows]
        if c["chart_type"] == "paired_bars":
            upper = max(1.25, math.ceil((max(values) + 0.05) * 20) / 20.0)
            domain = [0.0, upper]
            ticks = [round(x, 2) for x in [0.0, 0.25, 0.5, 0.75, 1.0, 1.25] if x <= upper + 1e-9]
        else:
            lo = min(0.98, round(min(values) - 0.02, 2))
            hi = max(1.20, round(max(values) + 0.02, 2))
            domain = [lo, hi]
            ticks = [t for t in [1.00, 1.05, 1.10, 1.15, 1.20] if lo <= t <= hi]
        reveal = max(0.45, min(1.15, 1.05 / speed))
        n = len(rows)
        available = max(0.5, spare - start - reveal)
        stagger = max(0.08, min(0.85 / speed, available / max(1, n - 1))) if n > 1 else 0.0
        if together:
            stagger = min(stagger, 0.08)
        stage_data = {
            "rows": [{"id": r["id"], "label": r["short"], "scored": r["scored"], "allowed": r["allowed"], "highlight": r["id"] == highlight_id} for r in rows],
            "domain": domain, "ticks": ticks, "reference": 1.00 if c["chart_type"] != "paired_bars" else None,
            "sort_note": resolved["sort_note"], "axis_label": "Points per possession", "decimals": 3, "tick_decimals": 2,
        }
        if stage_data["reference"] is None:
            stage_data.pop("reference")
        timing = {"start": start, "stagger": stagger, "reveal": reveal}
        if c["chart_type"] == "paired_bars":
            # paired bars start at zero, so a 1.00 reference line would be an axis tick rather than a pivot
            return build_paired_bars_v01({**stage_data, "reference": None}, timing), {"type": "paired_bars", "timing": timing, "rows": n}
        return m9_components.build_dumbbell(stage_data, timing), {"type": "dumbbell", "timing": timing, "rows": n}
    if key == "V02":
        pool = resolved["pool"]
        highlights = resolved["highlights"]
        min_minutes = float(c["min_minutes"])
        x_domain, x_ticks = _nice_domain([p["usage_pct"] for p in pool], 10.0, 2.0)
        y_domain, y_ticks = _nice_domain([p["ts_pct"] for p in pool], 10.0, 2.0)
        reveal_dur = max(1.0, min(2.8, 2.2 / speed))
        ref_start = start + reveal_dur + 0.35
        hl_start = ref_start + 0.85
        hl_step = max(0.75, min(2.0, (spare - hl_start - 0.6) / max(1, len(highlights))))
        hl_dur = max(0.45, min(0.9, 0.85 / speed))
        if together:
            hl_step = min(hl_step, 0.9)
        highlight_ids = {p["id"] for _role, p in highlights}
        if c["chart_type"] == "bubble":
            mins = [p["minutes"] for p in pool]
            mlo, mhi = min(mins), max(mins)
            def radius(p):
                if mhi <= mlo:
                    return 9.0
                return 5.2 + 8.3 * (float(p["minutes"]) - mlo) / (mhi - mlo)
        else:
            def radius(p):
                return 11.5 if p["id"] in highlight_ids else 5.2
        points = [
            {"id": p["id"], "x": round(p["usage_pct"], 3), "y": round(p["ts_pct"], 3), "r": round(radius(p), 2), "highlight": p["id"] in highlight_ids, "team": p["team_short"], "order": index}
            for index, p in enumerate(sorted(pool, key=lambda item: (item["usage_pct"], item["ts_pct"], item["name"], item["id"])))
        ]
        highlights_data = [{"id": p["id"], "x": round(p["usage_pct"], 3), "y": round(p["ts_pct"], 3)} for _role, p in highlights]
        callouts = []
        for role_title, p in highlights:
            gp = p.get("games_played")
            gp_text = f"{int(round(float(gp)))} GP" if gp is not None else ""
            if role_title == "Top usage":
                line1 = f"{fmt(p['usage_pct'], 1)}% usage"; line2 = f"{fmt(p['ts_pct'], 1)}% TS" + (f" \u00b7 {gp_text}" if gp_text else "")
            else:
                line1 = f"{fmt(p['ts_pct'], 1)}% TS"; line2 = f"{fmt(p['usage_pct'], 1)}% usage" + (f" \u00b7 {gp_text}" if gp_text else "")
            callouts.append({"id": p["id"], "title": role_title, "name": f"{p['last']} \u00b7 {p['team_short']}", "line1": line1, "line2": line2})
        stage_data = {
            "note": f"Qualified: min 5 GP \u00b7 {min_minutes:g}+ MPG \u00b7 {len(pool)} players",
            "points": points, "x_domain": x_domain, "x_ticks": x_ticks, "x_label": "Usage %", "x_suffix": "%", "x_tick_decimals": 0,
            "y_domain": y_domain, "y_ticks": y_ticks, "y_label": "True shooting %", "y_suffix": "%", "y_tick_decimals": 0,
            "ref_x": {"value": round(resolved["median_usage"], 3), "label": f"Median usage {fmt(resolved['median_usage'], 1)}%"},
            "ref_y": {"value": round(resolved["median_ts"], 3), "label": f"Median TS {fmt(resolved['median_ts'], 1)}%"},
            "highlights": highlights_data, "callouts": callouts,
        }
        timing = {"start": start, "reveal_dur": reveal_dur, "ref_start": ref_start, "highlight_start": hl_start, "highlight_step": hl_step, "highlight_dur": hl_dur}
        return m9_components.build_scatter(stage_data, timing), {"type": c["chart_type"], "timing": timing, "points": len(points), "highlighted": len(highlights_data)}
    if key == "V03":
        shown = resolved["shown"]
        highlight_id = resolved["highlight_id"]
        last_counts: dict[str, int] = {}
        for p in shown:
            last_counts[p["last"]] = last_counts.get(p["last"], 0) + 1
        pool_sorted = resolved["pool_sorted"]
        top_n = int(c["top_n"])
        # observed orderings over the same fixed displayed pool
        initial_order = sorted(shown, key=lambda p: (-p["attempts"], -p["three_pct"], p["name"], p["id"]))
        initial_ranks = {p["id"]: index for index, p in enumerate(initial_order)}
        is_reorder = c["chart_type"] == "ranked_reorder"
        rows = []
        for final_rank, p in enumerate(shown):
            rows.append({
                "id": p["id"], "label": p["last"] if last_counts.get(p["last"], 0) == 1 else p["name"],
                "sublabel": p["team_short"], "value": round(p["three_pct"], 1), "value_exact": p["three_pct"], "attempts": p["attempts"],
                "initial_rank": initial_ranks[p["id"]] if is_reorder else final_rank, "final_rank": final_rank,
                "highlight": p["id"] == highlight_id,
            })
        max_value = max(p["three_pct"] for p in shown)
        dmax = max(60.0, float(math.ceil(max_value / 10.0) * 10))
        ticks = [0, 20, 40, 60] if dmax <= 60 else list(range(0, int(dmax) + 1, 20))
        grow_dur = max(0.55, min(1.35, 1.15 / speed))
        stagger = max(0.05, min(0.22, 0.16 / speed))
        if together:
            stagger = min(stagger, 0.03)
        reorder_dur = max(0.45, min(1.8, 1.6 / speed))
        reorder_start = max(start + 2.5, spare - reorder_dur - 0.55) if is_reorder else spare - 0.35
        stage_data = {
            "rows": rows, "domain": [0, dmax], "ticks": ticks, "value_suffix": "%", "decimals": 1, "tick_decimals": 0,
            "initial_caption": "Ordered by 3PA (volume)" if is_reorder else "Ordered by 3P% (accuracy)",
            "final_caption": "Ordered by 3P% (accuracy)", "note": f"Top {top_n} of {resolved['pool_size']} qualified shooters",
        }
        timing = {"start": start, "grow_dur": grow_dur, "stagger": stagger, "reorder_start": reorder_start, "reorder_dur": reorder_dur}
        return m9_components.build_ranked_reorder(stage_data, timing), {"type": c["chart_type"], "timing": timing, "rows": len(rows), "initial_order": "3PA desc" if is_reorder else "3P% desc", "final_order": "3P% desc"}
    if key == "V04":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        highlight_metric = c["highlight_metric"]
        rows = [
            {"key": "ppp", "label": "Points per possession", "home": home["ppp"], "away": away["ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3, "signed": False},
            {"key": "allowed_ppp", "label": "Allowed per possession", "home": home["allowed_ppp"], "away": away["allowed_ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3, "signed": False},
            {"key": "net_per_100", "label": "Net per 100", "home": home["net_per_100"], "away": away["net_per_100"], "domain": [-15, 15], "ref": 0.0, "decimals": 1, "signed": True},
        ]
        if c["chart_type"] == "metric_focus":
            for row in rows:
                row["focus"] = row["key"] == highlight_metric
            focus_rows = [row for row in rows if row["key"] == highlight_metric]
            rows = focus_rows + [row for row in rows if row["key"] != highlight_metric]
        pace = {"label": "Pace", "unit": "Possessions per 40 min", "home": home["pace"], "away": away["pace"], "domain": [0, 90], "decimals": 1, "focus": highlight_metric == "pace" and c["chart_type"] == "metric_focus"}
        fixture_line = _fixture_line(fx)
        pace_delay = 0.50
        rows_delay = 1.0
        row_dur = max(0.6, min(1.2, 1.0 / speed))
        n = len(rows)
        available = max(0.35, spare - start - rows_delay - row_dur)
        row_stagger = max(0.25, min(2.3 / speed, available / max(1, n - 1))) if n > 1 else 0.0
        if together:
            row_stagger = min(row_stagger, 0.25)
        stage_data = {
            "home": {"name": home["short"], "short": home["short"], "record": home["record"]},
            "away": {"name": away["short"], "short": away["short"], "record": away["record"]},
            "fixture_line": fixture_line, "pace": pace, "rows": rows,
        }
        timing = {"start": start, "pace_delay": pace_delay, "rows_delay": rows_delay, "row_stagger": row_stagger, "row_dur": row_dur}
        return m9_components.build_head_to_head(stage_data, timing), {"type": c["chart_type"], "timing": timing, "fixture_id": fx["id"], "rows": len(rows), "highlight_metric": highlight_metric}
    if key == "V05":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        panels = _v05_panels(home, away)
        hi = _v05_highlight(panels, c["highlight_position"], c["highlight_team"])
        fixture_line = _fixture_line(fx)
        if c["chart_type"] == "gap_bars":
            rows = []
            for pidx, panel in enumerate(panels):
                for row in panel["rows"]:
                    prefix = panel["offense_team"][:3].upper()
                    rows.append({
                        "label": f"{prefix} {row['position'][0]}",
                        "value": row["gap"],
                        "color": "highlight" if row["highlight"] else ("primary" if pidx == 0 else "secondary"),
                    })
            maxabs = max(0.1, max(abs(row["gap"]) for row in rows))
            bound = math.ceil((maxabs + 0.04) * 10) / 10
            reveal = max(0.55, min(1.3, 1.0 / speed))
            n = len(rows)
            available = max(0.35, spare - start - reveal)
            stagger = max(0.06, min(0.55 / speed, available / max(1, n - 1))) if n > 1 else 0.0
            if together:
                stagger = min(stagger, 0.06)
            stage_data = {"rows": rows, "domain": [-bound, bound], "decimals": 3, "suffix": "", "note": "Scoring minus opponent allowance \u00b7 points per team possession"}
            timing = {"start": start, "dur": reveal, "stagger": stagger}
            return m9_components.build_vertical_bars(stage_data, timing), {"type": "gap_bars", "timing": timing, "rows": len(rows), "highlight": hi}
        all_values = [row["offense"] for panel in panels for row in panel["rows"]] + [row["allowance"] for panel in panels for row in panel["rows"]]
        dmax = max(0.7, math.ceil(max(all_values) * 10) / 10)
        ticks = [0.0, 0.2, 0.4, 0.6] if dmax <= 0.7 else [round(0.2 * i, 1) for i in range(0, int(round(dmax / 0.2)) + 1)]
        ticks = [t for t in ticks if t <= dmax + 1e-9]
        reveal = max(0.55, min(1.25, 1.0 / speed))
        n = 3
        rows_delay = 0.35
        available = max(0.35, spare - start - 1.25 - rows_delay - reveal)
        stagger = max(0.25, min(1.75 / speed, available / max(1, n - 1)))
        if together:
            stagger = min(stagger, 0.18)
        stage_data = {"panels": panels, "domain": [0, dmax], "ticks": ticks, "decimals": 3, "unit_label": "Points per team possession"}
        timing = {"start": start, "reveal": reveal, "stagger": stagger}
        return m9_components.build_positional_pairs(stage_data, timing), {"type": "positional_pairs", "timing": timing, "panels": 2, "rows": 6, "highlight": hi}
    if key == "V06":
        fx = resolved["fixture"]
        home, away = resolved["home"], resolved["away"]
        window = int(resolved["window"])
        home_games, away_games = resolved["home_games"], resolved["away_games"]
        home_avg = mean(g["value"] for g in home_games)
        away_avg = mean(g["value"] for g in away_games)
        all_values = [g["value"] for g in home_games + away_games]
        dmin = math.floor((min(all_values) - 2) / 10.0) * 10
        dmax = math.ceil((max(all_values) + 2) / 10.0) * 10
        if dmin > -10:
            dmin = -10
        if dmax < 10:
            dmax = 10
        y_domain = [dmin, dmax]
        y_ticks = []
        tick_step = 20 if max(abs(dmin), abs(dmax)) >= 30 else 10
        t = math.ceil(dmin / tick_step) * tick_step
        while t <= dmax + 1e-9:
            y_ticks.append(t)
            t += tick_step
        highlight_game = c["highlight_game"]
        def highlight_index(games):
            vals = [g["value"] for g in games]
            if highlight_game == "best":
                return max(range(len(vals)), key=lambda i: (vals[i], i))
            if highlight_game == "worst":
                return min(range(len(vals)), key=lambda i: (vals[i], i))
            return len(vals) - 1
        draw_dur = max(1.1, min(2.9, 2.8 / speed))
        panel_delay = max(0.7, min(2.6 / speed, spare - start - draw_dur - 1.15))
        if together:
            panel_delay = min(panel_delay, 0.65)
        series = []
        for sid, team, games, color in (("home", home, home_games, "primary"), ("away", away, away_games, "highlight")):
            series.append({
                "id": sid, "label": team["short"], "color": color,
                "subtitle": f"Own last {window} completed games",
                "average": round(mean(g["value"] for g in games), 2), "average_label": f"{window}-GAME AVG",
                "highlight_index": highlight_index(games),
                "games": [{"game": i + 1, "date": g["date"], "opponent_short": g["opponent_short"], "is_home": g["is_home"], "value": round(g["value"], 2), "opponent": g["opponent"]} for i, g in enumerate(games)],
            })
        stage_data = {"series": series, "y_domain": y_domain, "y_ticks": y_ticks, "show_lines": c["chart_type"] != "points"}
        timing = {"start": start, "draw_dur": draw_dur, "panel_delay": panel_delay}
        return m9_components.build_last_five_lines(stage_data, timing), {"type": c["chart_type"], "timing": timing, "window": window, "panels": 2, "points": 2 * window, "fixture_id": fx["id"]}
    raise StudioConfigError(f"Unsupported template: {key}")


# ---------------------------------------------------------------------------
# Composition HTML + shared runtime metadata
# ---------------------------------------------------------------------------

def composition_meta(scenes: list[dict]) -> dict:
    cursor = 0
    metas = []
    for sc in scenes:
        frames = scene_frames(sc["duration"])
        css_meta = {
            "id": sc["id"], "label": sc["label"], "kind": sc["kind"],
            "start_frame": cursor, "end_frame": cursor + frames, "frames": frames,
            "duration": round(frames / FPS, 6),
            "easing": sc["timing"]["easing"],
            "transition": sc["transition"], "transition_duration": float(sc["transition_duration"]),
            "exit": sc["exit"], "exit_duration": float(sc["exit_duration"]),
            "locked": bool(sc["locked"]),
        }
        metas.append(css_meta)
        cursor += frames
    return {"fps": FPS, "width": WIDTH, "height": HEIGHT, "total_frames": cursor, "duration": round(cursor / FPS, 6), "scenes": metas}


def _hex_rgb(value: str) -> str:
    value = value.lstrip("#")
    return f"{int(value[0:2], 16)},{int(value[2:4], 16)},{int(value[4:6], 16)}"


def _scene_vars(style: dict) -> str:
    rgb_primary = _hex_rgb(style["primary_color"])
    rgb_highlight = _hex_rgb(style["highlight_color"])
    rgb_secondary = _hex_rgb(style["secondary_color"])
    rgb_surface = _hex_rgb(style["surface_color"])
    scale = float(style["font_scale"])
    title = float(style["headline_size"]) * scale
    sub = float(style["subtitle_size"]) * scale
    body = float(style["body_size"]) * scale
    return ";".join([
        f"--m9-bg:{style['bg_color']}", f"--m9-surface:{style['surface_color']}", f"--m9-primary:{style['primary_color']}",
        f"--m9-primary-rgb:{rgb_primary}", f"--m9-highlight:{style['highlight_color']}", f"--m9-highlight-rgb:{rgb_highlight}",
        f"--m9-secondary:{style['secondary_color']}", f"--m9-secondary-rgb:{rgb_secondary}", f"--m9-text:{style['text_color']}",
        f"--m9-muted:{style['muted_color']}", f"--m9-grid:{style['grid_color']}", f"--m9-panel:rgba({rgb_surface},.72)",
        f"--m9-panel-border:rgba(148,163,184,.22)", f"--m9c-title-size:{title:.1f}px", f"--m9c-sub-size:{sub:.1f}px", f"--m9c-body-size:{body:.1f}px",
    ])


def _style_span(value: str) -> str:
    length = len(value or "")
    if length > 20:
        return "xlong"
    if length > 11:
        return "long"
    return ""


def _tile_html(tile: dict, start: float, dur: float, group: str = "visual") -> str:
    value = str(tile.get("value", ""))
    return (
        f'<div class="m9c-hero-tile" data-anim="fade-up" data-group="{group}" data-start="{start:.2f}" data-dur="{dur:.2f}">'
        f'<div class="lbl">{esc(tile.get("label", ""))}</div>'
        f'<div class="val {_style_span(value)}">{esc(value)}</div>'
        f'<div class="sub">{esc(tile.get("sub", ""))}</div></div>'
    )


def _header_html(scene: dict, style: dict, source_meta: dict, template_key: str) -> str:
    theme = m9_design.theme(get_template(template_key)["series"])
    logo = '<div class="m9-logo" role="img" aria-label="Catch &amp; Stats"></div>' if style["logo_enabled"] else ""
    return (
        f'<header class="m9-header" data-safe="header">'
        f'<div class="m9-brand">{logo}<div><div class="m9-wordmark">CATCH<b>&amp;</b>STATS</div><div class="m9-wordmark-sub">EuroLeague Basketball</div></div></div>'
        f'<div class="m9-series"><div class="m9-series-label">{esc(theme["series_label"])}</div><div class="m9-series-episode">{esc(_episode(template_key, source_meta))}</div></div>'
        f'</header>'
    )


def _footer_html(copy_data: dict, text_delay: float) -> str:
    return (
        f'<footer class="m9-footer" data-safe="footer">'
        f'<div class="m9-footer-source" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.30:.2f}" data-dur="0.45">{esc(copy_data.get("footer_source", ""))}</div>'
        f'<div class="m9-footer-meta" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.40:.2f}" data-dur="0.45">{esc(copy_data.get("footer_meta", ""))}</div>'
        f'</footer>'
    )


def _scene_shell(scene: dict, inner_html: str, template_key: str, source_meta: dict, copy_data: dict) -> str:
    style = scene["style"]
    bg = style["background"]
    return (
        f'<section class="m9-root m9c-scene m9c-bg-{bg}" data-scene-id="{esc(scene["id"])}" data-scene-kind="{esc(scene["kind"])}" '
        f'style="{_scene_vars(style)}">'
        f'<div class="m9-bg"></div><div class="m9-top-accent"></div>'
        f'<div class="m9-safe" id="m9-safe-{esc(scene["id"])}">'
        f'{_header_html(scene, style, source_meta, template_key)}{inner_html}'
        f'{_footer_html(copy_data, float(scene["timing"]["text_delay"]))}'
        f'</div></section>'
    )


def _scene_html(scene: dict, template_key: str, copy_bundle: dict, source_meta: dict) -> tuple[str, dict]:
    kind = scene["kind"]
    copy_data = scene["copy"]
    tm = scene["timing"]
    text_delay = float(tm["text_delay"])
    visual_delay = float(tm["visual_delay"])
    easing = tm["easing"]
    dur = scene_frames(scene["duration"]) / FPS
    info: dict = {"id": scene["id"], "kind": kind}
    if kind == "hook":
        tile_stagger = 0.10 if tm["animation"] == "stagger" else 0.02
        tiles = "".join(_tile_html(tile, visual_delay + 0.20 + i * tile_stagger, 0.50) for i, tile in enumerate(copy_bundle["tiles"]))
        inner = (
            f'<div class="m9c-home">'
            f'<section class="m9-hook" data-safe="hook">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.05:.2f}" data-dur="0.40">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9-headline {m9_design.headline_class(copy_data["headline"])}" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.25:.2f}" data-dur="0.65">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9-subhead" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.80:.2f}" data-dur="0.55">{esc(copy_data["subhead"])}</div>'
            f'</section>'
            f'<div class="m9c-hero-grid" data-safe="visual">{tiles}</div>'
            f'</div>'
        )
        info["visual_done"] = round(visual_delay + 0.20 + max(0, len(copy_bundle["tiles"]) - 1) * tile_stagger + 0.50, 2)
    elif kind == "data":
        stage_html, stage_info = build_stage_html(template_key, copy_bundle["resolved"], scene)
        info["stage"] = stage_info
        inner = (
            f'<section class="m9c-data-head" data-safe="hook">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.05:.2f}" data-dur="0.38">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-data-title" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.18:.2f}" data-dur="0.50">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9c-data-sub" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.45:.2f}" data-dur="0.45">{esc(copy_data["subhead"])}</div>'
            f'</section>'
            f'<main class="m9-stage m9-chart m9c-data-stage" data-safe="stage">{stage_html}</main>'
        )
    elif kind == "close":
        cards = (
            f'<div class="m9-card m9-takeaway" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.40:.2f}" data-dur="0.55">'
            f'<div class="m9-card-label">Takeaway</div><div class="m9-takeaway-text">{esc(copy_data["takeaway"])}</div></div>'
            f'<div class="m9-card m9-question" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.85:.2f}" data-dur="0.55">'
            f'<div class="m9-card-label">Your take</div><div class="m9-question-text">{esc(copy_data["question"])}</div></div>'
        )
        inner = (
            f'<div class="m9c-close" data-safe="close">'
            f'<section class="m9c-close-copy">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.05:.2f}" data-dur="0.40">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-close-title" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.15:.2f}" data-dur="0.50">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9c-close-sub" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.30:.2f}" data-dur="0.45">{esc(copy_data["subhead"])}</div>'
            f'</section>{cards}</div>'
        )
    else:  # text card
        extra = ""
        if copy_data.get("takeaway"):
            extra += f'<div class="m9-card m9-takeaway" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.65:.2f}" data-dur="0.50"><div class="m9-card-label">Note</div><div class="m9-takeaway-text">{esc(copy_data["takeaway"])}</div></div>'
        if copy_data.get("question"):
            extra += f'<div class="m9-card m9-question" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.90:.2f}" data-dur="0.50"><div class="m9-card-label">Prompt</div><div class="m9-question-text">{esc(copy_data["question"])}</div></div>'
        inner = (
            f'<div class="m9c-text-scene" data-safe="text">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.05:.2f}" data-dur="0.40">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-text-title" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.20:.2f}" data-dur="0.55">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9c-text-sub" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.55:.2f}" data-dur="0.50">{esc(copy_data["subhead"])}</div>'
            f'{extra}</div>'
        )
    shell = _scene_shell(scene, inner, template_key, source_meta, copy_data)
    return shell, info


COMPOSITION_CSS = """
.m9c-root{position:relative;width:1080px;height:1920px;overflow:hidden;background:#050a14}
.m9c-scene{position:absolute;left:0;top:0;width:1080px;height:1920px;display:none;transform-origin:center center}
.m9c-scene.m9c-active{display:block}
.m9c-scene .m9-logo{background-size:cover;background-position:center}
.m9c-scene.m9c-bg-solid .m9-bg{background:var(--m9-bg)}
.m9c-scene.m9c-bg-grid .m9-bg{background:linear-gradient(166deg,var(--m9-bg) 0%,#070f1d 52%,var(--m9-bg) 100%)}
.m9c-scene .m9-headline{font-size:var(--m9c-title-size);line-height:.95}
.m9c-scene .m9-subhead{font-size:var(--m9c-sub-size)}
.m9c-home{flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:20px}
.m9c-home .m9-hook{flex:none}
.m9c-hero-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;flex:none}
.m9c-hero-tile{background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:16px;padding:17px 18px 15px;min-width:0;overflow:hidden}
.m9c-hero-tile .lbl{font-family:var(--m9-font-display);font-size:17px;line-height:1.15;letter-spacing:.12em;text-transform:uppercase;color:var(--m9-primary);font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m9c-hero-tile .val{font-family:var(--m9-font-display);font-weight:800;font-size:44px;line-height:1.02;margin-top:8px;color:var(--m9-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m9c-hero-tile .val.long{font-size:33px}
.m9c-hero-tile .val.xlong{font-size:25px}
.m9c-hero-tile .sub{font-size:20px;line-height:1.25;color:var(--m9-muted);margin-top:6px;font-weight:500;overflow-wrap:anywhere}
.m9c-data-head{flex:none;min-height:0}
.m9c-data-head .m9-kicker{font-size:21px}
.m9c-data-title{font-family:var(--m9-font-display);font-size:var(--m9c-title-size);line-height:.98;font-weight:800;letter-spacing:-.6px;color:var(--m9-text);margin-top:5px;overflow-wrap:anywhere}
.m9c-data-sub{font-size:var(--m9c-sub-size);line-height:1.2;color:#CBD5E1;font-weight:500;margin-top:5px;overflow-wrap:anywhere}
.m9c-data-stage{flex:1 1 0;min-height:0;position:relative;display:flex;align-items:center;justify-content:center}
.m9c-data-stage > svg{display:block;width:100%;height:100%;overflow:visible}
.m9c-close{flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:17px}
.m9c-close-copy{flex:none;min-height:0}
.m9c-close-title,.m9c-text-title{font-family:var(--m9-font-display);font-size:var(--m9c-title-size);line-height:.98;font-weight:800;letter-spacing:-.5px;color:var(--m9-text);margin-top:6px;overflow-wrap:anywhere}
.m9c-close-sub,.m9c-text-sub{font-size:var(--m9c-sub-size);line-height:1.22;color:#CBD5E1;font-weight:500;margin-top:7px;overflow-wrap:anywhere}
.m9c-close .m9-card{padding:21px 23px 22px;border-radius:20px}
.m9c-close .m9-card-label{font-size:21px}
.m9c-close .m9-takeaway-text{font-size:calc(var(--m9c-body-size) + 1px);line-height:1.26}
.m9c-close .m9-question-text{font-size:calc(var(--m9c-body-size) + 5px);line-height:1.2}
.m9c-text-scene{flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:16px}
.m9c-text-scene .m9-card{padding:19px 22px 20px;border-radius:18px}
.m9c-text-scene .m9-takeaway-text{font-size:var(--m9c-body-size);line-height:1.26}
.m9c-text-scene .m9-question-text{font-size:calc(var(--m9c-body-size) + 3px);line-height:1.22}
"""


def composition_css() -> str:
    logo_uri = m9_design.official_logo_uri()
    return m9_design.base_css("wednesday") + "\n" + COMPOSITION_CSS.replace(
        ".m9c-scene .m9-logo{background-size:cover;background-position:center}",
        f'.m9c-scene .m9-logo{{background-size:cover;background-position:center;background-image:url("{logo_uri}")}}',
    )


def build_composition_document(template_key: str, dataset: dict, controls: dict, scenes: list[dict], source_meta: dict) -> tuple[str, dict]:
    """Build the single deterministic HTML document shared by preview and export."""
    key = get_template(template_key)["key"]
    scenes = normalize_scenes(scenes, key)
    copy_bundle = derive_copy_bundle(key, dataset, controls, source_meta)
    meta = composition_meta(scenes)
    scene_html_parts = []
    scene_info = {}
    for sc in scenes:
        html_part, info = _scene_html(sc, key, copy_bundle, source_meta)
        scene_html_parts.append(html_part)
        scene_info[sc["id"]] = info
    tpl = get_template(key)
    theme = m9_design.theme(tpl["series"])
    comp_meta = {**meta, "template": key, "series": tpl["series"], "title": tpl["title"], "scene_info": scene_info}
    meta_json = json.dumps(comp_meta, ensure_ascii=False).replace("</", "<\\/")
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=1080,height=1920,initial-scale=1">
<title>{esc(key)} - {esc(tpl['title'])}</title>
<style>{composition_css()}</style></head>
<body class="m9-page m9c-doc" data-theme="{esc(theme['key'])}">
<div class="m9c-root" id="m9c-root">{''.join(scene_html_parts)}</div>
<script>window.M9_COMPOSITION = {meta_json};</script>
<script>{composition_runtime_js()}</script>
</body></html>"""
    return doc, comp_meta


def composition_runtime_js() -> str:
    """Composition runtime: active-scene windows, transitions and shared clock."""
    return r"""
(function(){
  const COMP = window.M9_COMPOSITION || {fps:30, scenes:[], total_frames:0};
  const root = document.getElementById('m9c-root');
  const sceneEls = {};
  for (const sc of COMP.scenes || []) {
    sceneEls[sc.id] = document.querySelector('.m9c-scene[data-scene-id="' + sc.id + '"]');
  }
  function clamp01(v){ return Math.max(0, Math.min(1, v)); }
  function ease(name, x){
    x = clamp01(x);
    if (name === 'linear') return x;
    if (name === 'ease-in-out-cubic') return x < 0.5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2;
    if (name === 'ease-in-out-quad') return x < 0.5 ? 2*x*x : 1 - Math.pow(-2*x + 2, 2)/2;
    if (name === 'ease-out-quint') return 1 - Math.pow(1 - x, 5);
    return 1 - Math.pow(1 - x, 3);
  }
  function fixed(value, decimals, signed){
    const d = Math.max(0, parseInt(decimals || '1', 10));
    let v = Number(value);
    if (!isFinite(v)) v = 0;
    if (Math.abs(v) < 0.5 * Math.pow(10, -d)) v = 0;
    const text = v.toFixed(d);
    if (signed === '1' && v > 0) return '+' + text;
    return text;
  }
  function fmtCount(el, p, easeName){
    const from = parseFloat(el.dataset.from || '0');
    const final = parseFloat(el.dataset.final || '0');
    const pe = ease(easeName, p);
    const prefix = el.dataset.prefix || '';
    const suffix = el.dataset.suffix || '';
    el.style.opacity = p > 0 ? '1' : '0';
    if (p >= 1 && el.dataset.finalText !== undefined && el.dataset.finalText !== '') {
      el.textContent = prefix + el.dataset.finalText + suffix;
      return;
    }
    const v = from + (final - from) * pe;
    el.textContent = prefix + fixed(v, el.dataset.decimals || '1', el.dataset.signed || '0') + suffix;
  }
  function setBarH(el, p, easeName){
    const x0 = parseFloat(el.dataset.x0 || '0');
    const x1 = parseFloat(el.dataset.x1 || '0');
    const y = parseFloat(el.dataset.y || '0');
    const h = parseFloat(el.dataset.h || '0');
    const cur = x0 + (x1 - x0) * ease(easeName, p);
    el.setAttribute('x', Math.min(x0, cur).toFixed(2));
    el.setAttribute('width', Math.abs(cur - x0).toFixed(2));
    el.setAttribute('y', y.toFixed(2));
    el.setAttribute('height', h.toFixed(2));
    el.style.opacity = p > 0 ? '1' : '0';
  }
  function setBarV(el, p, easeName){
    const x = parseFloat(el.dataset.x || '0');
    const w = parseFloat(el.dataset.w || '0');
    const y0 = parseFloat(el.dataset.y0 || '0');
    const y1 = parseFloat(el.dataset.y1 || '0');
    const cur = y0 + (y1 - y0) * ease(easeName, p);
    el.setAttribute('x', x.toFixed(2));
    el.setAttribute('width', w.toFixed(2));
    el.setAttribute('y', Math.min(y0, cur).toFixed(2));
    el.setAttribute('height', Math.abs(cur - y0).toFixed(2));
    el.style.opacity = p > 0 ? '1' : '0';
  }
  function trackerPosition(el, t){
    let steps = [];
    try { steps = JSON.parse(el.dataset.steps || '[]'); } catch (e) { steps = []; }
    if (!steps.length) return null;
    if (t < steps[0].start) return {x: steps[0].x, y: steps[0].y, opacity: 0};
    let idx = 0;
    for (let i = 0; i < steps.length; i++) { if (t >= steps[i].start) idx = i; }
    const step = steps[idx];
    const prev = idx > 0 ? steps[idx - 1] : step;
    const trans = parseFloat(el.dataset.trans || '0.35');
    const k = idx > 0 ? ease('ease-in-out-cubic', clamp01((t - step.start) / trans)) : 1;
    const x = prev.x + (step.x - prev.x) * k;
    const y = prev.y + (step.y - prev.y) * k;
    let opacity = clamp01((t - steps[0].start) / 0.25);
    if (t > steps[steps.length - 1].end + 0.25) {
      opacity = clamp01(1 - (t - steps[steps.length - 1].end - 0.25) / 0.35);
    }
    return {x, y, opacity};
  }
  function renderNode(el, t, easeName, quiz) {
    const type = el.dataset.anim;
    const s = parseFloat(el.dataset.start || '0');
    const d = parseFloat(el.dataset.dur || '0.6');
    let p = !(d > 0) ? (t >= s ? 1 : 0) : clamp01((t - s) / d);
    const pe = ease(easeName, p);
    if (type === 'fade') {
      el.style.opacity = String(p);
    } else if (type === 'fade-in-out') {
      const inS = parseFloat(el.dataset.inStart || '0');
      const inD = parseFloat(el.dataset.inDur || '0.4');
      const pin = clamp01((t - inS) / Math.max(0.0001, inD));
      el.style.opacity = String(Math.min(pin, 1 - p));
    } else if (type === 'fade-up') {
      el.style.opacity = String(p);
      el.style.transform = 'translateY(' + ((1 - pe) * 18).toFixed(2) + 'px)';
    } else if (type === 'fade-left') {
      el.style.opacity = String(p);
      el.style.transform = 'translateX(' + ((1 - pe) * -24).toFixed(2) + 'px)';
    } else if (type === 'fade-right') {
      el.style.opacity = String(p);
      el.style.transform = 'translateX(' + ((1 - pe) * 24).toFixed(2) + 'px)';
    } else if (type === 'scale-in' || type === 'dot-in') {
      el.style.opacity = String(p);
      el.style.transform = 'scale(' + Math.max(0.001, 0.25 + 0.75 * pe).toFixed(4) + ')';
    } else if (type === 'count') {
      fmtCount(el, p, easeName);
    } else if (type === 'bar-h') {
      setBarH(el, p, easeName);
    } else if (type === 'bar-v') {
      setBarV(el, p, easeName);
    } else if (type === 'width-grow') {
      const x = parseFloat(el.dataset.x || '0');
      const w = parseFloat(el.dataset.width || '0');
      const y = parseFloat(el.dataset.y || '0');
      const h = parseFloat(el.dataset.height || '0');
      el.setAttribute('x', x.toFixed(2));
      el.setAttribute('y', y.toFixed(2));
      el.setAttribute('height', h.toFixed(2));
      el.setAttribute('width', Math.max(0, w * pe).toFixed(2));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'height-grow') {
      const x = parseFloat(el.dataset.x || '0');
      const w = parseFloat(el.dataset.width || '0');
      const y0 = parseFloat(el.dataset.y || '0');
      const h = parseFloat(el.dataset.height || '0');
      const cur = h * pe;
      el.setAttribute('x', x.toFixed(2));
      el.setAttribute('width', w.toFixed(2));
      el.setAttribute('y', (y0 + h - cur).toFixed(2));
      el.setAttribute('height', cur.toFixed(2));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'line-draw') {
      el.style.strokeDasharray = '1';
      el.style.strokeDashoffset = String(1 - ease(easeName === 'linear' ? 'linear' : 'ease-in-out-cubic', p));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'ref-line') {
      el.style.opacity = String(clamp01(p * 1.4));
      if (el.dataset.draw === '1') {
        el.style.strokeDasharray = '1';
        el.style.strokeDashoffset = String(1 - ease(easeName === 'linear' ? 'linear' : 'ease-in-out-cubic', p));
      }
    } else if (type === 'dot-x') {
      const x0 = parseFloat(el.dataset.x0 || '0');
      const x1 = parseFloat(el.dataset.x1 || '0');
      const y = parseFloat(el.dataset.y || '0');
      el.setAttribute('cx', (x0 + (x1 - x0) * pe).toFixed(2));
      el.setAttribute('cy', y.toFixed(2));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'dot-y') {
      const x = parseFloat(el.dataset.x || '0');
      const y0 = parseFloat(el.dataset.y0 || '0');
      const y1 = parseFloat(el.dataset.y1 || '0');
      el.setAttribute('cx', x.toFixed(2));
      el.setAttribute('cy', (y0 + (y1 - y0) * pe).toFixed(2));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'dumbbell-bar') {
      const xa = parseFloat(el.dataset.xa || '0');
      const xb = parseFloat(el.dataset.xb || '0');
      const xc = parseFloat(el.dataset.xc || String((xa + xb) / 2));
      const a = xc + (xa - xc) * pe;
      const b = xc + (xb - xc) * pe;
      el.setAttribute('x1', Math.min(a, b).toFixed(2));
      el.setAttribute('x2', Math.max(a, b).toFixed(2));
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'reorder') {
      const yi = parseFloat(el.dataset.yInitial || '0');
      const yf = parseFloat(el.dataset.yFinal || '0');
      const y = yi + (yf - yi) * ease(easeName === 'linear' ? 'linear' : 'ease-in-out-cubic', p);
      el.setAttribute('transform', 'translate(0,' + y.toFixed(2) + ')');
    } else if (type === 'radar-poly') {
      let pts = [];
      try { pts = JSON.parse(el.dataset.points || '[]'); } catch (e) { pts = []; }
      const cx = parseFloat(el.dataset.cx || '0');
      const cy = parseFloat(el.dataset.cy || '0');
      const out = pts.map(function(pt){ return (cx + (pt[0] - cx) * pe).toFixed(2) + ',' + (cy + (pt[1] - cy) * pe).toFixed(2); }).join(' ');
      el.setAttribute('points', out);
      el.style.opacity = String(p);
    } else if (type === 'percentile-arc') {
      const circ = parseFloat(el.dataset.circ || '0');
      const val = parseFloat(el.dataset.value || '0');
      el.style.strokeDasharray = circ.toFixed(3);
      el.style.strokeDashoffset = (circ * (1 - (val * pe) / 100)).toFixed(3);
      el.style.opacity = p > 0 ? '1' : '0';
    } else if (type === 'spotlight') {
      const finalR = parseFloat(el.dataset.r || '20');
      el.setAttribute('r', (finalR * (0.70 + 0.30 * pe)).toFixed(2));
      el.style.opacity = String(clamp01(p));
    } else if (type === 'tracker') {
      const pos = trackerPosition(el, t);
      if (pos) {
        el.setAttribute('cy', pos.y.toFixed(2));
        el.setAttribute('cx', pos.x.toFixed(2));
        el.style.opacity = String(pos.opacity);
      }
    } else if (type === 'quiz-answer') {
      if (t < s) { el.textContent = ''; el.style.opacity = '0'; }
      else { el.textContent = (quiz || {})[el.id] || ''; el.style.opacity = String(p); }
    } else if (type === 'line-label') {
      el.style.opacity = String(p);
    }
  }
  function applyShell(sc, el, localT) {
    const dur = sc.duration;
    let op = 1, tx = 0, ty = 0, sca = 1;
    const inD = sc.transition && sc.transition !== 'cut' ? Math.min(sc.transition_duration || 0, dur / 2) : 0;
    if (inD > 0 && localT < inD) {
      const k = clamp01(localT / inD);
      const e = ease('ease-out-cubic', k);
      if (sc.transition === 'fade') op = Math.min(op, 0.25 + 0.75 * e);
      else if (sc.transition === 'slide-left') { tx += (1 - e) * 90; }
      else if (sc.transition === 'slide-right') { tx += -(1 - e) * 90; }
      else if (sc.transition === 'slide-up') { ty += (1 - e) * 100; }
      else if (sc.transition === 'zoom') { sca *= 0.93 + 0.07 * e; op = Math.min(op, 0.35 + 0.65 * e); }
    }
    const outD = sc.exit && sc.exit !== 'cut' ? Math.min(sc.exit_duration || 0, dur / 2) : 0;
    if (outD > 0 && localT > dur - outD) {
      const k = clamp01((dur - localT) / outD);
      const e = ease('ease-out-cubic', k);
      if (sc.exit === 'fade') op = Math.min(op, 0.25 + 0.75 * e);
      else if (sc.exit === 'slide-left') { tx += -(1 - e) * 90; }
      else if (sc.exit === 'slide-right') { tx += (1 - e) * 90; }
      else if (sc.exit === 'slide-up') { ty += -(1 - e) * 100; }
      else if (sc.exit === 'zoom') { sca *= 0.93 + 0.07 * e; op = Math.min(op, 0.35 + 0.65 * e); }
    }
    el.style.opacity = String(op);
    el.style.transform = 'translate(' + tx.toFixed(2) + 'px,' + ty.toFixed(2) + 'px) scale(' + sca.toFixed(4) + ')';
  }
  const activeNodes = {};
  function nodesFor(sc, el) {
    if (!activeNodes[sc.id]) activeNodes[sc.id] = Array.from(el.querySelectorAll('[data-anim]'));
    return activeNodes[sc.id];
  }
  window.M9 = window.M9 || {};
  window.M9.composition = COMP;
  window.M9.sceneAtFrame = function(frame) {
    const f = Math.max(0, Math.min(COMP.total_frames - 1, frame));
    for (const sc of COMP.scenes) {
      if (f >= sc.start_frame && f < sc.end_frame) return sc;
    }
    return COMP.scenes[COMP.scenes.length - 1];
  };
  window.M9.renderFrameAt = function(frameFloat){
    const total = COMP.total_frames || 1;
    let f = Number(frameFloat);
    if (!isFinite(f)) f = 0;
    f = Math.max(0, Math.min(total - 1, f));
    let active = null;
    for (const sc of COMP.scenes) {
      const el = sceneEls[sc.id];
      if (!el) continue;
      const isActive = f >= sc.start_frame && f < sc.end_frame;
      if (!isActive) {
        el.classList.remove('m9c-active');
        el.style.opacity = '0';
        continue;
      }
      active = sc;
      el.classList.add('m9c-active');
      const localT = (f - sc.start_frame) / COMP.fps;
      for (const node of nodesFor(sc, el)) renderNode(node, localT, sc.easing || 'ease-out-cubic', {});
      applyShell(sc, el, localT);
    }
    return {frame: f, t: f / COMP.fps, scene_id: active ? active.id : null, scene_kind: active ? active.kind : null, local_t: active ? (f - active.start_frame) / COMP.fps : 0};
  };
  window.M9.renderFrame = function(frame){
    return window.M9.renderFrameAt(Math.round(Number(frame) || 0));
  };
  window.addEventListener('message', function(ev){
    const data = ev.data || {};
    if (data.type === 'm9-frame') {
      const state = window.M9.renderFrame(Number(data.frame) || 0);
      if (ev.source) ev.source.postMessage({type: 'm9-frame-applied', ...state}, '*');
    }
  });
  window.M9.renderFrame(0);
  if (window.parent && window.parent !== window) {
    window.parent.postMessage({type: 'm9-ready', total_frames: COMP.total_frames, duration: COMP.duration, fps: COMP.fps}, '*');
  }
})();
"""


COMPOSITION_LAYOUT_JS = r"""
() => {
  const T = window.M9_LAYOUT || {width: 1080, height: 1920, scale: 1, x: 0, y: 0};
  const safeEl = document.querySelector('.m9c-scene.m9c-active .m9-safe');
  if (!safeEl) return {issues: ['missing active safe area'], bounds: null, guides: 0, issue_count: 1};
  const safe = {
    left: T.x + 72 * T.scale, top: T.y + 180 * T.scale,
    right: T.x + 940 * T.scale, bottom: T.y + 1600 * T.scale,
    width: 868 * T.scale, height: 1420 * T.scale,
  };
  const issues = [];
  const safeRect = safeEl.getBoundingClientRect();
  const tol = 0.75 + Math.max(0, 1 - T.scale) * 0.8;
  if (Math.abs(safeRect.left - safe.left) > tol || Math.abs(safeRect.top - safe.top) > tol ||
      Math.abs(safeRect.width - safe.width) > tol || Math.abs(safeRect.height - safe.height) > tol) {
    issues.push({kind: 'safe-box-mismatch', got: {left: safeRect.left, top: safeRect.top, width: safeRect.width, height: safeRect.height}});
  }
  if (document.documentElement.scrollWidth > T.width + 1 || document.documentElement.scrollHeight > T.height + 1) {
    issues.push({kind: 'document-scroll', scrollWidth: document.documentElement.scrollWidth, scrollHeight: document.documentElement.scrollHeight});
  }
  const nodes = Array.from(safeEl.querySelectorAll('*'));
  function visible(el) {
    let node = el;
    while (node && node !== safeEl) {
      const st = window.getComputedStyle(node);
      if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.01) return false;
      node = node.parentElement;
    }
    return true;
  }
  for (const el of nodes) {
    const tag = el.tagName.toLowerCase();
    if (tag === 'defs' || tag === 'style' || tag === 'script') continue;
    if (!visible(el)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0.01 || rect.height <= 0.01) continue;
    const style = window.getComputedStyle(el);
    if (rect.left < safe.left - tol || rect.top < safe.top - tol ||
        rect.right > safe.right + tol || rect.bottom > safe.bottom + tol) {
      issues.push({
        kind: 'essential-outside-safe', tag: tag, cls: (el.getAttribute('class') || '').slice(0, 80),
        text: ((el.textContent || '') || '').trim().slice(0, 70),
        rect: {left: Math.round(rect.left * 10) / 10, top: Math.round(rect.top * 10) / 10, right: Math.round(rect.right * 10) / 10, bottom: Math.round(rect.bottom * 10) / 10},
      });
    }
    if (el.scrollWidth > el.clientWidth + 2 && style.overflow !== 'visible' && tag !== 'svg' && tag !== 'g') {
      const cls = (el.getAttribute('class') || '');
      if (!cls.includes('val') && !cls.includes('sub') && !cls.includes('lbl')) {
        issues.push({kind: 'text-scroll-overflow', tag: tag, cls: cls.slice(0, 80), text: ((el.textContent || '') || '').trim().slice(0, 70)});
      }
    }
  }
  return {issues: issues.slice(0, 40), issue_count: issues.length, bounds: {left: safeRect.left, top: safeRect.top, right: safeRect.right, bottom: safeRect.bottom}, guides: document.querySelectorAll('.m9-guides,[data-m9-guides]').length, text: (safeEl.innerText || '').replace(/\s+/g, ' ').trim()};
}
"""
