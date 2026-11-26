"""The car-select screen's headers: each car's name -> its taxi driver's (AXEL, BD JOE, GENA, GUS),
and their colours.

Each header is two rows of BG2 tiles (8x16 letters: A-P are tiles $00-$0F, Q-Z $20-$29, the
lower halves $10 more; $FF is blank), written from the car's own stream in bank $0F. In the
stream, $A0 + n - 1 starts a literal run of n tiles and $20 skips one tile. Every top row is
two literal runs (the two words) with a one-tile skip between; the bottom rows of the Blue
Falcon, Golden Fox and Wild Goose are one literal run one tile wider on each side, with blanks
there, and the Fire Stingray's is two runs again. A new name is padded with blanks to the old
name's width, the skip moved onto one of its blanks, so every stream keeps its length and
every byte after the name is untouched.

The font has no full stop, so B.D. Joe reads BD JOE. Names are centred in the box (x 105-238
on screen; the box's centre lies between tiles, so the 4- and 6-letter names sit half a tile
left of it).

Colours: BG palette 0 entries 3-5, set per car from a table at ROM $18901 (three colours a car,
light to dark, by car index: the Blue Falcon's blues, the Wild Goose's green, the Golden Fox's
yellows, the Fire Stingray's pink); the box around the stats shares them. Shuffled at the
user's request: AXEL green, BD JOE blue, GUS yellow (the old ones), GENA a new red.
"""

COLOURS = 0x18901
BLUE, GREEN = bytes.fromhex("eb7f807e2075"), bytes.fromhex("ef4b491b4002")
YELLOW, PINK = bytes.fromhex("ff533f031302"), bytes.fromhex("5d76d8601800")
OLD_COLOURS = BLUE + GREEN + YELLOW + PINK


def rgb15(r, g, b):
    v = r >> 3 | (g >> 3) << 5 | (b >> 3) << 10
    return bytes([v & 0xFF, v >> 8])


RED = rgb15(248, 152, 152) + rgb15(232, 40, 40) + rgb15(152, 0, 0)
NEW_COLOURS = GREEN + RED + BLUE + YELLOW       # AXEL, GENA, BD JOE, GUS (car index order)

LETTERS = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOP")}
LETTERS.update({c: 0x20 + i for i, c in enumerate("QRSTUVWXYZ")})
BLANK = 0xFF
SKIP = 0x20

# per car: the top row's first run header, the old name, the new name and its first tile
# (0 = the old name's first column), the bottom row's run header, and whether the bottom is
# one run with a blank either side ("wide") or two runs like the top ("split")
HEADERS = [
    dict(car="Blue Falcon", top=0x7B8B7, old="BLUE FALCON", new="AXEL", at=3,
         bottom=0x7B8C9, kind="wide"),
    dict(car="Golden Fox", top=0x7BAA9, old="GOLDEN FOX", new="BD JOE", at=2,
         bottom=0x7BABA, kind="wide"),
    dict(car="Wild Goose", top=0x7BCAE, old="WILD GOOSE", new="GENA", at=3,
         bottom=0x7BCBF, kind="wide"),
    dict(car="Fire Stingray", top=0x7BEAE, old="FIRE STINGRAY", new="GUS", at=5,
         bottom=0x7BEC2, kind="split"),
]


def tiles(text, half):
    return [BLANK if c == " " else LETTERS[c] + 0x10 * half for c in text]


def run(t):
    assert 1 <= len(t) <= 32
    return [0xA0 + len(t) - 1] + t


def two_runs(text, half, gap):
    """text with a skip at index gap, as two literal runs"""
    assert text[gap] == " " and 0 < gap < len(text) - 1
    return run(tiles(text[:gap], half)) + [SKIP] + run(tiles(text[gap + 1:], half))


def old_runs(text, half):
    return two_runs(text, half, text.index(" "))


def header(h):
    old, new = h["old"], h["new"]
    assert h["at"] + len(new) <= len(old)
    padded = (" " * h["at"] + new).ljust(len(old))
    # the skip goes on the first blank that leaves a tile on both sides of it
    gap = next(i for i in range(1, len(padded) - 1) if padded[i] == " ")
    edits = [(h["top"], old_runs(old, 0), two_runs(padded, 0, gap))]
    if h["kind"] == "wide":
        edits.append((h["bottom"], run(tiles(f" {old} ", 1)), run(tiles(f" {padded} ", 1))))
    else:
        edits.append((h["bottom"], old_runs(old, 1), two_runs(padded, 1, gap)))
    return edits


def apply(rom, log=print):
    assert bytes(rom[COLOURS:COLOURS + 24]) == OLD_COLOURS, "unexpected header colours"
    for h in HEADERS:
        for at, old, new in header(h):
            assert list(rom[at:at + len(old)]) == old, f"unexpected header stream for {h['car']}"
            assert len(new) == len(old)
            rom[at:at + len(new)] = bytes(new)
    rom[COLOURS:COLOURS + 24] = NEW_COLOURS
    log("name: car-select headers read " + ", ".join(h["new"] for h in HEADERS)
        + " (green, blue, red, yellow)")
