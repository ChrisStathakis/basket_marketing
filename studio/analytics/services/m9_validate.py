"""M9.3 independent validation for silent portrait prototype deliverables."""
from __future__ import annotations

import json
import re
import struct
import subprocess
import time
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from django.conf import settings
from PIL import Image, ImageChops, ImageStat

from analytics.services import m3, m5_matchups, m9_components, m9_design, m9_engine, m9_evidence, m9_storyboards
from analytics.services.schedule import next_week_range

TZ = ZoneInfo("Europe/Athens")
BANNED_PUBLIC = m9_design.PUBLIC_BANNED_TERMS


class M9ValidationError(RuntimeError):
    pass


def _relative(path: Path, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except Exception:  # noqa: BLE001
        return Path(path).name


def _rel_root() -> Path:
    return Path(settings.DATA_ROOT).resolve().parent


def ffprobe_file(path: Path) -> dict:
    cmd = [
        m9_engine.ffprobe_binary(), "-v", "error", "-count_frames",
        "-show_entries",
        "format=duration,size,bit_rate,format_name:stream=index,codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,nb_read_frames,duration,color_range,color_space",
        "-of", "json", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise M9ValidationError(f"ffprobe failed for {path.name}: {proc.stderr[-500:]}")
    return json.loads(proc.stdout or "{}")


def decode_file(path: Path) -> dict:
    proc = subprocess.run(
        [m9_engine.ffmpeg_binary(), "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    errors = [line for line in (proc.stderr or "").splitlines() if line.strip()]
    return {"ok": proc.returncode == 0 and not errors, "returncode": proc.returncode, "errors": errors[:20]}


def blackdetect_file(path: Path) -> dict:
    proc = subprocess.run(
        [m9_engine.ffmpeg_binary(), "-hide_banner", "-nostats", "-i", str(path), "-vf", "blackdetect=d=0.12:pix_th=0.03", "-an", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    segments = []
    for line in (proc.stderr or "").splitlines():
        match = re.search(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", line)
        if match:
            segments.append({"start": float(match.group(1)), "end": float(match.group(2)), "duration": float(match.group(3))})
    return {"segments": segments, "ok": not segments and proc.returncode == 0}


def faststart_check(path: Path) -> dict:
    """Return top-level MP4 box order and whether moov precedes mdat."""
    boxes = []
    with open(path, "rb") as fh:
        size_total = path.stat().st_size
        offset = 0
        while offset + 8 <= size_total and len(boxes) < 20:
            fh.seek(offset)
            header = fh.read(8)
            if len(header) < 8:
                break
            size, box_type = struct.unpack(">I4s", header)
            name = box_type.decode("latin-1", "replace")
            header_size = 8
            if size == 1:
                largesize = fh.read(8)
                if len(largesize) < 8:
                    break
                size = struct.unpack(">Q", largesize)[0]
                header_size = 16
            elif size == 0:
                size = size_total - offset
            boxes.append({"type": name, "offset": offset, "size": size})
            if size < header_size:
                break
            offset += size
    names = [b["type"] for b in boxes]
    moov = next((b for b in boxes if b["type"] == "moov"), None)
    mdat = next((b for b in boxes if b["type"] == "mdat"), None)
    ok = bool(moov and mdat and moov["offset"] < mdat["offset"])
    return {"ok": ok, "boxes": names, "moov_offset": moov["offset"] if moov else None, "mdat_offset": mdat["offset"] if mdat else None}


def extract_frame(video: Path, time_s: float, out_path: Path, *, width: int | None = None, height: int | None = None) -> dict:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    vf = []
    if width and height:
        vf = ["-vf", f"scale={width}:{height}:flags=lanczos"]
    cmd = [
        m9_engine.ffmpeg_binary(), "-y", "-v", "error", "-ss", f"{float(time_s):.3f}", "-i", str(video),
        "-frames:v", "1", *vf, str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0 or not out_path.exists():
        raise M9ValidationError(f"Frame extraction failed for {video.name} at {time_s}s: {proc.stderr[-400:]}")
    with Image.open(out_path) as img:
        stat = ImageStat.Stat(img.convert("L"))
        rgb = img.convert("RGB")
        extrema = rgb.resize((32, 32)).getextrema()
        nonblack = any(hi > 0 for _, hi in extrema)
        return {"path": str(out_path), "width": img.width, "height": img.height, "mode": img.mode, "mean_luma": round(stat.mean[0], 3), "std_luma": round(stat.stddev[0], 3), "nonblank": bool(nonblack and stat.stddev[0] > 1.0)}


def mean_abs_diff(path_a: Path, path_b: Path) -> float:
    with Image.open(path_a) as a, Image.open(path_b) as b:
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        stat = ImageStat.Stat(diff)
        return round(sum(stat.mean) / 3.0, 4)


def _resolve_shop(video: dict, extra: dict) -> dict:
    return {"video": video, **extra}


def scan_machine_paths(text: str) -> list[str]:
    return sorted(set(re.findall(r"[A-Za-z]:[\\/][^\s\"'<>]+", text)))[:5]


def playback_check(gallery_path: Path, video_ids: list[str]) -> dict:
    """Open gallery in Chrome and actually play every MP4 to completion (muted, 4x)."""
    from playwright.sync_api import sync_playwright

    result = {"ok": False, "browser_channel": "chrome", "videos": {}, "page_errors": [], "gallery_uri": gallery_path.as_uri()}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(30000)
            page.on("pageerror", lambda exc: result["page_errors"].append(str(exc)))
            page.goto(gallery_path.resolve().as_uri(), wait_until="load")
            page.wait_for_timeout(300)
            for vid in video_ids:
                info = page.evaluate(
                    """async (vid) => {
                      const v = document.getElementById('video-' + vid);
                      if (!v) return {ok: false, error: 'missing video element video-' + vid};
                      const metaReady = v.readyState >= 1 ? Promise.resolve() : new Promise((resolve, reject) => {
                        const t = setTimeout(() => reject(new Error('metadata timeout')), 10000);
                        v.addEventListener('loadedmetadata', () => { clearTimeout(t); resolve(); }, {once: true});
                        v.addEventListener('error', () => { clearTimeout(t); reject(new Error('media error ' + JSON.stringify(v.error && {code: v.error.code, message: v.error.message}))); }, {once: true});
                      });
                      try { await metaReady; } catch (e) { return {ok: false, error: String(e)}; }
                      const meta = {duration: v.duration, videoWidth: v.videoWidth, videoHeight: v.videoHeight, readyState: v.readyState};
                      try {
                        v.pause(); v.muted = true; v.playbackRate = 4; v.currentTime = 0;
                        await v.play();
                        await new Promise((resolve) => {
                          if (v.ended) return resolve();
                          const t = setTimeout(resolve, Math.max(12000, (v.duration || 30) * 1000));
                          v.addEventListener('ended', () => { clearTimeout(t); resolve(); }, {once: true});
                        });
                        const out = {ok: v.ended && !v.error, meta, ended: v.ended, paused: v.paused, currentTime: v.currentTime,
                          error: v.error ? {code: v.error.code, message: v.error.message} : null,
                          source: v.currentSrc || v.querySelector('source')?.getAttribute('src') || '', poster: v.getAttribute('poster') || ''};
                        v.pause(); v.playbackRate = 1; v.currentTime = 0;
                        return out;
                      } catch (e) {
                        return {ok: false, meta, error: String(e)};
                      }
                    }""",
                    vid,
                )
                result["videos"][vid] = info
            # verify required gallery structure
            result["gallery_structure"] = page.evaluate("""() => ({
              videos: document.querySelectorAll('video').length,
              cards: document.querySelectorAll('article.m9-video-card').length,
              sources: Array.from(document.querySelectorAll('video source, video')).map(v => v.getAttribute('src') || v.querySelector('source')?.getAttribute('src') || ''),
              title: document.title,
            })""")
            browser.close()
        result["ok"] = bool(result["videos"]) and all(v.get("ok") for v in result["videos"].values()) and not result["page_errors"]
        if result["ok"]:
            struct_info = result.get("gallery_structure") or {}
            result["ok"] = struct_info.get("videos") == len(video_ids) and struct_info.get("cards") == len(video_ids)
    except Exception as exc:  # noqa: BLE001
        result["ok"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def _strip_html_links(text: str) -> str:
    return text


def parity_check(video_id: str, payload: dict, bundle: dict) -> dict:
    """Independent recomputation of evidence values from the current bundle."""
    errors: list[str] = []
    scene = payload["scene"]
    sd = payload["source_data"]
    chart = sd.get("chart") or {}
    copy = sd.get("public_copy") or {}
    copy_text = " ".join(str(v) for v in copy.values()) if isinstance(copy, dict) else json.dumps(copy)

    def err(msg: str):
        errors.append(msg)

    if video_id == "V01":
        teams = [t for t in bundle.get("teams") or [] if t.get("ppp") is not None and t.get("allowed_ppp") is not None]
        expected = sorted(teams, key=lambda t: ((float(t["ppp"]) - float(t["allowed_ppp"])), -int(t["id"])), reverse=True)
        rows = sd.get("rows") or []
        if len(rows) != min(8, len(expected)):
            err(f"expected top 8 rows, got {len(rows)}")
        for idx, (row, team) in enumerate(zip(rows, expected[:8])):
            if int(row["team_id"]) != int(team["id"]):
                err(f"row {idx} team mismatch")
            if abs(float(row["scored"]) - float(team["ppp"])) > 1e-4 or abs(float(row["allowed"]) - float(team["allowed_ppp"])) > 1e-4:
                err(f"row {idx} values mismatch")
            net_expected = (float(team["ppp"]) - float(team["allowed_ppp"])) * 100
            if abs(float(row["net_per_100"]) - net_expected) > 0.02:
                err(f"row {idx} net mismatch")
        if len(sd.get("pool_all_teams") or []) != len(expected):
            err("pool all teams count mismatch")
        if not rows:
            err("no rows")
        else:
            leader = rows[0]
            for needle in (m9_components.fmt_num(leader["scored"], 3), m9_components.fmt_num(leader["allowed"], 3), m9_components.fmt_num(leader["net_per_100"], 1, True)):
                if needle not in copy_text:
                    err(f"leader value {needle} missing from public copy")
        if chart.get("reference") != 1.00:
            err("1.00 reference missing")
        if not (chart.get("domain", [0, 0])[0] <= min(rows[0]["scored"], rows[0]["allowed"]) and chart.get("domain", [0, 0])[1] >= max(r["scored"] for r in rows)):
            pass
        for idx, row in enumerate(chart.get("rows") or []):
            if idx >= len(rows) or row["id"] != rows[idx]["id"]:
                err("chart rows do not match source rows")
    elif video_id == "V02":
        pool = []
        for player in bundle.get("players") or []:
            if not player.get("qualified"):
                continue
            stats = player.get("stats") or {}
            usage = stats.get("usage_pct")
            ts_raw = stats.get("ts_pct")
            minutes = stats.get("time_played")
            if usage is None or ts_raw is None or minutes is None or float(minutes) < 15.0:
                continue
            ts = float(ts_raw) * 100 if float(ts_raw) <= 1.5 else float(ts_raw)
            pool.append((str(player["id"]), float(usage), ts))
        if len(pool) != len(sd.get("pool") or []):
            err(f"pool size mismatch: bundle {len(pool)} vs source_data {len(sd.get('pool') or [])}")
        if len(pool) != int(sd.get("filters", {}).get("pool_size", -1)):
            err("filters pool_size mismatch")
        med_usage = sorted(p[1] for p in pool)[len(pool) // 2] if len(pool) % 2 else mean(sorted(p[1] for p in pool)[len(pool) // 2 - 1:len(pool) // 2 + 1])
        med_ts = sorted(p[2] for p in pool)[len(pool) // 2] if len(pool) % 2 else mean(sorted(p[2] for p in pool)[len(pool) // 2 - 1:len(pool) // 2 + 1])
        if abs(med_usage - float(sd["medians"]["usage_pct"])) > 0.01 or abs(med_ts - float(sd["medians"]["ts_pct"])) > 0.01:
            err("median mismatch")
        expected_set = {(p[0], round(p[1], 3), round(p[2], 3)) for p in pool}
        actual_set = {(str(p["id"]), round(float(p["x"]), 3), round(float(p["y"]), 3)) for p in sd.get("points") or []}
        if expected_set != actual_set:
            err("scatter points do not match qualified pool")
        if abs(float(chart.get("ref_x", {}).get("value", -1)) - round(float(sd["medians"]["usage_pct"]), 3)) > 0.01:
            err("usage median reference mismatch")
        if abs(float(chart.get("ref_y", {}).get("value", -1)) - round(float(sd["medians"]["ts_pct"]), 3)) > 0.01:
            err("TS median reference mismatch")
        highlights = sd.get("highlights") or []
        if len(highlights) != 3 or len(chart.get("callouts") or []) != 3:
            err("expected three highlighted players/callouts")
        # independent highlight selection check
        pop_sorted = sorted(pool, key=lambda p: (-p[1], -p[2], p[0]))
        usage_leader = max(pool, key=lambda p: (p[1], -p[2], p[0]))
        ts_leader = max(pool, key=lambda p: (p[2], -p[1], p[0]))
        if highlights:
            if str(highlights[0]["id"]) != usage_leader[0]:
                err("usage leader mismatch")
            if str(highlights[1]["id"]) != ts_leader[0]:
                err("TS leader mismatch")
        for label in (f"Median usage {sd['medians']['usage_pct_display']:.1f}%", f"Median TS {sd['medians']['ts_pct_display']:.1f}%"):
            if label not in chart.get("ref_x", {}).get("label", "") + " " + chart.get("ref_y", {}).get("label", ""):
                err(f"reference label missing: {label}")
    elif video_id == "V03":
        threshold = m9_evidence.MIN_THREE_ATTEMPTS
        pool = []
        for player in bundle.get("players") or []:
            if not player.get("qualified"):
                continue
            stats = player.get("stats") or {}
            att = stats.get("field_goals_three_attempted")
            pct = stats.get("field_goals_three_percent")
            if att is None or pct is None:
                continue
            if float(att) < threshold or float(pct) <= 0 or float(pct) > 100:
                continue
            pool.append({"id": str(player["id"]), "name": player.get("name"), "team": player.get("team_short"), "att": round(float(att), 2), "pct": round(float(pct), 4)})
        if len(pool) != int(sd.get("filters", {}).get("pool_size", -1)) or len(pool) != len(sd.get("pool") or []):
            err(f"3PA threshold pool mismatch: {len(pool)}")
        expected = sorted(pool, key=lambda p: (-p["pct"], -p["att"], p["name"] or ""))[:8]
        rows = sd.get("rows") or []
        if len(rows) != len(expected):
            err("top shooter row count mismatch")
        for idx, (row, exp) in enumerate(zip(rows, expected)):
            if str(row["id"]) != exp["id"] or abs(float(row["value_exact"]) - exp["pct"]) > 1e-3 or abs(float(row["attempts"]) - exp["att"]) > 0.01:
                err(f"shooter row {idx} mismatch")
            if int(row["final_rank"]) != idx:
                err(f"shooter row {idx} final rank mismatch")
        fixed = expected[:]
        initial = sorted(fixed, key=lambda p: (-p["att"], -p["pct"], p["name"] or ""))
        for idx, exp in enumerate(initial):
            row = next((r for r in rows if str(r["id"]) == exp["id"]), None)
            if not row or int(row["initial_rank"]) != idx:
                err(f"initial 3PA rank mismatch at {idx}")
        if str(threshold) not in copy_text and f"{threshold}" not in copy_text:
            err("attempt threshold missing from public copy")
        if "3PA" not in copy_text and "attempts" not in copy_text.lower():
            err("attempt count wording missing")
        for row in rows:
            if m9_components.fmt_num(row["value"], 1) not in copy_text and row["final_rank"] == 0 and m9_components.fmt_num(row["value"], 1) not in scene["hook"]["subhead"] + scene["takeaway"]["text"]:
                err("leader accuracy missing from copy")
    elif video_id in ("V04", "V05", "V06"):
        ctx = m9_evidence.game_of_week_context(bundle)
        brief = ctx["fixture_brief"]
        fixture = ctx["fixture"]
        sd_fixture = sd.get("fixture") or {}
        if sd_fixture.get("id") != fixture.get("id"):
            err("fixture id mismatch")
        if sd_fixture.get("date") != fixture.get("date"):
            err("fixture date mismatch")
        if sd_fixture.get("status") != "confirmed upcoming":
            err("fixture not confirmed upcoming")
        try:
            if fixture["date"] < ctx["week_start"]:
                err("fixture date precedes next week start")
        except Exception:  # noqa: BLE001
            err("fixture date missing")
        if sd.get("selection", {}).get("week_start") != ctx["week_start"]:
            err("week start mismatch")
        analysis = ctx["analysis"]
        home = analysis["teams"]["home"]
        away = analysis["teams"]["away"]
        if video_id == "V04":
            teams = sd.get("teams") or {}
            for side, team in (("home", home), ("away", away)):
                rec = teams.get(side) or {}
                if rec.get("id") != team["id"]:
                    err(f"{side} team id mismatch")
                for key_sd, key_team in (("pace", "pace"), ("points_per_possession", "ppp"), ("allowed_points_per_possession", "allowed_ppp"), ("net_per_100", "ppp_diff_per100")):
                    if rec.get(key_sd) is None or abs(float(rec.get(key_sd)) - float(team[key_team])) > 0.01:
                        err(f"{side} {key_sd} mismatch")
            date_label = sd_fixture.get("date_label") or fixture.get("date_label") or ""
            copy_blob = scene["hook"]["subhead"] + " " + scene["takeaway"]["text"] + " " + scene["question"]["text"] + " " + scene["footer"]["meta"]
            if date_label and date_label not in copy_blob:
                err("fixture date label missing from on-screen copy")
            if "Time TBC" not in scene["hook"]["subhead"] and "Time TBC" not in scene["footer"]["meta"]:
                err("Time TBC missing from fixture copy")
            chart_rows = chart.get("rows") or []
            if len(chart_rows) != 3:
                err("expected three head-to-head metric rows")
            else:
                if chart_rows[0]["home"] != home["ppp"] or abs(float(chart_rows[0]["away"]) - float(away["ppp"])) > 0.001:
                    err("PPP row mismatch")
                if chart_rows[1]["home"] != home["allowed_ppp"] or abs(float(chart_rows[1]["away"]) - float(away["allowed_ppp"])) > 0.001:
                    err("allowed PPP row mismatch")
                if chart_rows[2]["home"] != home["ppp_diff_per100"] or abs(float(chart_rows[2]["away"]) - float(away["ppp_diff_per100"])) > 0.11:
                    err("net row mismatch")
                if not (chart_rows[2]["domain"][0] < 0 < chart_rows[2]["domain"][1]):
                    err("net row does not include zero baseline")
        elif video_id == "V05":
            panels = sd.get("panels") or []
            if len(panels) != 2:
                err("expected two positional panels")
            expected_panels = [home, away]
            gaps = []
            for pidx, panel in enumerate(panels):
                rows = panel.get("rows") or []
                if len(rows) != 3:
                    err("positional panel row count mismatch")
                for ridx, (row, (pos_key, (off_key, def_key, label, plural))) in enumerate(zip(rows, m9_evidence.POSITION_KEYS.items())):
                    team = expected_panels[pidx]
                    opp = expected_panels[1 - pidx]
                    if abs(float(row["offense"]) - float(team["positional"][off_key])) > 0.001 or abs(float(row["allowance"]) - float(opp["positional"][def_key])) > 0.001:
                        err(f"positional value mismatch panel {pidx} row {ridx}")
                    gaps.append((pidx, ridx, float(row["offense"]) - float(row["allowance"])))
            if gaps:
                positive = [g for g in gaps if g[2] > 0]
                best = max(positive or gaps, key=lambda g: abs(g[2]))
                if len(panels) == 2:
                    hrow = panels[best[0]]["rows"][best[1]]
                    if not hrow.get("highlight"):
                        err("highlighted gap row mismatch")
            if "Descriptive, not predictive" not in copy.get("footer_meta", ""):
                err("descriptive disclaimer missing from footer")
            all_vals = [float(row["offense"]) for panel in panels for row in panel["rows"]] + [float(row["allowance"]) for panel in panels for row in panel["rows"]]
            if all_vals and (float(chart.get("domain", [0, 0])[1]) < max(all_vals) or float(chart.get("domain", [0, 0])[0]) > min(all_vals)):
                err("shared domain does not cover all positional values")
            if "Prediction" in copy_text or "predictive" not in copy.get("footer_meta", "").lower():
                pass
        elif video_id == "V06":
            teams_sd = sd.get("teams") or {}
            for side, team in (("home", ctx["home_team"]), ("away", ctx["away_team"])):
                logs = list(((bundle.get("team_game_logs") or {}).get(str(team["id"])) or []))
                logs.sort(key=lambda row: (str(row.get("date") or ""), int(row.get("game_api_id") or row.get("game_id") or 0)))
                expected_games = logs[-5:]
                rec = teams_sd.get(side) or {}
                actual_games = rec.get("games") or []
                if len(actual_games) != 5 or len(expected_games) != 5:
                    err(f"{side} last-five game count mismatch")
                    continue
                for idx, (actual, log) in enumerate(zip(actual_games, expected_games)):
                    stats = log.get("stats") or {}
                    expected_val = round(float(stats["offensive_rating"]) - float(stats["defensive_rating"]), 3)
                    if str(actual.get("opponent_short")) != str(log.get("opponent_short")) or actual.get("date") != log.get("date"):
                        err(f"{side} game {idx} opponent/date mismatch")
                    if abs(float(actual.get("value")) - expected_val) > 0.002:
                        err(f"{side} game {idx} value mismatch")
                expected_avg = mean(round(float((log.get("stats") or {})["offensive_rating"]) - float((log.get("stats") or {})["defensive_rating"]), 3) for log in expected_games)
                if abs(float(rec.get("average", 0)) - expected_avg) > 0.01:
                    err(f"{side} average mismatch")
                expected_final = round(float(expected_games[-1]["stats"]["offensive_rating"]) - float(expected_games[-1]["stats"]["defensive_rating"]), 3)
                if abs(float(rec.get("final", 0)) - expected_final) > 0.002:
                    err(f"{side} final value mismatch")
                if rec.get("average_display") != m9_components.fmt_num(round(expected_avg, 2), 1, True):
                    err(f"{side} average display mismatch")
                if rec.get("final_display") != m9_components.fmt_num(round(expected_final, 2), 1, True):
                    err(f"{side} final display mismatch")
                if str(rec.get("average_display")) and len(scene["hook"]["subhead"]) and rec.get("average_display") not in scene["hook"]["subhead"]:
                    err(f"{side} average display missing from hook")
                if rec.get("final_display") and rec.get("final_display") not in scene["takeaway"]["text"]:
                    err(f"{side} final display missing from takeaway")
            for key in ("home", "away"):
                if not teams_sd.get(key, {}).get("games"):
                    err(f"{key} games missing")
    else:
        err(f"unknown video id {video_id}")
    # general checks
    for term in BANNED_PUBLIC:
        if term in copy_text.lower():
            err(f"banned public term found in copy: {term}")
    public_strings = m9_evidence.public_copy_strings(scene)
    joined = " ".join(public_strings).lower()
    for term in BANNED_PUBLIC:
        if term in joined:
            err(f"banned public term found in scene copy: {term}")
    # hook completeness by 2s is checked in browser; schedule config check
    if not (0 <= 0 and scene.get("hook")):
        err("hook missing")
    if float(scene["question"]["start"]) + 0.7 > float(scene["duration"]) - 4.0:
        err("closing question hold shorter than 4.0s")
    # no ORTG/DRTG scatter anywhere in this video's components
    comp_types = {c.get("type") for c in scene.get("components") or []}
    if "scatter" in comp_types:
        axes = [str(v).lower() for v in (chart.get("x_label"), chart.get("y_label"))]
        if any(a in ("ortg", "drtg", "offensive rating", "defensive rating") for a in axes):
            err("ORTG/DRTG scatter detected")
    return {"ok": not errors, "errors": errors}


def validate_output_dir(out_dir: Path, *, bundle: dict | None = None, payloads: list[dict] | None = None,
                        run_playback: bool = True) -> dict:
    out_dir = Path(out_dir).resolve()
    root = _rel_root()
    started = time.time()
    report = {
        "m9_version": "M9.3",
        "validated_at": datetime.now(TZ).isoformat(),
        "output_dir": _relative(out_dir, root),
        "ok": False,
        "errors": [],
        "warnings": [],
        "checks": {},
        "videos": {},
        "performance": {},
    }
    try:
        metadata = json.loads((out_dir / "metadata.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        report["errors"].append(f"metadata.json unreadable: {exc}")
        return report
    if bundle is None:
        bundle = m3.get_current_bundle()
    if payloads is None:
        payloads = m9_evidence.build_all_prototypes(bundle)
    payload_by_id = {p["id"]: p for p in payloads}
    report["metadata_summary"] = {
        "generated_at": metadata.get("generated_at"),
        "snapshot": metadata.get("snapshot"),
        "video_count": len(metadata.get("videos") or []),
    }
    # structure + portability checks
    required = ["gallery.html", "metadata.json"]
    files_rel = []
    for vid in [spec["id"] for spec in m9_evidence.VIDEO_SPECS]:
        full = payload_by_id[vid]
        rel_video = f"{full['series']}/{full['filename']}"
        files_rel.append(rel_video)
        for rel in (rel_video, f"thumbnails/{vid}_thumbnail.png", f"storyboards/{vid}_storyboard.png", f"source_data/{vid}_source_data.json"):
            if not (out_dir / rel).exists():
                report["errors"].append(f"missing required file {rel}")
    if not (out_dir / "source_data" / "index.json").exists():
        report["errors"].append("missing required file source_data/index.json")
    for name in ("gallery.html", "metadata.json"):
        text = (out_dir / name).read_text(encoding="utf-8", errors="replace") if (out_dir / name).exists() else ""
        bad = scan_machine_paths(text)
        if bad:
            report["errors"].append(f"machine path leaked in {name}: {bad[:2]}")
    for vid in [spec["id"] for spec in m9_evidence.VIDEO_SPECS]:
        p = out_dir / "source_data" / f"{vid}_source_data.json"
        if p.exists():
            bad = scan_machine_paths(p.read_text(encoding="utf-8", errors="replace"))
            if bad:
                report["errors"].append(f"machine path leaked in source_data/{vid}: {bad[:2]}")
    # gallery structure
    gallery_html = (out_dir / "gallery.html").read_text(encoding="utf-8", errors="replace") if (out_dir / "gallery.html").exists() else ""
    report["checks"]["gallery"] = {
        "has_six_videos": len(re.findall(r"<video\b", gallery_html)) == 6,
        "has_six_cards": len(re.findall(r'<article\b[^>]*class="[^"]*m9-video-card', gallery_html)) == 6,
        "references_all_mp4": all(f"{payload_by_id[s['id']]['series']}/{payload_by_id[s['id']]['filename']}" in gallery_html for s in m9_evidence.VIDEO_SPECS),
        "has_external_urls": bool(re.search(r"https?://", gallery_html)),
    }
    if not report["checks"]["gallery"]["has_six_videos"] or not report["checks"]["gallery"]["has_six_cards"] or not report["checks"]["gallery"]["references_all_mp4"]:
        report["errors"].append("gallery.html structure/references incomplete")
    if report["checks"]["gallery"]["has_external_urls"]:
        report["errors"].append("gallery.html references external URLs")
    # per-video artifact checks
    validation_frames_root = out_dir / "validation_frames"
    validation_frames_root.mkdir(parents=True, exist_ok=True)
    mobile_frames_for_overview = []
    for spec in m9_evidence.VIDEO_SPECS:
        vid = spec["id"]
        payload = payload_by_id[vid]
        scene = payload["scene"]
        video_rel = f"{payload['series']}/{payload['filename']}"
        video_path = out_dir / video_rel
        vrep = {"id": vid, "title": scene["title"], "series": spec["series"], "relative_path": video_rel, "errors": [], "warnings": []}
        if not video_path.exists():
            vrep["errors"].append("MP4 file missing")
            report["videos"][vid] = {**vrep, "passed": False}
            report["errors"].append(f"{vid}: MP4 missing")
            continue
        expected_frames = int(round(float(scene["duration"]) * int(scene.get("fps", 30))))
        # 1) ffprobe
        try:
            probe = ffprobe_file(video_path)
            streams = probe.get("streams") or []
            vstreams = [s for s in streams if s.get("codec_type") == "video"]
            astreams = [s for s in streams if s.get("codec_type") == "audio"]
            vs = vstreams[0] if vstreams else {}
            fmt = probe.get("format") or {}
            spec_checks = {
                "one_video_stream": len(vstreams) == 1,
                "no_audio_stream": len(astreams) == 0,
                "codec_h264": vs.get("codec_name") == "h264",
                "profile_high": vs.get("profile") == "High",
                "width_1080": int(vs.get("width") or 0) == 1080,
                "height_1920": int(vs.get("height") or 0) == 1920,
                "pix_fmt_yuv420p": vs.get("pix_fmt") == "yuv420p",
                "fps_30_cfr": vs.get("r_frame_rate") == "30/1" and vs.get("avg_frame_rate") == "30/1",
                "duration_20_to_30": 20.0 <= float(fmt.get("duration") or 0) <= 30.0,
                "duration_matches_scene": abs(float(fmt.get("duration") or 0) - float(scene["duration"])) <= 0.05,
                "frame_count_nb_frames": int(vs.get("nb_frames") or 0) == expected_frames,
                "frame_count_decoded": int(vs.get("nb_read_frames") or 0) == expected_frames,
                "color_range_tv": vs.get("color_range") in ("tv", "unknown", None),
                "format_mp4": "mp4" in str(fmt.get("format_name") or ""),
                "size_reasonable": int(fmt.get("size") or 0) > 200_000,
            }
            vrep["specs"] = {"expected_frames": expected_frames, "duration": float(fmt.get("duration") or 0),
                             "size": int(fmt.get("size") or 0), "bit_rate": int(fmt.get("bit_rate") or 0),
                             "video_stream": vs, "audio_streams": len(astreams), "checks": spec_checks,
                             "ffprobe": probe}
            for key, ok in spec_checks.items():
                if not ok:
                    vrep["errors"].append(f"spec check failed: {key}")
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"ffprobe error: {exc}")
        # 2) faststart + full decode + blackdetect
        try:
            vrep["faststart"] = faststart_check(video_path)
            if not vrep["faststart"]["ok"]:
                vrep["errors"].append("faststart check failed (moov not before mdat)")
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"faststart error: {exc}")
        vrep["decode"] = decode_file(video_path)
        if not vrep["decode"]["ok"]:
            vrep["errors"].append("full decode failed")
        vrep["blackdetect"] = blackdetect_file(video_path)
        if not vrep["blackdetect"]["ok"]:
            vrep["errors"].append(f"blackdetect found segments: {vrep['blackdetect']['segments'][:3]}")
        # 3) thumbnail/storyboard image checks
        try:
            with Image.open(out_dir / "thumbnails" / f"{vid}_thumbnail.png") as thumb:
                tstat = ImageStat.Stat(thumb.convert("L"))
                vrep["thumbnail"] = {"width": thumb.width, "height": thumb.height, "mean_luma": round(tstat.mean[0], 2), "std_luma": round(tstat.stddev[0], 2),
                                     "ok": thumb.width == 1080 and thumb.height == 1920 and tstat.stddev[0] > 5}
            if not vrep["thumbnail"]["ok"]:
                vrep["errors"].append("thumbnail dimensions/blank check failed")
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"thumbnail error: {exc}")
        try:
            with Image.open(out_dir / "storyboards" / f"{vid}_storyboard.png") as sb:
                sstat = ImageStat.Stat(sb.convert("L"))
                vrep["storyboard"] = {"width": sb.width, "height": sb.height, "std_luma": round(sstat.stddev[0], 2), "ok": sb.width > 600 and sb.height > 600 and sstat.stddev[0] > 5}
            if not vrep["storyboard"]["ok"]:
                vrep["errors"].append("storyboard check failed")
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"storyboard error: {exc}")
        # 4) sampled mobile frames from actual MP4
        duration = float(scene["duration"])
        takeaway_start = float(scene["takeaway"]["start"])
        question_start = float(scene["question"]["start"])
        sample_times = {
            "hook": 1.9,
            "early": round(1.4 + (takeaway_start - 1.4) * 0.30, 2),
            "mid": round(1.4 + (takeaway_start - 1.4) * 0.62, 2),
            "takeaway": round(takeaway_start + 0.9, 2),
            "final": round(duration - 0.5, 2),
        }
        hold_a = round(question_start + 1.0, 2)
        hold_b = round(duration - 0.15, 2)
        frames_dir = validation_frames_root / vid
        mobile = {}
        for label, ts in sample_times.items():
            frame_path = frames_dir / f"{label}_{ts:05.2f}.png"
            try:
                info = extract_frame(video_path, ts, frame_path, width=390, height=693)
                info["path"] = _relative(Path(info["path"]), root)
                info["time"] = ts
                mobile[label] = info
                if info["width"] != 390 or info["height"] != 693 or not info["nonblank"]:
                    vrep["errors"].append(f"mobile sample {label} invalid/blank")
            except Exception as exc:  # noqa: BLE001
                vrep["errors"].append(f"mobile sample {label} failed: {exc}")
        hold_a_path = frames_dir / f"hold_a_{hold_a:05.2f}.png"
        hold_b_path = frames_dir / f"hold_b_{hold_b:05.2f}.png"
        try:
            extract_frame(video_path, hold_a, hold_a_path, width=390, height=693)
            extract_frame(video_path, hold_b, hold_b_path, width=390, height=693)
            hold_diff = mean_abs_diff(hold_a_path, hold_b_path)
        except Exception as exc:  # noqa: BLE001
            hold_diff = None
            vrep["errors"].append(f"final hold extraction failed: {exc}")
        # mobile paths were stored relative to repo root; resolve under root
        frame_paths = {k: (root / v["path"]) for k, v in mobile.items() if v.get("path")}
        diffs = {}
        try:
            if "hook" in frame_paths and "final" in frame_paths:
                diffs["hook_to_final"] = mean_abs_diff(frame_paths["hook"], frame_paths["final"])
            if "early" in frame_paths and "mid" in frame_paths:
                diffs["early_to_mid"] = mean_abs_diff(frame_paths["early"], frame_paths["mid"])
            if "mid" in frame_paths and "takeaway" in frame_paths:
                diffs["mid_to_takeaway"] = mean_abs_diff(frame_paths["mid"], frame_paths["takeaway"])
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"frame diff failed: {exc}")
        vrep["mobile_samples"] = mobile
        vrep["frame_diffs"] = diffs
        vrep["final_hold_diff"] = hold_diff
        if hold_diff is not None and hold_diff > 2.0:
            vrep["errors"].append(f"final hold not stable (mean abs diff {hold_diff})")
        if not diffs or max(diffs.values() or [0]) < 0.8:
            vrep["errors"].append("sampled frames show no meaningful animation difference")
        if "early_to_mid" in diffs and diffs["early_to_mid"] < 0.15:
            vrep["warnings"].append("early-to-mid sampled frame difference is small (intentional reading dwell possible)")
        # build mobile contact sheet per video
        try:
            items = []
            for label in ("hook", "early", "mid", "takeaway", "final"):
                info = mobile.get(label)
                if info:
                    items.append((f"{vid} {label}", f"t = {info['time']:.2f}s", root / info["path"]))
            if items:
                sheet_html = m9_storyboards._sheet_html(
                    f"{vid} - {scene['title']} - mobile sampled frames",
                    "Actual MP4 frames extracted at 390px review width across hook, reveal, takeaway and final hold.",
                    items, columns=5, thumb_width=390,
                )
                html_path = frames_dir / f"{vid}_mobile_sheet.html"
                html_path.write_text(sheet_html, encoding="utf-8")
                png_path = frames_dir / f"{vid}_mobile_sheet.png"
                m9_storyboards._render_sheet(sheet_html, png_path, width=2160)
                vrep["mobile_sheet"] = _relative(png_path, root)
                mobile_frames_for_overview.append((f"{vid} · {scene['title']}", "final hold", frame_paths.get("final")))
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"mobile contact sheet failed: {exc}")
        # 5) layout/DOM/copy checks with fresh payload and browser
        try:
            frames = [int(round(2.0 * 30)), int(round(sample_times["mid"] * 30)), int(round((takeaway_start + 0.9) * 30)), int(round((duration - 0.2) * 30))]
            browser_checks = m9_engine.inspect_scene_with_browser(scene, payload["stage"], frames, check_layout=True)
            layout_issues = []
            for fr, chk in (browser_checks.get("layout") or {}).items():
                if chk.get("issue_count"):
                    layout_issues.extend({"frame": fr, **issue} for issue in chk.get("issues", []))
            hook_frame = str(int(round(2.0 * 30)))
            final_frame = str(int(round((duration - 0.2) * 30)))
            hook_styles = browser_checks["frames"][hook_frame]["styles"]
            final_styles = browser_checks["frames"][final_frame]["styles"]
            hook_text = browser_checks["frames"][hook_frame]["text"]
            final_text = browser_checks["frames"][final_frame]["text"]
            hook_complete = all(hook_styles.get(k) and hook_styles[k]["opacity"] >= 0.99 for k in ("kicker", "headline", "subhead"))
            takeaway_complete = bool(final_styles.get("takeaway") and final_styles["takeaway"]["opacity"] >= 0.99)
            question_complete = bool(final_styles.get("question") and final_styles["question"]["opacity"] >= 0.99)
            guides = sum(int(chk.get("guides", 0)) for chk in (browser_checks.get("layout") or {}).values())
            network = [req for req in browser_checks.get("requests") or [] if req.startswith("http")]
            banned_found = [term for term in BANNED_PUBLIC if term in (hook_text + " " + final_text).lower()]
            style_check = {
                "layout_issue_count": len(layout_issues),
                "guides_in_dom": guides,
                "http_requests": network,
                "hook_complete_at_2s": hook_complete,
                "takeaway_visible_final": takeaway_complete,
                "question_visible_final": question_complete,
                "final_hold_seconds": round(duration - (question_start + 0.7), 2),
                "banned_terms_in_dom": banned_found,
                "hook_text_has_headline": scene["hook"]["headline"] in hook_text,
                "hook_text_has_subhead": scene["hook"]["subhead"][:35] in hook_text,
                "final_text_has_takeaway": scene["takeaway"]["text"][:35] in final_text,
                "final_text_has_question": scene["question"]["text"][:30] in final_text,
            }
            vrep["browser_checks"] = style_check
            if layout_issues:
                vrep["errors"].append(f"layout issues: {layout_issues[:3]}")
            if guides:
                vrep["errors"].append("guide overlay present in scene DOM")
            if network:
                vrep["errors"].append(f"network requests during scene render: {network[:3]}")
            if not hook_complete:
                vrep["errors"].append("hook not fully visible by 2.0s")
            if not (takeaway_complete and question_complete):
                vrep["errors"].append("takeaway/question not fully visible at final hold")
            if banned_found:
                vrep["errors"].append(f"banned public terms in DOM text: {banned_found}")
            if style_check["final_hold_seconds"] < 4.0:
                vrep["errors"].append("final hold under 4.0s")
            if not (style_check["hook_text_has_headline"] and style_check["hook_text_has_subhead"]):
                vrep["errors"].append("hook copy not visible in DOM")
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"browser layout/copy check failed: {exc}")
        # 6) source_data parity against saved file + independent bundle recomputation
        try:
            saved_path = out_dir / "source_data" / f"{vid}_source_data.json"
            saved = json.loads(saved_path.read_text(encoding="utf-8"))
            if json.dumps(saved, sort_keys=True) != json.dumps(payload["source_data"], sort_keys=True):
                vrep["errors"].append("saved source_data differs from fresh current-bundle evidence")
            parity = parity_check(vid, payload, bundle)
            vrep["parity"] = parity
            if not parity["ok"]:
                vrep["errors"].extend(parity["errors"])
        except Exception as exc:  # noqa: BLE001
            vrep["errors"].append(f"parity check failed: {exc}")
        vrep["passed"] = not vrep["errors"]
        if not vrep["passed"]:
            report["errors"].extend(f"{vid}: {e}" for e in vrep["errors"])
        for warning in vrep.get("warnings") or []:
            report["warnings"].append(f"{vid}: {warning}")
        report["videos"][vid] = vrep
    # 7) actual playback in Chrome
    if run_playback:
        playback = playback_check(out_dir / "gallery.html", [s["id"] for s in m9_evidence.VIDEO_SPECS])
        report["checks"]["playback"] = playback
        if not playback.get("ok"):
            report["errors"].append("actual browser playback failed")
            for vid, info in (playback.get("videos") or {}).items():
                if vid in report["videos"] and not info.get("ok"):
                    report["videos"][vid]["errors"].append(f"playback failed: {info.get('error')}")
                    report["videos"][vid]["passed"] = False
    # 8) overview mobile sheet
    try:
        if mobile_frames_for_overview:
            items = [(label, note, path) for label, note, path in mobile_frames_for_overview if path and Path(path).exists()]
            if items:
                overview_html = m9_storyboards._sheet_html(
                    "M9.3 final mobile review - six prototypes",
                    "Actual final-hold frames from all six MP4 deliverables at 390px review width.",
                    items, columns=3, thumb_width=390,
                )
                overview_path = validation_frames_root / "overview_final_mobile.png"
                m9_storyboards._render_sheet(overview_html, overview_path, width=1400)
                report["checks"]["overview_mobile_sheet"] = _relative(overview_path, root)
    except Exception as exc:  # noqa: BLE001
        report["warnings"].append(f"overview mobile sheet failed: {exc}")
    # 9) metadata/performance summary
    report["performance"] = {
        "export": metadata.get("performance") or {},
        "validation_wall_seconds": round(time.time() - started, 3),
        "output_dir_bytes": sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file()),
        "mp4_count": sum(1 for p in out_dir.rglob("*.mp4") if p.is_file()),
        "mp4_total_bytes": sum(p.stat().st_size for p in out_dir.rglob("*.mp4") if p.is_file()),
    }
    report["checks"]["video_count"] = len(report["videos"])
    report["checks"]["passed_count"] = sum(1 for v in report["videos"].values() if v.get("passed"))
    report["checks"]["failed_count"] = sum(1 for v in report["videos"].values() if not v.get("passed"))
    report["ok"] = not report["errors"] and report["checks"]["passed_count"] == 6 and report["checks"]["video_count"] == 6
    report["summary"] = {
        "ok": report["ok"],
        "videos_passed": report["checks"]["passed_count"],
        "videos_failed": report["checks"]["failed_count"],
        "errors": len(report["errors"]),
        "warnings": len(report["warnings"]),
        "playback_ok": bool((report["checks"].get("playback") or {}).get("ok")),
        "gallery_ok": not any("gallery" in e for e in report["errors"]),
    }
    # remove raw ffprobe stream dict from report? keep specs/probe compact is fine
    (out_dir / "validation_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
