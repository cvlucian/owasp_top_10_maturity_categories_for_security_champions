"""A running copy of the house in another place, for a machine that loses its disk when it stops.

Every few seconds the database is copied as a whole and cut into blocks. Only blocks that are not out there yet
are sent. Then one short list takes the place of the last one. It names the blocks and holds the signing keys.
So whoever comes back finds one moment and never a mixture, and a break in the middle does no harm.

Everything is encrypted before it leaves, and the other place never sees the key. It keeps things by name (PUT, GET, DELETE)
and lists the names. One more thing it has to do: with If-Match it takes a new list only from the house that
wrote the last one. A house that was replaced by another one notices that and closes.
"""

import concurrent.futures
import contextlib
import hashlib
import hmac
import json
import os
import pathlib
import sqlite3
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .store import new_id, stamp

BLOCK, HANDS, DAYS = 1 << 18, 8, 7  # bytes, requests at the same time, and the days that have a copy of their own


class Overtaken(Exception):
    """Another house has written the list since."""


class Place:
    """The other place, over HTTP."""

    def __init__(self, address):
        self.address, self.line = address.rstrip("/"), urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __call__(self, method, name, body=None, tag=None):
        """Returns the content and its tag, or None when there is nothing with this name. With a tag, the content is replaced only if it still has that one. An empty tag means that there is none yet."""
        headers = {} if tag is None else {"If-Match": tag} if tag else {"If-None-Match": "*"}
        try:
            with self.line.open(urllib.request.Request(f"{self.address}/{name}", body, headers, method=method), timeout=30) as answer:
                return answer.read(), answer.headers.get("ETag", "")
        except urllib.error.HTTPError as problem:
            if problem.code == 404:
                return None, ""
            if problem.code == 412:
                raise Overtaken from None
            raise


class Vault:
    def __init__(self, place, key):
        if len(key) < 32:
            raise SystemExit("SECURIFU_VAULT_KEY needs 32 characters or more. Make one with: openssl rand -hex 32")
        seed = hashlib.sha256(key.encode()).digest()
        self.place, self.cipher, self.secret = place, AESGCM(hmac.digest(seed, b"content", "sha256")), hmac.digest(seed, b"names", "sha256")
        self.out, self.tag, self.last, self.day = set(), "", None, None  # Blocks that are out there, the tag and the id of the last list, and the day of the last daily copy.

    def _name(self, raw):
        """A name that says nothing about the content to anybody without the key."""
        return "blocks/" + hmac.new(self.secret, raw, "sha256").hexdigest()

    def _lock(self, name, raw):
        nonce = os.urandom(12)
        return nonce + self.cipher.encrypt(nonce, zlib.compress(raw, 1), name.encode())

    def _unlock(self, name, raw):
        try:
            return zlib.decompress(self.cipher.decrypt(raw[:12], raw[12:], name.encode()))
        except InvalidTag:
            raise SystemExit("The running copy does not open. It was locked with another key, or somebody has changed it.") from None

    def _names(self, begin):
        """All names that begin like this, page by page."""
        after = ""
        while after is not None:
            page = json.loads(self.place("GET", "?" + urllib.parse.urlencode({"list": begin, "after": after}))[0])
            yield from page["names"]
            after = page["next"]

    # ---- out

    def save(self, store, keys):
        """Send what is new since the last time. Returns how many blocks went out, or None when the keys are just being changed and it has to wait."""
        folder, sent, names = pathlib.Path(store.path).parent, 0, []
        with tempfile.TemporaryDirectory(dir=folder) as work, concurrent.futures.ThreadPoolExecutor(HANDS) as hands:
            copy, at = pathlib.Path(work) / "copy.db", stamp()
            store.backup(copy)
            text = pathlib.Path(keys).read_text()
            with contextlib.closing(sqlite3.connect(copy)) as db:
                number = db.execute("SELECT value FROM meta WHERE key='keys'").fetchone()
            if number and number[0] != str(json.loads(text)["number"]):
                return None
            with open(copy, "rb") as file:
                while batch := [raw for raw in (file.read(BLOCK) for _ in range(4 * HANDS)) if raw]:
                    named = [(self._name(raw), raw) for raw in batch]
                    fresh = {name: raw for name, raw in named if name not in self.out}
                    list(hands.map(lambda item: self.place("PUT", item[0], self._lock(*item)), fresh.items()))
                    self.out.update(fresh)
                    names += [name for name, _ in named]
                    sent += len(fresh)
            size = copy.stat().st_size
        this = new_id("co")
        (folder / "vault.json").write_text(json.dumps([self.last, this]))  # Whichever of the two is out there: the one in this folder is newer.
        doc = json.dumps({"form": 1, "id": this, "at": at, "size": size, "blocks": names, "keys": text}).encode()
        _, self.tag = self.place("PUT", "last", self._lock("last", doc), self.tag)
        self.last = this
        if at[:10] != self.day:
            self.place("PUT", f"days/{at[:10]}", self._lock(f"days/{at[:10]}", doc))
            self._tidy()
            self.day = at[:10]
        return sent

    def _tidy(self):
        """Delete the copies that are older than a week, and every block that no list names any more."""
        days = sorted(self._names("days/"))
        for name in days[:-DAYS]:
            self.place("DELETE", name)
        keep = {block for name in ["last", *days[-DAYS:]] for block in json.loads(self._unlock(name, self.place("GET", name)[0]))["blocks"]}
        for name in list(self._names("blocks/")):
            if name not in keep:
                self.place("DELETE", name)
                self.out.discard(name)

    # ---- back

    def days(self):
        return sorted(name.partition("/")[2] for name in self._names("days/"))

    def fetch(self, target, day=None):
        """Write the database of the last copy, or of one day, into a file. Returns the list that describes it, or None when there is none."""
        name = f"days/{day}" if day else "last"
        raw, tag = self.place("GET", name)
        if raw is None:
            return None
        doc = json.loads(self._unlock(name, raw))
        with concurrent.futures.ThreadPoolExecutor(HANDS) as hands, open(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as file:
            for start in range(0, len(doc["blocks"]), 4 * HANDS):
                batch = doc["blocks"][start:start + 4 * HANDS]
                for block, (content, _) in zip(batch, hands.map(lambda block: self.place("GET", block), batch), strict=True):
                    if content is None:
                        raise SystemExit("A part of the running copy is missing. Take the copy of a day instead: securifu vault days")
                    file.write(self._unlock(block, content))
            file.flush()
            os.fsync(file.fileno())
        if not day:
            self.out, self.tag, self.last = set(doc["blocks"]), tag, doc["id"]
        return doc

    def back(self, folder):
        """Bring the house back into its folder. Returns when the copy was made, "" when the folder is newer than the copy, or None when there is no copy."""
        folder.mkdir(0o700, parents=True, exist_ok=True)
        database, keys, mark = folder / "academy.db", folder / "keys" / "keys.json", folder / "vault.json"
        with tempfile.TemporaryDirectory(dir=folder) as work:
            doc = self.fetch(pathlib.Path(work) / "academy.db")
            if doc is None:
                return None
            if database.exists():
                if mark.exists() and doc["id"] in json.loads(mark.read_text()):
                    return ""
                raise SystemExit(f"{folder} holds a database that is not the one of the running copy. Nothing is started, so that nothing is lost.\nTo go on with the running copy, move {database} and {keys.parent} away.")
            keys.parent.mkdir(0o700, exist_ok=True)
            with open(os.open(keys, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
                file.write(doc["keys"])
            os.replace(pathlib.Path(work) / "academy.db", database)
        mark.write_text(json.dumps([doc["id"]]))
        return doc["at"]
