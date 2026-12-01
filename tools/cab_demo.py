"""CAB DEMO: an eighth entry on practice's COURSE SELECT. It races Big Blue for the game's 5
laps with no rival and the traffic sedans on, and the player's cab changes at each lap line:
lap 1 Axel, lap 2 B.D. Joe, lap 3 Gena, lap 4 Gus, lap 5 the bike taxi (the user's requests,
2026-12-01: first 4 laps of taxis, then 5 with the bike last).

How it fits into F-Zero (traced in Mesen):

* The course list. COURSE SELECT steps $53 (0-6) at $00:8B4B (down/Select: INC, wrap 7 -> 0)
  and $00:8B57 (up: DEC, wrap -> 6), then asks for a redraw ($8B5F). Both now call this
  module: past the seventh course (or up from the first) comes CAB DEMO, shown as 8. CAB DEMO
  in the course name's sprites (OAM 44-64, the race HUD's font, as the game draws 2. BIG BLUE)
  while $53 says Big Blue (1), so the game's course index ($0AD8 = 0), map and song are Big
  Blue's. CABSEL ($7E:FFC8 = $CA) marks it; the title clears it (sound_test.py).
* The racer. On CAB DEMO, every COURSE SELECT frame (practice_music.py's hook calls FRAME)
  sets the car $52 to 0 (Axel), the rival $57 to 0 (NO RIVAL: $57 is the rival's car + 1) and
  clears the extra cars' flags (sedan, bike, Bie-Bar, Dinitial), so the race starts as Axel's.
  What was picked is saved on the way in and put back on the way out (SAVE).
* The traffic. A race's setup ($00:D474) gives Grand Prix 3 traffic cars ($1060 = 3) and
  practice ($58 = 1) none; in a CAB DEMO race the NMI keeps $1060 at 3.
* The cab. The lap counter $0D40 is $FF before the start line, 0 on lap 1, 1 on lap 2 ...
  In a CAB DEMO race ($58 = 1, $54 = 2) the NMI makes $52 the lap's cab (ORDER: the car
  numbers aren't in the car select's order, B.D. Joe is 2 and Gena 1) and, when that
  changes it, asks attract_demo.py's NMI upload for the cab's race tiles, jump view and turn
  pieces (CARUP = $A5; its GET_CAR answers $52 outside the demo) and copies the cab's colours
  into sprite palette 4 (the player's, whatever the car: $0680 and $0780). The handling tables, the
  driver's and the smoke's placement and the view banks read $52 as the race goes.
* The bike on lap 5: $52 = 0 with the bike's flag (sedan.BIKE) and HUE_ON set, as a bike race
  starts, and the upload from the bike's banks (CARUP = attract_demo.BIKE_KEY). The view
  banks, the drift tiles and the handling read the flag as the race goes; sedan.py's NMI keeps
  the bike's colours in palette 4; its race tiles have no driver sprite, Axel being drawn in.
* The laps are the game's own 5 (until 2026-12-01 the finish and FINAL LAP were hooked to
  make it 4, and the results hid lap 5's row).
* No records: the record routine ($02:C3CD, through $00:8772 from the results) returns at once
  in a CAB DEMO race: its time is five vehicles', not one's.
"""
import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv
import attract_demo
import sedan

CODE_BANK, CODE_ADDR = 0x3E, 0x8000       # (an empty bank)
FRAME, DOWN, UP = 0x3E8000, 0x3E8004, 0x3E8008   # the jump table (practice_music.py calls FRAME)
CABSEL, CABSEL_VALUE = 0x7EFFC8, 0xCA
SAVED, SAVED_VALUE = 0x7EFFC9, 0x5A
SAVE = 0x7EFFCA                          # 6 bytes: $52, $57, and the four extra cars' flags
EXTRA_FLAGS = [0x7EFFE4, 0x7EFFDF, 0x7EFFC0, 0x7EFFC2]    # sedan, bike, Bie-Bar, Dinitial
CARUP, CARUP_KEY = attract_demo.CARUP, attract_demo.CARUP_KEY   # attract_demo.py's upload request
BIKE_KEY = attract_demo.BIKE_KEY         # ... from the bike's banks
BIKE, BIKE_VALUE = sedan.BIKE, sedan.BIKE_VALUE
HUE_ON, HUE_ON_VALUE = sedan.HUE_ON, sedan.HUE_ON_VALUE
PALETTE = 0x0FCD80                       # ROM $7CD80: sprite palette 4's colours, 0x20 per car
LAPS = 0x7E0D40
ON_BIKE = 4
ORDER = [0, 2, 1, 3, ON_BIKE]            # lap 1-5's car ($52): Axel, B.D. Joe, Gena, Gus; the bike
MODE = 0x7E0058                          # 0 Grand Prix, else practice (and the attract demo)
SCREEN = 0x7E0054                        # 2 in a race
TRAFFIC = 0x7E1060                       # traffic cars allowed (Grand Prix: 3)
OAM = 0x0200                             # the game's OAM buffer (bank $7E, DB = 0)
NAME_FIRST, NAME_LAST = 44, 64           # the course name's entries
NAME_Y = 83
HOOK_DOWN = (0x00, 0x8B4B, bytes.fromhex("e653a553c907d00c64538008"))
HOOK_UP = (0x00, 0x8B57, bytes.fromhex("c6531004a9068553"))
HOOK_RECORD = (0x02, 0xC3CD, bytes.fromhex("08e230c210"))
RECORD_ON = 0x02C3D2


def name_entries():
    """8. CAB DEMO as OAM entries 44-64, as the game draws a course's number and name."""
    g = lambda c: st.GLYPHS[c] - 256
    out = [(84, NAME_Y, g("8")), (84, NAME_Y + 8, g("8") + 16), (92, NAME_Y + 8, 171)]   # 8 and .
    for i, c in enumerate("CAB DEMO"):
        if c != " ":
            x = 108 + 8 * i
            out += [(x, NAME_Y, g(c)), (x, NAME_Y + 8, g(c) + 16)]
    n = NAME_LAST - NAME_FIRST + 1
    assert len(out) <= n
    data = b"".join(bytes([x, y, t, 0x31]) for x, y, t in out)
    return data + bytes([0, 240, 0, 0]) * (n - len(out))


def program(next_nmi):
    a = ["jt:", ("JML", "long", "frame"), ("JML", "long", "down"), ("JML", "long", "up")]
    keep = [0x7E0052, 0x7E0057] + EXTRA_FLAGS
    # --- entering and leaving CAB DEMO (8-bit A): save what was picked / put it back
    a += ["enter:", ("LDA", "long", SAVED), ("CMP", "imm", SAVED_VALUE), ("BEQ", "entered")]
    for i, addr in enumerate(keep):
        a += [("LDA", "long", addr), ("STA", "long", SAVE + i)]
    a += [("LDA", "imm", SAVED_VALUE), ("STA", "long", SAVED),
          "entered:", ("LDA", "imm", CABSEL_VALUE), ("STA", "long", CABSEL), ("RTS",)]
    a += ["leave:", ("LDA", "imm", 0x00), ("STA", "long", CABSEL),
          ("LDA", "long", SAVED), ("CMP", "imm", SAVED_VALUE), ("BNE", "left")]
    for i, addr in enumerate(keep):
        a += [("LDA", "long", SAVE + i), ("STA", "long", addr)]
    a += [("LDA", "imm", 0x00), ("STA", "long", SAVED), "left:", ("RTS",)]
    # --- down / Select on COURSE SELECT (in place of INC $53 ... wrap at 7)
    a += ["down:", ("PHP",), ("SEP", "imm", 0x20),
          ("LDA", "long", CABSEL), ("CMP", "imm", CABSEL_VALUE), ("BNE", "dn1"),
          ("JSR", "abs", "leave"), ("LDA", "imm", 0x00), ("BRA", "set53"),
          "dn1:", ("LDA", "long", 0x7E0053), ("CMP", "imm", 0x06), ("BNE", "dn2"),
          ("JSR", "abs", "enter"), ("LDA", "imm", 0x01), ("BRA", "set53"),
          "dn2:", ("INC A",),
          "set53:", ("STA", "long", 0x7E0053), ("PLP",), ("RTL",)]
    # --- up (in place of DEC $53 ... wrap to 6)
    a += ["up:", ("PHP",), ("SEP", "imm", 0x20),
          ("LDA", "long", CABSEL), ("CMP", "imm", CABSEL_VALUE), ("BNE", "up1"),
          ("JSR", "abs", "leave"), ("LDA", "imm", 0x06), ("BRA", "set53"),
          "up1:", ("LDA", "long", 0x7E0053), ("BNE", "up2"),
          ("JSR", "abs", "enter"), ("LDA", "imm", 0x01), ("BRA", "set53"),
          "up2:", ("DEC A",), ("BRA", "set53")]
    # --- every COURSE SELECT frame (8-bit A and X, DB = 0): on CAB DEMO, Axel, no rival, no
    # extra car, and the name
    a += ["frame:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", CABSEL), ("CMP", "imm", CABSEL_VALUE), ("BNE", "fdone"),
          ("LDA", "imm", 0x00), ("STA", "long", 0x7E0052), ("STA", "long", 0x7E0057)] + \
         [("STA", "long", f) for f in EXTRA_FLAGS] + \
         [("LDX", "imm", 0x00),
          "fname:", ("LDA", "longx", "name"), ("STA", "absx", OAM + 4 * NAME_FIRST),
          ("INX",), ("CPX", "imm", 4 * (NAME_LAST - NAME_FIRST + 1)), ("BNE", "fname"),
          "fdone:", ("PLP",), ("RTL",)]
    # --- is this a CAB DEMO race? (8-bit A) -> Z set if so
    a += ["iscab:", ("LDA", "long", CABSEL), ("CMP", "imm", CABSEL_VALUE), ("BNE", "isno"),
          ("LDA", "long", MODE), ("BEQ", "isnot"), ("LDA", "imm", 0x00), ("RTS",),
          "isnot:", ("LDA", "imm", 0x01), "isno:", ("RTS",)]
    # --- the record routine's start (entered as a JSL: PHK / JSR $8772 / JML)
    a += ["record:", ("PHP",), ("SEP", "imm", 0x20), ("JSR", "abs", "iscab"), ("BNE", "recon"),
          ("PLP",), ("RTL",),
          "recon:", ("PLP",), ("PHP",), ("SEP", "imm", 0x30), ("REP", "imm", 0x10),
          ("JML", "long", RECORD_ON)]
    # --- the NMI (DB = 0, D = 0): in a CAB DEMO race, traffic and the lap's cab
    a += ["nmi:", ("PHP",), ("SEP", "imm", 0x30),
          ("JSR", "abs", "iscab"), ("BNE", "jdone"),
          ("LDA", "long", SCREEN), ("CMP", "imm", 0x02), ("BEQ", "nmirace"),
          "jdone:", ("JMP", "abs", "nmidone"),
          "nmirace:",
          ("LDA", "imm", 0x03), ("STA", "long", TRAFFIC),
          ("LDA", "long", LAPS), ("CMP", "imm", len(ORDER)), ("BCC", "lapok"),
          ("CMP", "imm", 0x80), ("BCS", "lap0"), ("LDA", "imm", len(ORDER) - 1), ("BRA", "lapok"),
          "lap0:", ("LDA", "imm", 0x00),
          "lapok:", ("TAX",), ("LDA", "longx", "order"), ("CMP", "imm", ON_BIKE), ("BNE", "wtaxi"),
          # the bike: as a bike race starts ($52 Axel's, its flag, the hue routine on), and the
          # upload from its banks
          ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BEQ", "jdone"),
          ("LDA", "imm", 0x00), ("STA", "long", 0x7E0052),
          ("LDA", "imm", BIKE_VALUE), ("STA", "long", BIKE),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", BIKE_KEY), ("STA", "long", CARUP), ("BRA", "jdone"),
          # a taxi (Y: its $52)
          "wtaxi:", ("TAY",),
          ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BEQ", "wswitch"),
          ("TYA",), ("CMP", "long", 0x7E0052), ("BEQ", "jdone"),
          "wswitch:", ("LDA", "imm", 0x00), ("STA", "long", BIKE),
          ("TYA",), ("STA", "long", 0x7E0052),
          ("LDA", "imm", CARUP_KEY), ("STA", "long", CARUP),
          # its colours into both copies of sprite palette 4, the player's whatever the car
          # (the working copy's colour 1 is 0), as attract_demo.py does
          ("LDA", "long", 0x7E0052), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",),
          ("TAX",), ("LDY", "imm", 0x00),
          "pal:", ("LDA", "longx", PALETTE), ("STA", "absy", 0x0680), ("STA", "absy", 0x0780),
          ("INX",), ("INY",), ("CPY", "imm", 0x20), ("BNE", "pal"),
          ("LDA", "imm", 0x00), ("STA", "abs", 0x0682), ("STA", "abs", 0x0683),
          "nmidone:", ("PLP",), ("JML", "long", next_nmi)]
    a += ["name:", ("db", name_entries()), "order:", ("db", bytes(ORDER))]
    return assemble(a, CODE_ADDR, CODE_BANK)


def apply(rom, log=print):
    soff = lorom(0x00, sv.NMI_STUB)
    assert bytes(rom[soff:soff + 4]) == bytes([0x20, 0x70, 0x84, 0x22])
    next_nmi = int.from_bytes(rom[soff + 4:soff + 7], "little")
    code, labels = program(next_nmi)
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $3E isn't free"
    rom[base:base + len(code)] = code
    assert CODE_BANK << 16 | labels["jt"] == FRAME
    long = lambda op, label: bytes([op]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    # down: JSL down / BRA $8B5F; up: JSL up / BRA $8B5F
    _hook(rom, HOOK_DOWN, b"\x22" + DOWN.to_bytes(3, "little") + b"\x80\x0e" + b"\xea" * 6)
    _hook(rom, HOOK_UP, b"\x22" + UP.to_bytes(3, "little") + b"\x80\x02" + b"\xea" * 2)
    _hook(rom, HOOK_RECORD, long(0x5C, "record") + b"\xea")
    log(f"cab demo: practice's COURSE SELECT 8. CAB DEMO (Big Blue, 5 laps, no rival, traffic, a "
        f"cab a lap, the bike last); {len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}")
