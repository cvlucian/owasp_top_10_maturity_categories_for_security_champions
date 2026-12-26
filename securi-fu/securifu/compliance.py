"""Evidence for auditors: who learned what, when, from which edition, and how to check it."""

import csv
import datetime
import io
import re

from .canon import b64u, digest, jcs
from .store import ZERO, now, stamp


def coverage(house, org):
    """For each rule on the map: how many people have learned every lesson that we suggest to everybody, by a training that they finished in the last year or by a certificate that counts today, and how many hold a certificate for all of them."""
    people = house.store.all("SELECT id FROM chairs WHERE org=? AND kind='person' AND left IS NULL", org)
    held = {}
    for row in house.store.all("SELECT c.chair, c.teacher FROM credentials c JOIN book b ON b.teacher=c.teacher AND b.edition=c.edition WHERE c.org=? AND c.revoked IS NULL AND c.until>? AND b.state<>'withdrawn'", org, stamp()):
        held.setdefault(row["chair"], set()).add(row["teacher"])
    trained, out = {}, []
    for row in house.store.all("SELECT DISTINCT chair, teacher FROM trainings WHERE org=? AND done>?", org, stamp(now() - datetime.timedelta(days=365))):
        trained.setdefault(row["chair"], set()).add(row["teacher"])
    for rule in house.company.crosswalk["rules"]:
        wanted, more = set(rule["teachers"]), rule["more"] and [name for name in rule["more"]["teachers"] if name in house.company.teachers]  # A teacher who has no seat yet asks nobody for anything.
        got = [held.get(p["id"], set()) & wanted for p in people]
        out.append({"rule": rule["id"], "name": rule["name"], "clause": rule["clause"], "lessons": sorted(wanted), "more": {**rule["more"], "teachers": more} if more else None, "staff": house.company.staff_fits(wanted), "people": len(people), "trained": sum(wanted <= trained.get(p["id"], set()) | held.get(p["id"], set()) for p in people),
                    "complete": sum(len(g) == len(wanted) for g in got), "begun": sum(0 < len(g) < len(wanted) for g in got)})
    return out


def _named(company, teacher):
    """What a lesson trains, in words that an auditor understands."""
    label = company.training(company.known(teacher))
    return {"type": label["kind"]["name"], "lesson": label["subject"]}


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
    doc = {
        "about": "Training and testing evidence from Securi Fu. It shows records. It is not a certificate of compliance.",
        "organisation": {"id": org, "name": row["name"]}, "from": since, "to": until, "made": stamp(),
        "learners": [{"chair": c["id"], "kind": c["kind"], "name": c["person_name"] or c["name"] or ("" if c["email"] else "Former member"), "email": c["email"],
                      "keeper": c["keeper_name"] or c["keeper_email"], "build": c["build_digest"], "since": c["created"], "left": c["left"]} for c in chairs],
        "assignments": [{"chair": t["chair"], "teacher": t["teacher"], **_named(house.company, t["teacher"]), "reason": t["reason"], "given": t["created"],
                         "due": t["due"], "needs": t["needs"], "done": t["done"], "late": t["late"]} for t in tasks],
        "trainings": [{"chair": t["chair"], "teacher": t["teacher"], **_named(house.company, t["teacher"]), "edition": t["edition"], "way": t["way"], "begun": t["created"], "done": t["done"]} for t in
                      house.store.all("SELECT * FROM trainings WHERE org=? AND done BETWEEN ? AND ? ORDER BY done", org, since, until)],
        "exams": [{"chair": e["chair"], "teacher": e["teacher"], **_named(house.company, e["teacher"]), "edition": e["edition"], "content": e["content"], "build": e["build"], "at": e["finished"],
                   "right": e["right_"], "of": 6, "passed": bool(e["passed"])} for e in exams],
        "credentials": [{"id": c["id"], "chair": c["chair"], "teacher": c["teacher"], "edition": c["edition"], "issued": c["issued"], "until": c["until"],
                         "state": house.standing(c)[0], "check": f"{house.site}/c/{c['id']}"} for c in held],
        "calls": [{k: v for k, v in line.items()} for line in house.trust(org)],
        "map": coverage(house, org), "map_note": house.company.crosswalk["note"],
        "ledger": {"lines": ledger, "whole": house.store.check_ledger() is None},
        "check": {"keys": f"{house.site}/.well-known/did.json", "editions": f"{house.site}/promptbook.json", "how": f"{house.site}/trust#evidence"},
    }
    return {"pack": doc, "digest": digest(doc), "signature": {"key": house.keys.badge_id, "alg": "Ed25519", "value": b64u(house.keys.badge.sign(jcs(doc)))}}


def sheet(evidence):
    """The same evidence as one table, for people who work in spreadsheets."""
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    names = {learner["chair"]: learner for learner in evidence["pack"]["learners"]}
    writer.writerow(["Name", "Email", "Person or agent", "Keeper", "Training type", "Lesson", "Teacher", "Reason", "Given", "Due", "Needs", "Done", "Late"])
    for task in evidence["pack"]["assignments"]:
        who = names.get(task["chair"], {})
        writer.writerow([safe(value) for value in (who.get("name"), who.get("email"), who.get("kind"), who.get("keeper"), task["type"], task["lesson"], task["teacher"], task["reason"],
                                                   task["given"][:10], task["due"], task["needs"], (task["done"] or "")[:10], "yes" if task["late"] else "")])
    return "\ufeff" + out.getvalue()


def safe(value):
    """A cell that starts like a formula is written as text, so a name cannot run in someone's spreadsheet. The same goes for what follows a sign where some spreadsheets split a line."""
    return re.sub(r"""(^|[;,|\t\r\n"'])(\s*)([=+\-@＝＋－＠])""", r"\1\2'\3", "" if value is None else str(value))


def sample(house):
    """A pack with invented people, so that an auditor can see what comes. It says so itself, and it names no certificates, because nobody has earned any."""
    day = lambda ago: stamp(now().replace(hour=9, minute=0, second=0, microsecond=0) - datetime.timedelta(days=ago))
    every = [doc for doc in house.company.teachers.values() if doc["row"] == house.company.house["rows"][0]["name"]]
    people = [("ch_sample_1", "person", "Robin Ash", 6), ("ch_sample_2", "person", "Dana Reed", 6), ("ch_sample_3", "person", "Sam Okoro", 4), ("ch_sample_4", "agent", "Invoice clerk", 3)]
    tasks, exams = [], []
    for chair, kind, _, done in people:
        for place, doc in enumerate(every):
            at = day(70 - 9 * place) if place < done else None
            tasks.append({"chair": chair, "teacher": doc["id"], **_named(house.company, doc["id"]), "reason": "Security basics for everyone", "given": day(90), "due": day(20)[:10], "needs": "exam", "done": at, "late": at is None})
            if at:
                exams.append({"chair": chair, "teacher": doc["id"], **_named(house.company, doc["id"]), "edition": doc["edition"]["number"], "content": digest(doc), "build": "sha256:" + "0" * 64 if kind == "agent" else None, "at": at, "right": 6 - place % 2, "of": 6, "passed": True})
    lines, last = [], ZERO
    for seq, exam in enumerate(sorted(exams, key=lambda item: item["at"]), 1):
        line = {"seq": seq, "at": exam["at"], "org": "org_sample", "actor": exam["chair"], "action": "exam.passed", "subject": f"pl_sample_{seq}", "data": {"teacher": exam["teacher"]}, "prev": last}
        last = digest(line)
        lines.append({**line, "hash": last})
    names = {doc["id"] for doc in every}
    doc = {"sample": True, "about": "A sample. The organisation, the people and their results are invented. It proves nothing about anybody.", "organisation": {"id": "org_sample", "name": "Halden Rail (invented)"},
           "from": day(365), "to": day(0), "made": day(0), "learners": [{"chair": chair, "kind": kind, "name": name, "email": None if kind == "agent" else f"{name.split()[0].lower()}@example.com", "keeper": "Robin Ash" if kind == "agent" else None,
                                                                           "build": "sha256:" + "0" * 64 if kind == "agent" else None, "since": day(95), "left": None} for chair, kind, name, _ in people],
           "assignments": tasks, "trainings": [], "exams": exams, "credentials": [], "calls": [],
           "map": [{"rule": rule["id"], "name": rule["name"], "clause": rule["clause"], "lessons": sorted(rule["teachers"]), "more": rule["more"], "staff": house.company.staff_fits(rule["teachers"]), "people": 3, "trained": 2, "complete": 2, "begun": 1} for rule in house.company.crosswalk["rules"] if set(rule["teachers"]) <= names],
           "map_note": house.company.crosswalk["note"], "ledger": {"lines": lines, "whole": True},
           "check": {"keys": f"{house.site}/.well-known/did.json", "editions": f"{house.site}/promptbook.json", "how": f"{house.site}/trust#evidence"}}
    return {"pack": doc, "digest": digest(doc), "signature": {"key": house.keys.badge_id, "alg": "Ed25519", "value": b64u(house.keys.badge.sign(jcs(doc)))}}
