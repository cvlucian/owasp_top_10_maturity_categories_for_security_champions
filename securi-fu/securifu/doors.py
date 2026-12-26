"""Signing in with an account that many people already have: Google or LinkedIn.

What counts here is the number that the service gives to a person, because an address can move on to
somebody else. An address is believed at once only where the service itself is responsible for it.
Every other address gets one mail the first time, and its owner opens the link in the same browser.
"""

import hashlib
import json
import secrets
from urllib.parse import urlencode

from .auth import hidden
from .canon import b64u
from .house import Refused, email
from .net import ask, check_url
from .sso import claims_of
from .store import stamp

SERVICES = {
    "google": {"name": "Google", "about": "https://accounts.google.com", "issuers": ("https://accounts.google.com", "accounts.google.com"), "bound": True},
    "linkedin": {"name": "LinkedIn", "about": "https://www.linkedin.com/oauth", "issuers": ("https://www.linkedin.com/oauth", "https://www.linkedin.com"), "bound": False},  # Knows neither PKCE nor a nonce.
}
OWN = ("gmail.com", "googlemail.com")  # Addresses that Google gives out itself


class Doors:
    def __init__(self, academy, auth):
        self.academy, self.auth, self.house, self.store = academy, auth, academy.house, academy.store
        self.open = {name: pair for name, pair in academy.config.doors.items() if name in SERVICES}

    def show(self, person=None):
        """The services that are switched on, and whether this person has connected them."""
        tied = {row["service"] for row in self.store.all("SELECT service FROM identities WHERE person=?", person)} if person else set()
        return [{"id": name, "name": SERVICES[name]["name"], "on": name in tied} for name in self.open]

    def back(self, service):
        return f"{self.academy.site}/with/{service}/back"

    def _service(self, service):
        if service not in self.open:
            raise Refused("This way in is not open here.", 404)
        return SERVICES[service], *self.open[service]

    def _about(self, address):
        about = ask(f"{address}/.well-known/openid-configuration", inside=self.academy.config.private or not self.academy.config.live)
        for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            check_url(about.get(key), not self.academy.config.live)
        return about

    def start(self, service, person=None):
        """Where to send the browser, and the value for the cookie that ties the way back to it. A person who is signed in connects the service."""
        found, client, _ = self._service(service)
        about, verifier, nonce = self._about(found["about"]), secrets.token_urlsafe(48), secrets.token_urlsafe(24)
        state = self.auth.challenge(f"with:{service}", {"verifier": verifier, "nonce": nonce, "person": person})
        query = {"response_type": "code", "client_id": client, "redirect_uri": self.back(service), "scope": "openid profile email", "state": state}
        if found["bound"]:
            query |= {"nonce": nonce, "code_challenge": b64u(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256", "prompt": "select_account"}
        return about["authorization_endpoint"] + ("&" if "?" in about["authorization_endpoint"] else "?") + urlencode(query), state

    def finish(self, service, query, cookie, session=None):
        """The way back. Returns (session token or None, link or word for the page)."""
        found, client, secret = self._service(service)
        name, state = found["name"], query.get("state", "")
        if not cookie or not secrets.compare_digest(cookie, state):
            raise Refused("This sign-in was started in another browser. Start again.", 403)
        saved = self.auth.redeem(state, f"with:{service}")
        if not query.get("code"):
            raise Refused(f"{name} did not let you in. You can also use a link by email.", 403)
        inside, about = not self.academy.config.live, self._about(found["about"])
        form = {"grant_type": "authorization_code", "code": query["code"], "redirect_uri": self.back(service), "client_id": client, "client_secret": secret, **({"code_verifier": saved["verifier"]} if found["bound"] else {})}
        answer = ask(about["token_endpoint"], urlencode(form).encode(), {"Content-Type": "application/x-www-form-urlencoded"}, inside)
        claims = claims_of(answer.get("id_token"), found["issuers"], client, saved["nonce"] if found["bound"] else None, ask(about["jwks_uri"], inside=inside))
        number = str(claims.get("sub", ""))
        if not 1 <= len(number) <= 255:
            raise Refused(f"{name} did not say who you are.", 403)
        known = self.store.one("SELECT person FROM identities WHERE service=? AND number=?", service, number)
        if saved["person"]:
            if not session or session.org or session["person"] != saved["person"]:
                raise Refused("Do this in the browser where you are signed in.", 403)
            self.tie(service, number, saved["person"])
            return None, "connected"
        if known:
            with self.store.tx() as db:
                db.execute("UPDATE identities SET used=? WHERE service=? AND number=?", (stamp(), service, number))
            if claims.get("email_verified") in (True, "true") and claims.get("email") and self._sure(service, claims, email(claims["email"])):
                self.house.club(known["person"], email(claims["email"]))
            return self.auth.open(known["person"], service), None
        if claims.get("email_verified") not in (True, "true") or not claims.get("email"):
            raise Refused(f"{name} did not tell us an address that it has confirmed. Sign in with a link by email first. Then you can connect {name} in the settings.", 403)
        address, called = email(claims["email"]), " ".join(str(claims.get("name") or "").split())[:80]
        if not self._sure(service, claims, address):
            return None, self.auth.confirm(address, (service, number, called, hidden(state))) or "sent"
        person = self.house.person_by_email(address, create=not self.academy.config.private, name=called)
        if not person:
            raise Refused("You have no chair here yet. Ask the person who manages the list.", 403)
        self.tie(service, number, person["id"])
        self.house.club(person["id"], address)
        return self.auth.open(person["id"], service), None

    @staticmethod
    def _sure(service, claims, address):
        """Whether the service is responsible for this address itself. Google is for its own mail and for the domains of organisations that it hosts."""
        domain = address.split("@")[1]
        return service == "google" and (domain in OWN or str(claims.get("hd", "")).lower() == domain)

    def tie(self, service, number, person):
        """Connect an account at a service with a person here."""
        with self.store.tx() as db:
            known = db.execute("SELECT person FROM identities WHERE service=? AND number=?", (service, number)).fetchone()
            if known and known["person"] != person:
                raise Refused(f"This {SERVICES[service]['name']} account already belongs to somebody else here.", 409)
            if not known:
                db.execute("DELETE FROM identities WHERE service=? AND person=?", (service, person))
                db.execute("INSERT INTO identities VALUES(?,?,?,?,?)", (service, number, person, stamp(), stamp()))
                self.store.note(None, person, "door.connected", person, service=service)

    def untie(self, service, person):
        with self.store.tx() as db:
            if db.execute("DELETE FROM identities WHERE service=? AND person=?", (str(service), person)).rowcount:
                self.store.note(None, person, "door.removed", person, service=str(service))
