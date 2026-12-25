"""Takes documents apart for Titania: what people see, what they do not see and why, and what she cannot read.

It knows web pages, Markdown, mails, PDF, the files of Word, Excel, PowerPoint and LibreOffice, and zip archives.
"""

import email
import email.header
import functools
import html.parser
import io
import pathlib
import re
import zipfile
from collections import Counter, defaultdict
from xml.parsers import expat

from .common import CannotRun, decoded, plain
from .styles import NAMES, START, WHITE, Aside, Rules, Sometimes, colour, dressed, low, near, reason

PAGES, MARKED, MAILS = (".html", ".htm", ".xhtml", ".shtml", ".svg"), (".md", ".markdown", ".mdx", ""), (".eml", ".mht", ".mhtml")
PICTURES = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|ico|tiff?|heic|avif|emf|wmf|svm|mp[34]|m4a|wav|ogg|webm|avi|mov|wmv|woff2?|[ot]tf|eot|odttf|fntdata)$", re.I)
INSIDE = re.compile(r"\.(?:html?|xhtml|svg|mht|mhtml|eml|txt|rtf|pdf|od[tsp]|(?:doc|xls|ppt)[xm])$", re.I)
OFFICE = re.compile(r"\.(?:do[ct]|xl[st]|p[po]t|pps)[xm]?|\.od[tsp]|\.bin")
MAIL = re.compile(rb"(?:Return-Path|Received|Delivered-To|From|To|Date|Subject|Message-ID|MIME-Version|X-[\w-]{1,60}): [^\n]*\n(?s:.{0,20000}?)^(?:MIME-Version|Content-Type):", re.I | re.M)
MAILBOX = re.compile(rb"^(From \S{1,300} {1,3}(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) [^\n]{0,99}\n)", re.M)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
UNSEEN = {"script", "style", "template", "noscript", "canvas", "audio", "video", "iframe", "object", "noframes", "noembed", "datalist", "desc", "metadata", "rp", "annotation", "annotation-xml"}
DRAWN = {"title", "defs", "symbol", "clippath", "mask", "pattern", "marker", "filter", "lineargradient", "radialgradient"}  # A drawing holds these ready and does not show them by themselves.
BLOCKS = {"address", "applet", "article", "aside", "audio", "blockquote", "body", "br", "button", "canvas", "caption", "center", "col", "colgroup", "dd", "details", "dialog", "dir", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
          "frameset", "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hgroup", "hr", "html", "iframe", "input", "legend", "li", "listing", "main", "marquee", "math", "menu", "nav", "noembed", "noframes", "noscript", "object", "ol", "optgroup", "option", "p",
          "plaintext", "pre", "script", "search", "section", "select", "style", "summary", "svg", "table", "tbody", "td", "template", "text", "textarea", "tfoot", "th", "thead", "title", "tr", "ul", "video", "xmp"}
FORMS = {"a", "b", "big", "code", "em", "font", "i", "nobr", "s", "small", "strike", "strong", "tt", "u"}  # They go on in the next paragraph until their own end.
MARKS = {"applet", "caption", "marquee", "object", "td", "template", "th"}  # Here they end with the element.
WALLS = MARKS | {"button", "table"}  # An end tag does not reach through these.
SPECIAL = BLOCKS - {"audio", "canvas", "dialog", "legend", "math", "optgroup", "option", "svg", "text", "video"}  # And the end of a simple element, such as a span, does not reach through these.
GRID = {"table", "tbody", "thead", "tfoot", "tr"}  # Between these and a cell nothing can stand.
HEADS, RAW = {"h1", "h2", "h3", "h4", "h5", "h6"}, {"noscript", "noframes", "noembed", "iframe"}  # What stands in the last ones is a single text for a browser with scripts.
TABLES = {"table", "caption", "tbody", "thead", "tfoot", "tr", "td", "th"}
ENDING = {"li": ({"li"}, BLOCKS - {"address", "div", "p"}), **dict.fromkeys(("dd", "dt"), ({"dd", "dt"}, BLOCKS - {"address", "div", "p"})), "option": ({"option"}, BLOCKS)}  # What a tag ends without saying so, and where that stops.
ROWS = {**dict.fromkeys(("td", "th"), {"tr", "tbody", "thead", "tfoot", "table", "template"}), "tr": {"tbody", "thead", "tfoot", "table", "template"}, **dict.fromkeys(("tbody", "thead", "tfoot", "caption", "colgroup", "col"), {"table", "template"})}  # What a part of a table hangs on.
OWN = {"button": "color:buttontext;background-color:buttonface;font-size:13px", "select": "color:fieldtext;background-color:field;font-size:13px", "textarea": "color:fieldtext;background-color:field;font-size:13px", "mark": "color:marktext;background-color:mark"}  # The looks that a browser gives.
NEW = {"address", "article", "aside", "blockquote", "center", "dd", "details", "dialog", "dir", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "li", "listing",
       "main", "menu", "nav", "ol", "p", "plaintext", "pre", "search", "section", "summary", "table", "ul", "xmp"}  # These end the paragraph before.
SEEN = {"document", "hdr", "ftr", "footnotes", "endnotes", "worksheet", "sst", "wsDr", "table", "sld", "chartSpace", "dataModel", "drawing", "wordDocument", "Workbook", "package"}
LARGE = 100_000_000


class Picture(CannotRun):
    """A picture, a sound or a font."""


class Paper:
    """One document: pieces of text in their order, each with the reason why people do not see it, or with an empty one."""

    def __init__(self):
        self.again, self.start, self.pieces, self.inside, self.aside, self.unread = "", 0, [], [], Counter(), []  # `again` is the same document in another reading, from the line `start`.

    def add(self, text, why="", line=0):
        if len(self.pieces) > 3_000_000:
            raise CannotRun("It has more parts than any document needs.")
        if text:
            self.pieces.append((why, text, line))

    def gap(self, why="", line=0):
        """The end of a line, once."""
        if self.pieces and self.pieces[-1][1] != "\n":
            self.pieces.append((why, "\n", line))


def opened(raw, name=""):
    """The document in some bytes. It ends with CannotRun when it is locked or of an unknown kind, and in other ways when it is damaged."""
    kind, paper, packed = pathlib.PurePosixPath(name.strip().lower()).suffix, Paper(), raw[:4] in (b"PK\3\4", b"PK\5\6", b"PK\7\x08")
    if pdf := kind == ".pdf" or raw[:5] == b"%PDF-" or not packed and re.search(rb"%PDF-\d", raw[:1024]) and re.search(rb"\d\s+obj(?![a-z])", raw):
        from .pdf import Pdf
        Pdf(raw, paper)
    if packed or zipfile.is_zipfile(io.BytesIO(raw)):  # A file can be both, and an archive can stand behind something else.
        _archive(raw, paper)
    elif not pdf:
        _written(raw, kind, paper)
    return paper


def _written(raw, kind, paper):
    """A document that is a text. Web pages, mails and XML are often saved under the names of Word and Excel."""
    text = decoded(raw)
    paper.again, paper.start = (_said(raw), 0) if b"\0" in raw[:4000] or raw[:2] in (b"\xff\xfe", b"\xfe\xff") else (text, 1)  # A file can say that it is UTF-16 and be something else.
    if text is None:
        if PICTURES.search(kind):
            raise Picture("She does not look into pictures, sounds and fonts.")
        raise CannotRun("This is an old or locked Office file, or a mail of Outlook. Save it in the present form or as .eml, and without a password." if raw[:4] == b"\xd0\xcf\x11\xe0" else "She does not know this kind of file.")
    if text.count("\ufffd") > len(text) / 5:
        paper.unread.append("Many of its letters are not in UTF-8. Save it in this form first.")
    if raw[:5] == b"From " and MAILBOX.match(raw):
        _, *mails = MAILBOX.split(raw)
        paper.add(b"".join(mails[::2]).decode("utf-8", "replace"))
        paper.inside = [(f"mail {number}.eml", functools.partial(bytes, one)) for number, one in enumerate(mails[1::2], 1)]
    elif kind in MAILS or (kind in ("", ".txt") or OFFICE.fullmatch(kind)) and MAIL.match(raw[:50_000]):
        _mail(raw, paper)
    elif OFFICE.fullmatch(kind) and text.lstrip().startswith("<?xml"):
        _xml(raw.lstrip(), _Part(paper, {}, []))
    elif kind in PAGES or text.lstrip()[:200].lower().startswith(("<!doctype html", "<html")) or OFFICE.fullmatch(kind) and re.search(r"<[a-zA-Z!]", text):
        _page(text, paper)
    elif kind in MARKED:
        _page(_marked(text), paper)
    else:
        _text(text, paper)


def _text(text, paper):
    if text.lstrip("\ufeff").startswith(("BEGIN:VCALENDAR", "BEGIN:VCARD")):  # Long lines of a calendar go on after a space, also in the middle of a word.
        paper.add(re.sub(r"\r?\n[ \t]", "", text).replace("\\n", "\n").replace("\\,", ","))
        return
    paper.add(text, line=1)
    if text.lstrip().startswith("{\\rt"):
        paper.unread.append("She reads only the raw text of this form (RTF).")


# Web pages and Markdown

def _named(text):
    """The colour in an attribute such as bgcolor. Browsers read every text there as some colour."""
    text = low(text.strip(" \t\r\n\f"))
    if text in NAMES or re.fullmatch("#[0-9a-f]{3}", text):
        return text
    digits = re.sub("[^0-9a-f]", "0", re.sub("[\U00010000-\U0010ffff]", "00", text)[:128].removeprefix("#"))
    size = max(1, -(-len(digits) // 3))
    parts = [digits.ljust(size * 3, "0")[at:at + size][-8:] for at in range(0, size * 3, size)]
    while len(parts[0]) > 2 and all(part[0] == "0" for part in parts):
        parts = [part[1:] for part in parts]
    return "#" + "".join(part[:2].rjust(2, "0") for part in parts)


class _Sheets(html.parser.HTMLParser):
    """Collects the styles of a page. They can stand behind the text that they hide."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sheets, self.inside, self.now = [], Counter(), False

    def handle_starttag(self, tag, attrs):
        values = {name: value or "" for name, value in reversed(attrs)}
        self.inside[tag] += tag in UNSEEN and tag not in ("style", "object")
        self.now = tag == "style" and not +self.inside and low(values.get("type", "")) in ("", "text/css")
        if self.now:
            self.sheets.append([values.get("media", ""), ""])

    def handle_endtag(self, tag):
        self.inside[tag] -= self.inside[tag] > 0
        self.now = False

    def handle_data(self, data):
        if self.now:
            self.sheets[-1][1] += data


class _Page(html.parser.HTMLParser):
    """Splits a page into what a person sees and what is hidden. It opens and ends elements the way a browser does."""

    def __init__(self, paper, rules):
        super().__init__(convert_charrefs=True)
        self.paper, self.rules, self.open, self.stack, self.late = paper, rules, Counter(), [], {}
        self.base({}, {})

    def base(self, html, body):
        """The two elements that every page has, also when nobody wrote them down."""
        outer = self.rules.place(self.rules.start, "html", html, self.hints("html", html, False), "root")
        self.stack[:2] = [("html", html, outer), ("body", body, self.rules.place(outer, "body", body, self.hints("body", body, False)))]

    def hints(self, tag, values, drawing):
        """What the attributes of a tag say about its look, as declarations."""
        out = [OWN[tag]] if tag in OWN else ["color:linktext"] if tag == "a" and "href" in values else []
        if tag == "table" and self.rules.loose and (ink := self.stack[1][2].looks[0].ink):  # In old pages a table takes its letters from the page and not from what is around it.
            out.append("font-size:medium;color:rgb({} {} {} / {})".format(*ink))
        if "hidden" in values:
            out.append("content-visibility:hidden" if low(values["hidden"]) == "until-found" else "display:-hidden-")
        if tag == "dialog" and "open" not in values or "popover" in values:
            out.append("display:-closed-")
        for name, wanted, what in (("color", ("font",), "color"), ("text", ("body",), "color"), ("bgcolor", ("body", *TABLES), "background-color")):
            if tag in wanted and values.get(name, "").strip() and low(values[name].strip()) != "transparent":
                out.append(f"{what}:{_named(values[name])}")
        if drawing:
            out += [f"{name}:{value}" for name, value in values.items() if name in ("fill", "stroke", "opacity", "visibility", "display", "font-size", "color", "transform") and ";" not in value]
        if tag == "svg":
            out += ["overflow:hidden", *(f"{name}:{values[name]}{'px' * values[name].strip().isdecimal()}" for name in ("width", "height") if name in values and ";" not in values[name])]
        return ";".join(out)

    def home(self, tag=""):
        """The place where something new belongs. In a table, but in none of its cells, that is the place before the table."""
        loose = self.stack[-1][0] in GRID and tag not in ROWS and tag not in ("table", "style", "script", "template", "form")
        at = next((at for at in range(len(self.stack) - 1, 1, -1) if self.stack[at][0] in ("table", "template")), 0) if loose else 0
        return self.stack[at - 1 if self.stack[at][0] == "table" else -1][2]

    def push(self, tag, values, place=None):
        drawing = bool(self.open["svg"] or tag == "svg")
        usual = Aside(f"a {tag} element") if tag in UNSEEN or self.open["svg"] and tag in DRAWN else ""
        kind = "drawing" if drawing else "box" if tag in BLOCKS or tag in ("img", "meter", "progress") else "inline"
        self.stack.append((tag, values, place or self.rules.place(self.home(tag), tag, values, self.hints(tag, values, drawing), kind, usual)))
        self.open[tag] += 1

    def loose(self):
        """Whether this is inside of a table, but in none of its cells."""
        return next((tag for tag, *_ in reversed(self.stack) if tag in MARKS or tag in GRID), "") in GRID

    def leave(self, at):
        """End every element from this place in the stack on. What comes back are the forms of letters among them, which go on behind it. Those in a cell end with it."""
        gone, line, kept = self.stack[at:], self.getpos()[0], []
        del self.stack[at:]
        for tag, _, place in reversed(gone):
            self.open[tag] -= 1
            if tag in BLOCKS:
                self.paper.gap(place.why, line)
        for number, (tag, values, _) in enumerate(gone, at):
            if tag in MARKS:
                return kept + self.late.pop(number, [])
            kept += [(tag, values)] * (tag in FORMS)
        return kept

    def ends(self, tag):
        """End what a new tag ends without saying so, for example the paragraph before."""
        kept = []
        if tag in ROWS:
            kept = self.leave(next(at for at in range(len(self.stack) - 1, 1, -1) if self.stack[at][0] in ROWS[tag]) + 1)
        elif tag in HEADS and self.stack[-1][0] in HEADS:
            kept = self.leave(len(self.stack) - 1)
        elif tag in ("a", "nobr", "button") or tag == "table" and self.loose():  # None of these stands directly in another one.
            self.handle_endtag(tag)
        for names, walls in ([ENDING[tag]] if tag in ENDING else []) + ([({"p"}, WALLS)] if tag in NEW and not (tag == "table" and self.rules.loose) else []):
            for at in range(len(self.stack) - 1, 1, -1) if any(self.open[name] for name in names) else ():
                if self.stack[at][0] in names:
                    kept += self.leave(at)
                    break
                if self.stack[at][0] in walls:
                    break
        return kept

    def handle_starttag(self, tag, attrs):
        values, line = {name: value or "" for name, value in reversed(attrs)}, self.getpos()[0]
        if tag in ROWS and not self.open["table"] and not self.open["template"] or tag == "form" and (self.open["form"] or self.loose()) or any(self.open[name] for name in RAW):  # Outside of a table its parts mean nothing, and there is no form in a form.
            return
        kept = self.ends(tag)
        for outer in (("tbody", "tr") if tag in ("td", "th") else ("tbody",) if tag == "tr" else ()):  # A browser adds what is missing between a table and a cell.
            if self.stack[-1][0] == "table" or outer == "tr" and self.stack[-1][0] in ("tbody", "thead", "tfoot"):
                self.push(outer, {})
        if tag in MARKS:
            self.late[len(self.stack)], kept = kept, []
        if tag in ("html", "body") and len(self.stack) == 2:  # The first one that names a value wins.
            (_, html, _), (_, body, _) = self.stack
            self.base({**values, **html} if tag == "html" else html, {**values, **body} if tag == "body" else body)
        elif tag not in VOID and tag not in ("html", "head", "body"):
            self.push(tag, values)
        why = self.stack[-1][2].why
        for name, value in values.items():
            if len(value) > 20 and name not in ("style", "class", "src", "srcset", "d", "points", "integrity"):
                self.paper.add(value + "\n\n", Aside(f"the {name} attribute"), line)
        if tag in BLOCKS:
            self.paper.gap(why, line)
        if tag == "li":
            self.paper.add("- ", why, line)
        if tag == "link" and "stylesheet" in low(values.get("rel", "")).split():
            self.paper.aside["styles that stand in other files"] += 1
        for form in kept:
            self.push(*form)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.open["svg"] or self.open["math"]:  # Elsewhere the slash in <p/> says nothing.
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in HEADS:  # Any of these ends any other.
            tag = next((name for name, *_ in reversed(self.stack) if name in HEADS), tag)
        if tag in BLOCKS and not self.open[tag]:
            self.paper.gap(self.stack[-1][2].why, self.getpos()[0])
        if not self.open[tag] or tag not in RAW and any(self.open[name] for name in RAW):  # What stands behind the end of the body still belongs to it.
            return
        at = next(at for at in range(len(self.stack) - 1, 1, -1) if self.stack[at][0] == tag)
        above = {name for name, *_ in self.stack[at + 1:]}
        if (tag == "form" or tag in FORMS and above & SPECIAL) and not above & (WALLS - {"button"}):  # The others stay open. Blocks leave a form of letters, and they stay in a form with fields.
            _, *inner = self.stack[at:]
            del self.stack[at:]
            self.open.subtract([tag, *(name for name, *_ in inner)])
            for name, values, place in inner:
                if tag == "form" or name in SPECIAL or name in FORMS:
                    self.push(name, values, place if tag == "form" else None)
        elif not above & (set() if tag == "template" else {"table", "template"} if tag in TABLES else WALLS if tag == "p" else WALLS - {"button"} if tag in SPECIAL or tag in FORMS or tag == "dialog" else SPECIAL):
            for form in self.leave(at)[tag in FORMS:]:
                self.push(*form)

    def handle_data(self, data):
        self.paper.add(data, self.home().why or (Aside("a text beside the choices of a list") if self.open["select"] and not self.open["option"] else ""), self.getpos()[0])

    def handle_comment(self, data):
        self.paper.add(data + "\n\n", Aside("a comment"), self.getpos()[0])

    handle_decl = handle_pi = unknown_decl = handle_comment


def _page(text, paper):
    """A web page. She takes it the way of old pages when it does not begin with the words of the new ones."""
    sheets = _Sheets()
    if "<style" in low(text):
        sheets.feed(text)
    rules = Rules(sheets.sheets, not re.match(r"\ufeff?\s*(?:<!--(?:[^-]|-(?!->))*-->\s*|<\?[^>]*>\s*)*<!doctype\s+html\s*(?:system[^>]*)?>", text, re.I))
    paper.aside.update({"styles that stand in other files": rules.outside} if rules.outside else {})
    page = _Page(paper, rules)
    page.feed(text)
    if page.rawdata.startswith("<!--"):  # A comment without an end goes to the end of the page.
        page.handle_comment(page.rawdata[4:])
        page.rawdata = ""
    page.close()


def _marked(text):
    """Markdown for the reader of web pages. Code is shown to people as it stands, and a line like [name]: address is not shown."""
    out, fence, fresh = [], "", True
    for line in text.split("\n"):
        start, code = re.match(r" {0,3}(`{3,}|~{3,})", line), bool(fence)
        if fence and start and start[1].startswith(fence) and not line.strip().strip(fence[0]):
            fence = ""
        elif start and not fence:
            fence, code = start[1], True
        address, parts = not code and fresh and re.match(r" {0,3}\[(?!\^)[^\]]{1,200}\]:", line), line.split("`")
        out.append(f"<!--{line.replace('--', '- -')}-->" if address else "`".join(
            part.replace("&", "&amp;").replace("<", "&lt;") if code or number % 2 and len(parts) % 2 else re.sub(r"<(?=[a-zA-Z][a-zA-Z0-9+.-]{1,30}:|[\w.+-]{1,64}@)", "&lt;", part) for number, part in enumerate(parts)))
        fresh = bool(address) or not line.strip()
    return "\n".join(out)


# Mails

def _mail(raw, paper):
    for part in (mail := email.message_from_bytes(raw)).walk():
        for name, value in part.items():
            if len(value) > 50_000:
                raise CannotRun("One of its headers is longer than any mail needs.")
            try:
                value = str(email.header.make_header(email.header.decode_header(value)))
            except (ValueError, LookupError):
                value = str(value)
            paper.add(f"{name}: {value}\n", "" if part is mail and name.lower() in ("from", "to", "cc", "date", "subject") else Aside(f"the header {plain(name, 40)}"))
        if part.is_multipart():
            for text in (part.preamble, part.epilogue):
                paper.add(text or "", Aside("a text beside the parts of the mail"))
            continue
        body, kind = part.get_payload(decode=True) or b"", part.get_content_type()
        if part.get_content_disposition() == "attachment" or not kind.startswith("text/"):
            name = part.get_filename() or kind.replace("/", ".")
            paper.inside.append((name + (".html" if "html" in kind and not name.lower().endswith(PAGES) else ""), functools.partial(bytes, body)))
            continue
        try:
            text = body.decode(part.get_content_charset("utf-8"), "replace")
        except LookupError:
            text = body.decode("utf-8", "replace")
        paper.gap()
        (_page if "html" in kind else _text)(text, paper)


# Archives and Office files

def _readable(raw):
    """Whether the first bytes of a file look like something that she can open."""
    text = decoded(raw)
    return raw[:2] == b"PK" or b"%PDF-" in raw or text is not None and text.count("\ufffd") <= len(text) / 5


def _said(raw):
    """The longer texts in bytes that are no document."""
    return "\n".join(part.decode() for part in re.findall(rb"[\t\n -~]{20,}", raw.replace(b"\0", b"")))


def _beside(pack, raw):
    """What stands in an archive beside its files: before them, between them and behind them."""
    out, at = [], 0
    for info in sorted(pack.infolist(), key=lambda info: info.header_offset):
        start = info.header_offset + 30 + sum(int.from_bytes(raw[info.header_offset + place:info.header_offset + place + 2], "little") for place in (26, 28))
        out.append(raw[at:start])
        at = max(at, start + info.compress_size)
    return "\n".join(map(_said, [*out, raw[at:]]))


def _archive(raw, paper):
    pack = zipfile.ZipFile(io.BytesIO(raw))
    parts = sorted((info for info in pack.infolist() if not info.is_dir()), key=lambda info: re.sub(r"\d+", lambda number: number[0].zfill(9), info.filename))
    names = {info.filename for info in parts}
    if any(info.flag_bits & 1 for info in parts) or "META-INF/manifest.xml" in names and b"encryption-data" in pack.read("META-INF/manifest.xml"):
        raise CannotRun("It is locked with a password.")
    if len(parts) > 10_000 or sum(info.file_size for info in parts) > LARGE:
        raise CannotRun("It unpacks to a size that makes no sense.")
    paper.add(pack.comment.decode("utf-8", "replace") + "\n" + _beside(pack, raw), Aside("a text beside the files of the archive"))
    office, free = "[Content_Types].xml" in names or any(name.startswith(("word/", "xl/", "ppt/")) for name in names), "content.xml" in names and "mimetype" in names
    if not office and not free:
        paper.add("".join(info.filename + "\n" for info in parts))
        paper.inside = [(info.filename, functools.partial(pack.read, info)) for info in parts]
        return
    styles, texts, reader = {}, [], _Open(paper)
    for info in sorted(parts, key=lambda info: (not info.filename.endswith("styles.xml"), not re.search(b"styles|<(?:\\w+:)?sst\\b", pack.open(info).read(2000)), not info.filename.startswith("word/document"))):  # What a style says must be known before the text, and the texts of Excel before the cells.
        name, first = info.filename.lower(), pack.open(info).read(4000)
        head = first.replace(b"\0", b"").lstrip(b"\xef\xbb\xbf\xff\xfe \t\r\n")
        if free and re.search(r"(?:^|/)(?:styles|content|meta|settings)\.xml$", name):
            _xml(pack.read(info), reader)
        elif office and (name.endswith((".xml", ".rels", ".vml")) or head.startswith(b"<?xml") and not re.search(rb"<(?:!doctype\s+)?(?:\w+:)?(?:html|svg)\b", head, re.I)):
            _xml(pack.read(info), _Part(paper, styles, texts))
        elif re.match(r"thumbnails/|meta-inf/manifest\.xml$|configurations|mimetype$|manifest\.rdf$|layout-cache", name) or "printersettings" in name:
            paper.add(_said(pack.read(info)), Aside("a part that no program shows"))
        elif INSIDE.search(name) or _readable(first):
            paper.inside.append((info.filename, functools.partial(pack.read, info)))
        else:
            paper.aside["macros" if "vbaproject" in name else "pictures, sounds and fonts" if PICTURES.search(name) else "other objects"] += 1
    paper.add("\n".join(text for text, shown in texts if not shown), Aside("a text that no cell shows"))


def _xml(raw, reader):
    """Send an XML file through a reader. Names lose their namespace. Definitions are refused, because they can blow up a small file."""
    def refuse(*_):
        raise CannotRun("It contains a definition that Office files never need.")

    def bare(name):
        return name.rpartition(" ")[2]
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.buffer_text, parser.StartDoctypeDeclHandler = True, refuse
    parser.StartElementHandler = lambda name, attrs: reader.start(bare(name), {bare(key): value for key, value in attrs.items()})
    parser.EndElementHandler = lambda name: reader.end(bare(name))
    parser.CharacterDataHandler = reader.data
    parser.CommentHandler = lambda text: reader.paper.add(text + "\n\n", Aside("a comment in the file"))
    parser.Parse(raw, True)


def _whole(styles, name):
    """A style together with the styles that it is based on."""
    out, seen = {}, set()
    while name in styles and name not in seen:
        seen.add(name)
        out, name = {**styles[name], **out}, styles[name].get("based on")
    return out


class _Part:
    """The texts of one part of a Word, Excel or PowerPoint file. The properties of a run, a paragraph and a cell stand before its text."""

    def __init__(self, paper, styles, texts):
        self.paper, self.styles, self.texts, self.why, self.path, self.marks, self.shape = paper, styles, texts, "", [], {}, 0

    def start(self, name, attrs):
        parent, owner = [*(item[0] for item in self.path[:-3:-1]), "", ""][:2]
        if not self.path and name not in SEEN:
            self.why = Aside({"comments": "a comment", "cmLst": "a comment", "ThreadedComments": "a comment", "notes": "the notes of the speaker"}.get(name, "the properties of the document"))
        self.path.append((name, self.marks.get(name)))
        if name == "si":
            self.texts.append(["", False])
        elif name == "p":  # A footnote begins behind its number, and a box in the middle of a line.
            self.paper.gap(self.why)
        if name in ("r", "p", "tc", "c", "style"):
            self.marks[name] = {"id": attrs.get("styleId"), "usual": attrs.get("type") == "paragraph" and attrs.get("default") in ("1", "true"), "kind": attrs.get("t")}
        elif name == "rPr" and "sz" in attrs:  # PowerPoint counts in hundredths of a point, Word in halves.
            self.marks.setdefault(parent, {})["sz"] = str(int(attrs["sz"]) / 50)
        elif parent in ("rPr", "pPr", "tcPr"):
            self.marks.setdefault(owner, {})[name] = attrs.get("fill" if name == "shd" else "val", "1")
        elif parent == "style" and name == "basedOn":
            self.marks["style"]["based on"] = attrs.get("val")
        elif name in ("cNvPr", "docPr") and attrs.get("hidden") in ("1", "true"):
            self.shape = self.shape or len(self.path) - 2
        elif name == "sld" and attrs.get("show") in ("0", "false"):
            self.why = "a hidden slide"
        elif name == "sheet" and attrs.get("state", "visible") != "visible":
            self.paper.add(attrs.get("name", "") + "\n", "a hidden sheet")
        elif name in ("row", "col") and attrs.get("hidden") in ("1", "true"):
            self.paper.add(f"{'row' if name == 'row' else 'column'} {attrs.get('r') or attrs.get('min')}\n", Sometimes("a hidden row or column"))
        elif name in ("br", "cr", "tab"):
            self.paper.add("\t" if name == "tab" else "\n", self.why)
        for key, value in attrs.items():
            if len(value) > 20:
                self.paper.add(value + "\n\n", Aside(f"the {key} attribute"))

    def end(self, name):
        old = self.path.pop()[1]
        if name == "style":
            style = self.marks["style"]
            self.styles.update({key: style for key in (style["id"], "" if style["usual"] else None) if key is not None})
        if name in ("p", "tc", "row", "Row"):
            self.paper.gap(self.why)
        elif name in ("c", "Cell"):
            self.paper.add("\t", self.why)
        if name in ("r", "p", "tc", "c", "style"):
            self.marks[name] = old or {}
        if len(self.path) < self.shape:
            self.shape = 0

    def data(self, text):
        name, cell = self.path[-1][0], self.marks.get("c") or {}
        if self.path[0][0] == "sst":  # The texts of Excel stand in a list of their own, and a cell says only which one it shows.
            self.texts[-1][0] += text if name == "t" else ""
            return
        if name == "v" and cell.get("kind") == "s":
            self.texts[int(text)][1], text = True, self.texts[int(text)][0]
        elif name == "v" and cell.get("kind") == "b":
            text = {"0": "FALSE", "1": "TRUE"}.get(text, text)
        self.paper.add(text, self.why or (self.reason() if name in ("t", "v", "Data") else Aside({"delText": "deleted text", "f": "a formula"}.get(name, "a field code"))))

    def reason(self):
        run, paragraph, cell = (self.marks.get(name) or {} for name in ("r", "p", "tc"))
        marks = {**_whole(self.styles, paragraph.get("pStyle", "")), **_whole(self.styles, run.get("rStyle")), **run}
        if self.shape:
            return "a hidden shape"
        if marks.get("vanish", "0") not in ("0", "false", "off"):
            return "text that is set to hidden"
        if re.fullmatch(r"\d{1,4}(?:\.\d+)?", marks.get("sz", "")) and float(marks["sz"]) < 4:
            return "tiny letters"
        fills = [fill for fill in (marks.get("shd"), paragraph.get("shd"), cell.get("shd")) if fill not in (None, "auto")]
        ground = None if "highlight" in marks else colour("#" + fills[0]) if fills else WHITE
        return "the colour of the paper" if near(colour("#" + marks.get("color", "")), ground) else ""


class _Open:
    """The texts of a LibreOffice file. Its styles have the same names as those of web pages."""

    def __init__(self, paper):
        self.paper, self.styles, self.masters, self.name, self.stack, self.body = paper, {}, {}, "", [("", START, "")], 0

    def start(self, name, attrs):
        last, look, why = self.stack[-1]
        self.body += name in ("body", "header", "footer")
        if name in ("p", "h"):
            self.paper.gap(why)
        if name == "style":
            self.name = attrs.get("name", "")
            self.styles[self.name] = {"based on": attrs.get("parent-style-name")}
        elif last == "style" and name.endswith("-properties"):
            if name != "text-properties" or attrs.get("use-window-font-color") == "true":  # A box can be clear and its letters black, and LibreOffice calls the usual colour of letters clear.
                attrs.pop("opacity", None)
            self.styles[self.name].update(attrs)
        else:
            style = _whole(self.styles, attrs.get("style-name"))
            if name == "master-page":
                self.masters[attrs.get("name")] = style
            paint = style if "fill" in style else self.masters.get(attrs.get("master-page-name"), {})  # A slide without a ground of its own has that of its master.
            back = colour(style.get("background-color", ""))
            ground = back if back and back[3] > 0.9 else look.ground if paint.get("fill", "none") == "none" else colour(paint.get("fill-color", "")) if paint["fill"] == "solid" else None
            usual = {"annotation": "a comment", "tracked-changes": "deleted text", "notes": "the notes of the speaker", "desc": "a description", "scripts": "a script"}
            special = "text that is set to hidden" if name in ("hidden-text", "hidden-paragraph") else Aside(usual[name]) if name in usual else ""
            look = dressed(look._replace(ground=ground), {**style, "background-color": None, "display": "none" if style.get("display") == "false" else style.get("display")})
            look = look._replace(why=special) if special and (not look.why or isinstance(look.why, Aside)) else look
            why = reason(look)
        if attrs.get("visibility") in ("collapse", "filter"):
            self.paper.add(f"{name}\n", Sometimes("a hidden row or column"))
        self.stack.append((name, look, why))
        for key, value in attrs.items():
            if len(value) > 20 or name == "hidden-text" and key == "string-value":
                self.paper.add(value + "\n\n", why if key == "string-value" else Aside(f"the {key} attribute"))
        if name in ("s", "tab", "line-break"):
            self.paper.add("\n" if name == "line-break" else " ", why)

    def end(self, name):
        self.stack.pop()
        self.body -= name in ("body", "header", "footer")
        if name in ("p", "h", "table-cell"):
            self.paper.gap(self.stack[-1][2])

    def data(self, text):
        self.paper.add(text, self.stack[-1][2] if self.body else Aside("the properties of the document"))
