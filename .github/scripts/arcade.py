#!/usr/bin/env python3
"""Space Bounty: a GitHub contribution calendar as a jazz-noir space-western
shooter. A retro fighter cruises under the heatmap, every active day is a
bounty, the reward climbs, and each loop opens and closes with a session
title card. All art here is original.

No third-party packages. Usage:
  GITHUB_TOKEN=... python arcade.py --user dragyo7 --out dist
  python arcade.py --input sample.json --out dist      # offline test
"""
import argparse
import base64
import datetime as dt
import json
import math
import os
import random
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- palettes
# '70s jazz-poster colours: brick red, burnt orange, mustard, teal, cream
PALETTES = {
    "dark": {
        "bg1": "#101119", "bg2": "#1d1420", "frame": "#3a2c2c",
        "empty": "#231e24",
        "levels": ["#231e24", "#5c2d29", "#9e3a2b", "#e0573a", "#f2b134"],
        "stripes": ["#e63946", "#f4a261", "#e9c46a", "#2a9d8f"],
        "planet": "#c8553d", "ring": "#e9c46a",
        "ship": "#e63946", "ship_dark": "#9e2430", "trim": "#f1e3c8",
        "canopy": "#2a9d8f", "laser": "#5ad1c4", "boom": "#f2b134",
        "flash": "#ffffff", "text": "#f1e3c8", "dim": "#9a8f7e",
        "star": "#f1e3c8", "card": "#101119", "card_text": "#f1e3c8",
        "accent": "#e9c46a",
    },
    "light": {
        "bg1": "#f3e9d6", "bg2": "#e6d6b8", "frame": "#cdb994",
        "empty": "#e0d0b0",
        "levels": ["#e0d0b0", "#e8b48c", "#dd8558", "#c8462f", "#7d1f16"],
        "stripes": ["#c8302c", "#e07a3c", "#d9a82e", "#1f7a70"],
        "planet": "#c8553d", "ring": "#b9852a",
        "ship": "#c8302c", "ship_dark": "#7d1f16", "trim": "#1f1b16",
        "canopy": "#1f7a70", "laser": "#1f7a70", "boom": "#d48a14",
        "flash": "#1f1b16", "text": "#1f1b16", "dim": "#6e6252",
        "star": "#9a8466", "card": "#1f1b16", "card_text": "#f3e9d6",
        "accent": "#d9a82e",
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
                 "User-Agent": "space-bounty"})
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
    """Offline test data: [{date, level, count?}]."""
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


def font_css():
    """Embed a Bebas Neue subset (SIL OFL) so the type looks the same everywhere."""
    path = os.path.join(HERE, "bebas.woff2")
    if not os.path.exists(path):
        return ""
    data = base64.b64encode(open(path, "rb").read()).decode()
    return ("@font-face{font-family:bb;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


FONT = "bb,'Bebas Neue',Impact,'Arial Narrow',sans-serif"

# ---------------------------------------------------------------- render
CELL, GAP = 11, 3
PITCH = CELL + GAP
PAD_X, TOP = 20, 56
SHIP_GAP = 44
INTRO = 2.4                     # session title card at the start of each loop


def pct(t, total):
    return f"{max(0.0, min(100.0, t / total * 100)):.3f}%"


def build_timeline(days, max_row=6):
    """Order targets left to right, bottom to top, and time every event."""
    targets = sorted((d for d in days if d["level"] > 0),
                     key=lambda d: (d["col"], -d["row"]))
    t, x_prev = INTRO, 0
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
    clear = t + 0.6
    respawn = clear + 2.4
    t_home = respawn + 1.2
    ship_stops += [(respawn, x_prev), (t_home, 0)]
    total = t_home + 0.6
    ship_stops.append((total, 0))
    return events, ship_stops, clear, respawn, total


def star_points(cx, cy, r_out, r_in, n=8):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi * i / n - math.pi / 2
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)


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
    height = ship_y + 46
    events, stops, clear, respawn, T = build_timeline(days, rows - 1)
    rnd = random.Random(7)
    gid = f"{theme}{'c' if compact else ''}"

    def cx(col):
        return PAD_X + col * PITCH + CELL / 2

    def cy(row):
        return TOP + row * PITCH + CELL / 2

    css = [font_css(),
           f"text{{font-family:{FONT}}}"
           f".a{{animation-duration:{T:.2f}s;animation-iteration-count:infinite;"
           "animation-timing-function:linear}"
           ".fx{transform-box:fill-box;transform-origin:center}"
           "@media (prefers-reduced-motion:reduce){.a{animation:none!important}"
           ".rm{display:none}.rmshow{opacity:1!important}}"]
    defs = [f'<linearGradient id="bg{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{p["bg1"]}"/>'
            f'<stop offset="1" stop-color="{p["bg2"]}"/></linearGradient>',
            f'<clipPath id="cl{gid}"><rect width="{width}" height="{height}" rx="14"/></clipPath>']
    svg = []

    # ---- backdrop: gradient, planet with ring, poster stripes, stars
    svg.append(f'<g clip-path="url(#cl{gid})">')
    svg.append(f'<rect width="{width}" height="{height}" fill="url(#bg{gid})"/>')
    pr = min(120, height * 0.62)
    px_, py_ = width - pr * 0.55, height + pr * 0.18
    svg.append(f'<circle cx="{px_:.0f}" cy="{py_:.0f}" r="{pr:.0f}" fill="{p["planet"]}" '
               f'opacity="{.16 if theme == "dark" else .12}"/>')
    svg.append(f'<ellipse cx="{px_:.0f}" cy="{py_:.0f}" rx="{pr*1.55:.0f}" ry="{pr*.28:.0f}" '
               f'fill="none" stroke="{p["ring"]}" stroke-width="2" opacity=".18" '
               f'transform="rotate(-14 {px_:.0f} {py_:.0f})"/>')
    sw = 13
    for i, col in enumerate(p["stripes"]):
        x0 = width - 92 + i * (sw + 3)
        svg.append(f'<polygon points="{x0},0 {x0+sw},0 {x0+sw+40},{40} {x0+40},{40}" '
                   f'fill="{col}" opacity=".85"/>')
    for _ in range(54):
        x, y = rnd.uniform(6, width - 6), rnd.uniform(6, height - 6)
        dur, delay = rnd.uniform(2.5, 6), rnd.uniform(0, 5)
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([0.6, 0.8, 1.1])}" '
                   f'fill="{p["star"]}" opacity=".5" style="animation:tw {dur:.1f}s '
                   f'{delay:.1f}s infinite"/>')
    css.append("@keyframes tw{0%,100%{opacity:.12}50%{opacity:.75}}")
    svg.append("</g>")
    svg.append(f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="13" '
               f'fill="none" stroke="{p["frame"]}" stroke-width="2"/>')

    # ---- HUD: poster-style label blocks
    tx = PAD_X
    words = (("BOUNTY", p["stripes"][0], "#fff"), ("HUNT", p["stripes"][2], "#1f1b16")) \
        if compact else (("SPACE", p["stripes"][0], "#fff"), ("BOUNTY", p["stripes"][2], "#1f1b16"))
    for word, col, tc in words:
        w = len(word) * 9.6 + 12
        svg.append(f'<rect x="{tx}" y="14" width="{w:.0f}" height="24" fill="{col}" '
                   f'transform="skewX(-10)" transform-origin="{tx} 26"/>')
        svg.append(f'<text x="{tx + w/2:.0f}" y="33" font-size="21" text-anchor="middle" '
                   f'fill="{tc}" letter-spacing="1">{word}</text>')
        tx += w + 6
    if not compact:
        svg.append(f'<text x="{width-110}" y="33" font-size="16" text-anchor="end" '
                   f'fill="{p["dim"]}" letter-spacing="1">TARGETS {len(events)}</text>')

    # reward counter (one text per value, shown in turn)
    score, frames = 0, [(0.0, 0)]
    for e in events:
        score += e["count"]
        frames.append((e["hit"], score))
    frames.append((respawn, 0))
    sx = width / 2 + (22 if compact else 30)
    label = "$" if compact else "REWARD $"
    for i, (t0, s) in enumerate(frames):
        t1 = frames[i + 1][0] if i + 1 < len(frames) else T
        k = f"s{i}"
        if i == 0:
            css.append(f"@keyframes {k}{{0%,{pct(t1, T)}{{opacity:1}}"
                       f"{pct(t1 + 0.001, T)},{pct(respawn, T)}{{opacity:0}}"
                       f"{pct(respawn + 0.001, T)},100%{{opacity:1}}}}")
        elif s == 0:
            continue
        else:
            css.append(f"@keyframes {k}{{0%,{pct(max(t0 - 0.001, 0), T)}{{opacity:0}}"
                       f"{pct(t0, T)},{pct(t1, T)}{{opacity:1}}{pct(t1 + 0.001, T)},100%{{opacity:0}}}}")
        svg.append(f'<text class="a rm" style="animation-name:{k}" x="{sx:.0f}" y="33" '
                   f'font-size="20" text-anchor="middle" fill="{p["text"]}" letter-spacing="1">'
                   f'{label}{s * 1000:,}</text>')
    svg.append(f'<text class="rmshow" x="{sx:.0f}" y="33" font-size="20" text-anchor="middle" '
               f'fill="{p["text"]}" letter-spacing="1" opacity="0">{label}{score * 1000:,}</text>')

    # ---- grid cells (each active day is a bounty)
    hit_of = {(e["col"], e["row"]): e for e in events}
    for d in days:
        x, y = PAD_X + d["col"] * PITCH, TOP + d["row"] * PITCH
        e = hit_of.get((d["col"], d["row"]))
        color = p["levels"][d["level"]]
        if not e:
            svg.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                       f'rx="2" fill="{color}"/>')
            continue
        k = f"c{d['col']}_{d['row']}"
        h = e["hit"]
        back = respawn + (d["col"] / cols) * 0.9
        css.append(
            f"@keyframes {k}{{0%,{pct(h - 0.002, T)}{{fill:{color}}}"
            f"{pct(h, T)}{{fill:{p['flash']}}}{pct(h + 0.08, T)}{{fill:{p['boom']}}}"
            f"{pct(h + 0.22, T)},{pct(back, T)}{{fill:{p['empty']}}}"
            f"{pct(back + 0.3, T)},100%{{fill:{color}}}}}")
        svg.append(f'<rect class="a" style="animation-name:{k}" x="{x}" y="{y}" '
                   f'width="{CELL}" height="{CELL}" rx="2" fill="{color}"/>')

    # ---- lasers + star-burst explosions
    for i, e in enumerate(events):
        x = cx(e["col"])
        y0, y1 = ship_y - 14, cy(e["row"])
        f0, h = e["fire"], e["hit"]
        k = f"l{i}"
        css.append(
            f"@keyframes {k}{{0%,{pct(f0 - 0.001, T)}{{opacity:0;transform:translateY(0)}}"
            f"{pct(f0, T)}{{opacity:1;transform:translateY(0)}}"
            f"{pct(h, T)}{{opacity:1;transform:translateY({y1 - y0:.1f}px)}}"
            f"{pct(h + 0.001, T)},100%{{opacity:0;transform:translateY({y1 - y0:.1f}px)}}}}")
        svg.append(f'<rect class="a rm" style="animation-name:{k}" x="{x-1.5:.1f}" '
                   f'y="{y0-11:.1f}" width="3" height="12" rx="1.5" fill="{p["laser"]}" opacity="0"/>')
        kb = f"b{i}"
        css.append(
            f"@keyframes {kb}{{0%,{pct(h - 0.001, T)}{{opacity:0;transform:scale(.2) rotate(0)}}"
            f"{pct(h, T)}{{opacity:1;transform:scale(.45) rotate(0)}}"
            f"{pct(h + 0.32, T)}{{opacity:0;transform:scale(1.5) rotate(25deg)}}100%{{opacity:0}}}}")
        svg.append(f'<polygon class="a fx rm" style="animation-name:{kb}" '
                   f'points="{star_points(x, y1, 10, 4)}" fill="{p["boom"]}" opacity="0"/>')

    # ---- ship: original retro fighter
    frames_css = "".join(
        f"{pct(t, T)}{{transform:translateX({col * PITCH:.1f}px)}}" for t, col in stops)
    css.append(f"@keyframes ship{{{frames_css}}}")
    body = "0,-14 4,-5 6,-1 14,5 14,9 5,7 4,11 -4,11 -5,7 -14,9 -14,5 -6,-1 -4,-5"
    ship = (f'<polygon points="{body}" fill="{p["ship"]}"/>'
            f'<polygon points="-14,5 -14,9 -9,8.5 -9,5.5" fill="{p["ship_dark"]}"/>'
            f'<polygon points="14,5 14,9 9,8.5 9,5.5" fill="{p["ship_dark"]}"/>'
            f'<rect x="-1" y="-3" width="2" height="12" fill="{p["trim"]}" opacity=".9"/>'
            f'<ellipse cx="0" cy="-4" rx="2.4" ry="4" fill="{p["canopy"]}"/>'
            f'<rect class="fx" x="-3.5" y="11" width="2.5" height="5" fill="{p["boom"]}" '
            f'style="animation:fl .16s infinite"/>'
            f'<rect class="fx" x="1" y="11" width="2.5" height="5" fill="{p["boom"]}" '
            f'style="animation:fl .16s .08s infinite"/>')
    css.append("@keyframes fl{0%,100%{opacity:1;transform:scaleY(1)}"
               "50%{opacity:.55;transform:scaleY(.5)}}")
    svg.append(f'<g class="a" style="animation-name:ship">'
               f'<g transform="translate({cx(0):.1f},{ship_y})">{ship}</g></g>')

    # ---- session title cards
    n = len(events)
    band_h = 46
    by = TOP + grid_h / 2 - band_h / 2

    def card(name, keyframes, title, sub):
        css.append(f"@keyframes {name}{{{keyframes}}}")
        stripe = "".join(
            f'<rect x="{PAD_X - 6 + j * 7}" y="{by}" width="5" height="{band_h}" fill="{c}"/>'
            for j, c in enumerate(p["stripes"]))
        svg.append(f'<g class="a rm" style="animation-name:{name}" opacity="0">'
                   f'<rect x="{PAD_X-6}" y="{by}" width="{width-2*PAD_X+12}" height="{band_h}" '
                   f'fill="{p["card"]}" opacity=".94"/>{stripe}'
                   f'<text x="{width/2:.0f}" y="{by+26}" font-size="{22 if compact else 26}" '
                   f'text-anchor="middle" fill="{p["card_text"]}" letter-spacing="3">{title}</text>'
                   f'<text x="{width/2:.0f}" y="{by+40}" font-size="12" text-anchor="middle" '
                   f'fill="{p["accent"]}" letter-spacing="2">{sub}</text></g>')

    card("open", f"0%,{pct(INTRO - 0.5, T)}{{opacity:1}}{pct(INTRO - 0.2, T)},100%{{opacity:0}}",
         f"SESSION #{n:02d}", "CONTRIB BLUES")
    card("close", f"0%,{pct(clear - 0.001, T)}{{opacity:0}}{pct(clear + 0.25, T)},"
                  f"{pct(respawn - 0.4, T)}{{opacity:1}}{pct(respawn - 0.1, T)},100%{{opacity:0}}",
         "SESSION CLEAR", "SEE YOU IN THE NEXT SESSION…")

    # ---- footer
    svg.append(f'<text x="{PAD_X}" y="{height - 13}" font-size="13" fill="{p["dim"]}" '
               f'letter-spacing="1">@{user} · {total_contrib} CONTRIBUTIONS'
               f'{"" if compact else " IN THE LAST YEAR"}</text>')

    title = f"{user}'s contribution graph as a space bounty-hunter shooter"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{title}">'
            f'<title>{title}</title><defs>{"".join(defs)}</defs>'
            f'<style>{"".join(css)}</style>{"".join(svg)}</svg>')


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
