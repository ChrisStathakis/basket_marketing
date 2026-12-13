"""QA every deliverable: image dimensions, video specs, audio streams, counts.
Writes a manifest and a QA report into data/reports/production_reports/.
"""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
REP = DATA / "reports" / "production_reports"
REP.mkdir(parents=True, exist_ok=True)
SHEETS = REP / "contact_sheets"
SHEETS.mkdir(parents=True, exist_ok=True)

IMAGE_DIRS = [
    DATA / "images",
    DATA / "carousels",
]
VIDEO_DIRS = [
    DATA / "videos" / "reels",
    DATA / "videos" / "shorts",
]

images = []
for base in IMAGE_DIRS:
    for p in sorted(base.rglob("*.png")):
        with Image.open(p) as im:
            images.append({
                "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "width": im.width,
                "height": im.height,
                "mode": im.mode,
                "bytes": p.stat().st_size,
            })

videos = []
for base in VIDEO_DIRS:
    for p in sorted(base.glob("*.mp4")):
        if "_original" in p.stem:
            continue
        probe = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt",
            "-of", "json", str(p)
        ], capture_output=True, text=True)
        info = json.loads(probe.stdout or "{}")
        streams = info.get("streams", [])
        v = next((s for s in streams if s.get("codec_type") == "video"), {})
        a = [s for s in streams if s.get("codec_type") == "audio"]
        videos.append({
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "width": v.get("width"),
            "height": v.get("height"),
            "fps": v.get("r_frame_rate"),
            "pix_fmt": v.get("pix_fmt"),
            "codec": v.get("codec_name"),
            "duration": float(info.get("format", {}).get("duration", 0)),
            "audio_streams": len(a),
            "bytes": p.stat().st_size,
        })

# Contact sheets for reels.
for p in sorted((DATA / "videos" / "reels").glob("*.mp4")):
    out = SHEETS / f"{p.stem}_contact.png"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(p), "-vf", "fps=1/5,scale=270:480,tile=3x2",
        "-frames:v", "1", str(out)
    ], check=False)

manifest = {
    "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "season": "2026-2027",
    "games": 14,
    "source": "https://www.catchandstats.com/team-advanced-stats",
    "images": images,
    "videos": videos,
}
(REP / "delivery_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

errors = []
for im in images:
    if (im["width"], im["height"]) not in [(1080, 1350)]:
        errors.append(f"unexpected image size: {im['path']} {im['width']}x{im['height']}")
for v in videos:
    if (v["width"], v["height"]) != (1080, 1920):
        errors.append(f"unexpected video size: {v['path']} {v['width']}x{v['height']}")
    if v["pix_fmt"] != "yuv420p":
        errors.append(f"unexpected pixel format: {v['path']} {v['pix_fmt']}")
    if v["audio_streams"] != 0:
        errors.append(f"audio stream present: {v['path']}")

lines = [
    "# QA report — CATCH & STATS Team Advanced drop",
    "",
    f"Generated: {manifest['generated_at']}",
    f"Images checked: **{len(images)}**  ",
    f"Videos checked: **{len(videos)}**  ",
    f"Blocking issues: **{len(errors)}**",
    "",
    "## Images",
    "",
    "| File | Size | Mode | KB |",
    "|---|---:|---|---:|",
]
for im in images:
    lines.append(f"| `{im['path']}` | {im['width']}×{im['height']} | {im['mode']} | {im['bytes']//1024} |")
lines += [
    "",
    "## Videos",
    "",
    "| File | Size | FPS | Pix fmt | Duration | Audio streams | MB |",
    "|---|---:|---:|---|---:|---:|---:|",
]
for v in videos:
    lines.append(f"| `{v['path']}` | {v['width']}×{v['height']} | {v['fps']} | {v['pix_fmt']} | {v['duration']:.2f}s | {v['audio_streams']} | {v['bytes']/1048576:.1f} |")
lines += ["", "## Issues", ""]
lines += [f"- {e}" for e in errors] if errors else ["- None."]
lines += [
    "",
    "## Contact sheets",
    "",
    "- `data/reports/production_reports/contact_sheets/` — 3×2 frames per reel at 5s intervals.",
    "",
]
(REP / "qa_report.md").write_text("\n".join(lines), encoding="utf-8")
print(f"images={len(images)} videos={len(videos)} issues={len(errors)}")
for e in errors:
    print("ISSUE", e)
