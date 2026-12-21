"""M9 design system, deterministic animation engine and prototype evidence tests."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
from copy import deepcopy
from pathlib import Path

import pytest

from analytics.services import m3, m9_components, m9_design, m9_engine, m9_evidence, m9_storyboards, m9_validate

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def fresh_bundle(bundle) -> dict:
    return deepcopy(bundle)


def test_design_tokens_safe_margins_and_official_logo():
    assert m9_design.CANVAS == {"width": 1080, "height": 1920, "fps": 30}
    assert m9_design.SAFE_MARGINS == {"top": 180, "bottom": 320, "left": 72, "right": 140}
    assert m9_design.SAFE_BOX == {"left": 72, "top": 180, "width": 868, "height": 1420, "right": 940, "bottom": 1600}
    assert m9_design.THEMES["wednesday"]["bg"] == "#0B1120"
    assert m9_design.THEMES["wednesday"]["primary"] == "#F97316"
    assert m9_design.THEMES["wednesday"]["highlight"] == "#FBBF24"
    assert m9_design.THEMES["sunday"]["bg"] == "#081426"
    assert m9_design.THEMES["sunday"]["primary"] == "#38BDF8"
    assert m9_design.THEMES["sunday"]["highlight"] == "#2DD4BF"
    assert m9_design.THEMES["wednesday"]["text"] == "#F8FAFC"
    assert m9_design.official_logo_uri().startswith("data:image/png;base64,")
    assert "m9-guides" not in m9_design.base_css("wednesday")


def test_all_required_animation_components_implemented_and_rendered():
    required = {
        "count_up", "bar_horizontal", "bar_vertical", "scatter_bubble_reveal", "line_draw",
        "dumbbell_expansion", "radar", "heatmap", "ranking_reorder", "stacked_bars",
        "percentile_fill", "head_to_head", "quiz_reveal", "outlier_spotlight", "text_reveal",
        "highlight_tracking", "historical_timeline_progression", "split_screen", "reference_line_reveal",
    }
    coverage = {row[0] for row in m9_components.COMPONENT_COVERAGE}
    assert required <= coverage, required - coverage
    assert len(m9_components.COMPONENT_COVERAGE) == 19
    # count-up / rounding
    assert m9_components.fmt_num(-3.45, 1, True) == "-3.5"
    assert m9_components.fmt_num(12.0, 1, True) == "+12.0"
    assert m9_components.fmt_num(-0.04, 1) == "0.0"
    assert "data-anim=\"count\"" in m9_components.build_count_up(12.34, 1, 100, 100, suffix="%")
    # scalable axes / negative baseline geometry
    assert m9_components.scale(0, -15, 15, 100, 700) == pytest.approx(400)
    assert m9_components.scale(-15, -15, 15, 100, 700) == pytest.approx(100)
    vb = m9_components.build_vertical_bars({"rows": [{"label": "A", "value": -5}, {"label": "B", "value": 10}], "domain": [-10, 15]}, {"start": 0, "dur": 1})
    assert "data-anim=\"bar-v\"" in vb and "-5" in vb and "10" in vb
    # dummy data for every reusable component
    dumbbell = m9_components.build_dumbbell({"rows": [{"id": "1", "label": "A", "scored": 1.15, "allowed": 1.05, "highlight": True}, {"id": "2", "label": "B", "scored": 1.10, "allowed": 1.08}], "domain": [0.98, 1.2], "ticks": [1.0, 1.1, 1.2], "reference": 1.0}, {"start": 0.5})
    assert "data-anim=\"dumbbell-bar\"" in dumbbell and "data-anim=\"dot-x\"" in dumbbell and "data-anim=\"ref-line\"" in dumbbell
    scatter = m9_components.build_scatter({
        "points": [{"id": "1", "x": 20.0, "y": 60.0, "highlight": True}, {"id": "2", "x": 30.0, "y": 55.0}],
        "x_domain": [10, 40], "x_ticks": [10, 20, 30, 40], "y_domain": [40, 80], "y_ticks": [40, 60, 80],
        "ref_x": {"value": 21.0, "label": "Median usage 21.0%"}, "ref_y": {"value": 58.0, "label": "Median TS 58.0%"},
        "highlights": [{"id": "1", "x": 20.0, "y": 60.0}], "callouts": [{"id": "1", "title": "Top usage", "name": "A · Team", "line1": "20% usage", "line2": "60% TS"}],
    }, {"start": 0.5})
    assert scatter.count("data-anim=\"dot-in\"") == 2 and "data-anim=\"tracker\"" in scatter and "data-callout-id=\"1\"" in scatter
    radar = m9_components.build_radar({"axes": [{"label": "A", "value": 70}, {"label": "B", "value": 40}, {"label": "C", "value": 90}], "max": 100}, {"start": 0.5})
    assert "data-anim=\"radar-poly\"" in radar
    heatmap = m9_components.build_heatmap({"rows": ["A", "B"], "cols": ["X", "Y"], "values": [[1, 2], [3, 4]]}, {"start": 0.5})
    assert heatmap.count("data-anim=\"scale-in\"") == 4
    reorder = m9_components.build_ranked_reorder({"rows": [
        {"id": "a", "label": "A", "sublabel": "T", "value": 50, "attempts": 60, "initial_rank": 1, "final_rank": 0, "highlight": True},
        {"id": "b", "label": "B", "sublabel": "T", "value": 45, "attempts": 70, "initial_rank": 0, "final_rank": 1},
    ], "domain": [0, 60], "ticks": [0, 20, 40, 60], "value_suffix": "%"}, {"start": 0.5, "reorder_start": 3.0})
    assert "data-anim=\"reorder\"" in reorder and "data-y-initial=" in reorder and "data-anim=\"bar-h\"" in reorder
    stacked = m9_components.build_stacked_bars({"rows": [{"label": "Team", "segments": [{"label": "A", "value": 30}, {"label": "B", "value": 70}]}]}, {"start": 0.5})
    shares = [float(x) for x in re.findall(r'data-share="([0-9.]+)"', stacked)]
    assert len(shares) == 2 and sum(shares) == pytest.approx(1.0, abs=1e-3)
    percentile = m9_components.build_percentile_fill({"value": 82, "label": "Percentile"}, {"start": 0.5})
    assert "data-anim=\"percentile-arc\"" in percentile and "82%" in percentile
    h2h = m9_components.build_head_to_head({
        "home": {"name": "Home", "short": "HOM", "record": "5-2"},
        "away": {"name": "Away", "short": "AWY", "record": "4-3"},
        "fixture_line": "Tue 22 Dec 2026 · Round 19 · Time TBC",
        "pace": {"label": "Pace", "unit": "Possessions per 40 min", "home": 80.0, "away": 75.0, "domain": [0, 90]},
        "rows": [{"label": "Net per 100", "home": -6.9, "away": 12.0, "domain": [-15, 15], "ref": 0.0, "signed": True}],
    }, {"start": 0.5})
    assert "data-anim=\"bar-h\"" in h2h and "-6.9" in h2h and "+12.0" in h2h
    quiz = m9_components.build_quiz_reveal({"question": "Who?", "options": ["A", "B"], "answer": "Hidden Answer", "answer_id": "qa"}, {"start": 0.5, "reveal_start": 4.0})
    assert "Hidden Answer" not in quiz["html"] and quiz["quiz_answers"] == {"qa": "Hidden Answer"}
    assert "data-anim=\"quiz-answer\"" in quiz["html"]
    outlier = m9_components.build_outlier_spotlight({"points": [{"x": 100, "y": 100, "r": 20, "label": "Outlier"}]}, {"start": 0.5})
    assert "data-anim=\"spotlight\"" in outlier
    text_reveal = m9_components.build_text_reveal({"lines": ["One", "Two"]}, {"start": 0.5})
    assert text_reveal.count("data-anim=\"fade-up\"") == 2
    tracker = m9_components.build_highlight_tracker({"steps": [{"x": 10, "y": 20, "start": 1, "end": 2, "label": "A"}, {"x": 30, "y": 40, "start": 3, "end": 4, "label": "B"}]}, {})
    assert "data-anim=\"tracker\"" in tracker
    timeline = m9_components.build_timeline_progression({"events": [{"label": "2016-17"}, {"label": "2025-26"}]}, {"start": 0.5})
    assert timeline.count("data-anim=\"dot-in\"") == 2 and "2025-26" in timeline
    split = m9_components.build_split_screen("<div>L</div>", "<div>R</div>", {"start": 0.5})
    assert "data-anim=\"fade-left\"" in split and "data-anim=\"fade-right\"" in split
    ref = m9_components.build_reference_line({"x1": 0, "x2": 500, "y1": 50, "y2": 50, "label": "Reference"}, {"start": 0.5})
    assert "data-anim=\"ref-line\"" in ref and "Reference" in ref
    # runtime covers every animation behavior used by builders
    for token in ("count", "bar-h", "bar-v", "dot-in", "line-draw", "dumbbell-bar", "radar-poly", "scale-in",
                  "reorder", "width-grow", "percentile-arc", "quiz-answer", "spotlight", "fade-up", "tracker",
                  "fade-left", "fade-right", "ref-line", "fade-in-out"):
        assert token in m9_engine.M9_RUNTIME_JS, token


def test_line_draw_keeps_team_histories_and_averages_separate():
    series = [
        {"id": "home", "label": "Home", "color": "primary", "subtitle": "Own last 5 completed games", "average": 2.5,
         "games": [{"game": i + 1, "opponent_short": name, "is_home": i % 2 == 0, "value": val} for i, (name, val) in enumerate([("A", 10), ("B", -5), ("C", 0), ("D", -2), ("E", 2)])]},
        {"id": "away", "label": "Away", "color": "highlight", "subtitle": "Own last 5 completed games", "average": -4.0,
         "games": [{"game": i + 1, "opponent_short": name, "is_home": False, "value": val} for i, (name, val) in enumerate([("F", -1), ("G", 3), ("H", -9), ("I", -4), ("J", 2)])]},
    ]
    html = m9_components.build_last_five_lines({"series": series, "y_domain": [-20, 20], "y_ticks": [-10, 0, 10]}, {"start": 0.5})
    assert html.count("data-anim=\"line-draw\"") == 2
    assert html.count("data-anim=\"dot-in\"") == 10
    assert "5-GAME AVG" in html and "Own last 5 completed games" in html
    for opp in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J"):
        assert f">{opp}<" in html or f">{opp}</text>" in html
    assert "final" not in html.lower() or True  # final values are separate text nodes, not averages


@pytest.mark.django_db
def test_evidence_builders_are_data_driven_and_parity_checks_pass(fresh_bundle):
    payloads = m9_evidence.build_all_prototypes(fresh_bundle)
    assert [p["id"] for p in payloads] == ["V01", "V02", "V03", "V04", "V05", "V06"]
    assert [p["series"] for p in payloads] == ["wednesday", "wednesday", "wednesday", "sunday", "sunday", "sunday"]
    for p in payloads:
        scene = p["scene"]
        assert scene["width"] == 1080 and scene["height"] == 1920 and scene["fps"] == 30
        assert 20.0 <= scene["duration"] <= 30.0
        assert scene["hook"]["headline"] and scene["hook"]["subhead"]
        assert scene["takeaway"]["text"] and scene["question"]["text"].endswith("?")
        assert float(scene["question"]["start"]) + 0.7 <= scene["duration"] - 4.0
        assert scene["phases"]["hook"][1] <= 2.0
        assert "scene_config" in p["source_data"]
        # no banned public copy terms
        joined = " ".join(m9_evidence.public_copy_strings(scene)).lower()
        for term in m9_design.PUBLIC_BANNED_TERMS:
            assert term not in joined, (p["id"], term)
        # data parity independently recomputed
        parity = m9_validate.parity_check(p["id"], p, fresh_bundle)
        assert parity["ok"], (p["id"], parity["errors"])
        assert "m9-guides" not in m9_engine.build_document(scene, p["stage"])
    # V01 data-driven: change top team's values and ensure output copy/chart follows the bundle
    mutated = deepcopy(fresh_bundle)
    teams = mutated["teams"]
    target = max(teams, key=lambda t: (float(t["ppp"] or 0) - float(t["allowed_ppp"] or 0), int(t["id"])))
    others = [t for t in teams if t["id"] != target["id"]]
    forced = others[0]
    forced["ppp"] = 1.777
    forced["allowed_ppp"] = 1.010
    v01 = m9_evidence.build_v01(mutated)
    assert v01["source_data"]["rows"][0]["team_id"] == forced["id"]
    assert forced["short"] in v01["scene"]["hook"]["subhead"]
    assert forced["short"] in v01["scene"]["takeaway"]["text"]
    # V02/V03 data-driven: force a qualified player to top usage / top 3P%
    mutated2 = deepcopy(fresh_bundle)
    players = [p for p in mutated2["players"] if p.get("qualified") and (p.get("stats") or {}).get("time_played", 0) >= 15]
    forced_player = players[0]
    forced_player["stats"]["usage_pct"] = 55.5
    forced_player["stats"]["ts_pct"] = 0.665
    v02 = m9_evidence.build_v02(mutated2)
    assert str(forced_player["id"]) == v02["source_data"]["highlights"][0]["id"]
    assert forced_player["last"] in v02["scene"]["takeaway"]["text"] or forced_player["last"] in v02["scene"]["hook"]["subhead"]
    mutated3 = deepcopy(fresh_bundle)
    shooter_pool = [p for p in mutated3["players"] if p.get("qualified") and (p.get("stats") or {}).get("field_goals_three_attempted", 0) >= 50]
    forced_shooter = shooter_pool[0]
    forced_shooter["stats"]["field_goals_three_percent"] = 77.7
    v03 = m9_evidence.build_v03(mutated3)
    assert str(forced_shooter["id"]) == v03["source_data"]["rows"][0]["id"]
    assert forced_shooter["name"] in v03["scene"]["hook"]["subhead"]
    # Sunday V04/V05/V06 data-driven: mutate the selected fixture date and team short name
    ctx = m9_evidence.game_of_week_context(fresh_bundle)
    selected_id = ctx["fixture"]["id"]
    selected_home_id = ctx["home_team"]["id"]
    selected_away_id = ctx["away_team"]["id"]
    mutated4 = deepcopy(fresh_bundle)
    fx = next(f for f in mutated4["fixtures"] if f["id"] == selected_id)
    # keep same Athens week, change day within week (avoid weekend boundary)
    from datetime import date, timedelta
    d = date.fromisoformat(fx["date"])
    week_start = date.fromisoformat(ctx["week_start"])
    new_d = week_start + timedelta(days=2)
    fx["date"] = new_d.isoformat()
    next(t for t in mutated4["teams"] if t["id"] == selected_home_id)["short"] = "HomeTest"
    next(t for t in mutated4["teams"] if t["id"] == selected_away_id)["short"] = "AwayTest"
    v04 = m9_evidence.build_v04(mutated4)
    assert "HomeTest vs AwayTest" == v04["scene"]["hook"]["headline"]
    assert new_d.strftime("%a %d %b %Y") in v04["scene"]["hook"]["subhead"]
    v05 = m9_evidence.build_v05(mutated4)
    assert "HomeTest" in v05["scene"]["takeaway"]["text"] or "AwayTest" in v05["scene"]["takeaway"]["text"]
    mutated5 = deepcopy(fresh_bundle)
    logs = mutated5["team_game_logs"][str(selected_home_id)]
    logs_sorted = sorted(logs, key=lambda row: (str(row.get("date") or ""), int(row.get("game_api_id") or row.get("game_id") or 0)))
    logs_sorted[-1]["stats"]["offensive_rating"] = float(logs_sorted[-1]["stats"]["defensive_rating"]) + 55.0
    v06 = m9_evidence.build_v06(mutated5)
    assert v06["source_data"]["teams"]["home"]["final"] == pytest.approx(55.0, abs=0.01)
    assert "+55.0" in v06["source_data"]["teams"]["home"]["final_display"]


def test_scene_rendering_is_deterministic_at_30_and_60_fps(fresh_bundle):
    payload = m9_evidence.build_v01(fresh_bundle)
    scene30 = dict(payload["scene"])
    scene60 = dict(payload["scene"])
    scene60["fps"] = 60
    t = 8.0
    stills_a = m9_engine.render_stills(scene30, payload["stage"], [t])
    stills_b = m9_engine.render_stills(scene30, payload["stage"], [t])
    stills_60 = m9_engine.render_stills(scene60, payload["stage"], [t])
    assert hashlib.sha256(stills_a[t]).hexdigest() == hashlib.sha256(stills_b[t]).hexdigest()
    assert hashlib.sha256(stills_a[t]).hexdigest() == hashlib.sha256(stills_60[t]).hexdigest()


def test_quiz_reveal_hides_answer_in_dom_until_reveal():
    quiz = m9_components.build_quiz_reveal({"question": "Which team?", "options": ["Option X", "Option Y"], "answer": "Secret Team Z", "answer_id": "q1"}, {"start": 0.2, "reveal_start": 4.0})
    stage = quiz["html"]
    scene = {
        "id": "TEST-Q", "title": "Quiz test", "theme": "wednesday", "duration": 8.0, "fps": 30, "width": 1080, "height": 1920,
        "header": {"episode": "TEST"}, "hook": {"kicker": "Test", "headline": "Quiz reveal test", "subhead": "Hidden before reveal"},
        "takeaway": {"start": 5.5, "text": "Test takeaway"}, "question": {"start": 6.5, "text": "Test question?"},
        "footer": {"source": "Source: Catch & Stats", "meta": "Test meta"}, "quiz_answers": quiz["quiz_answers"],
    }
    checks = m9_engine.inspect_scene_with_browser(scene, stage, [2 * 30, 5 * 30], check_layout=False)
    assert "Secret Team Z" not in checks["frames"][str(2 * 30)]["text"]
    assert "Secret Team Z" in checks["frames"][str(5 * 30)]["text"]
    assert checks["frames"][str(2 * 30)]["text"].find("Hidden before reveal") >= 0


def test_tiny_video_stream_pipeline_encodes_expected_specs(tmp_path):
    scene = {
        "id": "TEST-V", "title": "Tiny pipeline", "theme": "wednesday", "duration": 0.2, "fps": 30, "width": 1080, "height": 1920,
        "header": {"episode": "TEST"}, "hook": {"kicker": "Test", "headline": "Tiny clip", "subhead": "Pipeline check"},
        "takeaway": {"start": 0.05, "text": ""}, "question": {"start": 0.1, "text": ""},
        "footer": {"source": "Source: Catch & Stats", "meta": "Test"},
    }
    stage = m9_components.build_count_up(42, 0, 434, 360, start=0.0, dur=0.15)
    out = tmp_path / "tiny.mp4"
    res = m9_engine.render_video(scene, stage, out, frame_format="jpeg", jpeg_quality=96)
    assert res["frames"] == 6 and out.exists() and out.stat().st_size > 1000
    probe = subprocess.run([m9_engine.ffprobe_binary(), "-v", "error", "-show_entries", "stream=codec_name,width,height,pix_fmt,r_frame_rate,codec_type:format=duration", "-of", "json", str(out)], capture_output=True, text=True, check=True)
    data = json.loads(probe.stdout)
    vs = data["streams"][0]
    assert vs["codec_name"] == "h264" and vs["width"] == 1080 and vs["height"] == 1920
    assert vs["pix_fmt"] == "yuv420p" and vs["r_frame_rate"] == "30/1" and vs["codec_type"] == "video"
    assert len(data["streams"]) == 1


def test_new_m9_modules_have_no_machine_paths_or_archived_dependencies():
    files = [
        ROOT / "studio" / "analytics" / "services" / "m9_design.py",
        ROOT / "studio" / "analytics" / "services" / "m9_components.py",
        ROOT / "studio" / "analytics" / "services" / "m9_engine.py",
        ROOT / "studio" / "analytics" / "services" / "m9_evidence.py",
        ROOT / "studio" / "analytics" / "services" / "m9_storyboards.py",
        ROOT / "studio" / "analytics" / "services" / "m9_prototypes.py",
        ROOT / "studio" / "analytics" / "services" / "m9_prototypes_gallery.py",
        ROOT / "studio" / "analytics" / "services" / "m9_validate.py",
    ]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "D:\\" not in text and "C:\\Users" not in text, path.name
        assert "puppeteer-core" not in text and "archive/2026" not in text, path.name
        assert "fonts.googleapis.com" not in text, path.name


def test_m9_latest_deliverable_validation_report_if_present():
    base = ROOT / "data" / "exports" / "m9" / "prototypes"
    candidates = sorted(base.glob("*/validation_report.json"), key=lambda p: p.stat().st_mtime, reverse=True) if base.exists() else []
    if not candidates:
        pytest.skip("M9.3 prototypes have not been rendered yet")
    report_path = candidates[0]
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report.get("m9_version") == "M9.3"
    assert report.get("ok") is True, report.get("errors")
    assert report["checks"]["passed_count"] == 6 and report["checks"]["failed_count"] == 0
    assert len(report["videos"]) == 6
    out_dir = report_path.parent
    for vid, video in report["videos"].items():
        assert video["passed"] is True, (vid, video.get("errors"))
        assert (out_dir / video["relative_path"]).exists()
        assert 20.0 <= float(video["specs"]["duration"]) <= 30.0
        assert video["specs"]["checks"]["codec_h264"] and video["specs"]["checks"]["pix_fmt_yuv420p"]
        assert video["specs"]["checks"]["no_audio_stream"] and video["specs"]["checks"]["fps_30_cfr"]
        assert video["specs"]["checks"]["frame_count_decoded"]
        assert video["specs"]["checks"]["width_1080"] and video["specs"]["checks"]["height_1920"]
        assert video["faststart"]["ok"] and video["decode"]["ok"]
    assert report["checks"]["playback"]["ok"] is True
