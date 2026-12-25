"""Bottom writes down what your agent's tools and skills may do, and speaks up when that changes.

`pin` stores a digest of every tool and skill in a lock file that you review and commit. `check`
compares today's tools with it. A new power, a new order in a description or a new script stops you.

  securifu guard bottom pin   --tools tools.json --skills .claude/skills
  securifu guard bottom check --server "npx -y some-server@1.2.3"
"""

import hashlib
import json
import os
import pathlib
import re
import select
import shlex
import subprocess
import time

from .common import CannotRun, Report, common_options, files, finish, plain
from .titania import screen

LOCK = "agent-tools.lock.json"
VERSION = "2025-11-25"
REACH = re.compile(r"\b(?:curl|wget|requests\.|urllib|fetch\(|http\.client|socket\.|Invoke-WebRequest|nc |ssh |scp )")


def name_of(value):
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def tool_card(tool):
    """The parts of a tool that decide what an agent does with it."""
    hints = tool.get("annotations") or {}
    return {"description": name_of(tool.get("description") or ""), "input": name_of(tool.get("inputSchema") or {}), "arguments": sorted((tool.get("inputSchema") or {}).get("properties") or {}),
            "read_only": bool(hints.get("readOnlyHint", False)), "destructive": bool(hints.get("destructiveHint", True)), "open_world": bool(hints.get("openWorldHint", True))}


def words_of(value):
    """Every text that an agent reads in a tool description, wherever it is hidden."""
    if isinstance(value, dict):
        return "\n".join(words_of(item) for item in value.values())
    if isinstance(value, list):
        return "\n".join(words_of(item) for item in value)
    return value if isinstance(value, str) else ""


def front(text):
    """The few header lines of a SKILL.md that matter here."""
    match = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    out = {}
    for line in (match.group(1) if match else "").splitlines():
        key, colon, value = line.partition(":")
        if colon and not line.startswith((" ", "\t")):
            out[key.strip()] = value.strip().strip("\"'")
    return out


def skill_card(folder):
    folder = pathlib.Path(folder)
    head = front((folder / "SKILL.md").read_text("utf-8", "replace"))
    return {"allowed": head.get("allowed-tools", ""), "files": {p.relative_to(folder).as_posix(): name_of(p.read_bytes()) for p in files([folder], Report("bottom", "Bottom"))}}


def skills_in(place):
    place = pathlib.Path(place)
    if (place / "SKILL.md").exists():
        return {place.name: place}
    return {p.parent.name: p.parent for p in sorted(place.glob("*/SKILL.md"))}


def ask_server(command, seconds=30):
    """Start an MCP server, ask for its list of tools and stop it. No tool is called."""
    process = subprocess.Popen(shlex.split(command) if isinstance(command, str) else command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               start_new_session=True, env={k: v for k, v in os.environ.items() if not re.search(r"KEY|TOKEN|SECRET|PASS", k, re.I)})
    end, rest = time.monotonic() + seconds, b""

    def send(message):
        process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        process.stdin.flush()

    def wait(number):
        nonlocal rest
        while time.monotonic() < end:
            while b"\n" in rest:
                line, _, rest = rest.partition(b"\n")
                try:
                    answer = json.loads(line)
                except ValueError:
                    continue
                if answer.get("id") == number:
                    if "error" in answer:
                        raise CannotRun(f"The server answered with an error: {plain(answer['error'].get('message', ''))}")
                    return answer["result"]
            if not select.select([process.stdout], [], [], max(0, end - time.monotonic()))[0]:
                break
            chunk = os.read(process.stdout.fileno(), 65536)
            if not chunk:
                raise CannotRun("The server stopped without an answer.")
            rest += chunk
            if len(rest) > 20_000_000:
                raise CannotRun("The server sends more than a list of tools.")
        raise CannotRun("The server did not answer in time.")
    try:
        send({"id": 1, "method": "initialize", "params": {"protocolVersion": VERSION, "capabilities": {}, "clientInfo": {"name": "securifu-bottom", "version": "4"}}})
        about = wait(1)
        send({"method": "notifications/initialized"})
        tools, cursor, number = [], None, 2
        while True:
            send({"id": number, "method": "tools/list", "params": {"cursor": cursor} if cursor else {}})
            page = wait(number)
            tools += page.get("tools") or []
            cursor, number = page.get("nextCursor"), number + 1
            if not cursor or number > 60:
                return about.get("serverInfo") or {}, tools
    except (BrokenPipeError, OSError) as problem:
        raise CannotRun(f"The server stopped: {plain(problem)}") from None
    finally:
        for stream in (process.stdin, process.stdout):
            try:
                stream.close()
            except OSError:
                pass
        try:
            os.killpg(process.pid, 15)
            process.wait(5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()


def gather(args):
    """Everything that is there today: tools by server, and skills."""
    today = {"servers": {}, "skills": {}}
    raw = {}
    for item in args.tools or []:
        label, eq, path = item.partition("=")
        path = path if eq else item
        doc = json.loads(pathlib.Path(path).read_text("utf-8"))
        tools = doc if isinstance(doc, list) else (doc.get("result") or doc).get("tools")
        if not isinstance(tools, list):
            raise CannotRun(f"{path} holds no list of tools.")
        raw[label if eq else pathlib.Path(path).stem] = ({}, tools)
    for item in args.server or []:
        label, eq, command = item.partition("=")
        if not eq or not re.fullmatch(r"[\w.-]+", label):
            label, command = "", item
        about, tools = ask_server(command)
        raw[label or about.get("name") or "server"] = (about, tools)
    for label, (about, tools) in raw.items():
        today["servers"][label] = {"about": {"name": about.get("name", ""), "version": about.get("version", "")}, "tools": {t["name"]: tool_card(t) for t in tools}}
    for place in args.skills or []:
        for label, folder in skills_in(place).items():
            today["skills"][label] = skill_card(folder)
    return today, raw


def compare(old, new, raw, report, skill_places):
    """What changed since the review, in order of how much it matters."""
    for server, now in new["servers"].items():
        before = old["servers"].get(server)
        texts = {t["name"]: t for t in raw[server][1]}
        if before is None:
            report.add("new-server", "high", f"The server {server} was never reviewed. It offers {len(now['tools'])} tools.", server, fix="Read its tools, then pin it.", cwe="CWE-829")
            before = {"about": {}, "tools": {}}
        for tool, card in now["tools"].items():
            report.looked += 1
            place, was = f"{server}/{tool}", before["tools"].get(tool)
            orders = [p for p in screen(words_of(texts[tool])) if p[1] != "low" and p[0] != "carries-data"]
            if orders:
                report.add("orders-in-a-tool", "high", f"The description of a tool tries to steer the agent. {orders[0][2]}", place, fix="Do not use this server.", cwe="CWE-1427")
            if was is None:
                if before["about"] or before["tools"]:
                    report.add("new-tool", "medium" if card["read_only"] else "high", f"A new tool{' that can change things' if not card['read_only'] else ''}: {tool}.", place, fix="Review it before the agent may use it.", cwe="CWE-912")
                continue
            if was["read_only"] and not card["read_only"]:
                report.add("more-power", "high", "This tool used to read only. Now it can change things.", place, fix="Stop using it until someone has reviewed it.", cwe="CWE-912")
            if set(card["arguments"]) - set(was["arguments"]):
                report.add("new-argument", "medium", f"New arguments: {', '.join(sorted(set(card['arguments']) - set(was['arguments'])))}.", place, fix="Find out what they do.", cwe="CWE-912")
            elif card["input"] != was["input"]:
                report.add("changed-arguments", "low", "The arguments are described in another way.", place, fix="Read the difference.", cwe="CWE-912")
            if card["description"] != was["description"]:
                report.add("changed-description", "medium", "The description is different from the one that was reviewed.", place, fix="Read it as the agent would.", cwe="CWE-912")
        for tool in set(before["tools"]) - set(now["tools"]):
            report.add("tool-gone", "low", f"The tool {tool} is no longer there.", f"{server}/{tool}")
    for skill, now in new["skills"].items():
        report.looked += 1
        before, folder = old["skills"].get(skill), skill_places[skill]
        for path in now["files"]:
            if path.endswith(".md"):
                for _, level, text, _ in [p for p in screen((folder / path).read_text("utf-8", "replace")) if p[0].startswith("invisible") and p[1] == "high"]:
                    report.add("hidden-in-a-skill", level, text, f"{skill}/{path}", fix="Do not use this skill.", cwe="CWE-1427")
        if before is None:
            report.add("new-skill", "medium", f"The skill {skill} was never reviewed.", skill, fix="Read it, then pin it.", cwe="CWE-829")
            continue
        wider = set(re.split(r"[,\s]+", now["allowed"])) - set(re.split(r"[,\s]+", before["allowed"])) - {""}
        if wider:
            report.add("more-power", "high", f"The skill now asks for: {', '.join(sorted(wider))}.", skill, fix="Stop using it until someone has reviewed it.", cwe="CWE-912")
        for path in sorted(set(now["files"]) | set(before["files"])):
            if path not in now["files"]:
                report.add("file-gone", "low", "A file is missing.", f"{skill}/{path}")
            elif now["files"][path] != before["files"].get(path):
                code = not path.endswith((".md", ".txt", ".json", ".png", ".svg"))
                reach = code and REACH.search((folder / path).read_text("utf-8", "replace"))
                report.add("changed-script" if code else "changed-text", "high" if code else "medium",
                           f"{'New' if path not in before['files'] else 'Changed'} {'script' if code else 'text'}{', and it talks to the network' if reach else ''}.", f"{skill}/{path}", fix="Read the difference before the agent does.", cwe="CWE-912")


def options(parser):
    parser.add_argument("action", choices=("pin", "check", "show"), help="pin what is there, check it against the lock file, or show the lock file")
    parser.add_argument("--tools", action="append", metavar="[NAME=]FILE", help="a saved answer of tools/list")
    parser.add_argument("--server", action="append", metavar="[NAME=]COMMAND", help="start this MCP server and ask for its tools. Keys in the environment are not passed on")
    parser.add_argument("--skills", action="append", metavar="FOLDER", help="a skill, or a folder with skills")
    parser.add_argument("--lock", default=LOCK, help=f"the lock file (default {LOCK})")
    common_options(parser)


def run(args):
    lock = pathlib.Path(args.lock)
    if args.action == "show":
        if not lock.exists():
            raise CannotRun(f"There is no {lock}.")
        doc = json.loads(lock.read_text("utf-8"))
        for server, item in doc["servers"].items():
            for tool, card in item["tools"].items():
                print(f"{server}/{tool}: {'reads' if card['read_only'] else 'can change things'}{', talks to the outside' if card['open_world'] else ''}")
        for skill, card in doc["skills"].items():
            print(f"{skill}: {len(card['files'])} files{', may use ' + card['allowed'] if card['allowed'] else ''}")
        return 0
    if not (args.tools or args.server or args.skills):
        raise CannotRun("Name at least one of --tools, --server or --skills.")
    try:
        today, raw = gather(args)
    except (OSError, ValueError, KeyError, TypeError) as problem:
        raise CannotRun(f"The tools could not be read: {plain(problem)}") from None
    places = {label: folder for place in args.skills or [] for label, folder in skills_in(place).items()}
    report = Report("bottom", "Bottom")
    if args.action == "pin":
        compare({"servers": {k: v for k, v in today["servers"].items()}, "skills": today["skills"]}, today, raw, report, places)
        old = json.loads(lock.read_text("utf-8")) if lock.exists() else {"v": 1, "servers": {}, "skills": {}}
        old["servers"].update(today["servers"])
        old["skills"].update(today["skills"])
        if report.worst() >= 3:
            report.note("Nothing was pinned, because something above looks dangerous.")
            return finish(report, args)
        lock.write_text(json.dumps(old, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8")
        report.note(f"{lock} is written. Read it and commit it: from now on it is the list of what you agreed to.")
        return finish(report, args)
    if not lock.exists():
        raise CannotRun(f"There is no {lock}. Review the tools and run pin first.")
    compare(json.loads(lock.read_text("utf-8")), today, raw, report, places)
    return finish(report, args)
