"""A small academy in a temporary folder, and a player who always reads the records."""

import atexit
import functools
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from securifu.academy import Academy as Building  # noqa: E402
from securifu.company import Company  # noqa: E402
from securifu.config import Config  # noqa: E402
from securifu.drafts import empty_chair  # noqa: E402
from securifu.growth import Growth  # noqa: E402

SITE = "https://securi.foo"
CARD = {"model": "m-1", "instructions": "Read before you act.", "tools": ["mail.draft"], "permissions": ["mail:draft"]}


@functools.cache
def fresh():
    """An academy that has just opened. Every test gets a copy, because signing all first editions takes a moment."""
    folder = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, folder, True)
    building = Building(Config(site=SITE, data=pathlib.Path(folder)))
    building.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    building.store.close()
    return folder


CAST = len(list((pathlib.Path(__file__).resolve().parent.parent / "company" / "teachers").glob("*.json")))  # How many teachers this version brings


def own(key="our-friday", **change):
    """The draft for the empty chair, with a few words in every field that waits for them."""
    def finish(value):
        if isinstance(value, (dict, list)):
            return {key: finish(item) for key, item in value.items()} if isinstance(value, dict) else [finish(item) for item in value]
        if not isinstance(value, str) or not value.startswith("["):
            return value
        return value.strip("[]").replace("’s", "")[:28].strip() + "".join(f" {{{slot}}}" for slot in ("person", "number") if f"{{{slot}}}" in value)
    doc = finish(empty_chair(Company(), key))
    doc["lesson"]["questions"] = [{**question, "options": ["One", "Two", "Three"]} for question in doc["lesson"]["questions"]]
    doc["scene"]["act"] = "Go on"
    return {**doc, "name": "Friday", **change}


class Academy(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        shutil.copytree(fresh(), self.folder.name, dirs_exist_ok=True)
        self.academy = Building(Config(site=SITE, data=pathlib.Path(self.folder.name), owners=("owner@example.com",)))
        self.addCleanup(self.academy.store.close)
        self.company, self.store, self.keys, self.book, self.house = (getattr(self.academy, name) for name in ("company", "store", "keys", "book", "house"))
        self.growth = self.academy.growth = Growth(self.store, self.company, self.book, reader=lambda *_: None)

    def again(self):
        """The same house, opened once more, like after a restart. It reads nothing from outside."""
        building = Building(self.academy.config)
        self.addCleanup(building.store.close)
        building.growth.reader = lambda *_: None
        return building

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
