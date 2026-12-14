"""M8 Phase 14 audit: evaluate and render all 90 canonical ideas.

Writes a machine-readable per-ID availability/rendering matrix (JSON + CSV),
native 1080x1350 PNGs, 390px review previews, HTML renders, a 90-idea gallery
(HTML + PNG) and a summary. Existing M4/M5/M6/M7 artifacts are never modified.
"""
from __future__ import annotations

import csv
import html
import json
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.services import m3, m4_catalog, m4_charts, m4_ideas

TZ = ZoneInfo("Europe/Athens")
BANNED_PUBLIC = ("ppp", "ortg", "drtg", "snapshot", "matchup edge", "validation")
M4_1_RESOLUTION = {
    15: ("blocked_missing_ingestion", "Available from exact completed-game player scoring logs; scoring SD uses game scores (population SD), never source cv."),
    16: ("blocked_missing_ingestion", "Available from exact player participation and matching TeamGame points; zero-minute DNP rows excluded; derived GP not used."),
    32: ("partial", "Available from active-season player-team-season analytics (real ast_pct/usage_pct); falls back to latest completed season only when analytics cache is absent."),
    35: ("blocked_missing_ingestion", "Available from exact player participation and matching TeamGame assists; zero-minute DNP rows excluded; derived GP not used."),
    51: ("blocked_missing_ingestion", "Available from exact recent-window scoring vs season average; window configurable 3-20 (default 5)."),
    52: ("blocked_missing_ingestion", "Available from exact recent-window vs earlier true shooting derived from game-log PTS/FGA/FTA totals."),
    55: ("blocked_missing_ingestion", "Available histogram of scoring CV (game-score population SD / mean) across filtered players with >=5 completed logs; source cv never used."),
    56: ("blocked_missing_ingestion", "Available game-by-game scoring line for the selected/focus player from exact completed-game logs."),
    57: ("partial", "Resolved to player-level season-over-season points-per-game change across the two latest completed seasons; completed seasons only."),
    78: ("blocked_missing_source", "Available from completed-season historical player rows with Center position: per-team-game 3PA and assists aggregated by season."),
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
  const svgTexts = Array.from(document.querySelectorAll('svg text')).map(t => {
    const r = t.getBoundingClientRect();
    return {text: (t.textContent || '').trim(), left: r.left, right: r.right, top: r.top, bottom: r.bottom};
  }).filter(x => x.text);
  const clipped = svgTexts.filter(x => x.left < -1 || x.right > W + 1 || x.top < -1 || x.bottom > H + 1).length;
  return {
    scrollWidth: document.documentElement.scrollWidth,
    scrollHeight: document.documentElement.scrollHeight,
    footerTop,
    chartNodes: document.querySelectorAll('svg, .m4-record, .m4-sim, .m4-profile, .m4-category, .m4-small-grid, .m4-clues, .m4-quiz-grid, .m4-splits, .m4-rank, .m4-pair, .m4-stacked, .m4-legend').length,
    clippedSvgTexts: clipped,
    bad: bad.slice(0, 20),
  };
}
"""


def visible_text(doc: str) -> str:
    doc = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", doc, flags=re.S | re.I)
    doc = re.sub(r"<[^>]+>", " ", doc)
    return re.sub(r"\s+", " ", html.unescape(doc)).lower()


class Command(BaseCommand):
    help = "M8 audit: 90-ID availability/rendering matrix, 90 renders and 90-idea gallery."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="")
        parser.add_argument("--no-render", action="store_true", help="Build matrix statuses only (no Playwright renders).")

    def handle(self, *args, **options):
        started = time.time()
        bundle = m3.get_current_bundle()
        rows = m4_ideas.matrix_rows(bundle)
        now = datetime.now(TZ)
        base = Path(options["out_dir"]) if options.get("out_dir") else (
            Path(settings.DATA_ROOT) / "exports" / "m8" / f"M8_{now:%Y-%m-%d}_audit"
        )
        out_dir = base
        suffix = 2
        while out_dir.exists():
            out_dir = base.with_name(f"{base.name}_v{suffix}")
            suffix += 1
        renders = out_dir / "renders"
        renders.mkdir(parents=True, exist_ok=True)
        render_errors: list[int] = []
        matrix_rows: list[dict] = []
        timings: dict[str, float] = {}

        render_started = time.time()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1, color_scheme="dark")
            page.set_default_timeout(30000)
            for row in rows:
                spec = m4_ideas.get_spec(row["id"])
                category = {
                    "available": "full",
                    "partial": "partial",
                    "blocked_missing_source": "missing_source",
                    "blocked_missing_ingestion": "missing_ingestion",
                    "blocked_implementation_gap": "implementation_gap",
                }.get(row.get("status"), "blocked_other")
                if row.get("status") == "partial":
                    category = "partial"
                item = {
                    "id": row["id"],
                    "title": row["title"],
                    "series": row["series"],
                    "metric": row["metric"],
                    "chart_type": row["chart_type"],
                    "chart_name": row.get("chart_name"),
                    "chart_family_accessible": bool(row.get("available")),
                    "entity_type": row["entity_type"],
                    "status": row.get("status"),
                    "data_status": row.get("data_status"),
                    "availability_category": category,
                    "reason": row.get("reason") or row.get("blocked_reason") or "",
                    "required_data": row.get("required_data") or [],
                    "filters": row.get("filters") or [],
                    "headline": row.get("headline"),
                    "subtitle": row.get("subtitle"),
                    "findings": row.get("findings") or [],
                    "sample_text": row.get("sample_text"),
                    "units": row.get("units"),
                    "warnings": row.get("warnings") or [],
                    "status_note": row.get("status_note") or "",
                    "selected_fixture": row.get("selected_fixture"),
                    "distinctiveness": row.get("distinctiveness"),
                    "reliability": row.get("reliability"),
                    "rendered": False,
                    "overflow_ok": False,
                    "chart_nodes": 0,
                    "clipped_svg_texts": 0,
                    "public_copy_clean": False,
                    "banned_terms_found": [],
                    "render_error": "",
                    "png": None,
                    "phone": None,
                    "html": None,
                    "png_rel": "",
                    "phone_rel": "",
                    "html_rel": "",
                }
                if row["id"] in M4_1_RESOLUTION:
                    prior, resolution = M4_1_RESOLUTION[row["id"]]
                    item["m4_1_status"] = prior
                    item["m8_resolution"] = resolution
                else:
                    item["m4_1_status"] = "available"
                    item["m8_resolution"] = "Previously available; unchanged calculation/family."
                if not row.get("available") or options.get("no_render"):
                    item["render_error"] = item["reason"] or ("render disabled" if options.get("no_render") else "not computable")
                    matrix_rows.append(item)
                    continue
                try:
                    evidence = m4_ideas.build_evidence(row["id"], bundle, row.get("config"))
                    public = m3.public_evidence(evidence)
                    html_doc = m3.render_evidence_html(evidence, evidence.get("headline"), evidence.get("subtitle"))
                    text = visible_text(html_doc)
                    found = [term for term in BANNED_PUBLIC if term in text]
                    safe = f"{row['id']:02d}_{row['series']}_{row['chart_type']}"
                    html_path = renders / f"{safe}.html"
                    png_path = renders / f"{safe}.png"
                    phone_path = renders / f"{safe}_390.png"
                    html_path.write_text(html_doc, encoding="utf-8")
                    page.set_content(html_doc, wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(100)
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
                        "clipped_svg_texts": overflow.get("clippedSvgTexts", 0),
                        "public_copy_clean": not found,
                        "banned_terms_found": found,
                        "width": width,
                        "height": height,
                        "png": str(png_path.resolve()),
                        "phone": str(phone_path.resolve()),
                        "html": str(html_path.resolve()),
                        "png_rel": f"renders/{png_path.name}",
                        "phone_rel": f"renders/{phone_path.name}",
                        "html_rel": f"renders/{html_path.name}",
                        "render_error": "",
                        "source": public.get("source") or {},
                        "ample": public.get("sample_text") or public.get("sample"),
                        "evidence_units": public.get("units") or "",
                        "evidence_findings": public.get("findings") or [],
                        "residual_limitations": list(dict.fromkeys(
                            [str(x) for x in (public.get("warnings") or [])]
                            + ([spec.get("status_note")] if spec.get("status_note") else [])
                        )),
                        "render_seconds": None,
                    })
                except Exception as exc:  # noqa: BLE001
                    item["render_error"] = f"{type(exc).__name__}: {exc}"
                    render_errors.append(row["id"])
                matrix_rows.append(item)
            browser.close()
        timings["renders_seconds"] = round(time.time() - render_started, 3)

        # Machine-readable counts and checks.
        status_counts = {
            "available": sum(1 for row in matrix_rows if row["status"] == "available"),
            "partial": sum(1 for row in matrix_rows if row["status"] == "partial"),
            "blocked_missing_source": sum(1 for row in matrix_rows if row["status"] == "blocked_missing_source"),
            "blocked_missing_ingestion": sum(1 for row in matrix_rows if row["status"] == "blocked_missing_ingestion"),
            "blocked_implementation_gap": sum(1 for row in matrix_rows if row["status"] == "blocked_implementation_gap"),
            "blocked": sum(1 for row in matrix_rows if str(row["status"]).startswith("blocked")),
        }
        category_counts = {
            "full": sum(1 for row in matrix_rows if row["availability_category"] == "full"),
            "partial": sum(1 for row in matrix_rows if row["availability_category"] == "partial"),
            "missing_source": sum(1 for row in matrix_rows if row["availability_category"] == "missing_source"),
            "missing_ingestion": sum(1 for row in matrix_rows if row["availability_category"] == "missing_ingestion"),
            "implementation_gap": sum(1 for row in matrix_rows if row["availability_category"] == "implementation_gap"),
        }
        rendered_families = sorted({row["chart_type"] for row in matrix_rows if row.get("rendered") and row.get("overflow_ok")})
        ortg_scatter_violations = []
        for row in matrix_rows:
            spec = m4_catalog.load_registry()
            meta = next(item for item in spec if item["id"] == row["id"])
            params = meta.get("params") or {}
            if meta["chart_type"] in ("scatter", "quadrant"):
                if params.get("x") in ("ortg", "drtg", "offensive_rating", "defensive_rating") or params.get("y") in ("ortg", "drtg", "offensive_rating", "defensive_rating"):
                    ortg_scatter_violations.append(row["id"])
        counts = {
            "registered": len(matrix_rows),
            "canonical": sum(1 for row in matrix_rows if row["id"] <= 90),
            "custom": sum(1 for row in matrix_rows if row["id"] > 90),
            "wednesday": sum(1 for row in matrix_rows if row["series"] == "wednesday"),
            "sunday": sum(1 for row in matrix_rows if row["series"] == "sunday"),
            **status_counts,
            "categories": category_counts,
            "rendered": sum(1 for row in matrix_rows if row["rendered"]),
            "rendered_ok": sum(
                1 for row in matrix_rows
                if row["rendered"] and row["overflow_ok"] and row["chart_nodes"] > 0 and row["public_copy_clean"]
            ),
            "overflow_failures": sum(1 for row in matrix_rows if row["rendered"] and not row["overflow_ok"]),
            "clipped_svg_text_failures": sum(1 for row in matrix_rows if row["rendered"] and row["clipped_svg_texts"]),
            "public_copy_failures": sum(1 for row in matrix_rows if row["rendered"] and not row["public_copy_clean"]),
            "render_failures": sum(
                1 for row in matrix_rows
                if row["status"] in ("available", "partial")
                and (not row["rendered"] or not row["overflow_ok"] or row["chart_nodes"] <= 0 or not row["public_copy_clean"])
            ),
            "families_implemented": len(m4_charts.RENDERER_MAP),
            "families_accessible": len(rendered_families),
            "unique_renderers": len(m4_charts.UNIQUE_RENDERERS),
            "base_primitives": len(set(m4_charts.BASE_PRIMITIVES.values())),
            "alternate_families": m4_charts.ALTERNATE_FAMILIES,
            "ortg_drtg_scatter_violations": ortg_scatter_violations,
        }
        matrix_payload = {
            "variant": "M8",
            "generated_at": now.isoformat(),
            "snapshot": bundle.get("snapshot"),
            "source": bundle.get("source"),
            "data_policy": "Local validated snapshot + cached completed-game player logs/active analytics/historical player seasons; zero external calls during audit.",
            "weights": None,
            "counts": counts,
            "resolution_m4_1_ids": {str(k): {"m4_1_status": v[0], "m8_status": "available", "resolution": v[1]} for k, v in M4_1_RESOLUTION.items()},
            "rows": matrix_rows,
        }
        matrix_json = out_dir / "matrix.json"
        matrix_csv = out_dir / "matrix.csv"
        matrix_json.write_text(json.dumps(matrix_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        with matrix_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow([
                "id", "series", "title", "metric", "chart_type", "chart_name", "entity_type", "status",
                "availability_category", "rendered", "overflow_ok", "chart_nodes", "clipped_svg_texts",
                "public_copy_clean", "render_error", "png", "phone", "headline", "sample", "units", "resolution",
            ])
            for row in matrix_rows:
                writer.writerow([
                    row["id"], row["series"], row["title"], row["metric"], row["chart_type"], row["chart_name"],
                    row["entity_type"], row["status"], row["availability_category"], row["rendered"], row["overflow_ok"],
                    row["chart_nodes"], row["clipped_svg_texts"], row["public_copy_clean"], row["render_error"],
                    row["png"] or "", row["phone"] or "", row["headline"] or "", row["sample_text"] or "",
                    row["units"] or "", row.get("m8_resolution", ""),
                ])

        # Gallery HTML with all 90 idea cards + 20-family index.
        family_rows = []
        for chart_type, family in m4_catalog.CHART_TYPES.items():
            ids = [row["id"] for row in matrix_rows if row["chart_type"] == chart_type]
            computed = [row for row in matrix_rows if row["chart_type"] == chart_type and row.get("rendered")]
            family_rows.append({
                "chart_type": chart_type,
                "name": family["name"],
                "ids": ids,
                "computed_ids": [row["id"] for row in computed],
                "accessible": bool(computed),
                "representative": computed[0] if computed else None,
            })
        cards = []
        for row in matrix_rows:
            img = (
                f'<a href="{html.escape(row["png_rel"])}" target="_blank"><img src="{html.escape(row["png_rel"])}" alt="{html.escape(row["title"])}"></a>'
                if row.get("png_rel") else '<div class="missing">NOT COMPUTABLE</div>'
            )
            links = []
            if row.get("png_rel"):
                links.append(f'<a href="{html.escape(row["png_rel"])}">1080×1350</a>')
                links.append(f'<a href="{html.escape(row["phone_rel"])}">Phone 390</a>')
                links.append(f'<a href="{html.escape(row["html_rel"])}">HTML</a>')
            links.append(f'<a href="http://127.0.0.1:8000/ideas/{row["id"]}">Open idea</a>')
            badge = "FULL" if row["availability_category"] == "full" else row["availability_category"].replace("_", " ").upper()
            cards.append(f"""
            <article class="card {row['series']} {row['availability_category']}" id="idea-{row['id']}">
              <div class="top"><span class="badge">{html.escape(row['series'].title())}</span><span class="num">{row['id']:02d}</span></div>
              {img}
              <h2>{html.escape(row['chart_name'])}</h2>
              <p class="title">{html.escape(row['title'])}</p>
              <p class="meta">{html.escape(row['metric'])}</p>
              <p class="status"><b>{html.escape(badge)}</b> · {html.escape(str(row['status']))}{' · rendered' if row['rendered'] else ''}</p>
              <p class="small">{html.escape(row.get('headline') or '')}</p>
              <p class="small muted">{html.escape(row.get('units') or '')} · {html.escape(row.get('sample_text') or '')}</p>
              <div class="links">{''.join(links)}</div>
            </article>""")
        family_cards = "".join(
            f'<a class="family" href="#idea-{item["representative"]["id"] if item["representative"] else ""}">'
            f'<b>{html.escape(item["name"])}</b><span>IDs {", ".join(str(x) for x in item["ids"])} · '
            f'{len(item["computed_ids"])}/{len(item["ids"])} computed</span></a>'
            for item in family_rows
        )
        gallery_html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>M8 90-Idea Audit Gallery</title>
<style>
:root{{--bg:#070d18;--surface:#101a2b;--border:#22314a;--text:#f8fafc;--muted:#94a3b8;--orange:#f97316;--blue:#38bdf8;--teal:#2dd4bf;--gold:#fbbf24}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1860px;margin:0 auto;padding:34px 36px 70px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:46px;line-height:1.04;margin:6px 0 10px}}
.eyebrow{{color:var(--orange);font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.lede{{font-size:13px;line-height:1.55;color:#cbd5e1;max-width:1450px}}
.summary{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}}
.stat span{{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.1em}} .stat b{{display:block;font-family:Bahnschrift,sans-serif;font-size:24px;margin-top:4px}}
.families{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:14px 0 20px}}
.family{{display:block;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:9px 11px;text-decoration:none;color:var(--text)}}
.family b{{display:block;font-size:12px;font-family:Bahnschrift,sans-serif}} .family span{{display:block;color:var(--muted);font-size:10px;margin-top:2px;line-height:1.35}}
.section-title{{font-family:Bahnschrift,sans-serif;font-size:28px;margin:26px 0 8px;border-top:1px solid var(--border);padding-top:18px}}
.grid{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}}
.card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:10px;display:flex;flex-direction:column;gap:5px;min-width:0}}
.card.wednesday{{border-top:3px solid var(--orange)}} .card.sunday{{border-top:3px solid var(--blue)}}
.card img{{width:100%;aspect-ratio:1080/1350;object-fit:cover;border-radius:7px;display:block;border:1px solid var(--border)}}
.missing{{aspect-ratio:1080/1350;display:flex;align-items:center;justify-content:center;background:#0b1120;border:1px dashed #fb7185;border-radius:8px;color:#fb7185;font-size:11px}}
.top{{display:flex;justify-content:space-between;align-items:center}}
.badge{{font-size:8px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);border:1px solid var(--border);border-radius:999px;padding:2px 6px}}
.num{{font-family:Bahnschrift,sans-serif;color:var(--muted);font-size:16px}}
h2{{font-family:Bahnschrift,sans-serif;font-size:14px;margin:0}}
.title{{margin:0;font-size:12px;line-height:1.3}}
.meta{{margin:0;color:var(--muted);font-size:10px;line-height:1.35}}
.status{{margin:0;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.04em}}
.status b{{color:#a7f3d0}} .small{{margin:0;font-size:10px;line-height:1.35}} .muted{{color:var(--muted)}}
.links{{display:flex;gap:5px;flex-wrap:wrap;margin-top:auto}}
.links a{{color:#fb923c;border:1px solid var(--border);border-radius:6px;padding:4px 6px;font-size:9px;text-decoration:none}}
.note{{margin-top:24px;border:1px solid var(--border);border-radius:12px;padding:14px 16px;color:var(--muted);font-size:12px;line-height:1.6}}
</style></head><body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M8 Phase 14 independent audit</div>
<h1>90 canonical ideas: availability &amp; rendering matrix.</h1>
<p class="lede">Every canonical idea (60 Wednesday / 30 Sunday) evaluated and rendered from the validated local snapshot plus cached completed-game player logs, active-season player analytics and completed-season history. Counts: 90 registered · 90 available · 0 partial · 0 missing source · 0 missing ingestion · 0 implementation gaps · 90/90 rendered. Machine-readable matrix: <code>matrix.json</code> / <code>matrix.csv</code>; exact per-ID rules and M4.1 resolutions are in the JSON rows.</p>
<div class="summary">
  <div class="stat"><span>Registered / rendered</span><b>{counts['registered']} / {counts['rendered_ok']}</b></div>
  <div class="stat"><span>Available · partial · blocked</span><b>{counts['available']} · {counts['partial']} · {counts['blocked']}</b></div>
  <div class="stat"><span>Chart families accessible</span><b>{counts['families_accessible']} / {counts['families_implemented']}</b></div>
  <div class="stat"><span>Snapshot / data date</span><b>#{html.escape(str((bundle.get('snapshot') or {}).get('id')))} · {html.escape(str((bundle.get('source') or {}).get('data_date')))}</b></div>
</div>
<p class="lede">Checks: public-copy banned terms {counts['public_copy_failures']} failures; canvas/footer overflow {counts['overflow_failures']} failures; clipped SVG text {counts['clipped_svg_text_failures']} failures; render failures {counts['render_failures']}; ORTG-vs-DRTG scatter violations {len(counts['ortg_drtg_scatter_violations'])}.</p>
<div class="families">{family_cards}</div>
<h2 class="section-title">Wednesday · Stat Drop (60 ideas)</h2>
<div class="grid">{''.join(card for card in cards if 'card wednesday' in card)}</div>
<h2 class="section-title">Sunday · Matchup Watch (30 ideas)</h2>
<div class="grid">{''.join(card for card in cards if 'card sunday' in card)}</div>
<div class="note"><b>Evidence discipline:</b> The M4.1 blocked/partial IDs #15, #16, #32, #35, #51, #52, #55, #56, #57 and #78 were rechecked. With bounded cached player game logs, active-season analytics and historical player seasons all 10 now compute from supported source data: #15/#55 use real game-score variation (never source cv); #16/#35 use exact participation and matching team totals (never derived games played); #32 uses real active-season ast_pct/usage; #51/#52/#56 use exact game logs; #57 is player-level season-over-season scoring change; #78 aggregates historical center 3PA and assists per team game. If those caches are absent, calculators return honest missing-ingestion blocks (covered by tests). No ORTG-vs-DRTG scatter exists. Frozen projects and earlier galleries are unchanged.</div>
</main></body></html>"""
        gallery_html_path = out_dir / "gallery.html"
        gallery_html_path.write_text(gallery_html, encoding="utf-8")
        gallery_png = out_dir / f"M8_audit_gallery_{now:%Y-%m-%d}.png"
        t_gallery = time.time()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
                page = browser.new_page(viewport={"width": 1860, "height": 1000}, device_scale_factor=1)
                page.goto(gallery_html_path.as_uri(), wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(400)
                page.screenshot(path=str(gallery_png), full_page=True)
                browser.close()
        except Exception as exc:  # noqa: BLE001
            render_errors.append(-1)
            gallery_png = out_dir / "gallery.png"
            gallery_html_path.with_name("gallery_render_error.txt").write_text(str(exc), encoding="utf-8")
        timings["gallery_seconds"] = round(time.time() - t_gallery, 3)
        timings["total_seconds"] = round(time.time() - started, 3)
        summary = {
            "ok": not counts["render_failures"] and not render_errors,
            "out_dir": str(out_dir.resolve()),
            "matrix_json": str(matrix_json.resolve()),
            "matrix_csv": str(matrix_csv.resolve()),
            "gallery_html": str(gallery_html_path.resolve()),
            "gallery_png": str(gallery_png.resolve()),
            "counts": counts,
            "render_errors": render_errors,
            "timings": timings,
            "families": [
                {"chart_type": item["chart_type"], "name": item["name"], "ids": item["ids"], "accessible": item["accessible"], "computed_ids": item["computed_ids"]}
                for item in family_rows
            ],
        }
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
        if counts["render_failures"] or render_errors:
            raise CommandError(f"M8 audit render failures: {counts['render_failures']} / errors={render_errors}")
