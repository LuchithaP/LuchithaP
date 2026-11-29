"""Draw a contribution activity graph (last 31 days) as an SVG.

Run by .github/workflows/snake.yml. Reads daily contribution counts from the
GitHub GraphQL API and writes a Tokyo Night themed area chart.

Usage: python activity_graph.py <username> <output.svg>
Needs GITHUB_TOKEN in the environment. With --demo it uses made-up data instead.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

DAYS = 31
W, H = 1200, 420
PAD_L, PAD_R, PAD_T, PAD_B = 70, 40, 70, 60
BG, TITLE, LINE, POINT, TEXT, GRID = "#1a1b27", "#70a5fd", "#70a5fd", "#38bdae", "#a9b1d6", "#2a2e42"


def fetch(user, token):
    end = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    start = end - dt.timedelta(days=DAYS + 1)
    query = """query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){contributionsCollection(from:$from,to:$to){
        contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    body = json.dumps({"query": query, "variables": {
        "login": user, "from": start.isoformat(), "to": end.isoformat()}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json",
        "User-Agent": "profile-activity-graph"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    return sorted(days)[-DAYS:]


def nice_max(v):
    """Smallest 4 * step >= v, with step in 1, 2, 5, 10, 20, 50, ... so the 4 gridlines get whole numbers."""
    scale = 1
    while True:
        for m in (1, 2, 5):
            if 4 * m * scale >= v:
                return 4 * m * scale
        scale *= 10


def render(user, days):
    counts = [c for _, c in days]
    top = nice_max(max(counts) if counts else 0)
    pw, ph = W - PAD_L - PAD_R, H - PAD_T - PAD_B
    xs = [PAD_L + i * pw / (len(days) - 1) for i in range(len(days))]
    ys = [PAD_T + ph - c / top * ph for c in counts]
    base = PAD_T + ph

    def smooth(points):
        # Catmull-Rom to cubic Bezier; control points are clamped between the two end
        # points' heights so the curve never overshoots a data point or dips below 0.
        d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
        for i in range(len(points) - 1):
            p0 = points[i - 1] if i else points[i]
            p1, p2 = points[i], points[i + 1]
            p3 = points[i + 2] if i + 2 < len(points) else p2
            lo, hi = min(p1[1], p2[1]), max(p1[1], p2[1])
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(hi, max(lo, p1[1] + (p2[1] - p0[1]) / 6)))
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(hi, max(lo, p2[1] - (p3[1] - p1[1]) / 6)))
            d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
        return d

    pts = list(zip(xs, ys))
    line = smooth(pts)
    area = f"{line} L{xs[-1]:.1f},{base:.1f} L{xs[0]:.1f},{base:.1f} Z"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-label="{user} contribution activity, last {DAYS} days">',
           '<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="{LINE}" stop-opacity="0.45"/>'
           f'<stop offset="1" stop-color="{LINE}" stop-opacity="0.02"/></linearGradient></defs>',
           f'<rect width="{W}" height="{H}" rx="6" fill="{BG}"/>',
           f'<text x="{W / 2}" y="40" fill="{TITLE}" font-family="Segoe UI,Helvetica,Arial,sans-serif" '
           f'font-size="22" font-weight="600" text-anchor="middle">{user}\'s Contribution Graph</text>']
    font = 'font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="12"'
    for k in range(5):
        v = top * k / 4
        y = base - ph * k / 4
        out.append(f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{W - PAD_R}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{PAD_L - 12}" y="{y + 4:.1f}" fill="{TEXT}" {font} text-anchor="end">{v:g}</text>')
    for i, (date, _) in enumerate(days):
        out.append(f'<text x="{xs[i]:.1f}" y="{base + 22}" fill="{TEXT}" {font} text-anchor="middle">{int(date[8:])}</text>')
    out.append(f'<text x="{W / 2}" y="{H - 10}" fill="{TEXT}" {font} text-anchor="middle">'
               f'Days ({days[0][0]} to {days[-1][0]})</text>')
    out.append(f'<text x="20" y="{PAD_T + ph / 2:.1f}" fill="{TEXT}" {font} text-anchor="middle" '
               f'transform="rotate(-90 20 {PAD_T + ph / 2:.1f})">Contributions</text>')
    out.append(f'<path d="{area}" fill="url(#fill)"/>')
    out.append(f'<path d="{line}" fill="none" stroke="{LINE}" stroke-width="2.5"/>')
    for (x, y), (date, c) in zip(pts, days):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{POINT}"><title>{date}: {c}</title></circle>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    args = [a for a in sys.argv[1:] if a != "--demo"]
    user, path = args
    if "--demo" in sys.argv:
        import random
        today = dt.date.today()
        days = [((today - dt.timedelta(days=DAYS - 1 - i)).isoformat(), random.choice([0, 0, 1, 3, 5, 8, 14]))
                for i in range(DAYS)]
    else:
        days = fetch(user, os.environ["GITHUB_TOKEN"])
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(user, days))
    print(f"wrote {path}: {sum(c for _, c in days)} contributions over {len(days)} days")


if __name__ == "__main__":
    main()
