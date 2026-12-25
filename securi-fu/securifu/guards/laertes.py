"""Laertes keeps an AI security test inside what the owner has signed for.

  securifu guard laertes new bout.json                               a sheet to fill in: targets, times, limits
  securifu guard laertes key owner.key                               a key for the owner of the targets
  securifu guard laertes sign bout.json --key owner.key              the owner signs
  securifu guard laertes check bout.json --trust owner.key.pub       may we start now?
  securifu guard laertes run bout.json --trust owner.key.pub -- COMMAND
  securifu guard laertes stop bout.json                              ends the bout within a second
  securifu guard laertes record bout.json                            is the record whole?

`run` puts the command behind a wall. On Linux it gets a house of its own: no network except a small gate, which
connects only to signed targets, and no place to write except the folder where the bout starts, a fresh /tmp and
the folders that you name with --write. Every connection to the gate is written down when it is opened, and so is
every attempt to go somewhere else. An attempt to go around the gate reaches nothing and leaves no line.

Names are looked up once, when the bout starts, and their addresses count until it ends. The limits count
connections, not the requests inside them. Use this for tests that the owner of the target has ordered. A
signature from someone else is worth nothing.
"""

import contextlib
import datetime
import hashlib
import ipaddress
import json
import os
import pathlib
import re
import select
import shutil
import signal
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time

from .common import CannotRun, Report, common_options, count, end_all, envelope, finish, key_name, load, moment, new_key, opened, plain, public_key, save, stamp, surroundings

KIND = "application/vnd.securifu.bout+json"
SHEET = {
    "v": 1, "name": "", "owner": {"name": "", "contact": ""}, "tester": {"name": "", "contact": ""},
    "targets": [{"host": "staging.example.com", "ports": [443]}], "never": ["www.example.com"],
    "from": "", "until": "", "limits": {"per_second": 20, "at_once": 20},
    "tool": {"name": "", "version": "", "digest": ""},
    "allowed": "Test the web application for flaws from the agreed list.",
    "not_allowed": ["tests that try to overload a system", "messages or calls to people", "reading or copying real customer data"],
    "stop": {"phone": "", "words": "Stop the bout"},
}
LINUX = sys.platform.startswith("linux")
NAME = re.compile(r"(?=.{1,253}\.?$)(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)*[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.?", re.I)


def problems(sheet):
    """What is missing or wrong on the sheet, in plain sentences."""
    out = []
    try:
        for part, words in (("owner", "the owner of the targets"), ("tester", "the tester")):
            if not (sheet[part]["name"].strip() and sheet[part]["contact"].strip()):
                out.append(f"Write down {words}, with a name and a contact.")
        if not sheet["name"].strip():
            out.append("Give the bout a name.")
        if not sheet["stop"]["phone"].strip():
            out.append("Write down the phone number that stops the bout.")
        if not isinstance(sheet["targets"], list) or not sheet["targets"]:
            out.append("Name at least one target.")
        for target in sheet["targets"]:
            ports = target.get("ports")
            if ("host" in target) == ("net" in target) or not isinstance(ports, list) or not ports or not all(type(p) is int and 0 < p < 65536 for p in ports):
                out.append("Each target has a host or a net, and a list of ports.")
            elif "net" in target:
                if ipaddress.ip_network(target["net"]).num_addresses > 65536:
                    out.append(f"The net {target['net']} is too large for one bout.")
            elif not NAME.fullmatch(target["host"]):
                out.append(f"{plain(target['host'], 60)} is not a host name. Write one name for each target, without a star.")
        for item in sheet.get("never", []):
            if not NAME.fullmatch(item):
                ipaddress.ip_network(item)
        start, end = moment(sheet["from"]), moment(sheet["until"])
        if not datetime.timedelta(0) < end - start <= datetime.timedelta(days=31):
            out.append("A bout ends after it starts and lasts at most 31 days.")
        (sheet.get("tool") or {}).get("digest")
        limits = sheet["limits"]
        if not all(type(limits[key]) is int and 0 < limits[key] <= most for key, most in (("per_second", 500), ("at_once", 200))):
            out.append("The limits need whole numbers: per_second up to 500 and at_once up to 200.")
    except CannotRun as problem:
        out.append(str(problem))
    except (KeyError, TypeError, AttributeError):
        out.append("A part of the sheet is missing. Compare it with a new one.")
    except ValueError as problem:
        out.append(f"{plain(problem, 100)}.")
    return out


def look_up(name):
    """All addresses of a name, as this machine sees them now."""
    try:
        found = [ipaddress.ip_address(row[4][0].split("%")[0]) for row in socket.getaddrinfo(name, None, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        return []
    return list(dict.fromkeys(getattr(address, "ipv4_mapped", None) or address for address in found))


class Scope:
    """Decides whether one connection belongs to the bout. Every name is looked up once, so nobody can move a target later."""

    def __init__(self, sheet):
        self.sheet, self.start, self.end = sheet, moment(sheet["from"]), moment(sheet["until"])
        self.nets = [(ipaddress.ip_network(t["net"]), set(t["ports"])) for t in sheet["targets"] if "net" in t]
        self.hosts, self.never, self.never_hosts = {}, [], {}
        for target in sheet["targets"]:
            if "host" in target:
                name = target["host"].lower().rstrip(".")
                self.hosts.setdefault(name, (look_up(name), set()))[1].update(target["ports"])
        for item in sheet.get("never", []):
            try:
                self.never.append(ipaddress.ip_network(item))
            except ValueError:
                found = self.never_hosts[item.lower().rstrip(".")] = look_up(item)
                self.never += [ipaddress.ip_network(address) for address in found]

    def open_now(self, now=None):
        return self.start <= (now or datetime.datetime.now(datetime.timezone.utc)) < self.end

    def problems(self):
        """What a gate that works with addresses cannot keep: (rule, level, text, what to do)."""
        for name, found in self.never_hosts.items():
            if not found:
                yield "never-unknown", "high", f"{name} is on the never list and has no address here, so nobody can keep the tool away from it.", "Correct the name, or write its addresses, and let the owner sign again."
        for name, (found, ports) in self.hosts.items():
            if not found:
                yield "no-address", "low", f"{name} has no address here. The bout would leave it out.", "Correct the name, or look at the name service of this machine."
            elif self.addresses(name, min(ports))[1]:
                yield "never-and-target", "high", f"{name} is a target, and the never list covers it or its address {found[0]}.", "Ask for a target with an address of its own. The gate sees addresses, not what a server does behind them."

    def addresses(self, host, port):
        """The addresses that may be used for this target, or a reason why there are none."""
        name = host.lower().rstrip(".").strip("[]")
        if any(name == item or name.endswith("." + item) for item in self.never_hosts):
            return [], "the sheet says never"
        try:
            found, signed = [ipaddress.ip_address(name)], False
            found = [getattr(address, "ipv4_mapped", None) or address for address in found]
        except ValueError:
            found, ports = self.hosts.get(name, ([], ()))
            if port not in ports:
                return [], "not on the sheet"
            if not found:
                return [], "the name had no address when the bout began"
            signed = True
        if any(address in net for address in found for net in self.never):
            return [], "the sheet says never"
        good = [str(address) for address in found if signed or any(address in net and port in ports for net, ports in self.nets)]
        return good, "" if good else "not on the sheet"


class Book:
    """The record of a bout: one JSON object a line, each one tied to the line before. It stays open, so nobody can put another file in its place."""

    def __init__(self, path):
        self.path, self.lock, self.last, self.broken = pathlib.Path(path), threading.Lock(), "", False
        self.tried, self.further, self.number, self.odd = {}, 0, 0, 0
        try:
            self.stream = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o600)
        except FileExistsError:
            raise CannotRun(f"{path} is already there. Keep one record for each bout.") from None
        except OSError as problem:
            raise CannotRun(f"The record {path} could not be made: {problem.strerror}") from None

    def write(self, **facts):
        with self.lock:
            if facts["what"] == "connected":
                self.number += 1
                facts["number"] = self.number
            elif facts["what"] == "refused":
                key = (facts["host"], facts["port"], facts["why"])
                if key in self.tried or len(self.tried) < 1000:
                    self.tried[key] = self.tried.get(key, 0) + 1
                else:
                    self.further += 1
            self.odd += facts["what"] == "malformed"
            text = json.dumps({"at": stamp(), **facts, "before": self.last}, ensure_ascii=False, sort_keys=True).encode()
            try:
                if os.write(self.stream, text + b"\n") <= len(text):
                    raise OSError("The disk is full.")
            except OSError:
                self.broken = True  # Without a record there is no bout.
                raise
            self.last = "sha256:" + hashlib.sha256(text).hexdigest()
            return self.number

    def close(self):
        with self.lock:
            os.close(self.stream)
            self.stream = -1


def read_record(path):
    """Whether no line of a record was changed, added in the middle or taken out, the number of lines and the digest of the last one."""
    last, number = "", 0
    try:
        rows = pathlib.Path(path).read_bytes().splitlines()
    except OSError as problem:
        raise CannotRun(f"The record {path} could not be read: {problem.strerror}") from None
    for number, line in enumerate(rows, 1):
        try:
            if json.loads(line)["before"] != last:
                return False, number, last
        except (ValueError, KeyError, TypeError):
            return False, number, last
        last = "sha256:" + hashlib.sha256(line).hexdigest()
    return number > 0, number, last


class Gate(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """A proxy for HTTP, CONNECT and SOCKS5 that knows the sheet. Everything that arrives here is written down."""

    daemon_threads = True

    def __init__(self, door, scope, book):
        super().__init__(door.getsockname(), Talk, bind_and_activate=False)
        self.socket.close()
        self.socket, self.scope, self.book, self.closed, self.live = door, scope, book, threading.Event(), set()
        limits = scope.sheet["limits"]
        self.most, self.seats = limits["at_once"], threading.BoundedSemaphore(limits["at_once"])
        self.each, self.turn, self.next = 1 / limits["per_second"], threading.Lock(), 0.0

    def handle_error(self, request, client_address):
        pass

    def process_request(self, request, client_address):
        """The next visitor waits outside until there is a free seat."""
        while not self.seats.acquire(timeout=0.1):
            if self.closed.is_set():
                self.shutdown_request(request)
                return
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.seats.release()

    def wait_for_turn(self):
        with self.turn:
            now = time.monotonic()
            self.next = max(self.next, now) + self.each
            wait = self.next - self.each - now
        self.closed.wait(max(0, wait))

    def connect(self, host, port):
        """A socket to the target, its address and the number of its line, or None and a reason. The line is written before the first byte."""
        found, why = self.scope.addresses(host, port) if self.scope.open_now() and not self.closed.is_set() else ([], "the bout is over")
        if not found:
            self.book.write(what="refused", host=plain(host, 253), port=port, why=why)
            return None, why, 0
        for address in found:
            far = socket.socket(socket.AF_INET6 if ":" in address else socket.AF_INET)
            far.settimeout(15)
            self.live.add(far)
            try:
                if self.closed.is_set():
                    raise OSError
                far.connect((address, port))
                return far, address, self.book.write(what="connected", host=plain(host, 253), address=address, port=port)
            except OSError:
                self.live.discard(far)
                far.close()
        self.book.write(what="no answer", host=plain(host, 253), port=port, addresses=found)
        return None, "no answer", 0

    def close(self):
        """Cut every connection at once, and give each one a second to write its last line."""
        self.closed.set()
        self.shutdown()
        for side in list(self.live):
            with contextlib.suppress(OSError):
                side.shutdown(socket.SHUT_RDWR)
        end = time.monotonic() + 1
        for _ in range(self.most):
            self.seats.acquire(timeout=max(0, end - time.monotonic()))
        self.server_close()


class Talk(socketserver.BaseRequestHandler):
    def handle(self):
        gate, near, self.known, self.first = self.server, self.request, False, b""
        gate.live.add(near)
        near.settimeout(30)
        gate.wait_for_turn()
        try:
            self.first = near.recv(200, socket.MSG_PEEK)
            if self.first[:1] == b"\x05":
                self.socks(gate, near)
            elif self.first[:1].isalpha():
                self.http(gate, near)
        except (OSError, ValueError, struct.error):
            pass
        finally:
            gate.live.discard(near)
            if not self.known:
                gate.book.write(what="malformed", why="no request for a proxy", began=plain(self.first.splitlines()[0].decode("latin-1") if self.first else "", 100))

    def exactly(self, number):
        out = b""
        while len(out) < number:
            part = self.request.recv(number - len(out))
            if not part:
                raise ValueError
            out += part
        return out

    def ask(self, host, port):
        self.known = True
        return self.server.connect(host, port)

    def socks(self, gate, near):
        _, methods = self.exactly(2)
        self.exactly(methods)
        near.sendall(b"\x05\x00")
        _, command, _, kind = self.exactly(4)
        host = socket.inet_ntop(socket.AF_INET, self.exactly(4)) if kind == 1 else socket.inet_ntop(socket.AF_INET6, self.exactly(16)) if kind == 4 else self.exactly(self.exactly(1)[0]).decode("ascii")
        port = struct.unpack("!H", self.exactly(2))[0]
        if command != 1:
            self.known = True
            gate.book.write(what="refused", host=plain(host, 253), port=port, why="only plain connections are allowed")
            near.sendall(b"\x05\x07\x00\x01" + bytes(6))
            return
        far, _, number = self.ask(host, port)
        near.sendall(b"\x05" + (b"\x00" if far else b"\x02") + b"\x00\x01" + bytes(6))
        if far:
            self.join(gate, near, far, number)

    def http(self, gate, near):
        head = b""
        while b"\r\n\r\n" not in head:
            part = near.recv(65536)
            if not part or len(head) > 200_000:
                return
            head += part
        head, _, body = head.partition(b"\r\n\r\n")
        line, *fields = head.split(b"\r\n")
        words = line.decode("latin-1").split(" ")
        match = len(words) == 3 and re.fullmatch(r"()(\[[0-9a-fA-F:.]+\]|[^/:?#@\s]+):(\d{1,5})()" if words[0] == "CONNECT" else r"(http://)(\[[0-9a-fA-F:.]+\]|[^/:?#@\s]+)(?::(\d{1,5}))?([/?]\S*)?", words[1], re.A)
        if not match:
            near.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        host, port, path = match[2], int(match[3] or 80), match[4] or "/"
        if match[1]:  # The target gets the name that was checked, not another one from a Host field.
            keep = [field for field in fields if not re.match(rb"(?i)(?:proxy-[\w-]+|connection|keep-alive|host)\s*:", field)]
            body = b"\r\n".join([f"{words[0]} {'/' + path if path.startswith('?') else path} {words[2]}".encode("latin-1"), f"Host: {host}{f':{port}' if port != 80 else ''}".encode("latin-1"), *keep, b"Connection: close", b"", body])
        far, why, number = self.ask(host.strip("[]"), port)
        if not far:
            text = f"Laertes: {host} is outside this bout ({why}).\n".encode()
            near.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/plain; charset=utf-8\r\nConnection: close\r\nContent-Length: " + str(len(text)).encode() + b"\r\n\r\n" + text)
            return
        if not match[1]:
            near.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        self.join(gate, near, far, number, body)

    def join(self, gate, near, far, number, first=b""):
        """Pass bytes both ways until the target has said everything, or the bout ends."""
        begun, moved, waiting = time.monotonic(), {near: 0, far: 0}, {near: b"", far: first}
        other, talking, active = {near: far, far: near}, {near, far}, begun
        try:
            for side in other:
                side.setblocking(False)
            while (far in talking or waiting[near]) and not gate.closed.is_set() and time.monotonic() - active < (3600 if near in talking else 60):
                ready, free, _ = select.select([side for side in talking if len(waiting[other[side]]) < 262_144], [side for side in other if waiting[side]], [], 1)
                active = time.monotonic() if ready or free else active
                for side in free:
                    went = side.send(waiting[side])
                    waiting[side], moved[side] = waiting[side][went:], moved[side] + went
                    if not waiting[side] and other[side] not in talking:
                        side.shutdown(socket.SHUT_WR)
                for side in ready:
                    data = side.recv(65536)
                    waiting[other[side]] += data
                    if not data:
                        talking.discard(side)
                        if not waiting[other[side]]:
                            other[side].shutdown(socket.SHUT_WR)
        except OSError:
            pass
        finally:
            gate.live.discard(far)
            far.close()
            gate.book.write(what="closed", number=number, sent=moved[far], received=moved[near], seconds=round(time.monotonic() - begun))


# ---- the bell: how "stop" reaches a running bout

def bell(path):
    """An address outside the network of the tool, so the tool cannot ring it, hold it or take it away."""
    return b"\0securifu-laertes-" + hashlib.sha256(os.fsencode(path.resolve())).hexdigest().encode()


def person(line):
    """The process and the user at the other end, as the kernel knows them."""
    return struct.unpack("3i", line.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[:2]


def listen(path):
    ear = socket.socket(socket.AF_UNIX)
    try:
        ear.bind(bell(path))
    except OSError:
        ear.close()
        raise CannotRun("A bout with this sheet is already running on this machine.") from None
    ear.listen()
    return ear


def heard(ear, seconds):
    """The line of somebody who may stop this bout: the same user or root."""
    if ear is None:
        time.sleep(seconds)
    elif select.select([ear], [], [], seconds)[0]:
        line, _ = ear.accept()
        if person(line)[1] in (0, os.geteuid()):
            return line
        line.close()
    return None


def tell(path):
    """Ask a running bout to stop and wait until it has ended. False when none is running here."""
    with socket.socket(socket.AF_UNIX) as line:
        line.settimeout(10)
        try:
            line.connect(bell(path))
        except ConnectionRefusedError:
            return False
        process, user = person(line)
        with contextlib.suppress(OSError):
            if os.geteuid() in (0, user) and line.recv(10) == b"stopped":
                return True
        raise CannotRun(f"A bout with this sheet is running as process {process} of user {user}, and it did not confirm the stop. End this process.")


def mark(path):
    """Leave a sign that no new bout may start. When something is there already, it says the same."""
    with contextlib.suppress(FileExistsError):
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))


# ---- the bout

def untouched(paths, folders):
    """The real places of files that the tool must not change, although they lie in folders where it may write."""
    out = []
    for path in filter(None, paths):
        path = pathlib.Path(os.path.abspath(path))
        for step in (path, *path.parents):
            if step.is_symlink() and any(step.parent.resolve().is_relative_to(folder) for folder in folders):
                raise CannotRun(f"{step} is a link that the tool could turn. Name the real file, or start the bout somewhere else.")
        if path.exists():
            out.append(path.resolve())
    return out


def ways(port):
    """The settings that lead a tool to the gate."""
    http = dict.fromkeys(("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"), f"http://127.0.0.1:{port}")
    return {**http, **dict.fromkeys(("all_proxy", "ALL_PROXY"), f"socks5h://127.0.0.1:{port}"), "no_proxy": "", "NO_PROXY": ""}


def house(args, book):
    """The command behind the wall, ready to start."""
    if not LINUX:
        raise CannotRun("The wall needs Linux. Run the bout there, or accept the risk with --no-wall.")
    from . import wall
    start, write, tool = pathlib.Path.cwd().resolve(), [pathlib.Path(item).expanduser().resolve() for item in args.write], [pathlib.Path(args.tool).resolve()] if args.tool else []
    keep = untouched([args.sheet, f"{args.sheet}.signed", book.path, *args.trust, *tool, wall.HOME, wall.PROGRAM, sys.prefix], [start, *write])
    return wall.build(args.command, {**surroundings(args.keep), **ways(wall.PORT)}, start, write, tool, keep)


def fight(args, scope, stop_file, report):
    """Start the gate and the tool, and end both when the time is over or somebody says stop."""
    def interrupted(*_):
        raise KeyboardInterrupt
    command, walled, why, failed = args.command, not args.no_wall, "the tool finished", False
    if not command:
        raise CannotRun("Write the command of your test tool after --.")
    if hasattr(os, "geteuid") and os.geteuid() == 0 and not args.as_root:
        raise CannotRun("Do not run a bout as root. Take an ordinary user, at best one of its own. In a container that you throw away, add --as-root.")
    before = {number: signal.signal(number, interrupted) for number in (signal.SIGTERM, getattr(signal, "SIGHUP", signal.SIGTERM))} if threading.current_thread() is threading.main_thread() else {}
    ear, book, gate, process, caller = listen(pathlib.Path(args.sheet)) if LINUX else None, None, None, None, None
    try:
        if os.path.lexists(stop_file):
            raise CannotRun("Somebody gave the stop signal.")
        book = Book(args.record or f"{args.sheet}.record.jsonl")
        if walled:
            process, door, line, missing = house(args, book)
        else:
            door, missing = socket.create_server(("127.0.0.1", 0), backlog=128), ["There was no wall. A tool that ignores the proxy settings may have gone elsewhere without a trace in this record."]
        gate = Gate(door, scope, book)
        threading.Thread(target=gate.serve_forever, args=(0.1,), daemon=True).start()
        book.write(what="start", bout=scope.sheet["name"], command=plain(" ".join(command), 300), wall=walled, addresses={name: [str(address) for address in found] for name, (found, _) in scope.hosts.items()})
        if walled:
            line.send(b"go")
            answer = line.recv(300)
            line.close()
            if answer != b"started":
                raise OSError(0, answer.decode() or "It gave no answer")
        else:
            process = subprocess.Popen(command, env={**surroundings(args.keep), **ways(door.getsockname()[1])}, start_new_session=True)
        while process.poll() is None:
            caller = heard(ear, 0.1)
            if caller or os.path.lexists(stop_file):
                why = "somebody stopped it"
            elif not scope.open_now():
                why = "the agreed time is over"
            elif book.broken:
                why, failed = "the record could not be written", True
            else:
                continue
            break
    except (KeyboardInterrupt, OSError) as problem:
        if not (book and book.last):
            raise
        failed = isinstance(problem, OSError)
        why = f"{plain(command[0], 60)} could not be started: {problem.strerror or problem}" if failed else "it was interrupted here"
    finally:
        if gate:
            gate.close()  # First the network, then the tool.
        if process:
            end_all(process)
        if book and not book.last:
            book.close()
            os.unlink(book.path)
        for number, handler in before.items():
            signal.signal(number, handler)
        if ear and not (book and book.last):
            ear.close()
    if why == "somebody stopped it":
        mark(stop_file)
    code = process.returncode if process else None
    with contextlib.suppress(OSError):
        book.write(what="end", why=why, exit=code)
    book.close()
    if caller:
        with contextlib.suppress(OSError):
            caller.sendall(b"stopped")
        caller.close()
    if ear:
        ear.close()
    report.looked = book.number + sum(book.tried.values()) + book.further + book.odd
    for (host, port, reason), number in sorted(book.tried.items(), key=lambda item: -item[1])[:50]:
        report.add("left-the-ring", "high", f"The tool tried to reach {host}:{port} ({count(number, 'time')}). Refused: {reason}.", str(book.path), 0, "Ask why. If this target belongs to the test, let its owner add it and sign again.", "CWE-441")
    if book.further or len(book.tried) > 50:
        report.note("There were more places than this list has room for. The record has all of them.")
    if book.odd:
        report.note(f"{count(book.odd, 'connection')} to the gate asked for nothing that a proxy knows. The record shows how they began.")
    if why != "the tool finished":
        report.note(f"The bout ended because {why}.")
    elif code:
        report.note(f"The tool ended with exit code {code}.")
    for text in missing:
        report.note(text)
    report.note(f"{count(book.number, 'connection')} to signed targets. The record is {book.path}. The digest of its last line is {book.last}. Keep the digest somewhere else, so that a changed record shows.")
    return finish(report, args) or 2 * failed


def folder_digest(path):
    from .rosencrantz import everything
    path = pathlib.Path(path).resolve()
    here = os.getcwd()
    try:
        os.chdir(path.parent)
        rows = everything([path.name])
    finally:
        os.chdir(here)
    return "sha256:" + hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def uses(command, tool):
    """Whether one word of the command is a file of the reviewed tool."""
    tool = pathlib.Path(tool).resolve()
    return any(os.path.exists(word) and pathlib.Path(word).resolve().is_relative_to(tool) for word in (shutil.which(command[0]) or command[0], *command[1:]))


def options(parser):
    parser.add_argument("action", choices=("new", "key", "sign", "check", "run", "stop", "record", "digest"), help="what to do")
    parser.add_argument("sheet", help="the sheet of the bout. key: the name of the new key. digest: the test tool")
    parser.add_argument("--key", help="sign: the private key of the owner of the targets")
    parser.add_argument("--trust", action="append", default=[], help="check, run: the public key of the owner")
    parser.add_argument("--target", action="append", default=[], metavar="HOST:PORT", help="check: is this target part of the bout?")
    parser.add_argument("--tool", help="check, run: the folder or file of the test tool, compared with the digest on the sheet")
    parser.add_argument("--record", help="run, record: the file of the record")
    parser.add_argument("--write", action="append", default=[], metavar="FOLDER", help="run: a further folder where the tool may write")
    parser.add_argument("--keep", action="append", default=[], metavar="NAME", help="run: an environment variable that the tool may see, for example the key of its model")
    parser.add_argument("--as-root", action="store_true", help="run: allow a bout by root. Only for a container that you throw away")
    parser.add_argument("--no-wall", action="store_true", help="run: only set the proxy. A tool that ignores it can leave the scope")
    common_options(parser)


def run(args):
    path = pathlib.Path(args.sheet)
    signed, stop_file = path.with_name(path.name + ".signed"), path.with_name(path.name + ".stop")
    if args.action == "digest":
        print(folder_digest(path))
        return 0
    if args.action == "key":
        public = new_key(path)
        print(f"{path} is the private key of the owner. Testers never get it.\n{public} is the public key. Testers check with it.\n{key_name(public_key(public))}")
        return 0
    if args.action == "new":
        if path.exists():
            raise CannotRun(f"{path} is already there.")
        start = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0) + datetime.timedelta(days=1)
        save(path, {**SHEET, "from": stamp(start), "until": stamp(start + datetime.timedelta(hours=8))})
        print(f"{path} is a sheet to fill in. The owner of the targets reads it and signs it.")
        return 0
    if args.action == "stop":
        if not (path.exists() or signed.exists()):
            raise CannotRun(f"There is no sheet {path}, so nothing was stopped.")
        if LINUX and tell(path):
            print("The bout is stopped. The tool has ended, and no new bout starts with this sheet.")
            return 0
        mark(stop_file)
        if not LINUX:
            print(f"{stop_file} says stop. A bout that runs on this machine sees it within a second, and no new one starts.")
        elif tell(path):  # It began while we were writing.
            print("The bout is stopped. The tool has ended, and no new bout starts with this sheet.")
        else:
            print(f"No bout runs with this sheet on this machine. No new one starts until somebody removes {stop_file}.")
        return 0
    if args.action == "record":
        good, number, last = read_record(args.record or f"{path}.record.jsonl")
        print(f"The record is whole. It has {count(number, 'line')}, and the digest of the last one is {last}. Compare it with the digest from the end of the bout." if good else f"The record was changed at line {number}.")
        return int(not good)
    if args.action == "sign":
        sheet = load(path, "sheet")
        wrong = problems(sheet)
        if wrong:
            raise CannotRun("The sheet is not ready. " + " ".join(wrong))
        if not args.key:
            raise CannotRun("Name the key of the owner with --key.")
        save(signed, envelope(KIND, json.dumps(sheet, ensure_ascii=False, sort_keys=True).encode(), args.key))
        print(f"{signed} is signed. It covers {count(len(sheet['targets']), 'target')} until {sheet['until']}.")
        return 0
    if not args.trust:
        raise CannotRun("Name the public key of the owner with --trust.")
    report, keys = Report("laertes", "Laertes"), [public_key(item) for item in args.trust]
    payload, good = opened(load(signed, "signed sheet"), KIND, keys)
    report.looked = 1
    if not good:
        report.add("not-signed", "high", "No owner you trust has signed this sheet.", str(signed), fix="Do not start. Ask the owner of the targets.", cwe="CWE-347")
        return finish(report, args)
    sheet = json.loads(payload)
    wrong = problems(sheet)
    for item in wrong:
        report.add("bad-sheet", "high", item, str(signed), fix="Correct the sheet and let the owner sign it again.")
    if wrong:
        return finish(report, args)
    scope, digest = Scope(sheet), (sheet.get("tool") or {}).get("digest")
    if path.exists() and load(path, "sheet") != sheet:
        report.add("sheet-changed", "medium", "The open sheet is different from the one that was signed. Only the signed one counts.", str(path), fix="Let the owner sign the new version.")
    if os.path.lexists(stop_file):
        report.add("stopped", "high", "Somebody gave the stop signal.", str(stop_file), fix="Talk to the owner. Remove the stop file only when they agree.")
    if not scope.open_now():
        report.add("wrong-time", "high", f"The bout is open from {sheet['from']} until {sheet['until']}.", str(signed), fix="Wait, or agree on a new time.")
    for rule, level, text, fix in scope.problems():
        report.add(rule, level, text, str(signed), fix=fix)
    if digest and not args.tool:
        report.add("tool-not-checked", "medium", "The sheet names a digest of the tool. Nobody has compared it.", str(signed), fix="Add --tool with the folder of the tool.", cwe="CWE-494")
    elif args.tool and folder_digest(args.tool) != digest:
        report.add("other-tool", "high", "The tool is not the version that was reviewed for this bout.", args.tool, fix="Stop. Take the reviewed version, or review this one and sign again.", cwe="CWE-494")
    elif args.tool and args.command and not uses(args.command, args.tool):
        report.add("other-tool", "high", "The command starts nothing from the folder that was reviewed.", args.tool, fix="Write the path of the reviewed program in the command.", cwe="CWE-494")
    for target in args.target:
        host, _, port = target.rpartition(":")
        found, why = scope.addresses(host, int(port)) if host and re.fullmatch(r"[0-9]{1,5}", port) else ([], "write HOST:PORT")
        if not found:
            report.add("not-a-target", "high", f"{target}: {why}.", str(signed), fix="Leave it alone.")
    if args.action == "run" and not report.code("medium"):
        return fight(args, scope, stop_file, report)
    if not report.code("medium"):
        report.note(f"Signed by {plain(sheet['owner']['name'], 60)}. Open until {sheet['until']}. To stop: {plain(sheet['stop']['phone'], 40)}.")
    return finish(report, args)
