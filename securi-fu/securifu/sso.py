"""Single sign-on with OpenID Connect, for organisations on the Enterprise plan.

The organisation's own service vouches for its people. That word counts for this organisation only: the
session opens nothing else, even if the same person has other chairs here.
"""

import base64
import hashlib
import json
import secrets
from urllib.parse import quote, urlencode

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from .canon import b64u, loads, unb64u
from .house import Refused, clean, email
from .net import ask, check_url
from .store import now


class Sso:
    def __init__(self, academy, auth):
        self.academy, self.auth, self.house, self.store, self.keys = academy, auth, academy.house, academy.store, academy.keys
        self.inside = academy.config.private or not academy.config.live
        self.back = f"{academy.site}/sso/back"

    def settings(self, org):
        return json.loads(self.house.org(org)["settings"]).get("sso")

    def show(self, org):
        """The settings without the secret."""
        found = self.settings(org) or {}
        return {"issuer": found.get("issuer", ""), "client": found.get("client", ""), "domains": found.get("domains", []), "join": found.get("join", False), "only": found.get("only", False), "on": bool(found),
                "start": f"{self.academy.site}/sso/{org}", "back": self.back}

    def save(self, org, actor, issuer, client, secret, domains, join=False, only=False):
        self.house.need(org, actor, "owner")
        if not self.house.limits(org).get("sso"):
            raise Refused("Single sign-on is part of the Enterprise plan.", 402)
        settings, old = json.loads(self.house.org(org)["settings"]), self.settings(org) or {}
        if not issuer:
            settings.pop("sso", None)
        else:
            check_url(issuer, self.inside)
            if not isinstance(domains, list) or not domains or not all(isinstance(d, str) and email(f"x@{d}") for d in domains[:20]):
                raise Refused("Name at least one mail domain, for example example.com.")
            issuer = issuer.rstrip("/")
            if not secret and (old.get("issuer") != issuer or old.get("client") != client):
                raise Refused("Enter the client secret again. It belongs to one service and one client.")
            settings["sso"] = {"issuer": issuer, "client": clean(client, 200, "The client id"), "domains": sorted({d.lower() for d in domains[:20]}), "join": bool(join), "only": bool(only),
                               "secret": self.keys.lock(clean(secret, 500, "The client secret"), f"sso:{org}:{issuer}") if secret else old["secret"]}
            self._about(issuer)
        with self.store.tx() as db:
            db.execute("UPDATE orgs SET settings=? WHERE id=?", (json.dumps(settings), org))
            self.store.note(org, actor, "sso.changed", org, issuer=settings.get("sso", {}).get("issuer"))

    def closed(self, org, session, role):
        """Whether this organisation opens only through its own service. An owner can always come in another way, or nobody could repair it."""
        found = self.settings(org) or {}
        return bool(found.get("only")) and session.org != org and role != "owner" and bool(self.house.limits(org).get("sso"))

    def _about(self, issuer):
        """The description that the service publishes about itself."""
        about = ask(f"{issuer}/.well-known/openid-configuration", inside=self.inside)
        if str(about.get("issuer", "")).rstrip("/") != issuer:
            raise Refused("The service calls itself by another name than the one you entered.")
        for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            check_url(about.get(key), self.inside)
        return about

    def start(self, org):
        """Where to send the browser, and the value for the cookie that ties the way back to it."""
        found = self.settings(org) if self.store.one("SELECT 1 FROM orgs WHERE id=? AND state='open'", org) else None
        if not found or not self.house.limits(org).get("sso"):
            raise Refused("This organisation has no sign-in service here.", 404)
        about, verifier, nonce = self._about(found["issuer"]), secrets.token_urlsafe(48), secrets.token_urlsafe(24)
        state = self.auth.challenge("sso", {"org": org, "verifier": verifier, "nonce": nonce})
        query = {"response_type": "code", "client_id": found["client"], "redirect_uri": self.back, "scope": "openid email profile", "state": state, "nonce": nonce,
                 "code_challenge": b64u(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256"}
        return about["authorization_endpoint"] + ("&" if "?" in about["authorization_endpoint"] else "?") + urlencode(query), state

    def finish(self, query, cookie):
        """The way back. Returns a session token."""
        state = query.get("state", "")
        if not cookie or not secrets.compare_digest(cookie, state):
            raise Refused("This sign-in was started in another browser. Start again.", 403)
        saved = self.auth.redeem(state, "sso")
        org, found = saved["org"], self.settings(saved["org"])
        if not found or not query.get("code"):
            raise Refused("The sign-in service said no.", 403)
        about = self._about(found["issuer"])
        try:
            name, secret = quote(found["client"], safe=""), quote(self.keys.unlock(found["secret"], f"sso:{org}:{found['issuer']}"), safe="")
        except ValueError:  # Our keys were lost, and with them the key to this secret.
            raise Refused("We cannot use the secret of this sign-in service any more. An owner of the organisation has to enter it again in the settings.", 503) from None
        answer = ask(about["token_endpoint"], urlencode({"grant_type": "authorization_code", "code": query["code"], "redirect_uri": self.back, "code_verifier": saved["verifier"]}).encode(),
                     {"Content-Type": "application/x-www-form-urlencoded", "Authorization": "Basic " + base64.b64encode(f"{name}:{secret}".encode()).decode()}, self.inside)
        claims = claims_of(answer.get("id_token"), (found["issuer"],), found["client"], saved["nonce"], ask(about["jwks_uri"], inside=self.inside))
        address = email(claims.get("email"))
        if claims.get("email_verified") is False or address.split("@")[1] not in found["domains"]:
            raise Refused("This address does not belong to the organisation.", 403)
        person = self.house.person_by_email(address)
        if not person or not self.house.role(org, person["id"]):
            if not found["join"]:
                raise Refused("You have no chair here yet. Ask the person who manages the list.", 403)
            person = {"id": self.house.add_member(org, "scim", address, str(claims.get("name") or "")[:80])}
        return self.auth.open(person["id"], f"sso:{org}")


def claims_of(token, issuers, client, nonce, keys):
    """Check an ID token: the signature, who made it, for whom, for which request and until when. Returns what it says."""
    try:
        head, body, signature = token.split(".")
        header, claims = loads(unb64u(head)), loads(unb64u(body))
        fits = [key for key in keys["keys"] if key.get("kid") == header.get("kid") and key.get("use", "sig") == "sig"]
        _verify(fits[0], header.get("alg"), unb64u(signature), f"{head}.{body}".encode())
        clock, audience = now().timestamp(), claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
        good = (claims["iss"].rstrip("/") in issuers and client in audience and (len(audience) == 1 or claims.get("azp") == client)
                and (nonce is None or claims.get("nonce") == nonce) and clock < claims["exp"] + 60 and clock > claims["iat"] - 300)
    except (AttributeError, KeyError, IndexError, TypeError, ValueError, InvalidSignature):
        good = False
    if not good:
        raise Refused("The answer of the sign-in service did not pass our checks.", 403)
    return claims


def _verify(key, alg, signature, data):
    """Check a signature against a JSON Web Key. The key decides which method is allowed."""
    def number(name):
        return int.from_bytes(unb64u(key[name]), "big")
    if key["kty"] == "RSA" and alg in ("RS256", "PS256"):
        public = rsa.RSAPublicNumbers(number("e"), number("n")).public_key()
        if public.key_size < 2048:
            raise ValueError("This key is too short.")
        public.verify(signature, data, padding.PKCS1v15() if alg == "RS256" else padding.PSS(padding.MGF1(hashes.SHA256()), 32), hashes.SHA256())
    elif key["kty"] == "EC" and key.get("crv") == "P-256" and alg == "ES256" and len(signature) == 64:
        ec.EllipticCurvePublicNumbers(number("x"), number("y"), ec.SECP256R1()).public_key().verify(
            encode_dss_signature(int.from_bytes(signature[:32], "big"), int.from_bytes(signature[32:], "big")), data, ec.ECDSA(hashes.SHA256()))
    elif key["kty"] == "OKP" and key.get("crv") == "Ed25519" and alg == "EdDSA":
        ed25519.Ed25519PublicKey.from_public_bytes(unb64u(key["x"])).verify(signature, data)
    else:
        raise ValueError("Not a method that we accept.")
