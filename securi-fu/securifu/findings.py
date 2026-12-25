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


def _cwes(*values):
    found = []
    for value in values:
        for number in CWE.findall(str(value or "")):
            name = f"CWE-{number}"
            if name not in found:
                found.append(name)
    return found


def _rules(run):
    """All rules of a run, also those that live in extensions."""
    tool = run.get("tool") or {}
    parts = [tool.get("driver") or {}] + list(tool.get("extensions") or [])
    return [[rule for rule in part.get("rules") or [] if isinstance(rule, dict)] for part in parts], (parts[0].get("name") or "scanner")


def _rule_of(result, parts):
    link = result.get("rule") or {}
    index, component = link.get("index", result.get("ruleIndex")), (link.get("toolComponent") or {}).get("index")
    rules = parts[component + 1] if isinstance(component, int) and 0 <= component < len(parts) - 1 else parts[0]
    if isinstance(index, int) and 0 <= index < len(rules):
        return rules[index]
    name = result.get("ruleId") or link.get("id")
    return next((rule for part in parts for rule in part if rule.get("id") == name), {"id": name})


def from_sarif(doc):
    """Read SARIF 2.1.0. Suppressed results and results that are already fixed do not count."""
    out, tools = {}, set()
    for run in doc.get("runs") or []:
        parts, tool = _rules(run)
        tools.add(str(tool)[:60])
        for result in run.get("results") or []:
            if result.get("suppressions") or result.get("baselineState") == "absent" or result.get("kind", "fail") != "fail":
                continue
            rule = _rule_of(result, parts)
            name = str(rule.get("id") or "unknown")[:120]
            properties = rule.get("properties") or {}
            targets = [(link.get("target") or {}).get("id") for link in rule.get("relationships") or []
                       if "cwe" in str(((link.get("target") or {}).get("toolComponent") or {}).get("name", "")).lower()]
            taxa = [t.get("id") for t in result.get("taxa") or [] if "cwe" in str((t.get("toolComponent") or {}).get("name", "")).lower()]
            numbers = _cwes(*(properties.get("tags") or []), properties.get("cwe"), *(f"CWE-{t}" if str(t).isdigit() else t for t in targets + taxa), name)
            title = (rule.get("shortDescription") or {}).get("text") or rule.get("name") or name
            item = out.setdefault((str(tool)[:60], name), {"tool": str(tool)[:60], "rule": name, "cwe": numbers, "title": str(title)[:160], "hits": 0})
            item["hits"] += 1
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
        except (AttributeError, TypeError):  # A list where SARIF has an object, or the other way round.
            raise Refused("This is not a report that we can read. It does not follow SARIF 2.1.0.") from None
    if isinstance(doc, dict) and isinstance(doc.get("findings"), list):
        out, tool = [], clean(str(doc.get("tool") or "scanner"), 60, "The tool")
        for item in doc["findings"][:5000]:
            if not isinstance(item, dict) or not item.get("rule"):
                raise Refused("Every finding needs a rule.")
            hits = item.get("hits", 1)
            out.append({"tool": tool, "rule": clean(str(item["rule"]), 120, "The rule"),
                        "cwe": _cwes(*(item.get("cwe") if isinstance(item.get("cwe"), list) else [item.get("cwe")])),
                        "title": clean(str(item.get("title") or item["rule"])[:160], 160, "The title"), "hits": hits if isinstance(hits, int) and 0 < hits < 10**7 else 1})
        return out, {tool}
    raise Refused("Send SARIF 2.1.0 or a list called findings.")


def teachers_for(company, items):
    """Which teacher fits which finding."""
    for item in items:
        match = company.match(f"{item['title']} {item['rule']}", item["cwe"])
        item["teacher"] = match[0] if match else None
    return items


def record(house, org, actor, raw):
    """Store the findings of one report and return what it means for training."""
    if not house.limits(org).get("team"):
        raise Refused("Findings become lessons from the Business plan on.", 402)
    items, tools = read(raw)
    teachers_for(house.company, items)
    with house.store.tx() as db:
        for item in items:
            db.execute("""INSERT INTO findings(id,org,tool,rule,cwe,title,teacher,hits,first,last) VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(org,tool,rule) DO UPDATE SET hits=excluded.hits, last=excluded.last, cwe=excluded.cwe, title=excluded.title,
                teacher=excluded.teacher, state='open'""",
                       (new_id("fi"), org, item["tool"], item["rule"], " ".join(item["cwe"]), item["title"], item["teacher"], item["hits"], stamp(), stamp()))
        for tool in tools:  # A report without findings closes what was open.
            rules = [item["rule"] for item in items if item["tool"] == tool]
            marks = ",".join("?" * len(rules))
            db.execute(f"UPDATE findings SET state='gone', last=? WHERE org=? AND tool=? AND state='open' AND rule NOT IN ({marks})", (stamp(), org, tool, *rules))
        house.store.note(org, actor, "findings.read", org, rules=len(items), hits=sum(item["hits"] for item in items))
    return summary(house, org)


def summary(house, org):
    """Open findings grouped by teacher, heaviest first."""
    groups, rest = {}, []
    for row in house.store.all("SELECT * FROM findings WHERE org=? AND state='open' ORDER BY hits DESC", org):
        item = {"tool": row["tool"], "rule": row["rule"], "cwe": row["cwe"].split(), "title": row["title"], "hits": row["hits"], "last": row["last"][:10]}
        if row["teacher"] in house.company.teachers:
            group = groups.setdefault(row["teacher"], {"teacher": row["teacher"], "hits": 0, "rules": []})
            group["hits"] += row["hits"]
            group["rules"].append(item)
        else:
            rest.append(item)
    return {"teachers": sorted(groups.values(), key=lambda g: -g["hits"]), "without": rest}
