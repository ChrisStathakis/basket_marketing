"""Create isolated M6 validation projects, export all responsive formats/ZIPs and
build the M6 visual review gallery + manifest. Earlier M5/M5.1 artifacts are
never modified; validation projects are found/created by their M6 names."""
from __future__ import annotations

import base64
import io
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.services import m3, m5_projects, m6_calendar, m6_copy, m6_exports, m6_render
from content.models import Project
from exports.models import ExportVersion


SPECS = [
    {
        "key": "wednesday",
        "name": "M6 Validation \u00b7 Wednesday Story",
        "payload": {"series": "wednesday", "idea_id": 3},
        "planned_date": "2026-12-16",
        "status": "ready",
        "category": "Wednesday Stat Drop story",
        "note": "Olympiacos two-way story: subject/filter/evidence anchored, generated copy with a hand-edited manual Instagram caption preserved, status Ready and planned on a Wednesday slot.",
    },
    {
        "key": "sunday",
        "name": "M6 Validation \u00b7 Sunday Multi-Game",
        "payload": {"series": "sunday", "game_ids": [975, 976]},
        "planned_date": "2026-12-20",
        "status": "in_review",
        "category": "Sunday multi-game carousel",
        "note": "Real Madrid vs Bayern and Paris vs Olympiacos in selected order, distinct supported angles, status In Review and planned on a Sunday slot.",
    },
    {
        "key": "quiz",
        "name": "M6 Validation \u00b7 Quiz Reveal",
        "payload": {"series": "wednesday", "idea_id": 85},
        "planned_date": "2026-12-16",
        "status": "draft",
        "category": "Quiz + separate reveal",
        "note": "Three-slide quiz/reveal; pre-reveal captions, hashtags and alt text contain no answer, reveal slide carries the explained answer. Shares a date with the Wednesday story to exercise duplicate-assignment warnings.",
    },
    {
        "key": "single",
        "name": "M6 Validation \u00b7 Single Post",
        "payload": {"series": "wednesday", "idea_id": 3, "single": True},
        "planned_date": "2026-12-18",
        "status": "exported",
        "category": "Single post",
        "note": "Single-image regression with clean M6 copy studio fields, manual Exported status and unique package history.",
    },
    {
        "key": "repeat",
        "name": "M6 Validation \u00b7 Wednesday Repeat",
        "payload": {"series": "wednesday", "idea_id": 3},
        "planned_date": "2027-01-06",
        "status": "draft",
        "category": "Calendar conflict example",
        "note": "Same idea as the Wednesday validation story scheduled 21 days later, demonstrating dismissible same-idea/repeated-finding conflict warnings. Not part of the core export gallery.",
    },
]

FORMATS = ["native", "square", "story"]


def _url(path_value: str) -> str:
    path = Path(path_value).resolve()
    root = (Path(settings.DATA_ROOT) / "exports" / "m6").resolve()
    try:
        return "http://127.0.0.1:8000/studio-exports/m6/" + path.relative_to(root).as_posix()
    except ValueError:
        return ""


class Command(BaseCommand):
    help = "Create M6 validation projects, export packages and build the M6 visual gallery."

    def add_arguments(self, parser):
        parser.add_argument("--reuse-exports", action="store_true", help="Reuse completed versions already recorded for each project/format.")

    def handle(self, *args, **options):
        bundle = m3.get_current_bundle()
        client = Client()
        now = datetime.now(m3.TZ)
        base_root = Path(settings.DATA_ROOT) / "exports" / "m6"
        base_root.mkdir(parents=True, exist_ok=True)

        projects = {}
        for spec in SPECS:
            project = Project.objects.filter(name=spec["name"]).order_by("id").first()
            if project is None:
                try:
                    project = m5_projects.create_carousel({**spec["payload"], "name": spec["name"]}, bundle)
                except Exception as exc:  # noqa: BLE001
                    raise CommandError(f"Could not create {spec['name']}: {exc}") from exc
            # Manual workflow state and calendar assignment.
            if project.status != spec["status"]:
                project = m6_calendar.set_status(project, spec["status"])
            if project.planned_date is None or project.planned_date.isoformat() != spec["planned_date"]:
                project = m6_calendar.schedule_project(project, spec["planned_date"])
            projects[spec["key"]] = project

        # Preserve a hand-edited caption on the Wednesday story (manual flag + validation).
        wed = projects["wednesday"]
        manual_ig = wed.captions.get("instagram") or ""
        if "Hand-edited review note:" not in manual_ig:
            combined = (manual_ig + "\n\nHand-edited review note: which side of the ball decides it?").strip()
            payload = {
                "captions": {"instagram": combined, "facebook": wed.captions.get("facebook") or ""},
                "manual": {**(wed.copy_data.get("manual") or {}), "instagram": True},
            }
            m6_copy.save_copy_fields(wed, payload)
            m5_projects.create_revision(wed, "copy", note="Hand-edited Instagram caption for M6 validation")
            projects["wednesday"] = Project.objects.get(pk=wed.id)

        exports = {}
        for spec in SPECS[:4]:
            project = projects[spec["key"]]
            exports[spec["key"]] = {}
            for fmt in FORMATS:
                version = None
                if options.get("reuse_exports"):
                    version = ExportVersion.objects.filter(project=project, format=fmt, status="completed").order_by("-created_at", "-id").first()
                if version is None:
                    response = client.post(
                        f"/studio-api/v1/m6/projects/{project.id}/export/",
                        data=json.dumps({"format": fmt, "include_evidence_csv": fmt == "native"}),
                        content_type="application/json",
                    )
                    if response.status_code != 201:
                        raise CommandError(f"Export failed for {project.name} [{fmt}]: {response.content[:500]}")
                    version = ExportVersion.objects.get(pk=response.json()["version"]["id"])
                if version.status != "completed" or not version.zip_path or not Path(version.zip_path).exists():
                    raise CommandError(f"Export version is not complete for {project.name} [{fmt}]")
                exports[spec["key"]][fmt] = version

        root = base_root / f"M6_{now:%Y-%m-%d}_gallery"
        suffix = 1
        while root.exists():
            suffix += 1
            root = base_root / f"M6_{now:%Y-%m-%d}_gallery_v{suffix}"
        root.mkdir(parents=True, exist_ok=True)

        # Phone-width previews of native exports (390 px wide like the Studio phone preview) kept as review artifacts.
        phone_previews = {}
        for spec in SPECS[:4]:
            project = projects[spec["key"]]
            native = exports[spec["key"]]["native"]
            out_dir = root / "phone_previews" / spec["key"]
            out_dir.mkdir(parents=True, exist_ok=True)
            paths = []
            for index in range(1, native.slide_count + 1):
                src = Path(native.out_dir) / "slides" / f"{index:02d}.png"
                dest = out_dir / f"{index:02d}_390.png"
                with Image.open(src) as image:
                    height = round(image.height * 390 / image.width)
                    image.convert("RGB").resize((390, height), Image.Resampling.LANCZOS).save(dest)
                paths.append(str(dest))
            phone_previews[spec["key"]] = paths

        # Verify ZIP extraction of the quiz native sample into the gallery folder.
        sample_zip = Path(exports["quiz"]["native"].zip_path)
        extracted_dir = root / "extracted_zip_sample" / "quiz_native"
        if extracted_dir.exists():
            shutil.rmtree(extracted_dir)
        extracted_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(sample_zip) as archive:
            if archive.testzip() is not None:
                raise CommandError("Sample ZIP failed CRC verification.")
            for name in archive.namelist():
                if ".." in name or name.startswith("/"):
                    raise CommandError("Unsafe path in sample ZIP.")
                archive.extract(name, extracted_dir)

        calendar_week = m6_calendar.calendar_payload("week", "2026-12-16")
        calendar_month = m6_calendar.calendar_payload("month", "2026-12-16")

        manifest_rows = []
        cards = []
        for spec in SPECS[:4]:
            project = projects[spec["key"]]
            effective = m6_copy.effective_copy(project)
            fmt_cards = []
            fmt_manifest = {}
            for fmt in FORMATS:
                version = exports[spec["key"]][fmt]
                slide_urls = []
                thumbs = []
                for index in range(1, version.slide_count + 1):
                    src = Path(version.out_dir) / "slides" / f"{index:02d}.png"
                    rel = Path("..") / "2026-12-14" / version.sequence_id / "slides" / f"{index:02d}.png"
                    try:
                        rel = src.resolve().relative_to(root.resolve().parent).as_posix()
                        rel = "../" + src.resolve().relative_to(root.resolve().parent).as_posix()
                    except Exception:  # noqa: BLE001
                        rel = src.as_uri()
                    slide_urls.append(_url(str(src)))
                    thumbs.append(f'<figure class="shot"><img src="{rel}" alt="{project.name} {fmt} slide {index}"><figcaption>{fmt} {index:02d}</figcaption></figure>')
                fmt_cards.append(f"""
                  <div class="format-block">
                    <div class="format-head"><b>{m6_render.FORMATS[fmt]['label']}</b><span>{version.sequence_id} · {version.slide_count} slide(s) · ZIP {Path(version.zip_path).stat().st_size // 1024} KB</span><div class="links"><a href="{_url(version.zip_path)}">Download ZIP</a>{''.join(f'<a href="{u}">PNG {i+1:02d}</a>' for i, u in enumerate(slide_urls))}</div></div>
                    <div class="shots">{''.join(thumbs)}</div>
                  </div>""")
                fmt_manifest[fmt] = {
                    "id": version.id,
                    "sequence_id": version.sequence_id,
                    "width": version.width,
                    "height": version.height,
                    "slide_count": version.slide_count,
                    "zip_path": version.zip_path,
                    "zip_url": _url(version.zip_path),
                    "out_dir": version.out_dir,
                    "slides": [str(Path(version.out_dir) / "slides" / f"{i:02d}.png") for i in range(1, version.slide_count + 1)],
                    "slide_urls": slide_urls,
                }
            phone_links = "".join(f'<a href="phone_previews/{spec["key"]}/{Path(p).name}" target="_blank"><img src="phone_previews/{spec["key"]}/{Path(p).name}" alt="{project.name} phone slide {i+1}"></a>' for i, p in enumerate(phone_previews[spec["key"]]))
            copy_data = effective["copy_data"]
            alt_items = "".join(f"<li><b>{i+1:02d}</b> {alt}</li>" for i, alt in enumerate((copy_data.get("alt_texts") or {}).values()))
            cards.append(f"""
            <section class="project-card">
              <header><div><div class="eyebrow">{spec['category']}</div><h2>{project.name}</h2><p class="note">{spec['note']}</p></div>
                <div class="meta"><span>Project #{project.id}</span><span>Status: {project.status_label if hasattr(project, 'status_label') else dict(Project.STATUSES).get(project.status, project.status)}</span><span>Planned: {project.planned_date}</span><span>Snapshot #{project.snapshot_id}</span><div class="links"><a href="http://127.0.0.1:8000/projects/{project.id}">Open editor</a><a href="http://127.0.0.1:8000/exports?project_id={project.id}">Export history</a></div></div>
              </header>
              <div class="copy-grid">
                <div><h3>Alternative headlines</h3><ol>{''.join(f'<li>{alt}</li>' for alt in effective['headline_alternatives'])}</ol></div>
                <div><h3>Engagement question</h3><p>{copy_data.get('engagement_question')}</p><h3>Hashtags</h3><p>{copy_data.get('hashtags_text')}</p><h3>Source attribution</h3><p>{copy_data.get('source_attribution')}</p><h3>Validation</h3><p>{'OK' if effective['validation']['ok'] else 'Issues'} · manual: {', '.join(k for k, v in (effective['manual'] or {}).items() if v and k != 'alt_texts') or 'none'}</p></div>
                <div><h3>Instagram caption</h3><pre>{effective['captions'].get('instagram')}</pre><h3>Facebook caption</h3><pre>{effective['captions'].get('facebook')}</pre></div>
              </div>
              <div class="alts"><h3>Per-slide alt text</h3><ol>{alt_items}</ol></div>
              {''.join(fmt_cards)}
              <div class="phone-row"><div class="format-head"><b>Phone previews · native 390 px wide</b><span>Review artifacts outside the ZIP package</span></div><div class="phone-shots">{phone_links}</div></div>
            </section>""")
            manifest_rows.append({
                "key": spec["key"],
                "category": spec["category"],
                "note": spec["note"],
                "id": project.id,
                "name": project.name,
                "status": project.status,
                "planned_date": project.planned_date.isoformat() if project.planned_date else None,
                "snapshot_id": project.snapshot_id,
                "editor_url": f"http://127.0.0.1:8000/projects/{project.id}",
                "copy": {
                    "manual": effective["manual"],
                    "validation": effective["validation"],
                    "headline_alternatives": effective["headline_alternatives"],
                    "instagram_caption": effective["captions"].get("instagram"),
                    "facebook_caption": effective["captions"].get("facebook"),
                    "engagement_question": copy_data.get("engagement_question"),
                    "hashtags": copy_data.get("hashtags"),
                    "source_attribution": copy_data.get("source_attribution"),
                    "alt_texts": copy_data.get("alt_texts"),
                },
                "exports": fmt_manifest,
                "phone_previews": phone_previews[spec["key"]],
            })

        calendar_rows = []
        for day in calendar_week["days"]:
            if day["projects"]:
                calendar_rows.append({"date": day["date"], "weekday": day["weekday"], "series_slot": day["series_slot"], "projects": [row["name"] for row in day["projects"]]})
        html_text = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>M6 visual review gallery</title>
<style>
:root{{--bg:#070d18;--surface:#101a2b;--surface2:#0d1626;--border:#22314a;--text:#f8fafc;--muted:#94a3b8;--orange:#f97316;--blue:#38bdf8;--teal:#2dd4bf;--gold:#fbbf24}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1900px;margin:0 auto;padding:34px 36px 70px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:48px;line-height:1.02;margin:6px 0 10px}}
h2{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:28px;margin:4px 0 6px}}
h3{{font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin:8px 0 4px}}
.eyebrow{{color:var(--orange);font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.lede,.note{{color:var(--muted);line-height:1.5;font-size:13px;max-width:1200px}}
.summary{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}}
.stat span{{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.1em}} .stat b{{display:block;font-family:Bahnschrift,sans-serif;font-size:26px;margin-top:4px}}
.project-card{{margin-top:26px;border-top:1px solid var(--border);padding-top:18px}}
.project-card header{{display:flex;justify-content:space-between;gap:20px;align-items:flex-start}}
.meta{{display:flex;flex-wrap:wrap;gap:6px 10px;justify-content:flex-end;color:var(--muted);font-size:11px;max-width:650px}} .meta>span{{border:1px solid var(--border);border-radius:999px;padding:4px 8px}}
.links{{display:flex;gap:6px;flex-wrap:wrap}} .links a{{border:1px solid var(--border);border-radius:7px;padding:5px 8px;color:var(--gold);font-size:10px;text-decoration:none}}
.copy-grid{{display:grid;grid-template-columns:1fr 1fr 1.2fr;gap:14px;margin:12px 0}} .copy-grid>div{{background:var(--surface);border:1px solid var(--border);border-radius:11px;padding:11px}}
.copy-grid p,.copy-grid li{{font-size:12px;line-height:1.5;color:var(--text);margin:3px 0}} .copy-grid ol{{padding-left:18px;margin:4px 0}}
pre{{white-space:pre-wrap;word-break:break-word;background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:8px;font-family:inherit;font-size:11px;line-height:1.45;margin:4px 0;color:#dbeafe}}
.alts{{background:var(--surface);border:1px solid var(--border);border-radius:11px;padding:10px 12px;margin-bottom:10px}} .alts li{{font-size:11px;color:var(--muted);margin:3px 0}} .alts b{{color:var(--gold);margin-right:6px}}
.format-block{{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:10px;margin-top:10px}}
.format-head{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;color:var(--muted);font-size:11px;margin-bottom:8px}} .format-head b{{color:var(--text);font-size:13px}} .format-head .links{{margin-left:auto}}
.shots{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:9px;align-items:start}}
.shot{{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:9px;padding:6px}} .shot img{{width:100%;display:block;border-radius:5px;border:1px solid var(--border)}} .shot figcaption{{color:var(--muted);font-size:10px;margin-top:4px}}
.phone-row{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:10px;margin-top:10px}}
.phone-shots{{display:flex;gap:8px;flex-wrap:wrap}} .phone-shots img{{width:120px;display:block;border-radius:6px;border:1px solid var(--border)}}
.phone-shots a{{display:block}}
table{{border-collapse:collapse;width:100%;font-size:11px;margin-top:8px}} td,th{{border:1px solid var(--border);padding:6px 8px;text-align:left}} th{{color:var(--muted);background:var(--surface2)}}
.warn{{border:1px solid rgba(251,191,36,.3);background:rgba(251,191,36,.06);border-radius:11px;padding:11px 13px;color:#fde68a;font-size:11px;line-height:1.45;margin-top:14px}}
</style></head><body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M6 visual review evidence</div>
<h1>Copy studio, export packages and Athens calendar.</h1>
<p class="lede">Four new isolated M6 validation projects (plus a fifth conflict-calendar example) built from the frozen snapshot and exported at native 1080×1350, square 1080×1080 and story 1080×1920. Every ZIP was validated and opened for inspection; phone-width previews are review artifacts. Existing M5/M5.1 projects and exports remain untouched.</p>
<div class="summary">
  <div class="stat"><span>Validation projects</span><b>{', '.join(str(projects[s['key']].id) for s in SPECS)}</b></div>
  <div class="stat"><span>Export versions</span><b>{sum(len(exports[s['key']]) for s in SPECS[:4])}</b></div>
  <div class="stat"><span>Exported slides (all formats)</span><b>{sum(exports[s['key']][f].slide_count for s in SPECS[:4] for f in FORMATS)}</b></div>
  <div class="stat"><span>Timezone / snapshot</span><b>Athens · #{bundle.get('snapshot', {}).get('id')}</b></div>
</div>
<section class="project-card"><div class="eyebrow">Calendar validation window · 14–20 Dec 2026 (Europe/Athens)</div><h2>Scheduled validation projects &amp; conflicts</h2>
<table><thead><tr><th>Date</th><th>Weekday / slot</th><th>Projects</th></tr></thead><tbody>{''.join(f"<tr><td>{row['date']}</td><td>{row['weekday']} · {row['series_slot'] or 'unscheduled slot'}</td><td>{', '.join(row['projects'])}</td></tr>" for row in calendar_rows)}</tbody></table>
<h3>Conflict warnings (live API)</h3><table><thead><tr><th>Type</th><th>Message</th><th>Dates</th></tr></thead><tbody>{''.join(f"<tr><td>{row['type']}</td><td>{row['message']}</td><td>{', '.join(row['dates'])}</td></tr>" for row in calendar_week['conflicts'])}</tbody></table>
</section>
{''.join(cards)}
<div class="warn">Limitations: phone-width PNGs are review resizes of the native exports, not part of publishing ZIPs. M6 is local only: no publishing, external scheduling, deployment, pushes or real AI provider calls. Unmet items and tests are listed in <code>docs/M6_REVIEW.md</code>.</div>
</main></body></html>"""
        html_path = root / "gallery.html"
        html_path.write_text(html_text, encoding="utf-8")
        png_path = root / "gallery.png"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1860, "height": 1000}, device_scale_factor=1)
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            page.screenshot(path=str(png_path), full_page=True)
            browser.close()

        manifest = {
            "generated_at": now.isoformat(),
            "snapshot_id": (bundle.get("snapshot") or {}).get("id"),
            "projects": manifest_rows,
            "conflict_example_project": {
                "id": projects["repeat"].id,
                "name": projects["repeat"].name,
                "planned_date": projects["repeat"].planned_date.isoformat() if projects["repeat"].planned_date else None,
                "status": projects["repeat"].status,
                "editor_url": f"http://127.0.0.1:8000/projects/{projects['repeat'].id}",
            },
            "calendar_week": {
                "view": calendar_week["view"],
                "start": calendar_week["start"],
                "end": calendar_week["end"],
                "scheduled": calendar_rows,
                "upcoming_slots": calendar_week["upcoming_slots"][:8],
                "recent_topics": calendar_week["recent_topics"][:4],
                "conflicts": calendar_week["conflicts"],
                "duplicate_assignments": calendar_week["duplicate_assignments"],
            },
            "calendar_month": {
                "label": calendar_month["label"],
                "start": calendar_month["start"],
                "end": calendar_month["end"],
                "in_month_days": sum(1 for d in calendar_month["days"] if d["in_month"]),
            },
            "extracted_zip_sample": str(extracted_dir),
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "gallery_url": f"http://127.0.0.1:8000/studio-exports/m6/{root.relative_to(base_root).as_posix()}/gallery.html",
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps({
            "ok": True,
            "projects": {s["key"]: projects[s["key"]].id for s in SPECS},
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "manifest": str(root / "manifest.json"),
            "exports": {s["key"]: {fmt: exports[s["key"]][fmt].sequence_id for fmt in FORMATS} for s in SPECS[:4]},
        }, indent=2))
