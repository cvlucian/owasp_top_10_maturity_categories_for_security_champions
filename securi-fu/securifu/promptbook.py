"""The prompt book: a public, signed list of every edition of every teacher.

Each entry names the content by digest, points to the entry before it and is signed twice. Anyone can
download the list, check the chain and compare a teacher with the edition that was announced.
"""

import json

from .canon import digest, loads
from .company import check_teacher
from .keys import verify_book_entry
from .store import ZERO, stamp


class PromptBook:
    def __init__(self, store, keys, company):
        self.store, self.keys, self.company = store, keys, company
        self.drafts = {}  # teacher → what is still wrong with its file
        self._open_files()
        self.refresh()

    def _open_files(self):
        """Publish what is new in the files: teachers that are not in the book yet, and editions with a higher number. A file with problems stays outside."""
        with self.store.tx() as db:
            known = {row["teacher"]: row["last"] for row in db.execute("SELECT teacher, MAX(edition) AS last FROM book GROUP BY teacher")}
            for name, doc in self.company.first.items():
                last = known.get(name, 0)
                if last and doc.get("edition", {}).get("number", 0) <= last:
                    continue
                self.drafts[name] = check_teacher(doc, self.company.sources, self.company.hosts())
                if not self.drafts[name]:
                    del self.drafts[name]
                    self.publish(doc, "file" if last else "first", doc["edition"]["note"], "the company")
                elif not last:
                    self.company.teachers.pop(name)

    def unpublished(self):
        """Teachers whose file holds words that are in no edition of the book, with the number that would publish them."""
        return {name: self.next_number(name) for name, doc in self.company.first.items()
                if name not in self.drafts and not self.store.one("SELECT 1 FROM book WHERE content=?", digest(doc))}

    def refresh(self):
        """Seat the live editions. Cheap enough to call before a request when another process may have published."""
        mark = self.store.one("SELECT COUNT(*) AS n, SUM(state='withdrawn') AS w, SUM(state='live') AS l FROM book")
        if getattr(self, "_mark", None) == tuple(mark):
            return
        for row in self.store.all("SELECT doc FROM book WHERE state='live'"):
            self.company.put(json.loads(row["doc"]))
        self._mark = tuple(mark)

    def publish(self, doc, kind, note, by, withdraws=None):
        """Add an edition. `withdraws` marks an earlier edition that must no longer be used."""
        with self.store.tx() as db:
            last = db.execute("SELECT seq, hash FROM book ORDER BY seq DESC LIMIT 1").fetchone()
            before = db.execute("SELECT content, edition FROM book WHERE teacher=? AND state='live'", (doc["id"],)).fetchone()
            entry = {
                "v": 1, "seq": last["seq"] + 1 if last else 1, "at": stamp(), "teacher": doc["id"], "edition": doc["edition"]["number"],
                "content": digest(doc), "replaces": before["content"] if before else None, "withdraws": withdraws, "kind": kind, "note": note, "by": by,
                "prev": last["hash"] if last else ZERO,
            }
            signatures = self.keys.sign_book(entry)
            db.execute("UPDATE book SET state='past' WHERE teacher=? AND state='live'", (doc["id"],))
            if withdraws is not None:
                db.execute("UPDATE book SET state='withdrawn' WHERE teacher=? AND edition=?", (doc["id"], withdraws))
            db.execute("INSERT INTO book VALUES(?,?,?,?,?,?,?,?,'live')",
                       (entry["seq"], doc["id"], entry["edition"], entry["content"], json.dumps(entry, ensure_ascii=False), json.dumps(signatures),
                        digest(entry), json.dumps(doc, ensure_ascii=False)))
        self.company.put(doc)
        return entry

    def next_number(self, teacher):
        return self.store.one("SELECT COALESCE(MAX(edition),0)+1 AS n FROM book WHERE teacher=?", teacher)["n"]

    def editions(self, teacher):
        rows = self.store.all("SELECT entry, state, content FROM book WHERE teacher=? ORDER BY edition DESC", teacher)
        return [{**json.loads(row["entry"]), "state": row["state"]} for row in rows]

    def edition(self, teacher, number):
        row = self.store.one("SELECT doc, state FROM book WHERE teacher=? AND edition=?", teacher, number)
        return (json.loads(row["doc"]), row["state"]) if row else (None, None)

    def by_content(self, content):
        row = self.store.one("SELECT doc FROM book WHERE content=?", content)
        return json.loads(row["doc"]) if row else None

    def export(self, site):
        rows = self.store.all("SELECT entry, signatures, hash, state FROM book ORDER BY seq")
        return {"about": "Every edition of every teacher at Securi Fu. Each entry is signed with Ed25519 and ML-DSA-65.",
                "keys": self.keys.did_document(site),
                "entries": [{"entry": json.loads(r["entry"]), "signatures": json.loads(r["signatures"]), "hash": r["hash"], "state": r["state"]} for r in rows]}


def check_book(book, did_document=None):
    """Check a downloaded prompt book. Returns a list of problems, empty when all is well."""
    if isinstance(book, (bytes, str)):
        book = loads(book, 80_000_000)
    did_document = did_document or book["keys"]
    bad, prev, latest = [], ZERO, {}
    for index, item in enumerate(book["entries"], 1):
        entry = item["entry"]
        if entry["seq"] != index or entry["prev"] != prev:
            bad.append(f"entry {index} does not follow the one before it")
        if digest(entry) != item["hash"]:
            bad.append(f"entry {index} has a wrong hash")
        if not verify_book_entry(entry, item["signatures"], did_document):
            bad.append(f"entry {index} does not have two good signatures")
        if entry["replaces"] != latest.get(entry["teacher"]):
            bad.append(f"entry {index} replaces an edition that was not live")
        prev, latest[entry["teacher"]] = item["hash"], entry["content"]
    return bad
