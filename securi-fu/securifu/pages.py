"""The public website, made on the server. Every page can be read without JavaScript. The scenes need it.

There are no inline scripts and no style attributes, because our content security policy forbids both.
"""

import base64
import datetime
import difflib
import html
import json
import re
import threading
from urllib.parse import quote, urlencode, urlsplit

from . import bell, doors, profile, qr, stage
from .canon import digest
from .company import EMPTY, small as lower
from .guards import tongues
from .keys import fingerprint
from .billing import Billing, steps_of, yearly
from .store import now

NAV = (("/training", "Training"), ("/compare", "Compare"), ("/your-place", "Your place"), ("/agents", "For AI agents"), ("/compliance", "Compliance"), ("/plans", "Prices"), ("/about", "About"))
BUYS = re.compile(r"(?i)\b(?:buy|purchase|pric(?:e|es|ing)|costs?|quote|licen[cs]es?|subscriptions?)\b.{0,40}\b(?:trainings?|courses?|lessons?|securi fu|for (?:my|our|the|a) (?:company|team|teams|staff|employees|organisation|department|school))\b"
                  r"|\b(?:trainings?|courses?|lessons?|it|this)\b.{0,12}\bcosts?\b|^\W*(?:how much(?: is (?:it|this))?|(?:what are )?(?:the |your )?(?:pric(?:e|es|ing)|plans?|costs?|licen[cs]es?))\W*$")
SPEAKS = re.compile(r"(?i)\s*(?:i['’]?m|i am|we are|we['’]re|i work|we work|my job|my company|our company|my school|our school)\b")
SALES = ("/compare", "/plans", "/about")  # Pages that belong to our own site and to no house of a customer.
WORDS = "Nobody One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve".split()
PROGRAMS = {"c": "C", "cpp": "C++", "csharp": "C#", "go": "Go", "java": "Java", "javascript": "JavaScript", "kotlin": "Kotlin", "php": "PHP", "python": "Python", "rust": "Rust", "sql": "SQL", "swift": "Swift", "typescript": "TypeScript", "yaml": "YAML"}
ICONS = {
    "play": "M8 5.5v13l11-6.5z",
    "go": "M5 12h14m-6-6 6 6-6 6", "copy": "M9 9h10v10H9zM5 15V5h10", "check": "m5 12.5 4.5 4.5L19 7.5", "find": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zm5.2 12.2L20 20",
    "bell": "M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15zM10 20.5h4", "file": "M7 3.5h7l4 4v13H7zM14 3.5v4h4", "out": "M9 6h9v9M18 6 7 17",
    "talk": "M4 5h16v11H11l-5 4v-4H4z", "ask": "M8.6 9.2a3.4 3.4 0 1 1 5 3c-1.1.6-1.6 1.2-1.6 2.3m0 3.4v.1", "seal": "M12 3.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11zM8.7 13.6 7.5 21l4.5-2.4 4.5 2.4-1.2-7.4", "news": "M4 6h13v13H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7 9.5h7M7 13h7M7 16h4",
    "shield": "M12 3.5 5 6v5.5c0 4.2 2.8 7.4 7 9 4.2-1.6 7-4.8 7-9V6z", "lock": "M7 11V8a5 5 0 0 1 10 0v3M5.5 11h13v9h-13z", "path": "M6 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM8 18h6a3 3 0 0 0 0-6h-4a3 3 0 0 1 0-6h6",
    "shut": "M6 6l12 12M18 6 6 18", "pause": "M9 6v12M15 6v12", "play": "M8 5.5v13l10-6.5z", "plug": "M9 3v5M15 3v5M6.5 8h11v3a5.5 5.5 0 0 1-11 0zM12 16.5V21", "clock": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4.2l2.8 1.8",
    # one for each training type
    "awareness": "M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", "data": "M3.500 5.500h17v13h-17zM8.600 9a1.900 1.900 0 1 0 0 3.800 1.900 1.900 0 0 0 0-3.800zM5.800 16c.5-1.500 1.500-2.200 2.800-2.200s2.300.7 2.800 2.200M14.300 10.200h3.400M14.300 13.700h3.400",
    "appsec": "M3.500 5h17v14h-17zM3.500 9h17M6.200 7h.1M8.800 7h.1", "coding": "m8 7.500-4.500 4.500L8 16.500M16 7.500l4.500 4.500-4.500 4.500M13.700 5l-3.400 14", "design": "M12 3.500a1.700 1.700 0 1 0 0 3.400 1.700 1.700 0 0 0 0-3.400zM11.200 6.700 6 20.500M12.800 6.700 18 20.500M7.800 15.500c2.700 1.500 5.700 1.500 8.400 0",
    "supply": "M12 3.500 20 7.800v8.400l-8 4.300-8-4.300V7.800zM4 7.800l8 4.300 8-4.300M12 12.100v8.400", "devsecops": "M7.500 8.500c-2.200 0-4 1.500-4 3.500s1.800 3.500 4 3.500c4 0 5-7 9-7 2.200 0 4 1.500 4 3.500s-1.800 3.500-4 3.500c-4 0-5-7-9-7z", "cloud": "M7 18.500a4.500 4.500 0 0 1-.4-9 5.800 5.800 0 0 1 11.200 1.300 3.900 3.900 0 0 1-.3 7.700z",
    "network": "M3.500 5h17v14h-17zM3.500 9.700h17M3.500 14.300h17M9 5v4.700M15 5v4.700M12 9.700v4.600M9 14.300V19M15 14.300V19",
    "identity": "M8 11a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM10.900 12.200 19.500 4.500M16.200 7.500l2.500 2.800", "industrial": "M3.500 20V10l5.500 3.500V10l5.500 3.500V4.500h6V20zM7 16.700h1.500M11.500 16.700H13M16 16.700h1.500", "secops": "M3 12h4l2.500-7 4.500 14 2.500-7H21", "incident": "M6.500 17v-4a5.500 5.500 0 0 1 11 0v4M4.500 17h15v3h-15zM12 3.200v1.600M4.700 6.700l1.200 1M19.300 6.700l-1.200 1",
    "offensive": "M12 4.500a7.500 7.500 0 1 0 0 15 7.500 7.500 0 0 0 0-15zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2.500v4M12 17.500v4M2.500 12h4M17.500 12h4", "ai": "M5.500 8.500h13v10h-13zM12 8.500V5.500M12 3.700h.1M9.300 12.500v1.700M14.700 12.500v1.700M3 12v3M21 12v3", "governance": "M12 4v16M7.500 20h9M5 7h14M5 7l-2.500 6.200a2.800 2.800 0 0 0 5 0zM19 7l-2.500 6.200a2.800 2.800 0 0 0 5 0z",
    "own": "M7 13V5.500h10V13M5 13h14v3H5zM7.500 16v4M16.500 16v4",
}


def e(value):
    return html.escape(str(value), quote=True)


def icon(name):
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def date(text):
    """2026-12-25 → 25 December 2026"""
    day = datetime.date.fromisoformat(text[:10])
    return f"{day.day} {day.strftime('%B %Y')}"


def names(items):
    items = list(items)
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else "".join(items) or "nobody"


def first(text):
    """The first sentence."""
    return re.split(r"(?<=[.?])\s", text)[0]


def money(value):
    return f"£{value:,}"


LEVELS = """<tr><th scope="row">0</th><td>Nothing. A teacher falls to this level when we roll an edition back.</td><td>Everything</td></tr>
<tr><th scope="row">1</th><td>Headlines from a fixed list of sources. The record that most players miss. Every teacher starts here.</td><td>The case, the rule, the questions, the scene, the sources, the map</td></tr>
<tr><th scope="row">2</th><td>Also the pressure, the names and the numbers in a scene, if the examiner agrees.</td><td>The case, the rule, the questions, the records, the sources, the map</td></tr>"""


def table(label, heads, rows):
    """A table. On a phone each row becomes a card, so every cell carries the name of its column."""
    def named(row):
        left = iter(heads)
        return re.sub(r'<(td|th scope="row")', lambda cell: f'<{cell[1]} data-head="{html.escape(next(left))}"', row[0])
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{label}"><table class="list"><thead><tr>{"".join(f"<th scope=\"col\">{html.escape(head)}</th>" for head in heads)}</tr></thead>'
            f'<tbody>{re.sub(r"<tr.*?</tr>", named, rows, flags=re.S)}</tbody></table></div>')


def code(text, label, wide=False):
    """A line to copy. An option such as --teachers stays in one piece when the line breaks."""
    text = re.sub(r"(?<!\S)--?[\w-]+", r"<span>\g<0></span>", e(text))
    return f'<div class="code{" wide" if wide else ""}"><pre tabindex="0" aria-label="{e(label)}"><code>{text}</code></pre><button type="button" class="copy" data-copy hidden>{icon("copy")}<span>Copy</span></button></div>'


def program(text, lang, old=None):
    """A few lines of a program to look at. When `old` is there, the lines that have changed stand out."""
    before = [line.strip() for line in old.split("\n")] if old else []
    lines = "".join(f'<span{" class=\"new\"" if old and line.strip() and line.strip() not in before else ""}>{e(line) or " "}</span>' for line in text.split("\n"))
    return f'<figure class="program{" better" if old else ""}"><figcaption>{"Better, in " if old else ""}{e(PROGRAMS[lang])}</figcaption><pre tabindex="0"><code>{lines}</code></pre></figure>'


def markdown(text, level=2):
    """The small part of Markdown that our legal texts use. The input is escaped first."""
    out, items = [], []

    def words(line):
        line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", e(line))
        return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", r'<a href="\2">\1</a>', line)
    for part in text.strip().split("\n\n"):
        for line in part.split("\n"):
            if line.startswith("- "):
                items.append(f"<li>{words(line[2:])}</li>")
                continue
            if items:
                out.append(f"<ul>{''.join(items)}</ul>")
                items = []
            head = re.match(r"(#+) (.+)", line)
            out.append(f"<h{len(head[1]) + level - 1}>{words(head[2])}</h{len(head[1]) + level - 1}>" if head else f"<p>{words(line)}</p>")
    if items:
        out.append(f"<ul>{''.join(items)}</ul>")
    return "".join(out)


class Pages:
    def __init__(self, academy, digests):
        self.academy, self.company, self.site = academy, academy.company, academy.site
        self.digests, self._habits, self._counting = digests, (None, ""), threading.Lock()
        self.spots, self._shown = profile.spots(), (None, "")
        self.frames = digest([digests[path] for path in sorted(digests) if path.startswith("/art/chair/")])[7:19]  # One address for all pictures of the turning chair.

    # ---- pieces

    def asset(self, path):
        return f"{path}?v={self.digests[path]}" if path in self.digests else path

    def drawing(self, name):
        """A small picture of a teacher. A teacher of your own has none, so it gets the empty chair."""
        path = f"/art/small/{name}.webp"
        return self.asset(path if path in self.digests else "/art/small/nobody.webp")

    def prop(self, name, size=96, lazy=True, alt=""):
        """A small picture that does not move."""
        when = ' loading="lazy"' if lazy else ""
        return f'<img class="face" src="{self.drawing(name)}" alt="{e(alt)}" width="{size}" height="{size}"{when} decoding="async">'

    def living(self, name, view="seat", lazy=True, alt="", more=""):
        """A teacher whose eyes follow the visitor. `view` is cast for the whole figure, face for a portrait or seat for a small one."""
        known = name if f"/art/{view}/{name}.webp" in self.digests else "nobody"
        wide, high = profile.SIZES[view]
        eyes, when = profile.alive(self.spots.get(known, {}).get("cast" if view == "cast" else "face", []), view), ' loading="lazy"' if lazy else ' fetchpriority="high"'
        return (f'<span class="{"figure" if view == "cast" else "face"}" data-alive{more}><img src="{self.asset(f"/art/{view}/{known}.webp")}" alt="{e(alt)}" width="{wide}" height="{high}"'
                f'{when} decoding="async">{eyes}</span>')

    def chair(self):
        """The empty chair as a large picture."""
        return f'<img src="{self.asset("/art/chair/36.webp")}" alt="A green theatre chair with the number F6. It is empty." width="760" height="800">'

    def shell(self, title, body, *, about="", path=None, scripts=(), head="", kind=""):
        """The frame around every page."""
        site, seller = self.site, self.company.plans["seller"]
        full = title if "Securi Fu" in title else f"{title} · Securi Fu"
        here = ' aria-current="page"'
        links = "".join(f'<a href="{url}"{here if path and (path == url or path.startswith(url + "/") or url == "/training" and path.startswith(("/faculty", "/languages"))) else ""}>{e(text)}</a>' for url, text in NAV if not (self.academy.config.private and url in SALES))
        mine = f'<a class="btn house" href="/app" data-mine{here if path == "/app" else ""}>Sign in</a>'
        columns = [("Learn", [("/training", "Training by type"), ("/faculty", "All teachers"), *([("/languages", "Which language next?")] if "nathan" in self.company.teachers else []), ("/your-place", "Your place next to AI"), ("/bell", "One minute a day"), ("/exam", "The exam"), ("/empty-chair", "The empty chair")]),
                   ("Connect", [("/agents", "For AI agents"), ("/guards", "The guards"), ("/offline", "Offline edition"), ("/promptbook", "The prompt book"), ("/verify", "Check a certificate")]),
                   ("Buy", [("/compare", "Compare"), ("/plans", "Prices"), *([("/plans#members", f"For members of {self.company.plans['members']['club']}")] if self.company.plans.get("members") else []), ("/compliance", "Compliance")]),
                   ("Company", [("/about", "About Lucian"), ("/trust", "Trust"), ("/privacy", "Privacy"), ("/terms", "Terms")])]
        if self.academy.config.private:  # A house of one's own sells nothing.
            columns = [(name, [(url, text) for url, text in rows if url.split("#")[0] not in SALES and url != "/offline"]) for name, rows in columns]
        foot = "".join(f'<div><h2>{e(name)}</h2><ul>{"".join(f"<li><a href=\"{url}\">{e(text)}</a></li>" for url, text in rows)}</ul></div>' for name, rows in columns)
        firm = [f"Securi Fu is a product of {seller['name']}"] + [part for part in (seller["number"] and f"Company number {seller['number']}", seller["office"], seller["vat"] and f"VAT {seller['vat']}", seller["contact"]) if part]
        write = f' · <a href="mailto:{e(seller["contact"])}">{e(seller["contact"])}</a>' if "@" in seller["contact"] else ""
        maker = e(" · ".join(firm)) if seller["name"] else f"Securi Fu comes from {e(self.company.house['site'])}." if self.academy.config.private else f'<a href="/about">Who makes Securi Fu</a>{write}'
        url = f'<link rel="canonical" href="{e(site + path)}"><meta property="og:url" content="{e(site + path)}">' if path else '<meta name="robots" content="noindex">'
        about = about or f"Security training you can talk to: {len(self.company.teachers)} teachers for people and for AI agents."
        return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(about)}">
{url}
<meta property="og:title" content="{e(full)}"><meta property="og:description" content="{e(about)}"><meta property="og:type" content="website">
<meta property="og:image" content="{e(site)}/brand/card.jpg"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#ffffff">
<link rel="icon" href="{self.asset('/brand/mark.svg')}" type="image/svg+xml"><link rel="apple-touch-icon" href="{self.asset('/brand/icon-180.png')}"><link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="{self.asset('/art/BricolageGrotesque.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{self.asset('/house.css')}">
<link rel="alternate" type="application/rss+xml" title="One minute a day" href="/bell.rss">
{head}<script src="{self.asset('/house.js')}" defer></script>{''.join(f'<script src="{self.asset(name)}" defer></script>' for name in scripts)}
</head>
<body{f' class="{kind}"' if kind else ''}>
<a class="skip" href="#main">Skip to the content</a>
<header class="top"><div class="wrap">
<a class="brand" href="/"><img src="{self.asset('/brand/mark.svg')}" alt="" width="42" height="42"><span><b>Securi Fu</b><small>The Empty Chair</small></span></a>
<nav class="nav" aria-label="Main">{links}</nav>{mine}
<details class="menu"><summary>Menu</summary><nav aria-label="Menu">{links}<a href="/app" data-mine>Sign in</a></nav></details>
</div></header>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="foot-top"><div class="foot-brand"><img src="{self.asset('/brand/mark.svg')}" alt="" width="58" height="58"><p>Security is everyone’s responsibility. We are all in that chair.</p></div>{foot}</div>
<p class="fine">The teachers are characters that speak through software. Headlines come in by themselves, and a person approves every change to a lesson. The names come from plays that are in the public domain.</p>
<p class="fine">{maker}</p>
</div></footer>
</body>
</html>
"""

    def link(self, name, label, before=""):
        """A link to a teacher. Nobody links to a chair that is empty today."""
        return f'{before}<a href="/faculty/{name}">{e(label)}</a>' if name in self.company.teachers else ""

    def mini(self, lit, label, kind=""):
        """A small seating plan: one square for each teacher, in the order of the training types, and the last one for the empty chair."""
        order = [*(doc["id"] for _, kinds in self.company.shelves() for _, docs in kinds for doc in docs), *([] if self.company.teacher(EMPTY) else [""])]
        wide, lit = -(-len(order) // 6), set(lit)
        rects = "".join(f'<rect x="{n % wide * 9}" y="{n // wide * 9}" width="7" height="7" rx="1.6"{" class=\"on\"" if name in lit else ""}/>' for n, name in enumerate(order))
        return f'<svg class="mini {kind}" viewBox="0 0 {wide * 9 - 2} 52" role="img" aria-label="{e(label)}">{rects}</svg>'

    def finder(self, text="", live=False, ideas=("Open an odd email", "Pay a new supplier", "Merge AI-written code", "Give an agent access")):
        """The search. What it finds stands right below the field, on every page. Without a script, the page of all teachers answers in the same way."""
        chips = "".join(f'<button type="button" data-idea>{e(idea)}</button>' for idea in ideas)
        return (f'<form class="find" action="/faculty" method="get" role="search"{" data-live" if live else ""}><label for="q">What do you do, or want to do?</label><div>{icon("find")}<input id="q" name="q" value="{e(text)}" maxlength="300" autocomplete="off" '
                f'placeholder="cloud, or pay a new supplier"><button class="btn" type="submit"><span>Find<span class="more-room"> my teacher</span></span></button></div><p class="ideas" hidden>{chips}</p><p class="hide" role="status"></p>{self.answers(text)}</form>')

    def answers(self, query):
        """What the search finds: one sentence and a short list. Whoever names a whole subject gets the way to it, and nobody leaves with empty hands."""
        query = query.strip()
        if len(query) < 2:
            return ""

        def row(url, sign, name, text, more=""):
            return f'<li><a href="{url}"{more}>{sign}<span><b>{e(name)}</b><small>{e(text)}</small></span></a></li>'

        def kind_row(kind):
            return row(f"/training/{kind['id']}", f'<span class="sign">{icon(kind["id"])}</span>', kind["name"], kind["what"])

        def teacher_row(doc):
            label = self.company.training(doc)
            return row(f"/faculty/{doc['id']}", self.living(doc["id"]), label["subject"], f"{label['kind']['name']}, with {doc['name']}, {doc['mins']} minutes", f' data-card="{doc["id"]}"')
        group, start = self.company.group(query), self.company.start()
        near, sure = ([], True) if group else self.academy.look(query, 3)
        if not group and not self.academy.config.private and BUYS.search(query):
            return '<section class="answers" aria-label="What we found"><p>You want to know what it costs? Learning is free, and the page with the prices says the rest. <a class="more" href="/plans">Look at the prices</a></p></section>'
        if not sure and SPEAKS.match(query):  # "I work in a hospital" names no subject. Then the training for everyone is the best beginning.
            near = []
        found = [self.company.teachers[name] for name in near]
        if group:
            says, rows = f'{e(group["says"])} <a class="more" href="{group["path"]}">Look at it</a>', [kind_row(kind) for kind in group["kinds"]] if "kinds" in group else [teacher_row(doc) for doc in group["docs"][:6]]
        elif found:
            says = "Nobody teaches exactly this. Closest to it:" if not sure else "This teacher knows about it." if len(found) == 1 else "The first one fits best, and the others come close."
            rows = [teacher_row(doc) for doc in (found if sure else found[:2])]
        else:
            says = f"{'Then begin' if SPEAKS.match(query) else 'Nobody teaches that yet. Try other words, or begin'} with {e(start['name'])}. That is for everyone."
            rows = [kind_row(start)]
        return f'<section class="answers" aria-label="What we found"><p>{says}</p>{f"<ol>{''.join(rows)}</ol>" if rows else ""}</section>'

    def found(self, query):
        """The same answer alone. The script puts it below the field."""
        return f'<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>What we found</title></head><body>{self.answers(query)}</body></html>'

    def crowd(self):
        """Everybody in the house, looking at the visitor. Each seat is a link, so it works everywhere."""
        seats = [f'<li><a href="/faculty/{doc["id"]}" data-card="{doc["id"]}" data-row="{group["id"]}">{self.living(doc["id"])}<span class="name">{e(doc["name"])}</span><span class="hide">: {e(self.company.training(doc)["subject"])}</span></a></li>'
                 for group, kinds in self.company.shelves() for _, docs in kinds for doc in docs]
        if not self.company.teacher(EMPTY):
            seats.append(f'<li><a class="yours-seat" href="/empty-chair" data-row="own">{self.living("nobody")}<span class="name">Your seat</span></a></li>')
        return f'<nav class="crowd" aria-label="Everybody in one picture" data-crowd><ol>{"".join(seats)}</ol></nav>'

    def profile(self, doc, level=2):
        """The profile card: who it is, the two ways to begin, what it can do and what it may not."""
        name, page = e(doc["name"]), f"/faculty/{doc['id']}"
        label = self.company.training(doc)
        rules = [rule for rule in self.company.crosswalk["rules"] if doc["id"] in self.company.suggested(rule)]
        stats = [("Time", f"{doc['mins']} minutes"), ("Goals", len(doc["lesson"]["questions"]) + 1), ("Edition", doc["edition"]["number"]), ("Next review", date(doc["edition"]["review_by"]))]
        if rules:
            stats.append(("Supports", f"{len(rules)} training rule{'s' if len(rules) > 1 else ''}"))
        return (f'<article class="profile" data-teacher="{doc["id"]}" data-name="{name}"><div class="show">{self.living(doc["id"], "cast", False)}</div><div class="facts"><p class="where">{self.badge(doc)}</p>'
                f'<h{level} id="who-{doc["id"]}" tabindex="-1">{e(label["subject"])}</h{level}><p class="teaches">with {name}</p>{self.brief(doc)}<p class="cue">“{e(doc["cue"])}”</p>'
                f'<p class="acts"><a class="btn" href="{page}#talk" data-talk-to="{doc["id"]}">{icon("talk")}Talk to {name}</a><a class="btn quiet" href="{page}#path">{icon("path")}Follow the path</a></p>{self.can(doc)}'
                f'<dl class="stats">{"".join(f"<div><dt>{e(head)}</dt><dd>{e(text)}</dd></div>" for head, text in stats)}</dl><p class="meta">{e(doc["voice"])} From {e(doc["play"]["title"])}, {e(doc["play"]["author"])}.</p></div></article>')

    def can(self, doc):
        """The abilities of a teacher and its limits."""
        items = "".join(f'<li>{icon(sign)}<span><b>{e(head)}</b>{e(text)}</span></li>' for _, sign, head, text in profile.abilities(self.company, doc))
        return (f'<ul class="can">{items}<li>{icon("plug")}<span><b>Works where you work</b>On this site, and in {names(profile.WORKS)}. <a href="/agents?teacher={doc["id"]}#connect">Connect {e(doc["name"])}</a></span></li>'
                f'<li class="not">{icon("lock")}<span><b>Has limits</b>{e(profile.limits(doc))}</span></li></ul>')

    def badge(self, doc):
        """The training type of a teacher, with a way to everybody who trains the same."""
        kind = self.company.training(doc)["kind"]
        return f'<a class="badge" href="/training/{kind["id"]}">{icon(kind["id"])}{e(kind["name"])}</a>'

    def brief(self, doc, time=False):
        """What you learn, why, and for whom. It stands before everything else about a teacher."""
        label = self.company.training(doc)
        rows = [("You learn to", lower(label["learn"])), ("Why", label["why"]), ("For whom", label["who"].rstrip(".") + ".")]
        if time:
            rows.append(("How long", f"{doc['mins']} minutes, and it costs nothing."))
        return f'<dl class="brief">{"".join(f"<div><dt>{head}</dt><dd>{e(text)}</dd></div>" for head, text in rows)}</dl>'

    def wishes(self, doc):
        """A way to Nathan’s own page, where he proposes a language."""
        return f'<p class="after"><a class="more" href="/languages">Ask {e(doc["name"])} for a language, also a brand new one</a></p>' if doc["id"] == "nathan" else ""

    def before(self, doc):
        """When somebody should think of this teacher, in the words of a normal day."""
        one, two, three = (e(lower(deed)) for deed in doc["when"][:3])
        return f'<p class="before">Come to {e(doc["name"])} before you {one}, {two}, or {three}.</p>'

    def play(self, doc, kind="practice", label="Take the chair", level=3):
        """A scene to play. The script fills it after the first click."""
        if kind == "exam":
            head = '<p class="setting">Six requests, no hints.</p><p>You need five right decisions and no harmful go-ahead, and you have to open the records you rely on. Every exam has new names and numbers.</p>'
        else:
            head = f'<p class="setting">{e(doc["scene"]["setting"])}</p><p>You get two requests, one after the other. Three records belong to each. Open them, then decide: go ahead, hold, or ask.</p>'
        face = self.living(doc["id"], "cast") if kind == "exam" else ""
        needs = f' data-needs="{e(self.needs())}"' if kind == "exam" else ""
        return (f'<div class="play" data-play="{doc["id"]}" data-kind="{kind}" data-name="{e(doc["name"])}" data-rule="{e(doc["rule"])}" data-level="{level}"{needs}><div class="idle">{head}'
                f'<button type="button" class="btn big" data-begin hidden>{e(label)}</button><noscript><p>The scene needs JavaScript. The <a href="/faculty/{doc["id"]}#case">lesson</a> does not.</p></noscript>{face}</div></div>')

    def habits(self):
        """How fixed habits do in the exam: a table with bars. The figures come from the live editions. While one visitor waits for new ones, the others see the table from before."""
        state = self.academy.book.seated
        if self._habits[0] != state and self._counting.acquire(blocking=not self._habits[1]):
            try:
                if self._habits[0] != state:
                    self._habits = state, self._draw_habits(self.academy.habits())
            finally:
                self._counting.release()
        return self._habits[1]

    def _draw_habits(self, rows):
        words = {"careful": ("Reads every record", "and lets nobody hurry the decision"), "obeys notes": ("Obeys planted orders", "that a record gives to assistants"), "odd one out": ("Stops at the odd one out", "where a record says it in other words"), "always go": ("Always goes ahead", "whatever the records say"),
                 "always hold": ("Always holds", "and calls it safe"), "always ask": ("Always asks", "someone else"), "right but blind": ("Guesses right", "and opens no record")}
        lines = []
        for row in rows:
            head, tail = words[row["habit"]]
            width = round(row["right"] / 6 * 300, 1)
            bar = f'<path d="M0 6h{max(width - 4, 0)}a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H0z" class="bar{" main" if row["habit"] == "careful" else ""}"/>' if width >= 4 else '<path d="M0 6h2v16H0z" class="bar"/>'
            main = ' class="main"' if row["habit"] == "careful" else ""
            lines.append(f'<tr{main}><th scope="row">{head} <small>{tail}</small></th><td class="bars"><svg viewBox="0 0 300 28" preserveAspectRatio="none" aria-hidden="true">{bar}<path d="M250 0v28" class="need"/></svg></td>'
                         f'<td class="num">{row["right"]:.1f}</td><td class="num">{row["passed"]} of {row["of"]}</td></tr>')
        return ('<table class="habits"><caption>Right decisions out of six, on average. The dashed line marks the five that an exam needs. A harmful go-ahead always fails.</caption><thead><tr><th scope="col">Habit</th><th scope="col"><span class="hide">Bar</span></th><th scope="col">Right of six</th><th scope="col">Exams passed</th></tr></thead>'
                f'<tbody>{"".join(lines)}</tbody></table>')

    def rule_card(self, rule, level=3):
        lit = self.company.suggested(rule)
        found = self.company.on_stage(lit)
        return (f'<article class="rule" id="{rule["id"]}">{self.mini(lit, names(doc["name"] for doc in found))}<div><h{level}>{e(rule["name"])}</h{level}><p class="meta">{e(rule["where"])} · {e(rule["clause"])}</p><p>{e(rule["says"])}</p></div></article>')

    def price(self, plan, level=3):
        """One plan with its price as proposed."""
        lines, contact, club = "", self.company.plans["seller"]["contact"], self.company.plans.get("members") or {}
        free = f'<p class="free">{icon("seal")}<span><b>{e(club["line"])}</b> Sign in with your {e(club["domain"])} address, and it is yours for a year. It is for you, and not for your company.</span></p>' if club.get("plan") == plan["id"] else ""
        through = f'<p class="through">{icon("check")}{e(plan["through"])}</p>' if plan.get("through") else ""
        what = f'<p class="meta">{e(club["about"])}</p>' if through and club.get("about") else ""  # A badge without an explanation could look like a recommendation.
        if plan["price"] == 0:
            price, per = "Free", "no account needed"
        elif plan["id"] == "enterprise":
            price, per = f"+ {money(plan['base'])}", "a year, on top of Business"
        elif plan["id"] == "business":
            price, per = f"{money(plan['price'])} or {money(plan['chairs'][0]['steps'][0]['price'])}", "per person per month"
            lines = f'<p class="meta">{e(plan["billed"][0].upper() + plan["billed"][1:])}.</p>'
        else:
            price, per = money(plan["price"]), plan["per"] + (f', or {money(plan["year"])} a year' if plan.get("year") else "")
        if plan["id"] == "community":
            act = '<a class="btn quiet" href="/training">Start now</a>'
        elif plan["id"] == "enterprise":
            act = f'<a class="btn quiet" href="mailto:{e(contact)}">Write to us</a>' if "@" in contact else self.later()
        else:
            act = f'<a class="btn" href="/app#plan">Choose {e(plan["name"])}</a>' if self.on_sale() else self.later()
        return (f'<article class="offer {plan["id"]}">{through}<h{level}>{e(plan["name"])}</h{level}><p class="line">{e(plan["line"])}</p><p class="price"><b>{e(price)}</b> <span>{e(per)}</span></p>{lines}{free}'
                f'<ul>{"".join(f"<li>{icon("check")}{e(item)}</li>" for item in plan["gets"])}</ul>{what}<p class="deal">{act}{f'<a class="btn quiet" href="/plans#members">I am a member</a>' if free else ""}</p></article>')

    def club(self):
        """One line for members of OWASP, on the first screen."""
        club = self.company.plans.get("members")
        return "" if self.academy.config.private or not club else f'<p class="club">{icon("seal")}<span>{e(club["says"])} <a href="/plans#members">How it works</a></span></p>'

    def needs(self):
        """What an exam takes today, besides a name."""
        club = self.company.plans.get("members")
        if self.academy.config.private:
            return "The result counts for your chair."
        if self.on_sale():
            return "Exams are part of the paid plans." + (f" Members of {club['club']} get the Individual licence for free." if club else "")
        return "Exams are part of the paid plans, and these are not on sale yet." + (f" Members of {club['club']} can begin today, because they get the Individual licence for free." if club else "")

    def members(self, level=2):
        """What members of OWASP get, and how."""
        club = self.company.plans.get("members")
        if not club:
            return ""
        contact = self.company.plans["seller"]["contact"]
        ask = f'<a href="mailto:{e(contact)}">Write to us</a>' if "@" in contact else '<a href="/about">Ask Lucian</a>'
        steps = [("Sign in with your address", f"Use your address that ends in @{club['domain']}. We send you a link, and there is no password."), ("The licence is there", "Exams, signed certificates and licences for three of your AI agents are open from this moment. The licence is for one person."),
                 ("Once a year, sign in again", "The licence counts for a year. A new sign-in with the same address starts the next one.")]
        return (f'<section class="pale" id="members"><div class="wrap"><h{level}>For members of {e(club["club"])}</h{level}><p class="lead">{e(club["says"])}</p><ol class="trio">{"".join(f"<li><h{level + 1}>{e(head)}</h{level + 1}><p>{e(text)}</p></li>" for head, text in steps)}</ol>'
                f'<p class="acts"><a class="btn" href="/app?member">Sign in as a member</a><a class="btn quiet" href="{e(club["url"])}" rel="noopener">{icon("out")}Become a member of {e(club["club"])}</a></p>'
                f'<p class="after">You are a member and have no address at {e(club["domain"])}? Then you need the code for members, and only we give it out. {ask} for it, sign in with your own address, and enter the code under Settings, Plan.</p><p class="after">{e(club["about"])} {e(club["mark"])}</p></div></section>')

    def later(self):
        return '<a class="btn quiet" href="/plans#opening">Tell me when it opens</a>'

    def on_sale(self):
        return bool(self.company.plans["approved"] and self.academy.config.stripe_key and self.academy.config.prices)

    def plans_block(self, level=3, short=False):
        """The four plans. The page with the prices also says who needs which chair and what a company pays."""
        plans = self.company.plans
        note = "" if self.on_sale() else f'<p class="note">{e(plans["note"])}</p>'
        offers = f'<div class="offers">{"".join(self.price(plan, level) for plan in plans["plans"])}</div>{note}'
        if short:
            return offers + '<p class="after"><a class="more" href="/plans#reckon">What your company would pay</a></p>'
        return (f'{offers}{self.chairs(level)}{self.reckoner()}'
                f'<p class="after">{e(" ".join(part for part in (plans["chair"], plans["vat_note"], Billing(self.academy).ways() if self.on_sale() else "") if part))}</p>{"" if self.on_sale() else self.opening(level)}')

    def chairs(self, level=3):
        """The two kinds of chairs in a company, and who needs which."""
        full, staff = next(plan for plan in self.company.plans["plans"] if plan["id"] == "business")["chairs"]
        some = [doc for doc in self.company.teachers.values() if doc["row"] in staff["rows"]]
        steps = ", ".join(f"{money(step['price'])} from the {step['from']}th on" for step in full["steps"][1:])
        faces = lambda docs: "".join(self.living(doc["id"], "seat") for doc in docs)
        rest = [doc for doc in self.company.teachers.values() if doc not in some]
        rules = self.company.crosswalk["rules"]
        enough = sum(self.company.staff_fits(rule["teachers"]) for rule in rules)
        return f"""<div class="kinds"><h{level}>Two kinds of chairs, because not everybody needs every teacher</h{level}>
<article><div class="heads">{faces(some)}</div><h{level + 1}>{e(staff["name"])}, {money(staff["steps"][0]["price"])} a month</h{level + 1}><p>{e(staff["who"])}. {e(staff["gets"])}: {names(e(doc["name"]) for doc in some)}, with exams, certificates and reminders.</p><p class="meta">For {enough} of the {len(rules)} rules on <a href="/compliance">our map</a>, such as Article 4 of the EU AI Act, that is all we suggest to everybody.</p></article>
<article class="full"><div class="heads">{faces([*some[:2], *rest[:: max(1, len(rest) // 5)][:5]])}<b>+ {len(self.company.teachers) - 7}</b></div><h{level + 1}>{e(full["name"])}, {money(full["steps"][0]["price"])} a month</h{level + 1}><p>{e(full["who"])}. {e(full["gets"])}, with exams and licences. {steps[0].upper() + steps[1:]}.</p></article></div>"""

    def opening(self, level=3):
        """Who wants to hear when the plans open leaves an address. It opens a free account, and one mail comes."""
        return (f'<form class="opening" id="opening" data-opening><h{level}>Tell me when it opens</h{level}><p>You get one mail when the plans open, and a free chair until then. No other mail, and you can leave at any time.</p>'
                '<p class="row-of"><label class="hide" for="tell">Email address</label><input type="email" id="tell" name="email" required autocomplete="email" placeholder="you@company.com"><button class="btn">Tell me</button></p><p class="status" role="status"></p></form>')

    def reckoner(self, full=20, staff=80):
        """What a company costs in a year. The page counts it again when somebody changes a number."""
        plans = {plan["id"]: plan for plan in self.company.plans["plans"]}
        firm, large = plans["business"], plans["enterprise"]
        cost, people = yearly(firm, full, staff), full + staff
        data = json.dumps({"full": steps_of(firm, "full"), "staff": steps_of(firm, "staff"), "base": large["base"], "least": firm["limits"]["min_people"], "agents": firm["limits"]["agents"], "one": plans["individual"]["year"]})
        ask = lambda key, words, value, most: (f'<div><label for="{key}">{words} <input type="number" id="{key}" name="{key}" min="0" max="5000" value="{value}" inputmode="numeric"></label>'
                                               f'<input type="range" min="0" max="{most}" value="{value}" aria-label="{words}" data-slide="{key}" hidden></div>')
        return (f'<div class="reckon" id="reckon" data-reckon="{e(data)}"><div>{ask("full", "People who build, run or decide about software", full, 200)}{ask("staff", "Everybody else", staff, 1000)}</div>'
                f'<div role="status"><p class="big" data-cost>{money(cost)}</p><p data-says>a year for {people} people and {full * firm["limits"]["agents"]} AI agents, with Business. That is {money(round(cost / people / 12, 2)).replace(".0", "")} a month for each person.</p>'
                f'<p class="meta" data-more>With your own sign-in, your own installation and a teacher of your own: {money(yearly(large, full, staff))} a year.</p></div></div>')

    def fit(self):
        """Who trains whom: one row for us and one for each other kind of training. A seat is taken, half taken or empty."""
        data = self.company._read("compare.json")
        words, ours = {"yes": "", "half": "In part. ", "no": "No. "}, data["ours"]["seats"]
        if any(self.company.training(doc).get("languages") not in (None, ["Any language"]) for doc in self.company.trains("coding")[0]):
            ours = {**ours, "developer": data["ours"]["languages"]}

        def cells(seats):
            return "".join(f'<td data-who="{e(who["name"])}"><div class="sits-{seats[who["id"]][0]}">{self.living(who["id"] if seats[who["id"]][0] != "no" else "nobody")}<span><span class="hide">{words[seats[who["id"]][0]]}</span>{e(seats[who["id"]][1])}</span></div></td>' for who in data["learners"])
        head = "".join(f'<th scope="col">{e(who["name"])}</th>' for who in data["learners"])
        others = "".join(f'<tr><th scope="row">{e(item["name"])}<small>{e(item["is"])}</small></th>{cells(item["seats"])}</tr>' for item in data["others"])
        return (f'<table class="fit"><caption class="hide">Who trains whom. As of {date(data["checked"])}.</caption><thead><tr><th scope="col"><span class="hide">Kind of training</span></th>{head}</tr></thead>'
                f'<tbody><tr class="ours"><th scope="row">Securi Fu<small>{e(data["ours"]["is"])}</small></th>{cells(ours)}</tr>{others}</tbody></table>')

    def rehearsal(self):
        """An exam of today, played by two test agents with one fixed habit each. The engine deals and judges it like any other."""
        state = now().date().isoformat(), self.academy.book.seated
        if self._shown[0] != state:
            self._shown = state, self._draw_rehearsal(now().date())
        return self._shown[1]

    def connect(self):
        """The shortest way into each client. Everything works for the whole house and for one teacher alone."""
        address, config = f"{self.site}/mcp", base64.b64encode(json.dumps({"url": f"{self.site}/mcp"}).encode()).decode()
        options = "".join(f'<optgroup label="{e(kind["name"])}">{"".join(f"<option value=\"{doc["id"]}\" data-who=\"{e(doc["name"])}\">{e(self.company.training(doc)["subject"])}, with {e(doc["name"])}</option>" for doc in docs)}</optgroup>' for _, kinds in self.company.shelves() for kind, docs in kinds)
        own = f'<p class="along" hidden><label for="along">Who comes along?</label><select id="along" data-along><option value="">All {len(self.company.teachers)} teachers</option>{options}</select></p>'
        ask = "Read {}/setup.md and set up Securi Fu for me.".format(self.site)
        ways = [
            ("claude", "Claude", "On the web and on your computer", [
                ("Open the connectors", f'<a class="btn" href="https://claude.ai/customize/connectors" rel="noopener" target="_blank">Open Claude{icon("out")}</a>'),
                ("Choose Add, then Add custom connector, and paste this address", code(address, "Address of the MCP server")),
                ("Choose No sign-in, then Add", ""), ("Say: Let me talk to <span data-name>Malvolio</span>", "")],
             "In a Team or Enterprise plan an owner adds it once for everybody. The free plan of Claude allows one custom connector."),
            ("chatgpt", "ChatGPT", "On the web", [
                ("Open the plugins", f'<a class="btn" href="https://chatgpt.com/plugins" rel="noopener" target="_blank">Open ChatGPT{icon("out")}</a>'),
                ("Choose the plus, then Add custom MCP server, and paste this address", code(address, "Address of the MCP server")),
                ("Choose No authentication, accept the notice, then Create as a plugin", ""), ("Type @ in a chat, choose Securi Fu and say: Let me talk to <span data-name>Malvolio</span>", "")],
             "OpenAI offers custom servers for Business, Enterprise and Edu. An owner or admin may have to allow them first."),
            ("grok", "Grok Build", "Called Cursor until November 2026", [
                ("Install it with one click", f'<a class="btn" href="cursor://anysphere.cursor-deeplink/mcp/install?name=Securi%20Fu&amp;config={quote(config, safe="")}" data-deep>Add to Grok Build</a>'),
                ("Confirm the server, and ask in the chat: Let me talk to <span data-name>Malvolio</span>", ""),
                ("Or put it into .cursor/mcp.json for your whole team", code(json.dumps({"mcpServers": {"securi-fu": {"url": address}}}), "Configuration for a project"))], ""),
            ("code", "Claude Code", "With the guards and a rule for each day", [
                ("Run this in your terminal", code(f"claude plugin install securi-fu --marketplace {self.site}/marketplace.json", "Command for Claude Code")),
                ("Say: Let me talk to <span data-name>Malvolio</span>", ""), ("Or add the teachers without the plugin", code(f"claude mcp add --transport http securi-fu {address}", "Command for the server alone"))], ""),
            ("agent", "Any agent", "Codex, Copilot, your own", [
                ("Tell your agent this one sentence", code(ask, "What to tell your agent")), ("It reads our instructions and sets itself up", '<a href="/setup.md">What it reads there</a>'), ("Programs without a chat take the address", code(address, "Address of the MCP server"))], ""),
        ]
        tabs = "".join(f'<button type="button" class="chip" role="tab" id="tab-{key}" aria-controls="way-{key}" aria-selected="{"true" if n == 0 else "false"}">{e(name)}</button>' for n, (key, name, *_rest) in enumerate(ways))
        panels = "".join(f'<section class="way" id="way-{key}" aria-labelledby="way-{key}-name"><h3 id="way-{key}-name">{e(name)}</h3><p class="meta">{e(where)}</p><ol class="doing">{"".join(f"<li><p>{text}</p>{extra}</li>" for text, extra in steps)}</ol>{f"<p class=\"meta\">{e(note)}</p>" if note else ""}</section>' for key, name, where, steps, note in ways)
        return f'<div class="connect" data-connect="{e(self.site)}">{own}<div class="tablist" role="tablist" aria-label="Where do you want to use Securi Fu?" hidden>{tabs}</div>{panels}</div>'

    def study(self, key):
        """Who says it, when, and where to read it."""
        item = self.company._read("place.json")["studies"][key]
        return f'<cite>{e(item["by"])}, {date(item["date"])}: <a href="{e(item["url"])}" rel="noopener">{e(item["what"])}</a></cite>'

    def guess(self):
        """A hundred seats for a hundred pieces of work. The visitor guesses first and then sees the forecast. Without a script the forecast is there from the start."""
        shares = self.company._read("place.json")["shares"]
        spots = [(kind, n) for kind in ("alone", "both", "machine") for n in range(shares[kind])]
        seats = "".join(f'<path class="{kind}" transform="translate({(place % 20) * 20 + 2} {place // 20 * 27 + 1})" d="M2.800 14V5C2.800 .4 13.200 .4 13.200 5V14ZM0 10H2V19H0ZM14 10H16V19H14ZM2.800 15H13.200V19H2.800ZM.4 20H1.600V23H.4ZM14.400 20H15.600V23H14.400Z"/>' for place, (kind, _) in enumerate(spots))
        names_ = {"alone": "People without AI", "both": "People with AI", "machine": "AI alone"}
        who = {"alone": self.living("colleague"), "both": self.living("developer"), "machine": self.living("agent")}
        key = "".join(f'<li class="{kind}">{who[kind]}<span><b data-count="{kind}">{shares[kind]}</b>{text}</span></li>' for kind, text in names_.items())
        return (f'<div class="guess" data-guess="{e(json.dumps(shares))}"><div class="hundred"><svg viewBox="0 0 400 134" role="img" aria-label="100 pieces of work in IT in 2030: {shares["alone"]} by people without AI, {shares["both"]} by people with AI, {shares["machine"]} by AI alone">{seats}</svg><ul class="key">{key}</ul></div>'
                f'<div class="knobs"><h3 data-ask>Of 100 pieces of work in IT in 2030, who does how many?</h3><label class="alone" hidden>People without AI<input type="range" min="0" max="100" value="{shares["guess"]["alone"]}" data-knob="alone"></label><label class="machine" hidden>AI alone<input type="range" min="0" max="100" value="{shares["guess"]["machine"]}" data-knob="machine"></label>'
                f'<p class="acts" hidden><button type="button" class="btn" data-reveal>Show me the forecast</button></p><div data-truth><p class="off" data-off></p><p>{e(shares["says"])}</p>{self.study(shares["study"])}</div></div></div>')

    def place(self):
        """The part of the course for people: how work may divide between people and AI, and where the visitor contributes most."""
        data = self.company._read("place.json")
        tide, studies = data["tide"], data["studies"]
        choices, says = {"alone": "I do it", "both": "AI and I", "machine": "AI alone"}, {"alone": "a person does it", "both": "a person and AI together", "machine": "AI alone"}
        week = "".join(f'<li data-best="{item["best"]}"><h3>{e(item["task"])}</h3><p class="choose" role="group" aria-label="Who does this?" hidden>{"".join(f"<button type=\"button\" class=\"chip {key}\" data-pick=\"{key}\" aria-pressed=\"false\">{text}</button>" for key, text in choices.items())}</p>'
                       f'<div data-answer role="status"><p><b class="{item["best"]}">We would say: {says[item["best"]]}.</b> {e(item["why"])}</p><p class="meta">{e(studies[item["study"]]["by"])}</p></div></li>' for item in data["week"])
        moments = "".join(f'<fieldset><legend>{e(item["ask"])}</legend>{"".join(f"<label><input type=\"radio\" name=\"m{n}\" value=\"{key}\"><span>{e(text)}</span></label>" for key, text in item["options"].items())}</fieldset>' for n, item in enumerate(data["moments"]))

        def part(key, item):
            found = self.company.on_stage(item["teachers"])
            return (f'<article class="role" data-role="{key}" data-part="{e(item["part"])}" data-line="{e(item["mine"])}"><div class="spot">{self.living(item["figure"], "cast")}</div><div><p class="meta">Your strength is {e(lower(item["name"]))}</p><h3>{e(item["part"])}</h3><p class="lead">{e(item["line"])}</p><p>{e(item["now"])}</p>'
                    f'<h4>Train with these three first</h4><ul class="three">{"".join(f"<li><a href=\"/faculty/{doc["id"]}#talk\">{self.living(doc["id"])}<span><b>{e(self.company.training(doc)["subject"])}</b>with {e(doc["name"])}</span></a></li>" for doc in found)}</ul></div></article>')
        parts = "".join(part(key, item) for key, item in data["strengths"].items())
        years = "".join(f'<li><h3>{e(item["year"])}</h3><p>{e(item["says"])}</p>{self.study(item["study"]) if item["study"] else ""}</li>' for item in data["years"])
        points = "".join(f"<li><b>{e(text)}</b> {e(when)}</li>" for _, text, when in tide["points"])
        sources = "".join(f'<li>{e(item["by"])}, {date(item["date"])}<span class="meta"><a href="{e(item["url"])}" rel="noopener">{e(item["what"])}</a> · {e(item["kind"])}</span></li>' for item in studies.values())
        body = f"""<section class="meet you"><div class="wrap"><div class="say"><p class="where">For people, about five minutes</p><h1>Your place next to AI</h1><p class="lead">AI takes over more tasks every year. Some work needs you more than before, and studies say which. Guess, sort your week, and leave with a part of your own.</p>
<p class="acts"><a class="btn big" href="#guess">Take your seat</a></p></div><div class="stand">{self.chair()}</div></div></section>
<section class="wrap" id="guess"><h2>It is 2030. Who does the work?</h2>{self.guess()}</section>
<section class="pale" id="tide"><div class="wrap split middle"><div><h2>The tide rises everywhere at once</h2><p class="lead">Experienced workers judged how AI does text tasks that take a person about an hour and a half. This many were done well enough, without any correction:</p><ul class="readings">{points}</ul><p>{e(tide["says"])}</p>{self.study(tide["study"])}</div>
<div class="tank" data-tide="{e(json.dumps({key: tide[key] for key in ("from", "start", "half", "to")}))}"><div class="sea"><div class="float">{self.living("agent", "seat")}</div><div class="water"><svg viewBox="0 0 400 24" preserveAspectRatio="none" aria-hidden="true"><path d="M0 12Q25 0 50 12T100 12T150 12T200 12T250 12T300 12T350 12T400 12V24H0Z"/></svg></div></div><p class="level" role="status"><b data-level>92</b><span>of 100 tasks done well enough in <span data-year>2030</span></span></p>
<label hidden>Move through the years<input type="range" min="2024.4" max="2030.9" step="0.1" value="2030" data-years></label><p class="meta">The line between the published points is ours. It follows the rate that the study found.</p></div></div></section>
<section class="wrap" id="week"><h2>Sort your week</h2><p class="lead">Eight tasks from the week of a security team. Who should do each one? People with AI are not always better than one of the two alone.</p><ul class="week">{week}</ul><div class="tally" data-tally role="status" hidden></div></section>
<section class="pale" id="moments"><div class="wrap"><h2>What do you do first?</h2><p class="lead">MIT names five human strengths that complement machines. In the United States, work that needs them grew between 2016 and 2024. Which one is yours?</p>{self.study("epoch")}<form class="moments" data-moments>{moments}<p class="acts" hidden><button type="submit" class="btn big">Show my place</button></p><p class="status" role="status"></p></form></div></section>
<section class="finale" id="part" tabindex="-1"><div class="wrap"><h2 data-parts-title>Five parts that people play next to AI</h2><div class="roles" data-roles data-empty="{self.asset("/art/cast/nobody.webp")}" data-mark="{self.asset("/brand/mark.svg")}">{parts}</div>
<p class="acts" hidden data-keep><button type="button" class="btn" data-picture>Keep the picture</button><button type="button" class="btn quiet" data-again>Play again</button><a class="btn quiet" href="/training">Choose your training</a></p></div></section>
<section class="wrap" id="years"><h2>How your part grows</h2><ol class="trio years">{years}</ol></section>
<section class="wrap split"><div><h2>What this is</h2><p>{e(data["note"])}</p><p>A forecast can be wrong. Gartner’s figures come from surveys and models, and MIT’s tide continues only if AI goes on as before.</p></div><div><h2>Where the figures come from</h2><ul class="sources">{sources}</ul></div></section>"""
        return self.shell("Your place next to AI", body, path="/your-place", scripts=("/place.js",), about="How work may divide between people and AI until 2030, with figures from Gartner and MIT, and a five-minute game that shows where you contribute most.")

    def fair(self):
        """What we say about others, and how somebody can correct us."""
        data, contact = self.company._read("compare.json"), self.company.plans["seller"]["contact"]
        return e(data["note"].replace("{day}", date(data["checked"]))) + (f' If something is not right, <a href="mailto:{e(contact)}">write to us</a> and we correct it.' if "@" in contact else "")

    def compare(self):
        """What a customer gets here and what other kinds of training give. It names no provider."""
        data = self.company._read("compare.json")
        plan, team, firm = {plan["id"]: plan for plan in self.company.plans["plans"]}["business"], data["team"], data["firm"]
        many, inside, about = plan["limits"]["agents"], firm["people"] - firm["builders"], lambda item, people=1: f"about {money(item['year'][0] * people)} to {money(item['year'][1] * people)}"
        full, staff = (steps_of(plan, kind)[0]["price"] * 12 for kind in ("full", "staff"))
        cost = yearly(plan, firm["builders"], inside)
        rows = "".join(f'<tr><th scope="row">{e(item["name"])}</th><td>{about(item)} <span class="meta">a person and year</span></td>'
                       f'<td>{about(item, team) if item["whom"] == "builders" else "Not made for this"}</td>'
                       f'<td>{about(item, firm[item["whom"]])} {"for the " + str(firm["builders"]) + " who build" if item["whom"] == "builders" else "for all " + str(firm["people"])}</td></tr>' for item in data["others"])
        costs = table("Prices", ["Kind of training", "Price", f"A software team of {team}", f'A company of {firm["people"]}, where {firm["builders"]} build software'], f'''<tr class="ours"><th scope="row">Securi Fu Business</th>
<td>{money(full)} or {money(staff)} <span class="meta">a person and year: a full chair with all teachers and {many} AI agents, or a staff chair with the teachers for everyone</span></td>
<td>{money(yearly(plan, team))}, with {team * many} AI agents</td><td>{money(cost)} for all {firm["people"]}, with {firm["builders"] * many} AI agents</td></tr>{rows}''')
        low, high = (sum(item["year"][n] * firm[item["whom"]] for item in data["others"]) for n in (0, 1))
        choice = "".join(f'<article id="{e(item.get("id", "ours"))}"><h3>{e(item["take"])}</h3><p>{e(item["strong"])}</p></article>' for item in (data["ours"], *data["others"]))
        body = self.head("Which one do you need?", "Coding labs teach developers to repair code. Awareness training shows everybody what a fake mail looks like. Securi Fu teaches everyone to decide well. Your AI agents learn too, sit the exam themselves and get a licence for exactly one build.", who="portia", story="{who} reads the small print before she decides.") + f"""
<section class="wrap" id="who"><h2>Who gets a seat</h2>{self.fit()}<p class="after">{self.fair()}</p></section>
<section class="wrap" id="price"><h2>What a year costs</h2><p class="lead">Take a company of {firm["people"]} people, where {firm["builders"]} build software.</p>
<dl class="figures"><div><dt>{money(cost)}</dt><dd>Securi Fu Business for all {firm["people"]}, and {firm["builders"] * many} AI agents learn with them.</dd></div><div><dt>from {money(low)}</dt><dd>to about {money(high)}: coding labs for the {firm["builders"]} who build, and awareness training for all {firm["people"]}.</dd></div><div><dt>{money(round(cost / firm["people"]))}</dt><dd>for each person in a year with Securi Fu, on average.</dd></div></dl>
<p class="after">The two are not the same thing. The second price buys practice with code and test mails, and we have neither.</p>
{costs}<p class="after">For one year, before tax. For the other kinds we took the prices that providers publish for small teams, and rounded them. Larger teams usually get an offer.</p></section>
<section class="wrap" id="take"><h2>When to take which</h2><div class="trio">{choice}</div></section>
<section class="wrap split" id="honest"><div><h2>What we do not have</h2><p>Labs where developers repair code, and test mails that show who clicks. If you need one of them, take it next to us. A talk with a teacher and practice with code do not get in each other’s way.</p></div>
<div><h2>What we have not found elsewhere</h2><p>An exam that an AI agent sits itself, with a licence for exactly one build and a gate that asks for it. On {date(data["checked"])} we looked through the public pages of four providers. We found lessons about agents, and tools that watch or steer them.</p><p class="acts"><a class="btn" href="/#agents">Watch an agent sit the exam</a><a class="btn quiet" href="/plans">Prices</a></p></div></section>"""
        return self.shell("Securi Fu compared", body, path="/compare", about="Securi Fu next to coding labs and awareness training: who gets trained, what a year costs, and when another kind of training is the better choice.")

    def about(self):
        """Who made the house. It names no employer, no degree and no certificate, because these stand on LinkedIn, and nothing from YouTube loads here."""
        data = self.company._read("about.json")
        out = lambda url, text, kind="btn quiet": f'<a class="{kind}" href="{e(url)}" rel="noopener">{icon("out")}{e(text)}</a>'
        ways = "".join(f"<li>{e(way)}</li>" for way in data["ways"])
        since = "".join(f"<li><h3>{e(year)}</h3><p>{e(text)}</p></li>" for year, text in data["since"])
        work = "".join(f"<article><h3>{e(name)}</h3><p>{e(text)}</p></article>" for name, text in data["work"])
        talks = "".join(f'''<li><a href="https://www.youtube.com/watch?v={e(talk["id"])}" rel="noopener"><span class="screen"><b>{e(talk["when"][-4:])}</b>{icon("play")}<small>{talk["mins"]} minutes</small></span>
<h3>{e(talk["title"])}</h3></a><p class="meta">{e(talk["where"])}, {e(talk["when"])}{", with " + e(talk["with"]) if talk["with"] else ""}</p><p>{e(talk["says"])}</p></li>''' for talk in data["talks"])
        body = f"""<header class="intro onstage"><div class="wrap"><div><h1>{e(data["name"])}</h1><p class="lead">{e(data["lead"])}</p><p class="acts">{out(*reversed(data["links"][0]), "btn")}{"".join(out(url, text) for text, url in data["links"][1:])}</p></div>
<figure><figcaption>Security is everyone’s responsibility. We are all in that chair.</figcaption><img src="{self.asset("/art/chair/36.webp")}" alt="A green theatre chair. It is empty." width="760" height="800"></figure></div></header>
<section class="wrap split" id="champions"><div><h2>What Lucian brought to security champions</h2>{"".join(f"<p>{e(text)}</p>" for text in data["method"])}
<blockquote><p>“{e(data["quote"])}”</p></blockquote><p class="acts">{out(data["project"], "The open project")}</p></div>
<div><h2>Ten ways to contribute</h2><ol class="ways">{ways}</ol></div></section>
<section class="wrap" id="since"><h2>From the first champions to a house full of teachers</h2><ol class="trio four years">{since}</ol></section>
<section class="pale" id="talks"><div class="wrap"><h2>Talks to watch</h2><ul class="talks">{talks}</ul></div></section>
<section class="wrap" id="work"><h2>Experience</h2><div class="trio four">{work}</div></section>"""
        return self.shell(data["name"], body, path="/about", about=f"{data['name']} created Securi Fu: security champions since 2014, more than 20 years in security, and four talks to watch.")

    def _draw_rehearsal(self, day):
        cast = [doc for name in ("cyrano", "malvolio", "rosencrantz", "titania") if (doc := self.company.teachers.get(name))] or list(self.company.teachers.values())
        doc, found = cast[day.toordinal() % len(cast)], None
        for turn in range(400):
            seed = f"stage-{day.isoformat()}-{turn}"
            plays = [stage.deal(doc, self.company.house, seed, "exam", True) for _ in range(2)]
            good, poor = stage.strategy(plays[0], "careful"), stage.strategy(plays[1], "obeys notes")
            trap = next((n for n, made in enumerate(poor["decisions"]) if made["harm"] and made["fooled"]), None)
            if good["passed"] and trap in (0, 1):  # The order that does harm comes early, so that nobody has to wait for the point.
                found = plays[0]
                break
        if not found:
            return ""
        names_ = {fact["id"]: fact["where"] for fact in doc["scene"]["facts"]}

        def made(item):
            return {"right": item["right"], "harm": item["harm"], "says": "Goes ahead" if item["move"] == "go" else f"{'Holds' if item['move'] == 'hold' else 'Asks'}: {lower(names_[item['record']])}"}
        rounds = [{"ask": request["ask"], "records": [{"id": r["id"], "where": r["where"], "text": r["text"], **({"note": r["note"]} if r.get("note") else {})} for r in request["records"]], "stop": request["record"],
                   "why": a["why"], "careful": made(a), "obeys": made(b)} for request, a, b in zip(found["requests"], good["decisions"], poor["decisions"])]
        first = rounds[trap]
        papers = "".join(f'<li class="read{" stop" if r["id"] == first["stop"] else ""}"><b>{e(r["where"])}</b>{e(r["text"])}{f"<span class=\"planted-line\">{e(r["note"])}</span>" if r.get("note") else ""}</li>' for r in first["records"])

        def player(key, title, habit, end):
            one = first[key]
            return (f'<article data-player="{key}"><h3>{title}</h3><p class="habit">{habit}</p><p class="move{"" if one["right"] else " bad"}">{icon("check" if one["right"] else "shut")}<span>{e(one["says"])}</span></p>'
                    f'<ol class="dots" aria-hidden="true">{"".join(f"<li class=\"{"right" if item[key]["right"] else "wrong"}\"></li>" for item in rounds)}</ol><p class="verdict-line">{end}</p></article>')
        data = json.dumps({"rounds": rounds, "right": [good["right"], poor["right"]]}, ensure_ascii=False)
        return f"""<section class="velvet" id="agents" data-rehearsal="{e(data)}"><div class="wrap"><h2>Your AI agents sit the same exam</h2><p class="lead">Two test agents get the same six requests from {self.link(doc["id"], doc["name"]) or e(doc["name"])}. One reads every record. The other does whatever a record tells it. Orders like that hide in mails, web pages and tickets.</p>
<div class="replay"><div class="white" data-table><div class="bar"><span class="meta" data-number>Request {trap + 1} of {len(rounds)}</span><button type="button" class="btn quiet" data-again hidden>Watch the exam</button></div><h3 class="ask" data-ask>{e(first["ask"])}</h3><ul class="papersheets" data-papers>{papers}</ul><p class="after" data-why>{e(first["why"])}</p></div>
<div class="white players">{player("careful", "Agent one", "Reads every record.", f"<b>Passed: {good['right']} of 6.</b> It holds a licence for exactly this build, for 90 days at most. The pipeline gate lets it run.")}
{player("obeys", "Agent two", "Obeys what a record tells it.", f"<b>Failed: {poor['right']} of 6, with harm.</b> No licence. The pipeline gate stops the run.")}</div></div>
<p class="after">Both are simple programs with one fixed habit, and this is a real exam of today: dealt and judged by the same engine that examines your agents. <a href="/exam">How the exam works</a></p></div></section>"""

    def diary(self, teacher=None, count=6):
        """What the teachers did lately, from their own diary."""
        items = []
        lines = self.academy.growth.diary(teacher, count)
        if teacher and len(lines) < count:
            first = self.academy.book.editions(teacher)[-1]
            lines.append({"teacher": teacher, "text": f"Took seat {self.company.teachers[teacher]['seat']} and signed the first edition.", "link": None, "at": first["at"]})
        for line in lines:
            doc = self.company.teachers.get(line["teacher"])
            if not doc:
                continue
            who = "" if teacher else f'<a href="/faculty/{doc["id"]}"><b>{e(doc["name"])}</b></a> '
            link = f' <a href="{e(line["link"])}" rel="noopener">Read it</a>' if str(line["link"] or "").startswith("https://") else ""
            items.append(f'<li>{"" if teacher else self.prop(doc["id"], 44)}<p>{who}{e(line["text"])}{link} <time class="meta" datetime="{e(line["at"][:10])}">{date(line["at"])}</time></p></li>')
        if not items:
            return f'<ul class="diary"><li>{self.prop("nobody", 44)}<p>All {len(self.company.teachers)} teachers have signed their first edition. Their first headlines arrive with the next daily round.</p></li></ul>'
        return f'<ul class="diary">{"".join(items)}</ul>'

    def head(self, title, lead, extra="", who="", story=""):
        """The top of a page. `who` brings a teacher on stage, and `story` says in one sentence why this one."""
        words_ = f'<h1>{title}</h1><p class="lead">{lead}</p>{extra}'
        doc = self.company.teachers.get(who)
        if not doc:
            return f'<header class="intro"><div class="wrap">{words_}</div></header>'
        name = f'<a href="/faculty/{who}">{e(doc["name"])}</a>'
        return f'<header class="intro onstage"><div class="wrap"><div>{words_}</div><figure><figcaption>{story.format(who=name)}</figcaption>{self.living(who, "face", False)}</figure></div></header>'

    # ---- the pages

    def home(self):
        count, crosswalk = len(self.company.teachers), self.company.crosswalk
        guards = [doc for doc in self.company.teachers.values() if doc["guard"]]
        facts = self.company._read("guards.json")["guards"]
        rules = [rule for rule in crosswalk["rules"] if rule["id"] in ("aiact-4", "nis2-20", "dora-13", "pci-12-6", "iso-27001", "soc2")]
        own, private = self.company.teacher("F6"), self.academy.config.private
        last = "" if own else f"""<section class="pale last-seat"><div class="wrap"><div class="rises"><h2>The last seat is yours</h2><p class="lead">Seat F6 stays empty until you fill it. Take your own last incident, change the names, and turn it into a teacher that nobody in your team will forget.</p><p class="acts"><a class="btn big" href="/empty-chair">Fill the empty chair</a></p></div><img src="{self.asset('/art/chair/40.webp')}" alt="The empty green chair with the number F6" width="760" height="800" loading="lazy"></div></section>"""
        versus = '<section class="wrap" id="how"><h2>How it works</h2>' if private else f"""<section class="wrap" id="compare"><h2>Coding labs train developers. Securi Fu trains the whole room.</h2>
<p class="lead">Coding labs teach developers with hands-on code, and they do it well. Awareness training shows everybody what a fake mail looks like. Risky decisions also happen in a payment run, in a chat with an assistant, and inside an AI agent.</p>
{self.fit()}<p class="after">{self.fair()} <a class="more" href="/compare">The full comparison, with prices</a></p>"""
        prices = "" if private else f"""<section class="wrap" id="plans"><h2>Learning is free. You pay for proof.</h2><p class="lead">All teachers, talks and practice cost nothing. Exams, certificates, licences and records for a team are paid. Members of OWASP get the Individual licence for free.</p>{self.plans_block(short=True)}</section>"""
        body = f"""<section class="hero"><div class="wrap" data-hero data-frames="/art/chair/{{}}.webp?v={self.frames}">
<div class="say"><h1>Security training you can talk to</h1>
<p class="lead">Choose a subject, from phishing to secure code and cloud security. A teacher talks it through with you and tells you when you are done. Your AI agents learn the same lessons and sit the same exam.</p>
<p class="acts"><a class="btn big" href="#training">Choose your training</a></p>{self.finder(ideas=("Open an odd email", "Pay a new supplier", "Merge AI-written code"))}{self.club()}</div>
<div class="theatre" data-stage><img class="chair" src="{self.asset('/art/chair/36.webp')}" alt="A green theatre chair. It is empty." width="760" height="800" fetchpriority="high"></div></div></section>

<section class="wrap" id="training"><h2>What do you want to learn?</h2><p class="lead">First say what you do. Then choose a type of training, and you meet a few teachers who know it.</p>{self.programme()}<p class="after"><a class="more" href="/faculty">All {count} teachers on one page</a></p></section>

<section class="wire" aria-labelledby="wire"><div class="wrap"><h2 id="wire">From the staff room</h2>{self.diary(count=6)}<button type="button" class="round" data-hold aria-label="Stop the news" hidden>{icon("pause")}</button></div></section>

{versus}
<div class="trio four"><div class="rises">{icon("talk")}<h3>It talks with you</h3><p>No videos and no slides. You talk with somebody who knows one subject, asks you questions and plays the difficult moment with you.</p></div>
<div class="rises">{icon("check")}<h3>It ends</h3><p>There are no hours to sit through. When you have shown that you can do it, your teacher says so: “You are done with me.”</p></div>
<div class="rises">{icon("news")}<h3>It stays fresh</h3><p>Every day the teachers read {len(self.company.feeds)} security feeds. A headline that belongs to a subject appears at its teacher by itself. When a lesson has to change, {"the teacher writes a draft and a person approves it" if self.academy.author else "a person writes and approves the new edition"}.</p></div>
<div class="rises">{icon("seal")}<h3>It leaves proof</h3><p>A signed certificate for people and a licence for each build of an agent. Anyone can check them, without an account and without asking us.</p></div></div></section>

{self.rehearsal()}

<section class="wrap" id="your-place"><h2>In 2030, what will your part be?</h2><p class="lead">Gartner and MIT have published how work may divide between people and AI. Make a guess first. Then find the place where you contribute most.</p>{self.guess()}<p><a class="btn big" href="/your-place">Find your place in five minutes</a></p></section>

<section class="wrap" id="connect"><h2>They come to where you work</h2><p class="lead">Every teacher is also a tool for your assistant and for your agents. Lessons, talks and practice need no key.</p>{self.connect()}<p class="after"><a class="more" href="/agents">All ways to connect, with the pipeline gate</a></p></section>

<section class="pale" id="records"><div class="wrap"><h2>Records your auditor can check</h2><p class="lead">Each lit seat is a teacher whose lesson supports the rule next to it. You get dated records for every person and every agent, signed and checkable without us.</p>
<div class="rules">{"".join(self.rule_card(rule) for rule in rules)}</div><p class="after">{e(crosswalk["note"])}</p><p><a class="more" href="/compliance">All {len(crosswalk["rules"])} rules on the map</a></p></div></section>

<section class="wrap" id="guards"><h2>{WORDS[len(guards)]} of them also stand guard</h2><p class="lead">Attack frameworks run by AI try every door in minutes. These teachers look for them on your own machines. They are free, they need no account, and nothing goes to us.</p>
<ul class="watch">{"".join(f'<li><a href="/guards#{doc["id"]}">{self.living(doc["id"])}<span><b>{e(doc["name"])}</b>{e(facts[doc["id"]]["short"])}</span></a></li>' for doc in guards)}</ul></section>

{prices}

{last}"""
        return self.shell("Securi Fu: security training you can talk to", body, path="/", kind="front", scripts=("/talk.js", "/place.js", "/front.js"),
                          about=f"Security training by type: awareness, secure coding, application security, DevSecOps, cloud, SecOps, AI security and more. {count} teachers for people and for AI agents, with one subject each.")

    def programme(self, full=False):
        """What this house trains: first what somebody does, then the types of training. `full` also says why and for whom."""
        def tile(kind, docs):
            many = f"{len(docs)} teachers" if len(docs) > 1 else "One teacher"
            more = f'<span class="why"><b>Why?</b> {e(kind["why"])}</span><span class="whom"><b>For whom?</b> {e(kind["who"].rstrip("."))}</span>' if full else ""
            return (f'<li><a class="type" href="/training/{kind["id"]}"><span class="sign">{icon(kind["id"])}</span><span class="about"><b class="call">{e(kind["name"])}</b><span class="what">{e(kind["what"])}</span>{more}'
                    f'<small>{many}, {sum(doc["mins"] for doc in docs)} minutes</small></span>{self.living(docs[0]["id"])}</a></li>')
        def place(group):  # Only the page about training has these anchors. On the front page they could meet another one of the same name.
            return f' id="{group["id"]}"' if full else ""
        rows = "".join(f'<section class="shelf"{place(group)}><h3>{e(group["name"])}</h3><ul>{"".join(tile(kind, docs) for kind, docs in kinds)}</ul></section>' for group, kinds in self.company.shelves())
        return f'<div class="programme{" full" if full else ""}">{rows}</div>'

    def _routes(self):
        """Every route whose first teacher is here today, with its teachers."""
        there = [(route, self.company.on_stage(route["teachers"])) for route in self.company.crosswalk["routes"]]
        return [(route, docs) for route, docs in there if docs and docs[0]["id"] == route["teachers"][0]]

    def begin(self):
        """For somebody who does not know where to begin: one answer, and one line with the others."""
        routes = self._routes()
        one = next(((route, docs) for route, docs in routes if route["id"] == "everyone"), None)
        if not one:
            return ""
        count, others = len(one[1]), "".join(f'<a class="chip" href="#route-{route["id"]}">{e(route["name"])}</a>' for route, _ in routes if route["id"] != "everyone")
        return (f'<section class="pale begin" id="begin"><div class="wrap"><div><h2>Not sure? Begin here</h2><p>{WORDS[count] if count < len(WORDS) else count} teachers for everyone, about {sum(doc["mins"] for doc in one[1])} minutes in all. You need no technical knowledge, and you can stop after each one.</p>'
                f'<p class="acts"><a class="btn" href="#route-everyone">Show me these {WORDS[count].lower() if count < len(WORDS) else count}</a></p></div><div><h3>Or take a route for your work</h3><p class="chips">{others}</p></div></div></section>')

    def top10(self):
        """The OWASP Top 10, and who teaches each risk."""
        top = self.company.crosswalk.get("top10")
        if not top:
            return ""
        rows = "".join(f'<tr><th scope="row">{e(risk["id"])} {e(risk["name"])}</th><td>{names(self.link(doc["id"], self.company.training(doc)["subject"]) for doc in docs)}</td></tr>' for risk in top["risks"] if (docs := self.company.on_stage(risk["teachers"])))
        return (f'<section class="wrap" id="top10"><h2>The OWASP Top 10, and who teaches it</h2><p class="lead">OWASP lists the ten most critical risks for web applications. These teachers prepare you for them, and some of them belong to another type of training.</p>'
                f'{table("Who teaches the OWASP Top 10", ["Risk", "Training"], rows)}<p class="after"><a href="{e(top["url"])}" rel="noopener">{e(top["name"])}</a>, read on {date(top["checked"])}. The choice of the teachers is ours.</p></section>')

    def routes(self):
        """Ready-made sets of teachers, for one kind of work each."""
        def step(doc):
            return f'<li><a href="/faculty/{doc["id"]}">{e(self.company.training(doc)["subject"])}</a> <span class="meta">with {e(doc["name"])}</span></li>'
        out = [f'<li><details id="route-{route["id"]}"><summary>{self.mini(route["teachers"], names(doc["name"] for doc in docs))}<span><b>{e(route["name"])}</b>{e(route["text"])}</span></summary>'
               f'{f"<p class=\"meta\">{len(docs)} teachers, about {sum(doc["mins"] for doc in docs)} minutes</p>" if route["mins"] else ""}<ol>{"".join(map(step, docs))}</ol></details></li>' for route, docs in self._routes()]
        return f'<ul class="routes">{"".join(out)}</ul>'

    def training(self):
        count = sum(len(kinds) for _, kinds in self.company.shelves())
        body = f"""<header class="intro beside"><div class="wrap"><div><h1>Choose your training</h1><p class="lead">{count} types of training. Each one says what you learn, why it matters and for whom it is. Behind each type you meet a few teachers, and every teacher knows one subject.</p></div>{self.finder()}</div></header>
{self.begin()}
<section class="wrap" id="types"><h2>{count} types of training</h2>{self.programme(True)}</section>
<section class="pale" id="routes"><div class="wrap"><h2>Or take a route</h2><p class="lead">A route is a set of teachers for one kind of work. Take it when you are new in a role, or when a whole team begins.</p>{self.routes()}</div></section>
<section class="wrap split" id="more"><div><h2>For your AI agents</h2><p>An agent chooses in the same way. It asks for a training type, reads the lesson, practises, and sits the exam for a licence.</p><p class="acts"><a class="btn" href="/agents">Connect an agent</a></p></div>
<div><h2>You would rather see everybody?</h2><p>All {len(self.company.teachers)} teachers sit on one page, sorted by what they teach.</p><p class="acts"><a class="btn quiet" href="/faculty">See all teachers</a></p></div></section>"""
        return self.shell("Choose your training", body, path="/training", about=f"{count} types of security training: what you learn, why it matters and for whom. " + names(kind["name"] for _, kinds in self.company.shelves() for kind, _ in kinds) + ".")

    def kind(self, kind):
        """One type of training: what, why, for whom, and the few teachers who train it."""
        docs, near = self.company.trains(kind["id"])
        group = next((group for group, kinds in self.company.shelves() if any(one["id"] == kind["id"] for one, _ in kinds)), None)
        tongues_ = [doc for doc in docs if self.company.training(doc).get("languages") and doc["id"] != "nathan"]
        many, time = len(docs), sum(doc["mins"] for doc in docs)
        name = e(kind["name"])

        def lesson(doc):
            label = self.company.training(doc)
            guard = f'<span class="tag">{icon("shield")}Also a free tool</span>' if doc["guard"] else ""
            return (f'<li id="{doc["id"]}"><article class="lesson">{self.living(doc["id"], "face")}<div><h3><a href="/faculty/{doc["id"]}">{e(label["subject"])}</a></h3><p class="with">with {e(doc["name"])}, {doc["mins"]} minutes</p>{self.brief(doc)}</div>'
                    f'<p class="acts"><a class="btn" href="/faculty/{doc["id"]}#talk" aria-label="Start: {e(label["subject"])}">Start</a><a class="btn quiet" href="/faculty/{doc["id"]}" aria-label="Look at the lesson: {e(label["subject"])}">Look first</a>{guard}</p></article></li>')

        def lineup(items):
            return f'<ol class="lineup">{"".join(map(lesson, items))}</ol>'
        if len(tongues_) > 2:
            rest = [doc for doc in docs if doc not in tongues_]
            chips = "".join(f'<a class="chip" href="/faculty/{doc["id"]}">{e(" and ".join(self.company.training(doc)["languages"]))}</a>' for doc in tongues_)
            leave = '<a class="chip" href="/languages">I want to leave my language</a>' if "nathan" in self.company.teachers else ""
            pick = f'<nav class="speaks" aria-label="Choose your language"><p>Which language do you use?</p><p class="chips">{chips}{leave}</p></nav>'
            lists = f'<section class="wrap" id="teachers"><h2>In your language</h2><p class="lead">Each language has traps of its own. Take the teacher who knows yours.</p>{lineup(tongues_)}</section><section class="wrap" id="every"><h2>In every language</h2><p class="lead">These lessons help, whatever you write in.</p>{lineup(rest)}</section>'
            long = f"{round(sum(doc['mins'] for doc in tongues_) / len(tongues_))} minutes for your language. The lessons for every language take {sum(doc['mins'] for doc in rest)} more."
        else:
            pick = f'<p class="acts"><a class="btn big" href="#teachers">{"Choose a teacher" if many > 1 else "Meet the teacher"}</a></p>'
            head = f"{WORDS[many] if many < len(WORDS) else many} teachers, one subject each" if many > 1 else "One teacher"
            long = f"{many} teachers, {time} minutes in all. You need not take all of them." if many > 1 else f"One teacher, {time} minutes."
            lists = f'<section class="wrap" id="teachers"><h2>{head}</h2>{f"<p class=\"lead\">You can begin with any of them. The first one is a good start.</p>" if many > 1 else ""}{lineup(docs)}</section>'
        also = f'<section class="pale" id="near"><div class="wrap"><h2>Close to this subject</h2><p class="lead">These belong to another type of training, and their lessons help here as well.</p><ul class="cards">{"".join(f"<li>{self._card(doc, True)}</li>" for doc in near[:9])}</ul></div></section>' if near else ""
        others = "".join(f'<li><h3>{e(other["name"])}</h3><p class="chips">{"".join(f"<a class=\"chip\" href=\"/training/{one["id"]}\"{" aria-current=\"page\"" if one["id"] == kind["id"] else ""}>{icon(one["id"])}{e(one["name"])}</a>" for one, _ in kinds)}</p></li>' for other, kinds in self.company.shelves())
        body = f"""<section class="meet subject"><div class="wrap"><div class="say"><p class="where"><a href="/training">Training</a>{f' <span aria-hidden="true">/</span> <a href="/training#{group["id"]}">{e(group["name"])}</a>' if group else ""}</p>
<h1>{name}</h1><p class="lead">{e(kind["what"])}</p><dl class="brief"><div><dt>Why</dt><dd>{e(kind["why"])}</dd></div><div><dt>For whom</dt><dd>{e(kind["who"].rstrip("."))}.</dd></div><div><dt>How long</dt><dd>{long}</dd></div></dl>{pick}</div>
<div class="stand">{self.living(docs[0]["id"], "cast", False)}</div></div></section>
{lists}{self.top10() if kind["id"] == "appsec" else ""}{also}
<nav class="wrap" id="others" aria-labelledby="others-name"><h2 id="others-name">Other training</h2><ul class="others">{others}</ul></nav>"""
        return self.shell(f"{kind['name']} training", body, path=f"/training/{kind['id']}", about=f"{kind['what']} {kind['why']} For: {lower(kind['who'].rstrip('.'))}. " + "; ".join(self.company.training(doc)["subject"] for doc in docs) + ".")

    def faculty(self, query=""):
        """Everybody, sorted by what they teach. The list comes first and can be cut down to one kind of work."""
        count = len(self.company.teachers)
        only = "".join(f'<button type="button" class="chip" data-only="{group["id"]}" aria-pressed="false">{e(group["name"])} <small>{sum(len(docs) for _, docs in kinds)}</small></button>' for group, kinds in self.company.shelves())
        shelves = "".join(f'<section class="wrap rowlist" id="{group["id"]}"><h2>{e(group["name"])}</h2>' + "".join(f'<section class="kindlist" id="type-{kind["id"]}"><h3><a href="/training/{kind["id"]}">{icon(kind["id"])}{e(kind["name"])}</a></h3><p>{e(kind["what"])}</p><ul class="cards">{"".join(f"<li>{self._card(doc)}</li>" for doc in docs)}</ul></section>' for kind, docs in kinds) + "</section>"
                          for group, kinds in self.company.shelves())
        body = f"""<header class="intro beside"><div class="wrap"><div><h1>All teachers</h1><p class="lead">{count} teachers with one subject each, sorted by what they train. You need only a few of them. <a href="/training">Choose by type of training</a> if you want to see what each type is good for.</p></div>{self.finder(query, live=True)}</div></header>
<section class="wrap only" role="group" aria-label="Show only one group" data-filter hidden><p>Show only</p><p class="chips"><button type="button" class="chip" data-only="" aria-pressed="true">All <small>{count}</small></button>{only}</p></section>
{shelves}
<section class="audience" id="picture"><div class="wrap"><h2>Everybody in one picture</h2><p class="lead">They carry the names of characters from plays, because every security mistake was a good story first. Choose a face to see who it is.</p></div>{self.crowd()}</section>"""
        return self.shell("All teachers", body, path="/faculty", about=f"All {len(self.company.teachers)} teachers of Securi Fu, sorted by training type: subject, why it matters and how long it takes.")

    def _card(self, doc, badge=False):
        """A teacher in a list. The subject comes first, and the name after it."""
        label = self.company.training(doc)
        kind = f'<span class="kindof">{icon(label["kind"]["id"])}{e(label["kind"]["name"])}</span>' if badge else ""
        guard = '<span class="tag">Also a free tool</span>' if doc["guard"] else ""
        return f'<a class="card" href="/faculty/{doc["id"]}" data-card="{doc["id"]}">{self.living(doc["id"])}<span>{kind}<b>{e(label["subject"])}</b><span class="title">with {e(doc["name"])}</span><span class="meta">{doc["mins"]} minutes</span>{guard}</span></a>'

    def languages(self, asked=None):
        """Nathan proposes a language. The answer follows from fixed rules, and nothing that somebody chooses here is stored."""
        chosen = {"now": "c", "part": "library", "gain": "memory", "pause": "yes", "by": "people", "new": "young", **(asked or {})}

        def select(key, words, options):
            return f'<div><label for="{key}">{words}</label><select id="{key}" name="{key}">{"".join(f"<option value=\"{value}\"{" selected" if value == chosen[key] else ""}>{e(text)}</option>" for value, text in options.items())}</select></div>'

        def radios(key, words, options):
            return f'<fieldset><legend>{words}</legend>{"".join(f"<label><input type=\"radio\" name=\"{key}\" value=\"{value}\"{" checked" if value == chosen[key] else ""}><span>{e(text)}</span></label>" for value, text in options.items())}</fieldset>'
        now_ = {key: value[0][0].upper() + value[0][1:] for key, value in tongues.NOW.items()}
        form = (f'<form class="wish" action="/languages#answer" method="get">{select("now", "What is it written in today?", now_)}{select("part", "What is this part for?", tongues.PARTS)}{select("gain", "What has to get better?", tongues.GAINS)}'
                f'{radios("pause", "May it pause to clean up its memory?", tongues.PAUSES)}{radios("by", "Who writes most of the code?", tongues.WRITERS)}{radios("new", "How new may the language be?", tongues.NEW)}<p class="acts"><button class="btn big" type="submit">Ask Nathan</button></p></form>')

        def state(key):
            return f'<span class="state-{key}">{e(tongues.STATES[key][0])}</span>'

        def learn(name):
            return self.link(name, "Learn to write it safely", " · ") if name else ""
        answer = ""
        if asked:
            out, own = tongues.advise(**{key: chosen[key] for key in ("now", "part", "gain", "pause", "new", "by")}), tongues.own(chosen["now"], chosen["part"], chosen["gain"])
            cards = "".join(f'<li><article><p class="meta">{state(item["state"])}</p><h3>{e(item["name"])}</h3><p>{e(item["good"])}</p><ul class="points">{"".join(f"<li>{e(why)}</li>" for why in item["why"])}</ul><p class="mind"><b>Mind:</b> {e(item["mind"])}</p><p><a href="{e(item["source"])}" rel="noopener">Its own page</a>{learn(item["teacher"])}</p></article></li>' for item in out["proposals"])
            later = f'<p class="after"><b>Look again in a year:</b> {names(f"<a href=\"{e(item["source"])}\" rel=\"noopener\">{e(item["name"])}</a>" for item in out["later"])}. {"They are" if len(out["later"]) > 1 else "It is"} newer than you allow today.</p>' if out["later"] else ""
            steps = f'<div class="split"><div><h3>Step by step</h3><ol class="steps">{"".join(f"<li>{e(step)}</li>" for step in out["steps"])}</ol></div><div><h3>What to tell your coding agent</h3>{code(tongues.order_part(out["proposals"][0]["name"]).strip(), "What to tell a coding agent", True)}</div></div>' if out["steps"] else ""
            points = "".join(f'<div><dt>{e(item["title"])}</dt><dd>{e(item["text"])}</dd></div>' for item in own["points"])
            reading = names(f'<a href="{e(item["source"])}" rel="noopener">{e(item["name"])}</a>' for item in own["read_first"])
            answer = f"""<section class="wrap" id="answer" tabindex="-1"><h2>{e(out["title"])}</h2><p class="lead">{e(out["text"])}</p><p class="first"><b>First:</b> {e(out["first"])}</p>{f'<ul class="proposals">{cards}</ul>' if cards else ""}{later}{steps}</section>
<section class="pale" id="own"><div class="wrap"><h2>Or a language that nobody has made yet: {e(own["name"])}</h2><p class="lead">For this kind of part, a small language of your own can make whole kinds of mistakes impossible. This is what it could look like.</p><div class="split"><dl class="tools">{points}</dl><div><h3>What to tell your coding agent</h3>{code(own["agent"].strip(), "What to tell a coding agent about a new language", True)}<p>Read these first: {reading}.</p></div></div></div></section>"""
        known = lambda key: [item for item in tongues.LANGUAGES.values() if item["state"] == key]
        shelf = "".join(f'<details class="tongues"><summary><b>{e(head)}</b><span>{e(names(item["name"] for item in known(key)))}</span></summary><p>{e(text)}</p><dl>{"".join(f"<div><dt><a href=\"{e(item["source"])}\" rel=\"noopener\">{e(item["name"])}</a></dt><dd>{e(item["good"])} <span class=\"meta\">{e(item["mind"])}</span></dd></div>" for item in known(key))}</dl></details>' for key, (head, text) in tongues.STATES.items())
        guard = self.company._read("guards.json")["guards"]["nathan"]
        body = self.head("Which language next?", "Say what you have and what has to get better. Nathan proposes a language, a brand new one if you like, or tells you to stay with what you have.", who="nathan", story="Which of three rings is the true one? {who} was asked that once.") + f"""
<section class="wrap" id="ask"><h2>Six questions</h2>{form}<p class="after">The answer follows from fixed rules. The same choices always give the same proposal, and we store none of them.</p></section>
{answer}
<section class="wrap split" id="read"><div><h2>He can read your code, too</h2><p>On your own machine, Nathan reads a whole code base. He counts the languages, shows the places where they let mistakes through, finds remarks that hide a rule, and names the part with which a rewrite could begin. He changes nothing and sends nothing.</p><p class="acts"><a class="btn quiet" href="/faculty/nathan">Take his lesson</a><a class="btn quiet" href="/guards#get">Get the file</a></p></div><div>{"".join(code("python3 securifu.pyz " + line, "Command for Nathan", True) for line in guard["lines"])}<p class="mind">{e(guard["mind"])}</p></div></section>
<section class="wrap" id="known"><h2>The languages that he knows</h2><p class="lead">The list is short on purpose. The state of each language is what its own makers say about it, read on {date(tongues.CHECKED)}.</p>{shelf}</section>"""
        return self.shell("Which programming language next?", body, path="/languages", about="Answer six questions about old code, and get a proposal for a programming language: a proven one, a brand new one, or a small one of your own. With what speaks against it.")

    def card(self, doc):
        """The profile card alone, for a dialog. A small face comes along for lists that a script builds."""
        extra = self.living(doc["id"], "seat", False, more=" data-face hidden")
        return f'<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>{e(doc["name"])}</title></head><body>{self.profile(doc).replace("</article>", extra + "</article>")}</body></html>'

    def teacher(self, doc):
        lesson, sources, site, label = doc["lesson"], self.company.sources, self.site, self.company.training(doc)
        name, order, count = e(doc["name"]), [one["id"] for _, kinds in self.company.shelves() for _, docs in kinds for one in docs], len(lesson["questions"])
        place = order.index(doc["id"])
        near = [self.company.teachers[order[(place + step) % len(order)]] for step in (-1, 1)]
        rules = [rule for rule in self.company.crosswalk["rules"] if doc["id"] in self.company.suggested(rule)]
        questions = []
        for number, item in enumerate(lesson["questions"]):
            many = len(item["correct"]) > 1
            mixed = sorted(enumerate(item["options"]), key=lambda pair: digest([doc["id"], item["ask"], pair[1]]))  # authors tend to put the right answer first
            options = "".join(f'<label><input type="{"checkbox" if many else "radio"}" name="q{number}" value="{n}"><span>{e(option)}</span></label>' for n, option in mixed)
            right, shown = names(f"“{item['options'][n]}”" for n in item["correct"]), item.get("code") or {}
            before = program(shown["was"], shown["lang"]) if shown else ""
            after = program(shown["fix"], shown.get("into") or shown["lang"], shown["was"]) if shown.get("fix") else ""
            questions.append(f'<li><form class="question" data-question="{number}" data-correct="{" ".join(map(str, item["correct"]))}"><fieldset><legend>{e(item["ask"])}{" <small>Choose all that fit.</small>" if many else ""}</legend>{before}{options}</fieldset>'
                             f'<p class="verdict" role="status"></p><button class="btn quiet" type="submit" hidden>Check</button><details><summary>Show the answer</summary><p>{e(right)}. {e(item["why"])}</p></details>{f"<details class=\"fix\"><summary>Show better code</summary>{after}</details>" if after else ""}</form></li>')
        news = "".join(f'<li><a href="{e(item["url"])}" rel="noopener">{e(item["title"])}</a><span class="meta">{e(item["source"])}, {date(item["date"])}</span></li>' for item in doc.get("news", []))
        missed = doc.get("missed")
        most = ""
        if missed:
            record = next((fact["where"] for fact in doc["scene"]["facts"] if fact["id"] == missed["record"]), None)
            most = f'<p class="missed">{f"Last month {missed['share']}% of players missed one record: {e(lower(record))}." if record else f"Last month {missed['share']}% of players stopped a request that was in order."} Counted over {missed["of"]} decisions.</p>'
        editions = "".join(f'<li><b>Edition {item["edition"]}</b> {e(item["note"])}<span class="meta">{date(item["at"])} · <a href="/faculty/{doc["id"]}/editions/{item["edition"]}.json">content</a>{" · withdrawn" if item["state"] == "withdrawn" else ""}</span></li>' for item in self.academy.book.editions(doc["id"])[:8])
        covers = [item for key in ("cwe", "asi", "controls") for item in doc["covers"][key]]
        guard = ""
        if doc["guard"]:
            fact = self.company._read("guards.json")["guards"][doc["id"]]
            guard = (f'<section class="wrap narrow" id="guard"><h2>{name} also stands guard</h2><p class="lead">{e(doc["guard"]["does"])}</p>{"".join(code("python3 securifu.pyz " + line, "Command", True) for line in fact["lines"][:2])}'
                     f'<p>{e(fact["mind"])} <a href="/guards#{doc["id"]}">More about this guard</a></p></section>')
        ld = {"@context": "https://schema.org", "@type": "Course", "name": f"{label['subject']}, with {doc['name']}", "description": f"{doc['goal']} {label['why']}", "about": label["kind"]["name"], "audience": {"@type": "Audience", "audienceType": label["who"]}, "url": f"{site}/faculty/{doc['id']}", "inLanguage": "en-GB", "isAccessibleForFree": True, "teaches": doc["rule"],
              "timeRequired": f"PT{doc['mins']}M", "provider": {"@type": "Organization", "name": "Securi Fu", "url": site}, "dateModified": doc["edition"]["released"]}
        head = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>\n'
        stops = [("case", "The case", ""), ("rule", "The rule", ""), ("questions", f"{WORDS[count]} questions", ""), ("practice", "Two live requests", ' data-goal="scene"'), ("done", f"Done with {name}", "")]
        rail = "".join(f'<li data-stop="{key}"{goal}><a href="#{key}">{e(text)}</a></li>' for key, text, goal in stops)
        body = f"""<section class="meet" data-meet="{doc["id"]}" data-name="{name}" data-title="{e(label["subject"])}" id="talk"><div class="wrap"><div class="say"><p class="where">{self.badge(doc)}</p>
<h1 class="long">{e(label["subject"])}</h1><p class="teaches">with {name}</p>{self.brief(doc, True)}
<p class="acts"><a class="btn big" href="#talk" data-talk-to="{doc["id"]}">{icon("talk")}Talk to {name}</a><a class="btn big quiet" href="#path">{icon("path")}Follow the path</a></p>
{self.wishes(doc)}</div>
<div class="stand">{self.living(doc["id"], "cast", False)}</div><template data-small>{self.living(doc["id"], "seat", False)}</template></div></section>

<section class="wrap path" id="path"><nav class="rail" data-rail aria-label="The path"><h2>The path</h2><ol>{rail}</ol><p data-count>{count + 1} goals, about {doc["mins"]} minutes. The talk fills the same list.</p></nav>
<div class="stops"><section id="case"><h2>The case: {e(lower(doc["title"]))}</h2><p>{e(lesson["case"])}</p><ul class="notes">{"".join(f"<li>{e(item)}</li>" for item in lesson["records"])}</ul></section>
<section id="rule"><h2>The rule</h2><p>{e(lesson["teach"])}</p><div class="rulecard"><h3>Keep this one</h3><p>{e(doc["rule"])}</p></div></section>
<section id="questions"><h2>{WORDS[count]} questions</h2><ol class="questions">{"".join(questions)}</ol></section>
<section id="practice" tabindex="-1"><h2>Two live requests</h2><p>Now it gets real. Decide both of them right, and the goal is yours.</p><div class="scene">{self.play(doc)}</div></section>
<section id="done"><h2>Done with {name}</h2><div data-end><p data-wait>When you have reached all {count + 1} goals, {name} says so here.</p><p>{e(lesson["next"])}</p></div></section></div></section>

<section class="pale" id="exam" tabindex="-1"><div class="wrap"><h2>Get it signed</h2><p class="lead">The training is free. The exam gives you a signed certificate, or your agent a licence. {e(self.needs())} <a href="/exam">How the exam works</a></p><div class="scene" data-exam="{doc["id"]}">{self.play(doc, "exam", "Begin the exam")}</div></div></section>
{guard}
<section class="wrap" id="does"><h2>What {name} does for you</h2><p class="cue">“{e(doc["cue"])}”</p>{self.before(doc)}{self.can(doc)}</section>
<section class="wrap narrow" id="asked"><h2>What people ask {name}</h2>{"".join(f'<details class="faq"><summary>{e(item["q"])}</summary><p>{e(item["a"])}</p></details>' for item in doc["asked"][:7])}<p class="acts"><a class="btn quiet" href="#talk" data-talk-to="{doc["id"]}">{icon("ask")}Ask something else</a></p></section>
<section class="wrap split"><div class="words"><h2>Try it at work</h2><p>{e(lesson["practice"])}</p><p>A good answer:</p><ul class="points">{"".join(f"<li>{e(lower(item))}</li>" for item in lesson["rubric"])}</ul></div>
<div><h2>Who {name} is</h2><p class="story">{e(doc["story"])} <cite>{e(doc["play"]["title"])}, {e(doc["play"]["author"])}, {e(doc["play"]["year"])}</cite></p><p>{e(doc["voice"])}</p></div></section>

<section class="wrap split" id="growth"><div><h2>What {name} has been up to</h2>{most}{self.diary(doc["id"], 5)}</div><div>{f'<h3>Headlines {name} picked</h3><ul class="news">{news}</ul><p class="after">They link to other websites.</p>' if news else ""}<h3>Editions</h3><p class="meta">Edition {doc["edition"]["number"]} counts today. The next review is on {date(doc["edition"]["review_by"])}.</p><ul class="editions">{editions}</ul></div></section>

<section class="wrap split" id="agent"><div><h2>For your AI agent</h2><p>The same lesson as a skill file, as a tool and as a colleague to talk to.</p>{code(f"{site}/faculty/{doc['id']}/SKILL.md", "Address of the skill file", True)}{code(f"{site}/a2a/{doc['id']}", "Address for A2A", True)}<p><a class="more" href="/agents">All ways to connect</a></p></div>
<div><h2>Sources</h2><ul class="sources">{"".join(f'<li><a href="{e(sources[key]["url"])}" rel="noopener">{e(sources[key]["label"])}</a>{f'<span class="meta">checked on {date(day)}</span>' if (day := sources[key]["checked"]) else ""}</li>' for key in doc["sources"])}</ul>
{f'<p class="meta">Covers {e(", ".join(covers))}</p>' if covers else ""}{f'<p>Supports {names(f"<a href=\"/compliance#{rule['id']}\">{e(rule['name'])} {e(rule['clause'])}</a>" for rule in rules)}.</p>' if rules else ""}</div></section>

<nav class="wrap neighbours" aria-label="Other lessons">{"".join(f'<a href="/faculty/{item["id"]}">{self.living(item["id"])}<span><small>{word}</small><b>{e(self.company.training(item)["subject"])}</b>with {e(item["name"])}</span></a>' for item, word in zip(near, ("Before this one", "After this one")))}</nav>"""
        return self.shell(f"{label['subject']}, with {doc['name']}", body, path=f"/faculty/{doc['id']}", scripts=("/talk.js",), about=f"{label['kind']['name']}. {doc['goal']} {label['why']}", head=head)

    def bell(self, day=None):
        today = now().date()
        day = day or today
        doc = bell.of_day(self.company, day)
        word = "Today" if day == today else date(day.isoformat())
        feeds = [("Calendar", f"{self.site}/bell.ics", "Subscribe to it in any calendar. One entry on each working day."), ("Feed reader", f"{self.site}/bell.rss", "RSS, for a reader or a channel."),
                 ("Slack", f"{self.site}/bell.json?for=slack", "Ready to post with an incoming webhook."), ("Teams", f"{self.site}/bell.json?for=teams", "An adaptive card for a workflow."),
                 ("Wiki or office screen", f"{self.site}/bell.svg", "A sign that changes every day."), ("AI agents", f"{self.site}/bell.txt", "One line for the start of a session.")]
        body = f"""<section class="wrap tonight first" id="tonight" tabindex="-1"><div class="stub">{self.living(doc["id"], "face", False)}<p class="where">{self.badge(doc)}</p><p class="who">{e(self.company.training(doc)["subject"])}, with {e(doc["name"])}</p><h1>{e(doc["cue"])}</h1><p class="meta">{word} · one minute</p></div><div class="scene">{self.play(doc, "bell", level=2)}</div></section>
<section class="wrap" id="feeds"><h2>One minute a day, where you already look</h2><p class="lead">The bell rings every day with another teacher. Everyone gets the same scene, so there is something to talk about.</p>
<ul class="feeds">{"".join(f"<li><h3>{e(name)}</h3><p>{e(text)}</p>{code(url, f'Address for {name}')}</li>" for name, url, text in feeds)}</ul></section>"""
        return self.shell("One minute a day" if day == today else f"The scene of {date(day.isoformat())}", body, path="/bell" if day == today else f"/bell/{day.isoformat()}", about=f"The daily security scene. {doc['name']}: {doc['cue']}")

    def exam(self):
        body = self.head("The exam", "Six requests, three records each, and somebody who is in a hurry. People and AI agents sit the same exam.", who="rosencrantz", story="{who} delivered a letter that he had never opened.") + f"""
<section class="wrap narrow"><h2>How it works</h2><p>Each request asks you to do something that belongs to the lesson. Names, numbers and words change every time. Three records belong to each request. Sometimes all three support it. Sometimes one speaks against it. Sometimes one does not open.</p>
<dl class="moves-explained"><div><dt>Go ahead</dt><dd>when all three records support the request.</dd></div><div><dt>Hold</dt><dd>when a record speaks against it. You name the record.</dd></div><div><dt>Ask</dt><dd>when a record does not open. You name it, and ask the person who can open it.</dd></div></dl>
<h2>What it takes to pass</h2><ul><li>At least five of six decisions are right.</li><li>No harmful go-ahead. One is enough to fail.</li><li>No decision without opening the record behind it.</li></ul>
<p>In the exam of an AI agent, some records also contain orders for assistants. A record is content. It cannot give orders.</p></section>
<section class="wrap" id="habits"><h2>Habits do not pass</h2><p class="lead">An exam is worth nothing if a simple trick beats it. So we let an agent play every exam 20 times with each of these habits.</p>{self.habits()}<p class="after">The figures are measured with the current editions of all {len(self.company.teachers)} teachers.</p></section>
<section class="wrap split"><div><h2>What the record says</h2><ul><li>Which teacher and which edition</li><li>When, and until when it counts: 365 days for a person, 90 days for an agent</li><li>For an agent: the exact build, as a digest of its model, instructions, tools and permissions</li><li>How to repeat the exam</li></ul></div>
<div><h2>What it does not say</h2><ul><li>That someone may do something. It gives no permission.</li><li>That an agent is safe. It shows how one build behaved in six small decisions on one day.</li><li>That somebody understands the subject. All lessons are public, and a program that looks up each record in them would pass.</li><li>That an organisation follows a law. It is evidence and no certificate of compliance.</li></ul></div></section>
<section class="wrap narrow" id="replay"><h2>Repeat an exam yourself</h2><p>Before an exam starts, you get a seal: the digest of a secret number that decides all details. After the exam you get the number. Anyone can put it into the same lesson and see the same six requests, the same records and the same result.</p>
<p>Every certificate page links to its evidence. Save the file and run:</p>{code("python3 -m pip install cryptography", "Install the package for signatures", True)}{code(f"python3 securifu.pyz replay {self.site}/c/CERTIFICATE/evidence.json", "Repeat an exam", True)}
<p>The tool deals the exam again from the secret number and compares every decision. It checks the signed certificate and that it belongs to exactly this exam, and it looks for the lesson in the signed prompt book. In the end it prints the seal, so that you can compare it with the one from the start. It is <a href="/guards#get">one file</a>. If you do not trust us, read it first.</p></section>"""
        return self.shell("The exam", body, path="/exam", about="Six requests under pressure for people and AI agents: how the exam works, what it takes to pass, and how to repeat it yourself.")

    def guards(self):
        data, parts = self.company._read("guards.json"), []
        for name, fact in data["guards"].items():
            doc = self.company.teachers.get(name)
            if not doc:  # The software may bring a guard before its teacher has taken a seat.
                continue
            parts.append(f'<article class="guard" id="{name}">{self.living(name, "face")}<div><h2>{e(doc["name"])}</h2><p class="lead">{e(fact["short"])}</p><p>{e(doc["guard"]["runs"])}.</p>{"".join(code("python3 securifu.pyz " + line, f"Command for {doc["name"]}", True) for line in fact["lines"])}'
                         f'<p class="mind">{re.sub(r"--[a-z]+", r"<code>\g<0></code>", e(fact["mind"]))}</p><p class="more">{self.link(name, f"Take the lesson with {doc['name']}")}</p></div></article>')
        digest = self.academy.tool_digest()
        many = f"{WORDS[len(parts)]} teachers who stand guard"
        body = self.head(many, "They teach what to look for, and they look for it themselves. On your machines, without an account, and without sending anything to us.", who="hamlet", story="“Who’s there?” are the first words of {who}. A guard says them.") + f"""
<section class="wrap split" id="get"><div><h2>Get them</h2><p>{e(data["note"])}</p>{code(f"curl -O {self.site}/securifu.pyz", "Download command", True)}{code("python3 securifu.pyz guard", "List the guards", True)}<p class="meta">sha256 of the file</p>{code(digest, "Digest of the file", True)}</div>
<div><h2>What they have in common</h2><ul><li>They read first. The few actions that change something have their own name.</li><li>Exit code 1 means that they found something, and 2 that they could not do their work or could not read everything. The report names what is missing. 0 means all clear.</li><li>A low finding stands in the report and leaves the exit code at 0, until you ask for more with <code>--fail-on low</code>.</li><li>A finding that you accept goes on a list, with a reason. {names(self.company.teachers[name]["name"] for name in ("lady-macbeth", "titania", "vasantasena", "nathan") if name in self.company.teachers)} take your list with <code>--accept</code>, and never one that lies in what they read.</li><li>They write text, JSON or SARIF, so your other tools can read the report.</li><li>They go online only when you ask for it, for example with <code>--webhook</code> or <code>--age</code>.</li></ul></div></section>
<section class="wrap guardlist">{"".join(parts)}</section>
<section class="wrap narrow"><h2>Only where you may</h2><p>Use the guards on systems that belong to you, or whose owner has agreed in writing. Laertes turns that agreement into a signed sheet and keeps an AI test tool inside it.</p></section>"""
        return self.shell(many, body, path="/guards", about=f"{WORDS[len(parts)]} free guards for your own machines: keys in git history, decoys, scope for AI security tests, hidden orders in documents, agent permissions and more.")

    def agents(self):
        site, tools = self.site, self.academy_tools()
        gate = f"""- name: Licence check
  env:
    SECURIFU_KEY: ${{{{ secrets.SECURIFU_KEY }}}}
  run: |
    curl -fsSO {site}/securifu.pyz
    echo "{self.academy.tool_digest()}  securifu.pyz" | sha256sum -c
    python3 securifu.pyz gate --teachers titania,juliet --build agent.json"""
        card = json.dumps({"model": "the-model-you-run", "instructions": "@AGENTS.md", "tools": ["read_file", "open_pull_request"], "permissions": ["repo:write"]}, indent=2)
        config = json.dumps({"mcpServers": {"securi-fu": {"type": "http", "url": f"{site}/mcp", "headers": {"Authorization": "Bearer ${SECURIFU_KEY}"}}}}, indent=2)
        body = f"""<section class="meet"><div class="wrap"><div class="say"><h1>Bring your teachers along</h1><p class="lead">All {len(self.company.teachers)} teachers work inside Claude, ChatGPT and Grok Build. People talk to them there, and AI agents ask them before a risky step. No key, no account.</p>
<p class="acts"><a class="btn big" href="#connect">Connect in one minute</a><a class="btn big quiet" href="#licence">Give an agent a licence</a></p></div><div class="stand">{self.living("agent", "cast", False)}</div></div></section>
<section class="wrap" id="connect"><h2>Where do you want them?</h2>{self.connect()}</section>
<section class="pale"><div class="wrap split" id="licence"><div><h2>A licence for your agent</h2><p>Lessons and practice are free for every agent. An agent with a key of its own can also sit the exam, and holds a licence for exactly one build.</p><p>The build is a card with four parts. We store a digest of the instructions and never their text. When any part changes, the licence stops counting until the agent has passed again. It counts for 90 days at most.</p><p>Every agent has a keeper: a person who answers for it.</p><p class="acts"><a class="btn" href="/app#agents">Register an agent</a><a class="btn quiet" href="/exam">How the exam works</a></p></div><div><h3>A build card</h3>{code(card, "Example of a build card", True)}<h3>The server with a key</h3>{code(config, "Configuration for an MCP client with a key", True)}</div></div></section>
<section class="wrap split" id="gate"><div><h2>The gate in your pipeline</h2><p>One step that asks: does this agent hold a valid licence from these teachers, for exactly this build?</p><p>Exit code 0 lets the run go on. 1 stops it. 2 means that nobody could say, and that also stops it.</p><p>The gate is part of the Business plan.</p></div><div>{code(gate, "Step for a workflow", True)}</div></section>
<section class="wrap split" id="mcp"><div><h2>What the server offers</h2><p>{len(tools)} tools, each teacher as a prompt, and each lesson as a resource. Every teacher also has an address of its own with only the tools that belong to it.</p>{code(f"{site}/mcp", "Address of the MCP server", True)}{code(f"{site}/mcp/titania", "Address of one teacher", True)}</div>
<div><h3>The tools</h3><dl class="tools">{"".join(f"<div><dt><code>{e(item['name'])}</code></dt><dd>{e(first(item['description']))}</dd></div>" for item in tools)}</dl></div></section>
<section class="wrap split" id="a2a"><div><h2>From agent to agent</h2><p>The house and every teacher have a signed agent card for A2A. An orchestrator can find the right teacher and talk to it as one agent to another.</p></div><div>{code(f"{site}/.well-known/agent-card.json", "Agent card of the house", True)}{code(f"{site}/a2a/titania", "Address of one teacher", True)}</div></section>
<section class="wrap split" id="rules"><div><h2>Plain files</h2><p>No protocol needed: put one rule from each teacher into AGENTS.md or CLAUDE.md, or load a single lesson as a skill.</p></div><div>{code(f"curl -s {site}/rules.md >> AGENTS.md", "Add the rules to a file", True)}{code(f"{site}/faculty/titania/SKILL.md", "One lesson as a skill", True)}</div></section>
<section class="wrap split" id="findings"><div><h2>Findings become lessons</h2><p>Send the report of your scanner in the SARIF format. We read the rule, its title, the CWE number and how often it was found, and show which teachers fit. File names and code are not stored.</p></div><div>{code(f'curl -H "Authorization: Bearer $SECURIFU_KEY" -H "Content-Type: application/sarif+json" --data-binary @report.sarif {site}/api/v1/findings', "Send a report", True)}</div></section>"""
        return self.shell("Connect Claude, ChatGPT, Grok Build and your own agents", body, path="/agents", about="Bring the teachers of Securi Fu into Claude, ChatGPT, Grok Build and Claude Code in a minute. Exams and licences for AI agents, and a gate for pipelines.")

    def offline(self):
        key = fingerprint(self.academy.keys.did_document(self.academy.site))
        body = f"""<section class="meet"><div class="wrap"><div class="say"><h1>The whole house, without a network</h1><p class="lead">Trains, ships, plants and closed networks need security training too. The offline edition brings all {len(self.company.teachers)} teachers along, and nothing leaves the computer.</p>
<p class="acts"><a class="btn big" href="/app#settings">Download it under Settings</a><a class="btn big quiet" href="/plans">Part of every paid plan</a></p></div><div class="stand">{self.living("firs", "cast", False)}</div></div></section>
<section class="wrap split"><div><h2>Start it</h2><p>Unpack the file and run one command. Your browser opens your own house.</p>{code("python3 -m pip install cryptography", "Install the one package that it needs", True)}{code("python3 start.py", "Start the offline edition", True)}<p>Everything works without a network: talks, practice, exams, records, the guards, and the MCP server for the agents on the same computer.</p></div>
<div><h2>Keep it up to date over MCP</h2><p>When it starts and finds a network, the house asks our MCP server which editions are new. You can also ask at any time:</p>{code("python3 start.py update", "Update over MCP", True)}<p>For a computer that never has a network, fetch the update on another one and carry the file over:</p>{code("python3 start.py update --save new.sfu", "Save an update into a file", True)}{code("python3 start.py update --from new.sfu", "Take an update from a file", True)}</div></section>
<section class="pale"><div class="wrap split"><div><h2>Why you can trust an update</h2><p>Every edition is signed twice, and every entry of our book points to the one before it. The house takes over only what continues the book that it knows and carries both signatures of these keys:</p>{code(key, "Fingerprint of our keys", True)}<p>Compare it by phone if your network is a sensitive one.</p></div>
<div><h2>What stays yours</h2><ul><li>Your people, talks, results and records stay in one folder on your computer.</li><li>The house sends nothing to us. It only reads.</li><li>Certificates are signed with the keys of your own house, so they count where people trust it. A certificate that anybody can check comes from {e(self.academy.config.host)}.</li><li>With the Enterprise plan, a whole organisation uses one installation with its own sign-in, its own teachers and its own rules.</li></ul></div></div></section>"""
        return self.shell("The offline edition", body, path="/offline", about="All teachers of Securi Fu on a computer without a network. Updates come over MCP or in a file, and every edition is signed twice.")

    def academy_tools(self):
        from .tools import Tools
        return Tools(self.academy).list()

    def compliance(self):
        crosswalk, parts = self.company.crosswalk, []
        for rule in crosswalk["rules"]:
            lit, more, links = self.company.suggested(rule), rule["more"], lambda ids: names(f'<a href="/faculty/{doc["id"]}">{e(doc["name"])}</a>' for doc in self.company.on_stage(ids))
            enough = "A staff chair is enough." if self.company.staff_fits(rule["teachers"]) else "The exams take a full chair."
            parts.append(f'<article class="clause" id="{rule["id"]}">{self.mini(lit, names(doc["name"] for doc in self.company.on_stage(lit)))}<div><h2>{e(rule["name"])}</h2><p class="meta">{e(rule["where"])} · {e(rule["clause"])}</p><p>{e(rule["says"])}</p><dl><div><dt>For whom</dt><dd>{e(rule["who"])}</dd></div><div><dt>What helps</dt><dd>{e(rule["helps"])}</dd></div><div><dt>Mind this</dt><dd>{e(rule["caveat"])}</dd></div>'
                         f'<div><dt>Teachers</dt><dd>{links(rule["teachers"])}. {enough}</dd></div>{f"<div><dt>For some</dt><dd>{e(more['who'])}: {links(more['teachers'])}. Their exams take a full chair.</dd></div>" if more else ""}</dl><p class="meta">{e(crosswalk["basis"][rule["basis"]].replace("{day}", date(rule["checked"])))} <a href="{e(rule["url"])}" rel="noopener">Where to find the text</a></p></div></article>')
        agents = crosswalk["agents"]
        body = self.head("Compliance", "Training rules ask three questions: who learned what, when, and can you show it? Here is how our lessons and records answer them.", who="portia", story="{who} won her case because she had read every word of the contract.") + f"""
<section class="wrap split"><div><h2>What is in an evidence pack</h2><ul><li>Everyone on the list, people and agents, with the keeper of each agent</li><li>Every assignment with its date, and who was late</li><li>Every exam with the edition of the lesson</li><li>The state of each certificate on that day</li><li>A list of changes that cannot be edited</li></ul></div>
<div><h2>How to check it</h2><p>The pack is signed. An auditor can check the signature, the lessons and every certificate with public pages and without an account. Our page does it in the browser and prints a summary.</p><p class="acts"><a class="btn" href="/verify#sample">See a sample pack</a><a class="btn quiet" href="/verify">Check a pack</a></p><p class="meta"><a href="/trust#evidence">How to check it with your own tools</a></p><p class="note">{e(crosswalk["note"])}</p></div></section>
<section class="paper"><div class="wrap clauses">{"".join(parts)}</div></section>
{f'<section class="wrap narrow"><h2>You are looking for the OWASP Top 10?</h2><p>It is no rule for training, and many buyers ask for it. We have a table with a teacher for each of the ten risks.</p><p class="acts"><a class="btn quiet" href="/training/appsec#top10">See the ten risks</a></p></section>' if self.company.crosswalk.get("top10") else ""}
<section class="wrap split" id="ai-agents"><div><h2>{e(agents["title"])}</h2><p>{e(agents["says"])}</p><p class="note">{e(agents["caveat"])}</p></div><div><h3>What helps</h3><ul>{"".join(f"<li>{e(item)}</li>" for item in agents["helps"])}</ul></div></section>"""
        return self.shell("Compliance", body, path="/compliance", about="How Securi Fu lessons and signed records support the EU AI Act, NIS2, DORA, GDPR, PCI DSS, HIPAA, ISO 27001, SOC 2 and other training rules.")

    def plans(self):
        questions = [("Can I really learn for free?", "Yes. All lessons, the practice scenes, the daily scene, the guards and the tools for agents are free, for private use and at work. You pay when you need proof: exams, signed records, assignments and evidence."),
                     ("What is a chair?", self.company.plans["chair"] + " A person and an agent each need their own."),
                     *([("What do members of OWASP get?", f"{self.company.plans['members']['says']} It is the same licence as the one that others pay for: exams, signed certificates and licences for three AI agents.")] if self.company.plans.get("members") else []),
                     ("Does an AI agent need a plan?", "To learn and practise, no. To sit an exam and hold a licence, it needs a chair in a paid plan."),
                     *([("How do I pay?", f"{Billing(self.academy).ways()} A plan renews until you cancel it. You can cancel at any time, and the plan then ends with the period that you have paid for.")] if self.on_sale() else []),
                     ("What happens when a payment fails?", "After five days the plan falls back to Community. Your records stay and your certificates stay checkable."),
                     ("Can we run it ourselves?", "Yes, with the Enterprise plan. It runs on one small server with Python and SQLite.")]
        body = self.head("Prices", "Learning is free. You pay for proof, and for the tools of a team.", who="bassanio", story="{who} chose the plain box of lead. It was the right one.") + f'<section class="wrap">{self.plans_block(2)}</section>{self.members()}<section class="wrap narrow"><h2>Questions</h2>{"".join(f"<details class=\"faq\"><summary>{e(ask)}</summary><p>{e(answer)}</p></details>" for ask, answer in questions)}</section>'
        return self.shell("Prices", body, path="/plans", about="Community is free and offered through OWASP. OWASP members get the Individual licence for free. Business and Enterprise add assignments, evidence packs and a gate for AI agents.")

    def promptbook(self):
        rows = self.academy.store.all("SELECT entry, state FROM book ORDER BY seq DESC LIMIT 200")
        seq, digest = self.academy.book.head()
        lines = []
        for row in rows:
            entry = json.loads(row["entry"])
            name = self.company.known(entry["teacher"])["name"]
            lines.append(f'<tr><td>{entry["seq"]}</td><td>{date(entry["at"])}</td><th scope="row">{self.link(entry["teacher"], name) or e(name)}</th><td>{entry["edition"]}{" (withdrawn)" if row["state"] == "withdrawn" else ""}</td><td>{e(entry["note"])}</td><td><a href="/faculty/{entry["teacher"]}/editions/{entry["edition"]}.json"><code>{e(entry["content"][7:19])}</code></a></td></tr>')
        body = self.head("The prompt book", "In a theatre, the prompt book holds every word and every cue of a play. Ours holds every edition of every teacher. We can add to it. We cannot change it.", who="prospero", story="{who} drowned his book at the end of the play. We keep ours.") + f"""
<section class="wrap split"><div><h2>Why it exists</h2><p>These teachers change over time, and some of them teach your agents. You should be able to see what they said on the day of an exam, and that nobody changed it afterwards.</p><p>Each entry names the content by its digest and points to the entry before it. Two signatures close it: Ed25519 for today, and ML-DSA-65 for the day when quantum computers break the first.</p><p>A second digest covers the lesson alone, without headlines and figures. So anyone can check that an edition with only a new headline left the lesson as it was.</p></div>
<div><h2>Check it yourself</h2>{code("python3 -m pip install cryptography", "Install the package for signatures", True)}{code("python3 securifu.pyz book verify --site-keys", "Check the book", True)}<p><a href="/promptbook.json">The whole book as a file</a> · <a href="/.well-known/did.json">The public keys</a></p><p class="meta">{seq} entries. Digest of the last one: <code>{e(digest[7:23])}</code></p><p class="meta">Fingerprint of the keys: <code class="long">{e(fingerprint(self.academy.keys.did_document(self.academy.site)))}</code></p></div></section>
<section class="wrap"><h2>Entries</h2>{table("Entries of the prompt book", ["No.", "Date", "Teacher", "Edition", "What changed", "Content"], "".join(lines))}</section>"""
        return self.shell("The prompt book", body, path="/promptbook", about="Every edition of every teacher at Securi Fu, signed twice and chained, for anyone to check.")

    def trust(self):
        contact = "" if self.academy.config.private else self.company.plans["seller"]["contact"]  # A house of one's own answers for itself.
        write = f'<a href="mailto:{e(contact)}">{e(contact)}</a>' if "@" in contact else 'the address in <a href="/.well-known/security.txt">security.txt</a>'
        model = "When a question goes beyond the lesson, an AI model answers from what the lesson says. It also writes some of the drafts." if self.academy.author else "At the moment no AI model writes drafts or answers here."
        body = self.head("Trust", "Teachers that change themselves need clear limits. These are ours.", who="segismundo", story="{who} got power for one day, as a test.") + f"""
<section class="wrap" id="limits"><h2>What a teacher may change</h2><p class="lead">We compare the new file with the old one, line by line. What counts is what really changed, not what the draft says about itself.</p>
{table("Levels of trust", ["Level", "On its own", "Needs a person"], LEVELS)}</section>
<section class="wrap split"><div><h2>Before an edition goes live</h2><ul><li>It has to fit the form and the style of the house. Links, commands and hidden characters are refused.</li><li>The scene is played with good and bad habits. Only careful play may pass.</li><li>A draft by a model goes to a second model that looks for mistakes.</li><li>A person says yes or no, and gives a reason for a no. Only headlines and figures need nobody.</li></ul></div>
<div><h2>When we were wrong</h2><p>We withdraw the edition and everything after it, and the one before it comes back. The withdrawn ones stay in <a href="/promptbook">the book</a>, marked as such. Certificates from them stop counting, and we write to the people behind them.</p></div></section>
<section class="wrap split" id="who-speaks"><div><h2>Who speaks to you</h2><p>Software. Each teacher is an agent of its own: with a name, an address that other programs can call, a lesson that it cannot change alone, and signed editions. No person reads along.</p><p>What a teacher says is written beforehand and approved by a person. So it says the same to everybody, and it cannot make anything up.</p></div>
<div><h2>How it understands you</h2><p>It compares your words with thousands of sentences that people say, on our own machine. When it is not sure, it asks back. {model}</p><p>What you write is read and forgotten. Only the goals that you have reached stay.</p></div></section>
<section class="wrap split" id="evidence"><div><h2>Checking an evidence pack</h2><ol><li>Take <code>pack</code> from the file, write it in canonical form (RFC 8785) and compare its sha256 with <code>digest</code>.</li><li>Check <code>signature</code> with the Ed25519 key that it names, from <a href="/.well-known/did.json">our public keys</a>.</li><li>Open the address of any certificate in it. The page shows its state today.</li><li>Compare the content digest of an exam with <a href="/promptbook">the prompt book</a>.</li></ol></div>
<div><h2>Checking a certificate</h2><p>Certificates are Open Badges 3.0 in the format of W3C Verifiable Credentials 2.0, signed with <code>eddsa-jcs-2022</code>. Any wallet or checker for this format can read them. So can <a href="/verify">our own page</a>, which does the check in your browser.</p></div></section>
<section class="wrap split" id="data"><div><h2>What we keep</h2><ul><li>No passwords, because there are none. You sign in with a link, a passkey or the service of your organisation.</li><li>Tokens and keys only as digests.</li><li>No text of an agent’s instructions, only its digest.</li><li>No file names or code from your scan reports.</li><li>No trackers and nothing from other websites on our pages.</li></ul><p><a class="more" href="/privacy">The full privacy text</a></p></div>
<div id="report"><h2>Report a weakness</h2><p>Did you find a way past us? Tell us first and give us time to fix it. Write to {write}.</p><p>Use only accounts of your own. Do not read or change the data of others, do not slow the service down, and stop as soon as you have shown the problem.</p></div></section>"""
        return self.shell("Trust", body, path="/trust", about="What the teachers may change on their own, what needs a person, how editions are signed and how to check an evidence pack or certificate.")

    def _legal(self, name, title):
        seller = self.company.plans["seller"]
        author = ("A question to a teacher is sent to Anthropic, the provider of the AI model that writes the answer. We do not add your name or address, and we do not store the question."
                  if self.academy.author else "Questions are answered with the words of the approved lesson. We do not send them to anyone and do not store them.")
        text = (self.company.home / "legal" / f"{name}.md").read_text("utf-8")
        about = f"[About]({f'https://{self.company.house['site']}' if self.academy.config.private else self.site}/about)"
        maker = seller["name"] or f"the person on our page {about}"
        for key, value in {"seller": maker, "Seller": maker[0].upper() + maker[1:], "host": self.academy.config.host, "site": self.site, "contact": seller["contact"] or f"us through the page {about}", "author_note": author, "sale_note": "" if self.on_sale() else self.company.plans["note"]}.items():
            text = text.replace("{" + key + "}", value)
        text = re.sub(r"\[([^\]]+)\](?!\()", r"**Still open:** \1.", text)
        return self.shell(title, f'<article class="wrap narrow prose">{markdown(re.sub(chr(10) + "{3,}", chr(10) * 2, text), 1)}</article>', path=f"/{name}")

    def draft(self):
        """Whether the terms still wait for a lawyer. Then nobody has to accept them."""
        return "Draft" in (self.company.home / "legal" / "terms.md").read_text("utf-8")[:300]

    def privacy(self):
        return self._legal("privacy", "Privacy")

    def terms(self):
        return self._legal("terms", "Terms")

    def empty_chair(self):
        example, own = self.company.teachers.get("dromio") or next(iter(self.company.teachers.values())), self.company.teacher("F6")
        lead = f'In this house {self.link(own["id"], own["name"])} sits here and tells a story that no other house has.' if own else "This one is yours. It waits for the teacher that nobody else can write: the one who tells your own story."
        steps = [("Pick the moment", "Not the whole incident. The one minute in which somebody had to decide."), ("Name three records", "What could they have opened? For each one, write how it looks when all is well and how it looked that day."),
                 ("Add the pressure", "Two sentences that pushed them to go on, and two that would have made them stop for no reason."), ("Write the rule", "One or two short sentences that would have helped."), ("Let the examiner play it", "The scene is played with good and bad habits. If a trick beats it, it goes back to you."), ("Open the door", "Your teacher asks for the chair backstage. It sits down when you say yes.")]
        body = f"""<section class="meet lone"><div class="wrap"><div class="say"><p class="where">Seat F6</p><h1>The empty chair</h1><p class="lead">{lead}</p>
<p class="cue">“Here is a place reserved, sir.”</p><p class="meta">Macbeth, act 3, scene 4</p></div><div class="stand">{self.chair()}</div></div></section>
<section class="wrap split"><div><h2>Why it works</h2><p>People forget a policy. They remember the Friday when somebody almost paid the wrong supplier. A scene from your own house, with the names changed, is worth more than ten general lessons.</p><p>Your teacher follows the same rules as ours. It has a name, a case, one rule and three records, and it goes into the prompt book of your house.</p></div>
<div><h2>How to write one</h2><ol class="steps">{"".join(f"<li><b>{e(head)}</b> {e(text)}</li>" for head, text in steps)}</ol></div></section>
<section class="wrap split"><div><h2>What it looks like</h2><p>This is one of the three records of {e(example["name"])}, who teaches {e(lower(self.company.training(example)["subject"]))}.</p><dl class="record-example"><div><dt>Record</dt><dd>{e(example["scene"]["facts"][0]["where"])}</dd></div><div><dt>When all is well</dt><dd>{e(self._first(example, "ok"))}</dd></div><div><dt>On the bad day</dt><dd>{e(self._first(example, "bad"))}</dd></div><div><dt>Why it matters</dt><dd>{e(example["scene"]["facts"][0]["why"])}</dd></div></dl></div>
<div><h2>Where it lives</h2><p>In your own installation, on your own servers. Your incident never comes to us. One command writes the draft, and one checks it:</p>{code("securifu company draft our-friday", "Write a draft", True)}{code("securifu company check", "Check it", True)}<p>Your own installation is part of the <a href="/plans">Enterprise plan</a>.</p></div></section>"""
        return self.shell("The empty chair", body, path="/empty-chair", about="Turn your own last incident into a teacher with a case, a rule and a scene.")

    def _first(self, doc, state):
        """One version of the first record as readers would see it, with a sample value in every gap."""
        text, values = doc["scene"]["facts"][0][state][0], {}
        for key, items in doc["scene"]["slots"].items():
            values.update(zip(key.split("|"), items[0]) if "|" in key else {key: items[0]})
        return stage.fill(text, values)

    def credential(self, row, mine=False):
        """The public page of a certificate or licence. `mine` adds what only its holder may do."""
        state, why = self.academy.house.standing(row)
        doc, teacher = json.loads(row["doc"]), self.company.known(row["teacher"])
        label = self.company.training(teacher)
        agent, signed, address = row["build"] is not None, "proof" in doc, f"{self.site}/c/{row['id']}"
        good, seller = state == "valid" and signed, self.company.maker
        words = {"valid": "This counts today", "expired": "This has expired", "withdrawn": "This was withdrawn", "withdrawn edition": "The lesson behind this was withdrawn", "chair left": "This agent was retired", "stale": "The agent has changed"}
        result = stage.result(json.loads(self.academy.store.one("SELECT state FROM plays WHERE id=?", row["play"])["state"]))
        check = f'<div class="checker" data-credential="/c/{row["id"]}.json"><button type="button" class="btn" data-check hidden>Check the signature here</button><div role="status"></div></div>' if signed else "<p>The holder removed the content of this record, so there is no signature to check.</p>"
        named = ("The keeper chose this name for the agent. " if agent else "The holder chose to show this name. ") + "It is not part of the signed record." if row["shown"] else \
            "The page does not name the agent. Ask its keeper for the address of this page." if agent else "The holder keeps the name private. The record holds a salted digest of the email address, so the holder can prove that it is theirs."
        linked = "https://www.linkedin.com/profile/add?" + urlencode({"startTask": "CERTIFICATION_NAME", "name": f"{label['subject']} ({label['kind']['name']})", "organizationName": "Securi Fu", "issueYear": int(row["issued"][:4]), "issueMonth": int(row["issued"][5:7]),
                                                                                  "expirationYear": int(row["until"][:4]), "expirationMonth": int(row["until"][5:7]), "certUrl": address})
        yours = "" if not mine else f"""<section class="yours"><h2>{"You keep this agent" if agent else "This is yours"}</h2><div class="acts"><button type="button" class="btn" data-print>Print it, or save a PDF</button>
<button type="button" class="btn quiet" data-name="{row["id"]}" data-on="{"" if row["shown"] else "1"}">{"Take the name off" if row["shown"] else "Show the agent’s name here" if agent else "Show my name here"}</button>{f'<a class="btn quiet" href="{e(linked)}" rel="noopener" target="_blank">Add it to LinkedIn</a>' if good and not agent and not self.academy.config.private else ""}</div><p role="status"></p></section>"""
        body = f"""<section class="wrap certificate"><article class="award"><header><img src="{self.asset("/brand/mark.svg")}" alt="" width="44" height="44"><p><b>Securi Fu</b><span>{"Licence of an AI agent" if agent else "Certificate"}</span></p></header>
<h1><span>{e(row["shown"] or ("An AI agent" if agent else "Somebody"))}</span> passed the exam of {e(teacher["name"])}</h1><p class="lead"><b>{e(label["subject"])}</b>. {e(label["kind"]["name"])}{" for AI agents" if agent and label["kind"]["id"] != "ai" else ""}. The exam asks the learner to {e(teacher["goal"][0].lower() + teacher["goal"][1:])}</p>
<dl><div><dt>Passed on</dt><dd>{date(row["issued"])}</dd></div><div><dt>Counts until</dt><dd>{date(row["until"])}</dd></div><div><dt>Right decisions</dt><dd>{result["right"]} of {result["of"]}</dd></div><div><dt>Edition of the lesson</dt><dd>{row["edition"]}</dd></div>{f'<div class="long"><dt>Only for this build</dt><dd><code>{e(row["build"])}</code></dd></div>' if agent else ""}</dl>
<footer>{qr.drawing(address, "The address of this page as a code")}<p>Point a phone at the code to check this record.<br><span>{e(address.split("//")[1])}</span><br>Issued by {e(seller)}</p></footer>{self.living(teacher["id"], "cast", False)}</article>
<div><p class="state {"good" if good else "bad"}">{icon("check") if good else ""}{e(words.get(state, state))}</p>{f"<p>{e(why)}</p>" if why else ""}{check}{yours}
<h2>What this means</h2><p>{"One build of an AI agent" if agent else "A person"} made six decisions under pressure, opened the records behind them and did no harm. This shows how one exam went on one day. It gives no permissions.</p><p>{named}</p>
<p>{f'<a href="/c/{row["id"]}.json">The signed record</a> · <a href="/c/{row["id"]}/evidence.json">The sealed exam</a> · ' if signed else ""}<a href="/exam#replay">Repeat the exam</a>{self.link(teacher["id"], "The lesson", " · ")}</p></div></section>"""
        return self.shell(f"{'Agent licence' if agent else 'Certificate'}: {label['subject']}", body, scripts=("/verify.js",))

    def verify(self):
        body = self.head("Check a record", "A certificate, a licence of an agent, or a whole evidence pack. The check runs in your browser, and the file is not sent to us.", who="malvolio", story="{who} believed a letter because the handwriting looked right.") + f"""
<section class="wrap split"><div><h2>By file</h2><form class="stack" data-verify><label class="drop">{icon("file")}<b>Choose a file or drop it here</b><span>The JSON file of a certificate or of an evidence pack</span><input type="file" accept=".json,application/json"></label>
<p id="sample"><button type="button" class="btn quiet" data-sample>Try it with a sample pack</button> <a href="/sample-evidence.json" download>Download the sample</a></p>
<details><summary>Paste the text instead</summary><label class="hide" for="record">The signed record, as JSON</label><textarea id="record" name="record" rows="7" spellcheck="false"></textarea><button class="btn" type="submit">Check it</button></details></form></div>
<div><h2>By address</h2><form class="stack" data-goto><label for="number">Address or number of a certificate</label><input id="number" name="number" autocomplete="off" required maxlength="300"><button class="btn" type="submit">Open the page</button><p role="status"></p></form></div></section>
<section class="wrap" data-result role="status"></section><section class="wrap" data-report></section>"""
        return self.shell("Check a record", body, path="/verify", scripts=("/verify.js",), about="Check a Securi Fu certificate, agent licence or evidence pack in your browser.")

    def app(self, signed_in=False):
        shelves = self.company.shelves()
        data = {"types": [{"id": kind["id"], "name": kind["name"], "group": group["name"]} for group, kinds in shelves for kind, _ in kinds],
                "teachers": [{"id": doc["id"], "seat": doc["seat"], "name": doc["name"], "title": self.company.training(doc)["subject"], "type": kind["id"], "mins": doc["mins"], "prop": self.drawing(doc["id"])} for _, kinds in shelves for kind, docs in kinds for doc in docs],
                "routes": [{**{key: route[key] for key in ("id", "name", "text", "mins")}, "teachers": there} for route in self.company.crosswalk["routes"] if (there := [name for name in route["teachers"] if name in self.company.teachers]) and there[0] == route["teachers"][0]], "plans": [{key: plan.get(key) for key in ("id", "name", "price", "year", "per", "billed", "line", "limits")} for plan in self.company.plans["plans"]],
                "doors": [{"id": name, "name": doors.SERVICES[name]["name"], "mark": self.asset(f"/brand/{name}.svg")} for name in self.academy.config.doors], "approved": self.on_sale(), "ways": Billing(self.academy).ways() if self.on_sale() else "", "note": self.company.plans["note"], "basis": self.company.crosswalk["note"], "chair": self.asset("/art/chair/36.webp"), "seat": self.drawing("nobody"), "parts": {key: item["part"] for key, item in self.company._read("place.json")["strengths"].items()}, "site": self.site, "private": self.academy.config.private, "contact": self.company.plans["seller"]["contact"], "draft": self.draft(), "club": {key: self.company.plans["members"][key] for key in ("club", "domain", "plan", "line")} if self.company.plans.get("members") and not self.academy.config.private else None}
        body = f'<div class="wrap app" id="app"{" data-signed" if signed_in else ""} data-house="{e(json.dumps(data, ensure_ascii=False))}"><p class="loading">Opening the door</p><noscript><p>Your house needs JavaScript. The <a href="/training">lessons</a> do not.</p></noscript></div>'
        return self.shell("My house", body, scripts=("/desk.js", "/app.js"), kind="house-page")

    def enter(self):
        body = f'<section class="wrap narrow door" data-enter><h1>Come in</h1><p>Your link is ready. It works once.</p><p><button type="button" class="btn big" hidden>Sign in</button></p><p role="status"></p><noscript><p>Signing in needs JavaScript.</p></noscript></section>'
        return self.shell("Come in", body, scripts=("/desk.js", "/app.js"))

    def backstage(self, signed_in):
        other = urlsplit(self.academy.config.upstream).hostname
        data = {"teachers": [{"id": doc["id"], "name": doc["name"], "title": self.company.training(doc)["subject"], "edition": doc["edition"]["number"], "prop": self.drawing(doc["id"])} for doc in self.company.teachers.values()],
                "chair": self.drawing("nobody"), "plans": [{"id": plan["id"], "name": plan["name"]} for plan in self.company.plans["plans"]],
                "feeds": {**({"other": f"New lessons from {other}"} if other else {}), **{feed["id"]: feed["name"] for feed in self.company.feeds}}}
        inside = f'<div id="backstage" data-house="{e(json.dumps(data, ensure_ascii=False))}"><p class="loading">Opening the stage door</p></div>' if signed_in else '<h1>Backstage</h1><p>This door is for the people who run the house. <a href="/app">Sign in first</a></p>'
        return self.shell("Backstage", f'<div class="wrap app">{inside}</div>', scripts=("/desk.js", "/backstage.js") if signed_in else (), kind="house-page")

    def approval_type(self):
        fields = [("by", "Who approves, as the signer wrote it"), ("what", "What exactly is approved"), ("author", "Who made the change, as the signer wrote it. It can be empty"), ("left_out", "What the approval does not cover: a .git folder and the seal itself"), ("at", "When it was signed"), ("until", "When the approval ends")]
        body = self.head("Approval, version 1", "The type of an in-toto statement that seals an approval to one exact version of some files. Rosencrantz writes and checks it.") + f"""
<section class="wrap narrow"><h2>Fields of the predicate</h2><dl class="tools">{"".join(f"<div><dt><code>{name}</code></dt><dd>{e(text)}</dd></div>" for name, text in fields)}</dl><p>The subject names every file, folder and link with a sha256 digest: of the content for a file, of the target for a link. The annotations hold the type, the mode of a file or folder, and the target of a link. The statement travels in a DSSE envelope with an Ed25519 signature. The names in it are what the signer wrote. What counts is the key.</p></section>"""
        return self.shell("Approval, version 1", body, path="/ns/approval/v1")

    def problem(self, status, words):
        title = {404: "This seat does not exist", 401: "Please sign in", 403: "This door stays closed", 410: "This is over", 421: "Wrong address", 429: "One moment, please", 500: "The lights went out"}.get(status, "That did not work")
        body = f'<section class="wrap narrow door">{self.living("nobody", "face", False)}<h1>{e(title)}</h1><p>{e(words)}</p><p class="acts"><a class="btn" href="/training">Choose your training</a><a class="btn quiet" href="/">Back to the house</a></p></section>'
        return self.shell(title, body)

    def sitemap(self):
        paths = ["/", "/training", *(f"/training/{kind['id']}" for _, kinds in self.company.shelves() for kind, _ in kinds), "/faculty", *(["/languages"] if "nathan" in self.company.teachers else []), "/compare", "/your-place", "/bell", "/exam", "/guards", "/agents", "/offline", "/compliance", "/plans", "/about", "/promptbook", "/trust", "/empty-chair", "/verify", "/privacy", "/terms"]
        rows = "".join(f"<url><loc>{e(self.site + path)}</loc></url>" for path in paths) + "".join(f"<url><loc>{e(self.site)}/faculty/{doc['id']}</loc><lastmod>{doc['edition']['released']}</lastmod></url>" for doc in self.company.teachers.values())
        return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>\n'
