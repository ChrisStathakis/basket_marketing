"""M5.1 editorial quality regressions.

These tests exercise the generated stories, not just the gallery: anchored
subjects and filters, clean public copy, no unrelated or duplicate slides,
hidden quiz identities until the reveal, readable fixture order, and preserved
editing state.
"""
from __future__ import annotations

import gzip
import html
import json
import re
from copy import deepcopy
from pathlib import Path

import pytest
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m3, m5_projects, m5_render
from content.models import Project

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"

BANNED_PUBLIC = [
    "every chart is editable",
    "evidence from the main chart",
    "frozen snapshot",
    "snapshot #",
    "featured story",
    "featured stories",
    "multi-slide",
    "this slide",
    "chart data",
    "the numbers that matter",
    "the takeaway",
    "a question for the audience",
    "identities behind the comparison",
    "answer hidden until the reveal slide",
    "filters:",
    "visualization:",
    "focus team: auto",
    "focus player: auto",
    "build wednesday",
    "build sunday",
]


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    return deepcopy(real_bundle)


@pytest.fixture
def snapshot(bundle) -> DataSnapshot:
    snap = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361},
        quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


def _payload(project: Project) -> dict:
    return {
        "name": project.name,
        "design": project.design,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "slides": [
            {key: value for key, value in slide.items() if key not in ("index", "preview")}
            for slide in project.slides
        ],
    }


def _plain_html(value: str) -> str:
    text = re.sub(r"<style.*?</style>", " ", value or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _rendered(project: Project) -> list[dict]:
    rows = m5_render.render_sequence(project, project.slides, project.design)
    assert all(row["html"] and not row["error"] for row in rows)
    return rows


def _public_copy(project: Project, rows: list[dict]) -> str:
    parts = [project.name, project.headline, project.subtitle]
    parts.extend((project.captions or {}).values())
    parts.extend(_plain_html(row["html"]) for row in rows)
    return "\n".join(parts or [])


def _assert_clean_copy(text: str) -> None:
    lowered = text.lower()
    found = [phrase for phrase in BANNED_PUBLIC if phrase in lowered]
    assert not found, f"internal or generic public copy leaked: {found}"


@pytest.mark.django_db
def test_wednesday_story_is_anchored_to_subject_idea_evidence_and_season(bundle, snapshot):
    project = m5_projects.create_carousel(
        {"series": "wednesday", "idea_id": 3, "name": "Olympiacos efficiency"},
        bundle,
    )
    rows = _rendered(project)
    slides = project.slides
    assert [slide["kind"] for slide in slides] == ["cover", "main", "highlight", "highlight", "takeaway"]
    assert [row["kind"] for row in rows] == [slide["kind"] for slide in slides]

    # One selected idea, one main chart, no unrelated default chart.
    chart_slides = [slide for slide in slides if slide.get("template_key")]
    assert len(chart_slides) == 1
    assert chart_slides[0]["template_key"] == "idea:3"
    assert chart_slides[0]["evidence"]["available"] is True
    assert "Olympiacos" in chart_slides[0]["evidence"]["headline"]

    cover, _, context, personnel, takeaway = slides
    assert cover["headline"].endswith("?")
    assert "Olympiacos" in cover["headline"]
    assert "2026" in cover["sample"] and "completed games" in cover["sample"]
    assert context["headline"].startswith("Olympiacos:")
    assert context["stats"][0]["value"] == "57.3%"
    assert any("Olympiacos" in bullet for bullet in context["bullets"])
    assert "completed games" in context["sample"]
    assert "Vezenkov" in personnel["headline"] and "Fournier" in personnel["headline"]
    assert any("Fournier" in bullet for bullet in personnel["bullets"])
    assert any("Olympiacos" in bullet for bullet in takeaway["bullets"])
    assert all(slide.get("locked") is False for slide in slides)

    # No duplicated slide headline or repeated generic filler.
    headlines = [slide.get("headline") for slide in slides]
    assert len(headlines) == len(set(headlines))
    all_bullets = [bullet for slide in slides for bullet in slide.get("bullets") or []]
    assert len(all_bullets) == len(set(all_bullets))

    # Clean public copy and clean public captions.
    _assert_clean_copy(_public_copy(project, rows))
    captions = json.dumps(project.captions, ensure_ascii=False).lower()
    assert "filters:" not in captions
    assert "idea:" not in captions
    assert "visualization:" not in captions
    assert "Olympiacos" in project.captions["instagram"]


@pytest.mark.django_db
def test_wednesday_filters_and_other_subjects_generalize(bundle, snapshot):
    # Filters from the selected idea are preserved and anchor the story.
    selected_team = m5_projects.create_carousel(
        {
            "series": "wednesday",
            "idea_id": 3,
            "name": "Fenerbahce filtered",
            "config": {"highlight_team_ids": [9]},
        },
        bundle,
    )
    assert selected_team.slides[1]["config"]["highlight_team_ids"] == [9]
    assert "Fenerbahce" in selected_team.slides[0]["headline"]
    assert selected_team.slides[2]["headline"].startswith("Fenerbahce:")
    assert any("Fenerbahce" in bullet for bullet in selected_team.slides[4]["bullets"])

    # Another Wednesday idea/subject (ranked bar, different metric).
    other_team = m5_projects.create_carousel(
        {
            "series": "wednesday",
            "idea_id": 36,
            "name": "Real Madrid ball movement",
            "config": {"highlight_team_ids": [16]},
        },
        bundle,
    )
    assert len(other_team.slides) == 5
    assert other_team.slides[1]["template_key"] == "idea:36"
    assert "Real Madrid" in other_team.slides[0]["headline"]
    assert "Real Madrid" in other_team.slides[2]["headline"]
    assert any("Real Madrid" in bullet for bullet in other_team.slides[4]["bullets"])
    _assert_clean_copy(_public_copy(other_team, _rendered(other_team)))

    # Player story shortens to four slides and stays anchored to the player.
    james = next(player for player in bundle["players"] if player.get("last") == "James" and "Efes" in (player.get("team_short") or ""))
    player_project = m5_projects.create_carousel(
        {
            "series": "wednesday",
            "idea_id": 40,
            "name": "Mike James playmaking",
            "config": {"highlight_player_ids": [james["id"]]},
        },
        bundle,
    )
    player_slides = player_project.slides
    assert [slide["kind"] for slide in player_slides] == ["cover", "main", "highlight", "takeaway"]
    assert len([slide for slide in player_slides if slide.get("template_key")]) == 1
    assert player_slides[1]["template_key"] == "idea:40"
    assert "Mike James" in player_slides[0]["headline"]
    assert "Mike James" in player_slides[2]["headline"]
    assert any("Efes" in bullet for bullet in player_slides[2]["bullets"])
    assert all("Vezenkov" not in json.dumps(slide) for slide in player_slides)
    _assert_clean_copy(_public_copy(player_project, _rendered(player_project)))
    captions = json.dumps(player_project.captions, ensure_ascii=False).lower()
    assert "filters:" not in captions and "idea:" not in captions


@pytest.mark.django_db
def test_sunday_preserves_fixture_order_dates_and_distinct_angles(bundle, snapshot):
    project = m5_projects.create_carousel(
        {"series": "sunday", "game_ids": [975, 976], "name": "Sunday two games"},
        bundle,
    )
    slides = project.slides
    assert [slide["kind"] for slide in slides] == [
        "cover", "matchup", "comparison", "matchup", "comparison", "closing",
    ]
    chart_slides = [slide for slide in slides if slide["kind"] in ("matchup", "comparison")]
    game_order = [int(slide["config"]["game_id"]) for slide in chart_slides]
    assert game_order == [975, 975, 976, 976]
    positions = [slide["config"].get("featured_position") for slide in chart_slides if slide["kind"] == "comparison"]
    assert len(positions) == 2 and len(set(positions)) == 2
    assert set(positions) <= {"guard", "forward", "center"}

    cover = slides[0]
    assert "Real Madrid" in cover["headline"] and "Bayern" in cover["headline"]
    assert [item["title"] for item in cover["items"][:2]] == ["Real Madrid vs Bayern", "Paris vs Olympiacos"]
    assert all("Dec 2026" in item["detail"] and "Round 17" in item["detail"] for item in cover["items"][:2])
    assert cover["items"][2]["mark"] == "EDGES"
    assert "Forwards" in cover["items"][2]["title"] and "Guards" in cover["items"][2]["title"]

    comparison_headlines = [slide["headline"] for slide in slides if slide["kind"] == "comparison"]
    assert comparison_headlines == ["Real Madrid Forwards vs Bayern", "Paris Guards vs Olympiacos"]
    assert len(set(comparison_headlines)) == 2
    comparison_takeaways = [
        slide["evidence"]["body_data"]["takeaway"] for slide in slides if slide["kind"] == "comparison"
    ]
    assert "forwards" in comparison_takeaways[0] and "Real Madrid" in comparison_takeaways[0]
    assert "guards" in comparison_takeaways[1] and "Paris" in comparison_takeaways[1]
    assert "guards" not in comparison_takeaways[0].lower()
    assert "forwards" not in comparison_takeaways[1].lower()

    closing = slides[-1]
    assert closing["kind"] == "closing"
    closing_text = f"{closing['headline']} {closing['question']}"
    assert "Real Madrid vs Bayern" in closing_text
    assert "Paris vs Olympiacos" in closing_text
    assert closing["headline"].endswith("?")
    assert [item["title"] for item in closing["items"][:2]] == ["Real Madrid vs Bayern", "Paris vs Olympiacos"]
    assert closing["items"][2]["mark"] == "EDGES"
    assert "positional edge" in closing["question"]

    for slide in slides:
        assert "Sunday Matchup Watch" not in (slide.get("headline") or "")
        assert "Which matchup decides the week?" not in (slide.get("headline") or "")

    _assert_clean_copy(_public_copy(project, _rendered(project)))
    captions = project.captions["instagram"]
    assert "Real Madrid vs Bayern" in captions
    assert "Paris vs Olympiacos" in captions
    assert "Forwards" in captions and "Guards" in captions
    assert "Filters:" not in captions

    # Reversing the selection reverses the story order.
    reversed_project = m5_projects.create_carousel(
        {"series": "sunday", "game_ids": [976, 975], "name": "Sunday reversed"},
        bundle,
    )
    reversed_order = [
        int(slide["config"]["game_id"])
        for slide in reversed_project.slides
        if slide["kind"] in ("matchup", "comparison")
    ]
    assert reversed_order == [976, 976, 975, 975]
    assert [item["title"] for item in reversed_project.slides[0]["items"][:2]] == [
        "Paris vs Olympiacos", "Real Madrid vs Bayern",
    ]
    reversed_positions = [
        slide["config"].get("featured_position")
        for slide in reversed_project.slides
        if slide["kind"] == "comparison"
    ]
    assert len(set(reversed_positions)) == 2
    reversed_headlines = [
        slide["headline"] for slide in reversed_project.slides if slide["kind"] == "comparison"
    ]
    assert len(set(reversed_headlines)) == 2
    assert reversed_project.slides[-1]["question"].find("Paris vs Olympiacos") < reversed_project.slides[-1]["question"].find("Real Madrid vs Bayern")

    # Saved/exported positional slides keep the angle-specific takeaway.
    payload = {
        "name": project.name,
        "design": project.design,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "slides": [
            {key: value for key, value in slide.items() if key not in ("index", "preview")}
            for slide in project.slides
        ],
    }
    m5_projects.save_project(project, payload)
    project.refresh_from_db()
    saved_takeaways = [
        slide["evidence"]["body_data"]["takeaway"]
        for slide in project.slides
        if slide["kind"] == "comparison"
    ]
    assert saved_takeaways == comparison_takeaways

    # Other fixtures generalize with distinct angles and an explicit single-game shape.
    alternate = m5_projects.create_carousel(
        {"series": "sunday", "game_ids": [977, 978], "name": "Sunday alternate"},
        bundle,
    )
    alternate_vs = [
        slide for slide in alternate.slides if slide["kind"] == "comparison"
    ]
    assert len(alternate_vs) == 2
    assert len({slide["config"]["featured_position"] for slide in alternate_vs}) == 2
    assert all(slide["headline"] for slide in alternate_vs)
    for slide in alternate_vs:
        position = slide["config"]["featured_position"]
        takeaway = slide["evidence"]["body_data"]["takeaway"]
        assert position in takeaway.lower()
        assert "points-per-100 edge" in takeaway or "points per possession" in takeaway
    _assert_clean_copy(_public_copy(alternate, _rendered(alternate)))

    single = m5_projects.create_carousel(
        {"series": "sunday", "game_ids": [975], "name": "Sunday single game"},
        bundle,
    )
    assert [slide["kind"] for slide in single.slides] == ["cover", "matchup", "comparison", "closing"]
    assert "1 confirmed matchup" in single.slides[0]["subtitle"]
    assert "Real Madrid vs Bayern" in single.slides[-1]["question"]
    assert single.slides[-1]["question"].endswith("?")


@pytest.mark.django_db
def test_quiz_identity_is_hidden_until_explained_reveal_and_edits_survive(bundle, snapshot):
    project = m5_projects.create_carousel(
        {"series": "wednesday", "idea_id": 85, "name": "Team quiz"},
        bundle,
    )
    slides = project.slides
    assert [slide["kind"] for slide in slides] == ["cover", "quiz", "reveal"]
    assert slides[-1]["kind"] == "reveal"
    question, reveal = slides[1], slides[2]
    answer_html = reveal["answer"]
    assert "LDLC ASVEL Villeurbanne" in answer_html
    assert answer_html not in question
    assert "answer" not in question

    pre_reveal = {
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "evidence": project.evidence,
        "slides": [slides[0], slides[1]],
    }
    pre_json = json.dumps(pre_reveal, ensure_ascii=False)
    for token in ("LDLC", "ASVEL", "Villeurbanne"):
        assert token.lower() not in pre_json.lower(), f"quiz answer token leaked in pre-reveal data: {token}"

    rows = _rendered(project)
    for row in rows[:2]:
        for token in ("LDLC", "ASVEL", "Villeurbanne"):
            assert token.lower() not in row["html"].lower(), f"quiz answer leaked in pre-reveal HTML: {token}"
    assert "LDLC ASVEL" in rows[2]["html"]
    assert rows[2]["html"].count('class="m5-reveal-explanation"') == 1
    assert "How the clues connect." in _plain_html(rows[2]["html"])

    explanation = reveal["explanation"]
    assert "LDLC ASVEL Villeurbanne" in explanation
    assert "-13.2" in explanation and "78.2" in explanation and "41.9%" in explanation
    assert explanation.startswith("The three clues point to")
    assert reveal["issue"] == "STAT DROP"
    assert question["issue"] == "STAT DROP"
    assert question["kicker"] == "THREE CLUES"
    assert "Three percentile clues from the current season." == question["subtitle"]
    assert _plain_html(rows[1]["html"]).count("Answer hidden until the reveal.") == 1
    assert "This team's points-per-possession differential is -13.2 per 100 \u2014 lowest percentile." in _plain_html(rows[1]["html"])
    _assert_clean_copy(_public_copy(project, rows))

    # Locks, reorder, autosave, revisions, answer and explanation survive.
    original_ids = [slide["id"] for slide in slides]
    payload = _payload(project)
    payload["slides"] = [payload["slides"][2], payload["slides"][1], payload["slides"][0]]
    payload["slides"][1]["locked"] = True
    payload["slides"][0]["explanation"] = explanation + " Review the pace clue first."
    m5_projects.save_project(project, payload, autosave=True)
    project.refresh_from_db()
    assert [slide["id"] for slide in project.slides] == [original_ids[2], original_ids[1], original_ids[0]]
    assert project.slides[1]["locked"] is True
    assert project.slides[1]["kind"] == "quiz"
    assert project.slides[0]["kind"] == "reveal"
    assert "Review the pace clue first." in project.slides[0]["explanation"]
    assert "LDLC ASVEL Villeurbanne" in project.slides[0]["answer"]
    assert project.slides[0]["subtitle"] == "How the clues connect."
    assert project.revisions.filter(kind="autosave").exists()
    assert project.snapshot_id == snapshot.id

    # Regenerating does not overwrite a locked approved quiz slide.
    locked_id = project.slides[1]["id"]
    locked_copy = deepcopy(project.slides[1])
    project, warnings = m5_projects.regenerate_slides(project, [locked_id])
    assert any("locked" in warning.lower() for warning in warnings)
    assert next(slide for slide in project.slides if slide["id"] == locked_id) == locked_copy
    assert project.snapshot_id == snapshot.id

    restored = m5_projects.restore_revision(project, project.revisions.filter(kind="autosave").first())
    assert "Review the pace clue first." in next(slide for slide in restored.slides if slide["kind"] == "reveal")["explanation"]


@pytest.mark.django_db
def test_single_image_regression_keeps_the_selected_idea_and_clean_copy(bundle, snapshot):
    project = m5_projects.create_carousel(
        {"series": "wednesday", "idea_id": 3, "single": True, "name": "Single regression"},
        bundle,
    )
    assert project.kind == "single"
    assert project.slides == []
    evidence = m3.build_evidence(project.template_key, project.data_bundle, project.config)
    rendered = m5_render.render_single(project, evidence, project.headline, project.subtitle, project.design)
    text = _plain_html(rendered)
    assert "Olympiacos" in text
    assert project.headline == evidence["headline"]
    assert project.design["issue"] == "STAT DROP"
    assert "every chart is editable" not in text.lower()
    _assert_clean_copy(f"{text}\n{json.dumps(project.captions, ensure_ascii=False)}")
    assert "Filters:" not in project.captions["instagram"]
    assert "Idea:" not in project.captions["instagram"]
    assert project.snapshot_id == snapshot.id
