"""Findings become lessons.

A scanner report goes in and a list of teachers comes out. We read the rule, its CWE numbers and how
often it was found. File names, code and messages stay out of the database.
"""

import json
import re

from .canon import loads
from .house import Refused, clean
from .store import new_id, stamp

CWE = re.compile(r"\bcwe[-/_ ]?0*(\d{1,5})\b", re.I)
RUNS, KINDS, HELD = 200, 1000, 3000  # Runs in a report, kinds of findings in a report, and kinds that we keep for one organisation.
REPORTS_A_DAY = 2000
TOO_MANY = f"This report has more than {KINDS} kinds of findings. Leave out what matters least."


def _cwes(*values):
    """The CWE numbers in some texts, each one once, at most 20."""
    return list(dict.fromkeys(f"CWE-{number}" for value in values[:200] for number in CWE.findall(str(value or "")[:2000])))[:20]


def _rules(run):
    """All rules of a run, also those that live in extensions, once in their order and once by id."""
    tool = run.get("tool") or {}
    parts = [tool.get("driver") or {}] + list(tool.get("extensions") or [])
    rules, named = [[rule for rule in part.get("rules") or [] if isinstance(rule, dict)] for part in parts], {}
    for rule in (rule for part in rules for rule in part):
        named.setdefault(rule.get("id"), rule)
    return rules, named, str(parts[0].get("name") or "scanner")[:60]


def _rule_of(result, parts, named):
    link = result.get("rule") or {}
    index, component = link.get("index", result.get("ruleIndex")), (link.get("toolComponent") or {}).get("index")
    rules = parts[component + 1] if isinstance(component, int) and 0 <= component < len(parts) - 1 else parts[0]
    if isinstance(index, int) and 0 <= index < len(rules):
        return rules[index]
    name = result.get("ruleId") or link.get("id")
    return named.get(name) or {"id": name}


def _kind(tool, name, rule, result):
    """What we keep of a rule. The CWE numbers can be in its tags, in its relationships or in the first result."""
    def of(items, part):
        for item in items[:200]:
            target = part(item) or {}
            if "cwe" in str((target.get("toolComponent") or {}).get("name", "")).lower():
                yield f"CWE-{target.get('id')}" if str(target.get("id")).isdigit() else target.get("id")
    properties = rule.get("properties") or {}
    numbers = _cwes(*list(properties.get("tags") or [])[:100], properties.get("cwe"), *of(rule.get("relationships") or [], lambda link: link.get("target")), *of(result.get("taxa") or [], lambda taxon: taxon), name)
    title = (rule.get("shortDescription") or {}).get("text") or rule.get("name") or name
    return {"tool": tool, "rule": name, "cwe": numbers, "title": str(title)[:160], "hits": 0}


def from_sarif(doc):
    """Read SARIF 2.1.0. Suppressed results and results that are already fixed do not count. Each kind of finding is read once, however often it was found."""
    out, tools = {}, set()
    if len(doc["runs"]) > RUNS:
        raise Refused(f"This report has more than {RUNS} runs. That is more than we read.")
    for run in doc["runs"]:
        parts, named, tool = _rules(run)
        tools.add(tool)
        for result in run.get("results") or []:
            if result.get("suppressions") or result.get("baselineState") == "absent" or result.get("kind", "fail") != "fail":
                continue
            rule = _rule_of(result, parts, named)
            name = str(rule.get("id") or "unknown")[:120]
            if (tool, name) not in out:
                if len(out) >= KINDS:
                    raise Refused(TOO_MANY)
                out[tool, name] = _kind(tool, name, rule, result)
            out[tool, name]["hits"] += 1
    return list(out.values()), tools


def read(raw):
    """Accept SARIF or a plain list: {"tool": "...", "findings": [{"rule", "title", "cwe": [], "hits"}]}. Returns the findings and the names of the tools."""
    try:
        doc = loads(raw, 30_000_000) if isinstance(raw, (bytes, str)) else raw
    except json.JSONDecodeError as problem:
        raise Refused(f"This is not a report that we can read. The JSON breaks off in line {problem.lineno}.") from None
    except ValueError as problem:
        raise Refused(f"This is not a report that we can read. {problem}") from None
    if isinstance(doc, dict) and isinstance(doc.get("runs"), list):
        try:
            return from_sarif(doc)
        except (AttributeError, KeyError, TypeError):  # A list where SARIF has an object, or the other way round.
            raise Refused("This is not a report that we can read. It does not follow SARIF 2.1.0.") from None
    if isinstance(doc, dict) and isinstance(doc.get("findings"), list):
        out, tool = [], clean(str(doc.get("tool") or "scanner")[:60], 60, "The tool")
        if len(doc["findings"]) > KINDS:
            raise Refused(TOO_MANY)
        for item in doc["findings"]:
            if not isinstance(item, dict) or not item.get("rule"):
                raise Refused("Every finding needs a rule.")
            hits = item.get("hits", 1)
            out.append({"tool": tool, "rule": clean(str(item["rule"]), 120, "The rule"),
                        "cwe": _cwes(*(item["cwe"] if isinstance(item.get("cwe"), list) else [item.get("cwe")])),
                        "title": clean(str(item.get("title") or item["rule"])[:160], 160, "The title"), "hits": hits if isinstance(hits, int) and 0 < hits < 10**7 else 1})
        return out, {tool}
    raise Refused("Send SARIF 2.1.0 or a list called findings.")


def teachers_for(company, items):
    """Which teacher fits which finding."""
    for item in items:
        match = company.match(f"{item['title']} {item['rule']}", item["cwe"])
        item["teacher"] = match[0] if match else None
    return items


def record(house, org, actor, raw, agent=False):
    """Store the findings of one report and return what it means for training. A report from a pipeline or a person closes what is not in it any more. An agent can only add
    to the list, and it hears about its own report and nothing else, because a hidden order in a document may be behind it."""
    if not house.limits(org).get("team"):
        raise Refused("Findings become lessons from the Business plan on.", 402)
    if not house.store.allow(f"reports:{org}", REPORTS_A_DAY, 86400):
        raise Refused(f"{REPORTS_A_DAY} reports are enough for one day. Continue tomorrow.", 429)
    items, tools = read(raw)
    teachers_for(house.company, items)
    change = "last=excluded.last, state='open', hits=" + ("MAX(findings.hits, excluded.hits)" if agent else "excluded.hits, cwe=excluded.cwe, title=excluded.title, teacher=excluded.teacher")
    with house.store.tx() as db:
        known = {(row["tool"], row["rule"]) for row in db.execute("SELECT tool, rule FROM findings WHERE org=?", (org,))}
        room = HELD // 2 - len(known) if agent else HELD  # Agents never push out what a pipeline has found.
        new = [item for item in items if (item["tool"], item["rule"]) not in known]
        for item in [item for item in items if (item["tool"], item["rule"]) in known] + new[:max(room, 0)]:
            db.execute(f"INSERT INTO findings(id,org,tool,rule,cwe,title,teacher,hits,first,last) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(org,tool,rule) DO UPDATE SET {change}",
                       (new_id("fi"), org, item["tool"], item["rule"], " ".join(item["cwe"]), item["title"], item["teacher"], item["hits"], stamp(), stamp()))
        for tool in tools if not agent else ():  # A report without findings closes what was open.
            here = json.dumps([item["rule"] for item in items if item["tool"] == tool])
            db.execute("UPDATE findings SET state='gone', last=? WHERE org=? AND tool=? AND state='open' AND rule NOT IN (SELECT value FROM json_each(?))", (stamp(), org, tool, here))
        if len(known) + len(new) > HELD and not agent:  # What is fixed goes first, then what was found least.
            db.execute("DELETE FROM findings WHERE org=? AND id NOT IN (SELECT id FROM findings WHERE org=? ORDER BY state DESC, hits DESC, last DESC LIMIT ?)", (org, org, HELD))
        house.store.note(org, actor, "findings.read", org, rules=len(items), hits=sum(item["hits"] for item in items))
    return group(house, [{**item, "last": stamp()[:10]} for item in items]) if agent else summary(house, org)


def summary(house, org):
    """All open findings of an organisation."""
    return group(house, [{**dict(row), "cwe": row["cwe"].split(), "last": row["last"][:10]} for row in house.store.all("SELECT * FROM findings WHERE org=? AND state='open'", org)])


def group(house, rows):
    """Findings by teacher, heaviest first."""
    groups, rest = {}, []
    for row in sorted(rows, key=lambda row: -row["hits"]):
        item = {key: row[key] for key in ("tool", "rule", "cwe", "title", "hits", "last")}
        if row["teacher"] in house.company.teachers:
            mine = groups.setdefault(row["teacher"], {"teacher": row["teacher"], "hits": 0, "rules": []})
            mine["hits"] += row["hits"]
            mine["rules"].append(item)
        else:
            rest.append(item)
    return {"teachers": sorted(groups.values(), key=lambda mine: -mine["hits"]), "without": rest}
