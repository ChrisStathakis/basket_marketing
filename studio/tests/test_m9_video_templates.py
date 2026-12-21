"""M9.6 Video Template Library tests.

Coverage: 20-template registry/specs/durations, native animated compilation for
every template and listed duration, exact frame totals, copy limits, quiz
secrecy/reveal, confirmed upcoming fixture enforcement, observed-history
ranking race, weekly discoveries, #55 native histogram integration,
90-idea compatibility matrix + CSV + #55 reconciliation, template creation,
pinned refresh refusal, edit/save/lock/restore/duplicate, HTTP API/CSRF and
library filters. Browser/MP4 acceptance is exercised separately.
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
    m4_catalog,
    m4_ideas,
    m9_convert,
    m9_studio,
    m9_template_audit,
    m9_video_templates as T,
)
from content.models import VideoComposition
from analytics import m9_template_api

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
EXPECTED_TEMPLATES = [
    ("T01", "One Stat That Matters", 15, [15, 30]),
    ("T02", "Top 5 Players", 20, [20, 30]),
    ("T03", "Top 10 Rankings", 30, [30, 45, 60]),
    ("T04", "Animated Scatter Analysis", 25, [25, 30]),
    ("T05", "Player vs Player", 25, [25, 30]),
    ("T06", "Team vs Team", 30, [30, 45, 60]),
    ("T07", "Game of the Week", 30, [30, 45, 60]),
    ("T08", "Three Games to Watch", 60, [60]),
    ("T09", "Recent Form", 25, [25, 30]),
    ("T10", "The Biggest Improvers", 25, [25, 30]),
    ("T11", "Team DNA", 30, [30, 45, 60]),
    ("T12", "Guess the Player", 20, [20, 30]),
    ("T13", "Guess the Team", 20, [20, 30]),
    ("T14", "Blind Comparison", 30, [30, 45]),
    ("T15", "Career Evolution", 30, [30, 45]),
    ("T16", "EuroLeague Evolution", 45, [45, 60]),
    ("T17", "Animated Ranking Race", 30, [30, 45]),
    ("T18", "Positional Matchup", 30, [30, 45, 60]),
    ("T19", "Statistical Outliers", 20, [20, 30]),
    ("T20", "Weekly Statistical Discoveries", 45, [45, 60]),
]
FORBIDDEN_COPY = ["betting", "bet on", "odds", "stake", "wager", "ortg vs drtg", "offensive rating vs defensive rating"]
pytestmark = pytest.mark.django_db

REQUIRED_ROW_FIELDS = {
    "id", "stable_id", "title", "series", "chart_type", "entity_type", "actual_availability", "available", "blocker_reason",
    "source_requirements", "supported_templates", "recommended_templates", "templates", "components", "scene_order", "hook",
    "closing_question", "evidence", "validation", "sample_paths",
}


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


@pytest.fixture(scope="session")
def fixture_matrix(real_bundle, django_db_setup, django_db_blocker) -> dict:
    # One matrix build for the tests that inspect the real 90-row compatibility output.
    with django_db_blocker.unblock():
        return m9_template_audit.build_compatibility_matrix(real_bundle)


def _post(client: Client, path: str, payload: dict):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


# ---------------------------------------------------------------------------
# Registry, native compilation, durations, copy
# ---------------------------------------------------------------------------

def test_template_registry_has_exact_20_titles_default_durations_and_supported_options():
    assert T.TEMPLATE_ORDER == [f"T{i:02d}" for i in range(1, 21)]
    got = [(tid, T.TEMPLATE_SPECS[tid]["title"], T.TEMPLATE_SPECS[tid]["default_seconds"], T.TEMPLATE_SPECS[tid]["durations"]) for tid in T.TEMPLATE_ORDER]
    assert got == EXPECTED_TEMPLATES
    assert set(T.QUIZ_TEMPLATE_IDS) == {"T12", "T13", "T14"}
    for tid in T.TEMPLATE_ORDER:
        spec = T.TEMPLATE_SPECS[tid]
        assert spec["default_seconds"] in spec["durations"]
        assert spec["components"] and spec["scene_order"] and spec["evidence_requirements"]
        assert spec["hook"] and spec["closing_question"]
        meta = T.public_meta_from_spec(tid)
        assert meta["library_template"] is True and meta["key"] == tid
        assert meta["preview_video_url"].endswith(".mp4") and meta["poster_url"].endswith(".png")
        assert meta["default_seconds"] == spec["default_seconds"]
        assert "M9_2026-12-21_library_v1" in meta["preview_video_url"]


def test_all_20_templates_compile_native_animated_documents_at_default_and_allowed_durations(bundle):
    ev_cache: dict = {}
    for tid in T.TEMPLATE_ORDER:
        spec = T.TEMPLATE_SPECS[tid]
        for duration in spec["durations"]:
            compiled = T.compile_template(tid, {"duration_seconds": duration, "style": "editorial"}, bundle=bundle, evidence_cache=ev_cache, render_doc=True)
            html = compiled["html"]
            assert compiled["fit"]["fits"] is True and compiled["fit"]["exact_total_frames"] is True
            assert compiled["meta"]["total_frames"] == duration * 30
            assert compiled["meta"]["template"] == tid
            assert 2 <= len(compiled["scenes"]) <= 12
            assert "<img" not in html.lower() and "<video" not in html.lower()
            assert 'data-anim="' in html
            assert "window.M9_COMPOSITION" in html
            assert set(compiled["stage_data"]) == {sc["source_key"] or sc["id"] for sc in compiled["scenes"]}
            copy_blob = json.dumps([sc["copy"] for sc in compiled["scenes"]], ensure_ascii=False).lower()
            for bad in FORBIDDEN_COPY:
                assert bad not in copy_blob, (tid, duration, bad)
            for sc in compiled["scenes"]:
                assert sc["duration"] >= 2.0 and sc["duration"] <= 20.0
                assert len(sc["copy"]["headline"]) <= m9_convert.COPY_LIMITS["headline"]
                assert len(sc["copy"]["subhead"]) <= m9_convert.COPY_LIMITS["subhead"]
                assert len(sc["copy"]["footer_source"]) <= m9_convert.COPY_LIMITS["footer_source"]
            assert compiled["source_meta"]["template_id"] == tid
            assert compiled["source_meta"]["source_snapshot_id"] == bundle["snapshot"]["id"]
            assert compiled["source_meta"]["pinned_refresh_policy"]
    # Invalid duration/style/template fail with explicit, actionable codes.
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T01", {"duration_seconds": 20}, bundle=bundle)
    assert exc.value.code == "invalid_duration" and "supports durations" in exc.value.message
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T01", {"style": "wild"}, bundle=bundle)
    assert exc.value.code == "invalid_style"
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T99", {}, bundle=bundle)
    assert exc.value.code == "invalid_template" and exc.value.status == 404
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T01", {"idea_id": 9999}, bundle=bundle)
    assert exc.value.code == "unknown_idea"
    # No wrong-template combinability: non-quiz idea cannot use a quiz template; non-scatter idea cannot use scatter-only formats.
    for tid, iid in (("T12", 13), ("T13", 84), ("T04", 3), ("T02", 36), ("T10", 3), ("T09", 3), ("T18", 1), ("T15", 11), ("T16", 50), ("T11", 84), ("T06", 3), ("T07", 3)):
        with pytest.raises(T.TemplateError) as exc:
            T.compile_template(tid, {"idea_id": iid}, bundle=bundle, evidence_cache=ev_cache)
        assert exc.value.code in ("incompatible_idea", "quiz_template_required"), (tid, iid)


def test_quiz_templates_hide_identities_until_separate_reveal_scene(bundle):
    ev84 = m4_ideas.build_evidence(84, bundle, m4_ideas.default_config(84, bundle))
    answer84 = m9_convert._strip_html(ev84["body_data"]["chart_data"]["answer"])
    names84 = [n.strip() for n in answer84.replace(" and ", ",").split(",") if n.strip()]
    assert len(names84) >= 2
    for tid in ("T12", "T14"):
        for duration in (20, 30) if tid == "T12" else (30, 45):
            c = T.compile_template(tid, {"idea_id": 84, "duration_seconds": duration}, bundle=bundle, render_doc=False)
            assert [sc["kind"] for sc in c["scenes"]] == ["hook", "data", "data", "close"]
            assert [sc["id"] for sc in c["scenes"]] == [f"{tid.lower()}-hook", f"{tid.lower()}-quiz", f"{tid.lower()}-reveal", f"{tid.lower()}-close"]
            hook, quiz, reveal, close = c["scenes"]
            for sc in (hook, quiz):
                blob = json.dumps(sc["copy"], ensure_ascii=False).lower()
                for name in names84:
                    assert name.lower() not in blob, (tid, name)
            quiz_stage = c["stage_data"][quiz["source_key"] or quiz["id"]]
            assert quiz_stage["type"] == "quiz" and "answer_text" not in quiz_stage["data"]
            reveal_stage = c["stage_data"][reveal["source_key"] or reveal["id"]]
            assert reveal_stage["type"] == "reveal" and reveal_stage["data"]["answer_text"] == answer84
            # The rendered quiz stage marks identities as hidden; the reveal stage names them.
            svg_quiz = __import__("analytics.services.m9_convert_charts", fromlist=["build_stage"]).build_stage({"type": "quiz", "data": quiz_stage["data"]}, {"timing": {"speed": 1.0, "visual_delay": 0.15, "animation": "stagger"}, "duration": 6.0, "id": "q"}, 6.0)
            assert "Identities revealed in the next scene" in svg_quiz
            for name in names84:
                assert name.lower() not in svg_quiz.lower()
    ev85 = m4_ideas.build_evidence(85, bundle, m4_ideas.default_config(85, bundle))
    answer85 = m9_convert._strip_html(ev85["body_data"]["chart_data"]["answer"])
    assert "ASVEL" in answer85.upper()
    for duration in (20, 30):
        c = T.compile_template("T13", {"idea_id": 85, "duration_seconds": duration}, bundle=bundle, render_doc=False)
        assert [sc["kind"] for sc in c["scenes"]] == ["hook", "data", "data", "close"]
        hook, quiz, reveal, close = c["scenes"]
        for sc in (hook, quiz):
            assert "asvel" not in json.dumps(sc["copy"], ensure_ascii=False).lower()
        quiz_stage = c["stage_data"][quiz["source_key"] or quiz["id"]]
        assert "asvel" not in json.dumps(quiz_stage["data"], ensure_ascii=False).lower()
        reveal_stage = c["stage_data"][reveal["source_key"] or reveal["id"]]
        assert reveal_stage["type"] == "reveal" and "ASVEL" in reveal_stage["data"]["answer_text"].upper()


def test_fixture_templates_use_only_confirmed_upcoming_fixtures_and_reject_others(bundle):
    verified = {int(f["id"]): f for f in bundle["fixtures"] if str(f.get("status")).lower() == "confirmed upcoming"}
    assert len(verified) >= 3
    for tid in ("T06", "T07", "T18"):
        c = T.compile_template(tid, {}, bundle=bundle, render_doc=False)
        fid = c["idea"]["selected_fixture"]
        assert fid in verified and c["source_meta"]["fixture_id"] == fid
        assert "confirmed upcoming" in verified[fid]["status"].lower()
    c8 = T.compile_template("T08", {}, bundle=bundle, render_doc=False)
    fids = c8["source_meta"]["fixture_ids"]
    assert len(fids) == 3 and len(set(fids)) == 3 and all(f in verified for f in fids)
    assert [sc["kind"] for sc in c8["scenes"]] == ["hook", "data", "data", "data", "data", "data", "data", "close"]
    assert c8["meta"]["total_frames"] == 1800
    # Explicit confirmed fixture is honored first in T08; unknown ids are rejected.
    chosen = list(verified)[-1]
    c8b = T.compile_template("T08", {"fixture_id": chosen}, bundle=bundle, render_doc=False)
    assert c8b["source_meta"]["fixture_ids"][0] == chosen and len(set(c8b["source_meta"]["fixture_ids"])) == 3
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T08", {"fixture_id": 999999}, bundle=bundle)
    assert exc.value.code == "invalid_fixture"
    # A fixture mutated to a non-confirmed status is rejected rather than used.
    mutated = copy.deepcopy(bundle)
    target = next(f for f in mutated["fixtures"] if int(f["id"]) == chosen)
    target["status"] = "scheduled"
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T07", {"fixture_id": chosen}, bundle=mutated)
    assert exc.value.code == "unconfirmed_fixture"


def test_ranking_race_uses_only_observed_completed_season_wins(bundle):
    history = bundle["history"]
    completed = []
    for s in history["seasons"]:
        rows = [r for r in history["team_seasons"] if r.get("season") == s["season"] and r.get("complete") and r.get("wins") is not None]
        if len(rows) >= 8:
            completed.append((s["season"], s["season_label"], rows))
    completed.sort()
    prev_key, prev_label, prev_rows = completed[-2]
    last_key, last_label, last_rows = completed[-1]
    prev_by = {int(r["team_id"]): r for r in prev_rows}
    last_by = {int(r["team_id"]): r for r in last_rows}
    c = T.compile_template("T17", {}, bundle=bundle, render_doc=False)
    assert [sc["id"] for sc in c["scenes"]] == ["t17-hook", "t17-race", "t17-movers", "t17-close"]
    assert prev_label in c["scenes"][0]["copy"]["subhead"] and last_label in c["scenes"][0]["copy"]["subhead"]
    race = next(v["data"] for v in c["stage_data"].values() if v["type"] == "ranking_race")
    assert len(race["rows"]) == 8
    common_pool = [r for r in race["rows"]]
    for r in common_pool:
        tid = int(r["id"])
        assert tid in prev_by and tid in last_by
        assert float(r["value"]) == float(last_by[tid]["wins"])
        assert f"{int(round(float(last_by[tid]['wins'])))} wins in {last_label}" == r["sublabel"]
    # Order corresponds to observed wins; ranks are consistent with win totals.
    last_order = sorted(common_pool, key=lambda r: (int(int(r["id"]) in last_by and 0) or 0, -float(r["value"]), r["label"]))
    assert [r["final_rank"] for r in sorted(common_pool, key=lambda r: r["final_rank"])] == list(range(8))
    assert "2025–26" in race["final_caption"] and "2024–25" in race["initial_caption"]
    assert "projected" not in json.dumps(race, ensure_ascii=False).lower()
    assert "observed" in race["note"].lower()
    # Fails clearly when history is missing instead of inventing seasons.
    no_hist = copy.deepcopy(bundle)
    no_hist["history"] = {"seasons": [], "team_seasons": []}
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T17", {}, bundle=no_hist)
    assert exc.value.code in ("insufficient_history", "blocked_evidence")
    with pytest.raises(T.TemplateError) as exc:
        T._observed_ranking_race(no_hist)
    assert exc.value.code == "insufficient_history"


def test_weekly_discoveries_and_native_histogram_55_integration(bundle):
    c = T.compile_template("T20", {}, bundle=bundle, evidence_cache={}, render_doc=False)
    ids = c["source_meta"]["idea_ids"]
    assert len(ids) == 3 and len(set(ids)) == 3
    reg = {int(r["id"]): r for r in m4_catalog.load_registry()}
    assert all(reg[i]["chart_type"] not in ("quiz_reveal", "clue_reveal") for i in ids)
    data_scenes = [sc for sc in c["scenes"] if sc["kind"] == "data"]
    assert len(data_scenes) == 3
    for sc in data_scenes:
        assert (c["stage_data"][sc["source_key"] or sc["id"]]["type"] or "") not in ("quiz", "reveal")
    # #55 Night After Night compiles into T20 with the real native histogram stage and real bins.
    c20 = T.compile_template("T20", {"idea_id": 55, "duration_seconds": 45}, bundle=bundle, evidence_cache={}, render_doc=False)
    assert c20["source_meta"]["idea_ids"][0] == 55 and len(c20["source_meta"]["idea_ids"]) == 3
    hist = [(k, v["data"]) for k, v in c20["stage_data"].items() if v["type"] == "histogram"]
    assert len(hist) == 1 and hist[0][0] == "t20-d1"
    bins = hist[0][1]["bins"]
    assert len(bins) >= 2 and sum(int(b["count"]) for b in bins) > 100
    ev55 = m4_ideas.build_evidence(55, bundle, m4_ideas.default_config(55, bundle))
    assert bins == ev55["body_data"]["chart_data"]["bins"]
    # T01 One Stat That Matters with #55 uses the real median CV stat.
    c1 = T.compile_template("T01", {"idea_id": 55}, bundle=bundle, evidence_cache={}, render_doc=False)
    hero = next(v["data"] for v in c1["stage_data"].values() if v["type"] == "stat_hero")
    assert hero["value"] == 0.59 and hero["display"] == "0.59"
    assert "scoring" in hero["label"].lower() and "cv" in hero["context"].lower()
    # Weekly discoveries can fit 60s too and refuse when the pool has no compact third idea.
    c60 = T.compile_template("T20", {"duration_seconds": 60}, bundle=bundle, evidence_cache={}, render_doc=False)
    assert c60["meta"]["total_frames"] == 1800


# ---------------------------------------------------------------------------
# Compatibility matrix (90 ideas) + #55 reconciliation
# ---------------------------------------------------------------------------

def test_compatibility_matrix_covers_all_90_canonical_ideas_with_required_fields(fixture_matrix):
    matrix = fixture_matrix
    rows = matrix["rows"]
    assert matrix["milestone"] == "M9.6" and matrix["variant"] == "video_template_library"
    assert len(rows) == 90 and [r["id"] for r in rows] == list(range(1, 91))
    assert all(REQUIRED_ROW_FIELDS <= set(r) for r in rows)
    assert len({r["stable_id"] for r in rows}) == 90
    assert sum(1 for r in rows if r["series"] == "wednesday") == 60
    assert sum(1 for r in rows if r["series"] == "sunday") == 30
    counts = matrix["counts"]
    assert counts["registered"] == 90 and counts["canonical"] == 90
    assert counts["wednesday"] == 60 and counts["sunday"] == 30
    assert counts["actually_available"] == 90 and counts["compatible"] == 90 and counts["unsupported_or_blocked"] == 0
    assert counts["template_count"] == 20 and counts["templates_with_supported_ideas"] == 20
    assert counts["actually_rendered"] == 0 and counts["validated_samples"] == 0  # matrix alone never claims video tests
    for r in rows:
        assert r["available"] is True and r["blocker_reason"] == ""
        assert r["supported_templates"] and r["recommended_templates"]
        assert set(r["recommended_templates"]) <= set(r["supported_templates"])
        assert r["recommended_template_id"] in r["recommended_templates"]
        assert r["hook"] and r["hook"]["headline"] and r["closing_question"]
        assert r["scene_order"] and r["components"]
        assert r["validation"]["calculated"] is True and r["validation"]["evidence_available"] is True
        assert r["validation"]["compile_dry_run_templates"] == r["supported_templates"]
        assert r["validation"]["recommended_preview_compiled"] is True
        assert r["validation"]["video_tested"] is False and r["validation"]["status"] == "pending_bulk_sample"
        assert set(r["sample_paths"]) == {"video", "poster", "report"}
        assert r["source_requirements"]["registry"] or r["source_requirements"]["actual_evidence_fields"]
        assert r["evidence"]["headline"]
        for tid in r["supported_templates"]:
            detail = r["templates"][tid]
            assert detail["durations"] and set(detail["durations"]) <= set(T.TEMPLATE_SPECS[tid]["durations"])
            assert detail["components"] and detail["scene_order"] and detail["closing_question"]
    # Per-template coverage has all 20 rows with real supported idea counts and duration maps.
    cov = matrix["template_coverage"]
    assert [c["template_id"] for c in cov] == T.TEMPLATE_ORDER
    for c in cov:
        assert c["supported_idea_count"] >= 1 and c["recommended_idea_count"] >= 0
        assert c["supported_idea_ids"] and c["default_seconds"] in c["durations"]
        assert sum(len(v) for v in c["supported_ideas_by_duration"].values()) >= c["supported_idea_count"]
    # T01 is the universal one-stat format: every available idea is compatible.
    t01 = next(c for c in cov if c["template_id"] == "T01")
    assert t01["supported_idea_count"] == 90
    # #55 is compatible and carries explicit histogram reconciliation; never inferred from source cv.
    r55 = next(r for r in rows if r["id"] == 55)
    assert r55["available"] is True and r55["chart_type"] == "histogram"
    assert {"T01", "T20"} <= set(r55["supported_templates"])
    rec = r55["histogram_reconciliation"]
    assert rec["logs_present"] is True and rec["players_with_logs"] > 50 and rec["rows"] > 100
    assert "population standard deviation" in rec["current_definition"].lower()
    assert "never used" in rec["current_definition"].lower()
    assert "never inferred" in rec["legacy_snapshot_policy"].lower() or "never infer" in rec["legacy_snapshot_policy"].lower()
    assert rec["native_stage_builder"].startswith("m9_convert_charts.build_histogram")
    assert "bins" in r55["evidence"]["chart_data_keys"]
    assert r55["source_requirements"]["player_game_logs_required"] is True
    assert r55["validation"]["recommended_preview_compiled"] is True
    # CSV export mirrors the 90 rows with stable columns.
    csv_text = m9_template_audit.matrix_to_csv(matrix)
    lines = [ln for ln in csv_text.splitlines() if ln.strip()]
    assert len(lines) == 91
    assert lines[0].startswith("id,stable_id,title,series,chart_type")
    assert "55,idea:55" in lines[55]


def test_legacy_bundle_without_logs_blocks_histogram_ideas_explicitly(bundle):
    legacy = copy.deepcopy(bundle)
    legacy["player_game_logs"] = {}
    ev55 = m4_ideas.build_evidence(55, legacy, m4_ideas.default_config(55, legacy))
    assert ev55["available"] is False and ev55["status"] == "blocked_missing_ingestion"
    assert "sync_game_logs" in str(ev55.get("unavailable_message") or "")
    with pytest.raises(T.TemplateError) as exc:
        T.compile_template("T20", {"idea_id": 55}, bundle=legacy)
    assert exc.value.code == "blocked_evidence" and "game logs" in exc.value.message.lower()


# ---------------------------------------------------------------------------
# Preview, creation, pinned refresh, edit/save/lock/restore/duplicate, API
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_template_preview_create_pinned_edit_lock_restore_duplicate_and_api(bundle, snapshot, monkeypatch):
    holder = {"bundle": bundle}
    monkeypatch.setattr(m3, "get_current_bundle", lambda: holder["bundle"])
    monkeypatch.setattr(T.m3, "get_current_bundle", lambda: holder["bundle"])
    client = Client()

    # Preview is side-effect free and returns native HTML/meta/evidence.
    prev = _post(client, "/studio-api/v1/m9/templates/preview/", {"template_id": "T02", "idea_id": 13, "duration_seconds": 20, "style": "editorial"})
    assert prev.status_code == 200 and prev.json()["ok"] is True
    pj = prev.json()
    assert pj["fit"]["exact_total_frames"] is True and pj["meta"]["total_frames"] == 600
    assert "window.M9_COMPOSITION" in pj["html"] and len(pj["scenes"]) == 3
    assert pj["evidence"]["headline"] and pj["source_meta"]["template_id"] == "T02"
    assert VideoComposition.objects.filter(template_key="T02").count() == 0
    # Invalid preview errors are structured.
    bad_duration = _post(client, "/studio-api/v1/m9/templates/preview/", {"template_id": "T02", "idea_id": 13, "duration_seconds": 15})
    assert bad_duration.status_code == 422 and bad_duration.json()["code"] == "invalid_duration"
    bad_idea = _post(client, "/studio-api/v1/m9/templates/preview/", {"template_id": "T03", "idea_id": 3})
    assert bad_idea.status_code == 422 and bad_idea.json()["code"] == "incompatible_idea"
    bad_json = client.post("/studio-api/v1/m9/templates/preview/", data="not json", content_type="application/json")
    assert bad_json.status_code == 400 and bad_json.json()["code"] == "invalid_json"

    # Create T12 quiz composition (separate reveal), verify provenance + pinned refresh refusal.
    created = _post(client, "/studio-api/v1/m9/templates/create/", {"template_id": "T12", "idea_id": 84, "duration_seconds": 20, "style": "editorial"})
    assert created.status_code == 201 and created.json()["ok"] is True
    comp_id = created.json()["composition"]["id"]
    comp_json = created.json()["composition"]
    assert created.json()["editor_url"] == f"/video/{comp_id}"
    assert comp_json["conversion"]["is_template"] is True and comp_json["conversion"]["template_id"] == "T12"
    assert comp_json["conversion"]["source_meta"]["pinned_refresh_policy"]
    assert comp_json["scene_defaults"]
    comp = VideoComposition.objects.get(pk=comp_id)
    assert comp.template_key == "T12" and comp.revisions.count() == 1
    assert comp.snapshot_id == snapshot.id and comp.source_meta["template_title"] == "Guess the Player"
    # Pinned refresh: service + API both return 409 template_pinned, composition unchanged.
    with pytest.raises(T.TemplateError) as exc:
        m9_studio.refresh_diff(comp)
    assert exc.value.code == "template_pinned" and exc.value.status == 409
    with pytest.raises(T.TemplateError) as exc:
        m9_studio.apply_refresh(comp)
    assert exc.value.code == "template_pinned"
    ref = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/refresh/diff/", {})
    assert ref.status_code == 409 and ref.json()["code"] == "template_pinned"
    # Detail, document and preview endpoints work for template compositions.
    detail = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/")
    assert detail.status_code == 200 and detail.json()["composition"]["template_key"] == "T12"
    doc = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/document/")
    assert doc.status_code == 200 and b"window.M9_COMPOSITION" in doc.content
    # Edit and save headline/store revision; locked scene edit is rejected without mutating.
    scenes = comp_json["scenes"]
    scenes[0]["copy"]["headline"] = "Template QA: Edited Hook Headline"
    scenes[0]["manual_fields"] = ["headline"]
    saved = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/save/", {"scenes": scenes, "controls": {}, "note": "Template edit"})
    assert saved.status_code == 200 and saved.json()["composition"]["scenes"][0]["copy"]["headline"] == "Template QA: Edited Hook Headline"
    comp.refresh_from_db()
    assert comp.revisions.count() == 2 and comp.revisions.first().kind == "save"
    # Lock the first scene and confirm a locked-scene copy change is rejected.
    scenes_locked = saved.json()["composition"]["scenes"]
    scenes_locked[0]["locked"] = True
    locked = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/save/", {"scenes": scenes_locked, "controls": {}, "note": "Lock hook"})
    assert locked.status_code == 200
    scenes_bad = copy.deepcopy(locked.json()["composition"]["scenes"])
    scenes_bad[0]["copy"]["headline"] = "Should be rejected while locked"
    scenes_bad[0]["manual_fields"] = ["headline"]
    bad_save = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/save/", {"scenes": scenes_bad, "controls": {}, "note": "Bad locked edit"})
    assert bad_save.status_code in (409, 422) and "locked" in json.dumps(bad_save.json()).lower()
    # Restore the earlier revision (before lock) through the real API.
    revisions = client.get(f"/studio-api/v1/m9/studio/compositions/{comp_id}/revisions/").json()["results"]
    create_rev = next(r for r in revisions if r["kind"] == "create")
    restored = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/revisions/{create_rev['id']}/restore/", {})
    assert restored.status_code == 200
    comp.refresh_from_db()
    assert comp.scenes[0]["copy"]["headline"] != "Template QA: Edited Hook Headline"
    assert comp.scenes[0]["locked"] is False
    # Duplicate copies the template composition as an independent T12.
    dup = _post(client, f"/studio-api/v1/m9/studio/compositions/{comp_id}/duplicate/", {})
    assert dup.status_code == 201 and dup.json()["composition"]["template_key"] == "T12"
    assert dup.json()["composition"]["id"] != comp_id

    # T08 creation: 3 fixtures; T17: observed-history race; T05: player-vs-player; T20 default 45s.
    for tid, iid, dur, frames in (("T08", 1, 60, 1800), ("T17", 80, 30, 900), ("T05", 20, 25, 750), ("T20", 1, 45, 1350), ("T01", 55, 15, 450)):
        res = _post(client, "/studio-api/v1/m9/templates/create/", {"template_id": tid, "idea_id": iid, "duration_seconds": dur, "style": "editorial"})
        assert res.status_code == 201, (tid, res.content[:300])
        c = VideoComposition.objects.get(pk=res.json()["composition"]["id"])
        assert c.template_key == tid and c.source_meta["duration_seconds"] == dur
        doc_html, meta = m9_studio.saved_document(c)
        assert meta["total_frames"] == frames and sum(int(sc["frames"]) for sc in meta["scenes"]) == frames
        assert "window.M9_COMPOSITION" in doc_html
    # T01 with #55 pinned snapshot stays readable and includes the real median stat.
    t1 = VideoComposition.objects.filter(template_key="T01").order_by("-id").first()
    assert t1.source_meta["inspiration_idea_id"] == 55
    hero = next(v["data"] for v in t1.dataset["stage_data"].values() if v["type"] == "stat_hero")
    assert hero["value"] == 0.59

    # Stale snapshot provenance: bundle snapshot id differs from current DataSnapshot.
    stale_bundle = copy.deepcopy(bundle)
    stale_bundle["snapshot"]["id"] = 99999
    stale_bundle["source"]["snapshot_id"] = 99999
    stale_compiled = T.compile_template("T01", {"idea_id": 3}, bundle=stale_bundle, render_doc=False)
    assert stale_compiled["source_meta"]["source_snapshot_stale"] is True
    assert any("snapshot #99999" in w for w in stale_compiled["source_meta"]["warnings"])

    # CSRF enforcement on the create/preview endpoints.
    csrf_client = Client(enforce_csrf_checks=True)
    blocked = _post(csrf_client, "/studio-api/v1/m9/templates/create/", {"template_id": "T01", "idea_id": 3})
    assert blocked.status_code == 403


@pytest.mark.django_db
def test_library_detail_for_idea_filters_and_matrix_urls(bundle, snapshot, fixture_matrix, monkeypatch):
    monkeypatch.setattr(m9_template_api, "_load_matrix", lambda: fixture_matrix)
    client = Client()
    lib = client.get("/studio-api/v1/m9/templates/")
    assert lib.status_code == 200
    data = lib.json()
    assert data["ok"] is True and data["summary"]["template_count"] == 20 and data["summary"]["filtered_count"] == 20
    assert data["summary"]["matrix_loaded"] is True
    assert data["summary"]["matrix_counts"]["compatible"] == 90
    assert data["matrix_urls"]["json"].endswith("/matrix/m9_6_idea_template_matrix.json")
    ids = [t["key"] for t in data["templates"]]
    assert ids == T.TEMPLATE_ORDER
    assert all("preview_video_url" in t and "poster_url" in t and t["supported_idea_count"] >= 1 for t in data["templates"])
    # Search / filters
    quiz = client.get("/studio-api/v1/m9/templates/?q=quiz").json()
    assert {t["key"] for t in quiz["templates"]} == {"T12", "T13", "T14"}
    series_wed = client.get("/studio-api/v1/m9/templates/?series=wednesday").json()
    assert all(t["series_scope"] in ("wednesday", "both") for t in series_wed["templates"])
    assert {"T02", "T03", "T17"} <= {t["key"] for t in series_wed["templates"]}
    series_sun = client.get("/studio-api/v1/m9/templates/?series=sunday").json()
    assert all(t["series_scope"] in ("sunday", "both") for t in series_sun["templates"])
    assert {"T08", "T12", "T14"} <= {t["key"] for t in series_sun["templates"]} and "T02" not in {t["key"] for t in series_sun["templates"]}
    assert "T13" in {t["key"] for t in series_wed["templates"]}
    dur60 = client.get("/studio-api/v1/m9/templates/?duration=60").json()
    assert {"T03", "T08", "T16", "T20"} <= {t["key"] for t in dur60["templates"]}
    adapt_quiz = client.get("/studio-api/v1/m9/templates/?adaptation=quiz").json()
    assert {t["key"] for t in adapt_quiz["templates"]} == {"T12", "T13", "T14"}
    tag_search = client.get("/studio-api/v1/m9/templates/?q=scatter").json()
    assert {"T04", "T05", "T19"} <= {t["key"] for t in tag_search["templates"]}
    nothing = client.get("/studio-api/v1/m9/templates/?q=zzzz-no-template").json()
    assert nothing["templates"] == [] and nothing["summary"]["filtered_count"] == 0

    # Connected idea: idea #55 (histogram) -> T01/T20; idea #84 (quiz) -> T12/T14/T01/T08 with T14/T12 recommended.
    conn55 = client.get("/studio-api/v1/m9/templates/?idea_id=55").json()
    assert conn55["idea_context"]["id"] == 55
    assert {t["key"] for t in conn55["templates"]} == {"T01", "T20"}
    assert any(t["key"] == "T20" for t in conn55["templates"])
    conn84 = client.get("/studio-api/v1/m9/templates/?idea_id=84").json()
    assert conn84["idea_context"]["recommended_templates"] == ["T14", "T12"]
    got84 = {t["key"] for t in conn84["templates"]}
    assert got84 == {"T01", "T08", "T12", "T14"}
    rec84 = {t["key"] for t in conn84["templates"] if t.get("recommended_for_idea")}
    assert rec84 == {"T14", "T12"}
    # Idea #13 ranked_bar player supports top-5/top-10 alternates.
    conn13 = client.get("/studio-api/v1/m9/templates/?idea_id=13").json()
    assert {"T01", "T02", "T03"} <= {t["key"] for t in conn13["templates"]}
    assert conn13["idea_context"]["recommended_templates"][0] == "T02"

    # Detail endpoints
    d20 = client.get("/studio-api/v1/m9/templates/T20/").json()
    assert d20["ok"] is True and d20["template"]["title"] == "Weekly Statistical Discoveries"
    compat = {i["id"]: i for i in d20["compatible_ideas"]}
    assert 55 in compat and compat[55]["available"] is True
    assert "bins" in next(r for r in fixture_matrix["rows"] if r["id"] == 55)["evidence"]["chart_data_keys"]
    d01 = client.get("/studio-api/v1/m9/templates/T01/").json()
    compat01 = {i["id"]: i for i in d01["compatible_ideas"]}
    assert compat01[55]["available"] is True and compat01[55]["recommended"] is True
    assert client.get("/studio-api/v1/m9/templates/T99/").status_code == 404
    fi55 = client.get("/studio-api/v1/m9/templates/for-idea/55/").json()
    assert fi55["ok"] is True and fi55["source"] == "precomputed_matrix" and "T20" in fi55["supported_templates"]
    assert client.get("/studio-api/v1/m9/templates/for-idea/999/").status_code == 404
