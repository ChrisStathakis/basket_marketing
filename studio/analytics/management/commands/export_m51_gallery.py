"""Export the M5.1 before/after review gallery.

The baseline M5 gallery (projects 23-26, M5_2026-12-14_gallery_v2) is read-only
input. M5.1 examples are separate isolated projects; export never overwrites an
earlier sequence. The generated gallery embeds phone renders for a compact
before/after comparison and links every native and phone file.
"""
from __future__ import annotations

import base64
import html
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


SPECS = [
    {
        "key": "wednesday",
        "category": "Wednesday Stat Drop",
        "name": "M5.1 Gallery \u00b7 Olympiacos Efficiency",
        "payload": {"series": "wednesday", "idea_id": 3},
        "before_id": 23,
        "note": (
            "Cover question, one main chart and only related context. The unrelated "
            "assist chart and generic filler slides are gone; subject context, "
            "personnel and takeaway are evidence-backed with larger type."
        ),
    },
    {
        "key": "sunday",
        "category": "Sunday Matchup Watch",
        "name": "M5.1 Gallery \u00b7 Sunday Real Madrid Bayern Paris Olympiacos",
        "payload": {"series": "sunday", "game_ids": [975, 976]},
        "before_id": 24,
        "note": (
            "Selected fixture order and full readable dates are preserved. Real Madrid "
            "Forwards and Paris Guards give each game a distinct supported angle; the "
            "cover and closing question reference the actual games."
        ),
    },
    {
        "key": "quiz",
        "category": "Quiz and separate reveal",
        "name": "M5.1 Gallery \u00b7 ASVEL Quiz",
        "payload": {"series": "wednesday", "idea_id": 85},
        "before_id": 25,
        "note": (
            "Three slides only: identity-free cover, larger percentile clues, then a "
            "dedicated answer slide explaining how the clues connect. The answer does "
            "not appear before the reveal; no filler follows it."
        ),
    },
    {
        "key": "single",
        "category": "Single-image regression",
        "name": "M5.1 Gallery \u00b7 Single Regression",
        "payload": {"series": "wednesday", "idea_id": 3, "single": True},
        "before_id": 26,
        "note": (
            "The single-image workflow still builds the Olympiacos scored/allowed "
            "regression with clean public captions and the updated headline hierarchy."
        ),
    },
]

GENERALIZATION = [
    {
        "key": "player",
        "category": "Other subject \u2014 player story",
        "name": "M5.1 Generalization \u00b7 Mike James Playmaking",
        "payload": {"series": "wednesday", "idea_id": 40},
        "note": (
            "A player idea produces four anchored slides: cover, playmaking arc, player "
            "profile and efficiency question, with no unrelated team chart."
        ),
    },
    {
        "key": "sunday_alt",
        "category": "Other fixtures \u2014 Sunday",
        "name": "M5.1 Generalization \u00b7 Sunday Alternate",
        "payload": {"series": "sunday", "game_ids": [977, 978]},
        "note": (
            "Virtus vs ASVEL and Valencia vs Dubai keep their order and receive distinct "
            "positional angles built from their own evidence."
        ),
    },
]


def _export(client: Client, project: Project) -> dict:
    response = client.post(
        f"/studio-api/v1/m5/projects/{project.id}/export/",
        data=json.dumps(_scope(project)),
        content_type="application/json",
    )
    if response.status_code != 200:
        raise CommandError(f"Export failed for {project.name}: {response.content[:500]}")
    body = response.json()
    exports = sorted(body["exports"], key=lambda item: item.get("slide_index") or 0)
    return {
        "project": project,
        "sequence_id": body["sequence_id"],
        "out_dir": body["out_dir"],
        "exports": exports,
    }


def _url_for(path: Path) -> str:
    root_export = Path(settings.DATA_ROOT) / "exports" / "m5"
    return "/studio-exports/m5/" + path.resolve().relative_to(root_export.resolve()).as_posix()


class Command(BaseCommand):
    help = "Export isolated M5.1 projects and build the before/after review gallery."

    def add_arguments(self, parser):
        parser.add_argument("--reuse-exports", action="store_true", help="Use each new project's latest recorded sequence instead of exporting again.")

    def handle(self, *args, **options):
        bundle = m3.get_current_bundle()
        client = Client()
        base_root = Path(settings.DATA_ROOT) / "exports" / "m5"
        baseline_manifest_path = base_root / "M5_2026-12-14_gallery_v2" / "manifest.json"
        if not baseline_manifest_path.exists():
            raise CommandError(f"M5 baseline gallery manifest not found: {baseline_manifest_path}")
        baseline = json.loads(baseline_manifest_path.read_text(encoding="utf-8"))
        baseline_by_id = {int(row["id"]): row for row in baseline.get("projects", [])}

        new_rows = []
        for spec in SPECS + GENERALIZATION:
            project = Project.objects.filter(name=spec["name"]).order_by("id").first()
            if project is None:
                project = m5_projects.create_carousel({**spec["payload"], "name": spec["name"]}, bundle)
            if options.get("reuse_exports") and project.exports.exists():
                recorded = [
                    row for row in project.exports.all()
                    if (row.metadata or {}).get("m5") and (row.metadata or {}).get("snapshot_id") == project.snapshot_id
                ]
                if recorded:
                    sequence_id = recorded[0].metadata.get("sequence_id")
                    rows = sorted(
                        [row for row in recorded if row.metadata.get("sequence_id") == sequence_id],
                        key=lambda row: row.metadata.get("slide_index") or 0,
                    )
                    exports = [
                        {
                            "slide_index": row.metadata.get("slide_index"),
                            "slide_id": row.metadata.get("slide_id"),
                            "png": row.path,
                            "html": row.metadata.get("html_path"),
                            "phone": row.metadata.get("phone_path"),
                        }
                        for row in rows
                    ]
                    new_rows.append({
                        "spec": spec,
                        "project": project,
                        "sequence_id": sequence_id,
                        "out_dir": str(Path(rows[0].path).parent),
                        "exports": exports,
                    })
                    continue
            row = _export(client, project)
            row["spec"] = spec
            new_rows.append(row)

        before_rows = []
        for spec in SPECS:
            before = baseline_by_id.get(spec["before_id"])
            if not before:
                raise CommandError(f"Missing baseline project {spec['before_id']} in {baseline_manifest_path}")
            before_rows.append({"spec": spec, "before": before})

        now = datetime.now(m3.TZ)
        date_tag = f"{now:%Y-%m-%d}"
        root = base_root / f"M5.1_{date_tag}_gallery"
        suffix = 1
        while root.exists():
            suffix += 1
            root = base_root / f"M5.1_{date_tag}_gallery_v{suffix}"
        root.mkdir(parents=True, exist_ok=True)

        def figure(export: dict, alt: str) -> str:
            png = Path(export["png"])
            phone = Path(export["phone"])
            image_data = base64.b64encode(phone.read_bytes()).decode("ascii")
            url = "http://127.0.0.1:8000" + _url_for(png)
            phone_url = "http://127.0.0.1:8000" + _url_for(phone)
            index = int(export.get("slide_index") or 0)
            return f"""
            <figure class="shot">
              <img src="data:image/png;base64,{image_data}" alt="{html.escape(alt)}">
              <figcaption><b>Slide {index:02d}</b><br><a href="{url}">Native PNG</a> · <a href="{phone_url}">Phone 390</a></figcaption>
            </figure>"""

        def strip(exports: list[dict], alt: str) -> str:
            return '<div class="shots">' + "".join(figure(export, f"{alt} slide {export.get('slide_index')}") for export in exports) + "</div>"

        comparison_sections = []
        for entry in before_rows:
            spec = entry["spec"]
            before = entry["before"]
            after_row = next(row for row in new_rows if row["spec"]["key"] == spec["key"])
            project = after_row["project"]
            after_sequence = after_row["sequence_id"]
            before_url = f"http://127.0.0.1:8000/studio-exports/m5/{Path(baseline['gallery_html']).parent.relative_to(base_root).as_posix()}/gallery.html"
            comparison_sections.append(f"""
            <section class="comparison">
              <header class="comparison-head">
                <div>
                  <span class="eyebrow">{html.escape(spec['category'])}</span>
                  <h2>Before → After</h2>
                  <p class="note">{html.escape(spec['note'])}</p>
                </div>
                <div class="links">
                  <a href="http://127.0.0.1:8000/projects/{project.id}">Open M5.1 editor</a>
                  <a href="{before_url}">M5 baseline gallery</a>
                  <a href="file:///{Path(after_row['out_dir']).as_posix()}">After sequence folder</a>
                </div>
              </header>
              <div class="pair">
                <div class="column before">
                  <div class="col-head">
                    <span class="pill before-pill">BEFORE · M5 8cee874</span>
                    <span>Project {before['id']} · {len(before['exports'])} slide(s) · <code>{before['sequence_id']}</code></span>
                  </div>
                  {strip(before['exports'], before['name'])}
                </div>
                <div class="column after">
                  <div class="col-head">
                    <span class="pill after-pill">AFTER · M5.1</span>
                    <span>Project {project.id} · {len(after_row['exports'])} slide(s) · <code>{after_sequence}</code></span>
                  </div>
                  {strip(after_row['exports'], project.name)}
                </div>
              </div>
            </section>""")

        generalization_sections = []
        for spec in GENERALIZATION:
            row = next(item for item in new_rows if item["spec"]["key"] == spec["key"])
            project = row["project"]
            generalization_sections.append(f"""
            <section class="comparison">
              <header class="comparison-head">
                <div>
                  <span class="eyebrow">{html.escape(spec['category'])}</span>
                  <h2>{html.escape(project.name)}</h2>
                  <p class="note">{html.escape(spec['note'])}</p>
                </div>
                <div class="links">
                  <a href="http://127.0.0.1:8000/projects/{project.id}">Open editor</a>
                  <a href="file:///{Path(row['out_dir']).as_posix()}">Sequence folder</a>
                </div>
              </header>
              <div class="column after full">
                <div class="col-head">
                  <span class="pill after-pill">M5.1 GENERALIZATION</span>
                  <span>Project {project.id} · {len(row['exports'])} slide(s) · <code>{row['sequence_id']}</code></span>
                </div>
                {strip(row['exports'], project.name)}
              </div>
            </section>""")

        html_text = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>M5.1 before/after review gallery</title>
<style>
:root{{--bg:#070d18;--surface:#101a2b;--surface2:#0d1626;--border:#22314a;--text:#f8fafc;--muted:#94a3b8;--orange:#f97316;--blue:#38bdf8;--teal:#2dd4bf;--gold:#fbbf24}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1900px;margin:0 auto;padding:36px 36px 70px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:50px;line-height:1.02;margin:6px 0 10px}}
h2{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:28px;margin:4px 0 6px}}
.lede{{color:var(--muted);max-width:1250px;line-height:1.5;margin:0 0 18px}}
.eyebrow{{color:var(--orange);font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.summary{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:20px 0 8px}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}}
.stat span{{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.1em}}
.stat b{{display:block;font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:26px;margin-top:4px}}
.comparison{{margin-top:30px;border-top:1px solid var(--border);padding-top:18px}}
.comparison-head{{display:flex;justify-content:space-between;gap:22px;align-items:flex-start}}
.note{{color:var(--muted);font-size:13px;line-height:1.5;max-width:1050px;margin:0}}
.links{{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}}
.links a{{border:1px solid var(--border);border-radius:8px;padding:8px 10px;color:var(--orange);font-size:11px;text-decoration:none;white-space:nowrap}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:14px}}
.column{{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:12px;min-width:0}}
.column.after{{border-color:rgba(56,189,248,.38)}}
.col-head{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;color:var(--muted);font-size:11px;margin-bottom:10px}}
.pill{{border-radius:999px;padding:4px 9px;font-size:10px;font-weight:800;letter-spacing:.08em}}
.before-pill{{background:rgba(148,163,184,.16);color:#cbd5e1}}
.after-pill{{background:rgba(249,115,22,.16);color:#fdba74}}
.column.after .after-pill{{background:rgba(56,189,248,.16);color:#7dd3fc}}
.shots{{display:grid;grid-template-columns:repeat(auto-fill,minmax(138px,1fr));gap:10px}}
.shot{{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:7px}}
.shot img{{width:100%;display:block;border-radius:6px;border:1px solid var(--border)}}
.shot figcaption{{color:var(--muted);font-size:10px;line-height:1.45;margin-top:6px}}
.shot a{{color:var(--gold);text-decoration:none}}
code{{font-size:10px;color:#cbd5e1}}
.limits{{margin-top:28px;border:1px solid rgba(251,191,36,.3);background:rgba(251,191,36,.06);border-radius:12px;padding:14px 16px;color:#fde68a;font-size:12px;line-height:1.55}}
</style></head><body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M5.1 editorial quality evidence</div>
<h1>Before / after: generated stories, not just a cleaner gallery.</h1>
<p class="lede">The left side is the frozen M5 baseline at commit <code>8cee874</code> (projects 23–26, exports untouched). The right side is the new isolated M5.1 project set created from the same frozen snapshot. Thumbnails are the actual 390×488 phone renders; each links to its untouched native 1080×1350 PNG and phone file.</p>
<div class="summary">
  <div class="stat"><span>M5 baseline projects</span><b>23–26</b></div>
  <div class="stat"><span>M5.1 isolated projects</span><b>{', '.join(str(row['project'].id) for row in new_rows)}</b></div>
  <div class="stat"><span>M5.1 exported slides</span><b>{sum(len(row['exports']) for row in new_rows)}</b></div>
  <div class="stat"><span>Frozen snapshot</span><b>#{bundle.get('snapshot', {}).get('id')}</b></div>
</div>
{''.join(comparison_sections)}
{''.join(generalization_sections)}
<div class="limits">Review scope: M5.1 only. Tip times remain Time TBC because the normalized source has none. Quiz single-image exports remain question-only; the carousel reveal is the only place the answer appears. The frozen M5 baseline projects 23–26 and all prior exports remain untouched. Full editorial review, test results and limitations are in <code>docs/M5.1_REVIEW.md</code>.</div>
</main></body></html>"""
        html_path = root / "gallery.html"
        html_path.write_text(html_text, encoding="utf-8")
        png_path = root / "gallery.png"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1860, "height": 1000}, device_scale_factor=1)
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            page.screenshot(path=str(png_path), full_page=True)
            browser.close()

        manifest = {
            "generated_at": now.isoformat(),
            "baseline_commit": "8cee874",
            "snapshot_id": (bundle.get("snapshot") or {}).get("id"),
            "baseline_manifest": str(baseline_manifest_path),
            "baseline_gallery_html": baseline.get("gallery_html"),
            "comparisons": [
                {
                    "key": entry["spec"]["key"],
                    "category": entry["spec"]["category"],
                    "note": entry["spec"]["note"],
                    "before": entry["before"],
                    "after": {
                        "id": next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["project"].id,
                        "name": next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["project"].name,
                        "kind": next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["project"].kind,
                        "slides": len(next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["exports"]),
                        "sequence_id": next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["sequence_id"],
                        "editor_url": f"http://127.0.0.1:8000/projects/{next(row for row in new_rows if row['spec']['key'] == entry['spec']['key'])['project'].id}",
                        "exports": next(row for row in new_rows if row["spec"]["key"] == entry["spec"]["key"])["exports"],
                    },
                }
                for entry in before_rows
            ],
            "generalization": [
                {
                    "key": row["spec"]["key"],
                    "category": row["spec"]["category"],
                    "note": row["spec"]["note"],
                    "id": row["project"].id,
                    "name": row["project"].name,
                    "kind": row["project"].kind,
                    "slides": len(row["exports"]),
                    "sequence_id": row["sequence_id"],
                    "editor_url": f"http://127.0.0.1:8000/projects/{row['project'].id}",
                    "exports": row["exports"],
                }
                for row in new_rows
                if row["spec"]["key"] in {item["key"] for item in GENERALIZATION}
            ],
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "gallery_url": f"http://127.0.0.1:8000/studio-exports/m5/{root.relative_to(base_root).as_posix()}/gallery.html",
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps({
            "ok": True,
            "gallery_html": str(html_path),
            "gallery_png": str(png_path),
            "manifest": str(root / "manifest.json"),
            "projects": [row["project"].id for row in new_rows],
            "slides": {row["spec"]["key"]: len(row["exports"]) for row in new_rows},
        }, indent=2))
