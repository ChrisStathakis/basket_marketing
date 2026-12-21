"""M5.1 editorial generation.

The carousel generator is intentionally conservative: every new story starts
from one selected idea and one evidence-backed question. It never pads a
carousel with an unrelated idea, never duplicates the main chart and never puts
internal production language into public slide copy.

This module is imported lazily from m5_projects to avoid a circular import.
"""
from __future__ import annotations

from datetime import date

from analytics.services import m3, m4_ideas, m5_render

POSITION_WORDS = {
    "guard": ("Guards", "guards"),
    "forward": ("Forwards", "forwards"),
    "center": ("Centers", "centers"),
}
POSITION_VERBS = {"guard": "break", "forward": "solve", "center": "punish"}


def _possessive(name: str) -> str:
    clean = str(name or "").strip()
    return f"{clean}'" if clean.endswith("s") else f"{clean}'s"


def _player_label(player: dict) -> str:
    name = str(player.get("name") or player.get("last") or "Player").strip()
    return name if len(name) <= 22 else (player.get("last") or name)


def _rank_suffix(rank) -> str:
    return f" \u00b7 No. {rank}" if rank else ""


def _mp():
    from analytics.services import m5_projects
    return m5_projects


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _rank_of(values, value, lower_better=False):
    if value is None:
        return None
    ordered = sorted([item for item in values if item is not None], reverse=not lower_better)
    try:
        return ordered.index(value) + 1
    except ValueError:
        return None


def _team_map(bundle: dict) -> dict[int, dict]:
    return {int(team["id"]): team for team in bundle.get("teams") or [] if team.get("id") is not None}


def _team_from_label(bundle: dict, label: str) -> dict | None:
    if not label:
        return None
    clean = str(label).strip()
    for team in bundle.get("teams") or []:
        if clean in (team.get("short"), team.get("name"), team.get("mark")):
            return team
    return None


def _collect_chart_labels(value, labels: list, highlighted: list) -> None:
    if isinstance(value, dict):
        label = value.get("label")
        if isinstance(label, str) and label.strip():
            labels.append(label.strip())
            if value.get("highlight"):
                highlighted.append(label.strip())
        for child in value.values():
            _collect_chart_labels(child, labels, highlighted)
    elif isinstance(value, list):
        for child in value:
            _collect_chart_labels(child, labels, highlighted)


def main_subject(spec: dict, config: dict, evidence: dict, bundle: dict) -> dict | None:
    entity = spec.get("entity_type")
    teams = _team_map(bundle)
    headline = str(evidence.get("headline") or "")
    if entity == "team":
        for raw_id in config.get("highlight_team_ids") or []:
            try:
                team = teams.get(int(raw_id))
            except (TypeError, ValueError):
                team = None
            if team:
                return {"type": "team", "team": team}
        labels: list[str] = []
        highlighted: list[str] = []
        _collect_chart_labels((evidence.get("body_data") or {}).get("chart_data") or {}, labels, highlighted)
        for label in highlighted + labels:
            team = _team_from_label(bundle, label)
            if team:
                return {"type": "team", "team": team}
        for team in sorted(bundle.get("teams") or [], key=lambda item: len(item.get("short") or ""), reverse=True):
            if team.get("short") and team["short"] in headline:
                return {"type": "team", "team": team}
    if entity == "player":
        players = bundle.get("players") or []
        for raw_id in config.get("highlight_player_ids") or []:
            try:
                player = next((row for row in players if int(row.get("id")) == int(raw_id)), None)
            except (TypeError, ValueError):
                player = None
            if player:
                return {"type": "player", "player": player}
        evidence_text = " ".join([
            headline,
            str(evidence.get("subtitle") or ""),
            " ".join(str(item) for item in (evidence.get("findings") or [])[:4]),
        ]).lower()
        for player in sorted(players, key=lambda item: len(str(item.get("name") or "")), reverse=True):
            name = str(player.get("name") or "")
            if name and name.lower() in evidence_text:
                return {"type": "player", "player": player}
        last_matches = []
        for player in players:
            last = str(player.get("last") or "")
            if last and len(last) >= 4 and last.lower() in headline.lower():
                last_matches.append(player)
        if last_matches:
            team_matches = [
                player for player in last_matches
                if player.get("team_short") and str(player.get("team_short")).lower() in evidence_text
            ]
            if team_matches:
                return {
                    "type": "player",
                    "player": max(team_matches, key=lambda item: len(str(item.get("name") or ""))),
                }
            return {"type": "player", "player": last_matches[0]}
        for player in sorted(players, key=lambda item: len(str(item.get("name") or "")), reverse=True):
            name = str(player.get("name") or "")
            last = str(player.get("last") or "")
            if name and name in headline:
                return {"type": "player", "player": player}
            if last and last in headline:
                return {"type": "player", "player": player}
        labels: list[str] = []
        highlighted: list[str] = []
        _collect_chart_labels((evidence.get("body_data") or {}).get("chart_data") or {}, labels, highlighted)
        for label in highlighted + labels:
            for player in players:
                if label in (player.get("name"), player.get("last")):
                    return {"type": "player", "player": player}
    return None


def public_question(spec: dict, evidence: dict, subject: dict | None) -> str:
    metric = str(spec.get("metric") or "").lower()
    title = str(spec.get("title") or "").lower()
    chart_type = str(spec.get("chart_type") or "")
    if subject and subject.get("type") == "team":
        team = subject["team"]
        short = team.get("short") or team.get("name")
        if "scored" in metric and "allowed" in metric:
            return f"Can {short} Keep Their Two-Way Edge?"
        if "pace" in metric and ("ppp" in metric or "differential" in metric):
            return f"Can {short} Win With This Pace?"
        if "assist" in metric:
            return f"Can {_possessive(short)} Ball Movement Hold Up?"
        if "share" in metric or "spread" in metric:
            return f"Does {_possessive(short)} Positional Mix Hold Up?"
        if "similarity" in chart_type:
            return f"Who Is {_possessive(short)} Closest Twin?"
        if "outlier" in title:
            return f"What Makes {short} Different?"
        if "win" in metric:
            return f"Can {short} Turn This Profile Into Wins?"
        if "shot" in metric or "shooting" in metric:
            return f"Can {short} Sustain the Shooting?"
        return f"Can {short} Sustain This Profile?"
    if subject and subject.get("type") == "player":
        player = subject["player"]
        label = _player_label(player)
        if "assist" in metric:
            return f"Can {label} Keep Creating?"
        if "true shooting" in metric or "ts" in metric:
            return f"Can {label} Stay This Efficient?"
        if "minutes" in metric:
            return f"What Changed for {label}?"
        if "similarity" in chart_type:
            return f"Who Is {_possessive(label)} Closest Match?"
        if "score" in metric or "points" in metric:
            return f"Can {label} Keep Scoring?"
        return f"Can {label} Sustain This Level?"
    if spec.get("temporal_scope") == "historical":
        return "Is the League Really Changing?"
    return "What Does This League Profile Mean?"


def team_public_context(bundle: dict, team: dict) -> dict:
    aggregate = team.get("aggregate") or {}
    teams = bundle.get("teams") or []
    efg_values = [_number((row.get("aggregate") or {}).get("efg")) for row in teams]
    tov_values = [_number((row.get("aggregate") or {}).get("tov_pct")) for row in teams]
    orb_values = [_number((row.get("aggregate") or {}).get("orb_pct")) for row in teams]
    pace_values = [_number(row.get("pace")) for row in teams]
    ppp_values = [_number(row.get("ppp")) for row in teams]
    allowed_values = [_number(row.get("allowed_ppp")) for row in teams]
    efg = _number(aggregate.get("efg"))
    tov = _number(aggregate.get("tov_pct"))
    orb = _number(aggregate.get("orb_pct"))
    pace = _number(team.get("pace"))
    ppp = _number(team.get("ppp"))
    allowed = _number(team.get("allowed_ppp"))
    games = int(team.get("games_played") or 0)
    return {
        "efg": efg,
        "tov": tov,
        "orb": orb,
        "pace": pace,
        "ppp": ppp,
        "allowed": allowed,
        "ppg": _number(aggregate.get("ppg")),
        "opp_ppg": _number(aggregate.get("opp_ppg")),
        "games": games,
        "wins": int(team.get("wins") or 0),
        "losses": int(team.get("losses") or 0),
        "efg_rank": _rank_of(efg_values, efg),
        "tov_rank": _rank_of(tov_values, tov, lower_better=True),
        "orb_rank": _rank_of(orb_values, orb),
        "pace_rank": _rank_of(pace_values, pace),
        "ppp_rank": _rank_of(ppp_values, ppp),
        "allowed_rank": _rank_of(allowed_values, allowed, lower_better=True),
        "diff_per100": ((ppp - allowed) * 100) if ppp is not None and allowed is not None else None,
    }


def qualified_team_players(bundle: dict, team_id: int) -> list[dict]:
    return [
        player for player in bundle.get("players") or []
        if player.get("team_id") == team_id and player.get("qualified")
    ]


def player_public_context(bundle: dict, player: dict) -> dict:
    stats = player.get("stats") or {}
    players = [row for row in bundle.get("players") or [] if row.get("qualified")]
    score_values = [_number((row.get("stats") or {}).get("score")) for row in players]
    ts_values = [_number((row.get("stats") or {}).get("ts_pct")) for row in players]
    usage_values = [_number((row.get("stats") or {}).get("usage_pct")) for row in players]
    score = _number(stats.get("score"))
    ts = _number(stats.get("ts_pct"))
    usage = _number(stats.get("usage_pct"))
    minutes = _number(stats.get("time_played"))
    assists = _number(stats.get("assistances"))
    rebounds = _number(stats.get("total_rebounds"))
    team = next((row for row in bundle.get("teams") or [] if row.get("id") == player.get("team_id")), None)
    qualified = bool(player.get("qualified"))
    return {
        "qualified": qualified,
        "score": score,
        "ts": ts,
        "usage": usage,
        "minutes": minutes,
        "assists": assists,
        "rebounds": rebounds,
        "score_rank": _rank_of(score_values, score) if qualified else None,
        "ts_rank": _rank_of(ts_values, ts) if qualified else None,
        "usage_rank": _rank_of(usage_values, usage) if qualified else None,
        "qualified_count": len(players),
        "team": team,
    }


def team_context_slide(bundle: dict, team: dict, *, design: dict | None = None) -> dict:
    mp = _mp()
    context = team_public_context(bundle, team)
    season = (bundle.get("season") or {}).get("label") or ""
    stats = [
        {
            "value": f"{context['efg']*100:.1f}%" if context["efg"] is not None else "\u2014",
            "label": f"Effective FG% \u00b7 No. {context['efg_rank'] or '\u2014'}",
        },
        {
            "value": f"{context['tov']*100:.1f}%" if context["tov"] is not None else "\u2014",
            "label": f"Turnover rate \u00b7 No. {context['tov_rank'] or '\u2014'}",
        },
        {
            "value": f"{context['orb']*100:.1f}%" if context["orb"] is not None else "\u2014",
            "label": f"Offensive rebound rate \u00b7 No. {context['orb_rank'] or '\u2014'}",
        },
    ]
    bullets = []
    if context["ppg"] is not None and context["opp_ppg"] is not None:
        bullets.append(f"{team.get('short')} score {context['ppg']:.1f} and allow {context['opp_ppg']:.1f} points per game.")
    bullets.append(f"The record is {context['wins']}\u2013{context['losses']} across {context['games']} completed games.")
    if context["efg_rank"] and context["orb_rank"]:
        bullets.append(
            f"The efficiency comes from a No. {context['efg_rank']} effective-field-goal rate "
            f"and the No. {context['orb_rank']} offensive rebound rate."
        )
    return mp.text_slide(
        "highlight",
        headline=f"{team.get('short')}: The Supporting Edge",
        subtitle="Shooting, ball control and second chances.",
        kicker="THE BASE",
        issue="CONTEXT",
        stats=stats,
        bullets=bullets,
        sample=f"{context['games']} completed games \u00b7 {season}",
        design=design,
        locked=False,
    )


def team_player_slide(bundle: dict, team: dict, *, design: dict | None = None) -> dict | None:
    mp = _mp()
    players = qualified_team_players(bundle, int(team["id"]))
    players = sorted(players, key=lambda row: _number((row.get("stats") or {}).get("score")) or 0, reverse=True)
    if not players:
        return None
    season = (bundle.get("season") or {}).get("label") or ""
    top = players[0]
    stats = top.get("stats") or {}
    top_score = _number(stats.get("score")) or 0
    top_ts = _number(stats.get("ts_pct"))
    top_usage = _number(stats.get("usage_pct"))
    tiles = [
        {"value": f"{top_score:.1f}", "label": f"{top.get('last')} points per game"},
        {"value": f"{top_ts*100:.1f}%" if top_ts is not None else "\u2014", "label": f"{top.get('last')} true shooting"},
        {"value": f"{top_usage:.1f}%" if top_usage is not None else "\u2014", "label": f"{top.get('last')} usage"},
    ]
    bullets = []
    if len(players) > 1:
        second = players[1]
        second_stats = second.get("stats") or {}
        second_score = _number(second_stats.get("score"))
        second_ts = _number(second_stats.get("ts_pct"))
        second_usage = _number(second_stats.get("usage_pct"))
        if second_score is not None:
            line = f"{second.get('name')}: {second_score:.1f} points"
            if second_ts is not None:
                line += f", {second_ts*100:.1f}% true shooting"
            if second_usage is not None:
                line += f", {second_usage:.1f}% usage"
            bullets.append(line + ".")
            bullets.append(f"Together they average {top_score + second_score:.1f} points per game.")
        headline = f"{top.get('last')} and {second.get('last')}: Two Carriers"
    else:
        headline = f"{top.get('last')}: The Engine"
    bullets.append(
        f"{team.get('short')} carry a {int(team.get('wins') or 0)}\u2013{int(team.get('losses') or 0)} record into the next game."
    )
    return mp.text_slide(
        "highlight",
        headline=headline,
        subtitle="Scoring load and efficiency from the qualified rotation.",
        kicker="THE PERSONNEL",
        issue="PLAYERS",
        stats=tiles,
        bullets=bullets,
        sample=f"{len(players)} qualified players \u00b7 {season}",
        design=design,
        locked=False,
    )


def player_context_slide(bundle: dict, player: dict, *, design: dict | None = None) -> dict:
    mp = _mp()
    context = player_public_context(bundle, player)
    season = (bundle.get("season") or {}).get("label") or ""
    team = player.get("team_short") or (context.get("team") or {}).get("short") or ""
    stats = [
        {
            "value": f"{context['score']:.1f}" if context["score"] is not None else "\u2014",
            "label": f"Points per game{_rank_suffix(context['score_rank'])}",
        },
        {
            "value": f"{context['ts']*100:.1f}%" if context["ts"] is not None else "\u2014",
            "label": f"True shooting{_rank_suffix(context['ts_rank'])}",
        },
        {
            "value": f"{context['usage']:.1f}%" if context["usage"] is not None else "\u2014",
            "label": f"Usage{_rank_suffix(context['usage_rank'])}",
        },
    ]
    bullets = []
    if context["minutes"] is not None:
        bullets.append(f"{player.get('name')} plays {context['minutes']:.1f} minutes per game for {team}.")
    if context["assists"] is not None and context["rebounds"] is not None:
        bullets.append(f"The role adds {context['assists']:.1f} assists and {context['rebounds']:.1f} rebounds per game.")
    if not context["qualified"]:
        bullets.append("This is a current-season profile; it is not ranked among qualified players.")
    else:
        bullets.append("The role combines scoring with on-ball creation.")
    return mp.text_slide(
        "highlight",
        headline=f"{_player_label(player)}: Load and Efficiency",
        subtitle="The current-season profile behind the question.",
        kicker="THE PROFILE",
        issue="CONTEXT",
        stats=stats,
        bullets=bullets,
        sample=(
            f"Current-season profile \u00b7 {season}"
            if not context["qualified"]
            else f"{context['qualified_count']} qualified players \u00b7 {season}"
        ),
        design=design,
        locked=False,
    )


def takeaway_slide(bundle: dict, subject: dict | None, spec: dict, *, design: dict | None = None) -> dict:
    mp = _mp()
    season = (bundle.get("season") or {}).get("label") or ""
    if subject and subject.get("type") == "team":
        team = subject["team"]
        short = team.get("short") or team.get("name")
        context = team_public_context(bundle, team)
        players = qualified_team_players(bundle, int(team["id"]))
        players = sorted(players, key=lambda row: _number((row.get("stats") or {}).get("score")) or 0, reverse=True)
        bullets = []
        if context["ppp"] is not None and context["allowed"] is not None:
            if context["ppp_rank"] == 1 and context["allowed_rank"]:
                bullets.append(
                    f"{short} pair the league's best offense ({context['ppp']:.3f} points per possession) "
                    f"with the No. {context['allowed_rank']} defense ({context['allowed']:.3f})."
                )
            else:
                bullets.append(
                    f"{short} rank No. {context['ppp_rank'] or '\u2014'} on offense ({context['ppp']:.3f}) "
                    f"and No. {context['allowed_rank'] or '\u2014'} on defense ({context['allowed']:.3f})."
                )
        if context["pace"] is not None and context["pace_rank"]:
            bullets.append(f"Their {context['pace']:.1f} pace ranks {context['pace_rank']} of 20.")
        if len(players) > 1:
            bullets.append(
                f"The next question: can {players[0].get('last')} and {players[1].get('last')} "
                f"carry the late-clock offense?"
            )
        return mp.text_slide(
            "takeaway",
            headline=f"Can {short} Win the Tight Game?",
            subtitle="The two-way profile meets its next test.",
            kicker="THE QUESTION",
            issue="TAKEAWAY",
            bullets=bullets,
            sample=f"{season} \u00b7 completed games only",
            design=design,
            locked=False,
        )
    if subject and subject.get("type") == "player":
        player = subject["player"]
        context = player_public_context(bundle, player)
        if context["score_rank"] and context["ts_rank"]:
            lead = (
                f"{player.get('last')} ranks No. {context['score_rank']} in scoring and "
                f"No. {context['ts_rank']} in true shooting among qualified players."
            )
        elif context["score"] is not None and context["ts"] is not None:
            lead = (
                f"{player.get('name')} carries a {context['score']:.1f}-point profile on "
                f"{context['ts']*100:.1f}% true shooting."
            )
        else:
            lead = f"{player.get('name')} is building a current-season profile."
        bullets = [lead]
        if context["minutes"] is not None and context["assists"] is not None:
            bullets.append(
                f"The current role spans {context['minutes']:.1f} minutes and "
                f"{context['assists']:.1f} assists per game."
            )
        bullets.append("The next question: can the role grow without losing that efficiency?")
        return mp.text_slide(
            "takeaway",
            headline=f"Can {_possessive(_player_label(player))} Efficiency Scale?",
            subtitle="The scoring role meets the next test.",
            kicker="THE QUESTION",
            issue="TAKEAWAY",
            bullets=bullets,
            sample=f"{season} \u00b7 completed games only",
            design=design,
            locked=False,
        )
    if spec.get("temporal_scope") == "historical":
        return mp.text_slide(
            "takeaway",
            headline="What Does the Trend Mean for the Next Game?",
            subtitle="A completed-season view, one matchup question.",
            kicker="THE QUESTION",
            issue="TAKEAWAY",
            bullets=["The historical trend is set; the next question is how a team turns it into a matchup edge."],
            sample=f"{season} \u00b7 completed seasons only",
            design=design,
            locked=False,
        )
    return mp.text_slide(
        "takeaway",
        headline="What Does the Trend Mean for the Next Game?",
        subtitle="A current-season snapshot, one matchup question.",
        kicker="THE QUESTION",
        issue="TAKEAWAY",
        bullets=["The current-season numbers are set; the next question is how they shape the next matchup."],
        sample=f"{season} \u00b7 current season",
        design=design,
        locked=False,
    )


def cover_for_series(
    series: str,
    bundle: dict,
    *,
    headline: str,
    subtitle: str,
    items: list | None = None,
    issue: str = "",
    sample: str = "",
) -> dict:
    mp = _mp()
    season = (bundle.get("season") or {}).get("label") or ""
    return mp.text_slide(
        "cover",
        headline=headline,
        subtitle=subtitle,
        kicker="THE QUESTION",
        issue=issue or ("STAT DROP" if series == "wednesday" else "MATCHUP WATCH"),
        items=items or [],
        sample=sample or f"{season} \u00b7 completed games only",
        locked=False,
    )


def closing_for_series(
    series: str,
    bundle: dict,
    *,
    headline: str,
    subtitle: str,
    items: list | None = None,
) -> dict:
    mp = _mp()
    season = (bundle.get("season") or {}).get("label") or ""
    return mp.text_slide(
        "closing",
        headline=headline,
        subtitle=subtitle,
        kicker="THE QUESTION",
        issue="CLOSING",
        question=subtitle,
        items=items or [],
        sample=f"{season} \u00b7 confirmed fixtures",
        locked=False,
    )


def fixture_detail(fixture: dict) -> str:
    raw = str(fixture.get("date") or "").strip()
    label = ""
    if raw:
        try:
            label = date.fromisoformat(raw[:10]).strftime("%a %d %b %Y")
        except ValueError:
            label = m3._date_label(raw)
    round_value = fixture.get("round")
    if label and round_value:
        return f"{label} \u00b7 Round {round_value}"
    return label or (f"Round {round_value}" if round_value else "Date TBC")


def positional_edges(bundle: dict, fixture: dict) -> list[dict]:
    teams = _team_map(bundle)
    home = teams.get(int(fixture.get("home_id")))
    away = teams.get(int(fixture.get("away_id")))
    if not home or not away:
        return []
    home_pos = home.get("positional") or {}
    away_pos = away.get("positional") or {}
    edges = []
    for position in ("guard", "forward", "center"):
        home_off = _number(home_pos.get(f"{position}_points_per_possession"))
        away_allow = _number(away_pos.get(f"allowed_{position}_points_per_possession"))
        away_off = _number(away_pos.get(f"{position}_points_per_possession"))
        home_allow = _number(home_pos.get(f"allowed_{position}_points_per_possession"))
        if home_off is not None and away_allow is not None:
            edges.append({
                "position": position,
                "attacking": home,
                "defending": away,
                "attack_value": home_off,
                "allow_value": away_allow,
                "edge": home_off - away_allow,
            })
        if away_off is not None and home_allow is not None:
            edges.append({
                "position": position,
                "attacking": away,
                "defending": home,
                "attack_value": away_off,
                "allow_value": home_allow,
                "edge": away_off - home_allow,
            })
    return edges


def choose_game_angle(bundle: dict, fixture: dict, used_positions: set[str]) -> dict | None:
    edges = positional_edges(bundle, fixture)
    if not edges:
        return None
    positive = [edge for edge in edges if edge["edge"] > 0]
    pool = positive or sorted(edges, key=lambda edge: abs(edge["edge"]), reverse=True)
    for edge in sorted(pool, key=lambda item: item["edge"], reverse=True):
        if edge["position"] not in used_positions:
            return edge
    return sorted(pool, key=lambda item: item["edge"], reverse=True)[0]


def _games_text(fixtures: list[dict]) -> str:
    names = [f"{fixture.get('home_short')} vs {fixture.get('away_short')}" for fixture in fixtures]
    if len(names) <= 1:
        return names[0] if names else ""
    if len(names) == 2:
        return f"{names[0]} or {names[1]}"
    return ", ".join(names[:-1]) + f" or {names[-1]}"


def _positional_takeaway(angle: dict) -> str:
    position = angle["position"]
    attacking = angle["attacking"].get("short") or angle["attacking"].get("name") or "The offense"
    defending = angle["defending"].get("short") or angle["defending"].get("name") or "the defense"
    plural = POSITION_WORDS[position][1]
    if angle["edge"] > 0:
        return (
            f"{_possessive(attacking)} {plural} hold a {angle['edge'] * 100:+.1f} points-per-100 edge "
            f"against {_possessive(defending)} {position} defense."
        )
    return (
        f"{_possessive(attacking)} {plural} score {angle['attack_value']:.3f} points per possession "
        f"against {_possessive(defending)} {position} defense allowing {angle['allow_value']:.3f}."
    )


def positional_takeaway_for_evidence(evidence: dict) -> str | None:
    body_data = evidence.get("body_data") or {}
    rows = body_data.get("rows") or []
    key = body_data.get("featured_key")
    side = body_data.get("featured_side")
    row = next((item for item in rows if item.get("key") == key), None)
    home = body_data.get("home") or {}
    away = body_data.get("away") or {}
    if not row or not home or not away or side not in ("home", "away"):
        return None
    if side == "home":
        attacking, defending = home, away
        attack, allow = row.get("home_offense"), row.get("away_allowed")
    else:
        attacking, defending = away, home
        attack, allow = row.get("away_offense"), row.get("home_allowed")
    if attack is None or allow is None:
        return None
    return _positional_takeaway({
        "position": key,
        "attacking": attacking,
        "defending": defending,
        "attack_value": float(attack),
        "allow_value": float(allow),
        "edge": float(attack) - float(allow),
    })


def sunday_slides(bundle: dict, game_ids: list[int], design: dict | None = None) -> tuple[list[dict], list[dict]]:
    mp = _mp()
    fixtures = []
    seen = set()
    for game_id in game_ids:
        fixture = mp._find_fixture(bundle, int(game_id))
        if fixture["id"] in seen:
            continue
        seen.add(fixture["id"])
        fixtures.append(fixture)
    if not fixtures:
        raise mp.M5Error("Select at least one confirmed upcoming fixture for a Sunday carousel.")
    used_positions: set[str] = set()
    angles = []
    for fixture in fixtures:
        angle = choose_game_angle(bundle, fixture, used_positions)
        if angle:
            used_positions.add(angle["position"])
        angles.append(angle)
    first_angle = next((angle for angle in angles if angle), None)
    if first_angle:
        plural = POSITION_WORDS[first_angle["position"]][0]
        verb = POSITION_VERBS[first_angle["position"]]
        if first_angle["edge"] > 0:
            cover_question = (
                f"Can {_possessive(first_angle['attacking'].get('short'))} {plural} "
                f"{verb.title()} {first_angle['defending'].get('short')}?"
            )
        else:
            cover_question = f"Can {first_angle['attacking'].get('short')} Win the {plural} Matchup?"
    else:
        fixture = fixtures[0]
        cover_question = f"Can {fixture.get('home_short')} Win the Matchup Battle?"
    rounds = sorted({str(fixture.get("round")) for fixture in fixtures if fixture.get("round")})
    cover_items = [
        {
            "mark": f"{fixture.get('home_mark')}/{fixture.get('away_mark')}",
            "title": f"{fixture.get('home_short')} vs {fixture.get('away_short')}",
            "detail": fixture_detail(fixture),
        }
        for fixture in fixtures
    ]
    angle_titles = [
        f"{angle['attacking'].get('short')} {POSITION_WORDS[angle['position']][0]}"
        for angle in angles
        if angle
    ]
    if angle_titles:
        question_count = len(angle_titles)
        cover_items.append({
            "mark": "EDGES",
            "title": " \u00b7 ".join(angle_titles),
            "detail": f"{question_count} positional question{'s' if question_count != 1 else ''} to watch.",
        })
    cover_subtitle = f"{len(fixtures)} confirmed matchup{'s' if len(fixtures) != 1 else ''}"
    if rounds:
        cover_subtitle += f" \u00b7 Round {', '.join(rounds)}"
    season = (bundle.get("season") or {}).get("label") or ""
    cover = cover_for_series(
        "sunday",
        bundle,
        headline=cover_question,
        subtitle=cover_subtitle,
        items=cover_items,
        issue="MATCHUP WATCH",
        sample=f"{season} \u00b7 confirmed fixtures",
    )
    slides = [cover]
    for fixture, angle in zip(fixtures, angles):
        team_config = mp._game_config("team_matchup", bundle, fixture)
        slides.append(mp._chart_slide(
            "team_matchup",
            bundle,
            kind="matchup",
            config=team_config,
            headline=f"{fixture.get('home_short')} vs {fixture.get('away_short')}",
            headline_custom=True,
            issue="MATCHUP WATCH",
            design=design,
        ))
        if angle is None:
            continue
        position = angle["position"]
        config = mp._game_config("positional_matchup", bundle, fixture)
        config["featured_position"] = position
        plural = POSITION_WORDS[position][0]
        headline = f"{angle['attacking'].get('short')} {plural} vs {angle['defending'].get('short')}"
        subtitle = (
            f"{angle['attacking'].get('short')} score {angle['attack_value']:.3f} points per possession through {position}s; "
            f"{angle['defending'].get('short')} allow {angle['allow_value']:.3f}."
        )
        slides.append(mp._chart_slide(
            "positional_matchup",
            bundle,
            kind="comparison",
            config=config,
            headline=headline,
            subtitle=subtitle,
            headline_custom=True,
            subtitle_custom=True,
            issue="MATCHUP WATCH",
            design=design,
        ))
    closing_items = [
        {
            "mark": f"{fixture.get('home_mark')}/{fixture.get('away_mark')}",
            "title": f"{fixture.get('home_short')} vs {fixture.get('away_short')}",
            "detail": fixture_detail(fixture),
        }
        for fixture in fixtures
    ]
    if angle_titles:
        question_count = len(angle_titles)
        closing_items.append({
            "mark": "EDGES",
            "title": " \u00b7 ".join(angle_titles),
            "detail": f"{question_count} positional question{'s' if question_count != 1 else ''} to settle.",
        })
    if len(fixtures) == 1:
        fixture = fixtures[0]
        angle = angles[0]
        closing_headline = "Which Edge Decides the Game?"
        if angle:
            position_label = POSITION_WORDS[angle["position"]][1]
            closing_question = (
                f"{fixture.get('home_short')} vs {fixture.get('away_short')}: "
                f"will {_possessive(angle['attacking'].get('short'))} {position_label} decide it?"
            )
        else:
            closing_question = (
                f"{fixture.get('home_short')} vs {fixture.get('away_short')}: "
                "which matchup decides it?"
            )
    else:
        closing_headline = "Which Edge Decides Sunday?"
        closing_question = f"{_games_text(fixtures)}: which positional edge decides Sunday?"
    closing = closing_for_series(
        "sunday",
        bundle,
        headline=closing_headline,
        subtitle=closing_question,
        items=closing_items,
    )
    slides.append(closing)
    return slides, fixtures


def polish_clue_evidence(evidence: dict) -> None:
    def clean(text):
        return str(text).replace(" - ", " \u2014 ")

    findings = evidence.get("findings")
    if isinstance(findings, list):
        evidence["findings"] = [clean(item) for item in findings]
    chart_data = ((evidence.get("body_data") or {}).get("chart_data") or {})
    if isinstance(chart_data.get("clues"), list):
        chart_data["clues"] = [clean(item) for item in chart_data["clues"]]
    if isinstance(chart_data, dict) and chart_data.get("note"):
        chart_data["note"] = "Answer hidden until the reveal."
    for key in ("sample", "sample_text"):
        if evidence.get(key):
            evidence[key] = str(evidence[key]).replace(" - ", " \u00b7 ")


def quiz_story_slides(
    bundle: dict,
    main_spec: dict,
    design: dict | None = None,
    *,
    config: dict | None = None,
) -> list[dict]:
    mp = _mp()
    template = f"idea:{main_spec['id']}"
    config = m4_ideas.normalize_config(main_spec["id"], bundle, config)
    pair = mp.quiz_pair(template, bundle, config=config, design=design)
    question, reveal = pair
    answer = reveal.get("answer") or ""
    answer_plain = m5_render._plain(answer)
    is_clues = main_spec.get("chart_type") == "clue_reveal"
    question["issue"] = "STAT DROP"
    question["kicker"] = "THREE CLUES" if is_clues else "TWO STAT LINES"
    question["subtitle"] = (
        "Three percentile clues from the current season."
        if is_clues
        else "Two stat lines from the current season."
    )
    _polish = polish_clue_evidence
    _polish(question.get("evidence") or {})
    _polish(reveal.get("evidence") or {})
    question["subtitle_custom"] = True
    question_evidence = question.get("evidence") or {}
    if is_clues:
        headline = "Can You Name the Team From Three Percentiles?"
        subtitle = "Three clues. One team. Guess before the answer."
        team_count = len(bundle.get("teams") or [])
        items = [
            {"mark": "01", "title": "Three percentile clues", "detail": "Scoring margin, pace and three-point rate."},
            {"mark": "02", "title": "One team to name", "detail": "The answer comes next."},
            {
                "mark": str(team_count) if team_count else "ALL",
                "title": "Teams in the sample",
                "detail": "One team fits all three clues.",
            },
        ]
    else:
        headline = "Can You Name the Two Players?"
        subtitle = "Two stat lines. One answer. Guess before the reveal."
        items = [
            {"mark": "A/B", "title": "Two blind stat lines", "detail": "Two players. One answer."},
            {"mark": "02", "title": "The answer comes next", "detail": "No names before the reveal."},
            {"mark": "Q", "title": "Qualified players", "detail": "Current completed season."},
        ]
    season = (bundle.get("season") or {}).get("label") or ""
    cover = cover_for_series(
        "wednesday",
        bundle,
        headline=headline,
        subtitle=subtitle,
        items=items,
        issue="STAT DROP",
        sample=f"{season} \u00b7 completed games only",
    )
    findings = [str(item).rstrip(".") for item in (question_evidence.get("findings") or []) if item]
    if is_clues:
        clean_findings = []
        for index, item in enumerate(findings):
            text = item.replace("This team's ", "the team's ")
            if index:
                text = text[:1].lower() + text[1:]
            clean_findings.append(text)
        explanation = f"The three clues point to {answer_plain}: {'; '.join(clean_findings)}."
        reveal_subtitle = "How the clues connect."
    else:
        explanation = (
            f"The closest matching stat lines belong to {answer_plain}. "
            "Usage, true shooting, scoring, assists and minutes produced the tightest standardized distance."
        )
        reveal_subtitle = "Why these lines match."
    reveal["headline"] = "The Answer"
    reveal["subtitle"] = reveal_subtitle
    reveal["headline_custom"] = True
    reveal["subtitle_custom"] = True
    reveal["kicker"] = "THE ANSWER"
    reveal["issue"] = "STAT DROP"
    reveal["explanation"] = explanation
    return [cover, question, reveal]


def sunday_captions(bundle: dict, fixtures: list[dict], headline: str, subtitle: str) -> dict:
    source = bundle.get("source") or {}
    season = (bundle.get("season") or {}).get("label") or source.get("season_label") or ""
    source_line = f"Source: Catch & Stats \u00b7 {source.get('data_date') or 'Date TBC'} \u00b7 {season}".strip()
    used_positions: set[str] = set()
    angles = []
    for fixture in fixtures:
        angle = choose_game_angle(bundle, fixture, used_positions)
        if angle:
            used_positions.add(angle["position"])
        angles.append(angle)
    fixture_lines = [
        f"{fixture.get('home_short')} vs {fixture.get('away_short')} \u00b7 {fixture_detail(fixture)}"
        for fixture in fixtures
    ]
    angle_lines = [
        f"{angle['attacking'].get('short')} {POSITION_WORDS[angle['position']][0]} vs {angle['defending'].get('short')}"
        for angle in angles
        if angle
    ]
    tags = m3.HASHTAGS.get("sunday", m3.HASHTAGS["wednesday"])
    instagram_parts = [headline, subtitle]
    if fixture_lines:
        instagram_parts.append("\n".join(f"\u2022 {line}" for line in fixture_lines))
    if angle_lines:
        instagram_parts.append("Angles: " + "; ".join(angle_lines) + ".")
    instagram_parts.append(f"{source_line}\nConfirmed fixtures only.")
    instagram_parts.append(tags["instagram"])
    facebook_parts = [headline, subtitle, " ".join(fixture_lines) + "."]
    if angle_lines:
        facebook_parts.append("Angles: " + "; ".join(angle_lines) + ".")
    facebook_parts.append(f"{source_line}. Confirmed fixtures only.")
    facebook_parts.append(tags["facebook"])
    return {
        "instagram": "\n\n".join(part for part in instagram_parts if part),
        "facebook": "\n\n".join(part for part in facebook_parts if part),
    }


def wednesday_slides(
    bundle: dict,
    main_spec: dict,
    design: dict | None = None,
    *,
    config: dict | None = None,
) -> list[dict]:
    config = m4_ideas.normalize_config(main_spec["id"], bundle, config)
    if _is_quiz_template(main_spec):
        return quiz_story_slides(bundle, main_spec, design=design, config=config)
    mp = _mp()
    template = f"idea:{main_spec['id']}"
    main_slide = mp._chart_slide(
        template,
        bundle,
        kind="main",
        config=config,
        issue="STAT DROP",
        design=design,
    )
    evidence = main_slide.get("evidence") or {}
    subject = main_subject(main_spec, config, evidence, bundle)
    question = public_question(main_spec, evidence, subject)
    season = (bundle.get("season") or {}).get("label") or ""
    cover_items = []
    cover_subtitle = ""
    sample = f"{season} \u00b7 completed games only"
    if subject and subject.get("type") == "team":
        team = subject["team"]
        context = team_public_context(bundle, team)
        if context["ppp_rank"] == 1 and context["allowed_rank"] and context["allowed_rank"] <= 5:
            cover_subtitle = "The league's best offense meets a top-five defense."
        else:
            cover_subtitle = (
                f"{team.get('short')} are {context['wins']}\u2013{context['losses']}. "
                "One question shapes the next game."
            )
        three_rate = _number((team.get("aggregate") or {}).get("three_rate"))
        cover_items = [
            {
                "mark": "EDGE",
                "title": (
                    f"{context['diff_per100']:+.1f} points per 100 possessions"
                    if context["diff_per100"] is not None
                    else "Profile in focus"
                ),
                "detail": f"{context['wins']}\u2013{context['losses']} \u00b7 {context['games']} completed games",
            },
            {
                "mark": "STYLE",
                "title": f"{context['pace']:.1f} pace" if context["pace"] is not None else "Style in focus",
                "detail": (
                    f"No. {context['pace_rank'] or '\u2014'} of 20 \u00b7 {three_rate*100:.1f}% three-point rate"
                    if three_rate is not None
                    else "Current-season profile"
                ),
            },
            {
                "mark": "PROFILE",
                "title": f"No. {context['ppp_rank'] or '\u2014'} offense \u00b7 No. {context['allowed_rank'] or '\u2014'} defense",
                "detail": season,
            },
        ]
    elif subject and subject.get("type") == "player":
        player = subject["player"]
        context = player_public_context(bundle, player)
        team = context.get("team") or {}
        if context["minutes"] is not None and context["assists"] is not None:
            cover_subtitle = (
                f"{context['minutes']:.1f} minutes, {context['assists']:.1f} assists and "
                f"{context['usage']:.1f}% usage per game."
            )
        elif context["minutes"] is not None:
            cover_subtitle = f"{context['minutes']:.1f} minutes per game. One question for the next game."
        else:
            cover_subtitle = f"{player.get('name')} is the focus for the next game."
        role_bits = []
        if player.get("position"):
            role_bits.append(str(player.get("position")))
        if context["minutes"] is not None:
            role_bits.append(f"{context['minutes']:.1f} minutes per game")
        profile_bits = []
        if context["score"] is not None:
            profile_bits.append(f"{context['score']:.1f} points")
        if context["ts"] is not None:
            profile_bits.append(f"{context['ts']*100:.1f}% true shooting")
        cover_items = [
            {
                "mark": "ROLE",
                "title": " \u00b7 ".join(role_bits) or "Current-season role",
                "detail": (
                    f"{player.get('team_short') or team.get('short') or ''} \u00b7 "
                    f"{int(team.get('wins') or 0)}\u2013{int(team.get('losses') or 0)}"
                ),
            },
            {
                "mark": "PROFILE",
                "title": " \u00b7 ".join(profile_bits) or "Current-season profile",
                "detail": f"{context['usage']:.1f}% usage" if context["usage"] is not None else season,
            },
            {
                "mark": "SAMPLE",
                "title": (
                    f"{context['qualified_count']} qualified players"
                    if context["qualified"]
                    else "Current-season profile"
                ),
                "detail": season,
            },
        ]
    else:
        seasons = (bundle.get("history") or {}).get("seasons") or []
        if main_spec.get("temporal_scope") == "historical":
            cover_subtitle = evidence.get("subtitle") or "A completed-season view of the league profile."
            if seasons:
                cover_items = [{
                    "mark": "WINDOW",
                    "title": f"{len(seasons)} completed seasons",
                    "detail": f"{seasons[0].get('season_label')} to {seasons[-1].get('season_label')}",
                }]
            sample = f"{season} \u00b7 completed seasons only"
        else:
            cover_subtitle = evidence.get("subtitle") or "A current-season view of the league profile."
            sample_text = str(evidence.get("sample_text") or "").strip()
            cover_items = [{
                "mark": "SEASON",
                "title": f"{season} season" if season else "Current season",
                "detail": sample_text or (f"{season} \u00b7 current season" if season else "Current-season profile"),
            }]
            sample = f"{season} \u00b7 current season" if season else "Current season"
    cover = cover_for_series(
        "wednesday",
        bundle,
        headline=question,
        subtitle=cover_subtitle,
        items=cover_items,
        issue="STAT DROP",
        sample=sample,
    )
    slides = [cover, main_slide]
    if subject and subject.get("type") == "team":
        slides.append(team_context_slide(bundle, subject["team"], design=design))
        personnel = team_player_slide(bundle, subject["team"], design=design)
        if personnel:
            slides.append(personnel)
    elif subject and subject.get("type") == "player":
        slides.append(player_context_slide(bundle, subject["player"], design=design))
    slides.append(takeaway_slide(bundle, subject, main_spec, design=design))
    return slides


def _is_quiz_template(spec: dict) -> bool:
    return spec.get("chart_type") in ("quiz_reveal", "clue_reveal")
