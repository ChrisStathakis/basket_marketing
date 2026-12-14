"""M6 evidence-backed public copy generation and validation.

Deterministic offline templates produce alternative headlines, distinct short
Instagram / longer Facebook captions, a specific engagement question, relevant
hashtags, per-slide alt text and source attribution from a project's frozen
bundle and ordered slides. Hand-edited fields are tracked individually and kept
unless an explicit overwrite is requested. Quiz answers are stripped from all
public copy and pre-reveal alt text; only the reveal slide alt may name them.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import datetime
from functools import lru_cache
from typing import Any

from analytics.services import m3, m5_render

BANNED_PUBLIC_PHRASES = [
    "every chart is editable",
    "evidence from the main chart",
    "frozen snapshot",
    "snapshot #",
    "featured story",
    "featured stories",
    "multi-slide",
    "this slide",
    "chart data",
    "the numbers that matter",
    "the takeaway",
    "a question for the audience",
    "identities behind the comparison",
    "answer hidden until the reveal slide",
    "filters:",
    "visualization:",
    "focus team: auto",
    "focus player: auto",
    "build wednesday",
    "build sunday",
    "source_data.json",
    "metadata.json",
    "evidence.csv",
    "template_key",
    "reveal control shows",
    "default preview hides",
]

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])([+-]?\d+(?:\.\d+)?)")
INNER_HTML_RE = re.compile(r"<[^>]+>")
_QUIZ_QUESTION_RE = re.compile(r"^(Can|Does|Is|What|Who|Which|Will)\s+")
_HEADLINE_SPLIT_RE = re.compile(r"[?:]| vs ")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@lru_cache(maxsize=4096)
def _word_pattern(word: str) -> re.Pattern:
    return re.compile(r"\b" + re.escape(word) + r"\b", re.I)


def _has_word(lowered_text: str, original_text: str, word: str) -> bool:
    """Case-insensitive whole-word check without compiling a regex for misses."""
    token = str(word or "").strip()
    if not token or token.lower() not in lowered_text:
        return False
    return bool(_word_pattern(token).search(original_text))


_PUBLIC_CONTEXT_CACHE: dict[str, dict] = {}


def _public_context_fingerprint(project) -> str:
    slides = _slides(project)
    bundle = _bundle_if_loaded(project)
    source = bundle.get("source") or {}
    data_date = _source_data_date(project, bundle)
    payload = {
        "pk": getattr(project, "pk", None),
        "updated_at": project.updated_at.isoformat() if getattr(project, "updated_at", None) else None,
        "kind": project.kind,
        "series": project.series,
        "template_key": project.template_key,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "config": project.config,
        "snapshot_id": project.snapshot_id,
        "data_date": data_date,
        "source_snapshot": source.get("snapshot_id"),
        "evidence_signature": (project.evidence or {}).get("signature") if isinstance(project.evidence, dict) else None,
        "slides": [
            [
                slide.get("id"), slide.get("kind"), slide.get("template_key"),
                slide.get("headline"), slide.get("subtitle"),
                (slide.get("evidence") or {}).get("signature"),
                (slide.get("config") or {}).get("game_id"),
            ]
            for slide in slides
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()

POSITION_LABELS = {"guard": "Guards", "forward": "Forwards", "center": "Centers"}


class CopyError(RuntimeError):
    pass


def plain(value: Any) -> str:
    text = html.unescape(INNER_HTML_RE.sub("", str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def _clean_fact(value: Any, limit: int = 220) -> str:
    text = plain(value)
    text = text.replace("This team's ", "The team's ")
    text = text.replace(" - ", " \u2014 ")
    text = re.sub(r"\s+", " ", text).strip(" \u2022")
    if text and not text.endswith((".", "!", "?")):
        text += "."
    return text[:limit].strip()


def _slug_tag(value: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", value or "")
    return "#" + "".join(word[:1].upper() + word[1:] for word in words)[:32] if words else ""


def _norm_number(token: str) -> str:
    raw = token.strip().lstrip("+").rstrip("%")
    try:
        number = float(raw)
    except ValueError:
        return raw
    if number == int(number):
        return str(int(number))
    return ("%.6f" % number).rstrip("0").rstrip(".")


def _number_tokens(value: Any) -> set[str]:
    text = str(value or "")
    return {_norm_number(match.group(1)) for match in NUMBER_RE.finditer(text)}


def _walk_text_and_numbers(value: Any, strings: list[str], numbers: set[str]) -> None:
    if value is None:
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("answer", "raw_html", "data_bundle"):
                continue
            _walk_text_and_numbers(item, strings, numbers)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _walk_text_and_numbers(item, strings, numbers)
    elif isinstance(value, bool):
        return
    elif isinstance(value, (int, float)):
        numbers.add(_norm_number(str(value)))
    else:
        text = str(value)
        strings.append(text)
        numbers.update(_number_tokens(text))


def _bundle(project) -> dict:
    return project.data_bundle if isinstance(project.data_bundle, dict) else {}


def _bundle_if_loaded(project) -> dict:
    """Return the frozen bundle only if already loaded (avoid N+1 queries on deferred lists)."""
    deferred = project.get_deferred_fields() if hasattr(project, "get_deferred_fields") else set()
    if "data_bundle" in deferred:
        return {}
    return _bundle(project)


def _source_data_date(project, bundle: dict | None = None) -> str | None:
    source = (bundle or {}).get("source") or {}
    if source.get("data_date"):
        return source.get("data_date")
    evidence = project.evidence if isinstance(project.evidence, dict) else {}
    ev_source = evidence.get("source") if isinstance(evidence.get("source"), dict) else {}
    return ev_source.get("data_date")


def _slides(project) -> list[dict]:
    return list(project.slides or []) if project.kind == "carousel" else []


def _is_quiz_project(project) -> bool:
    if project.kind == "carousel":
        for slide in _slides(project):
            evidence = slide.get("evidence") or {}
            chart_type = (evidence.get("body_data") or {}).get("chart_type")
            if slide.get("kind") in ("quiz", "reveal") or chart_type in ("clue_reveal", "quiz_reveal"):
                return True
        return False
    if project.template_key.startswith("idea:"):
        try:
            from analytics.services import m4_ideas
            spec = m4_ideas.get_spec(int(project.template_key.split(":", 1)[1]))
            return spec.get("chart_type") in ("clue_reveal", "quiz_reveal")
        except Exception:  # noqa: BLE001
            return False
    return False


def _quiz_chart_type(project) -> str:
    if project.kind == "carousel":
        for slide in _slides(project):
            if slide.get("kind") in ("quiz", "reveal"):
                chart = ((slide.get("evidence") or {}).get("body_data") or {}).get("chart_type")
                if chart:
                    return str(chart)
        return "clue_reveal"
    if _is_quiz_project(project):
        spec = _idea_spec_for_project(project)
        return str((spec or {}).get("chart_type") or "quiz_reveal")
    return ""


def _single_evidence(project, bundle_override: dict | None = None) -> dict:
    if bundle_override is not None and bundle_override.get("_m6_catalog"):
        # Lightweight calendar/search catalog: use the project's frozen public evidence
        # without materializing the full multi-megabyte data bundle.
        return project.evidence if isinstance(project.evidence, dict) else {}
    bundle = bundle_override if bundle_override is not None else _bundle(project)
    if bundle and project.template_key:
        try:
            from analytics.services import m5_projects
            return m5_projects._evidence_for(project.template_key, bundle, project.config)
        except Exception:  # noqa: BLE001
            pass
    return project.evidence if isinstance(project.evidence, dict) else {}


def quiz_answer_plain(project) -> str:
    if project.kind == "carousel":
        reveal = next((slide for slide in _slides(project) if slide.get("kind") == "reveal"), None)
        if reveal:
            return plain(reveal.get("answer") or m5_render.answer_from_evidence(reveal.get("evidence") or {}))
    if _is_quiz_project(project):
        evidence = _single_evidence(project)
        answer = m5_render.answer_from_evidence(evidence)
        return plain(answer)
    return ""


def quiz_answer_tokens(project) -> list[str]:
    answer = quiz_answer_plain(project)
    if not answer:
        return []
    # For blind player quizzes the answer names players and their visible fixture
    # teams in parentheses; team names are public context, not hidden identities.
    answer_for_tokens = re.sub(r"\([^)]*\)", " ", answer)
    tokens = [answer_for_tokens]
    tokens.extend(part for part in re.split(r"[\s,;:.!?()–—-]+", answer_for_tokens) if len(part) >= 3)
    # Keep unique, case-insensitive; avoid generic basketball words.
    generic = {"basketball", "club", "team", "the", "and", "bc"}
    result = []
    for token in tokens:
        clean = token.strip()
        if len(clean) < 3 or clean.lower() in generic:
            continue
        if clean.lower() not in {item.lower() for item in result}:
            result.append(clean)
    return result


def _pre_reveal_slide(slide: dict) -> bool:
    return slide.get("kind") != "reveal"


def _evidence_payloads(project, bundle_override: dict | None = None) -> list[tuple[str, dict]]:
    payloads: list[tuple[str, dict]] = []
    if project.kind == "carousel":
        for index, slide in enumerate(_slides(project), start=1):
            evidence = slide.get("evidence")
            if isinstance(evidence, dict) and evidence:
                if slide.get("kind") == "reveal":
                    # Reveal evidence has answer; only allowed for answer-slide alt.
                    continue
                payloads.append((f"slide:{index}:{slide.get('id')}", evidence))
    else:
        evidence = _single_evidence(project, bundle_override)
        if isinstance(evidence, dict) and evidence:
            payloads.append(("single", evidence))
    return payloads


def _public_context(project, bundle_override: dict | None = None) -> dict:
    """Collect evidence numbers/facts, subject/player/matchup context and qualification flags."""
    cache_key = _public_context_fingerprint(project) if bundle_override is None and getattr(project, "updated_at", None) else None
    if cache_key and cache_key in _PUBLIC_CONTEXT_CACHE:
        return _PUBLIC_CONTEXT_CACHE[cache_key]
    bundle = bundle_override if bundle_override is not None else _bundle(project)
    slides = _slides(project)
    payloads = _evidence_payloads(project, bundle_override)
    texts: list[str] = []
    numbers: set[str] = set()
    for _, evidence in payloads:
        public = m3.public_evidence(evidence) if evidence else {}
        _walk_text_and_numbers(public, texts, numbers)
    # Include ordered slide public fields that are part of the frozen project content.
    for slide in slides:
        if slide.get("kind") == "reveal":
            continue
        for key in ("headline", "subtitle", "sample", "question", "explanation"):
            if slide.get(key):
                value = str(slide[key])
                texts.append(value)
                numbers.update(_number_tokens(value))
        for key in ("items", "bullets"):
            _walk_text_and_numbers(slide.get(key) or [], texts, numbers)
        for stat in slide.get("stats") or []:
            for key in ("value", "label"):
                if stat.get(key):
                    texts.append(str(stat[key]))
                    numbers.update(_number_tokens(stat[key]))
    source = (bundle.get("source") or {})
    season = (bundle.get("season") or {})
    source_bits = [source.get("data_date"), source.get("season_label"), season.get("label"), season.get("title")]
    for bit in source_bits:
        if bit:
            texts.append(str(bit))
            numbers.update(_number_tokens(bit))
    # Fixture count for Sunday carousels is a structural fact used on cover/closing.
    game_ids: set[int] = set()
    for slide in slides:
        if slide.get("config") and slide["config"].get("game_id"):
            try:
                game_ids.add(int(slide["config"]["game_id"]))
            except (TypeError, ValueError):
                pass
    if game_ids:
        numbers.add(_norm_number(str(len(game_ids))))

    all_text = "\n".join(texts)
    all_text_lower = all_text.lower()
    # Teams / players mentioned in public evidence for tags and context.
    teams = []
    for team in bundle.get("teams") or []:
        short = str(team.get("short") or "").strip()
        if short and _has_word(all_text_lower, all_text, short):
            teams.append(short)
    players = []
    explicit_player_ids: set[int] = set()
    configs = [project.config or {}] if project.kind == "single" else [slide.get("config") or {} for slide in slides]
    for config in configs:
        for raw in config.get("highlight_player_ids") or []:
            try:
                explicit_player_ids.add(int(raw))
            except (TypeError, ValueError):
                pass
    for player in bundle.get("players") or []:
        pid = player.get("id")
        name = str(player.get("name") or "").strip()
        last = str(player.get("last") or "").strip()
        matched = False
        if pid in explicit_player_ids:
            matched = True
        elif name and len(name) >= 5 and _has_word(all_text_lower, all_text, name):
            matched = True
        elif last and len(last) >= 5 and _has_word(all_text_lower, all_text, last):
            matched = True
        if matched:
            players.append({
                "name": name,
                "last": last,
                "qualified": bool(player.get("qualified")),
                "team": player.get("team_short") or "",
            })
    unqualified = []
    for player in players:
        if not player["qualified"]:
            unqualified.append(player)
    unqualified_names = [p["name"] or p["last"] for p in unqualified if (p["name"] or p["last"])]
    qualification_context = False
    for _, evidence in payloads:
        public = m3.public_evidence(evidence) if evidence else {}
        for item in (public.get("qualifications") or []):
            if "not ranked" in str(item).lower() or "unranked" in str(item).lower():
                qualification_context = True
    if "not ranked among qualified" in all_text.lower():
        qualification_context = True
    result = {
        "texts": texts,
        "numbers": numbers,
        "teams": teams,
        "players": players,
        "unqualified_players": unqualified_names,
        "qualification_context": qualification_context,
        "all_text": all_text,
        "game_count": len(game_ids),
    }
    if cache_key:
        if len(_PUBLIC_CONTEXT_CACHE) >= 64:
            _PUBLIC_CONTEXT_CACHE.pop(next(iter(_PUBLIC_CONTEXT_CACHE)))
        _PUBLIC_CONTEXT_CACHE[cache_key] = result
    return result


def _is_public_internal(text: str) -> list[str]:
    lowered = text.lower()
    return [phrase for phrase in BANNED_PUBLIC_PHRASES if phrase in lowered]


def _qualification_issues(text: str, context: dict) -> list[str]:
    issues: list[str] = []
    lowered = text.lower()
    if not (context["qualification_context"] or context["unqualified_players"]):
        return issues
    names = [name.lower() for name in context["unqualified_players"]]
    subject_named = any(name and name in lowered for name in names)
    ranking_patterns = [
        r"\b(?:leads?|best|top|ranks?|ranked)\b[^.!?]{0,60}\bqualified\b",
        r"\bamong\b[^.!?]{0,30}\bqualified\b",
        r"\bqualified\s+(?:leaders?|players?|pool|field)\b",
        r"\b(?:leads?|ranks?)\s+(?:the\s+league|all\s+players|all\s+qualified)\b",
    ]
    if subject_named and any(re.search(pattern, lowered) for pattern in ranking_patterns):
        issues.append("Qualification claim conflicts with an unqualified player sample.")
    elif "qualified" in lowered and subject_named and not re.search(r"\bnot\b|\bunqualified\b|\boutside\b", lowered):
        issues.append("Copy implies a qualified ranking for an unqualified player.")
    return issues


def _answer_leaks_in_text(text: str, project, *, allow_answer: bool = False) -> list[str]:
    if allow_answer:
        return []
    lowered = text.lower()
    return [token for token in quiz_answer_tokens(project) if token.lower() in lowered]


def validate_copy_fields(project, *, captions: dict | None = None, copy_data: dict | None = None, headline_alternatives: list | None = None) -> dict:
    context = _public_context(project)
    captions = captions if isinstance(captions, dict) else (project.captions or {})
    copy_data = copy_data if isinstance(copy_data, dict) else (project.copy_data or {})
    alternatives = headline_alternatives if isinstance(headline_alternatives, list) else (project.headline_alternatives or [])
    issues: list[str] = []
    unsupported: list[str] = []
    qualification_issues: list[str] = []
    internal: list[str] = []
    leaks: list[str] = []

    public_fields: list[tuple[str, str, bool]] = []
    for key in ("instagram", "facebook"):
        value = str(captions.get(key) or "")
        if value:
            public_fields.append((f"captions.{key}", value, False))
    if copy_data.get("engagement_question"):
        public_fields.append(("engagement_question", str(copy_data["engagement_question"]), False))
    if copy_data.get("hashtags"):
        hashtag_text = " ".join(copy_data["hashtags"]) if isinstance(copy_data["hashtags"], list) else str(copy_data["hashtags"])
        public_fields.append(("hashtags", hashtag_text, False))
    if copy_data.get("source_attribution"):
        public_fields.append(("source_attribution", str(copy_data["source_attribution"]), False))
    for index, alt in enumerate(alternatives or []):
        if alt:
            public_fields.append((f"headline_alternatives.{index}", str(alt), False))
    alt_texts = copy_data.get("alt_texts") if isinstance(copy_data.get("alt_texts"), dict) else {}
    slides = _slides(project)
    if project.kind == "carousel":
        by_id = {slide.get("id"): slide for slide in slides}
        for slide_id, alt in alt_texts.items():
            slide = by_id.get(slide_id)
            allow_answer = bool(slide and slide.get("kind") == "reveal")
            public_fields.append((f"alt_texts.{slide_id}", str(alt or ""), allow_answer))
    elif alt_texts.get("single"):
        public_fields.append(("alt_texts.single", str(alt_texts.get("single") or ""), False))

    for field, text, allow_answer in public_fields:
        if not str(text).strip():
            continue
        internal.extend(f"{field}: {phrase}" for phrase in _is_public_internal(str(text)))
        leaks.extend(f"{field}: {token}" for token in _answer_leaks_in_text(str(text), project, allow_answer=allow_answer))
        tokens = _number_tokens(text)
        missing = sorted(token for token in tokens if token not in context["numbers"])
        # Ignore common list numbering / standalone tiny structural digits? Keep all real claims.
        if missing:
            unsupported.append(f"{field}: {', '.join(missing)}")
        qualification_issues.extend(f"{field}: {issue}" for issue in _qualification_issues(str(text), context))

    # Deduplicate while preserving order.
    unsupported = list(dict.fromkeys(unsupported))
    qualification_issues = list(dict.fromkeys(qualification_issues))
    internal = list(dict.fromkeys(internal))
    leaks = list(dict.fromkeys(leaks))
    if unsupported:
        issues.append("Unsupported numeric claim(s) not found in this project's frozen evidence: " + "; ".join(unsupported))
    if qualification_issues:
        issues.append("Qualification filter conflict: " + "; ".join(qualification_issues))
    if internal:
        issues.append("Internal/editor language found in public copy: " + "; ".join(internal))
    if leaks:
        issues.append("Quiz answer leaked before the reveal: " + "; ".join(leaks))
    return {
        "ok": not issues,
        "issues": issues,
        "unsupported_numbers": unsupported,
        "qualification_issues": qualification_issues,
        "internal_phrases": internal,
        "answer_leaks": leaks,
        "checked_fields": len(public_fields),
    }


def _public_facts(project) -> tuple[str, str, list[str], list[str]]:
    """Return (headline, subtitle, facts, bullets/items) for deterministic templates."""
    context = _public_context(project)
    bundle = _bundle(project)
    slides = _slides(project)
    facts: list[str] = []
    bullets: list[str] = []
    if project.kind == "carousel":
        cover = next((slide for slide in slides if slide.get("kind") == "cover"), None)
        evidence_slide = next(
            (slide for slide in slides if slide.get("kind") not in ("reveal", "cover") and slide.get("evidence")),
            None,
        )
        first_chart = next(
            (slide for slide in slides if slide.get("kind") not in ("reveal", "cover") and slide.get("evidence")),
            None,
        )
        evidence = (first_chart or {}).get("evidence") or {}
        cover = cover or (slides[0] if slides else {})
        headline = plain(project.headline or cover.get("headline") or evidence.get("headline") or "Catch & Stats")
        subtitle = plain(project.subtitle or cover.get("subtitle") or evidence.get("subtitle") or "")
        if cover.get("items"):
            for item in cover.get("items") or []:
                if isinstance(item, dict):
                    title = plain(item.get("title") or "")
                    detail = plain(item.get("detail") or "")
                    if title:
                        bullets.append(f"{title}{' — ' + detail if detail else ''}")
        for slide in slides:
            if slide.get("kind") == "reveal":
                continue
            ev = slide.get("evidence") or {}
            for finding in ev.get("findings") or []:
                cleaned = _clean_fact(finding)
                if cleaned and cleaned not in facts:
                    facts.append(cleaned)
            for bullet in slide.get("bullets") or []:
                cleaned = _clean_fact(bullet)
                if cleaned and cleaned not in facts:
                    facts.append(cleaned)
            if slide.get("stats"):
                for stat in slide["stats"][:2]:
                    line = _clean_fact(f"{stat.get('label')}: {stat.get('value')}")
                    if line and line not in facts:
                        facts.append(line)
            if slide.get("subtitle") and slide.get("kind") in ("main", "supporting", "matchup", "comparison", "quiz"):
                cleaned = _clean_fact(slide.get("subtitle"))
                if cleaned and cleaned not in facts:
                    facts.append(cleaned)
            if slide.get("headline") and slide.get("kind") not in ("cover",):
                cleaned = _clean_fact(slide.get("headline"))
                if cleaned.endswith("?") or cleaned in facts:
                    continue
                bullets.append(cleaned)
        if evidence and not facts:
            for finding in evidence.get("findings") or []:
                cleaned = _clean_fact(finding)
                if cleaned:
                    facts.append(cleaned)
        # Keep quiz facts strictly from the question slide (answer stripped).
        if _is_quiz_project(project):
            question = next((slide for slide in slides if slide.get("kind") == "quiz"), None)
            question_evidence = (question or {}).get("evidence") or {}
            facts = [_clean_fact(item) for item in (question_evidence.get("findings") or []) if _clean_fact(item)]
    else:
        evidence = _single_evidence(project)
        public = m3.public_evidence(evidence) if evidence else (project.evidence or {})
        headline = plain(project.headline or public.get("headline") or "")
        subtitle = plain(project.subtitle or public.get("subtitle") or "")
        for finding in public.get("findings") or []:
            cleaned = _clean_fact(finding)
            if cleaned and cleaned not in facts:
                facts.append(cleaned)
        if not facts and public.get("subtitle"):
            facts.append(_clean_fact(public["subtitle"]))
    # Clean / filter facts for internal phrases and quiz leaks in public copy.
    def keep(value: str) -> bool:
        if not value:
            return False
        if _is_public_internal(value):
            return False
        if _answer_leaks_in_text(value, project):
            return False
        return True
    facts = [fact for fact in facts if keep(fact)]
    bullets = [bullet for bullet in bullets if keep(bullet)]
    if not headline:
        headline = "Catch & Stats"
    return headline, subtitle, facts[:5], bullets[:5]


def _idea_spec_for_project(project) -> dict | None:
    from analytics.services import m4_ideas
    idea_id = None
    if project.kind == "single" and str(project.template_key).startswith("idea:"):
        try:
            idea_id = int(str(project.template_key).split(":", 1)[1])
        except (TypeError, ValueError):
            idea_id = None
    elif project.kind == "carousel":
        for slide in _slides(project):
            key = str(slide.get("template_key") or "")
            if slide.get("kind") == "reveal":
                continue
            if key.startswith("idea:"):
                try:
                    idea_id = int(key.split(":", 1)[1])
                    break
                except (TypeError, ValueError):
                    continue
    if idea_id is None:
        return None
    try:
        return m4_ideas.get_spec(idea_id)
    except Exception:  # noqa: BLE001
        return None


def _fixture_titles(project) -> list[str]:
    if project.kind != "carousel" or project.series != "sunday":
        return []
    cover = next((slide for slide in _slides(project) if slide.get("kind") == "cover"), None) or {}
    titles = []
    for item in cover.get("items") or []:
        if not isinstance(item, dict):
            continue
        if str(item.get("mark") or "").upper() in ("EDGES", "ANGLES", "PROFILE", "STYLE", "SAMPLE", "ROLE", "EDGE"):
            continue
        title = plain(item.get("title") or "")
        if " vs " in title and title not in titles:
            titles.append(title)
    return titles


def _subject_label(project, context: dict) -> str:
    if _is_quiz_project(project):
        return "the team"
    fixtures = _fixture_titles(project)
    if fixtures:
        return fixtures[0]
    headline_text = " ".join(filter(None, [
        plain(project.headline),
        plain(next((slide.get("headline") for slide in _slides(project) if slide.get("kind") == "cover"), "")),
    ]))
    spec = _idea_spec_for_project(project)
    entity = (spec or {}).get("entity_type")
    if entity == "player" or (not entity and context["players"]):
        for player in context["players"]:
            name = player.get("name") or ""
            last = player.get("last") or ""
            if (name and name.lower() in headline_text.lower()) or (last and len(last) > 3 and last.lower() in headline_text.lower()):
                return name or last
        if context["players"]:
            return context["players"][0].get("name") or context["players"][0].get("last") or "the player"
    for team in context["teams"]:
        if team.lower() in headline_text.lower():
            return team
    if entity == "team" and context["teams"]:
        return context["teams"][0]
    headline = plain(project.headline or "")
    headline = re.sub(r"^(Can|Does|Is|What|Who|Which|Will)\s+", "", headline)
    headline = re.split(r"[?:]| vs ", headline)[0].strip()
    return headline[:48] or "this profile"


def _subject_context(project, context: dict) -> tuple[list[str], list[dict]]:
    """Primary teams/players tied to the cover/headline (not every name in chart findings)."""
    fixtures = _fixture_titles(project)
    if fixtures:
        teams = []
        for fixture in fixtures:
            sides = [side.strip() for side in fixture.split(" vs ", 1)]
            for side in sides:
                if side and side not in teams:
                    teams.append(side)
        players = []
        # Match players if a player is explicitly named in the cover question.
        cover = next((slide for slide in _slides(project) if slide.get("kind") == "cover"), None) or {}
        cover_text = f"{plain(project.headline)} {plain(cover.get('headline'))}"
        for player in context["players"]:
            name = player.get("name") or ""
            last = player.get("last") or ""
            if (name and name.lower() in cover_text.lower()) or (last and len(last) > 3 and last.lower() in cover_text.lower()):
                players.append(player)
        return teams, players
    spec = _idea_spec_for_project(project)
    entity = (spec or {}).get("entity_type")
    headline_text = " ".join(filter(None, [
        plain(project.headline),
        plain(next((slide.get("headline") for slide in _slides(project) if slide.get("kind") == "cover"), "")),
    ]))
    teams = [team for team in context["teams"] if team.lower() in headline_text.lower()]
    players = []
    for player in context["players"]:
        name = player.get("name") or ""
        last = player.get("last") or ""
        if (name and name.lower() in headline_text.lower()) or (last and len(last) > 3 and last.lower() in headline_text.lower()):
            players.append(player)
    if entity == "player":
        if not players and context["players"]:
            players = context["players"][:1]
        teams = []
    elif entity == "team":
        if not teams and context["teams"]:
            teams = context["teams"][:1]
        players = []
    else:
        if not teams and not players and context["teams"]:
            teams = context["teams"][:1]
    return teams[:4], players[:1]


def _headline_alternatives(project, context: dict, headline: str, subtitle: str, facts: list[str], bullets: list[str]) -> list[str]:
    if _is_quiz_project(project):
        if _quiz_chart_type(project) == "quiz_reveal":
            candidates = [
                "Can You Name the Two Players From Two Stat Lines?",
                "Two Stat Lines, Two Teams: Make the Call",
                "Test Your League Knowledge: Who Fits These Profiles?",
            ]
        else:
            candidates = [
                "Can You Name the Team From Three Percentile Clues?",
                "One Team, Three Clues: Make the Call",
                "Test Your League Knowledge: Who Fits All Three Clues?",
            ]
    else:
        subject = _subject_label(project, context)
        fixtures = _fixture_titles(project)
        candidates = []
        evidence_headline = ""
        if project.kind == "carousel":
            evidence_slide = next(
                (slide for slide in _slides(project) if slide.get("kind") not in ("cover", "reveal") and slide.get("evidence")),
                None,
            )
            evidence_headline = plain(((evidence_slide or {}).get("evidence") or {}).get("headline") or "")
        else:
            evidence_headline = plain((_single_evidence(project) or {}).get("headline") or "")
        def format_fact(fact_value: str) -> str:
            fact_clean = fact_value.rstrip(".")
            if fact_clean.lower().startswith(subject.lower()):
                return fact_clean
            if ":" in fact_clean[:max(18, len(subject) + 4)]:
                return fact_clean
            return f"{subject}: {fact_clean}"

        if fixtures:
            cover = next((slide for slide in _slides(project) if slide.get("kind") == "cover"), None) or {}
            edges_item = next(
                (item for item in (cover.get("items") or []) if isinstance(item, dict) and str(item.get("mark") or "").upper() in ("EDGES", "ANGLES")),
                None,
            )
            if evidence_headline and evidence_headline.lower() != headline.lower():
                candidates.append(evidence_headline)
            if len(fixtures) >= 2:
                candidates.append(f"{fixtures[0]} and {fixtures[1]}: Two Matchups to Watch")
            else:
                candidates.append(f"{fixtures[0]}: The Matchup to Watch")
            if edges_item and edges_item.get("title"):
                edge_title = plain(edges_item.get("title"))
                if len(edge_title) <= 72:
                    candidates.append(f"{edge_title}: The Edges That Decide It")
                elif len(fixtures) >= 2:
                    candidates.append(f"{fixtures[0]} and {fixtures[1]}: The Angles to Watch")
                else:
                    candidates.append(f"{fixtures[0]}: The Angles to Watch")
            candidates.append(f"{subject}: The Numbers Behind the Matchup")
        else:
            if evidence_headline and evidence_headline.lower() != headline.lower():
                candidates.append(evidence_headline)
            if facts:
                candidates.append(format_fact(facts[0])[:118])
            if subtitle and "confirmed matchup" not in subtitle.lower():
                first = re.split(r"(?<=[.!?])\s+", subtitle)[0].strip()
                if first:
                    if first.endswith("?"):
                        candidates.append(first[:118])
                    else:
                        candidates.append(f"{first} What does it mean for {subject}?"[:118])
            for value in bullets:
                candidates.append(format_fact(value)[:118])
            for value in facts[1:]:
                candidates.append(format_fact(value)[:118])
            candidates.extend([
                f"{subject}: What the numbers reveal",
                f"The next question for {subject}",
                f"Inside {subject}'s profile",
            ])
    result: list[str] = []
    seen = {headline.strip().lower()}
    for candidate in candidates:
        clean = _clean_fact(candidate, limit=118).rstrip(".")
        if not clean:
            continue
        if clean.lower() in seen:
            continue
        if _is_public_internal(clean) or _answer_leaks_in_text(clean, project):
            continue
        seen.add(clean.lower())
        result.append(clean)
        if len(result) == 3:
            break
    return result


def _engagement_question(project, context: dict, headline: str, subtitle: str, facts: list[str]) -> str:
    if _is_quiz_project(project):
        if _quiz_chart_type(project) == "quiz_reveal":
            return "Which stat line would you trust more in a late-game possession?"
        return "Which clue gives it away first: the differential, the pace or the three-point share?"
    fixtures = _fixture_titles(project)
    subject = _subject_label(project, context)
    if fixtures:
        if len(fixtures) >= 2:
            return f"Which game delivers the bigger edge: {fixtures[0]} or {fixtures[1]}?"
        return f"Which positional battle decides {fixtures[0]}?"
    spec = _idea_spec_for_project(project)
    entity = (spec or {}).get("entity_type")
    if entity == "player" or (not entity and context["players"] and not context["teams"]):
        return f"What should {subject} add next to keep this level?"
    if entity == "team" or context["teams"]:
        return f"Which part of {subject}'s profile matters most in the next game?"
    return f"Which number stands out most from {headline.rstrip('?')}?"


def _hashtags(project, context: dict) -> list[str]:
    base = ["#CatchAndStats", "#EuroLeague", "#BasketballStats"]
    series_tag = "#WednesdayStatDrop" if project.series == "wednesday" else "#MatchupWatch"
    tags = base + [series_tag]
    if _is_quiz_project(project):
        tags += ["#Quiz", "#GuessTheTeam"]
    else:
        teams, players = _subject_context(project, context)
        seen: set[str] = set()
        values = []
        if project.series == "sunday" and teams:
            values = teams[:4]
        elif players:
            values = [players[0].get("name") or players[0].get("last") or ""]
            if teams:
                values.append(teams[0])
        elif teams:
            values = teams[:2]
        for value in values:
            tag = _slug_tag(value)
            if tag and len(tag) > 3 and tag.lower() not in seen:
                tags.append(tag)
                seen.add(tag.lower())
        if project.series == "sunday":
            tags.append("#SundayMatchups")
    result = []
    for tag in tags:
        if tag.lower() not in {item.lower() for item in result}:
            result.append(tag)
    return result[:8]


def _source_attribution(project) -> str:
    bundle = _bundle(project)
    source = bundle.get("source") or {}
    slide_evidence = None
    if project.kind == "single":
        slide_evidence = _single_evidence(project)
    else:
        slide_evidence = next(
            ((slide.get("evidence") or {}) for slide in _slides(project) if slide.get("kind") != "reveal" and slide.get("evidence")),
            {},
        )
    ev_source = (slide_evidence or {}).get("source") or {}
    label = str(ev_source.get("label") or source.get("label") or "Catch & Stats").strip() or "Catch & Stats"
    data_date = str(ev_source.get("data_date") or source.get("data_date") or "Date TBC").strip()
    season = str(ev_source.get("season_label") or source.get("season_label") or (bundle.get("season") or {}).get("label") or "").strip()
    bits = [f"Source: {label}", data_date]
    if season:
        bits.append(season)
    if project.series == "sunday" and project.kind == "carousel":
        bits.append("confirmed fixtures only")
    else:
        bits.append("completed games only")
    return " \u00b7 ".join(bits)


def _alt_text_for_slide(project, slide: dict, number: int) -> str:
    kind = str(slide.get("kind") or "slide")
    headline = plain(slide.get("headline") or "")
    subtitle = plain(slide.get("subtitle") or slide.get("question") or "")
    if kind == "reveal":
        answer = plain(slide.get("answer") or m5_render.answer_from_evidence(slide.get("evidence") or {})).rstrip(" .")
        explanation = plain(slide.get("explanation") or "")
        subtitle_text = plain(slide.get("subtitle") or "How the clues connect.")
        return _clean_fact(f"Answer slide: {answer}. {subtitle_text} {explanation}", limit=360)
    parts = []
    prefix = {
        "cover": "Cover",
        "quiz": "Quiz slide" if _quiz_chart_type(project) == "quiz_reveal" else "Clue slide",
        "main": "Main chart",
        "supporting": "Supporting chart",
        "comparison": "Comparison chart",
        "matchup": "Matchup chart",
        "highlight": "Stat slide",
        "takeaway": "Takeaway slide",
        "closing": "Closing question",
    }.get(kind, "Slide")
    parts.append(f"{prefix}: {headline}" if headline else prefix)
    if subtitle:
        parts.append(subtitle)
    evidence = slide.get("evidence") or {}
    if kind == "quiz":
        clues = [_clean_fact(item) for item in (evidence.get("findings") or []) if _clean_fact(item) and not _answer_leaks_in_text(str(item), project)]
        if clues:
            parts.append(" ".join(clues[:3]))
    else:
        facts = []
        for item in (evidence.get("findings") or [])[:1]:
            cleaned = _clean_fact(item)
            if cleaned and not _answer_leaks_in_text(cleaned, project):
                facts.append(cleaned)
        if not facts and slide.get("bullets"):
            cleaned = _clean_fact(slide["bullets"][0])
            if cleaned and not _answer_leaks_in_text(cleaned, project):
                facts.append(cleaned)
        if not facts and slide.get("stats"):
            stat = slide["stats"][0]
            cleaned = _clean_fact(f"{stat.get('label')}: {stat.get('value')}")
            if cleaned and not _answer_leaks_in_text(cleaned, project):
                facts.append(cleaned)
        if not facts and slide.get("items"):
            item = slide["items"][0]
            if isinstance(item, dict):
                cleaned = _clean_fact(f"{item.get('title')}: {item.get('detail')}")
                if cleaned and not _answer_leaks_in_text(cleaned, project):
                    facts.append(cleaned)
        if facts:
            parts.append(" ".join(facts))
    return _clean_fact(" ".join(part for part in parts if part), limit=360)


def generate_deterministic(project) -> dict:
    context = _public_context(project)
    headline, subtitle, facts, bullets = _public_facts(project)
    alternatives = _headline_alternatives(project, context, headline, subtitle, facts, bullets)
    engagement = _engagement_question(project, context, headline, subtitle, facts)
    hashtags = _hashtags(project, context)
    source_attribution = _source_attribution(project)
    slides = _slides(project)
    if project.kind == "carousel":
        alt_texts = {}
        for index, slide in enumerate(slides, start=1):
            slide_id = str(slide.get("id") or f"slide-{index}")
            alt_texts[slide_id] = _alt_text_for_slide(project, slide, index)
    else:
        evidence = _single_evidence(project)
        public = m3.public_evidence(evidence) if evidence else (project.evidence or {})
        single_fact = _clean_fact((facts[0] if facts else public.get("subtitle") or public.get("sample") or "Evidence chart"))
        alt_headline = plain(project.headline or public.get("headline") or headline)
        alt_subtitle = plain(project.subtitle or public.get("subtitle") or subtitle)
        if _is_quiz_project(project):
            alt = _clean_fact(f"Question slide: {alt_headline}. {alt_subtitle} The answer is hidden until the reveal.", limit=320)
        else:
            alt = _clean_fact(f"Single graphic: {alt_headline}. {alt_subtitle}. {single_fact}", limit=340)
        alt_texts = {"single": alt}

    hashtag_text = " ".join(hashtags)
    public_facts = [fact for fact in facts if fact and not _is_public_internal(fact) and not _answer_leaks_in_text(fact, project)]
    if not public_facts and subtitle:
        public_facts = [_clean_fact(subtitle)]
    if not public_facts:
        public_facts = ["Evidence from the current season."]
    short_line = public_facts[0]
    angles_line = ""
    if project.kind == "carousel" and project.series == "sunday":
        cover = next((slide for slide in _slides(project) if slide.get("kind") == "cover"), None) or {}
        edges_item = next(
            (item for item in (cover.get("items") or []) if isinstance(item, dict) and str(item.get("mark") or "").upper() == "EDGES"),
            None,
        )
        if edges_item and edges_item.get("title"):
            angles_line = f"Angles to watch: {plain(edges_item.get('title'))}."
    ig_parts = [
        headline.strip(),
        short_line.strip(),
        angles_line.strip(),
        engagement.strip(),
        source_attribution.strip(),
        hashtag_text.strip(),
    ]
    instagram = "\n\n".join(part for part in ig_parts if part)[:900].strip()

    extra_facts = []
    for fact in public_facts[:3]:
        if fact not in extra_facts:
            extra_facts.append(fact)
    for bullet in bullets[:2]:
        if bullet not in extra_facts and not _answer_leaks_in_text(bullet, project):
            extra_facts.append(bullet)
    if len(extra_facts) < 2 and subtitle and subtitle not in extra_facts:
        extra_facts.insert(0, _clean_fact(subtitle))
    bullet_lines = "\n".join(f"\u2022 {fact}" for fact in extra_facts[:4])
    fb_parts = [headline.strip()]
    if subtitle:
        fb_parts.append(subtitle.strip())
    if bullet_lines:
        fb_parts.append(bullet_lines)
    if angles_line:
        fb_parts.append(angles_line.strip())
    fb_parts.extend([engagement.strip(), source_attribution.strip(), hashtag_text.strip()])
    facebook = "\n\n".join(part for part in fb_parts if part)[:2200].strip()
    if facebook == instagram or len(facebook) <= len(instagram) + 40:
        # Ensure Facebook is distinctly longer while staying evidence-based.
        extra = " ".join(_clean_fact(item) for item in public_facts[:3])
        facebook = "\n\n".join(part for part in [
            headline.strip(),
            subtitle.strip(),
            f"{bullet_lines}\n\n{extra}".strip(),
            engagement.strip(),
            source_attribution.strip(),
            hashtag_text.strip(),
        ] if part)[:2400].strip()

    suggestions = {
        "headline_alternatives": alternatives,
        "captions": {"instagram": instagram, "facebook": facebook},
        "engagement_question": engagement,
        "hashtags": hashtags,
        "hashtags_text": hashtag_text,
        "alt_texts": alt_texts,
        "source_attribution": source_attribution,
    }
    return suggestions


def copy_signature(project) -> str:
    slides = _slides(project)
    payload = {
        "kind": project.kind,
        "series": project.series,
        "template_key": project.template_key,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "evidence_signature": (project.evidence or {}).get("signature") if isinstance(project.evidence, dict) else None,
        "slides": [
            {
                "id": slide.get("id"),
                "kind": slide.get("kind"),
                "template_key": slide.get("template_key"),
                "headline": slide.get("headline"),
                "subtitle": slide.get("subtitle"),
                "signature": slide.get("signature") or (slide.get("evidence") or {}).get("signature"),
            }
            for slide in slides
        ],
        "source": _source_data_date(project, _bundle_if_loaded(project)),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _manual_flags(project) -> dict:
    copy_data = project.copy_data if isinstance(project.copy_data, dict) else {}
    manual = copy_data.get("manual") if isinstance(copy_data.get("manual"), dict) else {}
    flags = {
        "instagram": bool(manual.get("instagram")),
        "facebook": bool(manual.get("facebook")),
        "engagement_question": bool(manual.get("engagement_question")),
        "hashtags": bool(manual.get("hashtags")),
        "source_attribution": bool(manual.get("source_attribution")),
        "alt_texts": {key: True for key, value in (manual.get("alt_texts") or {}).items() if value},
    }
    if not copy_data:
        # Preserve captions already present on legacy projects as hand-authored.
        captions = project.captions or {}
        flags["instagram"] = bool(str(captions.get("instagram") or "").strip())
        flags["facebook"] = bool(str(captions.get("facebook") or "").strip())
    return flags


def _merge_alt_defaults(project, current_alt: dict, generated_alt: dict, manual_alt: dict, overwrite_manual: bool) -> dict:
    result: dict[str, str] = {}
    if project.kind == "carousel":
        for slide in _slides(project):
            slide_id = str(slide.get("id") or "")
            if not slide_id:
                continue
            existing = (current_alt or {}).get(slide_id)
            if existing and manual_alt.get(slide_id) and not overwrite_manual:
                result[slide_id] = str(existing)
            elif existing and not overwrite_manual and not manual_alt.get(slide_id):
                # Non-manual hand/legacy text preserved unless explicitly regenerated.
                result[slide_id] = str(existing)
            else:
                result[slide_id] = str(generated_alt.get(slide_id) or existing or "")
    else:
        existing = (current_alt or {}).get("single")
        if existing and not overwrite_manual:
            result["single"] = str(existing)
        else:
            result["single"] = str(generated_alt.get("single") or existing or "")
    return result


def effective_copy(project) -> dict:
    """Current saved copy with deterministic defaults filled for missing fields (no DB write)."""
    generated = generate_deterministic(project)
    captions = dict(project.captions or {})
    copy_data = dict(project.copy_data or {})
    manual = _manual_flags(project)
    for key in ("instagram", "facebook"):
        if not str(captions.get(key) or "").strip():
            captions[key] = generated["captions"][key]
    engagement = copy_data.get("engagement_question") or generated["engagement_question"]
    hashtags = copy_data.get("hashtags") if isinstance(copy_data.get("hashtags"), list) and copy_data.get("hashtags") else generated["hashtags"]
    source_attribution = copy_data.get("source_attribution") or generated["source_attribution"]
    alt_texts = dict(generated["alt_texts"])
    if isinstance(copy_data.get("alt_texts"), dict):
        for key, value in copy_data["alt_texts"].items():
            if key in alt_texts and value:
                alt_texts[key] = str(value)
    # Preserve legacy saved alt keys where possible.
    for key, value in (copy_data.get("alt_texts") or {}).items():
        if value and key not in alt_texts:
            alt_texts[key] = str(value)
    alternatives = list(project.headline_alternatives or []) or generated["headline_alternatives"]
    merged_copy_data = {
        **copy_data,
        "engagement_question": str(engagement),
        "hashtags": list(hashtags),
        "hashtags_text": " ".join(hashtags),
        "alt_texts": alt_texts,
        "source_attribution": str(source_attribution),
        "manual": {
            "instagram": bool(manual.get("instagram")),
            "facebook": bool(manual.get("facebook")),
            "engagement_question": bool(manual.get("engagement_question")),
            "hashtags": bool(manual.get("hashtags")),
            "source_attribution": bool(manual.get("source_attribution")),
            "alt_texts": {key: bool(value) for key, value in (manual.get("alt_texts") or {}).items() if value},
        },
    }
    validation = validate_copy_fields(project, captions=captions, copy_data=merged_copy_data, headline_alternatives=alternatives)
    generated_for = copy_data.get("generated_for_signature")
    current_signature = copy_signature(project)
    stale = bool(generated_for and generated_for != current_signature and any(
        [manual.get("instagram"), manual.get("facebook"), manual.get("engagement_question"), manual.get("hashtags"), manual.get("source_attribution"), bool(manual.get("alt_texts"))]
    ))
    warnings = list(validation["issues"])
    if stale:
        warnings.append("Manual public copy was generated from earlier evidence/slide order. Review the suggested changes before export.")
    return {
        "captions": captions,
        "headline_alternatives": alternatives,
        "copy_data": merged_copy_data,
        "generated": generated,
        "manual": merged_copy_data["manual"],
        "validation": validation,
        "stale": stale,
        "stale_reason": "Evidence, slide order or headline changed after this copy was generated." if stale else "",
        "generated_for_signature": generated_for or "",
        "current_signature": current_signature,
        "warnings": warnings,
    }


def generate_copy_for_project(
    project,
    *,
    overwrite_manual: bool = False,
    provider: str | None = None,
    opt_in: bool = False,
) -> dict:
    """Generate copy (offline deterministic by default) and merge/persist it on the project."""
    generated = generate_deterministic(project)
    provider_info = {"provider": "offline", "mode": "deterministic", "opt_in": False}
    if provider and provider != "offline":
        from analytics.services import m6_ai
        response = m6_ai.generate_project_copy(project, provider=provider, opt_in=opt_in)
        generated = response["suggestions"]
        provider_info = response["provider"]
    elif opt_in:
        from analytics.services import m6_ai
        response = m6_ai.generate_project_copy(project, provider="offline", opt_in=True)
        generated = response["suggestions"]
        provider_info = response["provider"]

    manual = _manual_flags(project)
    old_captions = dict(project.captions or {})
    new_captions = {}
    for key in ("instagram", "facebook"):
        if overwrite_manual or not manual.get(key):
            new_captions[key] = generated["captions"][key]
        else:
            new_captions[key] = old_captions.get(key) or generated["captions"][key]
    old_data = dict(project.copy_data or {})
    engagement = old_data.get("engagement_question") if (manual.get("engagement_question") and not overwrite_manual) else generated["engagement_question"]
    hashtags = old_data.get("hashtags") if (manual.get("hashtags") and not overwrite_manual) else generated["hashtags"]
    if not hashtags:
        hashtags = generated["hashtags"]
    source_attribution = old_data.get("source_attribution") if (manual.get("source_attribution") and not overwrite_manual) else generated["source_attribution"]
    old_alt = old_data.get("alt_texts") if isinstance(old_data.get("alt_texts"), dict) else {}
    manual_alt = manual.get("alt_texts") or {}
    alt_texts = {}
    for slide in _slides(project):
        slide_id = str(slide.get("id") or "")
        if not slide_id:
            continue
        existing = old_alt.get(slide_id)
        if existing and not overwrite_manual and (manual_alt.get(slide_id) or not manual_alt):
            alt_texts[slide_id] = str(existing) if manual_alt.get(slide_id) else str(generated["alt_texts"].get(slide_id) or existing)
        else:
            alt_texts[slide_id] = str(generated["alt_texts"].get(slide_id) or existing or "")
    if project.kind != "carousel":
        existing = old_alt.get("single")
        if existing and manual_alt.get("single") and not overwrite_manual:
            alt_texts["single"] = str(existing)
        else:
            alt_texts["single"] = str(generated["alt_texts"].get("single") or existing or "")
    new_manual = {
        "instagram": False if overwrite_manual else bool(manual.get("instagram")),
        "facebook": False if overwrite_manual else bool(manual.get("facebook")),
        "engagement_question": False if overwrite_manual else bool(manual.get("engagement_question")),
        "hashtags": False if overwrite_manual else bool(manual.get("hashtags")),
        "source_attribution": False if overwrite_manual else bool(manual.get("source_attribution")),
        "alt_texts": {} if overwrite_manual else {key: True for key, value in manual_alt.items() if value},
    }
    copy_data = {
        **old_data,
        "engagement_question": str(engagement),
        "hashtags": list(hashtags),
        "hashtags_text": " ".join(hashtags),
        "alt_texts": alt_texts,
        "source_attribution": str(source_attribution),
        "manual": new_manual,
        "generated_at": datetime.now(m3.TZ).isoformat(),
        "generated_for_signature": copy_signature(project),
        "provider": provider_info,
    }
    alternatives = list(generated["headline_alternatives"])
    validation = validate_copy_fields(project, captions=new_captions, copy_data=copy_data, headline_alternatives=alternatives)
    if validation["answer_leaks"]:
        raise CopyError("Quiz answer cannot appear in public copy before the reveal: " + "; ".join(validation["answer_leaks"]))
    copy_data["validation"] = validation
    project.captions = new_captions
    project.copy_data = copy_data
    project.headline_alternatives = alternatives[:3]
    project.save()
    return {
        "suggestions": generated,
        "captions": new_captions,
        "copy_data": copy_data,
        "headline_alternatives": project.headline_alternatives,
        "manual": new_manual,
        "validation": validation,
        "provider": provider_info,
    }


def save_copy_fields(project, payload: dict) -> dict:
    """Persist hand edits from the Copy studio, preserving manual flags and validating public claims."""
    captions = dict(project.captions or {})
    if isinstance(payload.get("captions"), dict):
        for key in ("instagram", "facebook"):
            if key in payload["captions"] and payload["captions"][key] is not None:
                captions[key] = str(payload["captions"][key] or "").strip()[:2200 if key == "instagram" else 5000]
    old_data = dict(project.copy_data or {})
    new_data = dict(payload.get("copy_data") if isinstance(payload.get("copy_data"), dict) else old_data)
    # Keep explicit fields from top-level payload too.
    for key in ("engagement_question", "source_attribution"):
        if key in payload:
            new_data[key] = str(payload.get(key) or "").strip()[:500]
    if "hashtags" in payload:
        raw = payload.get("hashtags")
        if isinstance(raw, list):
            new_data["hashtags"] = [str(item).strip() for item in raw if str(item).strip()]
        elif isinstance(raw, str):
            new_data["hashtags"] = re.findall(r"#[A-Za-z0-9_]+", raw)
    if isinstance(new_data.get("hashtags"), list):
        new_data["hashtags_text"] = " ".join(new_data["hashtags"])
    if isinstance(payload.get("alt_texts"), dict):
        new_data["alt_texts"] = {str(k): str(v or "").strip()[:500] for k, v in payload["alt_texts"].items()}
    alternatives = payload.get("headline_alternatives") if isinstance(payload.get("headline_alternatives"), list) else project.headline_alternatives
    alternatives = [str(item).strip()[:220] for item in (alternatives or []) if str(item).strip()][:3]
    manual = new_data.get("manual") if isinstance(new_data.get("manual"), dict) else _manual_flags(project)
    if isinstance(payload.get("manual"), dict):
        merged = dict(manual)
        for key in ("instagram", "facebook", "engagement_question", "hashtags", "source_attribution"):
            if key in payload["manual"]:
                merged[key] = bool(payload["manual"][key])
        if isinstance(payload["manual"].get("alt_texts"), dict):
            merged["alt_texts"] = {str(k): bool(v) for k, v in payload["manual"]["alt_texts"].items() if v}
        manual = merged
    new_data["manual"] = {
        "instagram": bool(manual.get("instagram")),
        "facebook": bool(manual.get("facebook")),
        "engagement_question": bool(manual.get("engagement_question")),
        "hashtags": bool(manual.get("hashtags")),
        "source_attribution": bool(manual.get("source_attribution")),
        "alt_texts": {str(k): True for k, value in (manual.get("alt_texts") or {}).items() if value},
    }
    if not new_data.get("hashtags") and isinstance(new_data.get("hashtags_text"), str):
        new_data["hashtags"] = re.findall(r"#[A-Za-z0-9_]+", new_data["hashtags_text"])
    if not new_data.get("generated_for_signature"):
        new_data["generated_for_signature"] = copy_signature(project)
    validation = validate_copy_fields(project, captions=captions, copy_data=new_data, headline_alternatives=alternatives)
    if validation["answer_leaks"]:
        raise CopyError("Quiz answer cannot appear in public copy before the reveal: " + "; ".join(validation["answer_leaks"]))
    new_data["validation"] = validation
    project.captions = captions
    project.copy_data = new_data
    project.headline_alternatives = alternatives
    project.save()
    return {
        "captions": captions,
        "copy_data": new_data,
        "headline_alternatives": alternatives,
        "validation": validation,
    }


def validate_project_copy(project, *, captions=None, copy_data=None, headline_alternatives=None) -> dict:
    return validate_copy_fields(project, captions=captions, copy_data=copy_data, headline_alternatives=headline_alternatives)


def sync_copy_after_evidence_change(project) -> list[str]:
    """Mark manual copy stale after data updates without overwriting manual fields."""
    warnings = []
    copy_data = project.copy_data if isinstance(project.copy_data, dict) else {}
    if not copy_data:
        return warnings
    generated_for = copy_data.get("generated_for_signature")
    if generated_for and generated_for != copy_signature(project):
        manual = copy_data.get("manual") or {}
        if any(bool(manual.get(key)) for key in ("instagram", "facebook", "engagement_question", "hashtags", "source_attribution")) or manual.get("alt_texts"):
            project.claims_stale = True
            copy_data["stale"] = True
            copy_data["generated_for_signature"] = generated_for
            project.copy_data = copy_data
            warnings.append("Manual caption, headline or alt copy was generated from earlier evidence. Review suggested changes before export.")
    return warnings
