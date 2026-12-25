"""The academy's signing keys.

`badge` signs certificates and licences (Ed25519).
`book` signs the prompt book, the public log of every teacher edition. Each entry carries two
signatures: Ed25519 and ML-DSA-65 (FIPS 204), so the log stays checkable if one of them breaks.
`vault` encrypts the few secrets that customers give us.
"""

import hmac
import json
import os
import pathlib
import stat

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .canon import b58, b64u, digest, jcs, unb58, unb64u

ED_PREFIX = b"\xed\x01"
PQ_PREFIX = b"\x91\x24"  # multicodec mldsa-65-pub, 0x1211 as a varint


class Keys:
    def __init__(self, badge, book, book_pq, did, trial=False, vault=None):
        self.badge, self.book, self.book_pq = badge, book, book_pq
        vault = vault or os.urandom(32)
        self.vault = AESGCM(vault)
        self.pepper = hmac.new(vault, b"network addresses", "sha256").hexdigest()  # Not in the database, so a copy of it cannot be turned back into addresses.
        self.did, self.trial = did, trial

    # ---- making and loading

    @staticmethod
    def make(path, trial=False):
        path = pathlib.Path(path)
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(path, 0o700)
        target = path / "keys.json"
        doc = {
            "badge": b64u(ed25519.Ed25519PrivateKey.generate().private_bytes_raw()),
            "book": b64u(ed25519.Ed25519PrivateKey.generate().private_bytes_raw()),
            "book_pq": b64u(mldsa.MLDSA65PrivateKey.generate().private_bytes_raw()),
            "vault": b64u(os.urandom(32)),
            "trial": trial,
        }
        handle = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w") as out:
            json.dump(doc, out, indent=1)
        return target

    @classmethod
    def load(cls, path, did, create_trial=False):
        target = pathlib.Path(path) / "keys.json"
        if not target.exists():
            if not create_trial:
                raise SystemExit(f"No signing keys in {path}. Create them with: securifu keys new --dir {path}")
            cls.make(path, trial=True)
        mode = stat.S_IMODE(target.stat().st_mode)
        if mode & 0o077:
            raise SystemExit(f"{target} is readable by others. Run: chmod 600 {target}")
        doc = json.loads(target.read_text())
        return cls(
            ed25519.Ed25519PrivateKey.from_private_bytes(unb64u(doc["badge"])),
            ed25519.Ed25519PrivateKey.from_private_bytes(unb64u(doc["book"])),
            mldsa.MLDSA65PrivateKey.from_seed_bytes(unb64u(doc["book_pq"])),
            did, bool(doc.get("trial")), unb64u(doc["vault"]))

    # ---- the vault: secrets of customers that we have to use, such as the one for their sign-in service

    def lock(self, text, purpose):
        nonce = os.urandom(12)
        return b64u(nonce + self.vault.encrypt(nonce, text.encode(), purpose.encode()))

    def unlock(self, text, purpose):
        raw = unb64u(text)
        try:
            return self.vault.decrypt(raw[:12], raw[12:], purpose.encode()).decode()
        except InvalidTag:
            raise ValueError("This secret was locked for another purpose or with other keys.") from None

    # ---- public side

    def multikeys(self):
        return {
            "badge-1": "z" + b58(ED_PREFIX + self.badge.public_key().public_bytes_raw()),
            "book-1": "z" + b58(ED_PREFIX + self.book.public_key().public_bytes_raw()),
            "book-pq-1": "z" + b58(PQ_PREFIX + self.book_pq.public_key().public_bytes_raw()),
        }

    def did_document(self, site):
        methods = [{"id": f"{self.did}#{name}", "type": "Multikey", "controller": self.did, "publicKeyMultibase": value}
                   for name, value in self.multikeys().items()]
        return {
            "@context": ["https://www.w3.org/ns/did/v1", "https://w3id.org/security/multikey/v1"],
            "id": self.did,
            "verificationMethod": methods,
            "assertionMethod": [method["id"] for method in methods],
            "service": [{"id": f"{self.did}#promptbook", "type": "PromptBook", "serviceEndpoint": f"{site}/promptbook.json"}],
        }

    def jwk(self):
        return {"kty": "OKP", "crv": "Ed25519", "x": b64u(self.badge.public_key().public_bytes_raw()),
                "kid": f"{self.did}#badge-1", "use": "sig", "alg": "EdDSA"}

    # ---- signing

    def sign_book(self, entry):
        raw = jcs(entry)
        return [
            {"key": f"{self.did}#book-1", "alg": "Ed25519", "value": b64u(self.book.sign(raw))},
            {"key": f"{self.did}#book-pq-1", "alg": "ML-DSA-65", "value": b64u(self.book_pq.sign(raw))},
        ]

    def jws(self, payload, header=None):
        """A detached-style JWS (RFC 7515) over bytes. Returns the protected header and the signature."""
        protected = b64u(jcs({"alg": "EdDSA", "typ": "JOSE", "kid": f"{self.did}#badge-1", **(header or {})}))
        signature = self.badge.sign(protected.encode() + b"." + b64u(payload).encode())
        return protected, b64u(signature)


def public_key(multikey):
    """Turn a did:web multikey back into a public key object."""
    if not multikey.startswith("z"):
        raise ValueError("Expected a base58 multikey.")
    raw = unb58(multikey[1:])
    if raw.startswith(ED_PREFIX) and len(raw) == 34:
        return ed25519.Ed25519PublicKey.from_public_bytes(raw[2:])
    if raw.startswith(PQ_PREFIX) and len(raw) == 1954:
        return mldsa.MLDSA65PublicKey.from_public_bytes(raw[2:])
    raise ValueError("Unknown kind of key.")


def verify(multikey, signature, raw):
    try:
        public_key(multikey).verify(signature, raw)
        return True
    except (InvalidSignature, ValueError):
        return False


def book_keys(did_document):
    """The keys that may sign the prompt book: their names and the keys as text."""
    return {method["id"]: method["publicKeyMultibase"] for method in did_document["verificationMethod"] if method["id"].startswith(f"{did_document['id']}#book-")}


def fingerprint(did_document):
    """A short name for the keys of a prompt book. Whoever knows it notices when somebody swaps the keys."""
    return digest(sorted(book_keys(did_document).values()))


def verify_book_entry(entry, signatures, did_document):
    """Both signatures have to be there and have to be right. The key says which kind it is, never the label beside it."""
    known, raw, good = book_keys(did_document), jcs(entry), set()
    for item in signatures:
        text = known.get(item.get("key"))
        if text and verify(text, unb64u(item["value"]), raw):
            good.add("ML-DSA-65" if isinstance(public_key(text), mldsa.MLDSA65PublicKey) else "Ed25519")
    return good == {"Ed25519", "ML-DSA-65"}
