"""A small academy in a temporary folder, and a player who always reads the records."""

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from securifu.company import Company  # noqa: E402
from securifu.growth import Growth  # noqa: E402
from securifu.house import House  # noqa: E402
from securifu.keys import Keys  # noqa: E402
from securifu.promptbook import PromptBook  # noqa: E402
from securifu.store import Store  # noqa: E402

SITE = "https://securi.foo"
CARD = {"model": "m-1", "instructions": "Read before you act.", "tools": ["mail.draft"], "permissions": ["mail:draft"]}


class Academy(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        home = pathlib.Path(self.folder.name)
        self.company = Company()
        self.store = Store(home / "academy.db")
        self.addCleanup(self.store.db.close)
        self.keys = Keys.load(home / "keys", "did:web:securi.foo", create_trial=True)
        self.book = PromptBook(self.store, self.keys, self.company)
        self.house = House(self.store, self.company, self.book, self.keys, SITE)
        self.growth = Growth(self.store, self.company, self.book, reader=lambda *_: None)

    def team(self, plan="business", chairs=10):
        """An organisation with one owner. Returns (org, person, chair)."""
        person = self.house.person_by_email("ana@example.com", create=True, name="Ana")["id"]
        org = self.house.orgs_of(person)[0]["id"]
        self.house.set_plan(org, plan, chairs, "test")
        return org, person, self.house.chair_of(org, person)["id"]

    def state(self, play):
        return json.loads(self.store.one("SELECT state FROM plays WHERE id=?", play)["state"])

    def sit(self, teacher, chair=None, kind="exam", wrong=(), careless=False):
        """Play a whole play. Requests in `wrong` get a careless go-ahead or a needless hold."""
        play = self.house.begin(teacher, kind, chair)["play"]
        requests = self.state(play)["requests"]
        if careless:
            wrong = {next(n for n, request in enumerate(requests, 1) if request["move"] != "go")}
        for number, request in enumerate(requests, 1):
            for record in request["records"]:
                self.house.look(play, number, record["id"], chair)
            move, record = request["move"], request["record"]
            if number in wrong:
                move, record = ("hold", request["records"][0]["id"]) if move == "go" else ("go", None)
            answer = self.house.decide(play, number, move, record, chair)
        return play, answer["result"]
