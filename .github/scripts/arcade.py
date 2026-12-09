#!/usr/bin/env python3
"""Contrib Invaders: turn a GitHub contribution calendar into an animated
space-shooter SVG. A pixel ship flies under the heatmap, shoots every active
day, the score climbs, and the wave respawns in a loop.

No third-party packages. Usage:
  GITHUB_TOKEN=... python arcade.py --user dragyo7 --out dist
  python arcade.py --input sample.json --out dist      # offline test
"""
import argparse
import base64
import datetime as dt
import json
import os
import random
import urllib.request

# ---------------------------------------------------------------- palettes
PALETTES = {
    "dark": {
        "bg": "#1a1b26", "frame": "#24283b", "empty": "#222436",
        "levels": ["#222436", "#2f4b7c", "#3d6bb3", "#5a8ee0", "#7aa2f7"],
        "ship": "#bb9af7", "ship2": "#7dcfff", "laser": "#7dcfff",
        "boom": "#e0af68", "flash": "#ffffff", "text": "#c0caf5",
        "dim": "#565f89", "star": "#c0caf5",
    },
    "light": {
        "bg": "#f4f6fb", "frame": "#dfe5f2", "empty": "#e3e8f2",
        "levels": ["#e3e8f2", "#c6dbf7", "#8dbdff", "#4b91f1", "#2a5db0"],
        "ship": "#7a5cc7", "ship2": "#2a8fbf", "laser": "#2a8fbf",
        "boom": "#c98a1b", "flash": "#1a1b26", "text": "#343b58",
        "dim": "#8990b3", "star": "#9aa5ce",
    },
}

LEVEL_NAMES = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
               "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{
date weekday contributionCount contributionLevel}}}}}}"""


# ---------------------------------------------------------------- data
def fetch_calendar(user, token):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}",
                 "Content-Type": "application/json",
                 "User-Agent": "contrib-invaders"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"][
        "contributionCalendar"]["weeks"]
    days = []
    for col, w in enumerate(weeks):
        for d in w["contributionDays"]:
            days.append({"col": col, "row": d["weekday"],
                         "level": LEVEL_NAMES.get(d["contributionLevel"], 0),
                         "count": d["contributionCount"], "date": d["date"]})
    return days


def load_sample(path):
    """Offline test data: [{date, level, count?}] sorted by date."""
    raw = sorted(json.load(open(path)), key=lambda d: d["date"])
    first = dt.date.fromisoformat(raw[0]["date"])
    sunday = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    days = []
    for d in raw:
        day = dt.date.fromisoformat(d["date"])
        days.append({"col": (day - sunday).days // 7,
                     "row": (day.weekday() + 1) % 7,
                     "level": d["level"], "count": d.get("count", d["level"]),
                     "date": d["date"]})
    return days


# ---------------------------------------------------------------- render
CELL, GAP = 11, 3
PITCH = CELL + GAP
PAD_X, TOP = 20, 44            # grid origin
SHIP_GAP = 42                  # space between grid bottom and ship


def pixel_font_css():
    """Embed the Press Start 2P subset (SIL OFL) so text looks the same everywhere."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pixel.woff2")
    if not os.path.exists(path):
        return ""
    data = base64.b64encode(open(path, "rb").read()).decode()
    return ("@font-face{font-family:px;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


def pct(t, total):
    return f"{max(0.0, min(100.0, t / total * 100)):.3f}%"


def build_timeline(days, max_row=6):
    """Order targets left→right, bottom→top, and time every event."""
    targets = sorted((d for d in days if d["level"] > 0),
                     key=lambda d: (d["col"], -d["row"]))
    t, x_prev = 1.2, 0            # short intro before the first move
    events, ship_stops = [], [(0.0, 0)]
    for d in targets:
        if d["col"] != x_prev:
            travel = max(0.18, abs(d["col"] - x_prev) * 0.045)
            ship_stops.append((t, x_prev))
            t += travel
            ship_stops.append((t, d["col"]))
            x_prev = d["col"]
        fire = t + 0.05
        flight = 0.08 + (max_row - d["row"]) * 0.018
        hit = fire + flight
        events.append({**d, "fire": fire, "hit": hit})
        t = hit + 0.14
    ship_stops.append((t, x_prev))
    clear = t + 0.6                         # "WAVE CLEAR" banner
    respawn = clear + 1.8
    t_home = respawn + 1.2
    ship_stops += [(respawn, x_prev), (t_home, 0)]
    total = t_home + 0.8
    ship_stops.append((total, 0))
    return events, ship_stops, clear, respawn, total


def render(days, theme, user, total_contrib, compact=False):
    p = PALETTES[theme]
    if compact:                  # phone layout: year split into two stacked halves
        half = (max(d["col"] for d in days) + 2) // 2
        days = [{**d, "col": d["col"] - half, "row": d["row"] + 8}
                if d["col"] >= half else d for d in days]
    rows = max(d["row"] for d in days) + 1
    cols = max(d["col"] for d in days) + 1
    width = PAD_X * 2 + cols * PITCH - GAP
    grid_h = rows * PITCH - GAP
    ship_y = TOP + grid_h + SHIP_GAP
    height = ship_y + 40
    events, stops, clear, respawn, T = build_timeline(days, rows - 1)
    rnd = random.Random(7)

    def cx(col):
        return PAD_X + col * PITCH + CELL / 2

    def cy(row):
        return TOP + row * PITCH + CELL / 2

    css, svg = [pixel_font_css()], []
    css.append(
        f".a{{animation-duration:{T:.2f}s;animation-iteration-count:infinite;"
        "animation-timing-function:linear}"
        "text{font-family:px,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}"
        ".fx{transform-box:fill-box;transform-origin:center}"
        "@media (prefers-reduced-motion:reduce){.a{animation:none!important}"
        ".hide-rm{display:none}}")

    # background + frame
    svg.append(f'<rect width="{width}" height="{height}" rx="14" '
               f'fill="{p["bg"]}"/>')
    svg.append(f'<rect x="1" y="1" width="{width-2}" height="{height-2}" '
               f'rx="13" fill="none" stroke="{p["frame"]}" stroke-width="2"/>')

    # twinkling stars
    for i in range(46):
        x, y = rnd.uniform(8, width - 8), rnd.uniform(8, height - 8)
        dur, delay = rnd.uniform(2.5, 6), rnd.uniform(0, 5)
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([0.6, 0.8, 1.1])}" '
                   f'fill="{p["star"]}" opacity=".5" style="animation:tw {dur:.1f}s '
                   f'{delay:.1f}s infinite"/>')
    css.append("@keyframes tw{0%,100%{opacity:.15}50%{opacity:.8}}")

    # HUD
    svg.append(f'<text x="{PAD_X}" y="27" font-size="11" '
               f'fill="{p["text"]}">{"INVADERS" if compact else "CONTRIB INVADERS"}</text>')
    svg.append(f'<text x="{width-PAD_X}" y="27" font-size="9" text-anchor="end" '
               f'fill="{p["dim"]}">HI {total_contrib:06d}</text>')

    # score frames
    score, frames = 0, [(0.0, 0)]
    for e in events:
        score += e["count"]
        frames.append((e["hit"], score))
    frames.append((respawn, 0))
    for i, (t0, s) in enumerate(frames):
        t1 = frames[i + 1][0] if i + 1 < len(frames) else T
        k = f"s{i}"
        a, b = pct(t0, T), pct(t1, T)
        if i == 0:
            css.append(f"@keyframes {k}{{0%,{b}{{opacity:1}}"
                       f"{pct(t1 + 0.001, T)},{pct(respawn, T)}{{opacity:0}}"
                       f"{pct(respawn + 0.001, T)},100%{{opacity:1}}}}")
        elif s == 0:
            continue
        else:
            css.append(f"@keyframes {k}{{0%,{pct(max(t0 - 0.001, 0), T)}{{opacity:0}}"
                       f"{a},{b}{{opacity:1}}{pct(t1 + 0.001, T)},100%{{opacity:0}}}}")
        svg.append(f'<text class="a hide-rm" style="animation-name:{k}" '
                   f'x="{width/2:.0f}" y="27" font-size="10" text-anchor="middle" '
                   f'fill="{p["text"]}">SCORE {s:06d}</text>')

    # reduced motion: show the final score instead of the animated counter
    svg.append(f'<text class="rmshow" x="{width/2:.0f}" y="27" font-size="10" '
               f'text-anchor="middle" fill="{p["text"]}" opacity="0">SCORE {score:06d}</text>')
    css.append("@media (prefers-reduced-motion:reduce){.rmshow{opacity:1}}")

    # grid cells
    hit_of = {(e["col"], e["row"]): e for e in events}
    for d in days:
        x, y = PAD_X + d["col"] * PITCH, TOP + d["row"] * PITCH
        e = hit_of.get((d["col"], d["row"]))
        color = p["levels"][d["level"]]
        if not e:
            svg.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                       f'rx="2.5" fill="{color}"/>')
            continue
        k = f"c{d['col']}_{d['row']}"
        h = e["hit"]
        css.append(
            f"@keyframes {k}{{0%,{pct(h - 0.002, T)}{{fill:{color}}}"
            f"{pct(h, T)}{{fill:{p['flash']}}}{pct(h + 0.08, T)}{{fill:{p['boom']}}}"
            f"{pct(h + 0.22, T)},{pct(respawn + (d['col'] / cols) * 0.9, T)}{{fill:{p['empty']}}}"
            f"{pct(respawn + (d['col'] / cols) * 0.9 + 0.3, T)},100%{{fill:{color}}}}}")
        svg.append(f'<rect class="a" style="animation-name:{k}" x="{x}" y="{y}" '
                   f'width="{CELL}" height="{CELL}" rx="2.5" fill="{color}"/>')

    # lasers + explosions
    for i, e in enumerate(events):
        x = cx(e["col"])
        y0, y1 = ship_y - 12, cy(e["row"])
        f0, h = e["fire"], e["hit"]
        k = f"l{i}"
        css.append(
            f"@keyframes {k}{{0%,{pct(f0 - 0.001, T)}{{opacity:0;transform:translateY(0)}}"
            f"{pct(f0, T)}{{opacity:1;transform:translateY(0)}}"
            f"{pct(h, T)}{{opacity:1;transform:translateY({y1 - y0:.1f}px)}}"
            f"{pct(h + 0.001, T)},100%{{opacity:0;transform:translateY({y1 - y0:.1f}px)}}}}")
        svg.append(f'<rect class="a hide-rm" style="animation-name:{k}" x="{x-1.5:.1f}" '
                   f'y="{y0-10:.1f}" width="3" height="11" rx="1.5" fill="{p["laser"]}" opacity="0"/>')
        kb = f"b{i}"
        css.append(
            f"@keyframes {kb}{{0%,{pct(h - 0.001, T)}{{opacity:0;transform:scale(.2)}}"
            f"{pct(h, T)}{{opacity:1;transform:scale(.3)}}"
            f"{pct(h + 0.3, T)}{{opacity:0;transform:scale(1.6)}}100%{{opacity:0}}}}")
        svg.append(f'<circle class="a fx hide-rm" style="animation-name:{kb}" cx="{x:.1f}" '
                   f'cy="{y1:.1f}" r="8" fill="none" stroke="{p["boom"]}" '
                   f'stroke-width="2" opacity="0"/>')

    # ship (pixel art) moving along stops
    frames_css = "".join(
        f"{pct(t, T)}{{transform:translateX({col * PITCH:.1f}px)}}" for t, col in stops)
    css.append(f"@keyframes ship{{{frames_css}}}")
    px = 3.4
    art = ["...#...", "..###..", ".##o##.", "#######", "#.#.#.#"]
    pix = []
    for r, line in enumerate(art):
        for c, ch in enumerate(line):
            if ch == ".":
                continue
            fill = p["ship2"] if ch == "o" else p["ship"]
            pix.append(f'<rect x="{(c - 3.5) * px:.1f}" y="{r * px - 6:.1f}" '
                       f'width="{px}" height="{px}" fill="{fill}"/>')
    flame = (f'<rect class="fx" x="-2" y="{5 * px - 6 + 1:.1f}" width="4" height="6" '
             f'fill="{p["boom"]}" style="animation:fl .18s infinite"/>')
    css.append("@keyframes fl{0%,100%{opacity:1;transform:scaleY(1)}"
               "50%{opacity:.5;transform:scaleY(.5)}}")
    svg.append(f'<g class="a" style="animation-name:ship">'
               f'<g transform="translate({cx(0):.1f},{ship_y})">{"".join(pix)}{flame}</g></g>')

    # WAVE CLEAR banner
    css.append(f"@keyframes wc{{0%,{pct(clear - 0.001, T)}{{opacity:0}}"
               f"{pct(clear + 0.2, T)},{pct(respawn - 0.3, T)}{{opacity:1}}"
               f"{pct(respawn, T)},100%{{opacity:0}}}}")
    svg.append(f'<text class="a hide-rm" style="animation-name:wc" x="{width/2:.0f}" '
               f'y="{TOP + grid_h / 2 + 5:.0f}" font-size="16" '
               f'text-anchor="middle" fill="{p["text"]}" '
               f'opacity="0">WAVE CLEAR</text>')

    # footer
    svg.append(f'<text x="{PAD_X}" y="{height - 10}" font-size="8" fill="{p["dim"]}">'
               f'@{user} · {total_contrib} contributions{"" if compact else " in the last year"}</text>')

    title = f"{user}'s contribution graph as a space shooter game"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{title}">'
            f'<title>{title}</title><style>{"".join(css)}</style>{"".join(svg)}</svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_USER", "dragyo7"))
    ap.add_argument("--input", help="offline sample JSON instead of the API")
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
    for theme in PALETTES:
        for compact in (False, True):
            name = f"invaders-{theme}{'-compact' if compact else ''}.svg"
            path = os.path.join(a.out, name)
            with open(path, "w") as f:
                f.write(render(days, theme, a.user, total, compact))
            print(f"wrote {path} ({os.path.getsize(path) // 1024} KB)")


if __name__ == "__main__":
    main()
