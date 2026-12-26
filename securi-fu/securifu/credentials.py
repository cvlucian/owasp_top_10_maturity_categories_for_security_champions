"""Certificates for people and licences for agents.

Both are Open Badges 3.0 credentials in the W3C Verifiable Credentials 2.0 format, signed with the
`eddsa-jcs-2022` cryptosuite. A licence also names the exact build of the agent that took the exam.
"""

import gzip
import hashlib
import json
import secrets
import uuid

from . import stage
from .canon import b58, b64u, digest, jcs, unb58, unb64u
from .keys import public_key
from .store import stamp

VC = "https://www.w3.org/ns/credentials/v2"
OB = "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json"
LIST_SIZE = 131072


def context(site):
    """Our own terms, published at /ns/v1."""
    base = f"{site}/ns#"
    text = "http://www.w3.org/2001/XMLSchema#string"
    return {"@context": {"@protected": True,
                         "agentBuild": {"@id": base + "agentBuild", "@type": text},
                         "teacherEdition": {"@id": base + "teacherEdition", "@type": "http://www.w3.org/2001/XMLSchema#integer"},
                         "teacherContent": {"@id": base + "teacherContent", "@type": text},
                         "playDigest": {"@id": base + "playDigest", "@type": text}}}


def _hash(document, proof):
    return hashlib.sha256(jcs(proof)).digest() + hashlib.sha256(jcs(document)).digest()


def sign(document, keys, created=None):
    proof = {"@context": document["@context"], "type": "DataIntegrityProof", "cryptosuite": "eddsa-jcs-2022",
             "created": created or stamp(), "verificationMethod": keys.badge_id, "proofPurpose": "assertionMethod"}
    value = keys.badge.sign(_hash(document, proof))
    return {**document, "proof": {**proof, "proofValue": "z" + b58(value)}}


def sign_again(document, keys):
    """The same certificate with a new signature."""
    return sign({key: value for key, value in document.items() if key != "proof"}, keys, document["proof"]["created"])


def verify(document, did_document):
    """Check the signature of a credential against the issuer's published keys. Returns problems."""
    if not isinstance(document, dict) or not isinstance(document.get("proof"), dict):
        return ["There is no signature."]
    proof = dict(document["proof"])
    value = proof.pop("proofValue", "")
    body = {key: item for key, item in document.items() if key != "proof"}
    method = next((m for m in did_document["verificationMethod"] if m["id"] == proof.get("verificationMethod")), None)
    issuer = body.get("issuer")
    issuer = issuer.get("id") if isinstance(issuer, dict) else issuer
    bad = []
    if proof.get("type") != "DataIntegrityProof" or proof.get("cryptosuite") != "eddsa-jcs-2022":
        return ["The signature has a type that we do not use."]
    if proof.get("proofPurpose") != "assertionMethod":
        bad.append("The signature was made for another purpose.")
    if issuer != did_document["id"]:
        bad.append("The issuer is not this academy.")
    if not method or method["id"] not in did_document.get("assertionMethod", []):
        return bad + ["The key is not one of the academy's keys."]
    whole, part = body.get("@context"), proof.get("@context")
    if not isinstance(whole, list) or not isinstance(part, list) or whole[:len(part)] != part:
        bad.append("The signature covers another context.")
    try:
        public_key(method["publicKeyMultibase"]).verify(unb58(value[1:]) if value.startswith("z") else b"", _hash(body, proof))
    except Exception:  # Any failure here means the same thing to the reader.
        bad.append("The signature does not match the content. Something was changed.")
    return bad


def sealed_play(row, play):
    """One finished exam as it goes into the evidence. Its digest is part of the certificate, so nobody can put another exam behind it."""
    return {"teacher": row["teacher"], "edition": row["edition"], "content": row["content"], "shared": play["shared"], "kind": row["kind"], "agent": bool(row["agent"]), "build": row["build"],
            "rules": play["rules"], "seed": play["seed"], "opened": play["opened"], "moves": play["moves"], "began": row["created"], "finished": row["finished"], "result": stage.result(play)}


def _place(site, slot):
    """Where the public list says whether a certificate was withdrawn."""
    return f"{site}/status/{slot // LIST_SIZE + 1}", str(slot % LIST_SIZE)


def _holder(site, chair):
    """A name for the chair of the holder that says nothing about who sits there."""
    return "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"{site}/chair/{chair}"))


def fits(document, site, row, play):
    """Whether a certificate says the same as its row in the table and as the exam behind it."""
    subject, status = document["credentialSubject"], document["credentialStatus"]
    says = (document["id"], document["validFrom"], document["validUntil"], subject["id"], subject["achievement"]["id"], subject["teacherEdition"], subject.get("agentBuild"),
            status["statusListCredential"], status["statusListIndex"], subject["playDigest"])
    return bool(play) and says == (f"{site}/c/{row['id']}", row["issued"], row["until"], _holder(site, row["chair"]), f"{site}/faculty/{row['teacher']}#exam", row["edition"], row["build"],
                                   *_place(site, row["slot"]), digest(sealed_play(play, json.loads(play["state"]))))


def badge(site, keys, teacher, sealed, *, credential_id, chair, person=None, issued, until, slot, label=None):
    """Build and sign the credential for one passed exam. `label` says what the teacher trains."""
    kind, topic = (label["kind"]["name"], label["subject"]) if label else ("Security", teacher["title"])
    result, (status, place) = sealed["result"], _place(site, slot)
    subject = {"id": _holder(site, chair["id"]), "type": ["AchievementSubject"]}
    if person and person["email"]:
        salt = secrets.token_hex(8)
        hashed = hashlib.sha256((person["email"] + salt).encode()).hexdigest()
        subject["identifier"] = [{"type": "IdentityObject", "hashed": True, "identityHash": "sha256$" + hashed, "identityType": "emailAddress", "salt": salt}]
    agent = chair["kind"] == "agent"
    subject["achievement"] = {
        "id": f"{site}/faculty/{teacher['id']}#exam", "type": ["Achievement"], "achievementType": "Assessment",
        "name": f"{topic} · {kind}", "description": f"{teacher['goal']} Examined by {teacher['name']}, a teacher of Securi Fu.", "fieldOfStudy": kind, "tag": [kind, topic, *teacher["knows"]],
        "criteria": {"id": f"{site}/exam", "narrative": f"Six requests under pressure. At least {result['needed']} right decisions, no harmful go-ahead and "
                                                        "no decision without opening the record behind it."}}
    if agent:
        subject["agentBuild"] = sealed["build"]
    subject.update(teacherEdition=sealed["edition"], teacherContent=sealed["content"], playDigest=digest(sealed))
    document = {
        "@context": [VC, OB, f"{site}/ns/v1"], "id": f"{site}/c/{credential_id}", "type": ["VerifiableCredential", "OpenBadgeCredential"],
        "name": f"{'Agent licence' if agent else 'Certificate'} · {topic}",
        "description": "This shows how one exam went on one day. It gives no permissions." + (" It counts only for this build of the agent." if agent else ""),
        "issuer": {"id": keys.did, "type": ["Profile"], "name": "Securi Fu · The Empty Chair", "url": site},
        "validFrom": issued, "validUntil": until, "credentialSubject": subject,
        "evidence": [{"id": f"{site}/c/{credential_id}/evidence.json", "type": ["Evidence"], "name": "The sealed play",
                      "narrative": f"{result['right']} of {result['of']} decisions right. The play can be replayed from its seed."}],
        "credentialStatus": {"id": f"{status}#{place}", "type": "BitstringStatusListEntry", "statusPurpose": "revocation", "statusListIndex": place, "statusListCredential": status},
    }
    return sign(document, keys, issued)


def status_list(site, keys, number, revoked):
    """The public list of withdrawn credentials. A position says nothing about who holds it."""
    bits = bytearray(LIST_SIZE // 8)
    for slot in revoked:
        if slot // LIST_SIZE + 1 == number:
            place = slot % LIST_SIZE
            bits[place // 8] |= 128 >> place % 8
    return sign({
        "@context": [VC], "id": f"{site}/status/{number}", "type": ["VerifiableCredential", "BitstringStatusListCredential"],
        "issuer": keys.did, "validFrom": stamp(),
        "credentialSubject": {"id": f"{site}/status/{number}#list", "type": "BitstringStatusList", "statusPurpose": "revocation",
                              "encodedList": "u" + b64u(gzip.compress(bytes(bits), mtime=0))},
    }, keys)


def is_revoked(status_credential, index):
    raw = gzip.decompress(unb64u(status_credential["credentialSubject"]["encodedList"][1:]))
    return bool(raw[index // 8] & (128 >> index % 8))
