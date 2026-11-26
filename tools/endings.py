"""The endings and the records, for the taxis and the sedan.

* The Master ending's text (a script at $03:9DF1, read with LDA $03:9DF1,X at $9D74, $9DC8,
  $9DD0 and $9DE0: F1 x y sets the place, F0 is a space, F2 n waits, F3 clears, F5 fades,
  F4 ends) says CRAZY TAXI and is signed by the driver: one copy per car (SCRIPTS, a page
  each), and the four reads JSL to `mtext`, which reads the copy for $0F51 (the car the
  ending saved; the sedan when its flag is set) and sets N and Z as the LDA did.
* The Expert ending's staff credits ($02:C74F: x, characters, 0, the wait before the next
  line; a 0 for x ends it) keep the staff and get new closing lines (CREDITS_TAIL); the list
  moves here, as it's longer (the three LDA $02:C74F,X at $03:9C37-$9C4F).
* The Expert credits are text sprites on black, allocated round the OAM buffer from $4B
  ($03:9C87). The allocator now stops at entry 125 (`alloc`, at $03:9C9B), and the NMI draws
  the driven car, from above (flyover.py's pictures, whole: 16 x 24), in entries 126-127
  (two 16x16 sprites, written straight to OAM after the game's OAM upload) on the left of the
  screen, and uploads its tiles (sprite tiles 256-257, 272-273, 288-289, 304-305; the
  credits' font is 320 on). Palette 4 + car, as the race left it.
* The records: a record's first byte is full (bit 7 set, bit 6 practice, bits 4-5 the car,
  0-3 minutes), so a sedan record (the car bits say Axel's) sets bit 7 of the seconds byte,
  which is BCD (0-59) and never has it. The two writes ($02:C452, $C471) set it; the four reads
  of that byte mask it ($00:AB5C and $00:CFA0, the race's record times; $02:C3B8, the
  comparison that places a new time; $03:8E9D, the records screen). The records screen
  uploads each taxi's lives icon (their banks' $EAA0/$EAE0) to sprite tiles 256 + 2 x car
  through the DMA queue at $0420 ($00:CF43, a car a call); after Gus's, `qicon` queues the
  sedan's too (tiles 264-265 / 280-281), and the icon routine ($03:8EF2, the tile and
  attributes from $00:8736) takes it for a sedan record. Its palette is Axel's (4): the sedan
  is drawn in his palette's reds (SEDAN_ICON).
"""
import numpy as np

import flyover
import taxi_gfx as g
import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv

CODE_BANK, CODE_ADDR = 0x1F, 0xD000
SCRIPTS = 0x1FF000              # a page each: car 0-3 ($0F51), the sedan, the bike, Bie-Bar
SEDAN, SEDAN_VALUE = st.SEDAN_FLAG, 0xA7
TEMP = 0x7EFFDE

# ------------------------------------------------------------------ text

PUNCT = {".": 0x64, "?": 0x65, "'": 0x6A, '"': 0x6B, "!!": 0x6C, "-": 0x6D}


def enc(text, space):
    out, i = bytearray(), 0
    while i < len(text):
        if text.startswith("!!", i):
            out.append(0x6C); i += 2; continue
        ch = text[i]
        if ch == " ":
            out.append(space)
        elif "A" <= ch <= "Z":
            out.append(0x4A + ord(ch) - 65)
        elif "0" <= ch <= "9":
            out.append(0x40 + ord(ch) - 48)
        else:
            out.append(PUNCT[ch])
        i += 1
    return bytes(out)


DRIVERS = {0: "AXEL", 1: "GENA", 2: "B.D. JOE", 3: "GUS", 4: "ALL FOUR DRIVERS",   # by $0F51; 4 the
           5: "AXEL ON HIS BIKE", 6: "GENA IN THE BIE-BAR",                     # sedan, 5 the bike,
           7: "THE DINITIAL DRIVER"}                                            # 6 Bie-Bar, 7 Dinitial
BIKE, BIKE_VALUE = st.BIKE_FLAG, st.BIKE_VALUE
BIEBAR, BIEBAR_VALUE = st.BIEBAR_FLAG, st.BIEBAR_VALUE
DINITIAL, DINITIAL_VALUE = st.DINITIAL_FLAG, st.DINITIAL_VALUE


def master_script(k):
    def line(x, y, text):
        return bytes([0xF1, x, y]) + enc(text, 0xF0)
    # (A character takes a step of 8 frames; the flyover ends when the car's run does, about
    # 2230 frames: with the game's pauses the longest, the sedan's, ends its last line about
    # half a second into the final pause.)
    lines = ["THE RACE IS OVER...", "YOU'RE A CRAZY TAXI MASTER!!", "SEE YOU ON THE NEXT FARE.",
             "FROM " + DRIVERS[k], "AND THE CRAZY TAXI CREW."]
    wait = 0x18
    s = bytes([0x00])                                   # (the script's first byte, as the game's)
    for t in lines[:3]:
        s += line(0x10, 0x20, t) + bytes([0xF2, wait, 0xF3])
    s += line(0x10, 0x20, lines[3]) + line(0x10, 0x30, lines[4])
    s += bytes([0xF2, 0x48, 0xF5, 0xF4])
    assert len(s) <= 0x100
    return s




CREDITS = 0x02C74F
CREDITS_KEEP = 0xC845 - 0xC74F  # the staff, to NAOKI MORI
CREDITS_TAIL = [("CONGRATULATIONS!!", 24), ("NOW TRY 'MASTER'", 16),
                ("FOR YOUR CRAZY LICENSE.", 32), ("SEE YOU AGAIN.", 96)]
CREDIT_READS = [(0x03, 0x9C37), (0x03, 0x9C41), (0x03, 0x9C4E)]   # LDA $02:C74F,X


def credits(rom):
    o = lorom(0x02, 0xC74F)
    out = bytes(rom[o:o + CREDITS_KEEP])
    for text, wait in CREDITS_TAIL:
        t = enc(text, 0xFF)
        out += bytes([(256 - 8 * len(t)) // 2]) + t + bytes([0x00, wait])
    return out + bytes([0x00])


# ------------------------------------------------------------------ pictures

def credit_tiles(car):
    """The car from above, 16 x 24, as two 16x16 sprites: tiles (0, 1), (16, 17), (32, 33),
    (48, 49): four DMA rows of 64 bytes (the last empty)."""
    q = np.zeros((32, 16), np.uint8)
    q[:24] = flyover.sprite(car)
    rows = g.tiles_of(q)
    return b"".join(g.enc4(t) for row in rows for t in row)


def sedan_icon():
    """The sedan's records icon (as its lives icon) in Axel's palette: the sedan's own
    colours (its paint red) matched to his."""
    import sedan
    sedan.register()
    old = g.CAR
    g.use_car("sedan")
    out = np.zeros((16, 16, 4))
    out[3:] = g.shrink(g.no_driver(g.REAR), 16, 13, g.bbox(g.frames()[g.REAR]))
    idx = sedan.quantize(g.symmetric(out))
    pal = sedan.hue_palette(sedan.BASE_HUE)
    rgba = np.zeros((16, 16, 4))
    for i in range(1, 16):
        if pal[i]:
            rgba[idx == i, :3] = pal[i]
            rgba[idx == i, 3] = 1.0
    g.use_car(0)
    q = g.quantize(rgba)
    g.use_car(old)
    return q


def bike_icon():
    """The bike's records icon (its lives icon) in Axel's palette: its colours matched to his."""
    import bike
    bike.register()
    old = g.CAR
    g.use_car("bike")
    out = np.zeros((16, 16, 4))
    out[3:] = g.shrink(g.no_driver(g.REAR), 16, 13, g.bbox(g.frames()[g.REAR]))
    idx = g.quantize(g.symmetric(out))
    pal = g.snes_pal()
    rgba = np.zeros((16, 16, 4))
    for i in range(1, 16):
        if pal[i]:
            rgba[idx == i, :3] = pal[i]
            rgba[idx == i, 3] = 1.0
    g.use_car(0)
    q = g.quantize(rgba)
    g.use_car(old)
    return q


def dinitial_icon():
    """Dinitial's records icon (its lives icon) in Axel's palette: its colours matched to his."""
    import dinitial
    dinitial.register()
    old = g.CAR
    g.use_car("dinitial")
    out = np.zeros((16, 16, 4))
    out[3:] = g.shrink(g.no_driver(g.REAR), 16, 13, g.bbox(g.frames()[g.REAR]))
    idx = g.quantize(g.symmetric(out))
    pal = g.snes_pal()
    rgba = np.zeros((16, 16, 4))
    for i in range(1, 16):
        if pal[i]:
            rgba[idx == i, :3] = pal[i]
            rgba[idx == i, 3] = 1.0
    g.use_car(0)
    q = g.quantize(rgba)
    g.use_car(old)
    return q


def biebar_icon():
    """Bie-Bar's records icon (its lives icon) in its own colours (biebar_palette): the taxis'
    palettes are all yellow, with no pink to match, so it has sprite palette 3 of its own."""
    import biebar
    biebar.register()
    old = g.CAR
    g.use_car("biebar")
    out = np.zeros((16, 16, 4))
    out[3:] = g.shrink(g.no_driver(g.REAR), 16, 13, g.bbox(g.frames()[g.REAR]))
    q = g.quantize(g.symmetric(out))
    g.use_car(old)
    return q


def biebar_palette():
    """Its 15 colours (entry 7, the tail lights, the game's red) as words."""
    import biebar
    pal = biebar.palette()
    return [g.rgb15(pal[i] if pal[i] else (200, 0, 0)) for i in range(1, 16)]


def icon_tiles(img):
    rows = g.tiles_of(img)
    return b"".join(g.enc4(t) for t in rows[0]), b"".join(g.enc4(t) for t in rows[1])


# ------------------------------------------------------------------ the code

HOOK_TEXT = [(0x03, a, bytes.fromhex("bff19d03")) for a in (0x9D74, 0x9DC8, 0x9DD0, 0x9DE0)]
HOOK_ALLOC = (0x03, 0x9C9B, bytes.fromhex("c22198690400 29ff01 854b e220".replace(" ", "")))
HOOK_WSEC = [(0x02, 0xC452, bytes.fromhex("9f01487f")), (0x02, 0xC471, bytes.fromhex("9f01487f"))]
HOOK_RSEC = [(0x00, 0xAB5C, bytes.fromhex("bf01487f")), (0x00, 0xCFA0, bytes.fromhex("bf01487f")),
             (0x03, 0x8E9D, bytes.fromhex("bf01487f"))]
HOOK_CSEC = (0x02, 0xC3B8, bytes.fromhex("df01487f"))
HOOK_ICON = (0x03, 0x8EF2, bytes.fromhex("bd3687990202"))
HOOK_QUEUE = (0x00, 0xCF7F, bytes.fromhex("a902859f"))
ICON_TILE = 8                   # the sedan's records icon: sprite tile 256 + 8
ICON_WORD = 0x3900 | ICON_TILE  # tile, attributes (palette 4, the second name table)
BIKE_ICON_TILE = 12             # the bike's: 256 + 12
BIKE_ICON_WORD = 0x3900 | BIKE_ICON_TILE
BIEBAR_ICON_TILE = 14           # Bie-Bar's: 256 + 14, in sprite palette 3 (the records screen
BIEBAR_ICON_WORD = 0x3700 | BIEBAR_ICON_TILE    # leaves 2-3 and 5-7 free), its own colours
ICON_PAL3 = 0x7E0500 + 2 * (128 + 16 * 3)       # (the palette buffer's sprite palette 3)
DINITIAL_ICON_TILE = 10         # Dinitial's: 256 + 10 (Axel's palette)
DINITIAL_ICON_WORD = 0x3900 | DINITIAL_ICON_TILE
# The four extra icons' rows are one strip each: tiles 8-15 (the sedan, Dinitial, the bike,
# Bie-Bar) and 24-31 under them, two upload-queue entries.
HOOK_RCAR = (0x02, 0xC49F, bytes.fromhex("a5520a0a0a0a0980"))   # a record's first byte: $52 << 4 | $80
CAR_X, CAR_Y = 16, 96           # the credits' car
OAM_SLOT = 126


def program(rom, next_nmi):
    a = []
    # mtext (8-bit A and X; X the script's index): A = that byte of this car's script
    a += ["mtext:", ("PHP",), ("PHX",),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BEQ", "mt4"),
          ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BEQ", "mt5"),
          ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BEQ", "mt6"),
          ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BEQ", "mt7"),
          ("LDA", "long", 0x000F51), ("AND", "imm", 0x03), ("BRA", "mtk"),
          "mt7:", ("LDA", "imm", 0x07), ("BRA", "mtk"),
          "mt6:", ("LDA", "imm", 0x06), ("BRA", "mtk"),
          "mt5:", ("LDA", "imm", 0x05), ("BRA", "mtk"),
          "mt4:", ("LDA", "imm", 0x04),
          "mtk:", ("CLC",), ("ADC", "imm", (SCRIPTS >> 8) & 0xFF), ("XBA",),
          ("PLA",), ("PHA",), ("REP", "imm", 0x30), ("TAX",), ("SEP", "imm", 0x20),
          ("LDA", "longx", SCRIPTS & 0xFF0000), ("SEP", "imm", 0x10), ("PLX",), ("PLP",),
          ("ORA", "imm", 0x00), ("RTL",)]
    # alloc (as at $9C9B): the next text sprite, entries 0-125
    a += ["alloc:", ("REP", "imm", 0x21), ("TYA",), ("ADC", "imm16", 0x0004),
          ("db", bytes([0xC9, 0xF8, 0x01])),                       # CMP #$01F8
          ("BCC", "alok"), ("LDA", "imm16", 0x0000),
          "alok:", ("STA", "dp", 0x4B), ("SEP", "imm", 0x20), ("RTL",)]
    # wsec (8-bit A, any X): the seconds byte, bit 7 for the sedan, the bike and Bie-Bar (whose
    # first byte's car bits say 1 and 2, rcar's; the sedan's 0)
    a += ["wsec:", ("PHA",), ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BEQ", "wsx"),
          ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BEQ", "wsx"),
          ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BEQ", "wsx"),
          ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "wsn"),
          "wsx:", ("PLA",), ("ORA", "imm", 0x80), ("STA", "longx", 0x7F4801), ("RTL",),
          "wsn:", ("PLA",), ("STA", "longx", 0x7F4801), ("RTL",)]
    # rcar (8-bit A, as at $02:C49F): a record's first byte before the rest is ORed in
    a += ["rcar:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "rcp"),
          ("LDA", "imm", 0x90), ("RTL",),
          "rcp:", ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "rcd"),
          ("LDA", "imm", 0xA0), ("RTL",),
          "rcd:", ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "rcn"),
          ("LDA", "imm", 0xB0), ("RTL",),
          "rcn:", ("LDA", "dp", 0x52), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("ORA", "imm", 0x80),
          ("RTL",)]
    a += ["rsec:", ("LDA", "longx", 0x7F4801), ("AND", "imm", 0x7F), ("RTL",)]
    a += ["csec:", ("PHA",), ("LDA", "longx", 0x7F4801), ("AND", "imm", 0x7F), ("STA", "long", TEMP),
          ("PLA",), ("CMP", "long", TEMP), ("RTL",)]
    # icon (16-bit A, 8-bit X = car * 2, Y = the OAM offset; stack: the record's X under Y)
    a += ["icon:", ("PHX",), ("PHP",), ("REP", "imm", 0x30),
          ("db", bytes([0xA3, 0x08])),                              # LDA 8,S: the record
          ("TAX",), ("LDA", "longx", 0x7F4800), ("BMI", "icext"),     # (bit 15: the seconds' 7)
          ("PLP",), ("PLX",), ("LDA", "longx", 0x008736), ("STA", "absy", 0x0202), ("RTL",),
          "icext:", ("AND", "imm16", 0x0030), ("BNE", "icbike"),
          ("PLP",), ("PLX",), ("LDA", "imm16", ICON_WORD), ("STA", "absy", 0x0202), ("RTL",),
          "icbike:", ("CMP", "imm16", 0x0020), ("BEQ", "icpink"),
          ("CMP", "imm16", 0x0030), ("BEQ", "icdini"),
          ("PLP",), ("PLX",), ("LDA", "imm16", BIKE_ICON_WORD), ("STA", "absy", 0x0202), ("RTL",),
          "icdini:", ("PLP",), ("PLX",), ("LDA", "imm16", DINITIAL_ICON_WORD), ("STA", "absy", 0x0202), ("RTL",),
          "icpink:"] + [x for e, w in enumerate(biebar_palette(), 1)
                         for x in (("LDA", "imm16", w), ("STA", "long", ICON_PAL3 + 2 * e))] + [
          ("PLP",), ("PLX",), ("LDA", "imm16", BIEBAR_ICON_WORD), ("STA", "absy", 0x0202), ("RTL",)]
    # qicon (8-bit A): after Gus's icon, the sedan's (as $00:CF43 queues them)
    a += ["qicon:", ("LDA", "long", 0x000424), ("CMP", "imm", 0x0B), ("BEQ", "qsed"),
          ("LDA", "imm", 0x02), ("STA", "dp", 0x9F), ("RTL",),
          "qsed:", ("REP", "imm", 0x20)]
    for k, (vram, src) in enumerate(((0x5000 + 16 * ICON_TILE, "strip_top"),
                                     (0x5100 + 16 * ICON_TILE, "strip_bottom"))):
        e = 0x0430 + 8 * k
        a += [("LDA", "imm16", vram), ("STA", "long", e),
              ("LDA", "imm16", src), ("STA", "long", e + 2),
              ("LDA", "imm16", CODE_BANK), ("STA", "long", e + 4),
              ("LDA", "imm16", 0x0100), ("STA", "long", e + 6)]
    a += [("SEP", "imm", 0x20), ("LDA", "imm", 0x04), ("STA", "dp", 0x9F), ("RTL",)]
    # the NMI (8-bit, DB = 0): the Expert credits' car
    a += ["nmi:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "dp", 0x54), ("CMP", "imm", 0x03), ("BNE", "nout"),
          ("LDA", "dp", 0x55), ("CMP", "imm", 0x06), ("BNE", "nout"),
          ("LDA", "dp", 0x57), ("CMP", "imm", 0x02), ("BNE", "nout"),
          ("LDA", "abs", 0x0F3D), ("BNE", "nout"),
          ("LDA", "dp", 0x56), ("BEQ", "nout"), ("CMP", "imm", 0x03), ("BCS", "nout"),
          ("JMP", "abs", "ncar"),
          "nout:", ("PLP",), ("JML", "long", next_nmi)]
    # which picture: the sedan's (4), or $52's; palette 4 + $52
    a += ["ncar:", ("LDA", "dp", 0x52), ("AND", "imm", 0x03), ("TAY",),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "nkbk"), ("LDY", "imm", 0x04),
          "nkbk:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "nkpk"), ("LDY", "imm", 0x05),
          "nkpk:", ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "nkdn"), ("LDY", "imm", 0x06),
          "nkdn:", ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "nkok"), ("LDY", "imm", 0x07),
          "nkok:", ("TYA",), ("ASL A",), ("ASL A",), ("TAX",),         # 4 rows a car: X = car * 4
          ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4300), ("LDA", "imm", 0x18), ("STA", "abs", 0x4301),
          ("LDA", "imm", CODE_BANK), ("STA", "abs", 0x4304), ("LDY", "imm", 0x00)]
    a += ["nrow:", ("STZ", "abs", 0x2116), ("TYA",), ("CLC",), ("ADC", "imm", 0x50), ("STA", "abs", 0x2117),
          ("LDA", "longx", "ct_lo"), ("STA", "abs", 0x4302), ("LDA", "longx", "ct_hi"), ("STA", "abs", 0x4303),
          ("LDA", "imm", 0x40), ("STA", "abs", 0x4305), ("STZ", "abs", 0x4306),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x420B),
          ("INX",), ("INY",), ("CPY", "imm", 0x04), ("BNE", "nrow")]
    # OAM entries 126 and 127, straight to OAM, then their high bits (16x16, x < 256)
    attr = lambda: [("LDA", "dp", 0x52), ("AND", "imm", 0x03), ("ASL A",), ("ORA", "imm", 0x39),
                    ("STA", "abs", 0x2104)]
    bob = [("LDA", "dp", 0x51), ("LSR A",), ("LSR A",), ("LSR A",), ("LSR A",), ("AND", "imm", 0x01)]
    a += [("LDA", "imm", (2 * OAM_SLOT) & 0xFF), ("STA", "abs", 0x2102), ("STZ", "abs", 0x2103)]
    for dy, tile in ((0, 0x00), (16, 0x20)):
        a += [("LDA", "imm", CAR_X), ("STA", "abs", 0x2104)] + bob + \
             [("CLC",), ("ADC", "imm", CAR_Y + dy), ("STA", "abs", 0x2104),
              ("LDA", "imm", tile), ("STA", "abs", 0x2104)]
        a += [("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", f"natt{dy}"),
              ("LDA", "imm", 0x39), ("STA", "abs", 0x2104), ("BRA", f"nattd{dy}"),
              f"natt{dy}:"] + attr() + [f"nattd{dy}:"]
    a += [("LDA", "imm", 0x0F), ("STA", "abs", 0x2102), ("LDA", "imm", 0x01), ("STA", "abs", 0x2103),
          ("LDA", "abs", 0x041E), ("STA", "abs", 0x2104),
          ("LDA", "abs", 0x041F), ("AND", "imm", 0x0F), ("ORA", "imm", 0xA0), ("STA", "abs", 0x2104),
          ("PLP",), ("JML", "long", next_nmi)]
    # data
    rows = []
    for car in flyover.CARS:
        t = credit_tiles(car)
        rows += [t[64 * r:64 * (r + 1)] for r in range(4)]
    top, bottom = icon_tiles(sedan_icon())
    btop, bbottom = icon_tiles(bike_icon())
    ptop, pbottom = icon_tiles(biebar_icon())
    dtop, dbottom = icon_tiles(dinitial_icon())
    data = [("ct", b"".join(rows)),
            ("strip_top", top + dtop + btop + ptop), ("strip_bottom", bottom + dbottom + bbottom + pbottom),
            ("credits", credits(rom))]
    # ct_lo/ct_hi: each row's address (the rows follow, so assemble twice for the addresses)
    def build(addrs):
        lines = a + ["ct_lo:", ("db", bytes(x & 0xFF for x in addrs)),
                     "ct_hi:", ("db", bytes((x >> 8) & 0xFF for x in addrs))]
        for name, blob in data:
            lines += [name + ":", ("db", blob)]
        return assemble(lines, CODE_ADDR, CODE_BANK)
    code, labels = build([0] * len(rows))
    ct = labels["ct"] & 0xFFFF
    code, labels = build([ct + 64 * r for r in range(len(rows))])
    assert labels["ct"] & 0xFFFF == ct
    return code, labels


def apply(rom, log=print):
    soff = lorom(0x00, sv.NMI_STUB)
    assert bytes(rom[soff:soff + 4]) == bytes([0x20, 0x70, 0x84, 0x22])
    next_nmi = int.from_bytes(rom[soff + 4:soff + 7], "little")
    code, labels = program(rom, next_nmi)
    base = lorom(CODE_BANK, CODE_ADDR)
    assert CODE_ADDR + len(code) <= SCRIPTS & 0xFFFF, "the code runs into the scripts"
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $1F isn't free there"
    rom[base:base + len(code)] = code
    for k in range(len(DRIVERS)):
        s = master_script(k)
        o = lorom(CODE_BANK, (SCRIPTS & 0xFFFF) + 0x100 * k)
        assert all(b == 0xFF for b in rom[o:o + 0x100])
        rom[o:o + len(s)] = s

    def jsl(label):
        return bytes([0x22]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    for h in HOOK_TEXT:
        _hook(rom, h, jsl("mtext"))
    _hook(rom, HOOK_ALLOC, jsl("alloc") + bytes([0xEA] * 9))
    for h in HOOK_WSEC:
        _hook(rom, h, jsl("wsec"))
    for h in HOOK_RSEC:
        _hook(rom, h, jsl("rsec"))
    _hook(rom, HOOK_CSEC, jsl("csec"))
    _hook(rom, HOOK_ICON, jsl("icon") + bytes([0xEA] * 2))
    _hook(rom, HOOK_QUEUE, jsl("qicon"))
    _hook(rom, HOOK_RCAR, jsl("rcar") + bytes([0xEA] * 4))
    cr = (CODE_BANK << 16 | labels["credits"]).to_bytes(3, "little")
    for bank, addr in CREDIT_READS:
        o = lorom(bank, addr)
        assert rom[o:o + 4] == bytes.fromhex("bf4fc702"), (hex(addr), rom[o:o + 4].hex())
        rom[o + 1:o + 4] = cr
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    log(f"endings: Master text per driver, Expert credits' closing lines and car, sedan records "
        f"and icon; {len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}, scripts at ${SCRIPTS:06X}")
