"""The academy as one object: everything that the website, the tools for agents and the command line share."""

import datetime
import functools
import hashlib
import json

from . import author as writing
from . import bell, credentials, skills
from .company import Company
from .growth import Growth
from .house import House
from .keys import Keys
from .mail import queue
from .promptbook import PromptBook, check_book
from .store import Store, now, stamp


class Academy:
    def __init__(self, config, author=None):
        self.config, self.site = config, config.site
        self.company = Company(config.company)
        self.store = Store(config.data / "academy.db")
        self.keys = Keys.load(config.data / "keys", config.did, create_trial=not config.live)
        if config.live and self.keys.trial:
            raise SystemExit("These are trial keys. Make real ones with: securifu keys new")
        self._sign_again()
        self.book = PromptBook(self.store, self.keys, self.company)
        self.house = House(self.store, self.company, self.book, self.keys, config.site, config.private)
        if config.private:
            self.house.open_private(config.owners)
        if author is None and config.author and writing.available():  # `securifu check` says so when the package is missing.
            author = writing.Author()
        self.author = author
        self.growth = Growth(self.store, self.company, self.book, author, upstream=(config.upstream, config.upstream_key))
        self.growth.take_files()

    def _sign_again(self):
        """After a change of keys: a new signature for everything that carries a key which is not on our list any more."""
        last, listed = self.store.one("SELECT signatures FROM book ORDER BY seq DESC LIMIT 1"), {f"{self.keys.did}#{name}" for name in self.keys.multikeys()}
        if not last or json.loads(last["signatures"])[0]["key"] in listed:
            return
        with self.store.tx() as db:
            for row in db.execute("SELECT seq, entry FROM book").fetchall():
                db.execute("UPDATE book SET signatures=? WHERE seq=?", (json.dumps(self.keys.sign_book(json.loads(row["entry"]))), row["seq"]))
            for row in db.execute("SELECT id, doc FROM credentials").fetchall():
                doc = json.loads(row["doc"])
                if doc["proof"]["verificationMethod"] not in listed:
                    db.execute("UPDATE credentials SET doc=? WHERE id=?", (json.dumps(credentials.sign_again(doc, self.keys), ensure_ascii=False), row["id"]))
            self.store.note(None, "the company", "keys.changed", f"badge-{self.keys.number}")

    def ask(self, teacher, question):
        """A teacher answers. Without the author model, or when the budget of the day is used up, it answers with the parts of its lesson that fit."""
        if self.author and self.store.allow("answers", self.config.answers, 86400):
            try:
                return {"answer": self.author.speak(teacher, question, self.company.sources), "from": "model"}
            except writing.Unavailable:
                pass
        return {"answer": writing.recall(teacher, question), "from": "lesson"}

    def reminder(self, chair=None, day=None):
        """The card of the day, and for a known chair the rules that are getting old."""
        item = bell.card(self.company, self.site, day)
        fading = []
        if chair:
            lights = self.house.lights(chair)
            known = {row["teacher"] for row in self.store.all("SELECT DISTINCT teacher FROM plays WHERE chair=? AND passed=1", chair)}
            fading = [self.company.teachers[name] for name in self.company.teachers if name in known and lights[name] < 2][:2]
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
            queue(self.store, address, "A lesson was withdrawn", f"We have withdrawn a lesson, and certificates from it do not count any more.\n\n{doc['name']}: {doc['title']}\n"
                  f"The reason: {reason}\n\nThis concerns {', '.join(dict.fromkeys(who))}. Please take the exam again with the edition that counts today:\n{self.site}/faculty/{teacher}")
        return done

    def tick(self, study=0):
        """The daily round: feeds, reflection, reminders by mail, housekeeping, and a look at the ledger and the book."""
        report = self.growth.tick(study)
        report["reminders"] = self.remind()
        self.store.sweep()
        broken, problems = self.store.check_ledger(), check_book(self.book.export(self.site))
        report["wrong"] = [f"The ledger is broken at line {line}." for line in (broken,) if line] + [f"The prompt book does not hold together: {problem}." for problem in problems[:1]]
        self.store.meta("wrong", " ".join(report["wrong"]))
        return report

    def keep_copy(self, days=7):
        """One copy of the database for each of the last days, next to the data."""
        folder = self.config.data / "copies"
        folder.mkdir(mode=0o700, exist_ok=True)
        self.store.backup(folder / f"academy-{stamp()[:10]}.db")
        for old in sorted(folder.glob("academy-*.db"))[:-days]:
            old.unlink()

    def remind(self):
        """Queue one mail for each person with an open lesson that is due in a week, tomorrow or since yesterday."""
        today, sent = now().date(), 0
        days = {(today + datetime.timedelta(days=n)).isoformat(): n for n in (7, 1, -1)}
        rows = self.store.all(f"""SELECT a.teacher, a.due, a.reason, p.id AS person, p.email, c.kind, c.name AS agent, o.name AS org FROM assignments a
            JOIN chairs c ON c.id=a.chair JOIN orgs o ON o.id=a.org JOIN people p ON p.id=COALESCE(c.person, c.keeper)
            WHERE a.done IS NULL AND c.left IS NULL AND o.state='open' AND p.closed IS NULL AND a.due IN ({','.join('?' * len(days))}) ORDER BY a.due""", *days)
        people = {}
        for row in rows:
            people.setdefault((row["person"], row["email"]), []).append(row)
        for (person, address), tasks in people.items():
            if not self.store.allow(f"remind:{person}", 1, 20 * 3600):
                continue
            lines = []
            for row in tasks:
                teacher, left = self.company.teachers[row["teacher"]], days[row["due"]]
                when = {7: "due in a week", 1: "due tomorrow", -1: "due since yesterday"}[left]
                who = f"for {row['agent']}, the agent you keep, " if row["kind"] == "agent" else ""
                lines.append(f"{teacher['name']}: {teacher['title']} ({who}{when})\n{self.site}/faculty/{teacher['id']}")
            queue(self.store, address, "A teacher is waiting for you", "\n\n".join(["You have open lessons."] + lines + ["Each one takes a few minutes."]))
            sent += 1
        return sent
