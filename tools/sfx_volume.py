"""SFX VOLUME on the title's OPTIONS page (options.py), under SOUND TEST: a slider of eight steps that
left and right move (full by default), and the sound driver plays every sound effect (the
menus' sounds, the engines, the countdown, the race's effects) at that share of its volume.
The music isn't touched. A sample sound plays at each step.

How it fits (traced in Mesen):

* Sound driver. Every voice-volume write ($x0/$x1) goes through $0A39 (mov $F2,y / mov $F3,a /
  ret, A and Y kept). The sequencer's writes come through $0A31 first, which skips any voice
  a sound effect holds ($1C & $47) and falls into $0A39; the sound effects' own code calls
  $0A39 directly. $1C alone doesn't tell music from effects: the menus' sounds (while song
  0, 4 or 5 plays) and some race sounds write their voice with its $1C bit clear, and the
  engines (voices 6 and 7) are played by the sequencer itself ($0FBC -> $0A31). So $0A31 now
  jumps to a copy of itself that scales voices 5-7 (the songs here use 0-4) and writes 0-4
  as they are, and $0A39 to a routine that scales every voice-volume write; scaling is by
  FACTOR / 16 (signed: a negative volume is scaled by its size). F-Zero's own short jingles
  (the course intro, YOU LOST) have notes on voices 5-7, which follow the setting too.
* Telling the driver the level: a port 0 value it never gets from the game. The scopes'
  hook on the driver's port 0 read (sound_viz.py: $FE is hidden from the driver) is
  replaced by one that also takes $E0-$F0 as FACTOR = value - $E0 (0-16) and hides it the
  same way. The title puts that value in $46 (sent to port 0 every frame) for a few frames
  after each change and once a second (never over the scopes' $FE or a track's first
  frames). Sound RAM only, so the level holds until the next power-on or reset clears it
  (the game clears WRAM at boot; the menu sends it again then).
* The menu ($03:8127): three items (0-2) become four: the bound ($03:814B LDX #$02) is 3,
  the cursor's y comes from a table instead of 104 + 24 * item ($03:8179), and Start on the
  fourth goes where SOUND TEST's does ($03:81A0 BEQ -> BCS), whose handler ignores it
  (sound_test.py). The rows move to fit: PRACTICE 124 (was 128), SOUND TEST 144 (152), the
  track's name 162 (172), SFX VOLUME 180, the (C) line 204 (192).
* Its sprites: the label in the race HUD's 8x16 font (sound_test.GLYPHS), which has no X:
  an X in its style goes in blank sprite tiles 482/498, and the slider's two segments in
  483 (full) and 499 (empty), uploaded by the NMI on each title frame (64 + 64 bytes, after
  the scopes' upload, DMA channel 2). The label takes OAM entries 62-79 (the small scopes')
  while the scopes are off; while they show, the F-ZERO logo is hidden, so it borrows the
  logo's entries 0-17, saved first and put back after. The slider is entries 33-36 (RECORDS'
  old letters) and 124-127, free on the title. With the big scopes up it all hides.
* State (WRAM $7E:FFF4-, which the game never writes; practice_music.py has $FFF0-$FFF3):
  $FFF4 8 - level, $FFF5 frames left to send, $FFF6 the sample's countdown, $FFF7 the NMI's
  upload request, $FFF8 logo saved, $FFF9-$FFFA "SV" once set up, $7E:FF80 the logo's 18
  entries. The game doesn't clear this RAM at power-on, so the first title frame sets the
  state up (full volume) unless the marker is there, and the level and flag are kept in
  range every frame.
"""
import numpy as np

import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv

# ------------------------------------------------------------------ sound driver (SPC700)

SPC_ORG = 0x3F40                 # to $3FFF: the end of All I Want's region $3E66-$4000 (build.py
SPC_END = 0x4000                 # keeps the songs out of it)
MUSIC_WRITE_SITE = 0x0A31        # push a / mov a,$47 / and a,$1c / pop a / bne $0A3F
WRITE_SITE = 0x0A39              # mov $00F2,y / mov $00F3,a / ret
TOKEN = 0xE0                     # port 0 $E0-$F0: the factor (0-16)
FULL = 16
# The options page's ENGINE (options.py): port 0 $F1-$F4 sets how many octaves the engines play
# below their own pitch (0-3). Every voice's pitch goes through $0A23 (its low byte to $0A31,
# then its high byte falling into it); the engines are the voices playing sample $28 (the
# player's and the rivals', on whichever voice: 6 and 7 in a race, 3-6 on the grid, 7 on the
# car select), so that write now goes through `pitch`, which shifts their pitch right.
OCT_TOKEN, OCTAVES = 0xF1, 4
DEFAULT_OCTAVE = 2               # the engines start two octaves down (the user's choice)
PITCH_SITE = 0x0A23              # mov a,x / xcn a / lsr a / or a,#$02 / mov y,a / mov a,$16 / call $0A31 / inc y / mov a,$17
ENGINE_SAMPLE = 0x28


def spc_asm(items, org):
    """A tiny SPC700 assembler: items are bytes, "label:" strings, ("br", opcode, label) for a
    relative branch, ("abs", opcode, label) for an opcode with a 16-bit address of a label."""
    labels, pc = {}, org
    for it in items:
        if isinstance(it, str):
            labels[it.rstrip(":")] = pc
        else:
            pc += len(it) if isinstance(it, (bytes, bytearray)) else (2 if it[0] == "br" else 3)
    out = bytearray()
    for it in items:
        if isinstance(it, str):
            continue
        if isinstance(it, (bytes, bytearray)):
            out += it
        elif it[0] == "br":
            rel = labels[it[2]] - (org + len(out) + 2)
            assert -128 <= rel <= 127, it
            out += bytes([it[1], rel & 0xFF])
        else:
            out += bytes([it[1], labels[it[2]] & 0xFF, labels[it[2]] >> 8])
    return bytes(out), labels


def spc_code():
    """-> [(address, bytes)]: the routines and the three patches."""
    org = SPC_ORG
    factor, tmp, tmp2, octave = org, org + 1, org + 2, org + 3
    w = lambda a: bytes([a & 0xFF, a >> 8])
    l0 = w(sv.SPC_LAST0)
    items = [
        bytes([FULL, 0, 0, DEFAULT_OCTAVE]),                  # factor (0-16), two temporaries, octave
        # music: as $0A31 was (skip a voice a sound effect holds), and straight to the DSP for
        # voices 0-4; voices 5-7 go through the scaling too: the sequencer that plays the songs
        # also plays some effects there (the engines on 6 and 7, from $0FBC), with no $1C bit
        "music:", bytes([0x2D, 0xE4, 0x47, 0x24, 0x1C, 0xAE]),   # push a / mov a,$47 / and a,$1c / pop a
        ("br", 0xD0, "mret"),                                   # bne mret
        bytes([0xAD, 0x50]), ("br", 0x90, "mraw"),              # cmp y,#$50 / bcc mraw
        ("abs", 0x5F, "sfx"),                                   # jmp sfx
        "mraw:", bytes([0xCC, 0xF2, 0x00, 0xC5, 0xF3, 0x00]),   # mov $00F2,y / mov $00F3,a
        "mret:", bytes([0x6F]),
        # sfx: a write from a sound effect (A value, Y register; both kept)
        "sfx:", bytes([0xCC, 0xF2, 0x00, 0x2D,                  # mov $00F2,y / push a
                       0xDD, 0x28, 0x8E]),                      # mov a,y / and a,#$8E (VOL L/R: 0)
        ("br", 0xD0, "raw"),
        bytes([0xAE, 0x2D, 0x6D, 0xEC]) + w(factor),            # pop a / push a / push y / mov y,!factor
        bytes([0x68, 0x80]), ("br", 0xB0, "neg"),               # cmp a,#$80 / bcs neg
        ("abs", 0x3F, "scale"), ("br", 0x2F, "out"),            # call scale / bra out
        "neg:", bytes([0x48, 0xFF, 0xBC]),                      # eor a,#$FF / inc a
        ("abs", 0x3F, "scale"),
        bytes([0x48, 0xFF, 0xBC]),
        "out:", bytes([0xC5, 0xF3, 0x00, 0xEE, 0xAE, 0x6F]),    # mov $00F3,a / pop y / pop a / ret
        "raw:", bytes([0xAE, 0xC5, 0xF3, 0x00, 0x6F]),          # pop a / mov $00F3,a / ret
        # scale: A = A * Y / 16 (A < $80, Y <= 16: the product fits 12 bits)
        "scale:", bytes([0xCF, 0xC5]) + w(tmp) +                # mul ya / mov !tmp,a
        bytes([0xDD, 0x9F, 0xC5]) + w(tmp2) +                   # mov a,y / xcn a / mov !tmp2,a
        bytes([0xE5]) + w(tmp) + bytes([0x9F, 0x28, 0x0F, 0x05]) + w(tmp2) + bytes([0x6F]),
        # read0: the driver's port 0 read (sound_viz's, plus the factor)
        "read0:", bytes([0x3F, 0x2F, 0x09, 0xE4, 0x00,          # call $092F / mov a,$00
                         0x68, sv.REQUEST]), ("br", 0xF0, "req"),
        bytes([0x68, TOKEN]), ("br", 0x90, "keep"),            # below $E0: a command
        bytes([0x68, TOKEN + FULL + 1]), ("br", 0xB0, "oct"),  # above $F0: the octave, or a command
        bytes([0x80, 0xA8, TOKEN, 0xC5]) + w(factor),           # setc / sbc a,#$E0 / mov !factor,a
        ("br", 0x2F, "req"),
        "oct:", bytes([0x68, OCT_TOKEN + OCTAVES]), ("br", 0xB0, "keep"),   # cmp a,#$F5 / bcs keep
        bytes([0x80, 0xA8, OCT_TOKEN, 0xC5]) + w(octave),       # setc / sbc a,#$F1 / mov !octave,a
        ("br", 0x2F, "req"),
        "keep:", bytes([0xC5]) + l0 + bytes([0x6F]),            # mov !last0,a / ret
        "req:", bytes([0xE5]) + l0 + bytes([0xC4, 0x00, 0x6F]), # mov a,!last0 / mov $00,a / ret
        # pitch (X = the voice * 2, $16/$17 its pitch): an engine's goes down `octave` octaves
        "pitch:", bytes([0x7D, 0x9F, 0x5C, 0x08, 0x04,          # mov a,x / xcn a / lsr a / or a,#$04
                         0xC4, 0xF2, 0xE4, 0xF3,                # mov $F2,a / mov a,$F3 (its sample)
                         0x68, ENGINE_SAMPLE]), ("br", 0xD0, "pwrite"),   # cmp a,#$28 / bne
        bytes([0xE5]) + w(octave), ("br", 0xF0, "pwrite"),      # mov a,!octave / beq
        bytes([0xFD]),                                          # mov y,a
        "pshift:", bytes([0x4B, 0x17, 0x6B, 0x16]),             # lsr $17 / ror $16
        ("br", 0xFE, "pshift"),                                 # dbnz y,pshift
        "pwrite:", bytes([0x7D, 0x9F, 0x5C, 0x08, 0x02, 0xFD,   # as the game: Y = the pitch register
                          0xE4, 0x16, 0x3F, 0x31, 0x0A,         # mov a,$16 / call $0A31
                          0xFC, 0xE4, 0x17, 0x5F, 0x31, 0x0A]), # inc y / mov a,$17 / jmp $0A31
    ]
    code, L = spc_asm(items, org)
    assert org + len(code) <= SPC_END, hex(org + len(code))
    return [(org, code),
            (PITCH_SITE, bytes([0x5F]) + w(L["pitch"])),
            (MUSIC_WRITE_SITE, bytes([0x5F]) + w(L["music"])),
            (WRITE_SITE, bytes([0x5F]) + w(L["sfx"])),
            (sv.PORT0_CALL, bytes([0x3F]) + w(L["read0"]))]


# ------------------------------------------------------------------ the menu (65816)

CODE_BANK, CODE_ADDR = 0x13, 0xA000
LEVEL_INV, SENDN, SAMPLE, UPLOAD, SAVED = 0x7EFFF4, 0x7EFFF5, 0x7EFFF6, 0x7EFFF7, 0x7EFFF8
MAGIC = 0x7EFFF9                # two bytes: "SV" once the state above is set up (WRAM here
MAGIC_VALUE = b"SV"             # isn't cleared at power-on: it starts as whatever it holds)
SAVE = 0x7EFF80
STEPS = 8
ROW_Y = 156                     # on the options page (options.py), under SOUND TEST's name (12 lower since 2026-12-01)
TEXT_ATTR = 0x3C                # the race HUD's font here: OBJ palette 6 (options.py's: the
                                # menu's greens with a black shadow), priority 3; + 2 lights it
LABEL_X = 84
SLIDER_X, SLIDER_Y = 172, ROW_Y + 4
CURSOR_Y = 0x7EFFD7             # options.py's: the cursor's y per item for the page shown
PRACTICE_Y, COPYRIGHT_Y = 128, 192      # the main menu's, as the game had them
X_TOP, X_BOTTOM, SEG_FULL, SEG_EMPTY = 482, 498, 483, 499
# The label is in the title menu's own font (GRAND PRIX's, palette 1 as the menu has it,
# TITLE_ATTR; the blink's + 2 makes it palette 2, as the menu's), 8x16 letters: tops, the
# bottoms 16 tiles on. It has the letters of GRAND PRIX, PRACTICE and SOUND TEST; F, V, L and M
# are drawn in its style (TITLE_GLYPHS, from its E, U and N) in blank sprite tiles (these
# pairs, the only blank ones in the title's second name table; the scopes use the first),
# uploaded with the X and the slider.
TITLE_ATTR = 0x33
TITLE_FONT = {"G": 288, "R": 289, "A": 290, "N": 291, "D": 292, "P": 294, "I": 296, "X": 297,
              "S": 298, "O": 299, "U": 300, "T": 302, "E": 303, "C": 321,
              "F": 261, "V": 487, "L": 491, "M": 495}
TITLE_GLYPHS = {
    "F": "55555555 53333335 53355555 53350000 53350000 53350000 52255555 51111115 52255555 "
         "53350000 54450000 53350000 53350000 53350000 53350000 55550000",
    "V": "55500555 53355335 53355335 53355335 53355335 53355335 52255225 51155115 52255225 "
         "53355335 54455445 53355335 53355335 05333350 00533500 00055000",
    "L": "55550000 53350000 53350000 53350000 53350000 53350000 52250000 51150000 52250000 "
         "53350000 54450000 53350000 53350000 53355555 53333335 55555555",
    "M": "55500555 53355335 53333335 53333335 53355335 53355335 52255225 51155115 52255225 "
         "53355335 54455445 53355335 53355335 53355335 53355335 55500555"}
SLIDER_ENTRIES = [33, 34, 35, 36, 124, 125, 126, 127]

HOOK_BOUND = (0x03, 0x814B, bytes.fromhex("a202"))                   # LDX #$02
HOOK_CURSOR = (0x03, 0x8179, bytes.fromhex("0a655a0a0a0a6968"))      # ASL / ADC $5A / ASL x3 / ADC #$68
HOOK_START = (0x03, 0x81A0, bytes.fromhex("f020"))                   # BEQ $81C2
# The menu's blink ($03:81F4, every frame, X = the item, Y = 0/1 for off/on): it sets the
# palette of the item's letters from three tables at $00:870F (first OAM offset, count,
# attribute), which have no fourth entry. It now jumps to a copy that skips item 3 (the
# label blinks in this module's frame instead).
HOOK_BLINK = (0x03, 0x81F4, bytes.fromhex("b91587eb"))               # LDA $8715,y / XBA

X_GLYPH = """
00000000
00000000
23100231
23100231
12312311
01233110
00233100
00233100
00233100
00233100
01233110
12312311
23100231
23100231
00000000
00000000"""
SEG_FULL_PIX = """
00000000
23333310
23333310
23333310
23333310
23333310
11111110
00000000"""
SEG_EMPTY_PIX = """
00000000
11111110
10000010
10000010
10000010
10000010
11111110
00000000"""


def tile4(pix):
    """8x8 indices -> 32 bytes of 4bpp SNES tile."""
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            v, bit = int(pix[y][x]), 7 - x
            for p in range(4):
                if v >> p & 1:
                    out[(p >> 1) * 16 + y * 2 + (p & 1)] |= 1 << bit
    return bytes(out)


def tiles():
    """-> (tiles 482-483, tiles 498-499): 64 bytes each."""
    xg = X_GLYPH.split()
    return (tile4(xg[:8]) + tile4(SEG_FULL_PIX.split()),
            tile4(xg[8:]) + tile4(SEG_EMPTY_PIX.split()))


def label_oam():
    """SFX VOLUME as 18 OAM entries (two 8x8 sprites a letter), in the title menu's font."""
    out = bytearray()
    for i, c in enumerate("SFX VOLUME"):
        if c == " ":
            continue
        t = TITLE_FONT[c]
        b = t + 16
        x = LABEL_X + 8 * i
        out += bytes([x, ROW_Y, t & 0xFF, TITLE_ATTR & 0xFE | t >> 8])
        out += bytes([x, ROW_Y + 8, b & 0xFF, TITLE_ATTR & 0xFE | b >> 8])
    assert len(out) == 72
    return bytes(out)


def oam_y(e):
    return 0x0200 + 4 * e + 1


def program():
    a = []
    # --- every title frame, at the end of the sound test's frame (8-bit, DB = 0)
    a += ["frame:", ("PHP",), ("SEP", "imm", 0x30), ("PHB",), ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          # set up the state on the first title frame after power-on (and keep it sane)
          ("LDA", "long", MAGIC), ("CMP", "imm", MAGIC_VALUE[0]), ("BNE", "init"),
          ("LDA", "long", MAGIC + 1), ("CMP", "imm", MAGIC_VALUE[1]), ("BEQ", "ready"),
          "init:", ("LDA", "imm", 0x00), ("STA", "long", LEVEL_INV), ("STA", "long", SAMPLE),
          ("STA", "long", SAVED), ("LDA", "imm", 0x06), ("STA", "long", SENDN),
          ("LDA", "imm", MAGIC_VALUE[0]), ("STA", "long", MAGIC),
          ("LDA", "imm", MAGIC_VALUE[1]), ("STA", "long", MAGIC + 1),
          "ready:", ("LDA", "long", LEVEL_INV), ("CMP", "imm", STEPS + 1), ("BCC", "lvok"),
          ("LDA", "imm", 0x00), ("STA", "long", LEVEL_INV),
          "lvok:", ("LDA", "long", SAVED), ("CMP", "imm", 0x02), ("BCC", "svok"),
          ("LDA", "imm", 0x00), ("STA", "long", SAVED),
          "svok:",
          ("LDA", "imm", 0x01), ("STA", "long", UPLOAD),
          ("LDA", "long", 0x7E0000 | sv.VSHOWN), ("BEQ", "notbig")] + \
         [x for e in SLIDER_ENTRIES[4:] for x in (("LDA", "imm", 0xF0), ("STA", "abs", oam_y(e)))] + \
         [("JMP", "abs", "done"),
          "notbig:",
          ("LDA", "imm", PRACTICE_Y)] + [("STA", "abs", oam_y(e)) for e in range(29, 33)] + \
         [("LDA", "imm", COPYRIGHT_Y)] + [("STA", "abs", oam_y(e)) for e in range(38, 51)] + \
         [("LDX", "dp", 0x5A), ("LDA", "longx", CURSOR_Y), ("STA", "abs", 0x02CD),
          ("CLC",), ("ADC", "imm", 0x08), ("STA", "abs", 0x02D1),
          # left / right on SFX VOLUME
          ("LDA", "dp", 0x5A), ("CMP", "imm", 0x03), ("BNE", "nokeys"),
          ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),            # no attract demo while here
          ("LDA", "dp", 0x68), ("AND", "imm", 0x03), ("BEQ", "nokeys"),
          ("LSR A",), ("LDA", "long", LEVEL_INV), ("BCS", "right"),
          ("CMP", "imm", STEPS), ("BEQ", "nokeys"), ("INC A",), ("BRA", "setlv"),
          "right:", ("CMP", "imm", 0x00), ("BEQ", "nokeys"), ("DEC A",),
          "setlv:", ("STA", "long", LEVEL_INV),
          ("LDA", "imm", 0x06), ("STA", "long", SENDN),
          ("LDA", "imm", 0x04), ("STA", "long", SAMPLE),
          "nokeys:",
          # tell the driver: for a few frames after a change, and once a second
          ("LDA", "long", SENDN), ("BNE", "send"),
          ("LDA", "dp", 0x51), ("AND", "imm", 0x3F), ("BNE", "nosend"),
          "send:", ("LDA", "dp", 0x46), ("CMP", "imm", sv.REQUEST), ("BEQ", "nosend"),
          ("LDA", "long", 0x7E0000 | sv.STATE), ("BEQ", "sendok"), ("CMP", "imm", 0x02), ("BNE", "nosend"),
          "sendok:", ("LDA", "imm", STEPS), ("SEC",), ("SBC", "long", LEVEL_INV), ("ASL A",),
          ("CLC",), ("ADC", "imm", TOKEN), ("STA", "dp", 0x46),
          ("LDA", "long", SENDN), ("BEQ", "nosend"), ("DEC A",), ("STA", "long", SENDN),
          "nosend:",
          # the sample: the menu's confirm sound, once the driver has the level
          ("LDA", "long", SAMPLE), ("BEQ", "nosample"), ("DEC A",), ("STA", "long", SAMPLE),
          ("BNE", "nosample"), ("LDA", "imm", 0x40), ("TSB", "dp", 0x47),
          "nosample:",
          # the label: entries 62-79, or the logo's 0-17 while the scopes show
          ("LDA", "long", 0x7E0000 | sv.SHOWN), ("BNE", "inlogo"),
          ("LDA", "long", SAVED), ("BEQ", "low"),
          ("LDX", "imm", 0x00),
          "rest:", ("LDA", "longx", SAVE), ("STA", "absx", 0x0200), ("INX",), ("CPX", "imm", 72), ("BNE", "rest"),
          ("LDA", "imm", 0x00), ("STA", "long", SAVED),
          "low:", ("LDX", "imm", 0x00),
          "l1:", ("LDA", "longx", "label"), ("STA", "absx", 0x0200 + 4 * 62), ("INX",), ("CPX", "imm", 72),
          ("BNE", "l1"),
          ("JSR", "abs", "blink_lo"),
          ("LDA", "abs", 0x040F), ("AND", "imm", 0x0F), ("STA", "abs", 0x040F)] + \
         [("STZ", "abs", 0x0410 + i) for i in range(4)] + \
         [("BRA", "slider"),
          "inlogo:", ("LDA", "long", SAVED), ("BNE", "l2s"),
          ("LDX", "imm", 0x00),
          "sv:", ("LDA", "absx", 0x0200), ("STA", "longx", SAVE), ("INX",), ("CPX", "imm", 72), ("BNE", "sv"),
          ("LDA", "imm", 0x01), ("STA", "long", SAVED),
          "l2s:", ("LDX", "imm", 0x00),
          "l2:", ("LDA", "longx", "label"), ("STA", "absx", 0x0200), ("INX",), ("CPX", "imm", 72),
          ("BNE", "l2"), ("JSR", "abs", "blink_logo")] + \
         [("STZ", "abs", 0x0400 + i) for i in range(4)] + \
         [("LDA", "abs", 0x0404), ("AND", "imm", 0xF0), ("STA", "abs", 0x0404),
          # the slider: eight 8x8 segments, full up to the level
          "slider:", ("LDA", "imm", STEPS), ("SEC",), ("SBC", "long", LEVEL_INV), ("STA", "dp", 0x00)]
    for i, e in enumerate(SLIDER_ENTRIES):
        base = 0x0200 + 4 * e
        a += [("LDA", "imm", SLIDER_X + 8 * i), ("STA", "abs", base),
              ("LDA", "imm", SLIDER_Y), ("STA", "abs", base + 1),
              ("LDA", "imm", SEG_EMPTY & 0xFF), ("LDX", "dp", 0x00), ("CPX", "imm", i + 1), ("BCC", f"e{i}"),
              ("LDA", "imm", SEG_FULL & 0xFF),
              f"e{i}:", ("STA", "abs", base + 2),
              ("LDA", "imm", TEXT_ATTR | 1), ("STA", "abs", base + 3)]
    a += [("LDA", "abs", 0x0408), ("AND", "imm", 0x03), ("STA", "abs", 0x0408),
          ("LDA", "abs", 0x0409), ("AND", "imm", 0xFC), ("STA", "abs", 0x0409),
          ("STZ", "abs", 0x041F), ("STZ", "dp", 0x00),
          "done:", ("PLB",), ("PLP",), ("RTL",)]
    # the label's blink while SFX VOLUME is chosen: palette 2 every other 4 frames, as the
    # menu blinks its items (palette 1 -> 2: attribute + 2)
    for name, base in (("blink_lo", 0x0200 + 4 * 62), ("blink_logo", 0x0200)):
        a += [f"{name}:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x03), ("BNE", f"{name}_x"),
              ("LDA", "dp", 0x51), ("AND", "imm", 0x04), ("BEQ", f"{name}_x"),
              ("LDX", "imm", 0x00),
              f"{name}_l:", ("LDA", "absx", base + 3), ("CLC",), ("ADC", "imm", 0x02),
              ("STA", "absx", base + 3), ("INX",), ("INX",), ("INX",), ("INX",),
              ("CPX", "imm", 72), ("BNE", f"{name}_l"),
              f"{name}_x:", ("RTS",)]
    # the menu's blink for items 0-2, as $03:81F4 does it (DB = 0: its tables at $00:870F)
    # (item 2, OPTIONS or SOUND TEST, blinks in options.py and sound_test.py: its table entry
    # is RECORDS' old letters, now the slider)
    a += ["blink:", ("CPX", "imm", 0x02), ("BCC", "bdo"), ("RTL",),
          "bdo:", ("LDA", "absy", 0x8715), ("XBA",),
          ("db", bytes([0xBC, 0x12, 0x87])),          # LDY $8712,x
          ("LDA", "absx", 0x870F), ("TAX",), ("XBA",),
          "bl:", ("STA", "absx", 0x0203), ("INX",), ("INX",), ("INX",), ("INX",), ("DEY",),
          ("BNE", "bl"), ("RTL",)]
    # --- the NMI: the scopes' NMI work, then the four tiles on a title frame
    a += ["nmi:", ("JSL", "long", sv.BANK << 16 | sv.ENTRY_NMI),
          ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", UPLOAD), ("BNE", "nup"), ("JMP", "abs", "nret"), "nup:",
          ("LDA", "imm", 0x00), ("STA", "long", UPLOAD)]
    for word, label in ((0x4000 + 16 * X_TOP, "tiles_a"), (0x4000 + 16 * X_BOTTOM, "tiles_b")):
        a += [("LDA", "imm", 0x80), ("STA", "long", 0x002115),
              ("LDA", "imm", word & 0xFF), ("STA", "long", 0x002116),
              ("LDA", "imm", word >> 8), ("STA", "long", 0x002117),
              ("LDA", "imm", 0x01), ("STA", "long", 0x004320),
              ("LDA", "imm", 0x18), ("STA", "long", 0x004321),
              ("LDA", "imm", f"{label}_lo"), ("STA", "long", 0x004322),
              ("LDA", "imm", f"{label}_hi"), ("STA", "long", 0x004323),
              ("LDA", "imm", CODE_BANK), ("STA", "long", 0x004324),
              ("LDA", "imm", 64), ("STA", "long", 0x004325),
              ("LDA", "imm", 0x00), ("STA", "long", 0x004326),
              ("LDA", "imm", 0x04), ("STA", "long", 0x00420B)]
    for c, glyph in TITLE_GLYPHS.items():     # the title font's F, V, L, M (32 bytes a tile)
        for half in (0, 1):
            word = 0x4000 + 16 * (TITLE_FONT[c] + 16 * half)
            a += [("LDA", "imm", word & 0xFF), ("STA", "long", 0x002116),
                  ("LDA", "imm", word >> 8), ("STA", "long", 0x002117),
                  ("LDA", "imm", f"g{c}{half}_lo"), ("STA", "long", 0x004322),
                  ("LDA", "imm", f"g{c}{half}_hi"), ("STA", "long", 0x004323),
                  ("LDA", "imm", 32), ("STA", "long", 0x004325),
                  ("LDA", "imm", 0x04), ("STA", "long", 0x00420B)]
    a += ["nret:", ("PLP",), ("RTL",)]
    ta, tb = tiles()
    a += ["label:", ("db", label_oam()),
          "tiles_a:", ("db", ta), "tiles_b:", ("db", tb)]
    names = ["tiles_a", "tiles_b"]
    for c, glyph in TITLE_GLYPHS.items():
        rows = glyph.split()
        for half in (0, 1):
            a += [f"g{c}{half}:", ("db", tile4(rows[8 * half:8 * half + 8]))]
            names.append(f"g{c}{half}")
    extra = {f"{n}_lo": (lambda n: lambda L: L[n] & 0xFF)(n) for n in names}
    extra.update({f"{n}_hi": (lambda n: lambda L: L[n] >> 8)(n) for n in names})
    return assemble(a, CODE_ADDR, CODE_BANK, extra)


def apply(rom, log=print):
    import build
    code, labels = program()
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    assert CODE_ADDR + len(code) <= 0xB000
    rom[base:base + len(code)] = code

    def long(op, label):
        return bytes([op]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    # the title menu
    _hook(rom, HOOK_BOUND, bytes([0xA2, 0x03]))                               # LDX #$03
    # PHX / TAX / LDA table,x / PLX / CLC (X stays the old item: the blink call after it
    # takes that item's highlight off)
    _hook(rom, HOOK_CURSOR, bytes([0xDA, 0xAA, 0xBF]) + CURSOR_Y.to_bytes(3, "little") + bytes([0xFA, 0x18]))
    _hook(rom, HOOK_BLINK, long(0x5C, "blink"))                               # JML blink
    _hook(rom, HOOK_START, bytes([0xB0, 0x20]))                               # BCS $81C2
    # the NMI stub: JSR $8470 / JSL (ours, which calls the scopes') / RTS
    soff = lorom(0x00, sv.NMI_STUB)
    want = bytes([0x20, 0x70, 0x84, 0x22]) + (sv.BANK << 16 | sv.ENTRY_NMI).to_bytes(3, "little")
    assert bytes(rom[soff:soff + 7]) != want  # sound_viz points it at its nmi label, not the entry JMP
    assert rom[soff + 3] == 0x22
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    # the sound driver patch, appended to the stream (later blocks overwrite earlier ones)
    blocks, jump = build.read_stream(rom, build.NEW_STREAM)
    image = bytearray(0x10000)
    for a_, d in blocks:
        image[a_:a_ + len(d)] = d
    assert bytes(image[MUSIC_WRITE_SITE:MUSIC_WRITE_SITE + 8]) == bytes.fromhex("2de447241cae d006".replace(" ", ""))
    assert bytes(image[WRITE_SITE:WRITE_SITE + 7]) == bytes.fromhex("ccf200c5f3006f")
    assert bytes(image[PITCH_SITE:PITCH_SITE + 14]) == bytes.fromhex("7d9f5c0802fde4163f310afce417")
    for a_, d in blocks:
        assert a_ + len(d) <= SPC_ORG or a_ >= SPC_END, f"ARAM ${a_:04X} overlaps the SFX code"
    patch = spc_code()
    stream = build.write_stream(blocks + patch, jump)
    assert build.NEW_STREAM + len(stream) <= getattr(build, "STREAM_END", 0x90000)
    rom[build.NEW_STREAM:build.NEW_STREAM + len(stream)] = stream
    log(f"sfx volume: title menu item 4, {STEPS} steps; {len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}, "
        f"{len(patch[0][1])} bytes of driver code at ${SPC_ORG:04X}")
