"""Build 3 more derby reels: tape, bench, FT targets. 1080x1920 cards + ffmpeg concat."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
DATA = os.path.join(ROOT, "data")
BG = (11, 18, 32); PANEL = (21, 30, 50); ACCENT = (255, 107, 26)
GREEN = (52, 211, 153); WHITE = (245, 247, 250); GRAY = (148, 163, 184); GOLD = (250, 204, 21)

def font(size, bold=True):
    for p in ["C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"]:
        try:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()

def card(beats_id, idx, kicker, title, sub, rows, left="PAO", right="OSFP", lc=GREEN, rc=GOLD):
    img = Image.new("RGB", (1080, 1920), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1080, 14], fill=ACCENT)
    d.rectangle([0, 1920-14, 1080, 1920], fill=ACCENT)
    d.text((60, 120), kicker, font=font(30), fill=ACCENT)
    d.text((60, 170), title, font=font(68), fill=WHITE)
    d.text((60, 280), sub, font=font(30), fill=GRAY)
    y = 480
    d.text((60, y), left, font=font(26), fill=lc)
    d.text((830, y), right, font=font(26), fill=rc)
    y += 50
    for label, a, b, w in rows:
        d.rounded_rectangle([50, y, 1030, y+170], radius=20, fill=PANEL)
        d.text((75, y+15), label, font=font(22), fill=GRAY)
        d.text((75, y+60), str(a), font=font(56), fill=lc if w == "left" else WHITE)
        d.text((620, y+60), str(b), font=font(56), fill=rc if w == "right" else WHITE)
        y += 195
    d.text((60, 1920-160), "Source: catchandstats.com | 15GP", font=font(22), fill=GRAY)
    d.text((60, 1920-120), "CATCH & STATS", font=font(30), fill=WHITE)
    p = os.path.join(DATA, "videos", "assets", "cards", beats_id, f"beat_{idx}.png")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.save(p)
    return p

def build_mp4(beats_id, cards, durs, out):
    # inputs with per-card durations via concat demuxer (same size/codec)
    import tempfile
    lst = os.path.join(DATA, "videos", "assets", "cards", beats_id, "_list.txt")
    with open(lst, "w") as f:
        for c, d_ in zip(cards, durs):
            f.write(f"file '{c}'\nduration {d_}\n")
        f.write(f"file '{cards[-1]}'\n")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", "format=yuv420p", "-r", "30", out], check=True)
    os.remove(lst)
    print("wrote", os.path.relpath(out, ROOT))

W = {"pao": "left", "osfp": "right", None: "none"}

# REEL 2 — TALE OF THE TAPE (6 beats x 3.5s = 21s)
tape = [
    ("01 / 06", "DERBY TAPE", "11-4 vs 12-3 after 15", [("RECORD", "11-4", "12-3", "right")]),
    ("02 / 06", "SCORE", "Points and margin", [("POINTS / GAME", "85.7", "90.9", "right"), ("MARGIN", "+7.5", "+9.6", "right")]),
    ("03 / 06", "SHOOTING", "Where the gap is", [("FIELD GOALS", "47.5%", "50.2%", "right"), ("2-POINTERS", "56.3%", "60.6%", "right"), ("3-POINTERS", "35.7%", "34.6%", "left")]),
    ("04 / 06", "EFFICIENCY", "True shooting matters", [("TRUE SHOOTING", "59.2%", "60.4%", "right"), ("eFG%", "55.2%", "57.0%", "right")]),
    ("05 / 06", "STYLE", "Different paths", [("3-PT RATE", "42.8%", "40.1%", "left"), ("FT RATE", "36.3%", "30.5%", "left")]),
    ("06 / 06", "BALL", "Passing + glass", [("ASSISTS", "18.3", "21.0", "right"), ("ASSIST / TO", "1.45", "1.76", "right"), ("OREB%", "31.3%", "33.7%", "right")]),
]
cards = [card("derby_tape", i+1, k, t, s, r) for i, (k, t, s, r) in enumerate(tape)]
build_mp4("derby_tape", cards, [3.5]*6, os.path.join(DATA, "videos", "reels", "derby_tale_of_tape_9x16.mp4"))

# REEL 3 — BENCH SNIPERS (4 beats x 4s = 16s)
bench = [
    ("01 / 04", "BENCH SNIPERS", "PAO reserves shoot lights out", [("FWD GROUP TS%", "66.2%", "61.0%", "left")]),
    ("02 / 04", "ROGKAVOPOULOS", "11.6 min instant offense", [("TRUE SHOOTING", "87.3%", "—", "left"), ("3-POINT%", "66.7%", "—", "left")]),
    ("03 / 04", "WINGS", "Mantzoukas + Bonga", [("MANTZOUKAS TS%", "73.3%", "52.9 3P%", "left"), ("BONGA TS%", "65.6%", "45.5 3P%", "left")]),
    ("04 / 04", "CAVEAT", "Small minutes big numbers", [("MITOGLOU TS%", "61.9%", "21.5 USG%", "left")]),
]
cards = [card("derby_bench", i+1, k, t, s, r) for i, (k, t, s, r) in enumerate(bench)]
build_mp4("derby_bench", cards, [4.0]*4, os.path.join(DATA, "videos", "reels", "derby_bench_snipers_9x16.mp4"))

# REEL 4 — FT TARGETS (4 beats x 4s = 16s)
ft = [
    ("01 / 04", "HACK-A-BIG", "Team FT% is even", [("TEAM FT%", "74.4%", "75.4%", "none")]),
    ("02 / 04", "TOP TARGETS", "Foul these guys", [("FALL", "30.8%", "—", "left"), ("NDIAYE", "—", "48.6%", "right")]),
    ("03 / 04", "NEXT IN LINE", "Shaky second line", [("YABUSELE", "63.6%", "—", "left"), ("WARD", "—", "61.3%", "right")]),
    ("04 / 04", "SAFE HANDS", "Don't foul them", [("LESSORT", "66.7%", "—", "left"), ("MILUTINOV", "—", "82.3%", "right")]),
]
cards = [card("derby_ft", i+1, k, t, s, r) for i, (k, t, s, r) in enumerate(ft)]
build_mp4("derby_ft", cards, [4.0]*4, os.path.join(DATA, "videos", "reels", "derby_ft_targets_9x16.mp4"))

print("DONE reels")
