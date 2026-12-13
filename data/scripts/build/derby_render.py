"""Render derby assets with PIL + ffmpeg. Dark editorial, 1080x1350 statics/carousels, 1080x1920 reel cards."""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
DATA = os.path.join(ROOT, "data")

BG = (11, 18, 32)
PANEL = (21, 30, 50)
ACCENT = (255, 107, 26)
GREEN = (52, 211, 153)
WHITE = (245, 247, 250)
GRAY = (148, 163, 184)
GOLD = (250, 204, 21)

def font(size, bold=True):
    for p in [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        try:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()

F_H1 = font(64)
F_H2 = font(44)
F_BIG = font(72)
F_M = font(30)
F_S = font(26)
F_XS = font(22)

def base(w=1080, h=1350):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 14], fill=ACCENT)
    d.rectangle([0, h-14, w, h], fill=ACCENT)
    return img, d

def header(d, title, sub):
    d.text((60, 50), title, font=F_H1, fill=WHITE)
    d.text((60, 130), sub, font=F_M, fill=GRAY)

def footer(d, h, txt="Source: catchandstats.com  |  EuroLeague 2026-27, 15GP, 7 Dec 2026"):
    d.text((60, h-70), txt, font=F_XS, fill=GRAY)

def rows_card(path, title, sub, rows, note=None):
    """rows: list of (label, pao, osfp, winner: 'pao'|'osfp'|None)"""
    img, d = base()
    header(d, title, sub)
    y = 230
    d.text((60, y), "PAO", font=F_S, fill=GREEN)
    d.text((900, y), "OSFP", font=F_S, fill=GOLD)
    y += 45
    for label, a, b, w in rows:
        d.rounded_rectangle([50, y, 1030, y+118], radius=18, fill=PANEL)
        d.text((75, y+8), label, font=F_XS, fill=GRAY)
        ca = GREEN if w == "pao" else WHITE
        cb = GOLD if w == "osfp" else WHITE
        d.text((75, y+42), str(a), font=F_H2, fill=ca)
        d.text((700, y+42), str(b), font=F_H2, fill=cb)
        y += 130
    if note:
        d.text((60, 1350-120), note, font=F_XS, fill=GRAY)
    footer(d, 1350)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    print("wrote", os.path.relpath(path, ROOT), img.size)

TAPE_ROWS = [
    ("RECORD 15GP", "11-4", "12-3", "osfp"),
    ("POINTS / GAME", "85.7", "90.9", "osfp"),
    ("MARGIN", "+7.5", "+9.6", "osfp"),
    ("FIELD GOALS", "47.5%", "50.2%", "osfp"),
    ("2-POINTERS", "56.3%", "60.6%", "osfp"),
    ("3-POINTERS", "35.7%", "34.6%", "pao"),
    ("TRUE SHOOTING", "59.2%", "60.4%", "osfp"),
]

STYLE_ROWS = [
    ("3-PT RATE (share of FGA)", "42.8%", "40.1%", "pao"),
    ("FT RATE (FTA / FGA)", "36.3%", "30.5%", "pao"),
    ("ASSISTS / GAME", "18.3", "21.0", "osfp"),
    ("ASSIST / TURNOVER", "1.45", "1.76", "osfp"),
    ("OREB%", "31.3%", "33.7%", "osfp"),
    ("PACE", "75.2", "74.8", None),
    ("TURNOVERS / GAME", "12.7", "11.9", "osfp"),
]

EFF_ROWS = [
    ("NUNN vs VEZENKOV — PPG", "18.9", "19.8", "osfp"),
    ("USAGE%", "33.3%", "25.9%", None),
    ("TRUE SHOOTING", "67.8%", "70.5%", "osfp"),
    ("eFG%", "62.3%", "66.4%", "osfp"),
    ("PER", "20.0", "23.0", "osfp"),
    ("POINTS / SHOT (PPS)", "1.54", "1.62", "osfp"),
    ("3-POINT%", "40.4%", "40.3%", "pao"),
]

FT_ROWS = [
    ("FALL / NDIAYE", "30.8%", "48.6%", None),
    ("LESSORT / JONES", "66.7%", "77.8%", None),
    ("MANTZOUKAS / WARD", "66.7%", "61.3%", "pao"),
    ("YABUSELE / MILUTINOV", "63.6%", "82.3%", "osfp"),
    ("TEAM FT%", "74.4%", "75.4%", None),
]

BENCH_ROWS = [
    ("ROGKAVOPOULOS 11.6 MIN", "87.3 TS%", "66.7 3P%", None),
    ("MANTZOUKAS 15.3 MIN", "73.3 TS%", "52.9 3P%", None),
    ("BONGA 18.2 MIN", "65.6 TS%", "45.5 3P%", None),
    ("HERNANGOMEZ 16.0 MIN", "66.1 TS%", "38.1 3P%", None),
    ("FWD GROUP TS%", "66.2%", "61.0%", "pao"),
]

def slide(path, title, sub, rows, note=None):
    rows_card(path, title, sub, rows, note)

if __name__ == "__main__":
    D = DATA
    # main statics
    slide(f"{D}/images/comparisons/derby_tale_of_tape_15gp.png",
          "TALE OF THE TAPE", "Panathinaikos vs Olympiacos — 15GP", TAPE_ROWS,
          "Per-game team averages, game-team-list. Margin = PPG - Opp PPG.")
    slide(f"{D}/images/comparisons/derby_style_15gp.png",
          "STYLE CLASH", "How each team gets its points", STYLE_ROWS)
    slide(f"{D}/images/comparisons/derby_nunn_vezenkov_15gp.png",
          "NUNN vs VEZENKOV", "Same output. Different cost.", EFF_ROWS,
          "Usage% = share of plays used. PPS = points per shot.")
    slide(f"{D}/images/comparisons/derby_ft_targets_15gp.png",
          "SEND THEM TO THE LINE", "Which bigs you want shooting FTs", FT_ROWS,
          "Team FT% is even (74.4 vs 75.4). Individual targets differ.")
    # carousel A: tape 6 slides
    cA = f"{D}/carousels/matchups/pao_osfp_tape"
    slide(f"{cA}/01_cover.png", "DERBY TAPE", "PAO 11-4 vs OSFP 12-3 — 15GP",
          [("RECORD 15GP", "11-4", "12-3", "osfp"), ("MARGIN", "+7.5", "+9.6", "osfp")])
    slide(f"{cA}/02_score.png", "SCORE", "Points and margin",
          [("POINTS / GAME", "85.7", "90.9", "osfp"), ("OPP PPG", "78.3", "81.3", "pao"), ("MARGIN", "+7.5", "+9.6", "osfp")])
    slide(f"{cA}/03_shooting.png", "SHOOTING", "FG / 2P / 3P",
          [("FIELD GOALS", "47.5%", "50.2%", "osfp"), ("2-POINTERS", "56.3%", "60.6%", "osfp"), ("3-POINTERS", "35.7%", "34.6%", "pao")])
    slide(f"{cA}/04_efficiency.png", "EFFICIENCY", "TS / eFG / PPP",
          [("TRUE SHOOTING", "59.2%", "60.4%", "osfp"), ("eFG%", "55.2%", "57.0%", "osfp"), ("POINTS / POSS", "1.132", "1.185", "osfp")])
    slide(f"{cA}/05_style.png", "STYLE", "Where shots come from",
          [("3-PT RATE", "42.8%", "40.1%", "pao"), ("FT RATE", "36.3%", "30.5%", "pao"), ("PACE", "75.2", "74.8", None)])
    slide(f"{cA}/06_ball.png", "BALL MOVEMENT", "Passing and glass",
          [("ASSISTS", "18.3", "21.0", "osfp"), ("ASSIST / TO", "1.45", "1.76", "osfp"), ("OREB%", "31.3%", "33.7%", "osfp")])
    # carousel B: bench 4 slides
    cB = f"{D}/carousels/matchups/pao_bench_snipers"
    slide(f"{cB}/01_cover.png", "BENCH SNIPERS", "PAO reserves shoot the lights out",
          [("FWD GROUP TS%", "66.2%", "61.0%", "pao"), ("FWD GROUP eFG%", "63.0%", "59.0%", "pao")])
    slide(f"{cB}/02_rogk.png", "ROGKAVOPOULOS", "11.6 min — instant offense",
          [("TRUE SHOOTING", "87.3%", "—", "pao"), ("POINTS / SHOT", "1.90", "—", "pao"), ("3-POINT%", "66.7%", "—", "pao")])
    slide(f"{cB}/03_wing.png", "MANTZOUKAS + BONGA", "Efficient wings",
          [("MANTZOUKAS TS%", "73.3%", "52.9 3P%", None), ("BONGA TS%", "65.6%", "45.5 3P%", None)])
    slide(f"{cB}/04_caveat.png", "SMALL MINUTES", "Big numbers, small sample",
          [("MITOGLOU TS%", "61.9%", "21.5 USG%", None), ("NOTE", "per-game avg", "no GP shown", None)])
    # reel cards 1080x1920
    beats = [
        ("NUNN vs VEZENKOV", "33.3% vs 25.9% USAGE", [("USAGE%", "33.3%", "25.9%", None)]),
        ("EFFICIENCY", "Cleaner vs heavier", [("TRUE SHOOTING", "67.8%", "70.5%", "osfp"), ("eFG%", "62.3%", "66.4%", "osfp")]),
        ("OUTPUT", "19.8 vs 18.9", [("POINTS / GAME", "18.9", "19.8", "osfp"), ("PER", "20.0", "23.0", "osfp")]),
        ("SHOOTING", "Both hit threes", [("3-POINT%", "40.4%", "40.3%", "pao"), ("POINTS / SHOT", "1.54", "1.62", "osfp")]),
        ("PAYOFF", "Same output. Different cost.", [("USAGE GAP", "+7.4 pp", "Nunn", None), ("TS GAP", "+2.7 pp", "Vezenkov", None)]),
    ]
    cards = []
    for i, (t, s, rows) in enumerate(beats):
        img, d = base(1080, 1920)
        d.text((60, 120), f"0{i+1} / 05", font=F_M, fill=ACCENT)
        d.text((60, 170), t, font=font(72), fill=WHITE)
        d.text((60, 280), s, font=F_M, fill=GRAY)
        y = 480
        d.text((60, y), "NUNN", font=F_S, fill=GREEN)
        d.text((830, y), "VEZENKOV", font=F_S, fill=GOLD)
        y += 50
        for label, a, b, w in rows:
            d.rounded_rectangle([50, y, 1030, y+170], radius=20, fill=PANEL)
            d.text((75, y+15), label, font=F_XS, fill=GRAY)
            d.text((75, y+60), str(a), font=font(58), fill=GREEN if w == "pao" else WHITE)
            d.text((620, y+60), str(b), font=font(58), fill=GOLD if w == "osfp" else WHITE)
            y += 195
        d.text((60, 1920-160), "Source: catchandstats.com | 15GP", font=F_XS, fill=GRAY)
        d.text((60, 1920-120), "CATCH & STATS", font=F_M, fill=WHITE)
        p = f"{D}/videos/assets/cards/derby_nunn_vezenkov/beat_{i+1}.png"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        img.save(p)
        cards.append(p)
        print("wrote", os.path.relpath(p, ROOT))
    print("DONE render")
