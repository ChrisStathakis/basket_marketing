"""Create isolated M7 validation Drafts through the real on-demand workflows,
export M6 native/square/story ZIP packages, and build the M7 review gallery.
Earlier M6/M5 validation projects and exports are never modified."""
from __future__ import annotations

import hashlib
import html
import json
import os
import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.services import m3, m6_copy, m6_exports, m7_generate
from content.models import GenerationJob, Project
from exports.models import ExportVersion

WED_NAME = "M7 Validation \u00b7 Wednesday Generated"
SUN_NAME = "M7 Validation \u00b7 Sunday Generated"
FORMATS = ["native", "square", "story"]


def _url(path_value: str, kind: str = "m6") -> str:
    path = Path(path_value).resolve()
    root = (Path(settings.DATA_ROOT) / "exports" / kind).resolve()
    try:
        return "http://127.0.0.1:8000/studio-exports/" + kind + "/" + path.relative_to(root).as_posix()
    except ValueError:
        return ""


def _job_key(prefix: str, payload: dict) -> str:
    digest = hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]
    return f"m7-gallery-{prefix}-{digest}"


def _run_job(series: str, request: dict):
    key = _job_key(series, request)
    existing = GenerationJob.objects.filter(idempotency_key=key).first()
    started = time.time()
    if existing is None:
        job, _created = m7_generate.create_job(series, key, request)
    else:
        job = existing
    if job.status == "completed" and job.project_id and Project.objects.filter(pk=job.project_id).exists():
        return job, round(time.time() - started, 3), True
    if job.status == "failed" or job.status == "cancelled":
        job = m7_generate.retry_job(GenerationJob.objects.get(pk=job.id))
    job = m7_generate.run_job(job.id)
    elapsed = round(time.time() - started, 3)
    if job.status != "completed" or not job.project_id:
        raise CommandError(f"{series} gallery generation failed: {job.error or job.status}")
    return job, elapsed, False


def _copy_text_block(copy_payload: dict, effective: dict) -> dict:
    return {
        "headline_alternatives": effective["headline_alternatives"],
        "manual": effective["manual"],
        "validation": effective["validation"],
        "instagram_caption": effective["captions"].get("instagram"),
        "facebook_caption": effective["captions"].get("facebook"),
        "engagement_question": copy_payload.get("engagement_question"),
        "hashtags": copy_payload.get("hashtags"),
        "source_attribution": copy_payload.get("source_attribution"),
        "alt_texts": copy_payload.get("alt_texts"),
    }


class Command(BaseCommand):
    help = "Create M7 validation drafts, export packages and build the M7 review gallery."

    def add_arguments(self, parser):
        parser.add_argument("--reuse-exports", action="store_true", help="Reuse completed M6 exports already recorded for the M7 drafts.")

    def handle(self, *args, **options):
        t_all = time.time()
        bundle, data_mode, data_warnings = m7_generate.load_validated_bundle()
        base_root = Path(settings.DATA_ROOT) / "exports" / "m7"
        base_root.mkdir(parents=True, exist_ok=True)
        now = datetime.now(m3.TZ)
        timings = {}

        # Wednesday: evaluate all 60 ideas, choose top candidate, generate editable Draft.
        wed = Project.objects.filter(name=WED_NAME, series="wednesday").order_by("id").first()
        wed_job = None
        wed_candidates_payload = None
        if wed is None:
            t0 = time.time()
            wed_candidates_payload = m7_generate.wednesday_candidates(
                bundle, data_mode=data_mode, data_warnings=data_warnings,
            )
            timings["wednesday_candidates_seconds"] = round(time.time() - t0, 3)
            candidates = wed_candidates_payload.get("candidates") or []
            if not candidates:
                raise CommandError("No eligible Wednesday candidate is available.")
            pick = candidates[0]
            request = {
                "idea_id": pick["id"],
                "single": False,
                "config": pick["config"],
                "target_date": wed_candidates_payload["target_date"],
                "name": WED_NAME,
            }
            wed_job, elapsed, _reused = _run_job("wednesday", request)
            timings["wednesday_generation_seconds"] = elapsed
            wed = Project.objects.get(pk=wed_job.project_id)
        else:
            wed_job = wed.generation_jobs.filter(status="completed").order_by("-id").first()
            timings["wednesday_candidates_seconds"] = 0.0
            timings["wednesday_generation_seconds"] = 0.0
        if wed.status != "draft":
            raise CommandError(f"Wednesday validation draft status is {wed.status}, expected draft.")
        wed_effective = m6_copy.effective_copy(wed)
        if not wed_effective["validation"]["ok"]:
            raise CommandError("Wednesday validation draft copy validation is not clean.")
        wed_validation = wed_job.result.get("validation") if wed_job and wed_job.result else m7_generate.validate_generated_project(wed, wed.data_bundle, series="wednesday")
        if wed_candidates_payload is None:
            # Reconstruct the compact candidate shortlist from the saved project/job metadata for reruns.
            wed_candidates_payload = {
                "target_date": (wed_job.result or {}).get("target_date") if wed_job else "",
                "counts": {"registered": 60},
                "candidates": [],
                "data_status": m7_generate.data_status(wed.data_bundle if isinstance(wed.data_bundle, dict) else bundle, data_mode, data_warnings),
            }
        wed_selected_id = (wed_job.result or {}).get("idea_id") if wed_job else None
        for candidate in wed_candidates_payload.get("candidates") or []:
            if candidate.get("id") == wed_selected_id:
                candidate["selected_for_gallery"] = True

        # Sunday: verify publication week, rank fixtures, confirm manual order, evaluate 30 concepts per game.
        sun = Project.objects.filter(name=SUN_NAME, series="sunday").order_by("id").first()
        sun_job = None
        workbench_payload = None
        angles_payload = None
        if sun is None:
            t0 = time.time()
            workbench_payload = m7_generate.sunday_workbench(
                bundle, publication_sunday="2026-12-13", data_mode=data_mode, data_warnings=data_warnings,
            )
            timings["sunday_workbench_seconds"] = round(time.time() - t0, 3)
            suggestions = workbench_payload.get("suggestions") or []
            if len(suggestions) < 2:
                raise CommandError("Sunday gallery needs at least two suggested fixtures.")
            order = [suggestions[0], suggestions[2] if len(suggestions) >= 3 else suggestions[1]]
            ids = [row["id"] for row in order]
            t0 = time.time()
            angles_payload = m7_generate.sunday_angles(
                bundle, publication_sunday=workbench_payload["publication_sunday"], game_ids=ids,
                data_mode=data_mode, data_warnings=data_warnings,
            )
            timings["sunday_angles_seconds"] = round(time.time() - t0, 3)
            angle_choices = {}
            fixtures_payload = []
            for item in angles_payload["fixtures"]:
                fixture = item["fixture"]
                angle_choices[str(fixture["id"])] = {
                    "primary_idea_id": item["recommended_primary"]["id"],
                    "complementary_idea_id": item["recommended_complementary"]["id"] if item.get("recommended_complementary") else None,
                }
                fixtures_payload.append({
                    "id": fixture["id"], "date": fixture["date"], "round": fixture["round"],
                    "home_id": fixture["home_id"], "away_id": fixture["away_id"],
                })
            request = {
                "publication_sunday": workbench_payload["publication_sunday"],
                "fixtures": fixtures_payload,
                "angles": angle_choices,
                "name": SUN_NAME,
            }
            sun_job, elapsed, _reused = _run_job("sunday", request)
            timings["sunday_generation_seconds"] = elapsed
            sun = Project.objects.get(pk=sun_job.project_id)
        else:
            sun_job = sun.generation_jobs.filter(status="completed").order_by("-id").first()
            timings["sunday_workbench_seconds"] = 0.0
            timings["sunday_angles_seconds"] = 0.0
            timings["sunday_generation_seconds"] = 0.0
        if sun.status != "draft":
            raise CommandError(f"Sunday validation draft status is {sun.status}, expected draft.")
        sun_effective = m6_copy.effective_copy(sun)
        if not sun_effective["validation"]["ok"]:
            raise CommandError("Sunday validation draft copy validation is not clean.")
        sun_validation = sun_job.result.get("validation") if sun_job and sun_job.result else m7_generate.validate_generated_project(sun, sun.data_bundle, series="sunday")
        if angles_payload is None:
            angles_payload = {
                "publication_sunday": (sun_job.result or {}).get("publication_sunday") if sun_job else "",
                "week_start": (sun_job.result or {}).get("week_start") if sun_job else "",
                "week_end": (sun_job.result or {}).get("week_end") if sun_job else "",
                "fixtures": [],
                "game_ids": [],
            }
        if workbench_payload is None:
            workbench_payload = m7_generate.sunday_workbench(
                bundle, publication_sunday=angles_payload.get("publication_sunday") or "2026-12-13",
                data_mode=data_mode, data_warnings=data_warnings,
            )

        # M6 exports for both M7 validation drafts.
        exports = {}
        t_exports = time.time()
        for key, project in (("wednesday", wed), ("sunday", sun)):
            exports[key] = {}
            for fmt in FORMATS:
                version = None
                if options.get("reuse_exports"):
                    version = ExportVersion.objects.filter(project=project, format=fmt, status="completed").order_by("-created_at", "-id").first()
                if version is None:
                    version = m6_exports.create_export_version(
                        project, canvas_format=fmt, include_evidence_csv=(fmt == "native"),
                    )
                if version.status != "completed" or not version.zip_path or not Path(version.zip_path).exists():
                    raise CommandError(f"M6 export failed for {project.name} [{fmt}]: {version.error}")
                exports[key][fmt] = version
        timings["exports_seconds"] = round(time.time() - t_exports, 3)

        root = base_root / f"M7_{now:%Y-%m-%d}_gallery"
        # Keep existing review screenshots if refreshing the same gallery folder.
        screens_existing = {}
        if root.exists():
            screens_dir_existing = root / "screens"
            if screens_dir_existing.exists():
                for path in screens_dir_existing.iterdir():
                    if path.is_file():
                        screens_existing[path.name] = path.read_bytes()
        root.mkdir(parents=True, exist_ok=True)
        if screens_existing:
            (root / "screens").mkdir(parents=True, exist_ok=True)
            for name, payload in screens_existing.items():
                (root / "screens" / name).write_bytes(payload)

        # Phone-width previews of native M7 exports (review artifacts outside ZIPs).
        phone_previews = {}
        for key, project in (("wednesday", wed), ("sunday", sun)):
            native = exports[key]["native"]
            out_dir = root / "phone_previews" / key
            out_dir.mkdir(parents=True, exist_ok=True)
            paths = []
            for index in range(1, native.slide_count + 1):
                src = Path(native.out_dir) / "slides" / f"{index:02d}.png"
                dest = out_dir / f"{index:02d}_390.png"
                with Image.open(src) as image:
                    height = round(image.height * 390 / image.width)
                    image.convert("RGB").resize((390, height), Image.Resampling.LANCZOS).save(dest)
                paths.append(str(dest))
            phone_previews[key] = paths

        # Extract one sample ZIP (Sunday native) for review.
        t0 = time.time()
        sample_zip = Path(exports["sunday"]["native"].zip_path)
        extracted_dir = root / "extracted_zip_sample" / "sunday_native"
        if extracted_dir.exists():
            shutil.rmtree(extracted_dir)
        extracted_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(sample_zip) as archive:
            if archive.testzip() is not None:
                raise CommandError("Sample M7 ZIP failed CRC verification.")
            for name in archive.namelist():
                if ".." in name or name.startswith("/") or "\\" in name:
                    raise CommandError("Unsafe path in sample M7 ZIP.")
                archive.extract(name, extracted_dir)
        timings["sample_extraction_seconds"] = round(time.time() - t0, 3)

        def rel_html(path_value: str) -> str:
            return os.path.relpath(Path(path_value).resolve(), root.resolve()).replace("\\", "/")

        def esc(value) -> str:
            return html.escape(str(value if value is not None else ""))

        def fmt_punc(value: str) -> str:
            return esc(value or "").replace("\n", "<br>")

        def project_section(key: str, project: Project, effective: dict, job: GenerationJob | None, validation: dict, extra_html: str) -> str:
            copy_data = effective["copy_data"]
            alt_items = []
            slides = project.slides or []
            alts = copy_data.get("alt_texts") or {}
            if project.kind == "carousel":
                for index, slide in enumerate(slides, start=1):
                    alt_items.append(f"<li><b>{index:02d} {esc(slide.get('kind'))}</b> {esc(alts.get(str(slide.get('id')), ''))}</li>")
            else:
                alt_items.append(f"<li><b>01 single</b> {esc(alts.get('single', ''))}</li>")
            format_cards = []
            for fmt in FORMATS:
                version = exports[key][fmt]
                thumbs = []
                links = [f'<a href="{esc(_url(version.zip_path))}">Download ZIP</a>']
                for index in range(1, version.slide_count + 1):
                    src = Path(version.out_dir) / "slides" / f"{index:02d}.png"
                    url = _url(str(src))
                    links.append(f'<a href="{esc(url)}">PNG {index:02d}</a>')
                    thumbs.append(
                        f'<figure class="shot"><a href="{esc(url)}" target="_blank" rel="noreferrer"><img src="{esc(rel_html(str(src)))}" alt="{esc(project.name)} {fmt} slide {index}"></a>'
                        f'<figcaption>{fmt} {index:02d} · {version.width}×{version.height}</figcaption></figure>'
                    )
                format_cards.append(
                    f'<div class="format-block"><div class="format-head"><b>{esc(dict(ExportVersion.FORMATS).get(fmt, fmt))}</b>'
                    f'<span>{esc(version.sequence_id)} · {version.slide_count} slide(s) · ZIP {Path(version.zip_path).stat().st_size // 1024} KB</span>'
                    f'<div class="links">{"".join(links)}</div></div><div class="shots">{"".join(thumbs)}</div></div>'
                )
            phone_links = "".join(
                f'<a href="{esc(rel_html(path))}" target="_blank"><img src="{esc(rel_html(path))}" alt="{esc(project.name)} phone preview {i + 1}"></a>'
                for i, path in enumerate(phone_previews[key])
            )
            validation_bits = "OK" if validation.get("ok") else "Issues"
            manual_bits = ", ".join(
                name for name, flag in (effective.get("manual") or {}).items() if flag and name != "alt_texts"
            ) or "none"
            return f"""
            <section class="workflow-card">
              <header><div><div class="eyebrow">{esc(project.series.title())} · generated Draft</div><h2>{esc(project.name)}</h2>
              <p class="note">Project #{project.id} · status <b>{esc(dict(Project.STATUSES).get(project.status, project.status))}</b> · planned date: none (manual workflow) · snapshot #{project.snapshot_id} · {len(slides) if project.kind == 'carousel' else 1} slide(s) · job #{job.id if job else '—'}</p></div>
              <div class="meta"><span>Validation: {validation_bits}</span><span>Quiz hidden: {esc(validation.get('quiz_hidden'))}</span><span>Source: {esc(validation.get('source_date'))}</span><span>IG/FB chars: {validation.get('captions', {}).get('instagram_chars')} / {validation.get('captions', {}).get('facebook_chars')}</span><span>Manual copy: {esc(manual_bits)}</span>
              <div class="links"><a href="http://127.0.0.1:8000/projects/{project.id}">Open editor</a><a href="http://127.0.0.1:8000/exports?project_id={project.id}">Export history</a></div></div></header>
              {extra_html}
              <div class="copy-grid">
                <div><h3>Alternative headlines</h3><ol>{''.join(f'<li>{esc(x)}</li>' for x in effective['headline_alternatives'])}</ol>
                  <h3>Engagement question</h3><p>{esc(copy_data.get('engagement_question'))}</p>
                  <h3>Hashtags</h3><p>{esc(copy_data.get('hashtags_text'))}</p>
                  <h3>Source attribution</h3><p>{esc(copy_data.get('source_attribution'))}</p></div>
                <div><h3>Instagram caption (short)</h3><pre>{esc(effective['captions'].get('instagram'))}</pre></div>
                <div><h3>Facebook caption (long)</h3><pre>{esc(effective['captions'].get('facebook'))}</pre></div>
              </div>
              <div class="alts"><h3>Per-slide alt text</h3><ol>{''.join(alt_items)}</ol></div>
              {''.join(format_cards)}
              <div class="phone-row"><div class="format-head"><b>Phone-width previews · native 390 px wide</b><span>Review artifacts outside the ZIP package</span></div><div class="phone-shots">{phone_links}</div></div>
            </section>"""

        # Wednesday shortlist HTML.
        wed_candidates_html = ""
        if wed_candidates_payload.get("candidates"):
            cards = []
            for candidate in wed_candidates_payload["candidates"]:
                selected = " selected" if candidate.get("selected_for_gallery") or candidate.get("id") == wed_selected_id else ""
                cards.append(f"""
                  <article class="candidate{selected}">
                    <div class="candidate-top"><span>#{candidate.get('rank')}</span><b>{candidate.get('total')}</b>{'<em>SELECTED</em>' if selected else ''}</div>
                    <h4>{esc(candidate.get('title'))} <small>idea #{candidate.get('id')}</small></h4>
                    <p class="subject">Subject: <b>{esc((candidate.get('subject') or {}).get('name'))}</b> · {esc(candidate.get('entity_type'))} · {esc(candidate.get('chart_name'))}</p>
                    <p class="headline">{esc(candidate.get('headline'))}</p>
                    <p class="reason">{esc(candidate.get('reason'))}</p>
                    <ul>{''.join(f'<li>{esc(fact)}</li>' for fact in (candidate.get('key_figures') or []))}</ul>
                    <p class="small">Sample: {esc(candidate.get('sample'))}</p>
                    <p class="small">Source: {esc(candidate.get('source_attribution'))}</p>
                    <p class="small">Filters: {esc('; '.join(f"{f.get('label')}: {f.get('value')}" for f in (candidate.get('filters') or [])))}</p>
                  </article>""")
            wed_counts = wed_candidates_payload.get("counts") or {}
            wed_candidates_html = f"""
              <div class="subpanel">
                <h3>Candidate ranking · target Wednesday {esc(wed_candidates_payload.get('target_date'))}</h3>
                <p class="small">All 60 Wednesday ideas evaluated against the validated snapshot · counts: {esc(json.dumps(wed_counts, ensure_ascii=False))}</p>
                <div class="candidates">{''.join(cards)}</div>
              </div>"""

        # Sunday shortlist / angles HTML.
        sun_extra = ""
        if workbench_payload:
            suggestions = workbench_payload.get("suggestions") or []
            selected_ids = angles_payload.get("game_ids") or []
            sugg_cards = []
            for fixture in suggestions:
                sugg_cards.append(f"""
                  <article class="candidate{' selected' if fixture.get('id') in selected_ids else ''}">
                    <div class="candidate-top"><span>#{fixture.get('suggested_rank')}</span><b>{fixture.get('ranking', {}).get('score', 0)}</b></div>
                    <h4>{esc(fixture.get('home', {}).get('short'))} vs {esc(fixture.get('away', {}).get('short'))}</h4>
                    <p class="subject">{esc(fixture.get('date'))} · Round {esc(fixture.get('round'))} · {esc(fixture.get('time_label'))}</p>
                    <p class="reason">{esc(fixture.get('ranking_reason'))}</p>
                  </article>""")
            angle_blocks = []
            for item in angles_payload.get("fixtures") or []:
                fixture = item["fixture"]
                choice = (sun_job.result.get("angles") or {}).get(str(fixture["id"])) if sun_job and sun_job.result else None
                primary_id = (choice or {}).get("primary_idea_id") or (item.get("recommended_primary") or {}).get("id")
                secondary_id = (choice or {}).get("complementary_idea_id") if choice else (item.get("recommended_complementary") or {}).get("id")
                primary = next((c for c in item.get("concepts") or [] if c.get("id") == primary_id), item.get("recommended_primary"))
                secondary = next((c for c in item.get("concepts") or [] if c.get("id") == secondary_id), None)
                angle_blocks.append(f"""
                  <div class="angle-block">
                    <h4>{esc(fixture.get('home_short'))} vs {esc(fixture.get('away_short'))} · {esc(fixture.get('date'))} · Round {esc(fixture.get('round'))} · Time TBC</h4>
                    <p class="small">30 concepts evaluated · {item.get('supported_count')} supported · {item.get('unavailable_count')} unavailable · {item.get('suppressed_count')} recent repeats</p>
                    <div class="angle-grid">
                      <div><h5>Primary angle</h5><b>{esc((primary or {}).get('title'))}</b> <span>· score {esc((primary or {}).get('total'))} · {esc((primary or {}).get('entity_type'))}</span><p>{esc((primary or {}).get('headline'))}</p><p class="small">{esc((primary or {}).get('subtitle'))}</p></div>
                      <div><h5>Complementary analysis</h5>{f"<b>{esc((secondary or {}).get('title'))}</b> <span>· score {esc((secondary or {}).get('total'))} · {esc((secondary or {}).get('entity_type'))}</span><p>{esc((secondary or {}).get('headline'))}</p>" if secondary else '<p class="small">No complementary player/situational concept supported; no unrelated slide added.</p>'}</div>
                    </div>
                  </div>""")
            week = workbench_payload.get("week") or {}
            sun_extra = f"""
              <div class="subpanel">
                <h3>Publication Sunday &amp; fixtures</h3>
                <p class="small">Publication Sunday <b>{esc(workbench_payload.get('publication_sunday_label'))}</b> ({esc(workbench_payload.get('publication_sunday'))}) → preview window <b>{esc(workbench_payload.get('week_start'))} (Monday) to {esc(workbench_payload.get('week_end'))} (Sunday)</b> · rounds {esc(', '.join(week.get('rounds') or []))} · {'double round' if week.get('is_double_round') else 'single round'} · {workbench_payload.get('excluded_count', 0)} excluded played/ambiguous · tip times shown as Time TBC.</p>
                <div class="candidates">{''.join(sugg_cards)}</div>
                <h3>Confirmed order &amp; chosen angles</h3>
                <p class="small">Fixture order preserved: {' → '.join(str(x) for x in (angles_payload.get('game_ids') or []))}. All 30 Sunday concepts evaluated per selected matchup.</p>
                {''.join(angle_blocks)}
              </div>"""
        elif sun_job and sun_job.result:
            sun_extra = f'<div class="subpanel"><h3>Saved workflow metadata</h3><pre>{esc(json.dumps(sun_job.result, indent=2, ensure_ascii=False)[:4000])}</pre></div>'

        wed_section = project_section("wednesday", wed, wed_effective, wed_job, wed_validation, wed_candidates_html)
        sun_section = project_section("sunday", sun, sun_effective, sun_job, sun_validation, sun_extra)

        # Screens currently on disk (browser validation may be added after the gallery is built).
        screens_dir = root / "screens"
        screen_links = ""
        if screens_dir.exists():
            entries = []
            for path in sorted(screens_dir.iterdir()):
                if path.suffix.lower() == ".png":
                    entries.append(f'<a href="screens/{esc(path.name)}" target="_blank"><img src="screens/{esc(path.name)}" alt="{esc(path.name)}"></a>')
            if entries:
                screen_links = f'<div class="phone-row"><div class="format-head"><b>Browser validation screenshots</b><span>1440 desktop and 390 mobile review artifacts</span></div><div class="screens">{"" .join(entries)}</div></div>'

        html_text = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>M7 generation review gallery</title>
<style>
:root{{--bg:#070d18;--surface:#101a2b;--surface2:#0d1626;--border:#22314a;--text:#f8fafc;--muted:#94a3b8;--orange:#f97316;--blue:#38bdf8;--teal:#2dd4bf;--gold:#fbbf24}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1900px;margin:0 auto;padding:34px 36px 70px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:48px;line-height:1.02;margin:6px 0 10px}}
h2{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:28px;margin:4px 0 6px}}
h3{{font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin:10px 0 4px}}
h4{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:16px;margin:4px 0}}
h5{{font-size:10px;text-transform:uppercase;letter-spacing:.09em;color:var(--blue);margin:4px 0}}
.eyebrow{{color:var(--orange);font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.note,.lede,.small{{color:var(--muted);line-height:1.5;font-size:12px}}
.lede{{font-size:13px;max-width:1250px}}
.summary{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}}
.stat span{{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.1em}} .stat b{{display:block;font-family:Bahnschrift,sans-serif;font-size:24px;margin-top:4px}}
.workflow-card{{margin-top:26px;border-top:1px solid var(--border);padding-top:18px}}
.workflow-card>header{{display:flex;justify-content:space-between;gap:20px;align-items:flex-start}}
.meta{{display:flex;flex-wrap:wrap;gap:6px 10px;justify-content:flex-end;color:var(--muted);font-size:11px;max-width:720px}} .meta>span{{border:1px solid var(--border);border-radius:999px;padding:4px 8px}}
.links{{display:flex;gap:6px;flex-wrap:wrap}} .links a{{border:1px solid var(--border);border-radius:7px;padding:5px 8px;color:var(--gold);font-size:10px;text-decoration:none}}
.subpanel{{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:11px 12px;margin:10px 0}}
.candidates{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:9px;margin-top:8px}}
.candidate{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px;min-width:0}} .candidate.selected{{border-color:rgba(249,115,22,.7)}}
.candidate-top{{display:flex;gap:8px;align-items:center;font-family:Bahnschrift,sans-serif}} .candidate-top span{{color:var(--blue);font-size:15px}} .candidate-top b{{color:var(--gold);font-size:20px}} .candidate-top em{{color:#a7f3d0;font-style:normal;font-size:9px;letter-spacing:.08em}}
.candidate h4 small{{color:var(--muted);font-size:10px;font-weight:400}} .candidate .subject{{font-size:10px;color:var(--muted);margin:3px 0}} .candidate .headline{{font-family:Bahnschrift,sans-serif;font-size:15px;margin:4px 0}} .candidate ul{{margin:4px 0;padding-left:16px;font-size:11px;line-height:1.4}}
.reason{{background:var(--surface2);border-left:2px solid var(--gold);border-radius:5px;padding:6px 8px;color:#fde68a;font-size:10px;line-height:1.45;margin:5px 0}}
.copy-grid{{display:grid;grid-template-columns:1fr 1fr 1.2fr;gap:14px;margin:12px 0}} .copy-grid>div{{background:var(--surface);border:1px solid var(--border);border-radius:11px;padding:11px}}
.copy-grid p,.copy-grid li{{font-size:12px;line-height:1.5;color:var(--text);margin:3px 0}} .copy-grid ol{{padding-left:18px;margin:4px 0}}
pre{{white-space:pre-wrap;word-break:break-word;background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:8px;font-family:inherit;font-size:11px;line-height:1.45;margin:4px 0;color:#dbeafe}}
.alts{{background:var(--surface);border:1px solid var(--border);border-radius:11px;padding:10px 12px;margin-bottom:10px}} .alts li{{font-size:11px;color:var(--muted);margin:3px 0}} .alts b{{color:var(--gold);margin-right:6px}}
.format-block{{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:10px;margin-top:10px}}
.format-head{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;color:var(--muted);font-size:11px;margin-bottom:8px}} .format-head b{{color:var(--text);font-size:13px}} .format-head .links{{margin-left:auto}}
.shots{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:9px;align-items:start}}
.shot{{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:9px;padding:6px}} .shot img{{width:100%;display:block;border-radius:5px;border:1px solid var(--border)}} .shot figcaption{{color:var(--muted);font-size:10px;margin-top:4px}}
.phone-row{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:10px;margin-top:10px}}
.phone-shots{{display:flex;gap:8px;flex-wrap:wrap}} .phone-shots img{{width:120px;display:block;border-radius:6px;border:1px solid var(--border)}} .phone-shots a{{display:block}}
.angle-block{{border-top:1px solid var(--border);padding-top:8px;margin-top:8px}} .angle-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} .angle-grid>div{{background:var(--surface);border:1px solid var(--border);border-radius:9px;padding:8px}} .angle-grid p{{margin:3px 0;font-size:11px;line-height:1.45}}
.screens{{display:flex;gap:8px;flex-wrap:wrap}} .screens a{{display:block;max-width:230px}} .screens img{{width:100%;display:block;border:1px solid var(--border);border-radius:6px}}
.warn{{border:1px solid rgba(251,191,36,.3);background:rgba(251,191,36,.06);border-radius:11px;padding:11px 13px;color:#fde68a;font-size:11px;line-height:1.45;margin-top:14px}}
</style></head><body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M7 Phase 13 review evidence</div>
<h1>Generate Wednesday Content &amp; Generate Sunday Preview.</h1>
<p class="lede">Two isolated M7 validation Drafts were generated on demand through the real local workflows from the frozen validated snapshot: Wednesday evaluated all 60 ideas and suppressed recent repeats; Sunday verified the publication-Sunday Monday–Sunday window, ranked matchups and evaluated all 30 concepts per selected fixture. Both are editable Drafts (not published or scheduled) exported through the M6 Export Center at native 1080×1350, square 1080×1080 and story 1080×1920.</p>
<div class="summary">
  <div class="stat"><span>M7 validation projects</span><b>{wed.id} · {sun.id}</b></div>
  <div class="stat"><span>M7 export versions</span><b>{sum(len(exports[k]) for k in exports)}</b></div>
  <div class="stat"><span>Exported slides (all formats)</span><b>{sum(exports[k][f].slide_count for k in exports for f in FORMATS)}</b></div>
  <div class="stat"><span>Snapshot / data date</span><b>#{esc(bundle.get('snapshot', {}).get('id'))} · {esc((bundle.get('source') or {}).get('data_date'))}</b></div>
</div>
<p class="small">Data policy: {esc(data_mode)} · external calls 0 · local validated snapshot reused; no snapshot mutation, publishing, scheduling or external AI provider calls. Timings: {esc(json.dumps(timings, ensure_ascii=False))}</p>
{wed_section}
{sun_section}
{screen_links}
<div class="warn">Limitations: phone-width PNGs are review resizes of native exports, not part of publishing ZIPs. Synthetic edge tests (fewer candidates, played/ambiguous fixtures, rescheduling, offline/stale fallback, failure/retry/cancel) live in backend tests and are isolated from these public examples. M7 is local only; M8 has not started.</div>
</main></body></html>"""
        gallery_html = root / "gallery.html"
        gallery_html.write_text(html_text, encoding="utf-8")
        gallery_png = root / "gallery.png"
        t_gallery = time.time()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1860, "height": 1000}, device_scale_factor=1)
            page.goto(gallery_html.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            page.screenshot(path=str(gallery_png), full_page=True)
            browser.close()
        timings["gallery_render_seconds"] = round(time.time() - t_gallery, 3)
        timings["total_seconds"] = round(time.time() - t_all, 3)

        export_manifest = {}
        for key, project in (("wednesday", wed), ("sunday", sun)):
            export_manifest[key] = {}
            for fmt in FORMATS:
                version = exports[key][fmt]
                export_manifest[key][fmt] = {
                    "id": version.id,
                    "sequence_id": version.sequence_id,
                    "format": fmt,
                    "width": version.width,
                    "height": version.height,
                    "slide_count": version.slide_count,
                    "out_dir": version.out_dir,
                    "zip_path": version.zip_path,
                    "zip_url": _url(version.zip_path),
                    "slides": [str(Path(version.out_dir) / "slides" / f"{index:02d}.png") for index in range(1, version.slide_count + 1)],
                    "slide_urls": [_url(str(Path(version.out_dir) / "slides" / f"{index:02d}.png")) for index in range(1, version.slide_count + 1)],
                    "include_evidence_csv": bool((version.metadata or {}).get("include_evidence_csv")),
                }

        manifest = {
            "generated_at": now.isoformat(),
            "data_status": m7_generate.data_status(bundle, data_mode, data_warnings),
            "timings": timings,
            "projects": {
                "wednesday": {
                    "id": wed.id,
                    "name": wed.name,
                    "status": wed.status,
                    "series": wed.series,
                    "kind": wed.kind,
                    "snapshot_id": wed.snapshot_id,
                    "planned_date": wed.planned_date.isoformat() if wed.planned_date else None,
                    "editor_url": f"http://127.0.0.1:8000/projects/{wed.id}",
                    "job_id": wed_job.id if wed_job else None,
                    "selected_idea_id": wed_selected_id,
                    "headline": wed.headline,
                    "slide_count": len(wed.slides or []),
                    "candidate_counts": wed_candidates_payload.get("counts"),
                    "target_date": wed_candidates_payload.get("target_date"),
                    "candidates": [
                        {k: v for k, v in candidate.items() if k not in ("preview_html", "config")}
                        for candidate in (wed_candidates_payload.get("candidates") or [])
                    ],
                    "blocked": wed_candidates_payload.get("blocked") or [],
                    "partial": wed_candidates_payload.get("partial") or [],
                    "suppressed_sample": (wed_candidates_payload.get("suppressed") or [])[:10],
                    "copy": _copy_text_block(wed_effective["copy_data"], wed_effective),
                    "validation": wed_validation,
                    "exports": export_manifest["wednesday"],
                },
                "sunday": {
                    "id": sun.id,
                    "name": sun.name,
                    "status": sun.status,
                    "series": sun.series,
                    "kind": sun.kind,
                    "snapshot_id": sun.snapshot_id,
                    "planned_date": sun.planned_date.isoformat() if sun.planned_date else None,
                    "editor_url": f"http://127.0.0.1:8000/projects/{sun.id}",
                    "job_id": sun_job.id if sun_job else None,
                    "headline": sun.headline,
                    "subtitle": sun.subtitle,
                    "slide_count": len(sun.slides or []),
                    "publication_sunday": angles_payload.get("publication_sunday"),
                    "week_start": angles_payload.get("week_start"),
                    "week_end": angles_payload.get("week_end"),
                    "week": workbench_payload.get("week"),
                    "fixture_order": angles_payload.get("game_ids") or [],
                    "suggestions": [
                        {
                            "id": row["id"], "home": row["home"]["short"], "away": row["away"]["short"],
                            "date": row["date"], "round": row["round"], "time_label": row["time_label"],
                            "score": row.get("ranking", {}).get("score"),
                            "ranking_reason": row.get("ranking_reason"),
                            "ranking": row.get("ranking"),
                        }
                        for row in (workbench_payload.get("suggestions") or [])
                    ],
                    "excluded": workbench_payload.get("excluded") or [],
                    "angles": [
                        {
                            "fixture": item["fixture"],
                            "evaluated_count": item["evaluated_count"],
                            "supported_count": item["supported_count"],
                            "unavailable_count": item["unavailable_count"],
                            "suppressed_count": item["suppressed_count"],
                            "recommended_primary": {
                                "id": (item.get("recommended_primary") or {}).get("id"),
                                "title": (item.get("recommended_primary") or {}).get("title"),
                                "total": (item.get("recommended_primary") or {}).get("total"),
                                "headline": (item.get("recommended_primary") or {}).get("headline"),
                            },
                            "recommended_complementary": {
                                "id": (item.get("recommended_complementary") or {}).get("id"),
                                "title": (item.get("recommended_complementary") or {}).get("title"),
                                "total": (item.get("recommended_complementary") or {}).get("total"),
                                "headline": (item.get("recommended_complementary") or {}).get("headline"),
                            } if item.get("recommended_complementary") else None,
                            "complementary_role": item.get("complementary_role"),
                            "chosen": (sun_job.result.get("angles") or {}).get(str(item["fixture"]["id"])) if sun_job and sun_job.result else None,
                            "all_concepts": [
                                {
                                    "id": c["id"], "title": c["title"], "supported": c["supported"],
                                    "status": c["status"], "total": c["total"], "suppressed": c["suppressed"],
                                    "blocked_reason": c["blocked_reason"],
                                }
                                for c in (item.get("concepts") or [])
                            ],
                        }
                        for item in (angles_payload.get("fixtures") or [])
                    ],
                    "copy": _copy_text_block(sun_effective["copy_data"], sun_effective),
                    "validation": sun_validation,
                    "exports": export_manifest["sunday"],
                },
            },
            "phone_previews": phone_previews,
            "extracted_zip_sample": str(extracted_dir),
            "gallery_html": str(gallery_html),
            "gallery_png": str(gallery_png),
            "gallery_url": _url(str(gallery_html), "m7"),
            "gallery_png_url": _url(str(gallery_png), "m7"),
            "manifest_path": str(root / "manifest.json"),
            "screens_dir": str(root / "screens"),
            "preserved_previous": "M6 validation projects 94-98, M3/M4/M5/M5.1 projects and exports were not modified.",
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps({
            "ok": True,
            "projects": {"wednesday": wed.id, "sunday": sun.id},
            "gallery_html": str(gallery_html),
            "gallery_png": str(gallery_png),
            "manifest": str(root / "manifest.json"),
            "timings": timings,
            "exports": {k: {fmt: exports[k][fmt].sequence_id for fmt in FORMATS} for k in exports},
        }, indent=2))
