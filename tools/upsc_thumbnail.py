#!/usr/bin/env python3
"""
Make the daily thumbnail for a UPSC Current Affairs edition (original artwork, 1600x900 PNG).

    python3 tools/upsc_thumbnail.py 2026-12-10 "GS2|Polity|Delimitation ratification" "GS3|Economy|Sagarmala 2.0" ...

Each topic is "PAPER|Subject|Short headline" (keep the headline under about 34 characters; up to 6 topics).
Writes static/img/illustrations/upsc-current-affairs-<d>-<month>-<yyyy>.png and prints the front-matter lines.
Needs Pillow (pip install pillow) and the DejaVu Sans font (fonts-dejavu-core on Debian/Ubuntu).
"""
import os, sys
from datetime import date

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1600, 900
INK, BRAND, PAPER, CREAM = "#1f2937", "#a21caf", "#fffdf7", "#f5efe0"
PAPER_COLORS = {"GS1": "#b45309", "GS2": "#1d4ed8", "GS3": "#047857", "GS4": "#7c3aed",
                "Essay": "#be123c", "Report": "#0e7490", "Prelims": "#0e7490"}
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"]


def font(bold, size):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        if os.path.isfile(os.path.join(d, name)):
            return ImageFont.truetype(os.path.join(d, name), size)
    return ImageFont.load_default(size)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    d = date.fromisoformat(sys.argv[1])
    topics = [t.split("|", 2) for t in sys.argv[2:8]]
    label = f"{d.day} {d.strftime('%B %Y')}"
    slug = f"upsc-current-affairs-{d.day}-{d.strftime('%B').lower()}-{d.year}"

    im = Image.new("RGB", (W, H), CREAM)
    dr = ImageDraw.Draw(im)
    # desk shadow and notebook
    dr.rounded_rectangle((70, 70, W - 70, H - 50), 26, fill="#e2d8c3")
    dr.rounded_rectangle((60, 55, W - 80, H - 65), 26, fill=PAPER, outline="#d6cbb3", width=3)
    # ruled lines and margin
    for y in range(235, H - 80, 52):
        dr.line((90, y, W - 110, y), fill="#dbe7f5", width=2)
    dr.line((250, 70, 250, H - 80), fill="#f3b4c4", width=3)
    # spiral rings
    for y in range(110, H - 100, 70):
        dr.ellipse((38, y, 82, y + 30), outline="#6b7280", width=5)
    # header band
    dr.rounded_rectangle((280, 85, 1000, 150), 14, fill=BRAND)
    dr.text((305, 96), "UPSC CURRENT AFFAIRS", font=font(True, 40), fill="white")
    dr.text((280, 162), label, font=font(True, 58), fill=INK)
    # topic tabs
    y = 262
    for paper, subject, head in topics:
        col = PAPER_COLORS.get(paper.strip(), "#334155")
        dr.rounded_rectangle((280, y, 470, y + 62), 12, fill=col)
        tw = dr.textlength(paper.strip(), font=font(True, 30))
        dr.text((375 - tw / 2, y + 13), paper.strip(), font=font(True, 30), fill="white")
        dr.text((495, y + 2), subject.strip(), font=font(True, 22), fill=col)
        dr.text((495, y + 27), head.strip(), font=font(False, 30), fill=INK)
        y += 84
    # pen
    dr.polygon([(1250, 760), (1480, 170), (1510, 182), (1282, 772)], fill="#334155")
    dr.polygon([(1250, 760), (1282, 772), (1255, 800)], fill="#fcd34d")
    dr.rectangle((1458, 210, 1478, 226), fill=BRAND)
    # sticky note
    dr.polygon([(1130, 120), (1390, 100), (1410, 330), (1150, 350)], fill="#fde68a")
    dr.text((1165, 150), "Prelims facts", font=font(True, 28), fill=INK)
    dr.text((1165, 195), "Mains angles", font=font(True, 28), fill=INK)
    dr.text((1165, 240), "Practice Qs", font=font(True, 28), fill=INK)
    dr.text((1165, 285), "Free PDF", font=font(True, 28), fill=BRAND)
    # footer
    dr.text((280, H - 116), "KhabarViews · daily notes for UPSC and state PSC aspirants",
            font=font(False, 26), fill="#4b5563")

    out = os.path.join(ROOT, "static", "img", "illustrations", slug + ".png")
    im.save(out, optimize=True)
    alt = (f'Illustration of an open ruled notebook headed "UPSC Current Affairs, {label}" with coloured '
           "tabs listing today's topics by GS paper: " + "; ".join(f"{p.strip()} {s.strip()}" for p, s, _ in topics)
           + ", beside a pen and a sticky note")
    print(f"image: /static/img/illustrations/{slug}.png\nimage_alt: {alt}\nimage_credit: Illustration: KhabarViews")


if __name__ == "__main__":
    main()
