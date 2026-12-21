"""M9.6 Video Template Library: 20 reusable, evidence-driven video templates.

Each template composes native animated stages from the frozen validated bundle
and canonical idea evidence, then persists a normal stage-driven
``VideoComposition`` (template_key T01..T20) editable in the M9.4 timeline and
exportable through the existing bounded M9.4 renderer. No screenshots, invented
history, betting copy, ORTG-vs-DRTG scatter, quiz leaks or external calls.
"""
from __future__ import annotations

import copy
import html
import json
import math
import re
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from analytics.models import DataSnapshot
from analytics.services import m3, m4_catalog, m4_ideas, m5_matchups, m9_components, m9_convert, m9_convert_charts, m9_design, m9_evidence, m9_studio_data, m9_studio_scenes
from content.models import VideoComposition, VideoCompositionRevision

TZ = ZoneInfo("Europe/Athens")
TEMPLATE_VERSION = 1
FPS = 30
STYLE_KEYS = ["editorial", "punchy", "cinematic"]
QUAL_COMMON = "Evidence from the frozen validated snapshot; values are facts, not predictions."

TEMPLATE_SPECS: dict[str, dict] = {
    "T01": {
        "id": "T01", "title": "One Stat That Matters", "short_title": "One Stat", "series_scope": "both",
        "default_seconds": 15, "durations": [15, 30],
        "description": "A single evidence stat hero with context and supporting real findings. Works as the universal one-number format for any available idea.",
        "tags": ["quick", "single-stat", "hook", "universal"],
        "components": ["count-up", "text-reveal", "stat-hero"],
        "scene_order": ["hook", "stat_hero", "close"],
        "hook": "Idea headline and deck as a fast opening hook.",
        "closing_question": "Which number changes how you see the next game?",
        "evidence_requirements": ["Any available canonical idea with a numeric finding/headline derived from the frozen bundle."],
        "default_idea_id": 3, "adaptation": "idea_driven",
    },
    "T02": {
        "id": "T02", "title": "Top 5 Players", "short_title": "Top 5 Players", "series_scope": "wednesday",
        "default_seconds": 20, "durations": [20, 30],
        "description": "Five-player leaderboard with animated horizontal bars, exact values and a compact reading hold.",
        "tags": ["players", "ranking", "top-5", "leaderboard"],
        "components": ["bar-h", "count-up", "ranked-bars"],
        "scene_order": ["hook", "top5_ranked_bars", "close"],
        "hook": "Leaderboard headline and sample context.",
        "closing_question": "Who is your most trusted pick from this top five?",
        "evidence_requirements": ["Available player ranked_bar idea with at least five qualifying rows."],
        "default_idea_id": 13, "adaptation": "idea_driven",
    },
    "T03": {
        "id": "T03", "title": "Top 10 Rankings", "short_title": "Top 10 Rankings", "series_scope": "wednesday",
        "default_seconds": 30, "durations": [30, 45, 60],
        "description": "Ten-row ranking split across two readable five-row scenes so values stay legible on mobile.",
        "tags": ["ranking", "top-10", "leaderboard", "split-scenes"],
        "components": ["bar-h", "count-up", "ranked-bars"],
        "scene_order": ["hook", "ranks_1_5", "ranks_6_10", "close"],
        "hook": "Ranking headline and filter/sample context.",
        "closing_question": "Which rank surprises you most?",
        "evidence_requirements": ["Available ranked_bar idea with at least ten qualifying rows."],
        "default_idea_id": 36, "adaptation": "idea_driven",
    },
    "T04": {
        "id": "T04", "title": "Animated Scatter Analysis", "short_title": "Scatter Analysis", "series_scope": "both",
        "default_seconds": 25, "durations": [25, 30],
        "description": "Observed points reveal at their real coordinates with highlight tracker and up to three evidence callouts.",
        "tags": ["scatter", "correlation", "analysis", "callouts"],
        "components": ["dot-in", "spotlight", "tracker", "ref-line", "callout-cards"],
        "scene_order": ["hook", "scatter", "close"],
        "hook": "Scatter question and frozen sample.",
        "closing_question": "Which side of the chart matters most for the next game?",
        "evidence_requirements": ["Available scatter/quadrant idea with observed points and axis labels."],
        "default_idea_id": 1, "adaptation": "idea_driven",
    },
    "T05": {
        "id": "T05", "title": "Player vs Player", "short_title": "Player vs Player", "series_scope": "both",
        "default_seconds": 25, "durations": [25, 30],
        "description": "Two highlighted player profiles compared inside the real player scatter, with their actual measured values.",
        "tags": ["players", "comparison", "scatter", "head-to-head"],
        "components": ["dot-in", "spotlight", "tracker", "callout-cards"],
        "scene_order": ["hook", "player_scatter_callouts", "close"],
        "hook": "Player comparison headline and fixture/sample context.",
        "closing_question": "Which player profile would you trust in a close game?",
        "evidence_requirements": ["Available player scatter idea with at least two highlighted/labelled observations."],
        "default_idea_id": 20, "adaptation": "idea_driven",
    },
    "T06": {
        "id": "T06", "title": "Team vs Team", "short_title": "Team vs Team", "series_scope": "sunday",
        "default_seconds": 30, "durations": [30, 45, 60],
        "description": "A confirmed-fixture team comparison using the idea's native chart and the top verified upcoming matchup.",
        "tags": ["teams", "matchup", "fixture", "comparison"],
        "components": ["native-stage", "fixture-context", "callouts"],
        "scene_order": ["hook", "data_stage(s)", "close"],
        "hook": "Matchup headline with confirmed fixture context.",
        "closing_question": "Which team edge holds up when the game slows down?",
        "evidence_requirements": ["Available Sunday team idea and at least one confirmed upcoming fixture."],
        "default_idea_id": 48, "adaptation": "idea_driven_fixture",
    },
    "T07": {
        "id": "T07", "title": "Game of the Week", "short_title": "Game of the Week", "series_scope": "sunday",
        "default_seconds": 30, "durations": [30, 45, 60],
        "description": "The top-ranked confirmed upcoming fixture framed as Game of the Week with real team/player evidence.",
        "tags": ["sunday", "game-of-week", "fixture", "confirmed-upcoming"],
        "components": ["fixture-header", "native-stage", "callouts"],
        "scene_order": ["hook", "data_stage(s)", "close"],
        "hook": "Game of the Week headline with verified date, round and Time TBC.",
        "closing_question": "What decides the Game of the Week?",
        "evidence_requirements": ["Available Sunday team idea and a confirmed upcoming fixture ranked for the next Athens week."],
        "default_idea_id": 1, "adaptation": "idea_driven_fixture",
    },
    "T08": {
        "id": "T08", "title": "Three Games to Watch", "short_title": "Three Games", "series_scope": "sunday",
        "default_seconds": 60, "durations": [60],
        "description": "Weekly preview of the three highest-ranked confirmed upcoming fixtures, each with native head-to-head and positional matchup scenes.",
        "tags": ["sunday", "weekly-preview", "fixtures", "60s"],
        "components": ["head-to-head", "bar-h", "count-up", "positional-pairs", "ref-line"],
        "scene_order": ["hook", "game1_matchup", "game1_positions", "game2_matchup", "game2_positions", "game3_matchup", "game3_positions", "close"],
        "hook": "Three confirmed matchups with week range.",
        "closing_question": "Which of the three games decides your Sunday?",
        "evidence_requirements": ["At least three confirmed upcoming fixtures in the next Athens week and available team/positional data."],
        "default_idea_id": 1, "adaptation": "bundle_show",
    },
    "T09": {
        "id": "T09", "title": "Recent Form", "short_title": "Recent Form", "series_scope": "both",
        "default_seconds": 25, "durations": [25, 30],
        "description": "Rolling game-order line chart, recent-vs-baseline comparison or game scoring form with observed game points only.",
        "tags": ["form", "rolling", "game-order", "trend"],
        "components": ["line-draw", "dot-in", "ref-line", "last-five"],
        "scene_order": ["hook", "form_stage(s)", "close"],
        "hook": "Recent-form question with sample window.",
        "closing_question": "Which recent trend is more sustainable?",
        "evidence_requirements": ["Available rolling_lines idea, last-five player idea, or game-scoring line idea built from exact observed logs."],
        "default_idea_id": 53, "adaptation": "idea_driven",
    },
    "T10": {
        "id": "T10", "title": "The Biggest Improvers", "short_title": "Biggest Improvers", "series_scope": "wednesday",
        "default_seconds": 25, "durations": [25, 30],
        "description": "Before/after slope chart of observed season-over-season changes with highlighted movers.",
        "tags": ["improvement", "slope", "before-after", "history"],
        "components": ["line-draw", "slope-dots", "highlight-labels"],
        "scene_order": ["hook", "slope_stage", "close"],
        "hook": "Improvement question with compared seasons.",
        "closing_question": "Which jump is most sustainable?",
        "evidence_requirements": ["Available slope idea comparing observed player or team seasons."],
        "default_idea_id": 57, "adaptation": "idea_driven",
    },
    "T11": {
        "id": "T11", "title": "Team DNA", "short_title": "Team DNA", "series_scope": "both",
        "default_seconds": 30, "durations": [30, 45, 60],
        "description": "Radar, positional share, similarity, profile or small-multiple identity view of a team's statistical fingerprint.",
        "tags": ["team", "identity", "radar", "profile", "dna"],
        "components": ["radar-poly", "width-grow", "profile-bars", "small-multiple"],
        "scene_order": ["hook", "dna_stage(s)", "close"],
        "hook": "Team DNA question with real team/season context.",
        "closing_question": "Which trait defines this team's identity most?",
        "evidence_requirements": ["Available team radar/similarity/profile/stacked-share/category/small-multiple idea."],
        "default_idea_id": 81, "adaptation": "idea_driven",
    },
    "T12": {
        "id": "T12", "title": "Guess the Player", "short_title": "Guess Player", "series_scope": "sunday",
        "default_seconds": 20, "durations": [20, 30],
        "description": "Short blind player quiz: stat cards reveal without identities; answer appears only on the separate reveal scene.",
        "tags": ["quiz", "player", "secrecy", "reveal"],
        "components": ["quiz-cards", "fade-up", "answer-reveal"],
        "scene_order": ["hook", "quiz_question", "separate_reveal", "close"],
        "hook": "Quiz framing with no player identities.",
        "closing_question": "Which stat gave the player away?",
        "evidence_requirements": ["Available quiz_reveal player idea with separate left/right stat cards and answer."],
        "default_idea_id": 84, "adaptation": "quiz_pair",
    },
    "T13": {
        "id": "T13", "title": "Guess the Team", "short_title": "Guess Team", "series_scope": "wednesday",
        "default_seconds": 20, "durations": [20, 30],
        "description": "Clue-based team quiz; clues animate in, the team identity stays hidden until the separate reveal scene.",
        "tags": ["quiz", "team", "clues", "secrecy", "reveal"],
        "components": ["clue-list", "fade-up", "answer-reveal"],
        "scene_order": ["hook", "quiz_clues", "separate_reveal", "close"],
        "hook": "Three-clue quiz framing with no team identity.",
        "closing_question": "Which clue gave the team away?",
        "evidence_requirements": ["Available clue_reveal team idea with clues and a hidden answer."],
        "default_idea_id": 85, "adaptation": "quiz_pair",
    },
    "T14": {
        "id": "T14", "title": "Blind Comparison", "short_title": "Blind Comparison", "series_scope": "sunday",
        "default_seconds": 30, "durations": [30, 45],
        "description": "Longer blind player comparison: two stat cards without names, then a separate reveal and closing question.",
        "tags": ["quiz", "players", "comparison", "secrecy", "reveal"],
        "components": ["quiz-cards", "fade-up", "answer-reveal"],
        "scene_order": ["hook", "blind_comparison", "separate_reveal", "close"],
        "hook": "Blind comparison framing with no identities.",
        "closing_question": "Which line of the stat sheet separates the two players?",
        "evidence_requirements": ["Available quiz_reveal player idea with left/right stat cards and a hidden answer."],
        "default_idea_id": 84, "adaptation": "quiz_pair",
    },
    "T15": {
        "id": "T15", "title": "Career Evolution", "short_title": "Career Evolution", "series_scope": "wednesday",
        "default_seconds": 30, "durations": [30, 45],
        "description": "Player career arc across observed completed seasons with labelled final value, reference line and markers.",
        "tags": ["career", "history", "player", "line-chart"],
        "components": ["line-draw", "dot-in", "ref-line", "count-up"],
        "scene_order": ["hook", "career_line", "career_markers", "close"],
        "hook": "Career question and season span.",
        "closing_question": "What does this arc tell us about what comes next?",
        "evidence_requirements": ["Available player line_series idea across completed career seasons (assist %, minutes, TS% or scoring)."],
        "default_idea_id": 40, "adaptation": "idea_driven",
    },
    "T16": {
        "id": "T16", "title": "EuroLeague Evolution", "short_title": "EuroLeague Evolution", "series_scope": "wednesday",
        "default_seconds": 45, "durations": [45, 60],
        "description": "League-level historical timeline or completed-season line chart with era band, references and real milestone findings.",
        "tags": ["league", "history", "timeline", "evolution"],
        "components": ["line-draw", "band-header", "dot-in", "ref-line"],
        "scene_order": ["hook", "history_stage(s)", "history_findings", "close"],
        "hook": "League evolution question with historical range.",
        "closing_question": "What does the long-run trend tell us about today?",
        "evidence_requirements": ["Available league timeline or completed-season line_series idea."],
        "default_idea_id": 10, "adaptation": "idea_driven",
    },
    "T17": {
        "id": "T17", "title": "Animated Ranking Race", "short_title": "Ranking Race", "series_scope": "wednesday",
        "default_seconds": 30, "durations": [30, 45],
        "description": "Observed time-series ranking race: the same top-eight team pool reorders between two completed seasons' actual regular-season wins.",
        "tags": ["ranking-race", "observed-history", "teams", "reorder"],
        "components": ["ranked-reorder", "bar-h", "count-up", "reorder"],
        "scene_order": ["hook", "observed_ranking_race", "who_moved", "close"],
        "hook": "Ranking-race question citing both completed seasons.",
        "closing_question": "Which mover is best placed to repeat it?",
        "evidence_requirements": ["Two recent completed seasons with team wins for at least eight common teams in the local history cache."],
        "default_idea_id": 80, "adaptation": "bundle_show_observed_history",
    },
    "T18": {
        "id": "T18", "title": "Positional Matchup", "short_title": "Positional Matchup", "series_scope": "sunday",
        "default_seconds": 30, "durations": [30, 45, 60],
        "description": "Guard/forward/center or positional scoring-vs-allowance comparison for a confirmed upcoming fixture.",
        "tags": ["positional", "matchup", "guards", "forwards", "centers"],
        "components": ["width-grow", "paired-bars", "count-up", "callouts"],
        "scene_order": ["hook", "positional_stage(s)", "close"],
        "hook": "Positional matchup question with confirmed fixture.",
        "closing_question": "Which position group decides the matchup?",
        "evidence_requirements": ["Available Sunday positional share/edge idea (guards, forwards, centers) and a confirmed upcoming fixture."],
        "default_idea_id": 48, "adaptation": "idea_driven_fixture",
    },
    "T19": {
        "id": "T19", "title": "Statistical Outliers", "short_title": "Outliers", "series_scope": "both",
        "default_seconds": 20, "durations": [20, 30],
        "description": "Fast scatter/outlier spotlight with observed dots, highlight rings, tracker and callout cards.",
        "tags": ["outliers", "scatter", "spotlight", "quick"],
        "components": ["dot-in", "spotlight", "tracker", "callout-cards"],
        "scene_order": ["hook", "scatter_outliers", "close"],
        "hook": "Outlier question with frozen sample.",
        "closing_question": "Which outlier is signal rather than noise?",
        "evidence_requirements": ["Available scatter or quadrant idea with observed points and highlighted observations."],
        "default_idea_id": 1, "adaptation": "idea_driven",
    },
    "T20": {
        "id": "T20", "title": "Weekly Statistical Discoveries", "short_title": "Weekly Discoveries", "series_scope": "both",
        "default_seconds": 45, "durations": [45, 60],
        "description": "Three distinct real evidence discoveries in one episode, each with its native animated stage and frozen source line.",
        "tags": ["weekly", "roundup", "discoveries", "multi-idea", "45s"],
        "components": ["native-stages", "count-up", "line-draw", "dot-in"],
        "scene_order": ["hook", "discovery_1", "discovery_2", "discovery_3", "close"],
        "hook": "Three findings framing from the frozen snapshot.",
        "closing_question": "Which discovery changes your read of the week?",
        "evidence_requirements": ["At least three available non-quiz ideas in the template's series whose native stages are compact enough to fit 45s; quiz ideas are excluded to keep secrecy."],
        "default_idea_id": 1, "adaptation": "bundle_show_idea_pool",
    },
}

TEMPLATE_ORDER = [f"T{i:02d}" for i in range(1, 21)]
QUIZ_TEMPLATE_IDS = {"T12", "T13", "T14"}
BUNDLE_SHOW_IDS = {"T08", "T17"}
SINGLE_IDEA_TEMPLATE_IDS = set(TEMPLATE_ORDER) - BUNDLE_SHOW_IDS - {"T20"}
FIXTURE_TEMPLATES = {"T06", "T07", "T18"}


class TemplateError(ValueError):
    code = "template_error"

    def __init__(self, message: str, *, code: str = "template_error", status: int = 422, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.details = details or {}


def is_template_key(key: str | None) -> bool:
    return bool(key) and str(key).upper() in TEMPLATE_SPECS


def get_spec(template_id: str) -> dict:
    tid = str(template_id or "").upper()
    if tid not in TEMPLATE_SPECS:
        raise TemplateError(f"Unknown video template “{template_id}”. Choose one of {', '.join(TEMPLATE_ORDER)}.", code="invalid_template", status=404)
    return TEMPLATE_SPECS[tid]


def registry_rows() -> list[dict]:
    return list(m4_catalog.load_registry())


def registry_map() -> dict[int, dict]:
    return {int(row["id"]): row for row in registry_rows()}


def _one_line(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _plain(value) -> str:
    return m9_convert._strip_html(value)


# ---------------------------------------------------------------------------
# Evidence and compatibility
# ---------------------------------------------------------------------------

def candidate_template_ids(row: dict) -> list[str]:
    """Explicit candidate rules (actual compatibility is confirmed by compile)."""
    iid = int(row["id"]); ct = row.get("chart_type"); et = row.get("entity_type"); series = row.get("series"); calc = row.get("calculation") or ""
    ids: list[str] = ["T01"]
    if iid == 84:
        ids += ["T12", "T14"]
    if iid == 85:
        ids += ["T13"]
    if ct == "ranked_bar":
        ids.append("T03")
        if et == "player":
            ids.append("T02")
        if et == "team":
            ids.append("T17")
    if ct in ("scatter", "quadrant"):
        ids += ["T04", "T19"]
        if et == "player" and ct == "scatter":
            ids.append("T05")
    if series == "sunday":
        ids.append("T08")
        if et == "team":
            ids += ["T06", "T07"]
    if iid in (41, 46, 47, 48, 49):
        ids.append("T18")
    if calc in ("player_last5_scoring", "player_last5_ts", "player_game_scoring") or ct == "rolling_lines":
        ids.append("T09")
    if ct == "slope":
        ids.append("T10")
    if et == "team" and ct in ("radar", "similarity", "profile_card", "stacked_share", "category_combo", "small_multiple"):
        ids.append("T11")
    if et == "player" and ct == "line_series" and iid in (40, 58, 59, 74):
        ids.append("T15")
    if et == "league" and ct in ("timeline", "line_series"):
        ids.append("T16")
    if iid not in (84, 85):
        ids.append("T20")
    out = []
    for tid in ids:
        if tid in TEMPLATE_SPECS and tid not in out:
            out.append(tid)
    return out


def recommended_template_ids(row: dict, supported: list[str]) -> list[str]:
    iid = int(row["id"]); ct = row.get("chart_type"); et = row.get("entity_type"); series = row.get("series"); calc = row.get("calculation") or ""
    sup = set(supported)
    if iid == 84:
        rec = ["T14", "T12"]
    elif iid == 85:
        rec = ["T13"]
    elif "T10" in sup:
        rec = ["T10"]
    elif iid in (41, 46, 47, 48, 49) and "T18" in sup:
        rec = ["T18"]
    elif "T15" in sup:
        rec = ["T15"]
    elif "T16" in sup:
        rec = ["T16"]
    elif "T09" in sup:
        rec = ["T09"]
    elif "T11" in sup and et == "team" and ct in ("radar", "similarity", "profile_card", "stacked_share", "category_combo", "small_multiple"):
        rec = ["T11"]
    elif ct == "ranked_bar":
        if et == "player":
            rec = ["T02", "T03"] if "T02" in sup else ["T03"]
        else:
            rec = ["T03"]
            if iid == 80 and "T17" in sup:
                rec.insert(1, "T17")
    elif ct in ("scatter", "quadrant"):
        if et == "player" and ct == "scatter" and "T05" in sup:
            rec = ["T05", "T04"]
        else:
            rec = ["T04"]
    elif series == "sunday" and et == "team":
        rec = ["T06", "T07"] if "T06" in sup else (["T07"] if "T07" in sup else ["T01"])
    else:
        rec = ["T01"]
    rec = [tid for tid in rec if tid in sup]
    if not rec:
        rec = [supported[0]] if supported else []
    return rec[:2]


def _fixture_by_id(bundle: dict, fixture_id) -> dict:
    try:
        fid = int(fixture_id)
    except (TypeError, ValueError) as exc:
        raise TemplateError("fixture_id must be an integer.", code="invalid_fixture", status=422) from exc
    fixture = next((f for f in bundle.get("fixtures") or [] if int(f.get("id") or 0) == fid), None)
    if not fixture:
        raise TemplateError(f"Fixture #{fid} is not in the frozen future fixture list.", code="invalid_fixture", status=422)
    if str(fixture.get("status") or "").lower() != "confirmed upcoming":
        raise TemplateError(f"Fixture #{fid} is not a confirmed upcoming fixture; only confirmed upcoming fixtures may be used.", code="unconfirmed_fixture", status=422)
    return fixture


def _week_fixture_context(bundle: dict) -> dict:
    try:
        ctx = m9_evidence.game_of_week_context(bundle)
    except Exception as exc:  # noqa: BLE001
        raise TemplateError(f"A confirmed upcoming fixture week is unavailable in the frozen bundle: {exc}", code="insufficient_fixture_data", status=422) from exc
    verified = {int(f.get("id")): f for f in bundle.get("fixtures") or [] if str(f.get("status") or "").lower() == "confirmed upcoming" and f.get("id")}
    ranking = ctx.get("ranking") or {}
    fixtures = [f for f in ranking.get("fixtures") or [] if int(f.get("id") or 0) in verified]
    fixtures.sort(key=lambda f: (-float((f.get("ranking") or {}).get("score") or 0), str(f.get("date") or ""), int(f.get("id") or 0)))
    if not fixtures:
        raise TemplateError("No confirmed upcoming fixtures are available for the next Athens week.", code="insufficient_fixture_data", status=422)
    return {"week_start": ctx.get("week_start"), "week_end": ctx.get("week_end"), "fixtures": fixtures, "verified": verified, "context": ctx}


def _idea_config_for_fixture(idea_id: int, spec: dict, bundle: dict, fixture: dict | None, week_start: str | None = None) -> dict:
    cfg = m4_ideas.default_config(idea_id, bundle)
    if fixture:
        if "game_id" in cfg:
            cfg["game_id"] = int(fixture["id"])
        if "week_start" in cfg:
            if week_start:
                cfg["week_start"] = week_start
            else:
                week = m3._fixture_week(bundle, fixture["id"]) if hasattr(m3, "_fixture_week") else None
                if week and week.get("start"):
                    cfg["week_start"] = week["start"]
    return cfg


def idea_evidence(idea_id: int, bundle: dict, config: dict | None = None) -> dict:
    try:
        iid = int(idea_id)
        spec = m4_ideas.get_spec(iid)
    except Exception as exc:  # noqa: BLE001
        raise TemplateError(f"Unknown canonical idea id “{idea_id}”.", code="unknown_idea", status=404) from exc
    cfg = config if config is not None else m4_ideas.default_config(iid, bundle)
    return m4_ideas.build_evidence(iid, bundle, cfg)


def _config_for_template(tid: str, row: dict, bundle: dict, fixture_id=None, fixture_ctx: dict | None = None) -> tuple[dict | None, dict | None]:
    series = row.get("series")
    fixture = None
    week_start = None
    if series == "sunday" and tid in FIXTURE_TEMPLATES:
        fc = fixture_ctx or _week_fixture_context(bundle)
        if fixture_id not in (None, ""):
            fid = int(fixture_id)
            fixture = fc["verified"].get(fid) or _fixture_by_id(bundle, fid)
        else:
            top = fc["fixtures"][0]
            fixture = fc["verified"].get(int(top["id"])) or _fixture_by_id(bundle, top["id"])
        week_start = fc.get("week_start")
    elif series == "sunday" and fixture_id not in (None, ""):
        fixture = _fixture_by_id(bundle, fixture_id)
    cfg = _idea_config_for_fixture(int(row["id"]), row, bundle, fixture, week_start)
    return cfg, fixture


# ---------------------------------------------------------------------------
# Copy helpers
# ---------------------------------------------------------------------------

def _fit_subhead(evidence: dict) -> str:
    limit = m9_convert.COPY_LIMITS["subhead"]
    for cand in (evidence.get("subtitle"), evidence.get("sample_text"), evidence.get("units"), evidence.get("template_name")):
        value = _one_line(cand)
        if value and len(value) <= limit:
            return value
    return "Evidence from the frozen validated snapshot."


def _fit_short_text(value, limit: int, fallback: str = "") -> str:
    text = _one_line(value)
    if text and len(text) <= limit:
        return text
    fb = _one_line(fallback)
    return fb if fb and len(fb) <= limit else ""


def _footer_meta_safe(evidence: dict) -> tuple[str, list[str]]:
    warnings = []
    limit = m9_convert.COPY_LIMITS["footer_meta"]
    try:
        return m9_convert._footer_meta(evidence, "", "template scene"), warnings
    except m9_convert.ConversionError:
        pass
    sample = _one_line(evidence.get("sample_text"))
    units = _one_line(evidence.get("units"))
    for cand in (sample, units, ""):
        if len(cand) <= limit:
            if cand != (sample + (" · " + units if sample and units else "")) and (sample or units):
                warnings.append("Sample/unit metadata exceeds the 170-character footer; the longer source metadata line was left out rather than truncated (source footer attribution is retained).")
            return cand, warnings
    return "", warnings


def _template_copy(kicker: str, headline: str, subhead: str, takeaway: str, question: str, evidence: dict, bundle: dict, label: str) -> tuple[dict, list[str]]:
    head, sub, wrapped = m9_convert._split_long_headline(headline, subhead, label)
    notes = ["Long headline wrapped into subtitle to preserve full text."] if wrapped else []
    footer_source = m9_convert._footer_source(evidence, bundle)
    footer_meta, fm_notes = _footer_meta_safe(evidence)
    notes.extend(fm_notes)
    copy_data = m9_convert._validate_copy({
        "kicker": kicker, "headline": head, "subhead": sub, "takeaway": takeaway, "question": question,
        "footer_source": footer_source, "footer_meta": footer_meta,
    }, label)
    return copy_data, notes


def _kicker(series: str, tid: str, suffix: str = "") -> str:
    base = "Wednesday · Stat Drop" if series == "wednesday" else "Sunday · Matchup Watch"
    text = f"{base} · {tid}" + (f" · {suffix}" if suffix else "")
    return text[:m9_convert.COPY_LIMITS["kicker"]]


def _pick_takeaway(evidence: dict, fallback: str = "") -> str:
    limit = m9_convert.COPY_LIMITS["takeaway"]
    for cand in list(evidence.get("findings") or []) + [evidence.get("subtitle"), evidence.get("sample_text"), fallback, evidence.get("headline")]:
        text = _one_line(cand)
        if text and len(text) <= limit:
            return text
    return ""


def _series_of(tid: str, evidence: dict | None = None, row: dict | None = None) -> str:
    if evidence and evidence.get("series") in ("wednesday", "sunday"):
        return evidence["series"]
    if row and row.get("series") in ("wednesday", "sunday"):
        return row["series"]
    scope = TEMPLATE_SPECS[tid].get("series_scope")
    return scope if scope in ("wednesday", "sunday") else "wednesday"


def _hook_scene(tid: str, series: str, evidence: dict, bundle: dict, headline: str | None = None, subhead: str | None = None, tiles: list | None = None, kicker_suffix: str = "", key: str | None = None, weight: float = 1.0, min_seconds: float | None = None) -> dict:
    spec = TEMPLATE_SPECS[tid]
    head = _one_line(headline or evidence.get("headline") or spec["title"])
    sub = _one_line(subhead) if subhead is not None else _fit_subhead(evidence)
    copy_data, notes = _template_copy(_kicker(series, tid, kicker_suffix), head, sub, "", "", evidence, bundle, "hook")
    tiles = list(tiles or [])[:3]
    ms = min_seconds if min_seconds is not None else 3.5 + 0.12 * len(tiles) + min(0.5, len(copy_data["headline"]) / 300.0)
    return {"key": key or f"{tid.lower()}-hook", "label": _one_line(head)[:36] or "Opening", "kind": "hook", "copy": copy_data, "manual_fields": [], "locked": False, "stage": {"type": "hook", "data": {}}, "tiles": tiles, "min_seconds": round(ms, 3), "weight": weight, "warnings": notes}


def _close_scene(tid: str, series: str, evidence: dict, bundle: dict, takeaway: str | None = None, question: str | None = None, key: str | None = None, weight: float = 1.0) -> dict:
    spec = TEMPLATE_SPECS[tid]
    q = _one_line(question or spec["closing_question"])[:m9_convert.COPY_LIMITS["question"]]
    take = _pick_takeaway(evidence, fallback=spec["title"])
    if takeaway:
        take = _one_line(takeaway)[:m9_convert.COPY_LIMITS["takeaway"]] or take
    if not take:
        raise TemplateError(f"{tid} has no concise evidence takeaway that fits the closing scene.", code="copy_too_long")
    copy_data, notes = _template_copy(_kicker(series, tid), "The bottom line", _fit_subhead(evidence), take, q, evidence, bundle, "closing")
    return {"key": key or f"{tid.lower()}-close", "label": "Takeaway & Question", "kind": "close", "copy": copy_data, "manual_fields": [], "locked": False, "stage": {"type": "close", "data": {}}, "tiles": [], "min_seconds": round(4.0 + min(0.6, len(take) / 360.0), 3), "weight": weight, "warnings": notes}


def _data_scene(tid: str, series: str, evidence: dict, bundle: dict, stage: dict, label: str, key: str, *, title: str | None = None, subhead: str | None = None, kicker_suffix: str = "", min_seconds: float = 5.6, weight: float = 1.2, tiles: list | None = None, warnings: list | None = None, headline_fields: list | None = None) -> dict:
    spec = TEMPLATE_SPECS[tid]
    head = _one_line(title or evidence.get("template_name") or spec["title"])[:m9_convert.COPY_LIMITS["headline"]] or spec["title"]
    sub = _one_line(subhead) if subhead is not None else (_one_line(evidence.get("sample_text"))[:m9_convert.COPY_LIMITS["subhead"]] or _fit_subhead(evidence))
    copy_data, notes = _template_copy(_kicker(series, tid, kicker_suffix), head, sub, "", "", evidence, bundle, label)
    return {"key": key, "label": label[:52], "kind": "data", "copy": copy_data, "manual_fields": headline_fields or [], "locked": False, "stage": stage, "tiles": list(tiles or [])[:4], "min_seconds": round(float(min_seconds), 3), "weight": float(weight), "warnings": list(warnings or []) + notes}


def _text_scene(tid: str, series: str, evidence: dict, bundle: dict, title: str, items: list, key: str, *, subhead: str = "", min_seconds: float = 4.2, weight: float = 0.9) -> dict:
    copy_data, notes = _template_copy(_kicker(series, tid, "KEY MOVES"), title[:m9_convert.COPY_LIMITS["headline"]], subhead[:m9_convert.COPY_LIMITS["subhead"]], "", "", evidence, bundle, "text")
    rows = []
    for i, item in enumerate(items[:4]):
        if isinstance(item, dict):
            rows.append({"mark": _one_line(item.get("mark") or f"{i + 1:02d}")[:8], "title": _one_line(item.get("title"))[:110], "detail": _one_line(item.get("detail"))[:100]})
        else:
            rows.append({"mark": f"{i + 1:02d}", "title": _one_line(item)[:160], "detail": ""})
    return {"key": key, "label": title[:36], "kind": "text", "copy": copy_data, "manual_fields": [], "locked": False, "stage": {"type": "text_list", "data": {"items": rows}}, "tiles": [], "min_seconds": round(max(3.4, 3.3 + 0.55 * len(rows) + sum(len(r["title"]) + len(r["detail"]) for r in rows) / 320.0), 3), "weight": weight, "warnings": notes}


# ---------------------------------------------------------------------------
# Stage adapters
# ---------------------------------------------------------------------------

def _parts_for_evidence(evidence: dict, tid: str, ctx: str) -> list[dict]:
    bd = evidence.get("body_data") or {}
    chart_type = str(bd.get("chart_type") or "").strip()
    cd = bd.get("chart_data") or {}
    if chart_type in ("quiz_reveal", "clue_reveal"):
        raise TemplateError("Quiz/clue evidence must use a quiz template with a separate reveal scene.", code="quiz_template_required")
    if not chart_type or not cd:
        raise TemplateError(f"{ctx} exposed no native chart data in its frozen evidence.", code="unsupported_source")
    return m9_convert._chart_parts(chart_type, cd, evidence, tid, ctx)


def _ranked_bars_data(rows: list[dict], fmt: str, diverging: bool = False) -> dict:
    vals = [float(r.get("value") or 0) for r in rows]
    return {"rows": rows, "fmt": fmt, "diverging": bool(diverging) or any(v < 0 for v in vals)}


def _scatter_parts(evidence: dict, tid: str, ctx: str) -> list[dict]:
    bd = evidence.get("body_data") or {}
    ct = bd.get("chart_type")
    if ct not in ("scatter", "quadrant"):
        raise TemplateError(f"{ctx} is not a scatter/quadrant idea for this template.", code="incompatible_idea")
    parts = m9_convert._chart_parts(ct, bd.get("chart_data") or {}, evidence, tid, ctx)
    return parts


def _stat_from_evidence(evidence: dict) -> dict:
    candidates = []
    for text in [*(evidence.get("findings") or []), evidence.get("subtitle"), evidence.get("headline")]:
        clean = _plain(text)
        if clean:
            candidates.append(clean)
    match = None
    source_text = ""
    for text in candidates:
        m = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?%?", text)
        if m:
            match = m; source_text = text; break
    if not match:
        raise TemplateError(f"{evidence.get('template_name') or 'Idea'} has no numeric stat in its frozen findings for One Stat That Matters.", code="insufficient_evidence")
    token = match.group(0)
    raw = token.replace(",", "").replace("%", "").replace("+", "")
    try:
        value = float(raw)
    except ValueError as exc:
        raise TemplateError("Could not read the evidence stat value.", code="insufficient_evidence") from exc
    label = _one_line(evidence.get("units") or evidence.get("template_name") or "Evidence stat")[:55]
    context = _fit_short_text(source_text, 150, fallback=_fit_subhead(evidence)) or _fit_subhead(evidence)
    lines = []
    for f in evidence.get("findings") or []:
        clean = _plain(f)
        if clean and clean != source_text and len(lines) < 3:
            if len(clean) <= 118:
                lines.append(clean)
            else:
                lines.append(clean[:115].rsplit(" ", 1)[0] + "…")
    if not lines:
        for q in evidence.get("qualifications") or []:
            clean = _plain(q)
            if clean and len(clean) <= 118:
                lines.append(clean)
            if len(lines) >= 2:
                break
    return {"value": value, "display": token, "label": label, "context": context, "lines": lines[:3]}


def _quiz_data(evidence: dict, tid: str) -> tuple[dict, str, dict]:
    bd = evidence.get("body_data") or {}
    ct = bd.get("chart_type")
    cd = bd.get("chart_data") or {}
    answer = _plain(cd.get("answer") or evidence.get("answer") or "")
    if not answer:
        raise TemplateError(f"{tid} requires a hidden quiz answer in the frozen evidence; none was present.", code="insufficient_evidence")
    if ct == "clue_reveal":
        clues = [_one_line(c) for c in (cd.get("clues") or []) if _one_line(c)]
        if not clues:
            raise TemplateError(f"{tid} clue quiz has no clues in its frozen evidence.", code="insufficient_evidence")
        base = {"kind": "clue_reveal", "clues": clues, "left": {}, "right": {}}
        quiz_stage = {"type": "quiz", "data": dict(base)}
        reveal_payload = {**base, "answer_text": answer}
        reveal_stage = {"type": "reveal", "data": reveal_payload}
    elif ct == "quiz_reveal":
        left = cd.get("left") or {}; right = cd.get("right") or {}
        if not left or not right:
            raise TemplateError(f"{tid} quiz requires left and right player stat cards.", code="insufficient_evidence")
        base = {"kind": "quiz_reveal", "left": copy.deepcopy(left), "right": copy.deepcopy(right), "clues": []}
        quiz_stage = {"type": "quiz", "data": dict(base)}
        reveal_stage = {"type": "reveal", "data": {**base, "answer_text": answer}}
    else:
        raise TemplateError(f"{tid} requires quiz_reveal or clue_reveal evidence; got {ct or 'none'}.", code="incompatible_idea")
    return quiz_stage, answer, reveal_stage


def _observed_ranking_race(bundle: dict) -> tuple[dict, list[str], dict]:
    history = bundle.get("history") or {}
    rows_h = history.get("team_seasons") or []
    seasons = history.get("seasons") or []
    completed = []
    for s in seasons:
        key = s.get("season")
        srows = [r for r in rows_h if r.get("season") == key and r.get("complete") and r.get("wins") is not None and r.get("games") is not None and (r.get("games") or 0) > 0]
        if len(srows) >= 8:
            completed.append((str(s.get("season") or ""), s.get("season_label") or key, srows))
    completed.sort(key=lambda x: x[0])
    if len(completed) < 2:
        raise TemplateError("Animated Ranking Race needs two completed seasons with observed team wins; the frozen bundle has fewer.", code="insufficient_history")
    prev_key, prev_label, prev_rows = completed[-2]
    last_key, last_label, last_rows = completed[-1]
    prev_by = {int(r["team_id"]): r for r in prev_rows}; last_by = {int(r["team_id"]): r for r in last_rows}
    common = sorted(set(prev_by) & set(last_by), key=lambda tid: (-(float(last_by[tid].get("wins") or 0)), str(last_by[tid].get("short") or ""), tid))
    if len(common) < 8:
        raise TemplateError("Animated Ranking Race needs at least eight teams present in both completed seasons.", code="insufficient_history")
    pool = common[:8]
    prev_order = sorted(pool, key=lambda tid: (-(float(prev_by[tid].get("wins") or 0)), str(prev_by[tid].get("short") or ""), tid))
    last_order = sorted(pool, key=lambda tid: (-(float(last_by[tid].get("wins") or 0)), str(last_by[tid].get("short") or ""), tid))
    prev_rank = {tid: i for i, tid in enumerate(prev_order)}; last_rank = {tid: i for i, tid in enumerate(last_order)}
    movers = sorted(pool, key=lambda tid: (-(prev_rank[tid] - last_rank[tid]), str(last_by[tid].get("short") or "")))
    climber = movers[0]; faller = movers[-1]
    max_wins = max(float(last_by[tid].get("wins") or 0) for tid in pool)
    dmax = max(10.0, math.ceil(max_wins / 5.0) * 5.0)
    step = 10.0 if dmax >= 20 else 5.0
    ticks = [float(x) for x in range(0, int(dmax) + 1, int(step))]
    race_rows = []
    for tid in pool:
        lr = last_by[tid]; pr = prev_by[tid]
        race_rows.append({
            "id": str(tid), "label": str(lr.get("short") or lr.get("name") or f"Team {tid}")[:20],
            "sublabel": f"{int(round(float(lr.get('wins') or 0)))} wins in {last_label}",
            "value": round(float(lr.get("wins") or 0), 1), "initial_rank": prev_rank[tid], "final_rank": last_rank[tid],
            "highlight": tid in (climber, faller),
        })
    stage = {"type": "ranking_race", "data": {
        "rows": race_rows, "domain": [0.0, dmax], "ticks": ticks, "tick_decimals": 0, "decimals": 0, "value_suffix": " W",
        "initial_caption": f"Order in {prev_label} (wins)", "final_caption": f"Order in {last_label} (wins)",
        "note": f"Top 8 final teams · observed regular-season wins · {prev_label} → {last_label}",
    }}
    def nm(tid): return str(last_by[tid].get("short") or last_by[tid].get("name"))
    findings = [
        f"{nm(climber)}: {int(round(float(prev_by[climber].get('wins') or 0)))} wins in {prev_label} → {int(round(float(last_by[climber].get('wins') or 0)))} wins in {last_label} (rank #{prev_rank[climber] + 1} to #{last_rank[climber] + 1}).",
        f"{nm(faller)}: {int(round(float(prev_by[faller].get('wins') or 0)))} wins in {prev_label} → {int(round(float(last_by[faller].get('wins') or 0)))} wins in {last_label} (rank #{prev_rank[faller] + 1} to #{last_rank[faller] + 1}).",
        f"Top of the final order: {nm(last_order[0])} with {int(round(float(last_by[last_order[0]].get('wins') or 0)))} wins; pool of {len(pool)} teams common to both seasons.",
    ]
    ev = {
        "series": "wednesday", "template_name": "Animated Ranking Race", "headline": f"Ranking Race: {nm(last_order[0])} Leads the Final Order",
        "subtitle": f"Same top-eight pool reordered between {prev_label} and {last_label} using observed regular-season wins only.",
        "findings": findings, "sample_text": f"{len(pool)} common teams · {prev_label} → {last_label}", "units": "observed regular-season wins",
        "source": bundle.get("source") or {},
    }
    return stage, findings, ev


def _weekly_compact_candidates(series: str, bundle: dict, evidence_cache: dict, exclude: set[int]) -> list[dict]:
    """Deterministically find compact non-quiz ideas whose native stage is one part."""
    reg = registry_rows()
    preferred = [1, 31, 53, 4, 10, 11, 40, 55, 57, 74, 77, 88, 3, 13, 36, 48] if series == "sunday" else [4, 10, 11, 40, 55, 57, 74, 75, 77, 78, 13, 36, 80, 3]
    # Series-specific lists (ids are checked against registry, so mixed preference is safe).
    ordered = []
    for iid in preferred + [int(r["id"]) for r in reg]:
        if iid in ordered or iid in exclude:
            continue
        row = next((r for r in reg if int(r["id"]) == iid), None)
        if not row or row.get("series") != series or row.get("chart_type") in ("quiz_reveal", "clue_reveal"):
            continue
        ordered.append(iid)
    out = []
    for iid in ordered:
        row = next(r for r in reg if int(r["id"]) == iid)
        try:
            ev = _cached_evidence(iid, bundle, evidence_cache, None)
            if not ev.get("available"):
                continue
            parts = _parts_for_evidence(ev, "T20", f"idea #{iid}")
            if len(parts) != 1:
                continue
            out.append({"idea_id": iid, "row": row, "evidence": ev, "part": parts[0]})
            if len(out) >= 3:
                break
        except Exception:  # noqa: BLE001
            continue
    return out


def _cached_evidence(idea_id: int, bundle: dict, cache: dict | None, config: dict | None) -> dict:
    if cache is not None and config is None:
        key = int(idea_id)
        if key not in cache:
            cache[key] = idea_evidence(key, bundle)
        return cache[key]
    return idea_evidence(idea_id, bundle, config)


# ---------------------------------------------------------------------------
# Compilation: template + idea -> native scenes / document
# ---------------------------------------------------------------------------

def _build_raw_scenes(tid: str, row: dict, idea_id: int, bundle: dict, evidence: dict, fixture_ctx: dict | None, fixture: dict | None, extra: dict | None = None) -> tuple[list[dict], str, str, dict]:
    """Return (raw_scenes, series, title, context_meta) before duration allocation."""
    spec = TEMPLATE_SPECS[tid]
    series = _series_of(tid, evidence, row)
    title = spec["title"]
    ctx = f"{tid} / {row.get('title') or 'bundle'}"
    extra = extra or {}
    raw: list[dict] = []
    meta_note: dict = {"fixture": (fixture or {}).get("id"), "adaptation": spec["adaptation"]}

    if tid == "T01":
        stat = _stat_from_evidence(evidence)
        raw.append(_hook_scene(tid, series, evidence, bundle, headline=evidence.get("headline"), subhead=_fit_subhead(evidence), min_seconds=3.3, weight=0.9))
        raw.append(_data_scene(tid, series, evidence, bundle, {"type": "stat_hero", "data": stat}, "One stat that matters", f"{tid.lower()}-stat", title=spec["title"], subhead=stat["context"], min_seconds=5.2, weight=1.35))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid in ("T12", "T13", "T14"):
        quiz_stage, answer, reveal_stage = _quiz_data(evidence, tid)
        hook_head = _one_line(evidence.get("headline") or spec["title"])
        hook_sub = "Two players. Two stat lines. The identities stay hidden until the reveal." if tid in ("T12", "T14") else "Three clues. One team. The identity stays hidden until the reveal."
        if tid == "T14" and row.get("id") == 84:
            hook_head = "Blind Comparison: Two Hidden Statistical Fingerprints"
        elif tid == "T12" and row.get("id") == 84:
            hook_head = "Guess the Player: Two Hidden Stat Lines"
        quiz_head = "Guess the Player" if tid == "T12" else ("Guess the Team" if tid == "T13" else "Blind Comparison")
        quiz_sub = "Read the stat cards. Who are they?" if quiz_stage["type"] == "quiz" and quiz_stage["data"].get("kind") == "quiz_reveal" else "Read the clues. Which team fits all three?"
        reveal_head = "The Reveal" if tid != "T14" else "The Answer"
        reveal_sub = "The hidden identity is shown now, after the question scene."
        hook = _hook_scene(tid, series, evidence, bundle, headline=hook_head, subhead=hook_sub, min_seconds=3.1, weight=0.9)
        quiz = _data_scene(tid, series, evidence, bundle, quiz_stage, quiz_head, f"{tid.lower()}-quiz", title=quiz_head, subhead=quiz_sub, min_seconds=5.4 if tid != "T14" else 6.0, weight=1.3)
        reveal = _data_scene(tid, series, evidence, bundle, reveal_stage, reveal_head, f"{tid.lower()}-reveal", title=reveal_head, subhead=reveal_sub, min_seconds=4.6 if tid != "T14" else 5.4, weight=1.2)
        # Secrecy guard: answer must not appear in hook/quiz copy or quiz stage; only reveal stage carries it.
        answer_key = m9_convert._dedupe_key(answer)
        for sc in (hook, quiz):
            blob = m9_convert._dedupe_key(" ".join(str(v) for v in sc["copy"].values()))
            if answer_key and answer_key in blob:
                raise TemplateError(f"Source quiz copy for idea #{row['id']} leaks the hidden answer before the reveal; edit the source copy before using {tid}.", code="quiz_leak")
        if answer_key and answer_key in m9_convert._dedupe_key(json.dumps(quiz["stage"], ensure_ascii=False)):
            raise TemplateError("Quiz question stage would leak the hidden answer; conversion refused.", code="quiz_leak")
        close = _close_scene(tid, series, evidence, bundle, takeaway="The reveal follows the question, not before it.", question=spec["closing_question"], key=f"{tid.lower()}-close")
        raw = [hook, quiz, reveal, close]
        return raw, series, title, meta_note

    if tid == "T08":
        fc = fixture_ctx or _week_fixture_context(bundle)
        explicit_ids = extra.get("fixture_ids")
        wanted: list[int] = []
        explicit_mode = bool(explicit_ids)
        if explicit_ids not in (None, ""):
            if not isinstance(explicit_ids, (list, tuple)):
                raise TemplateError("fixture_ids must be a list of confirmed upcoming fixture ids.", code="invalid_fixture", status=422)
            if len(explicit_ids) > 3:
                raise TemplateError("Three Games to Watch accepts at most three confirmed upcoming fixtures.", code="too_many_fixtures", status=422)
            for value in explicit_ids:
                fid = int(_fixture_by_id(bundle, value)["id"])
                if fid not in wanted:
                    wanted.append(fid)
        if extra.get("fixture_id") not in (None, ""):
            fid = int(_fixture_by_id(bundle, extra["fixture_id"])["id"])
            if fid not in wanted:
                wanted.append(fid)
        if not explicit_mode:
            for top in fc["fixtures"]:
                fid = int(top["id"])
                if fid not in wanted:
                    wanted.append(fid)
                if len(wanted) >= 3:
                    break
        if not wanted:
            raise TemplateError("Three Games to Watch needs at least one confirmed upcoming fixture.", code="insufficient_fixture_data", status=422)
        if not explicit_mode and len(wanted) < 3:
            raise TemplateError("Three Games to Watch needs at least three confirmed upcoming fixtures.", code="insufficient_fixture_data", status=422)
        chosen = []
        for fid in wanted[:3]:
            fixture = _fixture_by_id(bundle, fid) if explicit_mode or fid == extra.get("fixture_id") else (fc["verified"].get(fid) or _fixture_by_id(bundle, fid))
            if fixture.get("status") != "confirmed upcoming":
                raise TemplateError(f"Fixture #{fid} is not confirmed upcoming.", code="unconfirmed_fixture")
            chosen.append(fixture)
        fixture_count = len(chosen)
        show_title = {1: "One Game to Watch", 2: "Two Games to Watch", 3: "Three Games to Watch"}[fixture_count]
        fixture_noun = "matchup" if fixture_count == 1 else "matchups"
        week_txt = f"{fc.get('week_start')} to {fc.get('week_end')}" if fc.get("week_start") and fc.get("week_end") else "next Athens week"
        syn_ev = {"series": "sunday", "template_name": show_title, "headline": f"{show_title} This Week", "subtitle": f"{fixture_count} confirmed upcoming {fixture_noun} — {week_txt} — Time TBC unless confirmed", "findings": [], "sample_text": f"{fixture_count} confirmed fixture{'s' if fixture_count != 1 else ''} — {week_txt}", "units": "points per possession — pace — positional scoring", "source": bundle.get("source") or {}}
        raw.append(_hook_scene(tid, "sunday", syn_ev, bundle, headline=syn_ev["headline"], subhead=syn_ev["subtitle"], min_seconds=3.8, weight=0.9))
        for gi, fixture in enumerate(chosen, start=1):
            for m3key, part_label, slot in (("team_matchup", "Matchup", "matchup"), ("positional_matchup", "Positions", "positions")):
                cfg = m3.default_config(m3key, bundle)
                cfg["game_id"] = int(fixture["id"])
                week = m3._fixture_week(bundle, fixture["id"]) if hasattr(m3, "_fixture_week") else None
                if week and week.get("start"):
                    cfg["week_start"] = week["start"]
                elif fc.get("week_start"):
                    cfg["week_start"] = fc.get("week_start")
                ev = m3.build_evidence(m3key, bundle, cfg)
                if not ev.get("available"):
                    raise TemplateError(f"Fixture #{fixture['id']} {m3key} evidence unavailable: {ev.get('unavailable_message') or ev.get('status')}", code="blocked_evidence")
                body = ev.get("body_data") or {}
                part = m9_convert._m3_stage(m3key, body, ev, bundle)
                raw.append(_data_scene(tid, "sunday", ev, bundle, part["stage"], f"Game {gi} — {part_label}", f"{tid.lower()}-g{gi}-{slot}", title=ev.get("headline") or f"Game {gi} {part_label}", subhead=_fit_subhead(ev), kicker_suffix=f"GAME {gi}/{fixture_count}", min_seconds=part.get("min_seconds", 5.8), weight=1.05))
        close_ev = dict(syn_ev); close_ev["findings"] = [f"{fixture_count} confirmed upcoming game{'s' if fixture_count != 1 else ''} in the next Athens week; all values use the frozen validated snapshot."]
        raw.append(_close_scene(tid, "sunday", close_ev, bundle, takeaway=close_ev["findings"][0], key=f"{tid.lower()}-close"))
        close_question = {1: "What decides the one confirmed game on your Sunday?", 2: "Which of the two games decides your Sunday?", 3: "Which of the three games decides your Sunday?"}[fixture_count]
        raw[-1]["copy"]["question"] = close_question[:m9_convert.COPY_LIMITS["question"]]
        return raw, "sunday", show_title, {**meta_note, "fixture_ids": [int(f["id"]) for f in chosen], "fixture_count": fixture_count, "week_start": fc.get("week_start"), "week_end": fc.get("week_end"), "bundle_title": show_title}

    if tid == "T17":
        stage, findings, syn_ev = _observed_ranking_race(bundle)
        raw.append(_hook_scene(tid, "wednesday", syn_ev, bundle, headline="Animated Ranking Race: Two Seasons, One Reordered Pool", subhead=syn_ev["subtitle"], min_seconds=3.6, weight=0.9))
        raw.append(_data_scene(tid, "wednesday", syn_ev, bundle, stage, "Observed Ranking Race", f"{tid.lower()}-race", title="Animated Ranking Race", subhead="Top eight final teams reordered by actual regular-season wins in two observed seasons.", min_seconds=6.2, weight=1.45))
        raw.append(_text_scene(tid, "wednesday", syn_ev, bundle, "Who Moved", findings[:2], f"{tid.lower()}-movers", subhead="Climbers and fallers come from the same observed pool, not projected rankings.", min_seconds=4.4, weight=0.95))
        raw.append(_close_scene(tid, "wednesday", syn_ev, bundle, takeaway=findings[0], key=f"{tid.lower()}-close"))
        return raw, "wednesday", title, meta_note

    if tid == "T20":
        # Weekly discoveries: anchor idea + compact same-series discoveries.
        anchor_series = series
        anchor_parts = _parts_for_evidence(evidence, tid, ctx)
        if len(anchor_parts) != 1:
            raise TemplateError(f"Weekly Statistical Discoveries needs an anchor idea whose native stage fits one scene; idea #{row['id']} compiles into {len(anchor_parts)} scenes. Choose a compact single-stage idea or another template.", code="incompatible_idea")
        anchor_part = anchor_parts[0]
        discoveries = [{"idea_id": int(row["id"]), "row": row, "evidence": evidence, "part": anchor_part}]
        for cand in _weekly_compact_candidates(anchor_series, bundle, extra.get("evidence_cache") or {}, {int(row["id"])}):
            if cand["idea_id"] not in {d["idea_id"] for d in discoveries}:
                discoveries.append(cand)
            if len(discoveries) >= 3:
                break
        if len(discoveries) < 3:
            raise TemplateError("Weekly Statistical Discoveries needs three available compact non-quiz ideas in this series; fewer were available in the frozen bundle.", code="insufficient_evidence")
        findings = []
        for d in discoveries[:3]:
            fs = _plain((d["evidence"].get("findings") or [d["evidence"].get("headline")])[0])
            findings.append(fs)
        syn_ev = {"series": anchor_series, "template_name": title, "headline": "Three Statistical Discoveries From This Week", "subtitle": "Three separate evidence findings from the frozen validated snapshot. Only observed values and real labels are shown.", "findings": findings, "sample_text": f"3 discoveries · {bundle.get('source', {}).get('season_label') or 'season'}", "units": "mixed basketball metrics with per-scene source lines", "source": bundle.get("source") or {}}
        raw.append(_hook_scene(tid, anchor_series, syn_ev, bundle, headline=syn_ev["headline"], subhead=syn_ev["subtitle"], min_seconds=3.7, weight=0.9))
        for i, d in enumerate(discoveries[:3], start=1):
            ev = d["evidence"]; part = d["part"]
            part_ctx = _one_line(part.get("context") or _fit_subhead(ev))
            raw.append(_data_scene(tid, anchor_series, ev, bundle, part["stage"], f"Discovery {i} · {ev.get('template_name') or 'Evidence'}", f"{tid.lower()}-d{i}", title=ev.get("headline") or f"Discovery {i}", subhead=part_ctx if len(part_ctx) <= m9_convert.COPY_LIMITS["subhead"] else _fit_subhead(ev), kicker_suffix=f"DISCOVERY {i}/3", min_seconds=float(part.get("min_seconds", 5.2)), weight=1.15))
        raw.append(_close_scene(tid, anchor_series, syn_ev, bundle, takeaway=findings[0], key=f"{tid.lower()}-close"))
        return raw, anchor_series, title, {**meta_note, "idea_ids": [d["idea_id"] for d in discoveries[:3]]}

    # Idea-driven templates
    bd = evidence.get("body_data") or {}
    ct = bd.get("chart_type")
    cd = bd.get("chart_data") or {}

    if tid == "T02":
        if ct != "ranked_bar" or row.get("entity_type") != "player":
            raise TemplateError(f"Top 5 Players supports player ranked_bar ideas; idea #{row['id']} is {ct}/{row.get('entity_type')}.", code="incompatible_idea")
        rows = list(cd.get("rows") or [])
        if len(rows) < 5:
            raise TemplateError(f"Top 5 Players needs at least five qualifying rows; idea #{row['id']} has {len(rows)}.", code="insufficient_evidence")
        chosen = copy.deepcopy(rows[:5])
        for i, r in enumerate(chosen):
            r["highlight"] = i == 0
        stage = {"type": "ranked_bars", "data": _ranked_bars_data(chosen, cd.get("fmt", "dec2"), bool(cd.get("diverging")))}
        sub = f"Top 5 of {len(rows)} qualifying rows · {_one_line(evidence.get('sample_text'))} · {_one_line(evidence.get('units'))}"
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.5, weight=0.9))
        raw.append(_data_scene(tid, series, evidence, bundle, stage, "Top 5 Players", f"{tid.lower()}-top5", title="Top 5 Players", subhead=sub[:m9_convert.COPY_LIMITS["subhead"]], min_seconds=5.2, weight=1.35))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid == "T03":
        if ct != "ranked_bar":
            raise TemplateError(f"Top 10 Rankings supports ranked_bar ideas; idea #{row['id']} is {ct}.", code="incompatible_idea")
        rows = list(cd.get("rows") or [])
        if len(rows) < 10:
            raise TemplateError(f"Top 10 Rankings needs at least ten qualifying rows; idea #{row['id']} has {len(rows)}.", code="insufficient_evidence")
        chunks = [copy.deepcopy(rows[:5]), copy.deepcopy(rows[5:10])]
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.5, weight=0.9))
        for ci, chunk in enumerate(chunks, start=1):
            for i, r in enumerate(chunk):
                r["highlight"] = (ci == 1 and i == 0)
            stage = {"type": "ranked_bars", "data": _ranked_bars_data(chunk, cd.get("fmt", "dec2"), bool(cd.get("diverging")))}
            label = f"Ranks {(ci - 1) * 5 + 1}–{ci * 5} of 10"
            sub = f"Top 10 of {len(rows)} qualifying rows · ranks {(ci - 1) * 5 + 1}–{ci * 5} · {_one_line(evidence.get('units'))}"
            raw.append(_data_scene(tid, series, evidence, bundle, stage, label, f"{tid.lower()}-ranks{ci}", title=f"Top 10 Rankings · part {ci}", subhead=sub[:m9_convert.COPY_LIMITS["subhead"]], kicker_suffix=f"PART {ci}/2", min_seconds=5.1, weight=1.2))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid in ("T04", "T19"):
        parts = _scatter_parts(evidence, tid, ctx)
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.4, weight=0.9))
        for pi, part in enumerate(parts, start=1):
            raw.append(_data_scene(tid, series, evidence, bundle, part["stage"], f"{spec['short_title']}", f"{tid.lower()}-data{pi if len(parts) > 1 else ''}", title=evidence.get("template_name") or spec["title"], subhead=(part.get("context") or _fit_subhead(evidence))[:m9_convert.COPY_LIMITS["subhead"]], min_seconds=float(part.get("min_seconds", 5.8)), weight=part.get("weight", 1.25)))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid == "T05":
        parts = _scatter_parts(evidence, tid, ctx)
        if row.get("entity_type") != "player":
            raise TemplateError(f"Player vs Player supports player scatter ideas; idea #{row['id']} is {row.get('entity_type')}.", code="incompatible_idea")
        part = parts[0]; data = copy.deepcopy(part["stage"].get("data") or {})
        callouts = data.get("callouts") or []
        if len(callouts) < 2:
            raise TemplateError(f"Player vs Player needs at least two labelled highlighted player observations; idea #{row['id']} exposes {len(callouts)} callout(s).", code="insufficient_evidence")
        callouts = callouts[:2]
        data["callouts"] = callouts
        data["highlights"] = [h for h in (data.get("highlights") or []) if str(h.get("id")) in {str(c.get("id")) for c in callouts}]
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.4, weight=0.9))
        raw.append(_data_scene(tid, series, evidence, bundle, {"type": "scatter", "data": data}, "Player vs Player", f"{tid.lower()}-compare", title="Player vs Player", subhead=(part.get("context") or _fit_subhead(evidence))[:m9_convert.COPY_LIMITS["subhead"]], min_seconds=float(part.get("min_seconds", 5.8)), weight=1.3))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid == "T09":
        if ct != "rolling_lines" and row.get("calculation") not in ("player_last5_scoring", "player_last5_ts", "player_game_scoring"):
            raise TemplateError(f"Recent Form supports rolling-lines, last-five and observed game-scoring form ideas; idea #{row['id']} is {ct}/{row.get('calculation') or 'other'}.", code="incompatible_idea")
        parts = _parts_for_evidence(evidence, tid, ctx)
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.4, weight=0.9))
        for pi, part in enumerate(parts, start=1):
            raw.append(_data_scene(tid, series, evidence, bundle, part["stage"], "Recent Form", f"{tid.lower()}-form{pi if len(parts) > 1 else ''}", title=evidence.get("template_name") or "Recent Form", subhead=(part.get("context") or _fit_subhead(evidence))[:m9_convert.COPY_LIMITS["subhead"]], min_seconds=float(part.get("min_seconds", 5.6)), weight=part.get("weight", 1.25)))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid in ("T06", "T07", "T18", "T11", "T10"):
        parts = _parts_for_evidence(evidence, tid, ctx)
        if tid == "T10" and ct != "slope":
            raise TemplateError(f"The Biggest Improvers supports slope ideas; idea #{row['id']} is {ct}.", code="incompatible_idea")
        if tid in ("T06", "T07", "T18") and (series != "sunday" or row.get("entity_type") != "team"):
            raise TemplateError(f"{spec['title']} requires a Sunday team idea; idea #{row['id']} is {series}/{row.get('entity_type')}.", code="incompatible_idea")
        if tid == "T18" and int(row["id"]) not in (41, 46, 47, 48, 49):
            raise TemplateError(f"Positional Matchup supports the Sunday positional share/edge ideas (#41, #46–#49); idea #{row['id']} is {ct}.", code="incompatible_idea")
        if tid == "T11" and (row.get("entity_type") != "team" or ct not in ("radar", "similarity", "profile_card", "stacked_share", "category_combo", "small_multiple")):
            raise TemplateError(f"Team DNA requires a team identity idea (radar, similarity, profile, share, category or small-multiple); idea #{row['id']} is {ct}/{row.get('entity_type')}.", code="incompatible_idea")
        fx = fixture if tid in FIXTURE_TEMPLATES else None
        hook_sub = _fit_subhead(evidence)
        hook_head = evidence.get("headline") or spec["title"]
        if tid == "T07":
            hook_head = f"Game of the Week: {evidence.get('headline')}"[:m9_convert.COPY_LIMITS["headline"]]
        elif fx:
            hook_sub = f"{hook_sub} · confirmed upcoming fixture"[:m9_convert.COPY_LIMITS["subhead"]]
        raw.append(_hook_scene(tid, series, evidence, bundle, headline=hook_head, subhead=hook_sub, min_seconds=3.5, weight=0.9))
        for pi, part in enumerate(parts, start=1):
            title_override = evidence.get("template_name") or spec["title"]
            if len(parts) > 1:
                title_override = f"{title_override} · part {pi}"
            label = f"{spec['short_title']} · {pi}/{len(parts)}" if len(parts) > 1 else spec["short_title"]
            raw.append(_data_scene(tid, series, evidence, bundle, part["stage"], label, f"{tid.lower()}-data{pi}", title=title_override, subhead=(part.get("context") or _fit_subhead(evidence))[:m9_convert.COPY_LIMITS["subhead"]], kicker_suffix=(f"PART {pi}/{len(parts)}" if len(parts) > 1 else ""), min_seconds=float(part.get("min_seconds", 5.6)), weight=part.get("weight", 1.25)))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    if tid in ("T15", "T16"):
        if tid == "T15" and not (row.get("entity_type") == "player" and ct == "line_series" and int(row["id"]) in (40, 58, 59, 74)):
            raise TemplateError(f"Career Evolution supports observed player career line-series ideas; idea #{row['id']} is {ct}/{row.get('entity_type')}.", code="incompatible_idea")
        if tid == "T16" and not (row.get("entity_type") == "league" and ct in ("timeline", "line_series")):
            raise TemplateError(f"EuroLeague Evolution supports league timeline/line-series ideas; idea #{row['id']} is {ct}/{row.get('entity_type')}.", code="incompatible_idea")
        parts = _parts_for_evidence(evidence, tid, ctx)
        findings = [_plain(f) for f in (evidence.get("findings") or []) if _plain(f)]
        raw.append(_hook_scene(tid, series, evidence, bundle, min_seconds=3.5, weight=0.9))
        for pi, part in enumerate(parts[:2], start=1):
            raw.append(_data_scene(tid, series, evidence, bundle, part["stage"], "Career Evolution" if tid == "T15" else "EuroLeague Evolution", f"{tid.lower()}-history{pi if len(parts) > 1 else ''}", title=evidence.get("template_name") or spec["title"], subhead=(part.get("context") or _fit_subhead(evidence))[:m9_convert.COPY_LIMITS["subhead"]], min_seconds=float(part.get("min_seconds", 5.4)), weight=part.get("weight", 1.3)))
        if findings:
            raw.append(_text_scene(tid, series, evidence, bundle, "Career markers" if tid == "T15" else "Era markers", findings[:3], f"{tid.lower()}-markers", subhead="Observed completed-season milestones only.", min_seconds=4.4, weight=0.95))
        raw.append(_close_scene(tid, series, evidence, bundle))
        return raw, series, title, meta_note

    raise TemplateError(f"{tid} has no compiler for idea #{row.get('id')}.", code="incompatible_idea")


def _normalise_template_scenes(raw_scenes: list[dict], tid: str, series: str, duration_seconds: int, style: str) -> tuple[list[dict], dict, dict]:
    style_def = next((s for s in m9_convert.STYLES if s["key"] == style), None)
    if style_def is None:
        raise TemplateError(f"Unknown animation style “{style}”. Choose editorial, punchy or cinematic.", code="invalid_style", status=422)
    target_frames = int(duration_seconds) * FPS
    min_seconds = [float(sc["min_seconds"]) for sc in raw_scenes]
    weights = [float(sc.get("weight", 1.0)) for sc in raw_scenes]
    required = sum(max(m9_convert.MIN_SCENE_FRAMES, int(math.ceil(ms * FPS - 1e-9))) for ms in min_seconds)
    frames, alloc_err = m9_convert._allocate_frames(min_seconds, weights, target_frames)
    if frames is None:
        if alloc_err == "minimum_exceeds_preset":
            msg = f"{TEMPLATE_SPECS[tid]['title']} ({TEMPLATE_SPECS[tid]['short_title']}) cannot fit {duration_seconds}s with readable scenes: {len(raw_scenes)} scene(s) need at least {required / FPS:.1f}s. Choose a longer allowed duration or another template/idea; no scene was omitted or truncated."
            code = "duration_conflict"
        else:
            msg = f"{TEMPLATE_SPECS[tid]['title']} cannot fit {duration_seconds}s within the 2–20s per-scene limit ({alloc_err}). Choose another duration or template."
            code = "duration_conflict"
        raise TemplateError(msg, code=code, details={"required_seconds": round(required / FPS, 2), "target_seconds": duration_seconds, "durations": TEMPLATE_SPECS[tid]["durations"]})
    shells = [m9_convert._normalise_scene_shell(sc, frames[i], series, style, i, {}) for i, sc in enumerate(raw_scenes)]
    try:
        scenes = m9_studio_scenes.normalize_scenes(shells, tid, series=series)
    except m9_studio_data.StudioConfigError as exc:
        raise TemplateError(f"Template scene configuration is invalid: {exc}", code=getattr(exc, "code", "invalid_config"), status=422, details={"field": getattr(exc, "field", "")}) from exc
    meta = m9_studio_scenes.composition_meta(scenes)
    if int(meta["total_frames"]) != target_frames:
        raise TemplateError(f"Internal frame mismatch: template {tid} needs {target_frames} frames but produced {meta['total_frames']}.", code="frame_mismatch", status=500)
    return scenes, meta, style_def


def compile_template(template_id: str, payload: dict | None = None, *, bundle: dict | None = None, evidence_cache: dict | None = None, render_doc: bool = True) -> dict:
    payload = payload or {}
    spec = get_spec(template_id); tid = spec["id"]
    bundle = bundle or m3.get_current_bundle()
    try:
        duration = int(payload.get("duration_seconds") or payload.get("duration") or spec["default_seconds"])
    except (TypeError, ValueError) as exc:
        raise TemplateError("duration_seconds must be an integer.", code="invalid_duration", status=422) from exc
    if duration not in spec["durations"]:
        raise TemplateError(f"{tid} {spec['title']} supports durations {spec['durations']} seconds (default {spec['default_seconds']}s); got {duration}.", code="invalid_duration", status=422, details={"durations": spec["durations"], "default_seconds": spec["default_seconds"]})
    style = str(payload.get("style") or "editorial").lower()
    if style not in STYLE_KEYS:
        raise TemplateError(f"Unknown animation style “{style}”. Choose editorial, punchy or cinematic.", code="invalid_style", status=422)
    reg = registry_map()
    idea_id = payload.get("idea_id")
    if idea_id in (None, ""):
        idea_id = spec["default_idea_id"]
    try:
        idea_id = int(idea_id)
    except (TypeError, ValueError) as exc:
        raise TemplateError("idea_id must be an integer canonical idea id.", code="invalid_idea", status=422) from exc
    row = reg.get(idea_id)
    if row is None:
        raise TemplateError(f"Canonical idea #{idea_id} was not found in the 90-idea registry.", code="unknown_idea", status=404)
    if tid == "T08":
        # Show-level template: still require a valid canonical idea reference; use Sunday ideas.
        if row.get("series") != "sunday":
            raise TemplateError("Three Games to Watch uses Sunday ideas and confirmed upcoming fixtures.", code="incompatible_idea")
    fixture_ctx = None
    fixture = None
    cfg = None
    if tid in ("T06", "T07", "T18") or (row.get("series") == "sunday" and payload.get("fixture_id") not in (None, "")):
        fixture_ctx = _week_fixture_context(bundle)
    if tid != "T08":
        cfg, fixture = _config_for_template(tid, row, bundle, payload.get("fixture_id"), fixture_ctx)
    if TID_IS_QUIZ := tid in QUIZ_TEMPLATE_IDS:
        if row.get("chart_type") not in ("quiz_reveal", "clue_reveal"):
            raise TemplateError(f"{tid} {spec['title']} requires a quiz_reveal/clue_reveal idea with a separate reveal; idea #{idea_id} is {row.get('chart_type')}.", code="incompatible_idea")
        if tid == "T13" and row.get("chart_type") != "clue_reveal":
            raise TemplateError("Guess the Team requires a clue_reveal team idea.", code="incompatible_idea")
        if tid in ("T12", "T14") and row.get("chart_type") != "quiz_reveal":
            raise TemplateError(f"{tid} requires a quiz_reveal player idea.", code="incompatible_idea")
    if tid == "T08":
        evidence = {"series": "sunday", "template_name": spec["title"], "headline": spec["title"], "available": True, "findings": [], "source": bundle.get("source") or {}}
    else:
        evidence = _cached_evidence(idea_id, bundle, evidence_cache if payload.get("fixture_id") in (None, "") and tid not in FIXTURE_TEMPLATES else None, cfg)
        if not evidence.get("available"):
            reason = evidence.get("unavailable_message") or evidence.get("status_note") or evidence.get("blocked_reason") or "Evidence is unavailable in the frozen bundle."
            raise TemplateError(f"Idea #{idea_id} ({row.get('title')}) is blocked for {tid}: {reason}", code="blocked_evidence", status=422, details={"idea_id": idea_id, "data_status": evidence.get("status"), "template_id": tid})
    extra = {"fixture_id": payload.get("fixture_id"), "fixture_ids": payload.get("fixture_ids"), "evidence_cache": evidence_cache}
    raw_scenes, series, title, context_meta = _build_raw_scenes(tid, row, idea_id, bundle, evidence, fixture_ctx, fixture, extra)
    if len(raw_scenes) > 12:
        raise TemplateError(f"Template {tid} produced {len(raw_scenes)} scenes; the editable composition limit is 12.", code="too_many_scenes")
    scenes, meta, style_def = _normalise_template_scenes(raw_scenes, tid, series, duration, style)
    stage_data = {}
    for sc in raw_scenes:
        stage_data[sc["key"]] = {"type": (sc.get("stage") or {}).get("type") or "plain", "data": copy.deepcopy((sc.get("stage") or {}).get("data") or {}), "tiles": copy.deepcopy(sc.get("tiles") or [])}
    snap_meta = m9_studio_data.dataset_source(bundle)
    season_label = snap_meta.get("season_label") or ""
    snap_id = snap_meta.get("snapshot_id")
    current_snap = DataSnapshot.objects.filter(is_current=True).first()
    snapshot_stale = bool(current_snap and snap_id and int(snap_id) != int(current_snap.id))
    source_meta = {
        "template_library": True, "template_version": TEMPLATE_VERSION, "template_id": tid, "template_title": title,
        "template_short_title": spec["short_title"], "template_series_scope": spec["series_scope"],
        "adaptation": spec["adaptation"], "idea_ids": context_meta.get("idea_ids") or ([idea_id] if tid != "T08" else []),
        "inspiration_idea_id": idea_id, "idea_title": row.get("title"), "idea_series": row.get("series"), "idea_chart_type": row.get("chart_type"),
        "episode": ("STAT DROP · " if series == "wednesday" else "MATCHUP WATCH · ") + season_label,
        "series": series, "duration_seconds": duration, "total_frames": meta["total_frames"], "style": style, "style_label": style_def["label"],
        "controls": {"idea_id": idea_id, "duration_seconds": duration, "style": style, "fixture_id": context_meta.get("fixture")},
        "fixture_id": context_meta.get("fixture"), "fixture_ids": context_meta.get("fixture_ids"), "fixture_count": context_meta.get("fixture_count"), "week_start": context_meta.get("week_start"), "week_end": context_meta.get("week_end"),
        "source_snapshot_id": snap_id, "current_snapshot_id": current_snap.id if current_snap else None, "source_snapshot_stale": snapshot_stale,
        "source_snapshot_meta": {"snapshot_id": snap_id, "data_date": snap_meta.get("data_date"), "season_label": season_label, "snapshot_created_at": snap_meta.get("snapshot_created_at"), "source": snap_meta.get("source")},
        "warnings": ([f"Source snapshot #{snap_id} is not the current snapshot #{current_snap.id}; the template composition is pinned to its creation snapshot and never refreshes silently."] if snapshot_stale else []),
        "pinned_refresh_policy": "Video template compositions are pinned to the validated snapshot at creation. Data refresh is disabled in the editor; create a new video from the template library to use newer validated data. Copy, timing, style, locks and revisions remain editable.",
        "coverage": {"template_count": len(TEMPLATE_ORDER), "idea_id": idea_id, "idea_chart_type": row.get("chart_type")},
        "source_evidence": {"headline": _plain(evidence.get("headline")), "subtitle": _plain(evidence.get("subtitle")), "findings": [_plain(f) for f in (evidence.get("findings") or [])], "sample_text": _one_line(evidence.get("sample_text")), "units": _one_line(evidence.get("units")), "chart_type": row.get("chart_type"), "snapshot_id": snap_id},
    }
    result = {
        "ok": True, "template": public_meta_from_spec(tid), "spec": spec,
        "idea": {"id": idea_id, "title": row.get("title"), "series": row.get("series"), "chart_type": row.get("chart_type"), "entity_type": row.get("entity_type"), "selected_fixture": context_meta.get("fixture"), "fixture_ids": context_meta.get("fixture_ids")},
        "series": series, "duration_seconds": duration, "style": style, "style_label": style_def["label"], "target_frames": duration * FPS,
        "scenes": scenes, "stage_data": stage_data, "source_meta": source_meta, "meta": meta, "fit": {"fits": True, "duration_seconds": duration, "target_frames": duration * FPS, "allocated_frames": meta["total_frames"], "scene_count": len(scenes), "exact_total_frames": meta["total_frames"] == duration * FPS},
        "evidence_summary": source_meta["source_evidence"], "html": None,
    }
    if render_doc:
        doc, comp_meta = m9_convert._build_document(series, {}, source_meta, scenes, stage_data, template_key=tid, title=title)
        if int(comp_meta["total_frames"]) != duration * FPS:
            raise TemplateError(f"Internal frame mismatch for {tid}: expected {duration * FPS}, got {comp_meta['total_frames']}.", code="frame_mismatch", status=500)
        result["html"] = doc
        result["meta"] = comp_meta
    return result


def public_meta_from_spec(tid: str) -> dict:
    spec = TEMPLATE_SPECS[tid]
    slug = re.sub(r"[^a-z0-9]+", "_", spec["title"].lower()).strip("_")
    return {
        "key": tid, "library_template": True, "id": tid, "title": spec["title"], "short_title": spec["short_title"],
        "series": spec["series_scope"], "series_scope": spec["series_scope"], "workflow": f"Video Template Library · {spec['default_seconds']}s default",
        "description": spec["description"], "long_description": spec["description"], "tags": list(spec["tags"]),
        "components": list(spec["components"]), "scene_order": list(spec["scene_order"]),
        "hook_description": spec["hook"], "closing_question": spec["closing_question"],
        "evidence_requirements": list(spec["evidence_requirements"]), "durations": list(spec["durations"]), "default_seconds": spec["default_seconds"],
        "default_idea_id": spec["default_idea_id"], "adaptation": spec["adaptation"], "controls": [], "chart_types": [], "metric_options": [],
        "approved_example": None, "conversion": True,
        "preview_video_url": f"/studio-exports/m9/templates/M9_2026-12-21_library_v1/media/{tid}_{slug}.mp4",
        "poster_url": f"/studio-exports/m9/templates/M9_2026-12-21_library_v1/posters/{tid}_start.png",
        "slug": slug,
    }


def template_public_meta(comp_or_tid) -> dict:
    tid = comp_or_tid.template_key if hasattr(comp_or_tid, "template_key") else str(comp_or_tid)
    spec = get_spec(tid)
    meta = public_meta_from_spec(spec["id"])
    if hasattr(comp_or_tid, "series") and getattr(comp_or_tid, "series", None):
        meta["series"] = comp_or_tid.series
    return meta


def template_dataset_summary(comp: VideoComposition) -> dict:
    sm = comp.source_meta or {}; ds = comp.dataset or {}
    return {
        "template": comp.template_key, "template_library": True, "conversion": True,
        "template_id": sm.get("template_id") or comp.template_key, "template_title": sm.get("template_title"),
        "idea_id": sm.get("inspiration_idea_id"), "idea_title": sm.get("idea_title"), "idea_ids": sm.get("idea_ids"),
        "idea_chart_type": sm.get("idea_chart_type"), "series": comp.series,
        "duration_seconds": sm.get("duration_seconds"), "style": sm.get("style"), "style_label": sm.get("style_label"),
        "source_snapshot_id": sm.get("source_snapshot_id"), "source_data_date": (sm.get("source_snapshot_meta") or {}).get("data_date"),
        "source_season": (sm.get("source_snapshot_meta") or {}).get("season_label"),
        "source_snapshot_stale": sm.get("source_snapshot_stale"), "current_snapshot_id": sm.get("current_snapshot_id"),
        "fixture_id": sm.get("fixture_id"), "fixture_ids": sm.get("fixture_ids"), "warnings": sm.get("warnings") or [],
        "pinned_refresh_policy": sm.get("pinned_refresh_policy"), "adaptation": sm.get("adaptation"),
        "controls": ds.get("controls") or sm.get("controls") or {},
    }


def template_pinned_error() -> TemplateError:
    return TemplateError(
        "This video template composition is pinned to the validated snapshot and frozen evidence used at creation; data refresh is disabled and nothing is refreshed silently. Copy, timing, style, locks and revisions remain editable. Create a new video from the Video Templates library to use newer validated data; this composition and its exports stay unchanged.",
        code="template_pinned", status=409,
    )


# ---------------------------------------------------------------------------
# Preview / create public services
# ---------------------------------------------------------------------------

def _int_or_none(v, field="idea_id"):
    if v in (None, ""):
        return None
    try:
        return int(v)
    except (TypeError, ValueError) as exc:
        raise TemplateError(f"{field} must be an integer.", code="invalid_config", status=400) from exc


def template_preview(payload: dict) -> dict:
    payload = payload if isinstance(payload, dict) else {}
    tid = str(payload.get("template_id") or payload.get("template") or "").upper()
    if not tid:
        raise TemplateError("template_id is required (T01–T20).", code="invalid_template", status=400)
    spec = get_spec(tid)
    idea_id = _int_or_none(payload.get("idea_id"), "idea_id")
    fixture_id = _int_or_none(payload.get("fixture_id"), "fixture_id")
    compiled = compile_template(tid, {"idea_id": idea_id, "fixture_id": fixture_id, "duration_seconds": payload.get("duration_seconds", payload.get("duration")), "style": payload.get("style", "editorial")}, render_doc=True)
    summaries = []
    for sc, ms in zip(compiled["scenes"], [s for s in compiled["meta"]["scenes"]]):
        summaries.append({
            "id": sc["id"], "label": sc["label"], "kind": sc["kind"], "duration": sc["duration"], "frames": ms["frames"],
            "start_frame": ms["start_frame"], "end_frame": ms["end_frame"], "headline": sc["copy"]["headline"], "subhead": sc["copy"]["subhead"],
            "takeaway": sc["copy"]["takeaway"], "question": sc["copy"]["question"], "kicker": sc["copy"]["kicker"],
            "stage_type": ((compiled.get("stage_data", {}).get(sc.get("source_key") or sc["id"]) or {}).get("type") or (sc.get("stage") or {}).get("type") or ""), "warnings": compiled["source_meta"].get("warnings") or [],
        })
    return {
        "ok": True, "template": compiled["template"], "idea": compiled["idea"], "settings": {"template_id": tid, "idea_id": compiled["idea"]["id"], "duration_seconds": compiled["duration_seconds"], "style": compiled["style"], "fixture_id": compiled["idea"].get("selected_fixture")},
        "durations": spec["durations"], "default_seconds": spec["default_seconds"], "styles": m9_convert.STYLES,
        "fit": compiled["fit"], "scenes": summaries, "meta": compiled["meta"], "html": compiled["html"], "evidence": compiled["evidence_summary"],
        "source_meta": compiled["source_meta"], "warnings": compiled["source_meta"].get("warnings") or [],
        "message": f"{spec['title']} preview ready: {compiled['fit']['scene_count']} scenes, {compiled['target_frames']} frames ({compiled['duration_seconds']}s at 30fps).",
    }


def create_template_composition(payload: dict, *, bundle: dict | None = None) -> tuple[VideoComposition, dict]:
    payload = payload if isinstance(payload, dict) else {}
    tid = str(payload.get("template_id") or payload.get("template") or "").upper()
    if not tid:
        raise TemplateError("template_id is required (T01-T20).", code="invalid_template", status=400)
    spec = get_spec(tid)
    idea_id = _int_or_none(payload.get("idea_id"), "idea_id")
    fixture_id = _int_or_none(payload.get("fixture_id"), "fixture_id")
    fixture_ids = payload.get("fixture_ids") if isinstance(payload.get("fixture_ids"), (list, tuple)) else None
    bundle = bundle or m3.get_current_bundle()
    compile_payload = {"idea_id": idea_id, "fixture_id": fixture_id, "duration_seconds": payload.get("duration_seconds", payload.get("duration")), "style": payload.get("style", "editorial")}
    if fixture_ids:
        compile_payload["fixture_ids"] = list(fixture_ids)
    compiled = compile_template(tid, compile_payload, bundle=bundle, render_doc=True)
    snap_id = (bundle.get("snapshot") or {}).get("id")
    snap = DataSnapshot.objects.filter(pk=snap_id).first() if snap_id else None
    if snap is None:
        snap = DataSnapshot.objects.filter(is_current=True).first()
    source_meta = compiled["source_meta"]
    dataset = {
        "schema": 1, "conversion": True, "template_library": True, "template": tid,
        "stage_data": compiled["stage_data"], "controls": source_meta.get("controls") or {},
        "idea_ids": source_meta.get("idea_ids") or [], "inspiration_idea_id": compiled["idea"]["id"],
        "source": {k: source_meta.get(k) for k in ("source_snapshot_id", "source_snapshot_meta", "template_id", "template_title", "idea_title", "idea_chart_type", "duration_seconds", "style", "fixture_id", "fixture_ids", "fixture_count")},
        "pinned_refresh_policy": source_meta.get("pinned_refresh_policy"),
    }
    name = _one_line(payload.get("name") or "")[:240]
    if not name:
        idea_title = _one_line(compiled["idea"].get("title") or "")[:80]
        name = f"{tid} {compiled.get('template', {}).get('title') or spec['title']} — {idea_title}"[:240]
    warnings = list(source_meta.get("warnings") or [])
    with transaction.atomic():
        comp = VideoComposition.objects.create(
            name=name, template_key=tid, series=compiled["series"], snapshot=snap, snapshot_meta=m9_studio_data.dataset_source(bundle),
            dataset=dataset, scenes=compiled["scenes"], editor_settings={"controls": {}, "zoom": 60, "playback_mode": "video", "safe_zone": True, "template_id": tid},
            claims_stale=bool(source_meta.get("source_snapshot_stale")), stale_warnings=warnings,
            source_meta=source_meta, conversion_key=None,
        )
        # Persist the creation revision with the same provenance fields used by M9.4 restore.
        payload_rev = {
            "name": comp.name, "template_key": tid, "series": comp.series, "snapshot_id": comp.snapshot_id, "snapshot_meta": copy.deepcopy(comp.snapshot_meta),
            "dataset": copy.deepcopy(comp.dataset), "editor_settings": copy.deepcopy(comp.editor_settings), "scenes": copy.deepcopy(comp.scenes),
            "claims_stale": comp.claims_stale, "stale_warnings": copy.deepcopy(warnings), "source_meta": copy.deepcopy(comp.source_meta),
        }
        VideoCompositionRevision.objects.create(composition=comp, kind="create", note=f"Created from Video Template {tid} · {spec['title']} · snapshot #{comp.snapshot_id}"[:240], payload=payload_rev)
    return comp, compiled


def template_catalog(bundle: dict | None = None) -> list[dict]:
    # Candidate template ids depend only on the canonical registry; no dataset is required to list the 20 templates.
    reg = registry_rows()
    specs = []
    for tid in TEMPLATE_ORDER:
        spec = TEMPLATE_SPECS[tid]; meta = public_meta_from_spec(tid)
        candidates = [int(r["id"]) for r in reg if tid in candidate_template_ids(r)]
        specs.append({**meta, "candidate_idea_ids": candidates, "candidate_count": len(candidates)})
    return specs


def idea_compatibility(idea_id: int, bundle: dict | None = None, evidence_cache: dict | None = None) -> dict:
    """Actual compatibility evaluation for one canonical idea across candidate templates.

    Compatibility means the template compiler accepted the real idea evidence and
    the frozen bundle and produced readable scenes at the template's default
    duration (and any listed other allowed durations). This is deliberately
    stricter than chart-type/registry presence; only the chosen template is
    additionally rendered as the idea's sample video.
    """
    bundle = bundle or m3.get_current_bundle()
    reg = registry_map(); row = reg.get(int(idea_id))
    if row is None:
        raise TemplateError(f"Canonical idea #{idea_id} was not found.", code="unknown_idea", status=404)
    cache = evidence_cache if evidence_cache is not None else {}
    try:
        ev = _cached_evidence(int(idea_id), bundle, cache, None)
    except Exception as exc:  # noqa: BLE001
        ev = {"available": False, "status": "calculation_error", "unavailable_message": str(exc)}
    availability = {
        "available": bool(ev.get("available")),
        "status": ev.get("status") or ("available" if ev.get("available") else "unavailable"),
        "reason": _one_line(ev.get("unavailable_message") or ev.get("status_note") or ev.get("blocked_reason") or ""),
        "snapshot_id": (bundle.get("snapshot") or {}).get("id"),
        "data_date": (bundle.get("source") or {}).get("data_date"),
        "season_label": (bundle.get("source") or {}).get("season_label"),
        "player_game_logs": bool(bundle.get("player_game_logs")),
    }
    supported: dict[str, dict] = {}
    template_reasons: dict[str, dict] = {}
    for tid in candidate_template_ids(row):
        spec = TEMPLATE_SPECS[tid]
        if not ev.get("available"):
            template_reasons[tid] = {"code": "blocked_evidence", "message": availability["reason"] or "Evidence unavailable in frozen bundle."}
            continue
        ok_durations = []
        first_reason = None
        for duration in spec["durations"]:
            try:
                compile_template(tid, {"idea_id": int(idea_id), "duration_seconds": duration, "style": "editorial"}, bundle=bundle, evidence_cache=cache, render_doc=False)
                ok_durations.append(duration)
            except TemplateError as exc:
                if first_reason is None:
                    first_reason = {"code": exc.code, "message": exc.message}
            except Exception as exc:  # noqa: BLE001
                if first_reason is None:
                    first_reason = {"code": "compile_error", "message": f"{type(exc).__name__}: {exc}"}
        if ok_durations:
            supported[tid] = {"id": tid, "title": spec["title"], "durations": ok_durations, "default_seconds": spec["default_seconds"], "components": spec["components"], "scene_order": spec["scene_order"], "adaptation": spec["adaptation"]}
        elif first_reason:
            template_reasons[tid] = first_reason
    supported_ids = [tid for tid in candidate_template_ids(row) if tid in supported]
    recommended = recommended_template_ids(row, supported_ids)
    return {"idea_id": int(idea_id), "row": row, "evidence": ev, "availability": availability, "supported": supported, "supported_ids": supported_ids, "recommended": recommended, "template_reasons": template_reasons}
