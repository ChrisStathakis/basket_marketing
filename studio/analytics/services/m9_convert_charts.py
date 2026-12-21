"""M9.5 native animated stage builders for converted Studio evidence.

Each builder produces native SVG/HTML animated by the existing deterministic M9.4
composition runtime (``data-anim`` attributes, explicit time clock). No source
screenshots, Playwright page captures or real-time animations are used.
"""
from __future__ import annotations

import html
import json
import math
import textwrap

from analytics.services import m4_charts, m9_components
from analytics.services.m9_components import (
    bar_h_attrs,
    bar_v_attrs,
    color_var,
    count_attrs as count_attrs_base,
    esc,
    fade_attrs,
    fmt_num,
    scale,
    svg_open,
    svg_text,
)

VIEW_W = 868
VIEW_H = 700
TOKEN_COLORS = {
    "primary": "var(--m9-primary)", "highlight": "var(--m9-highlight)", "secondary": "var(--m9-secondary)",
    "muted": "var(--m9-muted)", "text": "var(--m9-text)",
    "var(--primary)": "var(--m9-primary)", "var(--highlight)": "var(--m9-highlight)",
    "var(--secondary)": "var(--m9-secondary)", "var(--muted)": "var(--m9-muted)", "var(--text)": "var(--m9-text)",
    "var(--m9-primary)": "var(--m9-primary)", "var(--m9-highlight)": "var(--m9-highlight)",
    "var(--m9-secondary)": "var(--m9-secondary)", "var(--m9-muted)": "var(--m9-muted)", "var(--m9-text)": "var(--m9-text)",
}


class ConvertChartError(ValueError):
    pass


def _color(value, default="var(--primary)"):
    text = str(value or "").strip()
    if not text:
        return default
    if text in TOKEN_COLORS:
        return TOKEN_COLORS[text]
    if text.replace("_", "-") in TOKEN_COLORS:
        return TOKEN_COLORS[text.replace("_", "-")]
    if text in ("var(--m9-primary)", "var(--m9-highlight)", "var(--m9-secondary)", "var(--m9-muted)", "var(--m9-text)", "var(--m9-bg)", "var(--surface)"):
        return text
    if text.upper() in ("#F97316", "#FBBF24", "#38BDF8", "#2DD4BF", "#FB923C", "#60A5FA"):
        return text
    return default


def _display(value, kind="dec1"):
    """Return (display_value, decimals, suffix, signed) for count-up text."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 0.0
    if kind in ("pct0", "pct1", "pct2"):
        decimals = {"pct0": 0, "pct1": 1, "pct2": 2}[kind]
        return number * 100.0, decimals, "%", False
    if kind in ("raw0", "raw1", "raw2"):
        decimals = {"raw0": 0, "raw1": 1, "raw2": 2}[kind]
        return number, decimals, "%", False
    if kind == "int":
        return number, 0, "", False
    if kind == "signed1":
        return number, 1, "", True
    if kind == "signed2":
        return number, 2, "", True
    if kind == "dec2":
        return number, 2, "", False
    if kind == "dec3":
        return number, 3, "", False
    if kind == "minutes":
        return number, 1, "", False
    return number, 1, "", False


def _fmt(value, kind="dec1"):
    try:
        return m4_charts.fmt_value(value, kind)
    except Exception:  # noqa: BLE001
        return str(value)


def nice_domain(values, pad_ratio=0.08, include_zero=False, step_hint=None):
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not vals:
        return (0.0, 1.0), [0.0, 0.5, 1.0]
    lo, hi = min(vals), max(vals)
    if include_zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    span = hi - lo
    if span <= 1e-12:
        span = max(abs(hi) * 0.1, 1.0)
    pad = span * pad_ratio
    lo -= pad
    hi += pad
    if include_zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    step = step_hint or _nice_step((hi - lo) / 4.0)
    lo = math.floor(lo / step) * step
    hi = math.ceil(hi / step) * step
    ticks = []
    cur = lo
    guard = 0
    while cur <= hi + 1e-9 and guard < 12:
        ticks.append(round(cur, 8))
        cur += step
        guard += 1
    return (round(lo, 8), round(hi, 8)), ticks


def _nice_step(raw):
    raw = abs(raw) or 1.0
    power = 10 ** math.floor(math.log10(raw))
    normalized = raw / power
    if normalized <= 1:
        nice = 1
    elif normalized <= 2:
        nice = 2
    elif normalized <= 2.5:
        nice = 2.5
    elif normalized <= 5:
        nice = 5
    else:
        nice = 10
    return nice * power


def _timing(scene, dur):
    tm = scene["timing"]
    speed = max(0.5, min(2.0, float(tm.get("speed", 1.0))))
    vd = float(tm.get("visual_delay", 0.0))
    return {"speed": speed, "vd": vd, "together": tm.get("animation") == "together", "start": min(dur - 0.6, 0.42 + vd), "dur": dur}


def _stagger(n, t, reveal, max_stagger=0.55):
    available = max(0.2, t["dur"] - 0.62 - t["start"] - reveal)
    st = min(max_stagger / t["speed"], available / max(1, n - 1)) if n > 1 else 0.0
    if t["together"]:
        st = min(st, 0.06)
    return max(0.04, st), max(0.35, min(1.25, reveal / t["speed"]))


def _wrap(text, width, max_lines=2):
    text = str(text or "").strip()
    if not text:
        return [""]
    lines = textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False) or [text]
    if len(lines) > max_lines:
        lines = lines[:max_lines - 1] + [" ".join(lines[max_lines - 1:])]
    return lines


# ---------------------------------------------------------------------------
# Paired bars (left/right per subject; zero baseline)
# ---------------------------------------------------------------------------
def build_paired_bars(data: dict, scene: dict, dur: float) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise ConvertChartError("paired bars require rows")
    t = _timing(scene, dur)
    kind = data.get("fmt", "dec3")
    vals = [float(r.get("left") or 0) for r in rows] + [float(r.get("right") or 0) for r in rows]
    dmin = min(0.0, min(vals))
    dmax = max(0.0, max(vals))
    if dmax <= dmin:
        dmax = dmin + 1.0
    pad = (dmax - dmin) * 0.08
    if dmin == 0:
        dmax += pad
    else:
        dmin -= pad if dmin < 0 else 0
        dmax += pad
    step = _nice_step((dmax - dmin) / 4.0)
    dmin = math.floor(dmin / step) * step
    dmax = math.ceil(dmax / step) * step
    ticks = []
    cur = dmin
    while cur <= dmax + 1e-9:
        ticks.append(cur)
        cur += step
    n = len(rows)
    plot_l, plot_r = 214, 612
    vx1, vx2 = 690, 806
    top, bottom = 94, 636
    row_h = (bottom - top) / n
    st, rev = _stagger(n, t, 0.85, 0.42)
    parts = [svg_open()]
    left_label = str(data.get("left_label") or "A")
    right_label = str(data.get("right_label") or "B")
    parts.append(
        f'<g {fade_attrs(t["start"], 0.4)}>'
        f'<circle cx="10" cy="21" r="8" fill="var(--m9-primary)"/>'
        f'{svg_text(26, 30, left_label[:30], size=20, weight=700)}'
        f'<circle cx="446" cy="21" r="8" fill="var(--m9-highlight)"/>'
        f'{svg_text(462, 30, right_label[:30], size=20, weight=700, fill="#CBD5E1")}'
        f'</g>'
    )
    parts.append(
        f'<g {fade_attrs(t["start"] + 0.1, 0.4)}>'
        f'{svg_text(vx1, 68, "LEFT", size=16, weight=800, fill="var(--m9-primary)", anchor="middle")}'
        f'{svg_text(vx2, 68, "RIGHT", size=16, weight=800, fill="var(--m9-highlight)", anchor="middle")}'
        f'</g>'
    )
    grid = [f'<g {fade_attrs(t["start"] + 0.15, 0.4)}>']
    for tick in ticks:
        x = scale(tick, dmin, dmax, plot_l, plot_r)
        grid.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{top - 4}" x2="{x:.2f}" y2="{bottom + 4}"/>')
        grid.append(svg_text(x, bottom + 28, _fmt(tick, kind), size=18, weight=600, fill="var(--m9-muted)", anchor="middle"))
    grid.append(svg_text(plot_r, bottom + 54, str(data.get("scale_label") or "")[:48], size=20, weight=600, fill="var(--m9-muted)", anchor="end"))
    grid.append("</g>")
    parts.extend(grid)
    for i, row in enumerate(rows):
        y = top + i * row_h
        rst = t["start"] + 0.2 + i * st
        mid = y + row_h / 2
        hl = bool(row.get("highlight"))
        parts.append(f'<g data-row-id="{esc(row.get("label", i))}" data-left="{row.get("left")}" data-right="{row.get("right")}">')
        if hl:
            parts.append(f'<rect x="0" y="{y + 2:.2f}" width="868" height="{row_h - 5:.2f}" rx="12" fill="rgba(var(--m9-primary-rgb),.10)" stroke="rgba(var(--m9-primary-rgb),.36)" stroke-width="1.5" {fade_attrs(rst, 0.4)}/>')
        label = str(row.get("label") or "")
        parts.append(svg_text(8, mid + 9, label[:20], size=25, weight=700, cls="m9-disp", attrs=fade_attrs(rst, 0.4)))
        lx = scale(float(row.get("left") or 0), dmin, dmax, plot_l, plot_r)
        rx = scale(float(row.get("right") or 0), dmin, dmax, plot_l, plot_r)
        zero_x = scale(0.0, dmin, dmax, plot_l, plot_r)
        for j, (xval, color, col) in enumerate(((lx, "var(--m9-primary)", "primary"), (rx, "var(--m9-highlight)", "highlight"))):
            by = mid - 22 + j * 25
            parts.append(f'<rect x="{plot_l}" y="{by:.2f}" width="{plot_r - plot_l}" height="18" rx="9" fill="rgba(255,255,255,.055)"/>')
            parts.append(f'<rect x="{min(zero_x, zero_x):.2f}" y="{by:.2f}" width="0" height="18" rx="9" fill="{color}" {bar_h_attrs(zero_x, xval, by, 18, rst + 0.12 + j * 0.08, rev)}/>')
            raw_val = row.get("left") if j == 0 else row.get("right")
            dv, dec, suf, signed = _display(raw_val, kind)
            parts.append(f'<text x="{vx1 if j == 0 else vx2}" y="{by + 16:.1f}" text-anchor="middle" font-size="25" font-weight="700" fill="var(--m9-text)" class="m9-disp" {count_attrs(dv, dec, rst + 0.14 + j * 0.08, rev, signed=signed, suffix=suf, final_text_override=_fmt(raw_val, kind))}>{esc(_fmt(raw_val, kind))}</text>')
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def decimals_for(kind):
    return _display(0, kind)[1]


# count_attrs doesn't accept final_text_override; keep a small wrapper that patches
# the generated attrs to carry the exact source formatting.
def count_attrs(value, decimals: int, start: float, dur: float, *, signed: bool = False, prefix: str = "", suffix: str = "", final_text_override: str | None = None) -> str:
    attrs = count_attrs_base(value, decimals, start, dur, signed=signed, prefix=prefix, suffix=suffix)
    if final_text_override is not None:
        # Use the exact M4 formatted string for the final hold; intermediate
        # count-up frames animate the numeric display toward it.
        import re
        attrs = re.sub(r'data-final-text="[^"]*"', f'data-final-text="{esc(final_text_override)}"', attrs)
        attrs = re.sub(r'data-prefix="[^"]*"', 'data-prefix=""', attrs)
        attrs = re.sub(r'data-suffix="[^"]*"', 'data-suffix=""', attrs)
    return attrs


# ---------------------------------------------------------------------------
# Ranked bars (supports positive and diverging negative values honestly)
# ---------------------------------------------------------------------------
def build_ranked_bars(data: dict, scene: dict, dur: float) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise ConvertChartError("ranked bars require rows")
    t = _timing(scene, dur)
    kind = data.get("fmt", "dec1")
    vals = [float(r.get("value") or 0) for r in rows]
    diverging = bool(data.get("diverging")) or any(v < 0 for v in vals)
    if diverging and (min(vals) < 0 or data.get("diverging")):
        extent = max(abs(min(vals)), abs(max(vals)), 0.1) * 1.08
        dmin, dmax = -extent, extent
    else:
        dmin, dmax = 0.0, max(vals) * 1.08 if max(vals) > 0 else 1.0
    step = _nice_step((dmax - dmin) / 4.0)
    dmin = math.floor(dmin / step) * step
    dmax = math.ceil(dmax / step) * step
    ticks = []
    cur = dmin
    while cur <= dmax + 1e-9:
        ticks.append(cur)
        cur += step
    n = len(rows)
    top = 72
    bottom = 632
    row_h = (bottom - top) / n
    plot_l, plot_r = 238, 690
    value_x = 852
    zero_x = scale(0.0, dmin, dmax, plot_l, plot_r)
    st, rev = _stagger(n, t, 0.9, 0.42)
    parts = [svg_open()]
    parts.append(f'<g {fade_attrs(t["start"], 0.4)}>')
    for tick in ticks:
        x = scale(tick, dmin, dmax, plot_l, plot_r)
        parts.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{top - 14}" x2="{x:.2f}" y2="{bottom + 6}"/>')
        parts.append(svg_text(x, top - 24, _fmt(tick, kind), size=18, weight=600, fill="var(--m9-muted)", anchor="middle"))
    if diverging:
        parts.append(f'<line x1="{zero_x:.2f}" y1="{top - 12}" x2="{zero_x:.2f}" y2="{bottom + 4}" stroke="var(--m9-highlight)" stroke-width="2" stroke-opacity=".55" class="m9-dash"/>')
    parts.append("</g>")
    for i, row in enumerate(rows):
        y = top + i * row_h
        mid = y + row_h / 2
        rst = t["start"] + 0.16 + i * st
        hl = bool(row.get("highlight")) or i == 0
        parts.append(f'<g data-row-id="{esc(row.get("label", i))}" data-value="{row.get("value")}">')
        if hl:
            parts.append(f'<rect x="0" y="{y + 3:.2f}" width="868" height="{row_h - 6:.2f}" rx="12" fill="rgba(var(--m9-highlight-rgb),.08)" stroke="rgba(var(--m9-highlight-rgb),.32)" stroke-width="1.5" {fade_attrs(rst, 0.4)}/>')
        label = str(row.get("label") or "")
        parts.append(svg_text(8, mid - 1, label[:21], size=26, weight=700, cls="m9-disp", attrs=fade_attrs(rst, 0.4)))
        detail = str(row.get("detail") or "")
        if detail:
            parts.append(svg_text(8, mid + 22, detail[:27], size=18, weight=500, fill="var(--m9-muted)", attrs=fade_attrs(rst + 0.06, 0.4)))
        xval = scale(float(row.get("value") or 0), dmin, dmax, plot_l, plot_r)
        bar_color = "var(--m9-highlight)" if hl else "var(--m9-primary)"
        by = mid - 10
        parts.append(f'<rect x="{plot_l}" y="{by:.2f}" width="{plot_r - plot_l}" height="20" rx="10" fill="rgba(255,255,255,.055)"/>')
        parts.append(f'<rect x="{min(zero_x, xval):.2f}" y="{by:.2f}" width="0" height="20" rx="10" fill="{bar_color}" {bar_h_attrs(zero_x, xval, by, 20, rst + 0.12, rev)}/>')
        raw_val = row.get("value")
        dv, dec, suf, signed = _display(raw_val, kind)
        parts.append(f'<text x="{value_x}" y="{mid + 10:.1f}" text-anchor="end" font-size="30" font-weight="700" fill="var(--m9-text)" class="m9-disp" {count_attrs(dv, dec, rst + 0.16, rev, signed=signed, suffix=suf, final_text_override=_fmt(raw_val, kind))}>{esc(_fmt(raw_val, kind))}</text>')
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Record table (native HTML rows; split externally into <=5 row chunks)
# ---------------------------------------------------------------------------
def build_record_table(data: dict, scene: dict, dur: float) -> str:
    columns = data.get("columns") or []
    rows = data.get("rows") or []
    if not columns:
        raise ConvertChartError("record table requires columns")
    t = _timing(scene, dur)
    st, rev = _stagger(max(1, len(rows)), t, 0.55, 0.35)
    head = "".join(f"<th>{esc(str(col))}</th>" for col in columns)
    body = []
    for i, row in enumerate(rows):
        cells = row.get("cells") or []
        tds = []
        for j, cell in enumerate(cells):
            cls = "cv-td-name" if j == 0 else "cv-td-num"
            tds.append(f'<td class="{cls}">{esc(str(cell))}</td>')
        body.append(
            f'<tr class="{"hl" if row.get("highlight") else ""}" data-anim="fade-up" data-start="{t["start"] + 0.12 + i * st:.2f}" data-dur="{rev:.2f}">{"".join(tds)}</tr>'
        )
    return (
        f'<div class="cv-stage cv-table-wrap" data-safe="stage">'
        f'<table class="cv-table"><thead><tr data-anim="fade" data-start="{t["start"]:.2f}" data-dur="0.35">{head}</tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table></div>'
    )


# ---------------------------------------------------------------------------
# Line chart (historical seasons / rolling games / per-game opponents)
# ---------------------------------------------------------------------------
def build_line_chart(data: dict, scene: dict, dur: float) -> str:
    series = [s for s in data.get("series") or [] if s.get("points")]
    x_labels = [str(x) for x in (data.get("x_labels") or [])]
    if not series or not x_labels:
        raise ConvertChartError("line chart requires series and x labels")
    t = _timing(scene, dur)
    kind = data.get("fmt", "dec1")
    band = data.get("band") or None
    all_values = [float(v) for s in series for v in s.get("points") or [] if v is not None]
    y_domain, y_ticks = nice_domain(all_values, 0.14)
    y0, y1 = y_domain
    plot_l, plot_r = 98, 822
    top = 106 if band else 72
    bottom = 548 if band else 560
    n = len(x_labels)
    label_step = max(1, int(data.get("x_label_step") or 1))
    parts = [svg_open()]
    if band:
        bl = str(band.get("left") or "")
        bm = str(band.get("middle") or "")
        br = str(band.get("right") or "")
        parts.append(
            f'<g {fade_attrs(t["start"], 0.45)}>'
            f'<rect x="0" y="0" width="868" height="58" rx="14" fill="rgba(255,255,255,.04)" stroke="rgba(148,163,184,.2)" stroke-width="1.2"/>'
            f'{svg_text(18, 37, bl[:20], size=22, weight=700, cls="m9-disp")}'
            f'{svg_text(434, 37, bm[:36], size=18, weight=800, fill="var(--m9-primary)", anchor="middle")}'
            f'{svg_text(850, 37, br[:20], size=22, weight=700, cls="m9-disp", anchor="end")}'
            f'</g>'
        )
    # legend / series label top strip
    legend_y = 84 if band else 24
    if len(series) > 1 or data.get("legend"):
        lx = 4
        for s in series:
            label = str(s.get("label") or "")
            col = _color(s.get("color"), "var(--primary)")
            parts.append(f'<g {fade_attrs(t["start"] + 0.05, 0.4)}><circle cx="{lx + 8}" cy="{legend_y - 6}" r="7" fill="{col}"/>{svg_text(lx + 22, legend_y, label[:28], size=20, weight=700)}</g>')
            lx += 34 + min(len(label[:28]), 28) * 11 + 22
            if lx > 720:
                break
    else:
        label = str(series[0].get("label") or "")
        if label:
            parts.append(f'<g {fade_attrs(t["start"] + 0.05, 0.4)}><circle cx="12" cy="{legend_y - 6}" r="7" fill="{_color(series[0].get("color"), "var(--primary)")}"/>{svg_text(26, legend_y, label[:44], size=20, weight=700)}</g>')

    def sx(i):
        return plot_l + 24 + (i / max(1, n - 1)) * (plot_r - plot_l - 48)

    def sy(v):
        return top + (bottom - top) - ((float(v) - y0) / max(1e-9, y1 - y0)) * (bottom - top)

    grid = [f'<g {fade_attrs(t["start"] + 0.08, 0.4)}>']
    for tick in y_ticks:
        y = sy(tick)
        grid.append(f'<line class="m9-gridline" x1="{plot_l}" y1="{y:.2f}" x2="{plot_r}" y2="{y:.2f}"/>')
        grid.append(svg_text(plot_l - 14, y + 7, _fmt(tick, kind), size=19, weight=600, fill="var(--m9-muted)", anchor="end"))
    label_indices = list(range(0, n, label_step))
    if label_indices and label_indices[-1] != n - 1:
        # Avoid colliding the final historical label with the previous tick.
        while len(label_indices) > 1 and (n - 1 - label_indices[-1]) < max(2, label_step):
            label_indices.pop()
        if not label_indices or label_indices[-1] != n - 1:
            label_indices.append(n - 1)
    for i, label in enumerate(x_labels):
        x = sx(i)
        grid.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{top}" x2="{x:.2f}" y2="{bottom}" opacity=".45"/>')
        if i in label_indices:
            anchor = "middle"
            if i == 0 and n > 1:
                anchor = "start"
            elif i == n - 1 and n > 1:
                anchor = "end"
            txt = label[:14] if n > 6 else label[:16]
            grid.append(svg_text(x, bottom + 32, txt, size=18, weight=700, fill="var(--m9-muted)", anchor=anchor))
    grid.append(svg_text(plot_r, bottom + 62, str(data.get("x_label") or "")[:42], size=19, weight=700, fill="var(--m9-muted)", anchor="end"))
    grid.append(f'<g transform="translate(30 {top + (bottom - top) / 2:.1f}) rotate(-90)">' + svg_text(0, 0, str(data.get("y_label") or "")[:44], size=19, weight=700, fill="var(--m9-muted)", anchor="middle") + "</g>")
    grid.append("</g>")
    parts.extend(grid)
    # references
    for ref in data.get("references") or []:
        val = ref.get("value")
        if val is None:
            continue
        rv = float(val)
        if not (y0 <= rv <= y1):
            continue
        y = sy(rv)
        col = _color(ref.get("color"), "var(--m9-muted)")
        parts.append(
            f'<line x1="{plot_l}" y1="{y:.2f}" x2="{plot_r}" y2="{y:.2f}" stroke="{col}" stroke-width="2" stroke-dasharray="7 7" opacity=".75" pathLength="1" '
            f'data-anim="ref-line" data-draw="1" data-start="{t["start"] + 0.35:.2f}" data-dur="0.65"/>'
        )
        if ref.get("label"):
            parts.append(svg_text(plot_l + 8, y - 8, str(ref["label"])[:32], size=18, weight=700, fill=col, cls="m9-halo", attrs=fade_attrs(t["start"] + 0.65, 0.4)))
    # series lines and points
    line_dur = max(0.7, min(1.9, 1.8 / t["speed"]))
    for sidx, s in enumerate(series):
        col = _color(s.get("color"), "var(--primary)" if sidx == 0 else "var(--highlight)")
        pts = [(sx(i), sy(v)) for i, v in enumerate(s.get("points") or []) if v is not None]
        if not pts:
            continue
        path = " ".join(("M" if i == 0 else "L") + f"{x:.2f} {y:.2f}" for i, (x, y) in enumerate(pts))
        s_start = t["start"] + 0.2 + sidx * 0.25
        parts.append(
            f'<path d="{path}" fill="none" stroke="{col}" stroke-width="{6 if s.get("highlight", True) else 4}" stroke-linecap="round" '
            f'stroke-linejoin="round" pathLength="1" data-anim="line-draw" data-start="{s_start:.2f}" data-dur="{line_dur:.2f}"/>'
        )
        count = len(pts)
        for i, (x, y) in enumerate(pts):
            p_start = s_start + 0.15 + (line_dur - 0.35) * (i / max(1, count - 1))
            parts.append(f'<circle class="m9-dot" cx="{x:.2f}" cy="{y:.2f}" r="{7 if i == count - 1 else 5}" fill="{col}" stroke="var(--m9-bg)" stroke-width="2.5" data-anim="dot-in" data-start="{p_start:.2f}" data-dur="0.35"/>')
            # label last point value (final values explicitly shown); for <=10 points on single series label all? keep clean: final + first/last only.
            if i == count - 1 or (count <= 6 and i == 0):
                val = (s.get("points") or [])[i]
                ly = y - 20 if y > top + 40 else y + 34
                parts.append(svg_text(x, ly, _fmt(val, kind), size=22 if i == count - 1 else 19, weight=800 if i == count - 1 else 600, fill=col if i == count - 1 else "#CBD5E1", anchor="middle", cls="m9-disp m9-halo", attrs=fade_attrs(p_start + 0.1, 0.35)))
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Range bars (low-high range + mean dot)
# ---------------------------------------------------------------------------
def build_range_bars(data: dict, scene: dict, dur: float) -> str:
    rows = data.get("rows") or []
    if not rows:
        raise ConvertChartError("range bars require rows")
    t = _timing(scene, dur)
    kind = data.get("fmt", "signed1")
    lows = [float(r.get("low") or 0) for r in rows]
    highs = [float(r.get("high") or 0) for r in rows]
    means = [float(r.get("mean") or 0) for r in rows]
    d0, d1 = min(lows + [0.0]), max(highs + [0.0])
    if d1 <= d0:
        d1 = d0 + 1
    pad = (d1 - d0) * 0.06
    d0 -= pad
    d1 += pad
    step = _nice_step((d1 - d0) / 4.0)
    d0 = math.floor(d0 / step) * step
    d1 = math.ceil(d1 / step) * step
    ticks = []
    cur = d0
    while cur <= d1 + 1e-9:
        ticks.append(cur)
        cur += step
    n = len(rows)
    top, bottom = 110, 620
    row_h = (bottom - top) / n
    plot_l, plot_r = 236, 706
    vx = 852
    zero_x = scale(0.0, d0, d1, plot_l, plot_r)
    st, rev = _stagger(n, t, 0.8, 0.42)
    parts = [svg_open()]
    parts.append(f'<g {fade_attrs(t["start"], 0.4)}><rect x="0" y="10" width="16" height="5" rx="2.5" fill="var(--m9-muted)" opacity=".7"/>{svg_text(26, 24, "Game range (low–high)", size=20, weight=600, fill="var(--m9-muted)")}<circle cx="310" cy="18" r="8" fill="var(--m9-highlight)"/>{svg_text(326, 24, "Mean", size=20, weight=600, fill="var(--m9-muted)")}</g>')
    parts.append(f'<g {fade_attrs(t["start"] + 0.1, 0.4)}>')
    for tick in ticks:
        x = scale(tick, d0, d1, plot_l, plot_r)
        parts.append(f'<line class="m9-gridline" x1="{x:.2f}" y1="{top - 10}" x2="{x:.2f}" y2="{bottom + 6}"/>')
        parts.append(svg_text(x, bottom + 30, _fmt(tick, kind), size=18, weight=600, fill="var(--m9-muted)", anchor="middle"))
    if d0 < 0 < d1:
        parts.append(f'<line x1="{zero_x:.2f}" y1="{top - 10}" x2="{zero_x:.2f}" y2="{bottom + 4}" stroke="var(--m9-highlight)" stroke-width="2" stroke-opacity=".55" class="m9-dash"/>')
    parts.append("</g>")
    for i, row in enumerate(rows):
        mid = top + i * row_h + row_h / 2
        rst = t["start"] + 0.2 + i * st
        low_x = scale(float(row.get("low") or 0), d0, d1, plot_l, plot_r)
        high_x = scale(float(row.get("high") or 0), d0, d1, plot_l, plot_r)
        mean_x = scale(float(row.get("mean") or 0), d0, d1, plot_l, plot_r)
        parts.append(f'<g data-row-id="{esc(row.get("label", i))}" data-mean="{row.get("mean")}" data-low="{row.get("low")}" data-high="{row.get("high")}">')
        if row.get("highlight"):
            parts.append(f'<rect x="0" y="{mid - 34:.2f}" width="868" height="68" rx="12" fill="rgba(var(--m9-highlight-rgb),.07)" stroke="rgba(var(--m9-highlight-rgb),.28)" stroke-width="1.5" {fade_attrs(rst, 0.4)}/>')
        parts.append(svg_text(8, mid + 9, str(row.get("label") or "")[:22], size=26, weight=700, cls="m9-disp", attrs=fade_attrs(rst, 0.4)))
        parts.append(f'<rect x="{plot_l}" y="{mid - 2:.2f}" width="{plot_r - plot_l}" height="4" rx="2" fill="rgba(255,255,255,.06)"/>')
        parts.append(f'<rect x="{min(low_x, high_x):.2f}" y="{mid - 6:.2f}" width="0" height="12" rx="6" fill="var(--m9-secondary)" {bar_h_attrs(low_x, high_x, mid - 6, 12, rst + 0.12, rev)}/>')
        parts.append(f'<circle class="m9-dot" cx="{mean_x:.2f}" cy="{mid:.2f}" r="11" fill="var(--m9-highlight)" stroke="var(--m9-bg)" stroke-width="2.5" data-anim="dot-in" data-start="{rst + 0.3:.2f}" data-dur="0.4"/>')
        parts.append(svg_text(vx, mid + 10, _fmt(row.get("mean"), kind), size=28, weight=700, fill="var(--m9-text)", anchor="end", cls="m9-disp", attrs=fade_attrs(rst + 0.25, 0.4)))
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Slope (before vs after)
# ---------------------------------------------------------------------------
def build_slope(data: dict, scene: dict, dur: float) -> str:
    rows = [r for r in data.get("rows") or [] if r.get("before") is not None and r.get("after") is not None]
    if not rows:
        raise ConvertChartError("slope requires before/after rows")
    t = _timing(scene, dur)
    kind = data.get("fmt", "dec1")
    vals = [float(r["before"]) for r in rows] + [float(r["after"]) for r in rows]
    y_domain, y_ticks = nice_domain(vals, 0.16)
    y0, y1 = y_domain
    x_before, x_after = 258, 610
    top, bottom = 104, 586
    parts = [svg_open()]
    parts.append(f'<g {fade_attrs(t["start"], 0.4)}>')
    for tick in y_ticks:
        y = top + (bottom - top) - ((tick - y0) / max(1e-9, y1 - y0)) * (bottom - top)
        parts.append(f'<line class="m9-gridline" x1="{x_before}" y1="{y:.2f}" x2="{x_after}" y2="{y:.2f}" opacity=".65"/>')
        parts.append(svg_text(x_before - 16, y + 7, _fmt(tick, kind), size=18, weight=600, fill="var(--m9-muted)", anchor="end"))
    parts.append(svg_text(x_before, 42, str(data.get("before_label") or "Before")[:22], size=22, weight=800, fill="var(--m9-muted)", anchor="middle"))
    parts.append(svg_text(x_after, 42, str(data.get("after_label") or "After")[:22], size=22, weight=800, fill="var(--m9-muted)", anchor="middle"))
    parts.append(f'<line x1="{x_before}" y1="{top}" x2="{x_before}" y2="{bottom}" class="m9-gridline"/>')
    parts.append(f'<line x1="{x_after}" y1="{top}" x2="{x_after}" y2="{bottom}" class="m9-gridline"/>')
    parts.append("</g>")

    def sy(v):
        return top + (bottom - top) - ((float(v) - y0) / max(1e-9, y1 - y0)) * (bottom - top)

    highlights = [r for r in rows if r.get("highlight")]
    label_highlights = highlights[:4]
    line_dur = max(0.55, min(1.2, 0.9 / t["speed"]))
    for i, row in enumerate(rows):
        x1, y1p = x_before, sy(row["before"])
        x2, y2p = x_after, sy(row["after"])
        hl = bool(row.get("highlight"))
        col = "var(--m9-highlight)" if hl else "var(--m9-primary)"
        st = t["start"] + 0.18 + i * min(0.14, 0.9 / max(1, len(rows)))
        parts.append(
            f'<line x1="{x1}" y1="{y1p:.2f}" x2="{x2}" y2="{y2p:.2f}" stroke="{col}" stroke-width="{5 if hl else 2.5}" opacity="{1 if hl else .38}" '
            f'stroke-linecap="round" pathLength="1" data-anim="line-draw" data-start="{st:.2f}" data-dur="{line_dur:.2f}"/>'
        )
        parts.append(f'<circle cx="{x1}" cy="{y1p:.2f}" r="{7 if hl else 4}" fill="{col}" stroke="var(--m9-bg)" stroke-width="2" data-anim="dot-in" data-start="{st + 0.1:.2f}" data-dur="0.3"/>')
        parts.append(f'<circle cx="{x2}" cy="{y2p:.2f}" r="{7 if hl else 4}" fill="{col}" stroke="var(--m9-bg)" stroke-width="2" data-anim="dot-in" data-start="{st + line_dur * 0.6:.2f}" data-dur="0.3"/>')
        if row in label_highlights:
            label = str(row.get("short_label") or row.get("label") or "")[:18]
            parts.append(svg_text(x1 - 16, y1p + 6, label, size=21, weight=800, fill="var(--m9-text)", anchor="end", cls="m9-halo", attrs=fade_attrs(st + 0.15, 0.4)))
            parts.append(svg_text(x1 - 16, y1p + 28, _fmt(row["before"], kind), size=18, weight=600, fill="var(--m9-muted)", anchor="end", cls="m9-halo", attrs=fade_attrs(st + 0.2, 0.4)))
            parts.append(svg_text(x2 + 16, y2p + 6, _fmt(row["after"], kind), size=22, weight=800, fill="var(--m9-highlight)", anchor="start", cls="m9-halo", attrs=fade_attrs(st + line_dur * 0.6 + 0.1, 0.4)))
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Multi-profile radar (percentiles, native polygon animation)
# ---------------------------------------------------------------------------
def build_radar_convert(data: dict, scene: dict, dur: float) -> str:
    axes = [str(a) for a in data.get("axes") or []]
    profiles = data.get("profiles") or []
    if len(axes) < 3 or not profiles:
        raise ConvertChartError("radar requires at least three axes and a profile")
    t = _timing(scene, dur)
    cx, cy, radius = 434.0, 376.0, 208.0
    count = len(axes)
    angles = [-math.pi / 2 + 2 * math.pi * i / count for i in range(count)]
    max_value = float(data.get("max", 100) or 100)

    def pt(i, value):
        frac = max(0.0, min(max_value, float(value))) / max_value
        return cx + math.cos(angles[i]) * radius * frac, cy + math.sin(angles[i]) * radius * frac

    parts = [svg_open()]
    # legend top
    lx = 10
    for pidx, prof in enumerate(profiles[:2]):
        col = _color(prof.get("color"), "var(--primary)" if pidx == 0 else "var(--highlight)")
        parts.append(f'<g {fade_attrs(t["start"], 0.4)}><circle cx="{lx + 8}" cy="20" r="8" fill="{col}"/>{svg_text(lx + 24, 27, str(prof.get("label") or "")[:26], size=21, weight=700)}</g>')
        lx += 240
    parts.append(f'<g {fade_attrs(t["start"] + 0.05, 0.4)}>')
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{cx + math.cos(a) * radius * ring:.2f},{cy + math.sin(a) * radius * ring:.2f}" for a in angles)
        parts.append(f'<polygon points="{pts}" fill="none" class="m9-gridline"/>')
    for i, a in enumerate(angles):
        ex, ey = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.2f}" y2="{ey:.2f}" class="m9-gridline"/>')
        lx2, ly2 = cx + math.cos(a) * (radius + 44), cy + math.sin(a) * (radius + 44)
        anchor = "middle" if abs(math.cos(a)) < 0.35 else ("start" if math.cos(a) > 0 else "end")
        parts.append(svg_text(lx2, ly2 + 7, axes[i][:18], size=19, weight=700, fill="var(--m9-muted)", anchor=anchor))
    parts.append("</g>")
    for pidx, prof in enumerate(profiles[:2]):
        values = prof.get("values") or []
        col = _color(prof.get("color"), "var(--primary)" if pidx == 0 else "var(--highlight)")
        pts = [pt(i, values[i] if i < len(values) else 0) for i in range(count)]
        pts_json = json.dumps([[round(x, 2), round(y, 2)] for x, y in pts], separators=(",", ":"))
        st = t["start"] + 0.25 + pidx * 0.3
        d = max(0.7, min(1.4, 1.1 / t["speed"]))
        parts.append(
            f'<polygon points="{cx},{cy}" fill="{col}" fill-opacity=".16" stroke="{col}" stroke-width="4" stroke-linejoin="round" opacity="0" '
            f'data-anim="radar-poly" data-start="{st:.2f}" data-dur="{d:.2f}" data-cx="{cx:.1f}" data-cy="{cy:.1f}" data-points="{esc(pts_json)}"/>'
        )
        for i, (x, y) in enumerate(pts):
            parts.append(f'<circle class="m9-dot" cx="{x:.2f}" cy="{y:.2f}" r="6" fill="{col}" stroke="var(--m9-bg)" stroke-width="2.5" data-anim="dot-in" data-start="{st + 0.25 + i * 0.04:.2f}" data-dur="0.35"/>')
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Profile cards (player comparison peak profiles, percentile bars)
# ---------------------------------------------------------------------------
def build_profile_cards(data: dict, scene: dict, dur: float) -> str:
    profiles = data.get("profiles") or []
    if not profiles:
        raise ConvertChartError("profile cards require profiles")
    t = _timing(scene, dur)
    profiles = profiles[:2]
    n = len(profiles)
    gap = 18
    panel_w = (868 - gap * (n - 1)) / n
    parts = [svg_open()]
    for pidx, prof in enumerate(profiles):
        x0 = pidx * (panel_w + gap)
        st = t["start"] + pidx * 0.16
        col = "var(--m9-primary)" if pidx == 0 else "var(--m9-highlight)"
        parts.append(f'<g data-profile="{esc(prof.get("mark", ""))}" {fade_attrs(st, 0.45)}>')
        parts.append(f'<rect x="{x0:.2f}" y="0" width="{panel_w:.2f}" height="690" rx="18" class="m9-panel"/>')
        parts.append(f'<rect x="{x0 + 16:.2f}" y="16" width="58" height="34" rx="8" fill="rgba(var(--m9-primary-rgb),.16)" stroke="rgba(var(--m9-primary-rgb),.4)"/>')
        parts.append(svg_text(x0 + 45, 40, str(prof.get("mark") or "")[:4], size=20, weight=800, fill="var(--m9-primary)", anchor="middle", cls="m9-disp"))
        parts.append(svg_text(x0 + 86, 40, str(prof.get("name") or "")[:24], size=25, weight=800, cls="m9-disp"))
        parts.append(svg_text(x0 + 16, 76, str(prof.get("subtitle") or "")[:34], size=18, weight=500, fill="var(--m9-muted)"))
        stats = (prof.get("stats") or [])[:6]
        row_h = 90
        y_start = 102
        for si, stat in enumerate(stats):
            yy = y_start + si * row_h
            parts.append(f'<g data-stat="{esc(stat.get("label", ""))}">')
            parts.append(svg_text(x0 + 16, yy + 18, str(stat.get("label") or "")[:24], size=16, weight=700, fill="var(--m9-muted)"))
            parts.append(svg_text(x0 + panel_w - 16, yy + 20, str(stat.get("value") or "")[:12], size=27, weight=800, fill="var(--m9-text)", anchor="end", cls="m9-disp"))
            track_x, track_w = x0 + 16, panel_w - 32
            parts.append(f'<rect x="{track_x:.2f}" y="{yy + 38}" width="{track_w:.2f}" height="16" rx="8" fill="rgba(255,255,255,.08)"/>')
            pct = max(0.0, min(100.0, float(stat.get("percentile") or 0)))
            parts.append(f'<rect x="{track_x:.2f}" y="{yy + 38}" width="0" height="16" rx="8" fill="{col}" data-anim="width-grow" data-start="{st + 0.25 + si * 0.08:.2f}" data-dur="0.55" data-x="{track_x:.2f}" data-y="{yy + 38}" data-width="{track_w * pct / 100:.2f}" data-height="16"/>')
            parts.append(svg_text(x0 + 16, yy + 76, f"Percentile {pct:.0f}", size=15, weight=600, fill="var(--m9-muted)"))
            parts.append("</g>")
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# HTML-native list/card components
# ---------------------------------------------------------------------------
def _timing_attrs(start, dur):
    return f'data-anim="fade-up" data-start="{start:.2f}" data-dur="{dur:.2f}"'


def build_similarity(data: dict, scene: dict, dur: float) -> str:
    target = data.get("target") or {}
    matches = data.get("matches") or []
    if not target or not matches:
        raise ConvertChartError("similarity requires target and matches")
    t = _timing(scene, dur)
    st, rev = _stagger(max(1, len(matches)), t, 0.5, 0.3)
    stat_html = "".join(f'<span class="cv-sim-stat"><b>{esc(str(item.get("value") or ""))}</b>{esc(str(item.get("label") or ""))}</span>' for item in (target.get("stats") or [])[:8])
    rows_html = []
    for idx, m in enumerate(matches[:6], start=1):
        shared = " · ".join(f'{item.get("label")}: {item.get("value")}' for item in (m.get("shared") or [])[:3])
        rows_html.append(
            f'<div class="cv-sim-row" {_timing_attrs(t["start"] + 0.22 + (idx - 1) * st, rev)}>'
            f'<span class="cv-sim-rank">{idx:02d}</span>'
            f'<div class="cv-sim-main"><b>{esc(str(m.get("name") or "")[:44])}</b><small>{esc(shared[:110])}</small></div>'
            f'<span class="cv-sim-score">{esc(str(m.get("score") or ""))}</span></div>'
        )
    return (
        f'<div class="cv-stage cv-sim" data-safe="stage">'
        f'<div class="cv-sim-target" {_timing_attrs(t["start"], 0.45)}>'
        f'<span class="cv-mark">{esc(str(target.get("mark") or "")[:4])}</span>'
        f'<div class="cv-sim-target-main"><b>{esc(str(target.get("name") or "")[:40])}</b><small>{esc(str(target.get("subtitle") or "")[:60])}</small></div>'
        f'<div class="cv-sim-stats">{stat_html}</div></div>'
        f'<div class="cv-sim-list">{"".join(rows_html)}</div></div>'
    )


def build_category_combo(data: dict, scene: dict, dur: float) -> str:
    categories = data.get("categories") or []
    if not categories:
        raise ConvertChartError("category combo requires categories")
    t = _timing(scene, dur)
    st, rev = _stagger(len(categories), t, 0.5, 0.3)
    rows = []
    for i, item in enumerate(categories[:7]):
        rows.append(
            f'<div class="cv-cat-row" {_timing_attrs(t["start"] + 0.12 + i * st, rev)}>'
            f'<span class="cv-cat-label">{esc(str(item.get("label") or "")[:30])}</span>'
            f'<span class="cv-cat-winner"><b>{esc(str(item.get("winner") or "")[:30])}</b><small>{esc(str(item.get("team") or "")[:26])}</small></span>'
            f'<span class="cv-cat-value">{esc(str(item.get("value") or ""))}</span></div>'
        )
    return f'<div class="cv-stage cv-categories" data-safe="stage">{"".join(rows)}</div>'


def build_small_multiple(data: dict, scene: dict, dur: float) -> str:
    cards = data.get("cards") or []
    if not cards:
        raise ConvertChartError("small multiple requires cards")
    t = _timing(scene, dur)
    st, rev = _stagger(len(cards), t, 0.5, 0.22)
    items = []
    for i, card in enumerate(cards[:12]):
        items.append(
            f'<div class="cv-small-card {"hl" if card.get("highlight") else ""}" {_timing_attrs(t["start"] + 0.1 + i * st, rev)}>'
            f'<span class="cv-small-team">{esc(str(card.get("team") or "")[:22])}</span>'
            f'<b class="cv-small-value">{esc(str(card.get("value") or ""))}</b>'
            f'<span class="cv-small-label">{esc(str(card.get("label") or "")[:26])}</span></div>'
        )
    return f'<div class="cv-stage cv-small-grid" data-safe="stage">{"".join(items)}</div>'


def _clean_answer(text: str) -> str:
    import re
    plain = re.sub(r"<[^>]+>", "", str(text or ""))
    return html.unescape(plain).strip()


def build_quiz(data: dict, scene: dict, dur: float, *, reveal: bool = False) -> str:
    t = _timing(scene, dur)
    kind = data.get("kind", "quiz_reveal")
    answer = _clean_answer(data.get("answer_text") or "")
    if kind == "clue_reveal" or data.get("clues"):
        clues = [str(c) for c in data.get("clues") or []]
        st, rev = _stagger(max(1, len(clues)), t, 0.55, 0.4)
        clue_html = []
        for i, clue in enumerate(clues[:4]):
            clue_html.append(f'<div class="cv-clue" {_timing_attrs(t["start"] + 0.12 + i * st, rev)}><span>{i + 1:02d}</span><p>{esc(clue[:190])}</p></div>')
        if reveal:
            ans = f'<div class="cv-answer" data-anim="fade-up" data-start="{t["start"] + 0.9:.2f}" data-dur="0.55"><span>ANSWER</span><b>{esc(answer[:150])}</b></div>'
            return f'<div class="cv-stage cv-clues cv-quiz-reveal" data-safe="stage"><div class="cv-clues-list">{"".join(clue_html)}</div>{ans}</div>'
        return f'<div class="cv-stage cv-clues" data-safe="stage"><div class="cv-clues-list">{"".join(clue_html)}</div><div class="cv-quiz-hint" {_timing_attrs(t["start"] + 1.0, 0.4)}>Answer revealed in the next scene</div></div>'
    left = data.get("left") or {}
    right = data.get("right") or {}
    if not left or not right:
        raise ConvertChartError("quiz reveal requires left and right cards")
    st, rev = _stagger(max(len(left.get("stats") or []), len(right.get("stats") or [])), t, 0.5, 0.3)

    def card_html(payload):
        stats = []
        for i, item in enumerate((payload.get("stats") or [])[:6]):
            stats.append(f'<div class="cv-quiz-stat" {_timing_attrs(t["start"] + 0.15 + i * st, rev)}><span>{esc(str(item.get("label") or "")[:24])}</span><b>{esc(str(item.get("value") or "")[:14])}</b></div>')
        return f'<div class="cv-quiz-card"><h3>{esc(str(payload.get("label") or "Player")[:28])}</h3>{"".join(stats)}</div>'

    cards = f'<div class="cv-quiz-grid">{card_html(left)}<div class="cv-quiz-vs" {_timing_attrs(t["start"] + 0.2, 0.4)}>VS</div>{card_html(right)}</div>'
    if reveal:
        return f'<div class="cv-stage cv-quiz cv-quiz-reveal" data-safe="stage">{cards}<div class="cv-answer" data-anim="fade-up" data-start="{t["start"] + 0.9:.2f}" data-dur="0.55"><span>ANSWER</span><b>{esc(answer[:170])}</b></div></div>'
    return f'<div class="cv-stage cv-quiz" data-safe="stage">{cards}<div class="cv-quiz-hint" {_timing_attrs(t["start"] + 1.0, 0.4)}>Identities revealed in the next scene</div></div>'


def build_text_list(data: dict, scene: dict, dur: float) -> str:
    items = data.get("items") or []
    if not items:
        raise ConvertChartError("text list requires items")
    t = _timing(scene, dur)
    st, rev = _stagger(len(items), t, 0.55, 0.4)
    rows = []
    for i, item in enumerate(items[:6]):
        if isinstance(item, dict):
            mark = str(item.get("mark") or item.get("label") or f"{i + 1:02d}")
            title = str(item.get("title") or item.get("value") or "")
            detail = str(item.get("detail") or item.get("sub") or "")
            text = f'<b>{esc(title[:80])}</b>' + (f'<small>{esc(detail[:100])}</small>' if detail else '')
        else:
            mark = f"{i + 1:02d}"
            text = f'<b>{esc(str(item)[:180])}</b>'
        rows.append(f'<div class="cv-list-row" {_timing_attrs(t["start"] + 0.12 + i * st, rev)}><span>{esc(mark[:8])}</span><div>{text}</div></div>')
    return f'<div class="cv-stage cv-list" data-safe="stage">{"".join(rows)}</div>'


def build_stat_hero(data: dict, scene: dict, dur: float) -> str:
    """One evidence stat hero: native count-up + context + supporting real findings."""
    t = _timing(scene, dur)
    value = data.get("value")
    if value is None:
        raise ConvertChartError("stat_hero requires an evidence value")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ConvertChartError("stat_hero value must be numeric") from exc
    display = str(data.get("display") or str(value))
    import re as _re
    m = _re.search(r"[-+]?\d+(?:\.(\d+))?", display)
    decimals = len(m.group(1)) if (m and m.group(1)) else 0
    prefix = display[:m.start()] if m else ""
    suffix = display[m.end():] if m else ""
    signed = bool(m and m.group(0).startswith("+"))
    lines = [str(x) for x in (data.get("lines") or []) if str(x).strip()][:3]
    parts = ['<div class="cv-stat-hero" data-safe="stage">']
    parts.append(f'<div class="cv-stat-label" data-anim="fade-up" data-start="{t["start"]:.2f}" data-dur="0.42">{esc(str(data.get("label") or "")[:54])}</div>')
    attrs = count_attrs(number, decimals, t["start"] + 0.12, max(0.55, min(1.25, 1.0 / t["speed"])), signed=signed, prefix=prefix, suffix=suffix, final_text_override=display)
    parts.append(f'<div class="cv-stat-value" data-anim="fade-up" data-start="{t["start"] + 0.18:.2f}" data-dur="0.45"><span {attrs}>{esc(display)}</span></div>')
    if data.get("context"):
        parts.append(f'<div class="cv-stat-context" data-anim="fade-up" data-start="{t["start"] + 0.36:.2f}" data-dur="0.46">{esc(str(data["context"])[:150])}</div>')
    if lines:
        parts.append('<div class="cv-stat-lines">')
        for i, line in enumerate(lines):
            parts.append(f'<div class="cv-stat-line" data-anim="fade-up" data-start="{t["start"] + 0.55 + i * 0.14:.2f}" data-dur="0.42"><span>{i + 1:02d}</span><p>{esc(line[:118])}</p></div>')
        parts.append("</div>")
    parts.append("</div>")
    return "".join(parts)


def build_histogram(data: dict, scene: dict, dur: float) -> str:
    """Native animated distribution histogram for exact game-log scoring CV."""
    bins = data.get("bins") or []
    if not bins:
        raise ConvertChartError("histogram requires bins")
    t = _timing(scene, dur)
    counts = [float(b.get("count") or 0) for b in bins]
    y_max = max(counts + [1.0])
    step = _nice_step(y_max / 4.0)
    y_top = max(step, math.ceil(y_max / step) * step)
    ticks = []
    cur = 0.0
    while cur <= y_top + 1e-9 and len(ticks) < 8:
        ticks.append(round(cur, 6))
        cur += step
    n = len(bins)
    plot_l, plot_r, plot_t, plot_b = 88, 838, 94, 574
    slot = (plot_r - plot_l) / max(1, n)
    bar_w = min(76.0, slot * 0.68)
    base_y = scale(0.0, 0.0, y_top, plot_b, plot_t)
    parts = [svg_open()]
    if data.get("note"):
        parts.append(svg_text(0, 26, str(data["note"])[:80], size=19, weight=600, fill="var(--m9-muted)", attrs=fade_attrs(t["start"], 0.4)))
    grid = [f'<g {fade_attrs(t["start"] + 0.08, 0.45)}>']
    for tick in ticks:
        y = scale(tick, 0.0, y_top, plot_b, plot_t)
        grid.append(f'<line class="m9-gridline" x1="{plot_l}" y1="{y:.2f}" x2="{plot_r}" y2="{y:.2f}"/>')
        grid.append(svg_text(plot_l - 14, y + 7, m4_charts.fmt_value(tick, "int"), size=20, weight=600, fill="var(--m9-muted)", anchor="end"))
    grid.append(f'<line x1="{plot_l}" y1="{base_y:.2f}" x2="{plot_r}" y2="{base_y:.2f}" stroke="var(--m9-muted)" stroke-width="2"/>')
    grid.append(svg_text(plot_r, 640, str(data.get("x_label") or "SCORING COEFFICIENT OF VARIATION (SD / MEAN)")[:58], size=20, weight=700, fill="var(--m9-muted)", anchor="end"))
    grid.append(f'<g transform="translate(24 {plot_t + (plot_b - plot_t) / 2:.1f}) rotate(-90)">' + svg_text(0, 0, str(data.get("y_label") or "PLAYERS")[:40], size=21, weight=700, fill="var(--m9-muted)", anchor="middle") + "</g>")
    grid.append("</g>")
    parts.extend(grid)
    st, rev = _stagger(n, t, 0.85, 0.42)
    for i, item in enumerate(bins):
        cx = plot_l + slot * (i + 0.5)
        count = float(item.get("count") or 0)
        top_y = scale(count, 0.0, y_top, plot_b, plot_t)
        hl = bool(item.get("highlight"))
        col = "var(--m9-highlight)" if hl else "var(--m9-primary)"
        rs = t["start"] + 0.18 + i * st
        x0 = cx - bar_w / 2.0
        parts.append(f'<g data-bin="{esc(item.get("label", ""))}" data-count="{int(round(count))}" data-highlight="{1 if hl else 0}">')
        if hl:
            parts.append(f'<rect x="{cx - slot * 0.46:.2f}" y="{plot_t - 8:.2f}" width="{slot * 0.92:.2f}" height="{plot_b - plot_t + 12:.2f}" rx="12" fill="rgba(var(--m9-highlight-rgb),.08)" stroke="rgba(var(--m9-highlight-rgb),.42)" stroke-width="1.5" {fade_attrs(rs, 0.4)}/>')
        parts.append(f'<rect x="{x0:.2f}" y="{top_y:.2f}" width="{bar_w:.2f}" height="0" rx="8" fill="{col}" data-anim="bar-v" {bar_v_attrs(x0, bar_w, base_y, top_y, rs, rev)}/>')
        label_y = max(plot_t - 14, top_y - 14)
        parts.append(f'<text x="{cx:.2f}" y="{label_y:.2f}" text-anchor="middle" font-size="26" font-weight="800" fill="{"var(--m9-highlight)" if hl else "var(--m9-text)"}" class="m9-disp" {count_attrs(count, 0, rs + 0.1, rev, final_text_override=f"{int(round(count))}")}>{int(round(count))}</text>')
        parts.append(svg_text(cx, plot_b + 32, str(item.get("label") or "")[:14], size=19, weight=700 if hl else 600, fill="var(--m9-text)" if hl else "var(--m9-muted)", anchor="middle", attrs=fade_attrs(rs + 0.05, 0.4)))
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


STAGE_BUILDERS = {
    "stat_hero": build_stat_hero,
    "histogram": build_histogram,
    "paired_bars": build_paired_bars,
    "ranked_bars": build_ranked_bars,
    "record_table": build_record_table,
    "line_chart": build_line_chart,
    "range_bars": build_range_bars,
    "slope": build_slope,
    "radar": build_radar_convert,
    "profile_cards": build_profile_cards,
    "similarity": build_similarity,
    "category_combo": build_category_combo,
    "small_multiple": build_small_multiple,
    "text_list": build_text_list,
}


def build_stage(stage: dict, scene: dict, dur: float) -> str:
    stype = stage.get("type")
    data = stage.get("data") or {}
    if stype == "ranking_race":
        t = _timing(scene, dur)
        reorder_dur = max(0.9, min(1.8, 1.5 / t["speed"]))
        reorder_start = max(t["start"] + 3.2, t["dur"] - reorder_dur - 1.4)
        timing = {"start": t["start"], "grow_dur": max(0.55, min(1.3, 1.1 / t["speed"])), "stagger": max(0.05, min(0.18, 0.14 / t["speed"])), "reorder_start": reorder_start, "reorder_dur": reorder_dur}
        try:
            return m9_components.build_ranked_reorder(data, timing)
        except Exception as exc:  # noqa: BLE001
            raise ConvertChartError(f"ranking race could not render: {exc}") from exc
    if stype == "histogram":
        return build_histogram(data, scene, dur)
    if stype == "scatter":
        highlights_n = max(1, len(data.get("highlights") or []))
        return m9_components.build_scatter(data, _scatter_timing(scene, dur, highlights_n))
    if stype == "stacked_share":
        rows = data.get("rows") or []
        t = _timing(scene, dur)
        st, rev = _stagger(len(rows), t, 0.8, 0.45)
        norm_rows = []
        for row in rows:
            segs = []
            vals = row.get("values") or {}
            total = sum(float(vals.get(seg.get("key")) or 0) for seg in data.get("segments") or []) or 1.0
            for seg in data.get("segments") or []:
                segs.append({"label": seg.get("label", ""), "value": float(vals.get(seg.get("key")) or 0) / total, "color": seg.get("color", "var(--primary)")})
            norm_rows.append({"label": row.get("label", ""), "segments": segs})
        # build_stacked_bars uses fixed vertical layout; it supports up to 3 rows comfortably
        return m9_components.build_stacked_bars({"rows": norm_rows}, {"start": t["start"], "dur": rev, "stagger": st})
    if stype == "vertical_bars":
        t = _timing(scene, dur)
        rows = data.get("rows") or []
        st, rev = _stagger(len(rows), t, 0.85, 0.4)
        return m9_components.build_vertical_bars(data, {"start": t["start"], "dur": rev, "stagger": st})
    if stype == "head_to_head":
        t = _timing(scene, dur)
        return m9_components.build_head_to_head(data, {"start": t["start"], **data.get("timing_overrides", {})})
    if stype == "positional_pairs":
        t = _timing(scene, dur)
        rows_n = len((data.get("panels") or [{}])[0].get("rows") or [3])
        st, rev = _stagger(rows_n, t, 0.85, 0.75)
        return m9_components.build_positional_pairs(data, {"start": t["start"], "reveal": rev, "stagger": st})
    if stype == "recent_form":
        t = _timing(scene, dur)
        draw_dur = max(0.8, min(1.9, 1.8 / t["speed"]))
        panel_delay = max(0.6, min(2.4 / t["speed"], t["dur"] - t["start"] - draw_dur - 0.9))
        if t["together"]:
            panel_delay = min(panel_delay, 0.55)
        return m9_components.build_last_five_lines(data, {"start": t["start"], "draw_dur": draw_dur, "panel_delay": panel_delay})
    if stype == "quiz":
        return build_quiz(data, scene, dur, reveal=False)
    if stype == "reveal":
        return build_quiz(data, scene, dur, reveal=True)
    builder = STAGE_BUILDERS.get(stype)
    if builder is None:
        raise ConvertChartError(f"Unsupported converted stage type: {stype}")
    return builder(data, scene, dur)


def _scatter_timing(scene, dur, highlights_n: int = 1):
    t = _timing(scene, dur)
    reveal_dur = max(1.0, min(2.6, 2.0 / t["speed"]))
    ref_start = t["start"] + reveal_dur + 0.3
    hl_start = ref_start + 0.7
    hl_step = max(0.8, min(1.8, (t["dur"] - 0.55 - hl_start) / max(1, highlights_n)))
    if t["together"]:
        hl_step = min(hl_step, 0.9)
    return {"start": t["start"], "reveal_dur": reveal_dur, "ref_start": ref_start, "highlight_start": hl_start, "highlight_step": hl_step, "highlight_dur": 0.8}
