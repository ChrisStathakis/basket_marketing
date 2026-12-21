"""M9 design system: local-only portrait video shell, themes and safe margins.

M9 is intentionally isolated from the M5/M6 image export flows. This module
owns the 1080x1920 safe-area layout, public theme tokens, official C&S logo
embedding and typography used by the deterministic video engine and the static
M9.1 design storyboards. No guides are included in exported scene frames.
"""
from __future__ import annotations

import html
from functools import lru_cache
from typing import Mapping

from analytics.services.prototypes_m21 import logo_uri

CANVAS = {"width": 1080, "height": 1920, "fps": 30}
SAFE_MARGINS = {"top": 180, "bottom": 320, "left": 72, "right": 140}
SAFE_BOX = {
    "left": SAFE_MARGINS["left"],
    "top": SAFE_MARGINS["top"],
    "width": CANVAS["width"] - SAFE_MARGINS["left"] - SAFE_MARGINS["right"],
    "height": CANVAS["height"] - SAFE_MARGINS["top"] - SAFE_MARGINS["bottom"],
    "right": CANVAS["width"] - SAFE_MARGINS["right"],
    "bottom": CANVAS["height"] - SAFE_MARGINS["bottom"],
}

THEMES = {
    "wednesday": {
        "key": "wednesday",
        "name": "Wednesday - Stat Drop",
        "series_label": "WEDNESDAY \u00b7 STAT DROP",
        "bg": "#0B1120",
        "surface": "#111C30",
        "primary": "#F97316",
        "primary_rgb": "249,115,22",
        "highlight": "#FBBF24",
        "highlight_rgb": "251,191,36",
        "secondary": "#FB923C",
        "secondary_rgb": "251,146,60",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "grid": "#263449",
        "panel": "rgba(17,28,48,.72)",
        "panel_border": "rgba(148,163,184,.22)",
    },
    "sunday": {
        "key": "sunday",
        "name": "Sunday - Matchup Watch",
        "series_label": "SUNDAY \u00b7 MATCHUP WATCH",
        "bg": "#081426",
        "surface": "#10233D",
        "primary": "#38BDF8",
        "primary_rgb": "56,189,248",
        "highlight": "#2DD4BF",
        "highlight_rgb": "45,212,191",
        "secondary": "#60A5FA",
        "secondary_rgb": "96,165,250",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "grid": "#203B55",
        "panel": "rgba(16,35,61,.72)",
        "panel_border": "rgba(148,163,184,.22)",
    },
}

PUBLIC_BANNED_TERMS = ("ppp", "ortg", "drtg", "snapshot", "matchup edge", "validation")


class M9DesignError(ValueError):
    pass


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def theme(key: str) -> dict:
    try:
        return THEMES[key]
    except KeyError as exc:
        raise M9DesignError(f"Unknown M9 theme: {key}") from exc


@lru_cache(maxsize=1)
def official_logo_uri() -> str:
    """Return the local official C&S logo data URI (no network)."""
    return logo_uri()


def _css_vars(theme_name: str) -> str:
    t = theme(theme_name)
    return ";".join([
        f"--m9-bg:{t['bg']}",
        f"--m9-surface:{t['surface']}",
        f"--m9-primary:{t['primary']}",
        f"--m9-primary-rgb:{t['primary_rgb']}",
        f"--m9-highlight:{t['highlight']}",
        f"--m9-highlight-rgb:{t['highlight_rgb']}",
        f"--m9-secondary:{t['secondary']}",
        f"--m9-secondary-rgb:{t['secondary_rgb']}",
        f"--m9-text:{t['text']}",
        f"--m9-muted:{t['muted']}",
        f"--m9-grid:{t['grid']}",
        "--m9-font-display:'Bahnschrift','Arial Narrow','Segoe UI',Arial,sans-serif",
        "--m9-font-body:'Segoe UI',Arial,sans-serif",
        f"--m9-safe-left:{SAFE_MARGINS['left']}px",
        f"--m9-safe-top:{SAFE_MARGINS['top']}px",
        f"--m9-safe-width:{SAFE_BOX['width']}px",
        f"--m9-safe-height:{SAFE_BOX['height']}px",
    ])


BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;overflow:hidden;background:#050a14}
body{font-family:var(--m9-font-body);color:var(--m9-text);-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1}
*,*:before,*:after{transition:none!important;animation:none!important;caret-color:transparent}
.m9-root{position:relative;width:1080px;height:1920px;overflow:hidden;background:var(--m9-bg);color:var(--m9-text);font-family:var(--m9-font-body)}
.m9-bg{position:absolute;inset:0;background:
  radial-gradient(820px 720px at 94% 3%,rgba(var(--m9-primary-rgb),.17),transparent 64%),
  radial-gradient(720px 700px at 2% 96%,rgba(var(--m9-highlight-rgb),.10),transparent 62%),
  linear-gradient(166deg,var(--m9-bg) 0%,#070f1d 52%,var(--m9-bg) 100%)}
.m9-bg:before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(148,163,184,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.035) 1px,transparent 1px);background-size:54px 54px;mask-image:linear-gradient(180deg,rgba(0,0,0,.75),rgba(0,0,0,.16) 58%,transparent 92%)}
.m9-top-accent{position:absolute;left:0;right:0;top:0;height:8px;background:linear-gradient(90deg,var(--m9-primary),var(--m9-highlight) 58%,transparent)}
.m9-safe{position:absolute;left:var(--m9-safe-left);top:var(--m9-safe-top);width:var(--m9-safe-width);height:var(--m9-safe-height);display:flex;flex-direction:column;gap:14px;overflow:visible}
.m9-header{height:64px;flex:0 0 64px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.m9-brand{display:flex;align-items:center;gap:14px;min-width:0}
.m9-logo{width:56px;height:56px;border-radius:13px;display:block;flex:0 0 56px;box-shadow:0 8px 22px rgba(0,0,0,.32)}
.m9-wordmark{font-family:var(--m9-font-display);font-size:29px;line-height:1;letter-spacing:.085em;font-weight:800;white-space:nowrap}
.m9-wordmark b{color:var(--m9-primary);font-weight:800}
.m9-wordmark-sub{font-size:13px;line-height:1;letter-spacing:.22em;color:var(--m9-muted);font-weight:700;margin-top:6px;text-transform:uppercase;white-space:nowrap}
.m9-series{text-align:right;min-width:0}
.m9-series-label{font-family:var(--m9-font-display);font-size:22px;line-height:1.05;font-weight:800;letter-spacing:.08em;color:var(--m9-primary);white-space:nowrap}
.m9-series-episode{font-size:18px;line-height:1.05;color:var(--m9-muted);font-weight:700;letter-spacing:.12em;margin-top:5px;text-transform:uppercase;white-space:nowrap}
.m9-hook{flex:none;min-height:0}
.m9-kicker{font-family:var(--m9-font-display);font-size:24px;line-height:1.1;letter-spacing:.13em;text-transform:uppercase;color:var(--m9-primary);font-weight:800}
.m9-headline{font-family:var(--m9-font-display);font-size:82px;line-height:.94;font-weight:800;letter-spacing:-1.2px;color:var(--m9-text);margin-top:8px}
.m9-headline.h-medium{font-size:74px}
.m9-headline.h-long{font-size:66px}
.m9-headline.h-xlong{font-size:58px}
.m9-subhead{font-size:31px;line-height:1.22;color:#CBD5E1;font-weight:500;margin-top:8px;letter-spacing:.005em}
.m9-stage{flex:1 1 0;min-height:0;position:relative;display:flex;align-items:center;justify-content:center}
.m9-stage > svg{display:block;width:100%;height:100%;overflow:visible}
.m9-bottom{flex:none;display:flex;flex-direction:column;gap:10px;min-height:0}
.m9-card{background:var(--m9-panel);border:1px solid var(--m9-panel-border);border-radius:16px;padding:11px 16px 12px}
.m9-takeaway{border-left:3px solid var(--m9-primary)}
.m9-question{border-left:3px solid var(--m9-highlight);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(255,255,255,.02)),var(--m9-panel)}
.m9-card-label{font-family:var(--m9-font-display);font-size:18px;line-height:1.1;letter-spacing:.14em;text-transform:uppercase;font-weight:800;color:var(--m9-primary)}
.m9-question .m9-card-label{color:var(--m9-highlight)}
.m9-takeaway-text{font-size:29px;line-height:1.22;color:var(--m9-text);font-weight:600;margin-top:5px}
.m9-question-text{font-size:33px;line-height:1.17;color:var(--m9-text);font-weight:700;margin-top:4px}
.m9-footer{flex:none;border-top:1px solid rgba(148,163,184,.22);padding-top:8px;display:flex;flex-direction:column;gap:3px}
.m9-footer-source{font-size:25px;line-height:1.18;color:#E2E8F0;font-weight:600;letter-spacing:.01em}
.m9-footer-meta{font-size:23px;line-height:1.2;color:#94A3B8;font-weight:500}
.m9-chart text,.m9-stage text{font-family:var(--m9-font-body)}
.m9-disp{font-family:var(--m9-font-display)!important}
.m9-muted{fill:var(--m9-muted);color:var(--m9-muted)}
.m9-halo{paint-order:stroke;stroke:var(--m9-bg);stroke-width:6px;stroke-linejoin:round}
.m9-panel{fill:rgba(255,255,255,.035);stroke:rgba(148,163,184,.20);stroke-width:1.5}
.m9-gridline{stroke:var(--m9-grid);stroke-width:1.5}
.m9-dot,[data-anim="scale-in"],[data-anim="dot-in"]{transform-box:fill-box;transform-origin:center}
.m9-dash{stroke-dasharray:8 8}
.m9-pill{fill:rgba(var(--m9-primary-rgb),.14);stroke:rgba(var(--m9-primary-rgb),.42);stroke-width:1.5}
"""


def base_css(theme_name: str) -> str:
    return BASE_CSS + "\n.m9-root{" + _css_vars(theme_name) + "}\n"


def headline_class(text: str) -> str:
    length = len(str(text or ""))
    if length > 42:
        return "h-xlong"
    if length > 31:
        return "h-long"
    if length > 22:
        return "h-medium"
    return ""


def build_scene_document(scene: Mapping, stage_html: str) -> str:
    """Wrap a stage SVG/HTML inside the M9 portrait shell (no guides)."""
    theme_name = str(scene.get("theme") or "wednesday")
    t = theme(theme_name)
    header = scene.get("header") or {}
    hook = scene.get("hook") or {}
    footer = scene.get("footer") or {}
    takeaway = scene.get("takeaway") or {}
    question = scene.get("question") or {}
    series_label = header.get("series_label") or t["series_label"]
    episode = header.get("episode") or ""
    takeaway_start = float(takeaway.get("start", 18.0))
    question_start = float(question.get("start", 21.0))
    hook_start = 0.10
    headline = str(hook.get("headline") or "")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=1080,height=1920,initial-scale=1">
<title>{esc(scene.get('id', 'M9'))} - {esc(scene.get('title', 'Catch & Stats'))}</title>
<style>{base_css(theme_name)}</style></head>
<body class="m9-page" data-theme="{esc(theme_name)}">
<div class="m9-root" id="m9-root">
  <div class="m9-bg"></div>
  <div class="m9-top-accent"></div>
  <div class="m9-safe" id="m9-safe">
    <header class="m9-header" data-safe="header">
      <div class="m9-brand">
        <img class="m9-logo" src="{official_logo_uri()}" alt="Catch &amp; Stats">
        <div>
          <div class="m9-wordmark">CATCH<b>&amp;</b>STATS</div>
          <div class="m9-wordmark-sub">EuroLeague Basketball</div>
        </div>
      </div>
      <div class="m9-series">
        <div class="m9-series-label">{esc(series_label)}</div>
        <div class="m9-series-episode">{esc(episode)}</div>
      </div>
    </header>
    <section class="m9-hook" data-safe="hook">
      <div class="m9-kicker" data-anim="fade-up" data-start="{hook_start:.2f}" data-dur="0.45">{esc(hook.get('kicker', ''))}</div>
      <h1 class="m9-headline {headline_class(headline)}" data-anim="fade-up" data-start="{hook_start + 0.25:.2f}" data-dur="0.75">{esc(headline)}</h1>
      <div class="m9-subhead" data-anim="fade-up" data-start="{hook_start + 0.85:.2f}" data-dur="0.65">{esc(hook.get('subhead', ''))}</div>
    </section>
    <main class="m9-stage m9-chart" id="m9-stage" data-safe="stage">{stage_html}</main>
    <section class="m9-bottom" data-safe="bottom">
      <div class="m9-card m9-takeaway" data-anim="fade-up" data-start="{takeaway_start:.2f}" data-dur="0.75">
        <div class="m9-card-label">Takeaway</div>
        <div class="m9-takeaway-text">{esc(takeaway.get('text', ''))}</div>
      </div>
      <div class="m9-card m9-question" data-anim="fade-up" data-start="{question_start:.2f}" data-dur="0.70">
        <div class="m9-card-label">Your take</div>
        <div class="m9-question-text">{esc(question.get('text', ''))}</div>
      </div>
    </section>
    <footer class="m9-footer" data-safe="footer">
      <div class="m9-footer-source" data-anim="fade-up" data-start="0.35" data-dur="0.50">{esc(footer.get('source', 'Source: Catch & Stats'))}</div>
      <div class="m9-footer-meta" data-anim="fade-up" data-start="0.50" data-dur="0.50">{esc(footer.get('meta', ''))}</div>
    </footer>
  </div>
</div>
</body></html>"""
