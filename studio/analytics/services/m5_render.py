"""M5 rendering: designed single posts and ordered carousel slides.

The M5 renderer keeps the approved M2.2 visual language, adds a small set of
project-level design controls, and renders cover/text/reveal slides beside the
existing M3/M4 chart bodies. No evidence is fabricated here: chart slides use
the stored evidence built from the frozen project bundle.
"""
from __future__ import annotations

import copy
import html
import re
from functools import lru_cache

from analytics.services import m3, m4_charts, m4_ideas
from analytics.services.prototypes import THEMES
from analytics.services.prototypes_m22 import M22_CSS, esc, headline_class, season_short
from analytics.services.prototypes_m21 import logo_uri

DESIGN_VERSION = 1
FONT_STACKS = {
    "bahnschrift": "Bahnschrift,'Arial Narrow',sans-serif",
    "segoe": "'Segoe UI',Arial,sans-serif",
    "georgia": "Georgia,'Times New Roman',serif",
}
LAYOUTS = ("standard", "compact", "poster")
BRANDING = ("full", "wordmark", "none")
SAFE_INLINE = re.compile(r"</?(?:b|i|br|strong|em)(?:\s*/?)>", re.I)
ANNOTATION_LIMIT = 180
FOOTER_NOTE_LIMIT = 120


def _color(value, fallback=""):
    match = re.fullmatch(r"#[0-9a-fA-F]{6}", str(value or "").strip())
    return match.group(0).upper() if match else fallback


def normalize_design(value, series: str = "wednesday") -> dict:
    data = value if isinstance(value, dict) else {}
    layout = str(data.get("layout") or "standard").lower()
    if layout not in LAYOUTS:
        layout = "standard"
    branding = str(data.get("branding") or "full").lower()
    if branding not in BRANDING:
        branding = "full"
    font = str(data.get("font") or "bahnschrift").lower()
    if font not in FONT_STACKS:
        font = "bahnschrift"
    try:
        scale = float(data.get("headline_scale", 1.0))
    except (TypeError, ValueError):
        scale = 1.0
    scale = max(0.78, min(1.22, round(scale, 2)))
    theme = THEMES.get(series, THEMES["wednesday"])
    return {
        "version": DESIGN_VERSION,
        "accent": _color(data.get("accent"), ""),
        "accent2": _color(data.get("accent2"), ""),
        "background": _color(data.get("background"), ""),
        "surface": _color(data.get("surface"), ""),
        "font": font,
        "headline_scale": scale,
        "layout": layout,
        "branding": branding,
        "show_numbering": bool(data.get("show_numbering", True)),
        "footer_note": str(data.get("footer_note") or "").strip()[:FOOTER_NOTE_LIMIT],
        "annotation": str(data.get("annotation") or "").strip()[:ANNOTATION_LIMIT],
        "kicker": str(data.get("kicker") or "").strip()[:60],
        "issue": str(data.get("issue") or "").strip()[:60],
        # Kept for deterministic serialization even though the fallback is the
        # series theme; no invented team colors are stored here.
        "series_theme": theme["primary"],
    }


def normalize_design_override(value, series: str = "wednesday") -> dict:
    """Sanitize only the keys explicitly present so a slide override does not
    silently replace every global design choice with defaults."""
    data = value if isinstance(value, dict) else {}
    out = {}
    for key in ("accent", "accent2", "background", "surface"):
        if key in data:
            color = _color(data.get(key), "")
            if color:
                out[key] = color
    if "font" in data and str(data.get("font")).lower() in FONT_STACKS:
        out["font"] = str(data.get("font")).lower()
    if "layout" in data and str(data.get("layout")).lower() in LAYOUTS:
        out["layout"] = str(data.get("layout")).lower()
    if "branding" in data and str(data.get("branding")).lower() in BRANDING:
        out["branding"] = str(data.get("branding")).lower()
    if "headline_scale" in data:
        try:
            out["headline_scale"] = max(0.78, min(1.22, round(float(data.get("headline_scale")), 2)))
        except (TypeError, ValueError):
            pass
    if "show_numbering" in data:
        out["show_numbering"] = bool(data.get("show_numbering"))
    if "footer_note" in data:
        out["footer_note"] = str(data.get("footer_note") or "").strip()[:FOOTER_NOTE_LIMIT]
    if "annotation" in data:
        out["annotation"] = str(data.get("annotation") or "").strip()[:ANNOTATION_LIMIT]
    if "kicker" in data:
        out["kicker"] = str(data.get("kicker") or "").strip()[:60]
    if "issue" in data:
        out["issue"] = str(data.get("issue") or "").strip()[:60]
    return out


def merge_design(global_design, slide_design, series: str) -> dict:
    merged = dict(global_design or {})
    if isinstance(slide_design, dict):
        merged.update(slide_design)
    return normalize_design(merged, series)


def safe_inline(value: str) -> str:
    """Allow the tiny inline vocabulary used by the evidence answers."""
    text = str(value or "")
    text = html.escape(text, quote=False)
    return SAFE_INLINE.sub(lambda match: match.group(0), text).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")


def _plain(value: str) -> str:
    return re.sub(r"<[^>]+>", "", str(value or ""))


@lru_cache(maxsize=1)
def _brand_uri() -> str:
    return logo_uri()


def design_css(design: dict, series: str) -> str:
    design = normalize_design(design, series)
    rules = []
    if design["accent"]:
        rules.append(f"body{{--primary:{design['accent']}!important;--secondary:{design['accent']}!important}}")
    if design["accent2"]:
        rules.append(f"body{{--highlight:{design['accent2']}!important}}")
    if design["background"]:
        rules.append(f"body{{--bg:{design['background']}!important}}")
    if design["surface"]:
        rules.append(f"body{{--surface:{design['surface']}!important}}")
    rules.append(f"body{{font-family:{FONT_STACKS[design['font']]}}}")
    rules.append(
        ".slide{--headline-scale:%s}"
        ".headline{font-size:calc(106px * var(--headline-scale))}"
        ".headline.long{font-size:calc(88px * var(--headline-scale))}"
        ".headline.xlong{font-size:calc(76px * var(--headline-scale))}"
        % design["headline_scale"]
    )
    if design["layout"] == "compact":
        rules.append(
            ".slide.layout-compact{padding:52px 60px 38px}"
            ".layout-compact .kicker{margin-top:22px;margin-bottom:12px}"
            ".layout-compact .subhead{font-size:27px;line-height:1.2;margin-bottom:12px}"
            ".layout-compact .body{gap:10px}"
        )
    elif design["layout"] == "poster":
        rules.append(
            ".slide.layout-poster{padding:70px 68px 44px}"
            ".layout-poster .headline{font-size:calc(114px * var(--headline-scale))}"
            ".layout-poster .headline.long{font-size:calc(94px * var(--headline-scale))}"
            ".layout-poster .headline.xlong{font-size:calc(82px * var(--headline-scale))}"
        )
    if design["branding"] == "wordmark":
        rules.append(".branding-wordmark .brand img{display:none}")
    elif design["branding"] == "none":
        rules.append(".branding-none .brand{display:none}")
    return "".join(rules)


M5_CSS = """
.m5-cover{display:flex;flex-direction:column;gap:20px;justify-content:center}
.m5-cover-series{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:27px;letter-spacing:.18em;color:var(--primary);font-weight:800}
.m5-cover-rule{height:2px;background:linear-gradient(90deg,var(--primary),transparent);margin:2px 0 6px}
.m5-cover-deck{font-size:36px;line-height:1.28;color:var(--muted);max-width:940px}
.m5-cover-items{display:flex;flex-direction:column;gap:14px;margin-top:12px}
.m5-cover-item{display:grid;grid-template-columns:118px 1fr;gap:20px;align-items:center;background:var(--surface);border:1px solid var(--grid);border-radius:15px;padding:20px 24px;min-height:132px}
.m5-cover-item .mark{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:29px;font-weight:800;color:var(--primary)}
.m5-cover-item b{font-size:30px;font-family:Bahnschrift,'Arial Narrow',sans-serif;line-height:1.12}
.m5-cover-item small{display:block;color:var(--muted);font-size:19px;margin-top:5px}
.m5-stat-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.m5-stat-card{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:28px 24px;display:flex;flex-direction:column;gap:12px}
.m5-stat-card b{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:72px;line-height:1;color:var(--highlight)}
.m5-stat-card span{color:var(--muted);font-size:22px;line-height:1.25}
.m5-bullets{display:flex;flex-direction:column;gap:18px}
.m5-bullet{display:grid;grid-template-columns:24px 1fr;gap:14px;font-size:32px;line-height:1.35;color:var(--text)}
.m5-bullet:before{content:"";width:10px;height:10px;border-radius:50%;background:var(--primary);margin-top:16px}
.m5-paragraphs{display:flex;flex-direction:column;gap:14px;font-size:28px;line-height:1.38;color:var(--text);max-width:920px}
.m5-question{font-size:46px;line-height:1.24;color:var(--text);border-left:6px solid var(--highlight);padding-left:22px;margin-top:8px}
.m5-question b{color:var(--highlight)}
.m5-reveal-panel{display:flex;flex-direction:column;gap:22px;justify-content:center}
.m5-reveal-label{font-size:19px;letter-spacing:.18em;text-transform:uppercase;color:var(--highlight);font-weight:800}
.m5-reveal-answer{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:84px;line-height:1.06;color:var(--primary);max-width:940px}
.m5-reveal-answer b{color:var(--primary)}
.m5-reveal-note{font-size:30px;line-height:1.35;color:var(--muted);max-width:850px}
.m5-reveal-explanation{font-size:33px;line-height:1.5;color:var(--text);max-width:940px;background:rgba(255,255,255,.035);border-left:5px solid var(--primary);padding:26px 28px;border-radius:0 12px 12px 0}
.m5-reveal-findings{display:flex;flex-direction:column;gap:9px;margin-top:8px}
.m5-reveal-finding{background:var(--surface);border:1px solid var(--grid);border-radius:10px;padding:11px 14px;font-size:20px;line-height:1.3}
.m5-annotation{border-left:4px solid var(--primary);background:rgba(255,255,255,.025);padding:11px 15px;margin-top:12px;color:var(--text);font-size:20px;line-height:1.3}
.m5-footer-note{display:block;color:var(--muted);font-size:13px;margin-top:4px;line-height:1.25}
.m5-slide-number{display:block;color:var(--muted);font-size:13px;letter-spacing:.18em;margin-top:7px}
.m5-empty-note{font-size:22px;line-height:1.4;color:var(--muted);max-width:800px}
.m5-text-body{justify-content:center;padding:12px 0 8px;gap:26px}
.m5-body-cover .m5-cover{gap:22px}
.m5-body-highlight{justify-content:space-evenly;gap:24px}
.m5-body-takeaway{gap:20px}
.m5-body-takeaway .m5-bullets{gap:20px}
.m5-body-takeaway .m5-bullet{background:var(--surface);border:1px solid var(--grid);border-radius:16px;padding:24px 26px;font-size:34px;line-height:1.35;gap:18px}
.m5-body-takeaway .m5-bullet:before{margin-top:18px;width:11px;height:11px}
.m5-reveal-body{justify-content:center}
.m5-evidence-type-clue-reveal .body{justify-content:center}
.m5-evidence-type-clue-reveal .m4-chart{display:flex;flex-direction:column;justify-content:center;width:100%}
.m5-evidence-type-clue-reveal .m4-clues{gap:18px;margin-bottom:26px}
.m5-evidence-type-clue-reveal .m4-clue{min-height:300px;padding:28px 24px;display:flex;flex-direction:column;justify-content:flex-start}
.m5-evidence-type-clue-reveal .m4-clue .n{font-size:46px;margin-bottom:16px}
.m5-evidence-type-clue-reveal .m4-clue p{font-size:29px;line-height:1.34}
.m5-evidence-type-clue-reveal .m4-note{font-size:22px;margin-top:12px}
.m5-tpl-positional-matchup .body{gap:16px}
.m5-tpl-positional-matchup .fixture-band{margin-top:0}
.m5-tpl-positional-matchup .pos-head{font-size:17px}
.m5-tpl-positional-matchup .duo-full{font-size:17px}
.m5-tpl-positional-matchup .pos-row{padding:13px 0}
.m5-tpl-positional-matchup .pos-name{font-size:25px}
.m5-tpl-positional-matchup .pos-cell b{font-size:27px}
.m5-tpl-positional-matchup .takeaway{font-size:24px}
"""


def _source_footer(source: dict) -> str:
    return f"Source: Catch &amp; Stats · {esc((source or {}).get('data_date') or 'Date TBC')}"


def _page_design(
    *,
    series: str,
    issue: str,
    date_label: str,
    kicker: str,
    headline: str,
    subhead: str,
    body: str,
    footer_source: str,
    sample: str,
    design: dict,
    slide_number: int | None = None,
    slide_total: int | None = None,
    footer_note: str = "",
    annotation: str = "",
    extra_css: str = "",
    body_class: str = "",
) -> str:
    design = normalize_design(design, series)
    theme = dict(THEMES.get(series, THEMES["wednesday"]))
    brand_uri = _brand_uri()
    brand = ""
    if brand_uri and design["branding"] != "none":
        brand = (
            '<div class="brand"><img src="%s" alt="">'
            '<div class="wordmark">CATCH<b>&amp;</b>STATS<em>CONTENT STUDIO</em></div></div>' % brand_uri
        )
    numbering = ""
    if slide_number is not None and design["show_numbering"]:
        total = f" / {slide_total:02d}" if slide_total else ""
        numbering = f'<span class="m5-slide-number">SLIDE {slide_number:02d}{total}</span>'
    series_label = "WEDNESDAY / STAT DROP" if series == "wednesday" else "SUNDAY / MATCHUP WATCH"
    footer_note_html = f'<span class="m5-footer-note">{esc(footer_note)}</span>' if footer_note else ""
    annotation_html = f'<div class="m5-annotation">{esc(annotation)}</div>' if annotation else ""
    headline_plain = _plain(headline)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>{M22_CSS}{m3.M3_CSS}{m4_charts.M4_CSS}{M5_CSS}{design_css(design, series)}{extra_css}</style></head>
<body style="--bg:{theme['bg']};--surface:{theme['surface']};--primary:{theme['primary']};--highlight:{theme['highlight']};--secondary:{theme['secondary']};--text:{theme['text']};--muted:{theme['muted']};--grid:{theme['grid']};">
<div class="slide layout-{design['layout']} branding-{design['branding']}">
  <div class="top">
    {brand}
    <div class="series">{esc(series_label)}{numbering}</div>
    <div class="issue"><strong>{esc(issue)}</strong>{esc(date_label)}</div>
  </div>
  <div class="kicker">{esc(kicker)}</div>
  <div class="{headline_class(headline_plain)}">{headline}</div>
  <div class="subhead">{subhead}</div>
  <div class="body {body_class}">{body}</div>
  {annotation_html}
  <div class="footer"><div>{footer_source}{footer_note_html}</div><div class="sample">{sample}</div></div>
</div>
</body></html>"""


def _chart_body(evidence: dict) -> str:
    if not evidence.get("available"):
        return m3._unavailable_html(evidence)
    template_key = evidence.get("template_key") or ""
    if template_key.startswith("idea:"):
        return m4_ideas.render_body(evidence)
    renderer = m3.BODY_RENDERERS.get(template_key)
    if renderer is None:
        return '<div class="m5-empty-note">This slide has no renderer for its template.</div>'
    return renderer(evidence)


def render_evidence_slide(
    evidence: dict,
    headline: str | None,
    subtitle: str | None,
    design: dict,
    *,
    slide_number: int | None = None,
    slide_total: int | None = None,
    footer_note: str = "",
    annotation: str = "",
    issue: str | None = None,
    kicker: str | None = None,
) -> str:
    headline = (headline if headline is not None else evidence.get("headline") or "").strip() or "Catch & Stats"
    subtitle = (subtitle if subtitle is not None else evidence.get("subtitle") or "").strip()
    source = evidence.get("source") or {}
    body_classes = ["m5-evidence-body"]
    template_key = str(evidence.get("template_key") or "")
    if template_key in ("team_matchup", "positional_matchup"):
        body_classes.append(f"m5-tpl-{template_key.replace('_', '-')}")
    chart_type = str((evidence.get("body_data") or {}).get("chart_type") or "")
    if chart_type:
        body_classes.append("m5-evidence-type-" + re.sub(r"[^a-z0-9-]+", "-", chart_type.lower()))
    return _page_design(
        series=evidence.get("series") or "wednesday",
        issue=issue or evidence.get("issue") or "STAT DROP",
        date_label=source.get("data_date") or "Date TBC",
        kicker=kicker or evidence.get("kicker") or "",
        headline=html.escape(headline, quote=False),
        subhead=html.escape(subtitle, quote=False),
        body=_chart_body(evidence),
        footer_source=_source_footer(source),
        sample=evidence.get("sample") or "",
        design=design,
        slide_number=slide_number,
        slide_total=slide_total,
        footer_note=footer_note or design.get("footer_note") or "",
        annotation=annotation or design.get("annotation") or "",
        body_class=" ".join(body_classes),
    )


def _project_source(project) -> dict:
    return ((project.data_bundle or {}).get("source") or {}) if project else {}


def _slide_text(slide: dict, key: str, default: str = "") -> str:
    value = slide.get(key)
    return str(value if value is not None else default)


def _text_items(items) -> str:
    rows = []
    for item in items or []:
        if isinstance(item, dict):
            mark = esc(item.get("mark") or "")
            title = esc(item.get("title") or item.get("name") or "")
            detail = esc(item.get("detail") or "")
            rows.append(
                f'<div class="m5-cover-item"><div class="mark">{mark}</div>'
                f'<div><b>{title}</b><small>{detail}</small></div></div>'
            )
        else:
            rows.append(f'<div class="m5-bullet">{esc(item)}</div>')
    return "".join(rows)


def render_text_slide(
    slide: dict,
    project,
    design: dict,
    *,
    slide_number: int,
    slide_total: int,
) -> str:
    kind = slide.get("kind") or "custom"
    source = _project_source(project)
    issue = slide.get("issue") or ("STAT DROP" if project.series == "wednesday" else "MATCHUP WATCH")
    headline = _slide_text(slide, "headline", "Catch & Stats")
    subtitle = _slide_text(slide, "subtitle")
    kicker = _slide_text(slide, "kicker") or kind.replace("_", " ").upper()
    items = slide.get("items") or []
    if kind == "cover":
        deck = f'<div class="m5-cover-deck">{esc(subtitle)}</div>' if subtitle else ""
        if items:
            body = (
                '<div class="m5-cover">'
                f'<div class="m5-cover-series">{esc(issue)}</div><div class="m5-cover-rule"></div>'
                f'{deck}<div class="m5-cover-items m5-cover-items-{len(items)}">{_text_items(items)}</div></div>'
            )
        else:
            body = (
                '<div class="m5-cover">'
                f'<div class="m5-cover-series">{esc(issue)}</div><div class="m5-cover-rule"></div>'
                f'{deck}</div>'
            )
        subtitle_html = ""
    elif kind == "closing":
        body = (
            f'<div class="m5-question">{esc(_slide_text(slide, "question", subtitle))}</div>'
            f'<div class="m5-cover-items">{_text_items(items)}</div>'
        )
        subtitle_html = ""
    elif kind == "highlight":
        stats = slide.get("stats") or []
        cards = "".join(
            f'<div class="m5-stat-card"><b>{esc(item.get("value"))}</b><span>{esc(item.get("label"))}</span></div>'
            for item in stats
        )
        body = f'<div class="m5-stat-grid">{cards}</div>'
        if slide.get("bullets"):
            body += f'<div class="m5-bullets">{_text_items(slide.get("bullets"))}</div>'
        subtitle_html = esc(subtitle)
    elif kind == "takeaway":
        body = f'<div class="m5-bullets">{_text_items(slide.get("bullets") or [])}</div>'
        subtitle_html = esc(subtitle)
    else:
        paragraphs = slide.get("paragraphs") or ([subtitle] if subtitle else [])
        body = '<div class="m5-paragraphs">' + "".join(f"<p>{esc(item)}</p>" for item in paragraphs) + "</div>"
        subtitle_html = ""
    body_classes = {
        "cover": "m5-text-body m5-body-cover",
        "highlight": "m5-text-body m5-body-highlight",
        "takeaway": "m5-text-body m5-body-takeaway",
        "closing": "m5-text-body m5-body-closing",
    }
    sample = slide.get("sample") or f"{source.get('season_label') or ''} · completed games only"
    return _page_design(
        series=project.series,
        issue=issue,
        date_label=source.get("data_date") or "Date TBC",
        kicker=kicker,
        headline=esc(headline),
        subhead=subtitle_html,
        body=body,
        footer_source=_source_footer(source),
        sample=esc(sample),
        design=design,
        slide_number=slide_number,
        slide_total=slide_total,
        footer_note=design.get("footer_note") or "",
        annotation=design.get("annotation") or "",
        body_class=body_classes.get(kind, "m5-text-body"),
    )


def render_reveal_slide(
    slide: dict,
    project,
    design: dict,
    *,
    slide_number: int,
    slide_total: int,
) -> str:
    evidence = slide.get("evidence") or {}
    source = evidence.get("source") or _project_source(project)
    answer = safe_inline(slide.get("answer") or "")
    findings = evidence.get("findings") or []
    explanation = str(slide.get("explanation") or "").strip()
    if explanation:
        detail_html = f'<div class="m5-reveal-explanation">{esc(explanation)}</div>'
    else:
        detail_html = "".join(f'<div class="m5-reveal-finding">{esc(item)}</div>' for item in findings[:3])
    note = slide.get("subtitle") or "The answer behind the clues."
    body = (
        '<div class="m5-reveal-panel">'
        f'<div class="m5-reveal-answer">{answer}</div>'
        f'<div class="m5-reveal-note">{esc(note)}</div>'
        f'{detail_html}'
        "</div>"
    )
    sample = evidence.get("sample") or f"{source.get('season_label') or ''} · completed games only"
    return _page_design(
        series=project.series,
        issue=slide.get("issue") or "THE ANSWER",
        date_label=source.get("data_date") or "Date TBC",
        kicker=slide.get("kicker") or "ANSWER",
        headline=esc(_slide_text(slide, "headline", "The Answer")),
        subhead=esc(_slide_text(slide, "headline_note")),
        body=body,
        footer_source=_source_footer(source),
        sample=sample,
        design=design,
        slide_number=slide_number,
        slide_total=slide_total,
        footer_note=design.get("footer_note") or "",
        annotation=design.get("annotation") or "",
        body_class="m5-reveal-body",
    )


def render_slide(
    slide: dict,
    project,
    *,
    slide_number: int,
    slide_total: int,
    global_design: dict | None = None,
) -> str:
    design = merge_design(global_design or getattr(project, "design", {}) or {}, slide.get("design") or {}, project.series)
    kind = slide.get("kind") or "main"
    if kind == "reveal":
        return render_reveal_slide(
            slide, project, design, slide_number=slide_number, slide_total=slide_total
        )
    if kind in ("cover", "closing", "highlight", "takeaway", "custom"):
        return render_text_slide(
            slide, project, design, slide_number=slide_number, slide_total=slide_total
        )
    evidence = slide.get("evidence") or {}
    return render_evidence_slide(
        evidence,
        slide.get("headline") or evidence.get("headline"),
        slide.get("subtitle") or evidence.get("subtitle"),
        design,
        slide_number=slide_number,
        slide_total=slide_total,
        issue=slide.get("issue") or design.get("issue"),
        kicker=slide.get("kicker") or design.get("kicker"),
    )


def render_sequence(project, slides: list[dict] | None = None, design: dict | None = None) -> list[dict]:
    slides = slides if slides is not None else (project.slides or [])
    design = design if design is not None else (project.design or {})
    total = len(slides)
    out = []
    for index, slide in enumerate(slides, start=1):
        try:
            html_text = render_slide(
                slide, project, slide_number=index, slide_total=total, global_design=design
            )
            error = ""
        except Exception as exc:  # noqa: BLE001 - keep the editor honest per slide
            html_text = ""
            error = str(exc)
        out.append({
            "id": slide.get("id"),
            "index": index,
            "kind": slide.get("kind") or "main",
            "headline": slide.get("headline") or (slide.get("evidence") or {}).get("headline") or "",
            "html": html_text,
            "error": error,
        })
    return out


def render_single(project, evidence: dict, headline: str | None, subtitle: str | None, design: dict) -> str:
    design = normalize_design(design, project.series)
    return render_evidence_slide(
        evidence,
        headline,
        subtitle,
        design,
        issue=design.get("issue") or None,
        kicker=design.get("kicker") or None,
    )


def strip_quiz_answer(evidence: dict) -> tuple[dict, str]:
    """Return a question-safe evidence copy plus the answer HTML.

    The answer is removed recursively from chart data, findings, captions and
    public strings. The question slide must not contain the answer even in the
    HTML source.
    """
    question = copy.deepcopy(evidence)
    body = question.get("body_data") or {}
    chart = body.get("chart_data") or {}
    answer = chart.get("answer") or ""
    chart["answer"] = ""
    chart["reveal"] = False
    if chart.get("note"):
        chart["note"] = "Answer hidden until the reveal."
    body["chart_data"] = chart
    question["body_data"] = body
    question["captions"] = {}
    answer_text = _plain(answer).strip()
    if answer_text:
        def scrub(value):
            if isinstance(value, str):
                return value.replace(answer_text, "[hidden until reveal]")
            if isinstance(value, list):
                return [scrub(item) for item in value]
            if isinstance(value, dict):
                return {key: scrub(item) for key, item in value.items()}
            return value

        question = scrub(question)
        question.setdefault("body_data", {}).setdefault("chart_data", {})["answer"] = ""
    return question, answer


def answer_from_evidence(evidence: dict) -> str:
    body = evidence.get("body_data") or {}
    return str((body.get("chart_data") or {}).get("answer") or "")


# Backwards-compatible helper for callers that build a page from a template.
def template_key_for_slide(slide: dict) -> str:
    return str(slide.get("template_key") or "")


def slide_meta(slide: dict) -> dict:
    return {
        "id": slide.get("id"),
        "kind": slide.get("kind") or "main",
        "template_key": slide.get("template_key") or "",
        "headline": slide.get("headline") or "",
        "locked": bool(slide.get("locked")),
    }
