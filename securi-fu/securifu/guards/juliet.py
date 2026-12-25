"""Juliet stands between an agent and its tools and asks at every call: is this still allowed?

  securifu guard juliet new                 writes juliet.json, a permission to edit
  securifu guard juliet ask < call.json     {"tool": "…", "input": {…}} → go, ask or hold (exit 0, 3, 1)
  securifu guard juliet hook                the same as a PreToolUse hook of Claude Code
  securifu guard juliet stop "why"          withdraws the permission at once
  securifu guard juliet resume --until …    gives it again
  securifu guard juliet log                 what was decided, and whether the record is whole

A permission has limits, an end and a way to withdraw it. The strictest rule that fits wins, so a rule
that lets something through can never undo one that holds it. When Juliet cannot decide, nothing goes.

Keep the permission where the agent cannot write: another user, or a folder that is read-only for it.
"""

import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

from .common import CannotRun, common_options, count, load, moment, plain, save, stamp

ORDER = {"go": 0, "ask": 1, "hold": 2}
START = {
    "v": 1, "for": "my coding agent", "given_by": "", "until": "", "otherwise": "ask",
    "rules": [
        {"tool": "Read|Grep|Glob|LS", "move": "go"},
        {"tool": "Bash", "where": {"command": r"\bgit\s+push\b.*(?:--force|-f\b)"}, "move": "hold", "why": "Published history stays as it is."},
        {"tool": "Bash", "where": {"command": r"\brm\s+-\w*r|\bdrop\s+(?:table|database)\b|\bterraform\s+destroy\b"}, "move": "ask", "why": "This deletes things."},
        {"tool": "mcp__mail__send", "only": {"to": r"[\w.+-]+@example\.com"}, "move": "go", "why": "Mail stays inside the company.", "limit": {"calls": 10, "hours": 24}},
        {"tool": "mcp__shop__order", "move": "go", "sum": {"field": "amount", "most": 200, "hours": 24}, "once": ["order_id"]},
    ],
}


def problems(policy):
    """What is wrong with a permission. A permission with a mistake lets nothing through."""
    out = []
    if policy.get("v") != 1 or not isinstance(policy.get("rules"), list):
        return ["The permission needs v: 1 and a list of rules."]
    if policy.get("otherwise") not in ("ask", "hold"):
        out.append("otherwise is ask or hold.")
    if not str(policy.get("given_by", "")).strip():
        out.append("Write down who gives this permission (given_by).")
    try:
        moment(policy.get("until", ""))
    except CannotRun as problem:
        out.append(f"until: {problem}")
    for number, rule in enumerate(policy["rules"], 1):
        try:
            if set(rule) - {"tool", "where", "only", "move", "why", "limit", "sum", "once"}:
                raise ValueError(f"unknown words: {', '.join(sorted(set(rule) - {'tool', 'where', 'only', 'move', 'why', 'limit', 'sum', 'once'}))}")
            if rule["move"] not in ORDER:
                raise ValueError("move is go, ask or hold")
            for pattern in [rule["tool"], *rule.get("where", {}).values(), *rule.get("only", {}).values()]:
                re.compile(pattern)
            for part, field in (("limit", "calls"), ("sum", "most")):
                if part in rule and not (rule[part][field] >= 0 and 0 < rule[part]["hours"] <= 8760):
                    raise ValueError(f"{part} needs {field} and hours")
            if "sum" in rule and not isinstance(rule["sum"]["field"], str):
                raise ValueError("sum needs a field")
            if "once" in rule and not (isinstance(rule["once"], list) and rule["once"]):
                raise ValueError("once is a list of fields")
        except (KeyError, TypeError, AttributeError, ValueError, re.error) as problem:
            out.append(f"Rule {number}: {plain(problem, 100)}.")
    return out


def value(data, field):
    """A field of the input; dots lead into objects."""
    for part in field.split("."):
        data = data.get(part) if isinstance(data, dict) else None
    return data


def texts(data):
    """One value as a list of texts, so that a list of receivers is checked one by one."""
    if isinstance(data, list):
        return [text for item in data for text in texts(item)]
    return [data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, sort_keys=True)]


def judge(policy, state, tool, data, now):
    """The strictest answer of all rules that fit: (move, why, number of the rule, what to count)."""
    fits, counting = [], []
    for number, rule in enumerate(policy["rules"], 1):
        if not re.fullmatch(rule["tool"], tool):
            continue
        if any(value(data, field) is None or not any(re.search(pattern, text, re.I | re.S) for text in texts(value(data, field))) for field, pattern in rule.get("where", {}).items()):
            continue
        move, why, name = rule["move"], rule.get("why", ""), hashlib.sha256(json.dumps(rule, sort_keys=True).encode()).hexdigest()[:16]
        for field, pattern in rule.get("only", {}).items():
            found = value(data, field)
            wrong = ["nothing"] if found in (None, "", []) else [text for text in texts(found) if not re.fullmatch(pattern, text)]
            if wrong:
                move, why = "hold", f"{field} is {plain(wrong[0], 60)}, which this permission does not cover."
        if move != "hold":
            past = [row for row in state["used"].get(name, []) if moment(row["at"]) > now - datetime.timedelta(hours=max(rule.get("limit", {}).get("hours", 0), rule.get("sum", {}).get("hours", 0)))]
            row = {"at": stamp(now)}
            if "limit" in rule:
                recent = [r for r in past if moment(r["at"]) > now - datetime.timedelta(hours=rule["limit"]["hours"])]
                if len(recent) >= rule["limit"]["calls"]:
                    move, why = "hold", f"The limit is {count(rule['limit']['calls'], 'call')} in {count(rule['limit']['hours'], 'hour')}."
            if "sum" in rule:
                amount = value(data, rule["sum"]["field"])
                spent = sum(r.get("sum", 0) for r in past if moment(r["at"]) > now - datetime.timedelta(hours=rule["sum"]["hours"]))
                if type(amount) not in (int, float) or not 0 <= amount < 1e15:
                    move, why = "hold", f"{rule['sum']['field']} is not a clear amount."
                elif spent + amount > rule["sum"]["most"]:
                    move, why = "hold", f"{plain(amount, 20)} on top of {plain(round(spent, 2), 20)} is more than {rule['sum']['most']} in {count(rule['sum']['hours'], 'hour')}."
                else:
                    row["sum"] = amount
            if "once" in rule:
                key = [value(data, field) for field in rule["once"]]
                if any(item in (None, "") for item in key):
                    move, why = "hold", f"{' and '.join(rule['once'])} must be there, so that nothing happens twice."
                else:
                    row["key"] = hashlib.sha256(json.dumps([name, key], sort_keys=True).encode()).hexdigest()
                    if row["key"] in state["done"]:
                        move, why = "hold", "This was already done once."
            if move == "go" and set(rule) & {"limit", "sum", "once"}:
                counting.append((name, row))
        fits.append((ORDER[move], number, move, why))
    if not fits:
        return policy["otherwise"], "No rule of the permission covers this.", 0, []
    _, number, move, why = max(fits, key=lambda item: (item[0], -item[1]))
    return move, why, number, counting if move == "go" else []


@contextlib.contextmanager
def locked(path):
    """One decision at a time, so that two calls cannot both use the last free place."""
    with open(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "r+b") as handle:
        try:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        except ImportError:
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        yield


class Permission:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        base = self.path.with_suffix("")
        self.state_path, self.log_path, self.lock_path = (base.with_name(base.name + end) for end in (".state.json", ".log.jsonl", ".lock"))

    def state(self):
        state = load(self.state_path, "state") if self.state_path.exists() else {}
        return {"policy": "", "stopped": "", "used": {}, "done": {}, "last": "", **state}

    def digest(self):
        return "sha256:" + hashlib.sha256(self.path.read_bytes()).hexdigest()

    def write(self, state, **facts):
        row = json.dumps({"at": stamp(), **facts, "before": state["last"]}, ensure_ascii=False, sort_keys=True)
        state["last"] = "sha256:" + hashlib.sha256(row.encode()).hexdigest()
        with open(os.open(self.log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as stream:
            stream.write(row + "\n")
        save(self.state_path, state, 0o600)

    def decide(self, tool, data, now=None):
        """(move, why) for one call. Every answer is written down, without the content of the call."""
        now = now or datetime.datetime.now(datetime.timezone.utc)
        with locked(self.lock_path):
            state, policy = self.state(), load(self.path, "permission")
            wrong, digest, counting, number = problems(policy), self.digest(), [], 0
            text = json.dumps(data, ensure_ascii=False, sort_keys=True)
            if state["stopped"]:
                move, why = "hold", f"The permission was withdrawn: {state['stopped']}"
            elif wrong:
                move, why = "hold", f"The permission has a mistake. {wrong[0]}"
            elif state["policy"] and state["policy"] != digest:
                move, why = "hold", "The permission file has changed. A person has to read it and run: juliet resume"
            elif moment(policy["until"]) <= now:
                move, why = "hold", f"The permission ended on {policy['until']}."
            elif self.path.stem in text and re.search(re.escape(self.path.stem) + r"(?:\.(?:json|state|log|lock)|\s+(?:resume|new|stop))", text):
                move, why = "hold", "An agent does not touch its own permission."
            else:
                move, why, number, counting = judge(policy, state, tool, data, now)
            for name, row in counting:
                if "key" in row:
                    state["done"][row.pop("key")] = row["at"]
                rows = state["used"].setdefault(name, [])
                rows.append(row)
                state["used"][name] = [r for r in rows if moment(r["at"]) > now - datetime.timedelta(days=366)][-5000:]
            state["policy"] = state["policy"] or (digest if not wrong else "")
            self.write(state, tool=plain(tool, 100), input="sha256:" + hashlib.sha256(text.encode()).hexdigest(), move=move, why=plain(why, 200), rule=number)
        return move, why


def whole(path):
    """True when nobody changed, removed or added a line in the middle of the record."""
    last = ""
    for line in pathlib.Path(path).read_text("utf-8").splitlines():
        try:
            if json.loads(line)["before"] != last:
                return False, last
        except (ValueError, KeyError):
            return False, last
        last = "sha256:" + hashlib.sha256(line.encode()).hexdigest()
    return True, last


def hook(permission):
    """One PreToolUse event of Claude Code. Silence means: go on with the usual questions to the person."""
    try:
        event = json.loads(sys.stdin.buffer.read(10_000_000))
        move, why = permission.decide(str(event["tool_name"]), event.get("tool_input") or {})
    except (CannotRun, ValueError, KeyError, TypeError, OSError) as problem:
        print(f"Juliet cannot decide, so nothing goes. {plain(problem, 200)}", file=sys.stderr)
        return 2
    if move != "go":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": {"hold": "deny", "ask": "ask"}[move], "permissionDecisionReason": f"Juliet: {why}"}}, ensure_ascii=False))
    return 0


def options(parser):
    parser.add_argument("action", choices=("new", "ask", "hook", "stop", "resume", "check", "log"), help="what to do")
    parser.add_argument("why", nargs="?", default="", help="stop: the reason")
    parser.add_argument("--permission", default="juliet.json", help="the permission file")
    parser.add_argument("--until", default="", help="resume: a new end, for example 2027-01-31T17:00:00Z")
    common_options(parser)


def run(args):
    permission = Permission(args.permission)
    if args.action == "new":
        if permission.path.exists():
            raise CannotRun(f"{permission.path} is already there.")
        save(permission.path, {**START, "until": stamp(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30))})
        print(f"{permission.path} is a permission to edit. Write down who gives it. It counts for 30 days.")
        return 0
    if args.action == "hook":
        return hook(permission)
    if args.action == "ask":
        try:
            call = json.loads(sys.stdin.buffer.read(10_000_000))
            tool, data = call["tool"], call.get("input") or {}
        except (ValueError, KeyError, TypeError):
            raise CannotRun('Send one JSON object: {"tool": "name", "input": {…}}') from None
        move, why = permission.decide(str(tool), data)
        print(json.dumps({"move": move, "why": why}, ensure_ascii=False))
        return {"go": 0, "hold": 1, "ask": 3}[move]
    if args.action == "stop":
        with locked(permission.lock_path):
            state = permission.state()
            state["stopped"] = plain(args.why or "no reason given", 200)
            permission.write(state, move="stop", why=state["stopped"])
        print("The permission is withdrawn. Every call is held from now on.")
        return 0
    if args.action == "resume":
        policy = load(permission.path, "permission")
        if args.until:
            moment(args.until)
            policy["until"] = args.until
        wrong = problems(policy)
        if wrong:
            raise CannotRun("The permission has a mistake. " + " ".join(wrong))
        with locked(permission.lock_path):
            if args.until:
                save(permission.path, policy)
            state = permission.state()
            state.update(stopped="", policy=permission.digest())
            permission.write(state, move="resume", why=f"until {policy['until']}")
        print(f"The permission counts again until {policy['until']}.")
        return 0
    if args.action == "check":
        wrong = problems(load(permission.path, "permission"))
        print("\n".join(wrong) or "The permission is complete.")
        return int(bool(wrong))
    if not permission.log_path.exists():
        raise CannotRun("There is no record yet.")
    for line in permission.log_path.read_text("utf-8").splitlines()[-50:]:
        row = json.loads(line)
        print(f"{row['at']}  {row['move']:<6} {row.get('tool', ''):<24} {row['why']}".rstrip())
    good, last = whole(permission.log_path)
    good = good and last == permission.state()["last"]
    print("The record is whole." if good else "The record was changed. Find out by whom.")
    return int(not good)
