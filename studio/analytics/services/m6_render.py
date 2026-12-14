"""M6 responsive canvas formats built on the M5 renderer.

Native keeps the approved 1080x1350 M5 rendering. Square (1080x1080) and story
(1080x1920) inject later format CSS that genuinely reflows the approved slide
components: canvas dimensions, padding, type scale, cover/stat cards, clue
cards, chart tables, reveal blocks and footer spacing. Preview and export both
call this module so they stay identical.
"""
from __future__ import annotations

from analytics.services import m5_render

FORMATS = {
    "native": {"key": "native", "label": "Native 1080\u00d71350", "width": 1080, "height": 1350},
    "square": {"key": "square", "label": "Square 1080\u00d71080", "width": 1080, "height": 1080},
    "story": {"key": "story", "label": "Story 1080\u00d71920", "width": 1080, "height": 1920},
}

SQUARE_CSS = """
html,body{width:1080px;height:1080px}
.slide{width:1080px;height:1080px;padding:36px 56px 28px}
.slide:before{left:56px;right:56px;height:5px}
.top{gap:14px}
.brand img{width:46px;height:46px;border-radius:11px}
.wordmark{font-size:18px}
.wordmark em{font-size:9px;margin-top:4px}
.series{font-size:15px;padding-top:6px}
.issue{font-size:13px;line-height:1.35}
.issue strong{font-size:16px}
.kicker{font-size:15px;margin:14px 0 8px}
.headline{font-size:calc(68px * var(--headline-scale));line-height:.92;margin-bottom:8px;max-width:968px}
.headline.long{font-size:calc(58px * var(--headline-scale))}
.headline.xlong{font-size:calc(50px * var(--headline-scale))}
.subhead{font-size:23px;line-height:1.2;margin-bottom:8px;max-width:960px}
.body{padding-top:2px}
.footer{padding-top:8px;font-size:13px;line-height:1.25}
.m5-footer-note{font-size:11px;margin-top:2px}
.m5-slide-number{font-size:11px;margin-top:4px}
.m5-text-body{padding:4px 0 2px;gap:14px}
.m5-cover{gap:12px}
.m5-cover-series{font-size:20px}
.m5-cover-rule{margin:0 0 2px}
.m5-cover-deck{font-size:25px;line-height:1.22}
.m5-cover-items{gap:9px;margin-top:4px}
.m5-cover-item{min-height:84px;padding:11px 16px;grid-template-columns:92px 1fr;gap:14px;border-radius:12px}
.m5-cover-item .mark{font-size:21px}
.m5-cover-item b{font-size:23px}
.m5-cover-item small{font-size:15px;margin-top:3px}
.m5-stat-grid{gap:12px}
.m5-stat-card{padding:16px 16px;gap:7px;border-radius:13px}
.m5-stat-card b{font-size:46px}
.m5-stat-card span{font-size:16px}
.m5-bullets{gap:10px}
.m5-bullet{font-size:23px;line-height:1.3;gap:10px;grid-template-columns:20px 1fr}
.m5-bullet:before{margin-top:10px;width:8px;height:8px}
.m5-body-takeaway{gap:12px}
.m5-body-takeaway .m5-bullets{gap:10px}
.m5-body-takeaway .m5-bullet{padding:13px 16px;font-size:24px;gap:12px;border-radius:12px}
.m5-body-takeaway .m5-bullet:before{margin-top:12px}
.m5-paragraphs{font-size:22px;gap:10px}
.m5-question{font-size:32px;line-height:1.22;padding-left:16px;margin-top:2px}
.m5-cover-items + .m5-cover-items{gap:8px}
.m5-reveal-panel{gap:12px}
.m5-reveal-answer{font-size:56px;line-height:1.04}
.m5-reveal-note{font-size:22px}
.m5-reveal-explanation{font-size:22px;line-height:1.38;padding:14px 16px}
.m5-annotation{font-size:16px;padding:8px 12px;margin-top:8px}
.m5-empty-note{font-size:20px}
.m5-evidence-type-clue-reveal .m4-clues{gap:12px;margin-bottom:16px}
.m5-evidence-type-clue-reveal .m4-clue{min-height:200px;padding:16px 16px}
.m5-evidence-type-clue-reveal .m4-clue .n{font-size:32px;margin-bottom:10px}
.m5-evidence-type-clue-reveal .m4-clue p{font-size:22px;line-height:1.3}
.m5-evidence-type-clue-reveal .m4-note{font-size:17px;margin-top:8px}
.m5-tpl-positional-matchup .body{gap:8px}
.m5-tpl-positional-matchup .fixture-band{margin-bottom:7px;padding:6px 0}
.m5-tpl-positional-matchup .fixture-date{font-size:24px}
.m5-tpl-positional-matchup .fixture-round{font-size:16px}
.m5-tpl-positional-matchup .duo-header{margin-bottom:4px}
.m5-tpl-positional-matchup .duo-panel{padding:8px 14px}
.m5-tpl-positional-matchup .duo-short{font-size:24px}
.m5-tpl-positional-matchup .duo-full{font-size:14px}
.m5-tpl-positional-matchup .pos-head{font-size:13px;padding-bottom:5px}
.m5-tpl-positional-matchup .pos-row{padding:7px 0}
.m5-tpl-positional-matchup .pos-name{font-size:20px}
.m5-tpl-positional-matchup .pos-cell b{font-size:22px}
.m5-tpl-positional-matchup .takeaway{font-size:19px;line-height:1.25;margin-top:7px;padding-left:14px}
.m5-tpl-team-matchup .body{gap:9px}
.fixture-band{margin-bottom:8px;padding:6px 0}
.fixture-date{font-size:24px}
.fixture-round{font-size:16px}
.team-row{margin-bottom:9px}
.team-panel{padding:11px 15px;border-radius:13px}
.logo-slot{width:62px;height:62px;border-radius:12px;font-size:21px;margin-bottom:5px}
.short-name{font-size:30px}
.full-name{font-size:13px;min-height:15px}
.record{font-size:14px;margin-top:4px}
.team-diff{font-size:36px}
.team-diff small{font-size:12px}
.stat-table{gap:7px}
.stat-row{gap:10px}
.stat-value{font-size:25px}
.stat-label{font-size:14px}
.stat-bar{height:8px;margin-top:3px}
.takeaway{font-size:20px;line-height:1.24;margin-top:8px;padding-left:14px}
.chart-body,.m3-chart-wrap,.m4-chart{max-height:100%}
.chart svg,.chart-wrap svg,.m4-chart svg{max-height:100%;height:auto;width:100%}
.body svg{max-width:100%}
.m4-note,.chart-note,.pos-note,.m3-note{font-size:14px;margin-top:4px}
"""

STORY_CSS = """
html,body{width:1080px;height:1920px}
.slide{width:1080px;height:1920px;padding:86px 76px 54px}
.slide:before{left:76px;right:76px;height:7px}
.top{gap:22px}
.brand img{width:64px;height:64px;border-radius:15px}
.wordmark{font-size:24px}
.wordmark em{font-size:12px;margin-top:7px}
.series{font-size:20px;padding-top:10px}
.issue{font-size:18px;line-height:1.55}
.issue strong{font-size:21px}
.kicker{font-size:23px;margin:42px 0 22px}
.headline{font-size:calc(118px * var(--headline-scale));line-height:.9;margin-bottom:24px;max-width:928px}
.headline.long{font-size:calc(98px * var(--headline-scale))}
.headline.xlong{font-size:calc(84px * var(--headline-scale))}
.subhead{font-size:37px;line-height:1.24;margin-bottom:26px;max-width:928px}
.body{padding-top:6px}
.footer{padding-top:18px;font-size:19px;line-height:1.3}
.m5-footer-note{font-size:14px;margin-top:4px}
.m5-slide-number{font-size:14px;margin-top:6px}
.m5-text-body{padding:22px 0 10px;gap:34px}
.m5-cover{gap:26px}
.m5-cover-series{font-size:30px}
.m5-cover-rule{margin:2px 0 8px}
.m5-cover-deck{font-size:43px;line-height:1.24;max-width:928px}
.m5-cover-items{gap:18px;margin-top:14px}
.m5-cover-item{min-height:162px;padding:26px 28px;grid-template-columns:132px 1fr;gap:22px;border-radius:18px}
.m5-cover-item .mark{font-size:35px}
.m5-cover-item b{font-size:38px}
.m5-cover-item small{font-size:23px;margin-top:7px}
.m5-stat-grid{gap:18px}
.m5-stat-card{padding:30px 26px;gap:13px;border-radius:18px}
.m5-stat-card b{font-size:86px}
.m5-stat-card span{font-size:25px}
.m5-bullets{gap:22px}
.m5-bullet{font-size:38px;line-height:1.36;gap:18px;grid-template-columns:28px 1fr}
.m5-bullet:before{margin-top:19px;width:12px;height:12px}
.m5-body-takeaway{gap:22px}
.m5-body-takeaway .m5-bullets{gap:22px}
.m5-body-takeaway .m5-bullet{padding:27px 30px;font-size:38px;gap:20px;border-radius:18px}
.m5-body-takeaway .m5-bullet:before{margin-top:20px}
.m5-paragraphs{font-size:34px;gap:18px}
.m5-question{font-size:50px;line-height:1.24;padding-left:24px}
.m5-reveal-panel{gap:28px}
.m5-reveal-answer{font-size:96px;line-height:1.04}
.m5-reveal-note{font-size:34px}
.m5-reveal-explanation{font-size:36px;line-height:1.48;padding:26px 30px}
.m5-annotation{font-size:22px;padding:13px 18px;margin-top:14px}
.m5-empty-note{font-size:26px}
.m5-evidence-type-clue-reveal .m4-clues{gap:20px;margin-bottom:28px}
.m5-evidence-type-clue-reveal .m4-clue{min-height:430px;padding:30px 28px}
.m5-evidence-type-clue-reveal .m4-clue .n{font-size:56px;margin-bottom:22px}
.m5-evidence-type-clue-reveal .m4-clue p{font-size:34px;line-height:1.36}
.m5-evidence-type-clue-reveal .m4-note{font-size:24px;margin-top:14px}
.m5-tpl-positional-matchup .body{gap:22px}
.m5-tpl-positional-matchup .fixture-band{padding:14px 0;margin-bottom:16px}
.m5-tpl-positional-matchup .fixture-date{font-size:38px}
.m5-tpl-positional-matchup .fixture-round{font-size:26px}
.m5-tpl-positional-matchup .duo-header{gap:18px;margin-bottom:14px}
.m5-tpl-positional-matchup .duo-panel{padding:20px 24px;border-radius:18px}
.m5-tpl-positional-matchup .duo-short{font-size:40px}
.m5-tpl-positional-matchup .duo-full{font-size:20px}
.m5-tpl-positional-matchup .pos-head{font-size:18px;padding-bottom:12px}
.m5-tpl-positional-matchup .pos-row{padding:19px 0}
.m5-tpl-positional-matchup .pos-name{font-size:31px}
.m5-tpl-positional-matchup .pos-cell b{font-size:34px}
.m5-tpl-positional-matchup .takeaway{font-size:29px;line-height:1.28;margin-top:16px;padding-left:20px}
.m5-tpl-team-matchup .body{gap:22px}
.fixture-band{margin-bottom:16px;padding:14px 0}
.fixture-date{font-size:38px}
.fixture-round{font-size:26px}
.team-row{margin-bottom:22px}
.team-panel{padding:24px 26px;border-radius:22px;gap:5px}
.logo-slot{width:98px;height:98px;border-radius:19px;font-size:33px;margin-bottom:11px}
.short-name{font-size:48px}
.full-name{font-size:20px;min-height:24px}
.record{font-size:23px;margin-top:8px}
.team-diff{font-size:60px}
.team-diff small{font-size:18px}
.stat-table{gap:18px}
.stat-row{gap:22px}
.stat-value{font-size:43px}
.stat-label{font-size:23px}
.stat-bar{height:13px;margin-top:7px}
.takeaway{font-size:33px;line-height:1.28;margin-top:18px;padding-left:22px}
.chart svg,.chart-wrap svg,.m4-chart svg{max-height:100%;height:auto;width:100%}
.body svg{max-width:100%}
.m4-note,.chart-note,.pos-note,.m3-note{font-size:22px;margin-top:10px}
"""

FORMAT_CSS = {"native": "", "square": SQUARE_CSS, "story": STORY_CSS}


def format_dimensions(canvas_format: str = "native") -> tuple[int, int]:
    spec = FORMATS.get(str(canvas_format or "native").lower(), FORMATS["native"])
    return spec["width"], spec["height"]


def apply_format(html_text: str, canvas_format: str = "native") -> str:
    fmt = str(canvas_format or "native").lower()
    if fmt == "native" or fmt not in FORMAT_CSS:
        return html_text
    css = FORMAT_CSS[fmt]
    style = f'<style id="m6-format-{fmt}">{css}</style>'
    if "</head>" in html_text:
        html_text = html_text.replace("</head>", style + "</head>", 1)
    else:
        html_text = style + html_text
    html_text = html_text.replace('<div class="slide ', f'<div class="slide format-{fmt} ', 1)
    return html_text


def render_sequence(project, slides=None, design=None, canvas_format: str = "native") -> list[dict]:
    rows = m5_render.render_sequence(project, slides, design)
    fmt = str(canvas_format or "native").lower()
    for row in rows:
        if row.get("html"):
            row["html"] = apply_format(row["html"], fmt)
        row["format"] = fmt
        row["width"], row["height"] = format_dimensions(fmt)
    return rows


def render_single(project, evidence, headline, subtitle, design, canvas_format: str = "native") -> str:
    html_text = m5_render.render_single(project, evidence, headline, subtitle, design)
    return apply_format(html_text, canvas_format)


def render_slide(slide, project, *, slide_number: int, slide_total: int, global_design=None, canvas_format: str = "native") -> str:
    html_text = m5_render.render_slide(
        slide,
        project,
        slide_number=slide_number,
        slide_total=slide_total,
        global_design=global_design,
    )
    return apply_format(html_text, canvas_format)
