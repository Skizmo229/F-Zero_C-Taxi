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
are to be uploaded, $7E:FFFC frames left to send, $7E:FFFD = $C3 while that count holds,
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
PIECES_KEY = 0xA6               # CARUP's second step: the turn poses' pieces (the next NMI)
MUTE_FRAMES = 8                 # $E0 on 4 of them
TITLE_SONG = 4
CAR_TILES, CAR_BYTES, CAR_VRAM = 0xF000, 0x0C00, 0x4A00



def piece_list(car):
    """The turn poses' tiles for a taxi: [(source, long address; VRAM word address; bytes)]."""
    import taxi_gfx as tg
    bank = 0x08 + car
    out = [(bank << 16 | src, 0x4000 + 16 * tile, 32 * n) for src, tile, n in tg.PIECES]
    drift = tg.DRIFT_TILES + 0x200 * car
    out += [(drift + 0x40 * i, 0x4000 + 16 * tile, 64) for i, tile in enumerate(tg.DRIFT_VRAM)]
    return out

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
    a += ["nmi:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", CARUP), ("CMP", "imm", CARUP_KEY), ("BEQ", "car"),
          ("CMP", "imm", PIECES_KEY), ("BNE", "jnocar"), ("JMP", "abs", "pieces"),
          "jnocar:", ("JMP", "abs", "nocar"), "car:",
          ("LDA", "imm", PIECES_KEY), ("STA", "long", CARUP),
          ("LDA", "imm", 0x00),
          ("STA", "long", 0x7E0000 | sv.CT_OK), ("STA", "long", 0x7E0000 | sv.CTUP),
          ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", CAR_VRAM & 0xFF), ("STA", "abs", 0x2116),
          ("LDA", "imm", CAR_VRAM >> 8), ("STA", "abs", 0x2117),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4320), ("LDA", "imm", 0x18), ("STA", "abs", 0x4321),
          ("LDA", "imm", CAR_TILES & 0xFF), ("STA", "abs", 0x4322),
          ("LDA", "imm", CAR_TILES >> 8), ("STA", "abs", 0x4323),
          ("JSL", "long", "getcar"), ("AND", "imm", 0x03), ("PHA",),
          ("CLC",), ("ADC", "imm", 0x08), ("STA", "abs", 0x4324),
          ("LDA", "imm", CAR_BYTES & 0xFF), ("STA", "abs", 0x4325),
          ("LDA", "imm", CAR_BYTES >> 8), ("STA", "abs", 0x4326),
          ("LDA", "imm", 0x04), ("STA", "abs", 0x420B),
          # and its jump view: two rows of 6 tiles
          ("PLA",), ("ASL A",), ("TAX",)]
    for vram, off in ((0x4000 + 16 * 128, 0), (0x4000 + 16 * 144, 0xC0)):
        a += [("LDA", "imm", vram & 0xFF), ("STA", "abs", 0x2116),
              ("LDA", "imm", vram >> 8), ("STA", "abs", 0x2117),
              ("LDA", "longx", "jump_lo"), ("CLC",), ("ADC", "imm", off), ("STA", "abs", 0x4322),
              ("LDA", "longx", "jump_hi"), ("ADC", "imm", 0x00), ("STA", "abs", 0x4323),
              ("LDA", "imm", JUMP >> 16), ("STA", "abs", 0x4324),
              ("LDA", "imm", 0xC0), ("STA", "abs", 0x4325), ("STZ", "abs", 0x4326),
              ("LDA", "imm", 0x04), ("STA", "abs", 0x420B)]
    a += [("JMP", "abs", "nocar")]
    # the second step: the car bank's small pieces and the drift's tiles (taxi_gfx.PIECES and
    # DRIFT_TILES), which the turn poses use; a list of DMAs per car (16-bit words: source
    # address, source bank, VRAM word address, bytes)
    a += ["pieces:", ("LDA", "imm", 0x00), ("STA", "long", CARUP),
          ("JSL", "long", "getcar"), ("REP", "imm", 0x30), ("AND", "imm16", 0x0003), ("ASL A",),
          ("TAX",), ("LDA", "longx", "pstart"), ("TAX",), ("LDY", "imm16", len(piece_list(0))),
          "ploop:", ("SEP", "imm", 0x20), ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4320), ("LDA", "imm", 0x18), ("STA", "abs", 0x4321),
          ("REP", "imm", 0x20),
          ("LDA", "longx", "p_vram"), ("STA", "abs", 0x2116),
          ("LDA", "longx", "p_src"), ("STA", "abs", 0x4322),
          ("LDA", "longx", "p_bank"), ("STA", "abs", 0x4324),     # (and $4325, rewritten next)
          ("LDA", "longx", "p_size"), ("STA", "abs", 0x4325),
          ("SEP", "imm", 0x20), ("LDA", "imm", 0x04), ("STA", "abs", 0x420B), ("REP", "imm", 0x20),
          ("INX",), ("INX",), ("DEY",), ("BNE", "ploop"),
          ("SEP", "imm", 0x30)]
    a += [
          "nocar:", ("LDA", "long", MUTE_KEY), ("CMP", "imm", MUTE_KEY_VALUE), ("BNE", "nomute"),
          ("LDA", "long", MUTE), ("BEQ", "mdone"), ("CMP", "imm", MUTE_FRAMES + 1), ("BCS", "mdone"),
          ("DEC A",), ("STA", "long", MUTE), ("AND", "imm", 0x01), ("BEQ", "msong"),
          ("LDA", "imm", sfx.TOKEN), ("STA", "dp", 0x46), ("BRA", "nomute"),
          "msong:", ("LDA", "imm", TITLE_SONG), ("STA", "dp", 0x46),
          ("LDA", "long", MUTE), ("BNE", "nomute"),
          "mdone:", ("LDA", "imm", 0x00), ("STA", "long", MUTE_KEY),
          "nomute:", ("PLP",), ("JML", "long", sfx_nmi)]
    jumps = [(JUMP & 0xFFFF) + 0x180 * c for c in range(4)]
    plist = [piece_list(c) for c in range(4)]
    word = lambda v: v.to_bytes(2, "little")
    a += ["pstart:", ("db", b"".join(word(2 * len(plist[0]) * c) for c in range(4))),
          "p_src:", ("db", b"".join(word(s & 0xFFFF) for p in plist for s, _, _ in p)),
          "p_bank:", ("db", b"".join(word(s >> 16) for p in plist for s, _, _ in p)),
          "p_vram:", ("db", b"".join(word(v) for p in plist for _, v, _ in p)),
          "p_size:", ("db", b"".join(word(n) for p in plist for _, _, n in p))]
    a += ["order:", ("db", bytes(ORDER)),
          "jump_lo:", ("db", b"".join(bytes([j & 0xFF, 0]) for j in jumps)),
          "jump_hi:", ("db", b"".join(bytes([j >> 8, 0]) for j in jumps))]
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
