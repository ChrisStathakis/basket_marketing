"""M9.5 Convert Post/Carousel to Reel tests.

Coverage: native chart stage builders, single/carousel conversion, duration and
readability conflicts, explicit selection, quiz/reveal secrecy and pairing,
locked source content, copy limits, unsupported/blocked/missing evidence,
stale snapshot + missing imagery fallbacks, manual copy/override preservation,
idempotency, pinned refresh refusal, revisions/duplicate/independent edits and
HTTP API/CSRF behaviour. Browser/MP4 acceptance is exercised separately.
"""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import (
    m3,
    m4_ideas,
    m5_projects,
    m5_render,
    m9_convert,
    m9_convert_charts,
    m9_studio,
    m9_studio_scenes,
)
from content.models import Project, VideoComposition

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    return copy.deepcopy(real_bundle)


@pytest.fixture
def snapshot(bundle) -> DataSnapshot:
    snap = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


def _single_project(bundle, snapshot, template_key="idea:3", *, name="Test single", series="wednesday", headline=None, subtitle=None, design=None, **extra) -> tuple[Project, dict]:
    if template_key.startswith("idea:"):
        idea_id = int(template_key.split(":", 1)[1])
        config = m4_ideas.default_config(idea_id, bundle)
        ev = m4_ideas.build_evidence(idea_id, bundle, config)
    else:
        config = m3.default_config(template_key, bundle)
        ev = m3.build_evidence(template_key, bundle, config)
    fields = dict(
        name=name, template_key=template_key, series=series, kind="single", snapshot=snapshot,
        data_bundle=copy.deepcopy(bundle), config=config,
        design={**m5_render.normalize_design({k: v for k, v in (design or {}).items() if k in ("annotation", "footer_note", "font", "layout", "branding", "kicker", "issue", "accent", "accent2", "background", "surface", "headline_scale", "show_numbering")}, series), **{k: v for k, v in (design or {}).items() if k in m9_convert.IMAGE_KEYS}}, slides=[],
        evidence=m5_projects._public(ev), headline=headline if headline is not None else (ev.get("headline") or ""),
        subtitle=subtitle if subtitle is not None else (ev.get("subtitle") or ""),
        captions={"instagram": "", "facebook": ""},
    )
    fields.update(extra)
    project = Project.objects.create(**fields)
    m5_projects.create_revision(project, "save", note="test source")
    return project, ev


def _carousel_project(bundle, snapshot, slides, *, name="Test carousel", series="wednesday", headline="", subtitle="") -> Project:
    first_chart = next((s for s in slides if isinstance(s.get("evidence"), dict) and s.get("evidence")), None)
    ev = (first_chart or {}).get("evidence") or {}
    project = Project.objects.create(
        name=name, template_key="carousel", series=series, kind="carousel", snapshot=snapshot,
        data_bundle=copy.deepcopy(bundle), config={}, design=m5_render.normalize_design({}, series),
        slides=copy.deepcopy(slides), evidence=copy.deepcopy(ev), headline=headline or (ev.get("headline") or "Carousel"),
        subtitle=subtitle, captions={"instagram": "", "facebook": ""},
    )
    m5_projects.create_revision(project, "save", note="test carousel source")
    return project


def _text_slide(kind, headline, *, subtitle="", question="", locked=False, items=None):
    return {
        "id": f"{kind}-{headline[:8]}", "kind": kind, "template_key": "", "config": {},
        "headline": headline, "subtitle": subtitle, "headline_custom": True, "subtitle_custom": True,
        "kicker": "", "issue": "", "items": items or [], "bullets": [], "paragraphs": [], "stats": [],
        "question": question, "sample": "", "design": {}, "locked": locked, "evidence": {}, "available": True,
    }


def _post(client: Client, path: str, payload: dict):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


# ---------------------------------------------------------------------------
# Native stage builders
# ---------------------------------------------------------------------------

def _scene(dur=6.0):
    return {"timing": {"speed": 1.0, "visual_delay": 0.15, "animation": "stagger"}, "duration": dur, "id": "sc-test"}


def test_all_supported_native_stage_builders_are_animated_and_screenshot_free():
    scene = _scene()
    stages = {
        "paired_bars": {"rows": [{"label": "Olympiacos", "left": 1.168, "right": 1.049, "highlight": True}], "left_label": "Scored", "right_label": "Allowed", "scale_label": "PPP", "fmt": "dec3"},
        "ranked_bars": {"rows": [{"label": "Efes", "value": 0.69, "highlight": True}, {"label": "Baskonia", "value": -0.4}], "fmt": "dec2", "diverging": True},
        "record_table": {"columns": ["Team", "W-L", "PPP"], "rows": [{"cells": ["Olympiacos", "15-2", "1.168"], "highlight": True}]},
        "line_chart": {"x_labels": ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"], "series": [{"label": "Pace", "color": "var(--primary)", "points": [71.1, 72.2, 73.0, 74.0, 74.9], "highlight": True}], "references": [{"value": 73.0, "label": "Career average", "color": "var(--muted)"}], "x_label": "SEASON", "y_label": "PACE", "fmt": "dec1", "x_label_step": 1},
        "range_bars": {"rows": [{"label": "Team A", "low": -2.0, "high": 4.5, "mean": 1.2, "highlight": True}], "fmt": "signed1"},
        "slope": {"rows": [{"label": "Team A", "short_label": "A", "before": 1.1, "after": 1.3, "highlight": True}, {"label": "Team B", "before": 1.2, "after": 1.15}], "before_label": "Before", "after_label": "After", "fmt": "dec2"},
        "radar": {"axes": ["Scoring", "Defense", "Pace", "Rebounding"], "profiles": [{"label": "Team A", "color": "primary", "values": [80, 65, 70, 55]}, {"label": "Team B", "color": "highlight", "values": [60, 75, 55, 70]}], "max": 100},
        "profile_cards": {"profiles": [{"mark": "01", "name": "Player A", "subtitle": "Guard", "stats": [{"label": "Usage", "value": "22.4%", "percentile": 75}]}, {"mark": "02", "name": "Player B", "subtitle": "Forward", "stats": [{"label": "Usage", "value": "18.1%", "percentile": 55}]}]},
        "similarity": {"target": {"mark": "MJ", "name": "Target Player", "subtitle": "2025-26", "stats": [{"label": "AST%", "value": "35.4"}]}, "matches": [{"name": "Peer Season", "score": "92%", "shared": [{"label": "AST%", "value": "34.0"}]}]},
        "category_combo": {"categories": [{"label": "Scoring", "winner": "Player A", "team": "Team A", "value": "24.1"}]},
        "small_multiple": {"cards": [{"team": "Team A", "value": "1.168", "label": "PPP", "highlight": True}, {"team": "Team B", "value": "0.987", "label": "Allowed"}]},
        "text_list": {"items": [{"mark": "01", "title": "First point", "detail": "Supporting context"}, "Second point"]},
        "quiz": {"kind": "quiz_reveal", "left": {"label": "Player A", "stats": [{"label": "Usage", "value": "15.3%"}]}, "right": {"label": "Player B", "stats": [{"label": "Usage", "value": "15.3%"}]}, "answer_text": "Hidden Name"},
        "reveal": {"kind": "quiz_reveal", "left": {"label": "Player A", "stats": [{"label": "Usage", "value": "15.3%"}]}, "right": {"label": "Player B", "stats": [{"label": "Usage", "value": "15.3%"}]}, "answer_text": "Revealed Name"},
        "scatter": {"points": [{"id": "1", "x": 76, "y": 11.4, "r": 9, "highlight": True, "order": 0}, {"id": "2", "x": 70, "y": -5, "highlight": False, "order": 1}], "x_domain": [65, 85], "y_domain": [-10, 15], "x_ticks": [70, 75, 80], "y_ticks": [-10, 0, 10], "x_label": "Pace", "y_label": "Diff", "ref_x": {"value": 76, "label": "Median"}, "ref_y": None, "highlights": [{"id": "1", "x": 76, "y": 11.4}], "callouts": [{"id": "1", "title": "HIGHLIGHT", "name": "Olympiacos", "line1": "Pace: 76.0", "line2": "Diff: +11.4"}]},
        "stacked_share": {"segments": [{"key": "a", "label": "Twos", "color": "primary"}, {"key": "b", "label": "Threes", "color": "highlight"}], "rows": [{"label": "Team A", "values": {"a": 60, "b": 40}}, {"label": "Team B", "values": {"a": 45, "b": 55}}]},
        "vertical_bars": {"rows": [{"label": "1H", "value": 3.2, "color": "primary"}, {"label": "2H", "value": -1.4, "color": "highlight"}], "domain": [-5, 5], "decimals": 1, "suffix": ""},
        "head_to_head": {"home": {"name": "Team A", "short": "Team A", "record": "12-5"}, "away": {"name": "Team B", "short": "Team B", "record": "10-7"}, "fixture_line": "Tue 22 Dec 2026 - Round 19 - Time TBC", "pace": {"label": "Pace", "unit": "Possessions per 40 min", "home": 76.1, "away": 74.3, "domain": [0, 90], "decimals": 1}, "rows": [{"label": "Points per possession", "home": 1.168, "away": 1.102, "domain": [0.9, 1.25], "ref": 1.0, "decimals": 3}]},
        "positional_pairs": {"panels": [{"key": f"p{i}", "title": f"Team {i} offense", "accent": "primary", "opp_accent": "highlight", "rows": [{"position": "Guards", "offense": 0.45, "allowance": 0.52, "gap": -0.07}]} for i in (0, 1)], "domain": [0, 0.8], "ticks": [0, 0.2, 0.4, 0.6, 0.8], "decimals": 3},
        "recent_form": {"series": [{"id": "home", "label": "Team A", "color": "primary", "average": 4.2, "games": [{"value": 2.0, "opponent_short": "OPP"}, {"value": 5.0, "opponent_short": "OPP2"}, {"value": 4.0, "opponent_short": "OPP3"}]}, {"id": "away", "label": "Team B", "color": "highlight", "average": -1.1, "games": [{"value": -2.0, "opponent_short": "OPP"}, {"value": 0.5, "opponent_short": "OPP2"}, {"value": -3.0, "opponent_short": "OPP3"}]}], "y_domain": [-10, 10], "y_ticks": [-10, 0, 10]},
        "stat_hero": {"value": 0.59, "display": "0.59", "label": "MEDIAN SCORING CV", "context": "Median scoring CV across 238 qualified players.", "lines": ["Most consistent: Nwora (CV 0.23).", "Most variable: Morgan (CV 1.37)."]},
        "histogram": {"bins": [{"label": "0.23–0.37", "count": 19, "highlight": False}, {"label": "0.37–0.52", "count": 61, "highlight": False}, {"label": "0.52–0.66", "count": 66, "highlight": True}], "x_label": "SCORING COEFFICIENT OF VARIATION (SD / MEAN)", "y_label": "PLAYERS", "note": "238 players · min 12 MPG"},
        "ranking_race": {"rows": [{"id": "1", "label": "Team A", "sublabel": "20 wins", "value": 20, "initial_rank": 2, "final_rank": 0, "highlight": True}, {"id": "2", "label": "Team B", "sublabel": "18 wins", "value": 18, "initial_rank": 0, "final_rank": 1, "highlight": False}], "domain": [0, 25], "ticks": [0, 5, 10, 15, 20, 25], "tick_decimals": 0, "decimals": 0, "value_suffix": " W", "initial_caption": "2024–25 order", "final_caption": "2025–26 order", "note": "Observed regular-season wins only"},
    }
    assert set(stages) == {
        "paired_bars", "ranked_bars", "record_table", "line_chart", "range_bars", "slope", "radar",
        "profile_cards", "similarity", "category_combo", "small_multiple", "text_list", "quiz", "reveal",
        "scatter", "stacked_share", "vertical_bars", "head_to_head", "positional_pairs", "recent_form",
        "stat_hero", "histogram", "ranking_race",
    }
    for stype, data in stages.items():
        html = m9_convert_charts.build_stage({"type": stype, "data": data}, scene, 6.0)
        assert html and ("<svg" in html or "class=\"cv-" in html), stype
        assert "<img" not in html.lower() and "page.screenshot" not in html.lower(), stype
        assert "data-anim" in html or "data-anim" in html or "cv-table" in html or "data-profile" in html or "data-category" in html or "cv-small" in html or "data-row-id" in html or "data-stat" in html, stype
    # Historical axes use real resolved theme tokens and final values; quiz hides answer until reveal.
    line_html = m9_convert_charts.build_stage({"type": "line_chart", "data": stages["line_chart"]}, scene, 6.0)
    assert "var(--m9-primary)" in line_html and "var(--primary)" not in line_html
    assert "2021-22" in line_html and "2025-26" in line_html and "74.9" in line_html
    quiz_html = m9_convert_charts.build_stage({"type": "quiz", "data": stages["quiz"]}, scene, 6.0)
    reveal_html = m9_convert_charts.build_stage({"type": "reveal", "data": stages["reveal"]}, scene, 6.0)
    assert "Hidden Name" not in quiz_html and "Identities revealed in the next scene" in quiz_html
    assert "Revealed Name" in reveal_html


# ---------------------------------------------------------------------------
# Conversion, idempotency, independent edits and refresh refusal
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_single_conversion_native_scenes_idempotency_and_source_unchanged(bundle, snapshot):
    source, ev = _single_project(bundle, snapshot, "idea:3", name="M9.5 test single")
    original_revisions = list(source.revisions.values_list("id", "created_at"))
    original_state = m9_convert._state_from_project(source)
    preview = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "style": "editorial"})
    assert preview["fit"]["fits"] is True
    assert preview["fit"]["allocated_frames"] == 900 and preview["fit"]["exact_total_frames"] is True
    assert preview["meta"]["total_frames"] == 900 and preview["meta"]["fps"] == 30
    assert preview["source"]["project_id"] == source.id and preview["source"]["snapshot_id"] == snapshot.id
    assert preview["source"]["revision_id"] is not None and preview["source"]["revision_matched"] is True
    data_scenes = [s for s in preview["all_scenes"] if s["kind"] == "data"]
    assert len(data_scenes) >= 2 and all(s["source_stage_type"] == "paired_bars" for s in data_scenes)
    # Dense 20-team chart is split across scenes, never silently truncated.
    html = preview["html"]
    assert "Every Possession Counts" in html and "part 3" in html
    assert "<img" not in html.lower() and "data-scene-id=" in html
    for team in ("Olympiacos", "Fenerbahce", "Real Madrid", "Partizan", "ASVEL"):
        assert team in html
    assert "1.168" in html and "+12.0" not in html  # 1.168 is the frozen scorer value; no invented text

    comp, created = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30", "style": "editorial"})
    assert created is True and comp.template_key == "CV"
    assert comp.source_project_id == source.id and comp.source_revision_id == preview["source"]["revision_id"]
    assert comp.source_meta["source_snapshot_id"] == snapshot.id
    assert comp.source_meta["preset"] == "30" and comp.source_meta["style"] == "editorial"
    assert comp.total_frames if hasattr(comp, "total_frames") else True
    meta = m9_studio_scenes.composition_meta(comp.scenes)
    assert meta["total_frames"] == 900 and meta["fps"] == 30 and meta["duration"] == 30.0
    assert set(comp.dataset["stage_data"]) == {s["source_key"] for s in comp.scenes}
    # Repeated create with the same storyboard returns the existing composition.
    comp2, created2 = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30", "style": "editorial"})
    assert created2 is False and comp2.id == comp.id
    assert VideoComposition.objects.filter(template_key="CV", source_project=source).count() == 1
    # Different style creates a distinct composition.
    comp3, created3 = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30", "style": "punchy"})
    assert created3 is True and comp3.id != comp.id and comp3.source_meta["style"] == "punchy"
    # Source project/revision untouched by preview/create.
    source.refresh_from_db()
    assert list(source.revisions.values_list("id", "created_at")) == original_revisions
    assert m9_convert._state_from_project(source) == original_state

    serialized = m9_studio.serialize_composition(comp, include_detail=True)
    assert serialized["conversion"]["is_converted"] is True
    assert serialized["conversion"]["source_project_id"] == source.id
    assert serialized["template"]["key"] == "CV" and serialized["template"]["conversion"] is True
    assert serialized["dataset_summary"]["source_snapshot_id"] == snapshot.id
    # Edit copy, save revision, restore and duplicate independently of the source.
    scenes = copy.deepcopy(comp.scenes)
    scenes[0]["copy"]["headline"] = "My Independent Video Edit"
    scenes[0]["manual_fields"] = ["headline"]
    m9_studio.save_composition(comp, {"scenes": scenes, "controls": {}, "editor_settings": {"zoom": 70}}, note="Independent edit")
    comp.refresh_from_db()
    assert comp.scenes[0]["copy"]["headline"] == "My Independent Video Edit"
    first_rev = comp.revisions.filter(kind="create").first()
    m9_studio.restore_revision(comp, first_rev)
    comp.refresh_from_db()
    assert comp.scenes[0]["copy"]["headline"] == preview["all_scenes"][0]["headline"]
    clone = m9_studio.duplicate_composition(comp)
    assert clone.conversion_key is None and clone.source_project_id == source.id
    assert clone.dataset["stage_data"] == comp.dataset["stage_data"]
    # Pinned refresh is refused explicitly (409, converted_pinned) for diff and apply.
    for fn in (m9_studio.refresh_diff, m9_studio.apply_refresh):
        with pytest.raises(m9_convert.ConversionError) as exc:
            fn(comp)
        assert exc.value.code == "converted_pinned" and exc.value.status == 409
    client = Client()
    res = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp.id}/refresh/diff/", {})
    assert res.status_code == 409 and res.json()["code"] == "converted_pinned"
    res = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp.id}/refresh/apply/", {})
    assert res.status_code == 409 and res.json()["code"] == "converted_pinned"
    # Source still untouched after all video edits/restores/duplications.
    source.refresh_from_db()
    assert m9_convert._state_from_project(source) == original_state


# ---------------------------------------------------------------------------
# Duration conflict, selection, quiz secrecy, locked content
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_duration_conflicts_suggest_longer_preset_and_explicit_selection_fits(bundle, snapshot):
    source, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 test conflict")
    preview = m9_convert.conversion_preview({"project_id": source.id, "preset": "15", "style": "editorial"})
    fit = preview["fit"]
    assert fit["fits"] is False and fit["reason_code"] == "minimum_exceeds_preset"
    assert "cannot fit" in fit["message"].lower() and "30" in fit["suggested_presets"]
    assert "deselect" in fit["message"].lower() or "explicitly" in fit["message"].lower()
    assert preview["html"] is None and preview["meta"] is None
    assert preview["fit"]["required_frames"] > 450 and preview["fit"]["scene_count"] == 5
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.create_converted_composition({"project_id": source.id, "preset": "15", "style": "editorial"})
    assert exc.value.code == "duration_conflict" and exc.value.status == 422
    # Explicit scene selection (hook + closing) fits 15s with exact 450 frames.
    picked = m9_convert.conversion_preview({"project_id": source.id, "preset": "15", "style": "editorial", "included_keys": ["sc-01-hook", "sc-05-close"]})
    assert picked["fit"]["fits"] is True and picked["fit"]["allocated_frames"] == 450
    assert picked["fit"]["scene_count"] == 2 and [s["key"] for s in picked["scenes"]] == ["sc-01-hook", "sc-05-close"]
    comp, created = m9_convert.create_converted_composition({"project_id": source.id, "preset": "15", "style": "editorial", "included_keys": ["sc-01-hook", "sc-05-close"]})
    assert created and len(comp.scenes) == 2
    assert m9_studio_scenes.composition_meta(comp.scenes)["total_frames"] == 450
    # Empty selection and unknown keys are rejected.
    empty = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": []})
    assert empty["fit"]["fits"] is False and "Select at least one" in empty["fit"]["message"]
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": ["nope"]})
    assert exc.value.code == "invalid_scene_selection"


@pytest.mark.django_db
def test_quiz_reveal_pair_secrecy_and_selection_integrity(bundle, snapshot):
    qslide, rslide = m5_projects.quiz_pair("idea:85", bundle)
    slides = [
        _text_slide("cover", "Can You Name the Team From Three Percentiles?", subtitle="Three clues. One team. Guess before the answer."),
        qslide, rslide,
        _text_slide("closing", "Which clue gave it away?", subtitle="Lock in your answer before the reveal.", question="Which clue gave it away?"),
    ]
    source = _carousel_project(bundle, snapshot, slides, name="M9.5 test quiz")
    p15 = m9_convert.conversion_preview({"project_id": source.id, "preset": "15"})
    assert p15["fit"]["fits"] is False and p15["fit"]["reason_code"] == "minimum_exceeds_preset"
    p30 = m9_convert.conversion_preview({"project_id": source.id, "preset": "30"})
    assert p30["fit"]["fits"] is True and p30["fit"]["allocated_frames"] == 900
    keys = p30["all_scene_keys"]
    assert keys == ["sc-01-cover", "sc-02-quiz", "sc-03-reveal", "sc-04-close"]
    quiz_summary = p30["all_scenes"][1]
    reveal_summary = p30["all_scenes"][2]
    assert quiz_summary["pair_key"] and quiz_summary["pair_key"] == reveal_summary["pair_key"]
    # Answer hidden from quiz summary/copy, present only on the separate reveal.
    assert "LDLC ASVEL" not in json.dumps({k: v for k, v in quiz_summary.items() if k not in ("pair_key",)})
    assert "LDLC ASVEL" in reveal_summary["summary"] + " " + reveal_summary["takeaway"]
    # Selecting one half of the quiz/reveal pair is blocked with a precise reason.
    half = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": ["sc-01-cover", "sc-02-quiz", "sc-04-close"]})
    assert half["fit"]["fits"] is False and half["fit"]["reason_code"] == "quiz_pair"
    assert "selected together" in half["fit"]["message"]
    half2 = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": ["sc-01-cover", "sc-03-reveal", "sc-04-close"]})
    assert half2["fit"]["fits"] is False and half2["fit"]["reason_code"] == "quiz_pair"
    # Both selected together fits.
    both = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": ["sc-01-cover", "sc-02-quiz", "sc-03-reveal", "sc-04-close"]})
    assert both["fit"]["fits"] is True
    comp, created = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30"})
    assert created
    quiz_scene = next(s for s in comp.scenes if "quiz" in s["source_key"])
    reveal_scene = next(s for s in comp.scenes if "reveal" in s["source_key"])
    quiz_stage = comp.dataset["stage_data"][quiz_scene["source_key"]]
    reveal_stage = comp.dataset["stage_data"][reveal_scene["source_key"]]
    assert quiz_stage["type"] == "quiz" and "answer_text" not in quiz_stage["data"]
    assert "LDLC ASVEL" not in json.dumps(quiz_stage["data"])
    assert "LDLC ASVEL" not in json.dumps(quiz_scene["copy"])
    assert reveal_stage["type"] == "reveal" and "LDLC ASVEL" in reveal_stage["data"]["answer_text"]
    # The quiz scene's rendered HTML segment contains no answer; the answer appears only in the reveal segment.
    doc, meta = m9_convert.build_converted_document(comp)
    quiz_pos = doc.index(f'data-scene-id="{quiz_scene["id"]}"')
    reveal_pos = doc.index(f'data-scene-id="{reveal_scene["id"]}"')
    quiz_html = doc[quiz_pos:reveal_pos]
    assert "LDLC ASVEL" not in quiz_html and "Identities revealed in the next scene" in quiz_html or "Answer revealed in the next scene" in quiz_html
    assert "LDLC ASVEL" in doc[reveal_pos:]


@pytest.mark.django_db
def test_locked_source_scene_is_preserved_and_cannot_be_deselected(bundle, snapshot):
    qslide, rslide = m5_projects.quiz_pair("idea:85", bundle, locked=True)
    slides = [
        _text_slide("cover", "Locked Quiz Story", subtitle="Three clues. One team.", locked=False),
        qslide, rslide,
        _text_slide("closing", "What gave it away?", subtitle="Lock in your answer.", question="What gave it away?", locked=False),
    ]
    source = _carousel_project(bundle, snapshot, slides, name="M9.5 test locked")
    preview = m9_convert.conversion_preview({"project_id": source.id, "preset": "30"})
    locked_keys = [s["key"] for s in preview["all_scenes"] if s["locked"]]
    assert locked_keys == ["sc-02-quiz", "sc-03-reveal"]
    # Try to drop one locked slide while keeping the other: rejected as locked.
    dropped = m9_convert.conversion_preview({"project_id": source.id, "preset": "30", "included_keys": ["sc-01-cover", "sc-03-reveal", "sc-04-close"]})
    assert dropped["fit"]["fits"] is False and dropped["fit"]["reason_code"] == "locked_scene"
    assert "Locked source content" in dropped["fit"]["message"]
    # Full selection creates with locked flags preserved.
    comp, created = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30"})
    assert created
    locked_scenes = [s for s in comp.scenes if s["locked"]]
    assert len(locked_scenes) == 2 and {s["kind"] for s in locked_scenes} == {"data"}


# ---------------------------------------------------------------------------
# Copy, configs, unsupported/blocked/missing evidence
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_copy_too_long_invalid_configs_and_storyboard_headline_overrides(bundle, snapshot):
    source, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 test copy", headline="X" * 300)
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": source.id, "preset": "30"})
    assert exc.value.code == "copy_too_long" and "not changed" in exc.value.message.lower()
    source.refresh_from_db()
    assert source.headline == "X" * 300, "the source copy must never be truncated or mutated"

    good, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 test configs")
    cases = [
        ({"preset": "99"}, "invalid_preset"),
        ({"style": "wild"}, "invalid_style"),
        ({"included_keys": "sc-01-hook"}, "invalid_config"),
        ({"headline_overrides": ["bad"]}, "invalid_config"),
        ({"headline_overrides": {"nope": "Hi"}}, "invalid_config"),
        ({"headline_overrides": {"sc-01-hook": 123}}, "invalid_config"),
        ({"headline_overrides": {"sc-01-hook": "Y" * 120}}, "copy_too_long"),
    ]
    for extra, code in cases:
        payload = {"project_id": good.id, "preset": "30", "style": "editorial", **extra}
        with pytest.raises(m9_convert.ConversionError) as exc:
            m9_convert.conversion_preview(payload)
        assert exc.value.code == code, (extra, exc.value.code, exc.value.message)
    # Override is a manual storyboard edit, preserved in the created composition.
    custom = m9_convert.conversion_preview({"project_id": good.id, "preset": "30", "headline_overrides": {"sc-01-hook": "Storyboard Cut: Best Split"}})
    assert custom["all_scenes"][0]["headline"] == "Storyboard Cut: Best Split"
    comp, _ = m9_convert.create_converted_composition({"project_id": good.id, "preset": "30", "headline_overrides": {"sc-01-hook": "Storyboard Cut: Best Split"}})
    assert comp.scenes[0]["copy"]["headline"] == "Storyboard Cut: Best Split" and "headline" in comp.scenes[0]["manual_fields"]
    assert comp.source_meta["headline_overrides"]["sc-01-hook"] == "Storyboard Cut: Best Split"
    # Saved revision can be explicitly converted without mutating an unsaved changed state.
    source_obj, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 test revisions")
    saved_rev = source_obj.revisions.first()
    source_obj.headline = "Unsaved editor headline"
    source_obj.save(update_fields=["headline"])
    by_rev = m9_convert.conversion_preview({"project_id": source_obj.id, "revision_id": saved_rev.id, "preset": "30"})
    assert by_rev["source"]["revision_explicit"] is True and by_rev["source"]["revision_id"] == saved_rev.id
    assert by_rev["all_scenes"][0]["headline"] != "Unsaved editor headline"


@pytest.mark.django_db
def test_unsupported_blocked_missing_frozen_evidence_and_coverage_honesty(bundle, snapshot):
    # Unsupported single template.
    bad = Project.objects.create(
        name="Unsupported template", template_key="mystery_format", series="wednesday", kind="single",
        snapshot=snapshot, data_bundle=copy.deepcopy(bundle), config={}, design={}, slides=[], evidence={},
        headline="Mystery", subtitle="", captions={},
    )
    m5_projects.create_revision(bad, "save", note="test")
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": bad.id, "preset": "30"})
    assert exc.value.code == "unsupported_source" and "not supported" in exc.value.message
    # Single-image quiz lacks the separate reveal slide -> precise limitation.
    quiz_single, _ = _single_project(bundle, snapshot, "idea:85", name="Quiz single")
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": quiz_single.id, "preset": "30"})
    assert exc.value.code == "unsupported_source" and "separate reveal" in exc.value.message.lower()
    # Upstream-blocked / unavailable chart slide -> blocked evidence, never silently dropped.
    blocked_ev = {
        "template_key": "idea:55", "template_name": "Night After Night", "series": "wednesday",
        "available": False, "status": "blocked_missing_ingestion",
        "unavailable_message": "Exact player game logs are not cached. No histogram is invented; run the local sync before generating.",
        "body_data": {"chart_type": "histogram", "chart_data": {}},
    }
    blocked_slide = {
        "id": "blocked55", "kind": "supporting", "template_key": "idea:55", "config": {},
        "headline": "Night After Night", "subtitle": "", "headline_custom": False, "subtitle_custom": False,
        "kicker": "", "issue": "", "items": [], "bullets": [], "paragraphs": [], "stats": [], "question": "", "sample": "",
        "design": {}, "locked": False, "evidence": blocked_ev, "available": False,
    }
    carousel = _carousel_project(bundle, snapshot, [_text_slide("cover", "Blocked Story"), blocked_slide], name="Blocked carousel")
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": carousel.id, "preset": "60"})
    assert exc.value.code == "blocked_evidence" and "nothing was omitted silently" in exc.value.message.lower()
    # Missing frozen bundle.
    no_bundle = Project.objects.create(
        name="No bundle", template_key="idea:3", series="wednesday", kind="single", snapshot=None,
        data_bundle={}, config={}, design={}, slides=[], evidence={}, headline="No data", subtitle="", captions={},
    )
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": no_bundle.id, "preset": "30"})
    assert exc.value.code == "missing_frozen_evidence"
    # Not found, unsupported kind and foreign revision.
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": 99999999, "preset": "30"})
    assert exc.value.code == "not_found" and exc.value.status == 404
    bad_rev = _single_project(bundle, snapshot, "idea:3", name="Other source")[0].revisions.first()
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert.conversion_preview({"project_id": quiz_single.id, "revision_id": bad_rev.id, "preset": "30"})
    assert exc.value.code == "invalid_revision" and exc.value.status == 404
    # Coverage is registry-derived and honest, not an unverified "all 90 supported" claim.
    cov = m9_convert.coverage_info()
    assert "histogram" in cov["supported_chart_types"]
    assert cov["unsupported_chart_types"] == []
    assert cov["registry_total_ideas"] == 90
    assert cov["registry_ideas_with_supported_chart_type"] == 90
    assert "not every" in cov["note"].lower() or "not a blanket" in cov["note"].lower() or "eight planned" in cov["note"].lower()


@pytest.mark.django_db
def test_histogram_native_distribution_and_legacy_missing_logs_never_infer_cv(bundle):
    # Current fixture bundle has exact completed-game logs: native histogram stage is produced from real bins.
    ev = m4_ideas.build_evidence(55, bundle, m4_ideas.default_config(55, bundle))
    assert ev["available"] is True and ev["status"] == "available"
    cd = ev["body_data"]["chart_data"]
    bins = cd.get("bins") or []
    assert len(bins) >= 2 and sum(int(b["count"]) for b in bins) > 100
    parts = m9_convert._chart_parts("histogram", cd, ev, "CV", "idea #55")
    assert len(parts) == 1 and parts[0]["stage"]["type"] == "histogram"
    stage_html = m9_convert_charts.build_stage(parts[0]["stage"], _scene(), 6.0)
    assert stage_html.count('data-bin="') == len(bins)
    assert stage_html.count('data-anim="bar-v"') >= len(bins)
    assert "SCORING COEFFICIENT OF VARIATION" in stage_html.upper()
    assert "<img" not in stage_html.lower()
    # Legacy/stale bundle snapshot without player game logs: explicit blocked reason; never infer CV from other fields.
    legacy = copy.deepcopy(bundle)
    legacy["player_game_logs"] = {}
    ev_legacy = m4_ideas.build_evidence(55, legacy, m4_ideas.default_config(55, legacy))
    assert ev_legacy["available"] is False and ev_legacy["status"] == "blocked_missing_ingestion"
    msg = str(ev_legacy.get("unavailable_message") or "")
    assert "sync_game_logs" in msg and "never used" in msg.lower()
    assert not ((ev_legacy.get("body_data") or {}).get("chart_data") or {}).get("bins")
    with pytest.raises(m9_convert.ConversionError) as exc:
        m9_convert._chart_parts("histogram", {}, ev_legacy, "CV", "legacy histogram")
    assert exc.value.code == "insufficient_evidence" and "legacy bundles without logs" in exc.value.message.lower()
    # A frozen snapshot bundle without logs is never mutated or silently treated as available.
    assert legacy["player_game_logs"] == {}


@pytest.mark.django_db
def test_missing_imagery_stale_snapshot_and_manual_copy_preservation(bundle, snapshot):
    # Missing imagery -> readable fallback mark tile, warning, no broken image.
    source, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 test missing image", design={
        "hero_image": "/studio-assets/m95_test/does_not_exist.png",
        "image_url": "/studio-assets/m95_test/also_missing.png",
        "annotation": "Manual note: check the median line.",
    })
    preview = m9_convert.conversion_preview({"project_id": source.id, "preset": "30"})
    assert len(preview["missing_imagery"]) == 2
    hook = preview["all_scenes"][0]
    fallback_tiles = [t for t in hook["tiles"] if t["label"] == "Image unavailable"]
    assert len(fallback_tiles) == 1 and fallback_tiles[0]["value"] in ("OLYM", "OLY", "C&S")
    assert "<img" not in preview["html"].lower()
    comp, _ = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30"})
    assert "Image unavailable" in m9_studio.saved_document(comp)[0]
    assert len(comp.source_meta["missing_imagery"]) == 2
    source.refresh_from_db()
    assert source.design["hero_image"].endswith("does_not_exist.png")

    # Stale snapshot warning; source stays pinned to its frozen snapshot.
    stale_bundle = copy.deepcopy(bundle)
    stale_bundle["snapshot"]["id"] = 99999
    stale_bundle["source"]["snapshot_id"] = 99999
    stale_source, _ = _single_project(stale_bundle, snapshot, "idea:3", name="M9.5 test stale")
    stale = m9_convert.conversion_preview({"project_id": stale_source.id, "preset": "30"})
    assert stale["source"]["snapshot_stale"] is True
    assert any("snapshot #99999" in w and "never refreshes" in w for w in stale["warnings"])
    comp_stale, _ = m9_convert.create_converted_composition({"project_id": stale_source.id, "preset": "30"})
    assert comp_stale.claims_stale is True and any("snapshot #99999" in w for w in comp_stale.stale_warnings)
    assert comp_stale.scenes[0]["copy"]["footer_source"]  # frozen snapshot attribution retained

    # Manually edited source copy (M3 single): headline, subtitle, annotation preserve; synthetic axis context is complete.
    manual_bundle = copy.deepcopy(bundle)
    manual, _ = _single_project(
        manual_bundle, snapshot, "pace_vs_ppp", name="M9.5 test manual copy",
        headline="Manual Cut: Pace Still Sets the Floor",
        subtitle="Our editorial read: slower teams own the top differentials.",
        design={"annotation": "Manual note: check the median pace line."},
    )
    mp = m9_convert.conversion_preview({"project_id": manual.id, "preset": "30"})
    assert mp["all_scenes"][0]["headline"] == "Manual Cut: Pace Still Sets the Floor"
    assert mp["all_scenes"][0]["subhead"] == "Our editorial read: slower teams own the top differentials."
    data_scene = next(s for s in mp["all_scenes"] if s["kind"] == "data")
    assert "PACE" in data_scene["subhead"].upper() and data_scene["subhead"].strip().lower().endswith("diff. / 100")
    assert not data_scene["subhead"].rstrip().endswith(" vs")
    comp_manual, _ = m9_convert.create_converted_composition({"project_id": manual.id, "preset": "30"})
    data_comp_scene = next(s for s in comp_manual.scenes if s["kind"] == "data")
    assert "Manual note: check the median pace line." in data_comp_scene["copy"]["footer_meta"]
    assert "Median pace" in mp["html"] or "median pace" in mp["html"].lower()


# ---------------------------------------------------------------------------
# HTTP API and CSRF
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_http_api_preview_create_idempotency_errors_and_csrf(bundle, snapshot):
    source, _ = _single_project(bundle, snapshot, "idea:3", name="M9.5 API single")
    client = Client()
    cov = client.get("/studio-api/v1/m9/convert/coverage/")
    assert cov.status_code == 200 and cov.json()["ok"] is True and "histogram" in cov.json()["supported_chart_types"]
    assert cov.json()["unsupported_chart_types"] == []

    preview = _post(client, "/studio-api/v1/m9/convert/preview/", {"project_id": source.id, "preset": "30"})
    assert preview.status_code == 200 and preview.json()["fit"]["fits"] is True
    assert preview.json()["presets"] and len(preview.json()["presets"]) == 4
    assert [p["key"] for p in preview.json()["presets"]] == ["15", "30", "45", "60"]
    assert [s["key"] for s in preview.json()["styles"]] == ["editorial", "punchy", "cinematic"]
    assert preview.json()["source"]["project_id"] == source.id

    # Preview creates nothing; invalid config returns structured 422.
    assert VideoComposition.objects.filter(template_key="CV", source_project=source).count() == 0
    bad = _post(client, "/studio-api/v1/m9/convert/preview/", {"project_id": source.id, "preset": "99"})
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_preset"
    bad_json = client.post("/studio-api/v1/m9/convert/preview/", data="not json", content_type="application/json")
    assert bad_json.status_code == 400 and bad_json.json()["code"] == "invalid_json"

    created = _post(client, "/studio-api/v1/m9/convert/create/", {"project_id": source.id, "preset": "30", "style": "editorial"})
    assert created.status_code == 201 and created.json()["created"] is True
    comp_id = created.json()["composition"]["id"]
    assert created.json()["editor_url"] == f"/video/{comp_id}"
    assert created.json()["composition"]["conversion"]["is_converted"] is True
    again = _post(client, "/studio-api/v1/m9/convert/create/", {"project_id": source.id, "preset": "30", "style": "editorial"})
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["composition"]["id"] == comp_id and "already converted" in again.json()["message"].lower()
    conflict = _post(client, "/studio-api/v1/m9/convert/create/", {"project_id": source.id, "preset": "15", "style": "editorial"})
    assert conflict.status_code == 422 and conflict.json()["code"] == "duration_conflict"
    assert conflict.json()["details"]["fit"]["suggested_presets"] == ["30", "45", "60"]

    # Composition document/preview/detail APIs work for converted compositions.
    detail = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/")
    assert detail.status_code == 200 and detail.json()["composition"]["template_key"] == "CV"
    doc = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/document/")
    assert doc.status_code == 200 and b"window.M9_COMPOSITION" in doc.content
    prev = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/preview/", {"scenes": detail.json()["composition"]["scenes"], "controls": {}})
    assert prev.status_code == 200 and prev.json()["meta"]["total_frames"] == 900
    # Invalid converted save is rejected atomically; valid manual save creates a revision.
    save_bad = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/save/", {"scenes": detail.json()["composition"]["scenes"] + [{"kind": "bogus"}]})
    assert save_bad.status_code == 422
    scenes = detail.json()["composition"]["scenes"]
    scenes[0]["copy"]["headline"] = "API edited converted reel"
    scenes[0]["manual_fields"] = ["headline"]
    save_ok = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/save/", {"scenes": scenes, "controls": {}, "note": "API edit"})
    assert save_ok.status_code == 200 and save_ok.json()["composition"]["scenes"][0]["copy"]["headline"] == "API edited converted reel"
    revisions = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/revisions/").json()["results"]
    assert len(revisions) >= 2 and revisions[0]["kind"] == "save"

    # CSRF protection is actually enforced when enabled.
    csrf_client = Client(enforce_csrf_checks=True)
    blocked = _post(csrf_client, "/studio-api/v1/m9/convert/preview/", {"project_id": source.id, "preset": "30"})
    assert blocked.status_code == 403
