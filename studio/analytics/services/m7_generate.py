"""M7 Phase 13: on-demand Wednesday Stat Drop and Sunday Matchup Watch draft generation.

Both workflows are strictly local and user-initiated. They reuse the validated
frozen snapshot, existing M4 evidence/ranking, M5.1 editorial builders, M6
deterministic copy/validation and M6 exports. Nothing is published or scheduled.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from analytics.models import DataSnapshot, SyncRun
from analytics.services import (
    m3,
    m4_discovery,
    m4_ideas,
    m5_editorial,
    m5_matchups,
    m5_projects,
    m5_render,
    m6_copy,
)
from content.models import ContentIdea, GenerationJob, IdeaActivity, Project

TZ = ZoneInfo("Europe/Athens")
WEDNESDAY_SERIES = "wednesday"
SUNDAY_SERIES = "sunday"
WEDNESDAY_IDEA_COUNT = 60
SUNDAY_IDEA_COUNT = 30
SUPPRESSION_DAYS = 28
RECENT_UNSCHEDULED_DAYS = 14
STAGE_DELAY = 0.04
SUNDAY_SITUATIONAL_TYPES = {
    "scatter", "paired_bar", "stacked_share", "rolling_lines", "line_series",
    "record_table", "split_bars", "quadrant", "radar", "range_bar", "small_multiple",
    "category_combo", "profile_card", "ranked_bar",
}


class M7Error(RuntimeError):
    def __init__(self, message: str, status: int = 422, **extra):
        super().__init__(message)
        self.status = status
        self.extra = extra


class M7Cancelled(M7Error):
    def __init__(self, message: str = "Generation cancelled."):
        super().__init__(message, status=409)


# ---------------------------------------------------------------------------
# Data status / validated local snapshot reuse
# ---------------------------------------------------------------------------

def _today(today: date | None = None) -> date:
    return today or datetime.now(TZ).date()


def _parse_iso_datetime(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=TZ)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=TZ)


def load_validated_bundle(*, refresh: bool = False) -> tuple[dict, str, list[str]]:
    """Return (bundle, mode, warnings). Refresh is local-only and never mutates snapshots."""
    warnings: list[str] = []
    if not refresh:
        try:
            return m3.get_current_bundle(), "reused_validated", warnings
        except Exception as exc:  # noqa: BLE001
            raise M7Error(f"Validated snapshot unavailable: {exc}", status=503) from exc
    previous = None
    try:
        previous = m3.get_current_bundle()
    except Exception:  # noqa: BLE001
        previous = None
    try:
        cache.clear()
        bundle = m3.get_current_bundle()
        warnings.append("Re-validated the local frozen snapshot from the current data layer; no external data or snapshot was changed.")
        return bundle, "refreshed_local", warnings
    except Exception as exc:  # noqa: BLE001
        if previous is not None:
            warnings.append(
                f"Refresh failed ({exc}). Reused the previous validated snapshot; existing data was not changed."
            )
            return previous, "offline_fallback", warnings
        raise M7Error(f"Refresh failed and no previous validated snapshot is available: {exc}", status=503) from exc


def data_status(bundle: dict, mode: str = "reused_validated", extra_warnings: list[str] | None = None) -> dict:
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    source = bundle.get("source") or {}
    snap_payload = bundle.get("snapshot") or {}
    created = _parse_iso_datetime(snap_payload.get("created_at") or (snapshot.created_at if snapshot else None))
    age_hours = None
    if created:
        age_hours = round(max(0.0, (timezone.now() - created).total_seconds() / 3600), 2)
    warnings: list[str] = list(extra_warnings or [])
    if age_hours is not None and age_hours > 24:
        warnings.append(f"Validated snapshot is {age_hours:.1f} hours old. Review currency of current-season claims before publishing.")
    if not snapshot:
        warnings.append("No current DataSnapshot row was found; using the local frozen bundle.")
    quality_issues = (snapshot.quality or {}).get("issues") if snapshot else (snap_payload.get("quality") or {}).get("issues")
    if quality_issues:
        warnings.append(f"Data quality: {len(quality_issues)} recorded issue(s).")
    last_run = SyncRun.objects.first()
    if last_run and last_run.status not in ("success", "completed", "never"):
        warnings.append(
            f"Last sync status is {last_run.status}; the local validated snapshot remains the fallback. No automatic external refresh was made."
        )
    if mode == "offline_fallback":
        warnings.append("Offline fallback active: previous validated local snapshot reused.")
    if not warnings:
        warnings.append("No blocking data warnings; validated local snapshot is in use.")
    return {
        "mode": mode,
        "label": {
            "reused_validated": "Reused validated local snapshot",
            "refreshed_local": "Re-validated local snapshot",
            "offline_fallback": "Offline fallback · previous validated snapshot",
        }.get(mode, mode.replace("_", " ").title()),
        "external_calls": 0,
        "offline_fallback": mode == "offline_fallback",
        "snapshot_id": snap_payload.get("id") or (snapshot.id if snapshot else None),
        "snapshot_created_at": created.isoformat() if created else None,
        "age_hours": age_hours,
        "source": {
            "label": source.get("label") or "Catch & Stats",
            "data_date": source.get("data_date") or "Date TBC",
            "season_label": source.get("season_label") or "",
            "snapshot_id": source.get("snapshot_id") or (snapshot.id if snapshot else None),
        },
        "season": bundle.get("season") or {},
        "quality_issues": len(quality_issues or []),
        "warnings": list(dict.fromkeys(warnings)),
        "last_run": {
            "status": last_run.status if last_run else "never",
            "message": last_run.message if last_run else "",
        },
        "live_sync": {
            "path": "/data",
            "action": "Sync data",
            "label": "Data Manager · Live sync",
            "description": "Refresh validated data only re-validates the local frozen snapshot with zero external calls. Live sync is the separate explicit Data Manager action: open Data Manager and use Sync data.",
        },
        "policy": "Local revalidation only; no publishing, external scheduling or automatic snapshot mutation. Live public sync is the separate explicit Data Manager action.",
    }


# ---------------------------------------------------------------------------
# Wednesday candidates
# ---------------------------------------------------------------------------

def next_wednesday(today: date | None = None) -> date:
    current = _today(today)
    return current + timedelta(days=(2 - current.weekday()) % 7)


def _target_wednesday(value, today: date | None = None) -> date:
    if value:
        try:
            parsed = date.fromisoformat(str(value)[:10])
        except ValueError as exc:
            raise M7Error("target_date must be YYYY-MM-DD.", status=400) from exc
        if parsed.weekday() != 2:
            raise M7Error("Wednesday target date must be a Wednesday (Europe/Athens).", status=422)
        return parsed
    return next_wednesday(today)


def _team_map(bundle: dict) -> dict[int, dict]:
    return {int(team["id"]): team for team in bundle.get("teams") or [] if team.get("id") is not None}


def _idea_subject(row: dict, bundle: dict) -> dict:
    spec = m4_ideas.get_spec(int(row["id"]))
    teams = _team_map(bundle)
    config = row.get("config") or {}
    headline = str(row.get("headline") or "")
    findings = row.get("findings") or []
    title_text = str(row.get("title") or spec.get("title") or "")
    if spec.get("entity_type") == "team":
        sources = [headline, str(row.get("subtitle") or ""), " ".join(str(x) for x in findings[:2]), title_text]
        team_list = [team for team in bundle.get("teams") or [] if team.get("short") or team.get("name")]
        for source in sources:
            if not source:
                continue
            matches = []
            for team in team_list:
                for token in (team.get("short"), team.get("name")):
                    if token and str(token) in source:
                        matches.append((source.find(str(token)), -len(str(token)), team))
                        break
            if matches:
                matches.sort(key=lambda item: (item[0], item[1]))
                team = matches[0][2]
                name = team.get("short") or team.get("name")
                return {"type": "team", "name": name, "key": f"team:{str(name).lower()}"}
        for raw in config.get("highlight_team_ids") or []:
            try:
                team = teams.get(int(raw))
            except (TypeError, ValueError):
                team = None
            if team:
                name = team.get("short") or team.get("name")
                return {"type": "team", "name": name, "key": f"team:{str(name).lower()}"}
    if spec.get("entity_type") == "player":
        players = [p for p in bundle.get("players") or [] if p.get("name") or p.get("last")]
        sources = [headline, str(row.get("subtitle") or ""), " ".join(str(x) for x in findings[:4]), title_text]
        haystack = " ".join(sources).lower()
        for source in sources:
            if not source:
                continue
            full_matches = [
                player for player in players
                if player.get("name") and str(player.get("name")) in source
            ]
            if full_matches:
                player = sorted(full_matches, key=lambda item: len(str(item.get("name"))), reverse=True)[0]
                name = player.get("name") or player.get("last")
                return {"type": "player", "name": name, "key": f"player:{str(name).lower()}"}
            last_matches = [
                player for player in players
                if player.get("last") and len(str(player.get("last"))) >= 4 and str(player.get("last")) in source
            ]
            if last_matches:
                team_matches = [
                    player for player in last_matches
                    if player.get("team_short") and str(player.get("team_short")).lower() in haystack
                ]
                if len(team_matches) == 1:
                    last_matches = team_matches
                elif team_matches:
                    last_matches = sorted(team_matches, key=lambda item: len(str(item.get("name") or "")), reverse=True)
                else:
                    last_matches = sorted(last_matches, key=lambda item: len(str(item.get("name") or "")), reverse=True)
                player = last_matches[0]
                name = player.get("name") or player.get("last")
                return {"type": "player", "name": name, "key": f"player:{str(name).lower()}"}
        for raw in config.get("highlight_player_ids") or []:
            try:
                player = next((p for p in players if int(p.get("id")) == int(raw)), None)
            except (TypeError, ValueError):
                player = None
            if player:
                name = player.get("name") or player.get("last")
                return {"type": "player", "name": name, "key": f"player:{str(name).lower()}"}
    title = row.get("title") or spec.get("title") or f"Idea {row.get('id')}"
    return {"type": "topic", "name": title, "key": f"topic:{str(title).lower()}"}


def _project_idea_ids(project: Project) -> set[int]:
    ids: set[int] = set()
    key = str(project.template_key or "")
    if key.startswith("idea:"):
        try:
            ids.add(int(key.split(":", 1)[1]))
        except (TypeError, ValueError):
            pass
    for slide in project.slides or []:
        if not isinstance(slide, dict):
            continue
        slide_key = str(slide.get("template_key") or "")
        if slide_key.startswith("idea:"):
            try:
                ids.add(int(slide_key.split(":", 1)[1]))
            except (TypeError, ValueError):
                pass
    return ids


def _project_primary_subject_keys(project: Project, bundle: dict) -> set[str]:
    """Teams/players explicitly named in the project's headline/subtitle context (not chart findings)."""
    texts = [project.name, project.headline, project.subtitle]
    evidence = project.evidence if isinstance(project.evidence, dict) else {}
    texts.extend([evidence.get("headline"), evidence.get("subtitle")])
    cover = next((slide for slide in (project.slides or []) if slide.get("kind") == "cover"), None) or {}
    texts.extend([cover.get("headline"), cover.get("subtitle")])
    text = " ".join(str(value or "") for value in texts)
    if not text.strip():
        return set()
    keys: set[str] = set()
    for team in bundle.get("teams") or []:
        for token in (team.get("short"), team.get("name")):
            if token and len(str(token)) >= 3 and str(token) in text:
                keys.add(f"team:{str(token).lower()}")
                break
    for player in bundle.get("players") or []:
        for token in (player.get("name"), player.get("last")):
            if token and len(str(token)) >= 4 and str(token) in text:
                keys.add(f"player:{str(token).lower()}")
                break
    return keys


def _project_repeat_suppression(target: date, today: date, bundle: dict | None = None) -> dict:
    """Recent repeat suppression from existing projects and calendar history."""
    rows = list(
        Project.objects.filter(series=WEDNESDAY_SERIES)
        .exclude(status="archived")
        .defer("data_bundle")
        .order_by("-updated_at")
    )
    idea_map: dict[int, list[dict]] = {}
    subject_map: dict[str, list[dict]] = {}
    for project in rows:
        planned = project.planned_date
        probe = _parse_iso_datetime(project.updated_at) or timezone.now()
        planned_match = bool(planned and abs((planned - target).days) <= SUPPRESSION_DAYS)
        recent_match = bool(
            not planned and abs((_today(today) - probe.astimezone(TZ).date()).days) <= RECENT_UNSCHEDULED_DAYS
        )
        if not (planned_match or recent_match):
            continue
        reason = (
            f"planned {planned.isoformat()} within 4 weeks"
            if planned_match else
            f"recent unscheduled project updated {probe.astimezone(TZ).date().isoformat()}"
        )
        info = {
            "project_id": project.id,
            "project_name": project.name,
            "planned_date": planned.isoformat() if planned else None,
            "reason": reason,
        }
        for idea_id in _project_idea_ids(project):
            idea_map.setdefault(idea_id, []).append(info)
        if bundle:
            for key in _project_primary_subject_keys(project, bundle):
                subject_map.setdefault(key, []).append(info)
    return {"ideas": idea_map, "subjects": subject_map}


def _trim_evidence_fields(row: dict) -> dict:
    return {
        "headline": row.get("headline") or row.get("title") or "",
        "subtitle": row.get("subtitle") or "",
        "findings": clean_public_findings(row.get("findings") or []),
        "sample_text": row.get("sample_text") or "",
        "units": row.get("units") or "",
        "warnings": row.get("warnings") or [],
    }


def clean_public_findings(findings: list) -> list[str]:
    cleaned = []
    for item in findings or []:
        text = str(item or "").strip()
        if not text:
            continue
        lowered = text.lower()
        if "reveal control" in lowered or "default preview hides" in lowered:
            continue
        cleaned.append(text)
    return cleaned


def _partial_warning(spec: dict, row: dict) -> str:
    if row.get("status") == "partial" or spec.get("data_status") == "partial":
        return spec.get("status_note") or row.get("status_note") or (row.get("warnings") or ["Partial data coverage."])[0]
    return ""


def wednesday_candidates(
    bundle: dict,
    *,
    target_date=None,
    today: date | None = None,
    data_mode: str = "reused_validated",
    data_warnings: list[str] | None = None,
    rows_override: list[dict] | None = None,
) -> dict:
    from analytics import m4_api

    try:
        m4_api._ensure_registry_rows()
    except Exception:  # noqa: BLE001
        pass
    current = _today(today)
    target = _target_wednesday(target_date, current)
    specs = [s for s in m4_ideas.all_specs() if s.get("series") == WEDNESDAY_SERIES and not s.get("is_custom")]
    rows = rows_override if rows_override is not None else m4_ideas.matrix_rows(bundle)
    wednesday_rows = [row for row in rows if row.get("series") == WEDNESDAY_SERIES and not row.get("is_custom")]
    activities = m4_discovery._activities_for(wednesday_rows)
    project_suppression = _project_repeat_suppression(target, current, bundle)
    evaluated: list[dict] = []
    blocked: list[dict] = []
    partials: list[dict] = []
    suppressed: list[dict] = []
    partial_total = 0
    for row in wednesday_rows:
        spec = m4_ideas.get_spec(int(row["id"]))
        subject = _idea_subject(row, bundle)
        if not row.get("available"):
            reason = row.get("reason") or spec.get("blocked_reason") or "Insufficient evidence for this snapshot."
            status = row.get("status") or spec.get("data_status") or "blocked_missing_data"
            blocked.append({
                "id": row["id"],
                "title": spec.get("title") or row.get("title"),
                "status": status,
                "status_label": "Blocked" if str(status).startswith("blocked") else "Unavailable",
                "reason": reason,
                "subject": subject,
            })
            continue
        row_activities = activities.get(row.get("db_id") or 0, [])
        components, total, explanations, summary, suppression = m4_discovery._score_row(row, bundle, row_activities)
        suppression_reason = ""
        if suppression:
            suppression_reason = f"Discovery history suppresses this idea ({suppression}). {summary}"
        else:
            idea_hits = project_suppression["ideas"].get(int(row["id"])) or []
            subject_hits = project_suppression["subjects"].get(subject["key"]) or []
            if idea_hits:
                hit = idea_hits[0]
                suppression_reason = (
                    f"Recent repeat suppressed: idea already used by project #{hit['project_id']} "
                    f"({hit['project_name']}, {hit['reason']})."
                )
            elif subject_hits:
                hit = subject_hits[0]
                suppression_reason = (
                    f"Recent repeat suppressed: subject {subject['name']} already scheduled/created in project "
                    f"#{hit['project_id']} ({hit['project_name']}, {hit['reason']})."
                )
        partial_reason = _partial_warning(spec, row)
        if partial_reason:
            partial_total += 1
            partials.append({
                "id": row["id"], "title": spec.get("title") or row.get("title"), "status": "partial",
                "warning": partial_reason, "subject": subject,
            })
        entry = {
            "id": row["id"],
            "idea_id": row["id"],
            "db_id": row.get("db_id"),
            "title": spec.get("title") or row.get("title"),
            "series": WEDNESDAY_SERIES,
            "available": True,
            "metric": spec.get("metric") or row.get("metric"),
            "chart_type": row.get("chart_type"),
            "chart_name": row.get("chart_name"),
            "entity_type": row.get("entity_type"),
            "status": "partial" if partial_reason else "available",
            "partial": bool(partial_reason),
            "partial_warning": partial_reason,
            "subject": subject,
            "scores": components,
            "weights": m4_discovery.WEIGHTS,
            "total": total,
            "explanations": explanations,
            "summary": summary,
            "suppressed": bool(suppression_reason),
            "suppression_reason": suppression_reason,
            "open_url": f"/ideas/{row['id']}",
            "_row": row,
            "_config": row.get("config") or {},
            "_spec": spec,
        }
        if suppression_reason:
            compact = {k: v for k, v in entry.items() if not k.startswith("_")}
            suppressed.append(compact)
            continue
        evaluated.append(entry)
    evaluated.sort(key=lambda item: (item["total"], -item["id"]), reverse=True)

    # Diverse top five: distinct subjects, at most two per chart type first, then relax chart cap.
    chosen: list[dict] = []
    used_subjects: set[str] = set()
    chart_counts: dict[str, int] = {}
    for candidate in evaluated:
        subject_key = candidate["subject"]["key"]
        chart_type = str(candidate.get("chart_type") or "")
        if subject_key in used_subjects or chart_counts.get(chart_type, 0) >= 2:
            continue
        chosen.append(candidate)
        used_subjects.add(subject_key)
        chart_counts[chart_type] = chart_counts.get(chart_type, 0) + 1
        if len(chosen) >= 5:
            break
    if len(chosen) < 5:
        for candidate in evaluated:
            if candidate in chosen:
                continue
            subject_key = candidate["subject"]["key"]
            if subject_key in used_subjects:
                continue
            chosen.append(candidate)
            used_subjects.add(subject_key)
            if len(chosen) >= 5:
                break

    for rank, candidate in enumerate(chosen, start=1):
        row = candidate["_row"]
        spec = candidate["_spec"]
        config = m4_ideas.normalize_config(int(candidate["id"]), bundle, candidate["_config"])
        try:
            evidence = m4_ideas.build_evidence(int(candidate["id"]), bundle, config)
        except Exception as exc:  # noqa: BLE001
            evidence = _blocked_evidence(spec, f"Preview calculation error: {exc}")
        public = m3.public_evidence(evidence) if evidence else {}
        preview_html = ""
        try:
            preview_html = m3.render_evidence_html(
                evidence,
                evidence.get("headline") or candidate["title"],
                evidence.get("subtitle") or "",
            )
        except Exception:  # noqa: BLE001
            preview_html = ""
        fields = _trim_evidence_fields(public)
        filters = ((public.get("filters") or {}).get("items") or []) if isinstance(public.get("filters"), dict) else []
        source = public.get("source") or (bundle.get("source") or {})
        top_driver = max(candidate["scores"], key=lambda key: candidate["scores"][key] * m4_discovery.WEIGHTS[key])
        reason = (
            f"Rank #{rank} · score {candidate['total']} · top driver: {top_driver.replace('_', ' ')} "
            f"({candidate['scores'][top_driver]}/100). Distinct subject: {candidate['subject']['name']}."
        )
        if candidate["partial"]:
            reason += f" Partial data: {candidate['partial_warning']}"
        candidate.update({
            "rank": rank,
            "headline": fields["headline"],
            "subtitle": fields["subtitle"],
            "key_figures": fields["findings"][:3],
            "findings": fields["findings"],
            "sample": fields["sample_text"],
            "sample_text": fields["sample_text"],
            "units": fields["units"],
            "warnings": fields["warnings"],
            "filters": filters,
            "source": source,
            "source_attribution": (
                f"Source: {source.get('label') or 'Catch & Stats'} · {source.get('data_date') or 'Date TBC'}"
                + (f" · {source.get('season_label')}" if source.get("season_label") else "")
                + " · completed games only"
            ),
            "config": config,
            "selected_fixture": public.get("selected_fixture") or row.get("selected_fixture"),
            "preview_html": preview_html,
            "preview_url": "/studio-api/v1/m7/preview/",
            "reason": reason,
        })
        for private in ("_row", "_config", "_spec"):
            candidate.pop(private, None)

    return {
        "ok": True,
        "series": WEDNESDAY_SERIES,
        "target_date": target.isoformat(),
        "target_date_label": target.strftime("%A %d %b %Y"),
        "timezone": "Europe/Athens",
        "data_status": data_status(bundle, data_mode, data_warnings),
        "weights": m4_discovery.WEIGHTS,
        "counts": {
            "registered": len(specs),
            "evaluated": len(wednesday_rows),
            "available": sum(1 for row in wednesday_rows if row.get("available") and (row.get("status") or "") != "partial"),
            "partial": partial_total,
            "blocked": len(blocked),
            "suppressed": len(suppressed),
            "eligible": len(evaluated),
            "returned": len(chosen),
        },
        "candidates": chosen,
        "blocked": blocked,
        "partial": partials,
        "suppressed": suppressed[:20],
        "notes": [
            "All 60 Wednesday ideas are evaluated against the selected validated snapshot.",
            "Blocked/insufficient ideas are excluded and listed with their reasons.",
            "Partial-data ideas are labeled clearly and keep their source warnings.",
            "Recent repeats are suppressed from discovery activity and projects/calendar history within four weeks.",
            "Up to five distinct subjects are returned; fewer are returned honestly when fewer qualify.",
        ],
    }


def _blocked_evidence(spec: dict, reason: str) -> dict:
    return {
        "template_key": f"idea:{spec['id']}",
        "template_name": spec.get("title") or "Idea",
        "series": spec.get("series") or WEDNESDAY_SERIES,
        "issue": "STAT DROP",
        "kicker": "IDEA",
        "available": False,
        "headline": spec.get("title") or "Idea",
        "subtitle": reason,
        "source": {},
        "filters": {"items": [], "summary": ""},
        "sample": "",
        "sample_text": "",
        "units": spec.get("metric") or "",
        "qualifications": [],
        "warnings": [reason],
        "findings": [reason],
        "body_data": {"chart_type": spec.get("chart_type"), "chart_name": spec.get("chart_name")},
        "config": {},
        "resolved": {},
        "unavailable_message": reason,
        "status": "blocked_missing_data",
    }


# ---------------------------------------------------------------------------
# Preview endpoint helper
# ---------------------------------------------------------------------------

def preview_concept(bundle: dict, idea_id: int, config: dict | None = None) -> dict:
    try:
        spec = m4_ideas.get_spec(int(idea_id))
    except Exception as exc:  # noqa: BLE001
        raise M7Error(f"Unknown idea: {idea_id}", status=404) from exc
    if spec.get("data_status", "").startswith("blocked"):
        reason = spec.get("blocked_reason") or "Blocked idea."
        return {
            "ok": True,
            "idea_id": spec["id"],
            "series": spec["series"],
            "title": spec.get("title"),
            "available": False,
            "status": spec.get("data_status"),
            "reason": reason,
            "html": "",
            "headline": spec.get("title"),
            "subtitle": reason,
            "findings": [],
            "sample_text": "",
            "units": spec.get("metric") or "",
            "filters": [],
            "source": bundle.get("source") or {},
            "warnings": [reason],
            "config": {},
        }
    normalized = m4_ideas.normalize_config(int(idea_id), bundle, config or {})
    if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
        normalized = {**normalized, "reveal_answer": False}
    evidence = m4_ideas.build_evidence(int(idea_id), bundle, normalized)
    if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
        evidence, _answer = m5_render.strip_quiz_answer(evidence)
        evidence = copy.deepcopy(evidence)
        findings = clean_public_findings(evidence.get("findings") or [])
        if spec.get("chart_type") == "quiz_reveal":
            findings = findings[:2] + ["Two players. Two teams. Name them."]
        evidence["findings"] = findings
        if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
            evidence["headline"] = evidence.get("headline") or spec.get("title")
        public = m3.public_evidence(evidence)
        public["findings"] = findings
        html = m3.render_evidence_html(evidence, evidence.get("headline"), evidence.get("subtitle"))
        # Defensive quiz leak check: a preview must never expose the hidden answer.
        answer = str(m5_render.answer_from_evidence(
            m4_ideas.build_evidence(int(idea_id), bundle, normalized)
        ) or "")
        answer_plain = re.sub(r"\([^)]*\)", " ", m5_render._plain(answer))
        tokens = [t for t in re.split(r"[\s,;:.!?()–—-]+", answer_plain) if len(t) >= 3]
        if tokens:
            for token in tokens:
                if token.lower() in {"the", "and", "basketball", "club", "team", "bc"}:
                    continue
                if str(token).lower() in m5_render._plain(html).lower():
                    html = ""
                    break
    else:
        public = m3.public_evidence(evidence)
        html = m3.render_evidence_html(evidence, evidence.get("headline"), evidence.get("subtitle"))
    filters = ((public.get("filters") or {}).get("items") or []) if isinstance(public.get("filters"), dict) else []
    return {
        "ok": True,
        "idea_id": spec["id"],
        "series": spec["series"],
        "title": spec.get("title"),
        "chart_type": spec.get("chart_type"),
        "entity_type": spec.get("entity_type"),
        "available": bool(evidence.get("available")),
        "status": evidence.get("status") or spec.get("data_status"),
        "reason": evidence.get("unavailable_message") or "",
        "html": html,
        "headline": evidence.get("headline") or spec.get("title"),
        "subtitle": evidence.get("subtitle") or "",
        "findings": clean_public_findings(public.get("findings") or []),
        "sample_text": public.get("sample_text") or "",
        "units": public.get("units") or "",
        "filters": filters,
        "source": public.get("source") or (bundle.get("source") or {}),
        "warnings": public.get("warnings") or [],
        "config": normalized,
    }


# ---------------------------------------------------------------------------
# Draft validation
# ---------------------------------------------------------------------------

def _iter_strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("data_bundle", "raw_html", "answer"):
                continue
            yield from _iter_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_strings(item)
    elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
        yield str(value)


def validate_generated_project(
    project: Project,
    bundle: dict,
    *,
    series: str,
    expected_fixtures: list[dict] | None = None,
) -> dict:
    issues: list[str] = []
    warnings: list[str] = []
    snapshot_id = (bundle.get("snapshot") or {}).get("id")
    if project.status != "draft":
        issues.append(f"Expected Draft status, got {project.status}.")
    if project.series != series:
        issues.append("Project series does not match the generation workflow.")
    if snapshot_id is not None and str(project.snapshot_id) != str(snapshot_id):
        issues.append(f"Draft snapshot #{project.snapshot_id} does not match validated snapshot #{snapshot_id}.")
    effective = m6_copy.effective_copy(project)
    validation = effective.get("validation") or {}
    if not validation.get("ok"):
        issues.extend(validation.get("issues") or ["Copy validation failed."])
    if effective.get("stale") or project.claims_stale:
        issues.append("Generated draft copy is flagged stale against its frozen evidence.")
    captions = effective.get("captions") or {}
    if not str(captions.get("instagram") or "").strip() or not str(captions.get("facebook") or "").strip():
        issues.append("Instagram and Facebook captions are required.")
    elif len(str(captions.get("facebook") or "")) <= len(str(captions.get("instagram") or "")):
        warnings.append("Facebook caption is not notably longer than Instagram; review caption distinction.")
    alternatives = effective.get("headline_alternatives") or []
    if len(alternatives) != 3 or len({str(item).lower() for item in alternatives}) != 3:
        issues.append("Draft requires three distinct evidence-backed headline alternatives.")
    copy_data = effective.get("copy_data") or {}
    alt_texts = copy_data.get("alt_texts") or {}
    if not str(copy_data.get("source_attribution") or "").strip():
        issues.append("Public source attribution is missing.")
    if project.kind == "carousel":
        slides = project.slides or []
        if not slides:
            issues.append("Carousel has no slides.")
        alt_checked = 0
        for slide in slides:
            slide_id = str(slide.get("id") or "")
            if not slide_id or not str(alt_texts.get(slide_id) or "").strip():
                issues.append(f"Missing per-slide alt text for slide {slide_id or '?'}.")
            alt_checked += 1
        cover = next((s for s in slides if s.get("kind") == "cover"), None)
        if not cover:
            issues.append("Carousel requires a cover slide.")
        else:
            if "?" not in f"{cover.get('headline') or ''} {cover.get('subtitle') or ''}":
                issues.append("Cover slide must contain a clear question.")
        closing = next((s for s in slides if s.get("kind") == "closing"), None)
        if series == SUNDAY_SERIES and closing and "?" not in f"{closing.get('question') or closing.get('subtitle') or ''}":
            issues.append("Sunday closing slide must contain a discussion question.")
        chart_slides = [s for s in slides if s.get("evidence") and s.get("kind") != "reveal"]
        if not chart_slides:
            issues.append("Carousel requires at least one main evidence slide.")
        for index, slide in enumerate(slides, start=1):
            ev = slide.get("evidence") or {}
            if not ev:
                continue
            if not ev.get("available"):
                issues.append(f"Slide {index:02d} contains unavailable evidence.")
            if not str(ev.get("units") or "").strip():
                issues.append(f"Slide {index:02d} is missing units.")
            if not str(ev.get("sample_text") or "").strip():
                issues.append(f"Slide {index:02d} is missing sample text.")
            source = ev.get("source") or {}
            if not source.get("label") or not source.get("data_date"):
                issues.append(f"Slide {index:02d} is missing source attribution.")
            elif snapshot_id is not None and source.get("snapshot_id") not in (None, snapshot_id):
                issues.append(f"Slide {index:02d} source snapshot does not match draft snapshot.")
            for text in _iter_strings({
                "headline": slide.get("headline"),
                "subtitle": slide.get("subtitle"),
                "kicker": slide.get("kicker"),
                "bullets": slide.get("bullets"),
                "items": slide.get("items"),
                "paragraphs": slide.get("paragraphs"),
                "question": slide.get("question"),
                "stats": slide.get("stats"),
            }):
                if m6_copy._is_public_internal(text):
                    issues.append(f"Slide {index:02d} contains internal/editor language.")
                    break
        if series == SUNDAY_SERIES and expected_fixtures:
            combined_sources = []
            for slide in slides:
                combined_sources.append(json.dumps({
                    "headline": slide.get("headline"),
                    "subtitle": slide.get("subtitle"),
                    "items": slide.get("items"),
                    "question": slide.get("question"),
                }, ensure_ascii=False))
            combined = " \n".join(combined_sources)
            last_pos = -1
            for fixture in expected_fixtures:
                home = fixture.get("home_short") or fixture.get("home")
                away = fixture.get("away_short") or fixture.get("away")
                date_label = ""
                try:
                    date_label = date.fromisoformat(str(fixture.get("date"))[:10]).strftime("%a %d %b %Y")
                except ValueError:
                    date_label = str(fixture.get("date") or "")
                round_label = f"Round {fixture.get('round')}" if fixture.get("round") else ""
                for label, token in (("teams", f"{home} vs {away}"), ("date", date_label), ("round", round_label)):
                    if token and token not in combined:
                        issues.append(f"Sunday draft is missing fixture {label} label: {token}.")
                pos = combined.find(f"{home} vs {away}")
                if pos >= 0:
                    if pos < last_pos:
                        issues.append("Sunday fixtures are not preserved in the confirmed order.")
                    last_pos = pos
    else:
        if not str(alt_texts.get("single") or "").strip():
            issues.append("Single image requires alt text.")
        evidence = project.evidence or {}
        for field_name in ("units", "sample_text"):
            if not str(evidence.get(field_name) or "").strip():
                issues.append(f"Single image evidence is missing {field_name}.")
        source = evidence.get("source") or {}
        if not source.get("label") or not source.get("data_date"):
            issues.append("Single image is missing source attribution.")
        elif snapshot_id is not None and source.get("snapshot_id") not in (None, snapshot_id):
            issues.append("Single image source snapshot does not match draft snapshot.")
        for text in _iter_strings({
            "headline": project.headline,
            "subtitle": project.subtitle,
            "evidence_headline": evidence.get("headline"),
            "evidence_subtitle": evidence.get("subtitle"),
            "findings": evidence.get("findings"),
        }):
            if m6_copy._is_public_internal(text):
                issues.append("Single image contains internal/editor language.")
                break

    quiz_hidden = True
    if m6_copy._is_quiz_project(project):
        tokens = m6_copy.quiz_answer_tokens(project)
        if not tokens:
            warnings.append("Quiz answer could not be derived for leak checking.")
        if project.kind == "carousel":
            slides = project.slides or []
            reveal_indices = [i for i, s in enumerate(slides) if s.get("kind") == "reveal"]
            question_indices = [i for i, s in enumerate(slides) if s.get("kind") == "quiz"]
            if not reveal_indices:
                issues.append("Quiz carousel requires a separate reveal slide.")
            elif question_indices and reveal_indices[0] < question_indices[0]:
                issues.append("Quiz reveal slide must follow the question slide.")
            pre_slides = [s for i, s in enumerate(slides) if s.get("kind") != "reveal"]
            pre_blob = " ".join(_iter_strings(pre_slides)).lower()
            for token in tokens:
                if token and token.lower() in pre_blob:
                    quiz_hidden = False
                    issues.append(f"Quiz answer leaked before the reveal slide: {token}")
                    break
        else:
            pre_blob = " ".join(_iter_strings({
                "headline": project.headline,
                "subtitle": project.subtitle,
                "evidence": project.evidence,
                "captions": project.captions,
                "copy_data": project.copy_data,
            })).lower()
            public_blob = " ".join(_iter_strings({
                "captions": project.captions,
                "alt": copy_data.get("alt_texts"),
                "question": copy_data.get("engagement_question"),
                "hashtags": copy_data.get("hashtags"),
            })).lower()
            for token in tokens:
                if token and token.lower() in public_blob:
                    quiz_hidden = False
                    issues.append(f"Single quiz answer leaked in public copy: {token}")
                    break
            # The stored public evidence must also be answer-free.
            stored_ev = project.evidence or {}
            stored_blob = " ".join(_iter_strings(stored_ev)).lower()
            for token in tokens:
                if token and token.lower() in stored_blob:
                    quiz_hidden = False
                    issues.append(f"Single quiz stored evidence leaked the answer: {token}")
                    break

    return {
        "ok": not issues,
        "issues": list(dict.fromkeys(issues)),
        "warnings": list(dict.fromkeys(warnings)),
        "copy_validation": validation,
        "headline_alternatives": len(alternatives),
        "source_attribution": copy_data.get("source_attribution") or "",
        "captions": {
            "instagram_chars": len(str(captions.get("instagram") or "")),
            "facebook_chars": len(str(captions.get("facebook") or "")),
            "distinct": str(captions.get("instagram") or "") != str(captions.get("facebook") or ""),
        },
        "alt_text_count": len(alt_texts),
        "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
        "snapshot_id": project.snapshot_id,
        "source_date": (bundle.get("source") or {}).get("data_date"),
        "quiz_hidden": quiz_hidden,
        "ready_for_review": not issues,
    }


# ---------------------------------------------------------------------------
# Wednesday draft build
# ---------------------------------------------------------------------------

def _record_create_activity(project: Project, idea_id: int, snapshot_id) -> None:
    try:
        from analytics import m4_api
        m4_api._ensure_registry_rows()
        idea = ContentIdea.objects.filter(permanent_id=int(idea_id)).first()
        if idea:
            IdeaActivity.objects.create(
                idea=idea,
                kind="create",
                snapshot_id=snapshot_id,
                metadata={"source": "m7_wednesday", "project_id": project.id, "snapshot_id": snapshot_id},
            )
    except Exception:  # noqa: BLE001
        pass


def _validate_wednesday_selection(bundle: dict, request: dict, target: date, today: date, *, allow_repeat: bool = False) -> dict:
    try:
        idea_id = int(request.get("idea_id") or 0)
    except (TypeError, ValueError) as exc:
        raise M7Error("Select a Wednesday idea before generating.", status=400) from exc
    try:
        spec = m4_ideas.get_spec(idea_id)
    except Exception as exc:  # noqa: BLE001
        raise M7Error(f"Unknown Wednesday idea: {idea_id}", status=404) from exc
    if spec.get("series") != WEDNESDAY_SERIES:
        raise M7Error("The selected idea is not a Wednesday concept.", status=422)
    if str(spec.get("data_status") or "").startswith("blocked"):
        reason = spec.get("blocked_reason") or "Blocked in the registry."
        raise M7Error(f"Idea is blocked with insufficient evidence: {reason}", status=422, code="blocked_idea")
    config = m4_ideas.normalize_config(idea_id, bundle, request.get("config") if isinstance(request.get("config"), dict) else None)
    evidence = m4_ideas.build_evidence(idea_id, bundle, config)
    if not evidence.get("available"):
        reason = evidence.get("unavailable_message") or "Insufficient evidence for this snapshot."
        raise M7Error(f"Idea is unavailable for the selected snapshot: {reason}", status=422, code="unavailable_evidence")
    row = {
        "id": idea_id, "title": spec.get("title"), "headline": evidence.get("headline"),
        "subtitle": evidence.get("subtitle"), "findings": evidence.get("findings") or [],
        "status": evidence.get("status") or spec.get("data_status"), "available": True,
        "config": config, "entity_type": spec.get("entity_type"), "metric": spec.get("metric"),
        "selected_fixture": (evidence.get("resolved") or {}).get("selected_fixture"),
    }
    subject = _idea_subject(row, bundle)
    if not allow_repeat:
        # Discovery activity repeat suppression (dismiss/create/saved) mirrors the candidate ranking.
        db_idea = ContentIdea.objects.filter(permanent_id=idea_id).first()
        if db_idea:
            cutoff = timezone.now() - timedelta(days=14)
            activities = list(IdeaActivity.objects.filter(idea_id=db_idea.id, created_at__gte=cutoff))
            _novelty_value, novelty_note, activity_suppression = m4_discovery._novelty({"id": idea_id}, activities)
            if not activity_suppression and any(row.kind in ("favorite", "saved_candidate") for row in activities):
                activity_suppression = "saved"
            if activity_suppression:
                raise M7Error(
                    f"Selected idea is suppressed by recent discovery history ({activity_suppression}): {novelty_note}. Refresh candidates and choose another.",
                    status=422, code="repeat_suppressed",
                )
        # Repeat suppression check against calendar / discovery history.
        row = {
            "id": idea_id, "title": spec.get("title"), "headline": evidence.get("headline"),
            "subtitle": evidence.get("subtitle"), "findings": evidence.get("findings") or [],
            "status": evidence.get("status") or spec.get("data_status"), "available": True,
            "config": config, "entity_type": spec.get("entity_type"), "metric": spec.get("metric"),
            "selected_fixture": (evidence.get("resolved") or {}).get("selected_fixture"),
        }
        subject = _idea_subject(row, bundle)
        suppression = _project_repeat_suppression(target, today, bundle)
        idea_hits = suppression["ideas"].get(idea_id) or []
        subject_hits = suppression["subjects"].get(subject["key"]) or []
        if idea_hits:
            hit = idea_hits[0]
            raise M7Error(
                f"Selected idea is suppressed as a recent repeat: project #{hit['project_id']} ({hit['project_name']}) has it {hit['reason']}. Refresh candidates and choose another.",
                status=422, code="repeat_suppressed", suppressed_project=hit,
            )
        if subject_hits:
            hit = subject_hits[0]
            raise M7Error(
                f"Selected subject {subject['name']} is suppressed as a recent repeat in project #{hit['project_id']} ({hit['project_name']}, {hit['reason']}). Refresh candidates and choose another.",
                status=422, code="repeat_suppressed", suppressed_project=hit,
            )
    return {
        "spec": spec, "idea_id": idea_id, "config": config, "evidence": evidence,
        "subject": subject, "partial_warning": _partial_warning(spec, row),
    }


def build_wednesday_draft(bundle: dict, job: GenerationJob, request: dict, today: date | None = None) -> tuple[Project, dict]:
    current = _today(today)
    target = _target_wednesday(request.get("target_date"), current)
    _checkpoint(job.id, 25, "Checking selected Wednesday idea and snapshot")
    selection = _validate_wednesday_selection(bundle, request, target, current)
    spec = selection["spec"]
    single = bool(request.get("single"))
    _checkpoint(job.id, 45, "Building the Wednesday slide sequence")
    payload = {
        "series": WEDNESDAY_SERIES,
        "idea_id": selection["idea_id"],
        "single": single,
        "config": selection["config"],
    }
    if isinstance(request.get("name"), str) and request["name"].strip():
        payload["name"] = request["name"].strip()[:200]
    project = None
    try:
        project = m5_projects.create_carousel(payload, bundle)
        _checkpoint(job.id, 70, "Validating claims, source, sample, units and quiz separation")
        validation = validate_generated_project(project, bundle, series=WEDNESDAY_SERIES)
        if not validation["ok"]:
            raise M7Error("Generated draft failed validation: " + " ".join(validation["issues"]), status=422, validation=validation)
        if selection["partial_warning"]:
            validation["warnings"].append(f"Partial data: {selection['partial_warning']}")
        _checkpoint(job.id, 90, "Finalizing editable Draft")
        _record_create_activity(project, selection["idea_id"], project.snapshot_id)
        result = {
            "series": WEDNESDAY_SERIES,
            "idea_id": selection["idea_id"],
            "idea_title": spec.get("title"),
            "headline": project.headline,
            "single": single,
            "target_date": target.isoformat(),
            "snapshot_id": project.snapshot_id,
            "validation": validation,
            "warnings": validation["warnings"],
            "project_id": project.id,
            "editor_url": f"/projects/{project.id}",
        }
        return project, result
    except Exception:
        if project is not None and project.pk:
            try:
                project.delete()
            except Exception:  # noqa: BLE001
                pass
        raise


# ---------------------------------------------------------------------------
# Sunday workbench / fixtures / concepts
# ---------------------------------------------------------------------------

def _sunday_publication_options(bundle: dict, today: date | None = None) -> list[dict]:
    weeks = m5_matchups.available_weeks(bundle, today=_today(today))
    out = []
    for week in weeks:
        start = date.fromisoformat(week["start"])
        end = date.fromisoformat(week["end"])
        pub = start - timedelta(days=1)
        out.append({
            **week,
            "publication_sunday": pub.isoformat(),
            "publication_sunday_label": pub.strftime("%a %d %b %Y"),
            "week_start": start.isoformat(),
            "week_end": end.isoformat(),
            "option_label": (
                f"Publication Sun {pub.strftime('%d %b %Y')} → Mon {start.strftime('%d %b')}–"
                f"Sun {end.strftime('%d %b %Y')} · {week.get('game_count', 0)} fixture(s)"
                + (" · double round" if week.get("is_double_round") else "")
                + (" · empty" if week.get("empty") else "")
            ),
        })
    return out


def _resolve_publication_week(bundle: dict, publication_sunday=None, today: date | None = None) -> dict:
    current = _today(today)
    options = _sunday_publication_options(bundle, current)
    if publication_sunday:
        try:
            pub = date.fromisoformat(str(publication_sunday)[:10])
        except ValueError as exc:
            raise M7Error("publication_sunday must be YYYY-MM-DD.", status=400) from exc
        if pub.weekday() != 6:
            raise M7Error("Publication date must be a Sunday in Europe/Athens.", status=422)
        week_start = pub + timedelta(days=1)
        week_end = week_start + timedelta(days=6)
    else:
        chosen = next((row for row in options if row.get("default")), options[0] if options else None)
        if not chosen:
            pub = current - timedelta(days=(current.weekday() + 1) % 7)
            week_start = pub + timedelta(days=1)
            week_end = week_start + timedelta(days=6)
        else:
            pub = date.fromisoformat(chosen["publication_sunday"])
            week_start = date.fromisoformat(chosen["week_start"])
            week_end = date.fromisoformat(chosen["week_end"])
    option = next((row for row in options if row["publication_sunday"] == pub.isoformat()), None)
    if option is None:
        option = {
            "start": week_start.isoformat(),
            "end": week_end.isoformat(),
            "label": m5_matchups._week_label(week_start, week_end),
            "rounds": [],
            "is_double_round": False,
            "game_count": 0,
            "deduplicated": 0,
            "empty": True,
            "default": False,
            "publication_sunday": pub.isoformat(),
            "publication_sunday_label": pub.strftime("%a %d %b %Y"),
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "option_label": f"Publication Sun {pub.strftime('%d %b %Y')} → Mon {week_start.strftime('%d %b')}–Sun {week_end.strftime('%d %b %Y')}",
        }
    return {
        "publication_sunday": pub,
        "week_start": week_start,
        "week_end": week_end,
        "option": option,
        "options": options,
    }


def _fixture_excluded(fixture: dict, reason: str, status: str = "excluded") -> dict:
    return {
        "id": fixture.get("id"),
        "home": fixture.get("home_short") or fixture.get("home") or "Home TBC",
        "away": fixture.get("away_short") or fixture.get("away") or "Away TBC",
        "date": fixture.get("date"),
        "round": fixture.get("round"),
        "status": fixture.get("status") or status,
        "reason": reason,
        "reasons": [reason],
    }


def _verify_week_fixtures(bundle: dict, week_start: date, week_end: date, today: date) -> tuple[list[tuple[dict, dict]], list[dict]]:
    teams = _team_map(bundle)
    raw = []
    for fixture in bundle.get("fixtures") or []:
        try:
            fixture_date = date.fromisoformat(str(fixture.get("date"))[:10])
        except ValueError:
            continue
        if week_start <= fixture_date <= week_end:
            raw.append(fixture)
    raw.sort(key=lambda row: (str(row.get("date") or ""), int(row.get("id") or 0)))
    seen: set[tuple] = set()
    verified: list[tuple[dict, dict]] = []
    excluded: list[dict] = []
    for fixture in raw:
        reasons: list[str] = []
        date_text = str(fixture.get("date") or "")
        try:
            fixture_date = date.fromisoformat(date_text[:10])
        except ValueError:
            fixture_date = None
            reasons.append("Ambiguous fixture: missing or invalid date.")
        status = str(fixture.get("status") or "").strip()
        status_low = status.lower()
        if any(word in status_low for word in ("played", "finished", "final", "completed")):
            reasons.append("Excluded: fixture is already played.")
        elif "confirmed upcoming" not in status_low:
            reasons.append(f"Ambiguous fixture: status is '{status or 'missing'}', not confirmed upcoming.")
        if fixture_date is not None and fixture_date < today:
            if "already played" not in " ".join(reasons):
                reasons.append(f"Excluded: fixture date {fixture_date.isoformat()} is in the past.")
        home_id, away_id = fixture.get("home_id"), fixture.get("away_id")
        if home_id is None or away_id is None:
            reasons.append("Ambiguous fixture: a team id is missing.")
        elif home_id == away_id:
            reasons.append("Ambiguous fixture: home and away team are the same.")
        if home_id is not None and int(home_id) not in teams:
            reasons.append("Ambiguous fixture: home team is not in the validated snapshot.")
        if away_id is not None and int(away_id) not in teams:
            reasons.append("Ambiguous fixture: away team is not in the validated snapshot.")
        for key in ("home_short", "away_short", "home", "away"):
            if not str(fixture.get(key) or "").strip():
                reasons.append(f"Ambiguous fixture: missing {key.replace('_', ' ')}.")
        if not str(fixture.get("round") or "").strip():
            reasons.append("Ambiguous fixture: round is not confirmed.")
        if fixture.get("id") is None:
            reasons.append("Ambiguous fixture: fixture id is missing.")
        if reasons:
            item = _fixture_excluded(fixture, "; ".join(dict.fromkeys(reasons)))
            item["reasons"] = list(dict.fromkeys(reasons))
            excluded.append(item)
            continue
        key = (date_text[:10], str(fixture.get("round")), int(home_id), int(away_id))
        if key in seen:
            item = _fixture_excluded(fixture, "Ambiguous duplicate fixture in the source window.")
            excluded.append(item)
            continue
        seen.add(key)
        brief = m5_matchups.fixture_brief(fixture, bundle)
        brief["time_missing"] = True
        brief["time_label"] = "Time TBC"
        brief["date"] = date_text[:10]
        brief["round"] = str(fixture.get("round"))
        brief["home_id"] = int(home_id)
        brief["away_id"] = int(away_id)
        brief["home_short"] = fixture.get("home_short")
        brief["away_short"] = fixture.get("away_short")
        brief["status"] = "confirmed upcoming"
        brief["signature"] = f"{date_text[:10]}|{fixture.get('round')}|{int(home_id)}|{int(away_id)}|confirmed upcoming"
        brief["notes"] = list(brief.get("notes") or []) + ["Missing tip time is shown honestly as Time TBC."]
        verified.append((brief, fixture))
    return verified, excluded


def _ranking_reason(brief: dict, rank: int, total: int) -> str:
    ranking = brief.get("ranking") or {}
    components = ranking.get("components") or {}
    effective = ranking.get("effective_weights") or {}
    available = [
        (key, row) for key, row in components.items()
        if row.get("available") and row.get("score") is not None
    ]
    available.sort(
        key=lambda item: (item[1].get("score") or 0) * effective.get(item[0], 0),
        reverse=True,
    )
    drivers = []
    for key, row in available[:2]:
        drivers.append(f"{row.get('label')} {float(row.get('score') or 0):.1f} ({row.get('value') or row.get('explanation') or ''})")
    missing = [row.get("label") for row in components.values() if not row.get("available")]
    text = f"Rank #{rank} of {total} verified fixtures · M5 score {ranking.get('score', 0)}."
    if drivers:
        text += " Strongest drivers: " + "; ".join(drivers) + "."
    if missing:
        text += " Missing component(s) excluded and weights renormalized: " + ", ".join(str(x) for x in missing) + "."
    return text


def sunday_workbench(
    bundle: dict,
    *,
    publication_sunday=None,
    today: date | None = None,
    data_mode: str = "reused_validated",
    data_warnings: list[str] | None = None,
) -> dict:
    current = _today(today)
    resolved = _resolve_publication_week(bundle, publication_sunday, current)
    week_start = resolved["week_start"]
    week_end = resolved["week_end"]
    verified_pairs, excluded = _verify_week_fixtures(bundle, week_start, week_end, current)
    verified_ids = {brief["id"] for brief, _ in verified_pairs}
    ranking_payload = m5_matchups.rank_week(bundle, week_start.isoformat()) if verified_pairs else {
        "fixtures": [], "suggestions": [], "weights": m5_matchups.RANK_WEIGHTS,
        "weight_labels": m5_matchups.WEIGHT_LABELS, "weight_help": m5_matchups.WEIGHT_HELP,
    }
    ranked_map = {row.get("id"): row for row in ranking_payload.get("fixtures") or []}
    ranked = []
    for brief, _fixture in verified_pairs:
        rank_row = ranked_map.get(brief["id"])
        if rank_row:
            brief["ranking"] = rank_row.get("ranking")
        if not brief.get("ranking"):
            # Never invent ranking data; keep the fixture selectable without a score.
            brief["ranking"] = {"score": 0, "components": {}, "effective_weights": {}, "missing": True}
        ranked.append(brief)
    ranked.sort(key=lambda row: (-(row.get("ranking") or {}).get("score", 0), row.get("date") or "", row.get("id") or 0))
    for index, brief in enumerate(ranked, start=1):
        brief["suggested_rank"] = index
        brief["ranking_reason"] = _ranking_reason(brief, index, len(ranked))
    suggestions = ranked[:3]
    rounds = sorted({str(row.get("round")) for row in ranked if row.get("round")})
    week = dict(resolved["option"])
    week.update({
        "start": week_start.isoformat(),
        "end": week_end.isoformat(),
        "start_weekday": week_start.strftime("%A"),
        "end_weekday": week_end.strftime("%A"),
        "publication_sunday": resolved["publication_sunday"].isoformat(),
        "publication_sunday_label": resolved["publication_sunday"].strftime("%A %d %b %Y"),
        "rounds": rounds,
        "is_double_round": len(rounds) > 1,
        "game_count": len(ranked),
        "empty": len(ranked) == 0,
        "verified_count": len(ranked),
        "excluded_count": len(excluded),
        "deduplicated": int(week.get("deduplicated") or 0),
    })
    notes = [
        "The selected publication Sunday is in Europe/Athens; the preview window is the following Monday–Sunday with explicit dates.",
        "Played fixtures and ambiguous fixtures (missing date/team/round/status or duplicates) are excluded with reasons.",
        "Fixtures come from the local validated snapshot; rescheduled/changed fixtures are re-verified before generation.",
        "Tip times are absent from the source and shown honestly as Time TBC.",
        "Up to three matchups are suggested using the existing M5 ranking; selection, removal, reordering and confirmation stay manual.",
    ]
    warnings = list(data_status(bundle, data_mode, data_warnings).get("warnings") or [])
    if not ranked:
        warnings.append(
            f"No confirmed upcoming fixtures are available in {week_start.strftime('%a %d %b')} – {week_end.strftime('%a %d %b %Y')} after excluding played/ambiguous games."
        )
    return {
        "ok": True,
        "series": SUNDAY_SERIES,
        "timezone": "Europe/Athens",
        "today": current.isoformat(),
        "data_status": data_status(bundle, data_mode, data_warnings),
        "publication_sunday": resolved["publication_sunday"].isoformat(),
        "publication_sunday_label": resolved["publication_sunday"].strftime("%A %d %b %Y"),
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat(),
        "week": week,
        "weeks": resolved["options"],
        "fixtures": ranked,
        "suggestions": suggestions,
        "excluded": excluded,
        "excluded_count": len(excluded),
        "empty": len(ranked) == 0,
        "weights": m5_matchups.RANK_WEIGHTS,
        "weight_labels": m5_matchups.WEIGHT_LABELS,
        "weight_help": m5_matchups.WEIGHT_HELP,
        "notes": notes,
        "warnings": list(dict.fromkeys(warnings)),
    }


def _validate_selected_fixtures(
    bundle: dict,
    publication_sunday,
    game_ids: list,
    today: date | None = None,
    expected_fixtures: list[dict] | None = None,
) -> dict:
    resolved = _resolve_publication_week(bundle, publication_sunday, _today(today))
    week_start = resolved["week_start"]
    week_end = resolved["week_end"]
    verified_pairs, excluded = _verify_week_fixtures(bundle, week_start, week_end, _today(today))
    verified_map = {int(brief["id"]): (brief, fixture) for brief, fixture in verified_pairs}
    try:
        ids = [int(value) for value in (game_ids or [])]
    except (TypeError, ValueError) as exc:
        raise M7Error("game_ids must be fixture integers.", status=400) from exc
    if not ids:
        raise M7Error("Select at least one confirmed upcoming fixture.", status=422, excluded=excluded)
    if len(ids) != len(set(ids)):
        raise M7Error("Each selected fixture may appear only once.", status=422)
    if len(ids) > 3:
        raise M7Error("Select at most three matchups for a Sunday Preview.", status=422)
    selected = []
    excluded_by_id = {int(row["id"]): row for row in excluded if row.get("id") is not None}
    expected_map = {}
    for item in expected_fixtures or []:
        if isinstance(item, dict) and item.get("id") is not None:
            expected_map[int(item["id"])] = item
    for fixture_id in ids:
        if fixture_id not in verified_map:
            row = excluded_by_id.get(fixture_id)
            if row:
                raise M7Error(
                    f"Fixture {fixture_id} ({row.get('home')} vs {row.get('away')}) was excluded: {row.get('reason')}. Refresh the Sunday preview.",
                    status=422, code="fixture_changed", excluded=excluded,
                )
            raise M7Error(
                f"Fixture {fixture_id} is not a confirmed upcoming fixture in the selected Monday–Sunday window. Refresh the fixtures.",
                status=422, code="fixture_changed", excluded=excluded,
            )
        brief, fixture = verified_map[fixture_id]
        expected = expected_map.get(fixture_id)
        if expected:
            changed_fields = []
            if expected.get("date") and str(expected.get("date"))[:10] != brief["date"]:
                changed_fields.append(f"date {expected.get('date')} → {brief['date']}")
            if expected.get("round") and str(expected.get("round")) != str(brief["round"]):
                changed_fields.append(f"round {expected.get('round')} → {brief['round']}")
            if expected.get("home_id") is not None and str(expected.get("home_id")) != str(brief["home_id"]):
                changed_fields.append("home team changed")
            if expected.get("away_id") is not None and str(expected.get("away_id")) != str(brief["away_id"]):
                changed_fields.append("away team changed")
            if changed_fields:
                raise M7Error(
                    f"Fixture {brief['home_short']} vs {brief['away_short']} changed/rescheduled ({', '.join(changed_fields)}). Refresh the Sunday preview before generating.",
                    status=422, code="fixture_changed", changed=changed_fields,
                )
        selected.append({"brief": brief, "fixture": fixture})
    return {
        "resolved": resolved,
        "selected": selected,
        "verified": [brief for brief, _ in verified_pairs],
        "excluded": excluded,
    }


def _concept_row(spec: dict, fixture: dict, week_start: str, evidence: dict, bundle: dict) -> dict:
    public = m3.public_evidence(evidence) if evidence else {}
    row = {
        "id": spec["id"],
        "db_id": spec.get("db_id"),
        "title": spec.get("title"),
        "headline": evidence.get("headline") or spec.get("title"),
        "subtitle": evidence.get("subtitle") or "",
        "findings": clean_public_findings(evidence.get("findings") or []),
        "chart_name": spec.get("chart_name") or spec.get("chart_type"),
        "sample_text": evidence.get("sample_text") or "",
        "selected_fixture": (evidence.get("resolved") or {}).get("selected_fixture") or fixture,
        "temporal_scope": spec.get("temporal_scope") or "current",
        "distinctiveness": evidence.get("distinctiveness", 0),
        "reliability": evidence.get("reliability", 0),
        "visual_clarity": evidence.get("visual_clarity", spec.get("visual_clarity", 80)),
        "available": bool(evidence.get("available")),
        "status": evidence.get("status") or spec.get("data_status"),
        "warnings": evidence.get("warnings") or [],
        "units": evidence.get("units") or "",
        "public": public,
        "spec": spec,
        "evidence": evidence,
        "config": evidence.get("config") or {},
    }
    return row


def evaluate_sunday_concepts(
    bundle: dict,
    fixtures: list[dict],
    week_start: str,
    *,
    today: date | None = None,
) -> dict:
    from analytics import m4_api

    try:
        m4_api._ensure_registry_rows()
    except Exception:  # noqa: BLE001
        pass
    specs = [s for s in m4_ideas.all_specs() if s.get("series") == SUNDAY_SERIES and not s.get("is_custom")]
    activity_rows = []
    for spec in specs:
        db_row = ContentIdea.objects.filter(permanent_id=spec["id"]).first()
        activity_rows.append({"db_id": db_row.id if db_row else None})
    activities = m4_discovery._activities_for(activity_rows)
    used_primary: set[int] = set()
    used_any: set[int] = set()
    fixture_outputs = []
    for fixture in fixtures:
        fixture_id = int(fixture["id"])
        concepts = []
        for spec in specs:
            try:
                config = m4_ideas.default_config(spec["id"], bundle)
                config["game_id"] = fixture_id
                config["week_start"] = week_start
                config = m4_ideas.normalize_config(spec["id"], bundle, config)
                evidence = m4_ideas.build_evidence(spec["id"], bundle, config)
            except Exception as exc:  # noqa: BLE001
                evidence = _blocked_evidence(spec, f"Calculation error: {exc}")
                config = {}
            row = _concept_row(spec, fixture, week_start, evidence, bundle)
            row["config"] = config
            if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
                public = dict(row["public"] or {})
                findings = clean_public_findings(row["findings"])
                if spec.get("chart_type") == "quiz_reveal":
                    findings = findings[:2] + ["Two players. Two teams. Name them."]
                public["findings"] = findings
                row["public"] = public
                row["findings"] = findings
            db_row = ContentIdea.objects.filter(permanent_id=spec["id"]).first()
            row["db_id"] = db_row.id if db_row else None
            row_activities = activities.get(row["db_id"] or 0, [])
            components, total, explanations, summary, suppression = m4_discovery._score_row(row, bundle, row_activities)
            partial_reason = _partial_warning(spec, {
                "status": row["status"], "warnings": row["warnings"],
            })
            row_public = row["public"] or {}
            filters = ((row_public.get("filters") or {}).get("items") or []) if isinstance(row_public.get("filters"), dict) else []
            source = row_public.get("source") or (bundle.get("source") or {})
            concepts.append({
                "id": spec["id"],
                "idea_id": spec["id"],
                "title": spec["title"],
                "metric": spec.get("metric"),
                "chart_type": spec.get("chart_type"),
                "chart_name": spec.get("chart_name"),
                "entity_type": spec.get("entity_type"),
                "status": "partial" if row["available"] and partial_reason else row["status"],
                "supported": bool(row["available"]),
                "partial": bool(row["available"] and partial_reason),
                "partial_warning": partial_reason,
                "blocked": not bool(row["available"]),
                "blocked_reason": "" if row["available"] else (row["evidence"].get("unavailable_message") or "Insufficient evidence for this fixture."),
                "suppressed": bool(suppression),
                "suppression_reason": f"{suppression}. {summary}" if suppression else "",
                "headline": row["headline"],
                "subtitle": row["subtitle"],
                "findings": row["findings"][:3],
                "key_figures": row["findings"][:3],
                "sample_text": row["sample_text"],
                "sample": row["sample_text"],
                "units": row["units"],
                "warnings": list(dict.fromkeys((row["warnings"] or []) + ([partial_reason] if partial_reason else []))),
                "filters": filters,
                "source": source,
                "config": row["config"],
                "scores": components,
                "weights": m4_discovery.WEIGHTS,
                "total": total,
                "explanations": explanations,
                "summary": summary,
                "reason": (
                    f"Score {total} · {summary}"
                    if row["available"] else f"Unavailable: {row['evidence'].get('unavailable_message') or 'insufficient evidence'}"
                ),
                "role_label": "player" if spec.get("entity_type") == "player" else "situational",
            })
        concepts.sort(key=lambda item: (not item["supported"], item["suppressed"], -item["total"], item["id"]))
        supported = [c for c in concepts if c["supported"]]
        eligible = [c for c in supported if not c["suppressed"]]
        pool = eligible or supported
        # Default recommendations prefer non-quiz concepts; the blind quiz remains
        # fully evaluated and selectable by the editor when desired.
        def is_quiz(c: dict) -> bool:
            return c.get("chart_type") in ("quiz_reveal", "clue_reveal")
        non_quiz_pool = [c for c in pool if not is_quiz(c)]
        primary_pool = non_quiz_pool or pool
        primary = None
        for candidate in primary_pool:
            if candidate["id"] not in used_primary:
                primary = candidate
                break
        if primary is None and primary_pool:
            primary = primary_pool[0]
        complementary = None
        complementary_role = ""
        if primary:
            remaining = [
                c for c in pool
                if c["id"] != primary["id"] and c["id"] not in used_any
            ] or [c for c in pool if c["id"] != primary["id"]]
            def prefer_non_quiz_players(rows: list[dict]) -> list[dict]:
                non_quiz = [c for c in rows if not is_quiz(c)]
                return non_quiz or rows
            if remaining:
                preferred = []
                if primary.get("entity_type") != "player":
                    player_rows = [c for c in remaining if c.get("entity_type") == "player"]
                    preferred = prefer_non_quiz_players(player_rows)
                    if preferred:
                        complementary_role = "Complementary player analysis"
                if not preferred and primary.get("entity_type") == "player":
                    situational_rows = [c for c in remaining if c.get("entity_type") != "player"]
                    preferred = [c for c in situational_rows if not is_quiz(c)] or situational_rows
                    if preferred:
                        complementary_role = "Complementary situational analysis"
                if not preferred:
                    player_rows = [c for c in remaining if c.get("entity_type") == "player"]
                    preferred = prefer_non_quiz_players(player_rows)
                    if preferred:
                        complementary_role = "Complementary player analysis"
                if not preferred:
                    situational_rows = [c for c in remaining if c.get("entity_type") != "player"]
                    preferred = [c for c in situational_rows if not is_quiz(c)] or situational_rows
                    if preferred:
                        complementary_role = "Complementary situational analysis"
                if not preferred:
                    preferred = sorted(remaining, key=lambda c: (is_quiz(c), -c["total"], c["id"]))
                    complementary_role = "Complementary analysis"
                preferred.sort(key=lambda c: (-c["total"], c["id"]))
                complementary = preferred[0]
            used_primary.add(primary["id"])
            used_any.add(primary["id"])
            if complementary:
                used_any.add(complementary["id"])
        def clean_concept(c: dict | None) -> dict | None:
            if not c:
                return None
            return {k: v for k, v in c.items() if k not in ("evidence", "public", "spec", "config")}
        fixture_outputs.append({
            "fixture": fixture,
            "evaluated_count": len(concepts),
            "supported_count": len(supported),
            "unavailable_count": len(concepts) - len(supported),
            "suppressed_count": sum(1 for c in concepts if c["suppressed"]),
            "concepts": concepts,
            "options": concepts,
            "recommended_primary": primary,
            "recommended_complementary": complementary,
            "complementary_role": complementary_role,
        })
    return {"specs": specs, "fixtures": fixture_outputs}


def sunday_angles(
    bundle: dict,
    *,
    publication_sunday=None,
    game_ids: list,
    today: date | None = None,
    data_mode: str = "reused_validated",
    data_warnings: list[str] | None = None,
) -> dict:
    validation = _validate_selected_fixtures(bundle, publication_sunday, game_ids, today)
    resolved = validation["resolved"]
    briefs = [item["brief"] for item in validation["selected"]]
    evaluated = evaluate_sunday_concepts(bundle, briefs, resolved["week_start"].isoformat(), today=today)
    cleaned_fixtures = []
    for item in evaluated["fixtures"]:
        cleaned_fixtures.append({
            "fixture": item["fixture"],
            "evaluated_count": item["evaluated_count"],
            "supported_count": item["supported_count"],
            "unavailable_count": item["unavailable_count"],
            "suppressed_count": item["suppressed_count"],
            "concepts": [{k: v for k, v in c.items() if k not in ("evidence", "public", "spec", "config")} for c in item["concepts"]],
            "recommended_primary": {k: v for k, v in item["recommended_primary"].items() if k not in ("evidence", "public", "spec", "config")} if item["recommended_primary"] else None,
            "recommended_complementary": {k: v for k, v in item["recommended_complementary"].items() if k not in ("evidence", "public", "spec", "config")} if item["recommended_complementary"] else None,
            "complementary_role": item["complementary_role"],
        })
    return {
        "ok": True,
        "series": SUNDAY_SERIES,
        "timezone": "Europe/Athens",
        "publication_sunday": resolved["publication_sunday"].isoformat(),
        "week_start": resolved["week_start"].isoformat(),
        "week_end": resolved["week_end"].isoformat(),
        "week": {
            **resolved["option"],
            "start": resolved["week_start"].isoformat(),
            "end": resolved["week_end"].isoformat(),
        },
        "fixtures": cleaned_fixtures,
        "game_ids": [int(item["id"]) for item in briefs],
        "excluded": validation["excluded"],
        "data_status": data_status(bundle, data_mode, data_warnings),
        "weights": m4_discovery.WEIGHTS,
        "notes": [
            "All 30 Sunday concepts are evaluated per selected matchup against the frozen snapshot.",
            "Recommended primary is the strongest supported angle; complementary prefers a player or situational analysis when available.",
            "Any supported concept can be chosen as an alternate angle before generating the Draft.",
        ],
    }


# ---------------------------------------------------------------------------
# Sunday slide / draft building
# ---------------------------------------------------------------------------

def _fixture_question(fixture: dict) -> str:
    home = fixture.get("home_short") or fixture.get("home")
    away = fixture.get("away_short") or fixture.get("away")
    return f"{home} vs {away}"


def _fixture_mark(fixture: dict) -> str:
    def clean(value) -> str:
        text = "".join(ch for ch in str(value or "") if ch.isalnum()).upper()
        return text[:4]

    home_obj = fixture.get("home") if isinstance(fixture.get("home"), dict) else {}
    away_obj = fixture.get("away") if isinstance(fixture.get("away"), dict) else {}
    home = clean(fixture.get("home_mark") or home_obj.get("mark") or fixture.get("home_short") or fixture.get("home"))
    away = clean(fixture.get("away_mark") or away_obj.get("mark") or fixture.get("away_short") or fixture.get("away"))
    return f"{home or 'H'}/{away or 'A'}"


def _ensure_fixture_headline(text: str, fixture: dict) -> str:
    headline = str(text or "").strip()
    home = str(fixture.get("home_short") or "").strip()
    away = str(fixture.get("away_short") or "").strip()
    if home and away and home.lower() in headline.lower() and away.lower() in headline.lower():
        return headline[:160]
    for side in (home, away):
        if side and headline.lower().startswith(side.lower() + ":"):
            rest = headline.split(":", 1)[1].strip()
            if rest:
                headline = rest
            break
    prefix = f"{home} vs {away}: "
    return (prefix + headline)[:160]


def _ensure_fixture_subtitle(text: str, fixture: dict) -> str:
    subtitle = str(text or "").strip()
    detail = m5_editorial.fixture_detail(fixture)
    if detail and detail.split(" · ")[0].lower() in subtitle.lower() and f"Round {fixture.get('round')}".lower() in subtitle.lower():
        return subtitle[:360]
    combined = f"{detail} · {subtitle}" if subtitle else detail
    return combined[:360]


def _sunday_cover_question(fixtures: list[dict], primary_concepts: list[dict]) -> str:
    if len(fixtures) == 1:
        fixture = fixtures[0]
        first = _fixture_question(fixture)
        primary = primary_concepts[0] if primary_concepts else None
        headline = str((primary or {}).get("headline") or "").strip()
        if primary and primary.get("chart_type") in ("quiz_reveal", "clue_reveal"):
            return f"{first}: Can You Name the Two Players?"
        if headline.endswith("?") and (
            str(fixture.get("home_short") or "").lower() in headline.lower()
            or str(fixture.get("away_short") or "").lower() in headline.lower()
        ):
            return headline
        title = str((primary or {}).get("title") or "the matchup angle").strip()
        if title.endswith("?"):
            return f"{first}: {title}"
        if title.lower().startswith(("can ", "does ", "do ", "is ", "are ", "who ", "what ", "which ")):
            return f"{first}: {title}?"
        return f"{first}: What Does {title} Reveal?"
    names = [_fixture_question(fixture) for fixture in fixtures]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}: Which Matchup Decides Sunday?"
    return f"{', '.join(names[:-1])} and {names[-1]}: Which Matchup Decides Sunday?"


def _sunday_closing_question(fixtures: list[dict], primary_concepts: list[dict]) -> tuple[str, str]:
    if len(fixtures) == 1:
        fixture = fixtures[0]
        primary = primary_concepts[0] if primary_concepts else None
        title = str((primary or {}).get("title") or "matchup angle")
        return (
            "Which Angle Decides the Game?",
            f"{_fixture_question(fixture)}: which side wins the {title} battle?",
        )
    names = " or ".join(_fixture_question(fixture) for fixture in fixtures)
    return "Which Angle Decides Sunday?", f"{names}: which matchup angle decides Sunday?"


def _build_angle_slide(
    bundle: dict,
    fixture: dict,
    concept: dict,
    *,
    kind: str,
    design: dict | None,
    week_start: str,
) -> list[dict]:
    idea_id = int(concept["id"])
    spec = m4_ideas.get_spec(idea_id)
    config = m4_ideas.default_config(idea_id, bundle)
    config["game_id"] = int(fixture["id"])
    config["week_start"] = week_start
    config = m4_ideas.normalize_config(idea_id, bundle, config)
    template_key = f"idea:{idea_id}"
    if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
        pair = m5_projects.quiz_pair(template_key, bundle, config=config, design=design)
        question, reveal = pair
        question["issue"] = "MATCHUP WATCH"
        question["headline"] = _ensure_fixture_headline(question.get("headline") or concept.get("headline") or spec["title"], fixture)
        question["headline_custom"] = True
        base_subtitle = "Two players with similar statistical fingerprints. Read the numbers, then reveal." if spec.get("chart_type") == "quiz_reveal" else question.get("subtitle") or ""
        question["subtitle"] = _ensure_fixture_subtitle(base_subtitle, fixture)
        question["subtitle_custom"] = True
        # Clean the internal "reveal control" sentence from question evidence/copy.
        qev = question.get("evidence") or {}
        qev["findings"] = clean_public_findings(qev.get("findings") or [])
        if spec.get("chart_type") == "quiz_reveal":
            qev["findings"] = qev["findings"][:2] + ["Two players. Two teams. Name them."]
        if isinstance(qev.get("body_data"), dict):
            chart = (qev["body_data"].get("chart_data") or {})
            if isinstance(chart, dict):
                chart["note"] = "Answer hidden until the reveal."
                chart["reveal"] = False
                chart["answer"] = ""
        question["evidence"] = qev
        reveal["issue"] = "MATCHUP WATCH"
        reveal["headline"] = "The Answer"
        reveal["subtitle"] = "Why these lines match." if spec.get("chart_type") == "quiz_reveal" else "How the clues connect."
        reveal["headline_custom"] = True
        reveal["subtitle_custom"] = True
        pair_id_q = question.get("id")
        pair_id_r = reveal.get("id")
        question["pair_id"] = pair_id_r
        reveal["pair_id"] = pair_id_q
        return [question, reveal]
    evidence = m4_ideas.build_evidence(idea_id, bundle, config)
    if not evidence.get("available"):
        raise M7Error(
            f"Selected angle '{spec.get('title')}' is unavailable for {_fixture_question(fixture)}: {evidence.get('unavailable_message') or 'insufficient evidence'}",
            status=422, code="unavailable_evidence",
        )
    headline = _ensure_fixture_headline(evidence.get("headline") or spec.get("title") or "Matchup angle", fixture)
    subtitle = _ensure_fixture_subtitle(evidence.get("subtitle") or "", fixture)
    slide = m5_projects._chart_slide(
        template_key,
        bundle,
        kind=kind,
        config=config,
        headline=headline,
        subtitle=subtitle,
        headline_custom=True,
        subtitle_custom=True,
        issue="MATCHUP WATCH",
        design=design,
    )
    return [slide]


def build_sunday_slides(
    bundle: dict,
    fixtures: list[dict],
    angle_choices: dict,
    week_start: str,
    design: dict | None = None,
) -> tuple[list[dict], list[dict]]:
    chosen_primary: list[dict] = []
    chosen_secondary: list[dict | None] = []
    for fixture in fixtures:
        choice = angle_choices.get(str(fixture["id"])) or angle_choices.get(int(fixture["id"])) or {}
        primary_id = choice.get("primary_idea_id") or choice.get("primary")
        secondary_id = choice.get("complementary_idea_id") or choice.get("complementary")
        if primary_id is None:
            raise M7Error(f"Choose a primary angle for {_fixture_question(fixture)}.", status=422)
        primary_concept = preview_concept_meta(bundle, int(primary_id), fixture, week_start)
        if not primary_concept["supported"]:
            raise M7Error(
                f"Primary angle '{primary_concept['title']}' is unavailable for {_fixture_question(fixture)}: {primary_concept['blocked_reason']}",
                status=422, code="unavailable_evidence",
            )
        secondary_concept = None
        if secondary_id not in (None, "", 0, "0"):
            secondary_id_int = int(secondary_id)
            if secondary_id_int == int(primary_id):
                raise M7Error("Primary and complementary angles must be different concepts.", status=422)
            secondary_concept = preview_concept_meta(bundle, secondary_id_int, fixture, week_start)
            if not secondary_concept["supported"]:
                raise M7Error(
                    f"Complementary angle '{secondary_concept['title']}' is unavailable for {_fixture_question(fixture)}: {secondary_concept['blocked_reason']}",
                    status=422, code="unavailable_evidence",
                )
        chosen_primary.append(primary_concept)
        chosen_secondary.append(secondary_concept)

    cover_question = _sunday_cover_question(fixtures, chosen_primary)
    rounds = sorted({str(f.get("round")) for f in fixtures if f.get("round")})
    cover_subtitle = f"{len(fixtures)} confirmed matchup{'s' if len(fixtures) != 1 else ''}"
    if rounds:
        cover_subtitle += f" · Round {', '.join(rounds)}"
    cover_items = [
        {
            "mark": _fixture_mark(fixture),
            "title": _fixture_question(fixture),
            "detail": f"{m5_editorial.fixture_detail(fixture)} · Time TBC",
        }
        for fixture in fixtures
    ]
    if len(fixtures) <= 2:
        angle_labels = []
        for fixture, primary, secondary in zip(fixtures, chosen_primary, chosen_secondary):
            bits = [str(primary.get("title") or "Angle")]
            angle_labels.append(" + ".join(bits))
        cover_items.append({
            "mark": "ANGLES",
            "title": " \u00b7 ".join(angle_labels)[:115],
            "detail": "Primary angles chosen · complementary analysis on each game slide." if any(chosen_secondary) else f"{len(fixtures)} fixture{'s' if len(fixtures) != 1 else ''} · supported angles.",
        })
    season = (bundle.get("season") or {}).get("label") or ""
    cover = m5_editorial.cover_for_series(
        SUNDAY_SERIES,
        bundle,
        headline=cover_question,
        subtitle=cover_subtitle,
        items=cover_items,
        issue="MATCHUP WATCH",
        sample=f"{season} · confirmed fixtures",
    )
    slides: list[dict] = [cover]
    angle_summary = []
    for fixture, primary, secondary in zip(fixtures, chosen_primary, chosen_secondary):
        slides.extend(_build_angle_slide(
            bundle, fixture, primary, kind="matchup", design=design, week_start=week_start,
        ))
        angle_summary.append(f"{_fixture_question(fixture)}: {primary.get('title')}")
        if secondary:
            slides.extend(_build_angle_slide(
                bundle, fixture, secondary, kind="comparison", design=design, week_start=week_start,
            ))
            angle_summary[-1] += f" + {secondary.get('title')}"
    closing_headline, closing_question = _sunday_closing_question(fixtures, chosen_primary)
    closing_items = [
        {
            "mark": _fixture_mark(fixture),
            "title": _fixture_question(fixture),
            "detail": f"{m5_editorial.fixture_detail(fixture)} · Time TBC",
        }
        for fixture in fixtures
    ]
    if angle_summary:
        closing_items.append({
            "mark": "ANGLES",
            "title": " \u00b7 ".join(angle_summary)[:130],
            "detail": f"{len(fixtures)} game{'s' if len(fixtures) != 1 else ''} · chosen angles to settle.",
        })
    closing = m5_editorial.closing_for_series(
        SUNDAY_SERIES,
        bundle,
        headline=closing_headline,
        subtitle=closing_question,
        items=closing_items,
    )
    slides.append(closing)
    return slides, chosen_primary + [c for c in chosen_secondary if c]


_ANGLE_META_CACHE: dict[str, dict] = {}


def preview_concept_meta(bundle: dict, idea_id: int, fixture: dict, week_start: str) -> dict:
    spec = m4_ideas.get_spec(int(idea_id))
    key = "|".join([
        str(id(bundle)),
        str((bundle.get("snapshot") or {}).get("id")),
        str((bundle.get("source") or {}).get("data_date")),
        str(idea_id),
        str(fixture.get("id")), str(fixture.get("date")), str(fixture.get("round")),
        str(fixture.get("home_id")), str(fixture.get("away_id")), str(fixture.get("status")),
        str(week_start),
    ])
    cached = _ANGLE_META_CACHE.get(key)
    if cached:
        return copy.deepcopy(cached)
    config = m4_ideas.default_config(int(idea_id), bundle)
    config["game_id"] = int(fixture["id"])
    config["week_start"] = week_start
    config = m4_ideas.normalize_config(int(idea_id), bundle, config)
    evidence = m4_ideas.build_evidence(int(idea_id), bundle, config)
    public = m3.public_evidence(evidence) if evidence else {}
    findings = clean_public_findings(evidence.get("findings") or [])
    if spec.get("chart_type") == "quiz_reveal":
        findings = findings[:2] + ["Two players. Two teams. Name them."]
    is_partial = bool(evidence.get("available") and (spec.get("data_status") == "partial" or evidence.get("status") == "partial"))
    meta = {
        "id": spec["id"],
        "idea_id": spec["id"],
        "title": spec.get("title"),
        "chart_type": spec.get("chart_type"),
        "entity_type": spec.get("entity_type"),
        "supported": bool(evidence.get("available")),
        "blocked_reason": "" if evidence.get("available") else (evidence.get("unavailable_message") or "Insufficient evidence."),
        "headline": evidence.get("headline") or spec.get("title"),
        "subtitle": evidence.get("subtitle") or "",
        "findings": findings[:3],
        "sample_text": evidence.get("sample_text") or "",
        "units": evidence.get("units") or "",
        "source": public.get("source") or (bundle.get("source") or {}),
        "config": config,
        "status": evidence.get("status") or spec.get("data_status"),
        "partial": is_partial,
        "partial_warning": (spec.get("status_note") or "") if is_partial else "",
    }
    if len(_ANGLE_META_CACHE) >= 400:
        _ANGLE_META_CACHE.pop(next(iter(_ANGLE_META_CACHE)))
    _ANGLE_META_CACHE[key] = copy.deepcopy(meta)
    return meta


def _prepare_sunday_plan(bundle: dict, job: GenerationJob, request: dict, today: date | None = None) -> dict:
    current = _today(today)
    publication_sunday = request.get("publication_sunday")
    raw_fixtures = request.get("fixtures")
    if not isinstance(raw_fixtures, list) or not raw_fixtures:
        raw_ids = request.get("game_ids") or []
        raw_fixtures = [{"id": value} for value in raw_ids]
    game_ids = []
    for item in raw_fixtures:
        if isinstance(item, dict):
            game_ids.append(item.get("id"))
        else:
            game_ids.append(item)
    _checkpoint(job.id, 15, "Loading validated snapshot")
    _checkpoint(job.id, 30, "Verifying upcoming fixtures, dates and rounds")
    validation = _validate_selected_fixtures(
        bundle, publication_sunday, game_ids, current, expected_fixtures=raw_fixtures if isinstance(raw_fixtures, list) else None,
    )
    resolved = validation["resolved"]
    fixtures = [item["brief"] for item in validation["selected"]]
    week_start = resolved["week_start"].isoformat()
    _checkpoint(job.id, 48, "Evaluating all 30 Sunday concepts per selected matchup")
    evaluated = evaluate_sunday_concepts(bundle, fixtures, week_start, today=current)
    recommended_map = {
        int(row["fixture"]["id"]): {
            "primary_idea_id": row["recommended_primary"]["id"] if row["recommended_primary"] else None,
            "complementary_idea_id": row["recommended_complementary"]["id"] if row["recommended_complementary"] else None,
        }
        for row in evaluated["fixtures"]
    }
    explicit = request.get("angles") if isinstance(request.get("angles"), dict) else {}
    angle_choices: dict[str, dict] = {}
    for fixture in fixtures:
        fixture_id = int(fixture["id"])
        chosen = explicit.get(str(fixture_id)) if explicit.get(str(fixture_id)) is not None else explicit.get(fixture_id)
        if isinstance(chosen, dict):
            primary_id = chosen.get("primary_idea_id") or chosen.get("primary")
            secondary_id = chosen.get("complementary_idea_id") if "complementary_idea_id" in chosen else chosen.get("complementary")
            if primary_id is None:
                raise M7Error(f"Choose a primary angle for {_fixture_question(fixture)}.", status=422)
            concept_ids = {int(c["id"]): c for c in next(row["concepts"] for row in evaluated["fixtures"] if int(row["fixture"]["id"]) == fixture_id)}
            if int(primary_id) not in concept_ids:
                raise M7Error(f"Unknown Sunday concept {primary_id} for {_fixture_question(fixture)}.", status=422)
            if not concept_ids[int(primary_id)]["supported"]:
                raise M7Error(
                    f"Primary angle {primary_id} is unavailable for {_fixture_question(fixture)}: {concept_ids[int(primary_id)]['blocked_reason']}",
                    status=422, code="unavailable_evidence",
                )
            if secondary_id not in (None, "", 0, "0"):
                if int(secondary_id) == int(primary_id):
                    raise M7Error("Primary and complementary angles must be different.", status=422)
                if int(secondary_id) not in concept_ids:
                    raise M7Error(f"Unknown complementary concept {secondary_id} for {_fixture_question(fixture)}.", status=422)
                if not concept_ids[int(secondary_id)]["supported"]:
                    raise M7Error(
                        f"Complementary angle {secondary_id} is unavailable for {_fixture_question(fixture)}: {concept_ids[int(secondary_id)]['blocked_reason']}",
                        status=422, code="unavailable_evidence",
                    )
            angle_choices[str(fixture_id)] = {
                "primary_idea_id": int(primary_id),
                "complementary_idea_id": int(secondary_id) if secondary_id not in (None, "", 0, "0") else None,
            }
        else:
            rec = recommended_map.get(fixture_id) or {}
            if not rec.get("primary_idea_id"):
                raise M7Error(
                    f"No supported Sunday concept is available for {_fixture_question(fixture)}.",
                    status=422, code="unavailable_evidence",
                )
            angle_choices[str(fixture_id)] = rec
    _checkpoint(job.id, 64, "Building fixture-ordered basketball stories")
    return {
        "current": current,
        "resolved": resolved,
        "validation": validation,
        "fixtures": fixtures,
        "week_start": week_start,
        "evaluated": evaluated,
        "angle_choices": angle_choices,
        "recommended_map": recommended_map,
    }


def _create_sunday_project(bundle: dict, plan: dict, request: dict, *, checkpoint=None) -> tuple[Project, dict, dict]:
    checkpoint = checkpoint or (lambda progress, stage: None)
    current = plan.get("current") or _today()
    resolved = plan["resolved"]
    validation = plan["validation"]
    fixtures = plan["fixtures"]
    week_start = plan["week_start"]
    evaluated = plan["evaluated"]
    angle_choices = plan["angle_choices"]
    design = m5_render.normalize_design({}, SUNDAY_SERIES)
    project = None
    try:
        slides, chosen_concepts = build_sunday_slides(bundle, fixtures, angle_choices, week_start, design=design)
        first_chart = next((slide for slide in slides if slide.get("evidence")), None)
        cover = next((slide for slide in slides if slide.get("kind") == "cover"), None)
        evidence = first_chart.get("evidence") if first_chart else {}
        headline = (cover or {}).get("headline") or (evidence or {}).get("headline") or "Sunday Matchup Watch"
        subtitle = (cover or {}).get("subtitle") or ""
        name = plan.get("name_override") or (request.get("name") if isinstance(request.get("name"), str) and request.get("name").strip() else None)
        if not name:
            names = [f"{f.get('home_short')} vs {f.get('away_short')}" for f in fixtures]
            name = f"Sunday Matchup Watch · {' & '.join(names)}"[:200]
        config = {
            "m7": "sunday_preview",
            "publication_sunday": resolved["publication_sunday"].isoformat(),
            "week_start": week_start,
            "week_end": resolved["week_end"].isoformat(),
            "fixtures": [
                {
                    "id": f.get("id"), "date": f.get("date"), "round": f.get("round"),
                    "home_id": f.get("home_id"), "away_id": f.get("away_id"),
                    "home_short": f.get("home_short"), "away_short": f.get("away_short"),
                }
                for f in fixtures
            ],
            "angles": angle_choices,
        }
        project = Project.objects.create(
            name=m5_projects._text(name, 240),
            template_key="carousel",
            series=SUNDAY_SERIES,
            kind="carousel",
            snapshot=m5_projects._snapshot_for_bundle(bundle),
            data_bundle=bundle,
            config=config,
            design=design,
            slides=slides,
            evidence=m5_projects._public(evidence) if evidence else {},
            headline=headline,
            subtitle=subtitle,
            captions={},
            status="draft",
        )
        checkpoint(78, "Generating deterministic M6 captions, hashtags and alt text")
        m6_copy.generate_copy_for_project(project, overwrite_manual=True)
        project.refresh_from_db()
        checkpoint(88, "Validating claims, source, order, quiz separation and freshness")
        validation_report = validate_generated_project(
            project, bundle, series=SUNDAY_SERIES,
            expected_fixtures=[item["brief"] for item in validation["selected"]],
        )
        if not validation_report["ok"]:
            raise M7Error(
                "Generated Sunday Draft failed validation: " + " ".join(validation_report["issues"]),
                status=422, validation=validation_report,
            )
        validation_report["warnings"] = list(dict.fromkeys(
            list(validation_report.get("warnings") or [])
            + ["Tip times are shown as Time TBC where the source has no time."]
        ))
        m5_projects.create_revision(project, "save", note="Generated editable Sunday Preview Draft")
        checkpoint(95, "Finalizing editable Draft")
        result = {
            "series": SUNDAY_SERIES,
            "publication_sunday": resolved["publication_sunday"].isoformat(),
            "week_start": week_start,
            "week_end": resolved["week_end"].isoformat(),
            "fixtures": [
                {
                    "id": f.get("id"), "home": f.get("home_short"), "away": f.get("away_short"),
                    "date": f.get("date"), "round": f.get("round"), "time_label": f.get("time_label"),
                }
                for f in fixtures
            ],
            "angles": angle_choices,
            "evaluated_concepts_per_fixture": {
                str(row["fixture"]["id"]): row["evaluated_count"] for row in evaluated["fixtures"]
            },
            "headline": project.headline,
            "snapshot_id": project.snapshot_id,
            "validation": validation_report,
            "warnings": validation_report["warnings"],
            "project_id": project.id,
            "editor_url": f"/projects/{project.id}",
        }
        return project, validation_report, result
    except Exception:
        if project is not None and project.pk:
            try:
                project.delete()
            except Exception:  # noqa: BLE001
                pass
        raise




def build_sunday_draft(bundle: dict, job: GenerationJob, request: dict, today: date | None = None) -> tuple[Project, dict]:
    current = _today(today)
    plan = _prepare_sunday_plan(bundle, job, request, current)
    project, validation_report, result = _create_sunday_project(bundle, plan, request, checkpoint=lambda progress, stage: _checkpoint(job.id, progress, stage))
    return project, result


# ---------------------------------------------------------------------------
# Jobs: progress, cancellation, retry, idempotency
# ---------------------------------------------------------------------------

def serialize_job(job: GenerationJob) -> dict:
    project = job.project
    project_payload = None
    if project is not None:
        project_payload = {
            "id": project.id,
            "name": project.name,
            "series": project.series,
            "kind": project.kind,
            "status": project.status,
            "status_label": dict(Project.STATUSES).get(project.status, project.status),
            "headline": project.headline,
            "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
            "snapshot_id": project.snapshot_id,
            "editor_url": f"/projects/{project.id}",
        }
    package_payload = None
    try:
        pkg = job.m98_package if job.pk else None
    except Exception:  # noqa: BLE001
        pkg = None
    if pkg is not None:
        try:
            from analytics.services import m9_8_generate as _m98
            package_payload = _m98.serialize_package(pkg, light=True)
        except Exception:  # noqa: BLE001
            package_payload = None
    editor_url = f"/projects/{job.project_id}" if job.project_id else ((job.result or {}).get("editor_url") or (f"/packages?package={package_payload['id']}" if package_payload else ""))
    return {
        "id": job.id,
        "idempotency_key": job.idempotency_key,
        "series": job.series,
        "status": job.status,
        "status_label": dict(GenerationJob.STATUSES).get(job.status, job.status),
        "stage": job.stage,
        "progress": job.progress,
        "request": job.request_payload or {},
        "result": job.result or {},
        "project_id": job.project_id,
        "project": project_payload,
        "package_id": package_payload["id"] if package_payload else None,
        "package": package_payload,
        "editor_url": editor_url,
        "error": job.error or "",
        "cancel_requested": bool(job.cancel_requested),
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


def _canonical_request(payload: dict) -> str:
    return json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)


def create_job(series: str, idempotency_key: str, request_payload: dict | None) -> tuple[GenerationJob, bool]:
    series = str(series or "").strip().lower()
    if series not in (WEDNESDAY_SERIES, SUNDAY_SERIES):
        raise M7Error("series must be wednesday or sunday.", status=400)
    key = str(idempotency_key or "").strip()
    if not key or len(key) > 140:
        raise M7Error("A unique idempotency_key is required (max 140 characters).", status=400)
    if not isinstance(request_payload, dict):
        raise M7Error("request must be a JSON object.", status=400)
    with transaction.atomic():
        existing = GenerationJob.objects.filter(idempotency_key=key).first()
        if existing:
            if existing.series != series or _canonical_request(existing.request_payload) != _canonical_request(request_payload):
                raise M7Error(
                    "This idempotency_key was already used for a different generation request. Use a new key for a new attempt.",
                    status=409, code="idempotency_conflict",
                )
            return existing, False
        job = GenerationJob.objects.create(
            idempotency_key=key,
            series=series,
            status="queued",
            stage="Queued",
            progress=0,
            request_payload=request_payload,
        )
        return job, True


def cancel_job(job: GenerationJob) -> GenerationJob:
    job.refresh_from_db()
    if job.status == "completed":
        return job
    if job.status in ("failed", "cancelled"):
        return job
    if job.status == "queued":
        job.cancel_requested = True
        job.status = "cancelled"
        job.stage = "Cancelled before start"
        job.completed_at = timezone.now()
        job.progress = 0
        job.save()
        return job
    GenerationJob.objects.filter(pk=job.id).update(cancel_requested=True, stage="Cancelling…")
    job.refresh_from_db()
    return job


def retry_job(job: GenerationJob) -> GenerationJob:
    job.refresh_from_db()
    if job.status == "completed":
        return job
    job.status = "queued"
    job.stage = "Retry queued"
    job.progress = 0
    job.error = ""
    job.cancel_requested = False
    job.completed_at = None
    job.save()
    return job


def _checkpoint(job_id: int, progress: int, stage: str) -> None:
    GenerationJob.objects.filter(pk=job_id).update(progress=progress, stage=stage)
    if STAGE_DELAY:
        time.sleep(STAGE_DELAY)
    job = GenerationJob.objects.get(pk=job_id)
    if job.cancel_requested:
        raise M7Cancelled("Generation cancelled by user.")


def run_job(job_id: int) -> GenerationJob:
    job = GenerationJob.objects.filter(pk=job_id).first()
    if not job:
        raise M7Error("Generation job not found.", status=404)
    if job.status in ("completed", "cancelled"):
        return job
    claimed = GenerationJob.objects.filter(
        pk=job_id, status__in=("queued", "failed")
    ).update(status="running", stage="Starting", progress=5, error="", cancel_requested=False, completed_at=None)
    if not claimed:
        job.refresh_from_db()
        return job
    job.refresh_from_db()
    created_project = None
    try:
        payload = job.request_payload or {}
        _checkpoint(job.id, 10, "Loading validated data")
        bundle, mode, load_warnings = load_validated_bundle(refresh=bool(payload.get("refresh")))
        payload_request = payload.get("request") if isinstance(payload.get("request"), dict) else payload
        extra = {
            "data_status": data_status(bundle, mode, [w for w in load_warnings if w]),
        }
        from analytics.services import m9_8_generate
        if m9_8_generate.is_package_request(payload_request):
            created_project, result = m9_8_generate.build_package(bundle, job, payload_request)
        elif job.series == WEDNESDAY_SERIES:
            created_project, result = build_wednesday_draft(bundle, job, payload_request)
        elif job.series == SUNDAY_SERIES:
            created_project, result = build_sunday_draft(bundle, job, payload_request)
        else:
            raise M7Error(f"Unsupported generation series: {job.series}", status=400)
        # Final cancellation check before declaring the job complete.
        fresh = GenerationJob.objects.get(pk=job.id)
        if fresh.cancel_requested:
            if created_project is not None:
                created_project.delete()
            try:
                from analytics.services import m9_8_generate as _m98
                _m98.cleanup_result(result)
            except Exception:  # noqa: BLE001
                pass
            raise M7Cancelled("Generation cancelled by user.")
        result = {**result, **extra}
        job = GenerationJob.objects.get(pk=job.id)
        job.status = "completed"
        job.progress = 100
        job.stage = "Draft ready for review"
        job.result = result
        job.project = created_project
        job.error = ""
        job.completed_at = timezone.now()
        job.save()
        return job
    except M7Cancelled as exc:
        if created_project is not None and created_project.pk:
            try:
                created_project.delete()
            except Exception:  # noqa: BLE001
                pass
        job = GenerationJob.objects.get(pk=job.id)
        job.status = "cancelled"
        job.stage = "Cancelled"
        job.error = ""
        job.completed_at = timezone.now()
        job.save()
        return job
    except Exception as exc:  # noqa: BLE001
        if created_project is not None and created_project.pk:
            try:
                created_project.delete()
            except Exception:  # noqa: BLE001
                pass
        job = GenerationJob.objects.get(pk=job.id)
        job.status = "failed"
        job.stage = "Failed"
        job.error = str(exc)[:1500]
        job.completed_at = timezone.now()
        job.save()
        return job
