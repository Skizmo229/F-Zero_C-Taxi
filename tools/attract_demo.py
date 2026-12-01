"""The title's attract demo: the taxi's own tiles back, and no sound effects.

* The car's tiles. A race start uploads the player's car to VRAM sprite tiles 160-255
  ($00:D20A: 3 KB from the car's bank, $F000). The attract demo doesn't: it uses what the
  boot sequence put there. But the title now draws the C-TAXI logo (ctaxi_logo.py, tiles
  160-223) and the sound test's scopes (160-255) over them, so the demo's car was a jumble
  of logo pieces (the jump view was right: it's uploaded on its own). Now the demo's start
  ($03:81D3, where the title's timer runs out) asks the NMI to upload the 3 KB again, from
  the same place $00:D20A takes it (bank $08 + $52), and has the logo upload itself again
  when the title comes back.
* Sound effects. For a few frames after the demo's start, the NMI puts SFX VOLUME's port 0
  value for "silent" ($E0, sfx_volume.py) in $46, which the game sends to the sound driver
  right after this hook ($00:8123 JSR $F883), every other frame with the title's song
  command (4, which the title had been sending; the demo keeps the title's music) in
  between, so $F883's AND #$8F never leaves a stray $80 to send. Back on the title, the
  menu sends the player's own level again (sfx_volume.SENDN) on its first frames.

* A different taxi each time it plays: the demo replays a recorded run, which only works
  with car 0's handling, so $52 (the car, which also picks the handling) stays 0 and only the
  looks change, in the car-select order (Axel, B.D. Joe, Gena, Gus): the race tiles and the
  jump view (uploaded with the tiles above, from bank $08 + car and $0E:E200 + 0x180 car),
  sprite palette 4 (the game's working copy at $0680 and base copy at $0780, which nothing
  rewrites during the demo; the next race start loads its own) and the driver's and the
  smoke's placement (their routines in banks $12/$13 read the car through GET_CAR, which
  answers the demo's car while the demo runs and $52 otherwise). The title's init clears the
  flag (sound_test.py).

The NMI: the stub at $00:FFB3 (JSR $8470 / JSL ... / RTS) now calls this module, which does
the above and then jumps on to sfx_volume's NMI (which calls the scopes').

State (WRAM, not cleared at power-on, hence the keys): $7E:FFFB = $A5 while the car's tiles
are to be uploaded ($A7 the bike's, $A9 while the upload runs: $7E:FFC4 its car, $FFC5 its
step, a few DMAs an NMI), $7E:FFFC frames left to send, $7E:FFFD = $C3 while that count holds,
$7E:FFE0 = $D7 during the demo, $FFE1 its car, $FFE2 the next demo's place in the order,
$FFE3 = $5C once that is set up.
"""
import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv
import sfx_volume as sfx

CODE_BANK, CODE_ADDR = 0x13, 0xB000
DEMO_ON, DEMO_CAR, DEMO_N, DEMO_N_KEY = st.ATTRACT_DEMO_ON, 0x7EFFE1, 0x7EFFE2, 0x7EFFE3
DEMO_ON_VALUE, DEMO_N_KEY_VALUE = 0xD7, 0x5C
ORDER = [0, 2, 1, 3]            # the car-select list: Axel, B.D. Joe, Gena, Gus
PALETTE = 0x0FCD80              # ROM $7CD80: sprite palette 4's colours, 0x20 per car
JUMP = 0x0EE200                 # the jump view, 0x180 per car: 0xC0 to tiles 128-133, 0xC0 to 144-149
# The car readers that run during a race (not only at its start), $52 -> GET_CAR:
CAR_READERS = [(0x12, 0xE14E), (0x13, 0x8A02)]   # the driver sprite, the tyre smoke
HOOK_START = (0x03, 0x81D3, bytes.fromhex("9ccf0d9ccb0d"))      # STZ $0DCF / STZ $0DCB
CARUP, MUTE, MUTE_KEY = 0x7EFFFB, 0x7EFFFC, 0x7EFFFD
CARUP_KEY, MUTE_KEY_VALUE = 0xA5, 0xC3
BIKE_KEY = 0xA7                 # CARUP: the same for the bike taxi (cab_demo.py's last lap)
BUSY_KEY = 0xA9                 # CARUP while an upload is under way
UP_CAR, UP_STEP = 0x7EFFC4, 0x7EFFC5    # its car (0-3, or UP_BIKE) and step
UP_BIKE = 4                     # the upload tables' entry for the bike (after the four taxis')
# An upload takes several NMIs, UPLOAD_BUDGET bytes at most each: in a race the game's own NMI
# work comes first, and a whole car (3 KB, then 1.5 KB of pieces) ran past the end of vblank,
# so its last tiles never reached VRAM (2026-12-01: the CAB DEMO's bike showed Gus's tail
# lights in its tiles 240-255).
UPLOAD_BUDGET = 0x300
MUTE_FRAMES = 8                 # $E0 on 4 of them
TITLE_SONG = 4
CAR_TILES, CAR_BYTES, CAR_VRAM = 0xF000, 0x0C00, 0x4A00



def upload_list(car):
    """A taxi's (or UP_BIKE, the bike's) race looks as DMAs, [(source, long address; VRAM word
    address; bytes)]: the race tiles (in UPLOAD_BUDGET parts), the jump view's two rows, the
    turn poses' pieces and the drift's tiles (taxi_gfx.PIECES, DRIFT_TILES)."""
    import taxi_gfx as tg
    import bike
    bank = bike.BANK if car == UP_BIKE else 0x08 + car
    out = [(bank << 16 | (CAR_TILES + k), CAR_VRAM + k // 2, min(UPLOAD_BUDGET, CAR_BYTES - k))
           for k in range(0, CAR_BYTES, UPLOAD_BUDGET)]
    jump = bike.JUMP if car == UP_BIKE else JUMP + 0x180 * car
    out += [(jump, 0x4000 + 16 * 128, 0xC0), (jump + 0xC0, 0x4000 + 16 * 144, 0xC0)]
    out += [(bank << 16 | src, 0x4000 + 16 * tile, 32 * n) for src, tile, n in tg.PIECES]
    drift = tg.DRIFT_TILES + 0x200 * (bike.DRIFT_INDEX if car == UP_BIKE else car)
    out += [(drift + 0x40 * i, 0x4000 + 16 * tile, 64) for i, tile in enumerate(tg.DRIFT_VRAM)]
    return out


def upload_steps():
    """-> [(first DMA, count)]: what each NMI of an upload sends (the same for every car)."""
    sizes = [n for _, _, n in upload_list(0)]
    assert all([n for _, _, n in upload_list(c)] == sizes for c in range(UP_BIKE + 1))
    steps, i = [], 0
    while i < len(sizes):
        j, total = i, 0
        while j < len(sizes) and total + sizes[j] <= UPLOAD_BUDGET:
            total += sizes[j]
            j += 1
        assert j > i
        steps.append((i, j - i))
        i = j
    return steps

def program(sfx_nmi):
    a = []
    # --- the demo's start (the title's frame; 8-bit A)
    a += ["start:", ("STZ", "abs", 0x0DCF), ("STZ", "abs", 0x0DCB),     # what the hook replaced
          ("PHP",), ("SEP", "imm", 0x20),
          ("LDA", "imm", CARUP_KEY), ("STA", "long", CARUP),
          ("LDA", "imm", MUTE_FRAMES), ("STA", "long", MUTE),
          ("LDA", "imm", MUTE_KEY_VALUE), ("STA", "long", MUTE_KEY),
          ("LDA", "imm", 0x06), ("STA", "long", sfx.SENDN),         # the level again on the title
          # this demo's taxi: the next in ORDER
          ("SEP", "imm", 0x30), ("PHB",), ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          ("LDA", "long", DEMO_N_KEY), ("CMP", "imm", DEMO_N_KEY_VALUE), ("BEQ", "nkok"),
          ("LDA", "imm", 0x00), ("STA", "long", DEMO_N),
          ("LDA", "imm", DEMO_N_KEY_VALUE), ("STA", "long", DEMO_N_KEY),
          "nkok:", ("LDA", "long", DEMO_N), ("AND", "imm", 0x03), ("TAX",),
          ("LDA", "longx", "order"), ("STA", "long", DEMO_CAR),
          ("INX",), ("TXA",), ("AND", "imm", 0x03), ("STA", "long", DEMO_N),
          ("LDA", "imm", DEMO_ON_VALUE), ("STA", "long", DEMO_ON),
          # its palette into both copies of sprite palette 4 (the working copy's colour 1 is 0)
          ("LDA", "long", DEMO_CAR), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",),
          ("TAX",), ("LDY", "imm", 0x00),
          "pal:", ("LDA", "longx", PALETTE), ("STA", "absy", 0x0680), ("STA", "absy", 0x0780),
          ("INX",), ("INY",), ("CPY", "imm", 0x20), ("BNE", "pal"),
          ("LDA", "imm", 0x00), ("STA", "abs", 0x0682), ("STA", "abs", 0x0683),
          ("PLB",), ("PLP",), ("RTL",),
          # GET_CAR (any register sizes; A only): the car whose looks to draw
          "getcar:", ("PHP",), ("SEP", "imm", 0x20),
          ("LDA", "long", DEMO_ON), ("CMP", "imm", DEMO_ON_VALUE), ("BNE", "gcreal"),
          ("LDA", "long", DEMO_CAR), ("PLP",), ("RTL",),
          "gcreal:", ("LDA", "long", 0x000052), ("PLP",), ("RTL",)]
    # --- the NMI (DB = 0, D = 0), before the game sends $46-$49 to the sound driver
    # An upload: CARUP_KEY (the car GET_CAR says) or BIKE_KEY starts it; each NMI then sends
    # its step's DMAs (16-bit words by DMA: source address, source bank, VRAM word address,
    # bytes) until the last.
    steps = upload_steps()
    a += ["nmi:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", CARUP), ("CMP", "imm", CARUP_KEY), ("BEQ", "uptaxi"),
          ("CMP", "imm", BIKE_KEY), ("BEQ", "upbike"),
          ("CMP", "imm", BUSY_KEY), ("BEQ", "upnext"),
          ("JMP", "abs", "nocar"),
          "uptaxi:", ("JSL", "long", "getcar"), ("AND", "imm", 0x03), ("BRA", "upgo"),
          "upbike:", ("LDA", "imm", UP_BIKE),
          "upgo:", ("STA", "long", UP_CAR), ("LDA", "imm", 0x00), ("STA", "long", UP_STEP),
          ("STA", "long", 0x7E0000 | sv.CT_OK), ("STA", "long", 0x7E0000 | sv.CTUP),
          ("LDA", "imm", BUSY_KEY), ("STA", "long", CARUP),
          # Y: the step's count; X: its first DMA's place in the tables
          "upnext:", ("LDA", "long", UP_STEP), ("TAX",), ("LDA", "longx", "up_cnt"), ("TAY",),
          ("LDA", "long", UP_CAR), ("TAX",), ("LDA", "longx", "up_base"), ("CLC",),
          ("ADC", "long", UP_STEP), ("ASL A",), ("TAX",),
          ("REP", "imm", 0x30), ("LDA", "longx", "up_off"), ("TAX",),
          "ploop:", ("SEP", "imm", 0x20), ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4320), ("LDA", "imm", 0x18), ("STA", "abs", 0x4321),
          ("REP", "imm", 0x20),
          ("LDA", "longx", "p_vram"), ("STA", "abs", 0x2116),
          ("LDA", "longx", "p_src"), ("STA", "abs", 0x4322),
          ("LDA", "longx", "p_bank"), ("STA", "abs", 0x4324),     # (and $4325, rewritten next)
          ("LDA", "longx", "p_size"), ("STA", "abs", 0x4325),
          ("SEP", "imm", 0x20), ("LDA", "imm", 0x04), ("STA", "abs", 0x420B), ("REP", "imm", 0x20),
          ("INX",), ("INX",), ("DEY",), ("BNE", "ploop"),
          ("SEP", "imm", 0x30),
          ("LDA", "long", UP_STEP), ("INC A",), ("STA", "long", UP_STEP),
          ("CMP", "imm", len(steps)), ("BNE", "nocar"),
          ("LDA", "imm", 0x00), ("STA", "long", CARUP)]
    a += [
          "nocar:", ("LDA", "long", MUTE_KEY), ("CMP", "imm", MUTE_KEY_VALUE), ("BNE", "nomute"),
          ("LDA", "long", MUTE), ("BEQ", "mdone"), ("CMP", "imm", MUTE_FRAMES + 1), ("BCS", "mdone"),
          ("DEC A",), ("STA", "long", MUTE), ("AND", "imm", 0x01), ("BEQ", "msong"),
          ("LDA", "imm", sfx.TOKEN), ("STA", "dp", 0x46), ("BRA", "nomute"),
          "msong:", ("LDA", "imm", TITLE_SONG), ("STA", "dp", 0x46),
          ("LDA", "long", MUTE), ("BNE", "nomute"),
          "mdone:", ("LDA", "imm", 0x00), ("STA", "long", MUTE_KEY),
          "nomute:", ("PLP",), ("JML", "long", sfx_nmi)]
    plist = [upload_list(c) for c in range(UP_BIKE + 1)]
    n = len(plist[0])
    word = lambda v: v.to_bytes(2, "little")
    assert 2 * len(steps) * len(plist) <= 256
    a += ["up_cnt:", ("db", bytes(k for _, k in steps)),
          "up_base:", ("db", bytes(len(steps) * c for c in range(len(plist)))),
          "up_off:", ("db", b"".join(word(2 * (n * c + first)) for c in range(len(plist)) for first, _ in steps)),
          "p_src:", ("db", b"".join(word(s & 0xFFFF) for p in plist for s, _, _ in p)),
          "p_bank:", ("db", b"".join(word(s >> 16) for p in plist for s, _, _ in p)),
          "p_vram:", ("db", b"".join(word(v) for p in plist for _, v, _ in p)),
          "p_size:", ("db", b"".join(word(n) for p in plist for _, _, n in p))]
    a += ["order:", ("db", bytes(ORDER))]
    return assemble(a, CODE_ADDR, CODE_BANK)


def apply(rom, log=print):
    # the NMI stub's JSL (sfx_volume's NMI) becomes this module's, which goes on to it
    soff = lorom(0x00, sv.NMI_STUB)
    assert bytes(rom[soff:soff + 4]) == bytes([0x20, 0x70, 0x84, 0x22])
    sfx_nmi = int.from_bytes(rom[soff + 4:soff + 7], "little")
    assert sfx_nmi >> 16 == sfx.CODE_BANK, hex(sfx_nmi)
    code, labels = program(sfx_nmi)
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    rom[base:base + len(code)] = code
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    start = CODE_BANK << 16 | labels["start"]
    _hook(rom, HOOK_START, bytes([0x22]) + start.to_bytes(3, "little") + bytes([0xEA, 0xEA]))
    getcar = (CODE_BANK << 16 | labels["getcar"]).to_bytes(3, "little")
    for bank, addr in CAR_READERS:                                  # LDA $000052 -> JSL getcar
        _hook(rom, (bank, addr, bytes.fromhex("af520000")), bytes([0x22]) + getcar)
    log(f"attract demo: a different taxi each time, its tiles, and no sound effects; {len(code)} bytes at "
        f"${CODE_BANK:02X}:{CODE_ADDR:04X}")
