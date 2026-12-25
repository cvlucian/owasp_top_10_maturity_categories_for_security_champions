"""One way to write JSON down, so that two machines get the same bytes and the same digest.

`jcs` follows RFC 8785 for everything this project signs. Fractions are refused on purpose:
nothing we sign needs them, and number formatting is where implementations disagree.
"""

import base64
import hashlib
import json
import re

SURROGATE = re.compile(r"[\ud800-\udfff]|\\u[dD][89a-fA-F]")
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _text(value):
    value.encode("utf-8")  # A lone surrogate has no UTF-8 form and raises here.
    return json.dumps(value, ensure_ascii=False)


def _write(value, out):
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, str):
        out.append(_text(value))
    elif isinstance(value, int):
        if abs(value) > 9007199254740991:
            raise ValueError("Numbers above 2^53 - 1 have no safe JSON form.")
        out.append(str(value))
    elif isinstance(value, (list, tuple)):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _write(item, out)
        out.append("]")
    elif isinstance(value, dict):
        out.append("{")
        if any(not isinstance(key, str) for key in value):
            raise ValueError("Object keys must be text.")
        for index, key in enumerate(sorted(value, key=lambda k: k.encode("utf-16-be"))):
            if index:
                out.append(",")
            out.append(_text(key) + ":")
            _write(value[key], out)
        out.append("}")
    else:
        raise ValueError(f"No canonical form for {type(value).__name__}.")


def jcs(value):
    out = []
    _write(value, out)
    return "".join(out).encode("utf-8")


def digest(value):
    """The name of a piece of content: the hash of its canonical form."""
    raw = value if isinstance(value, bytes) else jcs(value)
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def b64u(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64u(text):
    if not isinstance(text, str) or len(text) % 4 == 1:
        raise ValueError("Not base64url.")
    return base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)


def b58(raw):
    number = int.from_bytes(raw, "big")
    out = ""
    while number:
        number, rest = divmod(number, 58)
        out = ALPHABET[rest] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def unb58(text):
    number = 0
    for char in text:
        place = ALPHABET.find(char)
        if place < 0:
            raise ValueError("Not base58.")
        number = number * 58 + place
    body = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return b"\0" * (len(text) - len(text.lstrip("1"))) + body


def loads(raw, limit=2_000_000):
    """Read JSON from outside. Refuses doubled keys, NaN, text that is not Unicode and oversized input."""
    if len(raw) > limit:
        raise ValueError("Too large.")

    def pairs(items):
        seen = {}
        for key, value in items:
            if key in seen:
                raise ValueError(f"The key {key!r} appears twice.")
            seen[key] = value
        return seen

    def constant(name):
        raise ValueError(f"{name} is not JSON.")

    try:
        text = raw if isinstance(raw, str) else str(raw, "utf-8-sig")
        value = json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
        if SURROGATE.search(text):  # Half a character has no UTF-8 form. Later it would break whoever writes it down.
            json.dumps(value, ensure_ascii=False).encode("utf-8")
        return value
    except RecursionError:
        raise ValueError("Nested too deeply.") from None
    except UnicodeError:
        raise ValueError("The text is not valid UTF-8.") from None
