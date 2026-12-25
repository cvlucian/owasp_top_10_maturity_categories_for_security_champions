"""The academy's signing keys.

`badge` signs certificates and licences (Ed25519).
`book` signs the prompt book, the public log of every teacher edition. Each entry carries two
signatures: Ed25519 and ML-DSA-65 (FIPS 204), so the log stays checkable if one of them breaks.
`vault` encrypts the few secrets that customers give us.

The keys have a number. A change of keys counts it up. Then the book is signed again as a whole, and
the old public key for certificates stays on the list, so that older certificates can still be checked.
For our own checks, the file also remembers every former public key and how far the records went when it
was replaced.
"""

import functools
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
    def __init__(self, doc, did, path):
        self.path = pathlib.Path(path)
        self.badge, self.book = (ed25519.Ed25519PrivateKey.from_private_bytes(unb64u(doc[name])) for name in ("badge", "book"))
        self.book_pq = mldsa.MLDSA65PrivateKey.from_seed_bytes(unb64u(doc["book_pq"]))
        self.number, self.past, self.trial = doc["number"], doc.get("past", []), bool(doc.get("trial"))
        self.did, self.badge_id = did, f"{did}#badge-{self.number}"
        self.own = {  # Our public keys of today, by name.
            f"badge-{self.number}": "z" + b58(ED_PREFIX + self.badge.public_key().public_bytes_raw()),
            f"book-{self.number}": "z" + b58(ED_PREFIX + self.book.public_key().public_bytes_raw()),
            f"book-pq-{self.number}": "z" + b58(PQ_PREFIX + self.book_pq.public_key().public_bytes_raw()),
        }
        vault = unb64u(doc["vault"])
        self.vault, self.former = AESGCM(vault), [AESGCM(unb64u(key)) for key in doc.get("former", [])]
        self.pepper = hmac.new(vault, b"network addresses", "sha256").hexdigest()  # Not in the database, so a copy of it cannot be turned back into addresses.

    # ---- making and loading

    @staticmethod
    def make(path, trial=False):
        target = Keys._folder(path) / "keys.json"
        Keys._write(target, {**Keys._fresh(), "vault": b64u(os.urandom(32)), "trial": trial, "number": 1, "past": [], "former": []})
        return target

    @staticmethod
    def _folder(path):
        path = pathlib.Path(path)
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(path, 0o700)
        return path

    @staticmethod
    def _fresh():
        return {"badge": b64u(ed25519.Ed25519PrivateKey.generate().private_bytes_raw()), "book": b64u(ed25519.Ed25519PrivateKey.generate().private_bytes_raw()),
                "book_pq": b64u(mldsa.MLDSA65PrivateKey.generate().private_bytes_raw())}

    @staticmethod
    def _write(target, doc):
        handle = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w") as out:
            json.dump(doc, out, indent=1)
            out.flush()
            os.fsync(handle)

    @classmethod
    def prepare(cls, path, did, heads, stolen=False, lost=0):
        """New signing keys in a file beside the old one. `heads` says how far the records went with the old keys. A stolen key comes off the
        list, and the vault gets a new key as well. `lost` is the number of the old keys when their file is gone."""
        folder = cls._folder(path)
        doc = {"number": lost, "past": [], "former": []} if lost else json.loads((folder / "keys.json").read_text())
        doc.setdefault("past", []).append({"number": doc["number"], "keys": {} if lost else cls(doc, did, path).own, "stolen": bool(stolen), **heads})
        if stolen:
            doc.update(former=doc.get("former", []) + ([] if lost else [doc["vault"]]), vault=b64u(os.urandom(32)))
        doc.update(cls._fresh(), number=doc["number"] + 1, trial=False)
        (folder / "keys.new").unlink(missing_ok=True)
        cls._write(folder / "keys.new", doc)
        return cls(doc, did, path)

    @staticmethod
    def adopt(path):
        """Put the prepared keys in the place of the old ones."""
        folder = pathlib.Path(path)
        os.replace(folder / "keys.new", folder / "keys.json")
        handle = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(handle)
        finally:
            os.close(handle)
        return folder / "keys.json"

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
        return cls(json.loads(target.read_text()), did, path)

    # ---- the vault: secrets of customers that we have to use, such as the one for their sign-in service

    def lock(self, text, purpose):
        nonce = os.urandom(12)
        return b64u(nonce + self.vault.encrypt(nonce, text.encode(), purpose.encode()))

    def unlock(self, text, purpose):
        raw = unb64u(text)
        for vault in (self.vault, *self.former):
            try:
                return vault.decrypt(raw[:12], raw[12:], purpose.encode()).decode()
            except InvalidTag:
                pass
        raise ValueError("This secret was locked for another purpose or with other keys.")

    # ---- public side

    def multikeys(self):
        """The keys that count for others: ours of today, and former ones for certificates. A stolen key takes all before it along."""
        former = {}
        for item in self.past:
            name = f"badge-{item['number']}"
            former = {} if item["stolen"] else {**former, name: item["keys"][name]}
        return {**former, **self.own}

    def did_document(self, site, all_former=False):
        """Who we are and which keys count. With `all_former` also the keys that do not count any more, for our own checks only."""
        known = {**{name: value for item in self.past if all_former for name, value in item["keys"].items()}, **self.multikeys()}
        methods = [{"id": f"{self.did}#{name}", "type": "Multikey", "controller": self.did, "publicKeyMultibase": value} for name, value in known.items()]
        return {
            "@context": ["https://www.w3.org/ns/did/v1", "https://w3id.org/security/multikey/v1"],
            "id": self.did,
            "verificationMethod": methods,
            "assertionMethod": [method["id"] for method in methods],
            "service": [{"id": f"{self.did}#promptbook", "type": "PromptBook", "serviceEndpoint": f"{site}/promptbook.json"}],
        }

    def jwk(self):
        return {"kty": "OKP", "crv": "Ed25519", "x": b64u(self.badge.public_key().public_bytes_raw()),
                "kid": self.badge_id, "use": "sig", "alg": "EdDSA"}

    # ---- signing

    def renew(self, store):
        """Somebody may have changed the keys while this program runs. Then the new ones are loaded. Call it before signing, inside the transaction."""
        if store.meta("keys") not in (None, str(self.number)):
            fresh = Keys.load(self.path, self.did)
            if store.meta("keys") != str(fresh.number):
                raise RuntimeError("The keys in keys.json do not belong to this database. Start the program again to see why.")
            self.__dict__.update(fresh.__dict__)

    def sign_book(self, entry):
        raw = jcs(entry)
        return [
            {"key": f"{self.did}#book-{self.number}", "alg": "Ed25519", "value": b64u(self.book.sign(raw))},
            {"key": f"{self.did}#book-pq-{self.number}", "alg": "ML-DSA-65", "value": b64u(self.book_pq.sign(raw))},
        ]

    def jws(self, payload, header=None):
        """A detached-style JWS (RFC 7515) over bytes. Returns the protected header and the signature."""
        protected = b64u(jcs({"alg": "EdDSA", "typ": "JOSE", "kid": self.badge_id, **(header or {})}))
        signature = self.badge.sign(protected.encode() + b"." + b64u(payload).encode())
        return protected, b64u(signature)


@functools.lru_cache(64)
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
