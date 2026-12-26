"""Another academy, read over MCP. This is how an offline house gets new editions.

`Remote` asks the server at its address. `Carried` reads the same from a file that somebody brought along,
for a machine that never sees a network. Neither is believed: the house checks the chain of the book and
both signatures of every entry against the fingerprint that it knows.
"""

import gzip
import json
import urllib.request

from . import __version__
from .canon import loads
from .keys import fingerprint
from .mcp import META, MODERN
from .promptbook import check_book
from .store import stamp

PAGE, BIG = 6_000_000, 200_000_000


def post(url, body, headers, limit):
    if not url.startswith(("https://", "http://localhost:")):
        raise ValueError("Only https addresses are asked.")
    with urllib.request.urlopen(urllib.request.Request(url, body, headers, method="POST"), timeout=60) as answer:
        raw = answer.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("The answer is too large.")
    return raw


class Remote:
    """A small MCP client. It reads resources and uses nothing else of the server."""

    def __init__(self, site, send=post):
        self.site, self.send = site, send

    def read(self, uri):
        body = {"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": uri, "_meta": {
            META + "protocolVersion": MODERN, META + "clientInfo": {"name": "securi-fu-house", "version": __version__}, META + "clientCapabilities": {}}}}
        answer = loads(self.send(f"{self.site}/mcp", json.dumps(body).encode(), {
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": f"securifu/{__version__}",
            "MCP-Protocol-Version": MODERN, "Mcp-Method": "resources/read", "Mcp-Name": uri}, PAGE), PAGE)
        if not isinstance(answer.get("result"), dict):
            raise ValueError(f"The other academy says: {str((answer.get('error') or {}).get('message', 'no answer'))[:200]}")
        return loads(answer["result"]["contents"][0]["text"], PAGE)

    def book(self, after=0):
        """The keys and all entries after a number, page by page."""
        out = self.read(f"securifu://promptbook/{after}")
        while out["entries"] and out["entries"][-1]["entry"]["seq"] < out["last"]["seq"]:
            more = self.read(f"securifu://promptbook/{out['entries'][-1]['entry']['seq']}")
            if not more["entries"]:
                break
            out = {**more, "entries": out["entries"] + more["entries"]}
        return out

    def edition(self, teacher, number):
        return self.read(f"securifu://teacher/{teacher}/editions/{int(number)}")["doc"]


class Carried:
    """An update in a file."""

    def __init__(self, path):
        with gzip.open(path) as file:
            self.data = loads(file.read(BIG), BIG)
        if self.data.get("form") != 1:
            raise ValueError("This is not an update of Securi Fu.")
        self.site = self.data["site"]

    def book(self, after=0):
        return {"keys": self.data["keys"], "last": self.data["last"], "entries": self.data["entries"][after:]}

    def edition(self, teacher, number):
        if f"{teacher}/{number}" not in self.data["editions"]:
            raise ValueError("this edition is not in the file.")
        return self.data["editions"][f"{teacher}/{number}"]


def save(remote, path, trusted=""):
    """Fetch the whole book and the last edition of every teacher into one file. Returns how many of each."""
    book = remote.book()
    if trusted and fingerprint(book["keys"]) != trusted:
        raise ValueError("The book is signed with other keys than the ones we trust.")
    if problems := check_book({"keys": book["keys"], "entries": book["entries"]}):
        raise ValueError(f"The book does not hold together: {problems[0]}.")
    live = {item["entry"]["teacher"]: item["entry"]["edition"] for item in book["entries"]}
    editions = {f"{teacher}/{number}": remote.edition(teacher, number) for teacher, number in live.items()}
    with gzip.open(path, "wb") as file:
        file.write(json.dumps({"form": 1, "site": remote.site, "made": stamp(), "keys": book["keys"], "last": book["last"], "entries": book["entries"], "editions": editions}, ensure_ascii=False).encode())
    return len(book["entries"]), len(editions), fingerprint(book["keys"])
