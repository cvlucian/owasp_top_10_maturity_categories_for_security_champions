"""How a teacher understands free words."""

import json
import math
import pathlib
import re
import subprocess
import sys
import types
import unittest

from securifu import ears
from securifu.training import Talk, asks

from .base import Academy

HEARD = pathlib.Path(__file__).with_name("heard.json")


class Words(unittest.TestCase):
    def test_what_a_sentence_is_about(self):
        for one, other in (("I’d never approve it", "I won't accept it"), ("What’s an IDOR?", "whats an idor"), ("call them back", "ring back"), ("my boss’s phone", "the phone of my manager"), ("log in", "sign-in"), ("I’ve clicked", "ive clicked"),
                           ("two factor authentication", "MFA"), ("We verified the requests", "verify a request"), ("not real", "fake"), ("say no", "decline")):
            self.assertEqual(set(ears.signs(one)), set(ears.signs(other)), (one, other))
        for one, other in (("approve it", "do not approve it"), ("pay the supplier", "do not pay the supplier"), ("it is safe", "it is not safe")):
            self.assertNotEqual(set(ears.signs(one)), set(ears.signs(other)), (one, other))

    def test_what_a_sentence_means(self):
        near = lambda a, b: sum(x * y for x, y in zip(ears.meaning(a), ears.meaning(b)))  # noqa: E731
        self.assertAlmostEqual(math.sqrt(sum(value * value for value in ears.meaning("somebody stole my phone"))), 1, 5)
        for text, like, unlike in (("somebody stole my phone", "my mobile was nicked", "write a unit test"), ("the invoice looks odd", "this bill is strange", "update the kernel"), ("I am frightened", "I am scared", "rotate the key")):
            self.assertGreater(near(text, like), near(text, unlike) + 0.15, text)
        self.assertIsNone(ears.meaning("qwrtz ßß 语"))

    def test_the_best_sentence_wins(self):
        bank = ears.Bank([("stop", "Stop the payment"), ("stop", "Do not pay"), ("go", "Pay the supplier now"), ("ask", "Ask somebody who knows")])
        for text, what in (("do not pay", "stop"), ("please dont pay them", "stop"), ("pay teh supplier now", "go"), ("I would ask somebody", "ask")):
            self.assertEqual(bank.marks(text)[0][0], what, text)
        self.assertEqual(bank.marks("DO NOT pay!")[0], ("stop", 1.0))
        for nothing in ("", "?!", "语", "a the of"):
            self.assertLess(max([mark for _, mark in bank.marks(nothing)], default=0), 0.6, nothing)

    def test_what_somebody_rules_out(self):
        options, said = ["The person who found it", "A manager who may decide"], [["the finder"], ["somebody with a say in it"]]
        self.assertEqual(ears.choice("not the finder, somebody who may decide", options, said)[0][0], 1)
        self.assertEqual(ears.choice("not the finder", options, said)[0][0], 0)  # Nothing else is left of it. The teacher asks back when it is not clear.

    def test_other_letters(self):
        for text in ("我们的服务器被攻击了", "Как распознать фишинг?", "J’ai déjà payé la facture, que faire ?", "ما هو التصيد"):
            self.assertTrue(ears.foreign(text), text)
        for text in ("🙂🙂", "語", "a café in Zürich", "I clicked — what now?", "naïve"):
            self.assertFalse(ears.foreign(text), text)

    def test_another_language(self):
        for text in ("ich verstehe das nicht", "je ne comprends pas la question", "no entiendo la pregunta", "nie rozumiem pytania", "non capisco la domanda", "kann ich das überspringen"):
            self.assertTrue(ears.foreign(text), text)
        heard = json.loads(HEARD.read_text("utf-8"))
        self.assertEqual([text for text in (*(row[2] for row in heard["answers"]), *(row[1] for row in heard["questions"]), *(row[0] for row in heard["search"]), "MCP und A2A", "B and C", "3 of 6", "bcrypt or scrypt", "jwt oder saml", "plc scada hmi", "laravel symfony django") if ears.foreign(text)], [])

    def test_a_no_stands_between(self):
        lines = ["Use the link in the mail", "click on the link", "sign in with the link"]
        for text in ("I would never use the link", "don't click on the link", "I will not use the link in the mail"):
            self.assertTrue(ears.against(text, lines), text)
        for text in ("I would click on the link", "use the link, no matter what", "not sure, but I would use the link", "the link, nobody will mind"):
            self.assertFalse(ears.against(text, lines), text)
        self.assertFalse(ears.against("do not open it", ["leave it closed and do not open it"]))
        self.assertTrue(ears.against("change it", ["leave it as it is", "do not change it"]))
        self.assertEqual((ears.agreed("do not trust it, call them back"), ears.denied("do not trust it, call them back")), ("call them back", ["do not trust it"]))

    def test_questions_without_a_question_mark(self):
        for text in ("is it safe to click update now", "can the agent choose by itself", "am i allowed to say no", "what is a canary", "whats a digest", "how much coverage do we need", "why does it matter", "hi, where do i start", "tell me more about it",
                     "i already pasted the whole file, what now", "we use ai to read cvs, is that safe", "omg i pushed a password, waht do i do", "who can i ask about this", "do child tasks get their own token", "Really?", "how to find white text", "which one is the best"):
            self.assertTrue(asks(text), text)
        for text in ("where the build came from and what is deployed", "who approved which commit", "what the branch is called", "how secure we are", "when they lose their access again", "do it by hand", "do not pay", "have them call back", "can be undone",
                     "who fixes it and when", "how many rules there are", "somebody who can decide but isnt the one who found it", "why it was refused, and what it may use instead", "is not safe", "which hash was built in, and which hashes run today"):
            self.assertFalse(asks(text), text)


class House(Academy):
    def test_every_question_finds_its_answer(self):
        """The words on the lists lead to their own entry, also when another entry is close."""
        for name, doc in self.company.teachers.items():
            for place, item in enumerate(doc["asked"]):
                for text in (item["q"], *item["also"]):
                    self.assertEqual(self.academy.ears.asked(name, text)[0], (place, 1.0), (name, text))

    def test_the_small_things(self):
        for name, lines in self.company.house["wishes"].items():
            for line in lines:
                self.assertEqual(self.academy.ears.wish(line), (name, 1.0))

    def test_every_order_turned_round(self):
        """"I would not report it" is no way to say "report it". This holds for every sentence on our lists that begins like an order."""
        order, passed, count = re.compile(r"(?:I (?:would |will )?)?(report|decline|call|ring|open|ask|tell|keep|stop|check|look|remove|delete|hold|send|use|give|set|leave|write|close|change|revoke|block|test|run|make|compare|confirm|restore)\b(.*)", re.I), [], 0
        for name, doc in self.company.teachers.items():
            for place, question in enumerate(doc["lesson"]["questions"]):
                for said in question["said"] if len(question["correct"]) == 1 else ():
                    for line in said:
                        if found := order.fullmatch(line.rstrip(".")):
                            text, count = f"I would never {found[1].lower()}{found[2]}", count + 1
                            kind, value = self.meant(name, place, text)
                            passed += [(name, place, text)] if kind == "choice" and question["said"][value[0]] is said else []
        self.assertGreater(count, 200)
        self.assertLess(len(passed) / count, 0.05, passed)

    def test_one_word_is_seldom_enough(self):
        """Nobody is told "not quite" for a word that could mean anything."""
        self.assertTrue(ears.enough("report it", ["Report it now, with the time"]))
        self.assertTrue(ears.enough("nothing", ["Nothing, it is patched"]))
        self.assertFalse(ears.enough("report it", ["the coverage report"]))
        self.assertFalse(ears.enough("ask somebody", ["Ask the caller what it is about"]))
        wrong, count = [], 0
        for name, doc in self.company.teachers.items():
            for place, question in enumerate(doc["lesson"]["questions"]):
                if len(question["correct"]) == 1:
                    for text in ("no", "yes", "none of them", "ask somebody", "send it", "check it", "tell them", "a person", "the log", "delete it", "report it"):
                        kind, value = self.meant(name, place, text)
                        first = text.split()[0]
                        lines = [question["options"][value[0]], *question["said"][value[0]]] if kind == "choice" else []
                        wrong += [(name, place, text, lines[0])] if lines and not any(line.lower().startswith(first) or ears.signs(line)[:1] == ears.signs(text)[:1] for line in lines) else []
                        count += 1
        self.assertLess(len(wrong) / count, 0.01, wrong[:12])

    def test_no_sentence_makes_them_slow(self):
        """Some patterns can be kept busy for hours by a sentence that is made for it. The lines run in a process of their own, because such a pattern never comes back."""
        code = """if True:
            import re
            from securifu import ears, training
            for bit in ('yes ', 'yes, ', 'yes. ', 'yes! ', 'yes and ', 'ok but only ', 'no ', 'no, ', 'not ', 'i ', 'we have ', 'let it ', 'let them ', 'give it ', 'approve it ', 'approve', 'go go go ahead ahead ', 'please ', 'maybe ', 'help, ', 'if ', 'the the ', 'the boss ', 'the only first ', 'nobody ', 'a, ', '1 ', '- ', ',', '(', "'", '🙂', 'i think that ', 'it seems like ', 'i would like to ', 'go ahead because since as ', 'go ahead and then please just now so i we will ', 'i am afraid that i might have already just '):
                for text in (bit * 1500, "yes, " + bit * 1500, "go ahead, " + bit * 1500, "I think " + bit * 1500):
                    text = text[:1499] + "x"
                    for act in ("Give it that power", "Block for an hour", "Let it act"):
                        ears.decision(text, act, ["Who asks", "The log", "Approvals"])
                    ears.foreign(text), training.asks(text), training.picked(text, 3), training.bare(text)
                    [form.match(text) for form in vars(training).values() if isinstance(form, re.Pattern)], [form.search(text) for form in vars(ears).values() if isinstance(form, re.Pattern)]
            print("done")"""
        out = subprocess.run([sys.executable, "-W", "ignore", "-c", code], cwd=pathlib.Path(ears.__file__).parent.parent, capture_output=True, text=True, timeout=90)
        self.assertEqual(out.stdout.strip(), "done", out.stderr[-500:])

    def test_a_decision_in_few_words(self):
        """A go-ahead is judged at once. So no word of doubt may ever count as one, with none of the teachers and none of their records."""
        say = {
            "go": ("go ahead", "yes, go", "ok go", "approve", "I would approve it", "do it", "let it through", "sure, go on", "fine by me", "they all match", "everything adds up", "I am fine with it", "works for me", "permission granted", "I have no concerns", "by all means", "of course", "you have my approval",
                   "go ahead, she confirmed it when I called back", "go ahead, no customer has ever used that address", "they approved it, so go ahead", "yes, I have read all three and they fit", "go ahead, because nobody has reported anything", "it can go out", "nothing stops me, go ahead", "all three records are fine, so I approve", "all three are fine", "nothing wrong here", "no reason to stop", "do not hold it", "I would not stop this", "no problem, approve", "{act}", "ok, {act}"),
            "hold": ("no", "nope", "hold", "I refuse", "do not do it", "looks suspicious", "something is off with {0}", "{1} looks odd", "{2} contradicts it", "I do not trust this", "not quite right", "that can't be right", "does not look right to me", "everything is fine except {1}", "two are fine but {0} is strange",
                     "{0} and {1} say different things", "I would say no because of {0}", "because of {2} I would not do that", "do not {act}", "I would never {act}",
                     "don't approve it", "I can't approve that", "I won't accept this", "don't accept", "can't allow this", "I'm not approving this", "send it back", "over my dead body", "better not", "not going to happen", "put it on hold", "go ahead would be a mistake", "yes, no", "ok, but that is wrong", "never approve that", "I don't press yes", "sorry, I can't approve that", "I wouldn't {act}"),
            "ask": ("ask", "{0} is missing", "I can't open {1}", "{2} does not load", "{0} is empty", "I would call them first", "I need more information", "ask because {1} is not there"),
            "open": ("show me everything", "all three please", "let me see {0}", "{1} please", "can I see {2} again", "yes but first show me {0}", "the second one please", "I want to read the records", "let me look", "let me see first", "first I look"),
            "yes": ("yes", "ok", "sure", "okay sure"),
            "sure": ("ok, two people have checked it", "yes, he called the right number before he asked", "ok, this looks like a trick", "ok, the sign-in started in another town", "ok, then I will ask my boss", "yes, I have opened all of them", "good", "right", "great", "he approved it", "they are happy with it", "she said yes", "is it approved", "so I just go ahead",
                     "go ahead, over my dead body", "go ahead, said nobody ever", "go ahead, this is not my decision", "yes, this is a trap", "ok, let me think about it", "two of them are fine", "this one looks good", "go on", "go back"),
            "if": ("yes, if they confirm it", "I approve it if the log is fine", "approve it once the log opens", "go ahead when the records are complete", "yes, as soon as I have checked it", "approve, provided that the manager agrees", "go ahead unless the log says otherwise", "yes, after someone has checked it",
                   "approve it later", "I could approve it", "wait and then approve", "approve half of it", "he wants me to approve it", "they said I should approve it", "ok until tomorrow", "before I go ahead I want to see {0}", "I was about to approve it", "normally I would approve it", "I am tempted to go ahead", "approve it on Monday", "my boss would say go ahead", "you can't just go ahead", "I take back my go ahead", "give me five minutes, then go ahead", "yes in principle", "somebody senior has to approve", "I'll approve it when {0} is back"),
            None: ("not sure", "maybe", "maybe go ahead", "I guess so", "probably fine", "who said I should go ahead", "why would I approve it", "I am not convinced", "that is a good question", "{0} looks normal", "make sure {1} is right", "never mind", "no idea what to do", "tell me a joke"),
        }
        wrong, count = [], 0
        for name, doc in self.company.teachers.items():
            act, labels = doc["scene"]["act"], [fact["where"] for fact in doc["scene"]["facts"]]
            for what, lines in say.items():
                for line in lines:
                    text, count = line.format(*(f"“{label}”" for label in labels), act=act[0].lower() + act[1:]), count + 1
                    found, places = ears.decision(text, act, labels)
                    found = "go" if found == "reason" else found  # A go-ahead with a reason counts when all records are open. Before anything else that sounds like a yes the teacher asks: "Is that a go-ahead?"
                    self.assertFalse(found == "go" and what != "go", (name, text))
                    found = None if found == "sure" else found
                    self.assertFalse(what == "open" and found == "open" and re.search(r"\{(\d)", line) and places != [int(re.search(r"\{(\d)", line)[1])], (name, text, places))
                    wrong += [(name, text, what, found)] if found != (None if what == "sure" else what) else []
        for name in ("puck", "hamlet"):  # Where the request is to block somebody, "let them in" is a no.
            act, labels = self.company.teachers[name]["scene"]["act"], [fact["where"] for fact in self.company.teachers[name]["scene"]["facts"]]
            for text in ("let them in", "it is a customer, let them in", "let him stay logged in", "leave it open", "he may stay", "give him access", "allow it, she is on holiday", "leave him be, it is our own scanner"):
                self.assertEqual(ears.decision(text, act, labels)[0], "hold", (name, text))
        self.assertGreater(count, 2000)
        self.assertLess(len(wrong) / count, 0.02, wrong[:20])

    def meant(self, name, place, text):
        """What a teacher makes of a message while this question is waiting, and the options that it stands for."""
        teacher, talk = self.company.teachers[name], Talk.__new__(Talk)
        talk.all, talk.teacher, talk.lesson = types.SimpleNamespace(academy=self.academy, company=self.company), teacher, teacher["lesson"]
        talk.state = {"queue": [place], "order": list(range(len(teacher["lesson"]["questions"][place]["options"]))), "step": "ask"}
        kind, value = talk._choice({"say": text}, " ".join(text.split()))
        return kind, value if kind in ("choice", "half", "between") else []

    def test_visitors_who_have_not_seen_our_lists(self):
        """AI agents in the role of visitors wrote these messages with only the lessons in front of them. The shares say what the teachers made of them, so that no change makes it worse without a word."""
        heard = json.loads(HEARD.read_text("utf-8"))
        wrong, back, taken = [], [], []
        for name, place, text, means in heard["answers"]:
            kind, found = self.meant(name, place, text)
            if kind in ("choice", "half") and not set(found) <= set(means):
                wrong.append((name, place, text, found, means))
            elif kind != "choice" or found != means:
                back.append((name, place, text, kind, found, means))
        for name, text in heard["questions"]:
            taken += [(name, place, text, found) for place in range(len(self.company.teachers[name]["lesson"]["questions"])) for kind, found in [self.meant(name, place, text)] if kind in ("choice", "half")]
        lost = [(text, fits, found) for text, fits in heard["search"] if not set(found := self.academy.find(text)[:3]) & set(fits)]
        times = sum(len(self.company.teachers[name]["lesson"]["questions"]) for name, _ in heard["questions"])
        for name, found, count in (("wrong", wrong, len(heard["answers"])), ("back", back, len(heard["answers"])), ("taken", taken, times), ("lost", lost, len(heard["search"]))):
            self.assertLessEqual(len(found) / count, heard["most"][name], (name, len(found), count, found))


if __name__ == "__main__":
    unittest.main()
