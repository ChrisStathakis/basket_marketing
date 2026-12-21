"""M9.1 static design-system storyboards for Wednesday and Sunday.

Produces clean review sheets (no guide overlay in exported frames) using real
evidence derived from the current validated bundle and the shared M9 shell and
component builders. These are design artifacts, not the M9.3 video delivery.
"""
from __future__ import annotations

import base64
import html
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from analytics.services import m5_matchups, m9_components, m9_design, m9_engine
from analytics.services.schedule import next_week_range

TZ = ZoneInfo("Europe/Athens")


def anchor_date(bundle: dict):
    """Snapshot-derived anchor date (Europe/Athens) for reproducible week selection."""
    snapshot = bundle.get("snapshot") or {}
    created = snapshot.get("created_at")
    if created:
        try:
            value = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.astimezone(TZ).date()
        except ValueError:
            pass
    source_date = (bundle.get("source") or {}).get("data_date")
    if source_date:
        for fmt in ("%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(source_date, fmt).date()
            except ValueError:
                pass
    return datetime.now(TZ).date()


def source_footer(bundle: dict) -> str:
    source = bundle.get("source") or {}
    return f"Source: {source.get('label', 'Catch & Stats')} \u00b7 {source.get('data_date', 'Date TBC')} \u00b7 {source.get('season_label', '')}".strip()


def _fmt_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%a %d %b %Y")
    except (TypeError, ValueError):
        return str(value or "Date TBC")


def build_design_wednesday(bundle: dict) -> tuple[dict, str]:
    teams = [t for t in bundle.get("teams") or [] if t.get("ppp") is not None and t.get("allowed_ppp") is not None]
    teams.sort(key=lambda t: (float(t["ppp"]) - float(t["allowed_ppp"]), int(t["id"])), reverse=True)
    top = teams[:8]
    if not top:
        raise RuntimeError("No team PPP rows available for M9.1 Wednesday storyboard.")
    rows = [
        {
            "id": str(t["id"]),
            "label": t["short"],
            "scored": round(float(t["ppp"]), 3),
            "allowed": round(float(t["allowed_ppp"]), 3),
            "highlight": i == 0,
        }
        for i, t in enumerate(top)
    ]
    values = [r["scored"] for r in rows] + [r["allowed"] for r in rows]
    domain = [min(0.98, min(values) - 0.015), max(1.20, max(values) + 0.015)]
    leader = rows[0]
    leader_team = top[0]
    net = (float(leader_team["ppp"]) - float(leader_team["allowed_ppp"])) * 100
    fmt = m9_components.fmt_num
    duration = 25.0
    scene = {
        "id": "M9.1-WED",
        "title": "M9.1 Wednesday Stat Drop storyboard",
        "theme": "wednesday",
        "duration": duration,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "header": {"episode": "Design system \u00b7 Wednesday"},
        "hook": {
            "kicker": "Wednesday \u00b7 Stat Drop",
            "headline": "Who Makes Every Possession Count?",
            "subhead": "Scored vs allowed points per possession, sorted by net differential per 100.",
        },
        "takeaway": {
            "start": 16.8,
            "text": f"{leader_team['short']} scores {fmt(leader['scored'], 3)} and allows {fmt(leader['allowed'], 3)} points per possession \u2014 {fmt(net, 1, True)} net per 100.",
        },
        "question": {
            "start": 19.8,
            "text": "Which team turns every possession into the biggest edge?",
        },
        "footer": {
            "source": source_footer(bundle),
            "meta": f"{len(teams)} teams \u00b7 {leader_team.get('games_played', 0)} games each \u00b7 Points per possession",
        },
    }
    timing = {"start": 2.2, "stagger": 0.68, "reveal": 1.05}
    stage = m9_components.build_dumbbell({
        "rows": rows,
        "domain": domain,
        "ticks": [1.00, 1.05, 1.10, 1.15, 1.20],
        "reference": 1.00,
        "sort_note": "Sorted by net differential per 100",
        "axis_label": "Points per possession",
        "decimals": 3,
        "tick_decimals": 2,
    }, timing)
    return scene, stage


def build_design_sunday(bundle: dict) -> tuple[dict, str]:
    anchor = anchor_date(bundle)
    week_start = next_week_range(anchor)[0].isoformat()
    ranking = m5_matchups.rank_week(bundle, week_start)
    fixture = (ranking.get("suggestions") or [None])[0]
    if not fixture:
        raise RuntimeError("No verified upcoming fixtures available for M9.1 Sunday storyboard.")
    analysis = m5_matchups.analysis(bundle, fixture["id"])
    home = analysis["teams"]["home"]
    away = analysis["teams"]["away"]
    fixture_data = analysis["fixture"]
    home_team = next((t for t in bundle.get("teams") or [] if t["id"] == home["id"]), {})
    away_team = next((t for t in bundle.get("teams") or [] if t["id"] == away["id"]), {})
    duration = 24.0
    date_label = _fmt_date(fixture_data.get("date"))
    round_label = f"Round {fixture_data.get('round')}" if fixture_data.get("round") else ""
    fixture_line = " \u00b7 ".join(x for x in [date_label, round_label, fixture_data.get("time_label", "Time TBC")] if x)
    home_color = "var(--m9-primary)"
    away_color = "var(--m9-highlight)"
    stage_data = {
        "home": {"name": home["short"], "short": home["short"], "record": home["record"]},
        "away": {"name": away["short"], "short": away["short"], "record": away["record"]},
        "fixture_line": fixture_line,
        "pace": {"label": "Pace", "unit": "Possessions per 40 min", "home": home["pace"], "away": away["pace"], "domain": [0, 90], "decimals": 1},
        "rows": [
            {"label": "Points per possession", "home": home["ppp"], "away": away["ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3},
            {"label": "Allowed per possession", "home": home["allowed_ppp"], "away": away["allowed_ppp"], "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3},
            {"label": "Net per 100", "home": home["ppp_diff_per100"], "away": away["ppp_diff_per100"], "domain": [-15, 15], "ref": 0.0, "decimals": 1, "signed": True},
        ],
    }
    fmt = m9_components.fmt_num
    scene = {
        "id": "M9.1-SUN",
        "title": "M9.1 Sunday Matchup Watch storyboard",
        "theme": "sunday",
        "duration": duration,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "header": {"episode": "Design system \u00b7 Sunday"},
        "hook": {
            "kicker": "Sunday \u00b7 Matchup Watch",
            "headline": f"{home['short']} vs {away['short']}",
            "subhead": f"Game of the Week \u00b7 {fixture_line}",
        },
        "takeaway": {
            "start": 15.4,
            "text": f"{away['short']} allows {fmt(away['allowed_ppp'], 3)} points per possession; {home['short']} allows {fmt(home['allowed_ppp'], 3)}.",
        },
        "question": {
            "start": 18.6,
            "text": "Can the home side slow the game enough to change the math?",
        },
        "footer": {
            "source": source_footer(bundle),
            "meta": f"{home_team.get('games_played', 17)} games each \u00b7 {home.get('record', '')} vs {away.get('record', '')} \u00b7 Pace & points per possession",
        },
    }
    timing = {"start": 1.4, "pace_delay": 0.55, "rows_delay": 1.05, "row_stagger": 1.8, "row_dur": 1.1}
    stage = m9_components.build_head_to_head(stage_data, timing)
    return scene, stage


def _sheet_html(title: str, subtitle: str, frames: list[tuple[str, str, Path]], *, columns: int = 2, thumb_width: int = 540) -> str:
    cards = []
    for label, note, path in frames:
        encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
        uri = f"data:image/png;base64,{encoded}"
        cards.append(
            f'<article class="card"><div class="label">{html.escape(label)}</div>'
            f'<img src="{uri}" alt="{html.escape(label)}">'
            f'<div class="note">{html.escape(note)}</div></article>'
        )
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#060c17;color:#F8FAFC;font-family:'Segoe UI',Arial,sans-serif;padding:34px 38px 42px}}
header{{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;border-bottom:1px solid #22314a;padding-bottom:18px;margin-bottom:22px}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:38px;line-height:1.05;letter-spacing:.01em}}
.eyebrow{{font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase;color:#F97316;margin-bottom:7px}}
.sub{{font-size:14px;line-height:1.5;color:#94A3B8;max-width:760px;margin-top:8px}}
.right{{text-align:right;font-size:12px;line-height:1.5;color:#94A3B8;white-space:nowrap}}
.grid{{display:grid;grid-template-columns:repeat({columns},minmax(0,1fr));gap:22px}}
.card{{background:#0e1729;border:1px solid #22314a;border-radius:14px;padding:12px}}
.label{{font-family:Bahnschrift,sans-serif;font-size:18px;font-weight:700;color:#F8FAFC;margin-bottom:9px}}
.card img{{display:block;width:100%;max-width:{thumb_width}px;border-radius:10px;border:1px solid #22314a;margin:0 auto}}
.note{{font-size:12px;line-height:1.4;color:#94A3B8;margin-top:8px}}
.foot{{margin-top:20px;border-top:1px solid #22314a;padding-top:12px;font-size:12px;line-height:1.55;color:#94A3B8}}
</style></head><body><header><div><div class="eyebrow">Catch &amp; Stats Studio · M9.1 design system</div>
<h1>{html.escape(title)}</h1><div class="sub">{html.escape(subtitle)}</div></div>
<div class="right">1080 x 1920 portrait<br>Safe margins: top 180 · bottom 320 · left 72 · right 140<br>Guides never exported</div></header>
<div class="grid">{''.join(cards)}</div>
<div class="foot">Frames are deterministic stills from the M9 portrait shell at key phasing points. Essential content stays inside the safe box; official C&amp;S logo, local fonts (Bahnschrift / Segoe UI), clean white text, concise English basketball copy and legible source/date/sample/units are retained.</div>
</body></html>"""


def _render_sheet(html_text: str, out_path: Path, width: int = 1240) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        page = browser.new_page(viewport={"width": width, "height": 1000}, device_scale_factor=1)
        page.set_content(html_text, wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_function("() => Array.from(document.images).every(i => i.complete && i.naturalWidth > 0)", timeout=20000)
        page.wait_for_timeout(120)
        page.screenshot(path=str(out_path), full_page=True)
        browser.close()


def build_design_system_artifacts(bundle: dict, out_dir: Path) -> dict:
    """Build clean M9.1 storyboard sheets (Wednesday & Sunday) + audit metadata."""
    out_dir = Path(out_dir)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    result = {"out_dir": str(out_dir), "generated_at": datetime.now(TZ).isoformat(), "series": {}, "timing": {}}
    builders = {"wednesday": build_design_wednesday, "sunday": build_design_sunday}
    for series, builder in builders.items():
        scene, stage = builder(bundle)
        duration = float(scene["duration"])
        if series == "wednesday":
            samples = [(1.9, "01 Hook (complete < 2s)"), (9.5, "02 Data reveal"), (18.5, "03 Takeaway shown"), (duration - 0.8, "04 Closing question hold")]
            reveal_frame_time = 12.0
        else:
            samples = [(1.9, "01 Hook (complete < 2s)"), (8.2, "02 Head-to-head reveal"), (17.0, "03 Takeaway shown"), (duration - 0.8, "04 Closing question hold")]
            reveal_frame_time = 12.0
        times = [t for t, _ in samples]
        stills = m9_engine.render_stills(scene, stage, times, frames_dir, prefix=f"{series}_frame")
        browser_check = m9_engine.inspect_scene_with_browser(scene, stage, [int(round(t * 30)) for t in times + [reveal_frame_time]], check_layout=True)
        frame_items = []
        for (t, label), _note in zip(samples, samples):
            path = frames_dir / f"{series}_frame_{float(t):05.2f}.png"
            note = f"t = {t:.1f}s"
            frame_items.append((label, note, path))
        sheet_html = _sheet_html(
            f"{m9_design.theme(series)['name']} - M9.1 static storyboard",
            "Phase sequence: evidence-based hook complete within 2 seconds, sequential native data reveal, supported takeaway and concise closing basketball question. Clean review frames only.",
            frame_items,
            columns=2,
            thumb_width=540,
        )
        sheet_html_path = out_dir / f"{series}_storyboard.html"
        sheet_html_path.write_text(sheet_html, encoding="utf-8")
        sheet_png = out_dir / f"{series}_storyboard.png"
        _render_sheet(sheet_html, sheet_png, width=1240)
        mobile_html = _sheet_html(
            f"{m9_design.theme(series)['name']} - mobile readability review",
            "390px-class review strip: same clean frames scaled down for mobile legibility and brand/theme consistency.",
            frame_items,
            columns=4,
            thumb_width=270,
        )
        mobile_html_path = out_dir / f"{series}_mobile_review.html"
        mobile_html_path.write_text(mobile_html, encoding="utf-8")
        mobile_png = out_dir / f"{series}_mobile_review.png"
        _render_sheet(mobile_html, mobile_png, width=1240)
        layout_issues = []
        for frame_key, check in browser_check.get("layout", {}).items():
            if check.get("issue_count"):
                layout_issues.extend({"frame": frame_key, **issue} for issue in check.get("issues", []))
        result["series"][series] = {
            "scene": scene,
            "stage": stage,
            "frames": [str((frames_dir / f"{series}_frame_{float(t):05.2f}.png").resolve()) for t in times],
            "storyboard_html": str(sheet_html_path.resolve()),
            "storyboard_png": str(sheet_png.resolve()),
            "mobile_review_png": str(mobile_png.resolve()),
            "layout_issues": layout_issues,
            "layout_checks": browser_check.get("layout"),
            "guides_in_scene_document": sum(int(v.get("guides", 0)) for v in browser_check.get("layout", {}).values()),
            "sample_times": times,
        }
    tokens = {
        "m9_version": "M9.1",
        "generated_at": result["generated_at"],
        "canvas": m9_design.CANVAS,
        "safe_margins_px": m9_design.SAFE_MARGINS,
        "safe_box": m9_design.SAFE_BOX,
        "themes": m9_design.THEMES,
        "fonts": {"display": "Bahnschrift", "body": "Segoe UI"},
        "logo": "Official Catch & Stats logo embedded locally via prototypes_m21.logo_uri()",
        "guides_policy": "Guide overlays are never included in exported scene frames, storyboards or videos.",
        "public_copy_banned_terms": list(m9_design.PUBLIC_BANNED_TERMS),
        "min_hook_completion_seconds": 2.0,
        "closing_question_hold_target_seconds": 4.5,
    }
    (out_dir / "design_tokens.json").write_text(json.dumps(tokens, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "layout_audit.json").write_text(json.dumps({
        "generated_at": result["generated_at"],
        "series": {k: {"layout_issues": v["layout_issues"], "layout_checks": v["layout_checks"], "guides_in_scene_document": v["guides_in_scene_document"]} for k, v in result["series"].items()},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    result["timing"]["total_seconds"] = round(time.time() - started, 3)
    (out_dir / "summary.json").write_text(json.dumps({
        "ok": all(not v["layout_issues"] and v["guides_in_scene_document"] == 0 for v in result["series"].values()),
        "out_dir": result["out_dir"],
        "storyboard_pngs": {k: v["storyboard_png"] for k, v in result["series"].items()},
        "mobile_review_pngs": {k: v["mobile_review_png"] for k, v in result["series"].items()},
        "layout_issues": {k: len(v["layout_issues"]) for k, v in result["series"].items()},
        "timing": result["timing"],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
