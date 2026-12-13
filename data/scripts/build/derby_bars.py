"""Derby BARS reel — 1 stat per screen, 1080x1920. Full plan 25 screens."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
DATA = os.path.join(ROOT, "data")
BG = (11, 18, 32); ACCENT = (255, 107, 26)
PAO = (52, 211, 153); OSFP = (250, 204, 21)
GREY = (51, 65, 85); WHITE = (245, 247, 250); SUB = (148, 163, 184)

def font(size):
    p = "C:/Windows/Fonts/arialbd.ttf"
    try:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    except Exception:
        pass
    return ImageFont.load_default()

F_LABEL = font(44); F_NUM = font(96); F_TEAM = font(40); F_SMALL = font(28); F_TINY = font(24)

BASE_Y = 1400; MAX_H = 900; BAR_W = 300
PAO_X = 140; OSFP_X = 640

def screen(path, label, sub, pao_val, osfp_val, pao_txt, osfp_txt, winner, badge=None):
    img = Image.new("RGB", (1080, 1920), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1080, 14], fill=ACCENT)
    d.rectangle([0, 1920-14, 1080, 1920], fill=ACCENT)
    d.text((60, 150), label, font=F_LABEL, fill=WHITE)
    if sub:
        d.text((60, 215), sub, font=F_SMALL, fill=SUB)
    d.line([(60, 300), (1020, 300)], fill=(30, 41, 59), width=2)
    d.line([(60, BASE_Y), (1020, BASE_Y)], fill=(100, 116, 139), width=4)
    mx = max(pao_val, osfp_val)
    for x, val, txt, team, col in [
        (PAO_X, pao_val, pao_txt, "PAO", PAO if winner == "pao" else GREY),
        (OSFP_X, osfp_val, osfp_txt, "OSFP", OSFP if winner == "osfp" else GREY),
    ]:
        h = int(val / mx * MAX_H) if mx > 0 else 0
        top = BASE_Y - h
        d.rounded_rectangle([x, top, x + BAR_W, BASE_Y], radius=18, fill=col)
        ink = (11, 18, 32) if col != GREY else WHITE
        d.text((x + 30, top + 30), txt, font=F_NUM, fill=ink)
        d.text((x + 60, BASE_Y + 40), team, font=F_TEAM, fill=SUB)
    if badge:
        d.text((60, 1520 + 60), badge, font=F_SMALL, fill=ACCENT)
    d.text((60, 1920-160), "Source: catchandstats.com - 15GP", font=F_TINY, fill=SUB)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)

def cover(path):
    img = Image.new("RGB", (1080, 1920), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1080, 14], fill=ACCENT)
    d.rectangle([0, 1920-14, 1080, 1920], fill=ACCENT)
    d.text((60, 500), "DERBY BARS", font=font(110), fill=WHITE)
    d.text((60, 640), "PAO vs OSFP", font=font(64), fill=SUB)
    d.text((60, 740), "15 games - 23 stats", font=font(44), fill=SUB)
    d.text((60, 840), "1 stat per screen", font=font(44), fill=ACCENT)
    d.rounded_rectangle([60, 1000, 520, 1180], radius=20, fill=PAO)
    d.text((110, 1050), "PAO 11-4", font=font(48), fill=(11, 18, 32))
    d.rounded_rectangle([560, 1000, 1020, 1180], radius=20, fill=OSFP)
    d.text((600, 1050), "OSFP 12-3", font=font(48), fill=(11, 18, 32))
    d.text((60, 1920-160), "Source: catchandstats.com - 15GP", font=F_TINY, fill=SUB)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)

def end(path):
    img = Image.new("RGB", (1080, 1920), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1080, 14], fill=ACCENT)
    d.rectangle([0, 1920-14, 1080, 1920], fill=ACCENT)
    d.text((60, 600), "FULL TABLE", font=font(90), fill=WHITE)
    d.text((60, 720), "catchandstats.com", font=font(54), fill=ACCENT)
    d.text((60, 810), "link in bio", font=font(44), fill=SUB)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)

STATS = [
    ("WIN RATE", "11-4   vs   12-3", 73.3, 80.0, "73.3", "80.0", "osfp", "%"),
    ("POINTS", "per game", 85.7, 90.9, "85.7", "90.9", "osfp", None),
    ("POINTS ALLOWED", "per game - lower wins", 78.3, 81.3, "78.3", "81.3", "pao", "LESS IS BETTER"),
    ("MARGIN", "points per game", 7.5, 9.6, "+7.5", "+9.6", "osfp", None),
    ("REBOUNDS", "per game", 33.1, 32.6, "33.1", "32.6", "pao", None),
    ("OFF. REBOUNDS", "per game", 9.4, 10.4, "9.4", "10.4", "osfp", None),
    ("ASSISTS", "per game", 18.3, 21.0, "18.3", "21.0", "osfp", None),
    ("STEALS", "per game", 6.8, 7.5, "6.8", "7.5", "osfp", None),
    ("TURNOVERS", "per game - lower wins", 12.7, 11.9, "12.7", "11.9", "osfp", "LESS IS BETTER"),
    ("BLOCKS", "per game", 3.3, 2.5, "3.3", "2.5", "pao", None),
    ("FIELD GOAL %", "all shots", 47.5, 50.2, "47.5", "50.2", "osfp", "%"),
    ("2-POINT %", "inside the arc", 56.3, 60.6, "56.3", "60.6", "osfp", "%"),
    ("3-POINT %", "beyond the arc", 35.7, 34.6, "35.7", "34.6", "pao", "%"),
    ("FREE THROW %", "almost even", 74.4, 75.4, "74.4", "75.4", None, "TOO CLOSE TO CALL"),
    ("TRUE SHOOTING %", "all-in scoring", 59.2, 60.4, "59.2", "60.4", "osfp", "%"),
    ("EFFECTIVE FG %", "FG adjusted for threes", 55.2, 57.0, "55.2", "57.0", "osfp", "%"),
    ("TURNOVER RATE", "lower wins", 16.7, 15.6, "16.7", "15.6", "osfp", "LESS IS BETTER"),
    ("OFF. REB %", "share of own misses", 31.3, 33.7, "31.3", "33.7", "osfp", "%"),
    ("FT RATE", "FTA / FGA", 36.3, 30.5, "36.3", "30.5", "pao", "%"),
    ("3-POINT RATE", "3PA / FGA", 42.8, 40.1, "42.8", "40.1", "pao", "%"),
    ("POINTS / POSSESSION", "per 100: 113 vs 119", 1.132, 1.185, "1.132", "1.185", "osfp", None),
    ("PACE", "possessions - almost even", 75.2, 74.8, "75.2", "74.8", None, "TOO CLOSE TO CALL"),
    ("ASSIST / TURNOVER", "ball control", 1.45, 1.76, "1.45", "1.76", "osfp", None),
]

if __name__ == "__main__":
    C = os.path.join(DATA, "videos", "assets", "cards", "derby_bars")
    cover(os.path.join(C, "s01_cover.png"))
    paths, durs = [os.path.join(C, "s01_cover.png")], [1.6]
    for i, (label, sub, pv, ov, pt, ot, w, badge) in enumerate(STATS, start=2):
        p = os.path.join(C, f"s{i:02d}_{label.lower().replace(' ', '_').replace('/', '_').replace('.', '')}.png")
        txt_p = pt + ("%" if badge == "%" else "")
        txt_o = ot + ("%" if badge == "%" else "")
        screen(p, label, sub, pv, ov, txt_p, txt_o, w, None if badge == "%" else badge)
        paths.append(p); durs.append(1.5)
    ep = os.path.join(C, "s25_end.png")
    end(ep); paths.append(ep); durs.append(2.2)
    lst = os.path.join(C, "_list.txt")
    with open(lst, "w") as f:
        for c, d_ in zip(paths, durs):
            f.write(f"file '{c}'\nduration {d_}\n")
        f.write(f"file '{paths[-1]}'\n")
    out = os.path.join(DATA, "videos", "reels", "derby_bars_9x16.mp4")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", "format=yuv420p", "-r", "30", out], check=True)
    os.remove(lst)
    print("DONE", out, f"{1.6 + 23*1.5 + 2.2:.1f}s target")
