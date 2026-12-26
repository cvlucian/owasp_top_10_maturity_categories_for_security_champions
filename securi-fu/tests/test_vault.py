"""The running copy: what goes out, what comes back, and what happens when something breaks. And the house that lives in one container."""

import contextlib
import http.server
import io
import json
import os
import pathlib
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from urllib.parse import parse_qsl

from securifu import alone, launch, mail
from securifu.academy import Academy as Building
from securifu.config import Config
from securifu.keys import Keys
from securifu.store import moved, now
from securifu.vault import DAYS, Overtaken, Place, Vault
from .base import SITE, Academy

KEY, ROOT = "a" * 40, pathlib.Path(__file__).resolve().parent.parent


class Shelf:
    """A stand-in for the other place. It can break after a number of things, and it lists three names at a time."""

    def __init__(self):
        self.things, self.asked, self.count, self.left = {}, [], 0, None

    def __call__(self, method, name, body=None, tag=None):
        self.asked.append((method, name))
        if name.startswith("?"):
            query = dict(parse_qsl(name[1:], keep_blank_values=True))
            names = [key for key in sorted(self.things) if key.startswith(query["list"]) and key > query["after"]]
            return json.dumps({"names": names[:3], "next": names[2] if len(names) > 3 else None}).encode(), ""
        if method == "GET":
            return self.things.get(name, (None, ""))
        if method == "DELETE":
            del self.things[name]
            return b"", ""
        if tag is not None and tag != self.things.get(name, (None, ""))[1]:
            raise Overtaken
        if self.left is not None:
            self.left -= 1
            if self.left < 0:
                raise OSError("The line is gone.")
        self.count += 1
        self.things[name] = body, f'"{self.count}"'
        return self.things[name][:0] or b"", f'"{self.count}"'


class RunningCopy(Academy):
    def setUp(self):
        super().setUp()
        self.shelf, self.path = Shelf(), self.academy.config.data / "keys" / "keys.json"
        self.vault = Vault(self.shelf, KEY)

    def save(self, vault=None):
        return (vault or self.vault).save(self.store, self.path)

    def back(self, key=KEY):
        """The house in another folder, brought back from the running copy."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, vault = pathlib.Path(folder.name) / "data", Vault(self.shelf, key)
        self.assertTrue(vault.back(home))
        building = Building(Config(site=SITE, data=home))
        self.addCleanup(building.store.close)
        return building, vault

    def test_the_house_comes_back_as_it_was(self):
        org, person, chair = self.team()
        self.sit("puck", chair)
        self.save()
        other, vault = self.back()
        self.assertEqual(list(other.store.db.iterdump()), list(self.store.db.iterdump()))
        self.assertEqual((other.book.head(), other.keys.own), (self.book.head(), self.keys.own))
        home = other.config.data
        self.assertEqual({(home / name).stat().st_mode & 0o777 for name in ("academy.db", "keys/keys.json")}, {0o600})
        self.assertEqual(sorted(path.name for path in home.iterdir() if not path.name.startswith("academy.db")), ["keys", "vault.json"])
        self.assertEqual(vault.save(other.store, home / "keys" / "keys.json"), 0)  # It goes on where the last one stopped, and nothing goes out twice.

    def test_only_what_is_new_goes_out(self):
        first, again = self.save(), self.save()
        self.assertGreater(first, 2)
        self.assertEqual(again, 0)
        self.house.person_by_email("cy@example.com", create=True, name="Cy")
        self.assertIn(self.save(), range(1, first))

    def test_the_other_place_can_read_nothing(self):
        self.team()
        self.save()
        raw = b"".join(body for body, _ in self.shelf.things.values())
        for text in (b"ana@example.com", b"SQLite format", b"book_pq", b"puck"):
            self.assertNotIn(text, raw)
        for key, problem in (("b" * 40, "another key"), ("short", "32 characters")):
            with self.assertRaisesRegex(SystemExit, problem):
                self.back(key)
        one, two = [name for name in self.shelf.things if name.startswith("blocks/")][:2]
        self.shelf.things[one] = self.shelf.things[two]  # The content of another block is not good enough.
        with self.assertRaisesRegex(SystemExit, "somebody has changed it"):
            self.back()

    def test_a_break_in_the_middle_does_no_harm(self):
        self.save()
        head = self.book.head()
        self.growth.decide(self.growth.propose("puck", {"cue": "Count what they do."}, "a", [], "a person"), "owner", True)
        for left in range(3):
            self.shelf.left = left
            with self.assertRaises(OSError):
                while self.save(Vault(self.shelf, KEY)) is not None:
                    self.fail("It should have broken.")
            self.shelf.left = None
            self.assertEqual(self.back()[0].book.head(), head)
        self.save()
        self.assertEqual(self.back()[0].book.head(), self.book.head())

    def test_a_house_that_was_replaced_stops_writing(self):
        self.save()
        other, vault = self.back()
        vault.save(other.store, other.config.data / "keys" / "keys.json")
        with self.assertRaises(Overtaken):
            self.save()
        with self.assertRaises(Overtaken):  # A new house does not write over an old one either.
            self.save(Vault(self.shelf, KEY))

    def test_one_copy_for_each_day_of_a_week(self):
        heads = {}
        for day in range(DAYS + 3):
            with moved(days=day):
                self.house.person_by_email(f"p{day}@example.com", create=True, name="P")
                self.store.meta("weight", os.urandom(300_000).hex())  # Every day has blocks of its own.
                self.save()
                heads[now().date().isoformat()] = self.store.one("SELECT COUNT(*) AS n FROM people")["n"]
        self.assertEqual(self.vault.days(), sorted(heads)[-DAYS:])
        for day in self.vault.days():
            target = self.academy.config.data / f"{day}.db"
            self.assertTrue(self.vault.fetch(target, day)["at"].startswith(day))
            with contextlib.closing(sqlite3.connect(target)) as db:
                self.assertEqual((db.execute("PRAGMA integrity_check").fetchone()[0], db.execute("SELECT COUNT(*) FROM people").fetchone()[0]), ("ok", heads[day]))
        self.assertIsNone(self.vault.fetch(self.academy.config.data / "none.db", "2020-01-01"))
        named = {block for name in ("last", *(f"days/{day}" for day in self.vault.days())) for block in json.loads(self.vault._unlock(name, self.shelf.things[name][0]))["blocks"]}
        self.assertEqual({name for name in self.shelf.things if name.startswith("blocks/")}, named)  # What nobody needs any more is gone.

    def test_the_folder_and_the_copy(self):
        home = self.academy.config.data
        self.assertIsNone(self.vault.back(home))
        self.save()
        self.assertEqual(Vault(self.shelf, KEY).back(home), "")  # The same machine started again. Its folder is the newer one.
        self.shelf.left = 0
        self.house.person_by_email("cy@example.com", create=True, name="Cy")
        with self.assertRaises(OSError):
            self.save()
        self.shelf.left = None
        self.assertEqual(Vault(self.shelf, KEY).back(home), "")
        other, vault = self.back()
        vault.save(other.store, other.config.data / "keys" / "keys.json")
        with self.assertRaisesRegex(SystemExit, "Nothing is started"):  # Both went on without each other. A person has to choose.
            Vault(self.shelf, KEY).back(home)

    def test_new_keys_and_the_database_belong_together(self):
        self.save()
        self.store.meta("keys", "2")  # The database is signed again, and the file with the new keys is not there yet.
        self.assertIsNone(self.save())
        self.assertEqual(self.back()[0].store.meta("keys") or "1", "1")

    def test_the_first_start_and_the_ones_after_it(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
            home = pathlib.Path(folder) / "data"
            alone.begin(Config(site=SITE, data=home), Vault(self.shelf, KEY))
            self.assertFalse(Keys.load(home / "keys", "did:web:securi.foo").trial)
            with self.assertRaisesRegex(SystemExit, "was open before"):  # An empty place is no reason to begin again.
                alone.begin(Config(site=SITE, data=pathlib.Path(folder) / "other", vault_known=True), Vault(self.shelf, KEY))
            self.shelf.things["last"] = b"x", '"1"'
            with self.assertRaises(SystemExit):
                alone.begin(Config(site=SITE, data=pathlib.Path(folder) / "third"), Vault(self.shelf, KEY))
            self.assertFalse((pathlib.Path(folder) / "third" / "academy.db").exists())
        self.assertIn("opens for the first time", said.getvalue())


    def test_the_owners_hear_when_the_copy_is_late(self):
        config = Config(site=SITE, owners=("owner@example.com", "other@example.com"))
        for _ in range(2):
            alone._warn(config, self.store, "2026-12-26T02:00:00Z")
        self.assertEqual([(row["to_"], "since" in row["body"].lower()) for row in self.store.all("SELECT * FROM outbox ORDER BY to_")], [("other@example.com", True), ("owner@example.com", True)])


class Away(http.server.BaseHTTPRequestHandler):
    """The other place and the way out for mails, over HTTP, like the Worker in deploy/cloudflare/house."""
    protocol_version = "HTTP/1.1"

    def answer(self, status, body=b"", **headers):
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def work(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/mail":
            if self.command == "GET":
                return self.answer(204 if self.server.open else 503)
            letter = json.loads(body)
            status = self.server.status(letter)
            if status == 204:
                self.server.letters.append(letter)
            return self.answer(status)
        tag = "" if self.headers.get("If-None-Match") == "*" else self.headers.get("If-Match")
        try:
            content, found = self.server.shelf(self.command, self.path[1:], body, tag)
        except Overtaken:
            return self.answer(412)
        return self.answer(404) if content is None else self.answer(200, content, ETag=found)

    do_GET = do_PUT = do_DELETE = do_POST = work

    def log_message(self, *_):
        pass


class OverThere(Academy):
    def setUp(self):
        super().setUp()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Away)
        self.server.shelf, self.server.letters, self.server.open, self.server.status = Shelf(), [], True, lambda letter: 204
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.address = f"http://127.0.0.1:{self.server.server_port}"

    def test_the_place_over_http(self):
        place = Place(self.address + "/")
        self.assertEqual(place("GET", "last"), (None, ""))
        _, tag = place("PUT", "last", b"one", "")
        self.assertEqual(place("GET", "last"), (b"one", tag))
        for wrong in ("", '"99"'):
            with self.assertRaises(Overtaken):
                place("PUT", "last", b"two", wrong)
        self.assertNotEqual(place("PUT", "last", b"two", tag)[1], tag)
        place("DELETE", "last")
        self.assertEqual(place("GET", "last"), (None, ""))

    def test_mails_go_out_through_the_door(self):
        config = Config(site=SITE, mail_door=f"{self.address}/mail", mail_from="Securi Fu <house@securi.foo>")
        for name in ("ana", "bo", "cy"):
            mail.queue(self.store, f"{name}@example.com", f"For {name}", "Good morning.")
        self.server.status = lambda letter: 422 if letter["to"].startswith("bo") else 204
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual((mail.knock(config), mail.send(self.store, config)), ("", 2))
        self.assertEqual({row["to_"]: (row["tries"], bool(row["sent"])) for row in self.store.all("SELECT * FROM outbox")}, {"ana@example.com": (0, True), "bo@example.com": (1, False), "cy@example.com": (0, True)})
        letter = self.server.letters[0]
        self.assertEqual((letter["from"], letter["to"], letter["subject"], letter["headers"]), ("Securi Fu <house@securi.foo>", "ana@example.com", "For ana", {"Auto-Submitted": "auto-generated"}))
        self.assertTrue(letter["text"].startswith("Good morning.\n\nSecuri Fu"))
        for name in ("di", "ed"):
            mail.queue(self.store, f"{name}@example.com", "x", "x")
        self.server.status = lambda letter: 503  # The door is shut: the first one learns that, and the other loses no try.
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mail.send(self.store, config), 0)
        self.assertEqual([row["tries"] for row in self.store.all("SELECT tries FROM outbox WHERE to_ IN ('di@example.com','ed@example.com') ORDER BY tries")], [0, 1])
        self.server.open = False
        self.assertIn("503", mail.knock(config))
        self.assertIn("way out for mails does not let us in", " ".join(text for _, text in launch.check(config, prices=lambda *_: [])))

    def test_a_whole_house_in_one_container(self):
        """It opens for the first time, is stopped, comes back on an empty disk, and closes when another one takes over."""
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)

        def start(name, known="no"):
            env = {key: value for key, value in os.environ.items() if not key.startswith("SECURIFU")}
            house = subprocess.Popen([sys.executable, "-m", "securifu", "serve", "--port", str(port)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                                     env={**env, "SECURIFU_SITE": f"http://localhost:{port}", "SECURIFU_DATA": f"{folder.name}/{name}", "SECURIFU_VAULT": self.address, "SECURIFU_VAULT_KEY": KEY, "SECURIFU_VAULT_KNOWN": known,
                                          "SECURIFU_STRIPE_KEY": "sk_x"})
            self.addCleanup(lambda: house.poll() is None and os.killpg(house.pid, signal.SIGKILL))
            return house

        def ask(path, body=None):
            data = None if body is None else json.dumps(body).encode()
            return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://localhost:{port}{path}", data, {"Content-Type": "application/json"}), timeout=10).read())

        def until(what, seconds=30):
            for _ in range(seconds * 10):
                with contextlib.suppress(OSError, KeyError):
                    if found := what():
                        return found
                time.sleep(0.1)
            self.fail("It took too long.")
        house = start("one")
        until(lambda: ask("/healthz")["ok"])
        until(lambda: "last" in self.server.shelf.things)
        rounds = next(line for line in subprocess.run(["ps", "-eo", "pid,args"], capture_output=True, text=True).stdout.splitlines() if line.endswith("securifu rounds"))
        env = pathlib.Path(f"/proc/{rounds.split()[0]}/environ").read_bytes()
        self.assertFalse([name for name in (b"SECURIFU_VAULT_KEY=", b"SECURIFU_STRIPE_KEY=sk_x") if name in env])
        training = ask("/api/v1/trainings", {"teacher": "malvolio"})
        house.terminate()
        said = house.communicate(timeout=40)[0]
        self.assertEqual(house.returncode, 0, said)
        self.assertIn("The house opens for the first time", said)
        self.assertIn("The running copy is complete.", said)
        house = start("two", "yes")
        until(lambda: ask("/healthz")["ok"])
        self.assertEqual(ask(f"/api/v1/trainings/{training['training']}")["training"], training["training"])  # What happened just before the end is there.
        until(lambda: (pathlib.Path(folder.name) / "two" / "vault.json").exists())
        self.server.shelf("PUT", "last", self.server.shelf.things["last"][0])  # Another house writes.
        ask("/api/v1/trainings", {"teacher": "puck"})
        said = house.communicate(timeout=60)[0]
        self.assertEqual(house.returncode, 3, said)
        self.assertIn("Another house writes the running copy now", said)


if __name__ == "__main__":
    unittest.main()
