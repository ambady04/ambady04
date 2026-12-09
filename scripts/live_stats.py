"""Render a "Live numbers" panel from public GitHub data (Ethiack-style green on teal).

Usage:
    GH_TOKEN=... python scripts/live_stats.py <login> [out.svg]
    python scripts/live_stats.py --placeholder [out.svg]   # empty-state panel, no data
    python scripts/live_stats.py --demo [out.svg]          # fake data, local preview only

Stdlib only. Big numerals are embedded glyph paths, so they render without web fonts.
Language totals cover every non-fork repo the token can read: public only with the built-in
GITHUB_TOKEN, private too with a read-only PAT. Only language names and percentages are
rendered, never repo names.
"""
from __future__ import annotations

import json
import os
import random
import sys
import urllib.request
from datetime import date, datetime, timezone

W, PAD = 900, 36
BG, LINE, PANEL = "#0b191b", "#283c40", "#112529"
GREEN, MINT, MUTED, WHITE = "#5eff88", "#98feb8", "#82988b", "#ffffff"
RED = "#ff0015"
LEVELS = [PANEL, "#154d32", "#1f7447", "#2a9b5c", GREEN]
EMPTY_TONES = [PANEL, "#133033", "#15382f", "#173f36"]
SCAN_SECONDS, TAG_COUNT = 15, 8  # seconds per full scan loop; max red tags shown
LANG_COLORS =[GREEN, "#2a9b5c", "#1f7447", "#154d32", "#283c40"]
MONO = "Consolas, 'SF Mono', 'JetBrains Mono', Menlo, 'DejaVu Sans Mono', monospace"
CELL, GAP = 12, 3

# char -> (advance, svg path) in font units, y-down. Filled in by the build step.
UPM = 2048
GLYPHS: dict = {'0': (1130, 'M565 15Q357 15 254 -96Q150 -208 150 -398V-1059Q150 -1252 255 -1362Q360 -1472 565 -1472Q771 -1472 876 -1362Q980 -1253 980 -1059V-398Q980 -205 876 -95Q771 15 565 15ZM565 -119Q708 -119 772 -194Q836 -268 836 -398V-1059Q836 -1190 772 -1264Q708 -1338 565 -1338Q422 -1338 358 -1264Q294 -1190 294 -1059V-398Q294 -268 358 -194Q422 -119 565 -119Z'), '1': (681, 'M501 -1454V0H357V-1332L90 -1165V-1316L297 -1454Z'), '2': (1058, 'M128 0V-117L675 -833Q729 -904 758 -971Q788 -1038 788 -1090V-1092Q788 -1208 721 -1272Q654 -1335 532 -1335Q418 -1335 348 -1267Q277 -1199 261 -1074V-1073H110V-1074Q137 -1262 247 -1366Q357 -1469 530 -1469Q726 -1469 833 -1370Q940 -1271 940 -1090V-1089Q940 -1021 900 -933Q861 -845 790 -753L309 -134H948V0Z'), '3': (1083, 'M526 15Q403 15 310 -28Q218 -71 162 -153Q106 -235 90 -352H235Q253 -242 329 -182Q405 -121 526 -121Q657 -121 728 -190Q799 -260 799 -387V-431Q799 -554 730 -622Q661 -689 536 -689H433V-823H536Q650 -823 712 -882Q775 -941 775 -1048V-1093Q775 -1208 710 -1270Q644 -1333 525 -1333Q424 -1333 354 -1276Q284 -1218 258 -1113H114Q145 -1283 252 -1376Q360 -1469 525 -1469Q713 -1469 816 -1370Q919 -1271 919 -1091V-1047Q919 -945 870 -870Q822 -794 733 -759Q833 -735 888 -649Q943 -563 943 -430V-386Q943 -195 834 -90Q725 15 526 15Z'), '4': (1165, 'M130 -223V-340L618 -1453H768L292 -352H1065V-223ZM787 1V-855H926V1Z'), '5': (1115, 'M556 15Q390 15 284 -80Q177 -176 150 -350V-351H294V-350Q308 -241 376 -181Q445 -121 556 -121Q682 -121 752 -192Q821 -262 821 -391V-603Q821 -727 762 -794Q703 -862 596 -862Q508 -862 436 -816Q365 -771 308 -688H182V-1454H923V-1320H326V-883Q382 -938 449 -968Q516 -998 597 -998Q773 -998 869 -894Q965 -791 965 -603V-391Q965 -198 858 -92Q751 15 556 15Z'), '6': (1051, 'M525 15Q332 15 226 -100Q120 -215 120 -424V-425Q120 -518 146 -624Q172 -730 221 -828L537 -1454H697L326 -729L327 -765Q388 -864 542 -864Q727 -864 829 -750Q931 -637 931 -430V-429Q931 -218 825 -102Q719 15 525 15ZM525 -121Q650 -121 718 -197Q787 -273 787 -412V-413Q787 -563 716 -646Q645 -728 515 -728Q395 -728 330 -646Q264 -563 264 -412V-411Q264 -273 332 -197Q401 -121 525 -121Z'), '7': (1031, 'M901 -1454V-1332L525 0H368L751 -1320H254V-1051H110V-1454Z'), '8': (1152, 'M576 15Q436 15 338 -32Q239 -79 187 -168Q135 -257 135 -384V-398Q135 -514 188 -606Q240 -698 335 -750Q254 -799 210 -882Q165 -965 165 -1067V-1082Q165 -1267 272 -1368Q380 -1469 576 -1469Q772 -1469 880 -1368Q987 -1267 987 -1082V-1067Q987 -962 942 -880Q897 -797 814 -750Q911 -698 964 -606Q1017 -514 1017 -398V-384Q1017 -257 965 -168Q913 -79 814 -32Q716 15 576 15ZM576 -116Q716 -116 792 -188Q869 -261 869 -394V-398Q869 -531 792 -604Q716 -677 576 -677Q437 -677 360 -604Q283 -531 283 -397V-392Q283 -261 360 -188Q437 -116 576 -116ZM576 -803Q706 -803 777 -874Q848 -944 848 -1073V-1087Q848 -1207 777 -1272Q706 -1338 576 -1338Q446 -1338 375 -1272Q304 -1206 304 -1086V-1071Q304 -944 375 -874Q446 -803 576 -803Z'), '9': (1051, 'M359 0 725 -722 724 -686Q701 -639 638 -618Q576 -597 499 -597Q328 -597 224 -714Q120 -830 120 -1023V-1024Q120 -1236 226 -1352Q333 -1469 526 -1469Q719 -1469 825 -1352Q931 -1234 931 -1019V-1018Q931 -929 905 -826Q879 -722 829 -623L519 0ZM526 -733Q651 -733 719 -811Q787 -889 787 -1031V-1032Q787 -1175 719 -1254Q651 -1333 526 -1333Q401 -1333 332 -1254Q264 -1175 264 -1031V-1030Q264 -888 332 -810Q401 -733 526 -733Z'), ',': (464, 'M150 272V-164H314V90Z')}

QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      nodes { languages(first: 8, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""


def fetch(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-live-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:  # explicit timeout
        payload = json.load(resp)
    user = (payload.get("data") or {}).get("user")
    if "errors" in payload or not user:
        raise SystemExit(f"GraphQL error: {payload.get('errors', 'user not found')}")
    cal = user["contributionsCollection"]["contributionCalendar"]
    langs: dict[str, int] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            langs[edge["node"]["name"]] = langs.get(edge["node"]["name"], 0) + edge["size"]
    return {"calendar": cal, "prs": user["pullRequests"]["totalCount"], "langs": langs}


def demo() -> dict:
    rnd = random.Random(3)
    weeks = [
        {"contributionDays": [{"date": date.fromordinal(date.today().toordinal() - (52 - w) * 7 + d).isoformat(), "contributionCount": rnd.choice([0] * 14 + [1, 2, 4, 7]), "weekday": d} for d in range(7)]}
        for w in range(53)
    ]
    total = sum(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    return {"calendar": {"totalContributions": total, "weeks": weeks}, "prs": 31, "langs": {"Python": 500, "TypeScript": 420, "JavaScript": 120, "CSS": 60, "HTML": 30}}


def streaks(weeks: list) -> tuple[int, int]:
    days = [d for w in weeks for d in w["contributionDays"]]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    current, i = 0, len(days) - 1
    if i >= 0 and days[i]["contributionCount"] == 0:
        i -= 1  # today may not have a commit yet
    while i >= 0 and days[i]["contributionCount"] > 0:
        current += 1
        i -= 1
    return current, longest


def level(count: int, peak: int) -> int:
    if count <= 0 or peak <= 0:
        return 0
    return min(4, 1 + (4 * (count - 1)) // peak)  # quartiles of the busiest day


def num(text: str, x: float, y: float, size: float, fill: str) -> str:
    s, out = size / UPM, []
    for ch in text:
        adv, d = GLYPHS.get(ch, (UPM // 2, ""))
        if d:
            out.append(f'<path transform="translate({x:.1f} {y}) scale({s:.5f})" d="{d}"/>')
        x += adv * s - size * 0.02
    return f'<g fill="{fill}">{"".join(out)}</g>'


def text(s: str, x: float, y: float, fill: str, size: int = 10, anchor: str = "start", ls: float = 0, bold: bool = False) -> str:
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    weight = 'font-weight="700"' if bold else ""
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{MONO}" font-size="{size}" text-anchor="{anchor}" '
            f'letter-spacing="{ls}" {weight}>{s}</text>')


def frame(h: int, body: str, title: str, css: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{title}">'
        f'<title>{title}</title><style>{css}@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>'
        f'<defs><clipPath id="c"><rect width="{W}" height="{h}" rx="20"/></clipPath>'
        f'<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{GREEN}" stop-opacity=".55"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient></defs>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{h}" fill="{BG}"/>{body}</g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="20" fill="none" stroke="{LINE}"/></svg>\n'
    )


def scan_game(weeks: list, peak: int, gx: int, top: int) -> tuple[str, str]:
    """Security-scanner animation: a scan line sweeps the grid, each commit day is 'detected' as it passes."""
    cells = {}
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            cells[(wi, d["weekday"])] = (d["contributionCount"], d["date"])
    ncols = len(weeks)
    lit = sorted(k for k, (n, _) in cells.items() if n > 0)
    total = sum(n for n, _ in cells.values())
    T = float(SCAN_SECONDS)
    sweep_frac = 0.9
    gw, gh = ncols * (CELL + GAP) - GAP, 7 * (CELL + GAP) - GAP
    px = lambda c, r: (gx + c * (CELL + GAP), top + r * (CELL + GAP))
    pct = lambda sec: 100 * sec / T
    t_of = lambda c: T * sweep_frac * c / max(ncols - 1, 1)  # moment the scan line reaches column c
    flash_w = 0.9 / T * 100
    css = [
        f"@keyframes scan{{0%{{transform:translateX(0);opacity:0}}2%{{opacity:1}}{sweep_frac * 100 - 1:.1f}%{{opacity:1}}{sweep_frac * 100:.1f}%{{transform:translateX({gw}px);opacity:0}}100%{{transform:translateX({gw}px);opacity:0}}}}",
        f".scanline{{opacity:0;animation:scan {T:.0f}s linear infinite}}",
        f"@keyframes hf{{0%{{opacity:.9;transform:scale(1.6)}}{flash_w:.3f}%{{opacity:0;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}",
        f"@keyframes hr{{0%{{opacity:.9;transform:scale(.6)}}{flash_w * 1.6:.3f}%{{opacity:0;transform:scale(3)}}100%{{opacity:0;transform:scale(3)}}}}",
        f".hf{{fill:{WHITE};opacity:0;transform-box:fill-box;transform-origin:center;animation:hf {T:.0f}s linear infinite}}",
        f".hr{{fill:none;stroke:{MINT};stroke-width:1.5;opacity:0;transform-box:fill-box;transform-origin:center;animation:hr {T:.0f}s linear infinite}}",
    ]
    out = []
    # base layer: every cell as a dim layered tone (undiscovered)
    for (c, r), (n, d) in sorted(cells.items()):
        x, y = px(c, r)
        tone = EMPTY_TONES[sum(map(ord, d)) % len(EMPTY_TONES)]
        out.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{tone}"><title>{n} on {d}</title></rect>')
        out.append(f'<rect x="{x + 3}" y="{y + 3}" width="{CELL - 6}" height="{CELL - 6}" rx="1.5" fill="{GREEN}" fill-opacity=".06"/>')
    # detected commits: revealed (and kept) once the scan line passes their column
    for c in sorted({c for c, _ in lit}):
        p = pct(t_of(c))
        css.append(f"@keyframes r{c}{{0%,{p:.3f}%{{opacity:0}}{p + 0.01:.3f}%,100%{{opacity:1}}}}")
    for c, r in lit:
        n = cells[(c, r)][0]
        x, y = px(c, r)
        out.append(
            f'<g style="animation:r{c} {T:.0f}s linear infinite">'
            f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{LEVELS[level(n, peak)]}"/>'
            f'<rect x="{x + 3}" y="{y + 3}" width="{CELL - 6}" height="{CELL - 6}" rx="1.5" fill="{MINT}" fill-opacity=".35"/></g>'
        )
        delay = t_of(c)
        out.append(f'<rect class="hf" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" style="animation-delay:{delay:.2f}s"/>')
        out.append(f'<circle class="hr" cx="{x + CELL / 2}" cy="{y + CELL / 2}" r="{CELL / 2}" style="animation-delay:{delay:.2f}s"/>')
    # red finding tags on the busiest days (kept apart so they never overlap)
    chosen: list[tuple[int, int]] = []
    for c, r in sorted(lit, key=lambda k: (-cells[k][0], k[0])):
        if len(chosen) < TAG_COUNT and all(abs(c - c2) >= 5 for c2, _ in chosen):
            chosen.append((c, r))
    for k, (c, r) in enumerate(chosen):
        n = cells[(c, r)][0]
        label = f"{n} COMMIT{'S' if n != 1 else ''}"
        w = len(label) * 5.7 + 30
        x, y = px(c, r)
        tx = min(max(x + CELL / 2 - w / 2, gx), gx + gw - w)
        ty = y + CELL + 5 if r < 3 else y - 23
        a = pct(t_of(c))
        b = min(pct(t_of(c) + 1.8), 98.0)
        css.append(f"@keyframes t{k}{{0%,{a:.3f}%{{opacity:0;transform:translateY(5px)}}{a + 0.8:.3f}%{{opacity:1;transform:translateY(0)}}{b:.3f}%{{opacity:1;transform:translateY(0)}}{b + 0.8:.3f}%,100%{{opacity:0;transform:translateY(0)}}}}")
        out.append(
            f'<g style="opacity:0;animation:t{k} {T:.0f}s linear infinite"><rect x="{tx:.1f}" y="{ty}" width="{w:.1f}" height="18" rx="3" fill="{RED}"/>'
            f'<rect x="{tx + 7:.1f}" y="{ty + 6}" width="6" height="6" rx="1" fill="none" stroke="{WHITE}" stroke-width="1.4"/>'
            + text(label, round(tx + 20, 1), ty + 12.5, WHITE, 9, ls=0.6, bold=True) + '</g>'
        )
    # scan line with a fading trail, clipped to the grid
    out.append(
        f'<clipPath id="gridclip"><rect x="{gx}" y="{top - 4}" width="{gw}" height="{gh + 8}"/></clipPath>'
        f'<linearGradient id="trail" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset="1" stop-color="{GREEN}" stop-opacity=".32"/></linearGradient>'
        f'<g clip-path="url(#gridclip)"><g transform="translate({gx} {top - 4})"><g class="scanline">'
        f'<rect x="-80" y="0" width="80" height="{gh + 8}" fill="url(#trail)"/>'
        f'<rect x="-1" y="0" width="2" height="{gh + 8}" fill="{MINT}"/></g></g></g>'
    )
    # live counter (steps up as columns are scanned) and status line
    cols = sorted({c for c, _ in lit})
    steps, cum = [(0.0, 0)], 0
    for c in cols:
        cum += sum(cells[(c, r)][0] for r in range(7) if (c, r) in cells and cells[(c, r)][0] > 0)
        steps.append((t_of(c), cum))
    for i, (start, val) in enumerate(steps):
        end = steps[i + 1][0] if i + 1 < len(steps) else T
        s, e = pct(start), pct(end)
        if i == 0 and len(steps) > 1:
            css.append(f"@keyframes n{i}{{0%,{e:.3f}%{{opacity:1}}{e + 0.01:.3f}%,100%{{opacity:0}}}}")
        elif i == len(steps) - 1 and i > 0:
            css.append(f"@keyframes n{i}{{0%,{s:.3f}%{{opacity:0}}{s + 0.01:.3f}%,100%{{opacity:1}}}}")
        elif i > 0:
            css.append(f"@keyframes n{i}{{0%,{s:.3f}%{{opacity:0}}{s + 0.01:.3f}%,{e:.3f}%{{opacity:1}}{e + 0.01:.3f}%,100%{{opacity:0}}}}")
        last = i == len(steps) - 1
        anim = f'animation:n{i} {T:.0f}s linear infinite' if len(steps) > 1 else ""
        base = "" if last else "opacity:0;"
        out.append(
            f'<g style="{base}{anim}">'
            + text(f"COMMITS FOUND {val:,} / {total:,}", W - PAD, top - 36, WHITE, 10, "end", 1.4, True) + "</g>"
        )
    sy = top + 7 * (CELL + GAP) + 58
    stop = sweep_frac * 100
    css.append(f"@keyframes st1{{0%,{stop - 0.1:.1f}%{{opacity:1}}{stop:.1f}%,100%{{opacity:0}}}}")
    css.append(f"@keyframes st2{{0%,{stop - 0.1:.1f}%{{opacity:0}}{stop:.1f}%,100%{{opacity:1}}}}")
    out.append(f'<g style="opacity:0;animation:st1 {T:.0f}s linear infinite">' + text("STATUS: SCANNING...", PAD, sy, GREEN, 9, ls=1.4) + "</g>")
    out.append(f'<g style="animation:st2 {T:.0f}s linear infinite">' + text("STATUS: SCAN COMPLETE", PAD, sy, MINT, 9, ls=1.4) + "</g>")
    return "".join(out), "".join(css)


def render(data: dict) -> str:
    cal = data["calendar"]
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    current, longest = streaks(weeks)
    peak = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0)
    out = []

    # headline numbers
    items = [(f"{total:,}", "Contributions / last 12 months", GREEN), (str(current), "Current streak / days", WHITE),
             (str(longest), "Longest streak / days", WHITE), (str(data["prs"]), "Pull requests / all time", WHITE)]
    cw = (W - 2 * PAD - 3 * 14) / 4
    for i, (v, lab, col) in enumerate(items):
        x = PAD + i * (cw + 14)
        out.append(f'<line x1="{x:.1f}" y1="30" x2="{x + cw:.1f}" y2="30" stroke="{LINE}"/>')
        out.append(num(v, x, 98, 64, col))
        out.append(text(lab.upper(), x, 124, MUTED, 9, ls=1.4))

    # contribution heatmap with a sweeping ship
    top, gx = 222, PAD
    out.append(text("SECURITY SCAN / FINDING COMMITS", PAD, 186, MUTED, 10, ls=2.4))
    # month labels
    last_m = None
    for wi, wk in enumerate(weeks):
        days = wk["contributionDays"]
        m = date.fromisoformat(days[0]["date"]).month if days else None
        if m is not None and m != last_m:
            if wi < len(weeks) - 2:
                out.append(text(date(2000, m, 1).strftime("%b").upper(), gx + wi * (CELL + GAP), 210, MUTED, 9, ls=1.2))
            last_m = m
    grid_w = len(weeks) * (CELL + GAP)
    grid_bottom = top + 7 * (CELL + GAP)
    game_svg, game_css = scan_game(weeks, peak, gx, top)
    out.append(game_svg)
    ly = grid_bottom + 48
    lx = W - PAD - (5 * (CELL + GAP)) - 60
    out.append(text("LESS", lx, ly + 10, MUTED, 9, "end", 1.2))
    for i, c in enumerate(LEVELS):
        out.append(f'<rect x="{lx + 8 + i * (CELL + GAP)}" y="{ly}" width="{CELL}" height="{CELL}" rx="3" fill="{c}"/>')
    out.append(text("MORE", lx + 14 + 5 * (CELL + GAP), ly + 10, MUTED, 9, ls=1.2))

    # languages
    langs = sorted(data["langs"].items(), key=lambda kv: -kv[1])[:5]
    tot = sum(v for _, v in langs) or 1
    ty = 436
    out.append(text("MOST USED LANGUAGES", PAD, ty, MUTED, 10, ls=2.4))
    x, bw = PAD, W - 2 * PAD
    for i, (name, v) in enumerate(langs):
        w = max(8.0, bw * v / tot - 4)
        out.append(f'<rect x="{x:.1f}" y="{ty + 16}" width="{w:.1f}" height="14" rx="7" fill="{LANG_COLORS[i]}"/>')
        x += w + 4
    for i, (name, v) in enumerate(langs):
        lx2, ly2 = PAD + (i % 3) * 300, ty + 56 + (i // 3) * 26
        out.append(f'<circle cx="{lx2 + 5}" cy="{ly2 - 4}" r="5" fill="{LANG_COLORS[i]}"/>')
        out.append(text(name, lx2 + 18, ly2, WHITE, 12, bold=True))
        out.append(text(f"{100 * v / tot:.1f}%", lx2 + 24 + 7.4 * len(name), ly2, MUTED, 12))

    foot = 548
    out.append(f'<line x1="{PAD}" y1="{foot}" x2="{W - PAD}" y2="{foot}" stroke="{LINE}"/>')
    out.append(text(f"LIVE FROM GITHUB / AUTO-REFRESHED DAILY / LAST UPDATE {datetime.now(timezone.utc):%d-%m-%Y}", PAD, foot + 26, MUTED, 9, ls=1.4))
    css = game_css
    return frame(584, "".join(out), f"Live numbers: {total} contributions, {current} day streak, {data['prs']} pull requests", css)


def placeholder() -> str:
    body = (text("LIVE NUMBERS / WARMING UP", PAD, 60, GREEN, 12, ls=2.4)
            + text("Run the 'live stats' workflow once (Actions tab, Run workflow).", PAD, 92, MUTED, 12)
            + text("This panel then refreshes daily from public GitHub data.", PAD, 112, MUTED, 12))
    return frame(150, body, "Live numbers: waiting for the first workflow run")


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        raise SystemExit(__doc__)
    default = "assets/live-numbers.svg"
    if argv[1] == "--placeholder":
        svg, out = placeholder(), argv[2] if len(argv) > 2 else default
    elif argv[1] == "--demo":
        svg, out = render(demo()), argv[2] if len(argv) > 2 else "live-demo.svg"
    else:
        token = os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("GH_TOKEN is not set")
        svg, out = render(fetch(argv[1], token)), argv[2] if len(argv) > 2 else default
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
