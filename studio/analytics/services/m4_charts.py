"""Shared M4 visualization engine.

All renderers return HTML/SVG that can live inside the approved M2.2/M3 slide
frame. The engine is data-only: calculators provide serializable chart data.
"""
from __future__ import annotations

import html
import math

from analytics.services.prototypes_m21 import _domain, _svg_text, _ticks

PALETTE = {
    "primary": "var(--primary)",
    "highlight": "var(--highlight)",
    "secondary": "var(--secondary)",
    "text": "var(--text)",
    "muted": "var(--muted)",
    "grid": "var(--grid)",
}

M4_CSS = """
.m4-chart{width:100%;display:block}
.m4-chart svg{width:100%;height:auto;display:block}
.m4-note{font-size:17px;line-height:1.35;color:var(--muted);text-align:center;margin-top:7px}
.m4-band{display:flex;justify-content:space-between;gap:12px;border-top:1px solid var(--grid);border-bottom:1px solid var(--grid);padding:7px 0;margin-bottom:12px;color:var(--muted);font-size:16px;letter-spacing:.06em;text-transform:uppercase}
.m4-band b{color:var(--text)}
.m4-rank{display:flex;flex-direction:column;gap:5px}
.m4-rank-row{display:grid;grid-template-columns:200px minmax(0,1fr) 108px;gap:10px;align-items:center;min-height:25px}
.m4-rank-label{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m4-rank-track{height:17px;background:var(--grid);border-radius:999px;overflow:hidden;position:relative}
.m4-rank-fill{display:block;height:100%;background:var(--primary);border-radius:999px}
.m4-rank-row.highlight .m4-rank-fill{background:var(--highlight)}
.m4-rank-value{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:18px;text-align:right;white-space:nowrap}
.m4-rank-detail{grid-column:2 / span 2;color:var(--muted);font-size:11px;margin-top:-3px}
.m4-pair{display:flex;flex-direction:column;gap:4px}
.m4-pair-head{display:grid;grid-template-columns:172px 1fr 190px;gap:10px;color:var(--muted);font-size:12px;letter-spacing:.06em;text-transform:uppercase;padding-bottom:4px;border-bottom:1px solid var(--grid)}
.m4-pair-row{display:grid;grid-template-columns:172px 1fr 190px;gap:10px;align-items:center;min-height:26px}
.m4-pair-label{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m4-pair-track{position:relative;height:16px;background:var(--grid);border-radius:999px}
.m4-pair-line{position:absolute;top:7px;height:2px;background:var(--muted);opacity:.5}
.m4-pair-dot{position:absolute;top:3px;width:10px;height:10px;border-radius:50%;transform:translateX(-50%);border:2px solid var(--bg)}
.m4-pair-dot.left{background:var(--primary)} .m4-pair-dot.right{background:var(--highlight)}
.m4-pair-values{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:16px;text-align:right;white-space:nowrap}
.m4-pair-values b{color:var(--highlight)}
.m4-stacked{display:flex;flex-direction:column;gap:7px}
.m4-stacked-row{display:grid;grid-template-columns:150px 1fr;gap:10px;align-items:center;min-height:24px}
.m4-stacked-label{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m4-stacked-track{display:flex;height:20px;background:var(--grid);border-radius:999px;overflow:hidden}
.m4-stacked-seg{height:100%;display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:800;color:#071018;white-space:nowrap;overflow:hidden}
.m4-legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin-bottom:8px}
.m4-legend span{display:inline-flex;align-items:center;gap:5px}
.m4-legend i{display:inline-block;width:10px;height:10px;border-radius:3px}
.m4-sim{display:grid;grid-template-columns:270px 1fr;gap:18px;align-items:start}
.m4-sim-target{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:18px;border-top:4px solid var(--primary)}
.m4-sim-target .mark{font-family:Bahnschrift,sans-serif;font-size:35px;color:var(--primary);font-weight:800}
.m4-sim-target h3{font-family:Bahnschrift,sans-serif;font-size:29px;margin:8px 0 3px}
.m4-sim-target p{color:var(--muted);font-size:14px;margin:0 0 8px}
.m4-sim-stat{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--grid);padding-top:5px;margin-top:5px;font-size:13px;color:var(--muted)}
.m4-sim-stat b{color:var(--text)}
.m4-sim-list{display:flex;flex-direction:column;gap:7px}
.m4-sim-row{display:grid;grid-template-columns:28px 1fr 70px;gap:10px;align-items:center;background:var(--surface);border:1px solid var(--grid);border-radius:11px;padding:9px 11px}
.m4-sim-rank{font-family:Bahnschrift,sans-serif;color:var(--muted);font-size:18px}
.m4-sim-name{font-family:Bahnschrift,sans-serif;font-size:19px}
.m4-sim-shared{color:var(--muted);font-size:11px;line-height:1.3}
.m4-sim-score{font-family:Bahnschrift,sans-serif;font-size:19px;color:var(--highlight);text-align:right}
.m4-quiz-head{text-align:center;color:var(--muted);font-size:15px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:10px}
.m4-quiz-grid{display:grid;grid-template-columns:1fr 54px 1fr;gap:10px;align-items:stretch}
.m4-quiz-card{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:16px}
.m4-quiz-card.left{border-top:4px solid var(--primary)} .m4-quiz-card.right{border-top:4px solid var(--highlight)}
.m4-quiz-card h4{font-family:Bahnschrift,sans-serif;font-size:26px;margin:0 0 10px}
.m4-quiz-stat{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--grid);padding:8px 0;font-size:17px;color:var(--muted)}
.m4-quiz-stat b{color:var(--text);font-family:Bahnschrift,sans-serif;font-size:21px}
.m4-quiz-vs{display:flex;align-items:center;justify-content:center;color:var(--muted);font-weight:800}
.m4-reveal{margin-top:16px;background:var(--surface);border:1px solid var(--highlight);border-radius:12px;padding:14px 18px;font-size:22px;line-height:1.3;color:var(--text)}
.m4-reveal b{color:var(--highlight)}
.m4-clues{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:16px}
.m4-clue{background:var(--surface);border:1px solid var(--grid);border-radius:14px;padding:16px;min-height:150px}
.m4-clue .n{font-family:Bahnschrift,sans-serif;color:var(--highlight);font-size:28px;margin-bottom:8px}
.m4-clue p{font-size:19px;line-height:1.35;margin:0;color:var(--text)}
.m4-answer{background:var(--surface);border:1px solid var(--primary);border-radius:12px;padding:15px 18px;font-size:26px;color:var(--text)}
.m4-answer b{color:var(--primary)}
.m4-profile{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:20px;display:grid;grid-template-columns:1fr 1fr;gap:14px}
.m4-profile-head{grid-column:1 / -1;display:flex;align-items:center;gap:14px;border-bottom:1px solid var(--grid);padding-bottom:12px}
.m4-profile-mark{width:68px;height:68px;border-radius:14px;background:var(--primary);color:#071018;display:flex;align-items:center;justify-content:center;font-family:Bahnschrift,sans-serif;font-size:25px;font-weight:800}
.m4-profile-head h3{font-family:Bahnschrift,sans-serif;font-size:30px;margin:0}
.m4-profile-head p{color:var(--muted);font-size:14px;margin:2px 0 0}
.m4-profile-stat{background:var(--surface-2);border-radius:9px;padding:9px 11px}
.m4-profile-stat span{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.m4-profile-stat b{display:block;font-family:Bahnschrift,sans-serif;font-size:23px;margin-top:2px}
.m4-profile-bar{height:6px;background:var(--grid);border-radius:999px;overflow:hidden;margin-top:5px}
.m4-profile-bar i{display:block;height:100%;background:var(--highlight);border-radius:999px}
.m4-record{width:100%;border-collapse:collapse;font-size:15px}
.m4-record th{color:var(--muted);font-size:11px;letter-spacing:.07em;text-transform:uppercase;text-align:left;padding:7px 8px;border-bottom:1px solid var(--grid)}
.m4-record td{padding:8px;border-bottom:1px solid var(--grid);color:var(--text)}
.m4-record tr.highlight td{background:rgba(56,189,248,.09)}
.m4-record td:not(:first-child){text-align:right;font-family:Bahnschrift,sans-serif;font-size:17px}
.m4-record th:not(:first-child){text-align:right}
.m4-splits{display:flex;flex-direction:column;gap:11px}
.m4-split-group{background:var(--surface);border:1px solid var(--grid);border-radius:12px;padding:11px 13px}
.m4-split-group h3{font-family:Bahnschrift,sans-serif;font-size:19px;margin:0 0 7px}
.m4-split-row{display:grid;grid-template-columns:90px 1fr 78px;gap:9px;align-items:center;margin:5px 0}
.m4-split-label{color:var(--muted);font-size:12px}
.m4-split-track{height:12px;background:var(--grid);border-radius:999px;overflow:hidden}
.m4-split-track i{display:block;height:100%;border-radius:999px;background:var(--primary)}
.m4-split-row:nth-child(3) .m4-split-track i{background:var(--highlight)}
.m4-split-val{font-family:Bahnschrift,sans-serif;font-size:15px;text-align:right}
.m4-category{display:flex;flex-direction:column;gap:9px}
.m4-category-row{display:grid;grid-template-columns:170px 1fr 90px;gap:12px;align-items:center;background:var(--surface);border:1px solid var(--grid);border-radius:11px;padding:10px 13px}
.m4-category-label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.m4-category-name{font-family:Bahnschrift,sans-serif;font-size:20px}
.m4-category-name small{display:block;color:var(--muted);font-family:'Segoe UI',Arial,sans-serif;font-size:11px}
.m4-category-value{font-family:Bahnschrift,sans-serif;font-size:22px;color:var(--highlight);text-align:right}
.m4-small-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.m4-small-card{background:var(--surface);border:1px solid var(--grid);border-radius:9px;padding:8px 9px;min-height:92px}
.m4-small-card .team{font-family:Bahnschrift,sans-serif;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.m4-small-card .value{font-family:Bahnschrift,sans-serif;font-size:23px;color:var(--highlight);margin-top:4px}
.m4-small-card .label{color:var(--muted);font-size:9px;line-height:1.25;margin-top:2px}
.m4-small-card.highlight{border-color:var(--highlight)}
.m4-pair-large{min-height:600px;display:flex;flex-direction:column;justify-content:center;gap:14px;padding:8px 0}
.m4-pair-fixture{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:24px;letter-spacing:.06em;text-transform:uppercase;color:var(--text);border-left:4px solid var(--highlight);padding-left:12px;line-height:1.2}
.m4-pair-scale{display:flex;justify-content:space-between;gap:16px;color:var(--muted);font-size:18px;letter-spacing:.08em;text-transform:uppercase;border-bottom:1px solid var(--grid);padding-bottom:7px}
.m4-pair-scale span:nth-child(2){color:var(--text);font-weight:800}
.m4-pair-key{display:flex;gap:22px;flex-wrap:wrap;color:var(--muted);font-size:18px}
.m4-pair-key span{display:inline-flex;align-items:center;gap:7px}
.m4-pair-swatch{display:inline-block;width:14px;height:14px;border-radius:50%}
.m4-pair-swatch.left{background:var(--primary)} .m4-pair-swatch.right{background:var(--highlight)}
.m4-pair-cards{display:flex;flex-direction:column;gap:14px}
.m4-pair-card{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:18px 20px;min-height:190px;display:flex;flex-direction:column;justify-content:center;gap:12px}
.m4-pair-card-head{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:14px;align-items:center}
.m4-pair-mark{width:58px;height:58px;border-radius:13px;background:var(--primary);color:#071018;display:flex;align-items:center;justify-content:center;font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:21px;font-weight:800}
.m4-pair-card-name b{display:block;font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:30px;line-height:1.05}
.m4-pair-card-name small{display:block;color:var(--muted);font-size:18px;line-height:1.25;margin-top:3px}
.m4-pair-metrics{display:flex;gap:22px;align-items:flex-start}
.m4-pair-metrics div{display:flex;flex-direction:column;gap:3px;min-width:128px}
.m4-pair-metrics span{color:var(--muted);font-size:13px;letter-spacing:.06em;text-transform:uppercase;line-height:1.15;max-width:128px}
.m4-pair-metrics b{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:34px;line-height:1}
.m4-pair-metrics div:last-child b{color:var(--highlight)}
.m4-pair-track-large{position:relative;height:24px;background:var(--grid);border-radius:999px;overflow:visible}
.m4-pair-track-large .m4-pair-line{top:10px;height:4px}
.m4-pair-track-large .m4-pair-dot{top:5px;width:14px;height:14px;border-width:3px}
.m4-pair-track-labels{display:flex;justify-content:space-between;color:var(--muted);font-size:16px;letter-spacing:.04em}
.m4-reveal-hidden{cursor:pointer;display:block}
.m4-reveal-hidden summary{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:21px;letter-spacing:.04em;color:var(--highlight);list-style:none}
.m4-reveal-hidden summary::-webkit-details-marker{display:none}
.m4-reveal-hidden summary:before{content:"▶";display:inline-block;margin-right:8px;font-size:15px;transition:transform .15s ease}
.m4-reveal-hidden[open] summary:before{transform:rotate(90deg)}
.m4-reveal-hidden .m4-reveal-copy{display:none;margin-top:9px}
.m4-reveal-hidden[open] .m4-reveal-copy{display:block}
.m4-answer.m4-reveal-hidden{background:var(--surface);border-color:var(--primary)}
.m4-answer.m4-reveal-hidden summary{font-size:22px}
.m4-profile-pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;align-items:stretch}
.m4-profile-pair .m4-profile{grid-template-columns:1fr;gap:11px;padding:16px;min-height:520px}
.m4-profile-pair .m4-profile-head{grid-column:1;display:block;padding-bottom:10px}
.m4-profile-pair .m4-profile-mark{margin-bottom:9px}
.m4-profile-pair .m4-profile-head h3{font-size:27px;line-height:1.06}
.m4-profile-pair .m4-profile-head p{font-size:14px}
.m4-profile-pair .m4-profile-stat{padding:9px 10px}
.m4-profile-pair .m4-profile-stat b{font-size:21px}
.m4-stacked-large{min-height:400px;justify-content:center;gap:14px}
.m4-stacked-large .m4-stacked-row{grid-template-columns:190px 1fr;min-height:54px}
.m4-stacked-large .m4-stacked-label{font-size:25px}
.m4-stacked-large .m4-stacked-track{height:36px}
.m4-stacked-large .m4-stacked-seg{font-size:15px}
.m4-record-large{font-size:22px;margin-top:8px}
.m4-record-large th{font-size:14px;padding:14px 12px}
.m4-record-large td{padding:18px 12px;font-size:22px}
"""


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def fmt_value(value, kind: str = "dec1") -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if kind == "int":
        return f"{number:.0f}"
    if kind == "dec1":
        return f"{number:.1f}"
    if kind == "dec2":
        return f"{number:.2f}"
    if kind == "dec3":
        return f"{number:.3f}"
    if kind == "signed1":
        return f"{number:+.1f}"
    if kind == "signed2":
        return f"{number:+.2f}"
    if kind == "pct0":
        return f"{number * 100:.0f}%"
    if kind == "pct1":
        return f"{number * 100:.1f}%"
    if kind == "raw0":
        return f"{number:.0f}%"
    if kind == "raw1":
        return f"{number:.1f}%"
    if kind == "minutes":
        return f"{number:.1f}′"
    return f"{number:.1f}"


def _note(evidence: dict, data: dict) -> str:
    parts = []
    if data.get("note"):
        parts.append(str(data["note"]))
    for warning in (evidence.get("warnings") or [])[:1]:
        text = str(warning)
        if text and text not in parts:
            parts.append(text)
    if not parts:
        return ""
    return f'<div class="m4-note">{" | ".join(parts)}</div>'

def render_chart(chart_type: str, data: dict, evidence: dict) -> str:
    renderer = RENDERER_MAP.get(chart_type)
    if renderer is None:
        raise ValueError(f"Unsupported visualization type: {chart_type}")
    body = renderer(data, evidence)
    return f'<div class="m4-chart">{body}</div>{_note(evidence, data)}'


def _scatter(data: dict, evidence: dict) -> str:
    points = [point for point in data.get("points", []) if point.get("x") is not None and point.get("y") is not None]
    if not points:
        return '<div class="m4-note">No qualifying points for this view.</div>'
    W, H = 952, 560
    left, right, top, bottom = 112, 38, 34, 96
    plot_w, plot_h = W - left - right, H - top - bottom
    xlo, xhi = _domain([point["x"] for point in points])
    ylo, yhi = _domain([point["y"] for point in points])
    x_kind = data.get("x_fmt", "dec1")
    y_kind = data.get("y_fmt", "dec1")

    def sx(value): return left + (value - xlo) / (xhi - xlo) * plot_w
    def sy(value): return top + plot_h - (value - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(data.get("x_label", ""))} versus {esc(data.get("y_label", ""))}">']
    for tick in _ticks(xlo, xhi, 4):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(x, H - 55, fmt_value(tick, x_kind), size=20, fill="var(--muted)", anchor="middle"))
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 16, y + 7, fmt_value(tick, y_kind), size=20, fill="var(--muted)", anchor="end"))
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="var(--muted)" stroke-width="2"/>')
    if data.get("diagonal"):
        x0, x1 = max(xlo, ylo), min(xhi, yhi)
        if x1 > x0:
            parts.append(f'<line x1="{sx(x0):.1f}" y1="{sy(x0):.1f}" x2="{sx(x1):.1f}" y2="{sy(x1):.1f}" stroke="var(--text)" stroke-width="2" stroke-dasharray="8 8" opacity=".45"/>')
    for line in data.get("reference_lines", []):
        value = line.get("value")
        axis = line.get("axis", "y")
        if value is None:
            continue
        if axis == "y" and ylo < value < yhi:
            y = sy(value)
            parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="var(--highlight)" stroke-width="2" stroke-dasharray="7 7" opacity=".8"/>')
        elif axis == "x" and xlo < value < xhi:
            x = sx(value)
            parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="var(--highlight)" stroke-width="2" stroke-dasharray="7 7" opacity=".8"/>')
    max_points = len(points)
    radius = 8 if max_points <= 30 else 5
    for point in points:
        x, y = sx(point["x"]), sy(point["y"])
        highlight = point.get("highlight")
        color = point.get("color") or ("var(--highlight)" if highlight else "var(--primary)")
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius + (5 if highlight else 0)}" fill="{color}" '
            f'opacity="{1 if highlight else .48}" stroke="{"var(--text)" if highlight else "none"}" stroke-width="2"/>'
        )
    for point in points:
        if not point.get("label"):
            continue
        x, y = sx(point["x"]), sy(point["y"])
        text = point["label"]
        lx, ly, anchor = x + 18, y - 16, "start"
        if x > left + plot_w - 260:
            lx, anchor = x - 18, "end"
        if ly < top + 28:
            ly = y + 38
        parts.append(_svg_text(lx, ly, text, size=23, fill="var(--text)", anchor=anchor, weight=800, stroke="var(--bg)"))
    for label in data.get("quadrant_labels", []):
        x = left + (24 if label.get("side") == "left" else plot_w - 24)
        y = top + (28 if label.get("corner") == "top" else plot_h - 18)
        parts.append(_svg_text(x, y, label.get("text", ""), size=18, fill="var(--muted)", anchor="start" if label.get("side") == "left" else "end", weight=700))
    parts.append(_svg_text(left + plot_w / 2, H - 18, data.get("x_label", ""), size=22, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(
        f'<g transform="translate(30 {top + plot_h / 2}) rotate(-90)">'
        + _svg_text(0, 0, data.get("y_label", ""), size=22, fill="var(--muted)", anchor="middle", weight=700)
        + '</g>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _ranked_bar(data: dict, evidence: dict) -> str:
    rows = data.get("rows", [])
    if not rows:
        return '<div class="m4-note">No qualifying entities for this view.</div>'
    kind = data.get("fmt", "dec1")
    values = [abs(row.get("value") or 0) for row in rows]
    max_value = max(values) if values else 1
    diverging = bool(data.get("diverging")) or any((row.get("value") or 0) < 0 for row in rows)
    output = ['<div class="m4-rank">']
    for row in rows:
        value = row.get("value")
        width = min(100, abs(value or 0) / max_value * 100) if max_value else 0
        if diverging:
            fill = (
                f'<span class="m4-rank-fill" style="position:absolute;left:50%;width:{width / 2:.1f}%;'
                f'transform:{"translateX(-100%)" if (value or 0) < 0 else "none"}"></span>'
            )
        else:
            fill = f'<span class="m4-rank-fill" style="width:{width:.1f}%"></span>'
        detail = f'<div class="m4-rank-detail">{esc(row.get("detail"))}</div>' if row.get("detail") else ""
        output.append(
            f'<div class="m4-rank-row {"highlight" if row.get("highlight") else ""}">'
            f'<div class="m4-rank-label">{esc(row.get("label"))}</div>'
            f'<div class="m4-rank-track">{fill}</div>'
            f'<div class="m4-rank-value">{esc(fmt_value(value, kind))}</div>'
            f'{detail}</div>'
        )
    output.append("</div>")
    return "".join(output)


def _paired_bar(data: dict, evidence: dict) -> str:
    rows = [
        row for row in data.get("rows", [])
        if row.get("left") is not None and row.get("right") is not None
    ]
    if not rows:
        return '<div class="m4-note">No qualifying pairs for this view.</div>'
    kind = data.get("fmt", "dec3")
    maximum = max(
        [abs(row.get("left") or 0) for row in rows]
        + [abs(row.get("right") or 0) for row in rows]
        + [0.0001]
    ) * 1.05
    large = bool(data.get("large")) or (len(rows) <= 3 and all(row.get("mark") for row in rows))
    if large:
        cards = []
        for row in rows:
            left, right = row["left"], row["right"]
            lp = max(0, min(100, left / maximum * 100))
            rp = max(0, min(100, right / maximum * 100))
            low, high = min(lp, rp), max(lp, rp)
            cards.append(f"""
            <article class="m4-pair-card">
              <div class="m4-pair-card-head">
                <span class="m4-pair-mark">{esc(row.get("mark"))}</span>
                <div class="m4-pair-card-name"><b>{esc(row.get("label"))}</b><small>{esc(row.get("meta"))}</small></div>
                <div class="m4-pair-metrics">
                  <div><span>{esc(data.get("left_label", "OWN OFFENSE"))}</span><b>{esc(fmt_value(left, kind))}</b></div>
                  <div><span>{esc(data.get("right_label", "OPPONENT ALLOWS"))}</span><b>{esc(fmt_value(right, kind))}</b></div>
                </div>
              </div>
              <div class="m4-pair-track-large">
                <span class="m4-pair-line" style="left:{low:.1f}%;width:{max(0, high - low):.1f}%"></span>
                <span class="m4-pair-dot left" style="left:{lp:.1f}%"></span>
                <span class="m4-pair-dot right" style="left:{rp:.1f}%"></span>
              </div>
              <div class="m4-pair-track-labels"><span>0</span><span>{esc(fmt_value(maximum, kind))}</span></div>
            </article>""")
        fixture = f'<div class="m4-pair-fixture">{esc(data.get("fixture"))}</div>' if data.get("fixture") else ""
        return f"""
        <div class="m4-pair m4-pair-large">
          {fixture}
          <div class="m4-pair-scale"><span>0</span><span>{esc(data.get("scale_label", "SHARED SCALE"))}</span><span>{esc(fmt_value(maximum, kind))}</span></div>
          <div class="m4-pair-key"><span><i class="m4-pair-swatch left"></i>{esc(data.get("left_label", "OWN OFFENSE"))}</span><span><i class="m4-pair-swatch right"></i>{esc(data.get("right_label", "OPPONENT ALLOWS"))}</span></div>
          <div class="m4-pair-cards">{''.join(cards)}</div>
        </div>"""
    output = [
        '<div class="m4-pair">',
        f'<div class="m4-pair-head"><span>{esc(data.get("entity_label", "TEAM"))}</span><span>{esc(data.get("scale_label", "COMPARISON"))}</span><span>{esc(data.get("left_label", "A"))} / {esc(data.get("right_label", "B"))}</span></div>',
    ]
    for row in rows:
        left = row["left"]
        right = row["right"]
        lp = min(100, abs(left) / maximum * 100)
        rp = min(100, abs(right) / maximum * 100)
        low, high = min(lp, rp), max(lp, rp)
        output.append(
            f'<div class="m4-pair-row {"highlight" if row.get("highlight") else ""}">'
            f'<div class="m4-pair-label">{esc(row.get("label"))}</div>'
            f'<div class="m4-pair-track"><span class="m4-pair-line" style="left:{low:.1f}%;width:{max(0, high - low):.1f}%"></span>'
            f'<span class="m4-pair-dot left" style="left:{lp:.1f}%"></span>'
            f'<span class="m4-pair-dot right" style="left:{rp:.1f}%"></span></div>'
            f'<div class="m4-pair-values">{esc(fmt_value(left, kind))} <b>{esc(fmt_value(right, kind))}</b></div>'
            f'</div>'
        )
    output.append("</div>")
    return "".join(output)


def _stacked_share(data: dict, evidence: dict) -> str:
    rows = data.get("rows", [])
    segments = data.get("segments", [])
    if not rows or not segments:
        return '<div class="m4-note">No qualifying share data for this view.</div>'
    legend = "".join(
        f'<span><i style="background:{esc(seg.get("color", PALETTE["primary"]))}"></i>{esc(seg.get("label"))}</span>'
        for seg in segments
    )
    large = len(rows) <= 3
    output = [f'<div class="m4-legend">{legend}</div><div class="m4-stacked {"m4-stacked-large" if large else ""}">']
    for row in rows:
        values = row.get("values", {})
        total = sum((values.get(seg["key"]) or 0) for seg in segments) or 1
        cells = []
        for seg in segments:
            value = values.get(seg["key"]) or 0
            share = value / total
            label = f"{share * 100:.0f}%" if share >= 0.12 else ""
            cells.append(
                f'<span class="m4-stacked-seg" style="width:{share * 100:.2f}%;background:{esc(seg.get("color", PALETTE["primary"]))}">{label}</span>'
            )
        output.append(
            f'<div class="m4-stacked-row {"highlight" if row.get("highlight") else ""}">'
            f'<div class="m4-stacked-label">{esc(row.get("label"))}</div>'
            f'<div class="m4-stacked-track">{"".join(cells)}</div></div>'
        )
    output.append("</div>")
    return "".join(output)


def _line_series(data: dict, evidence: dict) -> str:
    series = [item for item in data.get("series", []) if item.get("points")]
    x_labels = data.get("x_labels") or []
    if not series or not x_labels:
        return '<div class="m4-note">No qualifying series for this view.</div>'
    W, H = 952, 500
    left, right, top, bottom = 100, 58, 34, 96
    plot_w, plot_h = W - left - right, H - top - bottom
    all_values = [value for item in series for value in item["points"] if value is not None]
    ylo, yhi = _domain(all_values, 0.18)
    kind = data.get("fmt", "dec2")

    def sx(index): return left + (index / max(1, len(x_labels) - 1)) * plot_w
    def sy(value): return top + plot_h - (value - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(data.get("y_label", ""))}">']
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 16, y + 7, fmt_value(tick, kind), size=19, fill="var(--muted)", anchor="end"))
    label_step = max(1, int(data.get("x_label_step", 1) or 1))
    label_indices = list(range(0, len(x_labels), label_step))
    if len(x_labels) > 1 and label_indices and label_indices[-1] != len(x_labels) - 1:
        if len(x_labels) - 1 - label_indices[-1] < label_step:
            label_indices.pop()
        label_indices.append(len(x_labels) - 1)
    for index, label in enumerate(x_labels):
        x = sx(index)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="var(--grid)" stroke-width="1" opacity=".55"/>')
        if index in label_indices:
            anchor = "middle"
            if len(x_labels) > 1 and index == 0:
                anchor = "start"
            elif len(x_labels) > 1 and index == len(x_labels) - 1:
                anchor = "end"
            parts.append(_svg_text(x, H - 56, label, size=19, fill="var(--muted)", anchor=anchor, weight=700))
    for ref in data.get("references", []):
        value = ref.get("value")
        if value is None or not (ylo < value < yhi):
            continue
        y = sy(value)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="{esc(ref.get("color", "var(--muted)"))}" stroke-width="2" stroke-dasharray="7 7" opacity=".8"/>')
        if ref.get("label"):
            parts.append(_svg_text(left + 8, y - 8, ref["label"], size=18, fill=ref.get("color", "var(--muted)"), weight=700, stroke="var(--bg)"))
    for item in series:
        color = item.get("color", PALETTE["primary"])
        points = [(sx(index), sy(value)) for index, value in enumerate(item["points"]) if value is not None]
        if not points:
            continue
        path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
        parts.append(f'<path d="{path}" fill="none" stroke="{esc(color)}" stroke-width="{7 if item.get("highlight") else 4}" stroke-linecap="round" stroke-linejoin="round" opacity="{1 if item.get("highlight", True) else .6}"/>')
        for x, y in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{6 if item.get("highlight") else 4}" fill="{esc(color)}" stroke="var(--bg)" stroke-width="3"/>')
        if item.get("label") and points and not data.get("legend"):
            x, y = points[-1]
            anchor = "end" if x > left + plot_w - 90 else "start"
            lx = x - 12 if anchor == "end" else x + 12
            parts.append(_svg_text(lx, y - 14, item["label"], size=20, fill=esc(color), anchor=anchor, weight=800, stroke="var(--bg)"))
    parts.append(_svg_text(left + plot_w / 2, H - 18, data.get("x_label", ""), size=21, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(f'<g transform="translate(26 {top + plot_h / 2}) rotate(-90)">' + _svg_text(0, 0, data.get("y_label", ""), size=20, fill="var(--muted)", anchor="middle", weight=700) + '</g>')
    parts.append("</svg>")
    legend = ""
    if data.get("legend"):
        legend = '<div class="m4-legend">' + "".join(
            f'<span><i style="background:{esc(item.get("color", PALETTE["primary"]))}"></i>{esc(item.get("label"))}</span>'
            for item in series
        ) + "</div>"
    return legend + "".join(parts)


def _slope(data: dict, evidence: dict) -> str:
    rows = [row for row in data.get("rows", []) if row.get("before") is not None and row.get("after") is not None]
    if not rows:
        return '<div class="m4-note">No comparable two-period data for this view.</div>'
    W, H = 952, 520
    left, right, top, bottom = 230, 170, 44, 50
    plot_w, plot_h = W - left - right, H - top - bottom
    values = [row["before"] for row in rows] + [row["after"] for row in rows]
    ylo, yhi = _domain(values, 0.15)
    kind = data.get("fmt", "dec1")

    def x_before(): return left
    def x_after(): return left + plot_w
    def sy(value): return top + plot_h - (value - ylo) / (yhi - ylo) * plot_h

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(data.get("before_label", "before"))} versus {esc(data.get("after_label", "after"))}">']
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{x_before()}" y1="{y:.1f}" x2="{x_after()}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1" opacity=".55"/>')
        parts.append(_svg_text(left - 18, y + 7, fmt_value(tick, kind), size=18, fill="var(--muted)", anchor="end"))
    parts.append(_svg_text(x_before(), 22, data.get("before_label", "BEFORE"), size=20, fill="var(--muted)", anchor="middle", weight=800))
    parts.append(_svg_text(x_after(), 22, data.get("after_label", "AFTER"), size=20, fill="var(--muted)", anchor="middle", weight=800))
    label_all = bool(data.get("label_all"))
    for row in rows:
        y1, y2 = sy(row["before"]), sy(row["after"])
        highlight = row.get("highlight")
        color = row.get("color") or (PALETTE["highlight"] if highlight else PALETTE["primary"])
        width = 4 if label_all else (6 if highlight else 2.5)
        opacity = 1 if (highlight or label_all) else .55
        parts.append(f'<line x1="{x_before()}" y1="{y1:.1f}" x2="{x_after()}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}" opacity="{opacity}"/>')
        parts.append(f'<circle cx="{x_before()}" cy="{y1:.1f}" r="{6 if highlight else 4}" fill="{color}" stroke="var(--bg)" stroke-width="2"/>')
        parts.append(f'<circle cx="{x_after()}" cy="{y2:.1f}" r="{6 if highlight else 4}" fill="{color}" stroke="var(--bg)" stroke-width="2"/>')
        if label_all:
            parts.append(_svg_text(x_before() - 12, y1 + 6, row.get("short_label") or row.get("label"), size=17, fill=color, anchor="end", weight=800, stroke="var(--bg)"))
            parts.append(_svg_text(x_after() + 12, y2 + 6, fmt_value(row["after"], kind), size=19, fill=color, anchor="start", weight=800, stroke="var(--bg)"))
        elif highlight:
            parts.append(_svg_text(x_before() - 12, y1 + 6, f'{row.get("label")} {fmt_value(row["before"], kind)}', size=19, fill="var(--text)", anchor="end", weight=700, stroke="var(--bg)"))
            parts.append(_svg_text(x_after() + 12, y2 + 6, f'{fmt_value(row["after"], kind)}', size=20, fill="var(--highlight)", anchor="start", weight=800, stroke="var(--bg)"))
    parts.append(f'<line x1="{x_before()}" y1="{top}" x2="{x_before()}" y2="{top + plot_h}" stroke="var(--grid)" stroke-width="1"/>')
    parts.append(f'<line x1="{x_after()}" y1="{top}" x2="{x_after()}" y2="{top + plot_h}" stroke="var(--grid)" stroke-width="1"/>')
    parts.append("</svg>")
    return "".join(parts)


def _radar(data: dict, evidence: dict) -> str:
    axes = data.get("axes", [])
    profiles = data.get("profiles", [])
    if not axes or not profiles:
        return '<div class="m4-note">No profile data for this view.</div>'
    W, H = 952, 510
    cx, cy, radius = W / 2, 250, 175
    count = len(axes)

    def point(index, value):
        angle = -math.pi / 2 + 2 * math.pi * index / count
        fraction = max(0, min(100, value)) / 100
        return cx + math.cos(angle) * radius * fraction, cy + math.sin(angle) * radius * fraction

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="percentile profile">']
    for ring in (25, 50, 75, 100):
        pts = " ".join(f"{point(index, ring)[0]:.1f},{point(index, ring)[1]:.1f}" for index in range(count))
        parts.append(f'<polygon points="{pts}" fill="none" stroke="var(--grid)" stroke-width="1"/>')
    for index, axis in enumerate(axes):
        x, y = point(index, 100)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        lx, ly = point(index, 118)
        anchor = "middle"
        if lx > cx + 10:
            anchor = "start"
        elif lx < cx - 10:
            anchor = "end"
        parts.append(_svg_text(lx, ly, axis, size=18, fill="var(--muted)", anchor=anchor, weight=700))
    for profile in profiles:
        values = profile.get("values", [])
        pts = " ".join(
            f"{point(index, values[index])[0]:.1f},{point(index, values[index])[1]:.1f}"
            for index in range(min(count, len(values)))
        )
        color = profile.get("color", PALETTE["primary"])
        parts.append(f'<polygon points="{pts}" fill="{esc(color)}" fill-opacity=".14" stroke="{esc(color)}" stroke-width="4"/>')
        for index in range(min(count, len(values))):
            x, y = point(index, values[index])
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{esc(color)}" stroke="var(--bg)" stroke-width="2"/>')
    if len(profiles) >= 2:
        parts.append(_svg_text(44, 30, profiles[0].get("label", ""), size=20, fill=profiles[0].get("color", "var(--primary)"), weight=800))
        parts.append(_svg_text(44, 54, profiles[1].get("label", ""), size=20, fill=profiles[1].get("color", "var(--highlight)"), weight=800))
    parts.append("</svg>")
    return "".join(parts)


def _similarity(data: dict, evidence: dict) -> str:
    target = data.get("target") or {}
    matches = data.get("matches", [])
    stats = "".join(
        f'<div class="m4-sim-stat"><span>{esc(item.get("label"))}</span><b>{esc(item.get("value"))}</b></div>'
        for item in target.get("stats", [])
    )
    rows = []
    for index, match in enumerate(matches, start=1):
        shared = " · ".join(f"{esc(item.get('label'))} {esc(item.get('value'))}" for item in match.get("shared", []))
        rows.append(
            f'<div class="m4-sim-row"><div class="m4-sim-rank">{index:02d}</div><div>'
            f'<div class="m4-sim-name">{esc(match.get("name"))}</div><div class="m4-sim-shared">{shared}</div></div>'
            f'<div class="m4-sim-score">{esc(match.get("score"))}</div></div>'
        )
    return f"""
    <div class="m4-sim">
      <div class="m4-sim-target">
        <div class="mark">{esc(target.get("mark"))}</div>
        <h3>{esc(target.get("name"))}</h3>
        <p>{esc(target.get("subtitle"))}</p>
        {stats}
      </div>
      <div class="m4-sim-list">{''.join(rows)}</div>
    </div>"""


def _answer_block(answer: str, reveal: bool, css: str = "m4-reveal") -> str:
    if not answer:
        return ""
    if reveal:
        return f'<div class="{css}">{answer}</div>'
    return (
        f'<details class="{css} m4-reveal-hidden">'
        f'<summary>Reveal answer</summary><div class="m4-reveal-copy">{answer}</div>'
        f'</details>'
    )


def _quiz_reveal(data: dict, evidence: dict) -> str:
    def card(side, payload):
        stats = "".join(
            f'<div class="m4-quiz-stat"><span>{esc(item.get("label"))}</span><b>{esc(item.get("value"))}</b></div>'
            for item in payload.get("stats", [])
        )
        return f'<div class="m4-quiz-card {side}"><h4>{esc(payload.get("label"))}</h4>{stats}</div>'
    reveal = bool(data.get("reveal"))
    return f"""
    <div class="m4-quiz-head">Same stage. Two different statistical fingerprints.</div>
    <div class="m4-quiz-grid">{card("left", data.get("left", {}))}<div class="m4-quiz-vs">VS</div>{card("right", data.get("right", {}))}</div>
    {_answer_block(data.get("answer", ""), reveal)}"""


def _clue_reveal(data: dict, evidence: dict) -> str:
    clues = "".join(
        f'<div class="m4-clue"><div class="n">{index:02d}</div><p>{esc(clue)}</p></div>'
        for index, clue in enumerate(data.get("clues", []), start=1)
    )
    return f'<div class="m4-clues">{clues}</div>{_answer_block(data.get("answer", ""), bool(data.get("reveal")), "m4-answer")}'


def _profile_markup(data: dict) -> str:
    stats = "".join(
        f'<div class="m4-profile-stat"><span>{esc(item.get("label"))}</span><b>{esc(item.get("value"))}</b>'
        f'<div class="m4-profile-bar"><i style="width:{max(0, min(100, item.get("percentile", 50))):.1f}%"></i></div></div>'
        for item in data.get("stats", [])
    )
    return f"""
    <div class="m4-profile">
      <div class="m4-profile-head"><div class="m4-profile-mark">{esc(data.get("mark"))}</div><div><h3>{esc(data.get("name"))}</h3><p>{esc(data.get("subtitle"))}</p></div></div>
      {stats}
    </div>"""


def _profile_card(data: dict, evidence: dict) -> str:
    profiles = data.get("profiles")
    if profiles:
        return f'<div class="m4-profile-pair">{"".join(_profile_markup(profile) for profile in profiles)}</div>'
    return _profile_markup(data)


def _histogram(data: dict, evidence: dict) -> str:
    bins = data.get("bins", [])
    if not bins:
        return '<div class="m4-note">No distribution data for this view.</div>'
    W, H = 952, 470
    left, right, top, bottom = 100, 36, 34, 92
    plot_w, plot_h = W - left - right, H - top - bottom
    maximum = max((item.get("count") or 0) for item in bins) or 1
    width = plot_w / len(bins)
    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMin meet" role="img" aria-label="{esc(data.get("x_label", ""))} distribution">']
    for tick in _ticks(0, maximum, 4):
        y = top + plot_h - tick / maximum * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 16, y + 7, f"{tick:.0f}", size=19, fill="var(--muted)", anchor="end"))
    for index, item in enumerate(bins):
        x = left + index * width
        count = item.get("count") or 0
        height = count / maximum * plot_h
        color = item.get("color") or ("var(--highlight)" if item.get("highlight") else "var(--primary)")
        parts.append(f'<rect x="{x + 4:.1f}" y="{top + plot_h - height:.1f}" width="{width - 8:.1f}" height="{height:.1f}" rx="6" fill="{esc(color)}" opacity="{1 if item.get("highlight") else .75}"/>')
        parts.append(_svg_text(x + width / 2, H - 56, item.get("label", ""), size=18, fill="var(--muted)", anchor="middle"))
    parts.append(_svg_text(left + plot_w / 2, H - 18, data.get("x_label", ""), size=21, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(f'<g transform="translate(26 {top + plot_h / 2}) rotate(-90)">' + _svg_text(0, 0, data.get("y_label", "PLAYERS"), size=20, fill="var(--muted)", anchor="middle", weight=700) + '</g>')
    parts.append("</svg>")
    return "".join(parts)


def _range_bar(data: dict, evidence: dict) -> str:
    rows = data.get("rows", [])
    if not rows:
        return '<div class="m4-note">No game-level range data for this view.</div>'
    kind = data.get("fmt", "signed1")
    lows = [row.get("low") or 0 for row in rows]
    highs = [row.get("high") or 0 for row in rows]
    minimum, maximum = min(lows + [0]), max(highs + [0])
    span = maximum - minimum or 1
    output = ['<div class="m4-rank">']
    for row in rows:
        low, high, mean = row.get("low") or 0, row.get("high") or 0, row.get("mean") or 0
        left_pct = (low - minimum) / span * 100
        width_pct = max(2, (high - low) / span * 100)
        mean_pct = (mean - minimum) / span * 100
        output.append(
            f'<div class="m4-rank-row {"highlight" if row.get("highlight") else ""}" style="grid-template-columns:172px 1fr 108px">'
            f'<div class="m4-rank-label">{esc(row.get("label"))}</div>'
            f'<div class="m4-pair-track" style="height:20px">'
            f'<span class="m4-pair-line" style="left:{left_pct:.1f}%;width:{width_pct:.1f}%;top:9px;height:3px;background:var(--muted);opacity:.5"></span>'
            f'<span class="m4-pair-dot left" style="left:{mean_pct:.1f}%;top:5px;background:var(--highlight);width:12px;height:12px"></span>'
            f'</div><div class="m4-rank-value">{esc(fmt_value(mean, kind))}</div></div>'
        )
    output.append("</div>")
    return "".join(output)


def _quadrant(data: dict, evidence: dict) -> str:
    return _scatter(data, evidence)


def _record_table(data: dict, evidence: dict) -> str:
    columns = data.get("columns", [])
    rows = data.get("rows", [])
    if not columns:
        return '<div class="m4-note">No record columns are available for this view.</div>'
    head = "".join(f"<th>{esc(column)}</th>" for column in columns)
    body = []
    for row in rows:
        cells = "".join(f"<td>{esc(cell)}</td>" for cell in row.get("cells", []))
        body.append(f'<tr class="{"highlight" if row.get("highlight") else ""}">{cells}</tr>')
    if not rows:
        body.append(
            f'<tr class="m4-record-empty"><td>No qualifying record under the current floors</td>'
            f'{"".join("<td>—</td>" for _ in columns[1:])}</tr>'
        )
    large_class = ' m4-record-large' if len(rows) <= 5 else ''
    return f'<table class="m4-record{large_class}"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def _split_bars(data: dict, evidence: dict) -> str:
    groups = data.get("groups", [])
    if not groups:
        return '<div class="m4-note">No split data for this view.</div>'
    kind = data.get("fmt", "signed1")
    maximum = max([abs(bar.get("value") or 0) for group in groups for bar in group.get("bars", [])] + [1])
    output = ['<div class="m4-splits">']
    for group in groups:
        bars = []
        for bar in group.get("bars", []):
            width = min(100, abs(bar.get("value") or 0) / maximum * 100)
            bars.append(
                f'<div class="m4-split-row"><div class="m4-split-label">{esc(bar.get("label"))}</div>'
                f'<div class="m4-split-track"><i style="width:{width:.1f}%"></i></div>'
                f'<div class="m4-split-val">{esc(fmt_value(bar.get("value"), kind))}</div></div>'
            )
        output.append(f'<div class="m4-split-group"><h3>{esc(group.get("label"))}</h3>{"".join(bars)}</div>')
    output.append("</div>")
    return "".join(output)


def _timeline(data: dict, evidence: dict) -> str:
    band = data.get("band")
    band_html = ""
    if band:
        band_html = f'<div class="m4-band"><span>{esc(band.get("left"))}</span><b>{esc(band.get("middle"))}</b><span>{esc(band.get("right"))}</span></div>'
    return band_html + _line_series(data, evidence)


def _category_combo(data: dict, evidence: dict) -> str:
    rows = []
    for item in data.get("categories", []):
        rows.append(
            f'<div class="m4-category-row"><div class="m4-category-label">{esc(item.get("label"))}</div>'
            f'<div class="m4-category-name">{esc(item.get("winner"))}<small>{esc(item.get("team"))}</small></div>'
            f'<div class="m4-category-value">{esc(item.get("value"))}</div></div>'
        )
    return f'<div class="m4-category">{"".join(rows)}</div>'


def _small_multiple(data: dict, evidence: dict) -> str:
    cards = []
    for item in data.get("cards", []):
        cards.append(
            f'<div class="m4-small-card {"highlight" if item.get("highlight") else ""}">'
            f'<div class="team">{esc(item.get("team"))}</div>'
            f'<div class="value">{esc(item.get("value"))}</div>'
            f'<div class="label">{esc(item.get("label"))}</div></div>'
        )
    return f'<div class="m4-small-grid">{"".join(cards)}</div>'

RENDERER_MAP = {
    "scatter": _scatter,
    "ranked_bar": _ranked_bar,
    "paired_bar": _paired_bar,
    "stacked_share": _stacked_share,
    "line_series": _line_series,
    "slope": _slope,
    "radar": _radar,
    "similarity": _similarity,
    "quiz_reveal": _quiz_reveal,
    "clue_reveal": _clue_reveal,
    "profile_card": _profile_card,
    "histogram": _histogram,
    "range_bar": _range_bar,
    "quadrant": _quadrant,
    "record_table": _record_table,
    "rolling_lines": _line_series,
    "split_bars": _split_bars,
    "timeline": _timeline,
    "category_combo": _category_combo,
    "small_multiple": _small_multiple,
}

# Registry families that are a deliberate treatment of another primitive rather
# than an independent renderer. The chart audit reports them separately.
ALTERNATE_FAMILIES = {
    "rolling_lines": "line_series",
    "quadrant": "scatter",
    "timeline": "line_series",
}

UNIQUE_RENDERERS = sorted({renderer.__name__ for renderer in RENDERER_MAP.values()})
BASE_PRIMITIVES = {
    family: ALTERNATE_FAMILIES.get(family, family)
    for family in RENDERER_MAP
}
