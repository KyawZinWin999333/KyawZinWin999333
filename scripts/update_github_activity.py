"""Build a readable activity card from GitHub API data or a local snapshot.

Usage: python scripts/update_github_activity.py --snapshot assets/github-activity.json
       GITHUB_TOKEN=... python scripts/update_github_activity.py
The token is provided by the optional GitHub Actions manual workflow.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import urllib.request
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
USERNAME = "KyawZinWin999333"


def previous_months(today: dt.date) -> list[str]:
    i = today.year * 12 + today.month - 1
    return [f"{(n // 12):04d}-{(n % 12) + 1:02d}" for n in range(i - 11, i + 1)]


def request(url: str, token: str, payload=None):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "KyawZinWin-GitHubProfile",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    req = urllib.request.Request(url, headers=headers, data=data)
    with urllib.request.urlopen(req, timeout=35) as response:
        return json.load(response)


def fetch_snapshot(token: str) -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    try:
        start = now.replace(year=now.year - 1)
    except ValueError:
        start = now.replace(year=now.year - 1, day=28)
    query = """
      query Activity($login: String!, $from: DateTime!, $to: DateTime!) {
        user(login: $login) {
          contributionsCollection(from: $from, to: $to) {
            contributionCalendar {
              totalContributions
              weeks { contributionDays { date contributionCount } }
            }
          }
        }
      }
    """
    variables = {"login": USERNAME, "from": start.isoformat().replace("+00:00", "Z"),
                 "to": now.isoformat().replace("+00:00", "Z")}
    response = request("https://api.github.com/graphql", token,
                       {"query": query, "variables": variables})
    if response.get("errors"):
        raise RuntimeError("GitHub GraphQL did not return contribution data.")
    calendar = response["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    counts = Counter()
    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            counts[item["date"][:7]] += int(item["contributionCount"])
    profile = request(f"https://api.github.com/users/{USERNAME}", token)
    return {
        "as_of": today.isoformat(),
        "public_repositories": int(profile["public_repos"]),
        "rolling_year_contributions": int(calendar["totalContributions"]),
        "months": [{"month": m, "count": counts[m]} for m in previous_months(today)],
    }


def render(snapshot: dict) -> str:
    date = dt.date.fromisoformat(snapshot["as_of"])
    months = snapshot["months"]
    expected = previous_months(date)
    if [m["month"] for m in months] != expected:
        raise ValueError("Expected 12 ordered calendar months ending in as_of month.")
    all_counts = [snapshot["public_repositories"], snapshot["rolling_year_contributions"], *[m["count"] for m in months]]
    if any(not isinstance(n, int) or n < 0 for n in all_counts):
        raise ValueError("Invalid counts.")
    current = months[-1]
    max_count = max(1, *(m["count"] for m in months))
    top = max(4, int(math.ceil(max_count * 1.12 / 4)) * 4)
    labels = [
        (snapshot["rolling_year_contributions"], "CONTRIBUTIONS · LAST YEAR"),
        (snapshot["public_repositories"], "PUBLIC REPOSITORIES"),
        (current["count"], f"{date.strftime('%b').upper()} CONTRIBUTIONS · TO DATE"),
    ]
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="402" viewBox="0 0 1200 402" role="img" aria-labelledby="title desc">',
        '<title id="title">GitHub activity</title>',
        f'<desc id="desc">{snapshot["rolling_year_contributions"]} contributions in the last year; {snapshot["public_repositories"]} public repositories; contribution chart for the most recent 12 calendar months. Updated {date.isoformat()}.</desc>',
        '<rect x="1" y="1" width="1198" height="400" rx="18" fill="#101d2b" stroke="#263d4d" stroke-width="2"/>',
        '<g font-family="Inter, Arial, sans-serif">',
        '<text x="32" y="42" fill="#edf5f6" font-weight="700" font-size="24">GitHub activity</text>',
        f'<text x="1168" y="41" fill="#a9c5cf" text-anchor="end" font-size="15">Updated {date.strftime("%d %b %Y")}</text>',
    ]
    for i, (value, label) in enumerate(labels):
        x=32+i*382
        elements.extend([
            f'<rect x="{x}" y="60" width="372" height="112" rx="10" fill="#172b38" stroke="#284652"/>',
            f'<text x="{x+18}" y="87" fill="#bed4d9" font-size="14" font-weight="600">{label}</text>',
            f'<text x="{x+18}" y="135" fill="#7ce8c8" font-size="42" font-weight="700">{value:,}</text>',
        ])
    elements.extend([
        '<text x="32" y="208" fill="#edf5f6" font-size="16" font-weight="600">Monthly contributions</text>',
        '<text x="1168" y="208" fill="#a9c5cf" font-size="13" text-anchor="end">Most recent 12 calendar months</text>',
    ])
    left, right, y0, ytop = 68, 1168, 355, 228
    for v in (0, top//2, top):
        y=y0-(y0-ytop)*v/top
        elements.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#314b5a" stroke-width="1"/>')
        elements.append(f'<text x="53" y="{y+5:.1f}" text-anchor="end" font-size="13" fill="#93b4bf">{v}</text>')
    step=(right-left)/12
    for i,m in enumerate(months):
        x=left+step*i+step/2
        v=m["count"]
        h=(y0-ytop)*v/top
        fill="#7ce8c8" if i==11 else "#427f91"
        if v:
            elements.append(f'<rect x="{x-25:.1f}" y="{y0-h:.1f}" width="50" height="{h:.1f}" rx="4" fill="{fill}"/>')
            elements.append(f'<text x="{x:.1f}" y="{min(y0-h-7,y0-13):.1f}" text-anchor="middle" font-size="14" font-weight="600" fill="#d9f3ec">{v}</text>')
        else:
            elements.append(f'<line x1="{x-23:.1f}" y1="{y0-1}" x2="{x+23:.1f}" y2="{y0-1}" stroke="#426374" stroke-width="2"/>')
        month=dt.date.fromisoformat(m["month"]+"-01").strftime("%b")
        elements.append(f'<text x="{x:.1f}" y="380" text-anchor="middle" font-size="13" fill="#b5cfd6">{month}</text>')
    elements.extend(['</g>', '</svg>'])
    return "\n".join(elements)+"\n"


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=pathlib.Path)
    args=parser.parse_args()
    if args.snapshot:
        snapshot=json.loads(args.snapshot.read_text(encoding="utf-8"))
    else:
        token=os.environ.get("GITHUB_TOKEN")
        if not token:
            parser.error("GITHUB_TOKEN is required for online refresh")
        snapshot=fetch_snapshot(token)
    svg=render(snapshot) # validate before changing files
    OUT.mkdir(exist_ok=True)
    (OUT/"github-activity.json").write_text(json.dumps(snapshot,indent=2)+"\n",encoding="utf-8")
    (OUT/"github-activity.svg").write_text(svg,encoding="utf-8")
    print("Updated assets/github-activity.svg")


if __name__ == "__main__":
    main()
