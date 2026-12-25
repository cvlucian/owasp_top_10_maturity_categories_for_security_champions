"""Takes a PDF apart for Titania: the letters on its pages, which of them people do not see, and the texts beside the pages.

It knows what usual programs write today, and it names what it cannot read. A PDF is a list of numbered objects.
Here a name is bytes with a slash, a number or a text is bytes as they stand in the file, and an int points to the
object with this number. A page is a list of commands, and every command stands behind the values that it needs.
"""

import base64
import contextlib
import functools
import itertools
import math
import re
import unicodedata
import zlib

from .common import CannotRun, TooLong, decoded, plain
from .papers import LARGE, WHITE, Aside, near

EVENT = re.compile(rb"(?<!\d)(\d{1,9})\s+\d{1,5}\s+obj(?![a-z])|>>\s*stream\r?\n?|endstream|endobj")
TOKEN = re.compile(rb"\((?:[^\\()]|\\.)*+\)|<(?!<)[^>]*+>|/[^\s()<>\[\]{}/%]*+|[+-]?(?:\d{1,20}(?:\.\d{0,20})?|\.\d{1,20})|[A-Za-z'\"][A-Za-z0-9*]*+|[\[\](]|<<|>>|%[^\r\n]*+", re.S)
BRACKET, ESCAPE, PICTURE = re.compile(rb"\\.|[()]", re.S), re.compile(rb"\\(?:([0-7]{1,3})|\r?\n|(.))", re.S), re.compile(rb"\sEI(?=\s|$)")
CODE = r"\s*+<[0-9A-Fa-f\s]*+>"
CHARS, RANGES = (re.compile(rf"(?:{item})*+\s*+".encode()) for item in (CODE * 2, rf"{CODE * 2}(?:{CODE}|\s*+\[(?:{CODE})*+\s*+\])"))
NAMES = "space exclam quotedbl numbersign dollar percent ampersand quotesingle parenleft parenright asterisk plus comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal greater question at"
SIGNS = {**dict(zip(NAMES.split(), map(chr, range(32, 65)), strict=True)), "underscore": "_", "bar": "|", "quoteright": "’", "quoteleft": "‘", "quotedblleft": "“", "quotedblright": "”", "endash": "–", "emdash": "—", "bullet": "•", "germandbls": "ß", "oslash": "ø", "Oslash": "Ø", "ae": "æ", "AE": "Æ", **{name: name for name in ("ff", "fi", "fl", "ffi", "ffl")}}
ACCENTS = {"grave": "\u0300", "acute": "\u0301", "circumflex": "\u0302", "tilde": "\u0303", "macron": "\u0304", "breve": "\u0306", "dotaccent": "\u0307", "dieresis": "\u0308", "ring": "\u030a", "hungarumlaut": "\u030b", "caron": "\u030c", "cedilla": "\u0327", "ogonek": "\u0328"}
USUAL, ONE = {code: bytes([code]).decode("cp1252", "ignore") for code in range(32, 256)}, (1, 0, 0, 1, 0, 0)
SETTINGS = {b"TL": "lead", b"Tr": "mode", b"Tz": "wide", b"Tc": "apart", b"Tw": "words"}
START = {"ink": (0, 0, 0), "space": None, "alpha": 1, "matrix": ONE, "clip": None, "line": ONE, "place": ONE, "font": (1, USUAL, {}, None, True), "size": 12, "lead": 0, "mode": 0, "wide": 100, "apart": 0, "words": 0}


def _tokens(body):
    """The tokens of a stream and where each one ends. A text can hold more brackets."""
    at = 0
    while match := TOKEN.search(body, at):
        token, at = match[0], match.end()
        if token == b"(":
            depth = 1
            while depth:
                step = BRACKET.search(body, at)
                if not step:
                    raise CannotRun("One of its texts has no end.")
                depth, at = depth + (step[0] == b"(") - (step[0] == b")"), step.end()
            token = body[match.start():at]
        elif token[:1] == b"/" and b"#" in token:
            token = re.sub(rb"#([0-9A-Fa-f]{2})", lambda code: bytes.fromhex(code[1].decode()), token)
        if token[:1] != b"%":
            yield token, at


def _value(body, texts=None):
    """The first value in some bytes. With a list it goes on to the end, and every text on the way goes into the list as well."""
    stack = [[]]
    for token, _ in _tokens(body):
        top = stack[-1]
        if token in (b"<<", b"["):
            stack.append([])
        elif token in (b">>", b"]"):
            if len(stack) > 1:
                stack.pop()
                stack[-1].append(top if token == b"]" else {key: value for key, value in zip(top[::2], top[1::2]) if isinstance(key, bytes)})
        elif token == b"R" and len(top) > 1 and isinstance(top[-2], bytes) and top[-2].isdigit():
            top[-2:] = [int(top[-2])]
        else:
            top.append(token)
            if texts is not None and token[:1] in b"(<" and len(token) > 3:
                texts.append(token)
        if texts is None and stack[0]:
            break
    return stack[0][0] if stack[0] else None


def _written(token):
    """Whether this token is a text."""
    return token[:1] in (b"(", b"<") and token != b"<<"


def _bytes(token):
    """The bytes of a text that is written as (text) or as <hex>."""
    if token[:1] == b"<":
        digits = re.sub(rb"[^0-9A-Fa-f]", b"", token).decode()
        return bytes.fromhex(digits + "0" * (len(digits) % 2))
    letters = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
    return ESCAPE.sub(lambda match: bytes([int(match[1], 8) & 255]) if match[1] else letters.get(match[2], match[2] or b""), token[1:-1])


def _words(token):
    """A text in the properties of a document."""
    raw = _bytes(token)
    return raw.decode("utf-16" if raw[:2] in (b"\xfe\xff", b"\xff\xfe") else "utf-8", "replace").replace("\r", "\n")


def _utf16(digits):
    return _bytes(b"<" + digits + b">").rjust(2, b"\0").decode("utf-16-be", "replace")


def _letter(name):
    """The letter behind the name of a glyph, such as A, eacute, seven, f_i or uni20AC. Empty when nobody knows it."""
    out = ""
    for part in name.partition(".")[0].split("_"):
        if re.fullmatch("(?:uni|u)[0-9A-F]{4}", part):
            out += chr(int(part[-4:], 16))
        elif len(part) == 1 or part in SIGNS:
            out += SIGNS.get(part, part)
        elif part[1:] in ACCENTS:
            out += unicodedata.normalize("NFC", part[0] + ACCENTS[part[1:]])
    return out


def _times(a, b):
    """Two changes of the coordinates, one after the other."""
    return a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]


def _area(area, matrix):
    """The room that a rectangle takes after a change of the coordinates: left, bottom, right, top."""
    corners = [_times((1, 0, 0, 1, x, y), matrix)[4:] for x in area[::2] for y in area[1::2]]
    return *map(min, *corners), *map(max, *corners)


def _colour(space, numbers):
    """Red, green and blue from 0 to 255, or None when the numbers do not tell the colour."""
    kind = space[0] if isinstance(space, list) and space else space
    if kind in (b"/Separation", b"/DeviceN"):  # Here the numbers say how much ink there is.
        return (0, 0, 0) if any(numbers) else WHITE
    if kind in (b"/Indexed", b"/Pattern", b"/Lab") or len(numbers) not in (1, 3, 4):
        return None
    return tuple(255 * part for part in (numbers * 3 if len(numbers) == 1 else numbers if len(numbers) == 3 else [(1 - part) * (1 - numbers[3]) for part in numbers[:3]]))


def _objects(raw):
    """Every object: (number, whether it stands inside another one, its head, its stream or None). Commands between two objects come without a number."""
    opened, after = [], 0
    for match in itertools.chain(EVENT.finditer(raw), [None]):
        word, place = (match[0], match.start()) if match else (b"", len(raw))
        if word[:2] == b">>":
            if opened and "begin" not in opened[-1]:
                opened[-1].update(head=place + 2, begin=match.end())
            continue
        while opened:
            top = opened[-1]
            if word == b"endstream" and "begin" in top:
                top["end"] = place
                break
            if match and "begin" in top and "end" not in top:
                break  # The stream goes on, and this word stands in it.
            opened.pop()
            yield top["number"], bool(opened), raw[top["start"]:top.get("head", place)], raw[top["begin"]:top.get("end", place)] if "begin" in top else None
            after = match.end() if match else place
            if word == b"endobj":
                break
        if not opened and (not match or match[1]) and re.search(rb"T[jJ]\b", raw[after:place]):
            yield None, True, b"<<>>", raw[after:place]
        if match and match[1]:
            opened.append({"number": int(match[1]), "start": match.end()})


class Pdf:
    """Reads the objects of a file and draws its pages without a canvas."""

    def __init__(self, raw, paper):
        self.paper, self.heads, self.streams, self.every, self.fonts, self.used, self.texts, self.spots, self.size, self.row, self.known, self.lost = paper, {}, {}, [], {}, set(), [], [], 0, 0, 0, 0
        if re.search(rb"/Encrypt\s*(?:<<|\d+\s+\d+\s+R)", raw):
            raise CannotRun("It is encrypted. Save it without a password first.")
        for number, inner, head, data in _objects(raw):
            with self.care():
                self.keep(number, inner, _value(head, self.texts), data)
        ends = (_value(raw[match.end():match.end() + 5000]) for match in re.finditer(rb"\btrailer\b", raw))
        tops = [head for head in (*ends, *(head for _, head, _ in self.every)) if isinstance(head, dict)]
        self.off, shared = set(), {}
        for layers in (self.at(head[b"/OCProperties"], {}) for head in tops if b"/OCProperties" in head):
            usual = self.at(layers.get(b"/D"), {})
            self.off.update(self.at(usual.get(b"/OFF"), []), {*self.at(layers.get(b"/OCGs"), [])} - {*self.at(usual.get(b"/ON"), [])} if self.at(usual.get(b"/BaseState")) == b"/OFF" else ())
        for page in self.pages([self.at(head[b"/Root"], {}).get(b"/Pages") for head in tops if b"/Root" in head]):
            with self.care():
                resources, parts = self.at(page.get(b"/Resources"), {}), page.get(b"/Contents", [])
                shared.update(self.at(resources.get(b"/Font"), {}))
                parts = parts if isinstance(parts, int) and parts in self.streams else self.at(parts)
                box = [float(self.at(item)) for item in self.at(page.get(b"/CropBox") or page.get(b"/MediaBox"), [])]
                self.draw(b"\n".join(map(self.stream, parts if isinstance(parts, list) else [parts])), resources, {**START, "clip": _area(box, ONE) if len(box) == 4 else None})
            paper.gap()
            paper.add("\n")
            paper.again += self.by_place() + "\n\n"
        self.rest({b"/Font": shared})

    def keep(self, number, inner, head, data):
        """Write down one object. A later one replaces an earlier one. New files pack many small objects into one."""
        self.every.append((number, head, data))
        if not inner or number not in self.heads:
            self.heads[number] = head
            self.streams.pop(number, None)
            if data is not None:
                self.streams[number] = data
        if data is not None and head.get(b"/Type") == b"/ObjStm":
            body, first = self.unpacked(head, data), int(self.at(head[b"/First"]))
            numbers = [int(word) for word in body[:first].split()]
            for one, at, end in zip(numbers[::2], numbers[1::2], [*numbers[3::2], len(body)]):
                self.keep(one, inner, _value(body[first + at:first + end], self.texts), None)

    @contextlib.contextmanager
    def care(self, matters=True):
        """One damaged part does not hide the others."""
        try:
            yield
        except TooLong:
            raise
        except Exception as problem:  # noqa: BLE001  A damaged file can break in many ways.
            if matters:
                self.missing(str(problem) if isinstance(problem, CannotRun) else f"A part of it is damaged: {type(problem).__name__}, {plain(problem, 100)}.")

    def missing(self, text):
        if text not in self.paper.unread:
            self.paper.unread.append(text)

    def at(self, value, usual=None):
        """The value itself, or the object that it points to."""
        for _ in range(9):
            if isinstance(value, int):
                value = self.heads.get(value)
        return usual if value is None or isinstance(value, int) else value

    def unpacked(self, head, data):
        """The content of a stream."""
        names, rules = self.at(head.get(b"/Filter"), []), self.at(head.get(b"/DecodeParms"), [])
        if any(float(self.at(rule.get(b"/Predictor"), 1)) > 1 for rule in map(self.at, rules if isinstance(rules, list) else [rules]) if isinstance(rule, dict)):
            raise CannotRun("One of its parts is packed in a rare way.")
        for name in map(self.at, names if isinstance(names, list) else [names]):
            if name in (b"/FlateDecode", b"/Fl"):
                packer = zlib.decompressobj()
                data = packer.decompress(data, LARGE // 2)
                whole = packer.eof
            elif name in (b"/ASCII85Decode", b"/A85"):
                data, whole, _ = data.strip().removeprefix(b"<~").partition(b"~>")
                data = base64.a85decode(data)
            elif name in (b"/ASCIIHexDecode", b"/AHx"):
                data, whole, _ = data.partition(b">")
                data = _bytes(b"<" + data)
            else:
                raise CannotRun(f"One of its parts is packed in an old way ({plain(name[1:].decode('latin-1'), 40)}).")
            if not whole:
                raise CannotRun("One of its parts is cut off, or too large.")
        self.size += len(data)
        if self.size > LARGE:
            raise CannotRun("It unpacks to a size that makes no sense.")
        return data

    def stream(self, number):
        """The content of a stream that a page needs."""
        if number not in self.streams:
            raise CannotRun("One of its pages points to a part that is not there.")
        self.used.add(id(self.streams[number]))
        return self.unpacked(self.heads[number], self.streams[number])

    def pages(self, roots):
        """The pages in their order, each with what it has from the groups above it."""
        todo, seen = [(root, {}) for root in roots[-1:]], set()
        while todo:
            number, above = todo.pop()
            head = self.at(number)
            if not isinstance(head, dict):
                self.missing("One of its pages is not there.")
            elif id(head) not in seen:
                seen.add(id(head))
                head = {**above, **head}
                if b"/Kids" in head:
                    todo += [(kid, {key: head[key] for key in (b"/Resources", b"/MediaBox", b"/CropBox") if key in head}) for kid in reversed(self.at(head[b"/Kids"], []))]
                else:
                    yield head
        if not seen:
            yield from (head for head in self.heads.values() if isinstance(head, dict) and head.get(b"/Type") == b"/Page")

    def by_place(self):
        """The letters of a page from top to bottom and from left to right, because a file can draw them in any order."""
        rows, self.spots = [], sorted(self.spots, key=lambda spot: -spot[0])
        for spot in self.spots:
            if not rows or rows[-1][0][0] - spot[0] > 0.3 * spot[3]:
                rows.append([])
            rows[-1].append(spot)
        self.spots, out = [], []
        for row in rows:
            row.sort(key=lambda spot: spot[1])
            out += [" " * (at > 0 and left - row[at - 1][2] > 0.1 * height) + letters for at, (_, left, _, height, letters) in enumerate(row)] + ["\n"]
        return "".join(out)

    def rest(self, resources):
        """What stands on no page: forms, files, notes, properties, and parts that nobody uses."""
        books = {self.at(head[b"/EF"], {}).get(b"/F"): self.at(head.get(b"/UF") or head.get(b"/F")) for head in self.heads.values() if isinstance(head, dict) and b"/EF" in head}
        for number, head, data in self.every:
            if data is None or id(data) in self.used:
                continue
            head = head if isinstance(head, dict) else {}
            kind = head.get(b"/Subtype") or head.get(b"/Type")
            with self.care():
                if kind == b"/Image":
                    self.paper.aside["pictures, sounds and fonts"] += 1
                elif number in books or head.get(b"/Type") == b"/EmbeddedFile":
                    name = books.get(number)
                    self.paper.inside.append((_words(name) if isinstance(name, bytes) else "a file in it", functools.partial(self.unpacked, head, data)))
                elif kind == b"/Form":
                    self.draw(self.unpacked(head, data), self.at(head.get(b"/Resources")) or resources, START)
                    self.paper.gap()
                elif kind not in (b"/XRef", b"/ObjStm") and b"/Length1" not in head:  # A font says its length twice.
                    body, why = self.unpacked(head, data), Aside("a part of the file that no page uses")
                    self.paper.add(decoded(body) or "", why)
                    if re.search(rb"\bT[jJ]\b", body):
                        with self.care(matters=False):
                            self.draw(body, resources, START, why)
        self.paper.add("\n".join(map(_words, self.texts)), Aside("a note or a property of the document"))
        if not any(text.strip("\ufffd \n") for why, text, _ in self.paper.pieces if not isinstance(why, Aside)):
            self.missing("It shows no letters that she can read. Perhaps it is a scan.")

    def font(self, head):
        """How to read a font: bytes for each letter, letters, widths, the usual width, and whether its size says something."""
        if id(head) in self.fonts:
            return self.fonts[id(head)]
        kind, encoding, letters, widths, usual = head.get(b"/Subtype"), self.at(head.get(b"/Encoding")), {}, {}, None
        if kind == b"/Type0":
            below = self.at(self.at(head[b"/DescendantFonts"])[0])
            usual, items = float(self.at(below.get(b"/DW"), 1000)), map(self.at, self.at(below.get(b"/W"), []))
            for first in map(int, items):
                last = next(items)
                widths.update(enumerate((float(self.at(width)) for width in last), first) if isinstance(last, list) else dict.fromkeys(range(first, min(int(last), first + 65535) + 1), float(next(items))))
        else:
            scale, book = 1000 * float(self.at(self.at(head.get(b"/FontMatrix"), [b"0.001"])[0])), self.at(head.get(b"/FontDescriptor"), {})
            widths = dict(enumerate((float(self.at(width)) * scale for width in self.at(head.get(b"/Widths"), [])), int(self.at(head.get(b"/FirstChar"), 0))))
            base, names = (encoding.get(b"/BaseEncoding"), self.at(encoding.get(b"/Differences"), [])) if isinstance(encoding, dict) else (encoding, [])
            if b"/FontFile" in book and not encoding:  # The program of the font can say which letters it draws.
                names = [item for match in re.finditer(rb"dup\s{1,9}(\d{1,3})\s{0,9}(/[^\s/]{1,60})\s{1,9}put", self.stream(book[b"/FontFile"])) for item in match.groups()]
            if encoding or names or not {b"/FontFile", b"/FontFile2", b"/FontFile3"} & {*book} and kind != b"/Type3":
                letters = {code: bytes([code]).decode("mac_roman") for code in range(32, 256)} if base == b"/MacRomanEncoding" else {**USUAL}
            code = 0
            for item in map(self.at, names):
                if item[:1] == b"/":
                    letters[code], code = _letter(item[1:].decode("latin-1")), code + 1
                else:
                    code = int(item)
        if isinstance(head.get(b"/ToUnicode"), int):
            table = self.stream(head[b"/ToUnicode"])
            chars, ranges = ([part.partition(b"endbf")[0] for part in table.split(word)[1:]] for word in (b"beginbfchar", b"beginbfrange"))
            if not all(map(CHARS.fullmatch, chars)) or not all(map(RANGES.fullmatch, ranges)):
                self.missing("The list of letters of one of its fonts is damaged.")
            for part in chars:
                codes = re.findall(rb"<([0-9A-Fa-f\s]*)>", part)
                letters.update((int(code, 16), _utf16(text)) for code, text in zip(codes[::2], codes[1::2]))
            for part in ranges:
                for low, high, text, several in re.findall(rb"<([0-9A-Fa-f]{1,8})>\s*<([0-9A-Fa-f]{1,8})>\s*(?:<([0-9A-Fa-f\s]*)>|\[([^\]]*)\])", part):
                    low, start, texts = int(low, 16), _utf16(text), [_utf16(item) for item in re.findall(rb"<([0-9A-Fa-f\s]*)>", several)]
                    letters.update(enumerate(texts, low) if several else ((low + step, start[:-1] + chr(min(ord(start[-1]) + step, 0x10FFFF))) for step in range(min(int(high, 16) - low + 1, 65536))))
        self.fonts[id(head)] = 2 if kind == b"/Type0" else 1, letters, widths, usual, kind != b"/Type3"
        return self.fonts[id(head)]

    def away(self, layer):
        """Whether a layer is switched off. A group names its layers."""
        some = self.at(layer, {}).get(b"/OCGs")
        return bool(self.off & {layer, *(some if isinstance(some, list) else [some])})

    def draw(self, body, resources, state, why="", depth=0):
        """Go through the commands of a page and write down its letters."""
        if not depth:
            self.boxes, self.layers, self.end = [], [], None
        if depth > 20:
            raise CannotRun("Its drawing commands make no sense.")
        state, saved, stack, path, clip, small, skip, inside, last = dict(state), [], [], [], False, False, 0, False, body.rfind(b"]")

        def named(group, name):
            value = self.at(resources.get(group), {}).get(name)
            if value is None and not why:
                self.missing("One of its pages points to a part that is not there.")
            return value
        for token, end in itertools.chain(_tokens(body), [(b"end", math.inf)]):
            if end <= skip:
                continue
            if token in (b"[", b"]"):
                inside = token == b"[" and end <= last
            if end < math.inf and (inside or not (token[:1].isalpha() or token in (b"'", b'"'))):  # A word in a list is no command.
                stack.append(token)
                if len(stack) > 100_000:
                    raise CannotRun("Its drawing commands make no sense.")
                continue
            if token in (b"Tj", b"TJ", b"'", b'"'):
                if token in (b"'", b'"'):
                    state["line"] = state["place"] = _times((1, 0, 0, 1, 0, -state["lead"]), state["line"])
                first = 0 if token == b"TJ" else max((at for at, item in enumerate(stack) if _written(item)), default=0)
                self.show(stack[first:], state, why)
                stack = stack[:first]
            numbers = [float(item) for item in stack if item[:1] in b"+-.0123456789"]
            for item in filter(_written, stack):  # Every text counts, also one that no command shows.
                self.paper.add(_words(item) + "\n", Aside("a text that stands beside the letters"))
            if token in (b"m", b"l", b"c", b"v", b"y", b"re"):
                points = (*numbers[:2], numbers[0] + numbers[2], numbers[1] + numbers[3]) if token == b"re" else numbers
                area = min(points[::2]), min(points[1::2]), max(points[::2]), max(points[1::2])
                if token in (b"m", b"re") or not path:
                    path.append(area)
                else:
                    path[-1] = min(area[0], path[-1][0]), min(area[1], path[-1][1]), max(area[2], path[-1][2]), max(area[3], path[-1][3])
            elif token in (b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"S", b"s", b"n"):
                areas = [_area(area, state["matrix"]) for area in path]
                if token not in (b"S", b"s", b"n"):  # White letters can stand on a dark ground.
                    self.boxes += [(area, state["ink"] if state["alpha"] > 0.9 else None) for area in areas[-500:]]
                    del self.boxes[:-500]
                if clip and areas:
                    left, bottom, right, top = zip(*areas, strict=True)
                    room = min(left), min(bottom), max(right), max(top)
                    old = state["clip"] or room
                    state["clip"] = max(room[0], old[0]), max(room[1], old[1]), min(room[2], old[2]), min(room[3], old[3])
                path, clip = [], False
            elif token in (b"W", b"W*"):
                clip = True
            elif token == b"q":
                saved.append(dict(state))
                if len(saved) > 1000:
                    raise CannotRun("Its drawing commands make no sense.")
            elif token == b"Q" and saved:
                state = saved.pop()
            elif token == b"cm":
                state["matrix"] = _times(numbers[-6:], state["matrix"])
            elif token in (b"BT", b"Tm"):
                state["line"] = state["place"] = ONE if token == b"BT" else tuple(numbers[-6:])
            elif token in (b"Td", b"TD", b"T*"):
                step = (0, -state["lead"]) if token == b"T*" else numbers[-2:]
                state["line"] = state["place"] = _times((1, 0, 0, 1, *step), state["line"])
                state["lead"] = -step[1] if token == b"TD" else state["lead"]
            elif token in SETTINGS:
                state[SETTINGS[token]] = numbers[-1]
            elif token == b"Tf":
                state["font"], state["size"] = self.font(self.at(named(b"/Font", stack[-2]), {})), numbers[-1]
            elif token == b"gs":
                state["alpha"] = float(self.at(self.at(named(b"/ExtGState", stack[-1]), {}).get(b"/ca"), state["alpha"]))
            elif token in (b"g", b"rg", b"k", b"sc", b"scn"):
                state["ink"] = _colour(state["space"] if token[:1] == b"s" else None, numbers)
            elif token == b"cs":
                state["space"], state["ink"] = self.at(self.at(resources.get(b"/ColorSpace"), {}).get(stack[-1], stack[-1])), (0, 0, 0)
            elif token == b"sh" and state["clip"]:
                self.boxes.append((state["clip"], None))
            elif token in (b"BDC", b"BMC"):
                self.layers.append(stack[:1] == [b"/OC"] and self.away(named(b"/Properties", stack[-1])))
            elif token == b"EMC" and self.layers:
                self.layers.pop()
            elif token == b"BI" or token == b"ID" and small:  # The bytes of a small picture end with EI.
                small = token == b"BI"
                if not small:
                    found = PICTURE.search(body, end)
                    skip = found.end() if found else len(body)
                    self.boxes.append((_area((0, 0, 1, 1), state["matrix"]), None))
                    self.paper.aside["pictures, sounds and fonts"] += 1
            elif token == b"Do":
                number = named(b"/XObject", stack[-1])
                head = self.at(number, {})
                if head.get(b"/Subtype") == b"/Form":
                    matrix = _times([float(self.at(item)) for item in self.at(head.get(b"/Matrix"), [])] or ONE, state["matrix"])
                    self.draw(self.stream(number), self.at(head.get(b"/Resources")) or resources, {**state, "matrix": matrix}, why or ("a layer that is switched off" if self.away(head.get(b"/OC")) else ""), depth + 1)
                else:
                    self.boxes.append((_area((0, 0, 1, 1), state["matrix"]), None))
            stack = []

    def show(self, items, state, why):
        """Write down the letters of one command, with a space where the hand moved on and a new line where it moved down."""
        (size, letters, widths, usual, tall), scale, out, far, first = state["font"], state["wide"] / 100, [], 0, 0
        for item in items:
            if _written(item):
                raw = _bytes(item)
                if item[:1] == b"<" and re.search(rb"[^0-9A-Fa-f\s\0]", item[1:-1]):
                    self.missing("One of its texts is damaged, and programs read it in different ways.")
                first = first if out else far
                for at in range(0, len(raw), size):
                    code = int.from_bytes(raw[at:at + size], "big")
                    letter, width = letters.get(code) or "\ufffd", widths.get(code, usual)
                    self.row = self.row + 1 if letter in "\0\ufffd" else 0 if letter != " " else self.row
                    if not isinstance(why, Aside):
                        self.lost, self.known = self.lost + (letter in "\0\ufffd"), self.known + (letter not in "\0\ufffd ")
                    if not isinstance(why, Aside) and (self.row == 12 or self.lost > 12 and self.lost > self.known / 5):
                        self.missing("One of its fonts does not say which letters it draws.")
                    if width is None:  # The usual fonts come without a list. A guess is near enough.
                        width = 270 if letter in "ijltfrI.,:;'!|()[]/- " else 850 if letter in "mwMW@%" else 540
                    far += width / 1000 * state["size"] + state["apart"] + (state["words"] if code == 32 and size == 1 else 0)
                    out.append(letter)
            elif item[:1] in b"+-.0123456789":
                far -= float(item) / 1000 * state["size"]
                if float(item) < -100 and out and out[-1] != " ":
                    out.append(" ")
        place, state["place"] = state["place"], _times((1, 0, 0, 1, far * scale, 0), state["place"])
        if not out:
            return
        matrix, clip = _times(_times((1, 0, 0, 1, first * scale, 0), place), state["matrix"]), state["clip"]
        x, y, right, top = *matrix[4:], *_times(state["place"], state["matrix"])[4:]
        long, height = math.hypot(*matrix[:2]) or 1, abs(state["size"]) * math.hypot(*matrix[2:4])
        if not why:
            middle = (x + right + matrix[2] * state["size"] / 2) / 2, (y + top + matrix[3] * state["size"] / 2) / 2
            ground = next((colour for area, colour in reversed(self.boxes) if area[0] <= middle[0] <= area[2] and area[1] <= middle[1] <= area[3]), WHITE)
            why = next((why for why, true in (
                ("a layer that is switched off", any(self.layers)), ("invisible letters", state["mode"] in (3, 7)), ("letters without a colour", state["alpha"] < 0.1),
                ("tiny letters", tall and (height < 1.5 or abs(scale) < 0.05)), ("the colour of the paper", near(state["ink"], ground)),
                ("beside the page", clip and (max(x, right) < clip[0] - 9 or min(x, right) > clip[2] + 9 or max(y, top) < clip[1] - 9 or min(y, top) > clip[3] + 9))) if true), "")
        if self.end:
            along, across = ((x - self.end[0]) * matrix[0] + (y - self.end[1]) * matrix[1]) / long, ((y - self.end[1]) * matrix[0] - (x - self.end[0]) * matrix[1]) / long
            if abs(across) > 0.3 * height:
                self.paper.gap(why)
            elif (along > 0.1 * height or along < -height) and out[0] != " ":
                self.paper.add(" ", why)
        self.end = right, top
        self.paper.add("".join(out), why)
        self.spots.append((y, min(x, right), max(x, right), height, "".join(out)))
