#!/usr/bin/env python3
"""Contrib Drop: a falling-block puzzle built from a GitHub contribution
calendar. Every week with activity falls as one piece, snaps down row by row
and locks into its place in the heatmap. When the year is built, a pixel cat
cheers, the rows clear bottom-up with a flash, and the level loops.

Reuses the data loaders in arcade.py. No third-party packages.
  GITHUB_TOKEN=... python drop.py --user dragyo7 --out dist
  python drop.py --input sample.json --out dist      # offline test
"""
import argparse
import base64
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from arcade import fetch_calendar, load_sample  # noqa: E402

THEMES = {
    "dark": {
        "bg": "#1a1b26", "well": "#16161e", "frame": "#3b4261", "empty": "#222436",
        "text": "#c0caf5", "dim": "#737aa2", "flash": "#ffffff",
        "pieces": ["#7dcfff", "#e0af68", "#bb9af7", "#9ece6a",
                   "#f7768e", "#7aa2f7", "#ff9e64"],
        "cat": "#e8ebff", "eye": "#1a1b26", "blush": "#f7768e",
        "bubble": "#e8ebff", "bubble_text": "#1a1b26",
    },
    "light": {
        "bg": "#f4f6fb", "well": "#e9edf6", "frame": "#b9c3dd", "empty": "#dde3f0",
        "text": "#343b58", "dim": "#6a7397", "flash": "#ffffff",
        "pieces": ["#0f9fd8", "#c98a1b", "#8a5cd6", "#4f9a2a",
                   "#d6455d", "#2e6fd9", "#e0702a"],
        "cat": "#4a5170", "eye": "#ffffff", "blush": "#ff7a93",
        "bubble": "#343b58", "bubble_text": "#ffffff",
    },
}

LEVEL_OPACITY = {1: 0.62, 2: 0.76, 3: 0.88, 4: 1.0}

# original pixel cat (12 x 10): # body, e eye, p blush, m mouth
CAT = ["..#......#..",
       ".###....###.",
       ".##########.",
       "############",
       "##e######e##",
       "############",
       "#p###mm###p#",
       ".##########.",
       "..########..",
       "..##....##.."]

CELL, GAP = 11, 3
PITCH = CELL + GAP
PAD_X, TOP = 22, 46
TICK = 0.055          # one row of gravity
SPAWN_EVERY = 0.40    # seconds between pieces
ROW_CLEAR = 0.16


def font_css():
    path = os.path.join(HERE, "pixel.woff2")
    if not os.path.exists(path):
        return ""
    data = base64.b64encode(open(path, "rb").read()).decode()
    return ("@font-face{font-family:px;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


FONT = "px,ui-monospace,Menlo,Consolas,monospace"


def pct(t, T):
    return f"{max(0.0, min(100.0, t / T * 100)):.3f}%"


def layout(days, compact):
    """Return cells with (col,row,well) and the well rectangles."""
    if compact:
        half = (max(d["col"] for d in days) + 2) // 2
        out = []
        for d in days:
            if d["col"] >= half:
                out.append({**d, "col": d["col"] - half, "well": 1})
            else:
                out.append({**d, "well": 0})
        cols = half
        wells = [0, 1]
    else:
        out = [{**d, "well": 0} for d in days]
        cols = max(d["col"] for d in days) + 1
        wells = [0]
    return out, cols, wells


def render(days, theme, user, total, compact=False):
    p = THEMES[theme]
    cells, cols, wells = layout(days, compact)
    well_h = 7 * PITCH - GAP
    well_gap = 18
    width = PAD_X * 2 + cols * PITCH - GAP

    def well_y(w):
        return TOP + w * (well_h + well_gap)

    board_bottom = well_y(wells[-1]) + well_h
    height = board_bottom + 52

    # ---- pieces: one per (well, week) that has activity, in calendar order
    pieces = {}
    for d in cells:
        if d["level"] > 0:
            pieces.setdefault((d["well"], d["col"]), []).append(d)
    order = sorted(pieces, key=lambda k: (k[0], k[1]))
    t = 1.0
    sched = []
    for i, key in enumerate(order):
        blocks = pieces[key]
        bottom = max(b["row"] for b in blocks)
        steps = bottom + 2                  # start fully above the well
        spawn = t
        land = spawn + steps * TICK
        sched.append({"key": key, "blocks": blocks, "spawn": spawn,
                      "land": land, "steps": steps, "color": i % 7})
        t += SPAWN_EVERY
    last_land = max((s["land"] for s in sched), default=1.0)
    clear_start = last_land + 0.7
    rows_bottom_up = [(w, r) for w in reversed(wells) for r in range(6, -1, -1)]
    row_time = {wr: clear_start + i * ROW_CLEAR for i, wr in enumerate(rows_bottom_up)}
    clear_end = clear_start + len(rows_bottom_up) * ROW_CLEAR + 0.25
    level_up = clear_end
    T = level_up + 1.8

    css = [font_css(),
           f"text{{font-family:{FONT}}}"
           f".a{{animation-duration:{T:.2f}s;animation-iteration-count:infinite;"
           "animation-timing-function:linear}"
           ".st{animation-timing-function:step-end}"
           "@media (prefers-reduced-motion:reduce){.a{animation:none!important}"
           ".rm{display:none}}"]
    svg = []

    svg.append(f'<rect width="{width}" height="{height}" rx="14" fill="{p["bg"]}"/>')
    svg.append(f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="13" '
               f'fill="none" stroke="{p["frame"]}" stroke-opacity=".6" stroke-width="2"/>')

    # ---- HUD
    title = "DROP" if compact else "CONTRIB DROP"
    svg.append(f'<text x="{PAD_X}" y="28" font-size="11" fill="{p["text"]}">{title}</text>')
    svg.append(f'<text x="{width-PAD_X}" y="28" font-size="9" text-anchor="end" '
               f'fill="{p["dim"]}">HI {total:06d}</text>')
    frames, score = [(0.0, 0)], 0
    for s in sched:
        score += sum(b["count"] for b in s["blocks"])
        frames.append((s["land"], score))
    frames.append((T - 0.001, 0))
    for i, (t0, sc) in enumerate(frames[:-1]):
        t1 = frames[i + 1][0]
        k = f"s{i}"
        if i == 0:
            css.append(f"@keyframes {k}{{0%{{opacity:1}}{pct(frames[1][0] if len(frames) > 2 else T, T)}{{opacity:0}}}}")
        else:
            css.append(f"@keyframes {k}{{0%{{opacity:0}}{pct(t0, T)}{{opacity:1}}"
                       f"{pct(t1, T)}{{opacity:0}}}}")
        cls = "a st" + (" rm" if i else "")
        svg.append(f'<text class="{cls}" style="animation-name:{k}" x="{width/2:.0f}" '
                   f'y="28" font-size="10" text-anchor="middle" fill="{p["text"]}">'
                   f'SCORE {sc:06d}</text>')
    # reduced motion: final score
    svg.append(f'<text class="rmshow" x="{width/2:.0f}" y="28" font-size="10" '
               f'text-anchor="middle" fill="{p["text"]}" opacity="0">SCORE {score:06d}</text>')
    css.append("@media (prefers-reduced-motion:reduce){.rmshow{opacity:1}}")

    # ---- wells, empty grid, clips
    defs = []
    for w in wells:
        y = well_y(w)
        svg.append(f'<rect x="{PAD_X-5}" y="{y-5}" width="{cols*PITCH-GAP+10}" '
                   f'height="{well_h+10}" rx="6" fill="{p["well"]}" stroke="{p["frame"]}" '
                   f'stroke-width="1.5"/>')
        defs.append(f'<clipPath id="w{w}"><rect x="{PAD_X-4}" y="{y-4}" '
                    f'width="{cols*PITCH-GAP+8}" height="{well_h+8}"/></clipPath>')
    for d in cells:
        x, y = PAD_X + d["col"] * PITCH, well_y(d["well"]) + d["row"] * PITCH
        svg.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" '
                   f'fill="{p["empty"]}"/>')

    # ---- pieces
    for w in wells:
        group = [f'<g clip-path="url(#w{w})">']
        for i, s in enumerate(sched):
            if s["key"][0] != w:
                continue
            kp, kf = f"p{i}", f"f{i}"
            stops = [f"0%{{transform:translateY({-s['steps']*PITCH}px);opacity:0}}"]
            for k in range(s["steps"] + 1):
                tk = s["spawn"] + k * TICK
                dy = -(s["steps"] - k) * PITCH
                stops.append(f"{pct(tk, T)}{{transform:translateY({dy}px);opacity:1}}")
            stops.append(f"{pct(T - 0.01, T)}{{transform:translateY(0);opacity:1}}")
            css.append(f"@keyframes {kp}{{{''.join(stops)}}}")
            L = s["land"]
            css.append(f"@keyframes {kf}{{0%,{pct(L - 0.001, T)}{{filter:none}}"
                       f"{pct(L, T)}{{filter:brightness(1.9)}}"
                       f"{pct(L + 0.18, T)},100%{{filter:none}}}}")
            color = p["pieces"][s["color"]]
            blocks = []
            for b in s["blocks"]:
                x = PAD_X + b["col"] * PITCH
                y = well_y(w) + b["row"] * PITCH
                op = LEVEL_OPACITY.get(b["level"], 1)
                rt = row_time[(w, b["row"])]
                kr = f"r{w}_{b['row']}"
                blocks.append(
                    f'<g class="a" style="animation-name:{kr}"><g opacity="{op}">'
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{color}"/>'
                    f'<rect x="{x+1.5}" y="{y+1.5}" width="{CELL-3}" height="2" rx="1" '
                    f'fill="#fff" opacity=".45"/>'
                    f'<rect x="{x+1.5}" y="{y+CELL-3}" width="{CELL-3}" height="1.5" '
                    f'fill="#000" opacity=".18"/></g></g>')
            group.append(f'<g class="a st" style="animation-name:{kp}">'
                         f'<g class="a" style="animation-name:{kf}">{"".join(blocks)}</g></g>')
        group.append("</g>")
        svg.append("".join(group))

    # ---- row clear: blocks vanish and a white bar flashes, bottom-up
    for (w, r), rt in row_time.items():
        css.append(f"@keyframes r{w}_{r}{{0%,{pct(rt, T)}{{opacity:1}}"
                   f"{pct(rt + 0.12, T)},100%{{opacity:0}}}}")
        css.append(f"@keyframes bar{w}_{r}{{0%,{pct(rt - 0.001, T)}{{opacity:0}}"
                   f"{pct(rt + 0.03, T)}{{opacity:.9}}{pct(rt + 0.2, T)},100%{{opacity:0}}}}")
        y = well_y(w) + r * PITCH
        svg.append(f'<rect class="a rm" style="animation-name:bar{w}_{r}" x="{PAD_X-3}" '
                   f'y="{y-1}" width="{cols*PITCH-GAP+6}" height="{CELL+2}" rx="2" '
                   f'fill="{p["flash"]}" opacity="0"/>')

    # ---- LEVEL UP banner
    cy = TOP + (board_bottom - TOP) / 2
    css.append(f"@keyframes lv{{0%,{pct(level_up - 0.001, T)}{{opacity:0;transform:scale(.6)}}"
               f"{pct(level_up + 0.2, T)}{{opacity:1;transform:scale(1.08)}}"
               f"{pct(level_up + 0.4, T)},{pct(T - 0.25, T)}{{opacity:1;transform:scale(1)}}"
               f"100%{{opacity:0}}}}")
    svg.append(f'<text class="a rm" style="animation-name:lv;transform-box:fill-box;'
               f'transform-origin:center" x="{width/2:.0f}" y="{cy+7:.0f}" '
               f'font-size="{16 if compact else 20}" text-anchor="middle" '
               f'fill="{p["text"]}" opacity="0">LEVEL UP!</text>')

    # ---- footer + mascot
    fy = height - 18
    svg.append(f'<text x="{PAD_X}" y="{fy+4}" font-size="8" fill="{p["dim"]}">'
               f'@{user} · {total} contributions</text>')
    px = 3.2
    cat_w = len(CAT[0]) * px
    cx0 = width - PAD_X - cat_w
    cy0 = fy - 27
    pix = []
    colors = {"#": p["cat"], "e": p["eye"], "p": p["blush"], "m": p["eye"]}
    for r, line in enumerate(CAT):
        for c, ch in enumerate(line):
            if ch != ".":
                pix.append(f'<rect x="{c*px:.1f}" y="{r*px:.1f}" width="{px+.05}" '
                           f'height="{px+.05}" fill="{colors[ch]}"/>')
    css.append("@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-2px)}}")
    hop = (f"@keyframes hop{{0%,{pct(clear_start - 0.001, T)}{{transform:translateY(0)}}")
    for j in range(4):
        t0 = clear_start + j * 0.42
        hop += f"{pct(t0 + 0.12, T)}{{transform:translateY(-9px)}}{pct(t0 + 0.26, T)}{{transform:translateY(0)}}"
    hop += "100%{transform:translateY(0)}}"
    css.append(hop)
    svg.append(f'<g transform="translate({cx0:.1f},{cy0:.1f})">'
               f'<g class="a rm" style="animation-name:hop">'
               f'<g style="animation:bob .9s steps(2) infinite">{"".join(pix)}</g></g></g>')
    # speech bubble
    bw, bh = 58, 18
    bx, by = cx0 - bw - 6, cy0 - 4
    css.append(f"@keyframes sg{{0%,{pct(clear_start - 0.001, T)}{{opacity:0}}"
               f"{pct(clear_start + 0.1, T)},{pct(T - 0.3, T)}{{opacity:1}}100%{{opacity:0}}}}")
    svg.append(f'<g class="a rm" style="animation-name:sg" opacity="0">'
               f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5" fill="{p["bubble"]}"/>'
               f'<path d="M{bx+bw-2} {by+7} l7 3 l-7 3z" fill="{p["bubble"]}"/>'
               f'<text x="{bx+bw/2}" y="{by+12.5}" font-size="8" text-anchor="middle" '
               f'fill="{p["bubble_text"]}">SUGOI!</text></g>')

    label = f"{user}'s contribution graph as a falling-block puzzle game"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{label}">'
            f'<title>{label}</title><defs>{"".join(defs)}</defs>'
            f'<style>{"".join(css)}</style>{"".join(svg)}</svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_USER", "dragyo7"))
    ap.add_argument("--input")
    ap.add_argument("--out", default="dist")
    a = ap.parse_args()
    if a.input:
        days = load_sample(a.input)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        days = fetch_calendar(a.user, token)
    total = sum(d["count"] for d in days)
    os.makedirs(a.out, exist_ok=True)
    for theme in THEMES:
        for compact in (False, True):
            name = f"drop-{theme}{'-compact' if compact else ''}.svg"
            path = os.path.join(a.out, name)
            with open(path, "w") as f:
                f.write(render(days, theme, a.user, total, compact))
            print(f"wrote {path} ({os.path.getsize(path) // 1024} KB)")


if __name__ == "__main__":
    main()
