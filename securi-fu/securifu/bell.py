"""The bell: one short scene a day, wherever people and agents already look.

The teacher of the day is the same for everyone. A season has as many days as there are teachers, and
every season has its own order. In a team, the bell also names who takes the chair today.
"""

import datetime
import html
import json

from .stage import Dice
from .store import now

START = datetime.date(2026, 1, 5)


def of_day(company, day=None):
    """The teacher for one date."""
    day = day or now().date()
    names = list(company.teachers)
    count = (day - START).days
    order = Dice(f"season-{count // len(names)}").shuffle(names)
    return company.teachers[order[count % len(names)]]


def card(company, site, day=None):
    day = day or now().date()
    teacher = of_day(company, day)
    label = company.training(teacher)
    return {"date": day.isoformat(), "teacher": teacher["id"], "name": teacher["name"], "type": label["kind"]["name"], "subject": label["subject"], "title": teacher["title"], "cue": teacher["cue"],
            "rule": teacher["rule"], "minutes": 1, "url": f"{site}/bell/{day.isoformat()}", "lesson": f"{site}/faculty/{teacher['id']}"}


def chair_today(house, org, day=None):
    """Whose turn it is: late people first, then the ones who have not practised for longest. Ties go by the date."""
    day = day or now().date()
    rows = house.store.all("""SELECT c.id, c.kind, COALESCE(NULLIF(p.name,''), NULLIF(c.name,''), 'Someone') AS name,
        (SELECT MAX(finished) FROM plays WHERE chair=c.id) AS last FROM chairs c LEFT JOIN faces p ON p.org=c.org AND p.person=c.person
        WHERE c.org=? AND c.left IS NULL AND c.kind='person'""", org)
    if not rows:
        return None
    order = Dice(f"{org}-{day.isoformat()}").shuffle(sorted(rows, key=lambda r: r["id"]))
    late = {t["chair"] for t in house.assignments(org, open_only=True) if t["late"]}
    chosen = min(order, key=lambda r: (r["id"] not in late, r["last"] or ""))
    return {"chair": chosen["id"], "name": chosen["name"]}


# ---- the same card in the formats that other tools read

def _fold(line):
    """iCalendar lines are at most 75 bytes long."""
    out, current = [], ""
    for char in line:
        if len((current + char).encode()) > 73:
            out.append(current)
            current = " "
        current += char
    return "\r\n".join(out + [current])


def _ics(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics(company, site, days=30, start=None):
    start, lines = start or now().date(), []
    host = site.split("//")[-1].split("/")[0].split(":")[0]
    lines += ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Securi Fu//The bell//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Securi Fu · one minute a day",
              "REFRESH-INTERVAL;VALUE=DURATION:PT12H"]
    made = now().strftime("%Y%m%dT%H%M%SZ")
    for step in range(days):
        day = start + datetime.timedelta(days=step)
        if day.weekday() > 4:
            continue
        item = card(company, site, day)
        lines += ["BEGIN:VEVENT", f"UID:bell-{day.isoformat()}@{host}", f"DTSTAMP:{made}", f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
                  f"DTEND;VALUE=DATE:{(day + datetime.timedelta(days=1)).strftime('%Y%m%d')}", "TRANSP:TRANSPARENT",
                  "SUMMARY:" + _ics(f"{item['name']}: {item['cue']}"), "DESCRIPTION:" + _ics(f"{item['type']}: {item['subject']}. One minute on stage with {item['name']}.\n{item['url']}"),
                  f"URL:{item['url']}", "END:VEVENT"]
    return "\r\n".join(_fold(line) for line in lines + ["END:VCALENDAR"]) + "\r\n"


def rss(company, site, days=14):
    today, items = now().date(), []
    for step in range(days):
        item = card(company, site, today - datetime.timedelta(days=step))
        when = datetime.datetime.combine(datetime.date.fromisoformat(item["date"]), datetime.time(6), datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
        items.append(f"<item><title>{html.escape(item['name'] + ': ' + item['cue'])}</title><link>{html.escape(item['url'])}</link>"
                     f"<guid>{html.escape(item['url'])}</guid><pubDate>{when}</pubDate><description>{html.escape(item['rule'])}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Securi Fu · one minute a day</title>'
            f"<link>{html.escape(site)}</link><description>One short security scene a day.</description><language>en-GB</language>{''.join(items)}</channel></rss>\n")


def slack(item, chair=None):
    who = f"*{chair['name']}* has the chair today. " if chair else ""
    text = f"{item['name']}: {item['cue']}"
    return {"text": text, "blocks": [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*{item['name']}* · {item['type']}: {item['subject']}\n>{item['cue']}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": who + "One minute, two decisions."}]},
        {"type": "actions", "elements": [{"type": "button", "text": {"type": "plain_text", "text": "Take the chair"}, "url": item["url"]}]}]}


def teams(item, chair=None):
    body = [{"type": "TextBlock", "text": item["cue"], "wrap": True, "size": "Large", "weight": "Bolder"},
            {"type": "TextBlock", "text": f"{item['name']} · {item['type']}: {item['subject']}", "wrap": True, "isSubtle": True}]
    if chair:
        body.append({"type": "TextBlock", "text": f"{chair['name']} has the chair today.", "wrap": True})
    return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.4", "body": body,
        "actions": [{"type": "Action.OpenUrl", "title": "Take the chair", "url": item["url"]}]}}]}


def reminder(item, teachers=()):
    """What an agent reads at the start of a session. Short, because it is paid for in every session."""
    lines = [f"Security reminder for today, from {item['name']} at Securi Fu: {item['rule']}"]
    lines += [f"{doc['name']}: {doc['cue']}" for doc in teachers if doc["id"] != item["teacher"]]
    return "\n".join(lines)


def hook(item, teachers=()):
    """The same reminder in the shape that Claude Code reads from a SessionStart hook."""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": reminder(item, teachers)}}, ensure_ascii=False)


def svg(item):
    """A small sign for a wiki page or an office screen."""
    words, lines, line = item["cue"].split(), [], ""
    for word in words:
        if len(line) + len(word) > 34:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
    lines.append(line)
    height = 118 + 34 * len(lines)
    text = "".join(f'<text x="32" y="{74 + 34 * n}" font-size="26" font-weight="700" fill="#f6f1e7">{html.escape(part)}</text>' for n, part in enumerate(lines))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="560" height="{height}" viewBox="0 0 560 {height}" role="img" '
            f'aria-label="{html.escape(item["name"] + ": " + item["cue"], quote=True)}" font-family="Space Grotesk, Avenir Next, Segoe UI, sans-serif">'
            f'<rect width="560" height="{height}" rx="14" fill="#0b0a0d"/><rect width="6" height="{height}" fill="#d92d3f"/>{text}'
            f'<text x="32" y="{height - 26}" font-size="15" fill="#c9bfae">{html.escape(item["name"])} · securi.foo</text>'
            f'<text x="528" y="{height - 26}" text-anchor="end" font-size="15" fill="#c9bfae">{item["date"]}</text></svg>')
