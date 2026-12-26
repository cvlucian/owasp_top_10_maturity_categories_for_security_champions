"""A training with one teacher. People and AI agents follow the page or simply talk, and both ways fill the same list of goals.

The goals are the questions of the lesson, each answered right, and two live requests decided right. When
all of them are reached, the teacher says so and the training is done. This module decides that.

A teacher understands free words by the sentences that belong to its lesson, see ears.py. When it is not sure, it
offers what comes closest and never guesses. The author model, where it is switched on, may help to understand which
answer somebody meant, and it answers questions that the lesson does not know.

What somebody writes is read and forgotten. Only the goals stay.
"""

import json
import random
import re

from . import author as writing
from .company import small, stems
from .ears import CLOSE, HAPPENS, against, agreed, choice, decision, denied, denies, enough, foreign, named, signs, waits, words
from .house import Refused, settle
from .store import new_id, stamp

TURNS = {"stranger": (1200, 600), "chair": (3000, 86400)}  # How many turns in how many seconds. Strangers count by their address, and a whole workshop may sit behind one.
TOGETHER = 60_000  # turns of all strangers in one day
WAYS = ("talk", "path")
NUMBERS = {word: n for n, pair in enumerate(("first one", "second two", "third three", "fourth four", "fifth five", "sixth six")) for word in pair.split()}
ORDINAL = re.compile(r"\b(first|second|third|fourth|fifth|sixth) one\b")
FILLERS = re.compile(r"\b(?:option|options|answer|answers|number|record|i|would|say|choose|pick|take|it[’']?s|and|or|the|is|my|please|then|both|because of|because)\b|[(),.;:&+\"“”!?-]")
DOES = r"(?:is|are|am|was|were|do|does|did|can|could|should|would|may|must|will|shall|has|have|had|(?:is|are|was|were|do|does|did|ca|could|should|would|wo)n[’']?t)"
ONE = r"(?:i|we|you|he|she|it|they|this|that|these|those|there|the|a|an|my|our|your|his|her|its|their|some\w*|any\w*|every\w*|one|all|both|each|most|many|people|ai|agents?)"
ASKS = re.compile(rf"""(?:(?:hi|hello|hey|ok|okay|and|but|so|well|sorry|please|also|wait|um|hm+|just|then|omg|help)\b[\s,.!]*)*(?:
    (?!do\ (?:the|a|an|this|that|it|some\w*|one|every\w*|all|both|each)\b|have\ (?!i\b|we\b|you\b)){DOES}\ {ONE}\b      # "Is it", "can the agent", "do we". But "do it by hand" and "have them call" are answers.
  | do\ (?!not\b|nothing\b|it\b|the\b|an?\b|this\b|that\b)\w+(?:\ \w+)?\ (?:get|have|need|know|see|use|come|count|work|run|read|share|learn|make)\b
  | (?:can|is|are|does|did|may|must)\ (?!not\b|be\b|been\b|\w+ed\b)[\w-]+(?:\ [\w-]+){{3}}                          # "Can staging and production use", "are random IDs safer than".
  | (?:(?:from|in|on|at|for|to|with)\ )?(?:what|why|how|who|whom|whose|when|where|which)(?:\ {DOES}|(?:\ \w+){{1,4}}\ (?:do|does|did|can|could|should|would|will|must|may))\ {ONE}\b   # "What is the", "how much coverage do we". But "what the branch is called" is an answer.
  | what(?:\ (?:does|did|if|about|happens|means|counts|else|now)\b|(?:\ is|\ are|[’']?s)\ (?!\w+ed\b))
  | why(?:$|\ (?:{DOES}|not)\b) | how\ (?:{DOES}|to|come|about)\b | how\ (?:much|many|often|long|big|high|far|fast|safe|old|hard)(?:\ \w+)?\ (?:is|are|do|does|can|should|must|will)\ \w
  | (?:which|who|where)\b.*\ (?:is|are)\ (?:the\ )?(?:\w+er|\w+est|good|enough|right)$
  | (?:tell\ me|explain|i\ have\ a\ question|i\ (?:do\ not|don[’']?t)\ (?:understand|get\ it))\b)
  | .*(?:\b(?:am|do|does|did|can|could|should|must|may|shall)\ (?:i|we)\b | \b(?:now\ what|what\ now)\b                  # "I pushed a password, what do I do".
  | [,;.:]\ (?:so\ |and\ |but\ |or\ )?(?:(?!do\ |have\ ){DOES}\ {ONE}\b|(?:how|why|what|who|where)\ {DOES}\ {ONE}\b|what[’']?s\ (?:the|better|best)\b)
  | \b(?:so|and|but)\ (?:how|why|what|who|where)\ {DOES}\ {ONE}\b
  | [,;.]\ (?:right|ok|correct|why|or\ not|is\ it)$ )""", re.I | re.X | re.S)
AND = re.compile(r"\s*(?:[,;\n&+]|\b(?:and|plus|also|as well as|together with)\b)\s*", re.I)
GOOD, AHEAD, SURE, NEAR = 0.38, 1.2, 0.58, 0.3  # How well words have to fit an answer and how far ahead of the next one, when a question is clear, and what is worth offering.
AWAY, CERTAIN = 0.64, 0.95  # How sure a teacher has to be before a colleague of the same row answers, and one of another row.
LIKE, KNOWN, TOLD = 0.8, 0.45, 0.6  # How well a question has to fit an answer before it counts as one, how well a story has to fit something that the teacher knows, and how well it has to fit an answer.
STORY = re.compile(r"""(?!.*\b(?:should|would|will|i[’']?d|if)\b)(?:(?:help|omg|please|sorry|hi|hello|and|so|but)\b[\s,.!]*)*(?:i|i[’']?m|we|he|she|they|it|my|our|the|a|an|some(?:body|one)|every(?:body|one)|there|theres|since|last|this\ morning|tonight|yesterday)\b
    (?=.*\b(?:tonight|yesterday|tomor+ow|right\ now|since|last\ (?:week|night|month|year)|this\ (?:morning|week)|al+ready|still|\w+\ (?:hours?|minutes?|weeks?|days?)\ ago|on\ (?:mon|tues|wednes|thurs|fri|satur|sun)day
    |just\ (?:\w+ed|took|got|saw|left|rang|sent|went|came|lost|found|broke|told))\b)\S*(?:\s+\S+){7,}""", re.I | re.X | re.S)  # Somebody tells what has happened: "The testers just took our shop down."
PLAIN = {"right": ("Right.", "Yes.", "Good.", "That is it."), "wrong": ("Not quite.", "No.", "Not that one.")}
DICE = random.SystemRandom()


BARE = re.compile(r"\W*(?:(y|yes|yep|yeah|yup|ok|okay|sure|right|correct|exactly|true|that(?:[’']?s| is)? (?:it|right|the one|one)|this one|i do|indeed)|(n|no|nope|nah|neither|none|none of (?:them|these|those)|not really|wrong))\b\W*(?:please|thanks|thank you|exactly|sorry|that one|i do|i mean that|neither|it is)?\W*", re.I)


def bare(text):
    """True for a plain yes, False for a plain no, and None when somebody says more than that."""
    found = BARE.fullmatch(text)
    return bool(found[1]) if found else None


def picked(text, count):
    """A, B and C or the first and the third, as places in the list. None when the text says anything else."""
    out = []
    if re.search(r"\b(?:a|one) (?:second|third|fourth|fifth|sixth)\b(?! one)", text.lower()):  # "A third" is a share, and not the answers A and C.
        return None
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


REAL = "It has really happened"
ORDER = re.compile(r"""(?:(?:i|we)(?:[’']d|[’']ll|\ would|\ will)?\ |(?:just|first|then|please|maybe|probably|simply|quickly)\ )*(?:not\ |never\ |don[’']?t\ )?(?:accept|add|answer|approve|ask|believe|block|buy|call|cancel|change|check|clear|click|close|compare|confirm|contact|count|cut
    |decline|delete|deny|deploy|disable|do|drop|email|find|fix|forward|get|give|go|hang|have|hide|hold|ignore|inform|install|keep|kill|leave|let|limit|lock|log|look|mail|make|mark|measure|merge|message|move|open|pause|pay|phone|post|press|pull|push|put|read|rebuild|refuse|reject|release|remove|repeat|replace|reply|report
    |reset|restore|review|revoke|ring|roll|rotate|run|save|scan|search|send|set|share|ship|show|sign|speak|split|start|stop|switch|take|talk|tap|tell|test|throw|transfer|treat|trust|try|turn|type|unplug|update|use|verify|wait|walk|warn|wipe|write)\b""", re.I | re.X)  # "Rotate it" is an answer, also when the teacher knows a question about it.


def last(text):
    """What comes after a question in the middle. "He still got a file? I would stop it." is an answer."""
    return re.split(r"\?+\s+(?=\w)", text.strip())[-1]


def asks(text):
    """Whether somebody asks something. Many people leave the question mark out, so the order of the words counts as well."""
    return last(text).endswith("?") or bool(ASKS.match(last(text)))


def clear(marks):
    """The option that somebody means, when it fits and is well ahead of the next one."""
    return marks[0][0] if marks[0][1] >= GOOD and marks[0][1] >= AHEAD * marks[1][1] else None


def meant(text, options, said):
    """The one option that somebody means, or nothing. It is -1 when they only say what they would not do."""
    place = clear(choice(text, options, said))
    if place is None or not against(text, [options[place], *said[place]]):
        return place
    rest = agreed(text)  # "Do not trust it, call them back." The part without "not" says what they mean, unless they have just ruled it out.
    place = clear(choice(rest, options, said)) if rest else None
    return -1 if place is None or against(rest, [options[place], *said[place]]) or place in [clear(choice(part, options, said)) for part in denied(text)] else place


def several(text, options, said, many, before=()):
    """The options that somebody names in one sentence, or in two. `before` holds the ones from the last sentence."""
    heard = {place: 1 for place in before}
    for part in [part for part in AND.split(text) if part.strip()]:
        place = meant(part, options, said)
        if place is not None and place >= 0 and ((mark := dict(choice(part, options, said))[place]) >= SURE or len(signs(part)) > 1):  # "We tried it" says too little alone.
            heard[place] = max(mark, heard.get(place, 0))
    found = set(sorted(heard, key=lambda place: -heard[place])[:many])
    if len(found) < many:
        marks = choice(text, options, said)
        if marks[many - 1][1] >= max(0.45, 0.62 * marks[0][1]) and (len(marks) == many or marks[many - 1][1] >= AHEAD * marks[many][1]):  # The last one has to be nearly as clear as the first.
            found |= {place for place, _ in marks[:many] if not against(text, [options[place], *said[place]])}
    return sorted(found)


DEED = re.compile(r"""(?:(?:help|omg|oh\ no|sorry|well|so|ok|okay|damn|and|but|hi|hello|yes|no|um|oops)\b[\s,.!]*)*(?:(?:i\ (?:think|believe|fear|guess)|i(?:[’']?m|\ am)\ (?:afraid|worried)|it\ (?:seems|looks)(?:\ like|\ as\ if)?|maybe|perhaps|possibly|probably)\ (?:that\ )?)?
    (?:i|we)(?:[’']?ve|\ have|\ (?:might|may|must|could)\ have)?\ (?:(?:already|just|even|also|once|maybe|accidentally|only|then)\ )*
    (?!need|feed|speed|indeed)(?:\w{2,}ed|gave|sent|told|said|took|did|left|wrote|put|let|paid|got|fell|hit|shut|made|lost|found|went|came|saw|rang|bought|forgot|broke|read|spoke|gone|done|given|taken|written|spoken)\b""", re.I | re.X)  # "I already pressed yes on one of them." Somebody confesses, and that is no answer.
CRY = re.compile(r"\W*(?:(?:please|oh|omg|oh no|hi|hello|hey)\b\W*)*(?:(?:i|we) (?:really )?need (?:some |your )?help|help(?: me| us)?|sos|mayday|emergency|what have (?:i|we) done|what did (?:i|we) (?:just )?do|hilfe|ayuda|aide|aidez[- ]moi|au secours|aiuto|pomoc|hulp|ajuda|socorro|hj[aä]lp|hjelp|apua)\b(?:\W*\b(?:me|us|please|now|quickly|quick|fast|urgently|immediately|asap|at once|somebody|someone|anybody|it is urgent)\b)*\W*", re.I)
EMERGENCIES = (("malvolio", "I clicked on a link"), ("malvolio", "I gave away my password"), ("cyrano", "I already paid"), ("stockmann", "I lost my phone"))  # What happens most.
BEGINS = re.compile(r"(?:and |but |so )?(?:are|is|was|were|do|does|did|can|could|should|must|may|will|would|has|have|am)\b", re.I)  # "Are lock files enough" asks, when nobody has asked anything before.
TELLS = re.compile(r"(?:please |can you |could you )?(?:tell|explain|show|teach|give|help)\b|(?:i|we) (?:want|need|would|like|prefer|am|are|do|have (?:a|some|one) questions?)\b|i[’']?[md]\b", re.I)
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
        texts = [question["ask"] for question in teacher["lesson"]["questions"]]
        out = [{"id": key, "text": "Decide two live requests" if key == "scene" else texts[int(key[1:])] if int(key[1:]) < len(texts) else "A question of this lesson", "shown": bool(goal["shown"]), "tries": goal["tries"]} for key, goal in goals.items()]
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

    def owed(self, teacher, chair):
        """The day on which an exam with this teacher is due, when somebody has asked this chair for one."""
        row = self.store.one("SELECT due FROM assignments WHERE chair=? AND teacher=? AND done IS NULL AND needs='exam' AND opens<=?", chair, teacher["id"], stamp()[:10]) if chair else None
        return row["due"] if row else None

    def next(self, teacher, chair=None, most=3):
        """Who fits after this teacher: first the others on the same routes, then those who train the same. Not somebody whose training is done."""
        gone, out = set(self.done_by(chair)) if chair else set(), []
        routes = [route["teachers"] for route in self.company.crosswalk["routes"] if teacher["id"] in route["teachers"]]
        for names in sorted(routes, key=len):
            place = names.index(teacher["id"])
            out += names[place + 1:] + names[:place]
        out += [doc["id"] for docs in self.company.trains(self.company.training(teacher)["type"]) for doc in docs]
        return [name for name in dict.fromkeys(out) if name != teacher["id"] and name not in gone and name in self.company.teachers][:most]


class Talk:
    """What a teacher says and understands. It changes only its own state, and the trainings keep that."""

    offer = questions = ()  # The options and the questions that the teacher has offered in the last turn: "Do you mean this?"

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
        count, label = len(self.state["queue"]), self.all.company.training(self.teacher)
        return [_text(self.teacher["hello"], "hello"), _text(f"I am {self.teacher['name']}. {self._subject()} {label['why']}"),
                _text(f"I have {_count(count, 'question')} and two live requests for you. When you have shown me that you can do it, I will tell you that you are done."),
                _choices("Teach me", "Test me first", "What will I learn?", "I have a question")]

    def _subject(self):
        """The training type and the subject, in one sentence."""
        label = self.all.company.training(self.teacher)
        return f"My training type is {label['kind']['name']}, and my subject is {small(label['subject'])}."

    def goodbye(self):
        return [_text(self.teacher["talk"]["done"], "done"), {"kind": "rule", "text": self.teacher["rule"]},
                {"kind": "done", "date": stamp()[:10], "goals": len(self.state["goals"]), "teacher": self.teacher["id"], "name": self.teacher["name"], "next": self.all.next(self.teacher, self.chair), "exam": self.all.owed(self.teacher, self.chair)}]

    def _question(self, lead=()):
        """The next open question. Someone who wants to be taught hears first what belongs to it."""
        out, state = list(lead), self.state
        state["queue"] = [place for place in state["queue"] if not state["goals"][f"q{place}"]["shown"]]  # Some may be shown on the page meanwhile.
        if not state["queue"]:
            return out if state["goals"]["scene"]["shown"] else out + self._scene()
        state["step"] = "ask"
        place = state["queue"][0]
        question = self.lesson["questions"][place]
        if state["mode"] == "test" and not state["case"]:  # Nobody can answer without knowing what has happened.
            state["case"] = True
            out += [_text(self.lesson["case"]), _pause("Ask me")]
        if state["mode"] == "teach":
            first = not state["case"]
            if first:
                state["case"] = True
                out += [_text(self.lesson["case"]), {"kind": "notes", "items": self.lesson["records"]}, _pause("Go on")]  # The case stays until somebody has read it.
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
        code = {"code": {key: question["code"][key] for key in ("lang", "was")}} if question.get("code") else {}  # The better code comes with the answer.
        return {"kind": "ask", "question": place, "text": question["ask"], "many": len(question["correct"]) > 1, "options": [question["options"][n] for n in self.state["order"]], **code}

    def _better(self, question):
        """The better code, when a question shows some."""
        code = question.get("code") or {}
        return [{"kind": "code", **{key: value for key, value in code.items() if value}}] if code.get("fix") else []

    def _scene(self):
        """Two live requests from the stage, dealt like every practice."""
        out, state = [], self.state
        if state["mode"] == "teach" and state["step"] != "scene":
            rest = [line for n, line in enumerate(thoughts(self.lesson["teach"])) if n not in state["told"]]
            if rest:
                out += [_text(" ".join(rest[:3])), _pause("Go on")]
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

    @property
    def ears(self):
        return self.all.academy.ears

    def understand(self, message):
        """Find out what somebody means: a choice, a record, a move, a wish or a question of their own."""
        text = message.get("say", "")
        if not isinstance(text, str) or len(text) > 1500:
            raise Refused("Say it in at most 1500 characters.")
        text, step = " ".join(text.split()), self.state["step"]
        self.offer, self.questions = self.state.pop("offer", ()), self.state.pop("questions", ())
        self.meant = self._choice(message, text) if step == "ask" else self._move(message, text) if step == "scene" else self._free(text)

    def _wish(self, text, least=0.0):
        """One of the small things of a talk, such as "say that again"."""
        if foreign(text):
            return "language", text
        name, mark = self.ears.wish(text)
        return (name, text) if mark >= max(0.72, least if least > 0.97 else min(0.97, least)) else None

    def _free(self, text):
        places = picked(text, len(self.questions)) if self.questions else None
        if self.questions and (places and len(places) == 1 or bare(text)):
            return ("question", self.questions[places[0] if places else 0]) if places or len(self.questions) == 1 else ("which", self.questions)
        known = self.ears.asked(self.teacher["id"], text)
        wish = self._wish(text, known[0][1] if known else 0)
        if CRY.fullmatch(text):
            return "cry", text
        asking = asks(text) and not re.match(r"\W*(?:can|could|will|would) (?:you|we|i)\b", text, re.I)
        if wish and not (wish[0] == "upset" and DEED.match(text) or wish[0] in ("real", "teach", "test") and asking):  # "I did something stupid" is something to report and no bad mood, and "does it learn from me" asks for an answer and not for a lesson.
            return wish
        return ("question" if text else "unclear"), text

    def _choice(self, message, text):
        question = self.lesson["questions"][self.state["queue"][0]]
        order, many = self.state["order"], len(question["correct"])
        shown, said = [question["options"][n] for n in order], [question["said"][n] for n in order]
        if "choose" in message:
            places = message["choose"]
            if not isinstance(places, list) or not places or not all(type(n) is int and 0 <= n < len(shown) for n in places):
                raise Refused("Choose one of the options.")
            return "choice", places
        if not text:
            return "unclear", text
        plain, half = bare(text), [n for n, place in enumerate(order) if place in self.state.get("half", ())]
        if self.offer:  # The teacher has just asked: "Do you mean this?" Letters still belong to the question, and "the second one" to the offer.
            places = picked(text, len(self.offer)) if len(self.offer) > 1 and len(text.strip(" .,;!?)(")) > 1 else None
            if places and len(places) == 1 or plain and len(self.offer) == 1:
                return "choice", [self.offer[places[0] if places else 0]]
            if plain is not None:
                return ("between", list(self.offer)) if plain else ("no", text)
        if plain is not None:
            return ("question", self.questions[0]) if plain and len(self.questions) == 1 else ("again" if plain else "unclear", text)
        places = picked(text, len(shown))
        if places and many == 1 and len(places) > 1:  # "A, B and C" where only one fits is no answer.
            return "between", places
        if places:
            return ("choice", sorted({*places, *half})) if many > 1 and len(places) < many else ("choice", places)
        if same := [n for n, option in enumerate(shown) if words(text) and any(words(line) == words(text) for line in (option, *said[n]))]:  # Word for word.
            found = sorted({*half, same[0]}) if many > 1 else same[:1]
            return ("choice" if len(found) >= many else "half"), found
        marks, known = choice(text, shown, said), self.ears.asked(self.teacher["id"], text)
        about, best = known[0][1] if known else 0, marks[0][1]
        asking = asks(text) and not (not ASKS.match(last(text)) and clear(marks) is not None and best > about)  # "That the patch is short?" is a guess and no question.
        named = not asking and clear(marks) is not None  # "Stop it" may be the answer, and not the wish to go.
        if wish := self._wish(text, max(about, 1.25 if named and best > 0.97 else best + 0.25 if named else 0 if asking else best)):
            return wish
        lone = not asking and about < CERTAIN and len({*signs(text)}) < 2  # One word belongs to the options, even when a question on the list holds it too.
        if about > best and about >= KNOWN and not lone and (ASKS.match(text) or not ORDER.match(text)) or asking and (about >= best or best < LIKE):  # A question, or a story from real life that needs an answer first.
            return "question", text
        if NEAR <= best and (best < TOLD and STORY.match(text) or many == 1 and DEED.match(text)):
            return "story", marks[0][0]
        if many > 1:
            found = several(text, shown, said, many, half)
            if len(found) == many:
                return "choice", found
            if len(found) > len(half):
                return "half", found
        elif (place := meant(text, shown, said)) is not None:
            if place < 0:
                return "instead", text
            return ("choice", [place]) if enough(text, [shown[place], *said[place]]) else ("between", [place])
        if DEED.match(text) or STORY.match(text):  # It fits no option, and it tells what somebody has done.
            return "question", text
        places = self._ask_model(question["ask"], shown, text)
        if places:
            return ("question", text) if places == "question" else ("choice", places)
        return ("between", [place for place, _ in marks[:2]]) if marks[0][1] >= NEAR and many == 1 else ("unclear", text)

    def _ask_model(self, ask, options, text):
        """The author model reads what somebody wrote. It says which option was meant, or that it was a question. It never says whether that is right."""
        author, academy = self.all.academy.author, self.all.academy
        if not author or not academy.store.allow("answers", academy.config.answers, 86400):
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
        if not text:
            return "unclear", text
        if self.offer and bare(text) is not None:  # "Is that a go-ahead?" Yes. Or no.
            return ("move", ("go", None)) if bare(text) else ("unclear", text)
        names, labels, act = [record["id"] for record in records], [record["where"] for record in records], self._play()["act"]
        read = all(record["text"] is not None for record in records)
        if command := re.fullmatch(r"(?:please )?(open|hold|ask)\b\W*(.*)", text.lower()):  # In the words of the page, with the names that programs use: "open sessions", "hold route".
            places = [n for n, name in enumerate(names) if re.search(rf"\b{re.escape(name)}\b", command[2])] or picked(command[2], len(names)) or named(command[2], labels)[0]
            if places and command[1] == "open":
                return "open", [names[n] for n in places]
            if places and len(places) == 1 or not command[2]:
                return ("move", (command[1], names[places[0]] if places else None)) if command[1] != "open" else ("unclear", text)
        what, places = decision(text, act, labels)
        known, asking = self.ears.asked(self.teacher["id"], text), asks(text) or bool(re.match(r"\W*(?:(?:and|but|so) )?(?:who|whose|what|why|how|where|which)\b", text, re.I))  # Nobody decides in such words.
        about, only = known[0][1] if known else 0, names[places[0]] if len(places) == 1 else None
        if what == "open" or asking and places:  # "What does the call log say?"
            return "open", [names[n] for n in places]
        if (wish := self._wish(text, about)) and (what is None or self.ears.wish(text)[1] == 1 and wish[0] not in ("teach", "again", "stop", "upset")):
            return wish
        if what == "if":
            return ("question", text) if asking or about >= 0.62 else ("condition", text)
        if what == "yes":  # Somebody who has read everything means the request. Before that it may mean anything.
            return ("move", ("go", None)) if read else ("unclear", text)
        if what in ("sure", "reason") and not asking:
            return ("move", ("go", None)) if what == "reason" and read else ("sure", text)
        if what and not asking:
            return "move", (what, None if what == "go" else only)
        what, mark = self.ears.move(text, act)
        if what == "go" and waits(text, act):
            return "condition", text
        if what == "go" and denies(text):  # "You can't just go ahead" sounds like a yes and is none.
            what = None
        if what and mark >= (0.85 if what == "go" else 0.7) and not asking:
            return ("sure", text) if what == "go" else ("move", (what, only))
        return ("question", text) if asking or about >= KNOWN else ("open", [names[n] for n in places]) if places else ("unclear", text)

    # ---- the answer

    def answer(self):
        kind, value = self.meant
        return getattr(self, f"_on_{kind}")(value)

    def _back(self, *said):
        """Say something in between and come back to where the talk was. An answer stays until somebody has read it."""
        step = self.state["step"]
        if step == "ask":
            return [*said, _pause("Back to the question"), self._shown(self.state["queue"][0])]
        if step == "scene":
            return [*said, _pause("Back to the request"), self._request()]
        return [*said, _choices("Teach me", "Test me first")] if step == "hello" else list(said)

    def _here(self, *said):
        """The same without a stop, for a short word."""
        return [item for item in self._back(*said) if item["kind"] != "pause"]

    def _on_teach(self, text):
        if self.state["step"] == "hello":
            self.state["mode"] = "teach"
            return self._question()
        return self._on_simpler(text)

    def _on_test(self, text):
        if self.state["step"] == "hello":
            self.state["mode"] = "test"
            return self._question()
        return self._here(_text("Then it goes quickly. A right answer counts at once."))

    def _on_ask(self, text):
        return [_text("Ask me. These are the ones I hear most."), _choices(*(item["q"] for item in self.teacher["asked"][:4]))]

    def _on_again(self, text):
        """Somebody comes back or wants to go on."""
        if self.state["step"] == "hello":
            return self._on_teach(text)
        if self.state["step"] == "ask" and not self.state["goals"][f"q{self.state['queue'][0]}"]["shown"]:
            return [self._shown(self.state["queue"][0])]
        return [self._request()] if self.state["step"] == "scene" else self._question() if self.state["step"] == "ask" else [_text("We are through. Ask me something, or go to somebody else.")]

    def _on_repeat(self, text):
        return self._on_again(text)

    def _on_simpler(self, text):
        return self._back(_text(f"In one sentence: {self.teacher['cue']}"), *([_text(f"The case again: {self.lesson['case']}")] if self.state["step"] == "ask" else []))

    def _on_case(self, text):
        return self._back(_text(self.lesson["case"]), {"kind": "notes", "items": self.lesson["records"]})

    def _on_lost(self, text):
        """Somebody does not know. That costs nothing, and the teacher helps."""
        if self.state["step"] != "ask":
            return self._here(_text("That is all right. Open the three records. If one of them speaks against it, hold. If one does not open, ask." if self.state["step"] == "scene" else "That is what I am here for."))
        place = self.state["queue"][0]
        lines = thoughts(self.lesson["teach"])
        hint = fitting(lines, _about(self.lesson["questions"][place]), ())
        return [_text(f"That is all right. {lines[hint[0]] if hint else self.teacher['cue']}"), self._shown(place)]

    def _on_cry(self, text):
        """Somebody calls for help and says no more. The most common emergencies are one click away, whoever the teacher is."""
        known = [item["q"] for name, begin in EMERGENCIES for item in self.all.company.teachers.get(name, {"asked": ()})["asked"] if item["q"].startswith(begin)]
        self.state["questions"] = [*known, REAL]
        return [_text("I am here. If something has really happened, tell your service desk first, because the lesson can wait. What is it?"), _choices(*self.state["questions"])]

    def _on_tell(self, text):
        """Somebody wants the answer. The teacher says it and asks again later."""
        if self.state["step"] != "ask":
            return self._on_lost(text)
        place = self.state["queue"].pop(0)
        self.state["queue"].append(place)
        self.state.pop("half", None)
        question, only = self.lesson["questions"][place], len(self.state["queue"]) == 1
        best = " and ".join(f"“{question['options'][n]}”" for n in question["correct"])
        return self._question([_text(f"I would say {best}. {question['why']}"), *self._better(question), _text("Now you say it." if only else "I will ask you again later."), _pause("Go on")])

    def _on_skip(self, text):
        if self.state["step"] != "ask" or len(self.state["queue"]) < 2:
            return self._here(_text("There is nothing left to swap it for."))
        self.state["queue"].append(self.state["queue"].pop(0))
        self.state.pop("half", None)
        return self._question([_text("Then that one comes later.")])

    def _on_why(self, text):
        last = self.state.get("last")
        if last is None:
            return self._on_question(text)
        question, goal = self.lesson["questions"][last], self.state["goals"][f"q{last}"]
        best = "" if goal["shown"] else "I would say " + " and ".join(f"“{question['options'][n]}”" for n in question["correct"]) + ". "  # The reason alone was not enough.
        return self._back(_text(f"{best}{question['why']}"))

    def _on_long(self, text):
        left = sum(not goal["shown"] for goal in self.state["goals"].values())
        if not left:
            return [_text("Nothing is left. You are done with me.")]
        minutes = max(1, round(self.teacher["mins"] * left / len(self.state["goals"])))
        return self._here(_text(f"I keep no score, only goals. {_count(left, 'goal').capitalize()} of {len(self.state['goals'])} {'is' if left == 1 else 'are'} left. That is about {_count(minutes, 'minute')}. You can stop at any time, and your place is kept."))

    def _on_aim(self, text):
        """What somebody learns here, why, and for whom it is."""
        label, goal = self.all.company.training(self.teacher), self.teacher["goal"]
        return self._here(_text(f"{self._subject()} With me you learn to {small(goal)}"), _text(f"Why? {label['why']} It is made for {small(label['who'].rstrip('.'))}. It takes about {self.teacher['mins']} minutes, and it costs nothing."))

    def _on_language(self, text):
        return self._here(_text("I teach in English only, in short sentences. Your browser can translate the page while we talk. If something has really happened, call your service desk now."))

    def _on_wait(self, text):
        return [_text("Take your time. I stay where I am.")]

    def _on_back(self, text):
        return self._here(_text("There is no way back, and nothing is lost. A wrong answer comes again later, and a right one stays."))

    def _on_invented(self, text):
        return self._here(_text("The case is invented, so nobody has to blush. The facts in the lesson have sources, and they stand on my page."))

    def _on_prize(self, text):
        return self._here(_text("When all goals are reached, I say so, and the date goes on your record. If you want to show it to others, take my exam afterwards. It ends with a signed certificate."))

    def _on_cost(self, text):
        if self.all.house.private:
            return self._here(_text("It costs you nothing. Your organisation has set up this house."))
        return self._here(_text("Learning, talking and practising cost nothing, as often as you like. You pay only for proof: for exams with a signed certificate, and for the records of a team. The page with the prices says how much."))

    def _on_mistake(self, text):
        """Somebody finds the lesson wrong. That is worth more than a right answer."""
        contact = self.all.company.plans["seller"]["contact"]
        return self._here(_text(f"That can be. A person has approved this lesson, and a person can correct it. Please write to {contact if '@' in contact else 'us, the address stands at the end of our page about privacy'}. Until then I ask what the lesson asks."))

    def _on_who(self, text):
        return self._here(_text(f"I am {self.teacher['name']}, a teacher made of software. The name comes from {self.teacher['play']['title']} by {self.teacher['play']['author']}. A person has approved my lesson, and I say the same to everybody."))

    def _on_private(self, text):
        return self._here(_text("What you write is read and forgotten. Only the goals that you have reached stay. In an organisation, a manager sees which trainings are done and not what you said."))

    def _on_thanks(self, text):
        return self._here(_text("You are welcome." if re.search(r"\b(?:thank|thanks|thx|cheers|great|helps?)\b", text, re.I) else "Good."))

    def _on_hello(self, text):
        return self._here(_text("Good to see you."))

    def _on_stop(self, text):
        return [_text("Then we stop here. Your place is kept. Come back whenever you like, and we go on.")]

    def _on_upset(self, text):
        return self._here(_text("Fair enough. Then say it with a letter." if self.state["step"] == "ask" else "Fair enough. Let us try it once more."))

    def _on_between(self, places):
        """Two answers come close, or one word was all that somebody wrote. The teacher asks and does not guess."""
        options = self.lesson["questions"][self.state["queue"][0]]["options"]
        shown, self.state["offer"] = [options[self.state["order"][n]] for n in places], list(places)
        return [_text("Do you mean one of these?" if len(shown) > 1 else "Do you mean this?"), {"kind": "choices", "items": [*({"text": option, "say": option} for option in shown), {"text": "Neither" if len(shown) > 1 else "No", "say": "Repeat the question"}]}]

    def _on_sure(self, text):
        """It sounds like a yes. A go-ahead is judged at once, so the teacher asks before that."""
        self.state["offer"] = "go"
        return [_text("Is that a go-ahead?"), {"kind": "choices", "items": [{"text": "Yes, go ahead", "say": "go ahead"}, {"text": "No, not yet", "say": "Repeat the request"}]}]

    def _on_condition(self, text):
        """Yes, if. In the scene somebody has to decide with what they can read now."""
        return [_text("A yes with a condition is no yes yet. Open the records. Then say go ahead when all three are fine, or say hold or ask, with the name of the record that stops you."), self._request()]

    def _on_no(self, text):
        return [_text("Then say it in other words, or choose one."), self._shown(self.state["queue"][0])]

    def _on_which(self, questions):
        self.state["questions"] = list(questions)
        return [_text("Which one?"), _choices(*questions)]

    def _on_instead(self, text):
        """Somebody says only what they would not do."""
        return [_text("Not that, then. And what instead?"), self._shown(self.state["queue"][0])]

    def _on_story(self, place):
        """It sounds like something that has really happened. Then a lesson is not what this person needs."""
        option = self.lesson["questions"][self.state["queue"][0]]["options"][self.state["order"][place]]
        return [_text("Is that your answer, or has it really happened?"), {"kind": "choices", "items": [{"text": f"My answer: {option}", "say": option}, *({"text": line, "say": line} for line in (REAL, "Neither"))]}]

    def _on_real(self, text):
        out = [_text("Then leave the lesson, it can wait. Call your service desk or your security team now, on a number that you know. Say what you saw, when, and on which device. Do not tidy up first, because the traces help. If nobody answers, ask the next person who can decide.")]
        return out if self.teacher["id"] == "stockmann" or "stockmann" not in self.all.company.teachers else [*out, self._see(self.all.company.teachers["stockmann"])]

    def _on_half(self, places):
        """One of two. The teacher remembers it and asks for the other one."""
        self.state["half"] = [self.state["order"][n] for n in places]
        question = self.lesson["questions"][self.state["queue"][0]]
        heard = " and ".join(f"“{question['options'][n]}”" for n in self.state["half"])
        return [_text(f"I have heard {heard}. {'Which one is the other?' if len(question['correct']) - len(places) == 1 else 'Which ones are the others?'}")]

    def _see(self, teacher):
        return {"kind": "see", "teacher": teacher["id"], "name": teacher["name"], "title": self.all.company.training(teacher)["subject"]}

    def _on_question(self, text):
        """Answer something in between."""
        return self._back(*self._reply(text)) if text else self._here(_text("Say that again, please."))

    def _reply(self, text):
        """An answer from the lesson. Then one from a colleague, then one from the author model. Otherwise the questions that come closest."""
        known, asked = self.ears.asked(self.teacher["id"], text), self.teacher["asked"]
        best, second = (known + [(0, 0), (0, 0)])[:2]
        others, near_by = self.ears.others(self.teacher["id"], text), lambda who: self.all.company.training(self.all.company.teachers[who])["type"] == self.all.company.training(self.teacher)["type"]
        (who, place), mark = next(iter(others), ((None, 0), 0))
        told, near_case = bool(STORY.match(text) or DEED.match(text)), lambda close: close >= (0.44 if told else 0.5)
        asking = asks(text) or bool(BEGINS.match(text))
        cases = [self.all.company.teachers[who]["asked"][place]["q"] for (who, place), close in self.ears.cases.marks(text)[:3] if near_case(close)] if told or not asking else []
        fits = (best[1] >= 0.62 or best[1] >= 0.55 and best[1] - second[1] >= 0.2) and mark < max(AWAY, best[1] + 0.2)
        if fits and (not cases or best[1] >= CLOSE or HAPPENS.search(asked[best[0]]["q"])):  # Below that only every second answer would fit, so the teacher offers the closest ones.
            return [_text(self.ears.tell(self.teacher["id"], *best, text))]
        if mark > best[1] + 0.05 and mark >= CERTAIN:  # Below that a colleague was wrong more often than right. So the question is only offered.
            other = self.all.company.teachers[who]
            return [_text(f"That is a question for {other['name']}. The answer there: {self.ears.reply(who, place, text)}"), self._see(other)]
        if told or cases:  # Somebody in trouble does not use the words of a list, and may be talking to the wrong teacher. Help comes before the lesson.
            self.state["questions"] = [*dict.fromkeys([*(cases or [item["q"] for item in asked[:2]]), *([asked[best[0]]["q"]] if fits else []), REAL])]
            return [_text(f"{'I am not sure that I understand you' if cases else 'That I do not know'}. If something has really happened, tell your service desk first, because the lesson can wait. {'Is it one of these?' if cases else 'Otherwise ask me about ' + _or(self.teacher['knows']) + '.'}"), _choices(*self.state["questions"])]
        out = self.all.academy.ask(self.teacher, text)
        if out["from"] == "model":
            return [_text(out["answer"])]
        offers = [(close, asked[n]["q"]) for n, close in known[:3] if close >= NEAR] + [(close, self.all.company.teachers[who]["asked"][n]["q"]) for (who, n), close in others[:6] if close >= (SURE if near_by(who) else 0.85)][:2]
        near = [question for _, question in sorted(offers, key=lambda item: -item[0])][:4]
        self.state["questions"] = [*(near or [item["q"] for item in asked[:3]]), *([] if asking or ORDER.match(text) or TELLS.match(text) or len(words(text)) < 3 else [REAL])]  # "Unreviewed code is live" may be a report.
        return [_text("I am not sure that I understand you. Is it one of these?" if near else f"That I do not know. I know about {_or(self.teacher['knows'])}."), _choices(*self.state["questions"])]

    def _on_unclear(self, text):
        if self.state["step"] == "ask":
            return [_text("I am not sure which answer you mean. Which one comes closest?"), self._shown(self.state["queue"][0])]
        if self.state["step"] == "hello":
            return self._here(_text("Shall I teach you, or do you want to be tested first?"))
        if self.state["step"] == "end":
            return self._on_again(text)
        return [_text("Open the records first. Then say go ahead, hold, or ask. With hold and ask, name the record that stops you."), self._request()]

    def _on_choice(self, places):
        state, place = self.state, self.state["queue"].pop(0)
        question = self.lesson["questions"][place]
        state["last"] = place
        state.pop("half", None)
        right = sorted({state["order"][n] for n in places}) == sorted(question["correct"])
        goal, said = self.mark(f"q{place}", right), self.line("right" if right else "wrong")
        if right:
            return self._question([_text(said, "right"), _text(question["why"]), *self._better(question), _pause("Go on")])
        state["queue"].append(place)
        if goal["tries"] == 1:  # The reason, and not yet the answer. The sentence from the lesson stood right before the question.
            out = [_text(said, "wrong"), _text(f"{question['why']} I will ask you again."), _pause("Go on")]
        else:
            best = " and ".join(f"“{question['options'][n]}”" for n in question["correct"])
            out = [_text(said, "wrong"), _text(f"I would have said {best}. {question['why']} I will ask you again."), *self._better(question), _pause("Go on")]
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
            return said + [_pause("Next request"), self._request()]
        good = out["result"]["right"] == out["result"]["of"]
        self.mark("scene", good)
        if good:
            self.state["play"] = None
            return said if self.over else self._question([*said, _pause("Go on")])
        return said + [_text("Not both were right, so I have two new ones for you."), _pause("Next request")] + self._scene()[-1:]


def _about(question):
    return " ".join([question["ask"], question["why"], *(question["options"][n] for n in question["correct"])])


def _text(text, mood=""):
    return {"kind": "text", "text": text, **({"mood": mood} if mood else {})}


def _pause(text):
    """On a page, an explanation stays until somebody wants to go on. In plain text it means nothing."""
    return {"kind": "pause", "text": text}


def _or(items):
    return f"{', '.join(items[:-1])} and {items[-1]}"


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
            code = [f"```{item['code']['lang']}", item["code"]["was"], "```"] if item.get("code") else []
            out.append("\n".join([item["text"] + (" Choose all that fit." if item["many"] else ""), *code] + [f"{chr(65 + n)}) {option}" for n, option in enumerate(item["options"])]))
        elif kind == "code":
            out.append("\n".join(["Better:", f"```{item.get('into') or item['lang']}", item["fix"], "```"]))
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
            out.append(f"Training done on {item['date']}, with all {item['goals']} goals reached." + (f" An exam with this teacher is due on {item['exam']}." if item["exam"] else "") + (f" Next could be: {', '.join(item['next'])}." if item["next"] else ""))
    return "\n\n".join(out)

