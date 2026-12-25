"""Rosencrantz seals an approval to one exact version of your files.

  securifu guard rosencrantz key ana.key                                             a key for the person who approves
  securifu guard rosencrantz seal --key ana.key --by Ana --what "release 4.2" dist   seal what was reviewed
  securifu guard rosencrantz check --trust ana.key.pub dist                          compare before the release

The seal is an in-toto statement in a DSSE envelope, so other tools can read it. It names every file, folder and
link with its digest, type and mode. One changed letter, one new file or one missing file breaks it.

A second person approves with the same command, a key of their own and --trust ana.key.pub. Rosencrantz shows
what they sign. He leaves out two things: a .git folder directly in what you seal, and the seal itself. The
signed text names both, and every check says so.
"""

import collections
import datetime
import hashlib
import json
import os
import pathlib

from .common import CannotRun, Report, common_options, count, envelope, finish, inventory, key_name, load, moment, new_key, opened, plain, public_key, save, stamp

KIND, FORM = "application/vnd.in-toto+json", "https://in-toto.io/Statement/v1"
APPROVAL = "https://securi.foo/ns/approval/v1"
FIELDS = {"by", "what", "author", "left_out", "at", "until"}


def named(path):
    """The name of a path in the seal: counted from the current folder, or in full when it lies elsewhere."""
    path, here = os.path.abspath(path), os.getcwd()
    return (os.path.relpath(path, here) if pathlib.Path(path).is_relative_to(here) else path).replace(os.sep, "/")


def everything(paths, leave, report=None):
    """The subject of the statement: everything below the paths by its name. And the links that lead out of them."""
    out, away, hidden = {}, [], [os.path.realpath(path) for path in leave]
    starts = [os.path.realpath(path) for path in map(os.path.abspath, paths) if not os.path.islink(path)]  # Of a link, only the link is in the list.
    for start in paths:
        if not os.path.lexists(start):
            raise CannotRun(f"{start} does not exist.")
        for name, entry in inventory(start, leave, report).items():
            path = os.path.join(start, name)
            label, (kind, mode, value) = named(path), entry or ("unread", "", "")
            out[label] = {"name": label, "digest": {"sha256": value if kind == "file" else hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()},
                          "annotations": {"type": kind, **({"mode": mode} if mode else {}), **({"target": value} if kind == "link" else {})}}
            goal = pathlib.Path(os.path.realpath(path)) if kind == "link" else None
            if goal and (not goal.exists() or not any(goal.is_relative_to(place) for place in starts) or any(goal.is_relative_to(place) for place in hidden)):
                away.append(label)
    return dict(sorted(out.items())), away


def written(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def statement(payload):
    """The approval in a payload, when it has exactly our form."""
    try:
        doc = json.loads(payload)
        about, subject = doc["predicate"], {item["name"]: item for item in doc["subject"]}
        good = written(doc) == payload and set(doc) == {"_type", "subject", "predicateType", "predicate"} and doc["_type"] == FORM and doc["predicateType"] == APPROVAL and len(subject) == len(doc["subject"]) \
            and all(set(item) == {"name", "digest", "annotations"} and isinstance(item["annotations"], dict) for item in doc["subject"]) \
            and set(about) == FIELDS and isinstance(about["left_out"], list) and all(isinstance(value, str) for value in (*about["left_out"], *(about[key] for key in FIELDS - {"left_out"})))
    except (ValueError, KeyError, TypeError, RecursionError):
        good = False
    if not good:
        raise CannotRun("This is no approval, or it comes from an older version. Ask for a new one.")
    return doc, about, subject


def describe(about, subject, place):
    rows = [("What", about["what"]), ("Approved by", about["by"]), ("Author", about["author"] or "not named"), ("From", about["at"]), ("Until", about["until"]), ("Covers", f"{count(len(subject), 'file, folder or link', 'files, folders and links')}, first {', '.join(list(subject)[:3])}"), ("Left out", ", ".join(about["left_out"]) or "nothing")]
    return f"{place}\n" + "\n".join(f"  {name + ':':<13}{plain(value, 200)}" for name, value in rows)


def options(parser):
    parser.add_argument("action", choices=("key", "seal", "check", "show"), help="make a key, seal files, check a seal, or show it")
    parser.add_argument("paths", nargs="*", help="the files and folders that belong together. key: the name of the new key")
    parser.add_argument("--seal", default="approval.seal.json", help="the seal file")
    parser.add_argument("--key", help="seal: the private key of the person who approves")
    parser.add_argument("--by", default="", help="seal: who approves")
    parser.add_argument("--what", default="", help="seal: what exactly is approved. check: refuse a seal for something else")
    parser.add_argument("--author", default="", help="seal: who made the change. The same person cannot approve it")
    parser.add_argument("--days", type=int, default=7, help="seal: how long the approval counts, or may count when you are the second person")
    parser.add_argument("--trust", action="append", default=[], help="check: public keys whose approval counts. seal: add your name to an approval that one of them has signed")
    parser.add_argument("--need", type=int, default=1, help="check: how many of these keys must have signed")
    common_options(parser)


def run(args):
    if args.action == "key":
        if len(args.paths) != 1:
            raise CannotRun("Name one file for the new key.")
        public = new_key(args.paths[0])
        print(f"{args.paths[0]} is the private key. Keep it away from the pipeline and from agents.\n{public} is the public key. Give it to everyone who checks.\n{key_name(public_key(public))}")
        return 0
    place = pathlib.Path(args.seal)
    if args.action == "seal":
        return seal(args, place)
    keys = {key_name(public_key(path)): path for path in args.trust}
    payload, good = opened(load(place, "seal"), KIND, [public_key(path) for path in args.trust])
    _, about, subject = statement(payload)
    if args.action == "show":
        print(describe(about, subject, place) + "\n  Nobody has checked the signatures here.")
        return 0
    if not args.trust or args.need < 1:
        raise CannotRun("Name the public key of the person who may approve with --trust. --need is 1 or more.")
    if not args.paths:
        raise CannotRun("Name the files or folders that you want to release.")
    report, what, good = Report("rosencrantz", "Rosencrantz"), plain(about["what"], 100), set(good)
    fix = "Ask for a new review of the whole change."
    if len(good) < args.need:
        report.add("no-valid-signature", "high", f"The seal has {count(len(good), 'signature')} from people you trust. You asked for {args.need}.", str(place), fix="Stop. Ask the person who should have approved.", cwe="CWE-347")
    if args.what and args.what != about["what"]:
        report.add("other-approval", "high", f"The approval is for something else: {what}.", str(place), fix="Ask for an approval of this release.", cwe="CWE-345")
    if moment(about["until"]) < datetime.datetime.now(datetime.timezone.utc):
        report.add("too-old", "high", f"The approval ended on {plain(about['until'], 30)}.", str(place), fix="Ask for a new review.", cwe="CWE-613")
    if not set(about["left_out"]) <= {named(place), *(named(os.path.join(path, ".git")) for path in args.paths)}:
        report.add("other-approval", "high", f"The approval leaves out other things than this check: {', '.join(about['left_out'])}.", str(place), fix="Check from the same folder, with the same paths and the same --seal as the person who approved.", cwe="CWE-345")
        about["left_out"] = []
    today, away = everything(args.paths, {os.path.abspath(name) for name in about["left_out"]}, report)
    report.looked = len(today)
    changed = {name for name in (*today, *subject) if today.get(name) != subject.get(name)}

    def kind(item):
        return item["annotations"].get("type") if item else ""
    above = {name: [str(parent) for parent in pathlib.PurePosixPath(name).parents] for name in changed}
    whole, inside = {name for name in changed if kind(today.get(name)) != kind(subject.get(name))}, collections.Counter(parent for parents in above.values() for parent in parents)
    for name in sorted(changed):
        now, was = today.get(name), subject.get(name)
        if kind(now) == "unread" or whole.intersection(above[name]):
            continue  # It has a line already, or the line for a folder above it stands for everything in there.
        if not was or not now:
            text = ("This was not there when the approval was given." if now else "This was approved and is missing now.") + (f" It is a folder with {count(inside[name], 'thing')} in it." if inside[name] else "")
            report.add("new-file" if now else "missing-file", "high", text, name, fix=fix, cwe="CWE-345")
            continue
        a, b = was["annotations"], now["annotations"]
        text = f"This is a {kind(now)} now, and a {kind(was)} was approved." if kind(now) != kind(was) else f"The mode is {b.get('mode')} now, and {a.get('mode')} was approved." if a.get("mode") != b.get("mode") else \
            f"This link leads to {b['target']} now." if b["type"] == "link" else "This file has changed since the approval."
        report.add("changed-file", "high", text, name, fix=fix, cwe="CWE-345")
    for name in away:
        if name not in changed:
            report.add("changed-file", "high", "This link leads to something that the approval does not cover.", name, fix=fix, cwe="CWE-345")
    if not report.findings and not report.unread:
        report.note(f"Approved by {plain(about['by'], 80)} until {about['until']}: {what}. Signed with {' and '.join(path for name, path in keys.items() if name in good)}.")
    if about["left_out"]:
        report.note(f"The approval does not cover: {', '.join(about['left_out'])}.")
    return finish(report, args)


def seal(args, place):
    by, what, author, now = args.by.strip(), args.what.strip(), args.author.strip(), datetime.datetime.now(datetime.timezone.utc)
    if not (args.key and by and what and args.paths):
        raise CannotRun("A seal needs --key, --by, --what and the files.")
    if not 1 <= args.days <= 90:
        raise CannotRun("An approval counts for 1 to 90 days.")
    left = [path for path in (os.path.abspath(place), *(os.path.abspath(os.path.join(path, ".git")) for path in args.paths)) if path == os.path.abspath(place) or os.path.lexists(path)]
    subject, away = everything(args.paths, set(left))
    left = sorted({named(path) for path in left if any(pathlib.Path(path).is_relative_to(os.path.abspath(start)) for start in args.paths)})
    odd = [name for name, item in subject.items() if item["annotations"]["type"] == "pipe or device"]
    if away or odd:
        raise CannotRun(f"{plain((away or odd)[0], 200)} is a {'link to something that you do not seal. Seal this as well, or put a copy in its place' if away else 'pipe or a device. Take it out'}.")
    if named(args.key) in subject:
        raise CannotRun(f"Your private key {args.key} lies in what you want to seal. Move it away.")
    if len(subject) < 2 and not any(item["annotations"]["type"] == "file" for item in subject.values()):
        raise CannotRun("There are no files to seal.")
    mine = {"_type": FORM, "subject": list(subject.values()), "predicateType": APPROVAL, "predicate": {"by": by, "what": what, "author": author, "left_out": left, "at": stamp(now), "until": stamp(now + datetime.timedelta(days=args.days))}}
    if not os.path.lexists(place):
        if args.trust:
            raise CannotRun(f"There is no approval {place} yet. Leave --trust out to give the first one.")
        same(author, by)
        save(place, envelope(KIND, written(mine), args.key))
        print(describe(mine["predicate"], subject, f"{place} is sealed."))
        return 0
    doc = load(place, "seal")
    payload, good = opened(doc, KIND, [public_key(path) for path in args.trust])
    theirs, about, covered = statement(payload)
    print(describe(about, covered, f"{place} is here already."))
    if not args.trust:
        raise CannotRun("Nothing was signed. To add your name to it, use --trust with the public key of the first person. For a new approval, move this one away.")
    if not good:
        raise CannotRun("Nobody you trust has signed it, so nothing was signed. Your name would stand under the words of a stranger.")
    if author and author.casefold() != about["author"].casefold():
        raise CannotRun("It names another author, so nothing was signed.")
    same(about["author"], by)
    if theirs != {**mine, "predicate": {**mine["predicate"], **{key: about[key] for key in ("by", "author", "at", "until")}}}:
        raise CannotRun("It approves something else, or the files have changed since, so nothing was signed. Look at the difference with check.")
    if not now < moment(about["until"]) <= now + datetime.timedelta(days=args.days):
        raise CannotRun(f"It has ended, or it counts for longer than your {count(args.days, 'day')}, so nothing was signed.")
    more = envelope(KIND, payload, args.key)["signatures"]
    if about["by"].casefold() == by.casefold() or more[0]["keyid"] in [item["keyid"] for item in doc["signatures"]]:
        raise CannotRun("You have approved this already. The second name must be another person with another key.")
    save(place, {**doc, "signatures": [*doc["signatures"], *more]})
    print(f"You have added your name. It has {count(len(doc['signatures']) + 1, 'signature')} now.")
    return 0


def same(author, by):
    if author.casefold() == by.casefold():
        raise CannotRun("The author of a change cannot approve it. Ask somebody else.")
