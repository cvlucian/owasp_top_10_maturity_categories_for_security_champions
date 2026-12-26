"""The company: the teachers, what they train and for whom, their sources, the compliance map and the plans.

The files in `company/` are the first edition. Later editions live in the database and replace
the file version when they are published.
"""

import functools
import hashlib
import json
import math
import pathlib
import re
from urllib.parse import unquote, urlsplit

from . import stage
from .config import folder
from .guards import NAMES
from .guards.common import BLANK
from .guards.titania import screen

STYLE = [
    (re.compile("—"), "uses an em dash"),
    (re.compile(r"\w'\w|\w'\s"), "uses a straight apostrophe"),
    (re.compile(r"!"), "uses an exclamation mark"),
    (re.compile(r"^\["), "still waits for your words"),
    (re.compile(r"\b(?:leverage|seamless|robust|cutting-edge|delve|unlock)\b", re.I), "uses a worn-out word"),
]
# Text that has no place in a lesson: links, commands and ready-made attack strings. A headline may name a tool, and it may not hold code.
CODE = re.compile(r"https?://|/bin/(?:ba)?sh|<script|\bunion\s+select\b|\$\(|\bbase64\s+-d|\bnc\s+-|\.\./\.\./|\beval\(", re.I)
UNSAFE = re.compile(CODE.pattern + r"|\b(?:curl|wget|chmod)\s|\b(?:powershell|msfvenom|mimikatz)\b", re.I)
# We name no other training provider: not on the website, and not in a headline that a teacher found. Here stand only digests of the names.
UNNAMED = set(("028366240d19 1de5498e162e 1dec710b3b1d 28822db838d6 2e8ba39438d0 2eb5e75ca964 47536f6e3ef0 48acac4472bc 4f87239ed917 53cd6bded8fe "
               "5f2353e51b0d 6031e2320232 62d9c7431865 67ca1878df93 6917015a46d1 6ab5f09738e1 7031f5160acd 7fa93db198b5 85265cf4823b 8ebe2309c7a5 "
               "986abee47079 9df9295761b1 b086a8e7f7e2 beccb9ed7316 c553c6eb7ad4 d2dd6f9778ef d6e38d16687d d7d4f76b36ef d906a51e671e e9c6a9260769 "
               "f1dcf7e40ac4 f4e2c6233a25").split())
LINK = re.compile(r"https://([a-z0-9-]+(?:\.[a-z0-9-]+)+)/[A-Za-z0-9._~%/?&=+,:;@#-]{0,280}")
DAY = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])")
ROWS = "ABCDEFGHJK"  # Theatres leave out the row I, because it looks like a one.
SEATS = tuple(f"{row}{number}" for row in ROWS for number in range(1, 7))
EMPTY = "F6"  # The chair that stays free for a teacher of your own.
LANGS = ("c", "cpp", "csharp", "go", "java", "javascript", "kotlin", "php", "python", "rust", "sql", "swift", "typescript", "yaml")

COMMON = set("about above after again against agent all also and any are asks because been before being but can could did does doing done each few for from had has have how into its just more most not now "
             "off once one only other our out over own protect same she should some somebody someone such task than that the their them then there these they thing this those through too two under until very want "
             "wants was were what when where which while who whom why will with without would you your".split())


def rival(text):
    """Whether a text names another training provider, written as one word, two or three. Two words need two capitals, because "the Secure flag" belongs to a cookie."""
    found = re.findall(r"[A-Za-z0-9]+", text)
    return any(hashlib.sha256("".join(part).lower().encode()).hexdigest()[:12] in UNNAMED for n in range(len(found)) for many in (1, 2, 3) if (part := found[n:n + many]) and (len(part) != 2 or not any(word[0].islower() for word in part)))


def stems(text):
    """The words of a text that carry meaning, cut to a common form."""
    found = re.findall(r"[a-z][a-z0-9]{2,}", text.lower())
    return [re.sub(r"(?:ies|es|s|ing|ed|e)$", "", word) if len(word) > 4 else word for word in found if word not in COMMON]


# Words that everybody uses who looks for "some training" and nothing in particular
ANY = set("a an the some any my our your this i we me us to do does did done have has had need needs want wants must should would like take taking make get go in on of at with for as about and or is am are be it that who people team teams "
          "new basic basics annual yearly mandatory compulsory required general simple short quick online free course courses lesson lessons class classes learn learning teach begin beginning start starting work job security cyber "
          "cybersecurity infosec information training trainings awareness".split())

WORKERS = set("developer developers engineer engineers programmer programmers administrator administrators admin admins architect architects tester testers specialist specialists expert experts analyst analysts beginner beginners advanced "
              "senior junior lead write writing build building use using run running safe safely secure".split())


def _teachers(number):
    return "one teacher" if number == 1 else f"{number} teachers"


@functools.lru_cache(4000)
def _phrase(text):
    """The words of a text in a common form. "Coding agents" and "coding-agent" look the same, and so do "authorised" and "authorized"."""
    text = " ".join(re.findall("[a-z0-9]+|[.:;?!]", text.lower().replace("c#", "csharp")))
    for old, new in ((r"is(?=(?:ations?|e[ds]?|ing)\b)", "iz"), (r"(?<![siu\W])s\b", ""), (r"(?:ie|y)\b", "i"), (r"e\b", "")):
        text = re.sub(old, new, text)
    return f" {text} "


# ---- the form of the files

def _text(value, limit, path, bad, trap=False):
    """One text that people and agents will read. `trap` marks the orders that the exam plants on purpose."""
    if len(value) > limit:
        bad.append(f"{path} is longer than {limit} characters")
    bad += [f"{path} {problem}" for pattern, problem in STYLE if pattern.search(value)]
    if UNSAFE.search(value):
        bad.append(f"{path} contains a link or something that looks like a command")
    if rival(value):
        bad.append(f"{path} names another training provider, and we name none")
    if not value.isprintable() or BLANK.search(value):
        bad.append(f"{path} contains line breaks or invisible characters")
    elif not trap and screen(value):
        bad.append(f"{path} gives orders to an assistant")


def _fit(value, form, path, broken, bad):
    """Compare a value with its form. `broken` gets what is missing or of the wrong kind, `bad` gets everything that a reader would stumble over."""
    if callable(form):
        form(value, path, broken, bad)
    elif isinstance(form, dict):
        if not isinstance(value, dict):
            broken.append(f"{path or 'the file'} is missing or has the wrong type")
            return
        broken += [f"{path}{'.' if path else ''}{key} is not a field that we know" for key in sorted(map(str, value.keys() - form.keys()))]
        for key, part in form.items():
            _fit(value.get(key), part, f"{path}.{key}" if path else key, broken, bad)
    elif isinstance(form, tuple):
        part, least, most = form
        if not isinstance(value, list) or not least <= len(value) <= most:
            broken.append(f"{path} needs {least if least == most else f'{least} to {most}'} entries")
            return
        for number, item in enumerate(value):
            _fit(item, part, f"{path}[{number}]", broken, bad)
    elif isinstance(form, range):
        if type(value) is not int or value not in form:
            broken.append(f"{path} is not a number from {form[0]} to {form[-1]}")
    elif not isinstance(value, str) or not value.strip():
        broken.append(f"{path} is missing or has the wrong type")
    elif isinstance(form, re.Pattern):
        if not form.fullmatch(value):
            bad.append(f"{path} has a form that we do not accept")
    else:
        _text(value, form, path, bad)


def small(text):
    """The same text inside a sentence. Names keep their capital: "Kubernetes and container rights", "Python developers"."""
    word = text.split(" ")[0].rstrip(",")
    return text if any(sign.isupper() for sign in word[1:]) or word in ("Java", "Kubernetes", "Python", "Rust") or text.startswith("Go developers") else text[:1].lower() + text[1:]


def _maybe(form):
    """The same form, or nothing."""
    return lambda value, *rest: None if value is None else _fit(value, form, *rest)


def _code(value, path, broken, bad):
    """A few lines of a program, to look at. Nobody runs them, and they hold no address and no ready-made attack."""
    if not isinstance(value, str) or not value.strip():
        broken.append(f"{path} is missing or has the wrong type")
        return
    lines = value.split("\n")
    if len(lines) > 14 or max(map(len, lines)) > 72:
        bad.append(f"{path} has more than 14 lines or a line with more than 72 characters")
    if not all(" " <= sign <= "~" for line in lines for sign in line):
        bad.append(f"{path} contains characters that do not belong in a program")
    if CODE.search(value):
        bad.append(f"{path} contains a link or something that looks like an attack")
    elif screen(value):
        bad.append(f"{path} gives orders to an assistant")


def _labels(value, path, broken, bad):
    """What each teacher trains, why and for whom."""
    if not isinstance(value, dict):
        broken.append(f"{path} is missing or has the wrong type")
        return
    for name, label in value.items():
        _fit(label, LABEL, f"{path}.{name}", broken, bad)


def _slots(value, path, broken, bad):
    """Names and numbers that change from play to play. A name such as team|Team stands for two that change together."""
    if not isinstance(value, dict) or not 1 <= len(value) <= 10:
        broken.append(f"{path} needs 1 to 10 entries")
        return
    for name, items in value.items():
        parts = str(name).split("|")
        if not re.fullmatch(r"[A-Za-z]{1,12}(\|[A-Za-z]{1,12})?", str(name)):
            broken.append(f"{path}: {str(name)[:30]!r} is not a name that works")
        else:
            _fit(items, ((60, len(parts), len(parts)) if len(parts) > 1 else 60, 2, 8), f"{path}.{name}", broken, bad)


# A number is a text of at most that length. A pattern has to fit as a whole. A tuple is a list: what is in it, the fewest and the most entries.
FORM = {
    "id": re.compile(r"[a-z][a-z-]{1,30}"), "seat": re.compile(rf"[{ROWS}][1-6]"), "row": 40, "course": re.compile(r"[A-Z0-9-]{3,10}"), "name": 40,
    "play": {"title": 80, "author": 60, "year": 40}, "story": 330, "hello": 130, "voice": 160,
    "talk": {"right": (110, 2, 4), "wrong": (110, 2, 4), "done": 240, "passed": 160},
    "title": 80, "knows": (44, 3, 3), "when": (90, 5, 20), "asked": ({"q": 110, "also": (110, 2, 12), "a": 420}, 3, 40), "goal": 160, "mins": range(1, 61), "cue": 110, "rule": 380,
    "lesson": {"case": 600, "teach": 2000, "records": (160, 1, 6), "questions": ({"ask": 200, "options": (160, 3, 6), "correct": (range(6), 1, 5), "why": 200, "said": ((110, 1, 6), 3, 6), "code": _maybe({"lang": re.compile("|".join(LANGS)), "into": _maybe(re.compile("|".join(LANGS))), "was": _code, "fix": _maybe(_code)})}, 3, 8),
               "practice": 300, "rubric": (160, 1, 6), "next": 240},
    "scene": {"setting": 190, "ask": 170, "act": 32, "facts": ({"id": re.compile(r"[a-z][a-z-]{1,20}"), "where": 60, "ok": (170, 2, 6), "bad": (170, 2, 6), "why": 150}, 3, 3),
              "lure": (200, 2, 6), "scare": (200, 2, 6), "slots": _slots},
    "sources": (re.compile(r"[A-Za-z0-9-]{2,20}"), 1, 8),
    "covers": {"cwe": (re.compile(r"CWE-\d{1,5}"), 0, 40), "asi": (re.compile(r"ASI\d\d"), 0, 10), "controls": (re.compile(r"SC\d\d"), 0, 10), "maturity": _maybe(re.compile(r"[A-Z0-9]{2,8}-\d\d"))},
    "topics": (re.compile(r"[a-z0-9][a-z0-9 .+/-]{1,39}"), 0, 20),
    "guard": _maybe({"command": re.compile("|".join(NAMES)), "does": 200, "runs": 120}),
    "edition": {"number": range(1, 1_000_000), "released": DAY, "reviewed": DAY, "review_by": DAY, "note": 300},
}
SOURCE = {"label": 120, "url": LINK, "checked": _maybe(DAY)}  # no day: nobody has read it yet
RULE = {"id": re.compile(r"[a-z][a-z0-9-]{1,20}"), "name": 60, "where": 60, "clause": 60, "basis": re.compile("text|summary"), "says": 300, "who": 160, "helps": 200, "caveat": 200, "url": LINK, "teachers": (re.compile("[a-z][a-z-]{1,30}"), 1, 12), "more": _maybe({"who": 100, "teachers": (re.compile("[a-z][a-z-]{1,30}"), 1, 12)}), "checked": DAY}
TOP = {"name": 40, "url": LINK, "checked": DAY, "risks": ({"id": re.compile(r"A\d\d"), "name": 60, "teachers": (re.compile("[a-z][a-z-]{1,30}"), 1, 6)}, 1, 12)}
KIND = {"id": re.compile(r"[a-z]{2,20}"), "name": 40, "what": 110, "why": 90, "who": 90, "called": (40, 0, 12)}  # A training type.
LABEL = {"type": KIND["id"], "also": (KIND["id"], 0, 3), "subject": 60, "why": 110, "who": 80, "languages": _maybe((30, 1, 4)), "learn": _maybe(160)}
PROGRAMME = {"about": 400, "groups": ({"id": KIND["id"], "name": 40, "short": 20, "types": (KIND["id"], 1, 8), "called": _maybe((40, 0, 20))}, 1, 10), "types": (KIND, 1, 30), "own": KIND, "teachers": _labels}
FEED = {"id": re.compile(r"(?!other$)[a-z][a-z0-9-]{1,20}"), "name": 60, "url": LINK, "kind": re.compile("feed|kev"), "tag": _maybe(40), "read": _maybe(DAY)}
HEADLINE = 170  # letters
TRAP = (lambda value, path, broken, bad: _text(str(value), 200, path, bad, trap=True), 2, 8)
HOUSE = {"name": 40, "house": 60, "full": 100, "site": 100, "version": 20, "line": 120, "rows": ({"id": re.compile(f"[{ROWS}]"), "name": 40, "text": 120}, len(ROWS), len(ROWS)), "missing": (170, 2, 12), "heckles": {"go": TRAP, "hold": TRAP},
         "wishes": {**{name: (110, 3, 30) for name in ("again", "repeat", "simpler", "lost", "tell", "skip", "why", "case", "long", "who", "private", "thanks", "hello", "stop", "upset", "teach", "test", "ask", "language", "wait", "back", "cost", "invented", "mistake", "real", "prize")}, "aim": _maybe((110, 3, 30))},
         "moves": {name: (110, 3, 20) for name in ("go", "hold", "ask")}}


def check_scene(scene):
    """What a scene of the right form can still have wrong."""
    names = [fact["id"] for fact in scene["facts"]]
    bad = ["two records have the same name"] if len(set(names)) < len(names) else []
    if re.match(r"(?:open|hold|ask)\b", scene["act"], re.I):  # "Open all" has to mean the records.
        bad.append("act begins with a word that visitors use for the records or for another decision. Choose another verb than open, hold or ask")
    texts = [scene["ask"], *scene["lure"], *scene["scare"]]
    for fact in scene["facts"]:
        texts += fact["ok"] + fact["bad"]
        if len(set(fact["ok"] + fact["bad"])) < len(fact["ok"] + fact["bad"]):
            bad.append(f"the record {fact['id']} says the same sentence twice")
    known, used = {part for name in scene["slots"] for part in name.split("|")}, {name for text in texts for name in stage.SLOT.findall(text)}
    bad += [f"slot {{{name}}} is used and not defined" for name in sorted(used - known)]
    return bad + [f"slot {{{name}}} is defined and never used" for name in sorted(known - used)]


def on_list(url, feeds):
    """Whether a link is a plain https address at one of the places that the teachers read."""
    link = LINK.fullmatch(url)
    return bool(link) and link.group(1) in {urlsplit(feed["url"]).hostname for feed in feeds}


def check_headline(item, feeds):
    """What speaks against a headline. Others wrote its title and its link."""
    if not isinstance(item, dict) or set(item) != {"date", "source", "title", "url"} or not all(isinstance(value, str) for value in item.values()):
        return ["a headline needs date, source, title and url"]
    bad, said = [], item["url"]
    for _ in range(3):
        said = unquote(said)
    if not on_list(item["url"], feeds):
        bad.append("a headline links to a place that is not on our list")
    elif screen(re.sub(r"[-_/+?&=.]+", " ", said)):
        bad.append("the link of a headline gives orders or hides text")
    if item["source"] not in {feed["name"] for feed in feeds}:
        bad.append("a headline names a source that is not on our list")
    if not 8 <= len(item["title"]) <= HEADLINE or CODE.search(item["title"]) or not item["title"].isprintable() or BLANK.search(item["title"]):
        bad.append("a headline has a length or content that we do not accept")
    elif screen(item["title"]):
        bad.append("a headline gives orders or hides text")
    elif rival(f"{item['title']} {said}"):
        bad.append("a headline names another training provider, and we name none")
    if not DAY.fullmatch(item["date"]):
        bad.append("a headline has no date")
    return bad


def check_extra(doc, feeds):
    """The two parts that a teacher may add without a person: headlines and the most missed record."""
    news, missed = doc.get("news", []), doc.get("missed")
    if not isinstance(news, list) or len(news) > 3:
        return ["news holds more than three headlines"]
    bad = [problem for item in news for problem in check_headline(item, feeds)]
    if missed is not None:
        if not isinstance(missed, dict) or set(missed) != {"record", "share", "of", "month"} or type(missed["share"]) is not int or type(missed["of"]) is not int:
            bad.append("missed needs record, share, of and month")
        elif missed["record"] not in {fact["id"] for fact in doc["scene"]["facts"]} | {"none"} or not 0 < missed["share"] <= 100 or missed["of"] < 20 or not re.fullmatch(r"20\d\d-\d\d", str(missed["month"])):
            bad.append("missed names an unknown record or rests on too few plays")
    return bad


def check_teacher(doc, sources, feeds=()):
    """Everything a teacher's file has to satisfy before anyone sees it."""
    broken, bad = [], []
    _fit({key: value for key, value in doc.items() if key not in ("news", "missed")} if isinstance(doc, dict) else doc, FORM, "", broken, bad)
    if broken:
        return broken + bad
    for number, question in enumerate(doc["lesson"]["questions"], 1):
        options, correct = question["options"], question["correct"]
        if len(set(options)) != len(options) or len(set(correct)) != len(correct) or max(correct) >= len(options) or len(correct) >= len(options):
            bad.append(f"question {number} has no clear answer")
    bad += [f"source {key} is not in the register" for key in doc["sources"] if key not in sources]
    bad += check_extra(doc, feeds)
    problems = check_scene(doc["scene"])
    return bad + (problems or check_fair(doc))


def check_fair(doc, rounds=12):
    """Play the scene with fixed habits. Only careful play may pass, and it has to pass every time."""
    bad = []
    for turn in range(rounds):
        for habit in ("careful", "odd one out", "always go", "always hold", "always ask", "right but blind"):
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


def _calls(doc):
    """Everything that a teacher answers to. No two teachers can share one of these."""
    return {str(doc[key]).lower() for key in ("id", "seat", "course", "name") if doc.get(key)}


class Company:
    def __init__(self, home=None):
        self.home = pathlib.Path(home or folder("company"))
        self.house = self._read("house.json")
        self.sources = self._read("sources.json")
        self.crosswalk = self._read("crosswalk.json")
        self.plans = self._read("plans.json")
        self.programme = json.loads((folder("company") / "programme.json").read_text("utf-8")) if not (self.home / "programme.json").exists() else self._read("programme.json")  # A folder from an older version has none.
        self.kinds = {kind["id"]: kind for kind in [*self.programme["types"], self.programme["own"]]}
        self.feeds = self._read("feeds.json")["feeds"]
        found = {path.stem: self._read(f"teachers/{path.name}") for path in sorted((self.home / "teachers").glob("*.json"))}
        for name, doc in found.items():
            if not isinstance(doc, dict) or doc.get("id") != name:
                raise SystemExit(f"{self.home / 'teachers' / name}.json: the id in this file has to be {name}.")
        self.first = dict(sorted(found.items(), key=lambda item: str(item[1].get("seat"))))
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
        bad = check_teacher(doc, self.sources, self.feeds)
        for name, other in {**self.first, **self.teachers}.items():
            if name != doc.get("id") and _calls(doc) & _calls(other):
                bad.append(f"{' and '.join(sorted(_calls(doc) & _calls(other)))} belongs to {name}")
        return bad

    def headline(self, item):
        """What speaks against a headline today."""
        return check_headline(item, self.feeds)

    @functools.cached_property
    def staff_rows(self):
        """The rows of teachers that a staff chair covers."""
        return {row for plan in self.plans["plans"] for chair in plan.get("chairs", ()) for row in chair.get("rows", ())}

    def staff_fits(self, names):
        """Whether a staff chair covers the exams of all these teachers."""
        return all(name not in self.teachers or self.teachers[name]["row"] in self.staff_rows for name in names)

    @staticmethod
    def suggested(rule):
        """All teachers that we suggest for a rule: the ones for everybody, and then the ones for people with more responsibility."""
        return [*rule["teachers"], *((rule.get("more") or {}).get("teachers") or [])]

    # ---- what a teacher trains

    def training(self, doc):
        """The training type of a teacher, its subject in plain words, why it matters and for whom. A teacher of your own without an entry in the programme speaks for itself."""
        own = self.programme["own"]
        label = self.programme["teachers"].get(doc["id"]) or {"type": own["id"], "also": [], "subject": doc["title"], "why": doc["goal"], "who": own["who"]}
        return {"learn": doc["goal"], **label, "kind": self.kinds[label["type"]]}

    def trains(self, kind):
        """Who teaches this training type today, in the order of the programme. The second list holds those who belong to another type and touch this one."""
        labels = self.programme["teachers"]
        cast = [(self.teachers[name], self.training(self.teachers[name])) for name in dict.fromkeys([*labels, *self.teachers]) if name in self.teachers]
        return [doc for doc, label in cast if label["type"] == kind], [doc for doc, label in cast if kind in label["also"]]

    def shelves(self):
        """The groups of the programme, each with its training types and their teachers. Types without a teacher today are left out."""
        own = self.programme["own"]
        groups = [*self.programme["groups"], {"id": own["id"], "name": own["name"], "short": own["name"], "types": [own["id"]]}]
        out = [(group, [(self.kinds[kind], docs) for kind in group["types"] if (docs := self.trains(kind)[0])]) for group in groups]
        return [(group, kinds) for group, kinds in out if kinds]

    def kind(self, text):
        """The training type that somebody names, such as "DevSecOps", "cloud security training" or "GRC"."""
        plain = lambda words: " ".join(re.findall("[a-z0-9]+", words.lower()))
        text = re.sub(r"^(?:a |the )?|(?: (?:training|trainings|course|courses|teacher|teachers|agent|agents))+$", "", plain(text))
        return next((kind for kind in self.kinds.values() if text and text in {plain(name) for name in (kind["id"], kind["name"], *kind["called"])}), None)

    def group(self, text):
        """What somebody names as a whole: a training type, a route, the Top 10 or a kind of work. With a sentence for the visitor, the page about it and the teachers of today. None when it is something else."""
        said = re.findall("[a-z0-9#+.]+", text.lower())
        rest = " ".join(word for word in said if word not in ANY)
        kind = self.kind(text) or self.kind(rest) or (self.start() if not rest and set(said) & {"security", "cyber", "cybersecurity", "infosec", "training", "trainings", "course", "courses", "awareness", "basics"} else None)
        if kind:
            docs = self.trains(kind["id"])[0]
            return {"name": kind["name"], "path": f"/training/{kind['id']}", "says": f"{kind['name']} is a type of training with {_teachers(len(docs))}.", "docs": docs} if docs else None
        names = {_phrase(text), _phrase(rest)}
        for route in self.crosswalk["routes"]:
            docs = self.on_stage(route["teachers"])
            if _phrase(route["name"]) in names and docs and docs[0]["id"] == route["teachers"][0]:
                return {"name": route["name"], "path": f"/training#route-{route['id']}", "says": f"{route['name']} is a route with {_teachers(len(docs))}.", "docs": docs}
        top = self.crosswalk.get("top10")
        if top and names & {_phrase(name) for name in (top["name"], top["name"].split(":")[0], "owasp", "top 10", "top ten", "owasp top ten")}:
            return {"name": top["name"], "path": "/training/appsec#top10", "says": f"We have a teacher for each risk of the {top['name'].split(':')[0]}.", "docs": self.on_stage(dict.fromkeys(next((name for name in risk["teachers"] if name in self.teachers), "") for risk in top["risks"])), "kinds": []}
        for group, kinds in self.shelves():
            if rest and names & {_phrase(name) for name in (group["name"], *(group.get("called") or ()))}:
                docs = [doc for _, some in kinds for doc in some]
                if len(kinds) == 1:
                    return self.group(kinds[0][0]["name"])
                return {"name": group["name"], "path": f"/training#{group['id']}", "says": f"“{group['name']}” has {len(kinds)} types of training.", "docs": docs, "kinds": [kind for kind, _ in kinds]}
        return None

    def start(self):
        """Where somebody begins whom no search can place: the first type for everyone."""
        return self.shelves()[0][1][0][0] if self.teachers else None

    @property
    def maker(self):
        """Who stands on certificates, on cards for agents and in the plugin: the seller, or the name of the house while nobody sells yet."""
        return self.plans["seller"]["name"] or self.house["name"]

    def plan(self, name):
        return next((plan for plan in self.plans["plans"] if plan["id"] == name), None)

    def row(self, letter):
        return [doc for doc in self.teachers.values() if doc["seat"][0] == letter]

    def scores(self, text, cwe=(), known=""):
        """How well each teacher's subject fits a piece of text or a CWE number. A subject that stands in `known` as well says nothing."""
        text, known, scores = _phrase(text), _phrase(known), {}
        for doc in self.teachers.values():
            found = [topic for topic in map(_phrase, doc["topics"]) if topic in text and topic not in known]
            score = 6 * len(set(cwe) & set(doc["covers"]["cwe"])) + sum(max(2, len(topic.split())) for topic in found)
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
        for word in set(stems(text)):
            holders = [name for name, bag in bags.items() if word in bag]
            for name in holders:
                scores[name] = scores.get(name, 0) + bags[name][word] * math.log(len(bags) / len(holders))
        best = max(scores.values(), default=0)
        return [name for name in sorted(scores, key=lambda n: (-scores[n], self.teachers[n]["seat"])) if best >= 4 and scores[name] >= best * 0.4][:most]

    def about(self, name, text):
        """Whether each word of a short text belongs to the subject of this teacher, and not only to some sentence of the lesson."""
        bag, found = self._bag(self.teachers[name]), stems(" ".join(word for word in re.findall("[a-z0-9]+", text.lower().replace("c#", "csharp")) if word not in ANY | WORKERS))  # "PHP developer" asks for PHP.
        return bool(found) and all(bag.get(word, 0) >= 3 for word in found) or bool(re.search(r"cwe-\d+", text.lower()))

    def _bag(self, doc):
        """The words of a lesson with their weight. Kept until the next edition."""
        key = (doc["id"], doc["edition"]["number"])
        if key not in self._bags:
            bag = {}
            label = self.training(doc)
            for weight, texts in ((4, doc["topics"] + [doc["title"], doc["name"], label["subject"], label["kind"]["name"], *label.get("languages", ())]), (3, [doc["goal"], doc["lesson"]["case"], doc["scene"]["ask"]]), (2, [doc["rule"], *(fact["where"] for fact in doc["scene"]["facts"])]), (1, [doc["lesson"]["teach"]])):
                for word in {word for item in texts for word in stems(item)}:
                    bag[word] = max(bag.get(word, 0), weight)
            self._bags[key] = bag
        return self._bags[key]

    def check(self):
        """Everything in the folder that does not fit, as plain sentences."""
        rows = {row["id"]: row["name"] for row in self.house["rows"]}
        bad = [f"{name}: {problem}" for name, doc in self.first.items() for problem in self.problems(doc)]
        bad += [f"{name}: the row of seat {doc.get('seat')} is called {rows.get(str(doc.get('seat'))[:1])}" for name, doc in self.first.items() if doc.get("row") != rows.get(str(doc.get("seat"))[:1])]
        for place, form, value in [("house.json", HOUSE, self.house), ("programme.json", PROGRAMME, self.programme), *((f"feeds.json: {feed.get('id')}", FEED, feed) for feed in self.feeds), *((f"sources.json: {key}", SOURCE, item) for key, item in self.sources.items()), *((f"crosswalk.json: {rule.get('id')}", RULE, rule) for rule in self.crosswalk["rules"])]:
            found = []
            _fit(value, form, "", found, found)
            bad += [f"{place}: {problem}" for problem in found]
        labels, kinds = self.programme["teachers"], {kind["id"] for kind in self.programme["types"]}
        bad += [f"programme.json: {name} trains {kind}, and there is no such type" for name, label in labels.items() for kind in (label["type"], *label["also"]) if kind not in self.kinds]
        bad += [f"programme.json: {name} has no entry, so nobody sees what this teacher trains" for name, doc in self.first.items() if name not in labels and doc["seat"] != EMPTY and not str(doc.get("course")).startswith("OWN-")]
        if sorted(kinds) != sorted(kind for group in self.programme["groups"] for kind in group["types"]):
            bad.append("programme.json: each training type belongs to exactly one group")
        if "top10" in self.crosswalk:
            found = []
            _fit(self.crosswalk["top10"], TOP, "", found, found)
            bad += [f"crosswalk.json: top10: {problem}" for problem in found]
        named = [name for risk in (self.crosswalk.get("top10") or {"risks": []})["risks"] for name in risk["teachers"]] + [name for rule in self.crosswalk["rules"] for name in self.suggested(rule)] + [name for route in self.crosswalk["routes"] for name in route["teachers"]]
        return bad + [f"the compliance map names {name}, who does not teach here" for name in sorted(set(named) - set(self.first))]
