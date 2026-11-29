"""Draw the contribution graph and streak card as SVGs (standard library only).

In GitHub Actions it reads the GraphQL API with GITHUB_TOKEN. Without a token it
reads the public contributions page, which is handy for local previews.
Usage: python scripts/contributions.py OUTPUT_DIR
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

USER = "NotKrish019"
RED, INK, WHITE, GREY = "#e60012", "#0b0b0d", "#f5f2ea", "#8b8b90"
FONT = "Impact,'Arial Narrow Bold','Arial Black',sans-serif"


def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read().decode()


def days():
    """Return [(date, count)] for the past year, oldest first."""
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        query = ('{user(login:"%s"){contributionsCollection{contributionCalendar'
                 '{weeks{contributionDays{date contributionCount}}}}}}' % USER)
        body = json.loads(fetch("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                {"Authorization": "bearer " + token}))
        weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        found = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    else:
        page = fetch(f"https://github.com/users/{USER}/contributions")
        ids = {}
        for tag in re.findall(r"<td[^>]*data-date=[^>]*>", page):
            ids[re.search(r'id="([^"]+)"', tag).group(1)] = re.search(r'data-date="([^"]+)"', tag).group(1)
        counts = {}
        for ref, text in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
            if ref in ids:
                number = re.match(r"\s*([\d,]+) contribution", text)
                counts[ids[ref]] = int(number.group(1).replace(",", "")) if number else 0
        found = list(counts.items())
    if not found:
        raise SystemExit("no contribution data found")
    return sorted(found)


def streaks(data):
    longest = run = 0
    for _, count in data:
        run = run + 1 if count else 0
        longest = max(longest, run)
    # A day with nothing yet (today) does not end the current streak.
    tail = data[:-1] if data[-1][1] == 0 else data
    current = 0
    for _, count in reversed(tail):
        if not count:
            break
        current += 1
    return current, longest


def graph(data):
    recent = data[-30:]
    w, h, left, right, top, bottom = 900, 300, 60, 30, 70, 45
    peak = (max(4, max(c for _, c in recent)) + 3) // 4 * 4
    step = (w - left - right) / (len(recent) - 1)
    pts = [(left + i * step, h - bottom - c / peak * (h - top - bottom)) for i, (_, c) in enumerate(recent)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
           f'<rect width="{w}" height="{h}" fill="{INK}"/>',
           f'<path d="M0 0H{w}V{h}H0Z" fill="none" stroke="{RED}" stroke-width="4"/>',
           f'<path d="M0 0H330L300 44H0Z" fill="{RED}"/>',
           f'<text x="20" y="31" font-family="{FONT}" font-size="22" fill="{WHITE}">LAST 30 DAYS</text>']
    for i in range(5):
        y = h - bottom - i / 4 * (h - top - bottom)
        out.append(f'<path d="M{left} {y:.1f}H{w - right}" stroke="#2a2a30" stroke-dasharray="4 6"/>')
        out.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" font-family="monospace" '
                   f'font-size="12" fill="{GREY}">{round(peak * i / 4)}</text>')
    out.append(f'<polygon points="{left},{h - bottom} {line} {w - right},{h - bottom}" fill="{RED}" opacity="0.22"/>')
    out.append(f'<polyline points="{line}" fill="none" stroke="{RED}" stroke-width="3" stroke-linejoin="round"/>')
    for i, ((date, count), (x, y)) in enumerate(zip(recent, pts)):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{WHITE}"><title>{date}: {count}</title></circle>')
        if i % 4 == 1:
            label = dt.date.fromisoformat(date).strftime("%d %b")
            out.append(f'<text x="{x:.1f}" y="{h - 18}" text-anchor="middle" font-family="monospace" '
                       f'font-size="12" fill="{GREY}">{label}</text>')
    return "".join(out) + "</svg>"


def card(data):
    current, longest = streaks(data)
    total = sum(c for _, c in data)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 170" width="440" height="170">',
           f'<rect width="440" height="170" fill="{INK}"/>',
           f'<rect x="2" y="2" width="436" height="166" fill="none" stroke="{WHITE}" stroke-width="3"/>',
           f'<path d="M147 25V145M293 25V145" stroke="{GREY}"/>',
           f'<circle cx="220" cy="68" r="38" fill="none" stroke="{RED}" stroke-width="7" '
           'stroke-dasharray="210 29" transform="rotate(-70 220 68)"/>']
    for x, value, label, note in ((74, total, "CONTRIBUTIONS", "past year"),
                                  (220, current, "CURRENT STREAK", "days"),
                                  (366, longest, "LONGEST STREAK", "days, past year")):
        out.append(f'<text x="{x}" y="80" text-anchor="middle" font-family="{FONT}" font-size="34" fill="{WHITE}">{value}</text>'
                   f'<text x="{x}" y="132" text-anchor="middle" font-family="{FONT}" font-size="15" fill="{RED}">{label}</text>'
                   f'<text x="{x}" y="150" text-anchor="middle" font-family="sans-serif" font-size="11" fill="{GREY}">{note}</text>')
    return "".join(out) + "</svg>"


if __name__ == "__main__":
    target = sys.argv[1]
    os.makedirs(target, exist_ok=True)
    history = days()
    for name, svg in (("contributions.svg", graph(history)), ("streak.svg", card(history))):
        with open(os.path.join(target, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", name)
    print("total", sum(c for _, c in history), "streaks", streaks(history))
