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
import ipaddress
import json
import pathlib
import re
import time

from .common import CannotRun, Report, common_options, count, finish, lines, plain, ring, stamp

COMBINED = re.compile(r'(?P<client>[0-9a-fA-F.:]+) \S+ .*?\[(?P<time>[^\]]+)\] "(?P<method>[A-Z]+) (?P<uri>\S+)[^"]*" (?P<status>\d{3})\b')
SSHD = re.compile(r"(?P<result>Failed|Accepted) \S+ for (?:invalid user )?(?P<user>\S*) from (?P<client>[0-9a-fA-F.:]+)")
SYSLOG = re.compile(r"^(?P<iso>\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:?\d\d))|^(?P<old>[A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d)")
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


def when(value):
    """Seconds since 1970 for the many ways in which logs write the time. None when it is not readable."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value / 1000 if value > 1e11 else float(value)
    text = str(value or "")
    for form in ("%d/%b/%Y:%H:%M:%S %z", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            moment = datetime.datetime.strptime(text, form)
            return (moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)).timestamp()
        except ValueError:
            pass
    try:
        moment = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
        return (moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)).timestamp()
    except ValueError:
        pass
    try:
        this = datetime.datetime.now()
        moment = datetime.datetime.strptime(f"{this.year} {text}", "%Y %b %d %H:%M:%S")
        return (moment if moment <= this + datetime.timedelta(days=1) else moment.replace(year=this.year - 1)).timestamp()
    except ValueError:
        return None


def _json(line):
    if not line.startswith("{"):
        return None
    try:
        item = json.loads(line)
    except (ValueError, RecursionError):
        return None
    return item if isinstance(item, dict) else None


def visit(line):
    """(time, client, path, status) from one line of a web log, or None."""
    item = _json(line)
    if item is not None:
        moment, client, uri, status = (pick(item, key) for key in ("time", "client", "uri", "status"))
    else:
        match = COMBINED.search(line)
        if not match:
            return None
        moment, client, uri, status = match["time"], match["client"], match["uri"], match["status"]
    try:
        out = when(moment), str(ipaddress.ip_address(str(client).strip("[]"))), str(uri), int(status)
    except (ValueError, TypeError):
        return None
    return out if out[0] and uri else None


def sign_in(line):
    """(time, client, user, worked) from one line of a sign-in log, or None."""
    item = _json(line)
    if item is not None:
        moment, client, user, result = (pick(item, key) for key in ("time", "client", "user", "result"))
        if client is None or user is None or result is None:
            return None
        good = result is True or str(result).lower() in ("true", "success", "succeeded", "accepted", "ok", "0", "login", "login.success")
        return when(moment), str(client), str(user), good
    match = SSHD.search(line)
    if not match:
        return None
    start = SYSLOG.search(line)
    return when(start and (start["iso"] or start["old"])), match["client"], match["user"], match["result"] == "Accepted"


class Window:
    """What one client did in the last seconds."""

    def __init__(self, seconds):
        self.seconds, self.rows, self.counts = seconds, collections.deque(), collections.defaultdict(collections.Counter)

    def add(self, moment, **facts):
        self.rows.append((moment, facts))
        for kind, value in facts.items():
            if value is not None:
                self.counts[kind][value] += 1
        while self.rows and self.rows[0][0] < moment - self.seconds:
            for kind, value in self.rows.popleft()[1].items():
                if value is not None:
                    self.counts[kind][value] -= 1
                    if not self.counts[kind][value]:
                        del self.counts[kind][value]

    def many(self, kind):
        return len(self.counts[kind])


class Watch:
    """Keeps one window for each client and speaks once an hour about each rule and client."""

    def __init__(self, seconds, say, most=50_000):
        self.seconds, self.say, self.most, self.clients, self.said = seconds, say, most, collections.OrderedDict(), collections.OrderedDict()

    def of(self, client):
        window = self.clients.pop(client, None) or Window(self.seconds)
        self.clients[client] = window
        while len(self.clients) > self.most:
            self.clients.popitem(last=False)
        return window

    def tell(self, rule, level, client, moment, number, text, fix, cwe=""):
        key = (rule, client)
        first, peak, finding = self.said.get(key, (None, 0, None))
        if first is None or moment - first > 3600:
            self.said[key] = (moment, number, self.say(rule, level, client, moment, text, fix, cwe))
        elif number > peak:
            self.said[key] = (first, number, finding)
            if finding:  # In a finished log the report shows the highest number and not the first one.
                finding.text, finding.level = finding.text.partition("Z. ")[0] + "Z. " + text, level
        while len(self.said) > self.most:
            self.said.popitem(last=False)


def web(source, args, watch):
    """Many pages, many errors and many variants of one page inside a short window."""
    seen = 0
    for line in source:
        row = visit(line)
        if not row:
            continue
        seen += 1
        moment, client, uri, status = row
        path, _, query = uri.partition("?")
        window = watch.of(client)
        window.add(moment, path=path, error=(moment, uri) if 400 <= status < 500 else None, variant=(path, query) if query else None, page=path if query else None)
        errors, paths = sum(window.counts["error"].values()), window.many("path")
        if paths >= args.paths:
            watch.tell("many-pages", "high" if errors >= args.errors else "medium", client, moment, paths, f"{paths} different pages in {args.window} seconds, {count(errors, 'error')}.",
                       "Slow this visitor down for an hour. Then read what your server did at that time: new processes, new files, new connections.", "CWE-799")
        elif errors >= args.errors:
            watch.tell("many-errors", "medium", client, moment, errors, f"{errors} errors in {args.window} seconds on {count(paths, 'page')}.",
                       "Check who shares this address before you block it.", "CWE-799")
        if query and window.many("variant") >= args.variants:
            page, tries = max(((p, sum(1 for q in window.counts["variant"] if q[0] == p)) for p in list(window.counts["page"])[:200]), key=lambda x: x[1])
            if tries >= args.variants:
                watch.tell("same-idea-again", "medium", client, moment, tries, f"{tries} variants of one request to {plain(page, 80)} in {args.window} seconds.",
                           "Somebody or something is learning from your answers. Look at the last successful answer.", "CWE-799")
    return seen


def signin(source, args, watch):
    """Failures followed by success, one client with many accounts, one account with many clients."""
    seen = 0
    for line in source:
        row = sign_in(line)
        if not row or row[0] is None:
            continue
        seen += 1
        moment, client, user, good = row
        window = watch.of(("client", client))
        if good:
            failed = sum(window.counts["failed"].values())
            if failed >= args.failures:
                watch.tell("guessed", "high", client, moment, failed, f"The sign-in of {plain(user, 60)} worked after {failed} failures from the same address.",
                           "Close the sessions of this account now, then set a new password and check what it did.", "CWE-307")
            continue
        window.add(moment, failed=(moment, user, line), account=user)
        if window.many("account") >= args.accounts:
            watch.tell("one-key-many-doors", "high", client, moment, window.many("account"), f"{window.many('account')} accounts tried from one address.",
                       "Look for a success among them. Require a passkey or another second factor.", "CWE-307")
        door = watch.of(("account", user))
        door.add(moment, client=client)
        if door.many("client") >= args.accounts:
            watch.tell("many-hands-one-door", "medium", user, moment, door.many("client"), f"{door.many('client')} addresses try the account {plain(user, 60)}.",
                       "Limit tries for each account and not only for each address.", "CWE-307")
    return seen


def short(name):
    return re.split(r"[\\/]", str(name or ""))[-1].lower().removesuffix(".exe").split(" ")[0]


def events(source, args, watch, parents):
    """Process events of an endpoint tool, one JSON object a line."""
    seen = 0
    for line in source:
        item = _json(line)
        if item is None:
            continue
        name, parent, text = short(pick(item, "name")), short(pick(item, "parent")), str(pick(item, "args") or pick(item, "name") or "")
        if not name or not parent:
            continue
        seen += 1
        judge(parent, name, text, when(pick(item, "time")) or time.time(), args, watch, parents)
    return seen


def judge(parent, name, text, moment, args, watch, parents):
    if not any(parent == p or parent.startswith(p) for p in parents):
        return
    window = watch.of(("server", parent))
    window.add(moment, command=text)
    if name in SHELLS:
        watch.tell("shell-from-web-server", "high", parent, moment, 1, f"{parent} started {name}: {text}",
                   "Isolate this server, keep its memory and logs, then look for new files, keys and accounts.", "CWE-78")
    if window.many("command") >= args.commands:
        watch.tell("many-commands", "high", parent, moment, window.many("command"), f"{parent} ran {window.many('command')} different commands in {args.window} seconds.",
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
    return out


def live(args, watch, parents, known):
    """Compare the processes of this moment with the ones seen before."""
    table = running()
    for number, (name, parent, text) in table.items():
        if (number, text) in known:
            continue
        known.add((number, text))
        above, steps = table.get(parent), 0
        while above and steps < 3:
            if any(short(above[0]).startswith(p) for p in parents):
                judge(short(above[0]), short(name), text or name, time.time(), args, watch, parents)
                break
            above, steps = table.get(above[1]), steps + 1
    return len(table)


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

    def say(rule, level, who, moment, text, fix, cwe):
        at = stamp(datetime.datetime.fromtimestamp(moment, datetime.timezone.utc))
        if args.follow:
            ring("puck", f"{who}: {text} {fix}", args.webhook, {"rule": rule, "level": level, "who": plain(who, 80), "at": at})
            return None
        return report.add(rule, level, f"{at}. {text}", who, 0, fix, cwe)
    watch = Watch(args.window, say)
    if not logs:
        known = set()
        report.looked = live(args, watch, parents, known)
        while args.follow:
            time.sleep(1)
            live(args, watch, parents, known)
        report.note("This was one look at the running processes. Use --follow, or --log with process events.")
        return finish(report, args)
    for path in logs:
        source = lines(path, args.follow)
        report.looked += web(source, args, watch) if args.what == "web" else signin(source, args, watch) if args.what == "signin" else events(source, args, watch, parents)
    if not report.looked:
        report.note("No line had a form that Puck knows.")
    return finish(report, args)
