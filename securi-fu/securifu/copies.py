"""Putting a copy of the database back.

A copy brings an earlier day back, and with it things that must not return: a key that was withdrawn since,
a colleague who was dismissed, an account that was deleted. So a draft is made from the copy and completed
from today's database. Only then it takes the place of the database, in one step.

- What is withdrawn, removed or closed today stays so.
- What changed through the house stays as it is today: addresses, roles, keepers, plans, sign-in services.
  The ledger knows these changes. A change that it does not know came from outside, so the copy counts.
- What we have signed since the copy stays: the editions of the teachers and the certificates.
- Everything else is as it was in the copy. What came later is gone, and the report says how much that is.
"""

import contextlib
import json
import os
import pathlib
import sqlite3
import tempfile

from . import audit, credentials
from .canon import digest
from .house import settle
from .promptbook import sound, write
from .store import Store, stamp

WHO = {"people": "id, NULL", "orgs": "id, id", "members": "person, org", "chairs": "id, org", "apikeys": "id, org", "credentials": "id, org"}  # Whom a line in the ledger is about.

# What the report calls it, what the ledger calls it, the table, its key and the columns that come from today. `t` is today and `c` is the copy.
AWAY = (
    ("account", "person.closed", "people", "id", "email, name, closed", "t.closed IS NOT NULL AND c.closed IS NULL"),
    ("organisation", "org.closed", "orgs", "id", "state, name, settings", "t.state='closed' AND c.state='open'"),
    ("member", "member.removed", "members", "org, person", "active, name, email, external", "t.active<>1 AND t.active<>c.active"),
    ("chair", "chair.left", "chairs", "id", "person, name, about, left", "t.left IS NOT NULL AND (c.left IS NULL OR c.person IS NOT t.person)"),
    ("key", "key.withdrawn", "apikeys", "token", "revoked", "t.revoked IS NOT NULL AND c.revoked IS NULL"),
    ("certificate", "credential.withdrawn", "credentials", "id", "revoked, reason, doc", "t.revoked IS NOT NULL AND c.revoked IS NULL"))
CHANGED = (
    ("address", "person.moved", "people", "id", "email"),
    ("wish for news", "person.told", "people", "id", "tell"),
    ("role", "member.role", "members", "org, person", "role"),
    ("keeper", "agent.keeper", "chairs", "id", "keeper"),
    ("build card", "agent.changed", "chairs", "id", "build, build_digest"),
    ("plan", "org.plan", "orgs", "id", "plan, chairs, staff, customer, subscription, paid_until"),
    ("kind of chair", "chair.changed", "chairs", "id", "staff"),
    ("sign-in service", "sso.changed", "orgs", "id", "settings"))
LATER = (  # What came after the copy and cannot be taken along.
    ("organisation", "orgs", "id", "t.state='open'", "FALSE"),
    ("account", "people", "id", "t.closed IS NULL", "FALSE"),
    ("member", "members", "org, person", "t.active=1", "c.active<>1"),
    ("agent", "chairs", "id", "t.kind='agent' AND t.left IS NULL", "FALSE"),
    ("key", "apikeys", "token", "t.revoked IS NULL", "FALSE"),
    ("certificate", "credentials", "id", "t.revoked IS NULL", "FALSE"))


def put_back(store, keys, site, source, folder, exactly=False):
    """Put a copy in the place of the database, while the house is open. With `exactly`, the copy is not completed, so what was withdrawn or removed since comes back.
    Returns what happened, as sentences. A ValueError means that nothing was changed."""
    with tempfile.TemporaryDirectory(dir=folder) as work, contextlib.closing(Store(pathlib.Path(work) / "draft.db")) as draft:
        draft.restore(source)
        audit.sign_again(draft, keys, site)  # The keys may have changed since the copy.
        wrong = audit.look(draft, keys, site)
        if wrong and not exactly:
            raise ValueError("\n".join([f"{source} does not fit its signatures, so it was not used. Take an earlier copy, or add --exactly to use this one as it is.", *wrong[:5]]))
        ends = draft.one("SELECT at FROM ledger ORDER BY seq DESC LIMIT 1")
        handle, before = tempfile.mkstemp(".db", f"before-{stamp()[:10]}-", folder)
        os.close(handle)
        try:
            with store.tx():  # Nobody writes until the draft is ready.
                store.backup(before)
                said = _complete(draft, store, before, keys, site, exactly)
            draft.db.backup(store.db)
        except BaseException as problem:
            os.unlink(before)
            if isinstance(problem, sqlite3.DatabaseError):
                raise ValueError(f"Nothing was changed, because today's database gave no good answer: {problem}.\nIf it is damaged, move {store.path} away and run the command again. "
                                 "Then nobody can tell what was withdrawn or removed since the copy, so do that once more by hand.") from None
            raise
    return ["The copy is in its place." + (f" The last line of its ledger is from {ends['at']}." if ends else ""), *said,
            f"The database from before is in {before}. It is deleted after 30 days."]


def _complete(draft, store, before, keys, site, exactly):
    """Take from today's database what the copy must not undo. Returns sentences."""
    db = draft.db
    db.execute("ATTACH DATABASE ? AS today", (before,))
    try:
        same = db.execute("SELECT COALESCE(MAX(t.seq),0) FROM today.ledger t JOIN main.ledger c ON c.seq=t.seq AND c.hash=t.hash").fetchone()[0]  # The last line that both have.
        broken = store.check_ledger(same)
        since = {tuple(row) for row in db.execute("SELECT action, subject, org FROM today.ledger WHERE seq>? AND (? IS NULL OR seq<?)", (same, broken, broken))}
        db.create_function("noted", 3, lambda *line: line in since)
        with draft.tx():
            db.execute("PRAGMA defer_foreign_keys=ON")  # Rows may come before the ones that they point to.
            draft.note(None, "the company", "copy.back", audit.heads(draft)["ledger"][1], before=audit.heads(store), exactly=exactly)
            _quiet(db)
            away, changed, signed, learned = {}, {}, {}, {}
            if not exactly:
                away = _again(draft)
                changed = {word: _take(draft, *rule, f"({_each('t', rule[-1])}) IS NOT ({_each('c', rule[-1])}) AND noted('{rule[0]}', {_each('t', WHO[rule[1]])})") for word, *rule in CHANGED}
                _bring(draft)
                signed = {"edition": _editions(draft, keys, site), "certificate": _certificates(draft, keys, site)}
                learned = {"training": _trainings(draft)}
                _decisions(draft)
            for place in ("today.credentials", "today.lost"):  # A place on the public list is given once. Certificates that the house does not know any more do not count.
                db.execute(f"INSERT OR IGNORE INTO main.lost SELECT slot FROM {place} WHERE slot NOT IN (SELECT slot FROM main.credentials)")
            draft.sweep()
        later = {word: db.execute(f"SELECT COUNT(*) FROM today.{table} t LEFT JOIN main.{table} c ON {_same(key)} WHERE {alive} AND (c.{key.split(', ')[0]} IS NULL OR {more})").fetchone()[0]
                 for word, table, key, alive, more in LATER}
        later["edition"] = max(0, audit.heads(store)["book"][0] - audit.heads(draft)["book"][0])
        paid = [row["subscription"] for row in db.execute("SELECT subscription FROM today.orgs WHERE paid_until>? AND subscription IS NOT NULL AND id NOT IN (SELECT id FROM main.orgs)", (stamp(),))]
    finally:
        db.execute("DETACH DATABASE today")
    out = [f"{text}: {_count(found)}." for text, found in (("What was taken away since stays away", away), ("What changed since stays as it is today", changed), ("What we signed since stays", signed), ("What somebody learned since stays", learned),
                                                         ("What came since is gone", later)) if any(found.values())]
    if exactly:
        out.append("What was withdrawn, removed or closed since the copy is back.")
    if broken:
        out.append(f"The ledger from before is broken at line {broken}, so changes after it were not taken along.")
    if paid:
        out.append(f"These customers still pay, and the copy does not know them: {', '.join(paid)}.")
    return out


def _same(key):
    return " AND ".join(f"t.{part}=c.{part}" for part in key.split(", "))


def _each(side, columns):
    return ", ".join(name if name == "NULL" else f"{side}.{name}" for name in columns.split(", "))


def _count(found):
    return ", ".join(f"{number} {word}{'' if number == 1 else 'es' if word.endswith('s') else 's'}" for word, number in found.items() if number)


def _take(draft, action, table, key, columns, when):
    """Take columns from today for every row that both have and that fits. The ledger notes each one again."""
    rows = draft.all(f"UPDATE main.{table} AS c SET {', '.join(f'{name}=t.{name}' for name in columns.split(', '))} FROM today.{table} AS t WHERE {_same(key)} AND {when} RETURNING {WHO[table]}")
    for who, org in rows:
        draft.note(org, "the company", action, who, again=True)
    return len(rows)


def _quiet(db):
    """A copy signs nobody in and sends no mail twice. Limits, and what an old exam needs to be dealt again, stay as they are."""
    db.execute("DELETE FROM main.sessions WHERE token NOT IN (SELECT token FROM today.sessions)")
    for table in ("logins", "challenges", "outbox", "hits"):
        db.execute(f"DELETE FROM main.{table}")
    db.execute("INSERT INTO main.outbox SELECT * FROM today.outbox WHERE sent IS NULL AND until IS NULL")
    db.execute("INSERT INTO main.hits SELECT * FROM today.hits")
    db.execute("INSERT OR REPLACE INTO main.meta SELECT * FROM today.meta WHERE key='last_tick'")
    for row in db.execute("SELECT key, value FROM today.meta WHERE key LIKE 'shared:%'").fetchall():
        if row["key"] == f"shared:{digest(json.loads(row['value']))}":
            db.execute("INSERT OR IGNORE INTO main.meta VALUES(?,?)", tuple(row))


def _again(draft):
    """Withdraw, remove and close once more what is withdrawn, removed or closed today."""
    db = draft.db
    db.execute("DELETE FROM main.members WHERE (org, person) IN (SELECT c.org, c.person FROM main.chairs c JOIN today.chairs t ON t.id=c.id WHERE c.person IS NOT NULL AND t.person IS NULL)")  # Forgotten.
    db.execute("DELETE FROM main.passkeys WHERE person IN (SELECT id FROM today.people) AND id NOT IN (SELECT id FROM today.passkeys)")
    db.execute("DELETE FROM main.identities WHERE person IN (SELECT id FROM today.people) AND (service, number) NOT IN (SELECT service, number FROM today.identities)")
    db.execute("UPDATE main.passkeys AS c SET count=t.count FROM today.passkeys t WHERE t.id=c.id AND t.count>c.count")
    found = {word: _take(draft, *rule) for word, *rule in AWAY}
    db.execute("UPDATE main.people SET email=NULL WHERE noted('person.moved', id, NULL)")  # Two people may have swapped addresses. No address is there twice in between.
    return found


def _bring(draft):
    """People who came after the copy, when an organisation cannot do without them: they are its only owners today, or they keep an agent."""
    for org, person in draft.all("""SELECT t.org, t.person FROM today.members t WHERE t.active=1 AND noted('member.added', t.person, t.org) AND t.org IN (SELECT id FROM main.orgs)
            AND NOT EXISTS (SELECT 1 FROM main.members c WHERE c.org=t.org AND c.person=t.person AND c.active=1)
            AND (t.person IN (SELECT keeper FROM main.chairs c WHERE c.org=t.org AND c.left IS NULL)
                 OR t.role='owner' AND NOT EXISTS (SELECT 1 FROM main.members c WHERE c.org=t.org AND c.role='owner' AND c.active=1))"""):
        draft.db.execute("INSERT OR IGNORE INTO main.people SELECT * FROM today.people WHERE id=?", (person,))
        for table in ("members", "chairs"):
            draft.db.execute(f"INSERT OR REPLACE INTO main.{table} SELECT * FROM today.{table} WHERE org=? AND person=?", (org, person))
        draft.note(org, "the company", "member.added", person, again=True)


def _editions(draft, keys, site):
    """The entries of the prompt book after the copy, as long as each one follows the one before it and carries our signatures. Returns how many."""
    (seq, last), did, count = audit.heads(draft)["book"], keys.did_document(site), 0
    for row in draft.all("SELECT * FROM today.book WHERE seq>? ORDER BY seq", seq):
        try:
            entry, doc = json.loads(row["entry"]), sound(row, did)
            if not doc or (entry["seq"], entry["prev"]) != (seq + count + 1, last):
                break
        except (ValueError, KeyError, TypeError, AttributeError):
            break
        write(draft.db, doc, entry, json.loads(row["signatures"]))
        last, count = digest(entry), count + 1
    return count


def _certificates(draft, keys, site):
    """The certificates after the copy, each with the exam behind it, when the signature fits and the copy knows the holder and the lesson. Returns how many."""
    db, did, count = draft.db, keys.did_document(site), 0
    db.execute("INSERT OR REPLACE INTO main.plays SELECT t.* FROM today.plays t JOIN main.plays c ON c.id=t.id WHERE t.finished IS NOT NULL AND c.finished IS NULL")  # Nobody goes on with an exam that is over.
    for row in draft.all("""SELECT * FROM today.credentials t WHERE t.revoked IS NULL AND t.id NOT IN (SELECT id FROM main.credentials)
            AND EXISTS (SELECT 1 FROM main.chairs c WHERE c.id=t.chair AND c.org=t.org) ORDER BY t.issued"""):
        play = draft.one("SELECT * FROM today.plays p WHERE id=? AND EXISTS (SELECT 1 FROM main.book b WHERE b.teacher=p.teacher AND b.edition=p.edition AND b.content=p.content)", row["play"])
        try:
            doc = json.loads(row["doc"])
            if credentials.verify(doc, did) or not credentials.fits(doc, site, row, play):
                continue
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        for table, number in (("plays", row["play"]), ("credentials", row["id"])):
            db.execute(f"INSERT OR REPLACE INTO main.{table} SELECT * FROM today.{table} WHERE id=?", (number,))
        draft.note(row["org"], "the house", "credential.issued", row["id"], teacher=row["teacher"], chair=row["chair"], until=row["until"], again=True)
        settle(db, play["chair"], play["teacher"], "exam", play["id"])
        count += 1
    return count


def _trainings(draft):
    """The trainings that were finished after the copy, when the ledger names them and the copy knows the chair. Returns how many."""
    count = 0
    for row in draft.all("""SELECT * FROM today.trainings t WHERE t.done IS NOT NULL AND noted('training.done', t.id, t.org)
            AND EXISTS (SELECT 1 FROM main.chairs c WHERE c.id=t.chair AND c.org=t.org) ORDER BY t.done"""):
        draft.db.execute("INSERT OR REPLACE INTO main.trainings SELECT * FROM today.trainings WHERE id=?", (row["id"],))
        draft.note(row["org"], row["chair"], "training.done", row["id"], teacher=row["teacher"], edition=row["edition"], way=row["way"], again=True)
        settle(draft.db, row["chair"], row["teacher"], "training")
        count += 1
    return count


def _decisions(draft):
    """What people decided about the teachers: less freedom stays less, and a proposal that is not waiting any more does not wait again."""
    for row in draft.all("SELECT * FROM today.trust t WHERE t.level < COALESCE((SELECT level FROM main.trust c WHERE c.teacher=t.teacher), 1)"):
        draft.db.execute("INSERT OR REPLACE INTO main.trust VALUES(?,?,?,?)", tuple(row))
        draft.note(None, "the company", "teacher.level", row["teacher"], level=row["level"], again=True)
    draft.db.execute("""UPDATE main.proposals AS c SET state=t.state, decided=t.decided, decided_by=t.decided_by, reason=t.reason FROM today.proposals t WHERE t.id=c.id AND c.state='waiting'
        AND (t.state IN ('rejected','stale') OR t.state='published' AND (SELECT MAX(seq) FROM main.book)>=(SELECT MAX(seq) FROM today.book))""")
