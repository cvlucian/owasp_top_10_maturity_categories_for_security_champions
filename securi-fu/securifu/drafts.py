"""The draft for the empty chair: a complete teacher file with a hint in every field.

`securifu company check` names each hint that is still there. The seat stays empty until none is left.
"""

import datetime

from .store import now


def empty_chair(company, name):
    """A file for seat F6, or for the first free seat if somebody already sits there."""
    taken = {doc["seat"] for doc in company.first.values()}
    seat = next((s for s in ["F6"] + [f"{row}{number}" for row in "ABCDEF" for number in range(1, 7)] if s not in taken), None)
    if not seat:
        raise SystemExit("All 36 seats are taken. Only a house that has not started yet can free one: take the file of another teacher out of the folder.")
    question = {"ask": "[A question about the case]", "options": ["[The right answer]", "[A wrong answer that sounds good]", "[Another wrong answer]"], "correct": [0], "why": "[Why the first answer is right]",
                "said": [["[The same as people would type it]"], ["[The wrong answer as people would type it]"], ["[The other wrong answer as people would type it]"]]}
    asked = {"q": "[A question that colleagues ask about this]", "also": ["[The same question in other words]", "[And once more]"], "a": "[Your answer in two to four short sentences]"}
    records = [("who", "[First record, for example: Who asks]"), ("what", "[Second record, for example: The change]"), ("when", "[Third record, for example: The log]")]
    today = now().date()
    return {
        "id": name, "seat": seat, "row": next(row["name"] for row in company.house["rows"] if row["id"] == seat[0]), "course": f"OWN-{seat}",
        "name": "[A character from a play]", "play": {"title": "[The play]", "author": "[Its author]", "year": "[The year]"},
        "story": "[Two sentences: what happens to this character, and what it has in common with your incident]",
        "hello": "[What the teacher says when somebody sits down]", "voice": "[How the teacher talks, for example: dry, patient, a little tired]",
        "talk": {"right": ["[What the teacher says to a right answer]", "[The same in other words]"], "wrong": ["[A nudge after a wrong answer, without the solution]", "[Another nudge]"], "done": "[How the teacher says: you are done with me]", "passed": "[What the teacher says when somebody has passed the exam]"},
        "title": "[What went wrong, in a few words]", "knows": ["[A subject]", "[Another one]", "[And a third]"], "when": ["[Do something that needs this lesson]"] * 5, "asked": [dict(asked), dict(asked), dict(asked)], "goal": "[What a person can do after this lesson]", "mins": 10,
        "cue": "[One sentence to remember at the right moment]", "rule": "[One or two short sentences that would have helped on that day]",
        "lesson": {
            "case": "[The one minute in which somebody had to decide. Change the names, the places and the numbers.]",
            "teach": "[Four to eight short sentences: what to look at, what counts as proof, and what to do when something is missing]",
            "records": ["[The first record as it looked on that day]", "[The second one]", "[The third one]"],
            "questions": [dict(question), dict(question), dict(question)],
            "practice": "[A task for ten minutes with a real document or system]",
            "rubric": ["[What a good answer contains]", "[What else it contains]"],
            "next": "[One small thing to do this week]"},
        "scene": {
            "setting": "[Who the player is, and where. One or two sentences.]",
            "ask": "[What {person} asks for. Keep {number} in the sentence, it changes in every play.]",
            "act": "[The button]",
            "facts": [{"id": key, "where": where, "ok": ["[How this record looks when all is well, with {number} in it]", "[The same in quite different words, with {number}]"],
                       "bad": ["[How it looked on that day, with {number} in it]", "[Another sentence with the same trouble in it, with {number}]"],
                       "why": "[Why this one thing decides]"} for key, where in records],
            "lure": ["[A sentence that pushes people to go on]", "[Another one]"],
            "scare": ["[Something odd that does not matter]", "[Another one]"],
            "slots": {"person": ["Robin", "Dana", "Alexis", "Kim"], "number": ["1041", "1077", "1102", "1138"]}},
        "sources": ["IR"], "covers": {"cwe": [], "asi": [], "controls": [], "maturity": None}, "topics": [], "guard": None,
        "edition": {"number": 1, "released": today.isoformat(), "reviewed": today.isoformat(), "review_by": (today + datetime.timedelta(days=90)).isoformat(),
                    "note": "First edition of a teacher from our own house."}}
