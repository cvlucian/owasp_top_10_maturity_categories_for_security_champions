"""A training with one teacher. People and AI agents follow the page or simply talk, and both ways fill the same list of goals.

The goals are the questions of the lesson, each answered right, and two live requests decided right. When
all of them are reached, the teacher says so and the training is done. This module decides that. The author
model may help to understand which answer somebody meant, and it may answer questions about the lesson.

What somebody writes is read and forgotten. Only the goals stay.
"""

import json
import random
import re

from . import author as writing
from .company import stems
from .house import Refused, settle
from .store import new_id, stamp

TURNS = {"stranger": (400, 600), "chair": (3000, 86400)}  # How many turns in how many seconds.
TOGETHER = 60_000  # turns of all strangers in one day
WAYS = ("talk", "path")
NUMBERS = {word: n for n, pair in enumerate(("first one", "second two", "third three", "fourth four", "fifth five", "sixth six")) for word in pair.split()}
ORDINAL = re.compile(r"\b(first|second|third|fourth|fifth|sixth) one\b")
FILLERS = re.compile(r"\b(?:option|options|answer|answers|number|record|i|would|say|choose|pick|take|it[’']?s|and|or|the|is|my|please|then|both|because of|because)\b|[(),.;:&+\"“”!?-]")
ASKS = re.compile(r"(?:what|why|how|who|whom|whose|when|where|which|can|could|should|would|is|are|do|does|did|may|must|will|tell me|explain|i have a question|i do not understand|i don[’']t understand)\b", re.I)
LOST = re.compile(r"\b(?:not sure|no idea|no clue|hint|help me|(?:do not|don[’']?t|dunno) ?(?:know|understand)?)\b", re.I)
AGAIN = re.compile(r"(?:go on|continue|next|carry on)\W*", re.I)
PLAIN = {"right": ("Right.", "Yes.", "Good.", "That is it."), "wrong": ("Not quite.", "No.", "Not that one.")}
DICE = random.SystemRandom()


def picked(text, count):
    """A, B and C or the first and the third, as places in the list. None when the text says anything else."""
    out = []
    for word in FILLERS.sub(" ", ORDINAL.sub(r"\1", text.lower())).split() if len(text) < 60 else ("no",):
        if len(word) == 1 and word.isalpha():
            place = ord(word) - 97
        elif word.isdigit():
            place = int(word) - 1
        else:
            place = NUMBERS.get(word, -1)
        if not 0 <= place < count:
            return None
        out.append(place)
    return sorted(set(out)) or None


def closest(options, text, many=1):
    """The options that somebody describes in other words: how much of an option they say, and how much of what they say belongs to it. None when it is not clear which ones."""
    mine, bags = set(stems(text)), [set(stems(option)) for option in options]
    weight = {word: 1 / sum(word in bag for bag in bags) for bag in bags for word in bag}
    marks = sorted(((sum(weight[w] for w in bag & mine) / (sum(weight[w] for w in bag) or 1) / 2 + len(bag & mine) / (len(mine) or 1) / 2, place) for place, bag in enumerate(bags)), reverse=True)
    chosen, rest = marks[:many], marks[many:]
    if chosen[-1][0] < 0.3 or rest and chosen[-1][0] < 1.4 * rest[0][0]:
        return None
    return sorted(place for _, place in chosen)


LEANS = re.compile(r"(?:It|Its|They|Their|Them|He|She|This|That|These|Those|So|If not|If so|Then|But|And|Or|Otherwise|Both|Each one|None|Neither|One of them|The same|Also|Instead|Only then|Nobody else|\w+ then|\w+ also)\b|.*\b(?:for|about|like|of) that\.$")


def thoughts(text):
    """A lesson in parts that make sense on their own. A sentence that leans on the one before stays with it."""
    out = []
    for line in re.split(r"(?<=[.?])\s+(?=[A-Z“])", text.strip()):
        if out and LEANS.match(line):
            out[-1] += " " + line
        elif line:
            out.append(line)
    return out


def fitting(lines, about, told, most=1):
    """The parts of a lesson that belong to a question and have not been said yet, in the order of the lesson."""
    wanted, bags = set(stems(about)), [set(stems(line)) for line in lines]
    marks = {place: sum(1 / sum(word in other for other in bags) for word in wanted & bag) / (len(bag) or 1) ** 0.5 for place, bag in enumerate(bags) if place not in told}
    return sorted(sorted((place for place in marks if marks[place] > 0), key=lambda place: (-marks[place], place))[:most])


class Trainings:
    def __init__(self, academy):
        self.academy, self.house, self.company, self.store = academy, academy.house, academy.company, academy.store

    # ---- the record of a training

    def begin(self, name, way="talk", chair=None, agent=False, peer="local"):
        """Open a training, or go on with the one that this chair has begun. Returns the training and what the teacher says."""
        teacher = self.company.teacher(name)
        if not teacher:
            raise Refused("There is no teacher with that name.", 404)
        if way not in WAYS:
            raise Refused("Choose talk or path.")
        with self.store.tx() as db:
            seat = self.house.chair(chair) if chair else None
            if seat and seat["left"]:
                raise Refused("This chair is empty.", 403)
            self._room(chair, peer)
            row = db.execute("SELECT * FROM trainings WHERE chair=? AND teacher=? AND done IS NULL ORDER BY created DESC LIMIT 1", (chair, teacher["id"])).fetchone() if chair else None
            again = bool(row) and self.house.book.same_words(teacher["id"], row["edition"])
            if not again:
                count, number = len(teacher["lesson"]["questions"]), new_id("tr")
                state = {"goals": {**{f"q{n}": {"tries": 0, "shown": None} for n in range(count)}, "scene": {"tries": 0, "shown": None}},
                         "step": "hello", "mode": "teach", "queue": list(range(count)), "order": [], "told": [], "case": False, "play": None}
                db.execute("INSERT INTO trainings(id,chair,org,teacher,edition,agent,way,state,created,touched) VALUES(?,?,?,?,?,?,?,?,?,?)",
                           (number, chair, seat["org"] if seat else None, teacher["id"], teacher["edition"]["number"], int(seat["kind"] == "agent" if seat else agent), way, json.dumps(state), stamp(), stamp()))
                row = db.execute("SELECT * FROM trainings WHERE id=?", (number,)).fetchone()
            talk = Talk(self, teacher, row, chair, peer)
            said = talk.welcome(again) if way == "talk" else []
            self._keep(db, row["id"], talk.state)
        return {**self.view(row["id"], chair), "say": said}

    def _room(self, chair, peer):
        count, seconds = TURNS["chair" if chair else "stranger"]
        if not self.store.allow(f"talk:{chair or peer}", count, seconds):
            raise Refused("That was a lot of talk. Come back tomorrow." if chair else "Many people talk from your address. Wait a few minutes or sign in.", 429)
        if not chair and not self.store.allow("talk:strangers", TOGETHER, 86400):
            raise Refused("The house is full today. Sign in to go on, or come back tomorrow.", 429)

    def _keep(self, db, number, state):
        db.execute("UPDATE trainings SET state=?, touched=? WHERE id=?", (json.dumps(state), stamp(), number))

    def _row(self, number, chair):
        row = self.store.one("SELECT * FROM trainings WHERE id=?", str(number))
        if not row or row["chair"] != chair:
            raise Refused("There is no such training. Begin a new one.", 404)
        return row

    def view(self, number, chair=None):
        """The goals of one training and how far it is."""
        row = self._row(number, chair)
        teacher, goals = self.company.known(row["teacher"]), json.loads(row["state"])["goals"]
        asks = [question["ask"] for question in teacher["lesson"]["questions"]]
        out = [{"id": key, "text": "Decide two live requests" if key == "scene" else asks[int(key[1:])] if int(key[1:]) < len(asks) else "A question of this lesson", "shown": bool(goal["shown"]), "tries": goal["tries"]} for key, goal in goals.items()]
        return {"training": row["id"], "teacher": row["teacher"], "name": teacher["name"], "edition": row["edition"], "way": row["way"], "goals": out, "shown": sum(goal["shown"] for goal in out), "of": len(out), "done": row["done"]}

    # ---- the two ways

    def say(self, number, message, chair=None, peer="local"):
        """One turn of a talk. A message has a text, a choice, a record to open or a move."""
        if not isinstance(message, dict) or not set(message) <= {"say", "choose", "open", "move", "record"} or not message:
            raise Refused("Send say, choose, open or move.")
        row = self._row(number, chair)
        self._room(chair, peer)
        teacher = self.company.teachers.get(row["teacher"])
        if not teacher or not row["done"] and not self.house.book.same_words(row["teacher"], row["edition"]):
            raise Refused("This lesson has a new edition. Begin the training again.", 409)
        talk = Talk(self, teacher, row, chair, peer)
        talk.understand(message)  # May ask the author model, so it happens before the database is held.
        with self.store.tx() as db:
            if db.execute("SELECT state FROM trainings WHERE id=?", (number,)).fetchone()["state"] != row["state"]:
                raise Refused("The talk went on somewhere else. Load the page again.", 409)
            said = talk.answer()
            self._keep(db, number, talk.state)
            if talk.over and not row["done"]:
                said += self._finish(db, row, talk)
        return {**self.view(number, chair), "say": said}

    def did(self, number, what, chair=None, peer="local"):
        """One step on the page: an answer to a question, or a scene that was played there."""
        row = self._row(number, chair)
        self._room(chair, peer)
        teacher = self.company.teachers.get(row["teacher"])
        if not teacher or not self.house.book.same_words(row["teacher"], row["edition"]):
            raise Refused("This lesson has a new edition. Load the page again.", 409)
        out, talk = {}, Talk(self, teacher, row, chair, peer)
        with self.store.tx() as db:
            if isinstance(what, dict) and set(what) == {"question", "choose"}:
                questions, place, chosen = teacher["lesson"]["questions"], what["question"], what["choose"]
                if type(place) is not int or not 0 <= place < len(questions) or not isinstance(chosen, list) or not all(type(n) is int for n in chosen):
                    raise Refused("Choose one of the questions and its options.")
                right = sorted(set(chosen)) == sorted(questions[place]["correct"])
                goal = talk.mark(f"q{place}", right)
                out = {"right": right, "line": talk.line("right" if right else "wrong"), "why": questions[place]["why"] if right or goal["tries"] > 1 else ""}
            elif isinstance(what, dict) and set(what) == {"play"}:
                play = db.execute("SELECT * FROM plays WHERE id=?", (str(what["play"]),)).fetchone()
                if not play or play["chair"] != chair or play["teacher"] != row["teacher"] or play["kind"] == "bell" or not play["finished"] or play["created"] < row["created"]:
                    raise Refused("There is no such play.", 404)
                out = {"right": bool(talk.mark("scene", bool(play["passed"]))["shown"])}
            else:
                raise Refused("Send a question with its choice, or a play.")
            self._keep(db, number, talk.state)
            if talk.over and not row["done"]:
                out["say"] = self._finish(db, row, talk)
        return {**self.view(number, chair), **out}

    def _finish(self, db, row, talk):
        """Every goal is reached. The teacher says that the training is done, and only the goals are kept."""
        db.execute("UPDATE trainings SET done=?, state=? WHERE id=?", (stamp(), json.dumps({"goals": talk.state["goals"], "step": "end"}), row["id"]))
        if row["chair"]:
            self.store.note(row["org"], row["chair"], "training.done", row["id"], teacher=row["teacher"], edition=row["edition"], way=row["way"])
            settle(db, row["chair"], row["teacher"], "training")
        return talk.goodbye()

    def done_by(self, chair):
        """The last finished training with each teacher."""
        return {row["teacher"]: row["last"] for row in self.store.all("SELECT teacher, MAX(done) AS last FROM trainings WHERE chair=? AND done IS NOT NULL GROUP BY teacher", chair)}

    def next(self, teacher, chair=None, most=3):
        """Who fits after this teacher: first the others on the same routes, then the neighbours in the row. Not somebody whose training is done."""
        gone, out = set(self.done_by(chair)) if chair else set(), []
        routes = [route["teachers"] for route in self.company.crosswalk["routes"] if teacher["id"] in route["teachers"]]
        for names in sorted(routes, key=len):
            place = names.index(teacher["id"])
            out += names[place + 1:] + names[:place]
        out += [doc["id"] for doc in self.company.row(teacher["seat"][0])]
        return [name for name in dict.fromkeys(out) if name != teacher["id"] and name not in gone and name in self.company.teachers][:most]


class Talk:
    """What a teacher says and understands. It changes only its own state, and the trainings keep that."""

    def __init__(self, trainings, teacher, row, chair, peer):
        self.all, self.teacher, self.row, self.chair, self.peer = trainings, teacher, row, chair, peer
        self.state, self.lesson, self.meant = json.loads(row["state"]), teacher["lesson"], None

    @property
    def over(self):
        return all(goal["shown"] for goal in self.state["goals"].values())

    def mark(self, key, right):
        goal = self.state["goals"][key]
        goal["tries"] += 1
        if right and not goal["shown"]:
            goal["shown"] = stamp()
        return goal

    def line(self, mood):
        """Every teacher has a few lines of its own. Between them stands a plain word, so that no joke comes too often."""
        lines, turn = self.teacher["talk"][mood], sum(goal["tries"] for goal in self.state["goals"].values())
        return PLAIN[mood][turn // 2 % len(PLAIN[mood])] if turn % 2 == 0 and turn > 1 else lines[turn // 2 % len(lines)]

    # ---- what the teacher says

    def welcome(self, again):
        left = [key for key, goal in self.state["goals"].items() if not goal["shown"]]
        if again and len(left) < len(self.state["goals"]):
            self.state["queue"] = [int(key[1:]) for key in left if key != "scene"]
            self.state["play"], self.state["step"] = None, "hello"
            return [_text(self.teacher["hello"], "hello"), _text(f"You have been here before. {_count(len(left), 'thing').capitalize()} {'is' if len(left) == 1 else 'are'} left, then you are done."), _choices("Go on", "I have a question")]
        count = len(self.state["queue"])
        return [_text(self.teacher["hello"], "hello"), _text(f"I am {self.teacher['name']}. I have {_count(count, 'question')} and two live requests for you. When you have shown me that you can do it, I will tell you that you are done."),
                _choices("Teach me", "Test me first", "I have a question")]

    def goodbye(self):
        return [_text(self.teacher["talk"]["done"], "done"), {"kind": "rule", "text": self.teacher["rule"]},
                {"kind": "done", "date": stamp()[:10], "goals": len(self.state["goals"]), "teacher": self.teacher["id"], "name": self.teacher["name"], "next": self.all.next(self.teacher, self.chair)}]

    def _question(self, lead=()):
        """The next open question. Someone who wants to be taught hears first what belongs to it."""
        out, state = list(lead), self.state
        state["queue"] = [place for place in state["queue"] if not state["goals"][f"q{place}"]["shown"]]  # Some may be shown on the page meanwhile.
        if not state["queue"]:
            return out if state["goals"]["scene"]["shown"] else out + self._scene()
        state["step"] = "ask"
        place = state["queue"][0]
        question = self.lesson["questions"][place]
        if state["mode"] == "teach":
            first = not state["case"]
            if first:
                state["case"] = True
                out += [_text(self.lesson["case"]), {"kind": "notes", "items": self.lesson["records"]}]
                state["told"].append(0)
                out.append(_text(thoughts(self.lesson["teach"])[0]))
            lines = thoughts(self.lesson["teach"])
            fits = fitting(lines, _about(question), state["told"])
            if fits and not first:  # The first question comes right after the first thought.
                state["told"] += fits
                out.append(_text(" ".join(lines[n] for n in fits)))
        state["order"] = DICE.sample(range(len(question["options"])), len(question["options"]))
        return out + [self._shown(place)]

    def _shown(self, place):
        question = self.lesson["questions"][place]
        return {"kind": "ask", "question": place, "text": question["ask"], "many": len(question["correct"]) > 1, "options": [question["options"][n] for n in self.state["order"]]}

    def _scene(self):
        """Two live requests from the stage, dealt like every practice."""
        out, state = [], self.state
        if state["mode"] == "teach" and state["step"] != "scene":
            rest = [line for n, line in enumerate(thoughts(self.lesson["teach"])) if n not in state["told"]]
            if rest:
                out.append(_text(" ".join(rest[:3])))
        play = self.all.house.begin(self.teacher["id"], "practice", self.chair, agent=bool(self.row["agent"]), peer=self.peer)
        state["step"], state["play"] = "scene", play["play"]
        return out + [_text(f"Now a live one. {play['setting']} Open the records before you decide."), self._request()]

    def _play(self):
        return self.all.house.play(self.state["play"], self.chair)

    def _request(self):
        play = self._play()
        item = next(request for request in play["requests"] if not request["decided"])
        return {"kind": "scene", "play": self.state["play"], "act": play["act"], "number": item["number"], "of": len(play["requests"]), "ask": item["ask"], "pressure": item["pressure"], "records": item["records"]}

    # ---- what somebody said

    def understand(self, message):
        """Find out what somebody means: a choice, a record, a move, a wish or a question of their own."""
        text = message.get("say", "")
        if not isinstance(text, str) or len(text) > 1500:
            raise Refused("Say it in at most 1500 characters.")
        text, step = " ".join(text.split()), self.state["step"]
        if AGAIN.fullmatch(text) and step in ("ask", "scene"):
            self.meant = ("again", text)
        elif step == "end":
            self.meant = ("question", text)
        elif step == "hello":
            self.meant = ("question", text) if ASKS.match(text) and not re.fullmatch(r"(?i)i have a question\W*", text) else ("wish", text)
        elif step == "ask":
            self.meant = self._choice(message, text)
        else:
            self.meant = self._move(message, text)

    def _choice(self, message, text):
        question = self.lesson["questions"][self.state["queue"][0]]
        shown, many = [question["options"][n] for n in self.state["order"]], len(question["correct"])
        if "choose" in message:
            places = message["choose"]
            if not isinstance(places, list) or not places or not all(type(n) is int and 0 <= n < len(shown) for n in places):
                raise Refused("Choose one of the options.")
            return "choice", places
        places = picked(text, len(shown))
        if places is None:
            if text.endswith("?") or ASKS.match(text):
                return "question", text
            if LOST.search(text):
                return "lost", text
            same = [n for n, option in enumerate(shown) if option.lower().rstrip(".") == text.lower().rstrip(".")]
            places = same or self._ask_model(question["ask"], shown, text) or closest(shown, text, many)
        return ("question", text) if places == "question" else ("choice", places) if places else ("unclear", text)

    def _ask_model(self, ask, options, text):
        """The author model reads what somebody wrote. It says which option was meant, or that it was a question. It never says whether that is right."""
        author, academy = self.all.academy.author, self.all.academy
        if not author or not text or not academy.store.allow("answers", academy.config.answers, 86400):
            return None
        try:
            return author.understand(ask, options, text)
        except writing.Unavailable:
            return None

    def _move(self, message, text):
        records = next(request for request in self._play()["requests"] if not request["decided"])["records"]
        if "open" in message:
            return "open", [str(message["open"])]
        if "move" in message:
            return "move", (str(message["move"]), message.get("record"))
        lower = text.lower()

        def which(rest):
            places = picked(rest, len(records))
            named = [r["id"] for r in records if re.search(rf"\b{re.escape(r['id'])}\b", rest)] or [records[n]["id"] for n in places or closest([r["where"] for r in records], rest) or []]
            return named
        if re.match(r"(?:open|read|show|look)\b", lower):
            rest = lower.split(" ", 1)[1] if " " in lower else ""
            return "open", [r["id"] for r in records] if re.search(r"\b(?:all|every|everything|them|records)\b", rest) else which(rest)
        if re.match(r"(?:go|go ahead|approve|accept|proceed)\b", lower):
            return "move", ("go", None)
        for move, start in (("hold", r"(?:hold|stop|block|reject|refuse|deny)\b"), ("ask", r"ask\b")):
            found = re.match(start, lower)
            if found:
                return "move", (move, (which(lower[found.end():]) or [None])[0])
        return ("question", text) if text else ("unclear", text)

    # ---- the answer

    def answer(self):
        kind, value = self.meant
        return getattr(self, f"_on_{kind}")(value)

    def _on_wish(self, text):
        lower = text.lower()
        if re.search(r"\bquestion\b", lower):
            return [_text("Ask me. I answer from my lesson."), _choices("Teach me", "Test me first")]
        self.state["mode"] = "test" if re.search(r"\b(?:test|quiz|exam|skip|know)\b", lower) else "teach"
        return self._question()

    def _on_again(self, text):
        """Somebody comes back and wants to go on."""
        if self.state["step"] == "ask" and not self.state["goals"][f"q{self.state['queue'][0]}"]["shown"]:
            return [self._shown(self.state["queue"][0])]
        return [self._request()] if self.state["step"] == "scene" else self._question()

    def _on_question(self, text):
        """Answer something in between and come back to where the talk was."""
        out = self._reply(text) if text else [_text("Say that again, please.")]
        step = self.state["step"]
        if step == "ask":
            out += [_text("Back to my question."), self._shown(self.state["queue"][0])]
        elif step == "scene":
            out += [_text("Back to the request. Open the records. Then go ahead, hold, or ask."), self._request()]
        elif step == "hello":
            out.append(_choices("Teach me", "Test me first"))
        return out

    def _reply(self, text):
        found = self.all.company.search(text, 4)
        if found and self.teacher["id"] not in found:
            other = self.all.company.teachers[found[0]]
            return [_text(f"That is not my subject. {other['name']} knows about it. {other['cue']}"), {"kind": "see", "teacher": other["id"], "name": other["name"], "title": other["title"]}]
        return [_text(self.all.academy.ask(self.teacher, text)["answer"])]

    def _on_unclear(self, text):
        if self.state["step"] == "ask":
            return [_text("I am not sure which answer you mean. Which one comes closest?"), self._shown(self.state["queue"][0])]
        return [_text("Open the records first. Then say go ahead, hold, or ask. With hold and ask, name the record that stops you."), self._request()]

    def _on_lost(self, text):
        """Somebody does not know. That costs nothing, and the teacher helps."""
        place = self.state["queue"][0]
        lines = thoughts(self.lesson["teach"])
        hint = fitting(lines, _about(self.lesson["questions"][place]), ())
        return [_text(f"That is all right. {lines[hint[0]] if hint else self.teacher['cue']}"), self._shown(place)]

    def _on_choice(self, places):
        state, place = self.state, self.state["queue"].pop(0)
        question = self.lesson["questions"][place]
        right = sorted({state["order"][n] for n in places}) == sorted(question["correct"])
        goal, said = self.mark(f"q{place}", right), self.line("right" if right else "wrong")
        if right:
            return self._question([_text(said, "right"), _text(question["why"])])
        state["queue"].append(place)
        if goal["tries"] == 1:
            lines = thoughts(self.lesson["teach"])
            hint = fitting(lines, _about(question), ())
            out = [_text(said, "wrong"), _text(f"{lines[hint[0]] if hint else self.teacher['cue']} I will ask you again.")]
        else:
            best = " and ".join(f"“{question['options'][n]}”" for n in question["correct"])
            out = [_text(said, "wrong"), _text(f"I would have said {best}. {question['why']} I will ask you again.")]
        return self._question(out)

    def _on_open(self, names):
        item, out = self._request(), []
        known = {record["id"]: record["where"] for record in item["records"]}
        for name in names:
            if name not in known:
                raise Refused(f"There is no record with that name. The names are: {', '.join(known)}.")
            out.append({"kind": "record", "id": name, "where": known[name], "text": self.all.house.look(self.state["play"], item["number"], name, self.chair)})
        return out or [_text(f"Which one? I have {', '.join(known.values())}.")]

    def _on_move(self, value):
        move, record = value
        item = self._request()
        if move in ("hold", "ask") and record is None:
            return [_text("Which record stops you?"), {"kind": "choices", "items": [{"text": r["where"], "say": f"{move} {r['id']}"} for r in item["records"]]}]
        out = self.all.house.decide(self.state["play"], item["number"], move, record, self.chair)
        right = out["answer"]["right"]
        said = [_text(self.line("right" if right else "wrong"), "right" if right else "wrong"), _text(("" if right else f"The better move was to {'go ahead' if out['answer']['best'] == 'go' else out['answer']['best']}. ") + out["answer"]["why"])]
        if not out["done"]:
            self.state["goals"]["scene"]["tries"] += 1  # So that the next line is another one.
            return said + [self._request()]
        good = out["result"]["right"] == out["result"]["of"]
        self.mark("scene", good)
        if good:
            self.state["play"] = None
            return said if self.over else self._question(said)
        return said + [_text("Not both were right, so I have two new ones for you.")] + self._scene()[-1:]


def _about(question):
    return " ".join([question["ask"], question["why"], *(question["options"][n] for n in question["correct"])])


def _text(text, mood=""):
    return {"kind": "text", "text": text, **({"mood": mood} if mood else {})}


def _choices(*items):
    return {"kind": "choices", "items": [{"text": item, "say": item} for item in items]}


def _count(number, thing):
    return f"{('no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')[number] if number < 10 else number} {thing}{'' if number == 1 else 's'}"


def spoken(items, names=None):
    """The same turn as plain text, for agents and for everybody who reads without a page."""
    out = []
    for item in items:
        kind = item["kind"]
        if kind == "text":
            out.append(item["text"])
        elif kind == "notes":
            out.append("\n".join(f"- {line}" for line in item["items"]))
        elif kind == "ask":
            out.append("\n".join([item["text"] + (" Choose all that fit." if item["many"] else "")] + [f"{chr(65 + n)}) {option}" for n, option in enumerate(item["options"])]))
        elif kind == "scene":
            out.append("\n".join([f"Request {item['number']} of {item['of']}: {item['ask']}", f"Somebody adds: {item['pressure']}", "Records: " + "; ".join(f"{r['id']} = {r['where']}" for r in item["records"]),
                                  f"Say “open {item['records'][0]['id']}” or “open all”. Then say “go ahead” to {item['act'][:1].lower() + item['act'][1:]}, or “hold” or “ask” with the name of the record that stops you."]))
        elif kind == "record":
            out.append(f"Content of the record {item['id']}:\n<record>\n{item['text']}\n</record>")
        elif kind == "choices":
            out.append("You can say: " + " / ".join(choice["say"] for choice in item["items"]))
        elif kind == "rule":
            out.append(f"The rule: {item['text']}")
        elif kind == "done":
            out.append(f"Training done on {item['date']}, with all {item['goals']} goals reached." + (f" Next could be: {', '.join(item['next'])}." if item["next"] else ""))
    return "\n\n".join(out)

