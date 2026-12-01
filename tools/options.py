"""OPTIONS on the title menu: GRAND PRIX / PRACTICE / OPTIONS, and OPTIONS opens a page with
SOUND TEST (and its track's name), SFX VOLUME and ENGINE. B goes back to the main menu.

ENGINE lowers the engines' pitch by 0-3 octaves (two by default, the user's choice) (left lowers it, right raises it; the slider's
four segments are full at the game's own pitch, one fewer per octave down). Each change
plays a second of the car select's engine rev at the new pitch. It applies to
every car's engine, the player's and the rivals', in races and on the car select; the
sound driver does it (sfx_volume.py: port 0 $F1-$F4, and the voices playing the engine
sample get their pitch shifted down). Like SFX VOLUME it holds until power-off.

How it fits the title menu (the game's own, $03:8127, with the items sound_test.py and
sfx_volume.py added):

* The game's cursor ($5A) still numbers the items 0 GRAND PRIX, 1 PRACTICE, 2 SOUND TEST,
  3 SFX VOLUME and now 4 ENGINE. PAGE ($7E:FFD2) says which page shows: on the main page
  item 2 is OPTIONS and the cursor runs 0-2; on the options page it runs 2-4.
* `early` runs at the start of each title frame (sound_test.py's frame calls it), before the
  menu reads the pad, and edits this frame's new presses ($67/$68): Start, A or B on OPTIONS
  opens the page (the game never sees it); on the page, B goes back (to OPTIONS), and Up on
  the first item and Select (which jumps to item 0) are dropped. The menu's bound
  ($03:814B: LDX #$03 ... DEX, in sfx_volume.py's version) comes from `bound`: 2 or 4.
  Left and right on ENGINE change the octave, with the menu's confirm sound.
* `late` runs at the end (after the sound test, the scopes, SFX VOLUME and the sedan's code
  have drawn): on the main page it puts GRAND PRIX and PRACTICE at rows 116 and 140 (the
  game's 104 and 128, 12 lower since 2026-11-30) and the (C) line back at 192, draws OPTIONS
  at 164 (the title font's own letters, 8x8 halves
  of its 16x16 pairs) in OAM 82-95, and hides the options page's sprites. On the options page
  it hides GRAND PRIX and PRACTICE and draws ENGINE in the (C) line's entries (38-49) and its
  slider in GRAND PRIX's (24-27, made 8x8), all hidden while the big scopes show. It sets
  the cursor's y table (CURSOR, read by sfx_volume.py's cursor code) for the page.
* The rev: the car select revs the engine through port 1 ($47, sent and cleared by the NMI):
  $80 + a level that climbs each frame, then $FE to stop it. After a change (and two
  frames for the driver to get the octave) `late` sends the first second of those levels
  (REV_LEVELS, traced in Mesen), then $FE; B cuts it short.
* Telling the driver: the octave goes in $46 as $F1 + octave for a few frames after a change
  and once a second (half a second off SFX VOLUME's), never over a token already there.
* The race HUD's font (the labels, the track's name and number) and the sliders use OBJ
  palettes 6 (and 7 when chosen), unused on the title once the menu is up: `late` sets
  their entries 1-3 in the palette buffer ($0500, which the title sends every frame) to a
  black shadow and the menu's palettes 1 and 2's greens. In palette 1 the HUD font's
  shadow (index 1) was white.
* State (WRAM $7E:FFD2-$FFDC, which the game never writes): PAGE, OCTAVE, frames left to
  send, "OP" once set up (the first title frame after power-on: WRAM up here isn't cleared),
  the cursor table (5 bytes), the rev's countdown. Setting up clears the countdown too:
  whatever power-on left there played a rev on the title.
"""
import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv
import sfx_volume as sfx

CODE_BANK, CODE_ADDR = 0x13, 0xF000
assert (CODE_BANK << 16 | CODE_ADDR) == st.OPT_EARLY and st.OPT_LATE == st.OPT_EARLY + 3
PAGE, OCTAVE, SENDN, MAGIC = st.OPT_PAGE, 0x7EFFD3, 0x7EFFD4, 0x7EFFD5
MAGIC_VALUE = b"OP"
CURSOR = sfx.CURSOR_Y           # 5 bytes, $7E:FFD7
assert CURSOR == MAGIC + 2
OCTAVES = sfx.OCTAVES
REV = 0x7EFFDC                  # the rev's countdown (frames)
REV_LEVELS = bytes.fromhex(     # port 1 on the car select, a frame each, as the car comes in
    "82848688 8a8c8e90 92949698 9a9c9ea0 a2a4a5a6 a7a8a9aa abacadae afb0b1b2"
    "b3b4b4b5 b5b6b6b7 b7b8b8b8 b8b9b9b9 b9bababa babbbbbb bbbcbcbc".replace(" ", ""))
REV_STOP, REV_DELAY = 0xFE, 2

MAIN_Y = [116, 140, 164]        # GRAND PRIX, PRACTICE, OPTIONS: the game's rows, 12 lower (2026-11-30)
OPTION_Y = [st.SOUND_TEST_Y, sfx.ROW_Y, 178]   # SOUND TEST, SFX VOLUME, ENGINE (items 2-4; 12 lower since 2026-12-01)
ENGINE_Y = OPTION_Y[2]
ENGINE_SLIDER = 4               # segments
ATTR, ATTR_LIT = 0x33, 0x35     # the menu's palette 1, and 2 for the blink ($00:8715)

# The main page's sprites as the game draws them (OAM entries 24-32, GRAND PRIX and PRACTICE;
# 38-50, the (C) line), at the game's rows: x, tile (low byte), attribute
GP = [(84, 0x20), (100, 0x22), (108, 0x23), (132, 0x26), (148, 0x28)]
PRACTICE = [(84, 0x26), (100, 0x40), (116, 0x42), (132, 0x44)]
COPYRIGHT = [(72, 0x07), (80, 0x08), (88, 0x09), (96, 0x0A), (104, 0x08), (112, 0x06), (120, 0x0B),
             (128, 0x16), (136, 0x17), (144, 0x18), (152, 0x19), (160, 0x1A), (168, 0x1B)]
COPYRIGHT_ATTR = 0x31
# OPTIONS: the title font's letters (tops; bottoms 16 tiles on), from GRAND PRIX, PRACTICE
# and SOUND TEST's pairs
FONT = {"O": 299, "P": 294, "T": 302, "I": 296, "N": 301, "S": 298}
OPTIONS_X = 84
ENGINE_X = sfx.LABEL_X

OAM = 0x0200
y_of = lambda e: OAM + 4 * e + 1
HOOK_BOUND = (0x03, 0x814B, bytes.fromhex("a203a4f2c00fd001ca"))   # LDX #3 (sfx_volume's) / LDY $F2 / CPY #$0F / BNE / DEX


def main_oam():
    """Entries 24-32 and 38-50 for the main page (two runs of OAM bytes)."""
    items = b"".join(bytes([x, MAIN_Y[0], t, ATTR]) for x, t in GP)
    items += b"".join(bytes([x, MAIN_Y[1], t, ATTR]) for x, t in PRACTICE)
    copy = b"".join(bytes([x, sfx.COPYRIGHT_Y, t, COPYRIGHT_ATTR]) for x, t in COPYRIGHT)
    return items, copy


def options_oam():
    """OPTIONS as 14 OAM entries (8x8 halves)."""
    out = bytearray()
    for i, c in enumerate("OPTIONS"):
        t, x = FONT[c], OPTIONS_X + 8 * i
        out += bytes([x, MAIN_Y[2], t & 0xFF, ATTR & 0xFE | t >> 8])
        out += bytes([x, MAIN_Y[2] + 8, (t + 16) & 0xFF, ATTR & 0xFE | (t + 16) >> 8])
    return bytes(out)


def engine_oam():
    """ENGINE as 12 OAM entries (the title menu's font, as SFX VOLUME's label)."""
    out = bytearray()
    for i, c in enumerate("ENGINE"):
        t, x = sfx.TITLE_FONT[c], ENGINE_X + 8 * i
        out += bytes([x, ENGINE_Y, t & 0xFF, sfx.TITLE_ATTR & 0xFE | t >> 8])
        out += bytes([x, ENGINE_Y + 8, (t + 16) & 0xFF, sfx.TITLE_ATTR & 0xFE | (t + 16) >> 8])
    return bytes(out)


def program():
    items, copy = main_oam()
    opts, eng = options_oam(), engine_oam()
    assert len(items) == 36 and len(copy) == 52 and len(opts) == 56 and len(eng) == 48
    a = [("JMP", "abs", "early"), ("JMP", "abs", "late")]

    def hide(entries):
        out = [("LDA", "imm", 0xF0)]
        return out + [("STA", "abs", y_of(e)) for e in entries]

    def copy_run(label, entry, n):
        lbl = f"c{label}{entry}"
        return [("LDX", "imm", 0x00),
                f"{lbl}:", ("LDA", "longx", label), ("STA", "absx", OAM + 4 * entry), ("INX",),
                ("CPX", "imm", n), ("BNE", lbl)]

    def tsb_blink(entry, n, item):
        lbl = f"b{entry}"
        return [("LDA", "dp", 0x5A), ("CMP", "imm", item), ("BNE", f"{lbl}x"),
                ("LDA", "dp", 0x51), ("AND", "imm", 0x04), ("BEQ", f"{lbl}x"),
                ("LDX", "imm", 0x00),
                f"{lbl}:", ("LDA", "absx", OAM + 4 * entry + 3), ("CLC",), ("ADC", "imm", 0x02),
                ("STA", "absx", OAM + 4 * entry + 3), ("INX",), ("INX",), ("INX",), ("INX",),
                ("CPX", "imm", 4 * n), ("BNE", lbl), f"{lbl}x:"]

    # --- early (8-bit, DB = 0): the state, the page's keys
    a += ["early:",
          ("LDA", "long", MAGIC), ("CMP", "imm", MAGIC_VALUE[0]), ("BNE", "init"),
          ("LDA", "long", MAGIC + 1), ("CMP", "imm", MAGIC_VALUE[1]), ("BEQ", "ready"),
          "init:", ("LDA", "imm", sfx.DEFAULT_OCTAVE), ("STA", "long", OCTAVE),
          ("LDA", "imm", 0x00), ("STA", "long", PAGE),
          ("STA", "long", REV),       # power-on's leftover here played a rev on the title (2026-12-01)
          ("LDA", "imm", 0x06), ("STA", "long", SENDN),
          ("LDA", "imm", MAGIC_VALUE[0]), ("STA", "long", MAGIC),
          ("LDA", "imm", MAGIC_VALUE[1]), ("STA", "long", MAGIC + 1),
          "ready:", ("LDA", "long", OCTAVE), ("CMP", "imm", OCTAVES), ("BCC", "ook"),
          ("LDA", "imm", sfx.DEFAULT_OCTAVE), ("STA", "long", OCTAVE),
          "ook:", ("LDA", "long", PAGE), ("CMP", "imm", 0x02), ("BCC", "pok"),
          ("LDA", "imm", 0x00), ("STA", "long", PAGE),
          "pok:", ("LDA", "long", PAGE), ("BEQ", "main"), ("JMP", "abs", "page")]
    # the main page: Start, A or B on OPTIONS opens the page
    a += ["main:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x02), ("BNE", "pend"),
          ("LDA", "dp", 0x67), ("BMI", "open"),
          ("LDA", "dp", 0x68), ("AND", "imm", 0x90), ("BEQ", "pend"),
          "open:", ("LDA", "imm", 0x01), ("STA", "long", PAGE),
          ("STZ", "dp", 0x67), ("STZ", "dp", 0x68), ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),
          ("JSL", "long", 0x03805B),                         # the menu's sound
          ("JMP", "abs", "etab")]
    # the options page: B back; no Up from its first item, no Select; ENGINE's left / right
    a += ["page:", ("STZ", "dp", 0xF0), ("STZ", "dp", 0xF1),          # no attract demo here
          ("LDA", "dp", 0x68), ("BPL", "nob"),
          ("LDA", "imm", 0x00), ("STA", "long", PAGE), ("STA", "long", st.VMODE),
          ("LDA", "imm", 0x02), ("STA", "dp", 0x5A),
          ("STZ", "dp", 0x67), ("STZ", "dp", 0x68),
          ("LDA", "long", REV), ("BEQ", "bnorev"), ("LDA", "imm", 0x01), ("STA", "long", REV),
          "bnorev:",
          ("JSL", "long", 0x03805B),
          ("BRA", "pend"),
          "nob:", ("AND", "imm", 0xDF), ("STA", "dp", 0x68),            # no Select
          ("LDA", "dp", 0x5A), ("CMP", "imm", 0x02), ("BNE", "nup"),
          ("LDA", "dp", 0x68), ("AND", "imm", 0xF7), ("STA", "dp", 0x68),   # no Up
          "nup:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x04), ("BNE", "pend"),
          ("LDA", "dp", 0x68), ("AND", "imm", 0x03), ("BEQ", "pend"),
          ("LSR A",), ("LDA", "long", OCTAVE), ("BCS", "oright"),
          ("CMP", "imm", OCTAVES - 1), ("BEQ", "pend"), ("INC A",), ("BRA", "oset"),
          "oright:", ("CMP", "imm", 0x00), ("BEQ", "pend"), ("DEC A",), ("BRA", "oset"),
          "pend:", ("JMP", "abs", "etab"),
          "oset:", ("STA", "long", OCTAVE), ("LDA", "imm", 0x06), ("STA", "long", SENDN),
          ("LDA", "imm", len(REV_LEVELS) + REV_DELAY + 1), ("STA", "long", REV)]   # the rev
    # the cursor's y for each item on this page (read by the menu's cursor code)
    a += ["etab:", ("LDX", "imm", 0x00), ("LDA", "long", PAGE), ("BEQ", "et0"), ("LDX", "imm", 0x05),
          "et0:", ("LDY", "imm", 0x00),
          "etl:", ("LDA", "longx", "ytab"), ("PHX",), ("TYX",), ("STA", "longx", CURSOR), ("PLX",),
          ("INX",), ("INY",), ("CPY", "imm", 0x05), ("BNE", "etl"),
          ("RTL",)]
    # --- bound (the menu's last item for the page; A kept)
    a += ["bound:", ("PHA",), ("LDA", "long", PAGE), ("BEQ", "bmain"),
          ("PLA",), ("LDX", "imm", 0x04), ("RTL",),
          "bmain:", ("PLA",), ("LDX", "imm", 0x02), ("RTL",)]
    # --- late (8-bit, DB = 0): the page's sprites
    # the rev: REV counts down; its last frame stops the engine
    a += ["late:", ("LDA", "long", REV), ("BEQ", "lnorev"), ("DEC A",), ("STA", "long", REV),
          ("BNE", "lrevon"), ("LDA", "imm", REV_STOP), ("STA", "dp", 0x47), ("BRA", "lnorev"),
          "lrevon:", ("CMP", "imm", len(REV_LEVELS) + 1), ("BCS", "lnorev"),
          ("EOR", "imm", 0xFF), ("SEC",), ("ADC", "imm", len(REV_LEVELS)), ("TAX",),   # 60 - REV
          ("LDA", "longx", "revtab"), ("STA", "dp", 0x47),
          "lnorev:",
          ("REP", "imm", 0x20)] + \
         [x for pal, src in ((6, 1), (7, 2)) for x in (
             ("LDA", "imm16", 0x0000), ("STA", "abs", 0x0500 + 2 * (128 + 16 * pal + 1)),
             ("LDA", "abs", 0x0500 + 2 * (128 + 16 * src + 2)), ("STA", "abs", 0x0500 + 2 * (128 + 16 * pal + 2)),
             ("LDA", "abs", 0x0500 + 2 * (128 + 16 * src + 3)), ("STA", "abs", 0x0500 + 2 * (128 + 16 * pal + 3)))] + \
         [("SEP", "imm", 0x20),
          ("LDA", "long", PAGE), ("BEQ", "lmain"), ("JMP", "abs", "lpage")]
    a += ["lmain:"] + copy_run("items", 24, 36) + copy_run("copy", 38, 52) + \
         copy_run("opts", 82, 56) + hide(range(96, 110)) + hide(range(53, 62)) + \
         hide(sfx.SLIDER_ENTRIES) + \
         [("LDA", "abs", 0x0406), ("ORA", "imm", 0xAA), ("STA", "abs", 0x0406),
          ("LDA", "abs", 0x0407), ("ORA", "imm", 0xAA), ("STA", "abs", 0x0407),
          ("LDA", "abs", 0x0408), ("ORA", "imm", 0x02), ("STA", "abs", 0x0408),
          # SFX VOLUME's label: in the logo's entries while the small scopes show
          ("LDA", "long", 0x7E0000 | sv.SHOWN), ("BEQ", "lnosc")] + hide(range(0, 18)) + \
         [("BRA", "lblink"), "lnosc:"] + hide(range(62, 80)) + \
         ["lblink:"] + tsb_blink(82, 14, 0x02) + [("JMP", "abs", "lcur")]
    a += ["lpage:", ("LDA", "long", 0x7E0000 | sv.VSHOWN), ("BEQ", "lshow")] + \
         hide(list(range(24, 33)) + list(range(38, 51))) + [("JMP", "abs", "lsend"),
          "lshow:"] + copy_run("eng", 38, 48) + hide([28, 29, 30, 31, 32, 50]) + \
         [("LDA", "abs", 0x0406), ("AND", "imm", 0x55), ("STA", "abs", 0x0406),   # 24-27 8x8
          ("LDA", "imm", ENGINE_SLIDER), ("SEC",), ("SBC", "long", OCTAVE), ("STA", "dp", 0x00)]
    for i in range(ENGINE_SLIDER):
        base = OAM + 4 * (24 + i)
        a += [("LDA", "imm", sfx.SLIDER_X + 8 * i), ("STA", "abs", base),
              ("LDA", "imm", ENGINE_Y + 4), ("STA", "abs", base + 1),
              ("LDA", "imm", sfx.SEG_EMPTY & 0xFF), ("LDX", "dp", 0x00), ("CPX", "imm", i + 1),
              ("BCC", f"s{i}"), ("LDA", "imm", sfx.SEG_FULL & 0xFF),
              f"s{i}:", ("STA", "abs", base + 2), ("LDA", "imm", sfx.TEXT_ATTR | 1), ("STA", "abs", base + 3)]
    a += [("STZ", "dp", 0x00)] + tsb_blink(38, 12, 0x04)
    # the cursor (not over the big scopes, where the menu hides)
    a += ["lcur:", ("LDA", "long", 0x7E0000 | sv.VSHOWN), ("BNE", "lsend"),
          ("LDX", "dp", 0x5A), ("LDA", "longx", CURSOR), ("STA", "abs", 0x02CD),
          ("CLC",), ("ADC", "imm", 0x08), ("STA", "abs", 0x02D1)]
    # tell the driver the octave
    a += ["lsend:", ("LDA", "long", SENDN), ("BNE", "lsnd"),
          ("LDA", "dp", 0x51), ("AND", "imm", 0x3F), ("CMP", "imm", 0x20), ("BNE", "ldone"),
          "lsnd:", ("LDA", "dp", 0x46), ("CMP", "imm", sfx.TOKEN), ("BCS", "ldone"),
          ("LDA", "long", st.STATE), ("BEQ", "lsok"), ("CMP", "imm", 0x02), ("BNE", "ldone"),
          "lsok:", ("LDA", "long", OCTAVE), ("CLC",), ("ADC", "imm", sfx.OCT_TOKEN), ("STA", "dp", 0x46),
          ("LDA", "long", SENDN), ("BEQ", "ldone"), ("DEC A",), ("STA", "long", SENDN),
          "ldone:", ("RTL",)]
    a += ["revtab:", ("db", REV_LEVELS),
          "ytab:", ("db", bytes(MAIN_Y + [MAIN_Y[2]] * 2 + [0] * 2 + OPTION_Y)),
          "items:", ("db", items), "copy:", ("db", copy), "opts:", ("db", opts), "eng:", ("db", eng)]
    return assemble(a, CODE_ADDR, CODE_BANK)


def apply(rom, log=print):
    code, labels = program()
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    assert CODE_ADDR + len(code) <= 0x10000
    rom[base:base + len(code)] = code
    jsl = bytes([0x22]) + (CODE_BANK << 16 | labels["bound"]).to_bytes(3, "little")
    _hook(rom, HOOK_BOUND, jsl + bytes([0xEA] * 5))
    log(f"options: title OPTIONS page (sound test, SFX volume, engine 0-{OCTAVES - 1} octaves "
        f"down); {len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}")
