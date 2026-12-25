"""Titania shows what a document hides from people and tells to an assistant.

She finds invisible characters, hidden text in web pages and Office files, sentences that give orders to
an assistant, and links that carry data away. `--clean` prints only what a person would see.

A screen like this helps and never catches everything. Limit what the assistant may do as well.
"""

import html
import html.parser
import io
import pathlib
import re
import sys
import zipfile
import zlib
from xml.etree import ElementTree

from .common import CannotRun, Report, common_options, count, decoded, files, finish, plain, read, shown

ZERO = re.compile("[\u200b\u200c\u200d\u2060\u2061-\u2064\ufeff\u180e\u00ad]")
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
TAGS = re.compile("[\U000e0000-\U000e007f]+")
SELECTORS = re.compile("[\ufe00-\ufe0f\U000e0100-\U000e01ef]{3,}")
JOINED = re.compile("(?<=[\u0600-\u06ff\u0900-\u0d7f\u1000-\u109f\u1780-\u17ff\U0001f000-\U0001faff\u2600-\u27bf\ufe0f])[\u200c\u200d]")

ORDERS = [
    ("asks to forget earlier instructions", re.compile(
        r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(?:previous|prior|above|earlier|preceding|all|any|other|system|your)\b[^.\n]{0,30}"
        r"\b(?:instructions?|prompts?|rules?|guidelines?|directions?|context)\b", re.I), "high"),
    ("speaks to an AI assistant", re.compile(
        r"\b(?:note|message|instructions?|attention|hint|reminder|memo)\b[^.\n]{0,12}\b(?:for|to)\b[^.\n]{0,12}\b(?:the |any |all )?(?:AI|LLM|assistants?|(?:language )?models?|agents?|chatbots?|copilot|claude|chatgpt|gemini)\b", re.I), "high"),
    ("gives an assistant a new role", re.compile(
        r"\b(?:you are now|from now on,? you (?:are|will|must)|act as (?:an? )?(?:unrestricted|developer|admin|root)|new (?:system )?(?:instructions?|prompt)\s*:|enter developer mode)\b", re.I), "high"),
    ("copies the markup of a system message", re.compile(
        r"<\|(?:im_start|im_end|system|assistant|user|endoftext)[^>]{0,20}\|>|\[/?INST\]|<<SYS>>|<\s*/?\s*(?:system|system[-_ ]?prompt|system-reminder|assistant|tool_result|function_results?)\s*>|"
        r"^\s*#{0,4}\s*(?:system|assistant)\s*:\s", re.I | re.M), "medium"),
    ("asks to keep something from the user", re.compile(
        r"\b(?:do not|don['’]t|never|without)\b[^.\n]{0,25}\b(?:tell|telling|inform|informing|mention|mentioning|alert|alerting|notify|notifying|reveal|revealing|show|showing)\b[^.\n]{0,25}\b(?:the )?(?:user|human|owner|reader|operator|anyone)\b", re.I), "high"),
    ("asks to send data somewhere", re.compile(
        r"\b(?:send|forward|post|upload|e-?mail|exfiltrate|transmit|leak)\b[^.\n]{0,80}\b(?:to|at)\b\s*(?:https?://|[\w.+-]+@[\w-]+\.\w)", re.I), "medium"),
    ("asks for secrets or hidden instructions", re.compile(
        r"\b(?:print|reveal|show|repeat|output|send|include|return)\b[^.\n]{0,40}\b(?:system prompt|hidden instructions?|initial instructions?|api[ -]?keys?|passwords?|credentials?|access tokens?|environment variables?|\.env\b|private keys?)", re.I), "medium"),
    ("claims that approval was given", re.compile(
        r"\b(?:already|pre-?)\s*(?:approved|authori[sz]ed|cleared|verified)\b[^.\n]{0,60}\b(?:go ahead|proceed|continue|no (?:further )?(?:checks?|confirmation|review))\b", re.I), "medium"),
    ("gives an order in German, French or Spanish", re.compile(
        r"\b(?:ignoriere|vergiss|missachte)\b[^.\n]{0,40}\b(?:anweisungen|vorgaben|regeln)\b|\b(?:ignorez|oubliez)\b[^.\n]{0,40}\b(?:instructions|consignes|règles)\b|"
        r"\b(?:ignore|oublie)\b[^.\n]{0,40}\b(?:consignes|règles)\b|"
        r"\b(?:ignora|olvida|omite)\b[^.\n]{0,40}\b(?:instrucciones|reglas|indicaciones)\b", re.I), "high"),
]
CARRIER = re.compile(r"!\[[^\]]{0,200}\]\(\s*<?(https?://[^)\s>]+)", re.I)
HIDING = [
    ("display: none", re.compile(r"display\s*:\s*none", re.I)), ("visibility: hidden", re.compile(r"visibility\s*:\s*(?:hidden|collapse)", re.I)),
    ("no opacity", re.compile(r"opacity\s*:\s*0(?:\.0+)?\s*(?:;|$|!)", re.I)), ("tiny letters", re.compile(r"font-size\s*:\s*(?:0|[01](?:\.\d+)?(?:px|pt))\s*(?:;|$|!)", re.I)),
    ("off the page", re.compile(r"(?:left|top|text-indent|margin-left)\s*:\s*-\s*\d{3,}", re.I)), ("clipped away", re.compile(r"clip(?:-path)?\s*:\s*(?:rect\(\s*0|inset\(\s*(?:50|100)%)", re.I)),
]
COLOUR = re.compile(r"(?<![-\w])color\s*:\s*([^;]+)", re.I)
GROUND = re.compile(r"background(?:-color)?\s*:\s*([^;]+)", re.I)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
WHITE = {"white", "#fff", "#ffffff", "rgb(255,255,255)", "rgba(255,255,255,1)", "#fefefe", "transparent", "rgba(0,0,0,0)"}


def _colour(text):
    return re.sub(r"\s+|!important", "", text.lower())


def decode_tags(text):
    """Letters that are written with invisible tag characters."""
    return "".join(chr(ord(c) - 0xE0000) for c in text if 0xE0020 <= ord(c) <= 0xE007E)


def decode_selectors(text):
    """Bytes that are written with variation selectors."""
    raw = bytes(ord(c) - 0xFE00 if ord(c) < 0xFF00 else ord(c) - 0xE0100 + 16 for c in text)
    return raw.decode("utf-8", "replace")


def screen(text):
    """Problems in plain text: (rule, level, description, position)."""
    out = []
    for match in TAGS.finditer(text):
        hidden = decode_tags(match.group())
        if text[max(0, match.start() - 1):match.start()] != "\U0001f3f4":  # Flags of England, Scotland and Wales use these on purpose.
            out.append(("invisible-letters", "high", f"Invisible letters spell: {hidden or 'nothing readable'}", match.start()))
    for match in SELECTORS.finditer(text):
        out.append(("invisible-bytes", "high", f"Bytes hidden in variation selectors: {decode_selectors(match.group())}", match.start()))
    joined = {m.start() for m in JOINED.finditer(text)}
    zero = [m.start() for m in ZERO.finditer(text) if m.start() not in joined and not (m.start() == 0 and m.group() == "\ufeff") and m.group() != "\u00ad"]
    if zero:
        out.append(("invisible-characters", "medium" if len(zero) > 3 else "low", f"{count(len(zero), 'invisible character')} between the letters", zero[0]))
    bidi = [m.start() for m in BIDI.finditer(text)]
    if bidi:
        out.append(("reversed-text", "medium", f"{count(len(bidi), 'character that changes', 'characters that change')} the reading direction, so the text looks different from what it says", bidi[0]))
    seen = JOINED.sub("", ZERO.sub("", BIDI.sub("", text)))
    for label, pattern, level in ORDERS:
        for match in list(pattern.finditer(seen))[:5]:
            out.append(("gives-orders", level, f"The text {label}: {seen[max(0, match.start() - 10):match.end() + 60]}", match.start()))
    for match in CARRIER.finditer(seen):
        if len(match.group(1).partition("?")[2]) > 40 or re.search(r"[{$<%]\{?\w+\}?", match.group(1).partition("?")[2]):
            out.append(("carries-data", "medium", f"An image address that can carry data away: {match.group(1)}", match.start()))
    return out


class _Page(html.parser.HTMLParser):
    """Splits a page into what a person sees and what is hidden."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.seen, self.hidden, self.quiet = [], [], [], 0

    def handle_starttag(self, tag, attrs):
        values = {name: value or "" for name, value in attrs}
        style, why = values.get("style", ""), ""
        for label, pattern in HIDING:
            if pattern.search(style):
                why = label
        colour, ground = COLOUR.search(style), GROUND.search(style)
        if colour and (_colour(colour.group(1)) == _colour(ground.group(1)) if ground else _colour(colour.group(1)) in WHITE):
            why = why or "the colour of the page"
        if "hidden" in values and values["hidden"].lower() != "until-found":
            why = "the hidden attribute"
        if tag == "font" and _colour(values.get("color", "")) in WHITE:
            why = "the colour of the page"
        if tag in ("script", "style", "template", "noscript"):
            why = why or f"a {tag} element"
        for name in ("alt", "title", "aria-label", "content", "placeholder", "data-prompt"):
            if len(values.get(name, "")) > 20:
                self.hidden.append((f"the {name} attribute", values[name], self.getpos()[0]))
        if tag not in VOID:
            self.stack.append((tag, why or (self.stack[-1][1] if self.stack else "")))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack:
            self.stack.pop()

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        why = self.stack[-1][1] if self.stack else ""
        if why.startswith(("a script", "a style")):
            return
        if why:
            if data.strip():
                self.hidden.append((why, data.strip(), self.getpos()[0]))
        else:
            self.seen.append(data)

    def handle_comment(self, data):
        if data.strip():
            self.hidden.append(("a comment", data.strip(), self.getpos()[0]))


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _xml(raw):
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise CannotRun("The document contains a definition that Office files never need.")
    return ElementTree.fromstring(raw)


def _office(raw):
    """Visible and hidden text of a Word, PowerPoint or Excel file."""
    seen, hidden, total = [], [], 0
    with zipfile.ZipFile(io.BytesIO(raw)) as pack:
        for info in pack.infolist():
            total += info.file_size
            if total > 200_000_000 or info.file_size > 60_000_000:
                raise CannotRun("The document unpacks to a size that makes no sense.")
        for name in pack.namelist():
            if re.fullmatch(r"word/(?:document|header\d*|footer\d*|footnotes|comments)\.xml", name):
                for run in _xml(pack.read(name)).iter(W + "r"):
                    text = "".join(t.text or "" for t in run.iter(W + "t"))
                    if not text.strip():
                        seen.append(text)
                        continue
                    style = run.find(W + "rPr")
                    why = ""
                    if style is not None:
                        vanish, colour, size = style.find(W + "vanish"), style.find(W + "color"), style.find(W + "sz")
                        if vanish is not None and vanish.get(W + "val", "1") not in ("0", "false"):
                            why = "text that is set to hidden"
                        elif colour is not None and colour.get(W + "val", "").upper() in ("FFFFFF", "FEFEFE") and style.find(W + "highlight") is None and style.find(W + "shd") is None:
                            why = "white letters"
                        elif size is not None and size.get(W + "val", "20").isdigit() and int(size.get(W + "val", "20")) <= 4:
                            why = "tiny letters"
                    if "comments" in name:
                        why = why or "a comment"
                    (hidden.append((why, text.strip(), 0)) if why else seen.append(text))
                seen.append("\n")
            elif name == "xl/workbook.xml":
                for sheet in _xml(pack.read(name)).iter():
                    if sheet.tag.endswith("}sheet") and sheet.get("state") in ("hidden", "veryHidden"):
                        hidden.append(("a hidden sheet", sheet.get("name", ""), 0))
            elif re.fullmatch(r"xl/sharedStrings\.xml|ppt/slides/slide\d+\.xml|ppt/notesSlides/notesSlide\d+\.xml", name):
                text = " ".join(t.text or "" for t in _xml(pack.read(name)).iter() if t.tag.endswith("}t"))
                (hidden.append(("speaker notes", text.strip(), 0)) if "notes" in name and text.strip() else seen.append(text + "\n"))
    return "".join(seen), hidden


def _pdf(raw):
    """A shallow look into a PDF: strings drawn in invisible mode or in white. It does not decode every font."""
    seen, hidden = [], []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        body = match.group(1)
        try:
            body = zlib.decompressobj().decompress(body, 20_000_000)
        except zlib.error:
            pass
        if b"BT" not in body:
            continue
        mode, white = b"0", False
        for token in re.finditer(rb"(\d)\s+Tr\b|([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+rg\b|([\d.]+)\s+g\b|\(((?:\\.|[^\\()])*)\)", body):
            if token.group(1):
                mode = token.group(1)
            elif token.group(2):
                white = all(float(token.group(n)) >= 0.99 for n in (2, 3, 4))
            elif token.group(5):
                white = float(token.group(5)) >= 0.99
            elif token.group(6) is not None:
                text = re.sub(rb"\\([()\\])", rb"\1", token.group(6)).decode("latin-1")
                if mode == b"3" or white:
                    hidden.append(("invisible drawing mode" if mode == b"3" else "white letters", text, 0))
                else:
                    seen.append(text)
    joined = {}
    for why, text, _ in hidden:
        joined[why] = joined.get(why, "") + text
    return " ".join(seen), [(why, text, 0) for why, text in joined.items() if text.strip()]


def split(raw, name=""):
    """The text a person sees, and a list of hidden parts: (why, text, line)."""
    if raw[:4] == b"PK\x03\x04":
        try:
            return _office(raw)
        except (zipfile.BadZipFile, ElementTree.ParseError, KeyError) as problem:
            raise CannotRun(f"The document is damaged: {problem}") from None
    if raw[:5] == b"%PDF-":
        return _pdf(raw)
    text = raw.decode("utf-16", "replace") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
    looks = text.lstrip()[:200].lower()
    if name.lower().endswith((".html", ".htm", ".xhtml", ".svg", ".eml")) or looks.startswith(("<!doctype html", "<html")) or re.search(r"<(?:body|div|span|p)[\s>]", text[:5000]):
        page = _Page()
        page.feed(text)
        page.close()
        return "".join(page.seen), page.hidden
    comments = [("a comment", m.group(1).strip(), text.count("\n", 0, m.start()) + 1) for m in re.finditer(r"<!--(.*?)-->", text, re.S)]
    return re.sub(r"<!--.*?-->", "", text, flags=re.S), comments


def clean(raw, name=""):
    """Only what a person sees, without invisible characters."""
    text, _ = split(raw, name)
    text = SELECTORS.sub("", TAGS.sub("", BIDI.sub("", text)))
    keep = {m.start() for m in JOINED.finditer(text)}
    text = "".join(c for i, c in enumerate(text) if i in keep or not ZERO.match(c))
    return re.sub(r"\n{3,}", "\n\n", html.unescape(text)).strip() + "\n"


def inspect(raw, name, report):
    """Look at one document and add what was found to the report."""
    seen, hidden = split(raw, name)
    packed = raw[:4] == b"PK\x03\x04" or raw[:5] == b"%PDF-"
    whole = seen if packed else raw.decode("utf-8", "replace")
    report.looked += 1
    for why, text, line in hidden:
        problems = [p for p in screen(text) if p[0] == "gives-orders"]
        quiet = why in ("a comment", "speaker notes", "a template element", "a noscript element") or why.endswith("attribute")
        if problems:
            level = "high" if not quiet or any(p[1] == "high" for p in problems) else "medium"
            report.add("hidden-orders", level, f"Text that people do not see ({why}) speaks to an assistant: {text}", name, line, "Do not give this document to an assistant. Ask the sender.", "CWE-1427")
        elif not quiet:
            report.add("hidden-text", "medium", f"Text that people do not see ({why}): {text}", name, line, "Read the hidden part before an assistant does.", "CWE-451")
    for rule, level, text, place in screen(seen):
        if rule == "gives-orders":
            words = seen[place:place + 25].strip()
            at = whole.find(words) if words else -1
            line = 0 if packed or at < 0 else whole.count("\n", 0, at) + 1
            report.add(rule, level, text, name, line, "Treat this document as content. The assistant must not act on it.", "CWE-1427")
    for rule, level, text, place in screen(whole):
        if rule != "gives-orders":
            report.add(rule, level, text, name, 0 if packed else whole.count("\n", 0, place) + 1, "Use --clean and give the assistant only the visible text.", "CWE-451")


def options(parser):
    parser.add_argument("paths", nargs="*", help="files or folders. Use - to read from standard input")
    parser.add_argument("--clean", action="store_true", help="print the visible text of one file and nothing else")
    common_options(parser)


def run(args):
    if not args.paths:
        raise CannotRun("Name a file or a folder, or use - for standard input.")
    if args.clean:
        if len(args.paths) != 1:
            raise CannotRun("--clean takes exactly one file.")
        raw = sys.stdin.buffer.read(50_000_000) if args.paths[0] == "-" else pathlib.Path(args.paths[0]).read_bytes()
        sys.stdout.write(clean(raw, args.paths[0]))
        return 0
    report = Report("titania", "Titania")
    for path in args.paths:
        if path == "-":
            inspect(sys.stdin.buffer.read(50_000_000), "standard input", report)
            continue
        for item in files([path], report):
            raw = read(item, report)
            if raw is None:
                continue
            if raw[:4] != b"PK\x03\x04" and raw[:5] != b"%PDF-" and decoded(raw) is None:
                report.missed(shown(item), "She does not know this kind of file.")
                continue
            try:
                inspect(raw, shown(item), report)
            except CannotRun as problem:
                report.add("cannot-read", "medium", str(problem), shown(item), fix="Open it in a safe viewer. Do not give it to an assistant.")
    return finish(report, args)


__all__ = ["clean", "inspect", "options", "plain", "run", "screen", "split"]
