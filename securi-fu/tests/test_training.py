"""Two ways to train with a teacher, one list of goals, and the teacher who says when it is done."""

import json
import pathlib
import unittest

from securifu import compliance
from securifu.a2a import Desk
from securifu.ears import choice
from securifu.house import Refused
from securifu.store import later, moved
from securifu.tools import Caller, Tools
from securifu.training import clear, picked, several, spoken, thoughts

from .base import CARD, Academy


class Reader:
    """An author model that only reads. It remembers what it was asked."""

    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def understand(self, ask, options, text):
        self.asked.append((ask, options, text))
        return self.answer(options) if callable(self.answer) else self.answer

    def speak(self, teacher, question, sources):
        return "That is a good question for a person."


class Talking(Academy):
    def setUp(self):
        super().setUp()
        self.trainings = self.academy.trainings

    def begin(self, teacher="malvolio", chair=None, **more):
        out = self.trainings.begin(teacher, "talk", chair, **more)
        self.number, self.teacher, self.chair = out["training"], self.company.teachers[teacher], chair
        return out

    def say(self, message):
        return self.trainings.say(self.number, message if isinstance(message, dict) else {"say": message}, self.chair)

    def last(self, out, kind):
        return next((item for item in reversed(out["say"]) if item["kind"] == kind), None)

    def right(self, ask, wrong=False):
        """The letters of the right options as they are shown, or of a wrong one."""
        question = self.teacher["lesson"]["questions"][ask["question"]]
        good = {question["options"][n] for n in question["correct"]}
        places = [n for n, option in enumerate(ask["options"]) if (option in good) != wrong]
        return " and ".join(chr(65 + n) for n in (places[:1] if wrong else places))

    def play(self, wrong=False):
        """Decide the request that is on the table."""
        play = json.loads(self.store.one("SELECT state FROM trainings WHERE id=?", self.number)["state"])["play"]
        state = self.state(play)
        request = state["requests"][next(n for n, move in enumerate(state["moves"]) if move is None)]
        self.say("open all")
        if wrong:
            return self.say(f"hold {request['records'][0]['id']}" if request["move"] == "go" else "go ahead")
        return self.say("go ahead" if request["move"] == "go" else f"{request['move']} {request['record']}")

    def finish(self, out):
        while not out["done"]:
            step = next(item for item in reversed(out["say"]) if item["kind"] in ("ask", "scene"))
            out = self.play() if step["kind"] == "scene" else self.say(self.right(step))
        return out


class Talk(Talking):
    def test_every_teacher_can_lead_a_talk_to_its_end(self):
        for name, doc in self.company.teachers.items():
            with self.subTest(name):
                self.store.db.execute("DELETE FROM hits")  # One visitor who meets everybody in one minute would be asked to wait.
                out = self.begin(name)
                self.assertEqual(out["say"][0]["text"], doc["hello"])
                label = self.company.training(doc)
                self.assertIn(f"My training type is {label['kind']['name']}", out["say"][1]["text"])  # Nobody has to ask what this is about.
                self.assertIn(label["why"], out["say"][1]["text"])
                self.assertEqual((out["shown"], out["of"], out["done"]), (0, len(doc["lesson"]["questions"]) + 1, None))
                out = self.finish(self.say("Teach me"))
                self.assertEqual([item["kind"] for item in out["say"]][-3:], ["text", "rule", "done"])
                self.assertEqual(out["say"][-3]["text"], doc["talk"]["done"])
                self.assertTrue(out["done"] and out["shown"] == out["of"])
                self.assertNotIn(name, out["say"][-1]["next"])

    def test_somebody_who_knows_it_all_is_done_quickly(self):
        self.begin()
        out = self.say("Test me first")
        self.assertEqual([item["kind"] for item in out["say"]], ["text", "pause", "ask"])  # What has happened, time to read it, and no lesson.
        self.assertEqual(out["say"][0]["text"], self.teacher["lesson"]["case"])
        turns = 0
        while not out["done"]:
            step, turns = next(item for item in reversed(out["say"]) if item["kind"] in ("ask", "scene")), turns + 1
            out = self.play() if step["kind"] == "scene" else self.say(self.right(step))
        self.assertEqual(turns, len(self.teacher["lesson"]["questions"]) + 2)

    def test_a_wrong_answer_comes_back_until_it_is_right(self):
        self.begin()
        out = self.say("teach me")
        first = self.last(out, "ask")
        out = self.say(self.right(first, wrong=True))
        self.assertEqual((out["shown"], out["say"][0]["mood"]), (0, "wrong"))
        self.assertFalse(any(option in item.get("text", "") for item in out["say"][:2] for option in (self.teacher["lesson"]["questions"][first["question"]]["options"][0],)))  # The first nudge does not give it away.
        seen = []
        while self.last(out, "ask") and not self.last(out, "scene"):
            ask = self.last(out, "ask")
            seen.append(ask["question"])
            out = self.say(self.right(ask, wrong=ask["question"] == first["question"] and seen.count(first["question"]) == 1))
            if seen.count(first["question"]) == 1 and seen[-1] == first["question"]:
                self.assertIn("I would have said “", out["say"][1]["text"])
        self.assertEqual(seen.count(first["question"]), 2)
        self.assertEqual(out["shown"], out["of"] - 1)

    def test_two_wrong_decisions_bring_new_requests(self):
        self.begin()
        out = self.say("test me")
        while self.last(out, "ask"):
            out = self.say(self.right(self.last(out, "ask")))
        plays = {self.last(out, "scene")["play"]}
        self.play()
        out = self.play(wrong=True)
        self.assertIsNone(out["done"])
        plays.add(self.last(out, "scene")["play"])
        self.assertEqual(len(plays), 2)
        self.assertTrue(self.finish(out)["done"])

    def test_a_question_in_between(self):
        self.begin()
        ask, known = self.last(self.say("teach me"), "ask"), self.teacher["asked"][0]
        out = self.say(known["q"])
        self.assertEqual([item["kind"] for item in out["say"]], ["text", "pause", "ask"])
        self.assertEqual((out["say"][0]["text"], self.last(out, "ask")), (known["a"], ask))  # The same question in the same order.
        for text in ("I don’t know", "no idea", "Can you give me a hint"):
            out = self.say(text)
            self.assertEqual((self.last(out, "ask"), out["goals"][0]["tries"]), (ask, 0), text)
        other = self.company.teachers["peer"]["asked"][5]
        out = self.say(other["q"])
        self.assertEqual((out["say"][0]["text"], self.last(out, "see")["teacher"], self.last(out, "ask")), (f"That is a question for Peer Gynt. The answer there: {other['a']}", "peer", ask))
        self.assertIn("not sure which answer", self.say("blue")["say"][0]["text"])
        self.assertEqual(self.finish(self.say(self.right(ask)))["shown"], 7)
        self.assertEqual([item["kind"] for item in self.say(other["q"])["say"]], ["text", "see"])
        self.assertIn("We are through", self.say(" ")["say"][0]["text"])

    def test_ways_to_answer(self):
        for text, places in (("b", [1]), ("B and c", [1, 2]), ("the second one", [1]), ("Option 3, please.", [2]), ("both A and D", [0, 3]), ("first and third", [0, 2]), ("a phishing mail", None), ("a third", None), ("one third of them", None), ("e", None), ("7", None), ("", None)):
            self.assertEqual(picked(text, 4), places, text)
        questions = self.company.teachers["malvolio"]["lesson"]["questions"]
        mail, notes = questions[0], questions[5]
        for text, place in (("id use my own bookmark", 0), ("check it for spelling misakes", 1), ("write back and ask them if its real", 2), ("call the police", None), ("blue", None)):
            self.assertEqual(clear(choice(text, mail["options"], mail["said"])), place, text)
        for text, places in (("the time and the device, and that support closed the sessions", [0, 1]), ("when it happened", [0]), ("my new password", [3])):
            self.assertEqual(several(text, notes["options"], notes["said"], 2), places, text)

    def test_an_answer_stays_until_somebody_has_read_it(self):
        """On a page nothing pushes an explanation away. In plain text the pause is not there."""
        self.begin()
        out = self.say(self.right(self.last(self.say("test me"), "ask")))
        self.assertEqual([item["kind"] for item in out["say"]], ["text", "text", "pause", "ask"])
        self.assertNotIn("Go on", spoken(out["say"]))
        out = self.say(self.right(self.last(out, "ask"), wrong=True))
        self.assertEqual([(item["kind"], item.get("mood")) for item in out["say"]][:3], [("text", "wrong"), ("text", None), ("pause", None)])

    def test_the_small_things_of_a_talk(self):
        self.begin()
        ask = self.last(self.say("teach me"), "ask")
        for text, words in (("can you repeat that?", ""), ("how long does this take?", "minute"), ("are you a real person?", "made of software"), ("who can read what I write?", "read and forgotten"), ("thanks", "welcome"), ("say it simpler please", self.teacher["cue"])):
            out = self.say(text)
            self.assertEqual(self.last(out, "ask"), ask, text)
            self.assertIn(words, " ".join(item.get("text", "") for item in out["say"]), text)
        out = self.say("just tell me the answer")
        self.assertIn("I would say “", out["say"][0]["text"])
        self.assertEqual((out["shown"], self.last(out, "ask")["question"] != ask["question"]), (0, True))  # It counts for nothing, and the question comes back.
        skipped = self.last(out, "ask")["question"]
        self.assertNotEqual(self.last(self.say("skip this one"), "ask")["question"], skipped)
        self.assertIn("Your place is kept", self.say("I have to stop now")["say"][0]["text"])
        self.assertEqual(self.finish(self.say("go on"))["shown"], 7)

    def test_something_has_really_happened(self):
        """A story from real life is not marked as a wrong answer. In a real case the lesson waits."""
        self.begin("hamlet")
        self.say({"say": "Test me first"})
        out = self.say({"say": "somebody opened our payroll folder last night and i still dont know who it was"})
        if self.last(out, "choices") and out["say"][0]["text"].startswith("Is that your answer"):
            self.assertIn("It has really happened", [item["say"] for item in self.last(out, "choices")["items"]])
        self.assertFalse(any(goal["tries"] for goal in out["goals"]))
        out = self.say({"say": "It has really happened"})
        self.assertIn("Call your service desk or your security team now", out["say"][0]["text"])
        self.assertEqual(self.last(out, "see")["teacher"], "stockmann")
        self.assertFalse(any(goal["tries"] for goal in out["goals"]))

    def test_somebody_in_trouble(self):
        """Whoever tells what has gone wrong gets help from every teacher, whatever the words. A confession is not an answer either."""
        for teacher, said, wanted in (("malvolio", "we just paid 20000 pounds to a scammer", "I already paid. What do I do?"), ("portia", "I just pushed an AWS key to a public repo", "I committed an API key, what now?"),
                                      ("birnam", "my screen is locked and they want bitcoin", "My files are locked and somebody wants money. What do I do?"), ("peer", "I think I clicked on something bad", "I clicked on a link. What now?"),
                                      ("sly", "I think I did something stupid", None)):
            self.begin(teacher)
            out = self.say({"say": said})
            words, offered = out["say"][0]["text"], [item["say"] for item in out["say"][1]["items"]]
            self.assertIn("tell your service desk first", words, (teacher, said))
            self.assertEqual(offered[-1], "It has really happened")
            if wanted:
                self.assertIn(wanted, offered)
                self.assertIn("The answer there:", self.say({"say": wanted})["say"][0]["text"])
        for said in ("they have my password", "my account was hacked"):  # Close enough for an answer, also from a colleague.
            self.begin("peer")
            self.assertRegex(self.say({"say": said})["say"][0]["text"], "Malvolio. The answer there: (?:Report it now|Open the site)")
        self.begin("eliza")
        self.assertIn("tell your service desk first", self.say({"say": "I did something stupid"})["say"][0]["text"])
        for said in ("Please help me quickly", "what have I done", "HELP!", "I need help now", "Hilfe!", "sos"):
            self.begin("portia")
            out = self.say({"say": said})
            self.assertTrue(out["say"][0]["text"].startswith("I am here."), said)
            self.assertEqual(len(out["say"][1]["items"]), 5)
            self.assertIn("Call your bank now", self.say({"say": "I already paid. What do I do?"})["say"][0]["text"])
        self.begin("eliza")
        for said, answer in (("why is it so sure", "AI writes what sounds likely"), ("does it learn from me", "What you type goes to the company")):
            self.assertIn(answer, self.say({"say": said})["say"][0]["text"], said)
        self.begin("malvolio")
        self.assertTrue(self.say({"say": "should I give my manager my password"})["say"][0]["text"].startswith("Nobody gets it"))
        self.say({"say": "Test me first"})
        out = self.say({"say": "Repeat the question"})
        for _ in range(6):  # Every question of his is about something that he would not do. Who has done it hears neither praise nor blame.
            tries = sum(goal["tries"] for goal in out["goals"])
            for said in ("I already pressed yes on one of them", "I used the link and logged in"):
                out = self.say({"say": said})
                self.assertEqual(sum(goal["tries"] for goal in out["goals"]), tries, (said, out["say"][0]))
            ask = self.last(out, "ask") or self.last(self.say({"say": "Repeat the question"}), "ask")
            if not ask:
                break
            out = self.say({"choose": [0]})

    def test_words_that_nobody_knows(self):
        """Whatever somebody types, the teacher says something and nothing breaks."""
        for said in ("zorbing", "xqzt", "???", "42", "...", "语言", "a b c", "the", "🙂"):
            self.begin("malvolio")
            out = self.say({"say": said})
            self.assertTrue(out["say"] and out["say"][0]["text"], said)
            self.say({"say": "Test me first"})
            out = self.say({"say": said})
            self.assertFalse(any(goal["tries"] for goal in out["goals"]), said)

    def test_the_lesson_can_be_wrong(self):
        self.begin()
        self.say({"say": "Test me first"})
        out = self.say({"say": "i think there is a mistake in your question"})
        self.assertIn("a person can correct it", out["say"][0]["text"])
        self.assertFalse(any(goal["tries"] for goal in out["goals"]))

    def test_what_somebody_would_not_do(self):
        """A "no" to an option is not an answer yet, neither a right nor a wrong one."""
        self.begin()
        self.say({"say": "Test me first"})
        out = self.say({"say": "I would never use the link in the mail"})
        self.assertEqual(out["say"][0]["text"], "Not that, then. And what instead?")
        self.assertFalse(any(goal["tries"] for goal in out["goals"]))
        out = self.say({"say": "not the link, I open my own bookmark"})
        self.assertEqual(sum(goal["shown"] for goal in out["goals"]), 1)

    def test_a_plain_yes_or_no(self):
        """After "Do you mean this?" a yes counts and a no does not cost anything."""
        self.begin("cyrano")
        self.say({"say": "Test me first"})
        out = self.say({"say": "the directory"})
        self.assertEqual((out["say"][0]["text"], out["say"][1]["items"][-1]["text"]), ("Do you mean this?", "No"))
        self.assertEqual(self.say({"say": "no"})["say"][0]["text"], "Then say it in other words, or choose one.")
        self.say({"say": "the directory"})
        out = self.say({"say": "yes, exactly"})
        self.assertEqual(sum(goal["shown"] for goal in out["goals"]), 1)
        out = self.say({"say": "ok"})  # Nothing was asked, so the question comes again and nothing is judged.
        self.assertEqual((out["say"][0]["kind"], sum(goal["tries"] for goal in out["goals"])), ("ask", 1))

    def test_one_of_the_offered_questions(self):
        self.begin("cyrano")
        out = self.say({"say": "they want money from me again"})
        offered = [item["say"] for item in self.last(out, "choices")["items"]]
        if len(offered) > 1 and out["say"][0]["text"].startswith("I am not sure"):
            self.assertEqual(self.say({"say": "yes"})["say"][0]["text"], "Which one?")
            answer = next(item["a"] for item in self.company.teachers["cyrano"]["asked"] if item["q"] == offered[1])
            self.assertIn(self.say({"say": "the second one"})["say"][0]["text"], answer)

    def test_a_colleague_answers_only_when_that_is_sure(self):
        """The rows stand for subjects. Somebody from another row answers only when nearly every word fits. Otherwise the question is offered."""
        self.begin()
        out = self.say({"say": "should we pay the ransom?"})
        self.assertIn("That is a question for Alcestis", out["say"][0]["text"])
        for text in ("what is the weather in london", "who won the football yesterday", "my knee hurts when I walk"):
            out = self.say({"say": text})
            self.assertNotIn("That is a question for", out["say"][0]["text"], text)
            self.assertTrue(self.last(out, "choices")["items"], text)

    def test_two_answers_in_two_sentences(self):
        self.begin()
        out = self.say("test me")
        while not self.last(out, "ask")["many"]:
            out = self.say(self.right(self.last(out, "ask")))
        out = self.say("the time and which device it was")
        self.assertIn("I have heard “When it happened, and on which device”. Which one is the other?", out["say"][0]["text"])
        out = self.say("that support closed all the sessions")
        self.assertEqual((out["say"][0]["mood"], out["shown"]), ("right", 6))

    def test_the_teacher_asks_back_and_does_not_guess(self):
        """Every sentence that belongs to an answer is understood as this answer or leads to a question. It never counts as another answer."""
        wrong = [(name, place, text) for name, doc in self.company.teachers.items() for question in doc["lesson"]["questions"] for place, lines in enumerate(question["said"]) for text in lines
                 if (found := clear(choice(text, question["options"], question["said"]))) not in (place, None)]
        self.assertEqual(wrong, [])

    def test_the_lesson_falls_into_thoughts(self):
        self.assertEqual(thoughts("A door is open. It was closed before. Close it. So nobody comes in."), ["A door is open. It was closed before.", "Close it. So nobody comes in."])
        for doc in self.company.teachers.values():
            self.assertEqual(" ".join(thoughts(doc["lesson"]["teach"])), doc["lesson"]["teach"])

    def test_the_scene_by_words(self):
        self.begin()
        out = self.say("test me")
        while self.last(out, "ask"):
            out = self.say(self.right(self.last(out, "ask")))
        scene = self.last(out, "scene")
        names, where = [record["id"] for record in scene["records"]], {record["where"]: record["id"] for record in scene["records"]}
        for text, opened in ((f"open {names[1]}", names[1:2]), ("open the first one", names[:1]), ({"open": names[2]}, names[2:]), ("open all", names), ("show me all of them", names), ("open the open sessions", [where["Open sessions"]]),
                             ("what does the sign-in log say?", [where["Sign-in log"]])):
            self.assertEqual([item["id"] for item in self.say(text)["say"]], opened, text)
        self.assertEqual([item["say"] for item in self.say("hold")["say"][1]["items"]], [f"hold {name}" for name in names])
        self.assertIn("Open the records first", self.say("  ")["say"][0]["text"])
        for wrong in ({"open": "nothing"}, {"move": "jump"}, {"move": "hold", "record": "nothing"}):
            with self.assertRaises(Refused):
                self.say(wrong)

    def test_nonsense_is_refused(self):
        self.begin()
        for message in ({}, {"shout": "x"}, {"say": 5}, {"say": "x" * 1501}, []):
            with self.assertRaises(Refused):
                self.trainings.say(self.number, message)
        self.say("teach me")
        for places in ([], [9], ["A"], "A", [True]):
            with self.assertRaises(Refused):
                self.say({"choose": places})
        for name, way in (("nobody", "talk"), ("puck", "dance")):
            with self.assertRaises(Refused):
                self.trainings.begin(name, way)

    def test_what_somebody_writes_is_forgotten(self):
        self.begin()
        self.say("teach me")
        self.say("My password is rosebud-1941, is that good?")
        self.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.assertNotIn(b"rosebud", b"".join(path.read_bytes() for path in pathlib.Path(self.folder.name).rglob("*") if path.is_file()))

    def test_a_new_lesson_begins_again(self):
        self.begin("puck")
        doc = json.loads(json.dumps(self.company.teachers["puck"]))
        doc["rule"] = "Count what a visitor does, and look again tomorrow."
        doc["edition"] = {**doc["edition"], "number": 2, "note": "A shorter rule."}
        self.book.publish(doc, "lesson", "A shorter rule.", "ana")
        with self.assertRaisesRegex(Refused, "new edition"):
            self.say("teach me")


class Model(Talking):
    """The author model reads what somebody wrote. It never says whether that is right."""

    def ask(self, answer, text):
        self.academy.author = Reader(answer)
        self.begin()
        self.first = self.last(self.say("test me"), "ask")
        return self.say(text)

    def test_it_is_asked_only_when_the_words_are_not_clear(self):
        for text in ("A", "reply and ask whether the mail is real", "What is phishing?", "I have no idea"):
            self.ask([0], text)
            self.assertEqual(self.academy.author.asked, [], text)

    def test_it_says_what_was_meant_and_not_whether_it_is_right(self):
        good = lambda options: [options.index("Open the site from your own bookmark and look there")]
        self.assertEqual(self.ask(good, "the star in my toolbar")["shown"], 1)
        self.assertEqual(self.ask(lambda options: [(good(options)[0] + 1) % 3], "the star in my toolbar")["shown"], 0)
        self.assertEqual(len(self.academy.author.asked), 1)

    def test_it_may_call_it_a_question_or_say_nothing(self):
        self.assertEqual(self.ask("question", "the star in my toolbar")["say"][0]["text"], "That is a good question for a person.")
        self.assertIn("not sure which answer", self.ask(None, "blue")["say"][0]["text"])


class Path(Talking):
    """The page and the talk fill the same list."""

    def answer(self, place, right=True):
        question = self.teacher["lesson"]["questions"][place]
        return self.trainings.did(self.number, {"question": place, "choose": question["correct"] if right else [next(n for n in range(len(question["options"])) if n not in question["correct"])]}, self.chair)

    def open(self, teacher="puck", chair=None):
        self.number, self.teacher, self.chair = self.trainings.begin(teacher, "path", chair)["training"], self.company.teachers[teacher], chair

    def test_the_whole_path(self):
        self.open()
        out = self.answer(0, right=False)
        self.assertEqual((out["right"], out["why"], out["shown"]), (False, "", 0))
        self.assertTrue(self.answer(0, right=False)["why"])  # After two tries the page explains.
        for place in range(4):
            out = self.answer(place)
            self.assertTrue(out["right"] and out["why"] and out["line"])
        self.assertEqual((out["shown"], out["done"]), (4, None))
        play, _ = self.sit("puck", kind="practice", wrong=(1,))
        self.assertFalse(self.trainings.did(self.number, {"play": play})["right"])
        play, _ = self.sit("puck", kind="practice")
        out = self.trainings.did(self.number, {"play": play})
        self.assertTrue(out["done"])
        self.assertEqual(out["say"][0]["text"], self.teacher["talk"]["done"])

    def test_a_play_has_to_belong_to_the_training(self):
        early, _ = self.sit("puck", kind="practice")
        with moved(minutes=5):
            self.open()
            other, _ = self.sit("hamlet", kind="practice")
            bell, _ = self.sit("puck", kind="bell")
            open_ = self.house.begin("puck")["play"]
            for play in (early, other, bell, open_, "pl_nothing"):
                with self.assertRaises(Refused):
                    self.trainings.did(self.number, {"play": play})
            for wrong in ({}, [], {"question": 9, "choose": [0]}, {"question": True, "choose": [0]}, {"question": 0, "choose": ["0"]}, {"question": 0}):
                with self.assertRaises(Refused):
                    self.trainings.did(self.number, wrong)

    def test_what_the_page_has_shown_is_not_asked_again(self):
        self.open()
        self.trainings.say(self.number, {"say": "test me"})
        first = self.last(self.say("go on"), "ask")
        self.answer(first["question"])
        play, _ = self.sit("puck", kind="practice")
        self.trainings.did(self.number, {"play": play})
        out = self.say("Go on")
        while not out["done"]:
            self.assertNotEqual(self.last(out, "ask")["question"], first["question"])
            self.assertIsNone(self.last(out, "scene"))
            out = self.say(self.right(self.last(out, "ask")))
        self.assertEqual(out["shown"], out["of"])

    def test_somebody_changes_from_the_page_to_the_talk(self):
        org, person, chair = self.team()
        self.open(chair=chair)
        self.answer(0), self.answer(1)
        out = self.begin("puck", chair)
        self.assertEqual((out["shown"], out["way"]), (2, "path"))
        self.assertIn("Three things are left", out["say"][1]["text"])
        out = self.finish(self.say("Go on"))
        self.assertEqual(out["shown"], 5)
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM trainings")["n"], 1)
        self.assertEqual(self.begin("puck", chair)["shown"], 0)  # What is done stays done. Who comes back begins a new one.


class Records(Talking):
    def test_what_a_finished_training_closes(self):
        org, person, chair = self.team()
        self.house.assign(org, person, [chair], ["puck"], 7, needs="training", repeat_days=365)
        self.house.assign(org, person, [chair], ["hamlet"], 7)
        for name, owed in (("puck", None), ("hamlet", self.house.assignments(org, chair)[1]["due"])):
            self.begin(name, chair)
            self.assertEqual(self.finish(self.say("test me"))["say"][-1]["exam"], owed)  # The farewell names an exam that is still due.
        rows = {row["teacher"]: row for row in self.house.assignments(org)}
        self.assertTrue(rows["puck"]["done"])
        self.assertIsNone(rows["hamlet"]["done"])  # This one asks for the exam. The list shows the training.
        self.assertTrue(rows["hamlet"]["trained"])
        self.sit("hamlet", chair)
        self.assertTrue({row["teacher"]: row for row in self.house.assignments(org)}["hamlet"]["done"])
        self.assertEqual(self.store.one("SELECT needs, opens FROM assignments WHERE teacher='puck' AND done IS NULL")["needs"], "training")
        self.assertEqual(set(self.house.overview(org)["chairs"][0]["trained"]), {"puck", "hamlet"})
        with self.assertRaises(Refused):
            self.house.assign(org, person, [chair], ["puck"], 7, needs="luck")

    def test_an_exam_is_more_than_a_training(self):
        org, person, chair = self.team()
        self.house.assign(org, person, [chair], ["puck"], 7, needs="training")
        self.sit("puck", chair)
        self.assertTrue(self.house.assignments(org)[0]["done"])

    def test_the_evidence(self):
        org, person, chair = self.team()
        self.begin("stockmann", chair)
        self.finish(self.say("teach me"))
        pack = compliance.pack(self.house, org)["pack"]
        self.assertEqual([(row["chair"], row["teacher"], row["way"], row["edition"]) for row in pack["trainings"]], [(chair, "stockmann", "talk", 1)])
        self.assertIn("training.done", {row["action"] for row in self.store.all("SELECT action FROM ledger")})
        rows = {row["rule"]: row for row in pack["map"]}
        self.assertEqual((rows["gdpr-39"]["trained"], rows["gdpr-39"]["people"]), (0, 1))
        for name in ("polonius", "truffaldino"):
            self.begin(name, chair)
            self.finish(self.say("test me"))
        self.assertEqual({row["rule"]: row for row in compliance.coverage(self.house, org)}["gdpr-39"]["trained"], 1)

    def test_a_training_belongs_to_its_chair(self):
        org, person, chair = self.team()
        self.begin("puck", chair)
        for other in (None, "ch_somebody"):
            with self.assertRaises(Refused):
                self.trainings.say(self.number, {"say": "teach me"}, other)
        with self.assertRaises(Refused):
            self.trainings.view("tr_nothing")

    def test_old_talks_go(self):
        org, person, chair = self.team()
        self.begin("puck", chair), self.begin("puck")
        self.begin("hamlet", chair)
        self.finish(self.say("test me"))
        count = lambda: self.store.one("SELECT COUNT(*) AS n FROM trainings")["n"]
        for days, left in ((1, 3), (3, 2), (91, 1)):
            with moved(days=days):
                self.store.sweep()
                self.assertEqual(count(), left, days)


class Agents(Talking):
    def test_mcp(self):
        tools, caller = Tools(self.academy), Caller()
        text, data = tools.call("talk_to_teacher", {"teacher": "Titania"}, caller)
        self.assertIn(data["training"], text)
        self.number, self.teacher, self.chair = data["training"], self.company.teachers["titania"], None
        text, data = tools.call("talk_to_teacher", {"teacher": "titania", "training": self.number, "say": "Teach me"}, caller)
        self.assertRegex(text, r"A\) .+\nB\) ")
        while not data["done"]:
            step = next(item for item in reversed(data["say"]) if item["kind"] in ("ask", "scene"))
            data = self.play() if step["kind"] == "scene" else tools.call("talk_to_teacher", {"teacher": "titania", "training": self.number, "say": self.right(step)}, caller)[1]
        self.assertIn("The training is done.", tools.call("talk_to_teacher", {"teacher": "titania", "training": self.number, "say": "Thank you"}, caller)[0])
        with self.assertRaisesRegex(Refused, "belongs to Titania"):
            tools.call("talk_to_teacher", {"teacher": "puck", "training": self.number}, caller)

    def test_a_registered_agent(self):
        org, person, _ = self.team()
        chair, _ = self.house.seat_agent(org, person, "Mail sorter", "", CARD)
        self.begin("titania", chair)
        self.assertEqual(self.store.one("SELECT agent, org FROM trainings WHERE id=?", self.number)["agent"], 1)
        self.assertTrue(self.finish(self.say("test me"))["done"])

    def test_a2a(self):
        desk, teacher = Desk(self.academy), self.company.teachers["titania"]

        def send(text, context=None):
            return desk.send({"message": {"parts": [{"text": text}], **({"contextId": context} if context else {})}}, Caller(), teacher)
        self.assertEqual(send("What is a hidden order?")["parts"][1]["data"]["teacher"], "titania")
        out = send("Please train me.")
        self.number, self.teacher, self.chair = out["contextId"], teacher, None
        data = out["parts"][1]["data"]
        while not data["done"]:
            step = next(item for item in reversed(data["say"]) if item["kind"] in ("ask", "scene"))
            data = self.play() if step["kind"] == "scene" else send(self.right(step), self.number)["parts"][1]["data"]
        self.assertEqual(data["shown"], data["of"])

    def test_the_words_for_agents(self):
        self.begin()
        text = spoken(self.say("teach me")["say"])
        for part in (self.teacher["lesson"]["case"], "A) ", "B) ", "C) "):
            self.assertIn(part, text)
        self.assertEqual(later(days=1)[:2], "20")


if __name__ == "__main__":
    unittest.main()
