"""QA for the Round 15 player reels.

Checks container/codec specs, absence of audio, caption/source lines, and the
key factual claims in each fact-check CSV.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "players"
MANIFEST = DATA / "r15_reels_manifest.json"

failures = []
checks = 0


def check(ok, label):
    global checks
    checks += 1
    if ok:
        print(f"PASS  {label}")
    else:
        print(f"FAIL  {label}")
        failures.append(label)


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
check(manifest["meta"]["through_round"] == 15, "snapshot is through Round 15")
check(manifest["meta"]["games_played"] == 150, "150 games played")
check(manifest["meta"]["count"] == 250, "250 qualified players")

expected = {
    "scoring": (28, 20),
    "usage": (26, 15),
    "playmaking": (26, 15),
    "threes": (26, 15),
    "defense": (30, 60),
}

for video in manifest["videos"]:
    key = video["key"]
    path = Path(video["file"])
    caption = Path(video["caption"])
    csv_path = Path(video["fact_check"])
    check(path.exists() and path.stat().st_size > 1_000_000, f"{key}: MP4 exists and >1 MB")
    info = probe(path)
    streams = info["streams"]
    video_streams = [s for s in streams if s.get("codec_type") == "video"] if all("codec_type" in s for s in streams) else streams
    vs = video_streams[0]
    check(vs["codec_name"] == "h264", f"{key}: H.264")
    check(vs["width"] == 1080 and vs["height"] == 1920, f"{key}: 1080x1920")
    check(vs["r_frame_rate"] == "30/1", f"{key}: 30 fps")
    check(vs["pix_fmt"] == "yuv420p", f"{key}: yuv420p")
    check(all(s.get("codec_type") != "audio" for s in streams), f"{key}: no audio")
    expected_duration, expected_rows = expected[key]
    check(abs(float(info["format"]["duration"]) - expected_duration) < 0.1,
          f"{key}: {expected_duration}s duration")
    rc = rows(csv_path)
    check(len(rc) == expected_rows, f"{key}: {expected_rows} fact-check rows")
    text = caption.read_text(encoding="utf-8")
    check("through Round 15" in text, f"{key}: caption says through Round 15")
    check("source: Catch & Stats" in text, f"{key}: caption credits Catch & Stats")

r1 = rows(DATA / "r15_reel1_fact_check.csv")
hifi = next(r for r in r1 if r["player"] == "Nadir Hifi")
vezenkov = next(r for r in r1 if r["player"] == "Sasha Vezenkov")
mills = next(r for r in r1 if r["player"] == "Patty Mills")
check(hifi["ppg"] == "20.3" and hifi["ts_pct"] == "53.5" and hifi["ts_rank"] == "20", "r1: Hifi 20.3 PPG / 53.5 TS / 20th")
check(vezenkov["ts_rank"] == "1", "r1: Vezenkov TS #1")
check(mills["ts_rank"] == "2", "r1: Mills TS #2")

r2 = rows(DATA / "r15_reel2_fact_check.csv")
hifi2 = next(r for r in r2 if r["player"] == "Nadir Hifi")
nunn = next(r for r in r2 if r["player"] == "Kendrick Nunn")
maledon = next(r for r in r2 if r["player"] == "Theo Maledon")
check(hifi2["usage_pct"] == "38.4" and hifi2["ts_rank"] == "14", "r2: Hifi 38.4% usage / 14th TS")
check(nunn["ts_rank"] == "1", "r2: Nunn TS #1")
check(maledon["ts_rank"] == "2", "r2: Maledon TS #2")

r3 = rows(DATA / "r15_reel3_fact_check.csv")
shorts = next(r for r in r3 if r["player"] == "TJ Shorts")
okobo = next(r for r in r3 if r["player"] == "Elie Okobo")
check(shorts["ast"] == "5.93" and shorts["ast_to_rank"] == "4", "r3: Shorts 5.93 AST / AST-TO #4")
check(okobo["ast_to_rank"] == "1", "r3: Okobo AST-TO #1")

r4 = rows(DATA / "r15_reel4_fact_check.csv")
etienne = next(r for r in r4 if r["player"] == "Tyson Etienne")
walker = next(r for r in r4 if r["player"] == "Lonnie Walker IV")
check(etienne["three_pa"] == "8.67" and etienne["tpp_rank"] == "10", "r4: Etienne 8.67 3PA / 10th 3P%")
check(walker["tpp_rank"] == "1", "r4: Walker IV 3P% #1")

r5 = rows(DATA / "r15_reel5_fact_check.csv")
stocks = [r for r in r5 if r["metric"] == "stocks"]
check([r["player"] for r in stocks[:3]] == ["Christian Koloko", "Aliou Diarra", "Dan Oturu"], "r5: stocks top 3")
check(stocks[0]["value"] == "2.62" and stocks[0]["gp"] == "8", "r5: Koloko 2.62 stocks / 8 GP")

print(f"\n{checks - len(failures)}/{checks} checks passed")
if failures:
    print("FAILURES:")
    for f in failures:
        print(" -", f)
    sys.exit(1)
