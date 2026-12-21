"""M9.4 Video Studio tests: datasets, controls, composition document, lock/undo
data rules, revisions, explicit refresh, renderer errors and MP4 validation.

All synthetic edge cases are isolated. Browser acceptance and real six-workflow
exports are exercised separately by the M9.4 browser QA run.
"""
from __future__ import annotations

import gzip
import json
import time
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m9_engine, m9_studio, m9_studio_data, m9_studio_scenes, m9_validate
from content.models import VideoComposition, VideoRenderVersion
from analytics.services.m9_studio_data import StudioConfigError, StudioDataError

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"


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
        status="success", counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


@pytest.fixture
def studio(monkeypatch, bundle, snapshot):
    holder = {"bundle": bundle}
    monkeypatch.setattr(m9_studio, "_bundle", lambda: holder["bundle"])
    return holder


def _controls(**overrides):
    c = deepcopy(m9_studio_data.default_controls("V01"))
    c.update(overrides)
    return c


# ---------------------------------------------------------------------------
# Datasets and controls
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_compact_datasets_are_data_driven_and_controls_strict(studio, bundle):
    built = {}
    for key in m9_studio_data.TEMPLATE_ORDER:
        ds = m9_studio_data.build_dataset(bundle, key)
        assert ds["schema"] == 1 and ds["template"] == key
        assert len(json.dumps(ds)) < 120_000, key
        built[key] = ds
        controls = m9_studio_data.normalize_controls(key, ds, {})
        assert controls == m9_studio_data.default_controls(key)
        resolve = m9_studio_data.resolve_template_data(key, ds, controls)
        assert resolve["kind"] == key
    assert len(built["V01"]["rows"]) == 20
    assert len(built["V02"]["players"]) >= 189
    assert len(built["V03"]["players"]) >= 75
    assert len(built["V04"]["fixtures"]) >= 1
    assert built["V04"]["fixtures"][0]["fixture"]["status"] == "confirmed upcoming"
    # V01 synthetic change follows the bundle (no hardcoded subject/conclusion)
    mutated = deepcopy(bundle)
    target = next(t for t in mutated["teams"] if t["short"] == "Olympiacos")
    other = next(t for t in mutated["teams"] if t["short"] != "Olympiacos")
    target["ppp"] = 1.01
    target["allowed_ppp"] = 1.20
    other["ppp"] = 1.777
    other["allowed_ppp"] = 1.010
    ds2 = m9_studio_data.build_dataset(mutated, "V01")
    controls = m9_studio_data.normalize_controls("V01", ds2, {})
    copy = m9_studio_scenes.derive_copy_bundle("V01", ds2, controls, m9_studio_data.dataset_source(mutated))
    assert other["short"] in copy["hook"]["subhead"]
    assert other["short"] in copy["close"]["takeaway"]
    # strict control validation
    with pytest.raises(StudioConfigError) as exc:
        m9_studio_data.normalize_controls("V01", built["V01"], {"max_rows": 99})
    assert exc.value.field == "max_rows" and "between 3 and 10" in str(exc.value)
    with pytest.raises(StudioConfigError):
        m9_studio_data.normalize_controls("V01", built["V01"], {"chart_type": "pie"})
    with pytest.raises(StudioConfigError):
        m9_studio_data.normalize_controls("V01", built["V01"], {"unknown_control": 1})
    with pytest.raises(StudioConfigError):
        m9_studio_data.normalize_controls("V04", built["V04"], {"fixture_id": "999999"})
    with pytest.raises(StudioConfigError):
        m9_studio_data.normalize_controls("V02", built["V02"], {"min_minutes": 5})


@pytest.mark.django_db
def test_missing_or_insufficient_data_gives_exact_actionable_reason(bundle):
    # V01: requested rows exceed available pool
    ds = m9_studio_data.build_dataset(bundle, "V01")
    ds_small = deepcopy(ds)
    ds_small["rows"] = ds_small["rows"][:2]
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V01", ds_small, {"max_rows": 5})
    assert "only 2 teams" in str(exc.value) and "Reduce 'Teams shown'" in str(exc.value)
    # V01: highlighted team outside displayed top rows
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V01", ds, {"max_rows": 3, "highlight_team_id": ds["rows"][-1]["team_id"]})
    assert "not among the displayed top 3" in str(exc.value)
    # V02: threshold leaves too small a scatter pool
    ds2 = m9_studio_data.build_dataset(bundle, "V02")
    ds2_small = deepcopy(ds2)
    for player in ds2_small["players"]:
        player["minutes"] = 12.0
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V02", ds2_small, {"min_minutes": 15})
    assert "needs at least 10 qualified players" in str(exc.value) and "Lower the minutes threshold" in str(exc.value)
    # V02: selected highlight player filtered out
    low_min = next(p for p in ds2["players"] if p["minutes"] < 15)
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V02", ds2, {"min_minutes": 15, "highlight_player_id": low_min["id"]})
    assert "not in the qualified pool at 15+ minutes" in str(exc.value)
    # V03: top_n exceeds a qualified pool of 5 at 50+ attempts
    ds3 = m9_studio_data.build_dataset(bundle, "V03")
    ds3_small = deepcopy(ds3)
    top5 = sorted(ds3_small["players"], key=lambda p: -p["three_pct"])[:5]
    for player in top5:
        player["attempts"] = 60.0
    ds3_small["players"] = top5 + [{**p, "attempts": 0.0} for p in ds3_small["players"] if p not in top5][:5]
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V03", ds3_small, {"min_attempts": 50, "top_n": 8})
    assert "only 5 qualified players" in str(exc.value) and "Shooters shown" in str(exc.value)
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V03", ds3_small, {"min_attempts": 120, "top_n": 8})
    assert "needs at least 2 qualified players" in str(exc.value) and "Lower the attempts threshold" in str(exc.value)
    # V05: missing positional value
    ds5 = m9_studio_data.build_dataset(bundle, "V05")
    bad = deepcopy(ds5)
    del bad["fixtures"][0]["home"]["positional"]["guard_points_per_possession"]
    controls5 = m9_studio_data.normalize_controls("V05", bad, {})
    with pytest.raises(StudioDataError) as exc:
        m9_studio_scenes.derive_copy_bundle("V05", bad, controls5, m9_studio_data.dataset_source(bundle))
    assert "missing Guard scoring or allowance" in str(exc.value)
    # V06: window exceeds available completed games
    ds6 = m9_studio_data.build_dataset(bundle, "V06")
    small = deepcopy(ds6)
    small["fixtures"][0]["home"]["recent_games"] = small["fixtures"][0]["home"]["recent_games"][-4:]
    with pytest.raises(StudioDataError) as exc:
        m9_studio_data.resolve_template_data("V06", small, {"fixture_id": str(small["fixtures"][0]["fixture"]["id"]), "window": 5})
    assert "needs 5 completed games" in str(exc.value) and "Reduce the window to 4" in str(exc.value)


@pytest.mark.django_db
def test_dataset_diff_reports_before_after_and_copy_sync_flags_stale(studio, bundle):
    ds = m9_studio_data.build_dataset(bundle, "V01")
    controls = m9_studio_data.normalize_controls("V01", ds, {})
    meta = m9_studio_data.dataset_source(bundle)
    scenes = m9_studio_scenes.make_default_scenes("V01", ds, controls, meta)
    copy_bundle = m9_studio_scenes.derive_copy_bundle("V01", ds, controls, meta)
    scenes = m9_studio_scenes.compute_manual_fields(scenes, copy_bundle, meta)
    # manually edit hook subhead (a derived data claim)
    old_subhead = scenes[0]["copy"]["subhead"]
    scenes[0]["copy"]["subhead"] = "My manual hook claim"
    scenes = m9_studio_scenes.compute_manual_fields(scenes, copy_bundle, meta)
    assert "subhead" in scenes[0]["manual_fields"]
    mutated = deepcopy(bundle)
    target = next(t for t in mutated["teams"] if t["short"] == "Olympiacos")
    target["ppp"] = 1.2
    target["allowed_ppp"] = 1.05
    new_ds = m9_studio_data.build_dataset(mutated, "V01")
    new_meta = m9_studio_data.dataset_source(mutated)
    diff = m9_studio_data.diff_datasets("V01", ds, new_ds)
    assert diff["changed"] and diff["change_count"] >= 2
    assert any(ch["field"] == "scored" and ch["before"] != ch["after"] for ch in diff["changes"])
    new_scenes, warnings = m9_studio_scenes.sync_scenes_for_refresh("V01", ds, new_ds, controls, meta, new_meta, scenes)
    assert new_scenes[0]["copy"]["subhead"] == "My manual hook claim"
    assert new_scenes[0]["copy"]["headline"] == scenes[0]["copy"]["headline"]
    assert new_scenes[2]["copy"]["takeaway"] != scenes[2]["copy"]["takeaway"]  # non-manual derived copy updated
    assert any(w["scene_id"] == scenes[0]["id"] and w["field"] == "subhead" for w in warnings)
    assert "My manual hook claim" in warnings[0]["manual_value"]


# ---------------------------------------------------------------------------
# Compositions, revisions, locks, refresh
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_default_compositions_all_six_templates_share_deterministic_document(studio, bundle, snapshot):
    for key in m9_studio_data.TEMPLATE_ORDER:
        comp = m9_studio.create_composition(key, f"M9.4 test {key}")
        assert comp.snapshot_id == snapshot.id
        assert comp.template_key == key and len(comp.scenes) == 3
        assert [s["kind"] for s in comp.scenes] == ["hook", "data", "close"]
        assert 24.0 <= sum(s["duration"] for s in comp.scenes) <= 26.0
        detail = m9_studio.serialize_composition(comp, include_detail=True)
        assert detail["timeline"]["total_frames"] in (720, 750, 780)
        assert detail["scene_defaults"] and set(detail["scene_defaults"]) == {"hook", "data", "close", "text"}
        result = m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp)})
        html = result["html"]
        assert "window.M9_COMPOSITION" in html and "window.M9.renderFrame" in html and "m9-guides" not in html
        assert "bridge" not in html.lower() and "realtime" not in html.lower()
        meta = result["meta"]
        assert meta["fps"] == 30 and meta["width"] == 1080 and meta["height"] == 1920
        assert meta["scenes"][0]["start_frame"] == 0
        assert meta["scenes"][1]["start_frame"] == meta["scenes"][0]["end_frame"]
        assert meta["scenes"][2]["start_frame"] == meta["scenes"][1]["end_frame"]
        assert meta["scenes"][2]["end_frame"] == meta["total_frames"]
        assert [row.kind for row in comp.revisions.all()] == ["create"]
    # Browser layout check on two representative templates (V01 and V05)
    for key in ("V01", "V05"):
        comp = VideoComposition.objects.filter(template_key=key).first()
        doc, meta = m9_studio.saved_document(comp)
        checks = m9_engine.inspect_composition_with_browser(doc, meta, None, check_layout=True)
        assert not checks["requests"]
        for frame, layout in checks["layout"].items():
            assert layout["issue_count"] == 0, (key, frame, layout["issues"][:3])
            assert layout["guides"] == 0
        # deterministic frame document: rendering same frame twice yields identical DOM text/state
        frames = [0, meta["scenes"][1]["start_frame"] + 60, meta["total_frames"] - 20]
        a = m9_engine.inspect_composition_with_browser(doc, meta, frames, check_layout=False)
        b = m9_engine.inspect_composition_with_browser(doc, meta, frames, check_layout=False)
        assert a["frames"] == b["frames"]


@pytest.mark.django_db
def test_crud_rename_duplicate_revisions_restore_and_server_lock_enforcement(studio, bundle, snapshot):
    comp = m9_studio.create_composition("V02", "Original usage story")
    comp = m9_studio.rename_composition(comp, "Renamed usage story")
    assert comp.name == "Renamed usage story"
    clone = m9_studio.duplicate_composition(comp)
    assert clone.id != comp.id and clone.name == "Renamed usage story (copy)" and clone.template_key == "V02"
    assert clone.dataset == comp.dataset and clone.scenes == comp.scenes
    assert clone.revisions.first().kind == "duplicate"
    # edit + manual save
    scenes = deepcopy(comp.scenes)
    scenes[0]["copy"]["headline"] = "My custom usage hook?"
    scenes[1]["timing"]["speed"] = 1.3
    comp = m9_studio.save_composition(comp, {"scenes": scenes, "controls": m9_studio._controls_from(comp)})
    assert comp.scenes[0]["copy"]["headline"] == "My custom usage hook?"
    assert "headline" in comp.scenes[0]["manual_fields"]
    assert comp.revisions.first().kind == "save"
    rev_count = comp.revisions.count()
    # autosave identical does not create duplicate revision
    m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp)}, autosave=True)
    assert comp.revisions.count() == rev_count
    # autosave changes create autosave revision
    scenes2 = deepcopy(comp.scenes)
    scenes2[1]["timing"]["speed"] = 1.4
    m9_studio.save_composition(comp, {"scenes": scenes2, "controls": m9_studio._controls_from(comp)}, autosave=True)
    assert comp.revisions.first().kind == "autosave"
    # lock data scene
    scenes3 = deepcopy(comp.scenes)
    scenes3[1]["locked"] = True
    comp = m9_studio.save_composition(comp, {"scenes": scenes3, "controls": m9_studio._controls_from(comp)})
    assert comp.scenes[1]["locked"] is True
    # locked edits, deletion and reorder are rejected by the server
    bad_edit = deepcopy(comp.scenes); bad_edit[1]["timing"]["speed"] = 0.7
    with pytest.raises(m9_studio.StudioError) as exc:
        m9_studio.save_composition(comp, {"scenes": bad_edit, "controls": m9_studio._controls_from(comp)})
    assert exc.value.code == "scene_locked" and "Data Story" in exc.value.message
    bad_delete = [deepcopy(comp.scenes[0]), deepcopy(comp.scenes[2])]
    with pytest.raises(m9_studio.StudioError):
        m9_studio.save_composition(comp, {"scenes": bad_delete, "controls": m9_studio._controls_from(comp)})
    bad_order = [deepcopy(comp.scenes[1]), deepcopy(comp.scenes[0]), deepcopy(comp.scenes[2])]
    with pytest.raises(m9_studio.StudioError):
        m9_studio.save_composition(comp, {"scenes": bad_order, "controls": m9_studio._controls_from(comp)})
    # explicit unlock + edit in the same save is allowed (normal UI unlock-then-edit flow)
    unlocked_edit = deepcopy(comp.scenes)
    unlocked_edit[1]["locked"] = False
    unlocked_edit[1]["timing"]["speed"] = 1.1
    comp = m9_studio.save_composition(comp, {"scenes": unlocked_edit, "controls": m9_studio._controls_from(comp)})
    assert comp.scenes[1]["locked"] is False and comp.scenes[1]["timing"]["speed"] == 1.1
    # relock, then unlock and edit another field
    comp.scenes[1]["locked"] = True
    comp = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp)})
    comp.scenes[1]["locked"] = False
    comp = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp)})
    scenes4 = deepcopy(comp.scenes); scenes4[1]["timing"]["speed"] = 0.7
    comp = m9_studio.save_composition(comp, {"scenes": scenes4, "controls": m9_studio._controls_from(comp)})
    assert comp.scenes[1]["timing"]["speed"] == 0.7
    # restore the initial creation revision
    initial = comp.revisions.filter(kind="create").first()
    comp = m9_studio.restore_revision(comp, initial)
    assert comp.scenes[0]["copy"]["headline"] != "My custom usage hook?"
    assert comp.scenes[1]["timing"]["speed"] == 1.0
    assert comp.revisions.first().kind == "restore" and "create" in comp.revisions.first().note
    # validation rejects malformed scene configs
    bad = deepcopy(comp.scenes); bad[0]["duration"] = 0.5
    with pytest.raises(StudioConfigError):
        m9_studio.save_composition(comp, {"scenes": bad, "controls": m9_studio._controls_from(comp)})
    bad = deepcopy(comp.scenes); bad[0]["copy"]["headline"] = "x" * 200
    with pytest.raises(StudioConfigError) as exc:
        m9_studio.save_composition(comp, {"scenes": bad, "controls": m9_studio._controls_from(comp)})
    assert "limit is 92" in str(exc.value)
    bad = deepcopy(comp.scenes); bad[0]["copy"]["headline"] = ""
    with pytest.raises(StudioConfigError):
        m9_studio.save_composition(comp, {"scenes": bad, "controls": m9_studio._controls_from(comp)})


@pytest.mark.django_db
def test_explicit_refresh_diff_is_read_only_apply_preserves_manual_and_warns_stale(studio, bundle, snapshot):
    comp = m9_studio.create_composition("V01", "Refresh validation")
    scenes = deepcopy(comp.scenes)
    manual_claim = "Olympiacos manual claim: review me"
    scenes[0]["copy"]["subhead"] = manual_claim
    comp = m9_studio.save_composition(comp, {"scenes": scenes, "controls": m9_studio._controls_from(comp)})
    assert "subhead" in comp.scenes[0]["manual_fields"]
    before_scenes_json = json.dumps(comp.scenes, sort_keys=True)
    before_dataset = deepcopy(comp.dataset)
    before_rev = comp.revisions.count()
    # simulate a newer validated bundle changing the leading team's values
    mutated = deepcopy(bundle)
    target = next(t for t in mutated["teams"] if t["short"] == "Olympiacos")
    target["ppp"] = 1.200
    target["allowed_ppp"] = 1.060
    mutated["source"]["data_date"] = "21 Dec 2026"
    mutated["snapshot"]["created_at"] = "2026-12-21T09:00:00+00:00"
    studio["bundle"] = mutated
    diff = m9_studio.refresh_diff(comp)
    assert diff["changed"] and diff["snapshot_changed"] is True
    assert diff["dataset_diff"]["change_count"] >= 2
    assert any(ch["field"] == "scored" and ch["before"] != ch["after"] for ch in diff["dataset_diff"]["changes"])
    assert any(c["scene_id"] == comp.scenes[0]["id"] and c["field"] == "subhead" and c["manual"] for c in diff["copy_changes"])
    assert len(diff["stale_warnings"]) >= 1
    # diff is read-only (cancel leaves the composition exactly as it was)
    comp.refresh_from_db()
    assert json.dumps(comp.scenes, sort_keys=True) == before_scenes_json
    assert comp.dataset == before_dataset and comp.revisions.count() == before_rev
    # stale preview fingerprint rejected
    with pytest.raises(m9_studio.StudioError) as exc:
        m9_studio.apply_refresh(comp, "not-the-current-fingerprint")
    assert exc.value.code == "refresh_stale_preview"
    # apply
    result = m9_studio.apply_refresh(comp, diff["after_fingerprint"])
    comp.refresh_from_db()
    assert result["changed"] is True
    assert comp.claims_stale is True and len(comp.stale_warnings) >= 1
    assert comp.scenes[0]["copy"]["subhead"] == manual_claim  # manual edit preserved
    assert "manual claim" in comp.stale_warnings[0]["message"]
    assert comp.snapshot_meta["data_date"] == "21 Dec 2026"
    assert comp.dataset["rows"][0]["scored"] == 1.2 or any(r["scored"] == 1.2 for r in comp.dataset["rows"])
    # derived non-manual close takeaway updated to new numbers
    assert "1.200" in comp.scenes[2]["copy"]["takeaway"] and "1.060" in comp.scenes[2]["copy"]["takeaway"]
    kinds = [r.kind for r in comp.revisions.all()[:2]]
    assert kinds == ["data-refresh", "pre-refresh"]
    # second refresh with same data is a no-op
    diff2 = m9_studio.refresh_diff(comp)
    assert diff2["changed"] is False
    count_after = comp.revisions.count()
    result2 = m9_studio.apply_refresh(comp)
    assert result2["changed"] is False and comp.revisions.count() == count_after


@pytest.mark.django_db
def test_controls_change_auto_updates_derived_copy_without_marking_manual_and_preserves_real_manual_edits(studio, bundle):
    comp = m9_studio.create_composition("V04", "Fixture derived copy test")
    ds4 = m9_studio_data.build_dataset(bundle, "V04")
    first_home, first_away = ds4["fixtures"][0]["home"]["short"], ds4["fixtures"][0]["away"]["short"]
    second_fixture_id = str(ds4["fixtures"][1]["fixture"]["id"])
    second_home = ds4["fixtures"][1]["home"]["short"]
    second_away = ds4["fixtures"][1]["away"]["short"]
    assert first_home != second_home or first_away != second_away
    assert comp.scenes[0]["copy"]["headline"] == f"{first_home} vs {first_away}"
    controls = {**m9_studio._controls_from(comp), "fixture_id": second_fixture_id, "highlight_metric": "pace", "chart_type": "metric_focus"}
    # Simulate the UI preview round-trip before saving: preview must already reconcile derived copy.
    preview = m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": controls})
    assert preview["scenes"][0]["copy"]["headline"] == f"{second_home} vs {second_away}"
    assert preview["scenes"][0]["manual_fields"] == []
    assert preview["scenes"][2]["copy"]["takeaway"].startswith(f"{second_away} allows")
    assert f"{second_home} vs {second_away}" in preview["html"] and f"{first_home} vs {first_away}" not in preview["html"]
    # Save with the old client copy (no preview merge) must also update derived copy and not mark it manual.
    comp = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": controls})
    assert comp.scenes[0]["copy"]["headline"] == f"{second_home} vs {second_away}"
    assert comp.scenes[0]["manual_fields"] == [] and comp.scenes[2]["manual_fields"] == []
    assert comp.scenes[2]["copy"]["takeaway"].startswith(f"{second_away} allows")
    # Now manually edit only the close takeaway; changing the fixture back must keep that manual claim and update other copy.
    scenes = deepcopy(comp.scenes)
    custom_takeaway = "My custom takeaway claim — verify manually"
    scenes[2]["copy"]["takeaway"] = custom_takeaway
    comp = m9_studio.save_composition(comp, {"scenes": scenes, "controls": controls})
    assert comp.scenes[2]["manual_fields"] == ["takeaway"]
    controls_back = {**controls, "fixture_id": "auto", "chart_type": "head_to_head"}
    comp = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": controls_back})
    assert comp.scenes[0]["copy"]["headline"] == f"{first_home} vs {first_away}"
    assert comp.scenes[2]["copy"]["takeaway"] == custom_takeaway
    assert comp.scenes[2]["manual_fields"] == ["takeaway"]
    assert comp.scenes[0]["manual_fields"] == []


@pytest.mark.django_db
def test_tracked_ui_preview_merges_do_not_turn_intermediate_derived_copy_into_manual(studio, bundle):
    comp = m9_studio.create_composition("V03", "Tracked intermediate copy test")
    ds3 = m9_studio_data.build_dataset(bundle, "V03")
    step1_controls = {**m9_studio._controls_from(comp), "min_attempts": 40}
    # UI preview round-trip 1 (tracked) merges derived copy for top_n=8
    prev1 = m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": step1_controls, "track_manual_fields": True})
    merged_scenes = prev1["scenes"]
    assert "At least 40" in merged_scenes[1]["copy"]["subhead"]
    # UI preview round-trip 2 changes top_n to 6 without manual edits
    step2_controls = {**step1_controls, "top_n": 6}
    prev2 = m9_studio.preview_document(comp, {"scenes": merged_scenes, "controls": step2_controls, "track_manual_fields": True})
    assert prev2["scenes"][1]["manual_fields"] == [] and prev2["scenes"][2]["manual_fields"] == []
    assert "top 6 of" in prev2["scenes"][1]["copy"]["subhead"].lower() and "top 6 of" in prev2["scenes"][2]["copy"]["subhead"].lower()
    # Save the merged draft as the UI does -> only genuine manual edits are manual
    merged_scenes[1]["copy"]["headline"] = "My manual shooting title"
    merged_scenes[1]["manual_fields"] = ["headline"]
    comp = m9_studio.save_composition(comp, {"scenes": merged_scenes, "controls": step2_controls, "track_manual_fields": True})
    assert comp.scenes[1]["manual_fields"] == ["headline"] and comp.scenes[2]["manual_fields"] == []
    assert comp.scenes[1]["copy"]["headline"] == "My manual shooting title"
    assert "top 6 of" in comp.scenes[1]["copy"]["subhead"]
    # V06 fixture then window requires recomputing the window average copy, not marking it manual
    comp6 = m9_studio.create_composition("V06", "Tracked V06 window test")
    ds6 = m9_studio_data.build_dataset(bundle, "V06")
    second_id = str(ds6["fixtures"][1]["fixture"]["id"])
    c1 = {**m9_studio._controls_from(comp6), "fixture_id": second_id}
    p1 = m9_studio.preview_document(comp6, {"scenes": comp6.scenes, "controls": c1, "track_manual_fields": True})
    c2 = {**c1, "window": 4}
    p2 = m9_studio.preview_document(comp6, {"scenes": p1["scenes"], "controls": c2, "track_manual_fields": True})
    assert p2["scenes"][0]["manual_fields"] == [] and p2["scenes"][2]["manual_fields"] == []
    assert "last four games" in p2["scenes"][0]["copy"]["subhead"].lower()
    assert "last 4 completed games" in p2["scenes"][1]["copy"]["subhead"].lower()


@pytest.mark.django_db
def test_refresh_blocks_when_current_selection_disappears_from_new_data(studio, bundle, snapshot):
    comp = m9_studio.create_composition("V02", "Refresh selection guard")
    # choose highlighted player explicitly
    pid = comp.dataset["players"][0]["id"]
    controls = {**m9_studio._controls_from(comp), "highlight_player_id": pid}
    comp = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": controls})
    mutated = deepcopy(bundle)
    player = next(p for p in mutated["players"] if str(p["id"]) == str(pid))
    player["qualified"] = False
    studio["bundle"] = mutated
    with pytest.raises(StudioDataError) as exc:
        m9_studio.refresh_diff(comp)
    assert "Refresh preview cannot keep the current selection" in str(exc.value)
    assert "Change the affected selection before refreshing, or cancel." in str(exc.value)


# ---------------------------------------------------------------------------
# API endpoints + CSRF + renderer errors + MP4 validation
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_api_lifecycle_csrf_preview_errors_and_download_guards(studio, bundle, snapshot):
    c = Client()
    r = c.get("/studio-api/v1/m9/studio/templates/")
    assert r.status_code == 200 and len(r.json()["templates"]) == 6
    assert r.json()["approved_gallery_url"].endswith("gallery.html")
    r = c.post("/studio-api/v1/m9/studio/compositions/", data=json.dumps({"template_key": "V03", "name": "API V03"}), content_type="application/json")
    assert r.status_code == 201
    comp = r.json()["composition"]; cid = comp["id"]
    # detail
    r = c.get(f"/studio-api/v1/m9/studio/compositions/{cid}/")
    assert r.status_code == 200 and r.json()["composition"]["id"] == cid
    # preview ok, and same html through document endpoint
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/preview/", data=json.dumps({"scenes": comp["scenes"], "controls": comp["controls"]}), content_type="application/json")
    assert r.status_code == 200 and r.json()["ok"] and "window.M9_COMPOSITION" in r.json()["html"]
    doc = c.get(f"/studio-api/v1/m9/studio/compositions/{cid}/document/")
    assert doc.status_code == 200 and doc["Content-Type"].startswith("text/html")
    # preview invalid control / insufficient pool exact errors
    bad_controls = {**comp["controls"], "min_attempts": 120, "top_n": 10}
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/preview/", data=json.dumps({"scenes": comp["scenes"], "controls": bad_controls}), content_type="application/json")
    assert r.status_code == 422
    err = r.json(); assert err["code"] == "insufficient_data" and "Lower the attempts threshold" in err["error"]
    # save invalid rejected
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/save/", data=json.dumps({"scenes": comp["scenes"], "controls": bad_controls}), content_type="application/json")
    assert r.status_code == 422 and r.json()["code"] == "insufficient_data"
    # autosave valid persists revision
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/autosave/", data=json.dumps({"scenes": comp["scenes"], "controls": {**comp["controls"], "top_n": 7}}), content_type="application/json")
    assert r.status_code == 200 and r.json()["autosaved"] is True
    assert r.json()["composition"]["controls"]["top_n"] == 7
    assert r.json()["composition"]["revisions"][0]["kind"] == "autosave"
    # revisions + refresh diff + rename + duplicate
    r = c.get(f"/studio-api/v1/m9/studio/compositions/{cid}/revisions/")
    assert r.status_code == 200 and len(r.json()["results"]) >= 2
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/refresh/diff/", data="{}", content_type="application/json")
    assert r.status_code == 200 and r.json()["changed"] is False
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/rename/", data=json.dumps({"name": "API V03 renamed"}), content_type="application/json")
    assert r.status_code == 200 and r.json()["composition"]["name"] == "API V03 renamed"
    r = c.post(f"/studio-api/v1/m9/studio/compositions/{cid}/duplicate/", data="{}", content_type="application/json")
    assert r.status_code == 201 and r.json()["composition"]["id"] != cid
    # incomplete/failed render cannot be downloaded
    row = VideoRenderVersion.objects.create(composition_id=cid, sequence_id="test-failed", status="failed", error="simulated", stage="Failed")
    r = c.get(f"/studio-api/v1/m9/studio/compositions/{cid}/renders/{row.id}/download/")
    assert r.status_code == 409 and r.json()["code"] == "render_not_completed"
    r = c.get(f"/studio-api/v1/m9/studio/compositions/{cid}/renders/{row.id}/")
    assert r.status_code == 200 and r.json()["render"]["status"] == "failed"
    # CSRF enforced on POST
    csrf_client = Client(enforce_csrf_checks=True)
    r = csrf_client.post("/studio-api/v1/m9/studio/compositions/", data=json.dumps({"template_key": "V01"}), content_type="application/json")
    assert r.status_code == 403
    csrf_client.get("/video")
    token = csrf_client.cookies.get("csrftoken").value
    r = csrf_client.post("/studio-api/v1/m9/studio/compositions/", data=json.dumps({"template_key": "V01", "name": "CSRF ok"}), content_type="application/json", HTTP_X_CSRFTOKEN=token)
    assert r.status_code == 201


@pytest.mark.django_db(transaction=True)
def test_render_worker_failure_is_actionable_bounded_and_releases_lock(studio, bundle, snapshot, monkeypatch, tmp_path):
    comp = m9_studio.create_composition("V01", "Renderer failure test")
    monkeypatch.setattr(m9_studio, "settings", SimpleNamespace(DATA_ROOT=tmp_path))
    def boom(*args, **kwargs):
        raise m9_engine.M9RenderError("FFmpeg failed for test.mp4 (exit 1): simulated encoder failure. Check that FFmpeg supports libx264 and retry.")
    monkeypatch.setattr(m9_engine, "render_composition", boom)
    # concurrent render is rejected while lock is held
    assert m9_studio.RENDER_LOCK.acquire(blocking=False)
    try:
        with pytest.raises(m9_studio.RenderConflictError) as exc:
            m9_studio.create_render(comp)
        assert "one video at a time" in str(exc.value)
    finally:
        m9_studio.RENDER_LOCK.release()
    row = m9_studio.create_render(comp)
    assert row.status == "rendering" and row.mp4_path
    deadline = time.time() + 15
    while time.time() < deadline:
        row.refresh_from_db()
        if row.status != "rendering":
            break
        time.sleep(0.15)
    assert row.status == "failed", row.status
    assert "simulated encoder failure" in row.error and "libx264" in row.error
    assert row.stage == "Failed" and row.progress == 0
    assert not m9_studio.RENDER_LOCK.locked()
    out_dir = Path(row.output_dir)
    assert out_dir.exists() and str(out_dir).startswith(str(tmp_path))
    assert (out_dir / "error.txt").exists() and "simulated encoder failure" in (out_dir / "error.txt").read_text(encoding="utf-8")
    # a second failure can start after the first releases the bounded lock
    row2 = m9_studio.create_render(comp)
    assert row2.id != row.id and row2.output_dir != row.output_dir
    deadline = time.time() + 15
    while time.time() < deadline:
        row2.refresh_from_db()
        if row2.status != "rendering":
            break
        time.sleep(0.15)
    assert row2.status == "failed" and not m9_studio.RENDER_LOCK.locked()


def test_tiny_composition_document_render_and_validation(tmp_path):
    """Shared composition renderer produces valid 1080x1920 30fps H.264/yuv420p/faststart MP4."""
    from analytics.services import m9_studio_scenes
    meta = {
        "fps": 30, "width": 1080, "height": 1920, "total_frames": 8, "duration": 8 / 30, "template": "TEST", "series": "wednesday", "title": "Tiny composition",
        "scenes": [{"id": "s1", "label": "Tiny", "kind": "text", "start_frame": 0, "end_frame": 8, "frames": 8, "duration": 8 / 30, "easing": "ease-out-cubic", "transition": "cut", "transition_duration": 0.0, "exit": "cut", "exit_duration": 0.0}],
        "scene_info": {},
    }
    doc = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:1080px;height:1920px;background:#0B1120;overflow:hidden}
.m9c-root{position:relative;width:1080px;height:1920px;overflow:hidden}
.m9c-scene{position:absolute;inset:0;display:none}.m9c-scene.m9c-active{display:block}
.m9-safe{position:absolute;left:72px;top:180px;width:868px;height:1420px;color:#F8FAFC;font:60px sans-serif}
</style></head><body><div class="m9c-root" id="m9c-root"><section class="m9c-scene" data-scene-id="s1"><div class="m9-safe" id="m9-safe"><div data-anim="fade-up" data-start="0" data-dur="0.1">Tiny M9.4 composition</div></div></section></div>
<script>window.M9_COMPOSITION = """ + json.dumps(meta) + """;</script><script>""" + m9_studio_scenes.composition_runtime_js() + """</script></body></html>"""
    mp4 = tmp_path / "tiny_composition.mp4"
    result = m9_engine.render_composition(doc, meta, mp4, progress=None, frame_format="jpeg", jpeg_quality=96)
    assert result["frames"] == 8 and result["duration"] == pytest.approx(8 / 30, abs=1e-6)
    assert result["preflight"]["issue_count"] == 0 and mp4.exists() and mp4.stat().st_size > 500
    validation = m9_studio.validate_rendered_video(mp4, meta, tmp_path, "/studio-exports/m9/studio/tiny/tiny_composition.mp4")
    assert validation["ok"], validation["errors"]
    assert all(validation["checks"].values())
    assert validation["faststart"]["ok"] and validation["decode"]["ok"] and validation["duration_within_one_frame"]
    assert set(validation["sampled_frames"]) == {"start", "mid", "end"}
    assert validation["ffprobe"]["codec_name"] == "h264" and validation["ffprobe"]["pix_fmt"] == "yuv420p"
    assert validation["ffprobe"]["r_frame_rate"] == "30/1" and validation["ffprobe"]["audio_streams"] == 0
    assert validation["ffprobe"]["nb_read_frames"] == 8
