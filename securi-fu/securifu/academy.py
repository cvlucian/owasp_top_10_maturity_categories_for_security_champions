"""The academy as one object: everything that the website, the tools for agents and the command line share."""

import datetime
import functools
import hashlib
import json
import re

from . import audit, bell, skills, stage
from . import author as writing
from .billing import Billing
from .company import Company
from .ears import Ears
from .growth import Growth
from .house import House
from .keys import Keys
from .mail import queue
from .promptbook import PromptBook, digest
from .store import Store, now, stamp
from .training import SURE, Trainings


class Academy:
    def __init__(self, config, author=None):
        self.config, self.site = config, config.site
        self.company = Company(config.company)
        self.store = Store(config.data / "academy.db")
        self.keys = Keys.load(config.data / "keys", config.did, create_trial=not config.live)
        if config.live and self.keys.trial:
            raise SystemExit("These are trial keys from a local run. Make real ones with: securifu keys change")
        audit.sign_again(self.store, self.keys, config.site)
        self.book = PromptBook(self.store, self.keys, self.company)
        self.house = House(self.store, self.company, self.book, self.keys, config.site, config.private)
        if config.private:
            self.house.open_private(config.owners)
        if author is None and config.author and writing.available():  # `securifu check` says so when the package is missing.
            author = writing.Author()
        self.author = author
        self.trainings = Trainings(self)
        self.growth = Growth(self.store, self.company, self.book, author, upstream=(config.upstream, config.upstream_key), take=config.upstream_take)
        self.growth.take_files()
        if not self.company.teachers:
            raise SystemExit("Nobody can teach here. Look for the reason with: securifu company check")

    @property
    def ears(self):
        """The sentences of all lessons, for listening. A new edition brings new ones."""
        state = self.book.seated
        if getattr(self, "_ears", (None, None))[0] != state:
            self._ears = state, Ears(self.company)
        return self._ears[1]

    def find(self, text, most=6):
        """Teachers for a free text, best first. Known subjects count, and what people ask. Whoever names a whole training type gets its teachers."""
        if group := self.company.group(text):
            return [doc["id"] for doc in group["docs"]][:most]
        return self.look(text, most)[0]

    def look(self, text, most=6):
        """The same for a text that names no whole type, and whether the first one has really this subject. Otherwise it only comes closest, and a page has to say so."""
        text = re.sub(r"(?<=[a-z] )(?<! or )(?<! vs )Go\b(?! (?:or|vs|on|ahead|to)\b)", "golang", text)  # With a capital in the middle of a sentence, it is the language. "Rust or Go" asks for both.
        heard = self.ears.find(text, most)
        best = max((mark for _, mark in heard), default=0)
        known = self.company.search(text, most) if best < 0.3 or best < 0.6 and len(text.split()) < 3 else []  # A rare word that stands only in a lesson, such as the number of a weakness.
        if known:
            return known, self.company.about(known[0], text)
        names = [name for name, _ in heard if best >= 0.3]
        return names, best >= 0.6 or bool(names) and self.company.about(names[0], text)

    def ask(self, teacher, question):
        """A teacher answers: with an answer from its lesson when the question is clear, then with the author model, and otherwise with the questions that it knows."""
        known = self.ears.asked(teacher["id"], question)
        if known and known[0][1] >= SURE:
            return {"answer": self.ears.tell(teacher["id"], *known[0], question), "from": "lesson"}
        if self.author and self.store.allow("answers", self.config.answers, 86400):
            try:
                return {"answer": self.author.speak(teacher, question, self.company.sources), "from": "model"}
            except writing.Unavailable:
                pass
        near = [teacher["asked"][n]["q"] for n, _ in known[:3]] or [item["q"] for item in teacher["asked"][:3]]
        return {"answer": f"That I do not know for sure. My rule is: {teacher['rule']} You can ask me: {' '.join(near)}", "from": "lesson"}

    def habits(self):
        """How fixed habits do in the exams of today. Counting takes about a second, so it happens once for each set of scenes, for all processes together."""
        teachers, house = list(self.company.teachers.values()), self.company.house
        key = digest([stage.RULES, house["missing"], house["heckles"], [[doc["id"], doc["scene"]] for doc in teachers]])
        kept = json.loads(self.store.meta("habits") or "{}")
        if kept.get("key") != key:
            kept = {"key": key, "rows": stage.habits(teachers, house)}
            self.store.meta("habits", json.dumps(kept))
        return kept["rows"]

    def reminder(self, chair=None, day=None):
        """The card of the day, and for a known chair the rules that are getting old."""
        item = bell.card(self.company, self.site, day)
        fading = []
        if chair:
            lights = self.house.lights(chair)
            known = {row["teacher"] for row in self.store.all("SELECT DISTINCT teacher FROM plays WHERE chair=? AND passed=1", chair)}
            fading = [doc for name, doc in self.company.teachers.items() if name in known and lights[name] < 2][:2]
        return item, fading

    @functools.cached_property
    def tool(self):
        """securifu.pyz, the one file with the guards."""
        return skills.tool()

    def tool_digest(self):
        return hashlib.sha256(self.tool).hexdigest()

    def roll_back(self, teacher, person, reason, edition=None):
        """Withdraw an edition and tell everyone whose certificate rests on it."""
        done, people = self.growth.roll_back(teacher, person, reason, edition), {}
        for row in done["credentials"]:
            people.setdefault(row["email"], []).append(f"the agent {row['agent']}" if row["agent"] else "you")
        doc = self.company.teachers[teacher]
        for address, who in people.items():
            queue(self.store, address, "A lesson was withdrawn", f"We have withdrawn a lesson, and certificates from it do not count any more.\n\n{self.company.training(doc)['subject']}, with {doc['name']}\n"
                  f"The reason: {reason}\n\nThis concerns {', '.join(dict.fromkeys(who))}. Please take the exam again with the edition that counts today:\n{self.site}/faculty/{teacher}")
        return done

    def tick(self, study=0):
        """The daily round: a look at all records, then feeds, reflection, reminders by mail and housekeeping. When something does not fit, no teacher publishes anything."""
        with self.store.still():
            self.book.refresh()  # Since the last round, somebody may have published an edition or changed the keys.
            wrong = audit.look(self.store, self.keys, self.site)
        report = {} if wrong else self.growth.tick(study)
        self.habits()  # Counted here, so that no visitor has to wait for it after a new edition.
        report["reminders"], report["announced"] = self.remind(), self.announce()
        Billing(self).look()
        self.store.sweep()
        self.store.meta("wrong", " ".join(wrong[:3]))
        self.store.meta("last_tick", stamp())
        if not wrong:
            audit.seal(self.store, self.keys)
        return {**report, "wrong": wrong[:50], "heads": audit.heads(self.store)}

    def keep_copy(self, days=7):
        """One copy of the database for each of the last days, next to the data."""
        folder = self.config.data / "copies"
        folder.mkdir(mode=0o700, exist_ok=True)
        self.store.backup(folder / f"academy-{stamp()[:10]}.db")
        for old in [*sorted(folder.glob("academy-*.db"))[:-days], *(file for file in folder.glob("before-*.db") if file.name[7:17] < stamp(now() - datetime.timedelta(days=30))[:10])]:
            old.unlink()  # A copy holds personal data, also the one that was made before another one was put back.

    def announce(self):
        """The plans are open. Whoever asked for it gets one mail, and the wish is forgotten."""
        if not self.company.plans["approved"] or not self.config.stripe_key or not self.config.prices:
            return 0
        rows = self.store.all("SELECT id, email FROM people WHERE tell IS NOT NULL AND closed IS NULL LIMIT 500")
        for row in rows:
            with self.store.tx() as db:
                db.execute("UPDATE people SET tell=NULL WHERE id=?", (row["id"],))
                self.store.note(None, "the house", "person.told", row["id"], waits=False)
                queue(self.store, row["email"], "The plans are open", f"You wanted to hear when the plans of Securi Fu open. They are open now:\n{self.site}/plans\n\nThis was the one mail about it. Your free chair stays as it is.")
        return len(rows)

    def remind(self):
        """Queue one mail for each person with an open lesson that is due in a week, tomorrow or since yesterday."""
        today, sent = now().date(), 0
        days = {(today + datetime.timedelta(days=n)).isoformat(): n for n in (7, 1, -1)}
        rows = self.store.all(f"""SELECT a.teacher, a.due, a.reason, p.id AS person, p.email, c.kind, c.name AS agent, o.name AS org FROM assignments a
            JOIN chairs c ON c.id=a.chair JOIN orgs o ON o.id=a.org JOIN people p ON p.id=COALESCE(c.person, c.keeper) JOIN members m ON m.org=a.org AND m.person=p.id AND m.active=1
            WHERE a.done IS NULL AND c.left IS NULL AND o.state='open' AND p.closed IS NULL AND a.due IN ({','.join('?' * len(days))}) ORDER BY a.due""", *days)
        people = {}
        for row in rows:
            people.setdefault((row["person"], row["email"]), []).append(row)
        for (person, address), tasks in people.items():
            if not self.store.allow(f"remind:{person}", 1, 20 * 3600):
                continue
            lines = []
            for row in tasks:
                teacher, left = self.company.known(row["teacher"]), days[row["due"]]
                when = {7: "due in a week", 1: "due tomorrow", -1: "due since yesterday"}[left]
                who = f"for {row['agent']}, the agent you keep, " if row["kind"] == "agent" else ""
                lines.append(f"{self.company.training(teacher)['subject']}, with {teacher['name']} ({who}{when})\n{self.site}/faculty/{teacher['id']}")
            queue(self.store, address, "A teacher is waiting for you", "\n\n".join(["You have open lessons."] + lines + ["Each one takes a few minutes."]))
            sent += 1
        return sent
