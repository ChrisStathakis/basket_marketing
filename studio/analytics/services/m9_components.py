"""M9 native animation component library.

Every component is SVG/HTML whose geometry is derived from frozen evidence
values. Motion is applied by the deterministic JS runtime in ``m9_engine`` from
explicit time windows; this module never invents intermediate observations.
"""
from __future__ import annotations

import html
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean

VIEW_W = 868
VIEW_H = 700
COLOR_TOKENS = {
    "primary": "var(--m9-primary)",
    "highlight": "var(--m9-highlight)",
    "secondary": "var(--m9-secondary)",
    "text": "var(--m9-text)",
    "muted": "var(--m9-muted)",
    "grid": "var(--m9-grid)",
    "bg": "var(--m9-bg)",
    "surface": "var(--m9-surface)",
}


class M9ComponentError(ValueError):
    pass


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def color_var(token: str) -> str:
    return COLOR_TOKENS.get(str(token), str(token))


def fmt_num(value, decimals: int = 1, signed: bool = False) -> str:
    if value is None:
        return "\u2014"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(number) < 0.5 * 10 ** (-decimals):
        number = 0.0
    quantum = Decimal(1).scaleb(-decimals)
    rounded = Decimal(str(number)).quantize(quantum, rounding=ROUND_HALF_UP)
    text = f"{rounded:.{decimals}f}"
    if signed and rounded > 0:
        return "+" + text
    return text


def scale(value: float, dmin: float, dmax: float, rmin: float, rmax: float) -> float:
    if dmax == dmin:
        return (rmin + rmax) / 2
    return rmin + (float(value) - dmin) / (dmax - dmin) * (rmax - rmin)


def count_attrs(final, decimals: int, start: float, dur: float, *, signed: bool = False, prefix: str = "", suffix: str = "") -> str:
    exact = fmt_num(final, decimals, signed)
    return (
        f'data-anim="count" data-start="{start:.2f}" data-dur="{dur:.2f}" '
        f'data-from="0" data-final="{final}" data-decimals="{decimals}" '
        f'data-signed="{1 if signed else 0}" data-prefix="{esc(prefix)}" data-suffix="{esc(suffix)}" '
        f'data-final-text="{esc(exact)}"'
    )


def bar_h_attrs(x0: float, x1: float, y: float, h: float, start: float, dur: float) -> str:
    return (
        f'data-anim="bar-h" data-start="{start:.2f}" data-dur="{dur:.2f}" '
        f'data-x0="{x0:.2f}" data-x1="{x1:.2f}" data-y="{y:.2f}" data-h="{h:.2f}"'
    )


def bar_v_attrs(x: float, w: float, y0: float, y1: float, start: float, dur: float) -> str:
    return (
        f'data-anim="bar-v" data-start="{start:.2f}" data-dur="{dur:.2f}" '
        f'data-x="{x:.2f}" data-w="{w:.2f}" data-y0="{y0:.2f}" data-y1="{y1:.2f}"'
    )


def fade_attrs(start: float, dur: float, kind: str = "fade") -> str:
    return f'data-anim="{kind}" data-start="{start:.2f}" data-dur="{dur:.2f}"'


def svg_text(x: float, y: float, text, *, size: float = 28, fill: str = "var(--m9-text)",
             weight: int = 600, anchor: str = "start", cls: str = "", attrs: str = "") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}" class="{esc(cls)}" {attrs}>{esc(text)}</text>'
    )


def svg_open(width: int = VIEW_W, height: int = VIEW_H, extra: str = "") -> str:
    return (
        f'<svg class="m9-chart-svg" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" {extra}>'
    )


def _attrs(**items) -> str:
    out = []
    for key, value in items.items():
        if value is None:
            continue
        key = key.rstrip("_").replace("_", "-")
        out.append(f'{key}="{esc(value)}"')
    return " ".join(out)


# ---------------------------------------------------------------------------
# Core chart components used by M9.3 prototypes
# ---------------------------------------------------------------------------

def build_dumbbell(data: dict, timing: dict) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise M9ComponentError("dumbbell requires rows")
    domain = data.get("domain") or (
        min(min(r["scored"], r["allowed"]) for r in rows) - 0.01,
        max(max(r["scored"], r["allowed"]) for r in rows) + 0.01,
    )
    dmin, dmax = float(domain[0]), float(domain[1])
    ticks = data.get("ticks") or [dmin, (dmin + dmax) / 2, dmax]
    start = float(timing.get("start", 2.2))
    stagger = float(timing.get("stagger", 0.45))
    reveal = float(timing.get("reveal", 1.05))
    plot_l, plot_r = 218, 622
    value_x1, value_x2 = 680, 800
    plot_top, plot_bottom = 94, 596
    row_h = (plot_bottom - plot_top) / max(1, len(rows))
    parts = [svg_open()]
    # subtle top legend + column headers
    parts.append(
        f'<g {fade_attrs(start, 0.5)}>'
        f'<circle cx="10" cy="21" r="8" fill="var(--m9-primary)"/>'
        f'{svg_text(26, 30, "Scored", size=24, weight=700)}'
        f'<circle cx="164" cy="21" r="8" fill="var(--m9-highlight)"/>'
        f'{svg_text(180, 30, "Allowed", size=24, weight=700, fill="#CBD5E1")}'
        f'{svg_text(VIEW_W, 30, data.get("sort_note", "Sorted by net differential per 100"), size=21, weight=600, fill="var(--m9-muted)", anchor="end")}'
        f'</g>'
    )
    parts.append(
        f'<g {fade_attrs(start + 0.15, 0.5)}>'
        f'{svg_text(value_x1, 68, "SCORED", size=19, weight=800, fill="var(--m9-primary)", anchor="middle")}'
        f'{svg_text(value_x2, 68, "ALLOWED", size=19, weight=800, fill="var(--m9-highlight)", anchor="middle")}'
        f'</g>'
    )
    # grid/ticks
    grid = [f'<g {fade_attrs(start + 0.25, 0.55)}>']
    for tick in ticks:
        x = scale(tick, dmin, dmax, plot_l, plot_r)
        grid.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{plot_top}" x2="{x:.2f}" y2="{plot_bottom}"/>')
        grid.append(svg_text(x, plot_bottom + 30, fmt_num(tick, data.get("tick_decimals", 2)), size=22, fill="var(--m9-muted)", weight=600, anchor="middle"))
    ref = data.get("reference")
    if ref is not None:
        ref_x = scale(ref, dmin, dmax, plot_l, plot_r)
        grid.append(
            f'<line x1="{ref_x:.2f}" y1="{plot_top}" x2="{ref_x:.2f}" y2="{plot_bottom}" '
            f'stroke="var(--m9-highlight)" stroke-width="2" stroke-opacity=".55" class="m9-dash" '
            f'pathLength="1" data-anim="ref-line" data-draw="1" data-start="{start + 0.55:.2f}" data-dur="0.8"/>'
        )
    grid.append(svg_text(plot_r, plot_bottom + 62, data.get("axis_label", "Points per possession"), size=23, weight=700, fill="var(--m9-muted)", anchor="end"))
    grid.append("</g>")
    parts.extend(grid)
    # rows
    for index, row in enumerate(rows):
        center = plot_top + row_h * (index + 0.5)
        row_start = start + 0.55 + index * stagger
        scored_x = scale(row["scored"], dmin, dmax, plot_l, plot_r)
        allowed_x = scale(row["allowed"], dmin, dmax, plot_l, plot_r)
        mid_x = (scored_x + allowed_x) / 2
        fill_bg = "rgba(var(--m9-primary-rgb),.10)" if row.get("highlight") else "rgba(255,255,255,.025)"
        stroke_bg = "rgba(var(--m9-primary-rgb),.38)" if row.get("highlight") else "rgba(148,163,184,.12)"
        parts.append(f'<g data-row-id="{esc(row.get("id", row["label"]))}" data-scored="{row["scored"]}" data-allowed="{row["allowed"]}">')
        parts.append(
            f'<rect x="0" y="{center - row_h / 2 + 4:.2f}" width="{VIEW_W}" height="{row_h - 8:.2f}" rx="14" '
            f'fill="{fill_bg}" stroke="{stroke_bg}" stroke-width="1.5" {fade_attrs(row_start, 0.45)}/>'
        )
        parts.append(svg_text(8, center + 9, row["label"], size=28, weight=700, cls="m9-disp", attrs=fade_attrs(row_start, 0.45)))
        parts.append(f'<line x1="{plot_l}" y1="{center:.2f}" x2="{plot_r}" y2="{center:.2f}" stroke="var(--m9-grid)" stroke-width="2" opacity=".55"/>')
        parts.append(
            f'<line x1="{mid_x:.2f}" y1="{center:.2f}" x2="{mid_x:.2f}" y2="{center:.2f}" '
            f'stroke="var(--m9-primary)" stroke-width="10" stroke-linecap="round" '
            f'data-anim="dumbbell-bar" data-start="{row_start + 0.15:.2f}" data-dur="{reveal:.2f}" '
            f'data-xa="{scored_x:.2f}" data-xb="{allowed_x:.2f}" data-xc="{mid_x:.2f}"/>'
        )
        parts.append(
            f'<circle cx="{mid_x:.2f}" cy="{center:.2f}" r="11" fill="var(--m9-highlight)" stroke="var(--m9-bg)" stroke-width="2.5" '
            f'data-anim="dot-x" data-start="{row_start + 0.15:.2f}" data-dur="{reveal:.2f}" '
            f'data-x0="{mid_x:.2f}" data-x1="{allowed_x:.2f}" data-y="{center:.2f}"/>'
        )
        parts.append(
            f'<circle cx="{mid_x:.2f}" cy="{center:.2f}" r="12" fill="var(--m9-primary)" stroke="var(--m9-bg)" stroke-width="2.5" '
            f'data-anim="dot-x" data-start="{row_start + 0.15:.2f}" data-dur="{reveal:.2f}" '
            f'data-x0="{mid_x:.2f}" data-x1="{scored_x:.2f}" data-y="{center:.2f}"/>'
        )
        parts.append(
            f'<text x="{value_x1}" y="{center + 10:.1f}" text-anchor="middle" font-size="31" font-weight="700" '
            f'fill="var(--m9-text)" class="m9-disp" {count_attrs(row["scored"], data.get("decimals", 3), row_start + 0.2, reveal, prefix="", suffix="")}>'
            f'{esc(fmt_num(row["scored"], data.get("decimals", 3)))}</text>'
        )
        parts.append(
            f'<text x="{value_x2}" y="{center + 10:.1f}" text-anchor="middle" font-size="31" font-weight="700" '
            f'fill="#E2E8F0" class="m9-disp" {count_attrs(row["allowed"], data.get("decimals", 3), row_start + 0.2, reveal)}>'
            f'{esc(fmt_num(row["allowed"], data.get("decimals", 3)))}</text>'
        )
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def build_scatter(data: dict, timing: dict) -> str:
    points = data.get("points") or []
    if not points:
        raise M9ComponentError("scatter requires points")
    xd = data.get("x_domain") or [min(p["x"] for p in points), max(p["x"] for p in points)]
    yd = data.get("y_domain") or [min(p["y"] for p in points), max(p["y"] for p in points)]
    x0, x1 = float(xd[0]), float(xd[1])
    y0, y1 = float(yd[0]), float(yd[1])
    callouts = data.get("callouts") or []
    plot_l, plot_r, plot_t, plot_b = 112, 842, 54, (454 if callouts else 548)
    start = float(timing.get("start", 2.2))
    reveal = float(timing.get("reveal_dur", 1.9))
    ref_start = float(timing.get("ref_start", start + reveal + 0.25))
    hl_start = float(timing.get("highlight_start", ref_start + 1.0))
    hl_step = float(timing.get("highlight_step", 2.0))
    hl_dur = float(timing.get("highlight_dur", 0.9))
    parts = [svg_open()]
    if data.get("note"):
        parts.append(svg_text(8, 26, data["note"], size=21, weight=600, fill="var(--m9-muted)", attrs=fade_attrs(start, 0.4)))
    # axes and grid
    parts.append(f'<g {fade_attrs(start, 0.45)}>')
    for tick in data.get("x_ticks") or [x0, (x0 + x1) / 2, x1]:
        tx = scale(tick, x0, x1, plot_l, plot_r)
        parts.append(f'<line class="m9-gridline" x1="{tx:.2f}" y1="{plot_t}" x2="{tx:.2f}" y2="{plot_b}"/>')
        tick_label = fmt_num(tick, data.get("x_tick_decimals", 0)) + data.get("x_suffix", "")
        # Keep the rightmost tick label inside the 868px safe width even for wide labels like "100%".
        est_w = sum(12.2 if (ch.isalnum()) else (5.5 if ch == "." else 12.0) for ch in tick_label)
        label_x = min(tx, VIEW_W - 5 - est_w / 2)
        parts.append(svg_text(label_x, plot_b + 32, tick_label, size=22, fill="var(--m9-muted)", weight=600, anchor="middle"))
    for tick in data.get("y_ticks") or [y0, (y0 + y1) / 2, y1]:
        ty = scale(tick, y0, y1, plot_b, plot_t)
        parts.append(f'<line class="m9-gridline" x1="{plot_l}" y1="{ty:.2f}" x2="{plot_r}" y2="{ty:.2f}"/>')
        parts.append(svg_text(plot_l - 14, ty + 7, fmt_num(tick, data.get("y_tick_decimals", 0)) + data.get("y_suffix", ""), size=22, fill="var(--m9-muted)", weight=600, anchor="end"))
    parts.append(svg_text(plot_r, plot_b + (88 if callouts else 86), data.get("x_label", ""), size=25, weight=700, fill="var(--m9-muted)", anchor="end"))
    parts.append(f'<g transform="translate(26 {plot_t + (plot_b - plot_t) / 2:.1f}) rotate(-90)">' + svg_text(0, 0, data.get("y_label", ""), size=24, weight=700, fill="var(--m9-muted)", anchor="middle") + "</g>")
    parts.append("</g>")
    # reference lines
    ref_x = data.get("ref_x")
    if ref_x and ref_x.get("value") is not None:
        rx = scale(ref_x["value"], x0, x1, plot_l, plot_r)
        parts.append(
            f'<line x1="{rx:.2f}" y1="{plot_t}" x2="{rx:.2f}" y2="{plot_b}" stroke="var(--m9-highlight)" '
            f'stroke-width="2.5" stroke-opacity=".72" class="m9-dash" pathLength="1" data-anim="ref-line" '
            f'data-draw="1" data-start="{ref_start:.2f}" data-dur="0.8"/>'
        )
        anchor = "start" if rx < plot_l + (plot_r - plot_l) * 0.55 else "end"
        lx = rx + 10 if anchor == "start" else rx - 10
        parts.append(svg_text(lx, plot_t + 26, ref_x["label"], size=23, weight=700, fill="var(--m9-highlight)", anchor=anchor, cls="m9-halo", attrs=fade_attrs(ref_start + 0.45, 0.45)))
    ref_y = data.get("ref_y")
    if ref_y and ref_y.get("value") is not None:
        ry = scale(ref_y["value"], y0, y1, plot_b, plot_t)
        parts.append(
            f'<line x1="{plot_l}" y1="{ry:.2f}" x2="{plot_r}" y2="{ry:.2f}" stroke="var(--m9-highlight)" '
            f'stroke-width="2.5" stroke-opacity=".72" class="m9-dash" pathLength="1" data-anim="ref-line" '
            f'data-draw="1" data-start="{ref_start + 0.15:.2f}" data-dur="0.8"/>'
        )
        parts.append(svg_text(plot_r - 8, ry - 10, ref_y["label"], size=23, weight=700, fill="var(--m9-highlight)", anchor="end", cls="m9-halo", attrs=fade_attrs(ref_start + 0.6, 0.45)))
    # points (deterministic order: non-highlights first, then highlighted)
    sorted_points = sorted(
        points,
        key=lambda p: (1 if p.get("highlight") else 0, int(p.get("order", 0)), str(p.get("id", "")), float(p["x"]), float(p["y"])),
    )
    xspan = max(1e-9, x1 - x0)
    for point in sorted_points:
        px = scale(point["x"], x0, x1, plot_l, plot_r)
        py = scale(point["y"], y0, y1, plot_b, plot_t)
        wave = max(0.0, min(1.0, (float(point["x"]) - x0) / xspan))
        p_start = start + 0.1 + wave * max(0.25, reveal - 0.65)
        radius = float(point.get("r", 10 if point.get("highlight") else 5.4))
        fill = color_var(point.get("color", "highlight" if point.get("highlight") else "primary"))
        opacity = ".92" if point.get("highlight") else ".40"
        extra = (
            f'data-id="{esc(point.get("id", ""))}" data-x="{point["x"]}" data-y="{point["y"]}" '
            f'data-team="{esc(point.get("team", ""))}"'
        )
        parts.append(
            f'<circle class="m9-dot" cx="{px:.2f}" cy="{py:.2f}" r="{radius:.2f}" fill="{fill}" fill-opacity="{opacity}" '
            f'stroke="{"var(--m9-bg)" if point.get("highlight") else "none"}" stroke-width="{2.5 if point.get("highlight") else 0}" '
            f'data-anim="dot-in" data-start="{p_start:.2f}" data-dur="0.55" {extra}/>'
        )
    # outlier spotlight rings + highlight tracker + labels
    highlights = data.get("highlights") or []
    tracker_steps = []
    for index, hl in enumerate(highlights):
        hx = scale(hl["x"], x0, x1, plot_l, plot_r)
        hy = scale(hl["y"], y0, y1, plot_b, plot_t)
        step_start = hl_start + index * hl_step
        step_end = step_start + hl_step - 0.15
        tracker_steps.append({"x": round(hx, 2), "y": round(hy, 2), "start": round(step_start, 2), "end": round(step_end, 2)})
        parts.append(
            f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="19" fill="none" stroke="{color_var(hl.get("color", "highlight"))}" '
            f'stroke-width="3" opacity="0" data-anim="spotlight" data-start="{step_start:.2f}" data-dur="{hl_dur:.2f}" data-r="19"/>'
        )
        if hl.get("show_plot_label"):
            lines = hl.get("label_lines") or [hl.get("label", "")]
            anchor = hl.get("anchor", "start")
            lx = hx + float(hl.get("dx", 18))
            ly = hy + float(hl.get("dy", -24))
            label_attrs = fade_attrs(step_start + 0.15, 0.5)
            parts.append(f'<g {label_attrs}>')
            parts.append(f'<line x1="{hx:.2f}" y1="{hy:.2f}" x2="{lx - (8 if anchor == "start" else -8):.2f}" y2="{ly + 8:.2f}" stroke="{color_var(hl.get("color", "highlight"))}" stroke-width="1.8" stroke-opacity=".65"/>')
            for li, line in enumerate(lines):
                parts.append(svg_text(lx, ly + li * 28, line, size=25 if li == 0 else 23, weight=750 if li == 0 else 600, fill="var(--m9-text)" if li == 0 else "#CBD5E1", anchor=anchor, cls="m9-halo"))
            parts.append("</g>")
    if tracker_steps:
        steps_json = html.escape(json.dumps(tracker_steps, separators=(",", ":")), quote=True)
        parts.append(
            f'<circle cx="{tracker_steps[0]["x"]}" cy="{tracker_steps[0]["y"]}" r="28" fill="none" '
            f'stroke="var(--m9-text)" stroke-width="2" stroke-opacity=".88" stroke-dasharray="4 5" '
            f'data-anim="tracker" data-steps="{steps_json}" data-trans="0.35" opacity="0"/>'
        )
    for qlab in data.get("quadrant_labels") or []:
        qtext = str(qlab.get("text") or "").strip()
        if not qtext:
            continue
        q_side = qlab.get("side", "left")
        q_corner = qlab.get("corner", "top")
        qx = (plot_r - 10) if q_side == "right" else (plot_l + 10)
        qy = (plot_t + 28) if q_corner == "top" else (plot_b - 14)
        parts.append(svg_text(qx, qy, qtext[:34], size=17, weight=700, fill="var(--m9-muted)", anchor=("end" if q_side == "right" else "start"), cls="m9-halo", attrs=fade_attrs(ref_start + 1.05, 0.4)))
    if callouts:
        gap = 10
        card_w = (VIEW_W - gap * (len(callouts) - 1)) / len(callouts)
        card_y = 556
        card_h = 136
        for index, callout in enumerate(callouts):
            cx0 = index * (card_w + gap)
            step_start = hl_start + index * hl_step
            parts.append(
                f'<g data-callout-id="{esc(callout.get("id", ""))}" {fade_attrs(step_start + 0.15, 0.45)}>'
                f'<rect x="{cx0:.2f}" y="{card_y}" width="{card_w:.2f}" height="{card_h}" rx="14" '
                f'fill="rgba(var(--m9-highlight-rgb),.08)" stroke="rgba(var(--m9-highlight-rgb),.34)" stroke-width="1.5"/>'
                f'<rect x="{cx0 + 14:.2f}" y="{card_y + 14}" width="5" height="{card_h - 28}" rx="2.5" fill="var(--m9-highlight)"/>'
                f'{svg_text(cx0 + 28, card_y + 27, callout.get("title", ""), size=18, weight=800, fill="var(--m9-highlight)")}'
                f'{svg_text(cx0 + 28, card_y + 58, callout.get("name", ""), size=26, weight=700, cls="m9-disp")}'
                f'{svg_text(cx0 + 28, card_y + 88, callout.get("line1", ""), size=22, weight=600, fill="#E2E8F0")}'
                f'{svg_text(cx0 + 28, card_y + 115, callout.get("line2", ""), size=22, weight=600, fill="#CBD5E1")}'
                f'</g>'
            )
    parts.append("</svg>")
    return "".join(parts)


def build_ranked_reorder(data: dict, timing: dict) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise M9ComponentError("ranked reorder requires rows")
    domain = data.get("domain") or [0, 60]
    dmin, dmax = float(domain[0]), float(domain[1])
    ticks = data.get("ticks") or [0, 20, 40, 60]
    start = float(timing.get("start", 2.2))
    grow_dur = float(timing.get("grow_dur", 1.15))
    stagger = float(timing.get("stagger", 0.16))
    reorder_start = float(timing.get("reorder_start", 8.6))
    reorder_dur = float(timing.get("reorder_dur", 1.5))
    top = 74
    row_step = 68
    plot_l, plot_r = 232, 742
    value_x = 844
    parts = [svg_open()]
    # captions: volume order fades out, accuracy order fades in at the reorder
    parts.append(f'<text x="0" y="28" font-size="25" font-weight="700" fill="var(--m9-muted)" data-anim="fade-in-out" data-in-start="{start:.2f}" data-in-dur="0.4" data-start="{reorder_start:.2f}" data-dur="0.35">{esc(data.get("initial_caption", "Ordered by 3PA"))}</text>')
    parts.append(f'<text x="0" y="28" font-size="25" font-weight="700" fill="var(--m9-highlight)" opacity="0" data-anim="fade" data-start="{reorder_start + 0.15:.2f}" data-dur="0.45">{esc(data.get("final_caption", "Ordered by 3P%"))}</text>')
    parts.append(svg_text(VIEW_W, 28, data.get("note", ""), size=21, weight=600, fill="var(--m9-muted)", anchor="end", attrs=fade_attrs(start + 0.1, 0.4)))
    # grid/ticks
    parts.append(f'<g {fade_attrs(start + 0.2, 0.45)}>')
    axis_y = top + row_step * len(rows) + 2
    for tick in ticks:
        tx = scale(tick, dmin, dmax, plot_l, plot_r)
        parts.append(f'<line class="m9-gridline" x1="{tx:.2f}" y1="{top - 18}" x2="{tx:.2f}" y2="{axis_y}"/>')
        parts.append(svg_text(tx, axis_y + 30, fmt_num(tick, data.get("tick_decimals", 0)) + data.get("value_suffix", ""), size=22, fill="var(--m9-muted)", weight=600, anchor="middle"))
    parts.append("</g>")
    # rows
    ordered = sorted(rows, key=lambda r: (int(r["final_rank"]), str(r.get("id", r["label"]))))
    for row in ordered:
        initial_rank = int(row["initial_rank"])
        final_rank = int(row["final_rank"])
        y_initial = top + initial_rank * row_step
        y_final = top + final_rank * row_step
        row_start = start + 0.35 + final_rank * stagger
        bar_x1 = scale(row["value"], dmin, dmax, plot_l, plot_r)
        bar_color = "var(--m9-highlight)" if row.get("highlight") else "var(--m9-primary)"
        parts.append(
            f'<g data-row-id="{esc(row.get("id", row["label"]))}" data-value="{row["value"]}" '
            f'data-attempts="{row.get("attempts", "")}" data-final-rank="{final_rank}" '
            f'data-anim="reorder" data-start="{reorder_start:.2f}" data-dur="{reorder_dur:.2f}" '
            f'data-y-initial="{y_initial:.2f}" data-y-final="{y_final:.2f}">'
        )
        if row.get("highlight"):
            parts.append(f'<rect x="0" y="-28" width="{VIEW_W}" height="60" rx="14" fill="rgba(var(--m9-highlight-rgb),.08)" stroke="rgba(var(--m9-highlight-rgb),.30)" stroke-width="1.5" {fade_attrs(row_start, 0.4)}/>')
        parts.append(svg_text(4, 5, row["label"], size=30, weight=700, cls="m9-disp", attrs=fade_attrs(row_start, 0.4)))
        subline = " \u00b7 ".join(str(x) for x in [row.get("sublabel", ""), f"{int(round(row['attempts']))} 3PA" if row.get("attempts") is not None else ""] if x)
        parts.append(svg_text(4, 29, subline, size=21, weight=500, fill="var(--m9-muted)", attrs=fade_attrs(row_start + 0.1, 0.4)))
        parts.append(f'<rect x="{plot_l}" y="-10" width="{plot_r - plot_l}" height="22" rx="11" fill="rgba(255,255,255,.055)"/>')
        parts.append(
            f'<rect x="{plot_l}" y="-10" width="0" height="22" rx="11" fill="{bar_color}" '
            f'{bar_h_attrs(plot_l, bar_x1, -10, 22, row_start + 0.1, grow_dur)}/>'
        )
        parts.append(
            f'<text x="{value_x}" y="10" text-anchor="end" font-size="32" font-weight="700" fill="var(--m9-text)" class="m9-disp" '
            f'{count_attrs(row["value"], data.get("decimals", 1), row_start + 0.15, grow_dur, suffix=data.get("value_suffix", "%"))}>'
            f'{esc(fmt_num(row["value"], data.get("decimals", 1)) + data.get("value_suffix", "%"))}</text>'
        )
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def build_head_to_head(data: dict, timing: dict) -> str:
    home = data["home"]
    away = data["away"]
    fixture = data.get("fixture") or {}
    start = float(timing.get("start", 2.2))
    pace_delay = float(timing.get("pace_delay", 0.55))
    rows_delay = float(timing.get("rows_delay", 0.85))
    row_stagger = float(timing.get("row_stagger", 0.95))
    row_dur = float(timing.get("row_dur", 0.95))
    parts = [svg_open()]
    # fixture + team header
    parts.append(f'<g {fade_attrs(start, 0.5)}>')
    parts.append(f'<rect class="m9-panel" x="0" y="0" width="{VIEW_W}" height="122" rx="18"/>')
    fixture_line = data.get("fixture_line") or " \u00b7 ".join(
        x for x in [fixture.get("date_label"), f"Round {fixture.get('round')}" if fixture.get("round") else "", fixture.get("time_label")] if x
    )
    parts.append(svg_text(VIEW_W / 2, 31, fixture_line, size=24, weight=700, fill="var(--m9-highlight)", anchor="middle"))
    parts.append(svg_text(22, 86, home["name"], size=42, weight=700, cls="m9-disp"))
    parts.append(svg_text(VIEW_W - 22, 86, away["name"], size=42, weight=700, cls="m9-disp", anchor="end"))
    parts.append(svg_text(22, 111, home.get("record", ""), size=24, weight=600, fill="var(--m9-muted)"))
    parts.append(svg_text(VIEW_W - 22, 111, away.get("record", ""), size=24, weight=600, fill="var(--m9-muted)", anchor="end"))
    parts.append(svg_text(VIEW_W / 2, 88, "vs", size=26, weight=600, fill="var(--m9-muted)", anchor="middle"))
    parts.append("</g>")
    # tempo strip
    tempo = data.get("pace") or {}
    ty0 = 134
    pace_focus = bool(tempo.get("focus"))
    pace_style = 'fill="rgba(var(--m9-highlight-rgb),.08)" stroke="rgba(var(--m9-highlight-rgb),.48)" stroke-width="2"' if pace_focus else 'class="m9-panel"'
    parts.append(f'<g {fade_attrs(start + 0.25, 0.45)}>')
    parts.append(f'<rect {pace_style} x="0" y="{ty0}" width="{VIEW_W}" height="104" rx="18"/>')
    parts.append(svg_text(18, ty0 + 32, tempo.get("label", "Pace") + " \u00b7 " + tempo.get("unit", ""), size=23, weight=700, fill="#CBD5E1"))
    tdomain = tempo.get("domain") or [0, 90]
    t0, t1 = float(tdomain[0]), float(tdomain[1])
    tx0, tx1 = 142, 728
    for idx, (team, value, color, token) in enumerate((
        (home, tempo["home"], "var(--m9-primary)", "primary"),
        (away, tempo["away"], "var(--m9-highlight)", "highlight"),
    )):
        by = ty0 + 48 + idx * 30
        ex = scale(value, t0, t1, tx0, tx1)
        parts.append(svg_text(18, by + 18, team["short"], size=21, weight=700, fill=color))
        parts.append(f'<rect x="{tx0}" y="{by}" width="{tx1 - tx0}" height="18" rx="9" fill="rgba(255,255,255,.06)"/>')
        parts.append(f'<rect x="{tx0}" y="{by}" width="0" height="18" rx="9" fill="{color}" {bar_h_attrs(tx0, ex, by, 18, start + pace_delay + idx * 0.18, 1.1)}/>')
        parts.append(
            f'<text x="{VIEW_W - 22}" y="{by + 18}" text-anchor="end" font-size="29" font-weight="700" fill="var(--m9-text)" class="m9-disp" '
            f'{count_attrs(value, tempo.get("decimals", 1), start + pace_delay + idx * 0.18, 1.1)}>{esc(fmt_num(value, tempo.get("decimals", 1)))}</text>'
        )
    parts.append("</g>")
    # metric rows
    row_y = 250
    row_h = 132
    for idx, row in enumerate(data.get("rows") or []):
        ry = row_y + idx * row_h
        rstart = start + rows_delay + idx * row_stagger
        d0, d1 = float(row["domain"][0]), float(row["domain"][1])
        bx0, bx1 = 142, 728
        decimals = int(row.get("decimals", 1))
        signed = bool(row.get("signed", False))
        parts.append(f'<g data-metric="{esc(row["label"])}" data-home="{row["home"]}" data-away="{row["away"]}" data-focus="{1 if row.get("focus") else 0}">')
        row_style = 'fill="rgba(var(--m9-highlight-rgb),.07)" stroke="rgba(var(--m9-highlight-rgb),.46)" stroke-width="2"' if row.get("focus") else 'class="m9-panel"'
        parts.append(f'<rect {row_style} x="0" y="{ry}" width="{VIEW_W}" height="{row_h - 8}" rx="18" {fade_attrs(rstart, 0.4)}/>')
        parts.append(svg_text(18, ry + 31, row["label"], size=26, weight=700, attrs=fade_attrs(rstart, 0.4)))
        if row.get("ref") is not None:
            rx = scale(row["ref"], d0, d1, bx0, bx1)
            parts.append(
                f'<line x1="{rx:.2f}" y1="{ry + 42}" x2="{rx:.2f}" y2="{ry + row_h - 20}" stroke="var(--m9-highlight)" '
                f'stroke-width="2" stroke-opacity=".55" class="m9-dash" pathLength="1" data-anim="ref-line" data-draw="1" '
                f'data-start="{rstart + 0.35:.2f}" data-dur="0.6"/>'
            )
        zero_ref = scale(0.0, d0, d1, bx0, bx1) if d0 < 0 < d1 else bx0
        for series_idx, (team, value, color, token) in enumerate((
            (home, row["home"], "var(--m9-primary)", "primary"),
            (away, row["away"], "var(--m9-highlight)", "highlight"),
        )):
            by = ry + 46 + series_idx * 34
            ex = scale(value, d0, d1, bx0, bx1)
            parts.append(svg_text(18, by + 19, team["short"], size=22, weight=700, fill=color))
            parts.append(f'<rect x="{bx0}" y="{by}" width="{bx1 - bx0}" height="21" rx="10" fill="rgba(255,255,255,.055)"/>')
            parts.append(f'<rect x="{min(zero_ref, ex):.2f}" y="{by}" width="0" height="21" rx="10" fill="{color}" {bar_h_attrs(zero_ref, ex, by, 21, rstart + 0.25 + series_idx * 0.15, row_dur)}/>')
            parts.append(
                f'<text x="{VIEW_W - 22}" y="{by + 20}" text-anchor="end" font-size="30" font-weight="700" fill="var(--m9-text)" class="m9-disp" '
                f'{count_attrs(value, decimals, rstart + 0.25 + series_idx * 0.15, row_dur, signed=signed)}>{esc(fmt_num(value, decimals, signed))}</text>'
            )
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def build_positional_pairs(data: dict, timing: dict) -> str:
    panels = data.get("panels") or []
    if not panels:
        raise M9ComponentError("positional pairs requires panels")
    domain = data.get("domain") or [0, 0.7]
    dmin, dmax = float(domain[0]), float(domain[1])
    ticks = data.get("ticks") or [0, 0.2, 0.4, 0.6]
    start = float(timing.get("start", 2.2))
    reveal = float(timing.get("reveal", 0.95))
    row_stagger = float(timing.get("stagger", 0.75))
    parts = [svg_open()]
    panel_ys = [0, 342]
    panel_h = 328
    bx0, bx1 = 124, 584
    map_l, map_r = 650, 848
    for pidx, panel in enumerate(panels):
        py = panel_ys[pidx] if pidx < len(panel_ys) else pidx * 342
        pstart = start + pidx * 1.25
        parts.append(f'<g data-panel="{esc(panel.get("key", ""))}">')
        parts.append(f'<rect class="m9-panel" x="0" y="{py}" width="{VIEW_W}" height="{panel_h}" rx="18" {fade_attrs(pstart, 0.45)}/>')
        parts.append(svg_text(18, py + 34, panel["title"], size=25, weight=700, attrs=fade_attrs(pstart, 0.4)))
        parts.append(
            f'<g {fade_attrs(pstart + 0.1, 0.4)}>'
            f'<circle cx="648" cy="{py + 27}" r="6" fill="{color_var(panel.get("accent", "primary"))}"/>'
            f'{svg_text(661, py + 34, "Scoring", size=18, weight=700, fill="var(--m9-muted)")}'
            f'<circle cx="762" cy="{py + 27}" r="6" fill="{color_var(panel.get("opp_accent", "highlight"))}"/>'
            f'{svg_text(775, py + 34, "Allowed", size=18, weight=700, fill="var(--m9-muted)")}'
            f'</g>'
        )
        # shared grid
        for tick in ticks:
            gx = scale(tick, dmin, dmax, bx0, bx1)
            parts.append(f'<line class="m9-gridline" x1="{gx:.2f}" y1="{py + 52}" x2="{gx:.2f}" y2="{py + panel_h - 16}" opacity=".65"/>')
        rows = panel.get("rows") or []
        for ridx, row in enumerate(rows):
            ry = py + 58 + ridx * 86
            rstart = pstart + 0.35 + ridx * row_stagger
            highlight = bool(row.get("highlight"))
            if highlight:
                parts.append(f'<rect x="8" y="{ry - 2}" width="{VIEW_W - 16}" height="78" rx="13" fill="rgba(var(--m9-highlight-rgb),.10)" stroke="rgba(var(--m9-highlight-rgb),.40)" stroke-width="1.5" {fade_attrs(rstart + 0.15, 0.5)}/>')
            parts.append(svg_text(18, ry + 32, row["position"], size=26, weight=700, cls="m9-disp", attrs=fade_attrs(rstart, 0.4)))
            for sidx, (value, color_token, accent) in enumerate((
                (row["offense"], panel.get("accent", "primary"), "offense"),
                (row["allowance"], panel.get("opp_accent", "highlight"), "allowance"),
            )):
                by = ry + 8 + sidx * 30
                ex = scale(value, dmin, dmax, bx0, bx1)
                parts.append(f'<rect x="{bx0}" y="{by}" width="{bx1 - bx0}" height="19" rx="9.5" fill="rgba(255,255,255,.055)"/>')
                parts.append(f'<rect x="{bx0}" y="{by}" width="0" height="19" rx="9.5" fill="{color_var(color_token)}" {bar_h_attrs(bx0, ex, by, 19, rstart + 0.15 + sidx * 0.14, reveal)}/>')
                vx = map_l if accent == "offense" else map_r
                parts.append(
                    f'<text x="{vx}" y="{by + 19}" text-anchor="end" font-size="26" font-weight="700" fill="var(--m9-text)" class="m9-disp" '
                    f'{count_attrs(value, data.get("decimals", 3), rstart + 0.2 + sidx * 0.14, reveal)}>{esc(fmt_num(value, data.get("decimals", 3)))}</text>'
                )
        parts.append("</g>")
    # shared scale axis (units are also shown in the shell footer/panel context)
    axis_y = 684
    parts.append(f'<g {fade_attrs(start + 0.2, 0.45)}>')
    for tick in ticks:
        gx = scale(tick, dmin, dmax, bx0, bx1)
        parts.append(svg_text(gx, axis_y, fmt_num(tick, 1), size=21, weight=600, fill="var(--m9-muted)", anchor="middle"))
    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def build_last_five_lines(data: dict, timing: dict) -> str:
    series = data.get("series") or []
    if len(series) != 2:
        raise M9ComponentError("last-five lines requires two team series")
    yd = data.get("y_domain") or [-30, 35]
    y0, y1 = float(yd[0]), float(yd[1])
    yticks = data.get("y_ticks") or [-20, 0, 20]
    start = float(timing.get("start", 2.2))
    draw_dur = float(timing.get("draw_dur", 2.4))
    step_delay = float(timing.get("panel_delay", 1.15))
    parts = [svg_open()]
    panel_ys = [0, 342]
    panel_h = 330
    plot_l, plot_r = 90, 820
    plot_t_off, plot_b_off = 72, 242
    for pidx, team in enumerate(series):
        py = panel_ys[pidx]
        pstart = start + pidx * step_delay
        color = color_var(team.get("color", "primary" if pidx == 0 else "highlight"))
        parts.append(f'<g data-team-series="{esc(team.get("id", str(pidx)))}">')
        parts.append(f'<rect class="m9-panel" x="0" y="{py}" width="{VIEW_W}" height="{panel_h}" rx="18" {fade_attrs(pstart, 0.45)}/>')
        parts.append(svg_text(18, py + 37, team["label"], size=33, weight=700, cls="m9-disp", attrs=fade_attrs(pstart, 0.4)))
        parts.append(svg_text(18, py + 62, team.get("subtitle", "Own last 5 completed games"), size=19, weight=500, fill="var(--m9-muted)", attrs=fade_attrs(pstart + 0.1, 0.4)))
        # average card (separate from every individual game value)
        avg = team.get("average")
        average_label = team.get("average_label") or "5-GAME AVG"
        parts.append(f'<rect x="620" y="{py + 12}" width="230" height="58" rx="12" fill="rgba(255,255,255,.055)" stroke="rgba(148,163,184,.22)" stroke-width="1.2" {fade_attrs(pstart + 0.25, 0.45)}/>')
        parts.append(svg_text(636, py + 36, average_label, size=18, weight=800, fill=color, attrs=fade_attrs(pstart + 0.25, 0.4)))
        parts.append(
            f'<text x="834" y="{py + 57}" text-anchor="end" font-size="31" font-weight="700" fill="var(--m9-text)" class="m9-disp" '
            f'{count_attrs(avg, 1, pstart + 0.35, 1.2, signed=True)}>{esc(fmt_num(avg, 1, signed=True))}</text>'
        )
        # plot area
        ptop, pbot = py + plot_t_off, py + plot_b_off
        for tick in yticks:
            ty = scale(tick, y0, y1, pbot, ptop)
            parts.append(f'<line class="m9-gridline" x1="{plot_l}" y1="{ty:.2f}" x2="{plot_r}" y2="{ty:.2f}"/>')
            parts.append(svg_text(plot_l - 14, ty + 7, fmt_num(tick, 0, signed=tick > 0), size=21, weight=600, fill="var(--m9-muted)", anchor="end"))
        zero_y = scale(0, y0, y1, pbot, ptop)
        parts.append(
            f'<line x1="{plot_l}" y1="{zero_y:.2f}" x2="{plot_r}" y2="{zero_y:.2f}" stroke="var(--m9-highlight)" '
            f'stroke-width="2" stroke-opacity=".45" stroke-dasharray="7 7" pathLength="1" data-anim="ref-line" '
            f'data-draw="1" data-start="{pstart + 0.2:.2f}" data-dur="0.7"/>'
        )
        games = team.get("games") or []
        if not (3 <= len(games) <= 5):
            raise M9ComponentError("last-five lines requires three to five observed games per team")
        n = len(games)
        xs = [plot_l + 30 + i * ((plot_r - plot_l - 66) / max(1, n - 1)) for i in range(n)]
        coords = [(xs[i], scale(game["value"], y0, y1, pbot, ptop)) for i, game in enumerate(games)]
        path = " ".join(("M" if i == 0 else "L") + f"{x:.2f} {y:.2f}" for i, (x, y) in enumerate(coords))
        if data.get("show_lines", True):
            parts.append(
                f'<path d="{path}" fill="none" stroke="{color}" stroke-width="5" stroke-linejoin="round" '
                f'stroke-linecap="round" pathLength="1" data-anim="line-draw" data-start="{pstart + 0.35:.2f}" data-dur="{draw_dur:.2f}"/>'
            )
        highlight_index = team.get("highlight_index")
        if highlight_index is None:
            highlight_index = n - 1
        highlight_index = max(0, min(n - 1, int(highlight_index)))
        for i, (game, (gx, gy)) in enumerate(zip(games, coords)):
            point_start = pstart + 0.55 + i * (draw_dur - 0.35) / max(1, n - 1)
            is_final = i == highlight_index
            radius = 8 if is_final else 5.8
            value = game["value"]
            value_text = fmt_num(value, 1, signed=True)
            parts.append(
                f'<circle class="m9-dot" cx="{gx:.2f}" cy="{gy:.2f}" r="{radius}" fill="{color}" stroke="var(--m9-bg)" stroke-width="2.5" '
                f'data-anim="dot-in" data-start="{point_start:.2f}" data-dur="0.4" data-opponent="{esc(game.get("opponent_short", ""))}" data-value="{value}"/>'
            )
            above = gy > ptop + 38
            ly = gy - 16 if above else gy + 30
            value_size = 26 if is_final else 22
            parts.append(
                f'<text x="{gx:.2f}" y="{ly:.2f}" text-anchor="middle" font-size="{value_size}" font-weight="{800 if is_final else 600}" '
                f'fill="{"var(--m9-text)" if is_final else "#CBD5E1"}" class="m9-disp m9-halo" {fade_attrs(point_start + 0.12, 0.4)}>'
                f'{esc(value_text)}</text>'
            )
            parts.append(svg_text(gx, py + 278, str(game.get("opponent_short", "")), size=21, weight=600, fill="var(--m9-text)" if is_final else "#CBD5E1", anchor="middle", attrs=fade_attrs(point_start + 0.12, 0.4)))
            parts.append(svg_text(gx, py + 302, "G" + str(i + 1), size=18, weight=700, fill=color, anchor="middle", attrs=fade_attrs(point_start + 0.12, 0.4)))
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Additional reusable M9.2 components (implemented + tested for full coverage)
# ---------------------------------------------------------------------------

def build_count_up(value, decimals, x, y, *, start=0.0, dur=1.0, signed=False, suffix="", size=36, fill="var(--m9-text)", anchor="middle") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" font-weight="700" fill="{fill}" class="m9-disp" '
        f'{count_attrs(value, decimals, start, dur, signed=signed, suffix=suffix)}>'
        f'{esc(fmt_num(value, decimals, signed) + suffix)}</text>'
    )


def build_vertical_bars(data: dict, timing: dict) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise M9ComponentError("vertical bars requires rows")
    domain = data.get("domain") or [min(0, min(r["value"] for r in rows)), max(0, max(r["value"] for r in rows))]
    d0, d1 = float(domain[0]), float(domain[1])
    start = float(timing.get("start", 0.0))
    dur = float(timing.get("dur", 1.0))
    parts = [svg_open()]
    plot_l, plot_r, plot_t, plot_b = 78, 842, 54, 560
    zero_y = scale(0, d0, d1, plot_b, plot_t)
    parts.append(f'<line x1="{plot_l}" y1="{zero_y:.2f}" x2="{plot_r}" y2="{zero_y:.2f}" stroke="var(--m9-muted)" stroke-width="2" class="m9-gridline"/>')
    n = len(rows)
    slot = (plot_r - plot_l) / max(1, n)
    bw = min(70, slot * 0.55)
    for i, row in enumerate(rows):
        cx = plot_l + slot * (i + 0.5)
        vy = scale(row["value"], d0, d1, plot_b, plot_t)
        color = color_var(row.get("color", "primary"))
        rst = start + i * float(timing.get("stagger", 0.08))
        parts.append(f'<rect x="{cx - bw / 2:.2f}" y="0" width="{bw:.2f}" height="0" fill="{color}" rx="8" {bar_v_attrs(cx - bw / 2, bw, zero_y, vy, rst, dur)} data-value="{row["value"]}"/>')
        parts.append(build_count_up(row["value"], data.get("decimals", 1), cx, plot_b + 34 if row["value"] >= 0 else plot_t - 16, start=rst, dur=dur, signed=row["value"] < 0 or d0 < 0, suffix=data.get("suffix", ""), size=24))
        parts.append(svg_text(cx, plot_b + 66, row["label"], size=24, weight=600, anchor="middle", attrs=fade_attrs(rst, 0.4)))
    parts.append("</svg>")
    return "".join(parts)


def build_reference_line(data: dict, timing: dict) -> str:
    x1, y1, x2, y2 = data.get("x1", 0), data.get("y1", 0), data.get("x2", 400), data.get("y2", 0)
    start = float(timing.get("start", 0.0))
    color = color_var(data.get("color", "highlight"))
    parts = [svg_open()]
    parts.append(
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{data.get("width", 2.5)}" '
        f'stroke-dasharray="8 8" pathLength="1" data-anim="ref-line" data-draw="1" data-start="{start:.2f}" data-dur="{timing.get("dur", 0.8):.2f}"/>'
    )
    label = data.get("label")
    if label:
        parts.append(svg_text(float(x2) - 4, float(y2) - 12, label, size=23, weight=700, fill=color, anchor="end", attrs=fade_attrs(start + 0.3, 0.45)))
    parts.append("</svg>")
    return "".join(parts)


def build_outlier_spotlight(data: dict, timing: dict) -> str:
    points = data.get("points") or []
    start = float(timing.get("start", 0.0))
    parts = [svg_open()]
    for i, point in enumerate(points):
        st = start + i * float(timing.get("stagger", 0.7))
        color = color_var(point.get("color", "highlight"))
        parts.append(f'<circle cx="{point["x"]}" cy="{point["y"]}" r="{point.get("r", 22)}" fill="none" stroke="{color}" stroke-width="3" opacity="0" data-anim="spotlight" data-start="{st:.2f}" data-dur="{timing.get("dur", 0.8):.2f}" data-r="{point.get("r", 22)}"/>')
        if point.get("label"):
            anchor = point.get("anchor", "start")
            lx = point["x"] + point.get("dx", 20)
            ly = point["y"] + point.get("dy", -18)
            parts.append(svg_text(lx, ly, point["label"], size=24, weight=700, anchor=anchor, cls="m9-halo", attrs=fade_attrs(st + 0.15, 0.45)))
    parts.append("</svg>")
    return "".join(parts)


def build_highlight_tracker(data: dict, timing: dict) -> str:
    steps = data.get("steps") or []
    if not steps:
        raise M9ComponentError("highlight tracker requires steps")
    parts = [svg_open()]
    parts.append(f'<circle cx="{steps[0]["x"]}" cy="{steps[0]["y"]}" r="{data.get("r", 28)}" fill="none" stroke="{color_var(data.get("color", "highlight"))}" stroke-width="3" stroke-dasharray="5 5" opacity="0" data-anim="tracker" data-steps="{esc(json.dumps(steps, separators=(",", ":")))}" data-trans="{data.get("trans", 0.35)}"/>')
    for step in steps:
        if step.get("label"):
            parts.append(svg_text(step.get("label_x", step["x"] + 20), step.get("label_y", step["y"] - 18), step["label"], size=24, weight=700, cls="m9-halo", attrs=fade_attrs(float(step["start"]) + 0.1, 0.4)))
    parts.append("</svg>")
    return "".join(parts)


def build_text_reveal(data: dict, timing: dict) -> str:
    lines = data.get("lines") or []
    start = float(timing.get("start", 0.0))
    step = float(timing.get("stagger", 0.3))
    parts = [svg_open()]
    y = float(data.get("y", 120))
    for i, line in enumerate(lines):
        text = line.get("text") if isinstance(line, dict) else str(line)
        size = line.get("size", 34) if isinstance(line, dict) else data.get("size", 34)
        fill = color_var(line.get("color", "text")) if isinstance(line, dict) else "var(--m9-text)"
        parts.append(svg_text(40, y + i * (size + 18), text, size=size, weight=600, fill=fill, attrs=fade_attrs(start + i * step, 0.55, "fade-up")))
    parts.append("</svg>")
    return "".join(parts)


def build_radar(data: dict, timing: dict) -> str:
    axes = data.get("axes") or []
    if len(axes) < 3:
        raise M9ComponentError("radar requires at least three axes")
    cx, cy, radius = float(data.get("cx", VIEW_W / 2)), float(data.get("cy", VIEW_H / 2)), float(data.get("radius", 240))
    max_value = float(data.get("max", 100))
    start = float(timing.get("start", 0.0))
    n = len(axes)
    angles = [-math.pi / 2 + i * 2 * math.pi / n for i in range(n)]
    parts = [svg_open()]
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{cx + math.cos(a) * radius * ring:.2f},{cy + math.sin(a) * radius * ring:.2f}" for a in angles)
        parts.append(f'<polygon points="{pts}" fill="none" stroke="var(--m9-grid)" stroke-width="1.5"/>')
    for i, (axis, angle) in enumerate(zip(axes, angles)):
        ex, ey = cx + math.cos(angle) * radius, cy + math.sin(angle) * radius
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.2f}" y2="{ey:.2f}" stroke="var(--m9-grid)" stroke-width="1.5"/>')
        lx, ly = cx + math.cos(angle) * (radius + 42), cy + math.sin(angle) * (radius + 42)
        anchor = "middle" if abs(math.cos(angle)) < 0.35 else ("start" if math.cos(angle) > 0 else "end")
        parts.append(svg_text(lx, ly + 7, axis["label"], size=24, weight=700, anchor=anchor, attrs=fade_attrs(start + 0.15, 0.4)))
    pts = []
    for axis, angle in zip(axes, angles):
        v = max(0.0, min(max_value, float(axis["value"])))
        r = radius * v / max_value
        pts.append([round(cx + math.cos(angle) * r, 2), round(cy + math.sin(angle) * r, 2)])
    pts_json = html.escape(json.dumps(pts, separators=(",", ":")), quote=True)
    parts.append(
        f'<polygon points="{cx},{cy}" fill="rgba(var(--m9-primary-rgb),.28)" stroke="var(--m9-primary)" stroke-width="4" '
        f'data-anim="radar-poly" data-start="{start + 0.3:.2f}" data-dur="{timing.get("dur", 1.2):.2f}" '
        f'data-cx="{cx}" data-cy="{cy}" data-points="{pts_json}" opacity="0"/>'
    )
    for axis, angle, pt in zip(axes, angles, pts):
        parts.append(f'<circle class="m9-dot" cx="{pt[0]}" cy="{pt[1]}" r="6" fill="var(--m9-highlight)" data-anim="dot-in" data-start="{start + 0.4:.2f}" data-dur="0.5" data-value="{axis["value"]}"/>')
    parts.append("</svg>")
    return "".join(parts)


def _hex_to_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, int(round(v)))):02x}" for v in rgb)


def _mix_hex(a: str, b: str, t: float) -> str:
    ra, rb = _hex_to_rgb(a), _hex_to_rgb(b)
    t = max(0.0, min(1.0, t))
    return _rgb_to_hex(tuple(ra[i] + (rb[i] - ra[i]) * t for i in range(3)))


def build_heatmap(data: dict, timing: dict) -> str:
    rows = data.get("rows") or []
    cols = data.get("cols") or []
    values = data.get("values") or []
    if not rows or not cols or len(values) != len(rows):
        raise M9ComponentError("heatmap requires rows, cols and matching values")
    flat = [v for row in values for v in row]
    domain = data.get("domain") or [min(flat), max(flat)]
    d0, d1 = float(domain[0]), float(domain[1])
    low = data.get("low_color", "#111C30")
    high = data.get("high_color", "#F97316")
    start = float(timing.get("start", 0.0))
    left, top, right, bottom = 146, 92, 842, 560
    cw = (right - left) / len(cols)
    ch = (bottom - top) / len(rows)
    parts = [svg_open()]
    for ci, col in enumerate(cols):
        parts.append(svg_text(left + cw * (ci + 0.5), top - 22, col, size=24, weight=700, anchor="middle", attrs=fade_attrs(start, 0.4)))
    for ri, row in enumerate(rows):
        parts.append(svg_text(left - 16, top + ch * (ri + 0.5) + 8, row, size=24, weight=700, anchor="end", attrs=fade_attrs(start + 0.1, 0.4)))
        for ci in range(len(cols)):
            value = float(values[ri][ci])
            norm = 0.0 if d1 == d0 else max(0.0, min(1.0, (value - d0) / (d1 - d0)))
            fill = _mix_hex(low, high, norm)
            x, y = left + ci * cw + 4, top + ri * ch + 4
            st = start + 0.2 + (ri * len(cols) + ci) * 0.08
            parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cw - 8:.2f}" height="{ch - 8:.2f}" rx="12" fill="{fill}" stroke="rgba(148,163,184,.20)" data-anim="scale-in" data-start="{st:.2f}" data-dur="0.55" data-value="{value}"/>')
            parts.append(svg_text(x + (cw - 8) / 2, y + (ch - 8) / 2 + 8, fmt_num(value, data.get("decimals", 1)), size=25, weight=700, anchor="middle", fill="#F8FAFC", attrs=fade_attrs(st + 0.1, 0.45)))
    parts.append("</svg>")
    return "".join(parts)


def build_stacked_bars(data: dict, timing: dict) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise M9ComponentError("stacked bars requires rows")
    start = float(timing.get("start", 0.0))
    parts = [svg_open()]
    top, bar_h, row_h = 86, 44, 112
    plot_l, plot_r = 150, 842
    for ri, row in enumerate(rows):
        segments = row.get("segments") or []
        total = sum(float(s["value"]) for s in segments)
        if total <= 0:
            continue
        y = top + ri * row_h
        parts.append(svg_text(8, y + 28, row["label"], size=27, weight=700, cls="m9-disp", attrs=fade_attrs(start + ri * 0.2, 0.4)))
        cursor = plot_l
        for si, seg in enumerate(segments):
            share = float(seg["value"]) / total
            width = (plot_r - plot_l) * share
            st = start + 0.25 + ri * 0.2 + si * 0.2
            color = color_var(seg.get("color", "primary" if si % 2 == 0 else "highlight"))
            parts.append(f'<rect x="{cursor:.2f}" y="{y + 4}" width="0" height="{bar_h}" fill="{color}" data-anim="width-grow" data-x="{cursor:.2f}" data-y="{y + 4}" data-width="{width:.2f}" data-height="{bar_h}" data-start="{st:.2f}" data-dur="{timing.get("dur", 0.9):.2f}" data-share="{share:.4f}"/>')
            if width > 70:
                seg_label = f"{seg.get('label', '')} {share * 100:.1f}%".strip()
                est_w = sum(10.8 if ch.isalnum() else (5.4 if ch in ". " else 12.0) for ch in seg_label)
                seg_x = min(cursor + width / 2, plot_r - 6 - est_w / 2)
                seg_x = max(plot_l + 6 + est_w / 2, seg_x)
                parts.append(svg_text(seg_x, y + 34, seg_label, size=20, weight=700, anchor="middle", fill="#081426", attrs=fade_attrs(st + 0.35, 0.4)))
            cursor += width
        parts.append("</svg>" if ri == len(rows) - 1 else "")
    if not parts[-1].endswith("</svg>"):
        parts.append("</svg>")
    return "".join(p for p in parts if p)


def build_percentile_fill(data: dict, timing: dict) -> str:
    value = max(0.0, min(100.0, float(data.get("value", 0))))
    start = float(timing.get("start", 0.0))
    cx, cy, radius = VIEW_W / 2, 320, 190
    circumference = 2 * math.pi * radius
    parts = [svg_open()]
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="var(--m9-grid)" stroke-width="34"/>')
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="var(--m9-primary)" stroke-width="34" '
        f'stroke-linecap="round" transform="rotate(-90 {cx} {cy})" data-anim="percentile-arc" '
        f'data-start="{start:.2f}" data-dur="{timing.get("dur", 1.3):.2f}" data-circ="{circumference:.4f}" data-value="{value}" opacity="0"/>'
    )
    parts.append(build_count_up(value, 0, cx, cy + 24, start=start, dur=timing.get("dur", 1.3), suffix="%", size=74, fill="var(--m9-text)"))
    parts.append(svg_text(cx, cy + 74, data.get("label", "Percentile"), size=29, weight=700, anchor="middle", attrs=fade_attrs(start + 0.25, 0.5)))
    if data.get("sublabel"):
        parts.append(svg_text(cx, cy + 116, data["sublabel"], size=22, weight=500, fill="var(--m9-muted)", anchor="middle", attrs=fade_attrs(start + 0.4, 0.5)))
    parts.append("</svg>")
    return "".join(parts)


def build_quiz_reveal(data: dict, timing: dict) -> dict:
    question = data.get("question", "")
    options = data.get("options") or []
    answer = data.get("answer", "")
    reveal_start = float(timing.get("reveal_start", data.get("reveal_start", 8.0)))
    start = float(timing.get("start", 0.0))
    answer_id = str(data.get("answer_id", "m9-quiz-answer"))
    parts = [svg_open()]
    parts.append(f'<rect class="m9-panel" x="0" y="0" width="{VIEW_W}" height="{VIEW_H}" rx="20"/>')
    parts.append(svg_text(30, 76, "QUIZ", size=24, weight=800, fill="var(--m9-highlight)", attrs=fade_attrs(start, 0.4)))
    parts.append(svg_text(30, 145, question, size=40, weight=700, cls="m9-disp", attrs=fade_attrs(start + 0.15, 0.6)))
    for i, option in enumerate(options):
        y = 230 + i * 82
        parts.append(f'<rect x="30" y="{y}" width="{VIEW_W - 60}" height="62" rx="14" fill="rgba(255,255,255,.05)" stroke="rgba(148,163,184,.22)" {fade_attrs(start + 0.45 + i * 0.18, 0.45)}/>')
        parts.append(svg_text(54, y + 40, option, size=29, weight=600, attrs=fade_attrs(start + 0.5 + i * 0.18, 0.45)))
    parts.append(svg_text(30, 596, "Answer revealed below", size=23, weight=600, fill="var(--m9-muted)", attrs=fade_attrs(start + 0.8, 0.4)))
    parts.append(
        f'<text id="{esc(answer_id)}" x="30" y="654" font-size="38" font-weight="700" fill="var(--m9-highlight)" class="m9-disp" '
        f'data-anim="quiz-answer" data-start="{reveal_start:.2f}" data-dur="0.65"></text>'
    )
    parts.append("</svg>")
    return {"html": "".join(parts), "quiz_answers": {answer_id: answer}}


def build_timeline_progression(data: dict, timing: dict) -> str:
    events = data.get("events") or []
    if not events:
        raise M9ComponentError("timeline requires events")
    start = float(timing.get("start", 0.0))
    step = float(timing.get("stagger", 0.32))
    parts = [svg_open()]
    left, right, y = 60, 808, 330
    parts.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="var(--m9-grid)" stroke-width="5" stroke-linecap="round"/>')
    parts.append(f'<rect x="{left}" y="{y - 3}" width="0" height="6" rx="3" fill="var(--m9-primary)" {bar_h_attrs(left, right, y - 3, 6, start + 0.2, len(events) * step)}/>')
    for i, event in enumerate(events):
        x = left + (right - left) * (i / max(1, len(events) - 1))
        st = start + 0.25 + i * step
        color = color_var(event.get("color", "primary" if i < len(events) - 1 else "highlight"))
        parts.append(f'<circle class="m9-dot" cx="{x:.2f}" cy="{y}" r="11" fill="{color}" stroke="var(--m9-bg)" stroke-width="2.5" data-anim="dot-in" data-start="{st:.2f}" data-dur="0.45" data-value="{event.get("value", "")}"/>')
        up = i % 2 == 0
        ly = y - 46 if up else y + 64
        anchor = "start" if i == 0 else ("end" if i == len(events) - 1 else "middle")
        parts.append(svg_text(x, ly, event["label"], size=23, weight=700, anchor=anchor, attrs=fade_attrs(st + 0.1, 0.4)))
        if event.get("sublabel"):
            parts.append(svg_text(x, ly + (26 if up else 26), event["sublabel"], size=20, weight=500, fill="var(--m9-muted)", anchor=anchor, attrs=fade_attrs(st + 0.15, 0.4)))
    parts.append("</svg>")
    return "".join(parts)


def build_split_screen(left_html: str, right_html: str, timing: dict | None = None) -> str:
    timing = timing or {}
    start = float(timing.get("start", 0.0))
    dur = float(timing.get("dur", 0.7))
    return (
        f'<div class="m9-split" style="display:grid;grid-template-columns:1fr 1fr;gap:14px;width:100%;height:100%">'
        f'<div class="m9-split-panel" data-anim="fade-left" data-start="{start:.2f}" data-dur="{dur:.2f}" '
        f'style="background:rgba(255,255,255,.035);border:1px solid rgba(148,163,184,.20);border-radius:16px;padding:12px;min-width:0">{left_html}</div>'
        f'<div class="m9-split-panel" data-anim="fade-right" data-start="{start + 0.15:.2f}" data-dur="{dur:.2f}" '
        f'style="background:rgba(255,255,255,.035);border:1px solid rgba(148,163,184,.20);border-radius:16px;padding:12px;min-width:0">{right_html}</div>'
        f'</div>'
    )


COMPONENT_COVERAGE = [
    ("count_up", "count", "build_count_up"),
    ("bar_horizontal", "bar-h", "dumbbell/ranked_reorder/head_to_head/positional_pairs/timeline"),
    ("bar_vertical", "bar-v", "build_vertical_bars"),
    ("scatter_bubble_reveal", "dot-in", "build_scatter"),
    ("line_draw", "line-draw", "build_last_five_lines/build_reference_line"),
    ("dumbbell_expansion", "dumbbell-bar", "build_dumbbell"),
    ("radar", "radar-poly", "build_radar"),
    ("heatmap", "scale-in", "build_heatmap"),
    ("ranking_reorder", "reorder", "build_ranked_reorder"),
    ("stacked_bars", "width-grow", "build_stacked_bars"),
    ("percentile_fill", "percentile-arc", "build_percentile_fill"),
    ("head_to_head", "bar-h/bar-v", "build_head_to_head"),
    ("quiz_reveal", "quiz-answer", "build_quiz_reveal"),
    ("outlier_spotlight", "spotlight", "build_outlier_spotlight/build_scatter"),
    ("text_reveal", "fade-up", "build_text_reveal/shell copy"),
    ("highlight_tracking", "tracker", "build_highlight_tracker/build_scatter"),
    ("historical_timeline_progression", "dot-in/bar-h", "build_timeline_progression"),
    ("split_screen", "fade-left/fade-right", "build_split_screen"),
    ("reference_line_reveal", "ref-line", "build_reference_line/build_head_to_head/build_last_five_lines"),
]
