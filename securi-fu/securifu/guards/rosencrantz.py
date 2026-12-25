"""Rosencrantz seals an approval to one exact version of your files.

  securifu guard rosencrantz key ana.key                                   a key for the person who approves
  securifu guard rosencrantz seal --key ana.key --what "release 4.2" dist   seal what was reviewed
  securifu guard rosencrantz check --trust ana.key.pub dist                 compare before the release

The seal is an in-toto statement in a DSSE envelope, so other tools can read it. It names every file
with its digest. One changed letter, one new file or one missing file breaks it.
"""

import base64
import datetime
import hashlib
import json
import pathlib
import re
import subprocess

from .common import CannotRun, Report, common_options, count, envelope, finish, key_name, moment, new_key, opened, plain, public_key, save, stamp

KIND, FORM = "application/vnd.in-toto+json", "https://in-toto.io/Statement/v1"
APPROVAL = "https://securi.foo/ns/approval/v1"


def digest(path):
    out = hashlib.sha256()
    with open(path, "rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            out.update(part)
    return out.hexdigest()


def everything(paths, leave=()):
    """Digests of all files below the paths, links included as links, so that nothing can hide."""
    out, base = {}, pathlib.Path.cwd()
    for start in paths:
        start = pathlib.Path(start)
        if not start.exists() and not start.is_symlink():
            raise CannotRun(f"{start} does not exist.")
        for path in sorted(start.rglob("*")) if start.is_dir() and not start.is_symlink() else [start]:
            if ".git" in path.parts or path.resolve() in leave:
                continue
            try:
                name = path.absolute().relative_to(base).as_posix()
            except ValueError:
                name = path.as_posix()
            if path.is_symlink():
                out[name] = hashlib.sha256(b"link:" + str(path.readlink()).encode()).hexdigest()
            elif path.is_file():
                out[name] = digest(path)
    return out


def revision():
    """The commit of this folder, when it is one and nothing is uncommitted."""
    try:
        head = subprocess.run(["git", "-c", "core.fsmonitor=false", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return head.stdout.strip() if head.returncode == 0 else ""


def options(parser):
    parser.add_argument("action", choices=("key", "seal", "check", "show"), help="make a key, seal files, check a seal, or show it")
    parser.add_argument("paths", nargs="*", help="the files and folders that belong together. key: the name of the new key")
    parser.add_argument("--seal", default="approval.seal.json", help="the seal file")
    parser.add_argument("--key", help="seal: the private key of the person who approves")
    parser.add_argument("--by", default="", help="seal: who approves")
    parser.add_argument("--what", default="", help="seal: what exactly is approved. check: refuse a seal for something else")
    parser.add_argument("--author", default="", help="seal: who made the change. The same person cannot approve it")
    parser.add_argument("--days", type=int, default=7, help="seal: how long the approval counts")
    parser.add_argument("--trust", action="append", default=[], help="check: public keys whose approval counts")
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
    try:
        doc = json.loads(place.read_text("utf-8"))
    except (OSError, ValueError):
        raise CannotRun(f"The seal {place} could not be read.") from None
    keys = [public_key(path) for path in args.trust]
    payload, good = opened(doc, KIND, keys)
    try:
        statement = json.loads(payload)
        subject, about = {item["name"]: item["digest"]["sha256"] for item in statement["subject"]}, statement["predicate"]
        if statement["_type"] != FORM or statement["predicateType"] != APPROVAL or not isinstance(about, dict):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise CannotRun("This is not an approval.") from None
    if args.action == "show":
        print(json.dumps({"checked": False, "note": "The signature was not checked here.", "approval": about, "files": len(subject)}, ensure_ascii=False, indent=2))
        return 0
    if not keys:
        raise CannotRun("Name the public key of the person who may approve with --trust.")
    if not args.paths:
        raise CannotRun("Name the files or folders that you want to release.")
    good = sorted(set(good))
    report, what = Report("rosencrantz", "Rosencrantz"), plain(about.get("what", ""), 100)
    if len(good) < args.need:
        report.add("no-valid-signature", "high", f"The seal has {count(len(good), 'signature')} from people you trust. You asked for {args.need}.", str(place), fix="Stop. Ask the person who should have approved.", cwe="CWE-347")
    if args.what and args.what != about.get("what"):
        report.add("other-approval", "high", f"The approval is for something else: {what}.", str(place), fix="Ask for an approval of this release.", cwe="CWE-345")
    if moment(about.get("until", "")) < datetime.datetime.now(datetime.timezone.utc):
        report.add("too-old", "high", f"The approval ended on {plain(about['until'], 30)}.", str(place), fix="Ask for a new review.", cwe="CWE-613")
    today = everything(args.paths, {place.resolve()})
    report.looked = len(today)
    for name in sorted(set(today) | set(subject)):
        if name not in subject:
            report.add("new-file", "high", "This file was not there when the approval was given.", name, fix="Ask for a new review of the whole change.", cwe="CWE-345")
        elif name not in today:
            report.add("missing-file", "high", "This file was approved and is missing now.", name, fix="Ask for a new review of the whole change.", cwe="CWE-345")
        elif today[name] != subject[name]:
            report.add("changed-file", "high", "This file has changed since the approval.", name, fix="Ask for a new review of the whole change.", cwe="CWE-345")
    if not report.findings:
        also = f" and {count(len(good) - 1, 'other person', 'other people')}" if len(good) > 1 else ""
        report.note(f"Approved by {plain(about.get('by', ''), 80)}{also} until {about['until']}: {what}.")
    return finish(report, args)


def seal(args, place):
    if not (args.key and args.by.strip() and args.what.strip() and args.paths):
        raise CannotRun("A seal needs --key, --by, --what and the files.")
    if args.author.strip() and args.author.strip().casefold() == args.by.strip().casefold():
        raise CannotRun("The author of a change cannot approve it. Ask somebody else.")
    if not 1 <= args.days <= 90:
        raise CannotRun("An approval counts for 1 to 90 days.")
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = everything(args.paths, {place.resolve(), pathlib.Path(args.key).resolve()})
    if not subject:
        raise CannotRun("There are no files to seal.")
    statement = {"_type": FORM, "subject": [{"name": name, "digest": {"sha256": value}} for name, value in sorted(subject.items())], "predicateType": APPROVAL,
                 "predicate": {"by": args.by.strip(), "what": args.what.strip(), "author": args.author.strip(), "revision": revision(), "at": stamp(now), "until": stamp(now + datetime.timedelta(days=args.days))}}
    payload = json.dumps(statement, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    doc = envelope(KIND, payload, args.key)
    if place.exists():
        old = json.loads(place.read_text("utf-8"))
        same = json.loads(base64.b64decode(old["payload"]))
        if same.get("subject") == statement["subject"] and same["predicate"]["what"] == args.what.strip() and moment(same["predicate"]["until"]) > now:
            if same["predicate"]["by"].casefold() == args.by.strip().casefold():
                raise CannotRun(f"{plain(args.by, 60)} has already approved this.")
            more = envelope(KIND, base64.b64decode(old["payload"]), args.key)
            old["signatures"] = [item for item in old["signatures"] if item["keyid"] != more["signatures"][0]["keyid"]] + more["signatures"]
            save(place, old)
            print(f"{place} now has {count(len(old['signatures']), 'signature')}.")
            return 0
    save(place, doc)
    print(f"{place} seals {count(len(subject), 'file')} until {statement['predicate']['until']}: {plain(args.what, 100)}")
    return 0
