"""Draw the streak card, activity graph and contribution scan as SVGs (standard library only).

In GitHub Actions it reads the GraphQL API with GITHUB_TOKEN. Without a token it
reads the public contributions page, which is handy for local previews.
Usage: python scripts/contributions.py OUTPUT_DIR
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request

USER = "NotKrish019"
RED, INK, WHITE, GREY = "#e60012", "#0b0b0d", "#f2efe8", "#8b8b90"
FONT = "Impact,'Arial Narrow Bold','Arial Black',sans-serif"


def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read().decode()


def days():
    """Return [(date, count)] for the past year, oldest first.

    Tries the API a few times, then the public page. The reason for each failure
    is printed as a workflow warning, so it shows on the run without the full log.
    """
    token = os.environ.get("GITHUB_TOKEN")
    for attempt in range(3 if token else 0):
        try:
            return read(token)
        except (Exception, SystemExit) as error:
            print(f"::warning::API attempt {attempt + 1} failed: {type(error).__name__}: {error}", flush=True)
            time.sleep(5 * (attempt + 1))
    return read(None)


def read(token):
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
           f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" fill="none" stroke="{WHITE}" stroke-width="2"/>',
           f'<path d="M0 0H250L225 42H0Z" fill="{WHITE}"/>', f'<path d="M250 0H262L237 42H225Z" fill="{RED}"/>',
           f'<text x="20" y="29" font-family="{FONT}" font-size="21" fill="{INK}">LAST 30 DAYS</text>']
    for i in range(5):
        y = h - bottom - i / 4 * (h - top - bottom)
        out.append(f'<path d="M{left} {y:.1f}H{w - right}" stroke="#2a2a30" stroke-dasharray="4 6"/>')
        out.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" font-family="monospace" '
                   f'font-size="12" fill="{GREY}">{round(peak * i / 4)}</text>')
    out.append(f'<polygon points="{left},{h - bottom} {line} {w - right},{h - bottom}" fill="{WHITE}" opacity="0.14"/>')
    out.append(f'<polyline points="{line}" fill="none" stroke="{WHITE}" stroke-width="2.5" stroke-linejoin="round"/>')
    for i, ((date, count), (x, y)) in enumerate(zip(recent, pts)):
        out.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" fill="{WHITE}"><title>{date}: {count}</title></rect>')
        if i % 4 == 1:
            label = dt.date.fromisoformat(date).strftime("%d %b")
            out.append(f'<text x="{x:.1f}" y="{h - 18}" text-anchor="middle" font-family="monospace" '
                       f'font-size="12" fill="{GREY}">{label}</text>')
    x, y = pts[-1]
    out.append(f'<rect x="{x - 4.5:.1f}" y="{y - 4.5:.1f}" width="9" height="9" fill="{RED}"/>')
    return "".join(out) + "</svg>"


def card(data):
    current, longest = streaks(data)
    total = sum(c for _, c in data)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 150" width="900" height="150">',
           f'<rect width="900" height="150" fill="{INK}"/>',
           f'<rect x="1" y="1" width="898" height="148" fill="none" stroke="{WHITE}" stroke-width="2"/>',
           f'<path d="M300 28V122M600 28V122" stroke="#45454d"/>', f'<rect x="420" y="80" width="60" height="3" fill="{RED}"/>']
    for x, value, label, note in ((150, total, "CONTRIBUTIONS", "past year"),
                                  (450, current, "CURRENT STREAK", "days"),
                                  (750, longest, "LONGEST STREAK", "days, past year")):
        out.append(f'<text x="{x}" y="70" text-anchor="middle" font-family="{FONT}" font-size="46" fill="{WHITE}">{value}</text>'
                   f'<text x="{x}" y="102" text-anchor="middle" font-family="{FONT}" font-size="17" letter-spacing="1" fill="{WHITE}">{label}</text>'
                   f'<text x="{x}" y="122" text-anchor="middle" font-family="monospace" font-size="12" fill="{GREY}">{note}</text>')
    return "".join(out) + "</svg>"


def scan(data):
    """A year of contributions in ink tones, read by a scanner that boxes the busiest day."""
    shades = ["#1b1b1f", "#45454d", "#77777f", "#b9b6af", WHITE]
    cell, left, top = 16, 26, 52
    offset = (dt.date.fromisoformat(data[0][0]).weekday() + 1) % 7  # Sunday first
    most = max(1, max(c for _, c in data))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 196" width="900" height="196">',
           '<style>.s{animation:s 6s linear infinite}@keyframes s{to{transform:translateX(848px)}}'
           '.b{animation:b 1.2s steps(2) infinite}@keyframes b{50%{opacity:.35}}</style>',
           f'<rect width="900" height="196" fill="{INK}"/>',
           f'<rect x="1" y="1" width="898" height="194" fill="none" stroke="{WHITE}" stroke-width="2"/>',
           f'<text x="26" y="31" font-family="monospace" font-size="14" fill="{WHITE}">&gt; scanning commits ... one year of ink</text>']
    best = None
    for i, (date, count) in enumerate(data):
        col, row = divmod(i + offset, 7)
        x, y = left + col * cell, top + row * cell
        level = 0 if not count else min(4, 1 + int((count / most) ** 0.5 * 3.999))
        out.append(f'<rect x="{x}" y="{y}" width="13" height="13" fill="{shades[level]}"><title>{date}: {count}</title></rect>')
        if count == most and best is None:
            best = (x, y, date, count)
    out.append(f'<g class="s"><rect x="24" y="46" width="2" height="122" fill="{WHITE}"/>'
               f'<rect x="10" y="46" width="14" height="122" fill="{WHITE}" opacity=".08"/></g>')
    if best:
        x, y, date, count = best
        label = f"PEAK {dt.date.fromisoformat(date).strftime('%d %b')}: {count}"
        anchor, tx = ("end", x + 18) if x > 600 else ("start", x - 5)
        out.append(f'<rect class="b" x="{x - 5}" y="{y - 5}" width="23" height="23" fill="none" stroke="{RED}" stroke-width="2.5"/>'
                   f'<text x="{tx}" y="182" text-anchor="{anchor}" font-family="monospace" font-size="13" fill="{WHITE}">{label}</text>'
                   f'<path d="M{x + 6} {y + 18}V170" stroke="{RED}" stroke-dasharray="2 3"/>')
    return "".join(out) + "</svg>"


if __name__ == "__main__":
    target = sys.argv[1]
    os.makedirs(target, exist_ok=True)
    history = days()
    for name, svg in (("contributions.svg", graph(history)), ("streak.svg", card(history)), ("scan.svg", scan(history))):
        with open(os.path.join(target, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        print("wrote", name)
