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

PAGES, MARKED, MAILS = (".html", ".htm", ".xhtml", ".shtml", ".svg"), (".md", ".markdown", ".mdx", ""), (".eml", ".mht", ".mhtml")
PICTURES = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|ico|tiff?|heic|avif|emf|wmf|svm|mp[34]|m4a|wav|ogg|webm|avi|mov|wmv|woff2?|[ot]tf|eot|odttf|fntdata)$", re.I)
INSIDE = re.compile(r"\.(?:html?|xhtml|svg|mht|mhtml|eml|txt|rtf|pdf|od[tsp]|(?:doc|xls|ppt)[xm])$", re.I)
MAIL = re.compile(rb"(?:Return-Path|Received|Delivered-To|From|To|Date|Subject|Message-ID|MIME-Version|X-[\w-]{1,60}): [^\n]*\n(?s:.{0,20000}?)^(?:MIME-Version|Content-Type):", re.I | re.M)
MAILBOX = re.compile(rb"^(From \S{1,300} {1,3}(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) [^\n]{0,99}\n)", re.M)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
UNSEEN = {"script", "style", "template", "noscript", "canvas", "audio", "video", "iframe", "object", "noframes", "noembed", "datalist", "desc", "metadata"}
INLINE = {"a", "abbr", "b", "bdi", "bdo", "big", "cite", "code", "del", "dfn", "em", "font", "i", "img", "ins", "kbd", "label", "mark", "q", "s", "samp", "small", "span", "strike", "strong", "sub", "sup", "time", "tspan", "tt", "u", "var", "wbr"}
ENDING = {"p", "li", "dt", "dd", "tr", "td", "th", "option"}
WHITE, COLOURS = (255, 255, 255), {"white": (255, 255, 255), "black": (0, 0, 0), "transparent": (), "snow": (255, 250, 250), "ghostwhite": (248, 248, 255), "ivory": (255, 255, 240)}
SIZES = {"em": 16, "rem": 16, "%": 0.16, "in": 96, "cm": 38}
SEEN = {"document", "hdr", "ftr", "footnotes", "endnotes", "worksheet", "sst", "wsDr", "table", "sld", "chartSpace", "dataModel", "drawing"}
LARGE = 100_000_000


class Aside(str):
    """A reason that is usual, for example a comment. Such text matters only when it speaks to an assistant."""


class Sometimes(Aside):
    """A reason that hides text from some people only, or that often has an honest cause."""


class Picture(CannotRun):
    """A picture, a sound or a font."""


class Paper:
    """One document: pieces of text in their order, each with the reason why people do not see it, or with an empty one."""

    def __init__(self):
        self.raw, self.pieces, self.inside, self.aside, self.unread = "", [], [], Counter(), []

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
    kind, paper = pathlib.PurePosixPath(name.strip().lower()).suffix, Paper()
    if raw[:4] in (b"PK\3\4", b"PK\5\6", b"PK\7\x08"):
        _archive(raw, paper)
        return paper
    if re.search(rb"%PDF-\d", raw[:1024]) and re.search(rb"\d\s+obj(?![a-z])", raw):
        from .pdf import Pdf
        Pdf(raw, paper)
        return paper
    paper.raw = text = decoded(raw)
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
    elif kind in MAILS or kind in ("", ".txt") and MAIL.match(raw[:50_000]):
        _mail(raw, paper)
    elif kind in PAGES or text.lstrip()[:200].lower().startswith(("<!doctype html", "<html")):
        _page(text, paper)
    elif kind in MARKED:
        _page(_marked(text), paper)
    else:
        _text(text, paper)
    return paper


def _text(text, paper):
    if text.lstrip("\ufeff").startswith(("BEGIN:VCALENDAR", "BEGIN:VCARD")):  # Long lines of a calendar go on after a space, also in the middle of a word.
        paper.add(re.sub(r"\r?\n[ \t]", "", text).replace("\\n", "\n").replace("\\,", ","))
        return
    paper.add(text, line=1)
    if text.startswith("{\\rtf"):
        paper.unread.append("She reads only the raw text of this form (RTF).")


# Web pages and Markdown

def _bare(css):
    """Styles without comments and escaped letters."""
    first, *rest = css.split("/*")
    return re.sub(r"\\([0-9a-fA-F]{1,6})\s?", lambda match: chr(min(int(match[1], 16), 0x10FFFF)), first + "".join(part.partition("*/")[2] for part in rest))


@functools.lru_cache(1000)
def _style(text):
    """The declarations of a style by name. The last one counts, and an important one counts more."""
    items = (item.partition(":") for item in sorted(_bare(text).lower().split(";"), key=lambda item: "!important" in item))
    return {name.strip(): value.replace("!important", "").strip() for name, colon, value in items if colon}


def _rgb(text):
    """The parts of a colour. An empty answer means transparent, and None means unknown."""
    text = (text or "").strip()
    if text in COLOURS:
        return COLOURS[text]
    if re.fullmatch("#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", text):
        digits = text[1:] if len(text) > 5 else "".join(letter * 2 for letter in text[1:])
        parts = [int(digits[at:at + 2], 16) for at in range(0, len(digits), 2)]
        return () if parts[3:] and parts[3] < 25 else tuple(parts[:3])
    match = re.match(r"(rgb|hsl)a?\( {0,9}([\d.]{1,20})(%?)[a-z]{0,4}[\s,]{1,9}([\d.]{1,20})%?[\s,]{1,9}([\d.]{1,20})%?(?:[\s,/]{1,9}([\d.]{1,20})(%?))?", text)
    if not match:
        return None
    if match[6] and float(match[6]) < (10 if match[7] else 0.1):
        return ()
    if match[1] == "hsl":
        return WHITE if float(match[5]) > 97 else None
    return tuple(min(255, float(match[at]) * (2.55 if match[3] else 1)) for at in (2, 4, 5))


def near(one, other):
    """Whether nobody can tell two colours apart."""
    return bool(one and other) and max(abs(a - b) for a, b in zip(one, other, strict=True)) < 13


def _hides(style, ground):
    """Why people do not see something with this style, or an empty text."""
    def size(name, usual):
        match = re.match(r"(-?[\d.]{1,20})\s?([a-z%]*)", style.get(name) or "")
        return float(match[1]) * SIZES.get(match[2], 1) if match else usual
    if not style:
        return ""
    colour, change, cut = _rgb(style.get("color")), style.get("transform") or "", style.get("clip") or style.get("clip-path") or ""
    if "text" in (style.get("background-clip") or style.get("-webkit-background-clip") or "") and "(" in (style.get("background") or style.get("background-image") or ""):
        colour = None  # The letters show the picture or the change of colours behind them.
    return next((why for why, true in (
        ("display: none", style.get("display") in ("none", "false")), ("visibility: hidden", style.get("visibility") in ("hidden", "collapse")),
        ("no opacity", size("opacity", 1) < 0.1), ("tiny letters", size("font-size", 9) < 2),
        ("off the page", min(size(name, 0) for name in ("left", "right", "top", "text-indent", "margin-left", "margin-top")) < -99 or re.search(r"translate[xyz3d]{0,2}\([^)]{0,99}-\d{3}", change)),
        ("clipped away", re.match(r"rect\((?:0|1px)|inset\((?:50|100)%", cut) or re.search(r"scale[xyz3d]{0,2}\(0?(?:\.0\d*)?[,)]", change)),
        ("no room", "hidden" in (style.get("overflow") or "") and min(size(name, 9) for name in ("height", "max-height", "width", "max-width")) == 0),
        ("letters without a colour", colour == ()), ("the colour of the page", near(colour, ground))) if true), "")


def _rules(css):
    """The rules in the styles of a page by a thing that they need: (everything that they need, declarations, whether they always count)."""
    out, around = defaultdict(list), []
    for block in _bare(css).split("}"):
        head, brace, body = block.rpartition("{")
        if not brace:
            del around[-1:]
            continue
        *outer, selectors = head.split("{")
        around += outer
        for selector in selectors.rpartition(";")[2].split(","):
            last = re.split(r"[\s>+~]+", selector.strip())
            needs = re.findall(r"[.#]?[\w-]+|\*", re.split(r"[:\[]", last[-1])[0]) or ["*"]
            out[needs[0]].append((frozenset(needs), body, not around and len(last) == 1 and last[0] == "".join(needs)))
    return out


class _Page(html.parser.HTMLParser):
    """Splits a page into what a person sees and what is hidden."""

    def __init__(self, paper, rules):
        super().__init__(convert_charrefs=True)
        self.paper, self.rules, self.stack, self.open = paper, rules, [("", "", WHITE)], Counter()
        self.found = functools.lru_cache(1000)(self.fitting)

    def fitting(self, tag, name, classes):
        """The declarations that count for an element always, and those that count for some screens."""
        own = {"*", tag, "#" + name, *("." + part for part in classes.split())}
        fits = [(body, always) for key in own for needs, body, always in self.rules.get(key, ()) if needs <= own]
        return [";".join(body for body, always in fits if always == wanted) for wanted in (True, False)]

    def handle_starttag(self, tag, attrs):
        if tag in ENDING and self.stack[-1][0] == tag:  # The next paragraph ends the one before.
            self.handle_endtag(tag)
        values, line, (_, why, ground) = {name: value or "" for name, value in reversed(attrs)}, self.getpos()[0], self.stack[-1]
        always, sometimes = self.found(tag, values.get("id", ""), values.get("class", ""))
        style = {name: values[name].lower() for name in ("color", "display", "visibility", "opacity", "font-size") if name in values} | _style(f"{always};{values.get('style', '')}")
        paint = style.get("background-color") or style.get("background") or values.get("bgcolor", "").lower()
        if tag == "svg" or paint not in ("", "none", "transparent", "inherit", "initial"):  # Nobody here knows what a drawing has behind its letters.
            ground = _rgb(paint)
        reason = "the hidden attribute" if values.get("hidden", "until-found").lower() != "until-found" else _hides(style, ground)
        if not reason and (tag in UNSEEN or tag == "dialog" and "open" not in values):
            reason = Aside(f"a {tag} element")
        if not reason and _hides(_style(sometimes), ground):
            reason = Sometimes("a style that counts for some screens")
        if reason and (not why or isinstance(why, Aside)):
            why = reason
        for name, value in values.items():
            if len(value) > 20 and name not in ("style", "class", "src", "srcset", "d", "points", "integrity"):
                self.paper.add(value + "\n\n", Aside(f"the {name} attribute"), line)
        if tag not in INLINE:
            self.paper.gap(why, line)
        if tag == "li":
            self.paper.add("- ", why, line)
        if tag not in VOID:
            self.stack.append((tag, why, ground))
            self.open[tag] += 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.open["svg"] or self.open["math"]:  # Elsewhere the slash in <p/> says nothing.
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.open[tag]:
            last, why, _ = self.stack.pop()
            self.open[last] -= 1
            if last not in INLINE:
                self.paper.gap(why, self.getpos()[0])
            if last == tag:
                break

    def handle_data(self, data):
        self.paper.add(data, self.stack[-1][1], self.getpos()[0])

    def handle_comment(self, data):
        self.paper.add(data + "\n\n", Aside("a comment"), self.getpos()[0])

    handle_decl = handle_pi = unknown_decl = handle_comment


def _page(text, paper):
    """A web page. Its styles come first, because they can stand behind the text that they hide."""
    page = _Page(paper, _rules(" ".join(re.split("(?i)</style", part, maxsplit=1)[0].partition(">")[2] for part in re.split(r"(?i)<style\b", text)[1:])))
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

def _archive(raw, paper):
    pack = zipfile.ZipFile(io.BytesIO(raw))
    parts = sorted((info for info in pack.infolist() if not info.is_dir()), key=lambda info: re.sub(r"\d+", lambda number: number[0].zfill(9), info.filename))
    names = {info.filename for info in parts}
    if any(info.flag_bits & 1 for info in parts) or "META-INF/manifest.xml" in names and b"encryption-data" in pack.read("META-INF/manifest.xml"):
        raise CannotRun("It is locked with a password.")
    if len(parts) > 10_000 or sum(info.file_size for info in parts) > LARGE:
        raise CannotRun("It unpacks to a size that makes no sense.")
    paper.add(pack.comment.decode("utf-8", "replace"), Aside("the comment of the archive"))
    office, free = "[Content_Types].xml" in names or any(name.startswith(("word/", "xl/", "ppt/")) for name in names), "content.xml" in names and "mimetype" in names
    if not office and not free:
        paper.add("".join(info.filename + "\n" for info in parts))
        paper.inside = [(info.filename, functools.partial(pack.read, info)) for info in parts]
        return
    styles, reader = {}, _Open(paper)
    for info in sorted(parts, key=lambda info: (not info.filename.endswith("styles.xml"), b"styles" not in pack.open(info).read(2000), not info.filename.startswith("word/document"))):  # What a style says must be known before the text.
        name = info.filename.lower()
        if free and re.search(r"(?:^|/)(?:styles|content|meta|settings)\.xml$", name):
            _xml(pack.read(info), reader)
        elif office and name.endswith((".xml", ".rels", ".vml")):
            _xml(pack.read(info), _Part(paper, styles))
        elif INSIDE.search(name):
            paper.inside.append((info.filename, functools.partial(pack.read, info)))
        elif not name.startswith(("thumbnails/", "docprops/", "meta-inf/", "configurations", "mimetype", "manifest.rdf", "layout-cache")) and "printersettings" not in name:
            paper.aside["macros" if "vbaproject" in name else "pictures, sounds and fonts" if PICTURES.search(name) else "other objects"] += 1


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

    def __init__(self, paper, styles):
        self.paper, self.styles, self.why, self.path, self.marks, self.shape = paper, styles, "", [], {}, 0

    def start(self, name, attrs):
        parent, owner = [*(item[0] for item in self.path[:-3:-1]), "", ""][:2]
        if not self.path and name not in SEEN:
            self.why = Aside({"comments": "a comment", "cmLst": "a comment", "ThreadedComments": "a comment", "notes": "the notes of the speaker"}.get(name, "the properties of the document"))
        self.path.append((name, self.marks.get(name)))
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
        if name in ("p", "tc", "c", "si"):
            self.paper.gap(self.why)
        if name in ("r", "p", "tc", "c", "style"):
            self.marks[name] = old or {}
        if len(self.path) < self.shape:
            self.shape = 0

    def data(self, text):
        name = self.path[-1][0]
        if name == "v" and self.marks.get("c") and self.marks["c"].get("kind") != "str":
            return  # A number, or the number of a text that stands elsewhere
        self.paper.add(text, self.why or (self.reason() if name in ("t", "v") else Aside({"delText": "deleted text", "f": "a formula"}.get(name, "a field code"))))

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
        ground = None if "highlight" in marks else _rgb("#" + fills[0].lower()) if fills else WHITE
        return "the colour of the paper" if near(_rgb("#" + marks.get("color", "").lower()), ground) else ""


class _Open:
    """The texts of a LibreOffice file. Its styles have the same names as those of web pages."""

    def __init__(self, paper):
        self.paper, self.styles, self.masters, self.name, self.stack, self.body = paper, {}, {}, "", [("", "", WHITE)], 0

    def start(self, name, attrs):
        last, why, ground = self.stack[-1]
        self.body += name in ("body", "header", "footer")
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
            ground = _rgb(style.get("background-color")) or (ground if paint.get("fill", "none") == "none" else _rgb(paint.get("fill-color")) if paint["fill"] == "solid" else None)
            usual = {"annotation": "a comment", "tracked-changes": "deleted text", "notes": "the notes of the speaker", "desc": "a description", "scripts": "a script"}
            reason = "text that is set to hidden" if name in ("hidden-text", "hidden-paragraph") else Aside(usual[name]) if name in usual else _hides(style, ground)
            why = reason if reason and (not why or isinstance(why, Aside)) else why
        if attrs.get("visibility") in ("collapse", "filter"):
            self.paper.add(f"{name}\n", Sometimes("a hidden row or column"))
        self.stack.append((name, why, ground))
        for key, value in attrs.items():
            if len(value) > 20 or name == "hidden-text" and key == "string-value":
                self.paper.add(value + "\n\n", why if key == "string-value" else Aside(f"the {key} attribute"))
        if name in ("s", "tab", "line-break"):
            self.paper.add("\n" if name == "line-break" else " ", why)

    def end(self, name):
        self.stack.pop()
        self.body -= name in ("body", "header", "footer")
        if name in ("p", "h", "table-cell"):
            self.paper.gap(self.stack[-1][1])

    def data(self, text):
        self.paper.add(text, self.stack[-1][1] if self.body else Aside("the properties of the document"))
