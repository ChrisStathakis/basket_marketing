"""Scan data/R14 + data/teams into the studio DB. Idempotent: run any time."""
import json
import shutil
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from library.models import Asset, Team, TextDoc

FFPROBE = shutil.which("ffprobe") or r"C:\Users\lirag\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffprobe.exe"

R14_SHORT = {"panathinaikos": "Panathinaikos", "valencia": "Valencia", "olympiacos": "Olympiacos"}
R14_NAME = {"panathinaikos": "Panathinaikos AKTOR Athens", "valencia": "Valencia Basket", "olympiacos": "Olympiacos Piraeus"}


def probe(path):
    info = {"w": None, "h": None, "dur": None}
    try:
        from PIL import Image
        with Image.open(path) as im:
            info["w"], info["h"] = im.size
    except Exception:
        pass
    if path.suffix.lower() in (".mp4", ".webm", ".mov"):
        try:
            out = subprocess.run(
                [FFPROBE, "-v", "error", "-show_entries", "stream=width,height,duration",
                 "-of", "csv=p=0", str(path)],
                capture_output=True, text=True, timeout=60).stdout.strip().splitlines()
            if out:
                parts = out[0].split(",")
                if len(parts) >= 2 and parts[0].isdigit():
                    info["w"], info["h"] = int(parts[0]), int(parts[1])
                for p in parts:
                    try:
                        info["dur"] = float(p)
                        break
                    except ValueError:
                        continue
        except Exception:
            pass
    return info


def kind_of(rel):
    low = rel.lower()
    if "/reels/" in low and low.endswith((".mp4", ".webm", ".mov")):
        return "reel"
    if low.endswith((".mp4", ".webm", ".mov")):
        return "reel"
    if "/screens/" in low or "screenshot" in low or "-hero" in low or "-full" in low:
        return "screen"
    if low.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return "post"
    return "other"


SHORT = {
 "valencia-basket": "Valencia", "olympiacos-piraeus": "Olympiacos",
 "panathinaikos-aktor-athens": "Panathinaikos", "dubai-basketball": "Dubai",
 "fenerbahce-tarfin-istanbul": "Fenerbahce", "crvena-zvezda-meridianbet-belgrade": "Crvena Zvezda",
 "fc-barcelona": "Barcelona", "zalgiris-kaunas": "Zalgiris", "real-madrid": "Real Madrid",
 "hapoel-ibi-tel-aviv": "Hapoel", "partizan-mozzart-bet-belgrade": "Partizan",
 "paris-basketball": "Paris", "besiktas-fuzul-istanbul": "Besiktas",
 "anadolu-efes-istanbul": "Efes", "virtus-bologna": "Virtus", "fc-bayern-munich": "Bayern",
 "ldlc-asvel-villeurbanne": "ASVEL", "armani-olimpia-milan": "Milano",
 "maccabi-rapyd-tel-aviv": "Maccabi", "kosner-baskonia-vitoria-gasteiz": "Baskonia",
}

LABELS = {
 "reel_team": "Reel 9:16",
 "post_team_4x5": "Feed 4:5",
 "post_team_1x1": "Grid 1:1",
 "01_feed_4x5": "Feed 4:5",
 "02_story_9x16": "Story 9:16",
 "04_og_1200x630": "OG image",
}

def label_of(path):
    stem = path.stem
    if stem in LABELS:
        return LABELS[stem]
    if stem.startswith("03_carousel_"):
        parts = stem.split("_")
        key = parts[3] if len(parts) > 3 else ""
        return f"Carousel {parts[2]}" + (f" · {key}" if key else "")
    if stem.startswith("01_feed_R14"):
        return "Feed 4:5"
    if stem.startswith("02_story_R14"):
        return "Story 9:16"
    if stem.startswith("04_og"):
        return "OG image"
    return stem.replace("_", " ").replace("-", " ")[:110]


class Command(BaseCommand):
    help = "Import data/R14 and data/teams into the studio DB"

    def handle(self, *args, **opts):
        root = Path(settings.ASSETS_ROOT)
        teams_meta = {}
        mj = root / "teams" / "teams_data.json"
        if mj.exists():
            for d in json.loads(mj.read_text(encoding="utf-8")):
                teams_meta[d["slug"]] = d
        n_teams = n_assets = n_docs = 0
        for base, source in (("teams", "teams"), ("R14", "R14")):
            basedir = root / base
            if not basedir.exists():
                continue
            for child in sorted(basedir.iterdir()):
                if not child.is_dir() or child.name.startswith(("_", ".")):
                    continue
                slug = child.name if source == "teams" else f"r14-{child.name}"
                if source == "teams":
                    m = teams_meta.get(child.name, {})
                    team, created = Team.objects.update_or_create(slug=slug, defaults={
                        "name": m.get("name", child.name), "short": SHORT.get(child.name, m.get("name", child.name)),
                        "source": "teams", "url": m.get("url", ""),
                        "record": m.get("record", ""), "players": str(m.get("players", "")),
                        "ptf": m.get("ptf", ""), "allowed": m.get("allowed", ""),
                        "differential": str(m.get("differential", "")),
                        "ortg": str((m.get("adv") or {}).get("ortg", "")),
                        "drtg": str((m.get("adv") or {}).get("drtg", "")),
                        "pace": str((m.get("adv") or {}).get("pace", "")),
                        "top": m.get("top", [])[:3],
                    })
                else:
                    team, created = Team.objects.update_or_create(slug=slug, defaults={
                        "name": R14_NAME.get(child.name, child.name),
                        "short": R14_SHORT.get(child.name, child.name),
                        "source": "R14",
                    })
                n_teams += created
                for f in sorted(child.rglob("*")):
                    if not f.is_file():
                        continue
                    rel = f.relative_to(root).as_posix()
                    if f.name in ("text.txt", "captions.md", "tags.txt"):
                        doc = {"text.txt": "text", "captions.md": "captions", "tags.txt": "tags"}[f.name]
                        try:
                            body = f.read_text(encoding="utf-8")
                        except Exception:
                            body = ""
                        _, dc = TextDoc.objects.update_or_create(
                            team=team, doc=doc, defaults={"body": body, "path": str(f)})
                        n_docs += dc
                        continue
                    kind = kind_of(rel)
                    info = probe(f)
                    _, ac = Asset.objects.update_or_create(relpath=rel, defaults={
                        "team": team, "kind": kind, "label": label_of(f),
                        "width": info["w"], "height": info["h"],
                        "size": f.stat().st_size, "duration": info["dur"],
                    })
                    n_assets += ac
        self.stdout.write(self.style.SUCCESS(
            f"done: +{n_teams} teams, +{n_assets} assets, +{n_docs} docs | "
            f"teams={Team.objects.count()} assets={Asset.objects.count()} docs={TextDoc.objects.count()}"))
