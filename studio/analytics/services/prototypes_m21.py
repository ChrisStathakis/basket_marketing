"""M2.1 phone-first editorial prototypes.

Design goals: one verified finding per graphic, large type, one chart/table,
direct labels, minimal copy, concise footer. Pinned to the v6 fixtures and a
byte-equivalent snapshot lineage. Detailed methods live in metadata.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from django.conf import settings

from analytics.models import DataSnapshot, Game, PlayerTeamSeason, TeamSeason
from analytics.services.metrics import safe_float
from analytics.services.prototypes import THEMES, aggregate_team_stats
from analytics.services.schedule import active_season, game_context

V6_DIR = Path(settings.DATA_ROOT) / "exports" / "prototypes" / "M2_2026-12-13_v6"
SNAPSHOT_FILES = (
    "team_seasons_active.json",
    "player_seasons_active.json",
    "games_active.json",
    "team_games_active.json",
)
SERIES_LABEL = {
    "wednesday": "WEDNESDAY / STAT DROP",
    "sunday": "SUNDAY / MATCHUP WATCH",
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def last_name(name: str) -> str:
    parts = (name or "").split()
    return parts[-1] if parts else name


def short_date(value) -> str:
    return value.strftime("%d %b") if value else "TBC"


def long_date(value) -> str:
    return value.strftime("%a %d %b %Y") if value else "Date TBC"


def season_short(title: str) -> str:
    if title and "-" in title:
        start, end = title.split("-", 1)
        return f"{start}–{end[-2:]}"
    return title or ""


def logo_uri() -> str:
    path = Path(settings.DATA_ROOT) / "assets" / "branding" / "logo.png"
    if not path.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_pin() -> dict:
    """Pin M2.1 to the v6 fixtures and verify snapshot equivalence."""
    if not (V6_DIR / "metadata.json").exists():
        raise RuntimeError("v6 metadata is required as the M2.1 pin")
    meta = json.loads((V6_DIR / "metadata.json").read_text(encoding="utf-8"))
    sunday_meta = {
        p["slug"]: p["meta"]
        for p in meta.get("prototypes", [])
        if p.get("series") == "sunday"
    }
    fixtures = {}
    for slug, m in sunday_meta.items():
        game = Game.objects.filter(
            date_played=m["date"],
            home_team__name=m["home"],
            away_team__name=m["away"],
        ).select_related("home_team", "away_team", "season").first()
        if not game:
            raise RuntimeError(f"Pinned v6 fixture not found: {slug} {m}")
        if game.is_played:
            raise RuntimeError(f"Pinned v6 fixture is now completed: {slug}")
        fixtures[slug] = game

    pinned = DataSnapshot.objects.filter(pk=meta["snapshot"]["id"]).first()
    current = DataSnapshot.objects.filter(is_current=True).first()
    equivalence = {}
    if pinned and current and pinned.raw_dir and current.raw_dir:
        for name in SNAPSHOT_FILES:
            a, b = Path(pinned.raw_dir) / name, Path(current.raw_dir) / name
            if a.exists() and b.exists():
                ha, hb = _hash_file(a), _hash_file(b)
                equivalence[name] = ha == hb
            else:
                equivalence[name] = False
    if not equivalence or not all(equivalence.values()):
        raise RuntimeError("The current normalized snapshot is not byte-equivalent to the pinned v6 snapshot")
    return {
        "v6_metadata": str((V6_DIR / "metadata.json").resolve()),
        "v6_dir": str(V6_DIR.resolve()),
        "snapshot": meta["snapshot"],
        "pinned_snapshot_id": meta["snapshot"]["id"],
        "current_snapshot_id": current.id if current else None,
        "equivalence": equivalence,
        "fixtures": fixtures,
        "sunday_meta": sunday_meta,
    }


# ---------------------------------------------------------------------------
# Data logic
# ---------------------------------------------------------------------------

def pace_finding() -> dict:
    teams = list(TeamSeason.objects.filter(season__is_active=True).select_related("team"))
    rows = [t for t in teams if t.pace is not None and t.ppp_diff is not None]
    rows.sort(key=lambda t: t.ppp_diff, reverse=True)
    top3 = rows[:3]
    median_pace = median(t.pace for t in rows)
    below = all(t.pace < median_pace for t in top3)
    return {
        "rows": rows, "top3": top3, "median_pace": median_pace,
        "supported": below,
        "headline": "The top three PPP differentials all play below the median pace."
        if below else "The top PPP differentials and the pace they play at.",
        "subhead": (
            f"{top3[0].team.mark} +{top3[0].ppp_diff*100:.1f}, "
            f"{top3[1].team.mark} +{top3[1].ppp_diff*100:.1f}, "
            f"{top3[2].team.mark} +{top3[2].ppp_diff*100:.1f} per 100 — "
            f"at {min(t.pace for t in top3):.1f}–{max(t.pace for t in top3):.1f} pace "
            f"against a {median_pace:.1f} median."
        ),
    }


def usage_finding() -> dict:
    rows = []
    for row in PlayerTeamSeason.objects.filter(
        season__is_active=True, qualified_min_games=True
    ).select_related("player", "team"):
        stats = row.stats or {}
        usage = safe_float(stats.get("usage_pct"))
        ts = safe_float(stats.get("ts_pct"))
        minutes = safe_float(stats.get("time_played"))
        if usage is None or ts is None or minutes is None or minutes < 15:
            continue
        rows.append({
            "id": row.id, "player": row.player.display_name or row.player.name,
            "last": last_name(row.player.display_name or row.player.name),
            "team": row.team.name, "mark": row.team.mark,
            "usage": usage, "ts": ts, "minutes": minutes,
            "points": safe_float(stats.get("score")) or 0,
        })
    high = [r for r in rows if r["usage"] >= 30]
    high.sort(key=lambda r: r["ts"], reverse=True)
    hifi = max(rows, key=lambda r: r["usage"])
    nunn = high[0]
    return {
        "rows": rows, "high": high, "nunn": nunn, "hifi": hifi,
        "median_ts": median(r["ts"] for r in rows),
        "supported": nunn["last"] == "Nunn" and hifi["last"] == "Hifi",
        "headline": f"Nunn: {nunn['ts']*100:.1f}% TS at {nunn['usage']:.1f}% usage.",
        "subhead": (
            f"Highest true shooting among {len(high)} qualified players at 30%+ usage. "
            f"Hifi carries the heaviest load: {hifi['usage']:.1f}% usage, {hifi['ts']*100:.1f}% TS."
        ),
    }


def three_point_finding() -> dict:
    rows = []
    for row in PlayerTeamSeason.objects.filter(
        season__is_active=True, qualified_min_games=True
    ).select_related("player", "team"):
        stats = row.stats or {}
        attempts = safe_float(stats.get("field_goals_three_attempted"))
        pct = safe_float(stats.get("field_goals_three_percent"))
        if attempts is None or pct is None or attempts < 25:
            continue
        rows.append({
            "id": row.id, "player": row.player.display_name or row.player.name,
            "last": last_name(row.player.display_name or row.player.name),
            "team": row.team.name, "mark": row.team.mark,
            "attempts": attempts, "pct": pct,
            "minutes": safe_float(stats.get("time_played")) or 0,
        })
    rows.sort(key=lambda r: r["pct"], reverse=True)
    bonga = rows[0]
    at_fifty = [r for r in rows if r["pct"] >= 50.0]
    volume = max(at_fifty, key=lambda r: r["attempts"])
    return {
        "rows": rows, "top": bonga, "volume": volume,
        "supported": bonga["last"] == "Bonga" and volume["last"] == "Grigonis",
        "headline": (
            f"{bonga['last']}: {bonga['pct']:.1f}% on {bonga['attempts']:.0f} attempts. "
            f"{volume['last']}: {volume['pct']:.1f}% on {volume['attempts']:.0f}."
        ),
        "subhead": (
            f"In the 25-attempt sample, {bonga['last']} leads 3P%. "
            f"Among players at 50%+, {volume['last']} has the most attempts."
        ),
    }


def positional_comparison(home_stats: dict, away_stats: dict) -> dict:
    positions = [("guard", "Guards"), ("forward", "Forwards"), ("center", "Centers")]
    rows = []
    for key, label in positions:
        home_off = safe_float(home_stats.get(f"{key}_points_per_possession"))
        away_allowed = safe_float(away_stats.get(f"allowed_{key}_points_per_possession"))
        away_off = safe_float(away_stats.get(f"{key}_points_per_possession"))
        home_allowed = safe_float(home_stats.get(f"allowed_{key}_points_per_possession"))
        rows.append({
            "key": key, "label": label,
            "home_offense": home_off, "away_allowed": away_allowed,
            "away_offense": away_off, "home_allowed": home_allowed,
        })
    values = [v for row in rows for v in (
        row["home_offense"], row["away_allowed"], row["away_offense"], row["home_allowed"]
    ) if v is not None]
    return {"rows": rows, "max_value": max(values) if values else 1.0}


def recent_form_alignment(home_form: list[dict], away_form: list[dict]) -> dict:
    if len(home_form) != 5 or len(away_form) != 5:
        raise ValueError("Recent form requires exactly five completed games for each team")
    home_form = sorted(home_form, key=lambda r: r.get("date") or "")
    away_form = sorted(away_form, key=lambda r: r.get("date") or "")
    aligned = []
    for idx in range(5):
        h, a = home_form[idx], away_form[idx]
        aligned.append({
            "game": idx + 1,
            "home": {
                "date": h.get("date"), "opponent": h.get("opponent"),
                "opponent_mark": h.get("opponent_mark"),
                "value": (h.get("ppp_diff") or 0) * 100,
            },
            "away": {
                "date": a.get("date"), "opponent": a.get("opponent"),
                "opponent_mark": a.get("opponent_mark"),
                "value": (a.get("ppp_diff") or 0) * 100,
            },
        })
    home_avg = sum(row["home"]["value"] for row in aligned) / 5
    away_avg = sum(row["away"]["value"] for row in aligned) / 5
    return {
        "rows": aligned, "home_avg": home_avg, "away_avg": away_avg,
        "home_games": 5, "away_games": 5,
        "different_schedules": any(
            row["home"]["date"] != row["away"]["date"]
            or row["home"]["opponent"] != row["away"]["opponent"]
            for row in aligned
        ),
    }


def assign_sunday_numbers(payloads: list[dict]) -> list[dict]:
    sunday = [p for p in payloads if p.get("series") == "sunday"]
    for idx, payload in enumerate(sunday, start=1):
        payload["matchup_number"] = idx
        payload["issue"] = f"MATCHUP {idx:02d}"
    return payloads


# ---------------------------------------------------------------------------
# SVG charts
# ---------------------------------------------------------------------------

def _fmt(value, digits=1, suffix=""):
    return f"{value:.{digits}f}{suffix}" if value is not None else "N/A"


def _svg_text(x, y, text, size=24, fill="var(--text)", anchor="start", weight=500,
              family="'Segoe UI', Arial, sans-serif", stroke=None, opacity=1):
    stroke_attr = f' stroke="{stroke}" stroke-width="5" paint-order="stroke"' if stroke else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}" '
        f'opacity="{opacity}"{stroke_attr}>{esc(text)}</text>'
    )


def _domain(values, pad=0.12):
    vals = [v for v in values if v is not None and math.isfinite(v)]
    if not vals:
        return 0.0, 1.0
    lo, hi = min(vals), max(vals)
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    span = hi - lo
    return lo - span * pad, hi + span * pad


def _ticks(lo, hi, n=4):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def scatter_svg(rows, xkey, ykey, x_label, y_label, *, x_fmt, y_fmt,
                highlights, labels, point_r=9, vline=None, hline=None,
                vline_label=None, hline_label=None, label_size=24):
    W, H = 952, 690
    left, right, top, bottom = 108, 32, 38, 104
    plot_w, plot_h = W - left - right, H - top - bottom
    xlo, xhi = _domain([r[xkey] for r in rows])
    ylo, yhi = _domain([r[ykey] for r in rows])

    def sx(v): return left + (v - xlo) / (xhi - xlo) * plot_w
    def sy(v): return top + plot_h - (v - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(x_label)} versus {esc(y_label)}">']
    for tick in _ticks(xlo, xhi, 4):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(x, H - 54, x_fmt(tick), size=22, fill="var(--muted)", anchor="middle"))
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 18, y + 8, y_fmt(tick), size=22, fill="var(--muted)", anchor="end"))
    parts.append(f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    reference_labels = []
    if hline is not None and ylo < hline < yhi:
        y = sy(hline)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="var(--highlight)" stroke-width="2" stroke-dasharray="8 8" opacity=".75"/>')
        if hline_label:
            reference_labels.append((left + 10, y - 12, hline_label))
    if vline is not None and xlo < vline < xhi:
        x = sx(vline)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="var(--highlight)" stroke-width="2" stroke-dasharray="8 8" opacity=".75"/>')
        if vline_label:
            reference_labels.append((x + 10, top + 24, vline_label))
    parts.append(_svg_text(left + plot_w / 2, H - 18, x_label, size=24, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(
        f'<g transform="translate(28 {top + plot_h/2}) rotate(-90)">'
        + _svg_text(0, 0, y_label, size=24, fill="var(--muted)", anchor="middle", weight=700)
        + '</g>'
    )
    for row in sorted(rows, key=lambda r: 1 if r.get("id") in highlights else 0):
        xv, yv = row.get(xkey), row.get(ykey)
        if xv is None or yv is None:
            continue
        x, y = sx(xv), sy(yv)
        hi = row.get("id") in highlights
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{point_r + (7 if hi else 0)}" '
            f'fill="{"var(--highlight)" if hi else "var(--primary)"}" opacity="{1 if hi else .55}" '
            f'stroke="{"var(--text)" if hi else "none"}" stroke-width="2"/>'
        )
    for x, y, text in reference_labels:
        parts.append(_svg_text(x, y, text, size=20, fill="var(--highlight)", weight=700, stroke="var(--bg)"))
    for row in rows:
        if row.get("id") not in labels:
            continue
        x, y = sx(row[xkey]), sy(row[ykey])
        text = labels[row["id"]]
        lx, ly, anchor = x + 20, y - 18, "start"
        if x > left + plot_w - 330:
            lx, anchor = x - 20, "end"
        if ly < top + 30:
            ly = y + 42
        parts.append(_svg_text(lx, ly, text, size=label_size, fill="var(--text)", anchor=anchor, weight=800, stroke="var(--bg)"))
    parts.append("</svg>")
    return "".join(parts)


def line_svg(alignment: dict, home_mark: str, away_mark: str):
    W, H = 952, 470
    left, right, top, bottom = 108, 36, 46, 100
    plot_w, plot_h = W - left - right, H - top - bottom
    vals = [row["home"]["value"] for row in alignment["rows"]] + [row["away"]["value"] for row in alignment["rows"]]
    ylo, yhi = _domain(vals, 0.18)
    n = 5

    def sx(i): return left + i / (n - 1) * plot_w
    def sy(v): return top + plot_h - (v - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="Last five points-per-possession differential per 100">']
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 18, y + 8, f"{tick:+.1f}", size=22, fill="var(--muted)", anchor="end"))
    y0 = sy(0)
    parts.append(f'<line x1="{left}" y1="{y0:.1f}" x2="{left+plot_w}" y2="{y0:.1f}" stroke="var(--text)" stroke-width="2" stroke-dasharray="8 8" opacity=".6"/>')
    for i in range(5):
        x = sx(i)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="var(--grid)" stroke-width="1" opacity=".6"/>')
        parts.append(_svg_text(x, H - 56, f"G{i+1}", size=22, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(_svg_text(left + plot_w / 2, H - 18, "GAME ORDER · OLDEST → NEWEST", size=22, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(
        f'<g transform="translate(28 {top + plot_h/2}) rotate(-90)">'
        + _svg_text(0, 0, "POINTS PER POSSESSION DIFF. / 100", size=20, fill="var(--muted)", anchor="middle", weight=700)
        + '</g>'
    )
    for key, color, mark in (("home", "var(--primary)", home_mark), ("away", "var(--highlight)", away_mark)):
        points = [(sx(i), sy(row[key]["value"])) for i, row in enumerate(alignment["rows"])]
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
        parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
        for x, y in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}" stroke="var(--bg)" stroke-width="4"/>')
        x, y = points[-1]
        lx, anchor = x + 16, "start"
        if x > left + plot_w - 110:
            lx, anchor = x - 16, "end"
        dy = -18 if key == "away" else 40
        g5_value = alignment["rows"][-1][key]["value"]
        parts.append(_svg_text(lx, y + dy, f"G5 {mark} {g5_value:+.1f}", size=24, fill=color, anchor=anchor, weight=800, stroke="var(--bg)"))
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

M21_CSS = """
:root{--bg:#0B1120;--surface:#111C30;--primary:#F97316;--highlight:#FBBF24;--secondary:#FB923C;--text:#F8FAFC;--muted:#94A3B8;--grid:#263449}
*{box-sizing:border-box}
html,body{width:1080px;height:1350px;margin:0;padding:0;background:var(--bg);color:var(--text);font-family:'Segoe UI',Arial,sans-serif;font-variant-numeric:tabular-nums}
.slide{width:1080px;height:1350px;padding:64px 72px 48px;display:flex;flex-direction:column;position:relative;overflow:hidden}
.slide:before{content:"";position:absolute;top:0;left:72px;right:72px;height:6px;background:var(--primary)}
.top{display:grid;grid-template-columns:1fr auto 1fr;align-items:start;gap:20px}
.brand{display:flex;align-items:center;gap:14px}
.brand img{width:56px;height:56px;border-radius:13px;display:block}
.wordmark{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:21px;letter-spacing:.12em;line-height:1}
.wordmark b{color:var(--primary)}
.wordmark em{display:block;font-style:normal;font-size:11px;letter-spacing:.26em;color:var(--muted);margin-top:6px}
.series{color:var(--primary);font-size:18px;font-weight:800;letter-spacing:.17em;text-align:center;padding-top:8px;white-space:nowrap}
.issue{text-align:right;font-size:16px;line-height:1.5;color:var(--muted);letter-spacing:.08em}
.issue strong{display:block;color:var(--text);font-size:19px;letter-spacing:.11em}
.metric-kicker{color:var(--muted);font-size:19px;font-weight:700;letter-spacing:.13em;text-transform:uppercase;margin:34px 0 18px}
.headline{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:112px;line-height:.9;letter-spacing:-.03em;margin:0 0 20px;max-width:930px;font-weight:700}
.headline.long{font-size:92px}
.headline.xlong{font-size:82px}
.headline .accent{color:var(--primary)}
.subhead{font-size:33px;line-height:1.25;color:var(--muted);max-width:900px;margin:0 0 22px}
.body{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center}
.chart{width:100%;display:flex;align-items:flex-start}
.chart svg{width:100%;height:auto;display:block}
.takeaway{font-size:32px;line-height:1.3;color:var(--text);border-left:6px solid var(--primary);padding-left:22px;margin-top:18px;max-width:880px}
.takeaway b{color:var(--highlight)}
.footer{border-top:1px solid var(--grid);padding-top:15px;display:flex;justify-content:space-between;align-items:flex-end;gap:24px;color:var(--muted);font-size:17px;line-height:1.35}
.footer .sample{text-align:right;white-space:nowrap}
.footer b{color:var(--text)}
.team-row{display:grid;grid-template-columns:1fr 80px 1fr;align-items:center;gap:12px;margin-bottom:22px}
.team-block{display:flex;flex-direction:column;gap:3px;min-width:0}
.team-block.right{align-items:flex-end;text-align:right}
.team-mark{width:124px;height:124px;border-radius:22px;background:var(--primary);color:#071018;display:flex;align-items:center;justify-content:center;font-family:Bahnschrift,sans-serif;font-size:42px;font-weight:800;letter-spacing:.04em}
.team-name{font-family:Bahnschrift,sans-serif;font-size:31px;font-weight:700;line-height:1.05;margin-top:10px}
.team-record{color:var(--muted);font-size:20px}
.team-diff{font-family:Bahnschrift,sans-serif;color:var(--highlight);font-size:54px;line-height:1;margin-top:4px}
.team-diff small{font-family:'Segoe UI',Arial,sans-serif;color:var(--muted);font-size:15px;letter-spacing:.04em}
.vs{color:var(--muted);font-size:21px;font-weight:800;text-align:center}
.stat-table{display:flex;flex-direction:column;gap:14px;margin-top:4px}
.stat-row{display:grid;grid-template-columns:1fr 190px 1fr;align-items:center;gap:20px}
.stat-value{font-family:Bahnschrift,sans-serif;font-size:37px}
.stat-row .left{text-align:right}
.stat-label{text-align:center;color:var(--muted);font-size:19px}
.stat-bar{height:10px;background:var(--grid);border-radius:999px;overflow:hidden;margin-top:5px}
.stat-bar i{display:block;height:100%;border-radius:999px;background:var(--primary)}
.stat-row .right .stat-bar i{background:var(--highlight)}
.pos-table{display:flex;flex-direction:column;gap:0;margin-top:6px}
.pos-head,.pos-row{display:grid;grid-template-columns:160px repeat(4,1fr);gap:10px;align-items:center}
.pos-head{color:var(--muted);font-size:16px;font-weight:700;letter-spacing:.04em;padding-bottom:10px;border-bottom:1px solid var(--grid)}
.pos-head span:not(:first-child){text-align:center}
.pos-row{padding:14px 0;border-bottom:1px solid var(--grid)}
.pos-row.highlight{background:rgba(249,115,22,.08);margin:0 -12px;padding-left:12px;padding-right:12px;border-radius:10px;border-bottom-color:transparent}
.pos-name{font-family:Bahnschrift,sans-serif;font-size:26px}
.pos-cell{text-align:center}
.pos-cell b{display:block;font-family:Bahnschrift,sans-serif;font-size:30px;font-weight:700}
.pos-cell .pos-bar{height:8px;background:var(--grid);border-radius:999px;overflow:hidden;margin-top:5px}
.pos-cell .pos-bar i{display:block;height:100%;border-radius:999px;background:var(--primary)}
.pos-cell.allow .pos-bar i{background:var(--highlight)}
.form-detail{display:flex;flex-direction:column;gap:7px;margin-top:8px;color:var(--muted);font-size:17px;line-height:1.35}
.form-line{display:flex;gap:12px;align-items:baseline}
.form-line b{color:var(--text);font-size:18px;min-width:54px}
.form-line span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
"""


def _headline_class(title: str) -> str:
    plain = title.replace("<span class='accent'>", "").replace("</span>", "")
    if len(plain) > 60:
        return "headline xlong"
    if len(plain) > 42:
        return "headline long"
    return "headline"


def page(*, series, issue, date_label, metric_kicker, headline, subhead, body, footer_source, sample):
    theme = THEMES[series]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>{M21_CSS}</style></head>
<body style="--bg:{theme['bg']};--surface:{theme['surface']};--primary:{theme['primary']};--highlight:{theme['highlight']};--secondary:{theme['secondary']};--text:{theme['text']};--muted:{theme['muted']};--grid:{theme['grid']};">
<div class="slide">
  <div class="top">
    <div class="brand"><img src="{logo_uri()}" alt=""><div class="wordmark">CATCH<b>&amp;</b>STATS<em>CONTENT STUDIO</em></div></div>
    <div class="series">{esc(SERIES_LABEL[series])}</div>
    <div class="issue"><strong>{esc(issue)}</strong>{esc(date_label)}</div>
  </div>
  <div class="metric-kicker">{esc(metric_kicker)}</div>
  <div class="{_headline_class(headline)}">{headline}</div>
  <div class="subhead">{subhead}</div>
  <div class="body">{body}</div>
  <div class="footer"><div>{footer_source}</div><div class="sample">{sample}</div></div>
</div>
</body></html>"""


# ---------------------------------------------------------------------------
# Payloads
# ---------------------------------------------------------------------------

def build_payloads():
    pin = load_pin()
    season = active_season()
    snap = pin["snapshot"]
    date_label = datetime.fromisoformat(snap["created_at"]).astimezone(ZoneInfo("Europe/Athens")).strftime("%d %b %Y")
    source = f"Source: Catch &amp; Stats · {date_label} · snapshot {snap['id']}"

    # 1 Pace
    pace = pace_finding()
    if not pace["supported"]:
        raise RuntimeError("Pace finding no longer supported by the pinned snapshot")
    top3 = pace["top3"]
    pace_rows = [{
        "id": t.team.api_id, "mark": t.team.mark, "team": t.team.name,
        "pace": t.pace, "diff": (t.ppp_diff or 0) * 100,
    } for t in pace["rows"]]
    highlights = {t.team.api_id for t in top3}
    labels = {t.team.api_id: f"{t.team.mark} {t.ppp_diff*100:+.1f}" for t in top3}
    pace_svg = scatter_svg(
        pace_rows, "pace", "diff", "PACE · POSSESSIONS PER 40 MIN", "PPP DIFFERENTIAL · PER 100 POSSESSIONS",
        x_fmt=lambda v: f"{v:.1f}", y_fmt=lambda v: f"{v:+.1f}",
        highlights=highlights, labels=labels,
        vline=pace["median_pace"], vline_label=f"median pace {pace['median_pace']:.1f}",
    )
    p1 = {
        "slug": "wednesday_01_pace_vs_ppp_differential", "series": "wednesday",
        "issue": "STAT DROP 01",
        "html": page(
            series="wednesday", issue="STAT DROP 01", date_label=date_label,
            metric_kicker="PPP differential / pace",
            headline="The top three PPP differentials all play below the median pace.",
            subhead=pace["subhead"],
            body=f'<div class="chart">{pace_svg}</div>',
            footer_source=source,
            sample="<b>20 teams</b> · 16 completed games each · 2026–27",
        ),
        "meta": {
            "kind": "pace_vs_ppp", "pinned_snapshot_id": snap["id"],
            "headline_support": {"top3_below_median": True, "median_pace": pace["median_pace"]},
            "top3": [{"team": t.team.name, "mark": t.team.mark, "pace": t.pace,
                      "ppp_diff_per100": round((t.ppp_diff or 0) * 100, 1)} for t in top3],
            "filters": "All 20 current teams; completed games only.",
        },
    }

    # 2 Usage vs TS
    usage = usage_finding()
    if not usage["supported"]:
        raise RuntimeError("Usage finding no longer supported by the pinned snapshot")
    nunn, hifi = usage["nunn"], usage["hifi"]
    usage_rows = [{
        "id": r["id"], "usage": r["usage"], "ts": r["ts"] * 100,
        "player": r["player"], "mark": r["mark"],
    } for r in usage["rows"]]
    usage_high = {nunn["id"], hifi["id"]}
    usage_labels = {
        nunn["id"]: f"{nunn['last']} {nunn['ts']*100:.1f}% TS",
        hifi["id"]: f"{hifi['last']} {hifi['ts']*100:.1f}% TS",
    }
    usage_svg = scatter_svg(
        usage_rows, "usage", "ts", "USAGE %", "TRUE SHOOTING %",
        x_fmt=lambda v: f"{v:.0f}%", y_fmt=lambda v: f"{v:.0f}%",
        highlights=usage_high, labels=usage_labels,
        hline=usage["median_ts"] * 100, hline_label=f"median TS {usage['median_ts']*100:.1f}%",
        vline=30, vline_label="30% usage",
    )
    p2 = {
        "slug": "wednesday_02_usage_vs_true_shooting", "series": "wednesday",
        "issue": "STAT DROP 02",
        "html": page(
            series="wednesday", issue="STAT DROP 02", date_label=date_label,
            metric_kicker="Usage vs true shooting",
            headline=f"{nunn['last']}: {nunn['ts']*100:.1f}% TS at {nunn['usage']:.1f}% usage.",
            subhead=usage["subhead"],
            body=f'<div class="chart">{usage_svg}</div>',
            footer_source=source,
            sample="<b>190 qualified players</b> · min 5 GP, 15 MPG · 2026–27",
        ),
        "meta": {
            "kind": "usage_vs_ts", "pinned_snapshot_id": snap["id"],
            "headline_support": {
                "nunn_highest_ts_among_30pct_usage": True,
                "high_usage_group_size": len(usage["high"]),
                "median_ts": usage["median_ts"],
            },
            "featured": [
                {"player": nunn["player"], "team": nunn["team"], "usage": nunn["usage"], "ts": nunn["ts"]},
                {"player": hifi["player"], "team": hifi["team"], "usage": hifi["usage"], "ts": hifi["ts"]},
            ],
            "filters": "Qualified min 5 GP, min 15 MPG; usage >= 30% group for headline support.",
        },
    }

    # 3 Three-point snipers
    three = three_point_finding()
    if not three["supported"]:
        raise RuntimeError("Three-point finding no longer supported by the pinned snapshot")
    bonga, volume = three["top"], three["volume"]
    three_rows = [{
        "id": r["id"], "attempts": r["attempts"], "pct": r["pct"],
        "player": r["player"], "mark": r["mark"],
    } for r in three["rows"]]
    three_high = {bonga["id"], volume["id"]}
    three_labels = {
        bonga["id"]: f"{bonga['last']} {bonga['pct']:.1f}% · {bonga['attempts']:.0f} 3PA",
        volume["id"]: f"{volume['last']} {volume['pct']:.1f}% · {volume['attempts']:.0f} 3PA",
    }
    three_svg = scatter_svg(
        three_rows, "attempts", "pct", "THREE-POINT ATTEMPTS · SEASON TOTAL", "THREE-POINT ACCURACY",
        x_fmt=lambda v: f"{v:.0f}", y_fmt=lambda v: f"{v:.0f}%",
        highlights=three_high, labels=three_labels,
        vline=25,
    )
    p3 = {
        "slug": "wednesday_03_three_point_snipers", "series": "wednesday",
        "issue": "STAT DROP 03",
        "html": page(
            series="wednesday", issue="STAT DROP 03", date_label=date_label,
            metric_kicker="Three-point accuracy",
            headline=three["headline"],
            subhead=three["subhead"],
            body=f'<div class="chart">{three_svg}</div>',
            footer_source=source,
            sample="<b>141 players</b> · min 5 GP, 25 3PA · 2026–27",
        ),
        "meta": {
            "kind": "three_point_snipers", "pinned_snapshot_id": snap["id"],
            "headline_support": {
                "bonga_highest_3p_pct": True,
                "grigonis_most_attempts_at_50pct": True,
            },
            "featured": [
                {"player": bonga["player"], "team": bonga["team"], "attempts": bonga["attempts"], "pct": bonga["pct"]},
                {"player": volume["player"], "team": volume["team"], "attempts": volume["attempts"], "pct": volume["pct"]},
            ],
            "filters": "Qualified min 5 GP; min 25 3PA.",
        },
    }

    # Sunday contexts from v6 pins
    contexts = {slug: game_context(game) for slug, game in pin["fixtures"].items()}
    sunday_slugs = ["sunday_01_team_matchup", "sunday_02_positional_matchup", "sunday_03_recent_form"]
    team_ctx = contexts["sunday_01_team_matchup"]
    pos_ctx = contexts["sunday_02_positional_matchup"]
    form_ctx = contexts["sunday_03_recent_form"]
    team_issue = f"MATCHUP {sunday_slugs.index('sunday_01_team_matchup') + 1:02d}"
    pos_issue = f"MATCHUP {sunday_slugs.index('sunday_02_positional_matchup') + 1:02d}"
    form_issue = f"MATCHUP {sunday_slugs.index('sunday_03_recent_form') + 1:02d}"

    # 4 Team matchup
    home, away = team_ctx["home_ts"], team_ctx["away_ts"]
    home_agg = aggregate_team_stats(home.team, home.season)
    away_agg = aggregate_team_stats(away.team, away.season)
    game = team_ctx["game"]
    team_body = f"""
    <div class="team-row">
      <div class="team-block"><div class="team-mark">{esc(home.team.mark)}</div><div class="team-name">{esc(home.team.name)}</div><div class="team-record">{home.wins}–{home.losses} · {home.games_played} GP</div><div class="team-diff">{home.ppp_diff*100:+.1f}<small> PPP diff / 100</small></div></div>
      <div class="vs">VS</div>
      <div class="team-block right"><div class="team-mark">{esc(away.team.mark)}</div><div class="team-name">{esc(away.team.name)}</div><div class="team-record">{away.wins}–{away.losses} · {away.games_played} GP</div><div class="team-diff">{away.ppp_diff*100:+.1f}<small> PPP diff / 100</small></div></div>
    </div>
    <div class="stat-table">
      {''.join(stat_row(label, home_value, away_value, fmt, maxv) for label, home_value, away_value, fmt, maxv in [
        ("Points per possession", home.ppp, away.ppp, lambda v: f"{v:.3f}", 1.2),
        ("Allowed PPP", home.allowed_ppp, away.allowed_ppp, lambda v: f"{v:.3f}", 1.2),
        ("Effective FG%", home_agg["efg"], away_agg["efg"], lambda v: f"{v*100:.1f}%", .65),
      ])}
    </div>
    {takeaway(f"Olympiacos also owns the higher effective FG%: {home_agg['efg']*100:.1f}% vs {away_agg['efg']*100:.1f}%.") if (home_agg['efg'] or 0) >= (away_agg['efg'] or 0) else takeaway(f"Partizan owns the higher effective FG%: {away_agg['efg']*100:.1f}% vs {home_agg['efg']*100:.1f}%.")}
    """
    p4 = {
        "slug": "sunday_01_team_matchup", "series": "sunday",
        "issue": team_issue,
        "html": page(
            series="sunday", issue=team_issue, date_label=date_label,
            metric_kicker="PPP differential · team matchup",
            headline=f"{home.team.mark} {home.ppp_diff*100:+.1f}. {away.team.mark} {away.ppp_diff*100:+.1f}.",
            subhead=f"PPP differential per 100 possessions · {home.games_played} completed games each · Round {game.round_title} · {long_date(game.date_played)}.",
            body=team_body,
            footer_source=source,
            sample="<b>16 completed games each</b> · 2026–27",
        ),
        "meta": {
            "kind": "sunday_01_team_matchup", "pinned_snapshot_id": snap["id"],
            "fixture": fixture_meta(game),
            "headline_support": {"ppp_diff_home": round(home.ppp_diff*100, 1), "ppp_diff_away": round(away.ppp_diff*100, 1)},
            "teams": [
                {"team": home.team.name, "mark": home.team.mark, "record": f"{home.wins}-{home.losses}",
                 "pace": home.pace, "ppp": home.ppp, "allowed_ppp": home.allowed_ppp,
                 "ppp_diff_per100": round(home.ppp_diff*100, 1), "efg": home_agg["efg"]},
                {"team": away.team.name, "mark": away.team.mark, "record": f"{away.wins}-{away.losses}",
                 "pace": away.pace, "ppp": away.ppp, "allowed_ppp": away.allowed_ppp,
                 "ppp_diff_per100": round(away.ppp_diff*100, 1), "efg": away_agg["efg"]},
            ],
            "filters": "Completed games only; 16 GP per team.",
        },
    }

    # 5 Positional matchup
    pos_home, pos_away = pos_ctx["home_ts"], pos_ctx["away_ts"]
    pos = positional_comparison(pos_home.stats or {}, pos_away.stats or {})
    forwards = next(row for row in pos["rows"] if row["key"] == "forward")
    pos_head = f"""
    <div class="pos-head"><span>POSITION</span><span>{esc(pos_home.team.mark)} OFF</span><span>{esc(pos_away.team.mark)} ALLOW</span><span>{esc(pos_away.team.mark)} OFF</span><span>{esc(pos_home.team.mark)} ALLOW</span></div>
    """
    pos_rows = []
    for row in pos["rows"]:
        highlight = " highlight" if row["key"] == "forward" else ""
        cells = []
        for value, allow in ((row["home_offense"], False), (row["away_allowed"], True), (row["away_offense"], False), (row["home_allowed"], True)):
            width = (value or 0) / pos["max_value"] * 100 if pos["max_value"] else 0
            cells.append(f'<div class="pos-cell {"allow" if allow else ""}"><b>{value:.3f}</b><div class="pos-bar"><i style="width:{width:.1f}%"></i></div></div>')
        pos_rows.append(f'<div class="pos-row{highlight}"><div class="pos-name">{esc(row["label"])}</div>{"".join(cells)}</div>')
    pos_body = f"""
    <div class="team-row" style="margin-bottom:10px">
      <div class="team-block"><div class="team-mark">{esc(pos_home.team.mark)}</div><div class="team-name">{esc(pos_home.team.name)}</div><div class="team-record">{pos_home.wins}–{pos_home.losses} · {pos_home.games_played} GP</div></div>
      <div class="vs">VS</div>
      <div class="team-block right"><div class="team-mark">{esc(pos_away.team.mark)}</div><div class="team-name">{esc(pos_away.team.name)}</div><div class="team-record">{pos_away.wins}–{pos_away.losses} · {pos_away.games_played} GP</div></div>
    </div>
    <div class="pos-table">{pos_head}{''.join(pos_rows)}</div>
    <div class="takeaway">Direct values only: points per <b>team possession</b>. Descriptive comparison, not a projection.</div>
    """
    p5 = {
        "slug": "sunday_02_positional_matchup", "series": "sunday",
        "issue": pos_issue,
        "html": page(
            series="sunday", issue=pos_issue, date_label=date_label,
            metric_kicker="Positional scoring · per team possession",
            headline=f"{pos_home.team.mark} forwards: {forwards['home_offense']:.3f} PPP. {pos_away.team.mark} allows {forwards['away_allowed']:.3f}.",
            subhead=f"Points per team possession · {pos_home.games_played} completed games each · Round {pos_ctx['game'].round_title} · {long_date(pos_ctx['game'].date_played)}.",
            body=pos_body,
            footer_source=source,
            sample="<b>16 completed games each</b> · positional PPP · 2026–27",
        ),
        "meta": {
            "kind": "sunday_02_positional_matchup", "pinned_snapshot_id": snap["id"],
            "fixture": fixture_meta(pos_ctx["game"]),
            "headline_support": {"featured_position": "forward", "home_offense": forwards["home_offense"], "away_allowed": forwards["away_allowed"]},
            "positional_rows": pos["rows"],
            "max_value": pos["max_value"],
            "denominator": "team possessions",
            "interpretation": "Descriptive comparison only; no predictive advantage is claimed.",
        },
    }

    # 6 Recent form
    alignment = recent_form_alignment(form_ctx["home_form"], form_ctx["away_form"])
    fh, fa = form_ctx["home_ts"], form_ctx["away_ts"]
    form_svg = line_svg(alignment, fh.team.mark, fa.team.mark)
    detail_lines = []
    for label, key in ((fh.team.mark, "home"), (fa.team.mark, "away")):
        parts = []
        for row in alignment["rows"]:
            d = row[key]["date"][5:] if row[key]["date"] else "—"
            parts.append(f"{d} {row[key]['opponent_mark']}")
        detail_lines.append(f'<div class="form-line"><b>{esc(label)}</b><span>{" · ".join(esc(p) for p in parts)}</span></div>')
    form_body = f"""
    <div class="chart">{form_svg}</div>
    <div class="form-detail">{''.join(detail_lines)}</div>
    {takeaway(f"The five-game averages are {alignment['away_avg']:+.1f} for {fa.team.mark} and {alignment['home_avg']:+.1f} for {fh.team.mark} per 100. The gap is {abs(alignment['away_avg']-alignment['home_avg']):.1f}.")}
    """
    p6 = {
        "slug": "sunday_03_recent_form", "series": "sunday",
        "issue": form_issue,
        "html": page(
            series="sunday", issue=form_issue, date_label=date_label,
            metric_kicker="Last five · PPP differential per 100",
            headline=f"{fa.team.mark} {alignment['away_avg']:+.1f} per 100. {fh.team.mark} {alignment['home_avg']:+.1f}.",
            subhead=f"Last five completed games · shared relative game order, oldest to newest · Round {form_ctx['game'].round_title} · {long_date(form_ctx['game'].date_played)}.",
            body=form_body,
            footer_source=source,
            sample="<b>5 completed games each</b> · per 100 possessions · 2026–27",
        ),
        "meta": {
            "kind": "sunday_03_recent_form", "pinned_snapshot_id": snap["id"],
            "fixture": fixture_meta(form_ctx["game"]),
            "alignment": alignment,
            "averages_per100": {"home": round(alignment["home_avg"], 2), "away": round(alignment["away_avg"], 2)},
            "games": {"home": 5, "away": 5},
            "units": "PPP differential per 100 possessions",
            "interpretation": "Descriptive form comparison; no causal or predictive claim.",
        },
    }

    payloads = assign_sunday_numbers([p1, p2, p3, p4, p5, p6])
    return payloads, pin


def fixture_meta(game):
    return {
        "game_id": game.id, "api_id": game.api_id,
        "date": game.date_played.isoformat() if game.date_played else None,
        "round": game.round_title,
        "home": game.home_team.name if game.home_team else None,
        "away": game.away_team.name if game.away_team else None,
        "status": "confirmed upcoming" if not game.is_played else "completed",
    }


def stat_row(label, home_value, away_value, fmt, maxv):
    hv = safe_float(home_value, 0) or 0
    av = safe_float(away_value, 0) or 0
    hw = min(100, abs(hv) / maxv * 100) if maxv else 0
    aw = min(100, abs(av) / maxv * 100) if maxv else 0
    return f"""
    <div class="stat-row">
      <div class="left"><div class="stat-value">{fmt(home_value)}</div><div class="stat-bar"><i style="width:{hw:.1f}%"></i></div></div>
      <div class="stat-label">{esc(label)}</div>
      <div class="right"><div class="stat-value">{fmt(away_value)}</div><div class="stat-bar"><i style="width:{aw:.1f}%"></i></div></div>
    </div>"""


def takeaway(text):
    return f'<div class="takeaway">{text}</div>'


def write_metadata(payloads, pin, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "variant": "M2.1",
        "generated_at": datetime.now(ZoneInfo("Europe/Athens")).isoformat(),
        "pin": {
            "v6_metadata": pin["v6_metadata"],
            "pinned_snapshot_id": pin["pinned_snapshot_id"],
            "current_snapshot_id": pin["current_snapshot_id"],
            "snapshot": pin["snapshot"],
            "equivalence": pin["equivalence"],
            "fixtures": {slug: fixture_meta(game) for slug, game in pin["fixtures"].items()},
        },
        "prototypes": [{k: v for k, v in p.items() if k != "html"} for p in payloads],
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta
