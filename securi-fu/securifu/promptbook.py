"""The prompt book: a public, signed list of every edition of every teacher.

Each entry names the content by digest, points to the entry before it and is signed twice. Anyone can
download the list, check the chain and compare a teacher with the edition that was announced.
"""

import json
import sys
import threading

from .canon import digest, loads
from .keys import verify_book_entry
from .store import ZERO, stamp

QUIET = ("news", "missed", "review")  # Kinds of editions that never touch the lesson. Anyone can check that in the book.
SIZE = 80_000_000


def words(doc):
    """The lesson itself: everything that a teacher has in every house. Headlines, figures and numbers of editions are not part of it."""
    return {key: value for key, value in doc.items() if key not in ("news", "missed", "edition")}


def sound(row, did_document):
    """The text of an edition, but only when it is the one that we signed."""
    if not row:
        return None
    doc, entry = json.loads(row["doc"]), json.loads(row["entry"])
    same = (digest(doc), doc["id"], doc["edition"]["number"]) == (entry["content"], entry["teacher"], entry["edition"]) == (row["content"], row["teacher"], row["edition"])
    return doc if same and verify_book_entry(entry, json.loads(row["signatures"]), did_document) else None


def write(db, doc, entry, signatures):
    """Put one signed entry at the end of the book. The edition before it is past, and what the entry withdraws is withdrawn."""
    db.execute("UPDATE book SET state='past' WHERE teacher=? AND state='live'", (doc["id"],))
    if entry["withdraws"] is not None:
        db.execute("UPDATE book SET state='withdrawn' WHERE teacher=? AND edition>=?", (doc["id"], entry["withdraws"]))
    db.execute("INSERT INTO book VALUES(?,?,?,?,?,?,?,?,'live')",
               (entry["seq"], doc["id"], entry["edition"], entry["content"], json.dumps(entry, ensure_ascii=False), json.dumps(signatures), digest(entry), json.dumps(doc, ensure_ascii=False)))


class PromptBook:
    def __init__(self, store, keys, company):
        self.store, self.keys, self.company = store, keys, company
        self.drafts = {}  # teacher → what is still wrong with its file
        self.seated, self._held, self._lock = None, {}, threading.Lock()  # number and hash of the last entry that this process knows, and the digests of the lessons in the chairs
        self._open()
        self.refresh()

    def _open(self):
        """The files open an empty book. A file with problems stays outside. A teacher who comes later waits for a person, like every other change."""
        with self.store.tx() as db:
            known = {row["teacher"] for row in db.execute("SELECT DISTINCT teacher FROM book")}
            others = {name: (doc, self.company.problems(doc)) for name, doc in self.company.first.items() if name not in known}
            self.drafts = {name: problems for name, (_, problems) in others.items() if problems}
            for doc, problems in others.values() if not known else ():
                if not problems:
                    self._add(doc, "first", doc["edition"]["note"], "the company")

    def head(self):
        """Number and hash of the last entry: a short name for the state of the whole faculty."""
        return tuple(self.store.one("SELECT seq, hash FROM book ORDER BY seq DESC LIMIT 1") or (0, ZERO))

    def refresh(self):
        """Seat the live editions. It runs before every request, because another process may have published."""
        self.keys.renew(self.store)
        last = self.head()  # Every change of the book adds an entry, a withdrawal too.
        if self.seated != last:
            with self._lock:
                self.company.seat([doc for doc in map(self._live, [row["teacher"] for row in self.store.all("SELECT DISTINCT teacher FROM book")]) if doc])
                self.seated = last

    def _live(self, teacher):
        """The newest edition that counts. If its text is not the one that we signed, the edition before it stays in the chair."""
        for row in self.store.all("SELECT edition, content FROM book WHERE teacher=? AND state<>'withdrawn' ORDER BY edition DESC", teacher):
            if self._held.get(teacher) == row["content"]:
                return self.company.teachers[teacher]
            doc = self.edition(teacher, row["edition"])[0]
            if doc:
                self._held[teacher] = row["content"]
                return doc
            print(f"Edition {row['edition']} of {teacher} is not the one that we signed. Nobody gets it.", file=sys.stderr, flush=True)
        return None

    def _sound(self, row):
        return sound(row, self.keys.did_document(""))

    def publish(self, *entry, **more):
        """Add an edition and seat it."""
        entry = self._add(*entry, **more)
        self.refresh()
        return entry

    def _add(self, doc, kind, note, by, withdraws=None):
        """`withdraws` names an earlier edition that must not be used any more, together with everything after it."""
        with self.store.tx() as db:
            self.keys.renew(self.store)
            last = db.execute("SELECT seq, hash FROM book ORDER BY seq DESC LIMIT 1").fetchone()
            before = db.execute("SELECT content FROM book WHERE teacher=? AND state='live'", (doc["id"],)).fetchone()
            entry = {
                "v": 1, "seq": last["seq"] + 1 if last else 1, "at": stamp(), "teacher": doc["id"], "edition": doc["edition"]["number"],
                "content": digest(doc), "words": digest(words(doc)), "replaces": before["content"] if before else None, "withdraws": withdraws,
                "kind": kind, "note": note, "by": by, "prev": last["hash"] if last else ZERO,
            }
            write(db, doc, entry, self.keys.sign_book(entry))
        return entry

    def first(self, teacher):
        """The edition that opened this chair here."""
        return self._sound(self.store.one("SELECT * FROM book WHERE teacher=? ORDER BY edition LIMIT 1", teacher))

    def before(self, teacher, number):
        """The newest edition before this one that somebody replaced and nobody withdrew."""
        return next(filter(None, map(self._sound, self.store.all("SELECT * FROM book WHERE teacher=? AND state='past' AND edition<? ORDER BY edition DESC", teacher, number))), None)

    def next_number(self, teacher):
        return self.store.one("SELECT COALESCE(MAX(edition),0)+1 AS n FROM book WHERE teacher=?", teacher)["n"]

    def editions(self, teacher):
        rows = self.store.all("SELECT entry, state, content FROM book WHERE teacher=? ORDER BY edition DESC", teacher)
        return [{**json.loads(row["entry"]), "state": row["state"]} for row in rows]

    def edition(self, teacher, number):
        """The text of an edition and its state. Without a text, the one on file is not the one that we signed. Without a state, there is no such edition."""
        row = self.store.one("SELECT * FROM book WHERE teacher=? AND edition=?", teacher, number)
        return self._sound(row), row["state"] if row else None

    def same_words(self, teacher, number):
        """Whether an edition had the same lesson as the live one, apart from headlines and figures."""
        found = {json.loads(row["entry"])["words"] for row in self.store.all("SELECT entry FROM book WHERE teacher=? AND (edition=? OR state='live')", teacher, number)}
        return len(found) == 1

    def last_note(self, teacher):
        """What the last edition with new words was about."""
        rows = self.store.all("SELECT entry FROM book WHERE teacher=? AND state<>'withdrawn' ORDER BY edition DESC", teacher)
        return next(entry["note"] for entry in (json.loads(row["entry"]) for row in rows) if entry["kind"] not in QUIET)

    def by_content(self, content):
        return self._sound(self.store.one("SELECT * FROM book WHERE content=?", content))

    def after(self, seq, site, most=250):
        """A page of the book: the entries after a number. Reading on from the last one leads to the end."""
        rows = self.store.all("SELECT entry, signatures, hash, state FROM book WHERE seq>? ORDER BY seq LIMIT ?", seq, most)
        last = self.head()
        return {"keys": self.keys.did_document(site), "last": {"seq": last[0], "hash": last[1]},
                "entries": [{"entry": json.loads(r["entry"]), "signatures": json.loads(r["signatures"]), "hash": r["hash"], "state": r["state"]} for r in rows]}

    def export(self, site):
        rows = self.store.all("SELECT entry, signatures, hash, state FROM book ORDER BY seq")
        return {"about": "Every edition of every teacher at Securi Fu. Each entry is signed with Ed25519 and ML-DSA-65.",
                "keys": self.keys.did_document(site),
                "entries": [{"entry": json.loads(r["entry"]), "signatures": json.loads(r["signatures"]), "hash": r["hash"], "state": r["state"]} for r in rows]}


def check_book(book, did_document=None, signed=verify_book_entry, known=0):
    """Check a downloaded prompt book. Returns a list of problems, empty when all is well. The first `known` entries were checked before, and their state may be an old one."""
    if isinstance(book, (bytes, str)):
        book = loads(book, SIZE)
    did_document = did_document or book["keys"]
    bad, prev, live, lesson, states = [], ZERO, {}, {}, {}
    for index, item in enumerate(book["entries"], 1):
        entry, teacher = item["entry"], item["entry"]["teacher"]
        if entry["seq"] != index or entry["prev"] != prev:
            bad.append(f"entry {index} does not follow the one before it")
        if index > known and digest(entry) != item["hash"]:
            bad.append(f"entry {index} has a wrong hash")
        if index > known and not signed(entry, item["signatures"], did_document):
            bad.append(f"entry {index} does not have two good signatures")
        if entry["replaces"] != live.get(teacher):
            bad.append(f"entry {index} replaces an edition that was not live")
        if entry["kind"] in QUIET and entry["words"] != lesson.get(teacher):
            bad.append(f"entry {index} says that it leaves the lesson alone, and it does not")
        own = states.setdefault(teacher, {})
        for number, (_, state) in own.items():
            own[number] = own[number][0], "withdrawn" if entry["withdraws"] is not None and number >= entry["withdraws"] else "past" if state == "live" else state
        own[entry["edition"]] = index, "live"
        prev, live[teacher], lesson[teacher] = item["hash"], entry["content"], entry["words"]
    truth = {index: state for own in states.values() for index, state in own.values()}
    bad += [f"entry {index} is not {item['state']} but {truth.get(index)}" for index, item in enumerate(book["entries"], 1) if index > known and item["state"] != truth.get(index)]
    return bad
