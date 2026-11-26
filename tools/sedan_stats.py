"""The unlockable sedan drives with the average of the four taxis' handling.

The sedan runs as Axel's car ($52 = 0, see sedan.py), so on its own it handles exactly like
him. F-Zero keeps each car's handling in small tables in bank $00, read by the car number
$52 (bytes) or by $D1 = $52 * 2 (words), plus two speed curves in bank $02 picked by an
offset per car. Every read whose four values differ goes through a routine here that hands
back the table's value as before, or the average of the four (rounded half up) when the
sedan is the chosen car (sedan.SEDAN). Tables whose four values are the same are left alone.

  table   values (car 0-3: Falcon/Axel, Goose/Gena, Fox/B.D. Joe, Stingray/Gus)
  $FA91   top speed (word)                       read at $9209 (with $FAD5)
  $FAD5   top speed lost per 1/8 of power below 1/4 ($0200)
  $FAB1-$FAC1   power lost per kind of hit (5)   $87F2 $8814 $881E $8828 $8832
  $FAC5   power regained per frame in the pit (word)   $B652
  $FAA9 $FAAD   steering ($19, $1B)               $91CD
  $FA89 $FA8D   cornering ($17, slow / fast)      $92C7
  $FA85   slide ($18)                            $9303
  $FAED   ($0D20, set at $9905)                  $9905
  $FAE5 $FADD   the push in a bump: given / taken (words)   $BE03 $BE19
  curves: acceleration by speed ($02:CA37 + $FA79[car], 19 steps) and a second speed curve
  ($02:C9AB + $FA7D[car]); the race start ($B28A) puts the offsets in $0D71 and $EF.

The curves can't be given a fifth row in place (the bytes after them are other tables), so
their two readers for the player and the one for every machine now read copies in bank $13
(the same bytes, then the sedan's averaged row after the four), and the sedan's offsets
point there. $FA25 took the player's curve offset from $FA79 by $52; it now reads $0D71,
which the race start set from the same table (or to the sedan's row).

The car select shows the sedan's panel with the averages (write_panel, below).
"""
import numpy as np
from sound_test import assemble, lorom, _hook
import sedan

CODE_BANK, CODE_ADDR = 0x13, 0xE100
ACC_COPY, SPD_COPY = 0xE600, 0xE700          # bank $13: the curve copies
ACC_SRC, SPD_SRC = (0x02, 0xCA37), (0x02, 0xC9AB)
ACC_ROWS, SPD_ROWS = [19, 38, 57, 76], [0, 19, 38, 57]   # $FA79 / $FA7D by car
ACC_SEDAN, SPD_SEDAN = 95, 76                # the averaged rows' offsets in the copies
STEPS = 19

BYTE_TABLES = [0xFAB1, 0xFAB5, 0xFAB9, 0xFABD, 0xFAC1, 0xFAA9, 0xFAAD, 0xFA89, 0xFA8D,
               0xFA85, 0xFAED]
WORD_TABLES = [0xFA91, 0xFAD5, 0xFAC5, 0xFAE5, 0xFADD]

# "LDY $52; LDA table,y" (8-bit A) -> JSL; NOP
SIMPLE = {0x87F2: 0xFAB1, 0x8814: 0xFAB5, 0x881E: 0xFAB9, 0x8828: 0xFABD, 0x8832: 0xFAC1,
          0x9303: 0xFA85, 0x9905: 0xFAED}


def _half_up(x):
    return int(x + 0.5)


def table(rom, addr, word=False):
    i = lorom(0x00, addr)
    if word:
        return [rom[i + 2 * k] | rom[i + 2 * k + 1] << 8 for k in range(4)]
    return list(rom[i:i + 4])


def averages(rom):
    """-> {table: (four values, average)} and the averaged curves."""
    out = {}
    for t in BYTE_TABLES:
        v = table(rom, t)
        out[t] = (v, _half_up(sum(v) / 4))
    for t in WORD_TABLES:
        v = table(rom, t, word=True)
        out[t] = (v, _half_up(sum(v) / 4))
    curves = {}
    for name, (bank, addr), rows in (("acc", ACC_SRC, ACC_ROWS), ("spd", SPD_SRC, SPD_ROWS)):
        i = lorom(bank, addr)
        r = [list(rom[i + o:i + o + STEPS]) for o in rows]
        curves[name] = (r, [_half_up(sum(c) / 4) for c in zip(*r)])
    return out, curves


def program(avg):
    a = []
    A = lambda t: avg[t][1]

    def pick(name, orig, mine):
        """A routine that runs `orig` (the game's own) or, for the sedan, `mine`. A, the flags
        and the register widths come through the test unchanged. In the Master ending's
        flyover (sedan.FLY set, $58 = 1) the sedan drives with the game's own values: the
        flyover replays a recorded run that only works with them (like the attract demo)."""
        return [f"{name}:", ("PHA",), ("PHP",), ("SEP", "imm", 0x20),
                ("LDA", "long", sedan.SEDAN), ("CMP", "imm", sedan.SEDAN_VALUE),
                ("BNE", f"{name}_o"),
                ("LDA", "long", sedan.FLY), ("CMP", "imm", sedan.FLY_VALUE), ("BNE", f"{name}_s"),
                ("LDA", "long", 0x000058), ("CMP", "imm", 0x01), ("BNE", f"{name}_s"),
                f"{name}_o:", ("PLP",), ("PLA",)] + orig + [("RTL",),
                f"{name}_s:", ("PLP",), ("PLA",)] + mine + [("RTL",)]

    LDY52 = ("db", bytes.fromhex("a452"))
    for site, t in SIMPLE.items():
        a += pick(f"s{site:04X}", [LDY52, ("LDA", "absy", t)], [LDY52, ("LDA", "imm", A(t))])
    # steering: LDY $52; LDA $FAA9,y; STA $19; LDA $FAAD,y; STA $1B
    a += pick("steer", [LDY52, ("LDA", "absy", 0xFAA9), ("STA", "dp", 0x19),
                        ("LDA", "absy", 0xFAAD), ("STA", "dp", 0x1B)],
              [LDY52, ("LDA", "imm", A(0xFAA9)), ("STA", "dp", 0x19),
               ("LDA", "imm", A(0xFAAD)), ("STA", "dp", 0x1B)])
    # cornering (A = $1D): LDY $52; CMP $FA81,y; BCS fast; LDA $FA89,y; BRA; fast: LDA $FA8D,y
    a += pick("corner", [("db", bytes.fromhex("a452d981fab005b989fa8003b98dfa"))],
              [("db", bytes.fromhex("a452d981fab003")), ("LDA", "imm", A(0xFA89)), ("RTL",),
               ("LDA", "imm", A(0xFA8D))])
    # top speed (A 16-bit, X 8-bit; X is 0, the player): the game's $9209-$9231, less its BRA

    def top(fast, slow, n):
        return [("db", bytes.fromhex("a4d1a5c9c90002b002")), ("BRA", f"tl{n}"), *fast, ("RTL",),
                f"tl{n}:", ("db", bytes.fromhex("a9000238e5c94a4a4aaa8e0242")), *slow,
                ("db", bytes.fromhex("8e0342ea38")), *fast, ("db", bytes.fromhex("ed1642")),
                ("RTL",)]
    # (BCC low is spelled "BCS +2; BRA low" so the fast path's length doesn't matter)
    orig = top([("LDA", "absy", 0xFA91)], [("db", bytes.fromhex("bed5fa"))], 0)
    a += pick("topspeed", orig, top([("LDA", "imm16", A(0xFA91))],
                                    [("LDX", "imm", A(0xFAD5))], 1))
    # pit recharge (A 16-bit, carry clear): LDY $D1; ADC $FAC5,y
    a += pick("pit", [("db", bytes.fromhex("a4d179c5fa"))],
              [("db", bytes.fromhex("a4d1")), ("ADC", "imm16", A(0xFAC5))])
    # the push in a bump (A 8-bit): given to the other car (Y) and taken by the player
    a += pick("bumpgive", [("db", bytes.fromhex("a6d1bde6fa99210cbde5fa99200c"))],
              [("db", bytes.fromhex("a6d1")), ("LDA", "imm", A(0xFAE5) >> 8),
               ("STA", "absy", 0x0C21), ("LDA", "imm", A(0xFAE5) & 0xFF), ("STA", "absy", 0x0C20)])
    a += pick("bumptake", [("db", bytes.fromhex("bddefa8d210cbdddfa8d200c"))],
              [("LDA", "imm", A(0xFADD) >> 8), ("STA", "abs", 0x0C21),
               ("LDA", "imm", A(0xFADD) & 0xFF), ("STA", "abs", 0x0C20)])
    # the race start's curve offsets (X = the car)
    a += pick("curves", [("db", bytes.fromhex("bd79fa8d710dbd7dfa85ef"))],
              [("LDA", "imm", ACC_SEDAN), ("STA", "abs", 0x0D71),
               ("LDA", "imm", SPD_SEDAN), ("STA", "dp", 0xEF)])
    return assemble(a, CODE_ADDR, CODE_BANK)


# (site, the game's bytes, label, bytes after the JSL)
def sites():
    s = [(a, bytes.fromhex("a452b9") + t.to_bytes(2, "little"), f"s{a:04X}", b"\xEA")
         for a, t in SIMPLE.items()]
    s += [(0x91CD, bytes.fromhex("a452b9a9fa8519b9adfa851b"), "steer", b"\xEA" * 8),
          (0x92C7, bytes.fromhex("a452d981fab005b989fa8003b98dfa"), "corner",
           bytes([0x80, 0x92D6 - 0x92CD]) + b"\xEA" * 9),
          (0x9209, bytes.fromhex("a4d1a5c9c900029005b991fa801da9000238e5c94a4a4aaa8e0242"
                                 "bed5fa8e0342ea38b991faed1642"), "topspeed",
           bytes([0x80, 0x9232 - 0x920F]) + b"\xEA" * 35),
          (0xB652, bytes.fromhex("a4d179c5fa"), "pit", b"\xEA"),
          (0xBE03, bytes.fromhex("a6d1bde6fa99210cbde5fa99200c"), "bumpgive",
           bytes([0x80, 0xBE11 - 0xBE09]) + b"\xEA" * 8),
          (0xBE19, bytes.fromhex("bddefa8d210cbdddfa8d200c"), "bumptake",
           bytes([0x80, 0xBE25 - 0xBE1F]) + b"\xEA" * 6),
          (0xB28F, bytes.fromhex("bd79fa8d710dbd7dfa85ef"), "curves",
           bytes([0x80, 0xB29A - 0xB295]) + b"\xEA" * 5)]
    return s


# ------------------------------------------------------------------ the car select's panel
# The panels' BG tiles are 3bpp in ROM from TILES3 (tile $40 first), expanded to 4bpp with
# plane 3 clear. The sedan's panel (Axel's, under SEDAN) gets the averages: the stats text
# (power and weight end in 5, so the tiles the four cars share for "0ps" and "0kg" get a
# sedan copy too) and the acceleration graph, each car's curve averaged column by column.
# Its new tiles go in tile numbers only Gus's panel uses: the sedan's panel takes Gus's
# screen, so the two are never on screen together; sedan.py's panel swap uploads these
# tiles with the sedan's panel and Gus's own back with his (STAT_RUNS, STAT_TILES).
TILES3 = 0x76E00
POWER, SPEED, WEIGHT = (9, 22, 4, 1), (11, 22, 2, 2), (13, 22, 4, 1)   # row, col, tiles, x0
GRAPH_ROWS, GRAPH_COLS = range(16, 23), range(14, 29)
AXIS_W, AXIS_H = 8, 48          # in the graph area: the y axis is x < 8, the x axis y >= 48
CURVE_INK = 7
SMOOTH = 4                      # the averaged curve's smoothing: a window of 2 * SMOOTH + 1 px
BLANK = 0x00FF
SCREEN_OF = {"axel": 0, "joe": 1, "gena": 2, "gus": 3}
NUMBERS = {"axel": ("3200", "457", "1260"), "joe": ("2950", "438", "1020"),
           "gena": ("3670", "462", "1620"), "gus": ("3800", "478", "1960")}


def tile3(rom, n):
    s = TILES3 + (n - 0x40) * 24
    d = rom[s:s + 24]
    t = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            b = 7 - x
            t[y, x] = ((d[2 * y] >> b) & 1) | (((d[2 * y + 1] >> b) & 1) << 1) | (((d[16 + y] >> b) & 1) << 2)
    return t


def enc4(t):
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            v, b = int(t[y, x]), 7 - x
            for p in range(4):
                if v >> p & 1:
                    out[(p >> 1) * 16 + 2 * y + (p & 1)] |= 1 << b
    return bytes(out)


def _words(rom, screen):
    m = sedan.decode_map(rom, 0x7B8B0)
    return m[screen * 1024:(screen + 1) * 1024]


def _area(rom, words, rows, cols):
    out = []
    for r in rows:
        row = []
        for c in cols:
            w = words[r * 32 + c]
            t = tile3(rom, w & 0x3FF)
            if w & 0x4000:
                t = t[:, ::-1]
            if w & 0x8000:
                t = t[::-1, :]
            row.append(t)
        out.append(np.hstack(row))
    return np.vstack(out)


def _number(rom, words, spec):
    r, c, n, x0 = spec
    return _area(rom, words, [r], range(c, c + n))


def glyphs(rom):
    g = {}
    for car, nums in NUMBERS.items():
        w = _words(rom, SCREEN_OF[car])
        for text, spec in zip(nums, (POWER, SPEED, WEIGHT)):
            im = _number(rom, w, spec)
            for k, ch in enumerate(text):
                cell = im[:, spec[3] + 5 * k:spec[3] + 5 * k + 4]
                if ch in g:
                    assert (g[ch] == cell).all(), (car, text, ch)
                g[ch] = cell
    return g


def curve_heights(rom, screen):
    """-> {x: the curve's mean y} in the graph area (x >= AXIS_W)."""
    im = _area(rom, _words(rom, screen), GRAPH_ROWS, GRAPH_COLS)
    out = {}
    for x in range(AXIS_W, im.shape[1]):
        ys = [y for y in range(AXIS_H) if im[y, x] == CURVE_INK]
        if ys:
            out[x] = sum(ys) / len(ys)
    return out


def panel_text():
    """The four panels' numbers averaged, as the sedan's shows them: (power, speed, weight)."""
    return tuple(str(_half_up(sum(int(NUMBERS[car][k]) for car in NUMBERS) / 4)) for k in range(3))


def write_panel(rom):
    """The sedan's panel: its map (sedan.PANELS' fifth screen) and the tiles for its slots."""
    p = lorom(sedan.PANELS >> 16, sedan.PANELS & 0xFFFF) + 4 * 0x800
    words = [rom[p + 2 * i] | rom[p + 2 * i + 1] << 8 for i in range(1024)]
    new, _ = sedan_panel(rom, words, *panel_text())
    slots = [first + k for first, n in sedan.STAT_RUNS for k in range(n)]
    assert len(new) <= len(slots), f"{len(new)} new tiles, {len(slots)} slots"
    gus = {w & 0x3FF for w in _words(rom, SCREEN_OF["gus"])}
    others = {w & 0x3FF for s in range(3) for w in _words(rom, s)}
    assert set(slots) <= gus - others, "the slots are tiles only Gus's panel uses"
    mine = {}
    for (r, c, t, attr), n in zip(new, slots):
        words[r * 32 + c] = attr | n
        mine[n] = enc4(t)
    rom[p:p + 0x800] = b"".join(w.to_bytes(2, "little") for w in words)
    for addr, tiles in ((sedan.STAT_TILES, lambda n: mine.get(n, bytes(32))),
                        (sedan.STAT_GUS, lambda n: enc4(tile3(rom, n)))):
        d = lorom(addr >> 16, addr & 0xFFFF)
        data = b"".join(tiles(n) for n in slots)
        assert set(rom[d:d + len(data)]) == {0xFF}
        rom[d:d + len(data)] = data
    return len(new), len(slots)


def sedan_panel(rom, words, power, speed, weight):
    """words: the sedan's panel (1024 words, changed in place) -> {tile number: 4bpp bytes}
    for the new tiles, numbered from 0 in the order they're needed."""
    g = glyphs(rom)
    new = []                    # (row, col, 8x8 tile)
    for text, spec in ((power, POWER), (speed, SPEED), (weight, WEIGHT)):
        r, c, n, x0 = spec
        im = _number(rom, words, spec).copy()
        bg = im[0, 0]
        for k, ch in enumerate(text):
            im[:, x0 + 5 * k:x0 + 5 * k + 4] = g[ch]
        for k in range(n):
            t = im[:, 8 * k:8 * k + 8]
            w = words[r * 32 + c + k]
            if not (t == tile3(rom, w & 0x3FF)).all():
                new.append((r, c + k, t, w & 0xFC00))
    # the graph: each car's curve, averaged
    hs = [curve_heights(rom, s) for s in range(4)]
    xs = sorted(set.intersection(*(set(h) for h in hs)))
    mean = [sum(h[x] for h in hs) / 4 for x in xs]
    avg = {}                    # smoothed (averaging four staircases leaves uneven steps)
    for i, x in enumerate(xs):
        k = min(SMOOTH, i // 3)     # less where it's steep, near the start
        win = mean[max(0, i - k):i + k + 1]
        avg[x] = round(sum(win) / len(win))
    im = _area(rom, words, GRAPH_ROWS, GRAPH_COLS).copy()
    curve = (im == CURVE_INK)
    curve[:, :AXIS_W] = False
    curve[AXIS_H:, :] = False
    im[curve] = im[0, -1]                   # the background
    prev = AXIS_H                           # the curve starts on the x axis
    for x in xs:
        y = avg[x]
        lo, hi = y, max(y, prev - 1)
        im[lo:hi + 1, x] = CURVE_INK
        prev = y
    attr = words[17 * 32 + 15 + 6] & 0xFC00        # Axel's curve tiles' attributes
    for i, r in enumerate(GRAPH_ROWS):
        for j, c in enumerate(GRAPH_COLS):
            if j == 0 or r == GRAPH_ROWS[-1]:
                continue                            # the axes' tiles stay
            t = im[8 * i:8 * i + 8, 8 * j:8 * j + 8]
            old = words[r * 32 + c]
            if (t == tile3(rom, old & 0x3FF)).all():
                continue
            if (t == t[0, 0]).all() and (tile3(rom, BLANK & 0x3FF) == t[0, 0]).all():
                words[r * 32 + c] = BLANK
                continue
            new.append((r, c, t, attr))
    return new, im


CURVE_READS = [(0x94D3, ACC_SRC, ACC_COPY), (0xFA35, ACC_SRC, ACC_COPY), (0xB8A0, SPD_SRC, SPD_COPY)]
PLAYER_ACC = (0x00, 0xFA2F, bytes.fromhex("7d79fa"))      # ADC $FA79,x (X = $52)


def apply(rom, log=print):
    avg, curves = averages(rom)
    code, labels = program(avg)
    base = lorom(CODE_BANK, CODE_ADDR)
    assert base + len(code) <= lorom(CODE_BANK, ACC_COPY)
    for at, n in ((base, len(code)), (lorom(CODE_BANK, ACC_COPY), 0x200)):
        assert all(b == 0xFF for b in rom[at:at + n]), "bank $13 isn't free there"
    rom[base:base + len(code)] = code
    for site, old, label, tail in sites():
        new = bytes([0x22]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little") + tail
        assert len(new) == len(old), (hex(site), len(new), len(old))
        _hook(rom, (0x00, site, old), new)
    # the curve copies: the game's rows, then the sedan's
    for (bank, addr), copy, n, (_, row) in ((ACC_SRC, ACC_COPY, ACC_SEDAN, curves["acc"]),
                                            (SPD_SRC, SPD_COPY, SPD_SEDAN, curves["spd"])):
        i, j = lorom(bank, addr), lorom(CODE_BANK, copy)
        rom[j:j + n] = rom[i:i + n]
        rom[j + n:j + n + STEPS] = bytes(row)
    for site, (bank, addr), copy in CURVE_READS:
        _hook(rom, (0x00, site, bytes([0xBF]) + (bank << 16 | addr).to_bytes(3, "little")),
              bytes([0xBF]) + (CODE_BANK << 16 | copy).to_bytes(3, "little"))
    _hook(rom, PLAYER_ACC, bytes.fromhex("6d710d"))           # ADC $0D71
    n, room = write_panel(rom)
    log(f"sedan_stats: the sedan's panel shows {' / '.join(panel_text())} and the averaged "
        f"curve ({n} of {room} tiles)")
    log(f"sedan_stats: the sedan's handling is the four taxis' average; {len(code)} bytes at "
        f"${CODE_BANK:02X}:{CODE_ADDR:04X}")


def report(rom):
    avg, curves = averages(rom)
    for t, (v, m) in avg.items():
        print(f"${t:04X} {v} -> {m}")
    for k, (rows, row) in curves.items():
        print(k, row)


if __name__ == "__main__":
    import build
    report(bytearray(build.load_original()))
