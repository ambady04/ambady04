"""Render the GitHub contribution calendar as a themed SVG (Ethiack-style green on teal).

Usage:
    GH_TOKEN=... python scripts/contrib_graph.py <login> [out.svg]
    python scripts/contrib_graph.py --demo [out.svg]    # fake data, local preview only

Stdlib only. Reads public contribution counts through the GitHub GraphQL API.
"""
from __future__ import annotations

import json
import os
import random
import sys
import urllib.request
from datetime import date

W = 900
BG, LINE, PANEL = "#0b191b", "#283c40", "#112529"
GREEN, MUTED, TXT = "#5eff88", "#82988b", "#c8ffd9"
LEVELS = [PANEL, "#154d32", "#1f7447", "#2a9b5c", GREEN]
MONO = "Consolas, 'SF Mono', 'JetBrains Mono', Menlo, 'DejaVu Sans Mono', monospace"
CELL, GAP = 12, 3
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}
"""


def fetch(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-contrib-graph"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:  # explicit timeout
        payload = json.load(resp)
    if "errors" in payload or not payload.get("data", {}).get("user"):
        raise SystemExit(f"GraphQL error: {payload.get('errors', 'user not found')}")
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def demo() -> dict:
    rnd = random.Random(3)
    weeks = []
    for w in range(53):
        days = [{"date": f"2026-01-{(w % 28) + 1:02d}", "contributionCount": rnd.choice([0, 0, 0, 1, 2, 4, 7, 12]), "weekday": d} for d in range(7)]
        weeks.append({"contributionDays": days})
    return {"totalContributions": sum(d["contributionCount"] for w in weeks for d in w["contributionDays"]), "weeks": weeks}


def level(count: int, peak: int) -> int:
    if count <= 0 or peak <= 0:
        return 0
    return min(4, 1 + (4 * (count - 1)) // peak)  # quartiles of the busiest day


def render(cal: dict) -> str:
    weeks = cal["weeks"]
    peak = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0)
    left, top = 56, 78
    grid_w = len(weeks) * (CELL + GAP)
    h = top + 7 * (CELL + GAP) + 52
    cells, months, last_month = [], [], None
    for wi, wk in enumerate(weeks):
        x = left + wi * (CELL + GAP)
        days = wk["contributionDays"]
        if days:
            m = date.fromisoformat(days[0]["date"]).month if days[0]["date"][4] == "-" else None
            if m is not None and m != last_month and wi < len(weeks) - 2:
                months.append((x, date(2000, m, 1).strftime("%b")))
                last_month = m
        for d in days:
            y = top + d["weekday"] * (CELL + GAP)
            lv = level(d["contributionCount"], peak)
            n = d["contributionCount"]
            cells.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{LEVELS[lv]}">'
                f'<title>{n} contribution{"s" if n != 1 else ""} on {d["date"]}</title></rect>'
            )
    txt = lambda s, x, y, fill, size=11, anchor="start", extra="": (
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="{MONO}" font-size="{size}" text-anchor="{anchor}" {extra}>{s}</text>'
    )
    out = [txt("Contributions.log", 28, 36, GREEN, 13), txt(f'{cal["totalContributions"]:,} contributions in the last year', W - 28, 36, MUTED, 12, "end")]
    out.append(f'<line x1="0" y1="52" x2="{W}" y2="52" stroke="{LINE}"/>')
    out += [txt(m, x, 72, MUTED, 10) for x, m in months]
    out += [txt(lbl, 28, top + i * (CELL + GAP) + 10, MUTED, 10) for i, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    out += cells
    ly = h - 20
    lx = W - 28 - (5 * (CELL + GAP)) - 70
    out.append(txt("Less", lx, ly + 10, MUTED, 10, "end"))
    for i, c in enumerate(LEVELS):
        out.append(f'<rect x="{lx + 8 + i * (CELL + GAP)}" y="{ly}" width="{CELL}" height="{CELL}" rx="3" fill="{c}"/>')
    out.append(txt("More", lx + 14 + 5 * (CELL + GAP), ly + 10, MUTED, 10))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="GitHub contribution graph: {cal["totalContributions"]} contributions in the last year">'
        f'<title>GitHub contributions</title>'
        f'<clipPath id="c"><rect width="{W}" height="{h}" rx="20"/></clipPath>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{h}" fill="{BG}"/>{"".join(out)}</g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="20" fill="none" stroke="{LINE}"/></svg>\n'
    )


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        raise SystemExit(__doc__)
    if argv[1] == "--demo":
        cal, out = demo(), argv[2] if len(argv) > 2 else "contributions-demo.svg"
    else:
        token = os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("GH_TOKEN is not set")
        cal, out = fetch(argv[1], token), argv[2] if len(argv) > 2 else "assets/contributions.svg"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(cal))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
