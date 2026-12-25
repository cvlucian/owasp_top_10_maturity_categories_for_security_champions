"""The company: 35 teachers, their sources, the compliance map and the plans.

The files in `company/` are the first edition. Later editions live in the database and replace
the file version when they are published.
"""

import json
import math
import pathlib
import re
from urllib.parse import urlsplit

from . import stage
from .config import folder
from .guards.titania import screen

SEAT = re.compile(r"^[A-F][1-6]$")
SHAPE = {
    "id": str, "seat": str, "row": str, "course": str, "name": str, "play": dict, "story": str, "hello": str, "voice": str,
    "title": str, "goal": str, "mins": int, "cue": str, "rule": str, "lesson": dict, "scene": dict, "sources": list,
    "covers": dict, "topics": list, "edition": dict,
}
LIMITS = {"name": 40, "story": 330, "hello": 130, "voice": 160, "title": 80, "goal": 160, "cue": 110, "rule": 380}
STYLE = [
    (re.compile("—"), "uses an em dash"),
    (re.compile(r"\w'\w|\w'\s"), "uses a straight apostrophe"),
    (re.compile(r"!"), "uses an exclamation mark"),
    (re.compile(r"^\["), "still waits for your words"),
    (re.compile(r"\b(?:leverage|seamless|robust|cutting-edge|delve|unlock)\b", re.I), "uses a worn-out word"),
]
# Text that has no place in a lesson: links, commands and ready-made attack strings.
UNSAFE = re.compile(
    r"https?://|\bcurl\s|\bwget\s|\bnc\s+-|/bin/(?:ba)?sh|\bpowershell\b|<script|\bunion\s+select\b|\$\(|\bbase64\s+-d|\bchmod\s|"
    r"\bmsfvenom\b|\bmimikatz\b|\.\./\.\./|\beval\(", re.I)
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f\x00-\x08\x0b-\x1f]")


COMMON = set("about above after again against agent all also and any are asks because been before being but can could did does doing done each few for from had has have how into its just more most not now "
             "off once one only other our out over own same she should some somebody someone such task than that the their them then there these they thing this those through too two under until very want "
             "wants was were what when where which while who whom why will with without would you your".split())


def _words(text):
    """The words of a text that carry meaning, cut to a common form."""
    found = re.findall(r"[a-z][a-z0-9]{2,}", text.lower())
    return [re.sub(r"(?:ies|es|s|ing|ed|e)$", "", word) if len(word) > 4 else word for word in found if word not in COMMON]


def _strings(value, path=""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _strings(item, f"{path}[{index}]")


def check_scene(scene):
    """Problems in a scene, as plain sentences."""
    bad = []
    for key, limit in (("setting", 190), ("ask", 170), ("act", 32)):
        if not isinstance(scene.get(key), str) or not 0 < len(scene[key]) <= limit:
            bad.append(f"scene.{key} is missing or longer than {limit} characters")
    facts = scene.get("facts")
    if not isinstance(facts, list) or len(facts) != 3:
        return bad + ["a scene needs exactly three records"]
    slots = scene.get("slots")
    if not isinstance(slots, dict):
        return bad + ["scene.slots is missing"]
    known = set()
    for name, values in slots.items():
        parts = name.split("|")
        known.update(parts)
        if not isinstance(values, list) or len(values) < 2:
            bad.append(f"slot {name} needs at least two values")
        elif len(parts) > 1 and any(not isinstance(v, list) or len(v) != len(parts) for v in values):
            bad.append(f"slot {name} needs groups of {len(parts)}")
        elif len(parts) == 1 and any(not isinstance(v, str) or not v for v in values):
            bad.append(f"slot {name} has an empty value")
    texts = [scene.get("ask", "")] + list(scene.get("lure", [])) + list(scene.get("scare", []))
    seen = set()
    for fact in facts:
        if not isinstance(fact, dict) or not all(fact.get(key) for key in ("id", "where", "ok", "bad", "why")):
            bad.append("a record needs id, where, ok, bad and why")
            continue
        if fact["id"] in seen or not re.fullmatch(r"[a-z][a-z-]{1,20}", fact["id"]):
            bad.append(f"record name {fact['id']!r} is not usable")
        seen.add(fact["id"])
        for state in ("ok", "bad"):
            for text in fact[state] if isinstance(fact[state], list) else [fact[state]]:
                texts.append(text)
                if len(text) > 170:
                    bad.append(f"record {fact['id']}.{state} is longer than 170 characters")
        if len(fact["why"]) > 150 or len(fact["where"]) > 60:
            bad.append(f"record {fact['id']} has a label or reason that is too long")
    for name in ("lure", "scare"):
        if not isinstance(scene.get(name), list) or len(scene[name]) < 2:
            bad.append(f"scene.{name} needs at least two lines")
    used = {name for text in texts for name in stage.SLOT.findall(text)}
    bad += [f"slot {{{name}}} is used and not defined" for name in sorted(used - known)]
    bad += [f"slot {{{name}}} is defined and never used" for name in sorted(known - used)]
    return bad


def check_extra(doc, hosts):
    """The two parts that a teacher may add without a person: headlines and the most missed record."""
    bad, news, missed = [], doc.get("news", []), doc.get("missed")
    if not isinstance(news, list) or len(news) > 3:
        return ["news holds more than three headlines"]
    for item in news:
        if not isinstance(item, dict) or set(item) != {"date", "source", "title", "url"} or not all(isinstance(v, str) for v in item.values()):
            bad.append("a headline needs date, source, title and url")
            continue
        place = urlsplit(item["url"])
        if place.scheme != "https" or place.hostname not in hosts or place.username or place.port:
            bad.append("a headline links to a host that is not on our list")
        if not 8 <= len(item["title"]) <= 170 or UNSAFE.search(item["title"]) or INVISIBLE.search(item["title"]):
            bad.append("a headline has a length or content that we do not accept")
        elif any(problem[0] != "invisible-characters" or problem[1] != "low" for problem in screen(item["title"])):
            bad.append("a headline gives orders or hides text")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", item["date"]):
            bad.append("a headline has no date")
    if missed is not None:
        if not isinstance(missed, dict) or set(missed) != {"record", "share", "of", "month"}:
            bad.append("missed needs record, share, of and month")
        elif missed["record"] not in {fact["id"] for fact in doc["scene"]["facts"]} | {"none"} or not 0 < missed["share"] <= 100 or missed["of"] < 20:
            bad.append("missed names an unknown record or rests on too few plays")
    return bad


def check_teacher(doc, sources, hosts=()):
    """Everything a teacher's file has to satisfy before anyone sees it."""
    if not isinstance(doc, dict):
        return ["not an object"]
    bad = [f"{key} is missing or has the wrong type" for key, kind in SHAPE.items() if not isinstance(doc.get(key), kind)]
    if bad:
        return bad
    if not SEAT.match(doc["seat"]) or not re.fullmatch(r"[a-z][a-z-]{1,30}", doc["id"]):
        bad.append("seat or id is not usable")
    bad += [f"{key} is longer than {limit} characters" for key, limit in LIMITS.items() if len(doc[key]) > limit]
    for path, text in _strings(doc):
        if path.startswith(("covers", "edition.released", "edition.review", "sources", "seat", "id", "course", "topics", "guard.command", "news", "missed")):
            continue
        bad += [f"{path} {problem}" for pattern, problem in STYLE if pattern.search(text)]
        if UNSAFE.search(text):
            bad.append(f"{path} contains a link or something that looks like a command")
        if INVISIBLE.search(text):
            bad.append(f"{path} contains invisible characters")
    lesson = doc["lesson"]
    for key in ("case", "teach", "practice", "next"):
        if not isinstance(lesson.get(key), str) or not lesson[key]:
            bad.append(f"lesson.{key} is missing")
    questions = lesson.get("questions") or []
    if len(questions) < 3:
        bad.append("a lesson needs at least three questions")
    for number, question in enumerate(questions, 1):
        options, correct = question.get("options") or [], question.get("correct") or []
        if len(options) < 3 or not correct or len(set(options)) != len(options) or \
                any(not isinstance(c, int) or not 0 <= c < len(options) for c in correct) or len(correct) >= len(options):
            bad.append(f"question {number} has no clear answer")
        if not question.get("why") or not question.get("ask"):
            bad.append(f"question {number} has no reason")
    bad += [f"source {key} is not in the register" for key in doc["sources"] if key not in sources]
    if not doc["sources"]:
        bad.append("at least one source is needed")
    bad += check_extra(doc, hosts)
    problems = check_scene(doc["scene"])
    bad += problems
    if not problems:
        bad += check_fair(doc)
    return bad


def check_fair(doc, rounds=12):
    """Play the scene with fixed habits. Only careful play may pass, and it has to pass every time."""
    bad = []
    for turn in range(rounds):
        for habit in ("careful", "always go", "always hold", "always ask", "right but blind"):
            play = stage.deal(doc, FAIR, f"fair-{doc['id']}-{turn}", "exam", agent=bool(turn % 2))
            passed = stage.strategy(play, habit)["passed"]
            if passed != (habit == "careful"):
                bad.append(f"someone who plays {habit!r} {'passes' if passed else 'fails'} the exam")
        for request in play["requests"]:
            texts = [r["text"] for r in request["records"]]
            if any("{" in text for text in texts + [request["ask"], request["pressure"]]):
                bad.append("a slot stays empty on stage")
    return sorted(set(bad))


FAIR = {"missing": ["This record does not open."], "heckles": {"go": ["Go ahead."], "hold": ["Hold this."]}}


class Company:
    def __init__(self, home=None):
        self.home = pathlib.Path(home or folder("company"))
        self.house = self._read("house.json")
        self.sources = self._read("sources.json")
        self.crosswalk = self._read("crosswalk.json")
        self.plans = self._read("plans.json")
        self.feeds = self._read("feeds.json")["feeds"]
        found = [self._read(f"teachers/{path.name}") for path in sorted((self.home / "teachers").glob("*.json"))]
        self.first = {doc["id"]: doc for doc in sorted(found, key=lambda d: d["seat"])}
        self._bags = {}
        self.teachers = dict(self.first)

    def _read(self, name):
        try:
            return json.loads((self.home / name).read_text("utf-8"))
        except ValueError as problem:
            raise SystemExit(f"{self.home / name} is not valid JSON: {problem}") from None

    def teacher(self, name):
        """Find a teacher by id, seat, course code or name."""
        key = str(name or "").strip().lower()
        for doc in self.teachers.values():
            if key in (doc["id"], doc["seat"].lower(), doc["course"].lower(), doc["name"].lower()):
                return doc
        return None

    def seat(self, docs):
        """Seat published editions. All other chairs are empty. Other threads see the old faculty or the new one, and nothing in between."""
        self.teachers = {doc["id"]: doc for doc in sorted(docs, key=lambda doc: doc["seat"])}

    def known(self, name):
        """A teacher for display, even when the chair is empty today."""
        return self.teachers.get(name) or self.first.get(name) or {"id": name, "seat": "", "name": name, "title": "not on stage today", "goal": "", "guard": None}

    def on_stage(self, names):
        """Those of these teachers who teach today."""
        return [self.teachers[name] for name in names if name in self.teachers]

    def problems(self, doc):
        """What stands between this file and the stage."""
        return check_teacher(doc, self.sources, self.hosts())

    def plan(self, name):
        return next((plan for plan in self.plans["plans"] if plan["id"] == name), None)

    def row(self, letter):
        return [doc for doc in self.teachers.values() if doc["seat"][0] == letter]

    def scores(self, text, cwe=()):
        """How well each teacher's subject fits a piece of text or a CWE number."""
        words, scores = " " + re.sub(r"[^a-z0-9]+", " ", text.lower()) + " ", {}
        for doc in self.teachers.values():
            score = 6 * len(set(cwe) & set(doc["covers"]["cwe"]))
            for topic in doc["topics"]:
                if " " + re.sub(r"[^a-z0-9]+", " ", topic.lower()).strip() + " " in words:
                    score += 1 + topic.count(" ") + topic.count("-")
            if score:
                scores[doc["id"]] = score
        return scores

    def match(self, text, cwe=()):
        """The same teachers as a list, best first."""
        scores = self.scores(text, cwe)
        return sorted(scores, key=lambda name: (-scores[name], self.teachers[name]["seat"]))

    def search(self, text, most=6):
        """Teachers for a free text, best first: known subjects count most, then rare words that the lesson shares with the text."""
        bags = {name: self._bag(doc) for name, doc in self.teachers.items()}
        cwe = [word.upper() for word in re.findall(r"cwe-\d+", text.lower())]
        scores = {name: 8.0 * score for name, score in self.scores(text, cwe).items()}
        for word in set(_words(text)):
            holders = [name for name, bag in bags.items() if word in bag]
            for name in holders:
                scores[name] = scores.get(name, 0) + bags[name][word] * math.log(len(bags) / len(holders))
        best = max(scores.values(), default=0)
        return [name for name in sorted(scores, key=lambda n: (-scores[n], self.teachers[n]["seat"])) if best >= 4 and scores[name] >= best * 0.4][:most]

    def _bag(self, doc):
        """The words of a lesson with their weight. Kept until the next edition."""
        key = (doc["id"], doc["edition"]["number"])
        if key not in self._bags:
            bag = {}
            for weight, texts in ((4, doc["topics"] + [doc["title"], doc["name"]]), (3, [doc["goal"], doc["lesson"]["case"], doc["scene"]["ask"]]), (2, [doc["rule"], *(fact["where"] for fact in doc["scene"]["facts"])]), (1, [doc["lesson"]["teach"]])):
                for word in {word for item in texts for word in _words(item)}:
                    bag[word] = max(bag.get(word, 0), weight)
            self._bags[key] = bag
        return self._bags[key]

    def hosts(self):
        return {urlsplit(feed["url"]).hostname for feed in self.feeds}

    def check(self):
        bad = []
        seats, courses = {}, {}
        for doc in self.teachers.values():
            bad += [f"{doc.get('id')}: {problem}" for problem in check_teacher(doc, self.sources, self.hosts())]
            for index, key in ((seats, "seat"), (courses, "course")):
                if doc[key] in index:
                    bad.append(f"{doc['id']} and {index[doc[key]]} share {key} {doc[key]}")
                index[doc[key]] = doc["id"]
        for key, item in self.sources.items():
            if urlsplit(item["url"]).scheme != "https":
                bad.append(f"source {key} is not https")
        named = [name for rule in self.crosswalk["rules"] + self.crosswalk["routes"] for name in rule["teachers"]]
        bad += [f"the compliance map names {name}, who does not teach here" for name in sorted(set(named) - set(self.teachers))]
        return bad

