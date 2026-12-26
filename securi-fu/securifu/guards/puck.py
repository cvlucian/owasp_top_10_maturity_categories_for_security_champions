"""Puck reads logs and points at visitors that try every door.

  securifu guard puck web /var/log/nginx/access.log            many pages, many errors, many variants
  securifu guard puck signin /var/log/auth.log                 a sign-in that works after many failures
  securifu guard puck server                                   a web server that starts a shell

The first two numbers come from what Microsoft saw of ARTEX in November 2026: more than 100 different
paths and 50 client errors a minute from one address, and ten different commands in five minutes from
a web server. The name in the log can be anything, so Puck does not look at it.

Reading `/proc` shows what runs at this moment. Commands that live for a blink are missed, so give Puck
the process events of your endpoint tool with --log when you have them.
"""

import collections
import datetime
import functools
import ipaddress
import json
import pathlib
import re
import time

from .common import LEVELS, Bell, CannotRun, Report, common_options, count, finish, lines, masked, plain, stamp

REQUEST = re.compile(r'((?:[^"\\]|\\.)*+)" (\d{3})\b')
BRACKETS = re.compile(r"\[([^\[\]]{10,40})\]")
SYSLOG = re.compile(r"(\d{4}-\d\d-\d\d[T ][\d:.,]+(?:Z|[+-]\d\d:?\d\d)?|[A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d) +(?:\S+ +sshd(?:-session|-auth)?(?:\[\d+\])?: )?")
AGAIN = re.compile(r"message repeated (\d{1,4}) times: \[ (.*)\]$")
TRIED = re.compile(r"(Failed|Accepted) \S+ for (?:invalid user )?")
ORIGIN = re.compile(r" from (\S+) port \d+")
MOST = 20_000  # The number of rows in one window
SHELLS = {"sh", "bash", "dash", "zsh", "ksh", "ash", "busybox", "cmd", "powershell", "pwsh", "nc", "ncat", "netcat", "socat", "whoami", "id", "uname", "hostname", "ipconfig", "ifconfig",
          "curl", "wget", "certutil", "bitsadmin", "python", "python3", "perl", "ruby", "nmap", "ss", "netstat", "crontab", "useradd", "net", "chisel", "ssh"}
WEB = {"nginx", "apache2", "httpd", "caddy", "lighttpd", "php-fpm", "php-cgi", "w3wp", "gunicorn", "uwsgi", "tomcat", "java", "node", "dotnet"}
FIELDS = {
    "client": ("client_ip", "remote_ip", "remote_addr", "ClientHost", "clientip", "ip", "source_ip", "src_ip", "ipAddress"),
    "uri": ("uri", "request_uri", "RequestPath", "path", "url"), "status": ("status", "DownstreamStatus", "status_code", "sc_status"),
    "time": ("ts", "time", "timestamp", "@timestamp", "time_iso8601", "time_local", "StartUTC", "UtcTime", "createdDateTime"),
    "user": ("user", "username", "account", "userPrincipalName", "actor"), "result": ("result", "outcome", "success", "event"),
    "name": ("proc.name", "Image", "name", "process", "exe"), "parent": ("proc.pname", "ParentImage", "parent", "parent_name", "parent_process"),
    "args": ("proc.cmdline", "CommandLine", "cmdline", "args", "command"),
}


def pick(item, field):
    """One field of a JSON log line, whatever the tool calls it."""
    places = [item] + [item[key] for key in ("request", "output_fields", "event_data", "data") if isinstance(item.get(key), dict)]
    for name in FIELDS[field]:
        for place in places:
            if place.get(name) not in (None, ""):
                return place[name]
    return None


@functools.lru_cache(4096)
def when(value):
    """Seconds since 1970 for the many ways in which logs write the time. None when it is not readable."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        while 1e11 < value < 1e20:  # Milliseconds and smaller parts
            value /= 1000
        return float(value) if 0 <= value <= 1e11 else None
    text, this = str(value or ""), datetime.datetime.now()
    for form in ("%d/%b/%Y:%H:%M:%S %z", "", "%Y %b %d %H:%M:%S"):
        try:
            moment = datetime.datetime.strptime(f"{this.year} {text}" if form.startswith("%Y") else text, form) if form else datetime.datetime.fromisoformat(text)
        except ValueError:
            continue
        if form.startswith("%Y"):  # The old form of syslog has no year and tells the local time.
            return (moment if moment <= this + datetime.timedelta(days=1) else moment.replace(year=this.year - 1)).timestamp()
        return (moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)).timestamp()
    return None


@functools.lru_cache(4096)
def origin(text):
    """One visitor: an address, or for IPv6 a network, because one visitor there has 2**64 addresses. Empty when it is no address."""
    text = text.strip(" ,")
    text = text[1:].partition("]")[0] if text.startswith("[") else text.partition(":")[0] if text.count(":") == 1 else text
    try:
        address = ipaddress.ip_address(text.partition("%")[0])
    except ValueError:
        return ""
    address = getattr(address, "ipv4_mapped", None) or address
    return str(address if address.version == 4 else ipaddress.ip_network((address, 64), strict=False))


def _json(line):
    if not line.startswith("{"):
        return None
    try:
        item = json.loads(line)
    except (ValueError, RecursionError):
        return None
    return item if isinstance(item, dict) else None


def visit(line):
    """(time, client, path, status) from one line of a web log. The visitor chooses the request and the name, so what counts is what the server writes around them."""
    item = _json(line)
    if item is not None:
        moment, client, uri, status = (pick(item, key) for key in ("time", "client", "uri", "status"))
        client = origin(str(client)) or client
    else:
        head, _, rest = line.partition(' "')
        moment = next((text for text in reversed(BRACKETS.findall(head)) if when(text)), None)
        if start := SYSLOG.match(head):
            head = re.sub(r"^\S+ +\S+: ", "", head[start.end():])
        first, second, *_ = [*head.split(" ", 2), ""]
        client = origin(first) or origin(second) or first  # Some servers write their own name first.
        match = REQUEST.match(rest)
        request, status = match.groups() if match else ("", "")
        method, _, uri = request.partition(" ")
        uri = re.sub(r" HTTP/[\d.]+$", "", uri) or method
    if when(moment) is None or not client:
        raise ValueError("no visit")
    return when(moment), str(client), str(uri or ""), int(status)


def sign_in(line):
    """(time, client, user, worked, times) from one line of a sign-in log, None for a line about something else."""
    item = _json(line)
    if item is not None:
        moment, client, user, result = (pick(item, key) for key in ("time", "client", "user", "result"))
        if client is None or user is None or result is None:
            return None
        good, times = result is True or str(result).lower() in ("true", "success", "succeeded", "accepted", "ok", "0", "login", "login.success"), 1
    else:
        start = SYSLOG.match(line)
        moment, text = (start[1], line[start.end():]) if start else (None, line)
        again = AGAIN.match(text)
        times, text = (int(again[1]), again[2]) if again else (1, text)
        tried = TRIED.match(text)
        if not tried:
            return None
        origins = list(ORIGIN.finditer(text, tried.end()))
        # A user name can hold another address, so the last one is right. After it stands only a key, or a certificate with a free text of its own.
        if not origins or len(origins) > 1 and " CA " in text[origins[-1].end():]:
            raise ValueError("no address")
        client, user, good = origins[-1][1], text[tried.end():origins[-1].start()], tried[1] == "Accepted"
    if when(moment) is None:
        raise ValueError("no time")
    return when(moment), origin(str(client)) or str(client), str(user), good, times


def event(line):
    """(parent, name, command line, time) from one process event, None for an event about something else."""
    item = _json(line)
    if item is None:
        raise ValueError("no JSON")
    name, parent, words = short(pick(item, "name")), short(pick(item, "parent")), pick(item, "args") or pick(item, "name")
    return (parent, name, " ".join(map(str, words)) if isinstance(words, list) else str(words), when(pick(item, "time")) or time.time()) if name and parent else None


def rows(source, read, tally, watch):
    """What read() makes of the lines. tally counts all lines, the ones that Puck understood, and the ones with a form that he does not know."""
    for line in source:
        if line.strip():
            tally["all"] += 1
            try:
                row = read(line)
            except (ValueError, TypeError, OverflowError):
                tally["odd"] += 1
                if watch:
                    watch.tell("unknown-lines", "low", "log", time.time(), 1, "There are lines in a form that Puck does not know, so he can miss something.", "Read this log without --follow to see how many.")
                continue
            if row:
                tally["known"] += 1
                yield row


def small(text):
    """Enough of a text to tell it from others."""
    return text if len(text) < 200 else hash(text)


class Window:
    """What one client did in the last seconds. The numbers are always ready, so a busy minute stays cheap."""

    def __init__(self, seconds):
        self.seconds, self.rows = seconds, collections.deque()
        self.times, self.many, self.total = collections.Counter(), collections.Counter(), collections.Counter()

    def add(self, moment, *facts):
        """Facts are pairs of a kind and a value. many[kind] is the number of different values, total[kind] the number of all."""
        self.rows.append((moment, facts))
        self._count(facts, 1)
        while self.rows[0][0] < moment - self.seconds or len(self.rows) > MOST:
            self._count(self.rows.popleft()[1], -1)

    def _count(self, facts, step):
        for fact in facts:
            self.times[fact] += step
            self.total[fact[0]] += step
            if self.times[fact] == (step > 0):  # It is new, or the last one has gone.
                self.many[fact[0]] += step
            for counter, key in ((self.times, fact), (self.total, fact[0]), (self.many, fact[0])):
                if not counter[key]:
                    del counter[key]


class Watch:
    """Keeps one window for each client and speaks once an hour about each rule and client, and again when it gets worse."""

    def __init__(self, seconds, say, most=50_000):
        self.seconds, self.say, self.most, self.clients, self.said = seconds, say, most, collections.OrderedDict(), collections.OrderedDict()

    def of(self, client, moment):
        window = self.clients.pop(client, None) or Window(self.seconds)
        self.clients[client] = window
        while len(self.clients) > 1:  # The first one has been quiet for the longest time.
            old = next(iter(self.clients.values())).rows
            if len(self.clients) <= self.most and old and old[-1][0] > moment - 10 * self.seconds:
                break
            self.clients.popitem(last=False)
        return window

    def tell(self, rule, level, client, moment, number, text, fix, cwe=""):
        first, peak, was, finding = self.said.get((rule, client), (None, 0, "low", None))
        worse = LEVELS[level] > LEVELS[was]
        if first is None or moment - first > 3600 or worse and not finding:
            self.said[rule, client] = (moment, number, level, self.say(rule, level, client, moment, text, fix, cwe))
        elif number > peak or worse:
            self.said[rule, client] = (first, max(number, peak), level if worse else was, finding)
            if finding:  # In a finished log the report shows the highest number and not the first one.
                finding.text, finding.level = finding.text.partition("Z. ")[0] + "Z. " + text, level if worse else was
        while len(self.said) > self.most:
            self.said.popitem(last=False)


def web(visits, args, watch):
    """Many pages, many errors and many variants of one page inside a short window."""
    for moment, client, uri, status in visits:
        path, _, query = uri.partition("?")
        page, variant = ("page", small(path)), ("variant", small(path))
        window = watch.of(client, moment)
        window.add(moment, page, *([("error", 0)] if 400 <= status < 500 else []), *([(variant, small(query))] if query else []))
        errors, pages, tries = window.total["error"], window.many["page"], window.many[variant]
        if pages >= args.paths:
            watch.tell("many-pages", "high" if errors >= args.errors else "medium", client, moment, pages, f"{pages} different pages in {args.window} seconds, {count(errors, 'error')}.",
                       "Slow this visitor down for an hour. Then read what your server did at that time: new processes, new files, new connections.", "CWE-799")
        elif errors >= args.errors:
            watch.tell("many-errors", "medium", client, moment, errors, f"{errors} errors in {args.window} seconds on {count(pages, 'page')}.",
                       "Check who shares this address before you block it.", "CWE-799")
        if tries >= args.variants:
            watch.tell("same-idea-again", "medium", client, moment, tries, f"{tries} variants of one request to {plain(masked(path), 80)} in {args.window} seconds.",
                       "Somebody or something is learning from your answers. Look at the last successful answer.", "CWE-799")
        if len(window.rows) >= MOST:
            watch.tell("flood", "medium", client, moment, MOST, f"More than {MOST} requests in {args.window} seconds. Puck counts only the last of them.",
                       "Set a limit for requests at the server. When this is your own proxy, let the log name the visitor instead.", "CWE-799")


def signin(tries, args, watch):
    """Failures followed by success, one client with many accounts, one account with many clients."""
    for moment, client, user, good, times in tries:
        window = watch.of(("client", client), moment)
        window.add(moment, *([] if good else [("failed", small(user))] * times))
        if good:
            failed = window.total["failed"]
            if failed >= args.failures:
                watch.tell("guessed", "high", client, moment, failed, f"The sign-in of {plain(user, 60)} worked after {failed} failures from the same address.",
                           "Close the sessions of this account now, then set a new password and check what it did.", "CWE-307")
            continue
        accounts = window.many["failed"]
        if accounts >= args.accounts:
            watch.tell("one-key-many-doors", "high", client, moment, accounts, f"{accounts} accounts tried from one address.",
                       "Look for a success among them. Require a passkey or another second factor.", "CWE-307")
        door = watch.of(("account", small(user)), moment)
        door.add(moment, ("client", client))
        if door.many["client"] >= args.accounts:
            watch.tell("many-hands-one-door", "medium", user, moment, door.many["client"], f"{door.many['client']} addresses try the account {plain(user, 60)}.",
                       "Limit tries for each account and not only for each address.", "CWE-307")


def short(name):
    return re.split(r"[\\/]", str(name or ""))[-1].lower().removesuffix(".exe").split(" ")[0]


def judge(parent, name, text, moment, args, watch, parents):
    if not any(parent == p or parent.startswith(p) for p in parents):
        return
    window = watch.of(("server", parent), moment)
    window.add(moment, ("command", small(text)))
    if name in SHELLS:
        watch.tell("shell-from-web-server", "high", parent, moment, 1, f"{parent} started {name}: {masked(text)}",
                   "Isolate this server, keep its memory and logs, then look for new files, keys and accounts.", "CWE-78")
    if window.many["command"] >= args.commands:
        watch.tell("many-commands", "high", parent, moment, window.many["command"], f"{parent} ran {window.many['command']} different commands in {args.window} seconds.",
                   "This is the pace of a tool and not of a person. Isolate the server.", "CWE-78")


def running():
    """Every process now: number → (name, parent number, command line)."""
    if not pathlib.Path("/proc/self/stat").exists():
        raise CannotRun("There is no /proc here. Give process events with --log.")
    out = {}
    for folder in pathlib.Path("/proc").iterdir():
        if not folder.name.isdigit():
            continue
        try:
            stat = (folder / "stat").read_text("utf-8", "replace")
            text = (folder / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except OSError:
            continue
        name = stat[stat.index("(") + 1:stat.rindex(")")]
        out[int(folder.name)] = (name, int(stat[stat.rindex(")") + 2:].split()[1]), text)
    if 1 not in out:
        raise CannotRun("The system shows only your own processes. Start Puck as root.")
    return out


def live(args, watch, parents, known):
    """Judge the processes that were not there at the last look, and return all that are there now."""
    table = running()
    for number, (name, parent, text) in table.items():
        if (number, text) in known:
            continue
        above, steps = table.get(parent), 0
        while above and steps < 3:
            if any(short(above[0]).startswith(p) for p in parents):
                judge(short(above[0]), short(name), text or name, time.time(), args, watch, parents)
                break
            above, steps = table.get(above[1]), steps + 1
    return {(number, text) for number, (_, _, text) in table.items()}


def options(parser):
    parser.add_argument("what", choices=("web", "signin", "server"), help="which kind of log to read. server without --log looks at the running processes")
    parser.add_argument("log", nargs="*", help="log files, or - for standard input. Formats: common, combined, sshd, or one JSON object a line")
    parser.add_argument("--log", dest="more", action="append", default=[], help="the same as naming the file")
    parser.add_argument("--follow", action="store_true", help="keep reading and ring at once")
    parser.add_argument("--webhook", default="", help="with --follow: also post each alarm to this address (Slack format)")
    parser.add_argument("--window", type=int, default=0, help="seconds in one window (web 60, signin 600, server 300)")
    parser.add_argument("--paths", type=int, default=100, help="different pages in one window")
    parser.add_argument("--errors", type=int, default=50, help="errors in one window")
    parser.add_argument("--variants", type=int, default=25, help="variants of one request in one window")
    parser.add_argument("--failures", type=int, default=10, help="failed sign-ins before a success")
    parser.add_argument("--accounts", type=int, default=10, help="accounts from one address, or addresses for one account")
    parser.add_argument("--commands", type=int, default=10, help="different commands from one web server")
    parser.add_argument("--service", action="append", help="names of your web server processes, instead of the usual ones")
    common_options(parser)


def run(args):
    logs, report = args.log + args.more, Report("puck", "Puck")
    args.window = args.window or {"web": 60, "signin": 600, "server": 300}[args.what]
    parents = {name.lower() for name in args.service} if args.service else WEB
    if args.follow and len(logs) > 1:
        raise CannotRun("Follow one log at a time and start Puck once for each.")
    if not logs and args.what != "server":
        raise CannotRun("Name a log file, or - for standard input.")
    if args.webhook and not args.follow:
        raise CannotRun("--webhook goes together with --follow.")
    if min(args.window, args.paths, args.errors, args.variants, args.failures, args.accounts, args.commands) < 1:
        raise CannotRun("Every limit is 1 or more.")

    with Bell("puck", args.webhook) as bell:
        return look(args, logs, parents, report, bell)


def look(args, logs, parents, report, bell):
    def say(rule, level, who, moment, text, fix, cwe):
        at = stamp(datetime.datetime.fromtimestamp(moment, datetime.timezone.utc))
        if args.follow:
            return bell.ring(f"{who}: {text} {fix}", rule=rule, level=level, who=who, at=at)
        return report.add(rule, level, f"{at}. {text}", who, 0, fix, cwe)
    watch = Watch(args.window, say)
    if not logs:
        known = live(args, watch, parents, set())
        report.looked = len(known)
        while args.follow:
            time.sleep(1)
            known = live(args, watch, parents, known)
        report.note("This was one look at the running processes. Use --follow, or --log with process events.")
        return finish(report, args)
    for path in logs:
        tally = collections.Counter()
        known = rows(lines(path, args.follow), {"web": visit, "signin": sign_in, "server": event}[args.what], tally, watch if args.follow else None)
        if args.what == "server":
            for parent, name, text, moment in known:
                judge(parent, name, text, moment, args, watch, parents)
        else:
            {"web": web, "signin": signin}[args.what](known, args, watch)
        report.looked += tally["known"]
        if tally["all"] and not tally["known"]:
            report.missed(path, f"None of its {count(tally['all'], 'line')} has a form that Puck knows for {args.what}.")
        elif tally["odd"]:
            report.missed(path, f"{tally['odd']} of its {count(tally['all'], 'line')} have a form that Puck does not know.")
        elif not tally["all"]:
            report.note(f"{path} is empty.")
    return finish(report, args)
