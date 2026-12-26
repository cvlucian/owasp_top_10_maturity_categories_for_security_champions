"""Does everything still fit together?

Whoever reaches the file of the database can change it. The signing keys are in another file. So the
records are compared with each other and with their signatures: once a day, before keys sign anything
again, and after a copy was put back. What does not fit is never signed again.
"""

import json
import re

from . import credentials
from .canon import b64u, digest, jcs, unb64u
from .keys import Keys, verify, verify_book_entry
from .promptbook import check_book, words
from .store import ZERO, stamp


def heads(store):
    """Number and hash of the last line of the ledger and of the last entry of the prompt book. They stand for everything before them."""
    return {name: list(store.one(f"SELECT seq, hash FROM {name} ORDER BY seq DESC LIMIT 1") or (0, ZERO)) for name in ("ledger", "book")}


def _number(name):
    """The number of a key, from its name. Something that is no name of a key gets a number that no key has."""
    tail = str(name).rsplit("-", 1)[-1]
    return int(tail) if tail.isascii() and tail.isdigit() else 10 ** 9


def look(store, keys, site, moving=False):
    """Returns what does not fit, as plain sentences. `moving` is for a change of keys: then a former key counts for everything that it signed in its time."""
    with store.still():
        return _look(store, keys, site, moving)


def _look(store, keys, site, moving):
    did, past = keys.did_document(site, moving), {item["number"]: item for item in keys.past if moving}
    lost = max((number for number, item in past.items() if not item["keys"]), default=0)  # Nobody can check what lost keys signed. A person said yes to that.

    def signed(entry, signatures, known):
        return verify_book_entry(entry, signatures, known) or bool(signatures) and all(_number(item["key"]) <= lost for item in signatures)

    def late(name, kind, seq):
        """Whether something carries a stolen key and came after the day on which that key was replaced."""
        item = past.get(_number(name))
        return bool(item and item["stolen"] and seq > item[kind][0])

    broken = store.check_ledger()
    bad = [f"The ledger is broken at line {broken}."] if broken else []
    for number, item in past.items():
        for kind, name in (("ledger", "ledger"), ("book", "prompt book")):
            row = store.one(f"SELECT hash FROM {kind} WHERE seq=?", item[kind][0])
            if row and row["hash"] != item[kind][1]:
                bad.append(f"The {name} is not the one that the keys number {number} left behind.")
    try:
        rows = [{"entry": json.loads(row["entry"]), "signatures": json.loads(row["signatures"]), "hash": row["hash"], "state": row["state"]} for row in store.db.execute("SELECT * FROM book ORDER BY seq")]
        bad += [f"The prompt book does not hold together: {text}." for text in check_book({"entries": rows}, did, signed)]
        bad += [f"Entry {row['entry']['seq']} of the prompt book carries a stolen key." for row in rows if any(late(item["key"], "book", row["entry"]["seq"]) for item in row["signatures"])]
        for item, row in zip(rows, store.db.execute("SELECT teacher, edition, content, doc FROM book ORDER BY seq")):
            entry, doc = item["entry"], json.loads(row["doc"])
            if (digest(doc), digest(words(doc)), row["content"], row["teacher"], row["edition"]) != (entry["content"], entry["words"], entry["content"], entry["teacher"], entry["edition"]):
                bad.append(f"The text of {row['teacher']}, edition {row['edition']}, is not the one that was signed.")
    except (ValueError, KeyError, TypeError, AttributeError):  # Our own entries can always be read.
        bad.append("The prompt book cannot be read.")
    issued = {row["subject"]: (row["seq"], row["org"], json.loads(row["data"])) for row in store.db.execute("SELECT * FROM ledger WHERE action='credential.issued'")} if not broken else {}
    gone = {row["subject"] for row in store.db.execute("SELECT subject FROM ledger WHERE action='credential.withdrawn'")}
    for row in store.db.execute("SELECT * FROM credentials"):
        seq, org, said = issued.pop(row["id"], (0, None, {}))
        if row["revoked"]:  # It does not count, whatever it says.
            continue
        try:
            doc = json.loads(row["doc"])
            if broken:
                why = ""  # Without a whole ledger, a comparison says nothing.
            elif not seq:
                why = "has no line in the ledger"
            elif (org, said["chair"], said["teacher"], said["until"]) != (row["org"], row["chair"], row["teacher"], row["until"]):
                why = "belongs to somebody else in the ledger"
            elif row["id"] in gone:
                why = "was withdrawn, and the table says that it counts"
            elif not doc.get("proof"):
                why = "has no signature"
            elif _number(doc["proof"]["verificationMethod"]) > lost and credentials.verify(doc, did):
                why = "is not signed by us, or it was changed"
            elif late(doc["proof"]["verificationMethod"], "ledger", seq):
                why = "carries a stolen key and is younger than the change of that key"
            else:
                why = "" if credentials.fits(doc, site, row, store.one("SELECT * FROM plays WHERE id=?", row["play"])) else "says something else than the table or the exam"
        except (ValueError, KeyError, TypeError, AttributeError):
            why = "cannot be read"
        if why:
            bad.append(f"The certificate {row['id']} {why}.")
    if issued:
        bad.append(f"Certificates that are in the ledger and not in the table: {len(issued)}. The first one is {next(iter(issued))}.")
    return bad + _look_at_seal(store, did, lost)


# ---- the seal of the day

def seal(store, keys):
    """Sign how far both lists went. The next round looks whether everything up to here is still the same."""
    doc = {"at": stamp(), **heads(store)}
    store.meta("seal", json.dumps({"seal": doc, "key": keys.badge_id, "value": b64u(keys.badge.sign(jcs(doc)))}))


def _look_at_seal(store, did, lost):
    text = store.meta("seal")
    if not text:
        return ["The seal of the last round is missing."] if store.meta("wrong") == "" else []  # Empty after a good round, and unknown before the first one.
    try:
        item = json.loads(text)
        doc, key = item["seal"], next((method["publicKeyMultibase"] for method in did["verificationMethod"] if method["id"] == item["key"]), None)
        if _number(item["key"]) > lost and not (key and verify(key, unb64u(item["value"]), jcs(doc))):
            return ["The seal of the last round is not signed by us."]
        out = []
        for kind, name in (("ledger", "ledger"), ("book", "prompt book")):
            row = store.one(f"SELECT hash FROM {kind} WHERE seq=?", doc[kind][0])
            if doc[kind][0] and (not row or row["hash"] != doc[kind][1]):
                out.append(f"The {name} is not the one that was sealed on {doc['at'][:10]}.")
        return out
    except (ValueError, KeyError, TypeError, AttributeError):
        return ["The seal of the last round cannot be read."]


# ---- a change of keys

def _signer(store):
    """Whose keys signed the last entry of the book: the name of the house and the number of the keys. The number is 0 when the book is empty."""
    last = store.one("SELECT signatures FROM book ORDER BY seq DESC LIMIT 1")
    name = json.loads(last["signatures"])[0]["key"] if last else "#0"
    return name.partition("#")[0], _number(name)


def _signed_now(store, keys, site):
    """Whether the last entry of the book carries the signatures of today's keys."""
    last = store.one("SELECT entry, signatures FROM book ORDER BY seq DESC LIMIT 1")
    return not last or verify_book_entry(json.loads(last["entry"]), json.loads(last["signatures"]), keys.did_document(site))


def sign_again(store, keys, site):
    """After a change of keys, everything gets a new signature, but only when the old ones fit. Several processes may start at once. The first one does it."""
    if _signed_now(store, keys, site) and store.meta("keys") == str(keys.number):
        return
    with store.tx() as db:
        if not _signed_now(store, keys, site):
            house, number = _signer(store)
            if house != keys.did:
                address = re.sub(r"[^A-Za-z0-9.:-]", "", house.removeprefix("did:web:").replace("%3A", ":"))
                raise SystemExit(f"These data belong to the house at {address}. The address is part of every certificate, so they cannot move to {site}. "
                                 "Set SECURIFU_SITE back, or give the new house a folder of its own with SECURIFU_DATA.")
            if number >= keys.number:
                raise SystemExit(f"The keys in keys.json, number {keys.number}, did not sign this database. It carries signatures of the keys number {number}. Put the right file back. "
                                 "If it is lost for good, move this one away and run: securifu keys change --stolen")
            problems = look(store, keys, site, moving=True)
            if problems:
                raise SystemExit("\n".join(["The keys were changed, but the database does not fit its old signatures. Nothing was signed again.", *problems[:5]]))
            for row in db.execute("SELECT seq, entry FROM book").fetchall():
                db.execute("UPDATE book SET signatures=? WHERE seq=?", (json.dumps(keys.sign_book(json.loads(row["entry"]))), row["seq"]))
            listed = {f"{keys.did}#{name}" for name in keys.multikeys()}
            for row in db.execute("SELECT id FROM credentials WHERE revoked IS NULL").fetchall():
                doc = json.loads(db.execute("SELECT doc FROM credentials WHERE id=?", (row["id"],)).fetchone()["doc"])
                if doc.get("proof") and doc["proof"]["verificationMethod"] not in listed:
                    db.execute("UPDATE credentials SET doc=? WHERE id=?", (json.dumps(credentials.sign_again(doc, keys), ensure_ascii=False), row["id"]))
            store.note(None, "the company", "keys.changed", f"badge-{keys.number}")
            if store.meta("seal"):
                seal(store, keys)
        store.meta("keys", str(keys.number))  # From now on, every process that still has older keys loads the new ones.


def change_keys(store, folder, did, site, stolen=False):
    """New signing keys, and everything signed again with them, in one step. Nobody else can write meanwhile. Returns the new keys."""
    with store.tx():
        lost = 0 if (folder / "keys.json").exists() else _signer(store)[1]
        if lost and not stolen:
            raise SystemExit(f"There are no signing keys in {folder}. If their file is lost for good, add --stolen.")
        if not lost:
            keys = Keys.load(folder, did)
            sign_again(store, keys, site)
            problems = look(store, keys, site)
            if problems:
                raise SystemExit("\n".join(["Something does not fit, so nothing was changed. New keys would only sign it as well.", *problems[:5]]))
        keys = Keys.prepare(folder, did, heads(store), stolen, lost)
        sign_again(store, keys, site)
        Keys.adopt(folder)  # The last step. If the database cannot be written now, the next start signs again.
    return keys
