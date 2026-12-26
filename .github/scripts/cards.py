#!/usr/bin/env python3
"""Recent activity and coding habits cards.

lowlighter/metrics (unmaintained since 2023) crashes on current GitHub events
payloads, so these two cards are rendered here from the public events feed.
"""
import json, os, subprocess, sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape

USER = os.environ.get("CARD_USER", "archclx")
TZ = timezone(timedelta(hours=8))  # Asia/Manila
DAYS, LIMIT = 14, 5
SKIP_REPOS = {"archclx/archclx"}  # profile repo: its bot commits would flood the feed
OUT = sys.argv[1] if len(sys.argv) > 1 else "."

CSS = ("svg{font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif;color:#777;font-size:14px}"
       "h2{margin:8px 5px 4px;font-size:16px;font-weight:400;color:#0366d6}"
       ".row{margin:3px 5px;white-space:nowrap}.row small{color:#959da5;margin-left:6px}.fact{margin:4px 5px}")


def events():
    out = []
    for page in (1, 2, 3):
        r = subprocess.run(["gh", "api", f"users/{USER}/events/public?per_page=100&page={page}"],
                           capture_output=True, text=True, check=True)
        out += json.loads(r.stdout)
    out = [e for e in out if e["repo"]["name"].lower() not in SKIP_REPOS]
    return out  # the public feed only keeps 90 days / 300 events


def describe(e):
    p, repo = e.get("payload", {}), e["repo"]["name"]
    act = p.get("action", "")
    num = p.get("number") or (p.get("issue") or {}).get("number") or (p.get("pull_request") or {}).get("number")
    t = e["type"]
    if t == "PushEvent": return f"Pushed to {repo}"
    if t == "PullRequestEvent": return f"{act.capitalize() or 'Updated'} pull request #{num} in {repo}"
    if t == "PullRequestReviewEvent": return f"Reviewed pull request #{num} in {repo}"
    if t == "IssuesEvent": return f"{act.capitalize()} issue #{num} in {repo}"
    if t == "IssueCommentEvent": return f"Commented on #{num} in {repo}"
    if t == "CreateEvent" and p.get("ref_type") != "repository": return f"Created {p.get('ref_type')} in {repo}"
    if t == "CreateEvent": return f"Created {repo}"
    if t == "ForkEvent": return f"Forked {repo}"
    if t == "ReleaseEvent": return f"Released {repo}"
    return None


def svg(title, body, height):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="{height}"><style>{CSS}</style>'
            f'<foreignObject x="0" y="0" width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml">'
            f'<h2>{escape(title)}</h2>{body}</div></foreignObject></svg>')


def activity(evs):
    cut = datetime.now(timezone.utc) - timedelta(days=DAYS)
    rows = [(e, describe(e)) for e in evs if datetime.fromisoformat(e["created_at"].replace("Z", "+00:00")) > cut]
    rows = [(e, d) for e, d in rows if d][:LIMIT]
    now = datetime.now(timezone.utc)
    html = "".join(
        f'<div class="row">{escape(d)}<small>{(now - datetime.fromisoformat(e["created_at"].replace("Z", "+00:00"))).days}d ago</small></div>'
        for e, d in rows) or '<div class="row">No recent public activity</div>'
    return svg("Recent activity", html, 40 + 24 * max(len(rows), 1))


def habits(evs):
    pushes = [datetime.fromisoformat(e["created_at"].replace("Z", "+00:00")).astimezone(TZ) for e in evs if e["type"] == "PushEvent"]
    if not pushes:
        return svg("Coding habits", '<div class="fact">No recent pushes to analyse</div>', 70)
    day = Counter(d.strftime("%A") for d in pushes).most_common(1)[0]
    hour = Counter(d.hour for d in pushes).most_common(1)[0][0]
    h12 = f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"
    html = (f'<div class="fact">Most of your pushes land on <b>{day[0]}</b> ({day[1]} of {len(pushes)}).</div>'
            f'<div class="fact">Your busiest hour is around <b>{h12}</b>.</div>'
            f'<div class="row"><small>recent public pushes, Asia/Manila time</small></div>')
    return svg("Coding habits", html, 110)


if __name__ == "__main__":
    evs = events()
    for name, fn in (("activity", activity), ("habits", habits)):
        with open(os.path.join(OUT, f"metrics.plugin.{name}.svg"), "w") as f:
            f.write(fn(evs))
    print(f"{len(evs)} events, {sum(e['type']=='PushEvent' for e in evs)} pushes")
