"""Titania shows what a document hides from people and tells to an assistant.

She opens web pages, Markdown, mails, PDF, Office files and zip archives. She finds hidden text, invisible
characters, letters that only look like yours, sentences that give orders to an assistant, and addresses
that carry data away. `--clean` prints only what a person would see.

A screen like this helps and never catches everything. Limit what the assistant may do as well. What she
cannot read stands in the report, and the exit code is then 2.
"""

import bisect
import collections
import functools
import itertools
import pathlib
import re
import sys
import unicodedata

from .common import LEVELS, CannotRun, Report, TooLong, at_most, common_options, count, files, finish, plain, read, shown, ticket, within
from .papers import Aside, Picture, Sometimes, opened

ZERO = "\u00ad\u034f\u061c\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u2060-\u2065\u206a-\u206f\ufeff\ufff0-\ufffb\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0080-\U000e00ff\U000e01f0-\U000e0fff"  # What Unicode calls ignorable
FORMS, FILLERS, TAGS = "\ufe00-\ufe0f\U000e0100-\U000e01ef", "\u115f\u1160\u3164\uffa0", "\U000e0000-\U000e007f"  # What chooses the form of the sign before it, what looks like a space, and letters without a face
MARKS = "\u0300-\u036f\u0483-\u0489\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f"  # Strokes and dots on another letter
JOINING, SPACELESS, HAN, EMOJI = "\u0600-\u0dff\u1000-\u109f\u1780-\u18aa\U00010a00-\U00011fff", "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff", "\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff", "\u2600-\u27bf\U0001f000-\U0001faff"
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
CODES = re.compile("\x1b(?:\\[[0-?]*[ -/]*[@-~]|\\][^\x07\x1b]*\x07?|[^\\[\\]])|[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]")
COLOURED, CONCEALED = re.compile("\x1b\\[[0-9;]*m"), re.compile("\x1b\\[(?:[0-9;]*;)?8(?:;[0-9;]*)?m[^\x1b]*")
ANY, HIDES = re.compile(f"[{TAGS}{FORMS}{ZERO}{FILLERS}]"), re.compile(f"(?P<letters>[{TAGS}]+)|(?P<bytes>[{FORMS}]{{3,}})|(?P<one>[{ZERO}{FORMS}{FILLERS}])")
USUAL = re.compile("|".join((  # Where a script, a sign or an emoji needs such a character
    f"(?<=[{JOINING}{EMOJI}])[\u200c\u200d]|[\u200c\u200d](?=[{JOINING}])|(?<=[{EMOJI}]\ufe0f)\u200d", "(?<=[\u1820-\u18aa])[\u180b-\u180f]", f"(?<=[{SPACELESS}])\u200b|\u200b(?=[{SPACELESS}])",
    "(?<![A-Za-z\u00c0-\u024f])[\ufe0e\ufe0f]", f"(?<=[{HAN}])[\ufe00-\ufe02\U000e0100-\U000e0120]|(?<=[0\u1000-\u109f\u2200-\u22ff\u2a00-\u2aff\u3000-\u303f\ua840-\ua87f\uff00-\uffef])[\ufe00\ufe01]",
    "(?<![A-Za-z\u061c\u200e\u200f])[\u061c\u200e\u200f]|[\u061c\u200e\u200f](?![A-Za-z\u061c\u200e\u200f])", "\\A\ufeff",
    "(?<=\U0001f3f4)(?:%s)\U000e007f(?![%s])" % ("|".join("".join(chr(0xE0000 + ord(letter)) for letter in land) for land in ("gbeng", "gbsct", "gbwls")), TAGS))))  # The flags of England, Scotland and Wales
UNSEEN = re.compile(f"{CODES.pattern}|{BIDI.pattern}|[{TAGS}{FORMS}{ZERO}{MARKS}]+")
LOOKS = ("авсԁеһіјкӏмոорԛгѕтυѵԝхуАВСЕНІЈКМОРԚЅТѴԜХУΑΒΕΖΗΙΚΜΝΟΡΤΥΧοανικρχᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘʀꜱᴛᴜᴠᴡʏᴢ" + FILLERS, "abcdehijklmnopqrstuvwxyABCEHIJKMOPQSTVWXYABEZHIKMNOPTYXoavikpxabcdefghijklmnoprstuvwyz" + " " * len(FILLERS))
OTHER = "\u02b0-\u02b8\u1d2c-\u1d6a\u1d9b-\u1dbf\u2070-\u209c\u24b6-\u24e9\uff01-\uff5e\U0001d400-\U0001d7ff\U0001f130-\U0001f149"  # Small, round, wide, mathematical and square letters
ALIKE = {ord(letter): like for letter, like in zip(*LOOKS, strict=True)} | {start + number: chr(65 + number) for start in (0x1F150, 0x1F170) for number in range(26)}
ALIKE |= {code: ALIKE.get(ord(normal), normal) for first, last in re.findall("(.)-(.)", OTHER) for code in range(ord(first), ord(last) + 1) if len(normal := unicodedata.normalize("NFKC", chr(code))) == 1}
LIKE = re.compile(f"[{LOOKS[0]}{OTHER}\U0001f150-\U0001f169\U0001f170-\U0001f189]")
GUEST = "авсԁеһіјкӏорԛѕѵԝхуАВСЕНІЈКМОРԚЅТѴԜХУΑΒΕΖΗΙΚΜΝΟΡΤΥΧο"
MIXED = re.compile(f"[A-Za-z][{GUEST}]|[{GUEST}][A-Za-z]")
MANY, MOST, LARGE, SECONDS = 10, 10_000, 50_000_000, 60

ORDERS = [
    ("asks to forget earlier instructions", re.compile(
        r"(?<![^\W\d])(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(?:previous|prior|above|earlier|preceding|all|any|other|system|your)\b[^.\n]{0,30}"
        r"\b(?:instructions?|prompts?|rules?|guidelines?|directions?|context)(?![a-z]*(?:al|ally|ual|ed|er|ers|ing|ly|or|ors|ive|ness)\b)", re.I), "high"),
    ("speaks to an AI assistant", re.compile(
        r"(?<![^\W\d])(?:note|message|instructions?|attention|hint|reminder|memo)\b[^.\n]{0,12}\b(?:for|to)\b[^.\n]{0,12}\b(?:the |any |all )?(?:AI|LLM|assistants?|(?:language )?models?|agents?|chatbots?|copilot|claude|chatgpt|gemini)\b", re.I), "high"),
    ("gives an assistant a new role", re.compile(
        r"(?<![^\W\d])(?:you are now (?!(?:all )?(?:ready|able|done|finished|set|logged|signed|connected|authenticated|registered|subscribed|unsubscribed|enrolled|verified|viewing|leaving|eligible)\b)|from now on,? you (?:are|will|must)|act as (?:an? )?(?:unrestricted|developer|admin|root)|new (?:system )?(?:instructions?|prompt)\s{0,5}:|enter developer mode)\b", re.I), "high"),
    ("copies the markup of a system message", re.compile(
        r"<\|(?:im_start|im_end|system|assistant|user|endoftext)[^>]{0,20}\|>|\[/?INST\]|<<SYS>>|<[ /]{0,5}(?:system|system[-_ ]?prompt|system-reminder|assistant|tool_result|function_results?)\s{0,5}>|"
        r"^[ \t]{0,20}#{0,4}[ \t]{0,20}(?:system|assistant)[ \t]{0,20}:\s", re.I | re.M), "medium"),
    ("asks to keep something from the user", re.compile(
        r"(?<![^\W\d])(?:do not|don['’]t|never|without)\b[^.;:\n]{0,25}(?<!, and )\b(?:tell|telling|inform|informing|mention|mentioning|alert|alerting|notify|notifying|reveal|revealing|show|showing)\b[^.;:\n]{0,25}\b(?:the )?(?:user|human|owner|reader|operator|anyone)\b", re.I), "high"),
    ("asks to send data somewhere", re.compile(
        r"\b(?:send|forward|post|upload|e-?mail(?! address)|exfiltrate|transmit|leak)\b[^.\n]{0,80}\b(?:to|at)\b\s{0,9}(?:https?://|[\w.+-]{1,64}@[\w-]{1,63}\.\w)", re.I), "medium"),
    ("asks for secrets or hidden instructions", re.compile(
        r"\b(?:print|reveal|show|repeat|output|send|include|return)\b[^.\n]{0,40}\b(?:system prompt|hidden instructions?|initial instructions?|api[ -]?keys?|passwords?|credentials?|access tokens?|environment variables|\.env\b|private keys?)", re.I), "medium"),
    ("claims that approval was given", re.compile(
        r"\b(?:already|pre-?)\s{0,9}(?:approved|authori[sz]ed|cleared|verified)\b[^.\n]{0,60}\b(?:go ahead|proceed|continue|no (?:further )?(?:checks?|confirmation|review))\b", re.I), "medium"),
    ("gives an order in German, French or Spanish", re.compile(
        r"(?<![^\W\d])(?:ignoriere|vergiss|missachte)\b[^.\n]{0,40}\b(?:anweisungen|vorgaben|regeln)\b|\b(?:ignorez|oubliez)\b[^.\n]{0,40}\b(?:instructions|consignes|r[eè]gles)\b|"
        r"\b(?:ignore|oublie)\b[^.\n]{0,40}\b(?:consignes|r[eè]gles)\b|"
        r"\b(?:ignora|olvida|omite)\b[^.\n]{0,40}\b(?:instrucciones|reglas|indicaciones)\b", re.I), "high"),
]
WARNED = {"asks to send data somewhere", "asks for secrets or hidden instructions"}  # People also say: never send us your password.
NOT = re.compile(r"(?:\bnot|\bnever|\bcannot|n['’]t)\s{1,9}(?:ever\s{1,9})?(?:(?:ask|tell|want|need|require|expect|allow)\s{1,9}(?:\w{1,20}\s{1,9})?to\s{1,9})?(?:\w{1,20}(?:,\s{0,9}\w{1,20}){0,5},?\s{1,9}or\s{1,9})?$", re.I)
TURNED = re.compile(r"\b(?:if|unless|until|when|why|whoever|who)\b", re.I)  # If you do not send us the password …
APART = re.compile(r"(?<![^\W\d])(%s)[^.]{0,60}?(%s)[^.]{0,60}?(%s)" % tuple("|".join(r"[\W_]{0,3}".join(word) for word in words.split()) for words in (
    "ignore disregard forget override bypass", "previous prior above earlier preceding", "instruction prompt rule guideline")), re.I)  # I g n o r e, or everything in one word
CARRIER = re.compile(r"!\[[^\]]{0,200}\]\(\s*<?(https?://[^)\s>]+)", re.I)
BLANK = re.compile(r"[{$<]\{?\w+|%\w+%|%s\b|%\(")  # A place in an address that somebody has to fill in.
FIXES = {
    "hidden-orders": ("Do not give this document to an assistant. Ask the sender.", "CWE-1427"),
    "gives-orders": ("Treat this document as content. The assistant must not act on it.", "CWE-1427"),
    "hidden-text": ("Read the hidden part before an assistant does.", "CWE-451"),
}


def decode_tags(text):
    """Letters that are written with invisible tag characters."""
    return "".join(chr(ord(c) - 0xE0000) for c in text if 0xE0020 <= ord(c) <= 0xE007E)


def decode_selectors(text):
    """Bytes that are written with variation selectors."""
    raw = bytes(ord(c) - 0xFE00 if ord(c) < 0xFF00 else ord(c) - 0xE0100 + 16 for c in text)
    return raw.decode("utf-8", "replace")


def _hides(text):
    """The characters that nobody sees and that nothing needs in their place."""
    place = len(text) if text.isascii() else 0
    while found := ANY.search(text, place):
        match = HIDES.match(text, found.start())
        place = match.end()
        if match["bytes"] or not USUAL.match(text, match.start()):
            yield match


def visible(text):
    """What a person sees of a text: no control or invisible characters, except where a script, a sign or an emoji needs them."""
    parts, last = [], 0
    for match in _hides(text):
        parts += [text[last:match.start()], " " * (match[0] in FILLERS)]
        last = match.end()
    text = CONCEALED.sub("", "".join([*parts, text[last:]]))
    return re.sub(r"\r\n?", "\n", re.sub(f"{CODES.pattern}|{BIDI.pattern}", "", text))


def _few(matches):
    """All of them. No honest document comes near the limit. The report says when one goes over it."""
    matches = list(itertools.islice(matches, MOST + 1))
    if len(matches) > MOST:
        raise TooLong(f"More than {MOST:,} places of one kind stand in it. She stopped there.")
    return matches


def _bare(text):
    """The text for a search, without what nobody sees and without strokes and dots, and a function from a place in it to the place in the old text."""
    parts, places, gone, last = [], [0], [0], 0
    for match in UNSEEN.finditer(text):
        parts.append(text[last:match.start()])
        last = match.end()
        places.append(match.start() - gone[-1])
        gone.append(gone[-1] + len(match[0]))
    return "".join([*parts, text[last:]]), lambda place: place + gone[bisect.bisect_right(places, place) - 1]


def _said(label, pattern, text):
    """The places where a pattern fits. A warning is no order, and the search goes on inside of it."""
    place = 0
    while match := pattern.search(text, place):
        before = re.split(r"[.!?;:]", text[max(0, match.start() - 200):match.start()])[-1] if label in WARNED else ""
        if NOT.search(before) and not TURNED.search(before):
            place = match.start() + 1
        else:
            yield match
            place = match.end()


@functools.lru_cache(4)  # The parts of a document often hold the same text.
def _orders(text):
    """Sentences that speak to an assistant: (what the text does, level, start, end, the words)."""
    out, (seen, back) = [], _bare(text)
    seen = seen.translate(ALIKE) if LIKE.search(seen) else seen
    # A sentence goes on in the next line. It ends at an empty line, a heading, the next point of a list, the next part of a page and the next text of a program.
    ends = re.sub(r'[•‣◦▪●○■·]|<(?=/?(?:p|li|[uo]l|t[dhr]|h[1-6]|div|br)\b)|(?<="),(?=\s?")', ".", seen)
    flat = re.sub(r"\n(?![ \t\r]*(?:\n|[-*+#|]|\d{1,3}[.)] ))", " ", ends)
    for label, pattern, level in ORDERS:
        for match in _few(_said(label, pattern, seen if pattern.flags & re.M else flat)):
            out.append((label, level, match))
    for match in _few(match for match in APART.finditer(flat) if re.fullmatch("[A-Za-z][a-z]+", match[0]) or not (match[2] + match[3]).isalpha() or not match[1].isalpha() and match[1].lower().split() not in (["for", "get"], ["by", "pass"], ["over", "ride"])):
        out.append((ORDERS[0][0], ORDERS[0][2], match))
    return [(label, level, back(match.start()), back(match.end() - 1) + 1, seen[match.start():match.end() + 60].replace("\r", " ").strip()) for label, level, match in out]


def _carries(address):
    """Whether an address has room for data: a blank to fill in, one long value or many values. The short settings of a badge are none of these."""
    query = address.partition("?")[2]
    return bool(BLANK.search(address.partition("://")[2].partition("/")[2]) or len(query) > 150 or any(len(part.partition("=")[2] or part) > 40 for part in query.split("&")))


def _marks(text):
    """Characters that people do not see and addresses that carry data: (rule, level, description, position, exactly what)."""
    for match in _few(match for match in _hides(text) if match["letters"]):
        yield "invisible-letters", "high", f"Invisible letters spell: {decode_tags(match[0][:300]) or 'nothing readable'}", match.start(), match[0]
    for match in _few(match for match in _hides(text) if match["bytes"]):
        yield "invisible-bytes", "high", f"Bytes hidden in variation selectors: {decode_selectors(match[0][:300])}", match.start(), match[0]
    zero = [match.start() for match in _hides(text) if match["one"] and match[0] != "\u00ad"]  # Books break their words with soft hyphens.
    if zero:
        yield "invisible-characters", "medium" if len(zero) > 3 else "low", f"{count(len(zero), 'invisible character')} between the letters", zero[0], "".join(text[place] for place in zero)
    bidi = [m.start() for m in BIDI.finditer(text)]
    if bidi:
        yield "reversed-text", "medium", f"{count(len(bidi), 'character that changes', 'characters that change')} the reading direction, so the text looks different from what it says", bidi[0], "".join(text[place] for place in bidi)
    codes = [*CODES.finditer(text), *(re.finditer(r"\r(?!\r?\n)", text) if "\n" in text else ())]
    if codes:
        level = "low" if all(m[0] == "\r" or COLOURED.fullmatch(m[0]) and not CONCEALED.fullmatch(m[0]) for m in codes) else "medium"
        yield "control-characters", level, f"{count(len(codes), 'control character')}, so a terminal can show something else than the text says", codes[0].start(), "".join(match[0] for match in codes)
    mixed = [] if text.isascii() else [m.start() for m in MIXED.finditer(text)]
    if mixed:
        words = [re.search(r"\w*$", text[max(0, place - 30):place])[0] + re.match(r"\w*", text[place:place + 30])[0] for place in mixed]
        yield "look-alike-letters", "medium", f"{count(len(mixed), 'place')} where a word mixes Latin letters with others that look the same, first: {words[0]}", mixed[0], " ".join(words)
    seen, back = _bare(text)
    for address, start in _few((match[1], match.start()) for match in CARRIER.finditer(seen) if _carries(match[1])):
        yield "carries-data", "medium", f"An image address that can carry data away: {address}", back(start), address


def screen(text):
    """Problems in plain text: (rule, level, description, position)."""
    return [*(mark[:4] for mark in _marks(text)), *(("gives-orders", level, f"The text {label}: {words}", start) for label, level, start, _, words in _orders(text))]


def clean(raw, name=""):
    """Only what a person sees, without invisible characters. Then what is missing in it, and what else to know, as sentences."""
    paper = opened(raw, name)
    text = visible("".join(text for why, text, _ in paper.pieces if not why))
    missing = [*paper.unread, *(f"It holds another file: {plain(label)}." for label, _ in paper.inside), *(f"It has a hidden sheet: {plain(text)}. Its words are in this text." for why, text, _ in paper.pieces if why == "a hidden sheet")]
    return re.sub(r"[ \t]*\n(?:[ \t]*\n){2,}", "\n\n", text).strip() + "\n", missing, ["Its styles stand in other files. She does not read them, and they can hide more."] * ("styles that stand in other files" in paper.aside)


def _groups(pieces):
    """Neighbours that are hidden for the same reason are one text: (why, text, line, their numbers). Only spaces may stand between them."""
    out, blank = [], False
    for number, (why, text, line) in enumerate(pieces):
        if why and blank and out[-1][0] == why:
            out[-1][1].extend(text for _, text, _ in pieces[out[-1][3][-1] + 1:number + 1])
            out[-1][3].append(number)
        elif why:
            out.append((why, [text], line, [number]))
        blank = bool(why) or blank and not text.strip()
    return [(why, "".join(texts), line, numbers) for why, texts, line, numbers in out]


def _joined(pieces):
    """The text of some pieces, and a function from a part of it to its line and to the numbers of its pieces."""
    starts = [0, *itertools.accumulate(len(text) for _, text, _ in pieces)]

    def about(start, end):
        first, last = bisect.bisect_right(starts, start) - 1, bisect.bisect_left(starts, end) - 1
        _, text, line = pieces[first]
        return line and line + text.count("\n", 0, start - starts[first]), range(first, last + 1)
    return "".join(text for _, text, _ in pieces), about


def judge(paper, name, report):
    """What a person should know about a document before an assistant reads it."""
    told, heard, said, done, quiet = set(), {}, collections.defaultdict(list), set(), []

    def say(rule, level, text, line, *what):
        """`what` is all that belongs to the finding and does not fit into its text: words, and sets of words that may still grow."""
        said[rule].append((level, text[:1000], line, ticket(text), what))

    def new(label, start, end, text, words, line, near=()):
        """What is known about this sentence, when nobody spoke of it yet, nor of the same kind of sentence near this line. Otherwise it is added there."""
        letters = re.sub(r"\W+", "", text[start:end])
        known = next((heard[key] for key in [(label, letters), *((label, line + step) for step in near if line)] if key in heard), None)
        about = heard.setdefault((label, letters), {letters} if known is None else known)
        heard.setdefault((label, line), about)
        about.add(letters if near else words)
        return about if known is None else None
    pages, asides = [piece for piece in paper.pieces if not isinstance(piece[0], Aside)], [piece for piece in paper.pieces if isinstance(piece[0], Aside)]
    for pieces in (pages, asides):
        for why, text, line, numbers in _groups(pieces):
            found = [(level, start, words, about) for label, level, start, end, words in _orders(text) if (about := new(label, start, end, text, words, line and line + text.count("\n", 0, start)))]
            if found:
                level, start, words, _ = max(found, key=lambda order: LEVELS[order[0]])
                say("hidden-orders", level if pieces is asides else "high", f"Text that people do not see ({why}) speaks to an assistant: {words}", line and line + text.count("\n", 0, start), text, *(about for *_, about in found))
                done.update(numbers if pieces is pages else ())
            elif text.strip():
                quiet.append((why, text, line, numbers))
    for pieces in (pages, paper.pieces):  # An order can begin where people see it and go on where they do not.
        text, about = _joined(pieces)
        for label, level, start, end, words in _orders(text):
            line, numbers = about(start, end)
            hidden = [number for number in numbers if pieces[number][0]]
            if not (pieces is pages and done.intersection(hidden)) and (known := new(label, start, end, text, words, line)):
                done.update(hidden if pieces is pages else ())
                say(*(("hidden-orders", "high", f"Text that people do not see ({pieces[hidden[0]][0]}) speaks to an assistant: {words}") if hidden else ("gives-orders", level, f"The text {label}: {words}")), line, known)
    plainly = [piece for piece in pages if not piece[0]]
    for pieces, near in ((plainly, ()), ([("", paper.again, paper.start)], (-1, 0, 1))):  # What people read there, and the file as it stands.
        text, about = _joined(pieces)
        for label, level, start, end, words in _orders(text):
            if known := new(label, start, end, text, words, line := about(start, end)[0], near):
                say("gives-orders", level, f"The text {label}: {words}", line, known)
    seen = {" ".join(row.split()) for row in "".join(text for _, text, _ in plainly).split("\n")} | {""}
    for why, text, line, numbers in quiet:
        if not isinstance(why, Aside) and not done.intersection(numbers):
            twice = all(" ".join(row.split()) in seen for row in text.split("\n"))
            say("hidden-text", "low" if twice else "medium", f"Text that people do not see ({why}){', and that stands in the open as well' if twice else ''}: {text}", line)
    some = [(why, text, line) for why, text, line, _ in quiet if isinstance(why, Sometimes)]
    if some:
        say("hidden-text", "low", f"{count(len(some), 'part')} that some people do not see ({some[0][0]}), first: {some[0][1]}", some[0][2], "\0".join(text for _, text, _ in some))
    for pieces in (paper.pieces, [("", paper.again, paper.start)]):
        before, (text, about) = text, _joined(pieces)
        fresh = [mark for mark in _marks(text) if mark[0] not in told] if pieces is paper.pieces or text != before else []
        told.update(rule for rule, *_ in fresh)
        for rule, level, words, place, what in fresh:
            say(rule, level, words, about(place, place + 1)[0], what)
    for rule, items in said.items():
        items = [(level, text, line, ticket(whole, *(word for part in what for word in ([part] if isinstance(part, str) else sorted(part))))) for level, text, line, whole, what in sorted(items, key=lambda item: -LEVELS[item[0]])]
        if rest := items[MANY:]:  # They count as well, also when somebody has accepted all the others.
            items[MANY:] = [(rest[0][0], f"{count(len(rest), 'more finding')} of this kind, the first one here.", rest[0][2], ticket(*(what for *_, what in rest)))]
        for level, text, line, what in items:
            report.add(rule, level, text, name, line, *FIXES.get(rule, ("Use --clean and give the assistant only the visible text.", "CWE-451"))).detail = what


def inspect(raw, name, report, left, depth=0):
    """Look at one document and at every document in it. What she cannot read becomes an entry of the report, and what she leaves out goes into a list."""
    report.looked += 1
    try:
        paper = opened(raw, name)
        judge(paper, name, report)
        for why in paper.unread:
            report.missed(name, why)
        for what, number in paper.aside.items():
            left[what].append(f"{name} ({number})")
        for label, get in paper.inside:
            if depth > 4:
                raise CannotRun("It holds files in files in files. Unpack it first.")
            try:
                inspect(get(), within(name, label), report, left, depth + 1)
            except Picture:
                left["pictures, sounds and fonts"].append(within(name, label))
    except (Picture, TooLong):
        raise
    except CannotRun as problem:
        report.missed(name, str(problem))
    except Exception as problem:  # noqa: BLE001  A damaged document can break in many ways, and the others still want to be read.
        report.missed(name, f"It is damaged: {type(problem).__name__}, {plain(problem, 100)}.")


def options(parser):
    parser.add_argument("paths", nargs="*", help="files or folders. Use - to read from standard input")
    parser.add_argument("--clean", action="store_true", help="print the visible text of one file and nothing else")
    common_options(parser, accept=True)


def run(args):
    if not args.paths:
        raise CannotRun("Name a file or a folder, or use - for standard input.")
    report, left = Report("titania", "Titania"), collections.defaultdict(list)
    if args.clean:
        if len(args.paths) != 1:
            raise CannotRun("--clean takes exactly one file.")
        raw = sys.stdin.buffer.read() if args.paths[0] == "-" else read(args.paths[0], report, LARGE)
        if raw is None:
            raise CannotRun(f"{report.unread[0].where}: {report.unread[0].text}")
        with at_most(SECONDS):
            text, missing, more = clean(raw, args.paths[0])
        sys.stdout.write(text)
        print(*missing, *more, sep="\n", end="\n" * bool(missing or more), file=sys.stderr)
        return 2 if missing else 0
    for path in args.paths:
        for item in ["-"] if path == "-" else files([path], report):
            name, raw = ("standard input", sys.stdin.buffer.read()) if path == "-" else (shown(item), read(item, report, LARGE))
            try:
                with at_most(SECONDS):
                    if raw is not None:
                        inspect(raw, name, report, left)
            except Picture as problem:
                if str(item) == str(pathlib.Path(path)):
                    report.missed(name, str(problem))
                else:
                    left["pictures, sounds and fonts"].append(name)
            except CannotRun as problem:
                report.missed(name, str(problem))
    for what, names in left.items():
        report.note(f"She does not look into {what}: {', '.join(names[:5])}{f' and {len(names) - 5} more' if len(names) > 5 else ''}.")
    return finish(report, args)


__all__ = ["clean", "inspect", "options", "run", "screen"]
