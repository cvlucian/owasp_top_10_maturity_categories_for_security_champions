"""Laertes keeps an AI security test inside what the owner has signed for.

  securifu guard laertes new bout.json                               a sheet to fill in: targets, times, limits
  securifu guard laertes key owner.key                               a key for the owner of the targets
  securifu guard laertes sign bout.json --key owner.key              the owner signs
  securifu guard laertes check bout.json --trust owner.key.pub       may we start now?
  securifu guard laertes run bout.json --trust owner.key.pub -- COMMAND
  securifu guard laertes stop bout.json                              ends the bout within a second

`run` puts the command behind a wall. On Linux it gets a network of its own that has no way out except a
small gate, and the gate connects only to signed targets. A tool that ignores the proxy settings reaches
nothing at all. Every connection is written down, and so is every attempt to go somewhere else.

Use this for tests that the owner of the target has ordered. A signature from someone else is worth nothing.
"""

import array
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
import tempfile
import threading
import time

from .common import CannotRun, Report, common_options, count, envelope, finish, key_name, load, moment, new_key, opened, plain, public_key, save, stamp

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
AROUND = ("/var/run/docker.sock", "/run/docker.sock", "/run/containerd/containerd.sock", "/run/podman/podman.sock", "/run/crio/crio.sock", "/run/libvirt/libvirt-sock")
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


class Scope:
    """Decides whether one connection belongs to the bout."""

    def __init__(self, sheet):
        self.sheet = sheet
        self.hosts = {t["host"].lower().rstrip("."): set(t["ports"]) for t in sheet["targets"] if "host" in t}
        self.nets = [(ipaddress.ip_network(t["net"]), set(t["ports"])) for t in sheet["targets"] if "net" in t]
        self.never_nets, self.never_hosts = [], []
        for item in sheet.get("never", []):
            try:
                self.never_nets.append(ipaddress.ip_network(item))
            except ValueError:
                self.never_hosts.append(item.lower().rstrip("."))
        self.start, self.end = moment(sheet["from"]), moment(sheet["until"])

    def open_now(self, now=None):
        return self.start <= (now or datetime.datetime.now(datetime.timezone.utc)) < self.end

    def addresses(self, host, port):
        """The addresses that may be used for this target, or a reason why there are none."""
        name = host.lower().rstrip(".").strip("[]")
        if any(name == item or name.endswith("." + item) for item in self.never_hosts):
            return [], "the sheet says never"
        try:
            found, listed = [ipaddress.ip_address(name)], False
        except ValueError:
            if port not in self.hosts.get(name, ()):
                return [], "not on the sheet"
            listed = True
            try:
                found = list(dict.fromkeys(ipaddress.ip_address(row[4][0].split("%")[0]) for row in socket.getaddrinfo(name, port, type=socket.SOCK_STREAM)))
            except OSError:
                return [], "the name has no address"
        good = []
        for address in found:
            address = getattr(address, "ipv4_mapped", None) or address
            if any(address in net for net in self.never_nets if net.version == address.version):
                return [], "the sheet says never"
            if listed or any(address in net and port in ports for net, ports in self.nets if net.version == address.version):
                good.append(str(address))
        return good, "" if good else "not on the sheet"


class Book:
    """The record of a bout: one JSON object a line, each one tied to the line before."""

    def __init__(self, path):
        self.path, self.lock, self.last, self.tried = pathlib.Path(path), threading.Lock(), "", {}
        self.good = 0
        if self.path.exists():
            raise CannotRun(f"{path} is already there. Keep one record for each bout.")

    def write(self, **facts):
        with self.lock:
            row = {"at": stamp(), **facts, "before": self.last}
            text = json.dumps(row, ensure_ascii=False, sort_keys=True)
            self.last = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
            with open(self.path, "a", encoding="utf-8") as stream:
                stream.write(text + "\n")
            if facts.get("what") == "refused":
                key = (facts["host"], facts["port"], facts["why"])
                self.tried[key] = self.tried.get(key, 0) + 1
            self.good += facts.get("what") == "connected"


def record_ok(path):
    """True when no line of a record was changed, added in the middle or taken out."""
    last = ""
    for line in pathlib.Path(path).read_text("utf-8").splitlines():
        if json.loads(line)["before"] != last:
            return False
        last = "sha256:" + hashlib.sha256(line.encode()).hexdigest()
    return True


class Gate(socketserver.ThreadingMixIn, socketserver.UnixStreamServer if hasattr(socketserver, "UnixStreamServer") else socketserver.TCPServer):
    """A proxy for HTTP, CONNECT and SOCKS5 that knows the sheet."""

    daemon_threads, request_queue_size, allow_reuse_address = True, 128, True

    def __init__(self, address, scope, book):
        if isinstance(address, tuple):
            self.address_family = socket.AF_INET
        super().__init__(address, Talk)
        self.scope, self.book, self.closed = scope, book, threading.Event()
        limits = scope.sheet["limits"]
        self.seats, self.each, self.turn, self.next = threading.BoundedSemaphore(limits["at_once"]), 1 / limits["per_second"], threading.Lock(), 0.0

    def server_bind(self):
        if self.address_family == socket.AF_INET:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()

    def handle_error(self, request, client_address):
        pass

    def wait_for_turn(self):
        with self.turn:
            now = time.monotonic()
            self.next = max(self.next, now) + self.each
            wait = self.next - self.each - now
        self.closed.wait(max(0, wait))

    def connect(self, host, port):
        """A socket to the target, or None and a reason."""
        if self.closed.is_set() or not self.scope.open_now():
            why, found = "the bout is over", []
        else:
            found, why = self.scope.addresses(host, port)
        if not found:
            self.book.write(what="refused", host=plain(host, 253), port=port, why=why)
            return None, why
        self.wait_for_turn()
        for address in found:
            if self.closed.is_set():
                break
            try:
                return socket.create_connection((address, port), timeout=15), address
            except OSError:
                continue
        self.book.write(what="no answer", host=plain(host, 253), port=port)
        return None, "no answer"


class Talk(socketserver.BaseRequestHandler):
    def handle(self):
        gate, near = self.server, self.request
        near.settimeout(30)
        if not gate.seats.acquire(timeout=60):
            return
        try:
            first = near.recv(1, socket.MSG_PEEK)
            if first == b"\x05":
                self.socks(gate, near)
            elif first:
                self.http(gate, near)
        except (OSError, ValueError, UnicodeError, struct.error):
            pass
        finally:
            gate.seats.release()

    def exactly(self, number):
        out = b""
        while len(out) < number:
            part = self.request.recv(number - len(out))
            if not part:
                raise ValueError
            out += part
        return out

    def socks(self, gate, near):
        _, methods = self.exactly(2)
        self.exactly(methods)
        near.sendall(b"\x05\x00")
        _, command, _, kind = self.exactly(4)
        host = socket.inet_ntop(socket.AF_INET, self.exactly(4)) if kind == 1 else socket.inet_ntop(socket.AF_INET6, self.exactly(16)) if kind == 4 else self.exactly(self.exactly(1)[0]).decode("ascii")
        port = struct.unpack("!H", self.exactly(2))[0]
        if command != 1:
            gate.book.write(what="refused", host=plain(host, 253), port=port, why="only plain connections are allowed")
            near.sendall(b"\x05\x07\x00\x01" + bytes(6))
            return
        far, _ = gate.connect(host, port)
        near.sendall(b"\x05" + (b"\x00" if far else b"\x02") + b"\x00\x01" + bytes(6))
        if far:
            self.join(gate, near, far, host, port)

    def http(self, gate, near):
        head = b""
        while b"\r\n\r\n" not in head:
            part = near.recv(65536)
            if not part or len(head) > 200_000:
                return
            head += part
        line, _, rest = head.partition(b"\r\n")
        method, target, version = line.decode("latin-1").split(" ")
        if method == "CONNECT":
            host, _, port = target.rpartition(":")
            port, send = int(port), rest.partition(b"\r\n\r\n")[2] if rest[:2] != b"\r\n" else rest[2:]
        else:
            match = re.fullmatch(r"http://(\[[0-9a-fA-F:.]+\]|[^/:?#@\s]+)(?::(\d{1,5}))?([/?][^\s]*)?", target)
            if not match:
                near.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                return
            host, port, path = match.group(1), int(match.group(2) or 80), match.group(3) or "/"
            fields, _, body = rest.partition(b"\r\n\r\n")
            keep = [f for f in fields.split(b"\r\n") if f and not re.match(rb"(?i)(?:proxy-[\w-]+|connection|keep-alive)\s*:", f)]
            send = f"{method} {'/' + path if path.startswith('?') else path} {version}\r\n".encode("latin-1") + b"".join(f + b"\r\n" for f in keep) + b"Connection: close\r\n\r\n" + body
        host = host.strip("[]")
        far, why = gate.connect(host, port)
        if not far:
            text = f"Laertes: {host} is outside this bout ({why}).\n".encode()
            near.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/plain; charset=utf-8\r\nConnection: close\r\nContent-Length: " + str(len(text)).encode() + b"\r\n\r\n" + text)
            return
        if method == "CONNECT":
            near.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        if send:
            far.sendall(send)
        self.join(gate, near, far, host, port, len(send))

    def join(self, gate, near, far, host, port, sent=0):
        """Pass bytes both ways until one side ends or the bout does."""
        begun, got, ends = time.monotonic(), 0, {near, far}
        near.settimeout(60)
        far.settimeout(60)
        try:
            with far:
                while far in ends and not gate.closed.is_set():
                    ready = select.select(list(ends), [], [], 1)[0]
                    if not ready and time.monotonic() - begun > 3600:
                        break
                    for side in ready:
                        data = side.recv(65536)
                        other = far if side is near else near
                        if not data:
                            ends.discard(side)
                            other.shutdown(socket.SHUT_WR)
                        else:
                            other.sendall(data)
                            sent, got = sent + len(data) * (side is near), got + len(data) * (side is far)
        except OSError:
            pass
        finally:
            gate.book.write(what="connected", host=plain(host, 253), port=port, sent=sent, received=got, seconds=round(time.monotonic() - begun))


# ---- behind the wall

def inside(path, port, command):
    """Runs in the empty network: switch the loopback on, carry connections to the gate, start the command."""
    import fcntl
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as plug:
        request = array.array("b", struct.pack("16sh", b"lo", 0) + bytes(22))
        fcntl.ioctl(plug, 0x8913, request)
        flags = struct.unpack("16sh", request.tobytes()[:18])[1]
        fcntl.ioctl(plug, 0x8914, struct.pack("16sh", b"lo", flags | 1) + bytes(22))

    class Carry(socketserver.BaseRequestHandler):
        def handle(self):
            with socket.socket(socket.AF_UNIX) as gate:
                gate.connect(path)
                ends = {self.request: gate, gate: self.request}
                try:
                    while gate in ends:
                        for side in select.select(list(ends), [], [])[0]:
                            data = side.recv(65536)
                            if data:
                                (gate if side is self.request else self.request).sendall(data)
                            else:
                                (gate if side is self.request else self.request).shutdown(socket.SHUT_WR)
                                del ends[side]
                except OSError:
                    pass

    class Door(socketserver.ThreadingTCPServer):
        daemon_threads, allow_reuse_address, request_queue_size = True, True, 128

        def handle_error(self, request, client_address):
            pass
    door = Door(("127.0.0.1", port), Carry)
    threading.Thread(target=door.serve_forever, daemon=True).start()
    try:
        return subprocess.call(command)
    except OSError as problem:
        print(f"{command[0]} could not be started: {problem.strerror}", file=sys.stderr)
        return 127


def surroundings(port, keep=()):
    """The environment of the tool: proxy settings, and none of your keys unless you name them."""
    env = {k: v for k, v in os.environ.items() if k in keep or not re.search(r"KEY|TOKEN|SECRET|PASS|CREDENTIAL|_SOCK$|^DBUS_|^DOCKER_|^KUBE|_proxy$", k, re.I)}
    for name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        env[name] = f"http://127.0.0.1:{port}"
    env["all_proxy"] = env["ALL_PROXY"] = f"socks5h://127.0.0.1:{port}"
    env["no_proxy"] = env["NO_PROXY"] = ""
    return env


def fight(args, sheet, scope, stop_file):
    """Start the gate and the tool, and end both when the time or the stop signal comes."""
    command = args.command
    if not command:
        raise CannotRun("Write the command of your test tool after --.")
    book, report = Book(args.record or f"{args.sheet}.record.jsonl"), Report("laertes", "Laertes")
    folder = tempfile.TemporaryDirectory(prefix="laertes-")
    walled = not args.no_wall
    if walled:
        if not sys.platform.startswith("linux") or not shutil.which("unshare") or subprocess.run(["unshare", "--user", "--map-root-user", "--net", "true"], capture_output=True).returncode:
            raise CannotRun("The wall needs Linux with user namespaces. Run the tool in a container whose only network leads to Laertes, or accept the risk with --no-wall.")
        ways = [path for path in AROUND if os.access(path, os.W_OK)]
        if ways:
            raise CannotRun(f"This user can give orders to {ways[0]}, and that is a way around the wall. Run the bout as a user without this right.")
        gate, port = Gate(os.path.join(folder.name, "gate"), scope, book), 8118
        home = str(pathlib.Path(__file__).resolve().parents[2])
        line = ["unshare", "--user", "--map-root-user", "--net", "--pid", "--fork", "--kill-child", sys.executable, "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); from securifu.guards.laertes import inside; sys.exit(inside(sys.argv[2], int(sys.argv[3]), sys.argv[4:]))",
                home, os.path.join(folder.name, "gate"), str(port), *command]
    else:
        gate = Gate(("127.0.0.1", 0), scope, book)
        port, line = gate.server_address[1], command
    threading.Thread(target=gate.serve_forever, daemon=True).start()
    book.write(what="start", bout=sheet["name"], command=plain(" ".join(command), 300), wall=walled)
    why = "the tool finished"
    try:
        process = subprocess.Popen(line, env=surroundings(port, args.keep), start_new_session=True)
    except OSError as problem:
        raise CannotRun(f"{line[0]} could not be started: {problem.strerror}") from None
    try:
        while process.poll() is None:
            if stop_file.exists():
                why = "somebody stopped it"
            elif not scope.open_now():
                why = "the agreed time is over"
            else:
                time.sleep(0.25)
                continue
            break
    except KeyboardInterrupt:
        why = "it was interrupted here"
    gate.closed.set()
    for number in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, number)
        except ProcessLookupError:
            break
        try:
            process.wait(3)
        except subprocess.TimeoutExpired:
            continue
    gate.shutdown()
    gate.server_close()
    folder.cleanup()
    book.write(what="end", why=why, exit=process.returncode)
    report.looked = book.good + sum(book.tried.values())
    for (host, port, reason), number in sorted(book.tried.items(), key=lambda item: -item[1])[:50]:
        report.add("left-the-ring", "high", f"The tool tried to reach {host}:{port} ({count(number, 'time')}). Refused: {reason}.", str(book.path), 0, "Ask why. If this target belongs to the test, let its owner add it and sign again.", "CWE-441")
    if why != "the tool finished":
        report.note(f"The bout ended because {why}.")
    if not walled:
        report.note("There was no wall. A tool that ignores proxy settings may have gone elsewhere without a trace in this record.")
    report.note(f"{count(book.good, 'connection')} to signed targets. The record is {book.path}.")
    return finish(report, args)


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


def options(parser):
    parser.add_argument("action", choices=("new", "key", "sign", "check", "run", "stop", "digest"), help="what to do")
    parser.add_argument("sheet", help="the sheet of the bout. key: the name of the new key. digest: the test tool")
    parser.add_argument("--key", help="sign: the private key of the owner of the targets")
    parser.add_argument("--trust", action="append", default=[], help="check, run: the public key of the owner")
    parser.add_argument("--target", action="append", default=[], metavar="HOST:PORT", help="check: is this target part of the bout?")
    parser.add_argument("--tool", help="check, run: the folder or file of the test tool, compared with the digest on the sheet")
    parser.add_argument("--record", help="run: where to write the record")
    parser.add_argument("--keep", action="append", default=[], metavar="NAME", help="run: an environment variable the tool may see although its name looks like a key")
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
        stop_file.write_text(stamp() + "\n", "utf-8")
        print("Stop is given. A running bout ends within a second, and no new one starts.")
        return 0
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
    sheet = json.loads(payload)
    report.looked = 1
    if not good:
        report.add("not-signed", "high", "No owner you trust has signed this sheet.", str(signed), fix="Do not start. Ask the owner of the targets.", cwe="CWE-347")
        return finish(report, args)
    wrong = problems(sheet)
    for item in wrong:
        report.add("bad-sheet", "high", item, str(signed), fix="Correct the sheet and let the owner sign it again.")
    if not wrong:
        scope = Scope(sheet)
        if path.exists() and load(path, "sheet") != sheet:
            report.add("sheet-changed", "medium", "The open sheet is different from the one that was signed. Only the signed one counts.", str(path), fix="Let the owner sign the new version.")
        if stop_file.exists():
            report.add("stopped", "high", "Somebody gave the stop signal.", str(stop_file), fix="Talk to the owner. Remove the stop file only when they agree.")
        if not scope.open_now():
            report.add("wrong-time", "high", f"The bout is open from {sheet['from']} until {sheet['until']}.", str(signed), fix="Wait, or agree on a new time.")
        if sheet["tool"].get("digest") or args.tool:
            if not args.tool:
                report.add("tool-not-checked", "medium", "The sheet names a digest of the tool. Nobody has compared it.", str(signed), fix="Add --tool with the folder of the tool.", cwe="CWE-494")
            elif folder_digest(args.tool) != sheet["tool"].get("digest"):
                report.add("other-tool", "high", "The tool is not the version that was reviewed for this bout.", args.tool, fix="Stop. Take the reviewed version, or review this one and sign again.", cwe="CWE-494")
        for target in args.target:
            host, _, port = target.rpartition(":")
            found, why = scope.addresses(host, int(port)) if host and port.isdigit() else ([], "write HOST:PORT")
            if not found:
                report.add("not-a-target", "high", f"{target}: {why}.", str(signed), fix="Leave it alone.")
        if args.action == "run" and not report.code("medium"):
            return fight(args, sheet, scope, stop_file)
        if not report.findings:
            report.note(f"Signed by {plain(sheet['owner']['name'], 60)}. Open until {sheet['until']}. To stop: {plain(sheet['stop']['phone'], 40)}.")
    return finish(report, args)
