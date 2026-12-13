import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.models import DataSnapshot
from analytics.services.prototypes import build_payloads, write_metadata
from exports.models import PrototypeExport


class Command(BaseCommand):
    help = "Render the six M2 visual prototypes at 1080x1350 with Playwright Chromium."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="")

    def handle(self, *args, **options):
        payloads, snapshot = build_payloads()
        now = datetime.now(ZoneInfo("Europe/Athens"))
        base = Path(options["out_dir"]) if options.get("out_dir") else (
            Path(settings.DATA_ROOT) / "exports" / "prototypes" / f"M2_{now:%Y-%m-%d}"
        )
        out_dir = base
        suffix = 2
        while out_dir.exists():
            out_dir = base.with_name(f"{base.name}_v{suffix}")
            suffix += 1
        html_dir = out_dir / "html"
        mobile_dir = out_dir / "mobile"
        html_dir.mkdir(parents=True, exist_ok=True)
        mobile_dir.mkdir(parents=True, exist_ok=True)

        metadata = write_metadata(payloads, snapshot, out_dir)
        results = []
        errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            context = browser.new_context(
                viewport={"width": 1080, "height": 1350},
                device_scale_factor=1,
                color_scheme="dark",
            )
            page = context.new_page()
            page.set_default_timeout(30000)
            for payload in payloads:
                slug = payload["slug"]
                html_path = html_dir / f"{slug}.html"
                png_path = out_dir / f"{slug}.png"
                html_path.write_text(payload["html"], encoding="utf-8")
                page.set_content(payload["html"], wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(250)
                overflow = page.evaluate("""
                    () => {
                      const W = 1080, H = 1350;
                      const bad = [];
                      for (const el of document.querySelectorAll('.slide *')) {
                        const r = el.getBoundingClientRect();
                        if (r.width < 0 || r.height < 0) continue;
                        if (r.bottom > H + 1 || r.right > W + 1 || r.top < -1 || r.left < -1) {
                          bad.push({tag: el.tagName, cls: el.className?.toString?.() || '',
                                    top:r.top, right:r.right, bottom:r.bottom, left:r.left});
                        }
                      }
                      return {scrollWidth: document.documentElement.scrollWidth,
                              scrollHeight: document.documentElement.scrollHeight, bad: bad.slice(0, 12)};
                    }
                """)
                page.screenshot(path=str(png_path), type="png", full_page=False)
                with Image.open(png_path) as im:
                    im.verify()
                with Image.open(png_path) as im:
                    width, height = im.size
                    extrema = im.convert("RGB").getextrema()
                    colors = len(im.convert("RGB").getcolors(maxcolors=200000) or [])
                    mobile = im.resize((390, 488), Image.Resampling.LANCZOS)
                    mobile_path = mobile_dir / f"{slug}_mobile.png"
                    mobile.save(mobile_path)
                is_valid = (
                    width == 1080 and height == 1350
                    and png_path.stat().st_size > 10_000
                    and any(lo != hi for lo, hi in extrema)
                    and overflow["scrollWidth"] <= 1080
                    and overflow["scrollHeight"] <= 1350
                    and not overflow["bad"]
                )
                row = {
                    "slug": slug,
                    "series": payload["series"],
                    "png": str(png_path.resolve()),
                    "mobile": str(mobile_path.resolve()),
                    "html": str(html_path.resolve()),
                    "width": width,
                    "height": height,
                    "bytes": png_path.stat().st_size,
                    "colors": colors,
                    "overflow": overflow,
                    "valid": is_valid,
                    "meta": payload.get("meta", {}),
                }
                results.append(row)
                if not is_valid:
                    errors.append(slug)
            browser.close()

        # Persist only after the Playwright sync context has exited; Django
        # refuses synchronous ORM calls inside Playwright's async context.
        for row in results:
            PrototypeExport.objects.update_or_create(
                slug=row["slug"],
                defaults={
                    "series": row["series"],
                    "path": row["png"],
                    "width": row["width"],
                    "height": row["height"],
                    "snapshot": snapshot,
                    "metadata": {**row.get("meta", {}), "overflow": row["overflow"]},
                },
            )

        metadata["exports"] = results
        (out_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        summary = {
            "out_dir": str(out_dir.resolve()),
            "snapshot_id": snapshot.id if snapshot else None,
            "count": len(results),
            "valid": sum(1 for r in results if r["valid"]),
            "errors": errors,
            "exports": results,
        }
        self.stdout.write(json.dumps(summary, indent=2))
        if errors:
            raise CommandError(f"Prototype validation failed: {', '.join(errors)}")
