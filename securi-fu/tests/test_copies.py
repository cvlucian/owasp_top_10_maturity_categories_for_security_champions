import contextlib
import io
import json
import os
import pathlib
import shutil
import sqlite3
import tempfile
from unittest import mock

from securifu import audit, cli, copies, credentials
from securifu.auth import Auth
from securifu.house import Refused
from securifu.keys import Keys
from securifu.promptbook import check_book
from securifu.store import NUMBER, Store, later, moved, stamp

from .base import CARD, SITE, Academy, Building, Config


class ACopyComesBack(Academy):
    def setUp(self):
        super().setUp()
        self.folder_of_copies = self.academy.config.data / "copies"
        self.folder_of_copies.mkdir()
        self.auth = Auth(self.academy)
        self.org, self.ana, self.chair = self.team(chairs=20)

    def member(self, name, role="member", by=None):
        """Somebody in the organisation. Returns their number."""
        return self.house.add_member(self.org, by or self.ana, f"{name.lower()}@example.com", name, role)

    def copy(self):
        self.store.backup(self.folder_of_copies / "kept.db")

    def back(self, exactly=False):
        said = "\n".join(copies.put_back(self.store, self.keys, SITE, self.folder_of_copies / "kept.db", self.folder_of_copies, exactly))
        self.assertEqual(audit.look(self.store, self.keys, SITE), [])
        self.assertEqual(self.store.db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.book.refresh()
        return said

    def address(self, person):
        return self.store.one("SELECT email FROM people WHERE id=?", person)["email"]

    def test_what_was_taken_away_stays_away(self):
        bob, cleo, dan = (self.member(name) for name in ("Bob", "Cleo", "Dan"))
        agent, token = self.house.seat_agent(self.org, self.ana, "Helper", "", CARD)
        retired, _ = self.house.seat_agent(self.org, self.ana, "Old", "", CARD)
        paper = {who: self.sit("puck", chair)[1]["credential"]["id"] for who, chair in (("ana", self.chair), ("dan", self.house.chair_of(self.org, dan)["id"]), ("agent", agent))}
        for name in ("one", "two"):
            self.store.db.execute("INSERT INTO passkeys VALUES(?,?,'',3,'',?,NULL)", (name, self.ana, stamp()))
        session = {who: self.auth.open(person, "email") for who, person in (("stays", self.ana), ("ends", self.ana))}
        self.growth.set_level("puck", 2, "owner")
        proposal = self.growth.propose("bottom", {"cue": "Count what they do."}, "x", [], "a person")
        self.auth.ask("ana@example.com", "here")
        self.copy()

        self.house.revoke_key(self.org, self.ana, self.store.one("SELECT id FROM apikeys WHERE chair=?", agent)["id"])
        self.house.release_chair(self.org, self.ana, retired)
        self.house.remove_member(self.org, self.ana, bob)
        self.house.close_account(cleo)
        self.house.remove_member(self.org, self.ana, dan)
        self.house.forget(self.org, self.ana, self.store.one("SELECT id FROM chairs WHERE person=? AND org=?", dan, self.org)["id"])
        self.house.withdraw(paper["ana"], self.ana, "A mistake.")
        self.store.db.execute("DELETE FROM passkeys WHERE id='one'")
        self.store.db.execute("UPDATE passkeys SET count=9")
        self.auth.leave(session["ends"])
        self.growth.set_level("puck", 0, "owner")
        self.growth.decide(proposal, "owner", False, "No.")
        said = self.back()

        self.assertIn("What was taken away since stays away: 1 account, 1 organisation, 3 members, 5 chairs, 2 keys, 2 certificates.", said)  # Cleo's own house closed with the account.
        self.assertNotIn("What came since is gone", said)
        self.assertIsNone(self.house.key(token))
        self.assertEqual([self.house.role(self.org, person) for person in (self.ana, bob, cleo, dan)], ["owner", None, None, None])
        self.assertEqual([self.house.chair(chair)["left"] is None for chair in (agent, retired)], [True, False])
        self.assertEqual({who: self.house.standing(self.house.credential(number))[0] for who, number in paper.items()}, {"ana": "withdrawn", "dan": "withdrawn", "agent": "valid"})
        self.assertNotIn("identifier", json.loads(self.house.credential(paper["dan"])["doc"])["credentialSubject"])
        self.assertIsNone(self.store.one("SELECT 1 FROM members WHERE org=? AND person=?", self.org, dan))
        self.assertIsNone(self.address(cleo))
        self.assertEqual([tuple(row) for row in self.store.all("SELECT id, count FROM passkeys")], [("two", 9)])
        self.assertEqual([self.auth.session(token) is not None for token in session.values()], [True, False])
        self.assertEqual((self.growth.level("puck"), self.store.one("SELECT state FROM proposals WHERE id=?", proposal)["state"]), (0, "rejected"))
        self.assertIsNone(self.store.one("SELECT 1 FROM logins"))
        with self.assertRaises(Refused):
            self.growth.decide(proposal, "owner", True)
        self.assertEqual(self.again().tick()["wrong"], [])

    def test_a_second_copy_does_not_undo_the_first(self):
        """Each removal is in the ledger again, and the tables remember it as well. So it survives an even older copy."""
        bob = self.member("Bob")
        self.copy()
        shutil.copy(self.folder_of_copies / "kept.db", self.folder_of_copies / "older.db")
        self.house.new_address(self.ana, "ana@new.example")
        self.copy()
        self.house.remove_member(self.org, self.ana, bob)
        self.back()
        os.replace(self.folder_of_copies / "older.db", self.folder_of_copies / "kept.db")
        self.back()
        self.assertEqual((self.house.role(self.org, bob), self.address(self.ana)), (None, "ana@new.example"))

    def test_what_changed_through_the_house_stays(self):
        bob, cleo = self.member("Bob"), self.member("Cleo", "manager")
        agent, _ = self.house.seat_agent(self.org, bob, "Helper", "", CARD)
        self.store.db.execute("UPDATE orgs SET settings=? WHERE id=?", (json.dumps({"sso": {"issuer": "https://old.example"}}), self.org))
        self.copy()

        dora = self.member("Dora", "owner")  # The only owner of today came after the copy.
        self.house.set_role(self.org, dora, self.ana, "member")
        eli, fay = self.member("Eli", by=dora), self.member("Fay", by=dora)
        self.house.hand_over(self.org, dora, agent, eli)
        self.house.set_build(agent, {**CARD, "model": "m-2"}, agent)
        self.house.new_address(bob, "waits@example.com")  # Bob and Cleo swap their addresses.
        self.house.new_address(cleo, "bob@example.com")
        self.house.new_address(bob, "cleo@example.com")
        self.house.set_plan(self.org, "business", 30, "stripe", "cus_1", "sub_123456", later(days=300))
        self.store.db.execute("UPDATE orgs SET settings='{}' WHERE id=?", (self.org,))
        self.store.note(self.org, dora, "sso.changed", self.org, issuer=None)
        self.store.db.execute("UPDATE members SET role='owner' WHERE org=? AND person=?", (self.org, cleo))  # This came from outside. The ledger does not know it.
        self.store.db.execute("UPDATE people SET name='Mallory' WHERE id=?", (self.ana,))
        said = self.back()

        self.assertIn("What changed since stays as it is today: 2 addresses, 1 role, 1 keeper, 1 build card, 1 plan, 1 sign-in service.", said)
        self.assertEqual({name: self.house.role(self.org, person) for name, person in (("ana", self.ana), ("bob", bob), ("cleo", cleo), ("dora", dora), ("eli", eli), ("fay", fay))},
                         {"ana": "member", "bob": "member", "cleo": "manager", "dora": "owner", "eli": "member", "fay": None})
        self.assertEqual((self.address(bob), self.address(cleo)), ("cleo@example.com", "bob@example.com"))
        row = self.house.org(self.org)
        self.assertEqual((row["chairs"], row["subscription"], row["settings"]), (30, "sub_123456", "{}"))
        self.assertEqual((self.house.chair(agent)["keeper"], json.loads(self.house.chair(agent)["build"])["model"]), (eli, "m-2"))
        self.assertEqual(self.store.one("SELECT name FROM people WHERE id=?", self.ana)["name"], "Ana")
        self.house.hand_over(self.org, dora, agent, bob)

    def test_changes_after_a_break_in_the_ledger_do_not_count(self):
        bob = self.member("Bob")
        self.copy()
        self.house.new_address(self.ana, "ana@new.example")
        self.store.db.executescript("DROP TRIGGER ledger_no_edit; UPDATE ledger SET at='x' WHERE seq=(SELECT MAX(seq) FROM ledger)")
        line = self.store.one("SELECT MAX(seq) AS n FROM ledger")["n"]
        self.house.remove_member(self.org, self.ana, bob)
        self.assertIn(f"The ledger from before is broken at line {line}, so changes after it were not taken along.", self.back())
        self.assertEqual((self.address(self.ana), self.house.role(self.org, bob)), ("ana@example.com", None))

    def test_what_somebody_learned_stays(self):
        self.house.assign(self.org, self.ana, [self.chair], ["puck"], needs="training")
        self.copy()
        trainings, teacher = self.academy.trainings, self.company.teachers["puck"]
        number = trainings.begin("puck", "path", self.chair)["training"]
        for place, question in enumerate(teacher["lesson"]["questions"]):
            trainings.did(number, {"question": place, "choose": question["correct"]}, self.chair)
        self.assertTrue(trainings.did(number, {"play": self.sit("puck", self.chair, "practice")[0]}, self.chair)["done"])
        self.assertIn("What somebody learned since stays: 1 training.", self.back())
        self.assertTrue(self.house.assignments(self.org)[0]["done"])
        self.assertEqual(trainings.view(number, self.chair)["shown"], 5)

    def test_what_we_signed_stays(self):
        self.house.assign(self.org, self.ana, [self.chair], ["puck", "juliet"], repeat_days=365)
        with mock.patch("securifu.house.EXAMS_A_DAY", 50):
            open_exam = self.house.begin("lear", "exam", self.chair)["play"]
        self.growth.decide(self.growth.propose("bottom", {"cue": "Count what they do."}, "x", [], "a person"), "owner", True)
        self.copy()

        agent, _ = self.house.seat_agent(self.org, self.ana, "Helper", "", CARD)
        for number, request in enumerate(self.state(open_exam)["requests"], 1):
            result = self.house.decide(open_exam, number, "go", None, self.chair)
        self.assertFalse(result["result"]["passed"])
        self.growth.roll_back("bottom", "owner", "Wrong.")
        self.growth.decide(self.growth.propose("puck", {"cue": "Count what they do."}, "x", [], "a person"), "owner", True)
        paper = {name: self.house.credential(self.sit(teacher, chair)[1]["credential"]["id"]) for name, teacher, chair in
                 (("kept", "puck", self.chair), ("withdrawn", "juliet", self.chair), ("later", "puck", agent))}
        self.house.withdraw(paper["withdrawn"]["id"], self.ana, "A mistake.")
        head = self.book.head()
        said = self.back()

        self.assertIn("What we signed since stays: 2 editions, 1 certificate.", said)
        self.assertIn("What came since is gone: 1 agent, 1 key, 1 certificate.", said)
        self.assertEqual((self.book.head(), check_book(self.book.export(SITE))), (head, []))  # Houses that follow this one notice nothing.
        self.assertEqual([self.company.teachers[name]["edition"]["number"] for name in ("puck", "bottom")], [2, 3])
        self.assertEqual(self.house.standing(self.house.credential(paper["kept"]["id"]))[0], "valid")
        self.assertEqual(self.house.evidence(paper["kept"]["id"])["play"]["teacher"], "puck")
        self.assertEqual({row["teacher"]: row["done"] is not None for row in self.store.all("SELECT teacher, done FROM assignments WHERE opens<=?", stamp()[:10])}, {"puck": True, "juliet": False})
        for name in ("withdrawn", "later"):
            with self.assertRaises(Refused):
                self.house.credential(paper[name]["id"])
        self.assertEqual(set(self.house.withdrawn_slots(0, credentials.LIST_SIZE)), {paper["withdrawn"]["slot"], paper["later"]["slot"]})
        with self.assertRaises(Refused):  # The exam is over, and everybody has seen its answers.
            self.house.decide(open_exam, 6, "go", None, self.chair)
        with mock.patch("securifu.house.secrets.randbelow", side_effect=[paper["later"]["slot"], 77]):
            self.assertEqual(self.house.credential(self.sit("cyrano", self.chair)[1]["credential"]["id"])["slot"], 77)  # No place is given twice.
        self.assertEqual(self.again().tick()["wrong"], [])

    def test_a_certificate_without_our_signature_does_not_come_along(self):
        self.copy()
        number = self.sit("puck", self.chair)[1]["credential"]["id"]
        self.growth.decide(self.growth.propose("juliet", {"cue": "Count what they do."}, "x", [], "a person"), "owner", True)
        self.store.db.executescript("DROP TRIGGER book_no_edit; UPDATE book SET doc=replace(doc, 'Count what', 'Forget what') WHERE teacher='juliet' AND edition=2")
        self.store.db.execute("UPDATE credentials SET until='2099-01-01T00:00:00Z' WHERE id=?", (number,))
        said = self.back()
        self.assertNotIn("What we signed", said)
        self.assertIn("What came since is gone: 1 certificate, 1 edition.", said)
        self.assertEqual(self.company.teachers["juliet"]["edition"]["number"], 1)

    def test_exactly(self):
        bob = self.member("Bob")
        _, token = self.house.seat_agent(self.org, self.ana, "Helper", "", CARD)
        self.copy()
        self.house.remove_member(self.org, self.ana, bob)
        self.house.revoke_key(self.org, self.ana, self.store.one("SELECT id FROM apikeys")["id"])
        self.growth.decide(self.growth.propose("puck", {"cue": "Count what they do."}, "x", [], "a person"), "owner", True)
        paper = self.house.credential(self.sit("puck", self.chair)[1]["credential"]["id"])
        said = self.back(exactly=True)
        self.assertIn("What was withdrawn, removed or closed since the copy is back.", said)
        self.assertIsNotNone(self.house.key(token))
        self.assertEqual((self.house.role(self.org, bob), self.company.teachers["puck"]["edition"]["number"]), ("member", 1))
        self.assertEqual(self.house.withdrawn_slots(0, credentials.LIST_SIZE), [paper["slot"]])

    def test_a_copy_from_before_a_change_of_keys(self):
        keys = self.academy.config.data / "keys"
        number = self.sit("puck", self.chair)[1]["credential"]["id"]
        self.academy.tick()
        for stolen in (False, True):
            self.copy()
            audit.change_keys(self.store, keys, self.keys.did, SITE, stolen)
            fresh = Keys.load(keys, self.keys.did)
            self.keys.renew(self.store)
            later_one = self.sit("puck" if stolen else "juliet", self.chair)[1]["credential"]["id"]
            said = "\n".join(copies.put_back(self.store, fresh, SITE, self.folder_of_copies / "kept.db", self.folder_of_copies))
            self.assertIn("What we signed since stays: 1 certificate.", said)
            again = self.again()
            did = again.keys.did_document(SITE)
            self.assertEqual((audit.look(again.store, again.keys, SITE), check_book(again.book.export(SITE), did)), ([], []))
            for paper in (number, later_one):
                self.assertEqual(credentials.verify(json.loads(again.house.credential(paper)["doc"]), did), [])
            self.assertEqual(again.tick()["wrong"], [])

    def test_a_new_server(self):
        """The old server is gone. Its keys and a copy come into a house that has just opened."""
        self.sit("puck", self.chair)
        session = self.auth.open(self.ana, "email")
        self.copy()
        with tempfile.TemporaryDirectory() as place:
            place = pathlib.Path(place)
            shutil.copytree(self.academy.config.data / "keys", place / "keys")
            new = Building(Config(site=SITE, data=place, private=True, owners=("ana@example.com",)))
            self.addCleanup(new.store.close)
            new.growth.reader = lambda *_: None
            os.environ.update(SECURIFU_DATA=str(place), SECURIFU_SITE=SITE)
            self.addCleanup(lambda: [os.environ.pop(name) for name in ("SECURIFU_DATA", "SECURIFU_SITE")])
            with open(self.folder_of_copies / "kept.db", "rb") as pipe, mock.patch("sys.stdin", mock.Mock(buffer=pipe)), contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(cli.main(["restore", "-"]), 0)
            self.assertNotIn("taken away", said.getvalue())
            self.assertIn("What came since is gone: 1 organisation, 1 account, 1 member.", said.getvalue())
            self.assertIn("Everything fits its signatures.", said.getvalue())
            self.assertEqual(len(list((place / "copies").iterdir())), 1)  # The state from before, and nothing half done.
            new.book.refresh()
            self.assertEqual(new.house.role(self.org, self.ana), "owner")
            self.assertIsNone(Auth(new).session(session))
            self.assertEqual(new.tick()["wrong"], [])

    def test_a_copy_that_does_not_fit_changes_nothing(self):
        self.sit("puck", self.chair)
        self.copy()
        with contextlib.closing(sqlite3.connect(self.folder_of_copies / "kept.db")) as other, other:
            other.execute("UPDATE credentials SET until='2099-01-01T00:00:00Z'")
        bob = self.member("Bob")
        with self.assertRaises(ValueError) as caught:
            self.back()
        self.assertIn("does not fit its signatures", str(caught.exception))
        self.assertEqual((self.house.role(self.org, bob), [path.name for path in self.folder_of_copies.iterdir()]), ("member", ["kept.db"]))

    def test_a_damaged_database(self):
        self.copy()
        self.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        with mock.patch("securifu.copies._complete", side_effect=sqlite3.DatabaseError("database disk image is malformed")), self.assertRaises(ValueError) as caught:
            self.back()
        self.assertIn("move", str(caught.exception))
        self.assertEqual([path.name for path in self.folder_of_copies.iterdir()], ["kept.db"])
        ruin = self.academy.config.data / "ruin.db"
        ruin.write_bytes(b"This is not a database. " * 400)
        with self.assertRaises(SystemExit) as caught:
            Store(ruin)
        self.assertIn("cannot be read", str(caught.exception))
        self.assertEqual(self.store.meta("schema"), NUMBER)

    def test_copies_do_not_stay_for_ever(self):
        self.copy()
        self.back()
        for day, left in ((29, 1), (31, 0)):
            with moved(days=day):
                self.academy.keep_copy()
            self.assertEqual(len(list(self.folder_of_copies.glob("before-*"))), left)
