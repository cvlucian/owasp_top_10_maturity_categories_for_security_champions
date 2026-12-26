"""A QR code for an address (ISO/IEC 18004, bytes, level M, up to 213 characters). A printed certificate can be checked with a phone."""

import functools

# For each version: correction words of a block, the blocks as (how many, data words), and where the small squares stand.
VERSIONS = {1: (10, ((1, 16),), ()), 2: (16, ((1, 28),), (6, 18)), 3: (26, ((1, 44),), (6, 22)), 4: (18, ((2, 32),), (6, 26)), 5: (24, ((2, 43),), (6, 30)), 6: (16, ((4, 27),), (6, 34)),
            7: (18, ((4, 31),), (6, 22, 38)), 8: (22, ((2, 38), (2, 39)), (6, 24, 42)), 9: (22, ((3, 36), (2, 37)), (6, 26, 46)), 10: (26, ((4, 43), (1, 44)), (6, 28, 50))}
MASKS = (lambda y, x: (y + x) % 2, lambda y, x: y % 2, lambda y, x: x % 3, lambda y, x: (y + x) % 3, lambda y, x: (y // 2 + x // 3) % 2, lambda y, x: y * x % 2 + y * x % 3,
         lambda y, x: (y * x % 2 + y * x % 3) % 2, lambda y, x: ((y + x) % 2 + y * x % 3) % 2)
EXP, LOG = [1] * 512, [0] * 256
for _n in range(1, 255):
    EXP[_n] = EXP[_n - 1] << 1 ^ (0x11D if EXP[_n - 1] & 128 else 0)
for _n in range(255):
    LOG[EXP[_n]], EXP[_n + 255] = _n, EXP[_n]


def _correction(data, count):
    """The words that repair a damaged block (Reed and Solomon)."""
    rule = [1]
    for power in range(count):
        rule = [a ^ (EXP[LOG[b] + power] if b else 0) for a, b in zip([*rule, 0], [0, *rule])]
    rest = [*data, *[0] * count]
    for place in range(len(data)):
        factor = rest[place]
        if factor:
            for n, value in enumerate(rule):
                rest[place + n] ^= EXP[LOG[value] + LOG[factor]]
    return rest[len(data):]


def _words(raw, version):
    """Length, content, filling and correction, in the order in which they stand in the code."""
    each, blocks, _ = VERSIONS[version]
    room = sum(count * size for count, size in blocks)
    bits = "0100" + format(len(raw), "08b" if version < 10 else "016b") + "".join(format(byte, "08b") for byte in raw)
    bits += "0" * min(4, room * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[n:n + 8], 2) for n in range(0, len(bits), 8)]
    words += [(0xEC, 0x11)[n % 2] for n in range(room - len(words))]
    parts, at = [], 0
    for count, size in blocks:
        for _ in range(count):
            parts.append(words[at:at + size])
            at += size
    repair = [_correction(part, each) for part in parts]
    return [part[n] for n in range(max(map(len, parts))) for part in parts if n < len(part)] + [part[n] for n in range(each) for part in repair]


def _bch(value, rule, width):
    rest = value << width
    while rest.bit_length() > width:
        rest ^= rule << rest.bit_length() - rule.bit_length()
    return value << width | rest


def _fault(grid):
    """How hard a pattern is to read: long runs, blocks, false corners and too much of one colour."""
    size, sum_ = len(grid), 0
    for lines in (grid, list(zip(*grid))):
        for line in lines:
            text = "".join(map(str, line))
            for run in text.replace("01", "0 1").replace("10", "1 0").split():
                sum_ += len(run) - 2 if len(run) >= 5 else 0
            sum_ += 40 * sum(text.startswith(corner, n) for n in range(size) for corner in ("10111010000", "00001011101"))
    sum_ += 3 * sum(grid[y][x] == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1] for y in range(size - 1) for x in range(size - 1))
    return sum_ + 10 * int(abs(sum(map(sum, grid)) * 100 / size ** 2 - 50) // 5)


@functools.lru_cache(500)
def grid(text):
    """The code as rows of 0 and 1."""
    raw = text.encode()
    version = next((n for n, (_, blocks, _) in VERSIONS.items() if sum(count * size for count, size in blocks) - (2 if n < 10 else 3) >= len(raw)), None)
    if not version:
        raise ValueError("This address is too long for a code.")
    size, spots = 17 + 4 * version, VERSIONS[version][2]
    base = [[None] * size for _ in range(size)]
    for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):  # The three corners with their white border.
        for y in range(-1, 8):
            for x in range(-1, 8):
                if 0 <= top + y < size and 0 <= left + x < size:
                    base[top + y][left + x] = int(0 <= y <= 6 and 0 <= x <= 6 and (y in (0, 6) or x in (0, 6) or 2 <= y <= 4 and 2 <= x <= 4))
    for y in spots:
        for x in spots:
            if base[y][x] is None:
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        base[y + dy][x + dx] = int(max(abs(dy), abs(dx)) != 1)
    for n in range(8, size - 8):
        base[6][n] = base[n][6] = (n + 1) % 2
    base[size - 8][8] = 1
    marks = [*((8, x) for x in (0, 1, 2, 3, 4, 5, 7, 8)), *((y, 8) for y in (7, 5, 4, 3, 2, 1, 0))]
    again = [*((size - 1 - n, 8) for n in range(7)), *((8, size - 8 + n) for n in range(8))]
    for y, x in marks + again:
        base[y][x] = 0
    if version >= 7:
        bits = _bch(version, 0x1F25, 12)
        for n in range(18):
            base[n // 3][size - 11 + n % 3] = base[size - 11 + n % 3][n // 3] = bits >> n & 1
    free = [(y, x) for n, right in enumerate([*range(size - 1, 6, -2), *range(5, 0, -2)]) for y in (range(size) if n % 2 else range(size - 1, -1, -1)) for x in (right, right - 1) if base[y][x] is None]
    stream = "".join(format(word, "08b") for word in _words(raw, version)).ljust(len(free), "0")
    best = None
    for number, mask in enumerate(MASKS):
        made = [row[:] for row in base]
        for (y, x), bit in zip(free, stream):
            made[y][x] = int(bit) ^ (mask(y, x) == 0)
        form = _bch(number, 0x537, 10) ^ 0x5412  # Level M is 00, so only the number of the mask stands here.
        for n in range(15):
            for y, x in (marks[n], again[n]):
                made[y][x] = form >> 14 - n & 1
        fault = _fault(made)
        if best is None or fault < best[0]:
            best = fault, made
    return best[1]


def drawing(text, label):
    """The code as an SVG picture with the white border that readers need."""
    rows = grid(text)
    path = "".join(f"M{x + 4} {y + 4}h1v1h-1z" for y, row in enumerate(rows) for x, dark in enumerate(row) if dark)
    return f'<svg class="qr" viewBox="0 0 {len(rows) + 8} {len(rows) + 8}" role="img" aria-label="{label}" shape-rendering="crispEdges"><path d="M0 0h{len(rows) + 8}v{len(rows) + 8}H0z" fill="#fff"/><path d="{path}" fill="#0a1f16"/></svg>'
