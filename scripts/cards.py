"""Draw the profile's stats and top-languages cards as SVGs in dist/."""
import json
import os
import sys
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount } }
      }
    }
    repositories(first: 100, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        isFork
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

THEMES = {
    "": {"bg": "#ffffff", "border": "#d0d7de", "title": "#0078D4", "text": "#333333"},
    "-dark": {"bg": "#0d1117", "border": "#30363d", "title": "#4aa8ff", "text": "#c9d1d9"},
}


def fetch(login, token):
    user, repos, after = None, [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": login, "after": after}})
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=body.encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            sys.exit(f"GitHub API error: {result['errors']}")
        user = result["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return user, repos
        after = page["pageInfo"]["endCursor"]


def card(title, body, height, theme):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="{height}" '
        f'viewBox="0 0 420 {height}" role="img" aria-label="{escape(title)}" '
        f'font-family="Segoe UI, Helvetica, Arial, sans-serif">'
        f'<rect x="0.5" y="0.5" width="419" height="{height - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
        f'<text x="24" y="36" font-size="18" font-weight="600" fill="{theme["title"]}">'
        f"{escape(title)}</text>{body}</svg>\n"
    )


def stats_card(user, repos, theme):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]
    rows = [
        ("Contributions (last year)", calendar["totalContributions"]),
        ("Active days (last year)", sum(1 for count in days if count)),
        ("Public repositories", user["repositories"]["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos if not r["isFork"])),
        ("Followers", user["followers"]["totalCount"]),
    ]
    body = "".join(
        f'<text x="24" y="{68 + i * 26}" font-size="14" fill="{theme["text"]}">{label}</text>'
        f'<text x="396" y="{68 + i * 26}" font-size="14" font-weight="600" text-anchor="end" '
        f'fill="{theme["text"]}">{value:,}</text>'
        for i, (label, value) in enumerate(rows)
    )
    return card("GitHub Stats", body, 196, theme)


def languages_card(repos, theme):
    sizes, colors = Counter(), {}
    for repo in repos:
        if repo["isFork"]:
            continue
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]
            colors[edge["node"]["name"]] = edge["node"]["color"] or "#8b949e"
    total = sum(sizes.values()) or 1
    bar, legend, x = "", "", 24.0
    top = sizes.most_common(6)
    shown = sum(size for _, size in top) or 1
    for i, (name, size) in enumerate(top):
        width = 372 * size / shown
        bar += f'<rect x="{x:.2f}" y="54" width="{width:.2f}" height="10" fill="{colors[name]}"/>'
        x += width
        cx, cy = 30 + (i % 2) * 190, 90 + (i // 2) * 26
        legend += (
            f'<circle cx="{cx}" cy="{cy}" r="5" fill="{colors[name]}"/>'
            f'<text x="{cx + 12}" y="{cy + 5}" font-size="13" fill="{theme["text"]}">'
            f"{escape(name)} {100 * size / total:.1f}%</text>"
        )
    return card("Top Languages", bar + legend, 166, theme)


def main():
    user, repos = fetch(os.environ["GITHUB_REPOSITORY_OWNER"], os.environ["GITHUB_TOKEN"])
    out = Path("dist")
    out.mkdir(exist_ok=True)
    for suffix, theme in THEMES.items():
        (out / f"stats{suffix}.svg").write_text(stats_card(user, repos, theme), encoding="utf-8")
        (out / f"languages{suffix}.svg").write_text(languages_card(repos, theme), encoding="utf-8")


if __name__ == "__main__":
    main()
