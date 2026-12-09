#!/usr/bin/env python3
"""Pixel tags: 8-bit style skill badges drawn as real pixel squares.

Glyphs are 8x8 bitmaps taken from the Press Start 2P font (SIL OFL), so the
tags need no font and stay crisp at any zoom. Colours match the Space Bounty
palette. Run once after editing TAGS:
  python .github/scripts/tags.py --out assets/tags
"""
import argparse
import os

GLYPHS = {
    'A': [56, 108, 198, 198, 254, 198, 198, 0],
    'B': [252, 198, 198, 252, 198, 198, 252, 0],
    'C': [60, 102, 192, 192, 192, 102, 60, 0],
    'D': [248, 204, 198, 198, 198, 204, 248, 0],
    'E': [254, 192, 192, 252, 192, 192, 254, 0],
    'F': [254, 192, 192, 252, 192, 192, 192, 0],
    'G': [62, 96, 192, 206, 198, 102, 62, 0],
    'H': [198, 198, 198, 254, 198, 198, 198, 0],
    'I': [126, 24, 24, 24, 24, 24, 126, 0],
    'J': [6, 6, 6, 6, 6, 198, 124, 0],
    'K': [198, 204, 216, 240, 248, 220, 206, 0],
    'L': [96, 96, 96, 96, 96, 96, 126, 0],
    'M': [198, 238, 254, 214, 214, 198, 198, 0],
    'N': [198, 230, 246, 222, 206, 198, 198, 0],
    'O': [124, 198, 198, 198, 198, 198, 124, 0],
    'P': [252, 198, 198, 198, 252, 192, 192, 0],
    'Q': [124, 198, 198, 198, 222, 204, 122, 0],
    'R': [252, 198, 198, 206, 248, 220, 206, 0],
    'S': [124, 198, 192, 124, 6, 198, 124, 0],
    'T': [126, 24, 24, 24, 24, 24, 24, 0],
    'U': [198, 198, 198, 198, 198, 198, 124, 0],
    'V': [198, 198, 198, 238, 124, 56, 16, 0],
    'W': [214, 214, 214, 214, 254, 238, 68, 0],
    'X': [198, 198, 108, 56, 108, 198, 198, 0],
    'Y': [102, 102, 102, 60, 24, 24, 24, 0],
    'Z': [254, 14, 28, 56, 112, 224, 254, 0],
    '0': [56, 76, 198, 198, 198, 100, 56, 0],
    '1': [24, 56, 24, 24, 24, 24, 126, 0],
    '2': [124, 198, 14, 60, 120, 224, 254, 0],
    '3': [126, 12, 24, 60, 6, 198, 124, 0],
    '4': [28, 60, 108, 204, 254, 12, 12, 0],
    '5': [252, 192, 252, 6, 6, 198, 124, 0],
    '6': [60, 96, 192, 252, 198, 198, 124, 0],
    '7': [254, 198, 12, 24, 48, 48, 48, 0],
    '8': [120, 196, 228, 120, 158, 134, 124, 0],
    '9': [124, 198, 198, 126, 6, 12, 120, 0],
    '+': [0, 24, 24, 126, 24, 24, 0, 0],
    '#': [108, 254, 108, 108, 108, 254, 108, 0],
    '&': [112, 216, 216, 112, 218, 204, 126, 0],
    '/': [2, 4, 8, 16, 32, 64, 128, 0],
    '-': [0, 0, 0, 126, 0, 0, 0, 0],
    '.': [0, 0, 0, 0, 0, 48, 48, 0],
    ' ': [0, 0, 0, 0, 0, 0, 0, 0],
}

INK = "#1f1b16"
GROUPS = {
    "lang":    {"bg": "#e63946", "fg": "#ffffff"},
    "ai":      {"bg": "#e9c46a", "fg": INK},
    "backend": {"bg": "#2a9d8f", "fg": "#ffffff"},
    "front":   {"bg": "#f4a261", "fg": INK},
    "tools":   {"bg": "#f1e3c8", "fg": INK},
    "link":    {"bg": "#264653", "fg": "#f1e3c8"},
    "status":  {"bg": "#9ece6a", "fg": INK},
}

TAGS = [
    ("lang", "Python"), ("lang", "Java"), ("lang", "C"), ("lang", "C++"),
    ("lang", "Kotlin"), ("lang", "TypeScript"), ("lang", "JavaScript"),
    ("ai", "PyTorch"), ("ai", "RAG"), ("ai", "NLP"), ("ai", "Speech AI"), ("ai", "FAISS"),
    ("backend", "FastAPI"), ("backend", "Flask"), ("backend", "Express"),
    ("backend", "WebSockets"), ("backend", "MySQL"), ("backend", "Supabase"),
    ("front", "React"), ("front", "Jetpack Compose"), ("front", "HTML5"),
    ("tools", "Linux"), ("tools", "Git"), ("tools", "GitHub Actions"),
    ("link", "LinkedIn"), ("link", "GitHub"), ("link", "All repos"),
    ("status", "Open to internships"),
]

S = 2           # one font pixel = 2 px
PAD_X, PAD_Y = 8, 6
SHADOW = 2


def slug(name):
    return (name.lower().replace("++", "pp").replace("+", "p").replace("#", "sharp")
            .replace(" ", "-").replace(".", ""))


def text_rects(text, x0, y0, fill):
    """Merge horizontal runs of lit pixels into rects."""
    out = []
    for i, ch in enumerate(text.upper()):
        rows = GLYPHS.get(ch, GLYPHS[" "])
        gx = x0 + i * 8 * S
        for y, bits in enumerate(rows):
            x = 0
            while x < 8:
                if bits >> (7 - x) & 1:
                    start = x
                    while x < 8 and bits >> (7 - x) & 1:
                        x += 1
                    out.append(f'<rect x="{gx + start * S}" y="{y0 + y * S}" '
                               f'width="{(x - start) * S}" height="{S}"/>')
                else:
                    x += 1
    return f'<g fill="{fill}">{"".join(out)}</g>'


def stepped(x, y, w, h, s):
    """Rectangle with 8-bit notched corners."""
    return (f"{x+s},{y} {x+w-s},{y} {x+w-s},{y+s} {x+w},{y+s} {x+w},{y+h-s} "
            f"{x+w-s},{y+h-s} {x+w-s},{y+h} {x+s},{y+h} {x+s},{y+h-s} {x},{y+h-s} "
            f"{x},{y+s} {x+s},{y+s}")


def tag_svg(group, name):
    g = GROUPS[group]
    text_w = len(name) * 8 * S - S          # drop trailing blank column
    w = text_w + PAD_X * 2 + 4
    h = 8 * S + PAD_Y * 2
    W, H = w + SHADOW, h + SHADOW
    parts = [
        f'<polygon points="{stepped(SHADOW, SHADOW, w, h, S)}" fill="{INK}" opacity=".55"/>',
        f'<polygon points="{stepped(0, 0, w, h, S)}" fill="{INK}"/>',
        f'<polygon points="{stepped(S, S, w - 2*S, h - 2*S, S)}" fill="{g["bg"]}"/>',
        f'<rect x="{2*S}" y="{S}" width="{w - 4*S}" height="{S}" fill="#fff" opacity=".35"/>',
        text_rects(name, PAD_X + 2, PAD_Y, g["fg"]),
    ]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}" shape-rendering="crispEdges" role="img" '
            f'aria-label="{name}"><title>{name}</title>{"".join(parts)}</svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="assets/tags")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for group, name in TAGS:
        path = os.path.join(a.out, f"{slug(name)}.svg")
        with open(path, "w") as f:
            f.write(tag_svg(group, name))
    print(f"wrote {len(TAGS)} tags to {a.out}")


if __name__ == "__main__":
    main()
