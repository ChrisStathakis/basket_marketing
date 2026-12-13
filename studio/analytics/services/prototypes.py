"""M2 visual prototypes rendered from a validated snapshot.

These are deliberately six focused editorial templates, not the M3/M4 chart
library. Every number is read from the local normalized snapshot; no test or
placeholder statistics are used.
"""
from __future__ import annotations

import base64
import html
import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Iterable
from zoneinfo import ZoneInfo

from django.conf import settings

from analytics.models import DataSnapshot, TeamGame
from analytics.services.metrics import fmt_num, fmt_pct, safe_float
from analytics.services.schedule import (
    active_season, game_context, next_week_range, player_three_point,
    player_usage_ts, select_three_games, team_form, today_athens,
)

THEMES = {
    "wednesday": {
        "bg": "#0B1120", "surface": "#111C30", "primary": "#F97316",
        "highlight": "#FBBF24", "secondary": "#FB923C", "text": "#F8FAFC",
        "muted": "#94A3B8", "grid": "#263449",
    },
    "sunday": {
        "bg": "#081426", "surface": "#10233D", "primary": "#38BDF8",
        "highlight": "#2DD4BF", "secondary": "#60A5FA", "text": "#F8FAFC",
        "muted": "#94A3B8", "grid": "#203B55",
    },
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def logo_data_uri() -> str:
    path = Path(settings.DATA_ROOT) / "assets" / "branding" / "logo.png"
    if not path.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _date(value) -> str:
    return value.strftime("%d %b %Y") if value else "Date TBC"


def _game_date(value) -> str:
    return value.strftime("%a %d %b") if value else "TBC"


def _last_name(name: str) -> str:
    parts = name.split()
    return parts[-1] if parts else name


def _nice_domain(values: Iterable[float], pad: float = 0.08):
    vals = [v for v in values if v is not None and math.isfinite(v)]
    if not vals:
        return 0.0, 1.0
    lo, hi = min(vals), max(vals)
    if lo == hi:
        lo -= 1
        hi += 1
    span = hi - lo
    return lo - span * pad, hi + span * pad


def _tick_values(lo: float, hi: float, count: int = 5):
    return [lo + (hi - lo) * i / count for i in range(count + 1)]


def _svg_text(x, y, text, *, size=18, fill="var(--text)", anchor="start", weight=400,
              family="'Segoe UI', Arial, sans-serif", stroke=None, opacity=1):
    stroke_attr = f' stroke="{stroke}" stroke-width="4" paint-order="stroke"' if stroke else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}" '
        f'opacity="{opacity}"{stroke_attr}>{esc(text)}</text>'
    )


def _scatter_svg(
    rows: list[dict], xkey: str, ykey: str, x_label: str, y_label: str,
    *, x_fmt, y_fmt, highlight_ids: set, label_ids: set, point_radius=7,
    label_value=None, point_labels: dict | None = None, series: str = "wednesday",
) -> str:
    W, H = 952, 660
    left, right, top, bottom = 92, 26, 28, 78
    plot_w, plot_h = W - left - right, H - top - bottom
    xvals = [r[xkey] for r in rows if r.get(xkey) is not None]
    yvals = [r[ykey] for r in rows if r.get(ykey) is not None]
    xlo, xhi = _nice_domain(xvals, 0.10)
    ylo, yhi = _nice_domain(yvals, 0.12)

    def sx(v):
        return left + (v - xlo) / (xhi - xlo) * plot_w

    def sy(v):
        return top + plot_h - (v - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(x_label)} versus {esc(y_label)}">']
    # Grid and axes
    for tick in _tick_values(xlo, xhi, 5):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(x, H - 42, x_fmt(tick), size=20, fill="var(--muted)", anchor="middle"))
    for tick in _tick_values(ylo, yhi, 5):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 14, y + 6, y_fmt(tick), size=20, fill="var(--muted)", anchor="end"))
    parts.append(f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    if ylo < 0 < yhi:
        y0 = sy(0)
        parts.append(f'<line x1="{left}" y1="{y0:.1f}" x2="{left+plot_w}" y2="{y0:.1f}" stroke="var(--highlight)" stroke-width="1.5" stroke-dasharray="7 7" opacity=".7"/>')
    parts.append(_svg_text(left + plot_w / 2, H - 8, x_label, size=22, fill="var(--muted)", anchor="middle", weight=600))
    parts.append(
        f'<g transform="translate(22 {top + plot_h/2}) rotate(-90)">'
        + _svg_text(0, 0, y_label, size=22, fill="var(--muted)", anchor="middle", weight=600)
        + '</g>'
    )

    # Points (non-highlighted first)
    ordered = sorted(rows, key=lambda r: 1 if r.get("id") in highlight_ids else 0)
    labels = []
    for row in ordered:
        xv, yv = row.get(xkey), row.get(ykey)
        if xv is None or yv is None:
            continue
        x, y = sx(xv), sy(yv)
        is_hi = row.get("id") in highlight_ids
        is_label = row.get("id") in label_ids
        fill = "var(--highlight)" if is_hi else "var(--primary)"
        radius = point_radius + (4 if is_hi else 0)
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" '
            f'opacity="{0.95 if is_hi else 0.62}" stroke="{"var(--text)" if is_hi else "none"}" stroke-width="1.5"/>'
        )
        if point_labels and row.get("id") in point_labels:
            parts.append(_svg_text(
                x, y + 4, point_labels[row["id"]], size=12, fill="#071018",
                anchor="middle", weight=800, family="'Segoe UI', Arial, sans-serif",
            ))
        if is_label:
            label = row.get("label") or row.get("mark") or row.get("player") or ""
            value = label_value(row) if label_value else ""
            text = f"{label} {value}".strip()
            labels.append((x, y, text, is_hi))
    # Simple label de-collision: push labels apart vertically within the plot.
    labels.sort(key=lambda item: item[1])
    occupied: list[tuple[float, float, float]] = []
    for x, y, text, is_hi in labels:
        lx = x + 13
        anchor = "start"
        if x > left + plot_w - 170:
            lx = x - 13
            anchor = "end"
        ly = y - 13
        for ox, oy, ow in occupied:
            if abs(lx - ox) < ow + 10 and abs(ly - oy) < 25:
                ly = oy + 25
        if ly > top + plot_h - 4:
            ly = y + 28
        if ly < top + 16:
            ly = top + 16
        occupied.append((lx, ly, len(text) * 9.2))
        parts.append(_svg_text(
            lx, ly, text, size=20, fill="var(--text)" if is_hi else "var(--muted)",
            anchor=anchor, weight=700 if is_hi else 500, stroke="var(--bg)",
        ))
    parts.append("</svg>")
    return "".join(parts)


def _line_svg(form_a: list[dict], form_b: list[dict], a_mark: str, b_mark: str) -> str:
    W, H = 952, 620
    left, right, top, bottom = 92, 30, 32, 92
    plot_w, plot_h = W - left - right, H - top - bottom
    values = [r["ppp_diff"] for r in form_a + form_b if r.get("ppp_diff") is not None]
    lo, hi = _nice_domain(values, 0.30)
    n = max(len(form_a), len(form_b), 2)

    def x_at(i):
        return left + (i / (n - 1)) * plot_w if n > 1 else left + plot_w / 2

    def y_at(v):
        return top + plot_h - (v - lo) / (hi - lo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="Recent form PPP differential">']
    for tick in _tick_values(lo, hi, 4):
        y = y_at(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 14, y + 6, f"{tick*100:+.1f}", size=20, fill="var(--muted)", anchor="end"))
    if lo < 0 < hi:
        y0 = y_at(0)
        parts.append(f'<line x1="{left}" y1="{y0:.1f}" x2="{left+plot_w}" y2="{y0:.1f}" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="7 7"/>')
    for idx in range(n):
        parts.append(f'<line x1="{x_at(idx):.1f}" y1="{top}" x2="{x_at(idx):.1f}" y2="{top+plot_h}" stroke="var(--grid)" stroke-width="1" opacity=".65"/>')
    for series, color, mark in ((form_a, "var(--primary)", a_mark), (form_b, "var(--highlight)", b_mark)):
        points = [(x_at(i), y_at(row["ppp_diff"])) for i, row in enumerate(series) if row.get("ppp_diff") is not None]
        if len(points) > 1:
            d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
            parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
        for i, (x, y) in enumerate(points):
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{color}" stroke="var(--bg)" stroke-width="3"/>')
        if points:
            x, y = points[-1]
            lx = x + 12
            anchor = "start"
            if x > left + plot_w - 62:
                lx = x - 12
                anchor = "end"
            parts.append(_svg_text(
                lx, y - 12, f"{series[-1]['ppp_diff']*100:+.1f}", size=21,
                fill=color, weight=800, stroke="var(--bg)", anchor=anchor,
            ))
    # x labels from the longer series
    labels_source = form_a if len(form_a) >= len(form_b) else form_b
    for i, row in enumerate(labels_source):
        dt = row.get("date", "")
        label = dt[5:] if len(dt) >= 10 else dt
        parts.append(_svg_text(x_at(i), H - 52, label, size=17, fill="var(--muted)", anchor="middle"))
        opp = row.get("opponent_mark") or row.get("opponent", "")
        if opp:
            parts.append(_svg_text(x_at(i), H - 28, str(opp)[:8], size=16, fill="var(--muted)", anchor="middle", opacity=.85))
    parts.append(_svg_text(left + plot_w / 2, H - 5, "LAST FIVE COMPLETED GAMES", size=18, fill="var(--muted)", anchor="middle", weight=600))
    parts.append(
        f'<g transform="translate(20 {top + plot_h/2}) rotate(-90)">'
        + _svg_text(0, 0, "PPP DIFF / 100", size=17, fill="var(--muted)", anchor="middle", weight=600)
        + '</g>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _team_card(ts, form, agg, side):
    record = f"{ts.wins or 0}–{ts.losses or 0}" if ts else "—"
    return f"""
    <div class="team-card {side}">
      <div class="team-mark">{esc(ts.team.mark if ts else "—")}</div>
      <div class="team-meta">
        <div class="team-name">{esc(ts.team.name if ts else "Unknown")}</div>
        <div class="team-record">{record} · {ts.games_played or 0} GP</div>
        <div class="team-diff">{fmt_num(ts.ppp_diff * 100 if ts and ts.ppp_diff is not None else None, 1)} <span>PPP diff / 100</span></div>
      </div>
    </div>
    """


def _stat_row(label, a, b, fmt, max_value=None):
    av, bv = a, b
    a_num = safe_float(av)
    b_num = safe_float(bv)
    vals = [v for v in (a_num, b_num) if v is not None]
    maxv = max_value or (max(abs(v) for v in vals) if vals else 1) or 1
    aw = min(100, abs(a_num or 0) / maxv * 100) if a_num is not None else 0
    bw = min(100, abs(b_num or 0) / maxv * 100) if b_num is not None else 0
    return f"""
    <div class="stat-row">
      <div class="stat-side left"><span class="stat-value">{fmt(av)}</span><div class="bar-track left"><i style="width:{aw:.1f}%"></i></div></div>
      <div class="stat-label">{esc(label)}</div>
      <div class="stat-side right"><span class="stat-value">{fmt(bv)}</span><div class="bar-track right"><i style="width:{bw:.1f}%"></i></div></div>
    </div>
    """


def aggregate_team_stats(team, season=None) -> dict:
    season = season or active_season()
    team_obj = team if hasattr(team, "id") else None
    if team_obj is None:
        from analytics.models import Team
        team_obj = Team.objects.filter(api_id=team).first()
    if team_obj is None:
        return {"efg": None, "tov_pct": None, "orb_pct": None, "ft_rate": None,
                "points": 0, "games": 0, "possessions": 0}
    rows = list(
        TeamGame.objects.filter(team=team_obj, game__season=season, game__is_played=True)
        .select_related("game")
    )
    fgm = fga = fgm3 = fta = tov = orb = pts = poss = 0.0
    opp_drb = 0.0
    for row in rows:
        s = row.stats or {}
        fgm += safe_float(s.get("field_goals_made_total"), 0) or 0
        fga += safe_float(s.get("field_goals_attempted_total"), 0) or 0
        fgm3 += safe_float(s.get("field_goals_made_three"), 0) or 0
        fta += safe_float(s.get("free_throws_attempted"), 0) or 0
        tov += safe_float(s.get("turnovers"), 0) or 0
        orb += safe_float(s.get("offensiverebounds"), 0) or 0
        pts += safe_float(s.get("standingScore"), 0) or 0
        poss += safe_float(s.get("possessions"), 0) or 0
        opp = TeamGame.objects.filter(game=row.game).exclude(team_id=team_obj.id).first()
        if opp:
            opp_drb += safe_float((opp.stats or {}).get("defensiverebounds"), 0) or 0
    efg = (fgm + 0.5 * fgm3) / fga if fga else None
    tov_pct = tov / (fga + 0.44 * fta + tov) if (fga + 0.44 * fta + tov) else None
    orb_pct = orb / (orb + opp_drb) if (orb + opp_drb) else None
    ft_rate = fta / fga if fga else None
    return {
        "efg": efg, "tov_pct": tov_pct, "orb_pct": orb_pct, "ft_rate": ft_rate,
        "points": pts, "games": len(rows), "possessions": poss,
    }


def _base_css() -> str:
    return """
    :root {
      --bg: #0B1120; --surface: #111C30; --primary: #F97316;
      --highlight: #FBBF24; --secondary: #FB923C; --text: #F8FAFC;
      --muted: #94A3B8; --grid: #263449;
    }
    * { box-sizing: border-box; }
    html, body { width: 1080px; height: 1350px; margin: 0; padding: 0; background: var(--bg); }
    body { color: var(--text); font-family: 'Segoe UI', Arial, sans-serif; font-variant-numeric: tabular-nums; }
    .slide { width: 1080px; height: 1350px; padding: 64px; display: flex; flex-direction: column; position: relative; overflow: hidden; }
    .slide:before { content:""; position:absolute; top:0; left:64px; right:64px; height:4px; background:var(--primary); }
    .header { display:flex; justify-content:space-between; align-items:flex-start; gap:24px; }
    .brand { display:flex; align-items:center; gap:14px; }
    .brand img { width:50px; height:50px; border-radius:12px; display:block; }
    .brand .wordmark { font-family:Bahnschrift, 'Arial Narrow', sans-serif; font-size:21px; letter-spacing:.12em; line-height:1; }
    .brand .wordmark b { color:var(--primary); }
    .brand .wordmark em { display:block; font-style:normal; font-size:12px; letter-spacing:.28em; color:var(--muted); margin-top:5px; }
    .kicker { font-size:18px; font-weight:800; letter-spacing:.18em; color:var(--primary); text-transform:uppercase; margin-top:2px; }
    .issue { text-align:right; font-size:16px; line-height:1.45; letter-spacing:.08em; color:var(--muted); }
    .issue strong { display:block; color:var(--text); font-size:18px; letter-spacing:.12em; }
    .title { font-family:Bahnschrift, 'Arial Narrow', sans-serif; font-size:88px; line-height:.94; letter-spacing:-.025em; margin:24px 0 12px; max-width:930px; font-weight:700; }
    .title.long { font-size:74px; }
    .title .accent { color:var(--primary); }
    .subtitle { font-size:30px; line-height:1.32; color:var(--muted); max-width:920px; margin:0 0 18px; }
    .chart-wrap { flex:1; min-height:0; display:flex; flex-direction:column; }
    .chart-wrap svg { width:100%; height:100%; display:block; }
    .chart-fixed { height:620px; flex:0 0 620px; }
    .chart-fixed svg { height:620px; }
    .chart-fixed.line { height:560px; flex-basis:560px; }
    .chart-fixed.line svg { height:560px; }
    .insight-strip, .reading { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-top:12px; }
    .insight-chip, .reading-item { background:var(--surface); border:1px solid var(--grid); border-radius:12px; padding:13px 15px; }
    .insight-chip .k, .reading-item .k { color:var(--muted); font-size:12px; letter-spacing:.08em; text-transform:uppercase; }
    .insight-chip .v, .reading-item .v { color:var(--text); font-family:Bahnschrift, sans-serif; font-size:24px; margin-top:4px; }
    .insight-chip .v small, .reading-item .v small { color:var(--muted); font-family:'Segoe UI', Arial, sans-serif; font-size:12px; }
    .rank-strip { display:grid; grid-template-columns:repeat(3,1fr); gap:9px; margin-top:10px; }
    .rank-strip.four { grid-template-columns:repeat(4,1fr); }
    .rank-item { background:var(--surface); border:1px solid var(--grid); border-radius:10px; padding:8px 10px; display:flex; align-items:center; gap:8px; min-width:0; }
    .rank-num { flex:0 0 23px; width:23px; height:23px; border-radius:50%; background:var(--highlight); color:#071018; display:flex; align-items:center; justify-content:center; font-size:12px; font-weight:800; }
    .rank-copy { min-width:0; }
    .rank-name { font-size:16px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .rank-meta { font-size:13px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }
    .chart-note { font-size:20px; line-height:1.35; color:var(--muted); margin:0 0 8px; }
    .chart-note strong { color:var(--text); }
    .footer { border-top:1px solid var(--grid); padding-top:15px; display:flex; justify-content:space-between; align-items:flex-end; gap:26px; color:var(--muted); font-size:17px; line-height:1.4; }
    .source { max-width:700px; }
    .sample { text-align:right; white-space:nowrap; font-size:17px; }
    .sample b { color:var(--text); }
    .team-card { display:flex; align-items:center; gap:20px; padding:22px; background:var(--surface); border:1px solid var(--grid); border-radius:18px; min-height:130px; }
    .team-mark { flex:0 0 86px; width:86px; height:86px; display:flex; align-items:center; justify-content:center; border-radius:18px; background:var(--primary); color:#071018; font-family:Bahnschrift, sans-serif; font-size:29px; font-weight:800; letter-spacing:.04em; }
    .team-meta { min-width:0; }
    .team-name { font-family:Bahnschrift, sans-serif; font-size:29px; line-height:1.05; font-weight:700; }
    .team-record { color:var(--muted); font-size:19px; margin-top:7px; }
    .team-diff { color:var(--highlight); font-family:Bahnschrift, sans-serif; font-size:33px; line-height:1; margin-top:8px; }
    .team-diff span { font-family:'Segoe UI', Arial, sans-serif; color:var(--muted); font-size:14px; letter-spacing:.06em; }
    .matchup-head { display:grid; grid-template-columns:1fr 58px 1fr; align-items:center; gap:14px; margin-top:6px; }
    .vs { color:var(--muted); font-size:18px; font-weight:800; text-align:center; }
    .stat-table { margin-top:20px; display:flex; flex-direction:column; gap:10px; }
    .stat-row { display:grid; grid-template-columns:1fr 160px 1fr; align-items:center; gap:18px; min-height:52px; }
    .stat-label { text-align:center; font-size:18px; color:var(--muted); letter-spacing:.03em; }
    .stat-side { display:flex; align-items:center; gap:12px; }
    .stat-side.left { justify-content:flex-end; }
    .stat-side.right { justify-content:flex-start; }
    .stat-value { font-family:Bahnschrift, sans-serif; font-size:28px; min-width:82px; }
    .stat-side.left .stat-value { text-align:right; }
    .bar-track { height:9px; background:var(--grid); border-radius:999px; overflow:hidden; flex:1; max-width:210px; }
    .bar-track.left { transform:scaleX(-1); }
    .bar-track i { display:block; height:100%; background:var(--primary); border-radius:999px; }
    .bar-track.right i { background:var(--highlight); }
    .matchup-insight { margin-top:18px; padding:18px 22px; border-left:4px solid var(--primary); background:var(--surface); border-radius:0 14px 14px 0; font-size:21px; line-height:1.4; color:var(--text); }
    .matchup-insight span { color:var(--primary); font-weight:800; }
    .pos-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:8px; }
    .pos-card { background:var(--surface); border:1px solid var(--grid); border-radius:16px; padding:14px 18px; min-height:0; }
    .pos-card h3 { margin:0 0 10px; font-family:Bahnschrift, sans-serif; font-size:25px; letter-spacing:.02em; }
    .pos-card .teamline { color:var(--muted); font-size:16px; margin-bottom:8px; }
    .pos-line { display:grid; grid-template-columns:96px 1fr 66px; align-items:center; gap:10px; margin:8px 0; font-size:16px; }
    .pos-line .tag { color:var(--muted); }
    .pos-line .num { text-align:right; font-family:Bahnschrift, sans-serif; font-size:22px; }
    .pos-bar { height:9px; background:var(--grid); border-radius:999px; overflow:hidden; }
    .pos-bar i { display:block; height:100%; border-radius:999px; }
    .pos-edge { margin-top:8px; padding-top:8px; border-top:1px solid var(--grid); color:var(--highlight); font-size:16px; font-weight:700; }
    .pos-note { margin-top:14px; color:var(--muted); font-size:17px; line-height:1.4; }
    .form-legend { display:flex; gap:24px; align-items:center; color:var(--muted); font-size:18px; margin-bottom:4px; }
    .form-legend i { display:inline-block; width:12px; height:12px; border-radius:50%; margin-right:8px; }
    .form-summary { display:grid; grid-template-columns:1fr 1fr; gap:18px; margin-top:12px; }
    .form-card { background:var(--surface); border:1px solid var(--grid); border-radius:16px; padding:15px 20px; display:flex; align-items:center; gap:14px; }
    .form-card .team-mark { flex:0 0 54px; width:54px; height:54px; font-size:19px; border-radius:12px; }
    .form-card .name { font-size:19px; }
    .form-card .value { margin-left:auto; font-family:Bahnschrift, sans-serif; font-size:30px; color:var(--highlight); }
    .form-card .value small { font-family:'Segoe UI', Arial, sans-serif; font-size:11px; color:var(--muted); }
    """


def _season_short(title: str) -> str:
    if not title:
        return ""
    if "-" in title:
        start, end = title.split("-", 1)
        return f"{start}–{end[-2:]}"
    return title


def _rank_strip(items: list[dict], kind: str) -> str:
    cards = []
    for idx, row in enumerate(items, start=1):
        if kind == "usage":
            meta = f"{row['team_mark']} · {row['usage']:.1f}% USG · {row['ts']*100:.1f}% TS"
        else:
            meta = f"{row['team_mark']} · {row['attempts']:.0f} 3PA · {row['pct']:.1f}%"
        cards.append(
            f'<div class="rank-item"><span class="rank-num">{idx}</span>'
            f'<div class="rank-copy" title="{esc(row["player"])}">'
            f'<div class="rank-name">{esc(row["player"])}</div>'
            f'<div class="rank-meta">{esc(meta)}</div></div></div>'
        )
    extra = " four" if len(items) == 4 else ""
    return f'<div class="rank-strip{extra}">' + "".join(cards) + "</div>"


def _insight_strip(items: list[tuple[str, str]]) -> str:
    return '<div class="insight-strip">' + "".join(
        f'<div class="insight-chip"><div class="k">{esc(k)}</div><div class="v">{v}</div></div>'
        for k, v in items
    ) + "</div>"


def _reading_strip(items: list[tuple[str, str]]) -> str:
    return '<div class="reading">' + "".join(
        f'<div class="reading-item"><div class="k">{esc(k)}</div><div class="v">{v}</div></div>'
        for k, v in items
    ) + "</div>"


def _form_read(form_a, form_b, a_mark, b_mark) -> str:
    a_vals = [r["ppp_diff"] for r in form_a if r.get("ppp_diff") is not None]
    b_vals = [r["ppp_diff"] for r in form_b if r.get("ppp_diff") is not None]
    if not a_vals or not b_vals:
        return ""
    a = sum(a_vals) / len(a_vals)
    b = sum(b_vals) / len(b_vals)
    leader, trailer = (a_mark, b_mark) if a >= b else (b_mark, a_mark)
    gap = abs(a - b) * 100
    return (
        f"<div class='matchup-insight'>The last-five edge belongs to <span>{esc(leader)}</span> by "
        f"{gap:.1f} points per 100 possessions. {esc(trailer)} needs a sharper two-way stretch.</div>"
    )


def _page(title: str, series: str, kicker: str, issue: str, subtitle: str, chart_html: str,
          footer_source: str, sample: str) -> str:
    theme = THEMES[series]
    title_class = "title long" if len(title) > 38 else "title"
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><style>{_base_css()}</style></head>
<body style="--bg:{theme['bg']};--surface:{theme['surface']};--primary:{theme['primary']};--highlight:{theme['highlight']};--secondary:{theme['secondary']};--text:{theme['text']};--muted:{theme['muted']};--grid:{theme['grid']};">
<div class="slide">
  <div class="header">
    <div class="brand"><img src="{logo_data_uri()}" alt=""><div class="wordmark">CATCH<b>&amp;</b>STATS<em>CONTENT STUDIO</em></div></div>
    <div class="kicker">{esc(kicker)}</div>
    <div class="issue"><strong>{esc(issue)}</strong>{esc(_date(today_athens()))}</div>
  </div>
  <div class="{title_class}">{title}</div>
  <div class="subtitle">{subtitle}</div>
  <div class="chart-wrap">{chart_html}</div>
  <div class="footer">
    <div class="source">{footer_source}</div>
    <div class="sample">{sample}</div>
  </div>
</div>
</body></html>"""


def build_payloads() -> tuple[list[dict], DataSnapshot | None]:
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    season = active_season()
    start, end = next_week_range()
    selected = select_three_games(start, end)
    if not selected:
        raise RuntimeError("No confirmed upcoming fixtures with sufficient completed games for the next Monday–Sunday window.")
    contexts = {item["role"]: item for item in selected}
    team_ctx = contexts.get("team") or selected[0]
    pos_ctx = contexts.get("positional") or selected[-1]
    form_ctx = contexts.get("form") or selected[-1]
    snapshot_label = snapshot.created_at.astimezone(ZoneInfo("Europe/Athens")).strftime("%d %b %Y %H:%M") if snapshot else "No snapshot"
    snapshot_date = snapshot.created_at.astimezone(ZoneInfo("Europe/Athens")).strftime("%d %b %Y") if snapshot else _date(today_athens())
    season_short = _season_short(season.title if season else "")
    source = f"Source: Catch &amp; Stats · {esc(snapshot_label)} EET · {esc(season_short)}"
    games_sample = f"<b>{team_ctx['home_ts'].games_played or 0} GP</b> per team · {esc(season_short)}"

    # 1. Pace vs PPP differential
    team_rows = []
    for ts in sorted(team_ctx["home_ts"].season.team_seasons.select_related("team"), key=lambda x: x.team.name):
        if ts.pace is None or ts.ppp_diff is None:
            continue
        team_rows.append({
            "id": ts.team.api_id, "label": ts.team.mark, "mark": ts.team.mark,
            "team": ts.team.name, "pace": ts.pace, "ppp_diff": ts.ppp_diff * 100,
        })
    team_rows.sort(key=lambda r: r["ppp_diff"], reverse=True)
    highlight_teams = {r["id"] for r in team_rows[:3]} | {r["id"] for r in team_rows[-2:]}
    label_teams = {r["id"] for r in team_rows[:5]} | {r["id"] for r in team_rows[-2:]}
    pace_svg = _scatter_svg(
        team_rows, "pace", "ppp_diff", "PACE · POSSESSIONS PER 40 MIN", "PPP DIFFERENTIAL · PER 100 POSSESSIONS",
        x_fmt=lambda v: f"{v:.1f}", y_fmt=lambda v: f"{v:+.1f}",
        highlight_ids=highlight_teams, label_ids=label_teams, point_radius=8,
        label_value=lambda r: f"{r['ppp_diff']:+.1f}",
    )
    pace_insight = (
        f"<div class='chart-note'><strong>{team_rows[0]['label']}</strong> owns the strongest PPP differential "
        f"({team_rows[0]['ppp_diff']:+.1f} per 100 possessions) at {team_rows[0]['pace']:.1f} pace. "
        f"<strong>{team_rows[-1]['label']}</strong> sits at {team_rows[-1]['ppp_diff']:+.1f}.</div>"
    )
    slowest = min(team_rows, key=lambda r: r["pace"])
    fastest = max(team_rows, key=lambda r: r["pace"])
    pace_median = sorted(r["pace"] for r in team_rows)[len(team_rows) // 2]
    top3 = team_rows[:3]
    top3_paces = " · ".join(f"{r['label']} {r['pace']:.1f}" for r in top3)
    pace_read = (
        f"<div class='matchup-insight'>The three strongest PPP differentials — "
        f"<span>{esc(' · '.join(r['label'] for r in top3))}</span> — sit at {min(r['pace'] for r in top3):.1f}–"
        f"{max(r['pace'] for r in top3):.1f} pace against a league median of {pace_median:.1f}.</div>"
    )
    p1 = {
        "slug": "wednesday_01_pace_vs_ppp_differential", "series": "wednesday",
        "title": "Slow and <span class='accent'>ruthless.</span>",
        "subtitle": "The best PPP differentials are not chasing pace. Every possession still has to count.",
        "html": _page(
            "Slow and <span class='accent'>ruthless.</span>", "wednesday", "WEDNESDAY / STAT DROP", "ISSUE 01",
            "The best PPP differentials are not chasing pace. Every possession still has to count.",
            pace_insight
            + f"<div class='chart-fixed'>{pace_svg}</div>"
            + _insight_strip([
                ("Slowest pace", f"{slowest['pace']:.1f}<small> {esc(slowest['label'])}</small>"),
                ("Median pace", f"{pace_median:.1f}<small> possessions / 40</small>"),
                ("Fastest pace", f"{fastest['pace']:.1f}<small> {esc(fastest['label'])}</small>"),
            ])
            + pace_read,
            source, f"<b>{len(team_rows)} teams</b> · {games_sample} · completed games only",
        ),
        "meta": {"kind": "pace_vs_ppp", "teams": len(team_rows), "top": team_rows[0]},
    }

    # 2. Usage vs true shooting
    players_usage = player_usage_ts(min_minutes=15.0, limit=300)
    ts_median = median([r["ts"] for r in players_usage]) if players_usage else 0.55
    usage_ranked = sorted(
        [r for r in players_usage if r["usage"] >= 20 and r["ts"] >= ts_median],
        key=lambda r: r["usage"], reverse=True,
    )
    highlight_usage_list = usage_ranked[:3]
    highlight_usage = {r["id"] for r in highlight_usage_list}
    label_usage = {r["id"] for r in highlight_usage_list}
    usage_numbers = {r["id"]: str(idx) for idx, r in enumerate(highlight_usage_list, start=1)}
    usage_svg = _scatter_svg(
        players_usage, "usage", "ts", "USAGE %", "TRUE SHOOTING %",
        x_fmt=lambda v: f"{v:.0f}%", y_fmt=lambda v: f"{v*100:.0f}%",
        highlight_ids=highlight_usage, label_ids=set(), point_radius=6,
        point_labels=usage_numbers,
    )
    usage_names = " · ".join(r["player"] for r in highlight_usage_list)
    usage_insight = f"<div class='chart-note'><strong>Above the sample median</strong> in true shooting and at least 20% usage: {esc(usage_names)}.</div>"
    usage_read = (
        f"<div class='matchup-insight'><span>{esc(highlight_usage_list[0]['player'])}</span> carries the heaviest load "
        f"at {highlight_usage_list[0]['usage']:.1f}% usage and still clears the sample median at "
        f"{highlight_usage_list[0]['ts']*100:.1f}% true shooting.</div>"
    )
    p2 = {
        "slug": "wednesday_02_usage_vs_true_shooting", "series": "wednesday",
        "title": "High usage. <span class='accent'>Higher efficiency.</span>",
        "subtitle": "Volume is not an excuse. These are the qualified scorers carrying a heavy load without giving it back.",
        "html": _page(
            "High usage. <span class='accent'>Higher efficiency.</span>", "wednesday", "WEDNESDAY / STAT DROP", "ISSUE 02",
            "Volume is not an excuse. These are the qualified scorers carrying a heavy load without giving it back.",
            usage_insight + f"<div class='chart-fixed'>{usage_svg}</div>" + _rank_strip(highlight_usage_list, "usage") + usage_read,
            source, f"<b>{len(players_usage)} qualified players</b> · min 5 GP, 15 MPG · TS% from makes/attempts",
        ),
        "meta": {"kind": "usage_vs_ts", "players": len(players_usage), "median_ts": ts_median},
    }

    # 3. Three-point snipers
    players_3p = player_three_point(min_attempts=25, limit=300)
    top_3p = players_3p[:4]
    highlight_3p = {r["id"] for r in top_3p}
    label_3p = set()
    three_numbers = {r["id"]: str(idx) for idx, r in enumerate(top_3p, start=1)}
    three_svg = _scatter_svg(
        players_3p, "attempts", "pct", "THREE-POINT ATTEMPTS · SEASON TOTAL", "THREE-POINT ACCURACY",
        x_fmt=lambda v: f"{v:.0f}", y_fmt=lambda v: f"{v:.0f}%",
        highlight_ids=highlight_3p, label_ids=set(), point_radius=6,
        point_labels=three_numbers,
    )
    three_insight = (
        f"<div class='chart-note'><strong>{esc(top_3p[0]['player'])}</strong> leads the qualified sample at "
        f"{top_3p[0]['pct']:.1f}% on {top_3p[0]['attempts']:.0f} attempts. The floor is 25 attempts; volume still matters.</div>"
    )
    volume_case = max(top_3p, key=lambda r: r["attempts"])
    three_read = (
        f"<div class='matchup-insight'><span>{esc(top_3p[0]['player'])}</span> owns the best accuracy in the top four, "
        f"while <span>{esc(volume_case['player'])}</span> is the volume case: {volume_case['attempts']:.0f} attempts "
        f"at {volume_case['pct']:.1f}%.</div>"
    )
    p3 = {
        "slug": "wednesday_03_three_point_snipers", "series": "wednesday",
        "title": "The EuroLeague <span class='accent'>snipers.</span>",
        "subtitle": "Accuracy with volume. The 25-attempt floor separates real shooting seasons from hot starts.",
        "html": _page(
            "The EuroLeague <span class='accent'>snipers.</span>", "wednesday", "WEDNESDAY / STAT DROP", "ISSUE 03",
            "Accuracy with volume. The 25-attempt floor separates real shooting seasons from hot starts.",
            three_insight + f"<div class='chart-fixed'>{three_svg}</div>" + _rank_strip(top_3p, "three") + three_read,
            source, f"<b>{len(players_3p)} qualified players</b> · min 5 GP, 25 3PA · accuracy from makes/attempts",
        ),
        "meta": {"kind": "three_point_snipers", "players": len(players_3p), "top": top_3p[0]},
    }

    # Sunday shared helper
    def sunday_payloads(ctx, slug, title, subtitle, chart_html, note):
        home, away = ctx["home_ts"], ctx["away_ts"]
        game = ctx["game"]
        sample = f"<b>{home.games_played or 0} GP</b> per team · completed games only · {esc(_season_short(game.season.title))}"
        src = f"{source}<br>Fixture: {esc(game.home_team.name)} vs {esc(game.away_team.name)} · {esc(_date(game.date_played))} · Round {esc(game.round_title)}"
        return {
            "slug": slug, "series": "sunday", "title": title,
            "subtitle": subtitle, "html": _page(title, "sunday", "SUNDAY / MATCHUP WATCH", "MATCHUP 01",
                                                subtitle, note + chart_html, src, sample),
            "meta": {"kind": slug, "game_id": game.id, "date": game.date_played.isoformat(),
                     "home": game.home_team.name, "away": game.away_team.name},
        }

    # 4. Team matchup
    home, away = team_ctx["home_ts"], team_ctx["away_ts"]
    home_agg = aggregate_team_stats(home.team, home.season)
    away_agg = aggregate_team_stats(away.team, away.season)
    matchup_chart = f"""
    <div class="matchup-head">
      {_team_card(home, team_ctx['home_form'], home_agg, 'left')}
      <div class="vs">VS</div>
      {_team_card(away, team_ctx['away_form'], away_agg, 'right')}
    </div>
    <div class="stat-table">
      {_stat_row("Pace · poss/40", home.pace, away.pace, lambda v: fmt_num(v, 1))}
      {_stat_row("Points per possession", home.ppp, away.ppp, lambda v: fmt_num(v, 3))}
      {_stat_row("Allowed PPP", home.allowed_ppp, away.allowed_ppp, lambda v: fmt_num(v, 3))}
      {_stat_row("PPP differential", home.ppp_diff * 100 if home.ppp_diff is not None else None, away.ppp_diff * 100 if away.ppp_diff is not None else None, lambda v: f"{v:+.1f}" if v is not None else "N/A")}
      {_stat_row("Effective FG%", home_agg['efg'], away_agg['efg'], fmt_pct)}
      {_stat_row("Turnover rate", home_agg['tov_pct'], away_agg['tov_pct'], fmt_pct)}
    </div>
    <div class="matchup-insight">The stronger PPP differential belongs to <span>{esc(home.team.name if (home.ppp_diff or 0) >= (away.ppp_diff or 0) else away.team.name)}</span>. The matchup is a collision of {esc(home.team.mark)}’s {fmt_num(home.pace,1)} pace and {esc(away.team.mark)}’s {fmt_num(away.pace,1)}.</div>
    {_reading_strip([
        ("Stronger PPP diff", f"{esc(home.team.mark if (home.ppp_diff or 0) >= (away.ppp_diff or 0) else away.team.mark)}<small> {(home.ppp_diff if (home.ppp_diff or 0) >= (away.ppp_diff or 0) else away.ppp_diff)*100:+.1f} / 100</small>"),
        ("Pace gap", f"{abs((home.pace or 0) - (away.pace or 0)):.1f}<small> possessions / 40</small>"),
        ("Sample", f"{home.games_played or 0}<small> completed games</small>"),
    ])}
    """
    p4 = sunday_payloads(team_ctx, "sunday_01_team_matchup",
                         "The matchup <span class='accent'>map.</span>",
                         f"{esc(home.team.name)} vs {esc(away.team.name)} · {esc(_game_date(team_ctx['game'].date_played))} · Round {esc(team_ctx['game'].round_title)}",
                         matchup_chart,
                         "<div class='chart-note'>Season profile, completed games only. PPP = points per possession; lower allowed PPP is better. PPP differential = (ORtg − DRtg) / 100.</div>")

    # 5. Positional matchup
    pos_home, pos_away = pos_ctx["home_ts"], pos_ctx["away_ts"]
    pos_home_agg = aggregate_team_stats(pos_home.team, pos_home.season)
    pos_away_agg = aggregate_team_stats(pos_away.team, pos_away.season)

    def pos_card(team, opponent, key, title):
        s = team.stats or {}
        so = opponent.stats or {}
        off = safe_float(s.get(f"{key}_points_per_possession"))
        allowed = safe_float(s.get(f"allowed_{key}_points_per_possession"))
        opp_allowed = safe_float(so.get(f"allowed_{key}_points_per_possession"))
        edge = (off - opp_allowed) if off is not None and opp_allowed is not None else None
        maxv = max([v for v in (off, allowed, opp_allowed) if v is not None] + [0.01])
        return f"""
        <div class="pos-card">
          <h3>{esc(title)} <span style="color:var(--muted);font-size:14px;font-weight:400">{esc(team.team.mark)} vs {esc(opponent.team.mark)}</span></h3>
          <div class="pos-line"><span class="tag">Own offense</span><div class="pos-bar"><i style="width:{(off or 0)/maxv*100:.1f}%;background:var(--primary)"></i></div><span class="num">{fmt_num(off,3)}</span></div>
          <div class="pos-line"><span class="tag">Opp. allowed</span><div class="pos-bar"><i style="width:{(opp_allowed or 0)/maxv*100:.1f}%;background:var(--highlight)"></i></div><span class="num">{fmt_num(opp_allowed,3)}</span></div>
          <div class="pos-edge">Matchup edge {f'{edge:+.3f}' if edge is not None else 'N/A'} pts / team possession</div>
        </div>
        """
    positional_chart = f"""
    <div class="matchup-head" style="margin-bottom:6px">
      {_team_card(pos_home, pos_ctx['home_form'], pos_home_agg, 'left')}
      <div class="vs">VS</div>
      {_team_card(pos_away, pos_ctx['away_form'], pos_away_agg, 'right')}
    </div>
    <div class="pos-grid">
      {pos_card(pos_home, pos_away, 'guard', 'Guards')}
      {pos_card(pos_away, pos_home, 'guard', 'Guards')}
      {pos_card(pos_home, pos_away, 'forward', 'Forwards')}
      {pos_card(pos_away, pos_home, 'forward', 'Forwards')}
      {pos_card(pos_home, pos_away, 'center', 'Centers')}
      {pos_card(pos_away, pos_home, 'center', 'Centers')}
    </div>
    """
    p5 = sunday_payloads(pos_ctx, "sunday_02_positional_matchup",
                         "Where the matchup <span class='accent'>breaks.</span>",
                         f"{esc(pos_ctx['home_ts'].team.name)} vs {esc(pos_ctx['away_ts'].team.name)} · {esc(_game_date(pos_ctx['game'].date_played))} · Round {esc(pos_ctx['game'].round_title)}",
                         positional_chart,
                         "<div class='chart-note'>Position groups are Catch &amp; Stats scorer-position splits. Values are points per <b>team</b> possession, not individual possession efficiency.</div>")

    # 6. Recent form
    home_form = form_ctx["home_form"]
    away_form = form_ctx["away_form"]
    fh, fa = form_ctx["home_ts"], form_ctx["away_ts"]
    form_svg = _line_svg(home_form, away_form, fh.team.mark, fa.team.mark)
    form_chart = f"""
    <div class="form-legend"><span><i style="background:var(--primary)"></i>{esc(fh.team.name)}</span><span><i style="background:var(--highlight)"></i>{esc(fa.team.name)}</span></div>
    <div class="chart-fixed line">{form_svg}</div>
    <div class="form-summary">
      <div class="form-card"><div class="team-mark">{esc(fh.team.mark)}</div><div><div class="name">{esc(fh.team.name)}</div><div class="team-record">Last five · {len(home_form)} games</div></div><div class="value">{sum((r['ppp_diff'] or 0) for r in home_form)/len(home_form)*100:+.1f}<small> / 100</small></div></div>
      <div class="form-card"><div class="team-mark">{esc(fa.team.mark)}</div><div><div class="name">{esc(fa.team.name)}</div><div class="team-record">Last five · {len(away_form)} games</div></div><div class="value">{sum((r['ppp_diff'] or 0) for r in away_form)/len(away_form)*100:+.1f}<small> / 100</small></div></div>
    </div>
    {_form_read(home_form, away_form, fh.team.mark, fa.team.mark)}
    """
    p6 = sunday_payloads(form_ctx, "sunday_03_recent_form",
                         "Form is the <span class='accent'>tiebreaker.</span>",
                         f"{esc(fh.team.name)} vs {esc(fa.team.name)} · {esc(_game_date(form_ctx['game'].date_played))} · Round {esc(form_ctx['game'].round_title)}",
                         form_chart,
                         "<div class='chart-note'>Last five completed games. PPP differential = (offensive rating − defensive rating) / 100; zero is the league-neutral line.</div>")

    return [p1, p2, p3, p4, p5, p6], snapshot


def write_metadata(payloads, snapshot, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "generated_at": datetime.now(ZoneInfo("Europe/Athens")).isoformat(),
        "snapshot": {
            "id": snapshot.id if snapshot else None,
            "created_at": snapshot.created_at.isoformat() if snapshot else None,
            "season": snapshot.season_title if snapshot else None,
            "counts": snapshot.counts if snapshot else {},
            "quality": snapshot.quality if snapshot else {},
        },
        "prototypes": [{k: v for k, v in p.items() if k != "html"} for p in payloads],
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta
