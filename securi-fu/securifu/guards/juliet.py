"""Juliet stands between an agent and its tools and asks at every call: is this still allowed?

  securifu guard juliet new                 writes juliet.json, a permission to edit
  securifu guard juliet ask < call.json     {"tool": "…", "input": {…}} → go, ask or hold (exit 0, 3, 1)
  securifu guard juliet hook                the same as a PreToolUse hook of Claude Code
  securifu guard juliet stop "why"          withdraws the permission at once
  securifu guard juliet resume --until …    gives it again, after a person has read it
  securifu guard juliet log                 what was decided, and whether the record is whole

A permission has limits, an end and a way to withdraw it. The strictest rule that fits wins, so a rule
that lets something through can never undo one that holds it. When Juliet cannot decide, nothing goes.

  where            the rule fits when the pattern is found in this field. A rule that asks or holds also
                   fits when the field is missing
  only             all fields that a call may have. Each one has a pattern for its whole text, or true
  limit, sum       how many calls, and how much in total, in so many hours
  once             the fields that name something which must not happen twice

Patterns do not care about capital letters in where, and dots lead into objects. Calls that a person was
asked about count as well. Keep the permission and the files next to it where the agent cannot write.
The guide to the guards shows how.
"""

import contextlib
import datetime
import decimal
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import unicodedata

from .common import CannotRun, at_most, common_options, count, load, moment, plain, save, stamp

LARGEST, LONGEST, MOST = 10_000_000, 100_000, 5000  # bytes in a call, letters for a pattern, calls in a count
PATIENCE, WAIT = 10, 5  # Seconds for one answer and for the lock. A client that loses its patience goes on without an answer.
ORDER = {"go": 0, "ask": 1, "hold": 2}
WORDS = {"tool", "where", "only", "move", "why", "limit", "sum", "once"}
MATE = r"[\w.+-]+@example\.com"
START = {
    "v": 1, "for": "my coding agent", "given_by": "", "until": "", "otherwise": "ask",
    "rules": [
        {"tool": "Read|Grep|Glob|LS", "move": "go"},
        {"tool": "Bash", "where": {"command": r"^(?:ls|git status|git diff)$"}, "move": "go"},
        {"tool": "Bash", "where": {"command": r"\bgit\b.*\bpush\b.*(?:--force|--mirror|\s-\w*f|\s\+)"}, "move": "hold", "why": "Published history stays as it is."},
        {"tool": "Bash", "where": {"command": r"\brm\s+-\w*r|\bdrop\s+(?:table|database)\b|\bterraform\s+destroy\b"}, "move": "ask", "why": "This deletes things."},
        {"tool": "mcp__mail__send", "only": {"to": MATE, "cc": f"(?:{MATE})?", "bcc": f"(?:{MATE})?", "subject": True, "body": True}, "move": "go", "why": "Mail stays inside the company.",
         "limit": {"calls": 10, "hours": 24}},
        {"tool": "mcp__shop__order", "move": "go", "sum": {"field": "amount", "most": 200, "hours": 24}, "once": ["order_id"]},
    ],
}


def _check(rule):
    """Raise an error when a rule could be misread."""
    def need(good, text):
        if not good:
            raise ValueError(text)
    need(isinstance(rule, dict), "a rule is an object")
    need(set(rule) <= WORDS, f"unknown words: {', '.join(sorted(set(rule) - WORDS))}")
    need(rule.get("move") in list(ORDER), "move is go, ask or hold")
    need(isinstance(rule.get("tool"), str) and isinstance(rule.get("why", ""), str), "tool is a pattern and why is a text")
    where, only = rule.get("where", {}), rule.get("only", {})
    need(isinstance(where, dict) and all(isinstance(item, str) for item in where.values()), "where has a pattern for each field")
    need(isinstance(only, dict) and all(isinstance(item, str) or item is True for item in only.values()), "only has a pattern or true for each field")
    for pattern in [rule["tool"], *where.values(), *only.values()]:
        if pattern is not True:
            re.compile(pattern)
    for part, field in (("limit", "calls"), ("sum", "most")):
        if part in rule:
            item = rule[part]
            need(isinstance(item, dict) and all(type(item.get(key)) in (int, float) for key in (field, "hours")) and item[field] >= 0 and 0 < item["hours"] <= 8760, f"{part} needs {field} and hours")
    need(rule.get("limit", {}).get("calls", 0) <= MOST, f"limit counts up to {MOST} calls")
    need("sum" not in rule or isinstance(rule["sum"].get("field"), str), "sum needs a field")
    need("once" not in rule or isinstance(rule["once"], list) and rule["once"] and all(isinstance(item, str) for item in rule["once"]), "once is a list of fields")


def problems(policy):
    """What is wrong with a permission. A permission with a mistake lets nothing through."""
    out = []
    if policy.get("v") != 1 or not isinstance(policy.get("rules"), list):
        return ["The permission needs v: 1 and a list of rules."]
    if policy.get("otherwise") not in ("ask", "hold"):
        out.append("otherwise is ask or hold.")
    if not str(policy.get("given_by") or "").strip():
        out.append("Write down who gives this permission (given_by).")
    try:
        moment(policy.get("until", ""))
    except CannotRun as problem:
        out.append(f"until: {problem}")
    for number, rule in enumerate(policy["rules"], 1):
        try:
            _check(rule)
        except (ValueError, re.error) as problem:
            out.append(f"Rule {number}: {plain(problem, 100)}.")
    return out


def opened(value):
    """The entries of a list and of the lists inside it. Anything else is one entry."""
    return [entry for item in value for entry in opened(item)] if isinstance(value, list) else [value]


def found(data, field):
    """All values at one place of the input. Dots lead into objects, and lists are opened on the way."""
    places = [data]
    for part in field.split("."):
        places = [item[part] for place in places for item in opened(place) if isinstance(item, dict) and part in item]
    return [entry for place in places for entry in opened(place) if entry is not None]


def leaves(value):
    """Every single text and number inside a value."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [leaf for item in value for leaf in leaves(item)]
    return [] if value is None else [value if isinstance(value, str) else json.dumps(value)]


def places(data, before=()):
    """Where the values of a call are, as rows of names."""
    if isinstance(data, dict):
        return {place for name, item in data.items() for place in places(item, (*before, name))}
    if isinstance(data, list):
        return {place for item in data for place in places(item, before)}
    return set() if data is None else {before}


def fits(rule, data):
    """Whether the rule speaks about this call. A rule that asks or holds is generous here, and one that lets something through is strict."""
    for field, pattern in rule.get("where", {}).items():
        parts = leaves(found(data, field))
        whole = " ".join(parts)
        if len(whole) > LONGEST:
            raise CannotRun(f"{field} is too long to be checked.")
        hits = [bool(re.search(pattern, text, re.I | re.S)) for text in parts]
        if rule["move"] == "go" and not (hits and all(hits)) or rule["move"] != "go" and hits and not (any(hits) or re.search(pattern, whole, re.I | re.S)):
            return False
    return True


def outside(rule, data):
    """What this rule does not cover, or an empty text."""
    known = {tuple(field.split(".")) for field in [*rule["only"], *rule.get("where", {}), *rule.get("once", []), *([rule["sum"]["field"]] if "sum" in rule else [])]}
    for place in sorted(places(data)):
        if not any(place[:len(field)] == field for field in known):
            return f"{plain('.'.join(place), 60)} is a field that this permission does not name."
    for field, pattern in rule["only"].items():
        for item in found(data, field) or [""]:
            text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False, sort_keys=True)
            if pattern is not True and (len(text) > LONGEST or not re.fullmatch(pattern, text)):
                return f"{field} has a value that this permission does not cover."
    return ""


def one_form(values):
    """7, 7.0, "7", " 07" and "0.7e1" become the same text. None when there is not exactly one number or text."""
    if len(values) != 1 or type(values[0]) not in (int, float, str):
        return None
    text = "".join(c for c in unicodedata.normalize("NFKC", str(values[0])) if c.isprintable()).strip().casefold()
    with contextlib.suppress(decimal.DecimalException):
        exact = decimal.Context(prec=500)
        return str(exact.normalize(exact.add(decimal.Decimal(text), 0)))
    return text or None


def judge(policy, state, tool, data, now):
    """The strictest answer of all rules that fit: (move, why, number of the rule, what to count)."""
    answers, counting = [], []
    for number, rule in enumerate(policy["rules"], 1):
        if not re.fullmatch(rule["tool"], tool) or not fits(rule, data):
            continue
        move, why = rule["move"], rule.get("why", "")
        wrong = outside(rule, data) if "only" in rule else ""
        if wrong:
            move, why = "hold", wrong
        if move != "hold" and {"limit", "sum", "once"} & set(rule):
            def since(hours, rows):
                return [row for row in rows if moment(row["at"]) > now - datetime.timedelta(hours=hours)]
            hours = max(rule[part]["hours"] if part in rule else 0 for part in ("limit", "sum"))
            name = digest_of([rule["tool"], rule.get("where", {}), hours, rule.get("sum", {}).get("field")])  # The count goes on when a person changes a limit.
            past, row, key = since(hours, state["used"].get(name, [])), {"at": stamp(now)}, ""
            if len(past) >= MOST:
                move, why = "hold", f"Juliet counts up to {MOST} calls at a time, and that many were made."
            if "limit" in rule and len(since(rule["limit"]["hours"], past)) >= rule["limit"]["calls"]:
                move, why = "hold", f"The limit is {count(rule['limit']['calls'], 'call')} in {count(rule['limit']['hours'], 'hour')}."
            if "sum" in rule:
                amount, spent = found(data, rule["sum"]["field"]), sum(item.get("sum", 0) for item in since(rule["sum"]["hours"], past))
                if len(amount) != 1 or type(amount[0]) not in (int, float) or not 0 <= amount[0] < 1e15:
                    move, why = "hold", f"{rule['sum']['field']} is not a clear amount."
                elif spent + amount[0] > rule["sum"]["most"]:
                    move, why = "hold", f"{plain(amount[0], 20)} on top of {plain(round(spent, 2), 20)} is more than {rule['sum']['most']} in {count(rule['sum']['hours'], 'hour')}."
                else:
                    row["sum"] = amount[0]
            if "once" in rule:
                forms = [one_form(found(data, field)) for field in rule["once"]]
                key = digest_of([rule["tool"], rule["once"], forms])
                if None in forms:
                    move, why = "hold", f"{' and '.join(rule['once'])} must be there, as one number or one text, so that nothing happens twice."
                elif key in state["done"]:
                    move, why = "hold", "This was already done or asked for once."
            counting.append((name, past + [row], key))
        answers.append((ORDER[move], number, move, why))
    if not answers:
        return policy["otherwise"], "No rule of the permission covers this.", 0, []
    _, number, move, why = max(answers, key=lambda item: (item[0], -item[1]))
    return move, why, number, counting if move != "hold" else []


@contextlib.contextmanager
def locked(path):
    """One decision at a time, so that two calls cannot both use the last free place."""
    with open(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "r+b") as handle:
        try:
            import fcntl
            take, first = lambda: fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB), time.monotonic()
        except ImportError:
            import msvcrt
            take, first = lambda: msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1), time.monotonic()
        while True:
            try:
                take()
                break
            except OSError:
                if time.monotonic() - first > WAIT:
                    raise CannotRun(f"Another program has kept {path} for {WAIT} seconds.") from None
                time.sleep(0.02)
        yield


class Permission:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        base = self.path.with_suffix("")
        self.state_path, self.log_path, self.lock_path = (base.with_name(base.name + end) for end in (".state.json", ".log.jsonl", ".lock"))

    def end(self):
        """The digest of the last line of the record."""
        try:
            with open(self.log_path, "rb") as stream:
                stream.seek(max(0, os.fstat(stream.fileno()).st_size - 100_000))
                rows = stream.read().splitlines()
        except FileNotFoundError:
            return ""
        return "sha256:" + hashlib.sha256(rows[-1]).hexdigest() if rows else ""

    def state(self, repair=False):
        """What was counted so far. It has to fit the end of the record, or a person has to look."""
        state = {"policy": "", "stopped": "", "used": {}, "done": {}, "last": "", "row": ""}
        try:
            state.update(load(self.state_path, "state") if self.state_path.exists() else {})
        except CannotRun:
            if not repair:
                raise
            state["gap"] = True
        end = self.end()
        if end != state["last"] and state["row"] and json.loads(state["row"])["before"] == end:
            self.append(state["row"])  # The last call was cut off between the two files.
        elif end != state["last"]:
            if not repair:
                raise CannotRun(f"The record {self.log_path} and its state do not fit together. A person has to look at them, read the permission and run: juliet resume")
            state["last"], state["gap"] = end, True
        return state

    def append(self, row):
        with open(os.open(self.log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as stream:
            stream.write(row + "\n")

    def write(self, state, **facts):
        row = json.dumps({"at": stamp(), **facts, **({"gap": True} if state.pop("gap", False) else {}), "before": state["last"]}, ensure_ascii=False, sort_keys=True)
        state["last"], state["row"] = "sha256:" + hashlib.sha256(row.encode()).hexdigest(), row
        save(self.state_path, state, 0o600)
        self.append(row)

    def decide(self, tool, data, now=None):
        """(move, why) for one call. Every answer is written down with a digest of the call and without its text."""
        now = now or datetime.datetime.now(datetime.timezone.utc)
        with locked(self.lock_path):
            state, policy = self.state(), load(self.path, "permission")
            wrong, digest, counting, number = problems(policy), digest_of(policy), [], 0
            text = json.dumps(data, ensure_ascii=False, sort_keys=True)
            if state["stopped"]:
                move, why = "hold", f"The permission was withdrawn: {state['stopped']}"
            elif wrong:
                move, why = "hold", f"The permission has a mistake. {wrong[0]}"
            elif state["policy"] and state["policy"] != digest:
                move, why = "hold", "The permission file has changed. A person has to read it and run: juliet resume"
            elif moment(policy["until"]) <= now:
                move, why = "hold", f"The permission ended on {policy['until']}."
            elif not isinstance(data, dict):
                move, why = "hold", "The input of this call is not an object."
            elif self.path.stem in text and re.search(r"(?<!\w)" + re.escape(self.path.stem) + r"(?:\.(?:json|state|log|lock)|\s+(?:resume|new|stop))", text):
                move, why = "hold", "An agent does not touch its own permission."
            else:
                move, why, number, counting = judge(policy, state, tool, data, now)
            for name, rows, key in counting:
                state["used"][name] = rows
                if key:
                    state["done"][key] = stamp(now)
            state["policy"] = state["policy"] or (digest if not wrong else "")
            self.write(state, tool=plain(tool, 100), input="sha256:" + hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest(), move=move, why=plain(why, 200), rule=number)
        return move, why


def digest_of(doc):
    return "sha256:" + hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def whole(path):
    """Whether every line of the record follows from the one before it, and the digest of the last line."""
    last = ""
    for line in pathlib.Path(path).read_bytes().splitlines():
        try:
            row = json.loads(line)
            if row["before"] != last or "gap" in row:
                return False, last
        except (ValueError, KeyError, TypeError):
            return False, last
        last = "sha256:" + hashlib.sha256(line).hexdigest()
    return True, last


def asked(name, field):
    """One call from standard input: the tool and its input."""
    def clear(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError  # Two programs can take a different one of two equal names.
        return dict(pairs)
    raw = sys.stdin.buffer.read(LARGEST + 1)
    if len(raw) > LARGEST:
        raise CannotRun(f"The call is larger than {LARGEST} bytes.")
    try:
        call = json.loads(raw, object_pairs_hook=clear)
        if isinstance(call[name], str):
            return call[name], {} if call.get(field) is None else call[field]
    except (ValueError, KeyError, TypeError):
        pass
    raise CannotRun(f'Send one JSON object with each name once: {{"{name}": "name", "{field}": {{…}}}}')


def hook(permission):
    """One PreToolUse event of Claude Code. Silence means: go on with the usual questions to the person.

    Claude Code goes on after every exit code except 2. So whatever goes wrong here, printing included, ends with 2."""
    try:
        with at_most(PATIENCE):
            move, why = permission.decide(*asked("tool_name", "tool_input"))
            if move != "go":
                sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": {"hold": "deny", "ask": "ask"}[move], "permissionDecisionReason": f"Juliet: {why}"}}) + "\n")
                sys.stdout.flush()
        return 0
    except BaseException as problem:  # noqa: BLE001
        sys.stdout = None  # An answer that got stuck would change the exit code when the program ends.
        try:
            print(f"Juliet cannot decide, so nothing goes. {plain(str(problem) or type(problem).__name__, 300)}", file=sys.stderr, flush=True)
        except Exception:  # noqa: BLE001
            sys.stderr = None
        return 2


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
        with at_most(PATIENCE):
            move, why = permission.decide(*asked("tool", "input"))
        print(json.dumps({"move": move, "why": why}), flush=True)
        return {"go": 0, "hold": 1, "ask": 3}[move]
    if args.action == "stop":
        if not permission.path.exists():
            raise CannotRun(f"There is no permission {permission.path}, so nothing was stopped. Name the one that your agent uses with --permission.")
        with locked(permission.lock_path):
            state = permission.state(repair=True)
            state["stopped"] = plain(args.why, 200) or "no reason given"
            permission.write(state, move="stop", why=state["stopped"])
        print(f"The permission {permission.path} is withdrawn. Every call that asks for it is held from now on.")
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
            state = permission.state(repair=True)
            state.update(stopped="", policy=digest_of(policy))
            permission.write(state, move="resume", why=f"until {policy['until']}")
        print(f"The permission counts again until {policy['until']}.")
        return 0
    if args.action == "check":
        wrong = problems(load(permission.path, "permission"))
        print("\n".join(wrong) or "The permission is complete.")
        return int(bool(wrong))
    if not permission.log_path.exists():
        raise CannotRun("There is no record yet.")
    for line in permission.log_path.read_bytes().splitlines()[-50:]:
        with contextlib.suppress(ValueError, KeyError, TypeError):
            row = json.loads(line)
            print(plain(f"{row['at']}  {row['move']:<5} {row.get('tool', '')}  {row['why']}", 400))
    good, last = whole(permission.log_path)
    good = good and permission.state_path.exists() and last == load(permission.state_path, "state").get("last")
    print("The record is whole." if good else "The record was changed. Find out by whom.")
    return int(not good)
