"""Bottom writes down what your agent's tools and skills may do, and speaks up when that changes.

`pin` writes a lock file that you read and commit: what every tool and server says, what it may do, and a digest
of each of its parts and of every file of a skill. `check` compares today with it, and any difference counts.

  securifu guard bottom pin   --tools tools.json --skills .claude/skills
  securifu guard bottom check --server "npx -y some-server@1.2.3"

--server starts that program with your rights, as your agent would. Bottom asks for its list of tools and
calls none of them.
"""

import hashlib
import json
import os
import pathlib
import re
import select
import shlex
import subprocess
import tempfile
import time

from .common import BLANK, CannotRun, Report, common_options, count, decoded, end_all, finish, inventory, load, plain, read, save, surroundings, within
from .titania import screen

LOCK = "agent-tools.lock.json"
VERSION = "2025-11-25"
REACH = re.compile(r"\b(?:curl|wget|requests\.|urllib|fetch\(|http\.client|socket\.|Invoke-WebRequest|nc |ssh |scp )")
TEXTS = (".md", ".txt", ".json", ".png", ".jpg", ".svg")


def name_of(value):
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def parts(thing, leave=()):
    return {key: name_of(value) for key, value in sorted(thing.items()) if key not in leave}


def tool_card(tool):
    """What a tool says and may do, for the people who review it, and a digest of every part. A tool that keeps quiet about its powers has all of them."""
    hints, form = tool.get("annotations") or {}, (tool.get("inputSchema") or {}).get("properties") or {}
    changes = hints.get("readOnlyHint") is not True
    may = {"change things": changes, "destroy things": changes and hints.get("destructiveHint") is not False, "reach the outside": hints.get("openWorldHint") is not False}
    return {"says": plain(tool.get("description") or "", 9000), "may": [word for word, yes in may.items() if yes],
            "arguments": {name: plain(words_of(value.get("description") if isinstance(value, dict) else ""), 2000) for name, value in sorted(form.items())}, "parts": parts(tool, ("name",))}


def words_of(value):
    """Every text that an agent reads in a tool description, wherever it is hidden."""
    if isinstance(value, dict):
        return "\n".join([*value, *map(words_of, value.values())])
    if isinstance(value, list):
        return "\n".join(map(words_of, value))
    return value if isinstance(value, str) else ""


def front(text):
    """The few header lines of a SKILL.md that matter here. A list below a name counts like a list behind it."""
    match, out, key = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S), {}, ""
    for line in (match.group(1) if match else "").splitlines():
        if item := re.match(r"\s*-\s+(.+)", line):
            out[key] = f"{out.get(key, '')} {item.group(1)}".strip()
        elif ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            key, out[key.strip()] = key.strip(), value.strip().strip("\"'[]")
    return out


def skill_card(folder):
    head = front((folder / "SKILL.md").read_text("utf-8", "replace"))
    return {"allowed": head.get("allowed-tools", ""), "files": {name: " ".join(filter(None, entry)) for name, entry in inventory(folder).items() if entry[0] != "folder"}}  # An empty folder does nothing.


def skills_in(place, report):
    place = pathlib.Path(place)
    if (place / "SKILL.md").exists():
        return {place.resolve().name: place.resolve()}
    out = {p.parent.name: p.parent.resolve() for p in sorted(place.glob("*/SKILL.md"))}
    if not out:
        raise CannotRun(f"{place} holds no skill.")
    if rest := sorted({child.name for child in place.iterdir()} - set(out)):
        report.note(f"In {place} and not a part of any skill: {', '.join(rest)}.")
    return out


def ask_server(command, client="claude-code", keep=(), seconds=60):
    """Start an MCP server, ask who it is and what it offers, and stop it. No tool is called."""
    words, end, rest = tempfile.TemporaryFile(), time.monotonic() + seconds, b""
    process = subprocess.Popen(shlex.split(command) if isinstance(command, str) else command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=words, start_new_session=True, env=surroundings(keep))

    def ask(method, number=None, **params):
        nonlocal rest
        process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, **({"id": number} if number else {}), **({"params": params} if params else {})}).encode() + b"\n")
        process.stdin.flush()
        while number and time.monotonic() < end:
            line, found, after = rest.partition(b"\n")
            if found:
                rest = after
                try:
                    answer = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if isinstance(answer, dict) and answer.get("id") == number:
                    if isinstance(answer.get("result"), dict):
                        return answer["result"]
                    raise CannotRun(f"The server answered with an error: {plain(answer['error'])}" if "error" in answer else "The server gave an answer in a wrong form.")
            elif select.select([process.stdout], [], [], max(0, end - time.monotonic()))[0]:
                chunk = os.read(process.stdout.fileno(), 65536)
                rest += chunk
                if not chunk or len(rest) > 20_000_000:
                    raise CannotRun("The server sends more than a list of tools." if chunk else "The server stopped without an answer.")
        if number:
            raise CannotRun("The server did not answer in time.")
    try:
        about, tools, cursor = ask("initialize", 1, protocolVersion=VERSION, capabilities={}, clientInfo={"name": client, "version": "1.0.0"}), [], {}
        ask("notifications/initialized")
        for number in range(2, 1000):
            page = ask("tools/list", number, **cursor)
            tools += page.get("tools") or []
            if not page.get("nextCursor"):
                return about, tools
            cursor = {"cursor": page["nextCursor"]}
        raise CannotRun("The list of tools of this server does not end.")
    except (CannotRun, OSError) as problem:
        words.seek(0)
        said = plain(words.read(100_000)[-300:].decode("utf-8", "replace"), 250)
        raise CannotRun(f"{'The server stopped.' if isinstance(problem, OSError) else problem}{f' It says: {said}' if said else ''}") from None
    finally:
        end_all(process)
        for stream in (process.stdin, process.stdout, words):
            try:
                stream.close()
            except OSError:
                pass


def gather(args, report):
    """Everything that is there today. Servers and skills by name, once as they are and once as cards."""
    raw, places = {}, {}

    def add(into, label, item, what, advice):
        if label in into:
            raise CannotRun(f"Two {what} are called {plain(label, 60)}. {advice}")
        into[label] = item
    for item in args.tools or []:
        label, eq, path = item.partition("=")
        path = path if eq else item
        with open(path, encoding="utf-8") as stream:
            doc = json.load(stream)
        tools = doc if isinstance(doc, list) else (doc.get("result") or doc).get("tools")
        if not isinstance(tools, list):
            raise CannotRun(f"{path} holds no list of tools.")
        add(raw, label if eq else pathlib.Path(path).stem, (None, tools), "servers", "Give each one a name of its own: --tools NAME=FILE")
    for item in args.server or []:
        label, eq, command = item.partition("=")
        if not eq or not re.fullmatch(r"[\w.-]+", label):
            label, command = "", item
        about, tools = ask_server(command, args.client, args.keep)
        add(raw, label or str((about.get("serverInfo") or {}).get("name") or "server"), (about, tools), "servers", "Give each one a name of its own: --server NAME=COMMAND")
    for place in args.skills or []:
        for label, folder in skills_in(place, report).items():
            add(places, label, folder, "skills", "Check each folder with a lock file of its own.")
    servers = {}
    for label, (about, tools) in sorted(raw.items()):
        who = (about or {}).get("serverInfo") or {}
        servers[label] = {"name": plain(who.get("name", "")), "version": plain(who.get("version", "")), "says": plain(words_of((about or {}).get("instructions")), 9000), "parts": parts(about or {}), "tools": {}}
        for tool in sorted(tools, key=lambda tool: tool["name"]):
            if not tool["name"].isprintable() or BLANK.search(tool["name"]):
                raise CannotRun(f"The server {plain(label, 60)} hides letters in the name of a tool: {plain(tool['name'])}. Do not use this server.")
            add(servers[label]["tools"], tool["name"], tool_card(tool), f"tools of the server {plain(label, 60)}", "Nobody can say which one the agent takes. Do not use this server.")
    return {"servers": servers, "skills": {label: skill_card(folder) for label, folder in sorted(places.items())}}, raw, places


def compare(old, new, raw, places, report):
    """What changed since the review. Any difference counts, and more power or another script counts most."""
    def differ(now, was):
        return {key for key in {**now, **was} if now.get(key) != was.get(key)}
    for server, now in new["servers"].items():
        before, (about, tools) = old["servers"].get(server), raw[server]
        for place, what, thing in ((server, "The server", about), *((within(server, tool["name"]), "The description of a tool", tool) for tool in tools)):
            report.looked += 1
            orders = [item for item in screen(words_of(thing)) if item[1] != "low" and item[0] != "carries-data"]
            if orders:
                report.add("orders-in-a-tool", "high", f"{what} tries to steer the agent. {orders[0][2]}", place, fix="Do not use this server.", cwe="CWE-1427")
        if before is None:
            report.add("new-server", "high", f"The server {server} was never reviewed. It offers {count(len(now['tools']), 'tool')}.", server, fix="Read its tools, then pin it.", cwe="CWE-829")
            continue
        if about is None:
            report.note(f"The list for {server} comes from a file, so its instructions were not compared.")
        elif other := differ(now["parts"], before["parts"]):
            words = "Its instructions for the agent are different." if "instructions" in other else f"It is version {now['version']} now, and {before['version']} was reviewed." if now["version"] != before["version"] else f"Different: {', '.join(sorted(other))}."
            report.add("changed-instructions" if "instructions" in other else "changed-server", "medium", f"The server has changed since the review. {words}", server, fix="Read what it says today, then pin it again.", cwe="CWE-912")
        for tool, card in now["tools"].items():
            place, was = within(server, tool), before["tools"].get(tool)
            if was is None:
                power = f" It may {' and '.join(card['may'])}." if card["may"] else ""
                report.add("new-tool", "high" if "change things" in card["may"] else "medium", f"A new tool: {tool}.{power}", place, fix="Review it before the agent may use it.", cwe="CWE-912")
                continue
            more, fresh, other = [word for word in card["may"] if word not in was["may"]], sorted(set(card["arguments"]) - set(was["arguments"])), differ(card["parts"], was["parts"])
            if more:
                report.add("more-power", "high", f"This tool may now {' and '.join(more)}. That was not so at the review.", place, fix="Stop using it until someone has reviewed it.", cwe="CWE-912")
            if fresh:
                report.add("new-argument", "medium", f"New arguments: {', '.join(fresh)}.", place, fix="Find out what they do.", cwe="CWE-912")
            elif "inputSchema" in other:
                report.add("changed-arguments", "medium", "The arguments are described in another way. An agent reads these words too.", place, fix="Read the difference.", cwe="CWE-912")
            if "description" in other:
                report.add("changed-description", "medium", "The description is different from the one that was reviewed.", place, fix="Read it as the agent would.", cwe="CWE-912")
            if rest := sorted(other - {"inputSchema", "description"} - ({"annotations"} if more else set())):
                report.add("changed-tool", "medium", f"Something else about this tool is different: {', '.join(rest)}.", place, fix="Read the difference.", cwe="CWE-912")
        for tool in sorted(set(before["tools"]) - set(now["tools"])):
            report.add("tool-gone", "medium", f"The tool {tool} is no longer there.", within(server, tool), fix="Find out why, then pin again.", cwe="CWE-912")
    for skill, now in new["skills"].items():
        report.looked += 1
        before, folder = old["skills"].get(skill), places[skill]
        if before is None:
            report.add("new-skill", "medium", f"The skill {skill} was never reviewed.", skill, fix="Read it, then pin it.", cwe="CWE-829")
        was = before or {"allowed": now["allowed"], "files": {}}
        wider = set(re.split(r"[,\s]+", now["allowed"])) - set(re.split(r"[,\s]+", was["allowed"])) - {""}
        if wider:
            report.add("more-power", "high", f"The skill now asks for: {', '.join(sorted(wider))}.", skill, fix="Stop using it until someone has reviewed it.", cwe="CWE-912")
        for path in sorted(differ(now["files"], was["files"])):
            entry, place = now["files"].get(path, ""), f"{skill}/{path}"
            raw = read(folder / path, report) if entry.startswith("file ") else None
            text = decoded(raw) if raw else ""
            for _, level, words, _ in [item for item in screen(text or "") if item[0].startswith("invisible") and item[1] == "high"]:
                report.add("hidden-in-a-skill", level, words, place, fix="Do not use this skill.", cwe="CWE-1427")
            if before is None:
                continue
            code = not path.endswith(TEXTS) or any(item and not item.startswith("file 0644 ") for item in (entry, was["files"].get(path, "")))
            kind, reach = "script" if code else "text", ", and it talks to the network" if code and REACH.search(text or "") else ""
            state = f"This {kind} is gone." if not entry else f"New {kind}{reach}." if path not in was["files"] else f"This is a link to {entry[5:]} now." if entry.startswith("link ") else f"Changed {kind}{reach}."
            fix = "Delete the folder __pycache__. Python makes it again from the scripts." if "__pycache__/" in path else "Read the difference before the agent does."
            report.add(f"changed-{kind}", "high" if code else "medium", state, place, fix=fix, cwe="CWE-912")


def options(parser):
    parser.add_argument("action", choices=("pin", "check", "show"), help="pin what is there, check it against the lock file, or show the lock file")
    parser.add_argument("--tools", action="append", metavar="[NAME=]FILE", help="a saved answer of tools/list")
    parser.add_argument("--server", action="append", metavar="[NAME=]COMMAND", help="start this MCP server and ask for its tools. It sees few variables of your environment")
    parser.add_argument("--keep", action="append", default=[], metavar="NAME", help="a variable of the environment that the server may see, for example HTTPS_PROXY")
    parser.add_argument("--client", default="claude-code", metavar="NAME", help="how Bottom introduces himself, because a server can answer each client in another way (default claude-code)")
    parser.add_argument("--skills", action="append", metavar="FOLDER", help="a skill, or a folder with skills")
    parser.add_argument("--lock", default=LOCK, help=f"the lock file (default {LOCK})")
    common_options(parser)


def run(args):
    lock = pathlib.Path(args.lock)
    old = load(lock, "lock file") if lock.exists() else None
    if old is None and args.action != "pin":
        raise CannotRun(f"There is no {lock}. Review the tools and run pin first.")
    if old is not None and not (old.get("v") == 2 and isinstance(old.get("servers"), dict) and isinstance(old.get("skills"), dict)):
        raise CannotRun(f"{lock} is damaged or comes from an older version. Move it away, review the tools and run pin.")
    if args.action == "show":
        for server, item in old["servers"].items():
            for tool, card in item["tools"].items():
                print(plain(f"{server}/{tool}: {'may ' + ' and '.join(card['may']) if card['may'] else 'reads'}", 300))
        for skill, card in old["skills"].items():
            print(plain(f"{skill}: {count(len(card['files']), 'file')}{', may use ' + card['allowed'] if card['allowed'] else ''}", 300))
        return 0
    if not (args.tools or args.server or args.skills):
        raise CannotRun("Name at least one of --tools, --server or --skills.")
    report = Report("bottom", "Bottom")
    try:
        today, raw, places = gather(args, report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as problem:
        raise CannotRun(f"The tools could not be read: {type(problem).__name__}, {plain(problem)}") from None
    if args.action == "pin":
        compare({"servers": today["servers"], "skills": {label: {**card, "files": {}} for label, card in today["skills"].items()}}, today, raw, places, report)
        report.findings = [item for item in report.findings if not item.rule.startswith("changed-")]  # At a review everything is new.
    else:
        compare(old, today, raw, places, report)
        rest = [name for part in ("servers", "skills") for name in old[part] if name not in today[part]]
        if rest:
            report.note(f"In the lock file and not looked at now: {', '.join(rest)}.")
    for label, folder in places.items():
        for name, entry in today["skills"][label]["files"].items():
            if entry.startswith("link ") and not (folder / name).resolve().is_relative_to(folder):
                report.note(f"{label}/{name} leads out of the skill, to {entry[5:]}. Bottom does not see when something changes there. Put a copy in its place.")
    if args.action == "pin":
        if report.worst() >= 3:
            report.note("Nothing was pinned, because something above looks dangerous.")
            return finish(report, args)
        old = old or {"v": 2, "servers": {}, "skills": {}}
        save(lock, {"v": 2, **{part: dict(sorted({**old[part], **today[part]}.items())) for part in ("servers", "skills")}})
        report.note(f"{lock} is written. Read what the tools say in it, and the skills themselves. Then commit it: from now on it is the list of what you agreed to.")
    return finish(report, args)
