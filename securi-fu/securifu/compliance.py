"""Evidence for auditors: who learned what, when, from which edition, and how to check it."""

import csv
import datetime
import io

from .canon import b64u, digest, jcs
from .store import now, stamp


def coverage(house, org):
    """For each rule on the map: how many people hold a record for every lesson that we suggest."""
    year = stamp(now() - datetime.timedelta(days=365))
    people = house.store.all("SELECT id FROM chairs WHERE org=? AND kind='person' AND left IS NULL", org)
    held = {}
    for row in house.store.all("SELECT chair, teacher FROM plays WHERE org=? AND kind='exam' AND passed=1 AND finished>?", org, year):
        held.setdefault(row["chair"], set()).add(row["teacher"])
    out = []
    for rule in house.company.crosswalk["rules"]:
        wanted = set(rule["teachers"])
        got = [held.get(p["id"], set()) & wanted for p in people]
        out.append({"rule": rule["id"], "name": rule["name"], "clause": rule["clause"], "lessons": sorted(wanted), "people": len(people),
                    "complete": sum(len(g) == len(wanted) for g in got), "begun": sum(0 < len(g) < len(wanted) for g in got)})
    return out


def pack(house, org, since=None, until=None):
    """A signed evidence pack. Everything in it can be checked against public pages."""
    until = until or stamp()
    since = since or stamp(now() - datetime.timedelta(days=365))
    row = house.org(org)
    chairs = house.store.all("""SELECT c.*, p.name AS person_name, p.email, k.name AS keeper_name, k.email AS keeper_email FROM chairs c
        LEFT JOIN faces p ON p.org=c.org AND p.person=c.person LEFT JOIN faces k ON k.org=c.org AND k.person=c.keeper WHERE c.org=? AND (c.left IS NULL OR c.left>?) ORDER BY c.created""", org, since)
    held = house.store.all("SELECT * FROM credentials WHERE org=? AND issued BETWEEN ? AND ? ORDER BY issued", org, since, until)
    tasks = [t for t in house.assignments(org) if t["created"] <= until and (t["done"] is None or t["done"] >= since)]
    exams = house.store.all("SELECT * FROM plays WHERE org=? AND kind='exam' AND finished BETWEEN ? AND ? ORDER BY finished", org, since, until)
    ledger = [line for line in house.store.ledger(org) if since <= line["at"] <= until]
    faculty = house.company.teachers
    doc = {
        "about": "Training and testing evidence from Securi Fu. It shows records. It is not a certificate of compliance.",
        "organisation": {"id": org, "name": row["name"]}, "from": since, "to": until, "made": stamp(),
        "learners": [{"chair": c["id"], "kind": c["kind"], "name": c["person_name"] or c["name"] or ("" if c["email"] else "Former member"), "email": c["email"],
                      "keeper": c["keeper_name"] or c["keeper_email"], "build": c["build_digest"], "since": c["created"], "left": c["left"]} for c in chairs],
        "assignments": [{"chair": t["chair"], "teacher": t["teacher"], "lesson": faculty[t["teacher"]]["title"], "reason": t["reason"], "given": t["created"],
                         "due": t["due"], "done": t["done"], "late": t["late"]} for t in tasks],
        "exams": [{"chair": e["chair"], "teacher": e["teacher"], "edition": e["edition"], "content": e["content"], "build": e["build"], "at": e["finished"],
                   "right": e["right_"], "of": 6, "passed": bool(e["passed"])} for e in exams],
        "credentials": [{"id": c["id"], "chair": c["chair"], "teacher": c["teacher"], "edition": c["edition"], "issued": c["issued"], "until": c["until"],
                         "state": house.standing(c)[0], "check": f"{house.site}/c/{c['id']}"} for c in held],
        "calls": [{k: v for k, v in line.items()} for line in house.trust(org)],
        "map": coverage(house, org), "map_note": house.company.crosswalk["note"],
        "ledger": {"lines": ledger, "whole": house.store.check_ledger() is None},
        "check": {"keys": f"{house.site}/.well-known/did.json", "editions": f"{house.site}/promptbook.json", "how": f"{house.site}/trust#evidence"},
    }
    return {"pack": doc, "digest": digest(doc), "signature": {"key": f"{house.keys.did}#badge-1", "alg": "Ed25519", "value": b64u(house.keys.badge.sign(jcs(doc)))}}


def sheet(evidence):
    """The same evidence as one table, for people who work in spreadsheets."""
    out = io.StringIO()
    writer = csv.writer(out)
    names = {learner["chair"]: learner for learner in evidence["pack"]["learners"]}
    writer.writerow(["Name", "Email", "Person or agent", "Keeper", "Teacher", "Lesson", "Reason", "Given", "Due", "Done", "Late"])
    for task in evidence["pack"]["assignments"]:
        who = names.get(task["chair"], {})
        writer.writerow([safe(value) for value in (who.get("name"), who.get("email"), who.get("kind"), who.get("keeper"), task["teacher"], task["lesson"], task["reason"],
                                                   task["given"][:10], task["due"], (task["done"] or "")[:10], "yes" if task["late"] else "")])
    return "\ufeff" + out.getvalue()


def safe(value):
    """A cell that starts like a formula is written as text, so a name cannot run in someone's spreadsheet."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in "=+-@\t\r" else text
