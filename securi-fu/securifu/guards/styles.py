"""What the styles of a web page do to its letters: a small part of CSS, enough to say whether people see a text.

It knows which rule wins, what an element takes over from the one around it, and sizes, places and colours on a wide
and on a narrow screen. It is no browser. What covers a text, what moves and what a script changes stays unknown.
"""

import colorsys
import functools
import itertools
import math
import re
from collections import defaultdict, namedtuple

from .common import CannotRun

NUMBER = r"[-+]?(?:\d{1,20}(?:\.\d{1,30})?|\.\d{1,30})(?:e[-+]?\d{1,2})?"
NAME = r"(?:[\w-]|[^\x00-\x7f]|\\[0-9a-fA-F]{1,6}[ \t\n]?|\\[^\n0-9a-fA-F])+"
BLACK, WHITE = (0, 0, 0, 1), (255, 255, 255, 1)
WIDE, NARROW = {"width": 1280, "height": 800, "orientation": "landscape", "hover": "hover", "pointer": "fine"}, {"width": 390, "height": 844, "orientation": "portrait", "hover": "none", "pointer": "coarse"}
USUAL = {"prefers-color-scheme": "light", "prefers-reduced-motion": "no-preference", "prefers-contrast": "no-preference", "forced-colors": "none", "inverted-colors": "none", "scripting": "enabled", "display-mode": "browser", "color": "8", "update": "fast"}
UNITS = {"": 1, "px": 1, "em": 16, "rem": 16, "%": 12.8, "pt": 4 / 3, "pc": 16, "in": 96, "cm": 37.8, "mm": 3.78, "q": 0.945, "ex": 8, "ch": 8, "cap": 11, "ic": 16, "lh": 19, "rlh": 19,
         **{f"{kind}v{side}": 8 if side in ("h", "b", "min") else 12.8 for kind in ("", "s", "l", "d") for side in ("w", "h", "i", "b", "min", "max")}, **{f"cq{side}": 8 for side in ("w", "h", "i", "b", "min", "max")}}
ANGLES = {"deg": 1, "grad": 0.9, "rad": 57.29578, "turn": 360}
FONTS = {"xx-small": 9, "x-small": 10, "small": 13, "medium": 16, "large": 18, "x-large": 24, "xx-large": 32, "xxx-large": 48}
SIDES, TAKEN = ("top", "right", "bottom", "left"), ("inherit", "initial", "unset", "revert", "revert-layer")
LENGTHS = {"text-indent", "line-height", *SIDES, *(f"{edge}{name}" for edge in ("", "min-", "max-") for name in ("width", "height")), *(f"{name}-{side}" for name in ("margin", "padding") for side in SIDES)}
WORDS = {
    "display": re.compile(r"-hidden-|-closed-|none|contents|(?:(?:inline|block|flow|flow-root|flex|grid|table|ruby|math|list-item|inline-(?:block|flex|grid|table)|table-[a-z-]+|ruby-[a-z-]+|-(?:webkit|ms|moz)-[a-z-]+)(?: |$)){1,3}"),
    "visibility": re.compile("visible|hidden|collapse"), "position": re.compile("static|relative|absolute|fixed|(?:-webkit-)?sticky"), "float": re.compile("none|left|right|inline-start|inline-end"),
    "overflow-x": re.compile("visible|hidden|clip|scroll|auto|overlay"), "overflow-y": re.compile("visible|hidden|clip|scroll|auto|overlay"), "content-visibility": re.compile("visible|hidden|auto"),
    "contain": re.compile(r"none|strict|content|(?:(?:size|inline-size|layout|style|paint)(?: |$))+"), "color-scheme": re.compile(r"normal|(?:[a-z-]+(?: |$))+"),
    "background-clip": re.compile(r"(?:(?:border-box|padding-box|content-box|text|border-area)(?:, ?| |$))+"),
}
PICTURE = re.compile(r"(?:url|(?:-webkit-)?(?:image-set|cross-fade|gradient|(?:repeating-)?(?:linear|radial|conic)-gradient))\(.*\)")
PLACED = re.compile(r"repeat(?:-[xy])?|no-repeat|space|round|scroll|fixed|local|center|top|left|bottom|right|cover|contain|auto|none|(?:border|padding|content)-box|text|" + PICTURE.pattern + "|" + NUMBER + r"(?:[a-z]{1,5}|%)?|(?:calc|min|max|clamp)\(.*\)")
SAFE = re.compile(r"env\(\s*[\w-]+\s*(?:,([^()]*))?\)", re.A | re.I)
FONT = re.compile(r"(?:(?:normal|italic|oblique|small-caps|bold|bolder|lighter|[1-9]\d{0,2}|1000|(?:(?:ultra|extra|semi)-)?(?:condensed|expanded)) )*(" + "|".join(FONTS) + r"|smaller|larger|calc\([^()]*\)|" + NUMBER + r"(?:[a-z]+|%)?)(?: ?/ ?[^ ]+)? [^ ].*", re.S)
MOVES = re.compile(r"(translate|scale|rotate|skew|matrix|perspective)(3d|[xyz])?\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\) ?")
PIECES = re.compile(r"""/\*.*?(?:\*/|\Z)|"(?:[^"\\\n]|\\.)*(?:"|\Z|(?=\n))|'(?:[^'\\\n]|\\.)*(?:'|\Z|(?=\n))|url\([ \t\r\n\f]*(?!["' \t\r\n\f])[^)]*(?:\)|\Z)|[{}()\[\];]|[^{}()\[\];"'/uU\\]+|\\.|.""", re.S | re.I)
VARIABLE = re.compile(r"var\(\s*(--[^\s,()]+)\s*(?:,((?:[^()]|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*))?\)", re.A | re.I)
SIMPLE = re.compile(rf"""([.#]?)({NAME})|(\*)|\[\s*(?:\*?\|)?({NAME})\s*(?:([~|^$*]?)=\s*("[^"]*"|'[^']*'|{NAME})\s*([is]?)\s*)?\]|(::?)({NAME})(?:\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\))?""", re.A | re.I)
LINK = re.compile(r"\s*([>+~])\s*|\s+", re.A)
MATTERS = re.compile(r"--|display|visib|opacity|color|font|size|zoom|left|right|top|bottom|inset|indent|margin|trans|scale|rotate|clip|overflow|contain|height|width|background|filter|position|fill|\\", re.I)
LATER = {"hover", "focus", "focus-visible", "focus-within", "active", "visited", "target", "target-within", "modal", "popover-open", "fullscreen", "picture-in-picture", "user-valid", "user-invalid"}  # Not so when a page opens.
PERHAPS = {"first-child", "last-child", "only-child", "nth-child", "nth-last-child", "first-of-type", "last-of-type", "only-of-type", "nth-of-type", "nth-last-of-type", "empty", "has", "link", "any-link", "enabled", "disabled", "checked", "default",
           "required", "optional", "read-only", "read-write", "valid", "invalid", "in-range", "out-of-range", "indeterminate", "placeholder-shown", "autofill", "lang", "dir", "defined", "open", "host", "scope", "first-line", "first-letter"}
NAMES = dict(zip(*[iter((
    "aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4 black 000000 blanchedalmond ffebcd blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0 "
    "chartreuse 7fff00 chocolate d2691e coral ff7f50 cornflowerblue 6495ed cornsilk fff8dc crimson dc143c cyan 00ffff darkblue 00008b darkcyan 008b8b darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkgrey a9a9a9 darkkhaki bdb76b "
    "darkmagenta 8b008b darkolivegreen 556b2f darkorange ff8c00 darkorchid 9932cc darkred 8b0000 darksalmon e9967a darkseagreen 8fbc8f darkslateblue 483d8b darkslategray 2f4f4f darkslategrey 2f4f4f darkturquoise 00ced1 darkviolet 9400d3 "
    "deeppink ff1493 deepskyblue 00bfff dimgray 696969 dimgrey 696969 dodgerblue 1e90ff firebrick b22222 floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff gainsboro dcdcdc ghostwhite f8f8ff gold ffd700 goldenrod daa520 gray 808080 "
    "green 008000 greenyellow adff2f grey 808080 honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082 ivory fffff0 khaki f0e68c lavender e6e6fa lavenderblush fff0f5 lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6 "
    "lightcoral f08080 lightcyan e0ffff lightgoldenrodyellow fafad2 lightgray d3d3d3 lightgreen 90ee90 lightgrey d3d3d3 lightpink ffb6c1 lightsalmon ffa07a lightseagreen 20b2aa lightskyblue 87cefa lightslategray 778899 "
    "lightslategrey 778899 lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00 limegreen 32cd32 linen faf0e6 magenta ff00ff maroon 800000 mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3 mediumpurple 9370db "
    "mediumseagreen 3cb371 mediumslateblue 7b68ee mediumspringgreen 00fa9a mediumturquoise 48d1cc mediumvioletred c71585 midnightblue 191970 mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead navy 000080 "
    "oldlace fdf5e6 olive 808000 olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa palegreen 98fb98 paleturquoise afeeee palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f pink ffc0cb "
    "plum dda0dd powderblue b0e0e6 purple 800080 rebeccapurple 663399 red ff0000 rosybrown bc8f8f royalblue 4169e1 saddlebrown 8b4513 salmon fa8072 sandybrown f4a460 seagreen 2e8b57 seashell fff5ee sienna a0522d silver c0c0c0 "
    "skyblue 87ceeb slateblue 6a5acd slategray 708090 slategrey 708090 snow fffafa springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 thistle d8bfd8 tomato ff6347 turquoise 40e0d0 violet ee82ee wheat f5deb3 white ffffff "
    "whitesmoke f5f5f5 yellow ffff00 yellowgreen 9acd32 transparent 00000000 canvas ffffff canvastext 000000 field ffffff fieldtext 000000 window ffffff windowtext 000000 buttonface efefef buttontext 000000 buttonhighlight efefef "
    "graytext 808080 linktext 0000ee visitedtext 551a8b activetext ff0000 mark ffff00 marktext 000000 menu ffffff menutext 000000 infobackground ffffff infotext 000000 threedface efefef threedhighlight efefef").split())] * 2, strict=True))
Look = namedtuple("Look", "why ground ink fill size unseen clear")
START = Look("", WHITE, BLACK, None, 16, False, 1)


class Aside(str):
    """A reason that is usual, for example a comment. Such text matters only when it speaks to an assistant."""


class Sometimes(Aside):
    """A reason that hides text from some people only, or that often has an honest cause."""


def low(text):
    """Small letters as a browser makes them. Other alphabets stay as they are."""
    return re.sub("[A-Z]+", lambda match: match[0].lower(), text)


def _written(text):
    """A name with its escaped letters."""
    return re.sub(r"\\([0-9a-fA-F]{1,6})[ \t\n]?|\\(.)", lambda match: match[2] or chr(int(match[1], 16) if 0 < int(match[1], 16) < 0x110000 else 0xFFFD), text) if "\\" in text else text


def _split(text, by):
    """The parts of a text between separators that stand in no bracket."""
    out, start, closing = [], 0, []
    for match in re.finditer(rf"[()\[\]{{}}]|{by}", text):
        sign = match[0]
        if sign in ("(", "[", "{"):
            closing.append({"(": ")", "[": "]", "{": "}"}[sign])
        elif closing:
            if sign == closing[-1]:
                closing.pop()
        elif sign not in (")", "]", "}"):
            out.append(text[start:match.start()])
            start = match.end()
    return [*out, text[start:]]


# Sizes and colours

@functools.lru_cache(5000)
def measure(text, em=16, part=12.8, bare=False):
    """The pixels of a length, also out of calc(). `em` is the size of the letters and `part` is one per cent. None means that it is no length."""
    if re.fullmatch(NUMBER, text, re.A) and not bare and float(text):
        return None
    rest = re.findall(rf"({NUMBER})([a-z]+|%)?|((?:calc|min|max|clamp)?\()|([-+*/),])|(\S)", text, re.A)[::-1]

    def value():
        number, unit, opening, *_ = rest.pop()
        if number:
            return max(-1e9, min(1e9, float(number))) * (em if unit == "em" else part if unit == "%" else UNITS[unit])
        items = [total()] if opening else []
        while rest[-1][3] == ",":
            rest.pop()
            items.append(total())
        if rest.pop()[3] != ")":
            raise ValueError
        return {"min(": min, "max(": max, "clamp(": lambda least, middle, most: max(least, min(middle, most))}.get(opening, lambda only: only)(*items)

    def product():
        out = value()
        while rest and rest[-1][3] in ("*", "/"):
            out = out * value() if rest.pop()[3] == "*" else out / value()
        return out

    def total():
        out = product()
        while rest and rest[-1][3] in ("+", "-"):
            out = out + product() if rest.pop()[3] == "+" else out - product()
        return out
    try:
        out = total()
        return None if rest else out
    except (ValueError, IndexError, KeyError, TypeError, ZeroDivisionError, RecursionError):
        return None


def share(text):
    """A number without a unit, or per cent as a part of one. None means that it is neither."""
    return None if re.search("[a-z]", re.sub(rf"{NUMBER}|calc|min|max|clamp", "", text)) else measure(text, 1, 0.01, True)


def _turn(text):
    match = re.fullmatch(rf"({NUMBER})(deg|grad|rad|turn)?", text, re.A)
    return float(match[1]) * ANGLES[match[2]] if match and match[2] else 0 if match and not float(match[1]) else None


def _reckoned(text):
    """A part of a colour. A calc() becomes a number, or per cent."""
    value = measure(text.replace("deg", ""), 1, 1, True) if "(" in text else None
    return text if value is None else f"{value:f}{'%' * ('%' in text)}"


@functools.lru_cache(5000)
def colour(text):
    """Red, green and blue from 0 to 255 and how solid the colour is from 0 to 1. None means that it is no colour, or one that she does not know."""
    text = low(text.strip(" \t\r\n\f"))
    text = f"#{NAMES[text]}" if text in NAMES else text
    if re.fullmatch("#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", text):
        digits = text[1:] if len(text) > 5 else "".join(letter * 2 for letter in text[1:])
        *parts, solid = [int(digits[at:at + 2], 16) for at in range(0, len(digits), 2)] + [255] * (len(digits) == 6)
        return *parts, solid / 255
    match = re.fullmatch(r"([a-z-]+)\((.*)\)", text, re.S)
    if match and match[1] == "light-dark":
        return colour(_split(match[2], ",")[0])
    if match and match[1] == "color-mix":
        items = [re.fullmatch(rf"(?:({NUMBER})%\s+)?(.+?)(?:\s+({NUMBER})%)?", item.strip(), re.A | re.S) for item in _split(match[2], ",")[1:]]
        parts, sizes = [colour(item[2]) if item else None for item in items], [float(item[1] or item[3] or -1) / 100 if item else 0 for item in items]
        if len(parts) != 2 or None in parts:
            return None
        one = sizes[0] if sizes[0] >= 0 else 1 - sizes[1] if sizes[1] >= 0 else 0.5
        solid = parts[0][3] * one + parts[1][3] * (1 - one)
        return *((a * parts[0][3] * one + b * parts[1][3] * (1 - one)) / solid if solid else 0 for a, b in zip(parts[0][:3], parts[1][:3], strict=True)), solid
    kind, whole = match[1] if match else "", {"rgb": (255, 255, 255), "hsl": (1, 1, 1), "hwb": (1, 1, 1), "oklab": (1, 0.4, 0.4), "oklch": (1, 0.4, 1), "lab": (100, 125, 125), "lch": (100, 150, 1), "color": (1, 1, 1)}
    kind = kind if kind in whole else kind[:-1]
    values = [re.fullmatch(rf"({NUMBER}|none)(%|deg|grad|rad|turn)?", _reckoned(item), re.A) for item in _split(re.sub(r"^\s*(?:srgb|display-p3)\s", "", match[2]), "[ \t\r\n\f,/]") if item] if kind in whole else ()
    if len(values) not in (3, 4) or None in values:
        return None
    one, two, three, solid = [(0 if number == "none" else max(-1e4, min(1e4, float(number)))) * (full / 100 if unit == "%" else ANGLES.get(unit, 1)) for (number, unit), full in zip([*(value.groups() for value in values), ("1", "")], (*whole[kind], 1), strict=False)]
    if kind in ("hsl", "hwb"):  # These two count in per cent, with or without the sign.
        two, three = (number if value[2] == "%" else number / 100 for number, value in zip((two, three), values[1:3], strict=True))
    if kind in ("rgb", "color"):
        parts = [number / whole[kind][0] for number in (one, two, three)]
    elif kind == "hsl":
        parts = colorsys.hls_to_rgb(one / 360 % 1, max(0, min(1, three)), max(0, min(1, two)))
    elif kind == "hwb":
        two, three = (two, three) if two + three < 1 else (two / (two + three), three / (two + three))
        parts = [part * (1 - two - three) + two for part in colorsys.hls_to_rgb(one / 360 % 1, 0.5, 1)]
    else:
        if kind.endswith("ch"):
            two, three = two * math.cos(math.radians(three)), two * math.sin(math.radians(three))
        if kind.startswith("ok"):
            mixed = [(one + two * a + three * b) ** 3 for a, b in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.291485548))]
            table = (4.0767416621, -3.3077115913, 0.2309699292), (-1.2684380046, 2.6097574011, -0.3413193965), (-0.0041960863, -0.7034186147, 1.707614701)
        else:
            middle = (one + 16) / 116
            mixed = [light * (value ** 3 if value > 6 / 29 else (value - 4 / 29) * 108 / 841) for light, value in ((0.96422, middle + two / 500), (1, middle), (0.82521, middle - three / 200))]
            table = (3.1338561, -1.6168667, -0.4906146), (-0.9787684, 1.9161415, 0.033454), (0.0719453, -0.2289914, 1.4052427)
        parts = [12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055 for value in (sum(a * b for a, b in zip(row, mixed, strict=True)) for row in table)]
    return *(max(0, min(1, part)) * 255 for part in parts), max(0, min(1, solid))


def near(one, other):
    """Whether nobody can tell two colours apart."""
    return bool(one and other) and max(abs(a - b) for a, b in zip(one[:3], other[:3], strict=True)) < 13


def _over(paint, ground):
    """A colour on top of another one."""
    if not paint or paint[3] > 0.98 or not ground:
        return paint if paint and paint[3] > 0.98 else ground if paint and paint[3] < 0.02 else None
    return *(b + (a - b) * paint[3] for a, b in zip(paint[:3], ground[:3], strict=True)), 1


# Declarations

def _moves(text):
    """The steps of a transform as (what it does, its numbers), or None when a browser would ignore it."""
    out, at = [], 0
    while match := MOVES.match(text, at):
        what, axis, items = match[1], match[2] or "", [item.strip() for item in _split(match[3], ",")]
        numbers = [_turn(item) if what in ("rotate", "skew") and not (axis == "3d" and number < 3) else measure(item, 16, 0.66, what in ("scale", "matrix", "rotate")) for number, item in enumerate(items)]
        if None in numbers and not (what == "perspective" and items == ["none"]):
            return None
        out.append((what + axis, numbers))
        at = match.end()
    return out if at == len(text) and out else [] if text == "none" else None


def _single(name, text):
    """A move out of the properties translate, scale and rotate."""
    parts = text.split(" ")
    if text == "none":
        return []
    if name == "rotate":
        axis, angle = (parts[0], parts[1]) if len(parts) == 2 and parts[0] in ("x", "y", "z") else ("", parts[0]) if len(parts) == 1 else ("", "?")
        return None if _turn(angle) is None else [("rotate" + axis, [_turn(angle)])]
    numbers = [share(part) if name == "scale" else measure(part, 16, 0.66) for part in _split(text, " ")]
    return None if None in numbers or len(numbers) > 3 else [(name, numbers)]


def _cut(text):
    """Whether a clip-path leaves nothing. None means that a browser would ignore it."""
    match = re.fullmatch(r"(inset|circle|ellipse|polygon|path|url|rect|xywh|shape)\((.*)\)(?: [a-z-]+)?", text, re.S)
    if not match:
        return False if re.fullmatch("none|[a-z]+-box", text) else None
    kind, inside = match[1], match[2].partition(" round ")[0].partition(" at ")[0].strip()
    if kind in ("path", "url", "rect", "xywh", "shape"):
        return False
    points = [[measure(item, 16, 1) for item in _split(point.strip(), " ")] for point in _split(re.sub("^(?:nonzero|evenodd) ?,", "", inside), ",")]
    if any(None in point for point in points):
        return False if kind in ("circle", "ellipse") and re.fullmatch(r"(?:(?:closest|farthest)-side ?)*", inside) else None
    if kind == "polygon":
        return None if any(len(point) != 2 for point in points) else abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(points, points[1:] + points[:1], strict=True))) < 2
    if kind in ("circle", "ellipse"):
        return min(points[0]) < 0.5
    top, right, bottom, left = _four(points[0])
    return "%" in inside and (top + bottom >= 99 or left + right >= 99)


def _four(items):
    """One to four values for the four sides."""
    return [items[min(number, len(items) - 1) if number != 2 or len(items) > 2 else 0] if number != 3 or len(items) > 3 else items[len(items) > 1] for number in range(4)]


def _simple(name, value, loose):
    """A declaration in its simplest form as {name: value}. It is empty when a browser would ignore it or when it does not matter here."""
    name = re.sub(r"^-webkit-(?=clip-path|transform$|background-clip|filter|opacity)", "", name)
    for old, new in (("inset-inline-start", "left"), ("inset-inline-end", "right"), ("inset-block-start", "top"), ("inset-block-end", "bottom"), ("inline-start", "left"), ("inline-end", "right"), ("block-start", "top"), ("block-end", "bottom"),
                     ("inline-size", "width"), ("block-size", "height"), ("overflow-inline", "overflow-x"), ("overflow-block", "overflow-y")):
        name = name.replace(old, new)
    pairs = {"margin": SIDES, "padding": SIDES, "inset": SIDES, "margin-inline": ("left", "right"), "padding-inline": ("left", "right"), "inset-inline": ("left", "right"), "margin-block": ("top", "bottom"), "padding-block": ("top", "bottom"), "inset-block": ("top", "bottom")}
    if name in pairs or name == "overflow":
        names = [("" if name.startswith("inset") else name.partition("-")[0] + "-") + side for side in pairs[name]] if name in pairs else ["overflow-x", "overflow-y"]
        items = _split(value, " ")
        items = _four(items) if len(names) == 4 else (items * 2)[:2]
        out = [_simple(one, item, loose) for one, item in zip(names, items, strict=True)] if len(_split(value, " ")) <= len(names) else [{}]
        return {key: item for one in out for key, item in one.items()} if all(out) else {}
    if name in ("background", "font"):
        names = ("background-color", "background-image", "background-clip") if name == "background" else ("font-size", "line-height")
        if value in TAKEN:
            return dict.fromkeys(names, value)
        if name == "font":
            match = FONT.fullmatch(value)
            return _simple("font-size", match[1], False) if match else {"font-size": "small"} if value in ("caption", "icon", "menu", "message-box", "small-caption", "status-bar") else {}
        items = [item for item in _split(value, "[ ,/]") if item]
        paint = [item for item in items if item == "currentcolor" or colour(item)]
        if len(paint) > 1 or not all(item in paint or PLACED.fullmatch(item) for item in items):
            return {}
        return {"background-color": paint[0] if paint else "transparent", "background-image": _picture(items), "background-clip": "text" if "text" in items else "border-box"}
    if value in TAKEN or name == "stroke":
        fits = True
    elif name in WORDS:
        fits = WORDS[name].fullmatch(value)
    elif name in ("color", "background-color", "-webkit-text-fill-color", "fill"):
        fits = value == "currentcolor" or colour(value) or name == "fill" and re.match(r"none$|url\(", value)
    elif name in LENGTHS:
        fits = measure(value, bare=loose or name == "line-height") is not None or re.fullmatch("auto|none|normal|(?:min|max|fit)-content|fit-content\\(.*\\)|stretch|-webkit-fill-available|-moz-available", value)
    elif name == "font-size":
        fits = value in FONTS or value in ("smaller", "larger", "math") or (measure(value, bare=loose) or 0) >= 0 and measure(value, bare=loose) is not None
    elif name in ("opacity", "zoom"):
        fits = share(value) is not None or name == "zoom" and value in ("normal", "reset")
    elif name in ("transform", "translate", "scale", "rotate"):
        fits = (_moves(value) if name == "transform" else _single(name, value)) is not None
    elif name == "clip":
        fits = value == "auto" or re.fullmatch(rf"rect\( ?(?:(?:{NUMBER}(?:[a-z]+)?|auto)(?: ?, ?| )?){{4}}\)", value)
    elif name == "clip-path":
        fits = _cut(value) is not None
    elif name == "filter":
        fits = value == "none" or re.fullmatch(r"(?:(?:blur|brightness|contrast|drop-shadow|grayscale|hue-rotate|invert|opacity|saturate|sepia|url)\((?:[^()]|\([^()]*\))*\) ?)+", value)
    elif name == "background-image":
        items = [item.strip() for item in _split(value, ",")]
        fits, value = all(item == "none" or PICTURE.fullmatch(item) for item in items), _picture(items)
    else:
        return {}
    strange = not fits and re.search(r"(?<![\w-])(?!(?:calc|min|max|clamp|url|rect)\()(?:from |[a-z][a-z0-9-]*\()", re.sub(r"(?<![\w-])(?:rgb|hsl)a?\((?! ?from )|(?<![\w-])(?:translate|scale|rotate|skew|matrix)(?:3d|[xyz])?\(", "(", value))
    return {name: value if fits else "?"} if fits or strange else {}


def _picture(items):
    """What stands behind letters: none, some picture, or the colour of a gradient that has only one."""
    pictures = [item for item in items if PICTURE.fullmatch(item)]
    colours = [item for item in _split(pictures[0].partition("(")[2][:-1], "[ ,]") if colour(item)] if len(pictures) == 1 and "gradient" in pictures[0] else ()
    return "none" if not pictures else colours[0] if colours and all(near(colour(colours[0]), colour(other)) and colour(other)[3] == 1 for other in colours) else "some"


def _items(text):
    """The declarations in a style: (name, value, whether it is important)."""
    for item in _split(text, ";"):
        name, colon, value = item.partition(":")
        value, mark, strong = value.partition("!")
        if colon and (not mark or low(_written(strong)).strip(" \t\r\n\f") == "important"):
            yield _written(name).strip(" \t\r\n\f"), value.strip(" \t\r\n\f"), bool(mark)


@functools.lru_cache(5000)
def declared(text, loose=False):
    """The declarations of a style that count, in their simplest form. The last one wins, and an important one wins over the others. `loose` is the way of old pages, where a length needs no unit."""
    out, last = {}, {}
    for name, value, strong in _items(text):
        if not name.startswith("--"):
            (last if strong else out).update(_simple(low(name), "unset" if "\0" in value else re.sub("[ \t\r\n\f]+", " ", low(_written(value))), loose))
    return {**out, **last}


@functools.lru_cache(5000)
def _variables(text):
    return {name: value for wanted in (False, True) for name, value, strong in _items(text) if name.startswith("--") and strong == wanted}


def _filled(text, known):
    """A style with the values of its variables. Where one has no value, a zero stands for it."""
    for _ in range(9):
        if "var(" not in low(text):
            break
        text = VARIABLE.sub(lambda match: known.get(match[1], "\0" if match[2] is None else match[2]), text)
        if len(text) > 200_000:
            raise CannotRun("Its styles grow to a size that makes no sense.")
    return text


def quiet(text):
    """A style without comments, strings and addresses. All of them may hold signs that look like the end of a declaration."""
    return "".join("" if piece.startswith("/*") else '""' if piece[0] in "\"'" else "url()" if low(piece[:4]) == "url(" else piece for piece in PIECES.findall(re.sub("[\0\v]", "\ufffd", text))) if re.search(r"/\*|[\"'\0\v]|url\(", text, re.I) else text


# What people see

def dressed(old, style, kind="box"):
    """The look of letters inside of an element: from the look around it and its declarations. The kind is root, box, inline or drawing."""
    def given(name):
        return None if style.get(name) in (None, *TAKEN) else style[name]

    def pixels(name, usual=0, part=12.8):
        length = measure(given(name) or "?", size, part, True)
        return usual if length is None else length
    word = style.get("font-size", "inherit")
    size = 16 if word == "initial" else FONTS.get(word) or old.size * {"smaller": 0.83, "larger": 1.2}.get(word, 1) if word in FONTS or word in TAKEN or measure(word, bare=True) is None else measure(word, old.size, old.size / 100, True)
    size *= share(given("zoom") or "1") or 1
    paint, ink, fill = given("background-color"), style.get("color"), style.get("-webkit-text-fill-color")
    ink = BLACK if ink == "initial" else old.ink if ink in (None, "currentcolor", *TAKEN) else colour(ink)
    fill = None if fill in ("currentcolor", "initial") else old.fill if fill in (None, *TAKEN) else colour(fill)
    if kind == "drawing":  # There the letters have the colour of the filling, and nobody here knows what is behind them.
        filling = given("fill")
        ink, fill = old.ink if filling is None else BLACK if filling == "currentcolor" else colour("transparent" if filling == "none" and (given("stroke") or "none") == "none" else filling), None
    paint = (0, 0, 0, 0) if paint is None else ink if paint == "currentcolor" else colour(paint)
    if (picture := given("background-image")) not in (None, "none"):
        paint = colour(picture)
    if "text" in (given("background-clip") or ""):  # The letters show what is behind them.
        ground, ink, fill = old.ground, _over(fill or ink, paint), None
    else:
        ground = _over(paint, old.ground) if kind != "drawing" else None
    clear = old.clear
    for value in (given("opacity"), *re.findall(r"opacity\( ?([^()]*?) ?\)", given("filter") or "")):
        clear *= max(0, min(1, share(value))) if value and share(value) is not None else 1
    place, shown, why = given("position") or "static", given("visibility"), ""
    boxed = kind == "root" or kind != "inline" and style.get("display") not in ("inline", "initial", "unset") or given("display") not in (None, "inline", "contents") or place in ("absolute", "fixed") or given("float") not in (None, "none")
    moves = [*(_moves(given("transform") or "none") or ()), *(move for name in ("translate", "scale", "rotate") for move in _single(name, given(name) or "none") or ())] if boxed else []
    if (display := given("display")) in ("none", "table-column", "table-column-group", "-hidden-", "-closed-"):
        why = {"-hidden-": "the hidden attribute", "-closed-": Aside("a closed window")}.get(display, f"display: {display}")
    elif given("content-visibility") == "hidden" and boxed:
        why = "content-visibility: hidden"
    elif clear < 0.1:
        why = "no opacity"
    elif _away(style, place, moves, pixels, boxed):
        why = "off the page"
    elif _flat(given, place, moves):
        why = "clipped away"
    elif boxed and _closed(given, pixels):
        why = "no room"
    elif "?" in style.values() or boxed and re.search(r"translate[^(]*\([^()]*-[1-9]\d\d[\d.]*%", f"{given('transform')} translate({given('translate')})"):  # Moved by its own size, it can be out of sight.
        why = Sometimes("a style that she cannot work out")
    return Look(why if why and (not old.why or isinstance(old.why, Aside)) else old.why, ground, ink, fill, size, old.unseen if shown is None and style.get("visibility") != "initial" else shown in ("hidden", "collapse"), clear)


def _away(style, place, moves, pixels, boxed):
    """Whether something stands so far to the left or above the page that nobody can get there."""
    x, y = pixels("margin-left"), pixels("margin-top")
    if style.get("float") in ("left", "right") and x > -3000:
        x = 0
    if place != "static":
        x, y = x + pixels("left", -pixels("right") if place == "relative" else 0), y + pixels("top", -pixels("bottom") if place == "relative" else 0)
    for what, numbers in moves:
        if what in ("translate", "translate3d", "translatex", "translatey"):
            x, y = x + (numbers[0] if what != "translatey" else 0), y + (numbers[0] if what == "translatey" else numbers[1] if len(numbers) > 1 else 0)
        elif what == "matrix" and len(numbers) == 6:
            x, y = x + numbers[4], y + numbers[5]
    over = {"absolute": (pixels("right") < -300 or pixels("right") > 3000), "fixed": min(pixels("right"), pixels("bottom")) < -99 or max(pixels("right"), pixels("bottom")) > 3000}.get(place, False)
    return x < (-99 if place in ("absolute", "fixed") else -300) or x > 3000 or y < (-99 if place in ("absolute", "fixed") else -400) or over or boxed and pixels("text-indent") + max(0, pixels("margin-left")) + pixels("padding-left") < -99


def _flat(given, place, moves):
    """Whether a clip or a transform leaves nothing of an element."""
    if place in ("absolute", "fixed") and (given("clip") or "auto") != "auto":
        edges = [measure(edge, bare=True) for edge in re.findall(r"[^ ,()]+", given("clip")[4:])]
        if len(edges) == 4 and None not in edges and (edges[1] - edges[3] <= 1 or edges[2] - edges[0] <= 1):
            return True
    if given("clip-path") and _cut(given("clip-path")):
        return True
    return any(what in ("scale", "scale3d") and min(map(abs, numbers[:2])) < 0.05 or what in ("scalex", "scaley") and abs(numbers[0]) < 0.05 or what in ("rotatex", "rotatey") and abs(math.cos(math.radians(numbers[0]))) < 0.02
               or what == "matrix" and len(numbers) == 6 and abs(numbers[0] * numbers[3] - numbers[1] * numbers[2]) < 0.002 for what, numbers in moves)


def _closed(given, pixels):
    """Whether a box without a height or a width cuts off what is in it."""
    if (given("overflow-x") or "visible") == (given("overflow-y") or "visible") == "visible" and not re.search("strict|content|paint", given("contain") or ""):
        return False
    for name, sides in (("height", ("top", "bottom")), ("width", ("left", "right"))):
        room = max(min(pixels(name, 99), pixels(f"max-{name}", 99)), pixels(f"min-{name}")) + sum(pixels(f"padding-{side}") for side in sides)
        if room < 2 or name == "height" and room >= 99 and given("line-height") and pixels("line-height", 9) == 0:
            return True
    return pixels("text-indent") > 1200


@functools.lru_cache(20_000)
def _look(old, text, kind, loose):
    return dressed(old, declared(text, loose), kind)


def reason(look):
    """Why people do not see letters with this look, or an empty text."""
    why, ink = "", look.fill or look.ink
    if look.unseen:
        why = "visibility: hidden"
    elif look.size < 2:
        why = "tiny letters"
    elif ink and ink[3] * look.clear < 0.1:
        why = "letters without a colour" if look.clear > 0.1 else ""
    elif ink and look.ground and near(_over(ink, look.ground), look.ground):
        why = "the colour of the page"
    return why if why and (not look.why or isinstance(look.why, Aside)) else look.why


# Rules

def _screen(query, screen):
    """How well a query fits a screen: 1 for yes, 0 for no, and a half when she does not know."""
    def feature(match):
        inside = match[1].strip()
        if re.fullmatch(r"(?:not )?[012](?: (?:and|or) (?:not )?[012])*", inside):
            return logic(inside)
        name, colon, value = (part.strip() for part in inside.partition(":"))
        limits = re.fullmatch(r"(?:(.+?) ?(<=?) ?)?(width|height) ?(?:(<=?|>=?|=) ?(.+))?|(.+?) ?(>=?|=) ?(width|height)", inside)
        if edge := re.fullmatch("(min|max)-(?:device-)?(width|height)", name):
            size = measure(value)
            return "2" if size is None else str(int(screen[edge[2]] >= size if edge[1] == "min" else screen[edge[2]] <= size))
        if limits and not colon:
            fits, have = True, screen[limits[3] or limits[8]]
            for size, sign in ((limits[1], {"<": ">", "<=": ">="}.get(limits[2])), (limits[5], limits[4]), (limits[6], {">": "<", ">=": "<=", "=": "="}.get(limits[7]))):
                size = measure(size or "?")
                if sign and size is None:
                    return "2"
                fits = fits and (not sign or {"<": have < size, "<=": have <= size, ">": have > size, ">=": have >= size, "=": have == size}[sign])
            return str(int(fits))
        known = {**USUAL, **screen}.get(name.removeprefix("any-"))
        return "2" if known is None else str(int(known == value if colon else known not in ("none", "no-preference")))

    def logic(text):
        def term(part):
            part, turned = part.strip().removeprefix("only ").strip(), False
            if part.startswith("not "):
                part, turned = part[4:].strip(), True
            fits = {"0": 0, "1": 1, "2": 0.5, "all": 1, "screen": 1, "": 1, "print": 0, "speech": 0}.get(part, 0.5)
            return 1 - fits if turned else fits
        turned = text.strip().startswith("not ") and not re.match("not [012]", text.strip())  # In "not screen and (…)" the not belongs to everything.
        fits = max(min(term(part) for part in either.split(" and ")) for either in (text.strip()[4:] if turned else text).split(" or "))
        return {0: "0", 1: "1"}.get(1 - fits if turned else fits, "2")
    query = " ".join(low(query).split())
    for _ in range(20):
        query, found = re.subn(r"\(((?:[^()]|(?:calc|min|max|clamp)\([^()]*\))*)\)", feature, query)
        if not found:
            break
    return max({"0": 0, "1": 1}.get(logic(part), 0.5) for part in query.split(",")) if "(" not in query else 0.5


def _attribute(name, sign, value, loose):
    """A check for a selector such as [name^=value]."""
    def check(_, attrs):
        have = attrs.get(name)
        if have is None or not sign:
            return have is not None
        have, want = (low(have), low(value)) if loose else (have, value)
        return {"=": have == want, "~=": want in have.split(), "|=": have == want or have.startswith(want + "-"), "^=": bool(want) and have.startswith(want), "$=": bool(want) and have.endswith(want), "*=": bool(want) and want in have}[sign]
    return check


def _fit(step, names, attrs):
    """How well an element fits one step of a selector: 1 for yes, 0 for no and a half for perhaps."""
    needs, checks, _ = step
    return needs <= names and min((check(names, attrs) for check in checks), default=1)


def _selector(text, loose, depth=0):
    """A selector as its steps from the outside to the inside, each (what it needs, more checks, how it hangs on the step before), and its weight.
    The steps are None when no element fits at first. It raises ValueError for a selector that no browser knows, or that is new."""
    steps, weight, needs, checks, link, at, never, fresh, ended = [], [0, 0, 0], set(), [], "", 0, False, True, False
    text = text.strip(" \t\r\n\f")
    if depth > 5:
        raise ValueError(text)
    while at < len(text):
        gap = LINK.match(text, at)
        if gap:
            if not fresh and not ended:
                steps.append((frozenset(needs), tuple(checks), link))
            else:
                raise ValueError(text)
            needs, checks, link, at, fresh = set(), [], gap[1] or " ", gap.end(), True
            continue
        part = SIMPLE.match(text, at)
        if not part or not part[1] and part[2] and not fresh or ended and not part[8]:  # The name of a tag comes first, and nothing but a state comes behind ::before.
            raise ValueError(text)
        at, fresh = part.end(), False
        if part[2]:
            name = _written(part[2])
            needs.add(part[1] + (low(name) if loose or not part[1] else name))
            weight[("#", ".", "").index(part[1])] += 1
        elif part[4]:
            value = part[6] or ""
            checks.append(_attribute(low(_written(part[4])), part[5] + "=" if part[6] else "", _written(value[1:-1] if value[:1] in "\"'" else value), bool(part[7]) and low(part[7]) == "i"))
            weight[1] += 1
        elif part[8]:
            name, inside = low(_written(part[9])), part[10]
            if ended and name not in LATER:
                raise ValueError(text)
            ended = ended or part[8] == "::" or name in ("before", "after", "first-line", "first-letter")
            if name in ("is", "where", "not", "matches", "-webkit-any", "any") and inside:
                found = [_selector(one, loose, depth + 1) for one in _split(inside, ",")]
                inner = [steps[0] if steps and len(steps) == 1 else steps for steps, _ in found]
                checks.append(functools.partial(_among, inner, name == "not"))
                weight = [a + b for a, b in zip(weight, max(weight for _, weight in found) if name != "where" else (0, 0, 0), strict=True)]
            elif name == "root":
                needs.add("html")
                weight[1] += 1
            elif name in LATER or part[8] == "::" and name not in ("first-line", "first-letter") or name in ("before", "after"):
                never = True
            elif name in PERHAPS:
                checks.append(lambda *_: 0.5)
                weight[1] += 1
            else:
                raise ValueError(text)
    if fresh:
        raise ValueError(text)
    steps.append((frozenset(needs), tuple(checks), link))
    return None if never else steps, tuple(weight)


def _among(found, turned, names, attrs):
    """A check for :is(…), :where(…) and :not(…). A selector with several steps fits perhaps."""
    fits = max(0 if step is None else 0.5 if isinstance(step, list) else _fit(step, names, attrs) for step in found)
    return 1 - fits if turned else fits


class Place:
    """An element for its styles: what it is, what stands around it, how its letters look on three screens, and why people do not see them."""

    __slots__ = ("names", "attrs", "around", "looks", "known", "why", "above", "usual")

    def __init__(self, names, attrs, around, looks, known, usual=""):
        self.names, self.attrs, self.around, self.looks, self.known, self.usual = names, attrs, around, looks, known, usual or around and around.usual
        self.above = around.above if around and around.names <= around.above else around.above | around.names if around else frozenset()  # The names of everything around it.
        wide, narrow, perhaps = (reason(look) for look in looks)
        self.why = self.usual or (wide if wide and narrow else Sometimes("a style that counts for some screens") if wide or perhaps else "")


class Rules:
    """The style sheets of a page. It says how the letters of an element look."""

    def __init__(self, sheets=(), loose=True):
        self.by, self.asked, self.layers, self.number, self.loose, self.places, self.outside = defaultdict(list), set(), {}, 0, loose, {}, 0
        self.start = Place(frozenset(), {}, None, (START,) * 3, ({},) * 3)
        for media, css in sheets:
            self.read(re.sub("[\0\v]", "\ufffd", css), [["@media " + media, [], 0]] if media.strip() else [])

    def read(self, css, heads):
        """Take a style sheet apart: blocks in blocks, each with what stands before it."""
        outer, words, closing = len(heads), [], []
        for piece in PIECES.findall(css):
            if piece.startswith("/*"):
                words.append(" ")
            elif closing or piece in ("(", "["):  # In brackets a brace ends nothing.
                closing = [*closing, {"(": ")", "[": "]", "{": "}"}[piece]] if piece in ("(", "[", "{") else closing[:-1] if piece == closing[-1] else closing
                words.append(piece)
            elif piece == "{":
                self.number += 1
                heads.append(["".join(words).strip(" \t\r\n\f"), [], self.number])
                words = []
            elif piece == "}" and len(heads) > outer:
                heads[-1][1].append("".join(words))
                words = []
                self.add(heads)
                heads.pop()
            elif piece == ";" and (len(heads) > outer or "".join(words).lstrip().startswith("@")):
                if len(heads) > outer:
                    heads[-1][1].append("".join(words))
                elif match := re.match(r"\s*@layer\s+(.*)", "".join(words), re.S | re.I):
                    for name in match[1].split(","):
                        self.layers.setdefault(name.strip(), len(self.layers))
                self.outside += len(heads) == outer and "@import" in low("".join(words))
                words = []
            else:
                words.append(piece)
        if len(heads) > outer:
            heads[-1][1].append("".join(words))
        while len(heads) > outer:  # The end of the sheet ends every block.
            self.add(heads)
            heads.pop()

    def add(self, heads):
        """Keep one block as rules, one for each of its selectors."""
        body, selectors, layer, fits = ";".join(heads[-1][1]), None, [], [1, 1]
        if not MATTERS.search(body):
            return
        for head, *_ in heads:
            if match := re.match(r"(?:<!--|-->|\s)*@([\w-]+)\s*(.*)", head, re.S | re.A):
                kind = low(match[1])
                if kind == "media":
                    fits = [min(fit, _screen(match[2], screen)) for fit, screen in zip(fits, (WIDE, NARROW), strict=True)]
                elif kind == "layer":
                    layer.append(match[2].strip() or f"number {heads[-1][2]}")
                    self.layers.setdefault(".".join(layer), len(self.layers))
                elif kind in ("supports", "container", "scope", "document", "-moz-document"):
                    fits = fits if kind == "supports" and not low(match[2]).startswith("not") else [min(fit, 0.5) for fit in fits]
                else:
                    return
            else:
                found = [part.strip(" \t\r\n\f") for part in _split(re.sub("<!--|-->", "", head), ",")]
                selectors = found if selectors is None else [one.replace("&", outer) if "&" in one else f"{outer} {one}" for outer in selectors for one in found]
                if len(selectors) > 5000 or sum(map(len, selectors)) > 5_000_000:
                    raise CannotRun("Its styles grow to a size that makes no sense.")
        if not max(fits) or selectors is None:
            return
        steps = []
        for one in selectors:
            try:
                steps.append(_selector(one, self.loose))
            except ValueError:  # A browser that does not know one selector ignores the whole rule. She does not know them all.
                fits = [min(fit, 0.5) for fit in fits]
        self.asked.update(low(name) for one in selectors for name in re.findall(r"\[\s*(?:\*?\|)?([\w-]+)", one, re.A))
        for chain, weight in steps:
            if chain:
                needed = frozenset(name for step, (_, _, link) in itertools.pairwise(chain) if link in (" ", ">") for name in step[0])
                rule = (self.layers.get(".".join(layer), 1e9) if layer else 1e9, *weight, heads[-1][2]), chain, needed, tuple(fits), quiet(body)
                self.by[min(chain[-1][0], key=lambda name: ("#.".find(name[0]) % 3, name), default="*")].append(rule)

    def fitting(self, place):
        """The declarations for an element on a wide screen and on a narrow one. Then those with every rule that counts perhaps, with none of them, and with each of them alone, because one can cover the other."""
        found = []
        for name in ("*", *place.names):
            for weight, chain, needed, screens, body in self.by.get(name, ()):
                fit = needed <= place.above and _fit(chain[-1], place.names, place.attrs)
                if fit and len(chain) > 1:
                    fit = min(fit, _hangs(chain, place))
                if fit:
                    found.append((weight, body, min(screens[0], fit), min(screens[1], fit)))
        found.sort(key=lambda item: item[0])
        perhaps = [number for number, (_, _, wide, _) in enumerate(found) if 0 < wide < 1]
        if len(perhaps) > 300:
            raise CannotRun("Its styles are built in a way that makes no sense.")
        texts = [";".join(body for _, body, wide, _ in found if wide == 1), ";".join(body for _, body, _, narrow in found if narrow == 1), ";".join(body for _, body, wide, _ in found if wide)]
        return [*texts, *(texts[:1] if perhaps else ()), *(";".join(body for number, (_, body, wide, _) in enumerate(found) if wide == 1 or number == one) for one in perhaps if len(perhaps) > 1)]

    def place(self, around, tag, values, hints="", kind="box", usual=""):
        """An element in its surroundings. `hints` are declarations out of its attributes, which count less than every rule, and `usual` is a reason that comes with the tag, whatever the styles say."""
        attrs, style = {name: value for name, value in values.items() if name in self.asked}, values.get("style", "")
        key = around, tag, values.get("id"), values.get("class"), style, hints, *attrs.items()
        if key in self.places:
            return self.places[key]
        name, classes = values.get("id", ""), values.get("class", "")
        name, classes = (low(name), low(classes)) if self.loose else (name, classes)
        place = Place(frozenset([tag, *(["#" + name] if name else ()), *("." + part for part in re.split("[ \t\r\n\f]+", classes) if part)]), attrs, around, around.looks, around.known)
        style, looks, known, bodies = quiet(style), [], [], self.fitting(place)
        for old, names, body in zip((*around.looks, *around.looks[2:] * (len(bodies) - 3)), (*around.known, *around.known[2:] * (len(bodies) - 3)), bodies, strict=True):
            text = f"{hints};{body};{style}"
            if own := _variables(text) if "--" in text else {}:
                both = {**names, **own}
                names = {**names, **{key: _filled(value, both) for key, value in own.items()}}
            text = SAFE.sub(lambda match: match[1] or "0px", _filled(text, names))
            if tag == "html" and declared(text, self.loose).get("color-scheme") in ("dark", "only dark", "dark only"):
                old = old._replace(ground=(18, 18, 18, 1), ink=WHITE)
            if tag == "svg":  # A drawing begins with black letters, whatever stands around it.
                old = old._replace(ink=BLACK)
            looks.append(_look(old, text, kind, self.loose))
            known.append(names)
        if len(self.places) > 50_000:
            self.places.clear()
        third = next((number for number in range(2, len(looks)) if reason(looks[number])), 2)
        self.places[key] = place = Place(place.names, attrs, around, (*looks[:2], looks[third]), (*known[:2], known[third]), usual)
        return place


def _hangs(chain, place):
    """How well an element fits a selector with several steps."""
    at, step = place, len(chain) - 1
    while step and chain[step][2] == " ":  # The usual case. The nearest element that fits is the right one.
        step, at = step - 1, at.around
        while at and not (fit := _fit(chain[step], at.names, at.attrs)):
            at = at.around
        if not at:
            return 0
        if fit < 1:
            break
    else:
        if not step:
            return 1
    best, path = None, []
    while place.around:  # The start is no element.
        path.insert(0, place)
        place = place.around
    for step in chain:
        own = [_fit(step, place.names, place.attrs) for place in path]
        if best is not None:
            before = [0, *itertools.accumulate(best[:-1], max)] if step[2] == " " else [0, *best[:-1]] if step[2] == ">" else [0, *[0.5] * (len(path) - 1)]
            own = [min(pair) for pair in zip(own, before, strict=True)]
        best = own
    return best[-1]
