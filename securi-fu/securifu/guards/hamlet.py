"""Hamlet puts decoys into your own house and rings when somebody touches one.

  securifu guard hamlet plant /srv/files/finance --kind keys    makes a decoy and remembers it
  securifu guard hamlet watch --webhook https://…               rings when a decoy file is opened (Linux)
  securifu guard hamlet logs access.log auth.log                finds decoy names and addresses in logs
  securifu guard hamlet check                                   are all decoys still in place?

Nobody has a reason to open a decoy, so an alarm is worth a look at any hour. Decoys never contain a
real key. Tell one or two people where they are, and leave them out of backups and virus scans.
"""

import ctypes
import ctypes.util
import hashlib
import os
import pathlib
import secrets
import select
import stat
import string
import struct
import sys
import urllib.parse

from .common import Bell, CannotRun, Report, common_options, count, finish, lines, load, masked, plain, read, save, stamp

BOOK = pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local/state") / "securifu/hamlet.json"
KINDS = {"keys": "credentials-old.csv", "env": ".env.backup", "accounts": "service-accounts-2024.csv", "plan": "network-plan-draft.txt", "route": "", "user": ""}
OPEN, MODIFY, ATTRIB, MOVED, GONE, IGNORED, LOST = 0x20, 0x02, 0x04, 0x800, 0x400, 0x8000, 0x4000
WHAT = {OPEN: "opened", MODIFY: "changed", ATTRIB: "given other rights", MOVED: "moved", GONE: "deleted"}


def letters(number, alphabet=string.ascii_uppercase + "234567"):
    return "".join(secrets.choice(alphabet) for _ in range(number))


def made(kind):
    """The content of a decoy and the marks by which a log shows that somebody used it."""
    if kind == "keys":
        name = "AKIA" + letters(16)
        return f"User name,Access key ID,Secret access key\r\nbackup-sync,{name},{letters(40, string.ascii_letters + string.digits + '+/')}\r\n", [name]
    if kind == "env":
        host, user, password = f"db-{letters(4, string.ascii_lowercase)}.internal", f"svc_{letters(5, string.ascii_lowercase)}", letters(22, string.ascii_letters + string.digits)
        return f"# moved to the vault\nDB_HOST={host}\nDB_USER={user}\nDB_PASSWORD={password}\n", [host, user, password]
    if kind == "accounts":
        user, password = f"svc-{letters(6, string.ascii_lowercase)}", letters(18, string.ascii_letters + string.digits)
        return f"account,purpose,password\r\n{user},scanner,{password}\r\n", [user, password]
    host = f"{letters(5, string.ascii_lowercase)}-mgmt.internal"
    return f"Draft, not in use\n\nManagement network: {host}\nAccess: jump host, then local account\n", [host]


class Decoys:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.items = load(self.path, "list of decoys")["decoys"] if self.path.exists() else []

    def keep(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        save(self.path, {"v": 1, "decoys": self.items}, 0o600)

    def marks(self):
        return {mark.casefold(): (mark, item) for item in self.items for mark in item["marks"]}


def plant(args, book):
    if args.kind in ("route", "user"):
        if args.kind == "route":
            place = args.where or f"/{letters(4, string.ascii_lowercase)}-export-{letters(6, string.ascii_lowercase + string.digits)}.zip"
            if len(place) < 8 or not place.startswith("/"):
                raise CannotRun("A decoy address starts with / and has at least eight characters, so that nobody types it by accident.")
        else:
            place = args.where or f"svc-{letters(6, string.ascii_lowercase)}"
            if len(place) < 6:
                raise CannotRun("A decoy account has at least six letters, so that its name is not a part of other words.")
        item = {"kind": args.kind, "path": "", "marks": [place], "made": stamp(), "digest": ""}
        print(f"Decoy {'address' if args.kind == 'route' else 'account'}: {place}")
        print("Mention it once where only an intruder looks, for example in a comment of robots.txt. Let your server answer 404 as usual." if args.kind == "route"
              else "Create the account without any rights and without a way to sign in. Every try is an alarm.")
    else:
        place = pathlib.Path(args.where or ".")
        place = place / KINDS[args.kind] if place.is_dir() else place
        text, marks = made(args.kind)
        try:
            with open(os.open(place, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644), "w", encoding="utf-8", newline="") as stream:
                stream.write(text)
            old = place.parent.stat().st_mtime - 86400 * (90 + secrets.randbelow(300))
            os.utime(place, (old, old))
        except FileExistsError:
            raise CannotRun(f"{place} is already there. Hamlet never replaces a file.") from None
        except OSError as problem:
            raise CannotRun(f"{place} could not be written: {problem.strerror}") from None
        item = {"kind": args.kind, "path": str(place.resolve()), "marks": marks, "made": stamp(), "digest": hashlib.sha256(text.encode()).hexdigest()}
        print(f"Decoy: {place}")
        print("The keys in it are invented. Exclude the file from backups, search and virus scans, and tell the person who is on call.")
    book.items.append(item)
    book.keep()
    return 0


def check(args, book):
    report = Report("hamlet", "Hamlet")
    for item in book.items:
        if not item["path"]:
            continue
        report.looked += 1
        try:
            regular = stat.S_ISREG(os.lstat(item["path"]).st_mode)
        except (FileNotFoundError, NotADirectoryError):
            report.add("decoy-gone", "high", "The decoy is no longer there.", item["path"], fix="Find out who removed it. If it was you, forget it and plant a new one.")
            continue
        except OSError as problem:
            report.missed(item["path"], problem.strerror)
            continue
        raw = read(item["path"], report) if regular else b""
        if raw is not None and hashlib.sha256(raw).hexdigest() != item["digest"]:
            report.add("decoy-changed", "high", "Somebody changed the decoy." if regular else "Something else is in the place of the decoy.", item["path"], fix="Look at who wrote to this folder.")
    report.note(f"{count(len(book.items), 'decoy', 'decoys')} on the list {book.path}. Keep this list private.")
    return finish(report, args)


def forms(line):
    """A line of a log as it is and as a server understands it: %61 is an a, and capitals make no difference."""
    line = line.casefold()
    yield line
    for _ in range(3):
        last, line = line, urllib.parse.unquote(line).replace("\\/", "/").casefold()
        if line == last:
            return
        yield line


def logs(args, book):
    """A mark of a decoy in any log means that somebody used it."""
    marks, report = book.marks(), Report("hamlet", "Hamlet")
    if not marks:
        raise CannotRun("There are no decoys yet. Plant one first.")
    if not args.names:
        raise CannotRun("Name the logs to read, or - for standard input.")
    if args.follow and len(args.names) > 1:
        raise CannotRun("Follow one log at a time and start Hamlet once for each.")
    if args.webhook and not args.follow:
        raise CannotRun("--webhook goes together with --follow.")
    with Bell("hamlet", args.webhook) as bell:
        for path in args.names:
            odd = 0
            for number, line in enumerate(lines(path, args.follow), 1):
                report.looked += 1
                odd += "\0" in line
                found = next((marks[mark] for text in forms(line) for mark in marks if mark in text), None)
                if not found:
                    continue
                mark, item = found
                text = f"Somebody used the decoy {item['kind']} from {item['made'][:10]}: {plain(masked(line).replace(mark, mark[:4] + '…'), 200)}"
                if args.follow:
                    bell.ring(text, kind=item["kind"], mark=mark[:4] + "…")
                else:
                    report.add("decoy-used", "high", text, path, number, "Close the sessions behind this line now and keep the logs. Do not test the decoy yourself.", "CWE-506")
            if odd:
                report.missed(path, f"{count(odd, 'line')} of it are no text. Give Hamlet the log as text, for example with journalctl.")
    return finish(report, args)


def watch(args, book, stop=None):
    with Bell("hamlet", args.webhook) as bell:
        return wait(bell, book, stop)


def wait(bell, book, stop):
    """Wait for the kernel to say that a decoy was opened, changed or moved."""
    wanted = {item["path"]: item for item in book.items if item["path"]}
    if not wanted:
        raise CannotRun("There are no decoy files yet. Plant one first.")
    if not sys.platform.startswith("linux"):
        raise CannotRun("Watching files needs Linux. Elsewhere, turn on auditing for the decoy and use: hamlet logs --follow")
    kernel = ctypes.CDLL(ctypes.util.find_library("c") or None, use_errno=True)
    handle = kernel.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
    if handle < 0:
        raise CannotRun("The kernel did not offer file events here.")
    places, last = {}, {}

    def add(path):
        number = kernel.inotify_add_watch(handle, os.fsencode(path), ctypes.c_uint32(OPEN | MODIFY | ATTRIB | MOVED | GONE))
        if number < 0:
            bell.ring(f"The decoy {path} cannot be watched: {os.strerror(ctypes.get_errno())}.")
        else:
            places[number] = path
    try:
        for path in wanted:
            add(path)
        bell.line(f"Watching {count(len(places), 'decoy')}.")
        while places and not (stop and stop()):
            if not select.select([handle], [], [], 1)[0]:
                continue
            raw, at = os.read(handle, 65536), 0
            while at < len(raw):
                number, mask, _, size = struct.unpack_from("iIII", raw, at)
                at += 16 + size
                path = places.get(number, "")
                if mask & LOST:
                    bell.ring("Too many events came at once, and some were lost. Look at all decoys with check.")
                if mask & IGNORED:
                    places.pop(number, None)
                    if path and os.path.exists(path):
                        add(path)
                    elif path:
                        bell.ring(f"Nobody watches the place of the decoy {path} any more. Plant a new one.")
                    continue
                word = next((word for bit, word in WHAT.items() if mask & bit), "")
                moment = os.times().elapsed
                if path and word and moment - last.get((path, word), -60) >= 60:
                    last[(path, word)] = moment
                    bell.ring(f"The decoy {path} was {word}.{who(path)}", kind=wanted[path]["kind"], path=path, what=word)
    finally:
        os.close(handle)
    return 1


def who(path):
    """The process that has the file open at this moment, when Hamlet is allowed to see it."""
    try:
        for folder in pathlib.Path("/proc").iterdir():
            if folder.name.isdigit() and int(folder.name) != os.getpid():
                try:
                    if any(os.readlink(link) == path for link in (folder / "fd").iterdir()):
                        name = (folder / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
                        return f" Process {folder.name}, user {folder.stat().st_uid}: {plain(masked(name), 160)}"
                except OSError:
                    continue
    except OSError:
        pass
    return ""


def options(parser):
    parser.add_argument("action", choices=("plant", "watch", "logs", "check", "forget"), help="what to do")
    parser.add_argument("names", nargs="*", help="plant: where to put it. logs: the files to read. forget: the path of a decoy")
    parser.add_argument("--kind", choices=tuple(KINDS), default="keys", help="plant: what the decoy looks like")
    parser.add_argument("--list", default=str(BOOK), help="the private list of your decoys")
    parser.add_argument("--follow", action="store_true", help="logs: keep reading and ring at once")
    parser.add_argument("--webhook", default="", help="also post each alarm to this address (Slack format)")
    common_options(parser)


def run(args):
    book = Decoys(args.list)
    args.where = args.names[0] if args.names else ""
    if args.action == "forget":
        path = str(pathlib.Path(args.where).resolve())
        left = [item for item in book.items if item["path"] != path and args.where not in item["marks"]]
        if len(left) == len(book.items):
            raise CannotRun(f"{args.where} is not on the list.")
        book.items = left
        book.keep()
        print(f"{args.where} is off the list. Delete the file yourself when you no longer need it.")
        return 0
    if args.webhook and args.action not in ("watch", "logs"):
        raise CannotRun("Only watch and logs send an alarm to a webhook.")
    return {"plant": plant, "watch": watch, "logs": logs, "check": check}[args.action](args, book)
