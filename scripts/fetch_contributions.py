"""
Fetches the contribution calendar for GITHUB_USERNAME and writes
data/contributions.json.

When a GitHub token is available (GITHUB_TOKEN or GH_TOKEN) and belongs to
GITHUB_USERNAME, the GraphQL API is used so private contributions are
included — this matches the profile contribution graph. Without a matching
token, the script falls back to GitHub's public HTML fragment, which only
shows public contributions.
"""
import json
import os
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

USERNAME = os.environ.get("GITHUB_USERNAME", "aneeqakazmi137")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
URL = f"https://github.com/users/{USERNAME}/contributions"
OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "contributions.json")

LEVELS = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

GRAPHQL_QUERY = """
query {
  viewer {
    login
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""


def fetch_graphql():
    """Return days from the authenticated GraphQL API, or None if unavailable."""
    if not TOKEN:
        return None
    try:
        resp = requests.post(
            "https://api.github.com/graphql",
            json={"query": GRAPHQL_QUERY},
            headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        resp.raise_for_status()
        viewer = resp.json().get("data", {}).get("viewer")
    except (requests.RequestException, ValueError):
        return None
    if not viewer or viewer.get("login", "").lower() != USERNAME.lower():
        # Token belongs to another account (e.g. github-actions bot) -> fall back.
        return None
    weeks = viewer["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = []
    for week in weeks:
        for d in week["contributionDays"]:
            days.append(
                {
                    "date": d["date"],
                    "level": LEVELS.get(d["contributionLevel"], 0),
                    "count": int(d["contributionCount"]),
                }
            )
    days.sort(key=lambda x: x["date"])
    return days or None


def fetch_html():
    resp = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    resp.raise_for_status()
    return resp.text


def parse_days(html):
    soup = BeautifulSoup(html, "html.parser")
    cells = soup.find_all("td", class_="ContributionCalendar-day")

    days = []
    for cell in cells:
        d = cell.get("data-date")
        level = cell.get("data-level")
        if d is None or level is None:
            continue

        count = 0
        tooltip = soup.find("tool-tip", attrs={"for": cell.get("id")})
        if tooltip:
            m = re.search(r"(\d+)\s+contribution", tooltip.text)
            if m:
                count = int(m.group(1))

        days.append({"date": d, "level": int(level), "count": count})

    days.sort(key=lambda x: x["date"])
    return days


def compute_stats(days):
    # Use the calendar as GitHub returns it (it ends today in the user's timezone).
    past = days

    total = sum(d["count"] for d in past)

    # current streak: consecutive days with count > 0 ending today or yesterday.
    # The last calendar day is today, so if it has no contributions yet, skip it.
    current_streak = 0
    current_start = None
    current_end = None
    walk = list(past)
    if walk and walk[-1]["count"] == 0:
        walk = walk[:-1]
    for d in reversed(walk):
        if d["count"] > 0:
            current_streak += 1
            current_start = d["date"]
            if current_end is None:
                current_end = d["date"]
        else:
            break

    # longest streak anywhere in the window
    longest_streak = 0
    longest_start = None
    longest_end = None
    running = 0
    run_start = None
    for d in past:
        if d["count"] > 0:
            running += 1
            if running == 1:
                run_start = d["date"]
            if running > longest_streak:
                longest_streak = running
                longest_start = run_start
                longest_end = d["date"]
        else:
            running = 0

    best_day = max(past, key=lambda x: x["count"]) if past else None

    return {
        "total_contributions": total,
        "current_streak": current_streak,
        "current_streak_start": current_start,
        "current_streak_end": current_end,
        "longest_streak": longest_streak,
        "longest_streak_start": longest_start,
        "longest_streak_end": longest_end,
        "best_day": best_day,
        "generated_on": date.today().isoformat(),
    }


def main():
    days = fetch_graphql()
    source = "GraphQL (includes private contributions)"
    if days is None:
        if os.environ.get("REQUIRE_TOKEN") == "1":
            raise SystemExit(
                "No valid GITHUB_TOKEN for " + USERNAME + ". "
                "Set the PROFILE_TOKEN secret so private contributions are included."
            )
        days = parse_days(fetch_html())
        source = "public HTML (public contributions only)"
    stats = compute_stats(days)

    payload = {"username": USERNAME, "days": days, "stats": stats}

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w") as f:
        json.dump(payload, f, indent=2)

    print(f"Source: {source}")
    print(f"Wrote {len(days)} days, {stats['total_contributions']} total contributions -> {OUT_PATH}")


if __name__ == "__main__":
    main()
