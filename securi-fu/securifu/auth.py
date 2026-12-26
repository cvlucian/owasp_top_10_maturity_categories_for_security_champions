"""Signing in: a link by email, a passkey, an account at Google or LinkedIn, or the sign-in service of an organisation.

There are no passwords here, so there is none to steal. Tokens are stored as digests only.
"""

import hashlib
import json
import secrets
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

from .canon import b64u, loads, unb64u
from .house import Refused, email
from .mail import queue
from .store import later, stamp

LINK_MINUTES, SESSION_DAYS, FRESH_MINUTES = 20, 30, 30
KINDS = [-8, -7, -257]  # Ed25519, ES256, RS256


def hidden(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Session(dict):
    """One signed-in person. `org` is set when an organisation's own service vouched for them: then only that organisation is open."""

    @property
    def org(self):
        return self["method"].removeprefix("sso:") if self["method"].startswith("sso:") else None

    @property
    def fresh(self):
        return self["fresh"] > later(minutes=-FRESH_MINUTES)


class Auth:
    def __init__(self, academy):
        self.academy, self.store, self.house, self.config, self.doors = academy, academy.store, academy.house, academy.config, None

    # ---- the link

    def ask(self, address, peer, tell=False):
        """Send a sign-in link. The answer is the same for every address, known or not. Returns the link in local mode. With `tell`, opening it also asks for the mail that the plans are open."""
        address = email(address)
        if not self.store.allow(f"link:{hidden(address)[:24]}", 5, 3600):  # First of all and for every address, known or not. Otherwise the sixth try would tell who is known here.
            raise Refused("Five links went to this address within an hour. Use the newest one, or try again later.", 429)
        if not self.house.person_by_email(address) and not self.store.allow(f"link:{peer}", 40, 3600):  # Two hundred colleagues share one address on the internet, and their first morning has to work. Strangers get the same answer as ever.
            return None
        if self.config.private and not self.house.person_by_email(address):
            return None
        token = secrets.token_urlsafe(32)
        with self.store.tx() as db:
            db.execute("INSERT INTO logins(token,email,created,expires,tell) VALUES(?,?,?,?,?)", (hidden(token), address, stamp(), later(minutes=LINK_MINUTES), int(tell)))
        link = f"/enter#{token}"  # After the #, so it never reaches a log.
        if not self.config.live:
            return link
        if tell:
            queue(self.store, address, "You want to hear when we open", f"Open this link, and you get one mail when the plans of {self.config.site} open. It also opens a free chair, so you can begin today. The link works once and for {LINK_MINUTES} minutes.\n\n{self.config.site}{link}\n\n"
                  "You did not ask for it? Then you can ignore this mail. Nothing happens without the link.", later(minutes=LINK_MINUTES))
            return None
        own = "".join(f"\n{org['name']} has its own sign-in. It starts here: {self.config.site}/sso/{org['id']}\n" for org in self.house.with_sso(address))
        queue(self.store, address, "Your way in", f"Open this link to sign in at {self.config.site}. It works once and for {LINK_MINUTES} minutes.\n\n{self.config.site}{link}\n{own}\n"
              "You did not ask for it? Then you can ignore this mail. Nobody gets in without the link.", later(minutes=LINK_MINUTES))
        return None

    def confirm(self, address, door):
        """The first visit with an account at Google or LinkedIn whose address nobody has confirmed to us. Its owner opens one link. Returns the link in local mode."""
        if not self.store.allow(f"link:{hidden(address)[:24]}", 5, 3600) or (self.config.private and not self.house.person_by_email(address)):
            return None
        token, name = secrets.token_urlsafe(32), {"google": "Google", "linkedin": "LinkedIn"}[door[0]]
        with self.store.tx() as db:
            db.execute("INSERT INTO logins(token,email,created,expires,door) VALUES(?,?,?,?,?)", (hidden(token), address, stamp(), later(minutes=LINK_MINUTES), json.dumps(door)))
        link = f"/enter#{token}"
        if not self.config.live:
            return link
        queue(self.store, address, f"Connect {name}", f"Somebody wants to sign in at {self.config.site} with a {name} account that has this address. If it was you, open this link once, in the same browser. From then on, {name} is enough. The link works for {LINK_MINUTES} minutes.\n\n{self.config.site}{link}\n\n"
              "It was not you? Then you can ignore this mail. Nothing happens without the link.", later(minutes=LINK_MINUTES))
        return None

    def move(self, session, address):
        """Send a link to a new address. Returns the link in local mode. The account moves when its own person opens the link."""
        address = email(address)
        if address == session["email"]:
            raise Refused("This is already your address.")
        if not self.store.allow(f"move:{session['person']}", 5, 86400):
            raise Refused("Too many changes for one day. Try again tomorrow.", 429)
        token = secrets.token_urlsafe(32)
        with self.store.tx() as db:
            db.execute("INSERT INTO logins(token,email,created,expires,person) VALUES(?,?,?,?,?)", (hidden(token), address, stamp(), later(minutes=LINK_MINUTES), session["person"]))
        link = f"/enter#{token}"
        if not self.config.live:
            return link
        queue(self.store, address, "Your new address", f"Open this link in the browser where you are signed in at {self.config.site}. From then on, this is your address there. It works once and for {LINK_MINUTES} minutes.\n\n{self.config.site}{link}\n\n"
              "You did not ask for it? Then you can ignore this mail. Nothing changes without the link.", later(minutes=LINK_MINUTES))
        return None

    def enter(self, token, session=None, state=""):
        """Open a sign-in link. A link for a new address works only for the person who asked for it, so a typing error hands the account to nobody."""
        with self.store.tx() as db:
            row = db.execute("SELECT * FROM logins WHERE token=?", (hidden(str(token)),)).fetchone()
            if not row or row["used"] or row["expires"] < stamp():
                raise Refused("This link does not work any more. Ask for a new one.", 410)
            if row["person"] and (not session or session.org or session["person"] != row["person"]):
                raise Refused("Open this link in the browser where you are signed in.", 403)
            if row["door"] and json.loads(row["door"])[3] != hidden(state or ""):
                raise Refused("Open this link in the browser where you began.", 403)
            db.execute("UPDATE logins SET used=? WHERE token=?", (stamp(), row["token"]))
            if row["person"]:
                old = self.house.new_address(row["person"], row["email"])
                queue(self.store, old, "Your address has changed", f"Your account at {self.config.site} uses another email address now. This address does not open it any more.\n\n"
                      f"Was it not you? Then tell us at once: {self.config.site}/trust#report")
        door = json.loads(row["door"]) if row["door"] else None
        person = self.house.person_by_email(row["email"], create=not self.config.private, name=door[2] if door else "")
        if not person:
            raise Refused("This link does not work any more. Ask for a new one.", 410)
        if door and self.doors:
            self.doors.tie(door[0], door[1], person["id"])
        if row["tell"]:
            self.wish(person["id"], True)
        self.house.club(person["id"], row["email"])
        return self.open(person["id"], "email")

    def wish(self, person, on):
        """Somebody wants the one mail that the plans are open, or does not want it any more."""
        with self.store.tx() as db:
            db.execute("UPDATE people SET tell=? WHERE id=?", (stamp() if on else None, person))
            self.store.note(None, person, "person.told", person, waits=bool(on))

    # ---- the session

    def open(self, person, method):
        token = secrets.token_urlsafe(32)
        with self.store.tx() as db:
            db.execute("INSERT INTO sessions(token,person,created,expires,fresh,method) VALUES(?,?,?,?,?,?)", (hidden(token), person, stamp(), later(days=SESSION_DAYS), stamp(), method))
            self.store.note(None, person, "session.opened", person, method=method.split(":")[0])
        return token

    def session(self, token):
        if not token or len(token) > 100:
            return None
        row = self.store.one("SELECT s.*, p.email, p.name FROM sessions s JOIN people p ON p.id=s.person WHERE s.token=? AND s.expires>? AND p.closed IS NULL", hidden(token), stamp())
        if not row:
            return None
        session = Session(dict(row))
        if session.org:
            face = self.store.one("SELECT name FROM faces WHERE org=? AND person=? AND active=1", session.org, session["person"])
            if not face:
                return None  # Removed from the organisation that vouched for them.
            session["name"] = face["name"]
        return session

    def leave(self, token, everywhere=False):
        row = self.store.one("SELECT person, method FROM sessions WHERE token=?", hidden(token))
        with self.store.tx() as db:
            if row and everywhere:  # The word of an organisation ends only what it has opened.
                db.execute("DELETE FROM sessions WHERE person=? AND (method=? OR NOT ?)", (row["person"], row["method"], row["method"].startswith("sso:")))
            db.execute("DELETE FROM sessions WHERE token=?", (hidden(token),))

    # ---- challenges, for passkeys and for the sign-in services of organisations

    def challenge(self, kind, data=None, minutes=10):
        token = secrets.token_urlsafe(32)
        with self.store.tx() as db:
            db.execute("INSERT INTO challenges(token,kind,data,expires) VALUES(?,?,?,?)", (hidden(token), kind, json.dumps(data or {}), later(minutes=minutes)))
        return token

    def redeem(self, token, kind):
        with self.store.tx() as db:
            row = db.execute("SELECT * FROM challenges WHERE token=? AND kind=?", (hidden(str(token)), kind)).fetchone()
            db.execute("DELETE FROM challenges WHERE token=?", (hidden(str(token)),))
        if not row or row["expires"] < stamp():
            raise Refused("That took too long. Start again.", 410)
        return json.loads(row["data"])

    # ---- passkeys

    def _here(self):
        return urlsplit(self.config.site).hostname

    def passkey_new(self, session):
        """What the browser needs to make a passkey for this person."""
        have = self._room_for_passkey(session["person"])
        return {"challenge": b64u(self.challenge("passkey-new", {"person": session["person"]}).encode()), "rp": {"id": self._here(), "name": "Securi Fu"},
                "user": {"id": b64u(session["person"].encode()), "name": session["email"], "displayName": session["name"] or session["email"]},
                "pubKeyCredParams": [{"type": "public-key", "alg": kind} for kind in KINDS], "timeout": 300_000, "attestation": "none",
                "authenticatorSelection": {"residentKey": "required", "requireResidentKey": True, "userVerification": "required"},
                "excludeCredentials": [{"type": "public-key", "id": row["id"]} for row in have]}

    def _room_for_passkey(self, person):
        have = self.store.all("SELECT id FROM passkeys WHERE person=?", person)
        if len(have) >= 10:
            raise Refused("Ten passkeys are enough. Remove one first.")
        return have

    def passkey_save(self, session, answer, name="Passkey"):
        data = self._client(answer, "webauthn.create")
        if self.redeem(data, "passkey-new")["person"] != session["person"]:
            raise Refused("This passkey was started by someone else.", 403)
        try:
            raw = cbor(unb64u(answer["response"]["attestationObject"]))["authData"]
            found = self._authenticator(raw)
            public_key(found["key"])
        except (KeyError, TypeError, ValueError, IndexError):
            raise Refused("The answer of the browser could not be read.") from None
        if not found["key"]:
            raise Refused("The browser sent no key.")
        with self.store.tx() as db:
            self._room_for_passkey(session["person"])
            if db.execute("SELECT 1 FROM passkeys WHERE id=?", (found["id"],)).fetchone():
                raise Refused("This passkey is already here.", 409)
            db.execute("INSERT INTO passkeys(id,person,public,count,name,created) VALUES(?,?,?,?,?,?)",
                       (found["id"], session["person"], b64u(found["key"]), found["count"], " ".join(str(name).split())[:40] or "Passkey", stamp()))
            self.store.note(None, session["person"], "passkey.added", session["person"])

    def passkey_ask(self):
        return {"challenge": b64u(self.challenge("passkey-enter").encode()), "rpId": self._here(), "timeout": 300_000, "userVerification": "required", "allowCredentials": []}

    def passkey_enter(self, answer):
        self.redeem(self._client(answer, "webauthn.get"), "passkey-enter")
        row = self.store.one("SELECT k.* FROM passkeys k JOIN people p ON p.id=k.person WHERE k.id=? AND p.closed IS NULL", str(answer.get("id")))
        try:
            signed, raw = unb64u(answer["response"]["signature"]), unb64u(answer["response"]["authenticatorData"])
            found = self._authenticator(raw)
            if not row:
                raise ValueError
            check(public_key(unb64u(row["public"])), signed, raw + hashlib.sha256(unb64u(answer["response"]["clientDataJSON"])).digest())
        except (KeyError, TypeError, ValueError, IndexError, InvalidSignature):
            raise Refused("This passkey is not known here.", 401) from None
        if (found["count"] or row["count"]) and found["count"] <= row["count"]:
            raise Refused("This passkey seems to be a copy. Sign in with a link and remove it.", 401)
        with self.store.tx() as db:
            db.execute("UPDATE passkeys SET count=?, used=? WHERE id=?", (found["count"], stamp(), row["id"]))
        return self.open(row["person"], "passkey")

    def passkey_drop(self, session, number):
        with self.store.tx() as db:
            if not db.execute("DELETE FROM passkeys WHERE id=? AND person=?", (str(number), session["person"])).rowcount:
                raise Refused("There is no such passkey.", 404)
            self.store.note(None, session["person"], "passkey.removed", session["person"])

    def _client(self, answer, kind):
        """The part that the browser vouches for: which action, on which site. Returns our challenge."""
        try:
            data = loads(unb64u(answer["response"]["clientDataJSON"]))
            challenge = unb64u(data["challenge"]).decode()
        except (KeyError, TypeError, ValueError):
            raise Refused("The answer of the browser could not be read.") from None
        if data.get("type") != kind or data.get("origin") != self.config.site or data.get("crossOrigin"):
            raise Refused("This passkey was used on another page.", 403)
        return challenge

    def _authenticator(self, raw):
        """The part that the device vouches for: the site, that a person was there, and the key."""
        if raw[:32] != hashlib.sha256(self._here().encode()).digest():
            raise Refused("This passkey belongs to another site.", 403)
        flags = raw[32]
        if not flags & 1 or not flags & 4:
            raise Refused("Unlock your device to use the passkey.", 403)
        out = {"count": int.from_bytes(raw[33:37], "big"), "id": None, "key": None}
        if flags & 64:
            size = int.from_bytes(raw[53:55], "big")
            if not 16 <= size <= 1023:
                raise ValueError("An id of a strange length.")
            rest = raw[55 + size:]
            _, end = _read(rest, 0, 0)
            out.update(id=b64u(raw[55:55 + size]), key=rest[:end])
        return out


# ---- reading keys and signatures

def cbor(raw):
    value, end = _read(raw, 0, 0)
    if end != len(raw):
        raise ValueError("There is something after the end.")
    return value


def _read(raw, at, depth):
    """The part of CBOR (RFC 8949) that passkeys use. Returns (value, position after it)."""
    if depth > 8:
        raise ValueError("Too deep.")
    kind, small, at = raw[at] >> 5, raw[at] & 31, at + 1
    if small < 24:
        count = small
    elif small in (24, 25, 26, 27):
        size = 1 << (small - 24)
        if at + size > len(raw):
            raise ValueError("Cut off.")
        count, at = int.from_bytes(raw[at:at + size], "big"), at + size
    else:
        raise ValueError("Not a length that we accept.")
    if kind == 0:
        return count, at
    if kind == 1:
        return -1 - count, at
    if kind in (2, 3):
        if at + count > len(raw):
            raise ValueError("Cut off.")
        part = raw[at:at + count]
        return (part if kind == 2 else part.decode()), at + count
    if kind in (4, 5):
        if count > 100:
            raise ValueError("Too many entries.")
        items = []
        for _ in range(count * (kind - 3)):
            item, at = _read(raw, at, depth + 1)
            items.append(item)
        return (items if kind == 4 else dict(zip(items[::2], items[1::2]))), at
    if kind == 7 and small in (20, 21, 22):
        return {20: False, 21: True, 22: None}[small], at
    raise ValueError("Not a kind that we accept.")


def public_key(raw):
    """A key in the COSE format of a passkey."""
    key = cbor(raw)
    if (key.get(1), key.get(3), key.get(-1)) == (2, -7, 1):
        return ec.EllipticCurvePublicNumbers(int.from_bytes(key[-2], "big"), int.from_bytes(key[-3], "big"), ec.SECP256R1()).public_key()
    if (key.get(1), key.get(3), key.get(-1)) == (1, -8, 6):
        return ed25519.Ed25519PublicKey.from_public_bytes(key[-2])
    if (key.get(1), key.get(3)) == (3, -257):
        found = rsa.RSAPublicNumbers(int.from_bytes(key[-2], "big"), int.from_bytes(key[-1], "big")).public_key()
        if found.key_size < 2048:
            raise ValueError("This key is too short.")
        return found
    raise ValueError("Not a kind of key that we accept.")


def check(key, signature, data):
    """Raises InvalidSignature when the signature does not fit."""
    if isinstance(key, ed25519.Ed25519PublicKey):
        key.verify(signature, data)
    elif isinstance(key, ec.EllipticCurvePublicKey):
        key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
    else:
        key.verify(signature, data, padding.PKCS1v15(), hashes.SHA256())
