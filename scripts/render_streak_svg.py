"""
Reads data/contributions.json and writes streak-card.svg — a local streak
card in the cosmic palette. Uses the same data as contrib-heatmap.svg, so it
never depends on a third-party service and never goes stale on its own.
"""
import json
import os
from datetime import datetime

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "contributions.json")
OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "streak-card.svg")

BG_PANEL = "#26264C"
BORDER = "#724972"
LABEL = "#B199DB"
NUM = "#E9CCD3"
RANGE = "#8A8AB0"

WIDTH = 495
HEIGHT = 195


def short_date(iso):
    if not iso:
        return ""
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.strftime('%b')} {d.day}"


def date_range(start, end):
    if not start or not end:
        return "No streak"
    if start == end:
        return short_date(start)
    return f"{short_date(start)} - {short_date(end)}"


def column(cx, number, label, range_text, delay):
    return f"""
    <g transform="translate({cx}, 0)">
      <text x="0" y="74" text-anchor="middle" fill="{NUM}" font-size="28" font-weight="700" class="fade" style="animation-delay:{delay:.2f}s">{number}</text>
      <text x="0" y="102" text-anchor="middle" fill="{LABEL}" font-size="14" class="fade" style="animation-delay:{delay + 0.1:.2f}s">{label}</text>
      <text x="0" y="126" text-anchor="middle" fill="{RANGE}" font-size="12" class="fade" style="animation-delay:{delay + 0.2:.2f}s">{range_text}</text>
    </g>"""


def build_svg(payload):
    stats = payload["stats"]
    first = payload["days"][0]["date"] if payload["days"] else None
    last = payload["days"][-1]["date"] if payload["days"] else None

    total_range = f"{short_date(first)} - Present" if first else ""

    current = stats.get("current_streak", 0)
    current_range = date_range(
        stats.get("current_streak_start"), stats.get("current_streak_end")
    )

    longest = stats.get("longest_streak", 0)
    longest_range = date_range(
        stats.get("longest_streak_start"), stats.get("longest_streak_end")
    )

    cols = (
        column(82.5, stats.get("total_contributions", 0), "Total Contributions", total_range, 0.1)
        + column(247.5, current, "Current Streak", current_range, 0.3)
        + column(412.5, longest, "Longest Streak", longest_range, 0.5)
    )

    svg = f"""<svg viewBox="0 0 {WIDTH} {HEIGHT}" xmlns="http://www.w3.org/2000/svg" font-family="'Segoe UI', Ubuntu, sans-serif">
  <style>
    .fade {{ opacity: 0; animation: fadein 0.5s linear forwards; }}
    @keyframes fadein {{ to {{ opacity: 1; }} }}
  </style>
  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="10"
        fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>
  <line x1="165" y1="45" x2="165" y2="140" stroke="{BORDER}" stroke-width="1"/>
  <line x1="330" y1="45" x2="330" y2="140" stroke="{BORDER}" stroke-width="1"/>
  {cols}
  <text x="{WIDTH / 2}" y="170" text-anchor="middle" fill="{RANGE}" font-size="10">last year, updated {stats.get('generated_on', '')}</text>
</svg>
"""
    return svg


def main():
    with open(DATA_PATH) as f:
        payload = json.load(f)
    svg = build_svg(payload)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
