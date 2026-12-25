"""What the guards share: findings, reports and careful output."""

import argparse
import base64
import collections
import contextlib
import dataclasses
import datetime
import gzip
import hashlib
import html
import http.client
import json
import os
import pathlib
import queue
import re
import signal
import stat
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zlib

LEVELS = {"low": 1, "medium": 2, "high": 3}
SARIF_LEVEL = {"low": "note", "medium": "warning", "high": "error"}
SKIP = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", "dist-packages", "site-packages"}

PAUSE = 1  # Most chat services take one message a second.
HIDE = re.compile("(?i)(" + "|".join((
    r"(?:pass(?:word|wd|phrase)?|pwd|secret|token|api[_-]?key|access[_-]?key|credentials?|authorization|cookie|signature)[\w-]{0,30}[\"']?\s{0,5}[:=]\s{0,5}[\"']?(?:(?:bearer|basic)\s+)?",
    r"(?<=\s)--?[\w-]{0,30}(?:pass|pwd|secret|token|key)[\w-]{0,30}\s+", r"(?<=\s)-p", r"sshpass\s+-p\s?", r"(?<=\s)(?:-u|--user)[\s=]{0,5}[^\s:]{1,99}:")) + r")[^\s\"'&;]+")


class CannotRun(Exception):
    """The guard cannot do its work. Exit code 2."""


class TooLong(CannotRun):
    """The time of at_most is over."""


@dataclasses.dataclass
class Finding:
    rule: str
    level: str
    text: str
    where: str = ""
    line: int = 0
    fix: str = ""
    cwe: str = ""
    ticket: str = ""
    spot: str = ""  # The place as it is really called. Never printed.
    detail: str = ""  # What tells it from the same words elsewhere in this file. Never printed.

    def place(self):
        return f"{self.where}:{self.line}" if self.line else self.where


BLANK = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180d\u180f\u2800\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")  # Python calls these printable. Nobody sees them.


def plain(text, limit=160):
    """Make text safe for a terminal and a log: no control or invisible characters, and not too long."""
    out = "".join(c if c.isprintable() and (c in "\ufe0e\ufe0f" or not BLANK.match(c)) else f"\\u{{{ord(c):x}}}" for c in str(text)[:20 * limit].replace("\n", " ").replace("\t", " "))
    out = " ".join(out.split())
    return out if len(out) <= limit else out[: limit - 1] + "…"


def count(number, one, many=""):
    """1 package, 2 packages."""
    return f"{number} {one if number == 1 else many or one + 's'}"


def ticket(*parts):
    """A name for a finding. It stays when the finding moves to another line, and changes when the finding says something else. It is so long that nobody can make a harmless and a harmful line with the same name."""
    return hashlib.sha256("\0".join(parts).encode("utf-8", "backslashreplace")).hexdigest()[:32]


class Accepted:
    """The findings that somebody has accepted. The caller names the list. One that lies in what a guard examines never counts by itself, because a stranger could have put it there."""

    def __init__(self, path=None):
        self.path, self.entries = path, []
        if path is None:
            return
        try:
            with open(path, encoding="utf-8") as stream:
                items = json.load(stream)["accept"]
            for item in items:
                if not set(item) <= {"ticket", "rule", "in", "why", "until"} or ("ticket" in item) == ("rule" in item) or not all(isinstance(value, str) and value.strip() for value in item.values()) or "why" not in item:
                    raise ValueError
                until = str(datetime.date.fromisoformat(item["until"])) if "until" in item else ""
                self.entries.append({**item, "in": os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(path)), item["in"])), "until": until})
        except OSError as problem:
            raise argparse.ArgumentTypeError(f"{plain(path)} could not be read: {problem.strerror}") from None
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            raise argparse.ArgumentTypeError(f"{plain(path)} is not a list that I can use. It needs a list called accept. Every entry has a ticket or a rule, a place called in and a reason called why. It can also have a last day called until, such as 2027-06-30.") from None

    def find(self, name, rule, place):
        """The entry that accepts a finding in a place, or None. The second value is the last day of an entry that no longer counts."""
        try:
            here = pathlib.Path(os.path.realpath(place))
        except ValueError:  # No file can have this name. It stands inside of another one.
            return None, ""
        fits = [entry for entry in self.entries if (entry.get("ticket") == name or rule and entry.get("rule") == rule) and here.is_relative_to(entry["in"])]
        entry = max(fits, key=lambda entry: entry["until"] or "9", default=None)
        if entry and entry["until"] and entry["until"] < str(datetime.date.today()):
            return None, entry["until"]
        return entry, ""


class Report:
    def __init__(self, guard, name):
        self.guard, self.name, self.findings, self.notes, self.unread, self.looked = guard, name, [], [], [], 0
        self.accepted = None  # A list, once the guard has looked for accepted findings

    def add(self, rule, level, text, where="", line=0, fix="", cwe=""):
        self.findings.append(Finding(rule, level, plain(text, 300), plain(where, 300), line, plain(fix, 300), cwe, spot=str(where)))
        return self.findings[-1]

    def note(self, text):
        self.notes.append(plain(text, 400))

    def missed(self, where, why):
        """Something that could not be read. The report names it, and the exit code is not 0."""
        self.unread.append(Finding("not-read", "", plain(why, 300), plain(where, 300), spot=str(where)))

    def accept(self, item, entry):
        self.accepted = (self.accepted or []) + [{"rule": item.rule, "level": item.level, "text": item.text, "where": item.where, "line": item.line, "ticket": item.ticket, "why": plain(entry["why"], 300), "until": entry["until"]}]

    def sort_out(self, accepted):
        """Give every finding a ticket and put aside what somebody has accepted. A guard that sets a ticket itself has looked at the list already."""
        items, twins, self.findings, self.unread, self.accepted = self.findings + self.unread, collections.Counter(), [], [], self.accepted or []
        for item in items:
            if not item.ticket:
                same = (item.spot, item.rule, item.text, item.detail)
                item.ticket = ticket(self.guard, *same[1:], *[str(twins[same])] * bool(twins[same]))  # The same words again in one file are a finding of their own.
                twins[same] += bool(item.level)
                entry, over = accepted.find(item.ticket, item.rule, item.spot)
                if entry:
                    self.accept(item, entry)
                    continue
                item.text += f" It was accepted until {over}." if over else ""
            (self.findings if item.level else self.unread).append(item)
        if self.accepted:
            self.note(f"{count(len(self.accepted), 'finding')} accepted in {shown(accepted.path)}.")

    def worst(self):
        return max((LEVELS[f.level] for f in self.findings), default=0)

    def code(self, fail_on="medium"):
        """1 when something was found, otherwise 2 when something could not be read, otherwise 0."""
        return 1 if fail_on != "never" and self.worst() >= LEVELS[fail_on] else 2 if self.unread else 0

    def text(self):
        order = sorted(self.findings, key=lambda f: (-LEVELS[f.level], f.where, f.line))
        lines = [f"{self.name} looked at {count(self.looked, 'item')} and found {len(order) or 'nothing'}." + (f" {count(len(self.unread), 'place')} could not be read." if self.unread else "")]
        for item in order:
            lines.append(f"\n[{item.level}] {item.place() or self.guard}{f' · {item.rule}' if item.ticket else ''}\n  {item.text}")
            lines += [f"  Do this: {item.fix}"] * bool(item.fix) + [f"  Ticket: {item.ticket}"] * bool(item.ticket)
        for item in self.unread[:50]:
            lines += [f"\n[not read] {item.where}\n  {item.text}"] + [f"  Ticket: {item.ticket}"] * bool(item.ticket)
        lines += [f"\nNote: {note}" for note in self.notes]
        return "\n".join(lines) + "\n"

    def json(self):
        notes = [f"{count(len(self.unread), 'place')} could not be read, so this report says nothing about them: " + ", ".join(f"{item.where} ({item.text})" for item in self.unread[:5]) + ("." if len(self.unread) < 6 else " and more.")] if self.unread else []
        tickets = self.accepted is not None
        return json.dumps({"guard": self.guard, "looked": self.looked, "findings": [{name: value for name, value in dataclasses.asdict(item).items() if name not in ("spot", "detail") and (tickets or name != "ticket")} for item in self.findings],
                           "notes": self.notes + notes, "unread": [{"where": item.where, "why": item.text} | ({"ticket": item.ticket} if tickets else {}) for item in self.unread],
                           **({"accepted": self.accepted} if tickets else {})}, ensure_ascii=False, indent=2) + "\n"

    def sarif(self):
        rules = {}
        for item in self.findings:
            rules.setdefault(item.rule, {"id": item.rule, "shortDescription": {"text": item.rule.replace("-", " ")},
                                         "properties": {"tags": ["security"] + ([f"external/cwe/{item.cwe.lower()}"] if item.cwe else [])}})
        results = []
        for item in self.findings:
            result = {"ruleId": item.rule, "level": SARIF_LEVEL[item.level], "message": {"text": item.text + (f" Do this: {item.fix}" if item.fix else "")}}
            if item.where:
                place = {"artifactLocation": {"uri": urllib.parse.quote(item.where.replace(os.sep, "/"))}}
                if item.line:
                    place["region"] = {"startLine": item.line}
                result["locations"] = [{"physicalLocation": place}]
            if item.ticket:
                result["partialFingerprints"] = {"securifuTicket/v1": item.ticket}
            results.append(result)
        return json.dumps({"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0", "runs": [{
            "tool": {"driver": {"name": f"securifu-{self.guard}", "informationUri": "https://securi.foo/guards", "rules": list(rules.values())}},
            "invocations": [{"executionSuccessful": not self.unread, "toolExecutionNotifications": [{"level": "error", "message": {"text": f"{item.where} could not be read: {item.text}"}} for item in self.unread]}],
            "results": results}]}, ensure_ascii=False, indent=2) + "\n"

    def show(self, kind="text"):
        return {"text": self.text, "json": self.json, "sarif": self.sarif}[kind]()


def files(paths, report, skip=SKIP):
    """Walk files in a stable order. Links are not followed, so a link cannot lead us out of the folder. The report names what is left out."""
    aside, others = collections.Counter(), []
    for start in map(pathlib.Path, paths):
        if not os.path.exists(start):
            raise CannotRun(f"{start} does not exist, or you may not look at it.")
        if not os.path.isdir(start):
            yield start
            continue
        for folder, folders, names in os.walk(start, onerror=lambda problem: report.missed(shown(problem.filename), problem.strerror)):
            aside.update(name for name in folders if name in skip and (name != ".git" or folder != str(start)))
            others += [pathlib.Path(folder, name) for name in folders if os.path.islink(os.path.join(folder, name))]
            folders[:] = sorted(name for name in folders if name not in skip)
            for path in (pathlib.Path(folder, name) for name in sorted(names)):
                try:
                    regular = stat.S_ISREG(os.lstat(path).st_mode)
                except OSError as problem:
                    report.missed(shown(path), problem.strerror)
                    continue
                if regular:
                    yield path
                else:
                    others.append(path)
    if aside:
        report.note(f"Left out: {', '.join(f'{name} ({number})' for name, number in aside.most_common(9))}. They hold installed or stored copies. Name such a folder to read it.")
    if others:
        report.note(f"Left out: {count(len(others), 'link or special file', 'links and special files')}, for example {', '.join(map(shown, others[:3]))}.")


def read(path, report, limit=50_000_000):
    """The bytes of a file. When that does not work, the report names the file and the answer is None."""
    try:
        with open(path, "rb") as stream:
            raw = stream.read(limit + 1)
    except OSError as problem:
        report.missed(shown(path), problem.strerror)
        return None
    if len(raw) > limit:
        report.missed(shown(path), f"It is larger than {limit // 1_000_000} MB.")
        return None
    return raw


def decoded(raw):
    """The text in some bytes, or None when they are no text."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    zeros = raw[:4000:2].count(0), raw[1:4000:2].count(0)
    if any(zeros):  # Text in UTF-16 without a mark has a zero in every second place.
        most = min(len(raw), 4000) * 0.4
        return raw.decode("utf-16-be" if zeros[0] > zeros[1] else "utf-16-le", "replace") if max(zeros) > most and min(zeros) < 5 else None
    return raw.decode("utf-8-sig", "replace")


def digest(path):
    out = hashlib.sha256()
    with open(path, "rb") as stream:
        while part := stream.read(1 << 20):
            out.update(part)
    return out.hexdigest()


def inventory(start, leave=(), report=None):
    """Everything below a folder, or one file: (type, mode, digest or target) by name. Nothing is skipped, and no link is followed.
    What cannot be read ends the work, or becomes a line in the report and None in the list."""
    out, todo = {}, [(os.path.abspath(start), "")]
    while todo:
        path, name = todo.pop()
        if path in leave:
            continue
        try:
            name.encode()
            mode = os.lstat(path).st_mode
            kind = "link" if stat.S_ISLNK(mode) else "file" if stat.S_ISREG(mode) else "folder" if stat.S_ISDIR(mode) else "pipe or device"
            # Of the mode, only what a copy keeps and what matters: whether it can be started, the special bits, and whether everybody may write.
            bits = (0o755 if kind == "folder" or mode & 0o100 else 0o644) | (mode & (0o1002 if kind == "folder" else 0o7002) if os.name == "posix" else 0)
            out[name] = (kind, f"{bits:04o}" if kind in ("file", "folder") else "", os.readlink(path) if kind == "link" else digest(path) if kind == "file" else "")
            if kind == "folder":
                todo += [(os.path.join(path, child), f"{name}/{child}" if name else child) for child in os.listdir(path)]
        except (OSError, UnicodeError) as problem:
            why = getattr(problem, "strerror", "") or "Its name is not valid UTF-8."
            if not report:
                raise CannotRun(f"{plain(shown(path))} could not be read: {why}") from None
            report.missed(shown(path), why)
            out[name] = None
    return dict(sorted(out.items()))


def shown(path):
    """A path relative to the current folder when it lies there."""
    try:
        return str(pathlib.Path(os.path.abspath(path)).relative_to(pathlib.Path.cwd()))
    except ValueError:
        return str(path)


def within(outer, name):
    """The place of something in a file or on a server. Somebody else chose its name, so the name must not lead to another file."""
    return "/".join([outer, *("(..)" if part == ".." else part for part in name.split("/"))])


@contextlib.contextmanager
def at_most(seconds):
    """End what takes too long, also a pattern that never comes to an end. Works in the main thread, where the system has alarms."""
    if not hasattr(signal, "setitimer") or threading.current_thread() is not threading.main_thread():
        yield
        return

    def late(*_):
        raise TooLong(f"This took longer than {seconds} seconds.")
    before = signal.signal(signal.SIGALRM, late)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


def surroundings(keep=()):
    """The environment for a foreign program: what programs need to run, and nothing of yours unless you name it."""
    known = r"PATH|HOME|USER|LOGNAME|SHELL|TERM|COLORTERM|TZ|LANG|LANGUAGE|LC_\w+" + (r"|TEMP|TMP|SYSTEMROOT|SYSTEMDRIVE|WINDIR|COMSPEC|PATHEXT|USERPROFILE|(?:LOCAL)?APPDATA|PROGRAM\w+" if os.name == "nt" else "")
    return {name: value for name, value in os.environ.items() if name in keep or re.fullmatch(known, name)}


def end_all(process, wait=2):
    """End a program that we started in a session of its own, with everybody it started. Who does not go is thrown out."""
    for name in ("SIGTERM", "SIGKILL"):
        with contextlib.suppress(ProcessLookupError, PermissionError, subprocess.TimeoutExpired):
            if hasattr(os, "killpg"):
                os.killpg(process.pid, getattr(signal, name))
            else:
                process.kill()
            process.wait(wait)


def common_options(parser, fail_on="medium", accept=False):
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text", help="how to print the report")
    parser.add_argument("--fail-on", choices=("low", "medium", "high", "never"), default=fail_on, help="the lowest level that gives exit code 1")
    if accept:
        parser.add_argument("--accept", type=Accepted, default=Accepted(), metavar="FILE", help="your list of findings that you have looked at and accept, each with a reason")


def finish(report, args):
    if hasattr(args, "accept"):
        report.sort_out(args.accept)
    sys.stdout.write(report.show(args.format))
    return report.code(args.fail_on)


# ---- reading logs, ringing a bell and signing: used by the guards that watch or decide

def lines(path, follow=False, pause=0.5, stop=None, longest=1_000_000):
    """The lines of a log. With follow, wait for new ones and go on when the log is rotated or cut. A longer line comes in pieces."""
    try:
        stream = sys.stdin.buffer if str(path) == "-" else open(path, "rb")
        if not follow and str(path) != "-" and stream.read(2) == b"\x1f\x8b":
            stream.close()
            stream = gzip.open(path)
        elif stream.seekable():
            stream.seek(0)
    except OSError as problem:
        raise CannotRun(f"{path} could not be read: {problem.strerror}") from None
    follow, rest, moved = follow and str(path) != "-", b"", False
    try:
        if follow:
            stream.seek(0, os.SEEK_END)
        while not (stop and stop()):
            part = stream.readline(longest)
            if part:
                rest += part
                if rest.endswith(b"\n") or not follow or len(rest) > longest:
                    yield rest.lstrip(b"\0").decode("utf-8", "replace").rstrip("\r\n")  # A log that was cut can begin with zeros.
                    rest = b""
                continue
            if not follow:
                return
            if moved:  # The old file had one more moment for its last lines.
                if rest:
                    yield rest.decode("utf-8", "replace")
                old, stream, rest, moved = stream, open(path, "rb"), b"", False
                old.close()
                continue
            time.sleep(pause)
            try:
                now, here = os.stat(path), os.fstat(stream.fileno())
            except OSError:
                continue
            moved = now.st_ino != here.st_ino or now.st_size < stream.tell()
    except (OSError, EOFError, zlib.error) as problem:
        raise CannotRun(f"{path} could not be read to its end: {getattr(problem, 'strerror', '') or problem}") from None
    finally:
        if stream is not sys.stdin.buffer:
            stream.close()


def masked(text):
    """A line of a log or a command, without the values that look like a secret. It knows many forms and not all."""
    from .lady_macbeth import without_keys
    return without_keys(HIDE.sub(r"\1***", re.sub(r"(://[^\s/:@]{0,99}:)[^\s/@]{1,300}(?=@)", r"\1***", text[:3000])))


class Bell:
    """Says an alarm on standard output, one JSON object a line, and in a chat when there is a webhook. A thread of its own sends, so the watch goes on."""

    def __init__(self, guard, webhook=""):
        self.guard, self.webhook, self.waiting = guard, webhook, queue.Queue(1000)
        if webhook:
            if not proper(webhook):
                raise CannotRun("The address of the webhook has to begin with https:// and may not hold a name, a password or odd letters.")
            threading.Thread(target=self._send, daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        """The last alarms get the time to leave, also when the webhook is slow."""
        end = time.monotonic() + 45
        while self.waiting.unfinished_tasks and time.monotonic() < end:
            time.sleep(0.02)
        if self.waiting.unfinished_tasks:
            self.line(f"{count(self.waiting.unfinished_tasks, 'alarm')} did not reach the webhook. Read them here.")

    def line(self, text, **data):
        sys.stdout.write(json.dumps({"time": stamp(), "guard": self.guard, "text": plain(text, 600), **({"data": {key: plain(value, 300) for key, value in data.items()}} if data else {})}, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    def ring(self, text, **data):
        self.line(text, **data)
        if self.webhook:
            try:
                self.waiting.put_nowait(plain(text, 600))
            except queue.Full:
                self.line("The webhook is too slow. The last alarm was only written here.")

    def _send(self):
        opener = urllib.request.build_opener(Stay)
        while True:
            texts = [self.waiting.get()]
            while len(texts) < 10 and not self.waiting.empty():
                texts.append(self.waiting.get())
            # What a visitor wrote may become neither a link nor a call to the whole channel.
            body = json.dumps({"text": "\n".join(f"{self.guard}: {html.escape(text, quote=False).replace('://', '[:]//')}" for text in texts), "mrkdwn": False}).encode()
            for wait in (0, 1, 4):
                time.sleep(wait)
                try:
                    with opener.open(urllib.request.Request(self.webhook, body, {"Content-Type": "application/json", "User-Agent": "securifu-guard"}), timeout=10):
                        break
                except (OSError, http.client.HTTPException):
                    continue
            else:
                self.line(f"The webhook did not take {count(len(texts), 'alarm')}. Read them here.")
            for _ in texts:
                self.waiting.task_done()
            time.sleep(PAUSE)


class Stay(urllib.request.HTTPRedirectHandler):
    """What we send goes to the address that you named and to no other."""

    def redirect_request(self, *_):
        return None


def proper(address):
    """Whether this is a plain https address, without a name, a password or odd letters. On this machine http counts as well."""
    try:
        parts = urllib.parse.urlsplit(address)
        good = parts.hostname and parts.port != 0 and "@" not in parts.netloc and (parts.scheme == "https" or parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1"))
    except ValueError:
        return False
    return bool(good) and address.isascii() and address.isprintable() and " " not in address and "\\" not in address


def stamp(moment=None):
    return (moment or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def moment(text):
    """A point in time from an ISO text, with a zone."""
    try:
        out = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        raise CannotRun(f"{plain(text, 40)} is not a date and time. Write 2027-01-31T17:00:00Z.") from None
    if out.tzinfo is None:
        raise CannotRun(f"{plain(text, 40)} has no time zone. Add Z or +01:00.")
    return out


def clear(pairs):
    """A JSON object in which no name comes twice, because two readers would take different values."""
    if len(dict(pairs)) != len(pairs):
        raise ValueError("One name comes twice.")
    return dict(pairs)


def load(path, what="file"):
    """A JSON object from a file, with a plain message when that fails."""
    try:
        doc = json.loads(pathlib.Path(path).read_text("utf-8"), object_pairs_hook=clear)
    except OSError as problem:
        raise CannotRun(f"The {what} {path} could not be read: {problem.strerror}") from None
    except ValueError:
        raise CannotRun(f"The {what} {path} is not valid JSON.") from None
    if not isinstance(doc, dict):
        raise CannotRun(f"The {what} {path} has the wrong form.")
    return doc


def save(path, doc, mode=0o644):
    """Write a JSON file in one step, so that a reader never sees half of it."""
    path = pathlib.Path(path)
    half = path.with_name(f".{path.name}.{os.getpid()}")
    with open(os.open(half, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), "w", encoding="utf-8") as stream:
        stream.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(half, path)


def _ed25519():
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError:
        raise CannotRun("Signing needs the package cryptography. Install it with: pip install cryptography") from None
    return ed25519, serialization, InvalidSignature


def new_key(path):
    """Make a signing key. The private half gets mode 0600, the public half ends in .pub."""
    ed25519, serialization, _ = _ed25519()
    path, private = pathlib.Path(path), ed25519.Ed25519PrivateKey.generate()
    if path.exists():
        raise CannotRun(f"{path} is already there. A key is never overwritten.")
    raw = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)
    public = path.with_name(path.name + ".pub")
    public.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    return public


def key_name(public):
    _, serialization, _ = _ed25519()
    return "sha256:" + hashlib.sha256(public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).hexdigest()


def public_key(path):
    ed25519, serialization, _ = _ed25519()
    try:
        key = serialization.load_pem_public_key(pathlib.Path(path).read_bytes())
    except OSError as problem:
        raise CannotRun(f"The key {path} could not be read: {problem.strerror}") from None
    except ValueError:
        raise CannotRun(f"{path} is not a public key.") from None
    if not isinstance(key, ed25519.Ed25519PublicKey):
        raise CannotRun(f"{path} is not an Ed25519 key.")
    return key


def envelope(kind, payload, key):
    """Sign bytes as a DSSE envelope."""
    ed25519, serialization, _ = _ed25519()
    path = pathlib.Path(key)
    try:
        if os.name == "posix" and path.stat().st_mode & 0o077:
            raise CannotRun(f"Other people can read {path}. Set its mode to 0600.")
        private = serialization.load_pem_private_key(path.read_bytes(), None)
    except OSError as problem:
        raise CannotRun(f"The key {key} could not be read: {problem.strerror}") from None
    except (ValueError, TypeError):
        raise CannotRun(f"{key} is not a private key.") from None
    if not isinstance(private, ed25519.Ed25519PrivateKey):
        raise CannotRun(f"{key} is not an Ed25519 key.")
    return {"payloadType": kind, "payload": base64.b64encode(payload).decode(),
            "signatures": [{"keyid": key_name(private.public_key()), "sig": base64.b64encode(private.sign(_pae(kind, payload))).decode()}]}


def opened(doc, kind, keys):
    """The payload of a DSSE envelope and the names of the trusted keys that signed it."""
    _, _, InvalidSignature = _ed25519()
    try:
        payload, signatures = base64.b64decode(doc["payload"], validate=True), [base64.b64decode(item["sig"], validate=True) for item in doc["signatures"]]
        if doc["payloadType"] != kind:
            raise CannotRun("This is another kind of signed file.")
        if set(doc) != {"payloadType", "payload", "signatures"} or any(set(item) != {"keyid", "sig"} or not re.fullmatch("sha256:[0-9a-f]{64}", item["keyid"]) for item in doc["signatures"]) or len(signatures) > 20:
            raise CannotRun("The signed file holds something that nobody has signed.")
    except (KeyError, TypeError, ValueError):
        raise CannotRun("The signed file is damaged.") from None
    good = []
    for key in keys:
        for signature in signatures:
            try:
                key.verify(signature, _pae(kind, payload))
                good.append(key_name(key))
                break
            except InvalidSignature:
                continue
    return payload, good


def _pae(kind, payload):
    return b"DSSEv1 %d %s %d %s" % (len(kind.encode()), kind.encode(), len(payload), payload)
