"""Build the M3 review gallery from the latest export per approved template."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont

from analytics.services import m3
from exports.models import ProjectExport

TZ = ZoneInfo("Europe/Athens")
ORDER = list(m3.TEMPLATE_ORDER)
FONT = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT_DISPLAY = Path(r"C:\Windows\Fonts\bahnschrift.ttf")
COLORS = {
    "wednesday": {"accent": "#F97316", "secondary": "#FBBF24"},
    "sunday": {"accent": "#38BDF8", "secondary": "#2DD4BF"},
}


def font(path: Path, size: int):
    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, face, max_width: int) -> list[str]:
    words = (text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=face) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def fit(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as image:
        image = image.convert("RGB")
        image.thumbnail(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", size, "#070d18")
        canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
        return canvas


class Command(BaseCommand):
    help = "Build the M3 PNG gallery and HTML review index from the latest export per template."

    def add_arguments(self, parser):
        parser.add_argument("--project-ids", default="", help="Optional comma-separated project ids, one per template.")

    def handle(self, *args, **options):
        wanted_ids = []
        if options.get("project_ids"):
            try:
                wanted_ids = [int(value) for value in options["project_ids"].split(",") if value.strip()]
            except ValueError as exc:
                raise CommandError("--project-ids must be comma-separated integers") from exc
        rows = list(ProjectExport.objects.select_related("project").order_by("created_at", "id"))
        selected = {}
        for row in rows:
            template_key = row.project.template_key
            if template_key not in ORDER:
                continue
            if wanted_ids and row.project_id not in wanted_ids:
                continue
            selected[template_key] = row
        missing = [key for key in ORDER if key not in selected]
        if missing:
            raise CommandError(f"No export found for: {', '.join(missing)}")
        chosen = [selected[key] for key in ORDER]
        for row in chosen:
            path = Path(row.path)
            if not path.exists():
                raise CommandError(f"Export file is missing: {path}")
            with Image.open(path) as image:
                if image.size != (1080, 1350):
                    raise CommandError(f"Export is not 1080x1350: {path} {image.size}")
        parents = {Path(row.path).parent.resolve() for row in chosen}
        out_dir = parents.pop() if len(parents) == 1 else (Path(settings.DATA_ROOT) / "exports" / "m3" / "gallery")
        out_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now(TZ)
        contact_path = out_dir / "M3_gallery_2026-12-14.png"
        html_path = out_dir / "gallery.html"
        manifest_path = out_dir / "gallery_manifest.json"

        # Contact sheet
        thumb_w, thumb_h = 330, 413
        margin, gap, label_h, header_h = 24, 20, 104, 96
        width = margin * 2 + thumb_w * 3 + gap * 2
        height = header_h + margin + 2 * (thumb_h + label_h + gap)
        canvas = Image.new("RGB", (width, height), "#070d18")
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 22), "M3 · SIX WORKFLOWS, EDITABLE PROJECTS", font=font(FONT_DISPLAY, 30), fill="#f8fafc")
        draw.text(
            (margin, 62),
            "Native 1080×1350 · frozen snapshot · same renderer for preview and PNG",
            font=font(FONT, 16), fill="#94a3b8",
        )
        for index, row in enumerate(chosen):
            key = row.project.template_key
            definition = m3.template_def(key)
            col, line = index % 3, index // 3
            x = margin + col * (thumb_w + gap)
            y = header_h + margin + line * (thumb_h + label_h + gap)
            canvas.paste(fit(Path(row.path), (thumb_w, thumb_h)), (x, y))
            accent = COLORS[definition["series"]]["accent"]
            draw.rectangle((x, y, x + thumb_w - 1, y + 4), fill=accent)
            draw.text((x, y + thumb_h + 8), f"{index + 1:02d} · {definition['name']}", font=font(FONT_BOLD, 16), fill=accent)
            headline = row.metadata.get("headline") or row.project.headline or ""
            headline_lines = wrap(draw, headline, font(FONT, 13), thumb_w)[:2]
            for line_index, text in enumerate(headline_lines):
                draw.text((x, y + thumb_h + 30 + line_index * 17), text, font=font(FONT, 13), fill="#cbd5e1")
            draw.text((x, y + thumb_h + label_h - 20), f"Project #{row.project_id} · snapshot #{row.project.snapshot_id or '—'}", font=font(FONT, 11), fill="#64748b")
        canvas.save(contact_path)

        # HTML review index
        cards = []
        for index, row in enumerate(chosen):
            key = row.project.template_key
            definition = m3.template_def(key)
            metadata = row.metadata or {}
            png_name = Path(row.path).name
            phone_path = metadata.get("phone_path")
            phone_name = Path(phone_path).name if phone_path else ""
            headline = html.escape(metadata.get("headline") or row.project.headline or "")
            cards.append(f"""
            <article class="card {definition['series']}">
              <div class="card-top"><span class="badge">{html.escape(definition['series'].title())}</span><span class="num">{index + 1:02d}</span></div>
              <img src="{html.escape(png_name)}" alt="{html.escape(definition['name'])}">
              <h2>{html.escape(definition['name'])}</h2>
              <p class="headline">{headline}</p>
              <dl>
                <dt>Project</dt><dd><a href="http://127.0.0.1:8000/projects/{row.project_id}">#{row.project_id}</a></dd>
                <dt>Snapshot</dt><dd>#{row.project.snapshot_id or '—'} · frozen</dd>
                <dt>Sample</dt><dd>{html.escape(metadata.get('sample_text') or '')}</dd>
                <dt>Units</dt><dd>{html.escape(metadata.get('units') or '')}</dd>
              </dl>
              <div class="links"><a href="{html.escape(png_name)}">Open 1080×1350 PNG</a>{f'<a href="{html.escape(phone_name)}">Phone 390</a>' if phone_name else ''}</div>
            </article>""")
        html_doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>M3 Review Gallery</title>
<style>
body{{margin:0;background:#070d18;color:#f8fafc;font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1280px;margin:0 auto;padding:42px 28px 60px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:42px;margin:0 0 8px}}
.lede{{color:#94a3b8;font-size:15px;line-height:1.6;max-width:900px;margin:0 0 28px}}
.meta{{display:flex;gap:18px;flex-wrap:wrap;color:#64748b;font-size:12px;margin-bottom:28px}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}}
.card{{background:#101a2b;border:1px solid #22314a;border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:10px}}
.card.wednesday{{border-top:3px solid #f97316}} .card.sunday{{border-top:3px solid #38bdf8}}
.card img{{width:100%;aspect-ratio:1080/1350;object-fit:cover;border-radius:9px;border:1px solid #22314a;display:block}}
.card-top{{display:flex;justify-content:space-between;align-items:center}}
.badge{{font-size:9px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:#94a3b8;border:1px solid #22314a;border-radius:999px;padding:3px 7px}}
.num{{font-family:Bahnschrift,'Arial Narrow',sans-serif;color:#64748b}}
.card h2{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:20px;margin:0}}
.headline{{color:#cbd5e1;font-size:13px;line-height:1.45;margin:0;min-height:38px}}
dl{{display:grid;grid-template-columns:70px 1fr;gap:4px 8px;margin:0;font-size:10px;line-height:1.4}}
dt{{color:#64748b}} dd{{margin:0;color:#94a3b8;word-break:break-word}}
.links{{display:flex;gap:8px;flex-wrap:wrap;margin-top:auto}}
.links a{{color:#fb923c;border:1px solid #22314a;border-radius:7px;padding:6px 8px;font-size:11px;text-decoration:none}}
.links a:hover{{border-color:#fb923c}}
.note{{margin-top:28px;border:1px solid #22314a;border-radius:12px;padding:16px;color:#94a3b8;font-size:13px;line-height:1.6}}
a{{color:#fb923c}}
@media(max-width:1000px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media(max-width:640px){{.grid{{grid-template-columns:1fr}}}}
</style></head>
<body><main>
<h1>M3 · Six editable workflows</h1>
<p class="lede">Each card below is a saved, snapshot-bound project exported at 1080×1350 with the same server renderer used by the live preview. The 390px phone previews are resized from the native PNG. Prior M2.2 exports are preserved separately.</p>
<div class="meta"><span>Generated {now:%d %b %Y %H:%M} (Europe/Athens)</span><span>Snapshot #{chosen[0].project.snapshot_id or '—'}</span><span>6/6 native exports verified</span></div>
<div class="grid">{''.join(cards)}</div>
<div class="note"><b>Reopen the Studio:</b> start the local server, then open <a href="http://127.0.0.1:8000/create">http://127.0.0.1:8000/create</a> or <a href="http://127.0.0.1:8000/projects">http://127.0.0.1:8000/projects</a>. Saved projects keep their frozen data bundle; a global data refresh only affects new projects. No publishing, deployment or push is part of M3.</div>
</main></body></html>"""
        html_path.write_text(html_doc, encoding="utf-8")
        manifest = {
            "variant": "M3",
            "generated_at": now.isoformat(),
            "snapshot_id": chosen[0].project.snapshot_id,
            "contact_sheet": str(contact_path.resolve()),
            "gallery_html": str(html_path.resolve()),
            "projects": [
                {
                    "template_key": row.project.template_key,
                    "template_name": m3.template_def(row.project.template_key)["name"],
                    "project_id": row.project_id,
                    "project_name": row.project.name,
                    "headline": row.metadata.get("headline") or row.project.headline,
                    "subtitle": row.metadata.get("subtitle") or row.project.subtitle,
                    "snapshot_id": row.project.snapshot_id,
                    "png": str(Path(row.path).resolve()),
                    "phone": row.metadata.get("phone_path"),
                    "html": row.metadata.get("html_path"),
                    "width": row.width,
                    "height": row.height,
                    "sample": row.metadata.get("sample_text"),
                    "units": row.metadata.get("units"),
                    "filters": row.metadata.get("filters"),
                }
                for row in chosen
            ],
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps({
            "ok": True,
            "contact_sheet": str(contact_path.resolve()),
            "gallery_html": str(html_path.resolve()),
            "manifest": str(manifest_path.resolve()),
            "count": len(chosen),
        }, indent=2))
