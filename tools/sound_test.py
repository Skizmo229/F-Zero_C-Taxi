"""A sound test on the title screen: SOUND TEST nn, the first line of the OPTIONS page
(options.py; it was the main menu's third line before that page existed).

On SOUND TEST, left and right pick a track (01-11: the game's songs 1-5 and 7, then the five
course songs, see TRACKS), its name shows under the line, and Start, A or B plays it. X steps
through the menu, the menu without its background, and the big scopes' screen (sound_viz.py
does both; leaving the line goes back to the menu). It stays on the title screen; the cursor can move back up and a mode be picked as
usual (the track keeps playing until the game changes the music).

How it fits into F-Zero (all found by tracing it in Mesen):

* The title menu ($03:8127, run every frame) already handles three items: a third, RECORDS,
  exists and only shows when there are saved records (title init at $03:80F5 asks $03:820B,
  keeps the answer in $F2, and with $0F hides it: OAM entries 33-36, and one item fewer).
  SOUND TEST takes that slot: init always allows three items and still hides the RECORDS
  sprites; the new line is drawn in OAM entries 53-61, which the title doesn't use.
* Its letters are the title menu's own font (ROM $67800, uploaded to sprite tiles 288-329,
  and $67E00 to 336-345, bottom halves 16 tiles below the tops). RECORDS' own letter tiles
  become S O U N T E (U is new, an O with an open top) plus a T after RECORDS' S, and the
  N-D pair of GRAND is reused: four 16x16 sprites and one overlapping it spell SOUND TEST.
  The number uses the race HUD's digits (8x16, tiles 384-393 over 400-409), which are in
  VRAM on the title screen too.
* Music: the game keeps the sound driver's command in $46 (sent to APU port 0 by the NMI at
  $00:F883); songs 1-7 are the low bits. The title code writes $46 = 4 (its theme) every
  frame: that store is the hook, so the sound test can play something else. A course's song
  (8-17) is played as song 6 after the CPU uploads its number to sound RAM $07FE; the upload
  streams for 8-17 are in ROM at $02:CB00 + 9 * (song - 8), and the game's own upload code
  ($00:F7F4, which ends PLP/RTS) is reached through a 13-byte trampoline in the spare bytes
  at $00:FFA6. Each play sends one frame of song 0 first, so the same track restarts.
* State: $7E:1F80 track index, $1F81 play state, $1F82 the command, $1F83 scratch, $1F88
  the view (X) (cleared at boot and otherwise never used by the game, checked through a
  whole race; sound_viz.py has $1F84-$1F87 and $1F89-$1F8B).
* The name: one 256-byte page per track at $12:B000, ready-made OAM entries (the race HUD's
  8x16 letters, two 8x8 sprites each), copied to entries 82-109 every frame.
"""

# (song number, the name shown under SOUND TEST). Songs 10, 11, 14 and 17 are left out:
# their entries point at course songs (ct_songs.ALIASES). Song 5 is the game's own results
# theme (the results screen after each race; the records screen plays Inner Logic, song 4,
# since 2026-11-30). Song 6 is the course-song slot itself.
# Song 15 is Change the World, which practice races play when it's picked. Song 7 is
# started from race code ($00:B58D) and not identified, so it keeps its number.
TRACKS = [(1, "RACE START"), (2, "COURSE INTRO"), (3, "YOU LOST"), (4, "INNER LOGIC"),
          (5, "RESULTS"), (7, "SONG 7"), (8, "ALL I WANT"), (9, "THEM AND US"), (12, "TEN IN 2010"),
          (13, "WAY DOWN THE LINE"), (16, "DON'T PICK IT UP"), (15, "CHANGE THE WORLD")]

TITLE_TRACK = [song for song, _ in TRACKS].index(4)    # the title's theme, picked at title init

CODE_BANK = 0x12
CODE_ADDR = 0x8000
NAMES_ADDR = 0xB000                     # bank $12: one 256-byte page of OAM entries per track
TRAMPOLINE = 0xFFA6                     # bank $00
VIZ_FRAME, VIZ_RESET = 0x129000, 0x129006   # sound_viz.py's entry points

IDX, STATE, CMD, TMP = 0x7E1F80, 0x7E1F81, 0x7E1F82, 0x7E1F83
ATTRACT_DEMO_ON = 0x7EFFE0              # attract_demo.py's flag, cleared by the title's init
SEDAN_FLAG, SEDAN_HUE_ON = 0x7EFFE4, 0x7EFFE5   # sedan.py's: the sedan chosen; its hue running (cleared here)
SEDAN_MENU5 = 0x7EFFEB                  # sedan.py's: the car select's second page (cleared here)
# sedan.py's: the Master ending's flyover is running (set at its start, cleared by the car
# select's setup); flyover.py then shows the driven car's picture from above
MASTER_FLY, MASTER_FLY_VALUE = 0x7EFFDD, 0x4D
BIKE_FLAG, BIKE_VALUE = 0x7EFFDF, 0xB1  # sedan.py's: the bike taxi chosen (bike.py; cleared here)
BIEBAR_FLAG, BIEBAR_VALUE = 0x7EFFC0, 0xBB   # sedan.py's: Bie-Bar chosen (biebar.py; cleared here)
DINITIAL_FLAG, DINITIAL_VALUE = 0x7EFFC2, 0xD1   # sedan.py's: Dinitial chosen (dinitial.py; cleared here)
SEDAN_TITLE = 0x2D8000                  # sedan.py's title routine (the unlock code)
PRACTICE_PICK = 0x7EFFF0                # practice_music.PICK, cleared on the title
CAB_SEL = 0x7EFFC8                      # cab_demo.CABSEL and SAVED, cleared on the title
VMODE = 0x7E1F88                        # X: 0 menu, 1 no background, 2 big scopes (sound_viz.py)
OAM_TEXT = 0x02D4                       # OAM buffer entry 53
HI_D, HI_E, HI_F = 0x040D, 0x040E, 0x040F

# The track's name: the race HUD's 8x16 font (tops; each bottom half is 16 tiles on), in VRAM
# on the title screen too. It has no J, Q, X or Z.
GLYPHS = {**{c: 356 + i for i, c in enumerate("ABCDEFGH")}, "K": 366, "L": 367,
          **{str(d): 384 + d for d in range(10)}, "M": 394, "N": 395, "O": 396, "P": 397,
          "I": 398, "R": 399, "S": 416, "T": 417, "U": 418, "V": 419, "W": 420, "Y": 421,
          "'": 427, "?": 425, "!": 426}
OAM_NAME = 0x0348                       # OAM buffer entries 82-109: two 8x8 sprites a letter
NAME_CHARS = 18                         # characters, spaces included
NAME_LETTERS = 14                       # letters drawn (WAY DOWN THE LINE's 14); 110-123 are C-TAXI's
NAME_BYTES = NAME_LETTERS * 8
SOUND_TEST_Y = 116                      # its row on the options page (options.py; 12 lower since 2026-12-01)
NAME_X, NAME_Y = 84, 134                # under SOUND TEST, lined up with the menu's letters
SFX_FRAME = 0x13A000                    # sfx_volume.py's title-frame code
OPT_EARLY, OPT_LATE = 0x13F000, 0x13F003   # options.py's title-frame code: before the menu's
                                        # input, and after everyone's sprites
OPT_PAGE = 0x7EFFD2                     # options.py's page: 0 the main menu, 1 OPTIONS
# The race HUD's font (the digits, the track's name) in OBJ palette 6, which options.py sets
# to the menu's greens with a black shadow (in the menu's palette 1 its shadow is white);
# palette 7 when the line is chosen. Tiles 256+, priority 3.
HUD_ATTR, HUD_ATTR_LIT = 0x3D, 0x3F
NAME_Y_BIG = 205                        # the big scopes' screen: centred under them
NAMES_BIG = NAMES_ADDR + 0x1000         # that screen's pages

# Hook sites: (bank, address, original bytes)
HOOK_FRAME = (0x03, 0x8127, bytes.fromhex("a9048546"))          # LDA #$04 / STA $46
HOOK_START = (0x03, 0x81C2, bytes.fromhex("a9028560"))          # RECORDS chosen
HOOK_INIT = (0x03, 0x80FA, bytes.fromhex("85f2c90fd00a"))       # STA $F2 / CMP #$0F / BNE
MENU_TAIL = 0x0381EB                                             # the title frame's common end

FONT_TOP = 0x67800                      # tiles 288-329
FONT_BOTTOM = 0x67E00                   # tiles 336-345


def lorom(bank, addr):
    return (bank & 0x7F) * 0x8000 + (addr - 0x8000)


# ------------------------------------------------------------------ a small 65816 assembler

OPS = {
    # implied / accumulator
    "PHP": 0x08, "PLP": 0x28, "PHA": 0x48, "PLA": 0x68, "PHX": 0xDA, "PLX": 0xFA, "PHY": 0x5A,
    "PLY": 0x7A, "PHB": 0x8B, "PLB": 0xAB, "TAX": 0xAA, "TAY": 0xA8, "TXA": 0x8A, "TYA": 0x98,
    "INX": 0xE8, "INY": 0xC8, "DEX": 0xCA, "DEY": 0x88, "SEC": 0x38, "CLC": 0x18, "NOP": 0xEA,
    "RTL": 0x6B, "RTS": 0x60, "INC A": 0x1A, "DEC A": 0x3A, "ASL A": 0x0A, "LSR A": 0x4A,
    "TYX": 0xBB, "TXY": 0x9B, "XBA": 0xEB, "PHK": 0x4B,
}
MODES = {   # (mnemonic, mode) -> opcode; modes: imm (8-bit), imm16, dp, abs, absx, absy, long, longx
    ("LDA", "imm"): 0xA9, ("LDA", "dp"): 0xA5, ("LDA", "abs"): 0xAD, ("LDA", "absx"): 0xBD,
    ("LDA", "absy"): 0xB9, ("LDA", "long"): 0xAF, ("LDA", "longx"): 0xBF,
    ("STA", "dp"): 0x85, ("STA", "abs"): 0x8D, ("STA", "absx"): 0x9D, ("STA", "absy"): 0x99,
    ("STA", "long"): 0x8F, ("STA", "longx"): 0x9F,
    ("STZ", "dp"): 0x64, ("STZ", "abs"): 0x9C,
    ("LDX", "imm"): 0xA2, ("LDY", "imm"): 0xA0, ("CMP", "imm"): 0xC9, ("CMP", "abs"): 0xCD,
    ("CMP", "long"): 0xCF, ("CPX", "imm"): 0xE0, ("CPY", "imm"): 0xC0, ("CPX", "abs"): 0xEC, ("CPY", "abs"): 0xCC,
    ("AND", "imm"): 0x29, ("ORA", "imm"): 0x09, ("ORA", "abs"): 0x0D, ("ORA", "longx"): 0x1F,
    ("EOR", "imm"): 0x49, ("ADC", "imm"): 0x69, ("ADC", "abs"): 0x6D, ("ADC", "long"): 0x6F,
    ("SBC", "imm"): 0xE9, ("SEP", "imm"): 0xE2, ("REP", "imm"): 0xC2, ("INC", "abs"): 0xEE,
    ("JSL", "long"): 0x22, ("JML", "long"): 0x5C, ("JSR", "abs"): 0x20, ("JMP", "abs"): 0x4C,
    ("PEA", "abs"): 0xF4, ("CMP", "dp"): 0xC5, ("LDX", "dp"): 0xA6, ("ADC", "longx"): 0x7F,
    ("TSB", "dp"): 0x04, ("SBC", "long"): 0xEF,
    ("BIT", "dp"): 0x24, ("EOR", "long"): 0x4F, ("ORA", "long"): 0x0F, ("AND", "long"): 0x2F,
    ("AND", "dp"): 0x25, ("CMP", "longx"): 0xDF, ("INC", "dp"): 0xE6, ("STZ", "absx"): 0x9E,
}
SIZE = {"imm": 1, "imm16": 2, "dp": 1, "abs": 2, "absx": 2, "absy": 2, "long": 3, "longx": 3}
BRANCH = {"BPL": 0x10, "BMI": 0x30, "BCC": 0x90, "BCS": 0xB0, "BNE": 0xD0, "BEQ": 0xF0, "BRA": 0x80}


def assemble(lines, origin, bank, extra=None):
    """lines: label strings ending in ':' and tuples (op,) / (op, mode, value) / (branch, label)
    / ('db', bytes). Values may be label names (resolved to bank:addr, long), names in `extra`
    (functions of the label table) or ints. Mode 'imm16' is a 16-bit immediate (the opcode of
    'imm'), for when M or X is 16-bit."""
    extra = extra or {}
    def size(item):
        if isinstance(item, str):
            return 0
        if item[0] == "db":
            return len(item[1])
        if item[0] in BRANCH:
            return 2
        if len(item) == 1:
            return 1
        return 1 + SIZE[item[1]]
    labels, pc = {}, origin
    for item in lines:
        if isinstance(item, str):
            labels[item.rstrip(":")] = pc
        pc += size(item)
    out, pc = bytearray(), origin
    for item in lines:
        if isinstance(item, str):
            continue
        if item[0] == "db":
            out += item[1]
        elif item[0] in BRANCH:
            rel = labels[item[1]] - (pc + 2)
            assert -128 <= rel <= 127, item
            out += bytes([BRANCH[item[0]], rel & 0xFF])
        elif len(item) == 1:
            out.append(OPS[item[0]])
        else:
            op, mode, value = item
            if isinstance(value, str):
                value = extra[value](labels) if value in extra else bank << 16 | labels[value]
            out.append(MODES[(op, "imm" if mode == "imm16" else mode)])
            out += (value & 0xFFFFFF).to_bytes(3, "little")[:SIZE[mode]]
        pc += size(item)
    return bytes(out), labels


# ------------------------------------------------------------------ the code

def program():
    n = len(TRACKS)
    ROW = SOUND_TEST_Y
    text = bytes([
        84, ROW, 0x2A, 0x33,        # S O   (tile 298)
        100, ROW, 0x2C, 0x33,       # U N   (300)
        108, ROW, 0x23, 0x33,       # N D   (291, GRAND's)
        132, ROW, 0x2E, 0x33,       # T E   (302)
        148, ROW, 0x46, 0x33,       # S T   (326)
        180, ROW, 0x80, HUD_ATTR,   # tens digit, top (384 + d; the HUD font: palette 6)
        180, ROW + 8, 0x90, HUD_ATTR,   # tens digit, bottom (400 + d)
        188, ROW, 0x80, HUD_ATTR,   # ones, top
        188, ROW + 8, 0x90, HUD_ATTR,   # ones, bottom
    ])
    a = []
    # --- every title frame, in place of LDA #$04 / STA $46
    a += ["frame:", ("PHP",), ("SEP", "imm", 0x30), ("PHX",), ("PHY",), ("PHB",),
          ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          ("STA", "long", PRACTICE_PICK),     # practice's song pick: Grand Prix plays the courses' own
          ("STA", "long", CAB_SEL), ("STA", "long", CAB_SEL + 1),   # cab_demo.py's CAB DEMO choice
          ("JSL", "long", OPT_EARLY),         # the options page (options.py)
          ("LDA", "dp", 0x5A), ("CMP", "imm", 0x02), ("BNE", "offline"),
          ("LDA", "long", OPT_PAGE), ("BNE", "online"),     # (item 2 is OPTIONS on the main page)
          "offline:", ("LDA", "imm", 0x00), ("STA", "long", VMODE), ("BRA", "music"),   # the menu back
          "online:",
          ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),            # no attract demo while here
          # X: menu -> no background -> big scopes -> menu (not Select: the title menu moves
          # the cursor with it)
          ("LDA", "dp", 0x67), ("AND", "imm", 0x40), ("BEQ", "keys"),
          ("LDA", "long", VMODE), ("INC A",), ("CMP", "imm", 0x03), ("BCC", "vset"),
          ("LDA", "imm", 0x00),
          "vset:", ("STA", "long", VMODE),
          "keys:", ("LDA", "dp", 0x68), ("AND", "imm", 0x03), ("BEQ", "music"),
          ("LSR A",), ("BCS", "right"),
          ("LDA", "long", IDX), ("DEC A",), ("BPL", "store"), ("LDA", "imm", n - 1), ("BRA", "store"),
          "right:", ("LDA", "long", IDX), ("INC A",), ("CMP", "imm", n), ("BCC", "store"),
          ("LDA", "imm", 0x00),
          "store:", ("STA", "long", IDX),
          # states: 0 title theme, 1 one frame of silence then 2, 2 playing (bit 6: scopes),
          # 4 a course song chosen: a frame of silence (scopes off), 5 upload it, then 1
          "music:", ("LDA", "long", STATE), ("BEQ", "title"),
          ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),            # no attract demo while playing
          ("CMP", "imm", 0x01), ("BNE", "not1"),
          ("LDA", "imm", 0x02), ("STA", "long", STATE),
          ("LDA", "imm", 0x00), ("STA", "dp", 0x46), ("BRA", "draw"),
          "not1:", ("CMP", "imm", 0x04), ("BNE", "not4"),
          ("LDA", "imm", 0x05), ("STA", "long", STATE),
          ("LDA", "imm", 0x00), ("STA", "dp", 0x46), ("BRA", "draw"),
          "not4:", ("CMP", "imm", 0x05), ("BNE", "playing"),
          ("LDA", "long", TMP), ("SEC",), ("SBC", "imm", 0x08), ("STA", "long", TMP),
          ("ASL A",), ("ASL A",), ("ASL A",), ("CLC",), ("ADC", "long", TMP),
          ("JSL", "long", TRAMPOLINE),                       # upload $07FE = song
          ("LDA", "imm", 0x06), ("STA", "long", CMD), ("LDA", "imm", 0x01), ("STA", "long", STATE),
          ("LDA", "imm", 0x00), ("STA", "dp", 0x46), ("BRA", "draw"),
          # every third frame, $FE in place of the command asks the driver for a scope
          # capture (sound_viz.py; its driver patch hands the driver the last real command)
          "playing:", ("LDA", "long", 0x7E1F84), ("CMP", "imm", 0x02), ("BNE", "noreq"),
          ("LDA", "imm", 0xFE), ("STA", "dp", 0x46), ("BRA", "draw"),
          "noreq:", ("LDA", "long", CMD), ("STA", "dp", 0x46), ("BRA", "draw"),
          # the title's theme (Inner Logic) with the menu's background off or the big
          # scopes up: no attract demo, and the scopes ask for captures as for a track
          "title:", ("LDA", "long", VMODE), ("BEQ", "tmenu"),
          ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),
          ("LDA", "long", 0x7E1F84), ("CMP", "imm", 0x02), ("BNE", "tmenu"),
          ("LDA", "imm", 0xFE), ("STA", "dp", 0x46), ("BRA", "draw"),
          "tmenu:", ("LDA", "imm", 0x04), ("STA", "dp", 0x46),
          "draw:", ("LDX", "imm", 0x00),
          "copy:", ("LDA", "longx", "text"), ("STA", "absx", OAM_TEXT), ("INX",),
          ("CPX", "imm", len(text)), ("BNE", "copy"),
          ("LDA", "long", IDX), ("INC A",), ("LDX", "imm", 0x00),
          "tens:", ("CMP", "imm", 10), ("BCC", "ones"), ("SBC", "imm", 10), ("INX",), ("BRA", "tens"),
          "ones:", ("PHA",), ("CLC",), ("ADC", "imm", 0x80), ("STA", "abs", OAM_TEXT + 30),
          ("PLA",), ("CLC",), ("ADC", "imm", 0x90), ("STA", "abs", OAM_TEXT + 34),
          ("TXA",), ("CLC",), ("ADC", "imm", 0x80), ("STA", "abs", OAM_TEXT + 22),
          ("TXA",), ("CLC",), ("ADC", "imm", 0x90), ("STA", "abs", OAM_TEXT + 26),
          # the track's name: its page of OAM entries (X = index * 256, + $1000 for the big
          # scopes' screen, where it sits centred at the bottom)
          ("REP", "imm", 0x10), ("LDA", "long", VMODE), ("CMP", "imm", 0x02), ("BNE", "nsmall"),
          ("LDA", "imm", 0x10), ("BRA", "npage"),
          "nsmall:", ("LDA", "imm", 0x00),
          "npage:", ("CLC",), ("ADC", "long", IDX), ("XBA",), ("LDA", "imm", 0x00), ("TAX",),
          ("LDY", "imm16", 0x0000),
          "name:", ("LDA", "longx", CODE_BANK << 16 | NAMES_ADDR), ("STA", "absy", OAM_NAME),
          ("INX",), ("INY",), ("CPY", "imm16", NAME_BYTES), ("BNE", "name"),
          ("SEP", "imm", 0x10),
          ("LDA", "dp", 0x5A), ("CMP", "imm", 0x02), ("BNE", "hibits"),
          ("LDX", "imm", 0x03),
          "pal:", ("LDA", "imm", 0x35), ("STA", "absx", OAM_TEXT), ("INX",), ("INX",), ("INX",),
          ("INX",), ("CPX", "imm", 20 + 3), ("BCC", "pal"),        # SOUND TEST: the menu's palette 2
          "pald:", ("LDA", "imm", HUD_ATTR_LIT), ("STA", "absx", OAM_TEXT), ("INX",), ("INX",),
          ("INX",), ("INX",), ("CPX", "imm", len(text) + 3), ("BCC", "pald"),   # the number
          ("LDX", "imm", 0x03),
          "pal2:", ("LDA", "imm", HUD_ATTR_LIT), ("STA", "absx", OAM_NAME), ("INX",), ("INX",), ("INX",),
          ("INX",), ("CPX", "imm", NAME_BYTES + 3), ("BCC", "pal2"),
          "hibits:", ("LDA", "abs", HI_D), ("AND", "imm", 0x03), ("ORA", "imm", 0xA8),
          ("STA", "abs", HI_D), ("LDA", "imm", 0x0A), ("STA", "abs", HI_E),
          ("LDA", "abs", HI_F), ("AND", "imm", 0xF0), ("STA", "abs", HI_F),
          # entries 82-109 (the name) small, 110-123 (the C-TAXI logo, sound_viz.py) 16x16,
          # all x < 256 ($0414's low half is the scopes')
          ("LDA", "abs", 0x0414), ("AND", "imm", 0x0F), ("STA", "abs", 0x0414)] + \
         [("STZ", "abs", 0x0415 + i) for i in range(6)] + \
         [("LDA", "imm", 0xA0), ("STA", "abs", 0x041B), ("LDA", "imm", 0xAA),
          ("STA", "abs", 0x041C), ("STA", "abs", 0x041D), ("STA", "abs", 0x041E),
          ("JSL", "long", VIZ_FRAME),                        # the live scopes (sound_viz.py)
          ("JSL", "long", SFX_FRAME),                        # SFX VOLUME (sfx_volume.py)
          ("JSL", "long", SEDAN_TITLE),                      # the sedan's unlock code (sedan.py)
          ("JSL", "long", OPT_LATE),                         # the options page's sprites (options.py)
          ("PLB",), ("PLY",), ("PLX",), ("PLP",), ("RTL",)]
    # --- Start / A / B on the third item, in place of opening RECORDS
    a += ["start:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x03), ("BCC", "stest"),
          ("JML", "long", MENU_TAIL),                        # SFX VOLUME, ENGINE: Start does nothing
          "stest:", ("PHB",), ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          ("LDA", "long", IDX), ("TAX",), ("LDA", "longx", "tracks"),
          ("CMP", "imm", 0x08), ("BCC", "direct"),
          ("STA", "long", TMP), ("LDA", "imm", 0x04), ("STA", "long", STATE), ("BRA", "sdone"),
          "direct:", ("STA", "long", CMD), ("LDA", "imm", 0x01), ("STA", "long", STATE),
          "sdone:", ("PLB",), ("JML", "long", MENU_TAIL)]
    # --- title init, in place of STA $F2 / CMP #$0F / BNE (followed by BRA to $810A)
    a += ["init:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x00), ("STA", "dp", 0xF2), ("STA", "long", STATE),
          ("STA", "long", OPT_PAGE),                         # the main menu
          ("STA", "long", ATTRACT_DEMO_ON),                  # the demo's taxi looks: off
          ("STA", "long", SEDAN_HUE_ON),                     # the sedan's hue cycle: off
          ("STA", "long", SEDAN_FLAG), ("STA", "long", SEDAN_MENU5),   # and its choice
          ("STA", "long", MASTER_FLY),                       # the Master flyover (flyover.py): over
          ("STA", "long", BIKE_FLAG),                        # the bike taxi's choice
          ("STA", "long", BIEBAR_FLAG),                      # Bie-Bar's
          ("STA", "long", DINITIAL_FLAG),                    # Dinitial's
          ("LDA", "imm", TITLE_TRACK), ("STA", "long", IDX),   # the name shows what plays
          ("LDA", "imm", 0xFE), ("STA", "long", 0x000408),    # hide RECORDS (OAM 33-36)
          ("LDA", "imm", 0x0B), ("STA", "long", 0x000409),
          ("JSL", "long", VIZ_RESET),                        # logo back, scopes away
          ("PLP",), ("RTL",)]
    a += ["text:", ("db", text), "tracks:", ("db", bytes(s for s, _ in TRACKS))]
    return assemble(a, CODE_ADDR, CODE_BANK)


def glyph_halves(t):
    """[(y offset, tile)] for a letter: its top half, and its bottom half 8 lines down. The
    font has no apostrophe (424 is a double quote, low in its cell), so "'" is tile 427's top
    half alone: a single small mark (its bottom half is a triangle)."""
    if t == GLYPHS["'"]:
        return [(0, t)]
    return [(0, t), (8, t + 16)]


def name_oam(name, x0=NAME_X, y=NAME_Y):
    """A track's name as OAM entries (top and bottom half of each letter; spaces and the rest
    of the page hidden at y = 240)."""
    assert len(name) <= NAME_CHARS and x0 + 8 * len(name) <= 256, name
    assert len(name.replace(" ", "")) <= NAME_LETTERS, name
    out = bytearray()
    for i, c in enumerate(name):
        if c == " ":
            continue
        t, x = GLYPHS[c], x0 + 8 * i
        for dy, tt in glyph_halves(t):
            out += bytes([x, y + dy, tt & 0xFF, HUD_ATTR & 0xFE | tt >> 8])
    out += bytes([0, 0xF0, 0, 0]) * ((NAME_BYTES - len(out)) // 4)
    return bytes(out) + b"\xff" * (256 - NAME_BYTES)


def names():
    """-> (the menu's pages, the big scopes' pages)"""
    return (b"".join(name_oam(n) for _, n in TRACKS),
            b"".join(name_oam(n, (256 - 8 * len(n)) // 2, NAME_Y_BIG) for _, n in TRACKS))


TRAMPOLINE_CODE = bytes.fromhex(
    "20aaff"        # FFA6 JSR $FFAA
    "6b"            # FFA9 RTL
    "08"            # FFAA PHP          (for the upload code's closing PLP)
    "e230"          # FFAB SEP #$30
    "8d0000"        # FFAD STA $0000    (low byte of the stream pointer: 9 * (song - 8))
    "4cf4f7")       # FFB0 JMP $F7F4    (sets $02:4B00, uploads from Y = $8000, PLP, RTS)


# ------------------------------------------------------------------ the letters

def _font(rom, t):
    off = FONT_TOP + (t - 288) * 32 if t < 336 else FONT_BOTTOM + (t - 336) * 32
    return off


def write_font(rom):
    get = {t: bytes(rom[_font(rom, t):_font(rom, t) + 32]) for t in range(288, 330)}
    get.update({t: bytes(rom[_font(rom, t):_font(rom, t) + 32]) for t in range(336, 346)})
    # the font's bottom halves for tiles 288-303 sit at 304-319, inside the first block
    get.update({t: bytes(rom[FONT_TOP + (t - 288) * 32:FONT_TOP + (t - 288) * 32 + 32]) for t in range(304, 320)})
    S, O, N, T, E = (326, 342), (301, 317), (291, 307), (322, 338), (299, 315)
    u_top = _open_top(get[O[0]], get[N[0]])
    new = {298: get[S[0]], 314: get[S[1]], 299: get[O[0]], 315: get[O[1]],
           300: u_top, 316: get[O[1]], 301: get[N[0]], 317: get[N[1]],
           302: get[T[0]], 318: get[T[1]], 303: get[E[0]], 319: get[E[1]],
           327: get[T[0]], 343: get[T[1]]}
    for t, data in new.items():
        off = FONT_TOP + (t - 288) * 32 if t < 336 else FONT_BOTTOM + (t - 336) * 32
        rom[off:off + 32] = data


def _open_top(o_top, n_top):
    """U's top half: O's, with N's first two rows (two posts instead of a bar)."""
    out = bytearray(o_top)
    for row in (0, 1):
        for plane in (row * 2, row * 2 + 1, 16 + row * 2, 16 + row * 2 + 1):
            out[plane] = n_top[plane]
    return bytes(out)


# ------------------------------------------------------------------ patching

def _hook(rom, site, new):
    bank, addr, old = site
    off = lorom(bank, addr)
    assert bytes(rom[off:off + len(old)]) == old, f"unexpected code at ${bank:02X}:{addr:04X}"
    rom[off:off + len(new)] = new


def apply(rom, log=print):
    code, labels = program()
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $12 isn't empty"
    rom[base:base + len(code)] = code
    assert CODE_ADDR + len(code) <= 0x9000, "the sound test's code runs into the visualizer's"
    for addr, table in zip((NAMES_ADDR, NAMES_BIG), names()):
        noff = lorom(CODE_BANK, addr)
        assert all(b == 0xFF for b in rom[noff:noff + len(table)]), "bank $12 name space isn't empty"
        rom[noff:noff + len(table)] = table
    tramp = lorom(0x00, TRAMPOLINE)
    assert all(b == 0xFF for b in rom[tramp:tramp + len(TRAMPOLINE_CODE)])
    rom[tramp:tramp + len(TRAMPOLINE_CODE)] = TRAMPOLINE_CODE

    def long(op, label):
        return bytes([op]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    _hook(rom, HOOK_FRAME, long(0x22, "frame"))                       # JSL frame
    _hook(rom, HOOK_START, long(0x5C, "start"))                       # JML start
    _hook(rom, HOOK_INIT, long(0x22, "init") + bytes([0x80, 0x0A]))   # JSL init / BRA $810A
    write_font(rom)
    log(f"sound test: title menu item 3, {len(TRACKS)} tracks; {len(code)} bytes of code at "
        f"${CODE_BANK:02X}:{CODE_ADDR:04X}")
