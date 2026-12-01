"""Practice mode's song picker: on practice's COURSE SELECT screen, left and right pick the
song the race plays (any of the six), its name shows under the course's, and it plays there
as a preview. Grand Prix keeps the course's own song (the title screen clears the choice).

How it fits into F-Zero (traced in Mesen):

* COURSE SELECT's frame ($00:8B14) silences the music every frame (STZ $46) and then draws
  PUSH SELECT (JSR $8B6C). Select and down step to the next course, up to the previous one
  ($53, 0-6, and the game's own course index $0AD8 follows it live); A, B or Start race.
  Left and right do nothing there, so they pick the song. The hook takes the place of
  STZ $46 / JSR $8B6C and ends by calling $8B6C itself: it pushes the address before an RTL
  byte in bank 0 ($00:8159) and jumps to $8B6C, whose RTS lands on that RTL, which returns
  to the hook's caller.
* Its text is sprites in the race HUD's 8x16 font (sound_test.GLYPHS), OAM entries 0-64 and
  120-127; the song's name goes in entries 65-92 (two 8x8 sprites a letter), under the
  course's name.
* The preview plays the song the way the sound test does: a frame of song 0, then the
  9-byte upload of its number to sound RAM $07FE (the sound test's trampoline at $00:FFA6)
  and song 6. Entering the screen is noticed by the frame counter ($51) jumping, so the
  song starts again after a race.
* The race: $00:F7E1 (JSR $F7E0 when a race starts, in every mode) reads the course's song
  from ROM $03:9E68 by $0AD8 and uploads stream 9 * n ($02:CB00 + 9n puts 8 + n in $07FE).
  The hook returns the picked song's 9 * n instead when there is a pick.
* Change the World is song 15, which no course uses: practice is the only place it plays.
  (It was the title's song 4 until 30 Nov 2026, and a race can't play song 4: the driver
  keeps the number it plays in $04 and treats sound effects differently while it is 0, 4 or
  5, the menus' songs, $1613. Inner Logic, the title's song now, isn't in this list for the
  same reason.)
* State: $7E:FFF0 the pick (0 = the course's own song, else its index + 1), $FFF1 the song
  previewing, $FFF2 the preview's step, $FFF3 the frame counter last seen. $7E:8000-$7F:2FFF
  stays zero through the title, practice and its races (Mesen WRAM dumps). Not $7E:1F8C-:
  the stack (from $1FFF down) reaches there and overwrote the pick.
"""
import sound_test as st
from sound_test import assemble, lorom, _hook

CODE_BANK, CODE_ADDR = 0x13, 0x9000
NAMES_ADDR = 0x9400                     # one 256-byte page of OAM entries per song

PICK, PLAYING, STEP, SEEN = 0x7EFFF0, 0x7EFFF1, 0x7EFFF2, 0x7EFFF3
CAB_FRAME = 0x3E8000                    # cab_demo.FRAME (COURSE SELECT's eighth entry)
COURSE = 0x7E0AD8                       # the game's course index on COURSE SELECT and after
SONG_TABLE_ROM = 0x039E68               # $03:9E68: course -> song - 8
RTL_BYTE = 0x8159                       # an RTL ($6B) in bank 0
DRAW_PROMPT = 0x8B6C                    # COURSE SELECT's PUSH SELECT
OAM_NAME = 0x0304                       # OAM buffer entry 65
NAME_ENTRIES = 28                       # 65-92
NAME_Y, NAME_PAL = 116, 3

# (song number played in a race, name); the order left and right step through
SONGS = [(8, "ALL I WANT"), (9, "THEM AND US"), (12, "TEN IN 2010"), (13, "WAY DOWN THE LINE"),
         (16, "DON'T PICK IT UP"), (15, "CHANGE THE WORLD")]
# the course table's values (song - 8) -> index in SONGS (aliases: 10 -> 12, 11 -> 16, 14 -> 13,
# 17 -> 13; 15 is Change the World's own)
N_TO_INDEX = [0, 1, 2, 4, 2, 3, 3, 5, 4, 3]

HOOK_SELECT = (0x00, 0x8B1D, bytes.fromhex("6446206c8b"))                 # STZ $46 / JSR $8B6C
HOOK_RACE = (0x00, 0xF7E3, bytes.fromhex("aed80abf689e030a0a0a7f689e03"))  # LDX / LDA,x / ASL x3 / ADC,x


def program():
    n = len(SONGS)
    a = []
    # --- COURSE SELECT, every frame, in place of STZ $46 / JSR $8B6C
    a += ["select:", ("PHP",), ("SEP", "imm", 0x30), ("PHB",), ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          # just came in (the frame counter jumped): start the preview again
          ("LDA", "long", SEEN), ("INC A",), ("CMP", "dp", 0x51), ("BEQ", "same"),
          ("LDA", "imm", 0x00), ("STA", "long", PLAYING), ("STA", "long", STEP),
          "same:", ("LDA", "dp", 0x51), ("STA", "long", SEEN),
          # the song shown: the pick, or the course's own
          ("LDA", "long", PICK), ("BNE", "picked"),
          ("LDA", "long", COURSE), ("TAX",), ("LDA", "longx", SONG_TABLE_ROM), ("TAX",),
          ("LDA", "longx", "n_to_index"), ("BRA", "shown"),
          "picked:", ("DEC A",),
          "shown:", ("TAX",),
          # left / right (new presses, $68 bits 1 and 0)
          ("LDA", "dp", 0x68), ("AND", "imm", 0x03), ("BEQ", "music"),
          ("LSR A",), ("BCS", "right"),
          ("TXA",), ("DEC A",), ("BPL", "store"), ("LDA", "imm", n - 1), ("BRA", "store"),
          "right:", ("TXA",), ("INC A",), ("CMP", "imm", n), ("BCC", "store"), ("LDA", "imm", 0x00),
          "store:", ("TAX",), ("INC A",), ("STA", "long", PICK),
          # the preview: a frame of silence, then upload the number and play song 6
          # (X: the index from here on; the upload code uses $0000-$0002, so it's kept on the
          # stack across the upload)
          "music:", ("LDA", "longx", "numbers"), ("CMP", "long", PLAYING), ("BEQ", "play"),
          ("LDA", "long", STEP), ("BNE", "upload"),
          ("LDA", "imm", 0x01), ("STA", "long", STEP), ("STZ", "dp", 0x46), ("BRA", "draw"),
          "upload:", ("PHX",), ("LDA", "longx", "nines"), ("JSL", "long", st.TRAMPOLINE), ("PLX",),
          ("LDA", "longx", "numbers"), ("STA", "long", PLAYING),
          ("LDA", "imm", 0x00), ("STA", "long", STEP),
          "play:", ("LDA", "imm", 0x06), ("STA", "dp", 0x46),
          # the name: its page of OAM entries into 65-92, all small and x < 256
          "draw:", ("TXA",), ("REP", "imm", 0x10), ("XBA",), ("LDA", "imm", 0x00), ("TAX",),
          ("LDY", "imm16", 0x0000),
          "copy:", ("LDA", "longx", CODE_BANK << 16 | NAMES_ADDR), ("STA", "absy", OAM_NAME),
          ("INX",), ("INY",), ("CPY", "imm16", NAME_ENTRIES * 4), ("BNE", "copy"),
          ("SEP", "imm", 0x10),
          ("LDA", "abs", 0x0410), ("AND", "imm", 0x03), ("STA", "abs", 0x0410)] + \
         [("STZ", "abs", 0x0411 + i) for i in range(6)] + \
         [("LDA", "abs", 0x0417), ("AND", "imm", 0xFC), ("STA", "abs", 0x0417),
          ("JSL", "long", CAB_FRAME),         # cab_demo.py: 8. CAB DEMO's name and racer
          ("PLB",), ("PLP",),
          # PUSH SELECT, as the code we replaced did, returning through an RTL in bank 0
          ("PEA", "abs", RTL_BYTE - 1), ("JML", "long", DRAW_PROMPT)]
    # --- a race starting, in place of LDX $0AD8 ... ADC $03:9E68,x: A = 9 * (song - 8)
    a += ["race:", ("LDA", "long", PICK), ("BEQ", "course"),
          ("DEC A",), ("TAX",), ("LDA", "longx", "nines"), ("RTL",),
          "course:", ("LDA", "long", COURSE), ("TAX",), ("LDA", "longx", SONG_TABLE_ROM),
          ("ASL A",), ("ASL A",), ("ASL A",), ("CLC",), ("ADC", "longx", SONG_TABLE_ROM), ("RTL",)]
    a += ["n_to_index:", ("db", bytes(N_TO_INDEX)),
          "numbers:", ("db", bytes(s for s, _ in SONGS)),
          "nines:", ("db", bytes(9 * (s - 8) for s, _ in SONGS))]
    return assemble(a, CODE_ADDR, CODE_BANK)


def name_page(name):
    """The song's name centred at NAME_Y, as OAM entries 65-92 (top and bottom half of each
    letter; spaces and the rest hidden at y = 240)."""
    x0 = (256 - 8 * len(name)) // 2
    out = bytearray()
    for i, c in enumerate(name):
        if c == " ":
            continue
        t, x = st.GLYPHS[c], x0 + 8 * i
        for dy, tt in st.glyph_halves(t):
            out += bytes([x, NAME_Y + dy, tt & 0xFF, 0x30 | NAME_PAL << 1 | tt >> 8])
    assert len(out) <= NAME_ENTRIES * 4, name
    out += bytes([0, 0xF0, 0, 0]) * ((NAME_ENTRIES * 4 - len(out)) // 4)
    return bytes(out) + b"\xff" * (256 - len(out))


def apply(rom, log=print):
    code, labels = program()
    base = lorom(CODE_BANK, CODE_ADDR)
    assert CODE_ADDR + len(code) <= NAMES_ADDR
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    rom[base:base + len(code)] = code
    pages = b"".join(name_page(name) for _, name in SONGS)
    noff = lorom(CODE_BANK, NAMES_ADDR)
    assert all(b == 0xFF for b in rom[noff:noff + len(pages)])
    rom[noff:noff + len(pages)] = pages
    assert rom[lorom(0x00, RTL_BYTE)] == 0x6B

    def long(op, label):
        return bytes([op]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    _hook(rom, HOOK_SELECT, long(0x22, "select") + b"\xea")                  # JSL select / NOP
    _hook(rom, HOOK_RACE, long(0x22, "race") + bytes([0x80, 0x08]) + b"\xea" * 8)   # JSL race / BRA
    log(f"practice: COURSE SELECT picks the song (left/right), {len(SONGS)} songs; "
        f"{len(code)} bytes of code at ${CODE_BANK:02X}:{CODE_ADDR:04X}")
