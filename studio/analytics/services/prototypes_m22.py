"""M2.2 final visual polish.

Shorter, fan-facing headlines; recognizable Sunday team names; prominent
fixtures; less technical public copy; actual G5 labels with separate five-game
averages. Same pinned M2.1 snapshot/fixtures for direct comparison.
"""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings

from analytics.services.metrics import safe_float
from analytics.services.prototypes import THEMES, aggregate_team_stats
from analytics.services.prototypes_m21 import (
    assign_sunday_numbers,
    fixture_meta,
    line_svg,
    load_pin,
    logo_uri,
    pace_finding,
    positional_comparison,
    recent_form_alignment,
    scatter_svg,
    three_point_finding,
    usage_finding,
    long_date,
)
from analytics.services.schedule import active_season, game_context

SHORT_NAMES = {
    "Olympiacos Piraeus": "Olympiacos",
    "Partizan Mozzart Bet Belgrade": "Partizan",
    "Kosner Baskonia Vitoria-Gasteiz": "Baskonia",
    "Paris Basketball": "Paris",
    "LDLC ASVEL Villeurbanne": "ASVEL",
    "Dubai Basketball": "Dubai",
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def short_team(name: str) -> str:
    if name in SHORT_NAMES:
        return SHORT_NAMES[name]
    parts = (name or "").split()
    return parts[0] if parts else (name or "")


def season_short(title: str) -> str:
    if title and "-" in title:
        start, end = title.split("-", 1)
        return f"{start}–{end[-2:]}"
    return title or ""


def fixture_band(game) -> str:
    return f"""
    <div class="fixture-band">
      <span class="fixture-date">{esc((game.date_played.strftime('%d %b %Y') if game.date_played else 'Date TBC').upper())}</span>
      <span class="fixture-round">ROUND {esc(game.round_title)}</span>
    </div>"""


def headline_class(text: str) -> str:
    plain = text.replace("<span class='accent'>", "").replace("</span>", "")
    if len(plain) > 58:
        return "headline xlong"
    if len(plain) > 42:
        return "headline long"
    return "headline"


M22_CSS = """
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
.kicker{color:var(--muted);font-size:19px;font-weight:700;letter-spacing:.13em;text-transform:uppercase;margin:30px 0 16px}
.headline{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:106px;line-height:.9;letter-spacing:-.03em;margin:0 0 18px;max-width:930px;font-weight:700}
.headline.long{font-size:88px}
.headline.xlong{font-size:76px}
.headline .accent{color:var(--primary)}
.subhead{font-size:32px;line-height:1.25;color:var(--muted);max-width:900px;margin:0 0 18px}
.body{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center}
.chart{width:100%;display:flex;align-items:flex-start}
.chart svg{width:100%;height:auto;display:block}
.fixture-band{display:flex;align-items:center;gap:20px;margin:0 0 18px;padding:10px 0;border-top:1px solid var(--grid);border-bottom:1px solid var(--grid)}
.fixture-date{font-family:Bahnschrift,sans-serif;font-size:30px;font-weight:700;color:var(--primary);letter-spacing:.03em}
.fixture-round{font-size:20px;color:var(--muted);letter-spacing:.12em}
.team-row{display:grid;grid-template-columns:1fr 58px 1fr;align-items:stretch;gap:12px;margin-bottom:18px}
.team-panel{background:var(--surface);border:1px solid var(--grid);border-radius:18px;padding:18px 20px;display:flex;flex-direction:column;gap:3px;min-width:0}
.team-panel.left{border-top:4px solid var(--primary)}
.team-panel.right{border-top:4px solid var(--highlight);text-align:right;align-items:flex-end}
.logo-slot{width:82px;height:82px;border-radius:16px;background:var(--primary);color:#071018;display:flex;align-items:center;justify-content:center;font-family:Bahnschrift,sans-serif;font-size:27px;font-weight:800;letter-spacing:.04em;margin-bottom:9px}
.team-panel.right .logo-slot{background:var(--highlight)}
.short-name{font-family:Bahnschrift,sans-serif;font-size:39px;font-weight:700;line-height:1}
.full-name{color:var(--muted);font-size:16px;line-height:1.2;min-height:19px}
.record{color:var(--muted);font-size:18px;margin-top:7px}
.team-diff{font-family:Bahnschrift,sans-serif;color:var(--highlight);font-size:48px;line-height:1;margin-top:3px}
.team-diff small{font-family:'Segoe UI',Arial,sans-serif;color:var(--muted);font-size:14px;letter-spacing:.03em}
.vs{color:var(--muted);font-size:20px;font-weight:800;display:flex;align-items:center;justify-content:center}
.stat-table{display:flex;flex-direction:column;gap:14px;margin-top:2px}
.stat-row{display:grid;grid-template-columns:1fr 190px 1fr;align-items:center;gap:18px}
.stat-value{font-family:Bahnschrift,sans-serif;font-size:34px}
.stat-row .left{text-align:right}
.stat-label{text-align:center;color:var(--muted);font-size:18px;line-height:1.2}
.stat-bar{height:10px;background:var(--grid);border-radius:999px;overflow:hidden;margin-top:5px}
.stat-bar i{display:block;height:100%;border-radius:999px;background:var(--primary)}
.stat-row .right .stat-bar i{background:var(--highlight)}
.takeaway{font-size:29px;line-height:1.28;color:var(--text);border-left:6px solid var(--primary);padding-left:20px;margin-top:14px;max-width:900px}
.takeaway b{color:var(--highlight)}
.duo-header{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:8px}
.duo-panel{background:var(--surface);border:1px solid var(--grid);border-radius:14px;padding:14px 18px}
.duo-panel:first-child{border-left:4px solid var(--primary)}
.duo-panel:last-child{border-right:4px solid var(--highlight);text-align:right}
.duo-short{font-family:Bahnschrift,sans-serif;font-size:32px;font-weight:700}
.duo-full{color:var(--muted);font-size:15px}
.pos-table{display:flex;flex-direction:column;margin-top:2px}
.pos-head,.pos-row{display:grid;grid-template-columns:165px repeat(4,1fr);gap:8px;align-items:center}
.pos-head{color:var(--muted);font-size:14px;font-weight:700;letter-spacing:.02em;padding-bottom:8px;border-bottom:1px solid var(--grid)}
.pos-head span:not(:first-child){text-align:center}
.pos-row{padding:12px 0;border-bottom:1px solid var(--grid)}
.pos-row.highlight{background:rgba(56,189,248,.08);margin:0 -10px;padding-left:10px;padding-right:10px;border-radius:9px;border-bottom-color:transparent}
.pos-name{font-family:Bahnschrift,sans-serif;font-size:24px}
.pos-cell{text-align:center}
.pos-cell b{display:block;font-family:Bahnschrift,sans-serif;font-size:27px;font-weight:700}
.pos-bar{height:8px;background:var(--grid);border-radius:999px;overflow:hidden;margin-top:5px}
.pos-bar i{display:block;height:100%;border-radius:999px;background:var(--primary)}
.pos-cell.allow .pos-bar i{background:var(--highlight)}
.form-averages{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:10px}
.avg-card{background:var(--surface);border:1px solid var(--grid);border-radius:14px;padding:12px 17px;display:flex;align-items:center;gap:12px}
.avg-card .mark{font-family:Bahnschrift,sans-serif;font-size:23px;color:var(--primary);font-weight:700;min-width:58px}
.avg-card .lbl{color:var(--muted);font-size:15px;line-height:1.2}
.avg-card .val{margin-left:auto;font-family:Bahnschrift,sans-serif;font-size:31px;color:var(--highlight)}
.avg-card .val small{font-family:'Segoe UI',Arial,sans-serif;color:var(--muted);font-size:11px}
.form-detail{display:flex;flex-direction:column;gap:4px;margin-top:4px;color:var(--muted);font-size:16px;line-height:1.3}
.form-line{display:flex;gap:12px;align-items:baseline}
.form-line b{color:var(--text);font-size:17px;min-width:54px}
.form-line span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.footer{border-top:1px solid var(--grid);padding-top:14px;display:flex;justify-content:space-between;align-items:flex-end;gap:24px;color:var(--muted);font-size:17px;line-height:1.35}
.footer .sample{text-align:right;white-space:nowrap}
.footer b{color:var(--text)}
"""


def page(*, series, issue, date_label, kicker, headline, subhead, body, footer_source, sample, extra_css=""):
    theme = THEMES[series]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>{M22_CSS}{extra_css}</style></head>
<body style="--bg:{theme['bg']};--surface:{theme['surface']};--primary:{theme['primary']};--highlight:{theme['highlight']};--secondary:{theme['secondary']};--text:{theme['text']};--muted:{theme['muted']};--grid:{theme['grid']};">
<div class="slide">
  <div class="top">
    <div class="brand"><img src="{logo_uri()}" alt=""><div class="wordmark">CATCH<b>&amp;</b>STATS<em>CONTENT STUDIO</em></div></div>
    <div class="series">{esc('WEDNESDAY / STAT DROP' if series == 'wednesday' else 'SUNDAY / MATCHUP WATCH')}</div>
    <div class="issue"><strong>{esc(issue)}</strong>{esc(date_label)}</div>
  </div>
  <div class="kicker">{esc(kicker)}</div>
  <div class="{headline_class(headline)}">{headline}</div>
  <div class="subhead">{subhead}</div>
  <div class="body">{body}</div>
  <div class="footer"><div>{footer_source}</div><div class="sample">{sample}</div></div>
</div>
</body></html>"""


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


def team_panel(ts, season, agg, side):
    return f"""
    <div class="team-panel {side}">
      <div class="logo-slot">{esc(ts.team.mark)}</div>
      <div class="short-name">{esc(short_team(ts.team.name))}</div>
      <div class="full-name">{esc(ts.team.name)}</div>
      <div class="record">{ts.wins}–{ts.losses} · {ts.games_played} completed games</div>
      <div class="team-diff">{ts.ppp_diff*100:+.1f}<small> per 100 poss.</small></div>
    </div>"""


def build_payloads():
    pin = load_pin()
    season = active_season()
    snap = pin["snapshot"]
    source_date = datetime.fromisoformat(snap["created_at"]).astimezone(ZoneInfo("Europe/Athens")).strftime("%d %b %Y")
    source = f"Source: Catch &amp; Stats · {source_date}"
    season_label = season_short(season.title if season else "")
    pace = pace_finding()
    usage = usage_finding()
    three = three_point_finding()
    if not (pace["supported"] and usage["supported"] and three["supported"]):
        raise RuntimeError("M2.2 headline support check failed")
    top3 = pace["top3"]
    nunn, hifi = usage["nunn"], usage["hifi"]
    bonga, volume = three["top"], three["volume"]

    pace_rows = [{"id": t.team.api_id, "pace": t.pace, "diff": (t.ppp_diff or 0) * 100} for t in pace["rows"]]
    pace_marks = {t.team.api_id for t in top3}
    pace_labels = {t.team.api_id: f"{t.team.mark} {t.ppp_diff*100:+.1f}" for t in top3}
    pace_svg = scatter_svg(
        pace_rows, "pace", "diff", "PACE · POSSESSIONS PER 40 MIN", "POINTS PER POSSESSION DIFF. / 100",
        x_fmt=lambda v: f"{v:.1f}", y_fmt=lambda v: f"{v:+.1f}",
        highlights=pace_marks, labels=pace_labels,
        vline=pace["median_pace"], vline_label=f"median pace {pace['median_pace']:.1f}",
    )
    p1 = {
        "slug": "wednesday_01_pace_vs_ppp_differential", "series": "wednesday",
        "issue": "STAT DROP 01",
        "html": page(
            series="wednesday", issue="STAT DROP 01", date_label=source_date,
            kicker="PACE AND EFFICIENCY",
            headline="The Best Differentials Come at a Slower Pace",
            subhead=f"Top three points-per-possession differentials all sit below the {pace['median_pace']:.1f} median pace. OLY +{top3[0].ppp_diff*100:.1f}, PAO +{top3[1].ppp_diff*100:.1f}, FBT +{top3[2].ppp_diff*100:.1f} per 100.",
            body=f'<div class="chart">{pace_svg}</div>',
            footer_source=source,
            sample="<b>20 teams</b> · 16 completed games each · 2026–27",
        ),
        "meta": {
            "kind": "pace_vs_ppp", "headline": "The Best Differentials Come at a Slower Pace",
            "headline_support": {"scope": "top three by points-per-possession differential",
                                  "all_top3_below_median_pace": True,
                                  "median_pace": round(pace["median_pace"], 2),
                                  "top3": [{"team": short_team(t.team.name), "pace": t.pace,
                                             "differential_per100": round(t.ppp_diff*100, 1)} for t in top3]},
            "filters": "All 20 current teams; completed games only.", "units": "points per possession differential per 100 possessions",
            "pinned_snapshot_id": snap["id"],
        },
    }

    usage_rows = [{"id": r["id"], "usage": r["usage"], "ts": r["ts"]*100} for r in usage["rows"]]
    usage_marks = {nunn["id"], hifi["id"]}
    usage_labels = {
        nunn["id"]: f"{nunn['last']} {nunn['ts']*100:.1f}%",
        hifi["id"]: f"{hifi['last']} {hifi['ts']*100:.1f}%",
    }
    usage_svg = scatter_svg(
        usage_rows, "usage", "ts", "USAGE %", "TRUE SHOOTING %",
        x_fmt=lambda v: f"{v:.0f}%", y_fmt=lambda v: f"{v:.0f}%",
        highlights=usage_marks, labels=usage_labels,
        hline=usage["median_ts"]*100, hline_label=f"median true shooting {usage['median_ts']*100:.1f}%",
        vline=30, vline_label="30% usage",
    )
    p2 = {
        "slug": "wednesday_02_usage_vs_true_shooting", "series": "wednesday",
        "issue": "STAT DROP 02",
        "html": page(
            series="wednesday", issue="STAT DROP 02", date_label=source_date,
            kicker="HIGH-USAGE SCORING",
            headline="Nunn Leads High-Usage Scorers in True Shooting",
            subhead=f"Highest true shooting among {len(usage['high'])} qualified players at 30%+ usage. Hifi carries the heaviest load: {hifi['usage']:.1f}% usage.",
            body=f'<div class="chart">{usage_svg}</div>',
            footer_source=source,
            sample="<b>190 qualified players</b> · min 5 GP, 15 MPG · 2026–27",
        ),
        "meta": {
            "kind": "usage_vs_ts", "headline": "Nunn Leads High-Usage Scorers in True Shooting",
            "headline_support": {"scope": "qualified players with 30%+ usage", "group_size": len(usage["high"]),
                                  "featured": [{"player": nunn["player"], "team": short_team(nunn["team"]), "usage": nunn["usage"], "ts": nunn["ts"]},
                                               {"player": hifi["player"], "team": short_team(hifi["team"]), "usage": hifi["usage"], "ts": hifi["ts"]}]},
            "filters": "Min 5 GP, 15 MPG.", "units": "usage %; true shooting %",
            "pinned_snapshot_id": snap["id"],
        },
    }

    three_rows = [{"id": r["id"], "attempts": r["attempts"], "pct": r["pct"]} for r in three["rows"]]
    three_marks = {bonga["id"], volume["id"]}
    three_labels = {
        bonga["id"]: f"{bonga['last']} {bonga['pct']:.1f}% · {bonga['attempts']:.0f} 3PA",
        volume["id"]: f"{volume['last']} {volume['pct']:.1f}% · {volume['attempts']:.0f} 3PA",
    }
    three_svg = scatter_svg(
        three_rows, "attempts", "pct", "THREE-POINT ATTEMPTS", "THREE-POINT %",
        x_fmt=lambda v: f"{v:.0f}", y_fmt=lambda v: f"{v:.0f}%",
        highlights=three_marks, labels=three_labels, vline=25,
    )
    p3 = {
        "slug": "wednesday_03_three_point_snipers", "series": "wednesday",
        "issue": "STAT DROP 03",
        "html": page(
            series="wednesday", issue="STAT DROP 03", date_label=source_date,
            kicker="THREE-POINT SHOOTING",
            headline="Bonga Leads in Accuracy. Grigonis Brings the Volume.",
            subhead=f"In the 25-attempt sample, Bonga leads three-point accuracy. Among 50%+ shooters, Grigonis has the most attempts.",
            body=f'<div class="chart">{three_svg}</div>',
            footer_source=source,
            sample="<b>141 players</b> · min 5 GP, 25 3PA · 2026–27",
        ),
        "meta": {
            "kind": "three_point_snipers", "headline": "Bonga Leads in Accuracy. Grigonis Brings the Volume.",
            "headline_support": {"scope": "min 25 3PA; 50%+ shooters", "featured": [
                {"player": bonga["player"], "team": short_team(bonga["team"]), "attempts": bonga["attempts"], "pct": bonga["pct"]},
                {"player": volume["player"], "team": short_team(volume["team"]), "attempts": volume["attempts"], "pct": volume["pct"]},
            ]},
            "filters": "Min 5 GP, 25 3PA.", "units": "three-point percentage and attempts",
            "pinned_snapshot_id": snap["id"],
        },
    }

    contexts = {slug: game_context(game) for slug, game in pin["fixtures"].items()}
    sunday_slugs = ["sunday_01_team_matchup", "sunday_02_positional_matchup", "sunday_03_recent_form"]
    team_ctx = contexts["sunday_01_team_matchup"]
    pos_ctx = contexts["sunday_02_positional_matchup"]
    form_ctx = contexts["sunday_03_recent_form"]
    team_issue = f"MATCHUP {sunday_slugs.index('sunday_01_team_matchup')+1:02d}"
    pos_issue = f"MATCHUP {sunday_slugs.index('sunday_02_positional_matchup')+1:02d}"
    form_issue = f"MATCHUP {sunday_slugs.index('sunday_03_recent_form')+1:02d}"

    home, away = team_ctx["home_ts"], team_ctx["away_ts"]
    home_agg = aggregate_team_stats(home.team, home.season)
    away_agg = aggregate_team_stats(away.team, away.season)
    game = team_ctx["game"]
    home_short = short_team(home.team.name)
    away_short = short_team(away.team.name)
    stronger = home if (home.ppp_diff or 0) >= (away.ppp_diff or 0) else away
    better_efg = home if (home_agg["efg"] or 0) >= (away_agg["efg"] or 0) else away
    team_headline = f"{home_short} vs {away_short}: The Efficiency Gap"
    if stronger is better_efg:
        team_takeaway = (
            f'<div class="takeaway">{esc(short_team(stronger.team.name))} pairs the stronger '
            f'differential with the better effective field-goal percentage.</div>'
        )
    else:
        team_takeaway = (
            f'<div class="takeaway">{esc(short_team(stronger.team.name))} brings the stronger '
            f'differential; {esc(short_team(better_efg.team.name))} owns the better effective '
            f'field-goal percentage.</div>'
        )
    team_body = f"""
    {fixture_band(game)}
    <div class="team-row">
      {team_panel(home, home.season, home_agg, "left")}
      <div class="vs">VS</div>
      {team_panel(away, away.season, away_agg, "right")}
    </div>
    <div class="stat-table">
      {''.join(stat_row(label, hv, av, fmt, maxv) for label, hv, av, fmt, maxv in [
        ("Points per possession", home.ppp, away.ppp, lambda v: f"{v:.3f}", 1.2),
        ("Points allowed per possession", home.allowed_ppp, away.allowed_ppp, lambda v: f"{v:.3f}", 1.2),
        ("Effective field goal %", home_agg["efg"], away_agg["efg"], lambda v: f"{v*100:.1f}%", .65),
      ])}
    </div>
    {team_takeaway}
    """
    p4 = {
        "slug": "sunday_01_team_matchup", "series": "sunday",
        "issue": team_issue,
        "html": page(
            series="sunday", issue=team_issue, date_label=source_date,
            kicker="TEAM EFFICIENCY",
            headline=team_headline,
            subhead=f"Points per possession differential per 100: {home.ppp_diff*100:+.1f} vs {away.ppp_diff*100:+.1f}.",
            body=team_body,
            footer_source=source,
            sample="<b>16 completed games each</b> · 2026–27",
        ),
        "meta": {
            "kind": "sunday_01_team_matchup", "headline": team_headline,
            "fixture": fixture_meta(game),
            "headline_support": {"home_differential_per100": round(home.ppp_diff*100, 1),
                                  "away_differential_per100": round(away.ppp_diff*100, 1)},
            "teams": [{"team": home.team.name, "short": short_team(home.team.name), "record": f"{home.wins}-{home.losses}",
                       "ppp": home.ppp, "allowed_ppp": home.allowed_ppp, "ppp_diff_per100": round(home.ppp_diff*100, 1),
                       "efg": home_agg["efg"]},
                      {"team": away.team.name, "short": short_team(away.team.name), "record": f"{away.wins}-{away.losses}",
                       "ppp": away.ppp, "allowed_ppp": away.allowed_ppp, "ppp_diff_per100": round(away.ppp_diff*100, 1),
                       "efg": away_agg["efg"]}],
            "filters": "Completed games only; 16 GP each.", "units": "points per possession; per 100 possessions",
            "pinned_snapshot_id": snap["id"],
        },
    }

    pos_home, pos_away = pos_ctx["home_ts"], pos_ctx["away_ts"]
    pos = positional_comparison(pos_home.stats or {}, pos_away.stats or {})
    forwards = next(row for row in pos["rows"] if row["key"] == "forward")
    pos_home_short = short_team(pos_home.team.name)
    pos_away_short = short_team(pos_away.team.name)
    pos_headline = f"{pos_home_short}'s Forwards Take Center Stage"
    pos_head = f"""
    <div class="pos-head"><span>POSITION</span><span>{esc(pos_home_short.upper())} OFFENSE</span><span>{esc(pos_away_short.upper())} ALLOWS</span><span>{esc(pos_away_short.upper())} OFFENSE</span><span>{esc(pos_home_short.upper())} ALLOWS</span></div>"""
    pos_rows = []
    for row in pos["rows"]:
        highlight = " highlight" if row["key"] == "forward" else ""
        cells = []
        for value, allow in ((row["home_offense"], False), (row["away_allowed"], True),
                             (row["away_offense"], False), (row["home_allowed"], True)):
            width = (value or 0) / pos["max_value"] * 100 if pos["max_value"] else 0
            cells.append(f'<div class="pos-cell {"allow" if allow else ""}"><b>{value:.3f}</b><div class="pos-bar"><i style="width:{width:.1f}%"></i></div></div>')
        pos_rows.append(f'<div class="pos-row{highlight}"><div class="pos-name">{esc(row["label"])}</div>{"".join(cells)}</div>')
    pos_body = f"""
    {fixture_band(pos_ctx["game"])}
    <div class="duo-header">
      <div class="duo-panel"><div class="duo-short">{esc(pos_home_short)}</div><div class="duo-full">{esc(pos_home.team.name)}</div></div>
      <div class="duo-panel"><div class="duo-short">{esc(pos_away_short)}</div><div class="duo-full">{esc(pos_away.team.name)}</div></div>
    </div>
    <div class="pos-table">{pos_head}{''.join(pos_rows)}</div>
    <div class="takeaway">{esc(pos_home_short)}'s forwards are the bright spot in this positional profile.</div>
    """
    p5 = {
        "slug": "sunday_02_positional_matchup", "series": "sunday",
        "issue": pos_issue,
        "html": page(
            series="sunday", issue=pos_issue, date_label=source_date,
            kicker="POSITIONAL SCORING",
            headline=pos_headline,
            subhead=f"{forwards['home_offense']:.3f} points per team possession; {pos_away_short} allows {forwards['away_allowed']:.3f}.",
            body=pos_body,
            footer_source=source,
            sample="<b>16 completed games each</b> · points per team possession · 2026–27",
        ),
        "meta": {
            "kind": "sunday_02_positional_matchup", "headline": pos_headline,
            "fixture": fixture_meta(pos_ctx["game"]),
            "headline_support": {"featured_position": "forwards", "home_offense": forwards["home_offense"],
                                  "away_allowed": forwards["away_allowed"]},
            "positional_rows": pos["rows"], "max_value": pos["max_value"],
            "denominator": "team possessions", "units": "points per team possession",
            "qualification": "16 completed games each",
            "pinned_snapshot_id": snap["id"],
        },
    }

    alignment = recent_form_alignment(form_ctx["home_form"], form_ctx["away_form"])
    fh, fa = form_ctx["home_ts"], form_ctx["away_ts"]
    form_svg = line_svg(alignment, fh.team.mark, fa.team.mark)
    fh_short = short_team(fh.team.name)
    fa_short = short_team(fa.team.name)
    form_gap = abs(alignment["away_avg"] - alignment["home_avg"])
    leader, trailer = (fa, fh) if alignment["away_avg"] >= alignment["home_avg"] else (fh, fa)
    form_headline = f"{short_team(leader.team.name)} and {short_team(trailer.team.name)}: A {form_gap:.1f}-Point Gap per 100"
    detail_lines = []
    for label, key in ((fh.team.mark, "home"), (fa.team.mark, "away")):
        parts = []
        for row in alignment["rows"]:
            d = row[key]["date"][5:] if row[key]["date"] else "—"
            parts.append(f"{d} {row[key]['opponent_mark']}")
        detail_label = fh_short if key == "home" else fa_short
        detail_lines.append(f'<div class="form-line"><b>{esc(detail_label)}</b><span>{" · ".join(esc(p) for p in parts)}</span></div>')
    form_body = f"""
    {fixture_band(form_ctx["game"])}
    <div class="chart">{form_svg}</div>
    <div class="form-averages">
      <div class="avg-card"><span class="mark">{esc(fa_short)}</span><div class="lbl">Five-game average</div><div class="val">{alignment["away_avg"]:+.1f}<small> / 100</small></div></div>
      <div class="avg-card"><span class="mark">{esc(fh_short)}</span><div class="lbl">Five-game average</div><div class="val">{alignment["home_avg"]:+.1f}<small> / 100</small></div></div>
    </div>
    <div class="form-detail">{''.join(detail_lines)}</div>
    """
    p6 = {
        "slug": "sunday_03_recent_form", "series": "sunday",
        "issue": form_issue,
        "html": page(
            series="sunday", issue=form_issue, date_label=source_date,
            kicker="LAST FIVE",
            headline=form_headline,
            subhead="Last five completed games · final-game values at the endpoints; five-game averages below.",
            body=form_body,
            footer_source=source,
            sample="<b>5 completed games each</b> · last-five period · 2026–27",
        ),
        "meta": {
            "kind": "sunday_03_recent_form", "headline": form_headline,
            "fixture": fixture_meta(form_ctx["game"]),
            "alignment": alignment,
            "teams": {
                "home": {"name": fh.team.name, "mark": fh.team.mark},
                "away": {"name": fa.team.name, "mark": fa.team.mark},
            },
            "latest_g5_values": {
                "home": {"team": fh.team.name, "value_per100": alignment["rows"][-1]["home"]["value"]},
                "away": {"team": fa.team.name, "value_per100": alignment["rows"][-1]["away"]["value"]},
            },
            "latest_g5_labels": {
                "home": f"G5 {fh.team.mark} {alignment['rows'][-1]['home']['value']:+.1f}",
                "away": f"G5 {fa.team.mark} {alignment['rows'][-1]['away']['value']:+.1f}",
            },
            "averages_per100": {"home": round(alignment["home_avg"], 2), "away": round(alignment["away_avg"], 2)},
            "gap_per100": round(form_gap, 2),
            "games": {"home": 5, "away": 5},
            "independent_schedules": alignment["different_schedules"],
            "headline_support": {
                "averages_per100": {"home": round(alignment["home_avg"], 2), "away": round(alignment["away_avg"], 2)},
                "gap_per100": round(form_gap, 2), "period": "last five completed games",
                "independent_schedules": alignment["different_schedules"],
            },
            "period": "last five completed games",
            "units": "points per possession differential per 100 possessions",
            "pinned_snapshot_id": snap["id"],
        },
    }

    payloads = assign_sunday_numbers([p1, p2, p3, p4, p5, p6])
    return payloads, pin


def write_metadata(payloads, pin, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "variant": "M2.2",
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
    (out_dir / "metadata.json").write_text(__import__("json").dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta
