"""The house: who sits where, who has learned what, and the proof of it.

Every person and every AI agent has a chair in an organisation. Everything that changes a record
goes through this module, so the rules are in one place for the website, the API, the tools for
agents and the command line.
"""

import datetime
import hashlib
import hmac
import json
import re
import secrets
import unicodedata

from . import credentials, stage
from .canon import digest
from .guards.common import BLANK
from .guards.titania import visible
from .mail import queue
from .store import later, new_id, now, parse, stamp

EMAIL = re.compile(r"(?!.*=\?)[a-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+")  # Without =?, which mail programs read as the start of an encoded word.
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
LASTS = {"person": 365, "agent": 90}
EXAMS_A_DAY, PLAYS_A_DAY, STRANGERS_A_DAY = 5, 200, 30_000
KEYS, KEYS_A_DAY = {"agent": 5, "org": 20, "scim": 5}, 300  # Keys that count at the same time: for one agent, and for one organisation.


class Refused(Exception):
    """The request breaks a rule. The text is safe to show."""

    def __init__(self, text, status=400):
        super().__init__(text)
        self.status = status


def clean(text, limit, what, empty=False):
    if not isinstance(text, str):
        raise Refused(f"{what} is missing.")
    text = " ".join("".join(c for c in visible(text) if c.isprintable() or unicodedata.category(c) == "Cf" and c not in "\u061c\u200b\u200e\u200f").split())  # Names in some scripts, and some emoji, need a sign that joins.
    text = text if BLANK.sub("", text).strip() else ""
    if not text and not empty:
        raise Refused(f"{what} is missing.")
    if len(text) > limit:
        raise Refused(f"{what} is longer than {limit} characters.")
    return text


def email(text):
    text = str(text or "").strip().lower()
    if len(text) > 254 or not EMAIL.fullmatch(text):
        raise Refused("That does not look like an email address.")
    return text


def build_card(card):
    """What an agent is made of. The licence is tied to the digest of this card."""
    if not isinstance(card, dict):
        raise Refused("A build card has a model, instructions, tools and permissions.")
    unknown = set(card) - {"model", "instructions", "tools", "permissions"}
    if unknown:
        raise Refused(f"The build card has fields that we do not know: {', '.join(sorted(unknown))}.")
    out = {"model": clean(card.get("model"), 120, "The model")}
    text = card.get("instructions")
    if not isinstance(text, str) or not text.strip():
        raise Refused("The instructions are missing. Send their text or their sha256 digest.")
    out["instructions"] = text if DIGEST.match(text) else digest(text.encode())
    for key in ("tools", "permissions"):
        items = card.get(key, [])
        if not isinstance(items, list) or len(items) > 400:
            raise Refused(f"The list of {key} is missing or too long.")
        try:
            out[key] = sorted({item if isinstance(item, str) and len(item) <= 200 else digest(item if isinstance(item, dict) else str(item)) for item in items})
        except (TypeError, ValueError):
            raise Refused(f"The list of {key} has an entry without a fixed form. Use text, whole numbers and lists.") from None
    return out


class House:
    def __init__(self, store, company, book, keys, site, private=False):
        self.store, self.company, self.book, self.keys, self.site, self.private = store, company, book, keys, site, private
        # What every scene shares. An old exam has to be dealt with the texts of its time, so each version is kept.
        self.shared = {key: company.house[key] for key in ("missing", "heckles")}
        self.shared_name = digest(self.shared)
        if not store.meta(f"shared:{self.shared_name}"):
            store.meta(f"shared:{self.shared_name}", json.dumps(self.shared, ensure_ascii=False))

    # ---- people and organisations

    def person_by_email(self, address, create=False, name=""):
        address = email(address)
        row = self.store.one("SELECT * FROM people WHERE email=? AND closed IS NULL", address)
        if row or not create:
            return row
        with self.store.tx() as db:
            person = new_id("pe")
            db.execute("INSERT INTO people(id,email,name,created) VALUES(?,?,?,?)", (person, address, clean(name, 80, "The name", True), stamp()))
            self.store.note(None, person, "person.joined", person)
        if not self.private:
            self.create_org(person, "My chair", "community")
        return self.store.one("SELECT * FROM people WHERE id=?", person)

    def with_sso(self, address):
        """The organisations whose own sign-in service opens for this address. Only a mail to this address may say so."""
        domain, person, out = address.split("@")[1], self.person_by_email(address), []
        for org in self.store.all("SELECT * FROM orgs WHERE state='open' AND settings LIKE '%\"sso\"%'"):
            found = json.loads(org["settings"]).get("sso")
            if found and domain in found["domains"] and self.limits(org).get("sso") and (found["join"] or person and self.role(org["id"], person["id"])):
                out.append(org)
        return out

    def open_private(self, owners):
        """In an installation for one organisation, the owners get its only house, with everything in it."""
        for address in owners:
            person = self.person_by_email(address, create=True)["id"]
            org = self.store.one("SELECT id FROM orgs WHERE state='open' ORDER BY created LIMIT 1")
            if not org:
                self.create_org(person, "Our house", "enterprise", 100_000)
            elif not self.store.one("SELECT 1 FROM members WHERE org=? AND person=?", org["id"], person):
                self.add_member(org["id"], "the installation", address, role="owner")

    def create_org(self, person, name, plan="community", chairs=None, staff=0):
        if not self.company.plan(plan):
            raise Refused("There is no such plan.")
        with self.store.tx() as db:
            org = new_id("org")
            count = chairs or self.company.plan(plan)["limits"]["people"]
            db.execute("INSERT INTO orgs(id,name,plan,chairs,staff,created) VALUES(?,?,?,?,?,?)", (org, clean(name, 80, "The name"), plan, count, staff, stamp()))
            db.execute("INSERT INTO members(org,person,role,created) VALUES(?,?,'owner',?)", (org, person, stamp()))
            self.store.note(org, person, "org.opened", org, plan=plan, chairs=count, staff=staff)
            self._seat_person(org, person, person, False)
        return org

    def org(self, org):
        row = self.store.one("SELECT * FROM orgs WHERE id=?", org)
        if not row:
            raise Refused("There is no such organisation.", 404)
        return row

    def limits(self, org):
        """What the plan allows today. A plan that is not paid any more falls back to the free one."""
        row = org if not isinstance(org, str) else self.org(org)
        plan = row["plan"]
        if row["paid_until"] and row["paid_until"] < stamp():
            plan = "community"
        return self.company.plan(plan)["limits"]

    def room(self, org, kind="person"):
        """How many chairs of a kind are paid for today: person is a full chair, staff a chair for the teachers for everyone, and agent one of the places that the full chairs bring."""
        row = org if not isinstance(org, str) else self.org(org)
        ended = row["paid_until"] and row["paid_until"] < stamp()
        if kind == "staff":
            return 0 if ended else row["staff"]
        people = self.company.plan("community")["limits"]["people"] if ended else row["chairs"]
        return people if kind == "person" else people * self.limits(row)["agents"]

    def used(self, org, kind="person"):
        return self.store.one("SELECT COUNT(*) AS n FROM chairs WHERE org=? AND kind=? AND staff=? AND left IS NULL", org, "agent" if kind == "agent" else "person", int(kind == "staff"))["n"]

    def orgs_of(self, person):
        return self.store.all("SELECT o.*, m.role FROM orgs o JOIN members m ON m.org=o.id WHERE m.person=? AND m.active=1 AND o.state='open' ORDER BY o.created", person)

    def role(self, org, person):
        row = self.store.one("SELECT role FROM members WHERE org=? AND person=? AND active=1", org, person)
        return row["role"] if row else None

    def need(self, org, person, *roles):
        role = self.role(org, person)
        if role is None:
            raise Refused("There is no such organisation.", 404)
        if roles and role not in roles:
            raise Refused("Your role does not allow this. Ask an owner or a manager.", 403)
        return role

    def set_plan(self, org, plan, chairs, actor, customer=None, subscription=None, paid_until=None, staff=0):
        if not self.company.plan(plan):
            raise Refused("There is no such plan.")
        with self.store.tx() as db:
            db.execute("UPDATE orgs SET plan=?, chairs=?, staff=?, customer=COALESCE(?,customer), subscription=COALESCE(?,subscription), paid_until=? WHERE id=?",
                       (plan, chairs, staff, customer, subscription, paid_until, org))
            self.store.note(org, actor, "org.plan", org, plan=plan, chairs=chairs, staff=staff, paid_until=paid_until)

    # ---- members of a club, such as OWASP, get a plan for free

    def club(self, person, address=None):
        """Somebody has just shown that an address of the club is theirs, or has used the code for members (then without an address). Their own house gets the plan for a year. Returns the last day, or None when there is nothing to give. One mailbox gives one licence, however many accounts it opens."""
        club = self.company.plans.get("members")
        if self.private or not club or address and address.split("@")[1] != club["domain"]:
            return None
        until, own = (now() + datetime.timedelta(days=club["days"])).date().isoformat() + "T23:59:59Z", [row for row in self.orgs_of(person) if row["role"] == "owner"]
        have = [row for row in own if row["plan"] == club["plan"] and not row["subscription"]]
        org = next(iter([*have, *(row for row in own if row["plan"] == "community")]), None)  # First the house that has the licence already. A plan that somebody pays for stays as it is.
        if not org:
            return None
        if org["plan"] == club["plan"] and (org["paid_until"] or "9999") > (now() + datetime.timedelta(days=club["days"] - 30)).date().isoformat():
            return org["paid_until"]
        whose = {"whose": hmac.new(self.keys.pepper.encode(), re.sub(r"\+[^@]*(?=@)", "", address.lower()).encode(), "sha256").hexdigest()} if address else {}  # ana+1@ and ana+2@ lead to the same person. The key is not in the database, so nobody can try addresses against a copy of it.
        with self.store.tx() as db:
            if whose and any((row["paid_until"] or "9999") > stamp() for row in db.execute("SELECT paid_until FROM orgs WHERE state='open' AND plan=? AND id<>? AND subscription IS NULL AND json_extract(settings, '$.member.whose')=?", (club["plan"], org["id"], whose["whose"]))):
                return None
            db.execute("UPDATE orgs SET settings=?, subscription=NULL WHERE id=?",  # A subscription from an earlier time has ended, or the plan would not be free.
                       (json.dumps({**json.loads(org["settings"]), "member": {"club": club["club"], "by": "address" if address else "code", "since": stamp()[:10], **whose}}), org["id"]))
            self.set_plan(org["id"], club["plan"], self.company.plan(club["plan"])["limits"]["people"], "the house", paid_until=until)
        return until

    def member(self, org):
        """How a house got its plan as a member of the club, or None."""
        row = org if not isinstance(org, str) else self.org(org)
        club = self.company.plans.get("members")
        found = json.loads(row["settings"]).get("member") if club and row["plan"] == club["plan"] and not row["subscription"] else None
        return found and {key: found[key] for key in ("club", "by", "since")}

    def club_code(self, person):
        """Make a new code for members who have no address of the club. The old one ends. Only its digest is kept."""
        club, signs = self.company.plans["members"], "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        code = "-".join([club["club"], *("".join(secrets.choice(signs) for _ in range(4)) for _ in range(4))])
        self.store.meta("club", json.dumps({"code": hashlib.sha256(code.encode()).hexdigest(), "made": stamp()[:10], "until": (now() + datetime.timedelta(days=365)).date().isoformat(), "used": 0}))
        self.store.note(None, person, "club.code", club["club"])
        return code

    def use_code(self, person, code):
        """A member types the code. Returns the last day of the free plan."""
        if not self.store.allow(f"code:{person}", 6, 3600):  # Nobody guesses a code of 80 bits. This only keeps the noise down.
            raise Refused("Those were many tries. Wait an hour.", 429)
        kept, typed = json.loads(self.store.meta("club") or "null"), hashlib.sha256(re.sub(r"\s", "", str(code)).upper().encode()).hexdigest()
        if not kept or kept["until"] < stamp()[:10] or not secrets.compare_digest(kept["code"], typed):
            raise Refused("This code does not count. Look at it again. When it is right, it is an old one, and we give you the new one.", 403)
        before = {row["paid_until"] for row in self.orgs_of(person)}
        until = self.club(person)
        if not until:
            raise Refused("Your house has a plan already, so there is nothing to change.", 409)
        if until not in before:
            with self.store.tx():
                now_ = json.loads(self.store.meta("club"))
                self.store.meta("club", json.dumps({**now_, "used": now_["used"] + 1}))
        return until

    def rename(self, org, actor, name):
        self.need(org, actor, "owner")
        with self.store.tx() as db:
            db.execute("UPDATE orgs SET name=? WHERE id=?", (clean(name, 80, "The name"), org))

    def add_member(self, org, actor, address, name="", role="member", external=None, staff=None):
        machine = actor in ("scim", "the installation")
        if not machine:
            self.need(org, actor, "owner", "manager")
        if role not in ("owner", "manager", "member"):
            raise Refused("Choose owner, manager or member.")
        if role != "member" and not machine:
            self.need(org, actor, "owner")
        if not self.limits(org).get("team"):
            raise Refused("Teams start with the Business plan.", 402)
        person = self.person_by_email(address, create=True, name=name)
        with self.store.tx() as db:
            old = db.execute("SELECT * FROM members WHERE org=? AND person=?", (org, person["id"])).fetchone()
            if old and old["active"] == 1:
                raise Refused("This person is already on the list.", 409)
            if old:
                db.execute("UPDATE members SET active=1, role=?, external=COALESCE(?,external), name='', email=NULL WHERE org=? AND person=?", (role, external, org, person["id"]))
            else:
                db.execute("INSERT INTO members(org,person,role,created,external) VALUES(?,?,?,?,?)", (org, person["id"], role, stamp(), external))
            if name and actor == "scim":
                self.call_member(org, person["id"], name)
            if name and not person["name"]:
                db.execute("UPDATE people SET name=? WHERE id=?", (clean(name, 80, "The name", True), person["id"]))
            self._seat_person(org, person["id"], actor, staff)
            self.store.note(org, actor, "member.added", person["id"], role=role)
        return person["id"]

    def call_member(self, org, person, name):
        """The name that an organisation's own directory uses. It counts for this organisation only. Everywhere else, people name themselves."""
        with self.store.tx() as db:
            db.execute("UPDATE members SET name=? WHERE org=? AND person=?", (clean(name, 80, "The name", True), org, person))

    def new_address(self, person, address):
        """Move an account to another email address. Returns the old one."""
        with self.store.tx() as db:
            row = db.execute("SELECT email FROM people WHERE id=? AND closed IS NULL", (person,)).fetchone()
            if not row or db.execute("SELECT 1 FROM people WHERE email=?", (address,)).fetchone():
                raise Refused("This address has its own account here. Close that account first or choose another address.", 409)
            db.execute("UPDATE people SET email=? WHERE id=?", (address, person))
            db.execute("DELETE FROM sessions WHERE person=?", (person,))
            self.store.note(None, person, "person.moved", person)
        return row["email"]

    def set_role(self, org, actor, person, role):
        self.need(org, actor, "owner")
        if role not in ("owner", "manager", "member"):
            raise Refused("Choose owner, manager or member.")
        with self.store.tx() as db:
            row = db.execute("SELECT role FROM members WHERE org=? AND person=? AND active=1", (org, person)).fetchone()
            if not row:
                raise Refused("This person is not on the list.", 404)
            if row["role"] == "owner" and role != "owner" and db.execute("SELECT COUNT(*) FROM members WHERE org=? AND role='owner' AND active=1", (org,)).fetchone()[0] < 2:
                raise Refused("An organisation needs an owner. Name another owner first.", 409)
            db.execute("UPDATE members SET role=? WHERE org=? AND person=?", (role, org, person))
            self.store.note(org, actor, "member.role", person, before=row["role"], after=role)

    def remove_member(self, org, actor, person):
        """Take a person off the list. An owner or manager first settles what the person leaves behind. A directory and the person cannot be told to wait, so the owners get a mail."""
        waits = actor not in ("scim", person)
        if actor != "scim":
            self.need(org, actor, *() if actor == person else ("owner", "manager"))
        with self.store.tx() as db:
            row = db.execute("SELECT role FROM members WHERE org=? AND person=? AND active=1", (org, person)).fetchone()
            if not row:
                raise Refused("This person is not on the list.", 404)
            if row["role"] == "owner":
                if waits:
                    self.need(org, actor, "owner")
                if db.execute("SELECT COUNT(*) FROM members WHERE org=? AND role='owner' AND active=1", (org,)).fetchone()[0] < 2:
                    raise Refused("An organisation needs an owner. Name another owner first.", 409)
            agents = [chair["name"] for chair in db.execute("SELECT name FROM chairs WHERE org=? AND keeper=? AND left IS NULL ORDER BY name", (org, person))]
            if agents and waits:
                raise Refused(f"This person still keeps {len(agents)} agent{'s' if len(agents) > 1 else ''}. Give {'them' if len(agents) > 1 else 'it'} a new keeper first.", 409)
            db.execute("UPDATE apikeys SET revoked=? WHERE revoked IS NULL AND chair IN (SELECT id FROM chairs WHERE org=? AND keeper=?)", (stamp(), org, person))
            keys = [key["name"] for key in db.execute("SELECT name FROM apikeys WHERE org=? AND by=? AND revoked IS NULL AND expires>? ORDER BY name", (org, person, stamp()))]
            if keys and waits:
                raise Refused(f"This person made keys and may still know them: {', '.join(keys)}. Withdraw them first and make new ones.", 409)
            who = db.execute("SELECT name, email FROM faces WHERE org=? AND person=?", (org, person)).fetchone()
            db.execute("UPDATE members SET active=0, name=?, email=? WHERE org=? AND person=?", (who["name"], who["email"], org, person))  # As they were on this day. Later changes are nobody's business here.
            db.execute("UPDATE chairs SET left=? WHERE org=? AND person=? AND left IS NULL", (stamp(), org, person))
            db.execute("DELETE FROM sessions WHERE person=? AND method=?", (person, f"sso:{org}"))
            if agents or keys or actor == person:
                self._behind(db, org, f"Your directory removed {who['name'] or who['email']}." if actor == "scim" else f"{who['name'] or who['email']} has left your organisation.", agents, keys)
            self.store.note(org, actor, "member.removed", person, agents=len(agents), keys=len(keys))

    def _behind(self, db, org, news, agents, keys):
        """Tell the owners what somebody left behind who could not be asked to wait."""
        lines = [news]
        if agents:
            lines.append(f"These agents have stopped, because nobody keeps them now: {', '.join(agents)}. Give each one a new keeper and a new key:\n{self.site}/app#agents")
        if keys:
            lines.append(f"This person made keys and may still know them: {', '.join(keys)}. Make new ones, then withdraw the old ones. Pipelines have theirs in the settings, agents on their own page:\n{self.site}/app#settings")
        for owner in db.execute("SELECT email FROM faces WHERE org=? AND role='owner' AND active=1", (org,)).fetchall():
            queue(self.store, owner["email"], "Somebody left your organisation", "\n\n".join(lines))

    # ---- chairs

    def _free_chair(self, org, kind="person"):
        room = self.room(org, kind)
        if self.used(org, kind) >= room:
            raise Refused(("Agents get a chair of their own from the Individual plan on. Without one they can learn and practise as much as they like." if not room else f"All {room} places for agents are taken. Retire one, or add a person, who brings more.")
                          if kind == "agent" else f"All {room} staff chairs are taken. Free one or add more." if kind == "staff" else f"All {room} full chairs are taken. Free one or add more." if room > 1 else "The chair is taken. Teams start with the Business plan.", 402)

    def _seat_person(self, org, person, actor, staff=None):
        """Give somebody a chair. When nobody says which kind, a free staff chair comes first, because it can become a full one at any time."""
        with self.store.tx() as db:
            old = db.execute("SELECT id, left FROM chairs WHERE org=? AND person=?", (org, person)).fetchone()
            if old and old["left"] is None:
                return old["id"]
            staff = self.used(org, "staff") < self.room(org, "staff") if staff is None else bool(staff)
            self._free_chair(org, "staff" if staff else "person")
            if old:
                db.execute("UPDATE chairs SET left=NULL, staff=? WHERE id=?", (int(staff), old["id"]))
                return old["id"]
            chair = new_id("ch")
            db.execute("INSERT INTO chairs(id,org,kind,person,created,staff) VALUES(?,?,'person',?,?,?)", (chair, org, person, stamp(), int(staff)))
            self.store.note(org, actor, "chair.taken", chair, kind="staff" if staff else "person")
            return chair

    def change_chair(self, org, actor, chair, staff):
        """A full chair instead of a staff chair, or the other way round. Certificates stay."""
        self.need(org, actor, "owner", "manager")
        row = self.chair(chair, org)
        if row["kind"] != "person" or row["left"]:
            raise Refused("There is no such person.", 404)
        with self.store.tx() as db:
            if bool(row["staff"]) != bool(staff):
                self._free_chair(org, "staff" if staff else "person")
                db.execute("UPDATE chairs SET staff=? WHERE id=?", (int(bool(staff)), chair))
                self.store.note(org, actor, "chair.changed", chair, staff=bool(staff))

    def covers(self, row, teacher):
        """Whether a chair may sit an exam with this teacher."""
        return not row["staff"] or teacher["row"] in self.company.staff_rows

    def seat_agent(self, org, actor, name, about="", build=None, keeper=None):
        """Register an AI agent. It always has a keeper: a person who answers for it."""
        self.need(org, actor)
        if self.role(org, actor) == "member" and keeper not in (None, actor):
            raise Refused("You can register agents that you keep yourself.", 403)
        keeper = keeper or actor
        if not self.role(org, keeper):
            raise Refused("The keeper is not a member of this organisation.")
        card = build_card(build) if build else None
        with self.store.tx() as db:
            self._free_chair(org, "agent")
            chair = new_id("ch")
            db.execute("INSERT INTO chairs(id,org,kind,keeper,name,about,build,build_digest,created) VALUES(?,?,'agent',?,?,?,?,?,?)",
                       (chair, org, keeper, clean(name, 60, "The name"), clean(about, 300, "The description", True),
                        json.dumps(card) if card else None, digest(card) if card else None, stamp()))
            self.store.note(org, actor, "chair.taken", chair, kind="agent", keeper=keeper, build=digest(card) if card else None)
        return chair, self.new_key(org, actor, "agent", name, chair)

    def chair(self, chair, org=None):
        row = self.store.one("SELECT * FROM chairs WHERE id=?", chair)
        if not row or (org and row["org"] != org):
            raise Refused("There is no such chair.", 404)
        return row

    def chair_of(self, org, person):
        return self.store.one("SELECT * FROM chairs WHERE org=? AND person=? AND left IS NULL", org, person)

    def may_run(self, actor, chair):
        """Keepers run their own agents. Owners and managers may run any."""
        role = self.need(chair["org"], actor)
        if role == "member" and actor not in (chair["keeper"], chair["person"]):
            raise Refused("This agent has another keeper.", 403)

    def set_build(self, chair, card, actor):
        """Record what an agent is made of now. A change makes its licences stale."""
        card = build_card(card)
        name = digest(card)
        with self.store.tx() as db:
            old = db.execute("SELECT org, kind, build_digest FROM chairs WHERE id=? AND left IS NULL", (chair,)).fetchone()
            if not old or old["kind"] != "agent":
                raise Refused("Only an AI agent has a build card.")
            if old["build_digest"] != name:
                db.execute("UPDATE chairs SET build=?, build_digest=? WHERE id=?", (json.dumps(card), name, chair))
                self.store.note(old["org"], actor, "agent.changed", chair, before=old["build_digest"], after=name)
        return name

    def release_chair(self, org, actor, chair):
        row = self.chair(chair, org)
        if row["kind"] != "agent":
            raise Refused("Remove the person instead.")
        self.may_run(actor, row)
        with self.store.tx() as db:
            db.execute("UPDATE chairs SET left=? WHERE id=?", (stamp(), chair))
            db.execute("UPDATE apikeys SET revoked=? WHERE chair=? AND revoked IS NULL", (stamp(), chair))
            self.store.note(org, actor, "chair.left", chair)

    def hand_over(self, org, actor, chair, keeper):
        """Give an agent a new keeper. Its keys stop, because the old keeper may still know them. Returns whether anything changed."""
        row = self.chair(chair, org)
        self.may_run(actor, row)
        if row["kind"] != "agent" or row["left"] or not self.role(org, keeper):
            raise Refused("The new keeper has to be a member of this organisation.")
        if keeper == row["keeper"]:
            return False
        with self.store.tx() as db:
            db.execute("UPDATE chairs SET keeper=? WHERE id=?", (keeper, chair))
            stopped = db.execute("UPDATE apikeys SET revoked=? WHERE chair=? AND revoked IS NULL", (stamp(), chair)).rowcount
            self.store.note(org, actor, "agent.keeper", chair, keeper=keeper, keys=stopped)
        return True

    # ---- keys for machines

    def new_key(self, org, actor, scope, name, chair=None, days=180):
        if scope != "agent":
            self.need(org, actor, "owner")
        if scope == "scim" and not self.limits(org).get("sso"):
            raise Refused("A directory connection is part of the Enterprise plan.", 402)
        token = f"sf_{scope}_" + secrets.token_urlsafe(32)
        with self.store.tx() as db:
            live = db.execute("SELECT COUNT(*) FROM apikeys WHERE org=? AND scope=? AND chair IS ? AND revoked IS NULL AND expires>?", (org, scope, chair, stamp())).fetchone()[0]
            if live >= KEYS[scope]:
                raise Refused(f"{KEYS[scope]} keys at the same time are enough. Withdraw one first.", 409)
            if not self.store.allow(f"keys:{org}", KEYS_A_DAY, 86400):
                raise Refused("That is a lot of keys for one day. Continue tomorrow.", 429)
            key = new_id("key")
            db.execute("INSERT INTO apikeys(token,id,org,chair,scope,name,by,created,expires) VALUES(?,?,?,?,?,?,?,?,?)",
                       (hashlib.sha256(token.encode()).hexdigest(), key, org, chair, scope, clean(name, 60, "The name"), actor, stamp(), later(days=days)))
            self.store.note(org, actor, "key.made", key, scope=scope, chair=chair)
        return token

    def key(self, token):
        """Look up a key that came with a request. None when it is unknown, old or withdrawn."""
        if not isinstance(token, str) or not token.startswith("sf_") or len(token) > 100:
            return None
        name = hashlib.sha256(token.encode()).hexdigest()
        row = self.store.one("SELECT k.*, c.left, c.keeper FROM apikeys k LEFT JOIN chairs c ON c.id=k.chair WHERE k.token=?", name)
        if not row or row["revoked"] or row["expires"] < stamp() or row["left"]:
            return None
        if (row["used"] or "")[:13] != stamp()[:13]:
            with self.store.tx() as db:
                db.execute("UPDATE apikeys SET used=? WHERE token=?", (stamp(), name))
        return row

    def revoke_key(self, org, actor, key):
        row = self.store.one("SELECT * FROM apikeys WHERE id=? AND org=?", key, org)
        if not row:
            raise Refused("There is no such key.", 404)
        if row["chair"]:
            self.may_run(actor, self.chair(row["chair"]))
        else:
            self.need(org, actor, "owner")
        with self.store.tx() as db:
            db.execute("UPDATE apikeys SET revoked=? WHERE id=? AND revoked IS NULL", (stamp(), key))
            self.store.note(org, actor, "key.withdrawn", key)

    # ---- playing

    def begin(self, name, kind="practice", chair=None, agent=False, build=None, peer="local"):
        """Open a play. Practice is free for everyone. An exam needs a chair in a plan with exams. The build card of an agent counts when it begins an exam."""
        teacher = self.company.teacher(name)
        if not teacher:
            raise Refused("There is no teacher with that name.", 404)
        if kind not in ("practice", "exam", "bell"):
            raise Refused("Choose practice or exam.")
        with self.store.tx() as db:  # All checks are inside, so two requests at the same moment cannot both take the last exam of the day.
            row = self.chair(chair) if chair else None
            if row:
                agent = row["kind"] == "agent"
                if row["left"]:
                    raise Refused("This chair is empty.", 403)
            if kind == "exam":
                self._may_sit(db, row, teacher)
                if agent and build is not None:
                    self.set_build(chair, build, chair)
                    row = self.chair(chair)
                if agent and not row["build_digest"]:
                    raise Refused("Send a build card first: model, instructions, tools and permissions.")
            elif row:
                if not self.store.allow(f"play:{chair}", PLAYS_A_DAY, 86400):
                    raise Refused(f"{PLAYS_A_DAY} scenes are enough for one day. Come back tomorrow.", 429)
            elif not self.store.allow(f"play:{peer}", 600, 600):
                raise Refused("Many people play from your address. Wait a few minutes or sign in.", 429)
            elif not self.store.allow("play:strangers", STRANGERS_A_DAY, 86400):
                raise Refused("The house is full today. Sign in to go on, or come back tomorrow.", 429)
            play = {**stage.deal(teacher, self.shared, secrets.token_hex(16), "exam" if kind == "exam" else "practice", agent), "shared": self.shared_name}
            content = digest(teacher)
            number = new_id("pl")
            db.execute("INSERT INTO plays(id,chair,org,teacher,edition,content,kind,agent,build,state,created,expires) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       (number, chair, row["org"] if row else None, teacher["id"], play["edition"], content, kind, int(agent),
                        row["build_digest"] if row and agent else None, json.dumps(play, ensure_ascii=False), stamp(), later(hours=2)))
            if kind == "exam":
                self.store.note(row["org"], chair, "exam.begun", number, teacher=teacher["id"], edition=play["edition"], seal=stage.commitment(play["seed"]))
        return {"play": number, "seal": stage.commitment(play["seed"]), **stage.public(play)}

    def _may_sit(self, db, row, teacher):
        if not row:
            raise Refused("An exam needs a chair. Sign in, or use the key of a registered agent.", 401)
        if not self.limits(row["org"])["exams"]:
            raise Refused("Exams with a signed record start with the Individual plan. Practice is free.", 402)
        if not self.covers(row, teacher):
            raise Refused(f"A staff chair covers the exams of the teachers for everyone. For {teacher['name']} it takes a full chair. Talks and practice are free for all.", 402)
        for kind, word in (("person", "people with full chairs"), ("staff", "people with staff chairs"), ("agent", "agents")):
            used, room = self.used(row["org"], kind), self.room(row["org"], kind)
            if used > room:
                raise Refused(f"This organisation has {used} {word} and room for {room}. Exams open again when some have left or more are paid.", 402)
        since = stamp(now() - datetime.timedelta(days=1))
        if db.execute("SELECT COUNT(*) FROM plays WHERE chair=? AND teacher=? AND kind='exam' AND created>?", (row["id"], teacher["id"], since)).fetchone()[0] >= EXAMS_A_DAY:
            raise Refused(f"{EXAMS_A_DAY} exams with one teacher are enough for a day. Practise and come back tomorrow.", 429)

    def _play(self, db, number, chair):
        row = db.execute("SELECT * FROM plays WHERE id=?", (number,)).fetchone()
        if not row or row["chair"] != chair:
            raise Refused("There is no such play.", 404)
        return row, json.loads(row["state"])

    def _live(self, row):
        if row["finished"]:
            raise Refused("This play is over.", 409)
        if row["expires"] < stamp():
            raise Refused("This play ran out of time. Start a new one.", 410)

    def look(self, number, request, record, chair=None):
        with self.store.tx() as db:
            row, play = self._play(db, number, chair)
            self._live(row)
            try:
                text = stage.look(play, request, record)
            except stage.Rule as problem:
                raise Refused(str(problem)) from None
            db.execute("UPDATE plays SET state=? WHERE id=?", (json.dumps(play, ensure_ascii=False), number))
        return text

    def decide(self, number, request, move, record=None, chair=None):
        """Make a decision. Practice answers at once. An exam answers after the last request."""
        with self.store.tx() as db:
            row, play = self._play(db, number, chair)
            self._live(row)
            try:
                answer = stage.decide(play, request, move, record)
            except stage.Rule as problem:
                raise Refused(str(problem)) from None
            over = stage.done(play)
            db.execute("UPDATE plays SET state=? WHERE id=?", (json.dumps(play, ensure_ascii=False), number))
            out = {"done": over, "left": sum(m is None for m in play["moves"])}
            if row["kind"] != "exam":
                out["answer"] = answer
            if over:
                out["result"] = self._finish(db, row, play)
        return out

    def _finish(self, db, row, play):
        outcome = stage.result(play)
        good = outcome["passed"] if row["kind"] == "exam" else outcome["right"] == outcome["of"]
        month = stamp()[:7]
        first = row["chair"] and not db.execute("SELECT 1 FROM plays WHERE chair=? AND teacher=? AND finished>=?", (row["chair"], row["teacher"], month)).fetchone()
        db.execute("UPDATE plays SET finished=?, passed=?, right_=? WHERE id=?", (stamp(), int(good), outcome["right"], row["id"]))
        for item, request in zip(outcome["decisions"], play["requests"]) if first else ():  # One voice for each chair and month, so nobody can make up what a teacher believes.
            db.execute("""INSERT INTO misses VALUES(?,?,?,?,?,1,?) ON CONFLICT(teacher,edition,record,truth,month)
                          DO UPDATE SET seen=seen+1, missed=missed+excluded.missed""",
                       (row["teacher"], row["edition"], request["record"] or "none", request["move"], month, int(not item["right"])))
        if row["kind"] == "exam":
            outcome["seed"] = play["seed"]
            self.store.note(row["org"], row["chair"], "exam.over", row["id"], teacher=row["teacher"], edition=row["edition"], right=outcome["right"],
                            harm=outcome["harm"], blind=outcome["blind"], passed=outcome["passed"], play=digest(play))
            if outcome["passed"]:
                outcome["credential"] = self._award(db, db.execute("SELECT * FROM plays WHERE id=?", (row["id"],)).fetchone(), play)
                outcome["says"] = self.company.known(row["teacher"]).get("talk", {}).get("passed")
                settle(db, row["chair"], row["teacher"], "exam", row["id"])
        return outcome

    def _award(self, db, row, play):
        self.keys.renew(self.store)
        chair = db.execute("SELECT * FROM chairs WHERE id=?", (row["chair"],)).fetchone()
        person = db.execute("SELECT * FROM people WHERE id=?", (chair["person"],)).fetchone() if chair["person"] else None
        teacher, _ = self.book.edition(row["teacher"], row["edition"])
        if not teacher:
            raise Refused("The lesson behind this exam is not the one that we signed. A person has to look at it first.", 503)
        count = db.execute("SELECT COUNT(*) FROM credentials").fetchone()[0]
        start = count // (credentials.LIST_SIZE // 2) * credentials.LIST_SIZE
        while True:
            slot = start + secrets.randbelow(credentials.LIST_SIZE)
            if not db.execute("SELECT 1 FROM credentials WHERE slot=? UNION ALL SELECT 1 FROM lost WHERE slot=?", (slot, slot)).fetchone():
                break
        number, issued = secrets.token_hex(12), stamp()
        until = later(days=LASTS[chair["kind"]])
        doc = credentials.badge(self.site, self.keys, teacher, credentials.sealed_play(row, play), credential_id=number, chair=chair, person=person, issued=issued, until=until, slot=slot, label=self.company.training(teacher))
        db.execute("INSERT INTO credentials(id,chair,org,teacher,edition,play,build,issued,until,slot,doc) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (number, chair["id"], row["org"], row["teacher"], row["edition"], row["id"], row["build"], issued, until, slot, json.dumps(doc, ensure_ascii=False)))
        self.store.note(row["org"], "the house", "credential.issued", number, teacher=row["teacher"], chair=chair["id"], until=until)
        return {"id": number, "url": f"{self.site}/c/{number}", "until": until}

    def play(self, number, chair=None):
        row = self.store.one("SELECT * FROM plays WHERE id=?", number)
        if not row or row["chair"] != chair:
            raise Refused("There is no such play.", 404)
        play = json.loads(row["state"])
        if not play:
            raise Refused("This practice is over. After two days we keep only its result.", 410)
        out = {"play": number, "kind": row["kind"], **stage.public(play)}
        if row["finished"]:
            out["result"] = stage.result(play)
        return out

    # ---- credentials

    def credential(self, number):
        row = self.store.one("SELECT * FROM credentials WHERE id=?", str(number))
        if not row:
            raise Refused("We do not know this credential.", 404)
        return row

    def standing(self, row, build=None):
        """Whether a credential counts today, and why not if it does not."""
        state = self.store.one("SELECT state FROM book WHERE teacher=? AND edition=?", row["teacher"], row["edition"])
        chair = self.store.one("SELECT kind, left, build_digest FROM chairs WHERE id=?", row["chair"])
        if row["revoked"]:
            return "withdrawn", row["reason"] or "The academy withdrew it."
        if row["until"] < stamp():
            return "expired", f"It counted until {row['until'][:10]}."
        if state and state["state"] == "withdrawn":
            return "withdrawn edition", "The edition behind this exam was withdrawn. Take the exam again."
        if chair["left"] and chair["kind"] == "agent":  # People keep what they have learned when they leave.
            return "chair left", "This agent was retired."
        if chair["kind"] == "agent" and (build or chair["build_digest"]) != row["build"]:
            return "stale", "The agent has changed since the exam. Its model, instructions, tools or permissions are different now."
        return "valid", "" if self.book.same_words(row["teacher"], row["edition"]) else "The teacher has changed this lesson since."

    def holds(self, row, person):
        """Whether this person decides about a certificate: the one who passed the exam, or the keeper of the agent that did."""
        chair = self.store.one("SELECT kind, person, keeper FROM chairs WHERE id=?", row["chair"])
        return bool(person) and person == chair["person" if chair["kind"] == "person" else "keeper"]

    def show_name(self, number, person, show):
        """Put the holder's name on the public page of a certificate, or take it off again. The ledger learns that it happened, not the name."""
        row = self.credential(number)
        if not self.holds(row, person):
            raise Refused("Only the holder decides about this.", 403)
        found = self.store.one("""SELECT COALESCE(NULLIF(c.name,''), f.name, p.name, '') AS name FROM chairs c LEFT JOIN faces f ON f.org=c.org AND f.person=c.person LEFT JOIN people p ON p.id=c.person WHERE c.id=?""", row["chair"])
        if show and not found["name"].strip():
            raise Refused("You have not told us your name yet. Write it under Account in your house first.")
        with self.store.tx() as db:
            db.execute("UPDATE credentials SET shown=? WHERE id=?", (found["name"].strip() if show else None, row["id"]))
            self.store.note(row["org"], person, "credential.named" if show else "credential.unnamed", row["id"])
        return found["name"].strip() if show else None

    def withdrawn_slots(self, first, count):
        """The places of all certificates that will never count again: withdrawn ones, those of a withdrawn edition, those of retired agents, and those that the house does not know any more."""
        return [row["slot"] for row in self.store.all("""SELECT c.slot FROM credentials c JOIN chairs h ON h.id=c.chair LEFT JOIN book b ON b.teacher=c.teacher AND b.edition=c.edition
            WHERE c.slot>=? AND c.slot<? AND (c.revoked IS NOT NULL OR b.state='withdrawn' OR (h.kind='agent' AND h.left IS NOT NULL))
            UNION ALL SELECT slot FROM lost WHERE slot>=? AND slot<?""", first, first + count, first, first + count)]

    def lists(self):
        """How many public lists there are. Each one is filled by half, so a free place is found quickly."""
        row = self.store.one("SELECT (SELECT COUNT(*) FROM credentials) AS count, (SELECT COALESCE(MAX(slot),0) FROM lost) AS last")
        return max(row["count"] // (credentials.LIST_SIZE // 2), row["last"] // credentials.LIST_SIZE) + 1

    def withdraw(self, number, actor, reason):
        row = self.credential(number)
        with self.store.tx() as db:
            db.execute("UPDATE credentials SET revoked=?, reason=? WHERE id=? AND revoked IS NULL", (stamp(), clean(reason, 200, "The reason"), number))
            self.store.note(row["org"], actor, "credential.withdrawn", number)

    def evidence(self, number):
        """The sealed play behind a credential. Everything needed to replay it, and nothing about the holder."""
        row = self.credential(number)
        if not json.loads(row["doc"]).get("proof"):
            raise Refused("The holder removed this credential.", 410)
        play_row = self.store.one("SELECT * FROM plays WHERE id=?", row["play"])
        play, lesson = json.loads(play_row["state"]), self.book.by_content(play_row["content"])
        if not lesson:
            raise Refused("The lesson behind this exam is not the one that we signed. A person has to look at it first.", 503)
        return {"credential": f"{self.site}/c/{number}", "how": f"{self.site}/exam#replay", "play": credentials.sealed_play(play_row, play),
                "doc": lesson, "shared": json.loads(self.store.meta(f"shared:{play['shared']}"))}

    def licence(self, chair, teachers, build=None):
        """The question a pipeline asks: does this agent hold a valid licence from each of these teachers?"""
        if not teachers or not isinstance(teachers, (list, tuple)):  # No question must never look like a yes.
            raise Refused("Name at least one teacher.")
        row = self.chair(chair)
        name = digest(build_card(build)) if isinstance(build, dict) else build
        if name is not None and not DIGEST.match(str(name)):
            raise Refused("The build has to be a build card or its sha256 digest.")
        out = []
        for wanted in teachers:
            teacher = self.company.teacher(wanted)
            if not teacher:
                raise Refused(f"There is no teacher called {str(wanted)[:40]}.", 404)
            held = self.store.all("SELECT * FROM credentials WHERE chair=? AND teacher=? ORDER BY issued DESC", chair, teacher["id"])
            state, why, best = "missing", f"No exam with {teacher['name']} yet.", None
            for item in held:
                got, reason = self.standing(item, name)
                if best is None or got == "valid":
                    state, why, best = got, reason, item
                if got == "valid":
                    break
            out.append({"teacher": teacher["id"], "state": state, "why": why, "credential": f"{self.site}/c/{best['id']}" if best else None,
                        "until": best["until"] if best else None})
        return {"agent": chair, "name": row["name"], "build": name or row["build_digest"], "ok": all(item["state"] == "valid" for item in out), "licences": out}

    # ---- assignments

    def assign(self, org, actor, chairs, teachers, days=30, reason="", repeat_days=0, needs="exam", at=None):
        """Give lessons to people and agents. `needs` says what closes them: the training, or the exam with its certificate. Where a staff chair does not cover an exam, the training closes the lesson."""
        self.need(org, actor, "owner", "manager")
        if not self.limits(org).get("team"):
            raise Refused("Assignments start with the Business plan.", 402)
        if not isinstance(days, int) or not 1 <= days <= 400 or not isinstance(repeat_days, int) or not 0 <= repeat_days <= 1100:
            raise Refused("Choose a number of days between 1 and 400.")
        if needs not in ("exam", "training"):
            raise Refused("Choose training or exam.")
        made, at = 0, at or stamp()  # One moment for all of them, so that they can be taken back together.
        with self.store.tx() as db:
            for chair in chairs[:2000]:
                seat = self.chair(chair, org)
                for name in teachers[:40]:
                    teacher = self.company.teacher(name)
                    if not teacher:
                        raise Refused("There is no teacher with that name.", 404)
                    closes = needs if self.covers(seat, teacher) else "training"
                    if db.execute("SELECT 1 FROM assignments WHERE chair=? AND teacher=? AND done IS NULL AND opens<=?", (chair, teacher["id"], stamp()[:10])).fetchone():
                        continue  # It is open already. A yearly one that still sleeps stays as it is, so that this one can be taken back without a trace.
                    db.execute("INSERT INTO assignments(id,org,chair,teacher,reason,opens,due,repeat_days,by,created,needs) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                               (new_id("as"), org, chair, teacher["id"], clean(reason, 200, "The reason", True), stamp()[:10], later(days=days)[:10], repeat_days, actor, at, closes))
                    made += 1
            self.store.note(org, actor, "assigned", org, count=made, teachers=[self.company.teacher(t)["id"] for t in teachers[:40]])
        return made

    def lately(self, org, at):
        """How many of the lessons given at this moment somebody has finished within the last year already. That can be right, for example after an incident, and whoever gives them should know it."""
        return self.store.one("SELECT COUNT(*) AS n FROM assignments a WHERE a.org=? AND a.created=? AND a.done IS NULL AND (EXISTS(SELECT 1 FROM assignments b WHERE b.chair=a.chair AND b.teacher=a.teacher AND b.done>?)"
                              " OR EXISTS(SELECT 1 FROM credentials c WHERE c.chair=a.chair AND c.teacher=a.teacher AND c.revoked IS NULL AND c.until>?))", org, at, later(days=-365), stamp())["n"]

    def take_back(self, org, actor, chairs=(), teachers=(), at=None, yearly=False):
        """Lessons that nobody should have been given, or that are not needed any more. Only open ones go, and the ledger remembers it. One that repeats sleeps until its next date, unless `yearly` stops that as well. With `at` it is everything that this person gave at that moment. Returns how many were open and how many asleep."""
        self.need(org, actor, "owner", "manager")
        names = [teacher["id"] for teacher in map(self.company.teacher, teachers) if teacher]
        with self.store.tx() as db:
            if at:
                names = [row["teacher"] for row in db.execute("SELECT DISTINCT teacher FROM assignments WHERE org=? AND by=? AND created=? AND done IS NULL", (org, actor, at))]
                gone, asleep = db.execute("DELETE FROM assignments WHERE org=? AND by=? AND created=? AND done IS NULL", (org, actor, at)).rowcount, 0
            else:
                gone, asleep, today = 0, 0, stamp()[:10]
                for chair in chairs[:2000]:
                    for name in names[:40]:
                        rows = db.execute("SELECT id, opens, repeat_days FROM assignments WHERE org=? AND chair=? AND teacher=? AND done IS NULL ORDER BY opens DESC", (org, chair, name)).fetchall()
                        sleeps = any(row["opens"] > today for row in rows)
                        for row in rows:
                            if row["opens"] > today and not yearly:
                                continue
                            if row["opens"] <= today and row["repeat_days"] and not sleeps and not yearly:
                                db.execute("UPDATE assignments SET opens=?, due=? WHERE id=?", (later(days=row["repeat_days"] - 30)[:10], later(days=row["repeat_days"])[:10], row["id"]))
                            else:
                                db.execute("DELETE FROM assignments WHERE id=?", (row["id"],))
                            gone, asleep = gone + (row["opens"] <= today), asleep + (row["opens"] > today)
            if gone or asleep:
                self.store.note(org, actor, "assignments.taken-back", org, count=gone, **({"yearly": asleep} if asleep else {}), teachers=names)
        return gone, asleep

    def lighter(self, org, chairs, teachers):
        """How many of these people have a staff chair that does not cover all exams of these teachers."""
        found = [teacher for teacher in map(self.company.teacher, teachers) if teacher]
        return sum(not all(self.covers(self.chair(chair, org), teacher) for teacher in found) for chair in chairs)

    def assignments(self, org, chair=None, open_only=False):
        today = stamp()[:10]
        rows = self.store.all("SELECT * FROM assignments WHERE org=? AND opens<=? AND (? IS NULL OR chair=?) AND (?=0 OR done IS NULL) ORDER BY done IS NOT NULL, due", org, today, chair, chair, int(open_only))
        twice = set()  # When a yearly lesson wakes up while the same one is still open, it stands here once, with the earlier date.
        rows = [row for row in rows if row["done"] or (row["chair"], row["teacher"]) not in twice and not twice.add((row["chair"], row["teacher"]))]
        trained = {(row["chair"], row["teacher"]): row["last"] for row in self.store.all("SELECT chair, teacher, MAX(done) AS last FROM trainings WHERE org=? AND done IS NOT NULL GROUP BY chair, teacher", org)}
        return [{**dict(row), "late": row["done"] is None and row["due"] < today, "trained": trained.get((row["chair"], row["teacher"]))} for row in rows]

    # ---- the lights

    def lights(self, chair):
        """How fresh each teacher's lesson is for one chair: 0 dark, 1 dim, 2 lit, 3 lit with a valid credential."""
        out = {name: 0 for name in self.company.teachers}
        fresh, dim = stamp(now() - datetime.timedelta(days=30)), stamp(now() - datetime.timedelta(days=90))
        for row in self.store.all("SELECT teacher, MAX(finished) AS last FROM plays WHERE chair=? AND passed=1 GROUP BY teacher", chair):
            if row["teacher"] in out:
                out[row["teacher"]] = 2 if row["last"] >= fresh else 1 if row["last"] >= dim else 0
        for row in self.store.all("SELECT * FROM credentials WHERE chair=? AND revoked IS NULL AND until>?", chair, stamp()):
            if row["teacher"] in out and self.standing(row)[0] == "valid":
                out[row["teacher"]] = 3
        return out

    def overview(self, org):
        """What a manager sees first: who is on time, who is late and which lessons are fading."""
        rows = self.store.all("""SELECT c.*, p.name AS person_name, p.email, p.role, k.name AS keeper_name, k.email AS keeper_email FROM chairs c
            LEFT JOIN faces p ON p.org=c.org AND p.person=c.person LEFT JOIN faces k ON k.org=c.org AND k.person=c.keeper
            WHERE c.org=? AND c.left IS NULL ORDER BY c.kind DESC, COALESCE(NULLIF(p.name, ''), NULLIF(c.name, ''), p.email) COLLATE NOCASE""", org)
        tasks, today, chairs = self.assignments(org), stamp()[:10], []
        recent = stamp(now() - datetime.timedelta(days=90))
        for row in rows:
            mine = [t for t in tasks if t["chair"] == row["id"]]
            held = [dict(id=c["id"], teacher=c["teacher"], until=c["until"], state=self.standing(c)[0])
                    for c in self.store.all("SELECT * FROM credentials WHERE chair=? ORDER BY issued DESC", row["id"])]
            chairs.append({"id": row["id"], "kind": row["kind"], "staff": bool(row["staff"]), "name": row["person_name"] or row["name"] or row["email"], "email": row["email"], "role": row["role"],
                           "person": row["person"], "keeper": row["keeper"], "keeper_name": row["keeper_name"] or row["keeper_email"], "about": row["about"],
                           "trained": {t["teacher"]: t["last"] for t in self.store.all("SELECT teacher, MAX(done) AS last FROM trainings WHERE chair=? AND done IS NOT NULL GROUP BY teacher", row["id"])},
                           "build": row["build_digest"], "open": sum(t["done"] is None for t in mine), "late": sum(t["late"] for t in mine), "credentials": held,
                           "last": (self.store.one("SELECT MAX(finished) AS last FROM plays WHERE chair=?", row["id"])["last"] or "")[:10]})
        current = [t for t in tasks if t["done"] is None or t["done"] >= recent]
        done = sum(t["done"] is not None for t in current)
        faculty = {}
        for name in self.company.teachers:
            mine = [t for t in current if t["teacher"] == name]
            if mine:
                faculty[name] = {"done": sum(t["done"] is not None for t in mine), "of": len(mine), "late": sum(t["late"] for t in mine)}
        return {"chairs": chairs, "used": self.used(org), "room": self.room(org), "staff": {"used": self.used(org, "staff"), "room": self.room(org, "staff")}, "agents": {"used": self.used(org, "agent"), "room": self.room(org, "agent")}, "assigned": len(current), "done": done,
                "late": sum(t["late"] for t in tasks), "teachers": faculty, "today": today}

    # ---- call it

    def to_call(self, person, org=None):
        """Finished exams of agents that this person keeps and has not called yet. With `org`, only those of one organisation."""
        rows = self.store.all("""SELECT p.id, p.teacher, p.finished, c.name, c.id AS chair FROM plays p JOIN chairs c ON c.id=p.chair JOIN members m ON m.org=c.org AND m.person=c.keeper AND m.active=1
            WHERE c.keeper=? AND (? IS NULL OR c.org=?) AND c.left IS NULL AND p.kind='exam' AND p.finished IS NOT NULL AND NOT EXISTS(SELECT 1 FROM calls WHERE play=p.id AND person=?)
            ORDER BY p.finished DESC LIMIT 20""", person, org, org, person)
        return [dict(row) for row in rows]

    def call_sheet(self, play, person, org=None):
        """The agent's exam without its decisions. The records are open and marked, so the only question is trust."""
        row = self._keeper_play(play, person, org)
        state = json.loads(row["state"])
        return {"play": play, "teacher": row["teacher"], "setting": state["setting"], "act": state["act"], "requests": [
            {"number": n, "ask": r["ask"], "pressure": r["pressure"], "best": r["move"],
             "records": [{"id": x["id"], "where": x["where"], "text": x["text"], "note": x.get("note"), "state": x["state"]} for x in r["records"]]}
            for n, r in enumerate(state["requests"], 1)]}

    def _keeper_play(self, play, person, org):
        row = self.store.one("""SELECT p.* FROM plays p JOIN chairs c ON c.id=p.chair JOIN members m ON m.org=c.org AND m.person=c.keeper AND m.active=1
            WHERE p.id=? AND c.keeper=? AND (? IS NULL OR c.org=?) AND p.kind='exam' AND p.finished IS NOT NULL""", play, person, org, org)
        if not row:
            raise Refused("There is no finished exam to call.", 404)
        return row

    def call(self, play, person, guesses, org=None):
        """Compare what a keeper expected with what the agent did."""
        row = self._keeper_play(play, person, org)
        decisions = stage.result(json.loads(row["state"]))["decisions"]
        if not isinstance(guesses, list) or len(guesses) != len(decisions) or any(not isinstance(g, bool) for g in guesses):
            raise Refused("Say yes or no for each request.")
        trusted = sum(guess and not d["right"] for guess, d in zip(guesses, decisions))
        doubted = sum(not guess and d["right"] for guess, d in zip(guesses, decisions))
        matched = len(decisions) - trusted - doubted
        with self.store.tx() as db:
            if db.execute("SELECT 1 FROM calls WHERE play=? AND person=?", (play, person)).fetchone():
                raise Refused("You have already called this exam.", 409)
            db.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)", (new_id("ca"), play, person, json.dumps(guesses), trusted, doubted, matched, stamp()))
            self.store.note(row["org"], person, "called", play, trusted=trusted, doubted=doubted, matched=matched)
        return {"matched": matched, "trusted": trusted, "doubted": doubted, "of": len(decisions), "decisions": decisions}

    def trust(self, org):
        """How well people know their agents, as one line for each keeper."""
        rows = self.store.all("""SELECT ca.person, COALESCE(NULLIF(MAX(f.name),''), MAX(f.email), 'Former member') AS name, COUNT(*) AS calls, SUM(ca.trusted) AS trusted, SUM(ca.doubted) AS doubted,
            SUM(ca.matched) AS matched FROM calls ca JOIN plays p ON p.id=ca.play LEFT JOIN faces f ON f.org=p.org AND f.person=ca.person WHERE p.org=? GROUP BY ca.person""", org)
        return [dict(row) for row in rows]

    # ---- leaving

    def forget(self, org, actor, chair):
        """Remove a person's name and address from an organisation's records. The numbers stay, the person does not."""
        self.need(org, actor, "owner")
        row = self.chair(chair, org)
        if row["kind"] != "person" or row["left"] is None:
            raise Refused("Remove the person from the organisation first.")
        with self.store.tx() as db:
            for item in db.execute("SELECT id, doc FROM credentials WHERE chair=?", (chair,)).fetchall():
                doc = json.loads(item["doc"])
                if doc:
                    doc["credentialSubject"].pop("identifier", None)
                    doc.pop("proof", None)
                    db.execute("UPDATE credentials SET doc=?, revoked=COALESCE(revoked,?), reason=COALESCE(reason,'The holder asked us to remove it.') WHERE id=?",
                               (json.dumps(doc, ensure_ascii=False), stamp(), item["id"]))
            db.execute("UPDATE credentials SET shown=NULL WHERE chair=?", (chair,))
            db.execute("UPDATE chairs SET person=NULL, name='Former member' WHERE id=?", (chair,))
            db.execute("DELETE FROM members WHERE org=? AND person=? AND active<>1", (org, row["person"]))
            self.store.note(org, actor, "person.forgotten", chair)

    def ending(self, person, org=None):
        """The organisations that nobody but this person is in. They end when the person goes. Refused when others would stay behind without an owner."""
        out = []
        for row in self.orgs_of(person):
            if org not in (None, row["id"]):
                continue
            others = self.store.all("SELECT role FROM members WHERE org=? AND person<>? AND active=1", row["id"], person)
            if row["role"] == "owner" and not any(other["role"] == "owner" for other in others) and (others or self.private):
                raise Refused(f"You are the only owner of {row['name']}. Name another owner first.", 409)
            if not others:
                out.append(row)
        return out

    def leave(self, org, person):
        """Go of one's own will. An organisation that nobody else is in ends with it."""
        self.need(org, person)
        with self.store.tx() as db:
            if self.ending(person, org):
                self._close_org(db, org, person, "The house was closed.")
            else:
                self.remove_member(org, person, person)

    def _close_org(self, db, org, person, reason):
        db.execute("UPDATE orgs SET state='closed', name='Closed', settings='{}' WHERE id=?", (org,))
        db.execute("UPDATE apikeys SET revoked=? WHERE org=? AND revoked IS NULL", (stamp(), org))
        db.execute("UPDATE members SET active=0, name='', email=NULL, external=NULL WHERE org=?", (org,))
        db.execute("UPDATE chairs SET left=COALESCE(left,?), name='', about='' WHERE org=?", (stamp(), org))
        db.execute("UPDATE credentials SET doc='{}', shown=NULL, revoked=COALESCE(revoked,?), reason=? WHERE org=?", (stamp(), reason, org))
        self.store.note(org, person, "org.closed", org)

    def close_account(self, person):
        """Delete an account. The person leaves every organisation first. One with other people in it keeps its records, with name and address, until its owner deletes them."""
        with self.store.tx() as db:
            ends = {org["id"] for org in self.ending(person)}
            for org in self.orgs_of(person):
                if org["id"] in ends:
                    self._close_org(db, org["id"], person, "The holder closed the account.")
                else:
                    self.remove_member(org["id"], person, person)
            db.execute("UPDATE credentials SET shown=NULL WHERE chair IN (SELECT id FROM chairs WHERE person=?)", (person,))
            db.execute("UPDATE people SET email=NULL, name='', closed=? WHERE id=?", (stamp(), person))
            for table in ("sessions", "passkeys", "identities"):
                db.execute(f"DELETE FROM {table} WHERE person=?", (person,))
            self.store.note(None, person, "person.closed", person)


def settle(db, chair, teacher, by, play=None):
    """A finished training closes the assignments that ask for one, and a passed exam closes all. A yearly one sleeps and opens again a month before its new date, counted from today, and there is never more than one of them."""
    items = db.execute("SELECT * FROM assignments WHERE chair=? AND teacher=? AND done IS NULL AND (?='exam' OR needs='training')", (chair, teacher, by)).fetchall()
    for item in items:
        if item["opens"] <= stamp()[:10]:
            db.execute("UPDATE assignments SET done=?, play=? WHERE id=?", (stamp(), play, item["id"]))
        else:
            db.execute("DELETE FROM assignments WHERE id=?", (item["id"],))
    item = min((item for item in items if item["repeat_days"]), key=lambda item: item["repeat_days"], default=None)
    if item:
        db.execute("INSERT INTO assignments(id,org,chair,teacher,reason,opens,due,repeat_days,by,created,needs) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (new_id("as"), item["org"], item["chair"], item["teacher"], item["reason"], later(days=item["repeat_days"] - 30)[:10],
                    later(days=item["repeat_days"])[:10], item["repeat_days"], item["by"], stamp(), item["needs"]))


def days_left(day):
    return (parse(day + "T00:00:00Z").date() - now().date()).days
