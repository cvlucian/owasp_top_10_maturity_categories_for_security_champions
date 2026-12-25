"""What the guards share: findings, reports and careful output."""

import base64
import contextlib
import dataclasses
import datetime
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request

LEVELS = {"low": 1, "medium": 2, "high": 3}
SARIF_LEVEL = {"low": "note", "medium": "warning", "high": "error"}
SKIP = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", "dist-packages", "site-packages", ".terraform"}


class CannotRun(Exception):
    """The guard cannot do its work. Exit code 2."""


@dataclasses.dataclass
class Finding:
    rule: str
    level: str
    text: str
    where: str = ""
    line: int = 0
    fix: str = ""
    cwe: str = ""

    def place(self):
        return f"{self.where}:{self.line}" if self.line else self.where


def plain(text, limit=160):
    """Make text safe for a terminal and a log: no control or invisible characters, and not too long."""
    out = "".join(c if c.isprintable() else f"\\u{{{ord(c):x}}}" for c in str(text).replace("\n", " ").replace("\t", " "))
    out = " ".join(out.split())
    return out if len(out) <= limit else out[: limit - 1] + "…"


def count(number, one, many=""):
    """1 package, 2 packages."""
    return f"{number} {one if number == 1 else many or one + 's'}"


class Report:
    def __init__(self, guard, name):
        self.guard, self.name, self.findings, self.notes, self.looked = guard, name, [], [], 0

    def add(self, rule, level, text, where="", line=0, fix="", cwe=""):
        self.findings.append(Finding(rule, level, plain(text, 300), plain(where, 300), line, plain(fix, 300), cwe))
        return self.findings[-1]

    def note(self, text):
        self.notes.append(plain(text, 400))

    def worst(self):
        return max((LEVELS[f.level] for f in self.findings), default=0)

    def code(self, fail_on="medium"):
        return int(fail_on != "never" and self.worst() >= LEVELS[fail_on])

    def text(self):
        order = sorted(self.findings, key=lambda f: (-LEVELS[f.level], f.where, f.line))
        lines = [f"{self.name} looked at {count(self.looked, 'item')} and found {len(order) or 'nothing'}."]
        for item in order:
            lines.append(f"\n[{item.level}] {item.place() or self.guard}\n  {item.text}")
            if item.fix:
                lines.append(f"  Do this: {item.fix}")
        lines += [f"\nNote: {note}" for note in self.notes]
        return "\n".join(lines) + "\n"

    def json(self):
        return json.dumps({"guard": self.guard, "looked": self.looked, "findings": [dataclasses.asdict(f) for f in self.findings], "notes": self.notes},
                          ensure_ascii=False, indent=2) + "\n"

    def sarif(self):
        rules = {}
        for item in self.findings:
            rules.setdefault(item.rule, {"id": item.rule, "shortDescription": {"text": item.rule.replace("-", " ")},
                                         "properties": {"tags": ["security"] + ([f"external/cwe/{item.cwe.lower()}"] if item.cwe else [])}})
        results = []
        for item in self.findings:
            result = {"ruleId": item.rule, "level": SARIF_LEVEL[item.level], "message": {"text": item.text + (f" Do this: {item.fix}" if item.fix else "")}}
            if item.where:
                place = {"artifactLocation": {"uri": item.where.replace(os.sep, "/")}}
                if item.line:
                    place["region"] = {"startLine": item.line}
                result["locations"] = [{"physicalLocation": place}]
            results.append(result)
        return json.dumps({"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0", "runs": [{
            "tool": {"driver": {"name": f"securifu-{self.guard}", "informationUri": "https://securi.foo/guards", "rules": list(rules.values())}},
            "results": results}]}, ensure_ascii=False, indent=2) + "\n"

    def show(self, kind="text"):
        return {"text": self.text, "json": self.json, "sarif": self.sarif}[kind]()


def files(paths, limit=5_000_000, skip=()):
    """Walk files in a stable order. Links are not followed, so a link cannot lead us out of the folder."""
    for start in paths:
        start = pathlib.Path(start)
        if start.is_file() and not start.is_symlink():
            yield start
            continue
        if not start.is_dir():
            raise CannotRun(f"{start} does not exist.")
        for folder, folders, names in os.walk(start, followlinks=False):
            folders[:] = sorted(f for f in folders if f not in SKIP and f not in skip)
            for name in sorted(names):
                path = pathlib.Path(folder, name)
                try:
                    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
                        continue
                except OSError:
                    continue
                yield path


def read_text(path):
    """Text of a file, or None when it is binary."""
    try:
        raw = pathlib.Path(path).read_bytes()
    except OSError:
        return None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if b"\0" in raw[:4096]:
        return None
    return raw.decode("utf-8", "replace")


def shown(path):
    """A path relative to the current folder when that is shorter."""
    try:
        return str(pathlib.Path(path).resolve().relative_to(pathlib.Path.cwd()))
    except ValueError:
        return str(path)


@contextlib.contextmanager
def at_most(seconds):
    """End what takes too long, also a pattern that never comes to an end. Works in the main thread, where the system has alarms."""
    if not hasattr(signal, "setitimer") or threading.current_thread() is not threading.main_thread():
        yield
        return

    def late(*_):
        raise CannotRun(f"This took longer than {seconds} seconds.")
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


def common_options(parser, fail_on="medium"):
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text", help="how to print the report")
    parser.add_argument("--fail-on", choices=("low", "medium", "high", "never"), default=fail_on, help="the lowest level that gives exit code 1")


def finish(report, args):
    sys.stdout.write(report.show(args.format))
    return report.code(args.fail_on)


# ---- reading logs, ringing a bell and signing: used by the guards that watch or decide

def lines(path, follow=False, pause=0.5, stop=None):
    """The lines of a log. With follow, wait for new ones and go on when the log is rotated or cut."""
    if str(path) == "-":
        yield from (raw.rstrip("\r\n") for raw in sys.stdin)
        return
    try:
        stream = open(path, encoding="utf-8", errors="replace")
    except OSError as problem:
        raise CannotRun(f"{path} could not be read: {problem.strerror}") from None
    try:
        if follow:
            stream.seek(0, os.SEEK_END)
        rest = ""
        while not (stop and stop()):
            part = stream.readline(1_000_000)
            if part:
                rest += part
                if rest.endswith("\n") or not follow or len(rest) > 1_000_000:
                    yield rest.rstrip("\r\n")
                    rest = ""
                continue
            if not follow:
                return
            time.sleep(pause)
            try:
                now, here = os.stat(path), os.fstat(stream.fileno())
            except OSError:
                continue
            if now.st_ino != here.st_ino or now.st_size < stream.tell():
                stream.close()
                stream, rest = open(path, encoding="utf-8", errors="replace"), ""
    finally:
        stream.close()


def ring(guard, text, webhook="", data=None):
    """Say it on standard output, one JSON object a line, and tell a webhook when there is one."""
    message = {"time": stamp(), "guard": guard, "text": plain(text, 600), **({"data": data} if data else {})}
    print(json.dumps(message, ensure_ascii=False), flush=True)
    if not webhook:
        return True
    if not re.match(r"https://|http://(?:localhost|127\.0\.0\.1)[:/]", webhook):
        raise CannotRun("The webhook needs an https address.")
    body = json.dumps({"text": f"{guard}: {message['text']}"}).encode()
    for wait in (0, 1, 4):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(webhook, body, {"Content-Type": "application/json", "User-Agent": "securifu-guard"}), timeout=10):
                return True
        except OSError:
            continue
    print(json.dumps({"time": stamp(), "guard": guard, "text": "The webhook did not answer. This alarm was only written here."}), flush=True)
    return False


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


def load(path, what="file"):
    """A JSON object from a file, with a plain message when that fails."""
    try:
        doc = json.loads(pathlib.Path(path).read_text("utf-8"))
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
        payload, signatures = base64.b64decode(doc["payload"], validate=True), [base64.b64decode(item["sig"], validate=True) for item in doc["signatures"][:20]]
        if doc["payloadType"] != kind:
            raise CannotRun("This is another kind of signed file.")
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
