import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from analytics.models import DataSnapshot
from analytics.services.prototypes_m21 import V6_DIR, build_payloads, write_metadata
from exports.models import PrototypeExport

ORDER = [
    "wednesday_01_pace_vs_ppp_differential",
    "wednesday_02_usage_vs_true_shooting",
    "wednesday_03_three_point_snipers",
    "sunday_01_team_matchup",
    "sunday_02_positional_matchup",
    "sunday_03_recent_form",
]
LABELS = {
    "wednesday_01_pace_vs_ppp_differential": "1 · Pace vs PPP Differential",
    "wednesday_02_usage_vs_true_shooting": "2 · Usage vs True Shooting",
    "wednesday_03_three_point_snipers": "3 · Three-Point Snipers",
    "sunday_01_team_matchup": "4 · Team Matchup",
    "sunday_02_positional_matchup": "5 · Positional Matchup",
    "sunday_03_recent_form": "6 · Recent Form",
}
FONT_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_DISPLAY = Path(r"C:\Windows\Fonts\bahnschrift.ttf")


def font(path: Path, size: int):
    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        return ImageFont.load_default()


def fit(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as im:
        image = im.convert("RGB")
        image.thumbnail(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", size, "#070d18")
        canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
        return canvas


def label(draw, xy, text, f, fill="#f8fafc"):
    draw.text(xy, text, font=f, fill=fill)


def comparison_sheet(v6_dir: Path, m21_dir: Path, out_path: Path):
    thumb_w, thumb_h = 480, 600
    margin, gap, label_h, header_h = 24, 20, 44, 78
    width = margin * 2 + thumb_w * 2 + gap
    height = header_h + margin + len(ORDER) * (thumb_h + label_h + gap)
    canvas = Image.new("RGB", (width, height), "#070d18")
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 20), "M2.1 · BEFORE / AFTER", font=font(FONT_DISPLAY, 34), fill="#f8fafc")
    draw.text((margin, 56), "Left: v6   ·   Right: M2.1   ·   same pinned snapshot and fixtures", font=font(FONT, 17), fill="#94a3b8")
    y = header_h + margin
    for idx, slug in enumerate(ORDER, start=1):
        draw.text((margin, y), f"{idx:02d}  {LABELS[slug]}", font=font(FONT_BOLD, 20), fill="#f97316" if idx <= 3 else "#38bdf8")
        y += label_h
        left = fit(v6_dir / f"{slug}.png", (thumb_w, thumb_h))
        right = fit(m21_dir / f"{slug}.png", (thumb_w, thumb_h))
        canvas.paste(left, (margin, y))
        canvas.paste(right, (margin + thumb_w + gap, y))
        draw.text((margin + 8, y + 8), "v6", font=font(FONT_BOLD, 20), fill="#f8fafc")
        draw.text((margin + thumb_w + gap + 8, y + 8), "M2.1", font=font(FONT_BOLD, 20), fill="#f8fafc")
        y += thumb_h + gap
    canvas.save(out_path)


def contact_sheet(directory: Path, out_path: Path, title: str):
    cols, rows = 3, 2
    thumb_w, thumb_h = 330, 413
    margin, gap, label_h, header_h = 18, 18, 34, 64
    width = margin * 2 + cols * thumb_w + (cols - 1) * gap
    height = header_h + margin + rows * (thumb_h + label_h + gap)
    canvas = Image.new("RGB", (width, height), "#070d18")
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 16), title, font=font(FONT_DISPLAY, 28), fill="#f8fafc")
    for idx, slug in enumerate(ORDER):
        col, row = idx % cols, idx // cols
        x = margin + col * (thumb_w + gap)
        y = header_h + margin + row * (thumb_h + label_h + gap)
        image = fit(directory / f"{slug}.png", (thumb_w, thumb_h))
        canvas.paste(image, (x, y))
        draw.text((x, y + thumb_h + 6), LABELS[slug], font=font(FONT, 15), fill="#94a3b8")
    canvas.save(out_path)


class Command(BaseCommand):
    help = "Render the M2.1 six phone-first prototypes at 1080x1350."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="")

    def handle(self, *args, **options):
        payloads, pin = build_payloads()
        now = datetime.now(ZoneInfo("Europe/Athens"))
        base = Path(options["out_dir"]) if options.get("out_dir") else (
            Path(settings.DATA_ROOT) / "exports" / "prototypes" / f"M2.1_{now:%Y-%m-%d}"
        )
        out_dir = base
        suffix = 2
        while out_dir.exists():
            out_dir = base.with_name(f"{base.name}_v{suffix}")
            suffix += 1
        html_dir, mobile_dir = out_dir / "html", out_dir / "mobile"
        html_dir.mkdir(parents=True, exist_ok=True)
        mobile_dir.mkdir(parents=True, exist_ok=True)
        metadata = write_metadata(payloads, pin, out_dir)
        results, errors = [], []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            context = browser.new_context(viewport={"width": 1080, "height": 1350}, device_scale_factor=1, color_scheme="dark")
            page = context.new_page()
            page.set_default_timeout(30000)
            for payload in payloads:
                slug = payload["slug"]
                html_path = html_dir / f"{slug}.html"
                png_path = out_dir / f"{slug}.png"
                html_path.write_text(payload["html"], encoding="utf-8")
                page.set_content(payload["html"], wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                overflow = page.evaluate("""
                    () => {
                      const H = 1350, W = 1080;
                      const footer = document.querySelector('.footer').getBoundingClientRect();
                      const bad = [];
                      for (const el of document.querySelectorAll('.top *, .metric-kicker, .headline, .subhead, .body *')) {
                        const r = el.getBoundingClientRect();
                        if (r.width <= 0 || r.height <= 0) continue;
                        if (r.bottom > H + 1 || r.right > W + 1 || r.left < -1 || r.top < -1) {
                          bad.push({tag: el.tagName, cls: el.className?.toString?.() || '', reason: 'canvas', r});
                        } else if (r.bottom > footer.top - 1) {
                          bad.push({tag: el.tagName, cls: el.className?.toString?.() || '', reason: 'footer-overlap', r});
                        }
                      }
                      return {scrollWidth: document.documentElement.scrollWidth, scrollHeight: document.documentElement.scrollHeight,
                              footerTop: footer.top, bad: bad.slice(0, 20)};
                    }
                """)
                page.screenshot(path=str(png_path), type="png", full_page=False)
                with Image.open(png_path) as im:
                    im.verify()
                with Image.open(png_path) as im:
                    width, height = im.size
                    extrema = im.convert("RGB").getextrema()
                    mobile_path = mobile_dir / f"{slug}_mobile.png"
                    im.convert("RGB").resize((390, 488), Image.Resampling.LANCZOS).save(mobile_path)
                valid = (
                    width == 1080 and height == 1350
                    and png_path.stat().st_size > 10_000
                    and any(lo != hi for lo, hi in extrema)
                    and overflow["scrollWidth"] <= 1080
                    and overflow["scrollHeight"] <= 1350
                    and not overflow["bad"]
                )
                results.append({
                    "slug": slug, "series": payload["series"], "issue": payload.get("issue"),
                    "png": str(png_path.resolve()), "mobile": str(mobile_path.resolve()),
                    "html": str(html_path.resolve()), "width": width, "height": height,
                    "bytes": png_path.stat().st_size, "overflow": overflow, "valid": valid,
                })
                if not valid:
                    errors.append(slug)
            browser.close()

        # Persist pointers only after Playwright exits (sync ORM context).
        for row in results:
            payload = next(p for p in payloads if p["slug"] == row["slug"])
            previous = PrototypeExport.objects.filter(slug=row["slug"]).first()
            previous_v6 = str((V6_DIR / f"{row['slug']}.png").resolve())
            PrototypeExport.objects.update_or_create(
                slug=row["slug"],
                defaults={
                    "series": row["series"], "path": row["png"],
                    "width": row["width"], "height": row["height"],
                    "snapshot": DataSnapshot.objects.get(pk=pin["pinned_snapshot_id"]),
                    "metadata": {**payload.get("meta", {}), "variant": "M2.1", "v6_path": previous_v6,
                                 "overflow": row["overflow"]},
                },
            )

        metadata["exports"] = results
        (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        comparison_sheet(V6_DIR, out_dir, out_dir / "comparison_v6_vs_m21.png")
        contact_sheet(out_dir, out_dir / "contact_sheet_m21.png", "M2.1 · CONTACT SHEET")
        contact_sheet(V6_DIR, out_dir / "contact_sheet_v6.png", "v6 · CONTACT SHEET")

        summary = {
            "out_dir": str(out_dir.resolve()),
            "variant": "M2.1",
            "snapshot": pin["pinned_snapshot_id"],
            "count": len(results),
            "valid": sum(1 for r in results if r["valid"]),
            "errors": errors,
            "comparison_sheet": str((out_dir / "comparison_v6_vs_m21.png").resolve()),
            "contact_sheet": str((out_dir / "contact_sheet_m21.png").resolve()),
            "exports": results,
        }
        self.stdout.write(json.dumps(summary, indent=2))
        if errors:
            raise CommandError(f"M2.1 validation failed: {', '.join(errors)}")
