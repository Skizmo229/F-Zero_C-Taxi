"""The rival cars sit on the road instead of hovering over their shadows.

F-Zero draws every machine but the player's at its screen y $0C80, which $00:9D6F sets to its
ground y $0C60 minus a lift: $03:907E scales the machine's altitude $0BC1 by the distance
(the table at $08:EDE0 by 255 - ground y, times altitude * 2, high byte). The shadow
($00:C340) is drawn at the ground y, a little above it by distance ($0B:ECC2). On flat road
the altitude is the hover: 4 at rest, 5-7 (bobbing) while driving, so a near car floated 4-5
pixels over its shadow, which for a taxi with wheels looks wrong.

The altitude read in $03:907E ($908E: LDA $0BC1,x; BMI) now goes through `alt`, which takes
HOVER off it (never below 0), so on the road the lift is 0 and the car's wheels sit on its
shadow; off a jump plate the altitude climbs far above HOVER and the car still flies. A
negative altitude (falling off the course) is handed back unchanged, as the game did.
"""
from sound_test import assemble, lorom, _hook

CODE_BANK, CODE_ADDR = 0x13, 0xE000
HOVER = 7                       # the most the hover reached in Mesen on flat road
HOOK_ALT = (0x03, 0x908E, bytes.fromhex("bdc10b300b"))    # LDA $0BC1,x; BMI $909E
# The player's shadow isn't a sprite: it's window 1 (colour maths darkens the road inside it),
# which HDMA channel 2 sets every line from an indirect table the race start copies from
# $00:B1ED to $0DD0. Its last part is the shadow: 43 lines of "off", then 16 lines of an
# ellipse (x 105-150) from line 176, which left 8 pixels of shadow below the taxi's bottom
# edge (182). The 43 becomes 43 - PLAYER_SHADOW_UP, so the ellipse starts higher; its own last
# line turns the window off, so nothing is left below it.
PLAYER_SHADOW_UP = 4
SHADOW_TABLE = 0xB1ED                                     # bank $00
SHADOW_TEMPLATE = bytes.fromhex("13b2ee0a220e0eb2ee2ab0ee30b2ee2bb2ee90b4ee00")
SHADOW_COUNT = (0x00, SHADOW_TABLE + 15, bytes([0x2B]))   # the lines before the ellipse


def program():
    a = ["alt:", ("db", bytes.fromhex("bdc10b")),          # LDA $0BC1,x (as the game: abs, its DB)
         ("BMI", "neg"),
         ("SEC",), ("SBC", "imm", HOVER), ("BCS", "ok"), ("LDA", "imm", 0x00),
         "ok:", ("RTL",),
         # negative: return from $03:907E itself with the altitude, as its BMI did
         "neg:", ("PLA",), ("PLA",), ("PLA",), ("db", bytes.fromhex("bdc10b")), ("RTL",)]
    return assemble(a, CODE_ADDR, CODE_BANK)


def apply(rom, log=print):
    code, labels = program()
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    rom[base:base + len(code)] = code
    target = (CODE_BANK << 16 | labels["alt"]).to_bytes(3, "little")
    _hook(rom, HOOK_ALT, bytes([0x22]) + target + bytes([0xEA]))
    i = lorom(0x00, SHADOW_TABLE)
    assert bytes(rom[i:i + len(SHADOW_TEMPLATE)]) == SHADOW_TEMPLATE, "the race's window table"
    _hook(rom, SHADOW_COUNT, bytes([0x2B - PLAYER_SHADOW_UP]))
    log(f"grounded: rivals' hover ({HOVER}) taken off their lift; {len(code)} bytes at "
        f"${CODE_BANK:02X}:{CODE_ADDR:04X}")
