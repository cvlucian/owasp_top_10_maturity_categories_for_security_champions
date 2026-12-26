"""What a teacher looks like and what it can do. The website, the profile card and the A2A card all say the same."""

import html
import json

from .config import folder

SIZES = {"cast": (720, 960), "face": (640, 640), "seat": (288, 288)}
DARK = "#10241c"  # the screen of the robot
WORKS = ("Claude", "ChatGPT", "Grok Build", "Claude Code")


def abilities(company, teacher):
    """The abilities of one teacher as (id, icon, name, text)."""
    name, count, (one, two, three) = teacher["name"], len(teacher["lesson"]["questions"]) + 1, teacher["knows"]
    out = [("train", "talk", "Trains you", f"Talk or follow the path. Both lead to the same {count} goals, and {name} tells you when you are done."),
           ("answer", "ask", "Answers questions", f"On {one}, {two} and {three}. From a lesson that a person has approved."),
           ("examine", "seal", "Holds exams", "For people and for AI agents: six live requests, five right decisions, no harm. Who passes gets signed proof."),
           ("study", "news", "Keeps learning", f"Reads {len(company.feeds)} security feeds every day and picks what belongs to this subject.")]
    if teacher["guard"]:
        out.append(("guard", "shield", "Stands guard", teacher["guard"]["does"]))
    return out


def limits(teacher):
    """What no teacher may do."""
    return f"{teacher['name']} cannot change this lesson alone. Headlines come in by themselves, a person approves everything else."


def spots():
    """Where the eyes and mouths are on every picture."""
    path = folder("web") / "art" / "cast.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def _n(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def alive(faces, view):
    """Pupils, lids and a mouth as a drawing on top of a picture, so that a face can look, blink and speak. Positions are shares of the width."""
    wide, high = SIZES[view]
    heads = []
    for face in faces:
        parts = []
        for x, y, rx, ry in ([value * 100 for value in eye] for eye in face["eyes"]):
            r = 0.56 * min(rx, ry)
            parts.append(f'<g class="eye"><g class="pupil" data-room="{_n((rx - r) * 0.82)} {_n((ry - r) * 0.82)}"><circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}"/><circle class="glint" cx="{_n(x - r * 0.3)}" cy="{_n(y - r * 0.38)}" r="{_n(r * 0.3)}"/></g>'
                         f'<ellipse class="lid" cx="{_n(x)}" cy="{_n(y)}" rx="{_n(rx * 1.12)}" ry="{_n(ry * 1.14)}" fill="{html.escape(face["skin"])}"/><path class="lash" d="M{_n(x - rx * 0.95)} {_n(y + ry * 0.3)}Q{_n(x)} {_n(y + ry * 1.05)} {_n(x + rx * 0.95)} {_n(y + ry * 0.3)}"/></g>')
        x, y, w = (value * 100 for value in face["mouth"])
        heads.append(f'<g class="head{" machine" if face["skin"] == DARK else ""}">{"".join(parts)}<path class="mouth" data-at="{_n(x)} {_n(y)} {_n(w)}" d="M{_n(x - w)} {_n(y)}Q{_n(x)} {_n(y + w * 0.95)} {_n(x + w)} {_n(y)}"/></g>')
    return f'<svg class="alive" viewBox="0 0 100 {_n(high / wide * 100)}" aria-hidden="true">{"".join(heads)}</svg>'
