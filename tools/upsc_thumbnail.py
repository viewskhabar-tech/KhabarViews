#!/usr/bin/env python3
"""
Make the daily thumbnail for a UPSC Current Affairs edition (a plain title card, 1600x900 PNG).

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
NAVY, BRAND = "#0f1b2d", "#c8102e"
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

    # A plain typographic cover: no drawn props, so it sits quietly beside the news photos.
    im = Image.new("RGB", (W, H), NAVY)
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, 18, H), fill=BRAND)
    dr.text((90, 72), "UPSC CURRENT AFFAIRS", font=font(True, 34), fill="#cbd5e1")
    dr.text((90, 122), label, font=font(True, 84), fill="white")
    dr.line((90, 252, W - 90, 252), fill="#475569", width=3)
    y, step = 278, min(96, 560 // max(1, len(topics)))
    for paper, subject, head in topics:
        dr.text((90, y + 14), paper.strip(), font=font(True, 34), fill="#fbbf24")
        size = 40
        while size > 24 and dr.textlength(head.strip(), font=font(False, size)) > W - 90 - 270:
            size -= 1
        dr.text((270, y + 10 + (40 - size) // 2), head.strip(), font=font(False, size), fill="white")
        dr.line((90, y + step - 8, W - 90, y + step - 8), fill="#263449", width=2)
        y += step
    dr.text((90, H - 58), "KhabarViews  |  Notes, practice questions and free PDF", font=font(False, 26), fill="#94a3b8")

    out = os.path.join(ROOT, "static", "img", "illustrations", slug + ".png")
    im.save(out, optimize=True)
    alt = (f'Title card reading "UPSC Current Affairs, {label}" with the day\'s topics by GS paper: '
           + "; ".join(f"{p.strip()} {h.strip()}" for p, _, h in topics))
    print(f"image: /static/img/illustrations/{slug}.png\nimage_alt: {alt}\nimage_credit: Graphic: KhabarViews")


if __name__ == "__main__":
    main()
