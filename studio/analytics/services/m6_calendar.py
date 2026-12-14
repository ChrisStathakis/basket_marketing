"""M6 project workflow helpers: statuses, reversible archive, scheduling,
Athens week/month calendar, search/filters, history and conflict warnings.
All scheduling and status changes are local and manual.
"""
from __future__ import annotations

import calendar as pycalendar
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from analytics.services import m3, m4_ideas, m5_projects, m6_copy
from content.models import Project
from exports.models import ExportVersion

ATHENS = ZoneInfo("Europe/Athens")
VALID_STATUSES = dict(Project.STATUSES)
ACTIVE_STATUSES = [key for key, _ in Project.STATUSES if key != "archived"]

_CATALOG_CACHE: dict = {}
_PROFILE_CACHE: dict = {}


def _extract_catalog(bundle: dict) -> dict:
    """Compact snapshot catalog used for calendar/search conflict profiles.

    The full frozen data bundle is multi-megabyte per project; loading it for every
    project made calendar/search endpoints take many seconds. Project profiles only
    need entity names/ids, fixtures and source labels, so one catalog per snapshot
    is cached in memory.
    """
    return {
        "_m6_catalog": True,
        "teams": [
            {"id": row.get("id"), "short": row.get("short"), "name": row.get("name")}
            for row in (bundle.get("teams") or [])
        ],
        "players": [
            {
                "id": row.get("id"),
                "name": row.get("name"),
                "last": row.get("last"),
                "qualified": row.get("qualified"),
                "team_short": row.get("team_short"),
            }
            for row in (bundle.get("players") or [])
        ],
        "fixtures": [
            {
                "id": row.get("id"),
                "home_id": row.get("home_id"),
                "away_id": row.get("away_id"),
                "home_short": row.get("home_short"),
                "home": row.get("home"),
                "away_short": row.get("away_short"),
                "away": row.get("away"),
            }
            for row in (bundle.get("fixtures") or [])
        ],
        "source": dict(bundle.get("source") or {}),
        "season": dict(bundle.get("season") or {}),
    }


def _catalog_for_project(project: Project) -> dict:
    deferred = project.get_deferred_fields() if hasattr(project, "get_deferred_fields") else set()
    key = ("snapshot", project.snapshot_id) if project.snapshot_id is not None else ("project", project.pk)
    cached = _CATALOG_CACHE.get(key)
    if cached is not None:
        return cached
    if "data_bundle" not in deferred:
        bundle = project.data_bundle if isinstance(project.data_bundle, dict) else {}
    else:
        bundle = (
            Project.objects.filter(pk=project.pk)
            .values_list("data_bundle", flat=True)
            .first()
            or {}
        )
        if not isinstance(bundle, dict):
            bundle = {}
    catalog = _extract_catalog(bundle)
    if len(_CATALOG_CACHE) >= 32:
        _CATALOG_CACHE.pop(next(iter(_CATALOG_CACHE)))
    _CATALOG_CACHE[key] = catalog
    return catalog


class M6CalendarError(RuntimeError):
    pass


def today_athens() -> date:
    return datetime.now(ATHENS).date()


def _revision_note(kind: str, note: str) -> None:
    pass


def set_status(project: Project, status: str) -> Project:
    status = str(status or "").strip().lower()
    if status not in VALID_STATUSES:
        raise M6CalendarError("Unknown status.")
    if status == "archived":
        return archive_project(project)
    if project.status == "archived":
        # Explicitly restoring by choosing an active status is a reversible unarchive.
        project.previous_status = ""
        project.archived_at = None
    if project.status == status:
        return project
    project.status = status
    project.save()
    m5_projects.create_revision(project, "status", note=f"Status changed to {VALID_STATUSES[status]}")
    cache.clear()
    return project


def archive_project(project: Project) -> Project:
    if project.status == "archived":
        return project
    project.previous_status = project.status if project.status in ACTIVE_STATUSES else "draft"
    project.status = "archived"
    project.archived_at = timezone.now()
    project.save()
    m5_projects.create_revision(project, "archive", note="Archived project")
    cache.clear()
    return project


def restore_project(project: Project) -> Project:
    if project.status != "archived":
        return project
    restored = project.previous_status if project.previous_status in ACTIVE_STATUSES else "draft"
    project.status = restored
    project.archived_at = None
    project.previous_status = ""
    project.save()
    m5_projects.create_revision(project, "archive", note=f"Restored from archive to {VALID_STATUSES[restored]}")
    cache.clear()
    return project


def parse_planned_date(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise M6CalendarError("planned_date must be YYYY-MM-DD or empty.") from exc


def schedule_project(project: Project, planned_date) -> Project:
    if project.status == "archived":
        raise M6CalendarError("Restore an archived project before scheduling it.")
    parsed = parse_planned_date(planned_date)
    if project.planned_date == parsed:
        return project
    project.planned_date = parsed
    project.save()
    if parsed:
        m5_projects.create_revision(project, "schedule", note=f"Planned for {parsed.isoformat()} (Europe/Athens)")
    else:
        m5_projects.create_revision(project, "schedule", note="Removed from the calendar")
    cache.clear()
    return project


def _norm(value: str) -> str:
    text = re.sub(r"[^a-z0-9 ]+", " ", str(value or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def project_profile(project: Project, bundle: dict | None = None) -> dict:
    profile_key = m6_copy._public_context_fingerprint(project) if getattr(project, "updated_at", None) else None
    if profile_key and profile_key in _PROFILE_CACHE:
        return _PROFILE_CACHE[profile_key]
    catalog = bundle if isinstance(bundle, dict) and bundle.get("_m6_catalog") else _catalog_for_project(project)
    slides = project.slides or [] if project.kind == "carousel" else []
    spec = None
    idea_key = None
    if project.kind == "single" and str(project.template_key).startswith("idea:"):
        idea_key = project.template_key
        try:
            spec = m4_ideas.get_spec(int(project.template_key.split(":", 1)[1]))
        except Exception:  # noqa: BLE001
            spec = None
    elif project.kind == "single":
        idea_key = project.template_key or None
        try:
            spec = {"title": m3.template_def(project.template_key).get("name")}
        except Exception:  # noqa: BLE001
            spec = None
    elif project.kind == "carousel":
        for slide in slides:
            if slide.get("kind") == "reveal":
                continue
            key = str(slide.get("template_key") or "")
            if key.startswith("idea:"):
                idea_key = key
                try:
                    spec = m4_ideas.get_spec(int(key.split(":", 1)[1]))
                except Exception:  # noqa: BLE001
                    spec = None
                break
    idea_title = (spec or {}).get("title") or ""
    context = m6_copy._public_context(project, catalog)
    players = sorted({str(p.get("name") or p.get("last") or "").strip() for p in context.get("players") or [] if (p.get("name") or p.get("last"))})
    teams = sorted(set(context.get("teams") or []))
    fixture_ids: set[int] = set()
    if project.kind == "carousel":
        for slide in slides:
            config = slide.get("config") or {}
            if config.get("game_id"):
                try:
                    fixture_ids.add(int(config["game_id"]))
                except (TypeError, ValueError):
                    pass
    else:
        config = project.config or {}
        if config.get("game_id"):
            try:
                fixture_ids.add(int(config["game_id"]))
            except (TypeError, ValueError):
                pass
    fixtures = {int(row["id"]): row for row in (catalog.get("fixtures") or []) if row.get("id") is not None}
    pair_keys: set[str] = set()
    matchup_labels: list[str] = []
    for fixture_id in fixture_ids:
        fixture = fixtures.get(fixture_id)
        if not fixture:
            continue
        home_id = fixture.get("home_id")
        away_id = fixture.get("away_id")
        if home_id is not None and away_id is not None:
            pair = tuple(sorted((int(home_id), int(away_id))))
            pair_keys.add(f"{pair[0]}-{pair[1]}")
        label = f"{fixture.get('home_short') or fixture.get('home')} vs {fixture.get('away_short') or fixture.get('away')}"
        if label not in matchup_labels:
            matchup_labels.append(label)
    # Also detect fixture matchup from cover items (covers store display titles, not ids).
    if project.kind == "carousel" and project.series == "sunday":
        for title in m6_copy._fixture_titles(project):
            sides = [side.strip().lower() for side in title.split(" vs ", 1)]
            if len(sides) == 2:
                matched = [
                    fixture for fixture in (catalog.get("fixtures") or [])
                    if str(fixture.get("home_short") or "").lower() == sides[0]
                    and str(fixture.get("away_short") or "").lower() == sides[1]
                ]
                if matched:
                    fixture = matched[0]
                    fixture_ids.add(int(fixture["id"]))
                    if fixture.get("home_id") is not None and fixture.get("away_id") is not None:
                        pair = tuple(sorted((int(fixture["home_id"]), int(fixture["away_id"]))))
                        pair_keys.add(f"{pair[0]}-{pair[1]}")
                    if title not in matchup_labels:
                        matchup_labels.append(title)
        # If the same pair appears reversed, normalize pair keys too.
        for fixture in catalog.get("fixtures") or []:
            label = f"{fixture.get('home_short')} vs {fixture.get('away_short')}"
            if label in matchup_labels and fixture.get("home_id") is not None and fixture.get("away_id") is not None:
                pair = tuple(sorted((int(fixture["home_id"]), int(fixture["away_id"]))))
                pair_keys.add(f"{pair[0]}-{pair[1]}")
    findings: set[str] = set()
    if project.kind == "carousel":
        for slide in slides:
            if slide.get("kind") == "reveal":
                continue
            ev = slide.get("evidence") or {}
            for item in ev.get("findings") or []:
                norm = _norm(item)
                if len(norm) >= 18:
                    findings.add(norm)
    else:
        ev = project.evidence if isinstance(project.evidence, dict) else {}
        for item in ev.get("findings") or []:
            norm = _norm(item)
            if len(norm) >= 18:
                findings.add(norm)
    headline_key = _norm(project.headline)
    if len(headline_key) >= 18:
        findings.add(headline_key)
    profile = {
        "idea_key": idea_key,
        "idea_title": idea_title,
        "topic": idea_title or project.headline or project.name,
        "players": players,
        "teams": teams,
        "fixture_ids": sorted(fixture_ids),
        "pair_keys": sorted(pair_keys),
        "matchup_labels": matchup_labels,
        "findings": sorted(findings),
    }
    if profile_key:
        if len(_PROFILE_CACHE) >= 256:
            _PROFILE_CACHE.pop(next(iter(_PROFILE_CACHE)))
        _PROFILE_CACHE[profile_key] = profile
    return profile


def _conflict_key(kind: str, ids: list[int], detail: str = "") -> str:
    raw = f"{kind}:{','.join(str(i) for i in sorted(set(ids)))}:{detail}"
    return f"{kind}-{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"


def _all_conflicts(projects: list[Project], bundle: dict) -> list[dict]:
    scheduled = [p for p in projects if p.status != "archived" and p.planned_date]
    scheduled.sort(key=lambda p: (p.planned_date, p.id))
    profiles = {p.id: project_profile(p) for p in scheduled}
    warnings: list[dict] = []
    seen_keys: set[str] = set()

    def add(kind: str, involved: list[Project], detail: str, message: str, dates: list[str]):
        key = _conflict_key(kind, [p.id for p in involved], detail)
        if key in seen_keys:
            return
        seen_keys.add(key)
        warnings.append({
            "key": key,
            "type": kind,
            "severity": "warning",
            "project_ids": [p.id for p in involved],
            "project_names": [p.name for p in involved],
            "dates": dates,
            "title": {
                "same_idea": "Same idea within four weeks",
                "repeated_player": "Repeated player within four weeks",
                "repeated_matchup": "Repeated matchup within four weeks",
                "repeated_findings": "Repeated finding within four weeks",
                "duplicate_assignment": "Duplicate assignment on the same date",
            }.get(kind, "Content conflict"),
            "message": message,
            "detail": detail,
        })

    for index, first in enumerate(scheduled):
        first_profile = profiles[first.id]
        for second in scheduled[index + 1:]:
            if abs((second.planned_date - first.planned_date).days) > 28:
                continue
            second_profile = profiles[second.id]
            pair_dates = [first.planned_date.isoformat(), second.planned_date.isoformat()]
            pair_ids = [first.id, second.id]
            if first_profile["idea_key"] and first_profile["idea_key"] == second_profile["idea_key"]:
                detail = first_profile["idea_key"]
                label = first_profile["idea_title"] or first_profile["idea_key"]
                add(
                    "same_idea", [first, second], detail,
                    f"“{label}” is assigned to {first.name} and {second.name} within four weeks.",
                    pair_dates,
                )
            shared_players = sorted(set(first_profile["players"]) & set(second_profile["players"]))
            if shared_players:
                detail = "|".join(shared_players)
                add(
                    "repeated_player", [first, second], detail,
                    f"Repeated player coverage ({', '.join(shared_players)}) appears in {first.name} and {second.name} within four weeks.",
                    pair_dates,
                )
            shared_pairs = set(first_profile["pair_keys"]) & set(second_profile["pair_keys"])
            shared_fixtures = set(first_profile["fixture_ids"]) & set(second_profile["fixture_ids"])
            if shared_pairs or shared_fixtures:
                labels = sorted(set(first_profile["matchup_labels"]) & set(second_profile["matchup_labels"])) or sorted(set(first_profile["matchup_labels"] + second_profile["matchup_labels"]))
                detail = "|".join(sorted(shared_pairs)) or "|".join(str(x) for x in sorted(shared_fixtures))
                add(
                    "repeated_matchup", [first, second], detail,
                    f"Repeated matchup ({', '.join(labels) or detail}) appears in {first.name} and {second.name} within four weeks.",
                    pair_dates,
                )
            shared_findings = sorted(set(first_profile["findings"]) & set(second_profile["findings"]))
            if shared_findings:
                detail = "|".join(shared_findings[:2])
                add(
                    "repeated_findings", [first, second], detail,
                    f"Repeated finding appears in {first.name} and {second.name} within four weeks: “{shared_findings[0][:90]}”.",
                    pair_dates,
                )
    # Duplicate assignments: more than one active project on the same planned date.
    by_date: dict[date, list[Project]] = {}
    for project in scheduled:
        by_date.setdefault(project.planned_date, []).append(project)
    for planned, rows in sorted(by_date.items()):
        if len(rows) > 1:
            detail = planned.isoformat()
            add(
                "duplicate_assignment", rows, detail,
                f"{len(rows)} projects are assigned to {planned.isoformat()} (Europe/Athens).",
                [planned.isoformat()],
            )
    return warnings


def visible_conflicts(projects: list[Project], bundle: dict | None = None) -> list[dict]:
    all_rows = _all_conflicts(projects, bundle or {})
    dismissed: set[str] = set()
    for project in projects:
        for key in project.dismissed_warnings or []:
            dismissed.add(str(key))
    return [row for row in all_rows if row["key"] not in dismissed]


def dismiss_conflict(key: str) -> dict:
    key = str(key or "").strip()
    if not key:
        raise M6CalendarError("A warning key is required.")
    projects = list(
        Project.objects.exclude(status="archived").exclude(planned_date__isnull=True).defer("data_bundle")
    )
    all_rows = _all_conflicts(projects, {})
    row = next((item for item in all_rows if item["key"] == key), None)
    target_ids = set(row["project_ids"]) if row else set()
    updated = []
    for project in Project.objects.filter(id__in=target_ids) if target_ids else Project.objects.none():
        current = list(project.dismissed_warnings or [])
        if key not in current:
            current.append(key)
            project.dismissed_warnings = current
            project.save(update_fields=["dismissed_warnings"])
            updated.append(project.id)
    if not target_ids:
        # Keep a dismissals record on projects that reference the key if provided by caller.
        for project in Project.objects.only("id", "dismissed_warnings").exclude(status="archived"):
            current = list(project.dismissed_warnings or [])
            if key in current:
                return {"ok": True, "dismissed": True, "key": key, "project_ids": [project.id]}
    return {"ok": True, "dismissed": bool(row or updated), "key": key, "project_ids": sorted(updated or target_ids)}


def _project_brief(project: Project, bundle: dict) -> dict:
    status_label = VALID_STATUSES.get(project.status, project.status)
    return {
        "id": project.id,
        "name": project.name,
        "kind": project.kind,
        "series": project.series,
        "status": project.status,
        "status_label": status_label,
        "planned_date": project.planned_date.isoformat() if project.planned_date else None,
        "archived_at": project.archived_at.isoformat() if project.archived_at else None,
        "is_archived": project.status == "archived",
        "headline": project.headline,
        "subtitle": project.subtitle,
        "snapshot_id": project.snapshot_id,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "claims_stale": bool(project.claims_stale),
    }


def _light_copy_meta(project: Project) -> dict:
    """Fast project-list copy metadata without materializing the full frozen bundle."""
    copy_data = project.copy_data if isinstance(project.copy_data, dict) else {}
    captions = project.captions if isinstance(project.captions, dict) else {}
    warnings: list[str] = []
    validation = copy_data.get("validation") if isinstance(copy_data.get("validation"), dict) else None
    if validation:
        warnings.extend(str(issue) for issue in (validation.get("issues") or []))
    else:
        texts = [captions.get("instagram") or "", captions.get("facebook") or ""]
        alt_texts = copy_data.get("alt_texts") if isinstance(copy_data.get("alt_texts"), dict) else {}
        texts.extend(str(value or "") for value in alt_texts.values())
        found: list[str] = []
        for text in texts:
            for phrase in m6_copy._is_public_internal(str(text)):
                found.append(phrase)
        if found:
            warnings.append("Internal/editor language found in public copy: " + "; ".join(sorted(set(found))))
    manual = m6_copy._manual_flags(project)
    generated_for = copy_data.get("generated_for_signature")
    has_manual = (
        any(bool(manual.get(key)) for key in ("instagram", "facebook", "engagement_question", "hashtags", "source_attribution"))
        or bool(manual.get("alt_texts"))
    )
    stale = bool(generated_for and has_manual and generated_for != m6_copy.copy_signature(project))
    if stale or project.claims_stale:
        message = "Manual public copy was generated from earlier evidence/slide order. Review the suggested changes before export."
        if message not in warnings:
            warnings.append(message)
    return {"warnings": warnings, "stale": stale or bool(project.claims_stale)}


def list_projects(params: dict) -> dict:
    q = str(params.get("q") or "").strip().lower()
    series = str(params.get("series") or "").strip().lower()
    kind = str(params.get("kind") or "").strip().lower()
    status = str(params.get("status") or "").strip().lower()
    archived = str(params.get("archived") or "active").strip().lower()
    planned_filter = str(params.get("planned") or "").strip().lower()
    stale_filter = str(params.get("stale") or "").strip().lower()
    date_from = str(params.get("from") or "").strip()
    date_to = str(params.get("to") or "").strip()
    sort = str(params.get("sort") or "updated_desc").strip().lower()
    queryset = Project.objects.defer("data_bundle").annotate(
        _m6_export_versions=Count("export_versions", distinct=True),
        _m6_legacy_exports=Count("exports", distinct=True),
        _m6_revisions=Count("revisions", distinct=True),
    )
    if archived == "active":
        queryset = queryset.exclude(status="archived")
    elif archived == "archived":
        queryset = queryset.filter(status="archived")
    rows = []
    for project in queryset:
        profile = project_profile(project)
        if q:
            haystack = " ".join([
                project.name, project.headline, project.subtitle, project.template_key,
                profile["idea_title"], " ".join(profile["players"]), " ".join(profile["teams"]),
                " ".join(profile["matchup_labels"]), " ".join(profile["findings"][:5]),
            ]).lower()
            if q not in haystack:
                continue
        if series and project.series != series:
            continue
        if kind and project.kind != kind:
            continue
        if status and project.status != status:
            continue
        if planned_filter == "scheduled" and not project.planned_date:
            continue
        if planned_filter == "unscheduled" and project.planned_date:
            continue
        if stale_filter in ("1", "true", "yes") and not project.claims_stale:
            continue
        if date_from and (not project.planned_date or project.planned_date.isoformat() < date_from[:10]):
            continue
        if date_to and (not project.planned_date or project.planned_date.isoformat() > date_to[:10]):
            continue
        brief = _project_brief(project, {})
        copy_meta = _light_copy_meta(project)
        brief.update({
            "idea_key": profile["idea_key"],
            "idea_title": profile["idea_title"],
            "topic": profile["topic"],
            "players": profile["players"],
            "teams": profile["teams"],
            "matchups": profile["matchup_labels"],
            "template_name": (m3.template_def(project.template_key).get("name") if project.template_key in m3.TEMPLATE_ORDER else ("Carousel" if project.kind == "carousel" else project.template_key)),
            "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
            "export_count": getattr(project, "_m6_legacy_exports", None) if getattr(project, "_m6_legacy_exports", None) is not None else project.exports.count(),
            "export_version_count": getattr(project, "_m6_export_versions", None) if getattr(project, "_m6_export_versions", None) is not None else project.export_versions.count(),
            "revision_count": getattr(project, "_m6_revisions", None) if getattr(project, "_m6_revisions", None) is not None else project.revisions.count(),
            "copy_warnings": copy_meta["warnings"],
            "copy_stale": copy_meta["stale"],
            "evidence_signature": (project.evidence or {}).get("signature") if isinstance(project.evidence, dict) else None,
        })
        rows.append(brief)
    if sort == "updated_asc":
        rows.sort(key=lambda row: (row["updated_at"] or "", row["id"]))
    elif sort == "name":
        rows.sort(key=lambda row: (row["name"].lower(), row["id"]))
    elif sort == "planned_asc":
        rows.sort(key=lambda row: (row["planned_date"] is None, row["planned_date"] or "", row["id"]))
    elif sort == "planned_desc":
        rows.sort(key=lambda row: (row["planned_date"] is None, row["planned_date"] or "", row["id"]), reverse=False)
        rows.reverse()
    else:
        rows.sort(key=lambda row: (row["updated_at"] or "", row["id"]), reverse=True)
    return {"count": len(rows), "results": rows, "filters": params}


def _month_bounds(anchor: date) -> tuple[date, date]:
    first = anchor.replace(day=1)
    last_day = pycalendar.monthrange(first.year, first.month)[1]
    return first, date(first.year, first.month, last_day)


def calendar_payload(view: str = "week", anchor_value: str | None = None, series: str | None = None) -> dict:
    view = (view or "week").lower()
    if view not in ("week", "month"):
        raise M6CalendarError("view must be week or month.")
    today = today_athens()
    if anchor_value:
        try:
            anchor = date.fromisoformat(str(anchor_value)[:10])
        except ValueError as exc:
            raise M6CalendarError("date must be YYYY-MM-DD.") from exc
    else:
        anchor = today
    if view == "week":
        start = anchor - timedelta(days=anchor.weekday())
        end = start + timedelta(days=6)
        prev_anchor = start - timedelta(days=7)
        next_anchor = start + timedelta(days=7)
        label = f"{start.strftime('%d %b')} \u2013 {end.strftime('%d %b %Y')}"
        days_range = [start + timedelta(days=offset) for offset in range(7)]
    else:
        first, last = _month_bounds(anchor)
        start = first - timedelta(days=first.weekday())
        end = last + timedelta(days=6 - last.weekday())
        prev_anchor = (first - timedelta(days=1)).replace(day=1)
        next_anchor = (last + timedelta(days=1)).replace(day=1)
        label = first.strftime("%B %Y")
        days_range = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]

    all_projects = list(Project.objects.defer("data_bundle").order_by("id"))
    active = [project for project in all_projects if project.status != "archived"]
    active.sort(key=lambda project: (project.planned_date is None, project.planned_date or date.max, project.id))
    scheduled_in_range = [
        p for p in active
        if p.planned_date and start <= p.planned_date <= end and (not series or p.series == series)
    ]
    by_day: dict[date, list[Project]] = {}
    for project in scheduled_in_range:
        by_day.setdefault(project.planned_date, []).append(project)
    days = []
    weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for day in days_range:
        rows = by_day.get(day, [])
        weekday_index = day.weekday()
        series_slot = "wednesday" if weekday_index == 2 else ("sunday" if weekday_index == 6 else None)
        days.append({
            "date": day.isoformat(),
            "day": day.day,
            "weekday_short": day.strftime("%a"),
            "weekday": weekdays[weekday_index],
            "in_month": day.month == anchor.month and day.year == anchor.year if view == "month" else True,
            "in_range": first <= day <= last if view == "month" else start <= day <= end,
            "is_today": day == today,
            "series_slot": series_slot,
            "slot_label": "Wednesday Stat Drop" if series_slot == "wednesday" else ("Sunday Matchup Watch" if series_slot == "sunday" else ""),
            "projects": [_project_brief(project, {}) for project in rows],
            "duplicate_assignment": len(rows) > 1,
        })
    upcoming_slots = []
    cursor = today
    slot_end = today + timedelta(days=28)
    while cursor <= slot_end:
        if cursor.weekday() in (2, 6):
            slot_series = "wednesday" if cursor.weekday() == 2 else "sunday"
            slot_projects = [p for p in active if p.planned_date == cursor and (not series or p.series == series)]
            upcoming_slots.append({
                "date": cursor.isoformat(),
                "weekday": "Wednesday" if cursor.weekday() == 2 else "Sunday",
                "series": slot_series,
                "label": "Wednesday Stat Drop" if slot_series == "wednesday" else "Sunday Matchup Watch",
                "projects": [_project_brief(project, {}) for project in slot_projects],
            })
        cursor += timedelta(days=1)
    conflicts = visible_conflicts(all_projects, {})
    duplicate_assignments = [row for row in conflicts if row["type"] == "duplicate_assignment"]
    upcoming_projects = [
        _project_brief(project, {})
        for project in active
        if project.planned_date and project.planned_date >= today and (not series or project.series == series)
    ]
    upcoming_projects.sort(key=lambda row: (row["planned_date"] or "", row["id"]))
    unscheduled = [
        _project_brief(project, {})
        for project in active
        if not project.planned_date and (not series or project.series == series)
    ]
    recent_projects = sorted(
        active, key=lambda project: (project.updated_at or timezone.now(), project.id), reverse=True
    )[:8]
    recent_topics = []
    for project in recent_projects:
        profile = project_profile(project)
        recent_topics.append({
            "id": project.id,
            "name": project.name,
            "topic": profile["topic"],
            "headline": project.headline,
            "series": project.series,
            "status": project.status,
            "status_label": VALID_STATUSES.get(project.status, project.status),
            "planned_date": project.planned_date.isoformat() if project.planned_date else None,
            "updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "players": profile["players"],
            "matchups": profile["matchup_labels"],
        })
    status_counts = {key: 0 for key in VALID_STATUSES}
    for project in all_projects:
        status_counts[project.status] = status_counts.get(project.status, 0) + 1
    now_local = datetime.now(ATHENS)
    return {
        "view": view,
        "timezone": "Europe/Athens",
        "now_local": now_local.isoformat(),
        "today": today.isoformat(),
        "anchor_date": anchor.isoformat(),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "label": label,
        "prev_date": prev_anchor.isoformat(),
        "next_date": next_anchor.isoformat(),
        "series_filter": series or "",
        "days": days,
        "upcoming_slots": upcoming_slots,
        "upcoming_projects": upcoming_projects,
        "unscheduled_projects": unscheduled,
        "recent_topics": recent_topics,
        "conflicts": conflicts,
        "duplicate_assignments": duplicate_assignments,
        "status_counts": status_counts,
        "series_slots": {
            "wednesday": {"weekday": "Wednesday", "label": "Wednesday Stat Drop", "color": "orange"},
            "sunday": {"weekday": "Sunday", "label": "Sunday Matchup Watch", "color": "blue-turquoise"},
        },
    }


def project_history(project: Project) -> dict:
    revisions = project.revisions.all()
    versions = project.export_versions.all()
    timeline = []
    for revision in revisions:
        timeline.append({
            "kind": "revision",
            "id": f"revision-{revision.id}",
            "revision_id": revision.id,
            "event": revision.kind,
            "label": dict(project.revisions.model.KINDS).get(revision.kind, revision.kind),
            "note": revision.note,
            "created_at": revision.created_at.isoformat() if revision.created_at else None,
        })
    for version in versions:
        timeline.append({
            "kind": "export",
            "id": f"export-{version.id}",
            "export_id": version.id,
            "event": "export",
            "label": f"Export {version.format} ({version.status})",
            "note": f"{version.sequence_id} · {version.slide_count} slide(s) · {version.width}x{version.height}",
            "created_at": version.created_at.isoformat() if version.created_at else None,
            "status": version.status,
            "zip_url": f"/studio-exports/m6/{Path(version.zip_path).parent.name}/{Path(version.zip_path).name}" if version.zip_path else "",
        })
    timeline.sort(key=lambda row: row.get("created_at") or "", reverse=True)
    return {
        "project": _project_brief(project, project.data_bundle if isinstance(project.data_bundle, dict) else {}),
        "revisions": [
            {
                "id": row.id,
                "kind": row.kind,
                "kind_label": dict(row.KINDS).get(row.kind, row.kind),
                "note": row.note,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in revisions[:24]
        ],
        "exports": [
            {
                "id": version.id,
                "sequence_id": version.sequence_id,
                "format": version.format,
                "status": version.status,
                "width": version.width,
                "height": version.height,
                "slide_count": version.slide_count,
                "progress": version.progress,
                "error": version.error,
                "created_at": version.created_at.isoformat() if version.created_at else None,
                "completed_at": version.completed_at.isoformat() if version.completed_at else None,
            }
            for version in versions[:24]
        ],
        "timeline": timeline[:36],
    }


def dashboard_calendar_summary() -> dict:
    try:
        bundle = m3.get_current_bundle()
    except Exception:  # noqa: BLE001
        bundle = {}
    payload = calendar_payload("week")
    return {
        "today": payload["today"],
        "timezone": payload["timezone"],
        "upcoming_projects": payload["upcoming_projects"][:5],
        "upcoming_slots": payload["upcoming_slots"][:6],
        "unscheduled_count": len(payload["unscheduled_projects"]),
        "conflicts_count": len(payload["conflicts"]),
        "conflicts": payload["conflicts"][:4],
        "status_counts": payload["status_counts"],
        "recent_topics": payload["recent_topics"][:4],
    }
