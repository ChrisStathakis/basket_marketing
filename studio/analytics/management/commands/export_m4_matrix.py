"""Render every computable M4 idea and build the 90-ID matrix + 20-design gallery."""
from __future__ import annotations

import csv
import html
import json
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from analytics.services import m3, m4_catalog, m4_discovery, m4_ideas

TZ = ZoneInfo("Europe/Athens")
FONT = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT_DISPLAY = Path(r"C:\Windows\Fonts\bahnschrift.ttf")
COLORS = {
    "wednesday": {"accent": "#F97316", "secondary": "#FBBF24"},
    "sunday": {"accent": "#38BDF8", "secondary": "#2DD4BF"},
}
OVERFLOW_JS = """
() => {
  const H = 1350, W = 1080;
  const footer = document.querySelector('.footer');
  const footerTop = footer ? footer.getBoundingClientRect().top : H;
  const bad = [];
  for (const el of document.querySelectorAll('.top *, .kicker, .headline, .subhead, .fixture-band, .body *')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    if (r.bottom > H + 1 || r.right > W + 1 || r.left < -1 || r.top < -1) {
      bad.push({tag: el.tagName, cls: (el.className || '').toString(), reason: 'canvas'});
    } else if (r.bottom > footerTop - 1) {
      bad.push({tag: el.tagName, cls: (el.className || '').toString(), reason: 'footer'});
    }
  }
  return {
    scrollWidth: document.documentElement.scrollWidth,
    scrollHeight: document.documentElement.scrollHeight,
    footerTop,
    chartNodes: document.querySelectorAll('svg, .m4-record, .m4-sim, .m4-profile, .m4-category, .m4-small-grid, .m4-clues, .m4-quiz-grid, .m4-splits, .m4-rank, .m4-pair, .m4-stacked, .m4-legend').length,
    bad: bad.slice(0, 20),
  };
}
"""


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


def slot_for(rows: list[dict]) -> list[dict]:
    selected = []
    for chart_type in m4_catalog.CHART_TYPES:
        candidates = [row for row in rows if row["chart_type"] == chart_type and row.get("rendered") and row.get("overflow_ok")]
        if not candidates:
            candidates = [row for row in rows if row["chart_type"] == chart_type and row.get("rendered")]
        if not candidates:
            candidates = [row for row in rows if row["chart_type"] == chart_type]
        if not candidates:
            continue
        candidates.sort(key=lambda row: (
            0 if row.get("status") == "available" else 1,
            -(row.get("visual_clarity") or 0),
            row["id"],
        ))
        selected.append({**candidates[0], "chart_type": chart_type, "chart_name": m4_catalog.CHART_TYPES[chart_type]["name"]})
    return selected


class Command(BaseCommand):
    help = "Render every available/partial M4 idea, write the 90-ID matrix and build the 20-type gallery."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="")
        parser.add_argument("--no-render", action="store_true", help="Build matrix statuses without Playwright screenshots.")

    def handle(self, *args, **options):
        bundle = m3.build_bundle()
        rows = m4_ideas.matrix_rows(bundle)
        now = datetime.now(TZ)
        base = Path(options["out_dir"]) if options.get("out_dir") else (
            Path(settings.DATA_ROOT) / "exports" / "m4" / f"M4_{now:%Y-%m-%d}"
        )
        out_dir = base
        suffix = 2
        while out_dir.exists():
            out_dir = base.with_name(f"{base.name}_v{suffix}")
            suffix += 1
        renders = out_dir / "renders"
        renders.mkdir(parents=True, exist_ok=True)
        matrix_rows = []
        errors = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1, color_scheme="dark")
            page.set_default_timeout(30000)
            for row in rows:
                item = {
                    "id": row["id"],
                    "title": row["title"],
                    "series": row["series"],
                    "metric": row["metric"],
                    "chart_type": row["chart_type"],
                    "chart_name": row.get("chart_name"),
                    "entity_type": row["entity_type"],
                    "status": row.get("status"),
                    "data_status": row.get("data_status"),
                    "reason": row.get("reason") or row.get("blocked_reason") or "",
                    "required_data": row.get("required_data") or [],
                    "headline": row.get("headline"),
                    "sample_text": row.get("sample_text"),
                    "rendered": False,
                    "overflow_ok": False,
                    "chart_nodes": 0,
                    "render_error": "",
                    "png": None,
                    "phone": None,
                    "html": None,
                }
                if not row.get("available") or options.get("no_render"):
                    item["render_error"] = item["reason"] or ("render disabled" if options.get("no_render") else "not computable")
                    matrix_rows.append(item)
                    continue
                try:
                    evidence = m4_ideas.build_evidence(row["id"], bundle, row.get("config"))
                    html_doc = m3.render_evidence_html(evidence, evidence.get("headline"), evidence.get("subtitle"))
                    safe = f"{row['id']:02d}_{row['series']}_{row['chart_type']}"
                    html_path = renders / f"{safe}.html"
                    png_path = renders / f"{safe}.png"
                    phone_path = renders / f"{safe}_390.png"
                    html_path.write_text(html_doc, encoding="utf-8")
                    page.set_content(html_doc, wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(120)
                    overflow = page.evaluate(OVERFLOW_JS)
                    page.screenshot(path=str(png_path), type="png", full_page=False)
                    with Image.open(png_path) as image:
                        width, height = image.size
                        image.convert("RGB").resize((390, 488), Image.Resampling.LANCZOS).save(phone_path)
                    item.update({
                        "rendered": True,
                        "overflow": overflow,
                        "overflow_ok": not overflow.get("bad") and overflow.get("scrollWidth", 0) <= 1080 and overflow.get("scrollHeight", 0) <= 1350,
                        "chart_nodes": overflow.get("chartNodes", 0),
                        "width": width,
                        "height": height,
                        "png": str(png_path.resolve()),
                        "phone": str(phone_path.resolve()),
                        "html": str(html_path.resolve()),
                        "render_error": "",
                    })
                except Exception as exc:  # noqa: BLE001
                    item["render_error"] = f"{type(exc).__name__}: {exc}"
                    errors.append(row["id"])
                matrix_rows.append(item)
            browser.close()

        # Persist machine-readable matrix.
        counts = {
            "registered": len(matrix_rows),
            "canonical": sum(1 for row in matrix_rows if row["id"] <= 90),
            "custom": sum(1 for row in matrix_rows if row["id"] > 90),
            "available": sum(1 for row in matrix_rows if row["status"] == "available"),
            "partial": sum(1 for row in matrix_rows if row["status"] == "partial"),
            "blocked": sum(1 for row in matrix_rows if str(row["status"]).startswith("blocked")),
            "missing_source": sum(1 for row in matrix_rows if row["status"] == "blocked_missing_source"),
            "missing_ingestion": sum(1 for row in matrix_rows if row["status"] == "blocked_missing_ingestion"),
            "implementation_gaps": sum(1 for row in matrix_rows if row["status"] == "blocked_implementation_gap"),
            "rendered": sum(1 for row in matrix_rows if row["rendered"]),
            "rendered_ok": sum(1 for row in matrix_rows if row["rendered"] and row["overflow_ok"] and row["chart_nodes"] > 0),
            "render_failures": sum(
                1 for row in matrix_rows
                if row["status"] in ("available", "partial")
                and (not row["rendered"] or not row["overflow_ok"] or row["chart_nodes"] <= 0)
            ),
        }
        matrix_payload = {
            "variant": "M4",
            "generated_at": now.isoformat(),
            "snapshot": bundle.get("snapshot"),
            "source": bundle.get("source"),
            "weights": m4_discovery.WEIGHTS,
            "counts": counts,
            "rows": matrix_rows,
        }
        matrix_json = out_dir / "matrix.json"
        matrix_csv = out_dir / "matrix.csv"
        matrix_json.write_text(json.dumps(matrix_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        with matrix_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["id", "series", "title", "metric", "chart_type", "status", "rendered", "overflow_ok", "chart_nodes", "render_error", "png", "phone", "headline", "sample"])
            for row in matrix_rows:
                writer.writerow([
                    row["id"], row["series"], row["title"], row["metric"], row["chart_type"], row["status"],
                    row["rendered"], row["overflow_ok"], row["chart_nodes"], row["render_error"],
                    row["png"] or "", row["phone"] or "", row["headline"] or "", row["sample_text"] or "",
                ])

        # 20-style gallery
        selected = slot_for(matrix_rows)
        thumb_w, thumb_h = 250, 313
        cols, margin, gap, label_h, header_h = 4, 22, 16, 70, 100
        rows_count = (len(selected) + cols - 1) // cols
        width = margin * 2 + cols * thumb_w + (cols - 1) * gap
        height = header_h + margin + rows_count * (thumb_h + label_h + gap)
        canvas = Image.new("RGB", (width, height), "#070d18")
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 20), "M4 · 20 VISUALIZATION TYPES / 90-IDEA REGISTRY", font=font(FONT_DISPLAY, 28), fill="#f8fafc")
        draw.text(
            (margin, 60),
            f"Registered {counts['registered']} · available {counts['available']} · partial {counts['partial']} · blocked {counts['blocked']} · rendered {counts['rendered_ok']} · families 19/20",
            font=font(FONT, 15), fill="#94a3b8",
        )
        for index, item in enumerate(selected):
            col, line = index % cols, index // cols
            x = margin + col * (thumb_w + gap)
            y = header_h + margin + line * (thumb_h + label_h + gap)
            if item.get("png") and Path(item["png"]).exists():
                canvas.paste(fit(Path(item["png"]), (thumb_w, thumb_h)), (x, y))
            else:
                draw.rectangle((x, y, x + thumb_w, y + thumb_h), fill="#101a2b", outline="#22314a")
                draw.text((x + 12, y + 20), "DATA UNAVAILABLE", font=font(FONT_BOLD, 13), fill="#fb7185")
                draw.text((x + 12, y + 42), (item.get("status") or "").replace("_", " ")[:32], font=font(FONT, 11), fill="#94a3b8")
            accent = COLORS[item["series"]]["accent"]
            draw.rectangle((x, y, x + thumb_w - 1, y + 3), fill=accent)
            draw.text((x, y + thumb_h + 7), f"{item['id']:02d} · {item['chart_name']}", font=font(FONT_BOLD, 13), fill=accent)
            for line_index, text in enumerate(wrap(draw, item["title"], font(FONT, 11), thumb_w)[:2]):
                draw.text((x, y + thumb_h + 24 + line_index * 14), text, font=font(FONT, 11), fill="#cbd5e1")
            draw.text((x, y + thumb_h + label_h - 16), f"{item['status']} · {'rendered' if item['rendered'] else 'blocked'}", font=font(FONT, 10), fill="#64748b")
        gallery_png = out_dir / f"M4_gallery_{now:%Y-%m-%d}.png"
        canvas.save(gallery_png)

        cards = []
        for item in selected:
            png_name = Path(item["png"]).name if item.get("png") else ""
            phone_name = Path(item["phone"]).name if item.get("phone") else ""
            img = (
                f'<img src="renders/{html.escape(png_name)}" alt="{html.escape(item["title"])}">'
                if png_name else '<div class="missing">DATA UNAVAILABLE</div>'
            )
            links = ""
            if png_name:
                links += f'<a href="renders/{html.escape(png_name)}">Open 1080×1350</a>'
            if phone_name:
                links += f'<a href="renders/{html.escape(phone_name)}">Phone 390</a>'
            links += f'<a href="http://127.0.0.1:8000/ideas/{item["id"]}">Open idea</a>'
            cards.append(f"""
            <article class="card {item['series']}">
              <div class="top"><span class="badge">{html.escape(item['series'].title())}</span><span class="num">{item['id']:02d}</span></div>
              {img}
              <h2>{html.escape(item['chart_name'])}</h2>
              <p class="title">{html.escape(item['title'])}</p>
              <p class="meta">{html.escape(item['metric'])}</p>
              <p class="status">{html.escape(item['status'])}{' · rendered' if item['rendered'] else ''}</p>
              <div class="links">{links}</div>
            </article>""")
        gallery_html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>M4 Gallery</title>
<style>
body{{margin:0;background:#070d18;color:#f8fafc;font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1280px;margin:0 auto;padding:40px 28px 60px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:40px;margin:0 0 8px}}
.lede{{color:#94a3b8;font-size:15px;line-height:1.6;max-width:960px;margin:0 0 10px}}
.meta{{color:#64748b;font-size:12px;margin-bottom:24px}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}}
.card{{background:#101a2b;border:1px solid #22314a;border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:8px}}
.card.wednesday{{border-top:3px solid #f97316}} .card.sunday{{border-top:3px solid #38bdf8}}
.card img{{width:100%;aspect-ratio:1080/1350;object-fit:cover;border-radius:8px;display:block;border:1px solid #22314a}}
.missing{{aspect-ratio:1080/1350;display:flex;align-items:center;justify-content:center;background:#0b1120;border:1px dashed #fb7185;border-radius:8px;color:#fb7185;font-size:11px}}
.top{{display:flex;justify-content:space-between;align-items:center}}
.badge{{font-size:9px;letter-spacing:.1em;text-transform:uppercase;color:#94a3b8;border:1px solid #22314a;border-radius:999px;padding:3px 6px}}
.num{{font-family:Bahnschrift,sans-serif;color:#64748b;font-size:17px}}
h2{{font-family:Bahnschrift,sans-serif;font-size:17px;margin:0}}
.title{{margin:0;color:#f8fafc;font-size:13px;line-height:1.3}}
.meta{{margin:0;color:#94a3b8;font-size:10px;line-height:1.35}}
.status{{margin:0;color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:.05em}}
.links{{display:flex;gap:6px;flex-wrap:wrap;margin-top:auto}}
.links a{{color:#fb923c;border:1px solid #22314a;border-radius:6px;padding:5px 7px;font-size:10px;text-decoration:none}}
.note{{margin-top:26px;border:1px solid #22314a;border-radius:12px;padding:16px;color:#94a3b8;font-size:13px;line-height:1.6}}
@media(max-width:1100px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media(max-width:620px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>M4 · 20 visualization types</h1>
<p class="lede">One representative design per visualization family. Native PNGs and 390px previews are in <code>renders/</code>; the full 90-ID availability and rendering matrix is <code>matrix.json</code> / <code>matrix.csv</code>.</p>
<div class="meta">Generated {now:%d %b %Y %H:%M} · snapshot #{bundle.get('snapshot', {}).get('id') or '—'} · registered {counts['registered']} · available {counts['available']} · partial {counts['partial']} · blocked {counts['blocked']} · rendered OK {counts['rendered_ok']} · families 19/20</div>
<div class="grid">{''.join(cards)}</div>
<div class="note"><b>Evidence discipline:</b> blocked ideas are not rendered with substitute metrics. The histogram family is implemented, but idea 55 is blocked because the source CV is not verified scoring variation; it is not replaced by a different metric. Nineteen of the twenty families have a computable design. Partial ideas are labelled; public graphics use full metric names, completed games/seasons only, source and sample. M3 project exports and the approved M2.2 archive remain in place.</div>
</main></body></html>"""
        gallery_html_path = out_dir / "gallery.html"
        gallery_html_path.write_text(gallery_html, encoding="utf-8")
        summary = {
            "ok": True,
            "out_dir": str(out_dir.resolve()),
            "matrix_json": str(matrix_json.resolve()),
            "matrix_csv": str(matrix_csv.resolve()),
            "gallery_png": str(gallery_png.resolve()),
            "gallery_html": str(gallery_html_path.resolve()),
            "counts": counts,
            "errors": errors,
            "weights": m4_discovery.WEIGHTS,
        }
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
        if counts["render_failures"]:
            raise CommandError(f"M4 render failures: {counts['render_failures']}")
