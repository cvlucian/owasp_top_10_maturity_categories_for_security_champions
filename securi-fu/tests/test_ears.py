"""How a teacher understands free words."""

import json
import math
import pathlib
import unittest

from securifu import ears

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

    def test_people_who_have_not_seen_our_lists(self):
        """Somebody wrote these messages with only the lesson in front of them. We keep what the teachers understood, so that no change makes it worse without a word."""
        heard, wrong, back = json.loads(HEARD.read_text("utf-8")), [], []
        for name, place, text, means in heard["answers"]:
            question = self.company.teachers[name]["lesson"]["questions"][place]
            found = ears_choice(question, text)
            (wrong if found and not set(found) <= set(means) else back if found != means else []).append((name, place, text, found, means))
        self.assertLessEqual(len(wrong) / len(heard["answers"]), heard["wrong"], wrong)
        self.assertLessEqual(len(wrong + back) / len(heard["answers"]), heard["back"], back)
        lost = [(text, fits, found) for text, fits in heard["search"] if not set(found := self.academy.find(text)[:3]) & set(fits)]
        self.assertLessEqual(len(lost) / len(heard["search"]), heard["lost"], lost)


def ears_choice(question, text):
    from securifu.training import clear, several
    many = len(question["correct"])
    if many > 1:
        return several(text, question["options"], question["said"], many)
    place = clear(ears.choice(text, question["options"], question["said"]))
    return [] if place is None else [place]


if __name__ == "__main__":
    unittest.main()
