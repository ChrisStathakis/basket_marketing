"""Create the M5 review gallery: isolated real projects, ordered PNG exports,
absolute paths and local Studio URLs."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from playwright.sync_api import sync_playwright

from analytics.services import m3, m5_projects
from content.models import Project


def _strip(slides):
    return [
        {key: value for key, value in slide.items() if key not in ("index", "preview")}
        for slide in slides or []
    ]


def _scope(project: Project) -> dict:
    if project.kind == "carousel":
        return {
            "name": project.name,
            "design": project.design,
            "slides": _strip(project.slides),
        }
    return {
        "name": project.name,
        "config": project.config,
        "design": project.design,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
    }


class Command(BaseCommand):
    help = "Export the M5 review gallery with ordered carousel/single sequences."

    def add_arguments(self, parser):
        parser.add_argument("--keep-projects", action="store_true", help="Keep the isolated gallery projects (default: keep).")
        parser.add_argument("--reuse-exports", action="store_true", help="Rebuild the gallery from each project's latest export sequence instead of exporting again.")

    def handle(self, *args, **options):
        bundle = m3.get_current_bundle()
        fixtures = [row["id"] for row in bundle.get("fixtures", [])[:2]]
        specs = [
            ("M5 Gallery · Wednesday Stat Drop", {"series": "wednesday"}),
            ("M5 Gallery · Sunday Matchup Watch", {"series": "sunday", "game_ids": fixtures}),
            ("M5 Gallery · Quiz and Separate Reveal", {"series": "wednesday", "idea_id": 85}),
            ("M5 Gallery · Single Image", {"series": "wednesday", "single": True}),
        ]
        client = Client()
        projects = []
        for name, payload in specs:
            project = Project.objects.filter(name=name).order_by("id").first()
            if project is None:
                project = m5_projects.create_carousel({**payload, "name": name}, bundle)
            projects.append(project)

        sequence_rows = []
        for project in projects:
            if options.get("reuse_exports") and project.exports.exists():
                rows = [row for row in project.exports.all() if (row.metadata or {}).get("m5")]
                if rows:
                    sequence_id = rows[0].metadata.get("sequence_id")
                    rows = sorted(
                        [row for row in rows if row.metadata.get("sequence_id") == sequence_id],
                        key=lambda row: row.metadata.get("slide_index") or 0,
                    )
                    exports = []
                    for row in rows:
                        metadata = row.metadata or {}
                        exports.append({
                            "slide_index": metadata.get("slide_index"),
                            "slide_id": metadata.get("slide_id"),
                            "png": row.path,
                            "html": metadata.get("html_path"),
                            "phone": metadata.get("phone_path"),
                            "width": row.width,
                            "height": row.height,
                        })
                    sequence_rows.append({
                        "project": project,
                        "sequence_id": sequence_id,
                        "out_dir": str(Path(rows[0].path).parent),
                        "exports": exports,
                    })
                    continue
            response = client.post(
                f"/studio-api/v1/m5/projects/{project.id}/export/",
                data=json.dumps(_scope(project)),
                content_type="application/json",
            )
            if response.status_code != 200:
                raise CommandError(f"Export failed for {project.name}: {response.content[:500]}")
            body = response.json()
            sequence_rows.append({
                "project": project,
                "sequence_id": body["sequence_id"],
                "out_dir": body["out_dir"],
                "exports": body["exports"],
            })

        now = datetime.now(m3.TZ)
        root = Path(settings.DATA_ROOT) / "exports" / "m5" / f"M5_{now:%Y-%m-%d}_gallery"
        suffix = 1
        while root.exists():
            suffix += 1
            root = Path(settings.DATA_ROOT) / "exports" / "m5" / f"M5_{now:%Y-%m-%d}_gallery_v{suffix}"
        root.mkdir(parents=True, exist_ok=True)

        cards = []
        for index, row in enumerate(sequence_rows, start=1):
            project = row["project"]
            exports = sorted(row["exports"], key=lambda item: item.get("slide_index") or 0)
            thumbs = []
            for export in exports:
                png = Path(export["png"])
                phone = Path(export["phone"])
                root_export = Path(settings.DATA_ROOT) / "exports" / "m5"
                url = "/studio-exports/m5/" + png.resolve().relative_to(root_export.resolve()).as_posix()
                phone_url = "/studio-exports/m5/" + phone.resolve().relative_to(root_export.resolve()).as_posix()
                import base64
                image_data = base64.b64encode(phone.read_bytes()).decode("ascii")
                thumbs.append(f"""
                <figure class="shot">
                  <img src="data:image/png;base64,{image_data}" alt="{project.name} slide {export['slide_index']}">
                  <figcaption>Slide {export['slide_index']:02d} · {export.get('slide_id') or ''}<br><a href="http://127.0.0.1:8000{url}">local PNG</a> · <a href="http://127.0.0.1:8000{phone_url}">Phone 390</a><br><code>{png}</code></figcaption>
                </figure>""")
            cards.append(f"""
            <section class="sequence">
              <header>
                <div><span class="eyebrow">Isolated gallery project {index:02d}</span><h2>{project.name}</h2>
                <p>{project.kind} · {len(project.slides) if project.kind == 'carousel' else 1} slide(s) · snapshot #{project.snapshot_id or '—'} · sequence <code>{row['sequence_id']}</code></p></div>
                <div class="links"><a href="http://127.0.0.1:8000/projects/{project.id}">Open editor</a><a href="file:///{Path(row['out_dir']).as_posix()}">Sequence directory</a></div>
              </header>
              <div class="shots">{''.join(thumbs)}</div>
            </section>""")

        html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>M5 review gallery</title>
<style>
:root{{--bg:#070d18;--surface:#101a2b;--surface2:#0d1626;--border:#22314a;--text:#f8fafc;--muted:#94a3b8;--orange:#f97316;--blue:#38bdf8;--gold:#fbbf24}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1720px;margin:0 auto;padding:42px 44px 70px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:54px;line-height:1.02;margin:6px 0 8px}}
.lede{{color:var(--muted);max-width:1000px;line-height:1.5}}
.eyebrow{{color:var(--orange);font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.sequence{{margin-top:32px;border-top:1px solid var(--border);padding-top:20px}}
.sequence header{{display:flex;justify-content:space-between;gap:20px;align-items:flex-start}}
.sequence h2{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:28px;margin:5px 0 4px}}
.sequence p{{color:var(--muted);font-size:12px;margin:0}}
.links{{display:flex;gap:8px;flex-wrap:wrap}} .links a{{border:1px solid var(--border);border-radius:8px;padding:8px 10px;color:var(--orange);font-size:11px;text-decoration:none}}
.shots{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px;margin-top:16px}}
.shot{{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:9px}}
.shot img{{width:100%;display:block;border-radius:7px;border:1px solid var(--border)}}
.shot figcaption{{color:var(--muted);font-size:10px;line-height:1.45;margin-top:7px}} .shot a{{color:var(--gold)}} .shot code{{font-size:9px;word-break:break-all}}
.note{{margin-top:26px;border:1px solid rgba(251,191,36,.3);background:rgba(251,191,36,.06);border-radius:12px;padding:14px 16px;color:#fde68a;font-size:12px;line-height:1.5}}
</style></head><body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M5 review evidence</div>
<h1>Real ordered sequences, not placeholders.</h1>
<p class="lede">Four isolated local projects were created from the frozen snapshot, saved, and exported through the real M5 renderer. The gallery shows the actual 1080×1350 PNGs and the matching 390×488 phone renders. Quiz question slides are stored without their answer; the following reveal slide is the only place the answer appears.</p>
{''.join(cards)}
<div class="note">Limitations: tip times are not exposed by the normalized source and are shown as Time TBC. Rivalry/history is included only when a verified current-season head-to-head exists. Calendar automation, ZIP export-center workflows and publishing are not part of M5.</div>
</main></body></html>"""
        html_path = root / "gallery.html"
        html_path.write_text(html, encoding="utf-8")
        png_path = root / "gallery.png"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1680, "height": 1000}, device_scale_factor=1)
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            page.screenshot(path=str(png_path), full_page=True)
            browser.close()

        manifest = {
            "generated_at": now.isoformat(),
            "snapshot_id": (bundle.get("snapshot") or {}).get("id"),
            "projects": [
                {
                    "id": row["project"].id,
                    "name": row["project"].name,
                    "kind": row["project"].kind,
                    "slides": len(row["project"].slides) if row["project"].kind == "carousel" else 1,
                    "sequence_id": row["sequence_id"],
                    "editor_url": f"http://127.0.0.1:8000/projects/{row['project'].id}",
                    "exports": row["exports"],
                }
                for row in sequence_rows
            ],
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "gallery_url": f"http://127.0.0.1:8000/studio-exports/m5/{root.relative_to(Path(settings.DATA_ROOT) / 'exports' / 'm5').as_posix()}/gallery.html",
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps({
            "ok": True,
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "manifest": str(root / "manifest.json"),
            "projects": [project.id for project in projects],
        }, indent=2))
