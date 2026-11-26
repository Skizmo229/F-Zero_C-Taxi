"""Live oscilloscopes for the sound test: while a track plays, the F-ZERO logo makes way for
five scrolling traces, one per music voice (bass, guitar root, guitar fifth, lead, drums).
The sound test's X button also brings up a screen of just the five traces, scaled full width
by Mode 7 (VMODE and the "big scopes" notes below).

Sound side (the SPC700 driver in sound RAM). The driver's idle loop ($082D, waiting for its
2 ms timer) gets a call to new code at $0770: when the CPU puts the request $FE on port 0
(only the sound test does, one frame in three while a track, or the title's theme with X's
views up, plays), it captures a burst of every music voice's output (spc_code below). Port 0 has no spare bit: the driver keeps the
whole command in $D4 and plays sound effects off bits 4-6 as they come on ($1EEA), and the
game sets every bit somewhere. $FE (bits 1-7 at once) is a value the game never sends, and
the driver never sees it either: where its tick reads port 0 ($08B9, call $092F) it now
calls $0770's neighbour, which hands on the last real command instead whenever port 0 reads
$FE. (The first version asked with bit 6, which the driver took as a sound effect 20 times a
second.)

Game side (65816, in bank $12, called from the sound test's frame hook):
* every other frame: clear the tile buffer (DMA from a zero byte in ROM to WRAM through
  $2180), sample the three ports 64 times about 45 us apart, and draw each voice's 64
  samples as a 64x16 trace, joined up column to column, in one bitplane so each trace has
  its own colour;
* the buffer ($7E:3000-$3BFF: cleared at boot and otherwise unused) is laid out like VRAM
  sprite tiles 160-255 (the player car's tiles, which every race start uploads again), two
  scopes to a 16-tile row pair, and the NMI uploads it in vblank (3 KB, about 18 of the 26
  scanlines left at that point) through DMA channel 2 (not one the title's HDMA uses);
* OAM entries 62-81 hold the scopes (4 16x16 sprites each); the logo (entries 0-23 and the
  TM, 37) is hidden while they show and put back after.
The NMI hook: $00:8110 JSR $8470 -> JSR $FFB3, a stub in the spare bytes after the
sound test's trampoline: JSR $8470 / JSL viz_nmi / RTS. It also applies the sound test's
background switch and the big scopes (VMODE, below).
"""
import ctaxi_logo
import taxi_gfx
import sound_test as st

# ------------------------------------------------------------------ sound driver (SPC700)

SPC_CODE = 0x0770           # free in sound RAM up to $07EF (constant at runtime)
SPC_LAST0, SPC_ARMED, SPC_TMP = 0x07ED, 0x07EE, 0x07EF
IDLE_CALL = 0x082D          # 3F 28 17 = call $1728
PORT0_CALL = 0x08B9         # 3F 2F 09 = call $092F with X = 0: port 0 -> $00, each tick
REQUEST = 0xFE              # the sound test's capture request on port 0


def spc_code():
    """The driver's idle loop runs once per 2 ms tick (the tick's work takes nearly all of
    it), far too seldom to stream a waveform. So it captures a burst instead: when the CPU's
    port 0 reads REQUEST and it hasn't answered this request yet, it reads all five music
    voices' OUTX 64 times in a row, about 115 cycles apart (an 8.8 kHz scope, 7 ms wide), and
    hands each set to the CPU as it goes: ports 1-3 = voices 0|1, 2|3, 4 (top 4 bits each),
    then port 0 = $80 + the sample's number, which the CPU waits for. Any other value re-arms
    it. And the tick's port 0 read goes through read0, which keeps REQUEST from the driver."""
    t = (SPC_TMP & 0xFF, SPC_TMP >> 8)
    a = (SPC_ARMED & 0xFF, SPC_ARMED >> 8)
    l0 = (SPC_LAST0 & 0xFF, SPC_LAST0 >> 8)

    def pair(v, port, second=True):
        b = bytearray([0x8F, (v << 4) | 9, 0xF2,             # mov $F2,#OUTX(v)
                       0xE4, 0xF3, 0x48, 0x80, 0x28, 0xF0])   # mov a,$F3 / eor #$80 / and #$F0
        if second:
            b += bytes([0xC5, *t,                             # mov !tmp,a
                        0x8F, ((v + 1) << 4) | 9, 0xF2,
                        0xE4, 0xF3, 0x48, 0x80, 0x9F, 0x28, 0x0F,   # ... / xcn a / and #$0F
                        0x05, *t])                            # or a,!tmp
        return b + bytes([0xC4, 0xF4 + port])                 # mov $F4+port,a

    body = pair(0, 1) + pair(2, 2) + pair(4, 3, second=False) + bytes([
        0x7D, 0x08, 0x80, 0xC4, 0xF4,                         # mov a,x / or a,#$80 / mov $F4,a
        0x3D, 0xC8, 0x40])                                    # inc x / cmp x,#$40
    loop_len = len(body) + 2
    code = bytearray([0x3F, 0x28, 0x17,                       # call $1728 (what it replaced)
                      0xE4, 0xF4, 0x68, REQUEST,              # mov a,$F4 / cmp #REQUEST
                      0xF0, 0x06,                             # beq request
                      0xE8, 0x01, 0xC5, *a, 0x6F,             # mov a,#1 / mov !armed,a / ret
                      # request:
                      0xE5, *a, 0xF0, 7 + loop_len,           # mov a,!armed / beq done
                      0xE8, 0x00, 0xC5, *a,                   # mov a,#0 / mov !armed,a
                      0xCD, 0x00])                            # mov x,#0
    code += body + bytes([0xD0, (-loop_len) & 0xFF])          # bne loop
    code += bytes([0x6F])                                     # done: ret
    read0 = SPC_CODE + len(code)
    code += bytes([0x3F, 0x2F, 0x09,                          # read0: call $092F (port 0 -> $00)
                   0xE4, 0x00, 0x68, REQUEST,                 # mov a,$00 / cmp #REQUEST
                   0xF0, 0x04,                                # beq req
                   0xC5, *l0, 0x6F,                           # mov !last0,a / ret
                   0xE5, *l0, 0xC4, 0x00, 0x6F])              # req: mov a,!last0 / mov $00,a / ret
    assert SPC_CODE + len(code) <= SPC_LAST0, len(code)
    return [(SPC_CODE, bytes(code)),
            (IDLE_CALL, bytes([0x3F, SPC_CODE & 0xFF, SPC_CODE >> 8])),
            (PORT0_CALL, bytes([0x3F, read0 & 0xFF, read0 >> 8]))]


# ------------------------------------------------------------------ game side (65816)

BANK, ORG = 0x12, 0x9000
ENTRY_FRAME, ENTRY_NMI, ENTRY_RESET = 0x9000, 0x9003, 0x9006   # JMPs at the top
NMI_HOOK = (0x00, 0x8110, bytes.fromhex("207084"))              # JSR $8470
NMI_STUB = 0xFFB3                                               # bank $00
# Lag frames: when the game's frame overruns, its NMI takes a short path ($00:812B) that
# skips $8110 (and so the hook) but still calls $8566, which writes the title's BG mode (1)
# and main screen (TM = $13 EOR $5F). Without this, the black and big-scope screens flash
# the title for that frame. The short path's JSR $8566 goes to a stub in the last 5 spare
# bytes of bank $00 (JSL lag / RTS); lag calls $8566 itself (returning through the RTL at
# $00:FFA9) and then puts back what the screen needs.
LAG_HOOK = (0x00, 0x812B, bytes.fromhex("206685"))              # JSR $8566
LAG_STUB = 0xFFBB                                               # bank $00, up to $FFBF
RTL_00 = 0xFFA9                                                 # an RTL in bank $00 (the trampoline's)

BUF = 0x3000                # $7E:3000, the image of VRAM sprite tiles 160-255
CLEAR = 0x0B00              # the part cleared before each drawing (all five scopes)
SAMPLES = 0x3B00            # offset 2816: the unused sixth scope's tiles, not cleared
TEMP = 0x3BC0               # likewise
YARR = 0x3900               # one scope's 64 heights (offset 2304, unused tiles; cleared first)
VRAM_WORD = 0x4A00          # sprite tile 160
PAR, DIRTY, SHOWN, HAVE = 0x1F84, 0x1F85, 0x1F86, 0x1F87
VMODE = 0x1F88              # X on SOUND TEST: 0 the menu, 1 no background, 2 the big scopes (sound_test.py)
VSHOWN, VEXIT, VMAP = 0x1F89, 0x1F8A, 0x1F8B    # big scopes up / just left / map to write
STATE = 0x1F81
# The title rewrites its main screen every frame at the start of the NMI ($00:8579: TM = $13,
# OBJ + BG1, the Mode 7 track, + BG2) and its colour maths at the IRQs (the sky is the HDMA's
# fixed-colour gradient added to the backdrop). This hook runs after those NMI writes, so
# while the background is off it overrides them for the frame: sprites only, and CGWSEL's
# "never do colour maths", which leaves the backdrop black.
TM_OFF, CGWSEL_OFF = 0x10, 0x30

# ---- the big scopes (VMODE 2): Mode 7 hardware scaling.
# The title's frame (traced in Mesen): the NMI sets Mode 1 for the sky, TM, colour maths, the
# Mode 7 centre and the HDMA enable ($5E -> $420C, read right after this hook; $5E is
# rewritten three times every NMI, so changing it here lasts one frame); IRQs at lines 18, 28,
# 47 (Mode 7 from there on) and 86; HDMA channels 1 and 4-7 write the Mode 7 scroll and matrix
# every line (the track's perspective), channel 3 the sky's fixed colour.
# The big scopes are each voice's trace at 32 columns x 16 levels (the small scopes draw
# every other of the 64 samples too), 8 bits a pixel, drawn into the same WRAM buffer and
# uploaded as 40 Mode 7 tiles that the title's track never shows (its map uses 58 of the 256;
# a race start or the title's own init reloads all 256, $00:A0E0). The Mode 7 map's corner,
# rows 118-127 x columns 124-127 (which the title's view never reaches either), points at
# them: one scope per two rows. While they're up, every NMI sets Mode 7 for the whole screen,
# BG1 + sprites, no colour maths, the HDMA's perspective off ($5E & $0D), "outside the map is
# transparent" (M7SEL $80; the title's own is $00, put back after), and a flat matrix that
# stretches the 32x80 corner over 256x200 lines: 8x across, 2.5x down.
VIZ_TILES = [22, 30, 38, 76, 84]    # each scope's 8 tiles (4 x 2): unused by the title's map
VIZ_ROW, VIZ_COL = 118, 124         # the map corner
VIZ_X0, VIZ_Y0 = VIZ_COL * 8, VIZ_ROW * 8     # centre = scroll = the corner's top left
VIZ_A, VIZ_D = 0x0020, 0x0066       # 1/8 across, 0.4 down (8.8 fixed point)
TITLE_M7SEL = 0x00
VYARR = 0x3A00              # a scope's 32 heights (past the big scopes' 2560 bytes of tiles)

# ---- the C-TAXI logo under F-ZERO (ctaxi_logo.py makes the sprites)
CT_OK, CTUP = 0x1F8C, 0x1F8D        # its tiles are in VRAM / the NMI should upload them
CT_TILES = 0xD000                   # bank $12: its tile rows (16 tiles each) for VRAM tile 160 on
CT_OAM = 0x0200 + 4 * 110           # OAM entries 110-123
CT_PAL = 0x0500 + 2 * (128 + 16 * 3)    # sprite palette 3 in the CGRAM copy at $0500
HISAVE = 0x3BE0             # the OAM high table ($0400-$0414) while the big scopes hide the rest

# per scope: (voice's port, high nibble?, palette, bitplane)
SCOPES = [(0, 1, 0, 1),     # bass         pink   (palette 0, colour 2)
          (0, 0, 2, 0),     # guitar root  mint   (palette 2, colour 1)
          (1, 1, 1, 1),     # guitar fifth green  (palette 1, colour 2)
          (1, 0, 1, 0),     # lead         white  (palette 1, colour 1)
          (2, 1, 2, 1)]     # drums        green  (palette 2, colour 2)
X0, Y0, STEP = 96, 10, 18   # screen position of the top scope


def scope_tile(s):
    return 160 + (s >> 1) * 32 + (s & 1) * 8


def tables():
    base = b"".join((((scope_tile(s) - 160) * 32) + SCOPES[s][3]).to_bytes(2, "little") for s in range(5))
    port = bytes(p for p, _, _, _ in SCOPES)
    hi = bytes(h for _, h, _, _ in SCOPES)
    coloff = b"".join(((x >> 3) * 32).to_bytes(2, "little") for x in range(64))
    rowoff = b"".join((((y >> 3) * 16 * 32) + (y & 7) * 2).to_bytes(2, "little") for y in range(16))
    mask = bytes(0xC0 >> (x & 7) for x in range(64))      # two pixels: drawn every other column
    x3 = bytes(x * 3 for x in range(64))
    oam = bytearray()
    for s, (_, _, pal, _) in enumerate(SCOPES):
        for k in range(4):
            oam += bytes([X0 + 16 * k, Y0 + STEP * s, (scope_tile(s) + 2 * k) & 0xFF, 0x30 | pal << 1])
    return base, port, hi, coloff, rowoff, mask, x3, bytes(oam)


def viz_colour(s):
    """The big scope's pixel value: the CGRAM entry its small scope shows (sprite palette
    `pal`, colour 1 or 2 by bitplane), which Mode 7's 8-bit pixels index directly."""
    _, _, pal, plane = SCOPES[s]
    return 128 + 16 * pal + (1 << plane)


def viz_tables():
    """Per column x (0-31) and row y (0-15) of a big scope's 4 x 2 tiles (64 bytes each, row by
    row), the byte offset; per scope its buffer offset and colour."""
    vcol = b"".join(((x >> 3) * 64 + (x & 7)).to_bytes(2, "little") for x in range(32))
    vrow = b"".join(((y >> 3) * 256 + (y & 7) * 8).to_bytes(2, "little") for y in range(16))
    vbase = b"".join((512 * s).to_bytes(2, "little") for s in range(5))
    vcolor = bytes(viz_colour(s) for s in range(5))
    return vcol, vrow, vbase, vcolor


def viz_map():
    """[(VRAM word address, 4 map bytes)] for the corner: scope s on rows 2s, 2s + 1."""
    out = []
    for r in range(10):
        s, ty = r >> 1, r & 1
        out.append(((VIZ_ROW + r) * 128 + VIZ_COL, bytes(VIZ_TILES[s] + ty * 4 + c for c in range(4))))
    return out


T_S, T_PORT, T_HI, T_X, T_PREV, T_Y, T_MASK, T_LO, T_HIB, T_TMP, T_IDX, T_END = (TEMP + i for i in range(12))
T_BASE, T_COL, T_HI2 = TEMP + 0x0C, TEMP + 0x0E, TEMP + 0x10
T_COLOR = TEMP + 0x12
OAM_SCOPES = 0x02F8         # entry 62


def program():
    base, port, hi, coloff, rowoff, mask, x3, oam = tables()
    ct_tiles, ct_oam, _ = ctaxi_logo.layout()
    CT_SIZE = len(ct_tiles)
    a = []
    a += [("JMP", "abs", "frame"), ("JMP", "abs", "nmi"), ("JMP", "abs", "reset")]
    # ---- every title frame (8-bit A/X/Y, DB = 0)
    a += ["frame:", ("PHP",), ("PHB",), ("SEP", "imm", 0x30), ("LDA", "imm", 0x7E), ("PHA",), ("PLB",),
          # on while a track plays, and for the title's own theme (state 0) once X has taken
          # the menu's background away or brought up the big scopes (the menu keeps the logo)
          ("LDA", "abs", STATE), ("CMP", "imm", 0x02), ("BEQ", "on"),
          ("LDA", "abs", STATE), ("BNE", "notitle"), ("LDA", "abs", VMODE), ("BNE", "on"),
          "notitle:", ("LDA", "abs", SHOWN), ("BNE", "off"), ("JMP", "abs", "fout"),
          "off:", ("JSR", "abs", "logo_show"), ("JSR", "abs", "scopes_hide"), ("STZ", "abs", SHOWN),
          ("JMP", "abs", "fout"),
          "on:", ("LDA", "abs", SHOWN), ("BNE", "shown"),
          ("JSR", "abs", "logo_hide"), ("LDA", "imm", 0x01), ("STA", "abs", SHOWN),
          "shown:", ("JSR", "abs", "scopes_show"),
          # A three-frame cycle, so each frame's share fits in a frame (the capture takes 7 ms,
          # drawing a scope about 4): PAR 0 takes in the capture asked for at the end of
          # PAR 2 (the sound test sets port 0 bit 6 then), clears and draws scope 0 (the bass,
          # the least ink), PAR 1 draws 1-2, PAR 2 draws 3-4 and has the NMI upload them.
          ("LDA", "abs", PAR), ("BNE", "p12"),
          ("REP", "imm", 0x10), ("JSR", "abs", "receive"), ("SEP", "imm", 0x30),
          ("BCS", "adv"), ("LDA", "imm", 0x01), ("STA", "abs", HAVE),
          ("REP", "imm", 0x10), ("JSR", "abs", "clear"),
          ("LDA", "imm", 0x00), ("STA", "abs", T_S), ("LDA", "imm", 0x01), ("STA", "abs", T_END),
          ("JSR", "abs", "plot"), ("SEP", "imm", 0x30), ("BRA", "adv"),
          "p12:", ("LDA", "abs", HAVE), ("BEQ", "adv"),
          ("LDA", "abs", PAR), ("CMP", "imm", 0x01), ("BNE", "p2"),
          ("REP", "imm", 0x10),
          ("LDA", "imm", 0x01), ("STA", "abs", T_S), ("LDA", "imm", 0x03), ("STA", "abs", T_END),
          ("JSR", "abs", "plot"), ("SEP", "imm", 0x30), ("BRA", "adv"),
          "p2:", ("REP", "imm", 0x10),
          ("LDA", "imm", 0x03), ("STA", "abs", T_S), ("LDA", "imm", 0x05), ("STA", "abs", T_END),
          ("JSR", "abs", "plot"), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x01), ("STA", "abs", DIRTY), ("STZ", "abs", HAVE),
          "adv:", ("LDA", "abs", PAR), ("INC A",), ("CMP", "imm", 0x03), ("BNE", "padv"),
          ("LDA", "imm", 0x00),
          "padv:", ("STA", "abs", PAR),
          # The big scopes (8-bit A/X/Y here). Going in: keep the OAM high table, clear the
          # buffer and have the NMI write the map corner and upload the (blank) tiles. While
          # up: every sprite but the track's name (82-109) gets X bit 8 (off screen; nothing
          # on the title sits at x >= 240). Coming out: the high table back, the logo or the
          # small scopes as the music has it, and M7SEL back (NMI).
          "fout:", ("LDA", "abs", VMODE), ("CMP", "imm", 0x02), ("BNE", "vnot"),
          ("LDA", "abs", VSHOWN), ("BNE", "vhide"),
          ("LDX", "imm", 0x00),
          "vsave:", ("LDA", "absx", 0x0400), ("STA", "absx", HISAVE), ("INX",), ("CPX", "imm", 21),
          ("BNE", "vsave"),
          ("LDA", "imm", 0x01), ("STA", "abs", VSHOWN), ("STA", "abs", VMAP), ("STA", "abs", DIRTY),
          ("JSR", "abs", "clear"),
          "vhide:", ("LDA", "imm", 0xFF)] + [("STA", "abs", 0x0400 + i) for i in range(20)] + [
          ("LDA", "abs", 0x0414), ("ORA", "imm", 0x0F), ("STA", "abs", 0x0414), ("BRA", "fret"),
          "vnot:", ("LDA", "abs", VSHOWN), ("BEQ", "fret"),
          ("LDX", "imm", 0x00),
          "vrest:", ("LDA", "absx", HISAVE), ("STA", "absx", 0x0400), ("INX",), ("CPX", "imm", 21),
          ("BNE", "vrest"),
          ("STZ", "abs", VSHOWN), ("LDA", "imm", 0x01), ("STA", "abs", VEXIT),
          ("JSR", "abs", "clear"),
          ("LDA", "abs", SHOWN), ("BEQ", "vlogo"), ("JSR", "abs", "logo_hide"), ("BRA", "fret"),
          "vlogo:", ("JSR", "abs", "logo_show"), ("JSR", "abs", "scopes_hide"),
          # The C-TAXI logo under F-ZERO (ctaxi_logo.py): its palette (3) into the CGRAM copy
          # the NMI sends every frame; shown with F-ZERO (no small or big scopes up), once its
          # tiles are in VRAM (the small scopes' uploads overwrite them; the NMI puts them back).
          "fret:", ("LDX", "imm", 31),
          "ctp:", ("LDA", "longx", "ct_pal"), ("STA", "absx", CT_PAL), ("DEX",), ("BPL", "ctp"),
          ("LDA", "abs", SHOWN), ("ORA", "abs", VSHOWN), ("BNE", "cthide"),
          ("LDA", "abs", CT_OK), ("BNE", "ctshow"),
          ("LDA", "imm", 0x01), ("STA", "abs", CTUP), ("BRA", "cthide"),
          "ctshow:", ("LDX", "imm", len(ct_oam) - 1),
          "cts:", ("LDA", "longx", "ct_oam"), ("STA", "absx", CT_OAM), ("DEX",), ("BPL", "cts"),
          ("BRA", "ctend"),
          "cthide:", ("LDA", "imm", 0xF0)] + [("STA", "abs", CT_OAM + 1 + 4 * k) for k in range(len(ct_oam) // 4)] + [
          "ctend:", ("PLB",), ("PLP",), ("RTL",)]
    # ---- NMI, after the game's own VRAM work (8-bit, DB = 0)
    # First, hide the taxi's driver sprite once it has been sent to OAM (only if that slot
    # holds him): the car routine shows him again every frame it draws the car, so he goes
    # when the car isn't drawn from its poses (the jump view, an explosion).
    dy, dt = taxi_gfx.DRIVER_OAM + 1, taxi_gfx.DRIVER_OAM + 2
    looks = [t for _, _, t in taxi_gfx.DRIVER_LOOKS.values()]
    a += ["nmi:", ("LDA", "abs", dt)]
    for k, t in enumerate(looks):
        a += [("CMP", "imm", t), ("BEQ", "dhide") if k < len(looks) - 1 else ("BNE", "dkeep")]
    a += ["dhide:", ("LDA", "imm", 0xE0), ("STA", "abs", dy),
          "dkeep:", ("LDA", "abs", VSHOWN), ("BEQ", "nviz"), ("JMP", "abs", "vnmi"),
          "nviz:", ("LDA", "abs", VEXIT), ("BEQ", "bgchk"),
          ("STZ", "abs", VEXIT), ("LDA", "imm", TITLE_M7SEL), ("STA", "abs", 0x211A),
          "bgchk:", ("LDA", "abs", VMODE), ("CMP", "imm", 0x01), ("BNE", "bgok"),
          ("LDA", "imm", TM_OFF), ("STA", "abs", 0x212C),
          ("LDA", "imm", CGWSEL_OFF), ("STA", "abs", 0x2130),
          "bgok:", ("LDA", "abs", DIRTY), ("BEQ", "ctchk"),
          ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", VRAM_WORD & 0xFF), ("STA", "abs", 0x2116),
          ("LDA", "imm", VRAM_WORD >> 8), ("STA", "abs", 0x2117),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4320), ("LDA", "imm", 0x18), ("STA", "abs", 0x4321),
          ("LDA", "imm", BUF & 0xFF), ("STA", "abs", 0x4322), ("LDA", "imm", BUF >> 8), ("STA", "abs", 0x4323),
          ("LDA", "imm", 0x7E), ("STA", "abs", 0x4324),
          ("LDA", "imm", 0x00), ("STA", "abs", 0x4325), ("LDA", "imm", 0x0C), ("STA", "abs", 0x4326),
          ("LDA", "imm", 0x04), ("STA", "abs", 0x420B),
          ("STZ", "abs", DIRTY), ("STZ", "abs", CT_OK), ("RTL",),   # tiles 160-255: the scopes now
          # the C-TAXI logo's tiles, from ROM (never in the same vblank as the scopes' upload)
          "ctchk:", ("LDA", "abs", CTUP), ("BEQ", "nout"), ("STZ", "abs", CTUP),
          ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
          ("LDA", "imm", VRAM_WORD & 0xFF), ("STA", "abs", 0x2116),
          ("LDA", "imm", VRAM_WORD >> 8), ("STA", "abs", 0x2117),
          ("LDA", "imm", 0x01), ("STA", "abs", 0x4320), ("LDA", "imm", 0x18), ("STA", "abs", 0x4321),
          ("LDA", "imm", CT_TILES & 0xFF), ("STA", "abs", 0x4322), ("LDA", "imm", CT_TILES >> 8),
          ("STA", "abs", 0x4323), ("LDA", "imm", BANK), ("STA", "abs", 0x4324),
          ("LDA", "imm", CT_SIZE & 0xFF), ("STA", "abs", 0x4325), ("LDA", "imm", CT_SIZE >> 8),
          ("STA", "abs", 0x4326),
          ("LDA", "imm", 0x04), ("STA", "abs", 0x420B),
          ("LDA", "imm", 0x01), ("STA", "abs", CT_OK),
          "nout:", ("RTL",)]
    # ---- the NMI's lag-frame path (8-bit, DB = 0): $8566 first, then this screen's needs
    # (CGWSEL, the Mode 7 registers and the HDMA enable aren't written on this path, so they
    # keep what the last full NMI set)
    a += ["lag:", ("PHK",), ("PEA", "abs", "lret_m1"), ("PEA", "abs", RTL_00 - 1), ("JML", "long", 0x008566),
          "lret:", ("LDA", "abs", VSHOWN), ("BEQ", "lnv"),
          ("LDA", "imm", 0x07), ("STA", "abs", 0x2105), ("LDA", "imm", 0x11), ("STA", "abs", 0x212C),
          ("RTL",),
          "lnv:", ("LDA", "abs", VMODE), ("CMP", "imm", 0x01), ("BNE", "lout"),
          ("LDA", "imm", TM_OFF), ("STA", "abs", 0x212C),
          "lout:", ("RTL",)]
    # ---- NMI while the big scopes are up: the screen's registers, every frame
    a += ["vnmi:", ("LDA", "imm", 0x07), ("STA", "abs", 0x2105),         # Mode 7 from the top
          ("LDA", "imm", 0x11), ("STA", "abs", 0x212C),                     # BG1 + sprites
          ("LDA", "imm", CGWSEL_OFF), ("STA", "abs", 0x2130),
          ("LDA", "imm", 0x80), ("STA", "abs", 0x211A)]                     # outside: transparent
    for reg, val in [(0x211B, VIZ_A), (0x211C, 0), (0x211D, 0), (0x211E, VIZ_D),
                     (0x211F, VIZ_X0), (0x2120, VIZ_Y0), (0x210D, VIZ_X0), (0x210E, VIZ_Y0)]:
        a += [("LDA", "imm", val & 0xFF), ("STA", "abs", reg), ("LDA", "imm", val >> 8), ("STA", "abs", reg)]
    a += [("LDA", "abs", 0x005E), ("AND", "imm", 0x0D), ("STA", "abs", 0x005E),   # no perspective HDMA
          ("LDA", "abs", VMAP), ("BNE", "vmap"), ("JMP", "abs", "vnm1"),
          "vmap:", ("STZ", "abs", VMAP),
          ("LDA", "imm", 0x00), ("STA", "abs", 0x2115)]                     # map: low bytes
    for addr, cells in viz_map():
        a += [("LDA", "imm", addr & 0xFF), ("STA", "abs", 0x2116), ("LDA", "imm", addr >> 8), ("STA", "abs", 0x2117)]
        for c in cells:
            a += [("LDA", "imm", c), ("STA", "abs", 0x2118)]
    a += ["vnm1:", ("LDA", "abs", DIRTY), ("BNE", "vup"), ("JMP", "abs", "vnout"),
          "vup:", ("STZ", "abs", DIRTY),
          ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),                     # tiles: high bytes
          ("LDA", "imm", 0x00), ("STA", "abs", 0x4320), ("LDA", "imm", 0x19), ("STA", "abs", 0x4321),
          ("LDA", "imm", 0x7E), ("STA", "abs", 0x4324)]
    for s, t in enumerate(VIZ_TILES):
        src, dst = BUF + 512 * s, t * 64
        a += [("LDA", "imm", dst & 0xFF), ("STA", "abs", 0x2116), ("LDA", "imm", dst >> 8), ("STA", "abs", 0x2117),
              ("LDA", "imm", src & 0xFF), ("STA", "abs", 0x4322), ("LDA", "imm", src >> 8), ("STA", "abs", 0x4323),
              ("LDA", "imm", 0x00), ("STA", "abs", 0x4325), ("LDA", "imm", 0x02), ("STA", "abs", 0x4326),
              ("LDA", "imm", 0x04), ("STA", "abs", 0x420B)]
    a += ["vnout:", ("RTL",)]
    # ---- title init: logo back, scopes away
    a += ["reset:", ("PHP",), ("SEP", "imm", 0x30), ("PHB",), ("LDA", "imm", 0x7E), ("PHA",), ("PLB",),
          ("JSR", "abs", "logo_show"), ("JSR", "abs", "scopes_hide"),
          ("STZ", "abs", SHOWN), ("STZ", "abs", DIRTY), ("STZ", "abs", PAR), ("STZ", "abs", HAVE),
          ("STZ", "abs", VMODE), ("STZ", "abs", VSHOWN), ("STZ", "abs", VEXIT), ("STZ", "abs", VMAP),
          ("STZ", "abs", CT_OK), ("STZ", "abs", CTUP),
          ("PLB",), ("PLP",), ("RTL",)]
    # ---- sprites (DB = $7E: abs reaches low RAM)
    a += ["logo_hide:", ("LDA", "imm", 0xFF)] + [("STA", "abs", 0x0400 + i) for i in range(6)] + \
         [("LDA", "imm", 0x0F), ("STA", "abs", 0x0409), ("RTS",)]
    a += ["logo_show:", ("LDA", "imm", 0xAA)] + [("STA", "abs", 0x0400 + i) for i in range(6)] + \
         [("LDA", "imm", 0x0B), ("STA", "abs", 0x0409), ("RTS",)]
    a += ["scopes_show:", ("LDX", "imm", 0x00),
          "so:", ("LDA", "longx", "oam"), ("STA", "absx", OAM_SCOPES), ("INX",), ("CPX", "imm", len(oam)),
          ("BNE", "so"),
          ("LDA", "abs", 0x040F), ("AND", "imm", 0x0F), ("ORA", "imm", 0xA0), ("STA", "abs", 0x040F),
          ("LDA", "imm", 0xAA)] + [("STA", "abs", 0x0410 + i) for i in range(4)] + \
         [("LDA", "abs", 0x0414), ("AND", "imm", 0xF0), ("ORA", "imm", 0x0A), ("STA", "abs", 0x0414), ("RTS",)]
    a += ["scopes_hide:", ("LDA", "abs", 0x040F), ("ORA", "imm", 0xF0), ("STA", "abs", 0x040F),
          ("LDA", "imm", 0xFF)] + [("STA", "abs", 0x0410 + i) for i in range(4)] + \
         [("LDA", "abs", 0x0414), ("ORA", "imm", 0x0F), ("STA", "abs", 0x0414), ("RTS",)]
    # ---- clear the buffer: DMA a zero byte from ROM into WRAM through $2180 (A 8-bit)
    a += ["clear:", ("LDA", "imm", BUF & 0xFF), ("STA", "long", 0x002181),
          ("LDA", "imm", BUF >> 8), ("STA", "long", 0x002182), ("LDA", "imm", 0x00), ("STA", "long", 0x002183),
          ("LDA", "imm", 0x08), ("STA", "long", 0x004320), ("LDA", "imm", 0x80), ("STA", "long", 0x004321),
          ("LDA", "imm", "zero_lo"), ("STA", "long", 0x004322), ("LDA", "imm", "zero_hi"),
          ("STA", "long", 0x004323), ("LDA", "imm", BANK), ("STA", "long", 0x004324),
          ("LDA", "imm", CLEAR & 0xFF), ("STA", "long", 0x004325),
          ("LDA", "imm", CLEAR >> 8), ("STA", "long", 0x004326),
          ("LDA", "imm", 0x04), ("STA", "long", 0x00420B), ("RTS",)]
    # ---- take in a capture: each time port 0 shows $80 + n, ports 1-3 hold sample n; done at
    # n = 63, or carry set if the driver goes quiet (A 8-bit, X/Y 16-bit)
    a += ["receive:", ("LDY", "imm16", 0x0A00),
          "rw:", ("LDA", "long", 0x002140), ("STA", "abs", T_IDX), ("AND", "imm", 0xC0),
          ("CMP", "imm", 0x80), ("BNE", "rn"),
          ("LDA", "abs", T_IDX), ("AND", "imm", 0x3F), ("STA", "abs", T_TMP), ("ASL A",), ("CLC",),
          ("ADC", "abs", T_TMP), ("REP", "imm", 0x20), ("AND", "imm16", 0x00FF), ("TAX",),
          ("SEP", "imm", 0x20),
          ("LDA", "long", 0x002141), ("STA", "absx", SAMPLES),
          ("LDA", "long", 0x002142), ("STA", "absx", SAMPLES + 1),
          ("LDA", "long", 0x002143), ("STA", "absx", SAMPLES + 2),
          ("LDA", "abs", T_TMP), ("CMP", "imm", 0x3F), ("BEQ", "rd"),
          ("LDY", "imm16", 0x0100),
          "rn:", ("DEY",), ("BNE", "rw"),
          ("SEC",), ("RTS",),
          "rd:", ("CLC",), ("RTS",)]
    # ---- draw the five traces (A 8-bit, X/Y 16-bit). Per scope: unpack its 64 samples to
    # heights (0 = top) in YARR, then per column OR the column's bit into each row from the
    # previous height to this one: 2 bytes a row down the bitplane, 498 from row 7 to row 8
    # (the tile 16 tiles on, in the VRAM image).
    a += ["plot:",                          # scopes T_S up to (not including) T_END
          ("LDA", "abs", VSHOWN), ("BEQ", "ps"), ("JMP", "abs", "vps"),
          "ps:", ("REP", "imm", 0x20), ("LDA", "abs", T_S), ("AND", "imm16", 0x00FF), ("TAX",),
          ("ASL A",), ("TAY",), ("SEP", "imm", 0x20),
          ("LDA", "longx", "t_hi"), ("STA", "abs", T_HI), ("LDA", "longx", "t_port"),
          ("TYX",), ("REP", "imm", 0x20), ("AND", "imm16", 0x00FF), ("PHA",),
          ("LDA", "longx", "t_base"), ("STA", "abs", T_BASE),
          ("PLX",), ("SEP", "imm", 0x20), ("LDY", "imm16", 0x0000),
          ("LDA", "abs", T_HI), ("BEQ", "unlo"),
          "unhi:", ("LDA", "absx", SAMPLES), ("LSR A",), ("LSR A",), ("LSR A",), ("LSR A",),
          ("EOR", "imm", 0x0F), ("STA", "absy", YARR), ("INX",), ("INX",), ("INX",), ("INY",),
          ("CPY", "imm16", 64), ("BNE", "unhi"), ("BRA", "cols"),
          "unlo:", ("LDA", "absx", SAMPLES), ("AND", "imm", 0x0F),
          ("EOR", "imm", 0x0F), ("STA", "absy", YARR), ("INX",), ("INX",), ("INX",), ("INY",),
          ("CPY", "imm16", 64), ("BNE", "unlo"),
          "cols:", ("STZ", "abs", T_X), ("LDA", "abs", YARR), ("STA", "abs", T_PREV),
          "col:", ("REP", "imm", 0x20), ("LDA", "abs", T_X), ("AND", "imm16", 0x00FF), ("TAX",),
          ("SEP", "imm", 0x20), ("LDA", "longx", "t_mask"), ("STA", "abs", T_MASK),
          ("LDA", "absx", YARR), ("STA", "abs", T_Y),
          ("CMP", "abs", T_PREV), ("BCC", "ylt"),
          ("LDA", "abs", T_PREV), ("STA", "abs", T_LO), ("LDA", "abs", T_Y), ("STA", "abs", T_HIB), ("BRA", "span"),
          "ylt:", ("STA", "abs", T_LO), ("LDA", "abs", T_PREV), ("STA", "abs", T_HIB),
          "span:", ("REP", "imm", 0x20), ("TXA",), ("ASL A",), ("TAX",), ("LDA", "longx", "t_col"),
          ("CLC",), ("ADC", "abs", T_BASE), ("STA", "abs", T_COL),
          ("LDA", "abs", T_LO), ("AND", "imm16", 0x00FF), ("TAY",), ("ASL A",), ("TAX",),
          ("LDA", "longx", "t_row"), ("CLC",), ("ADC", "abs", T_COL), ("TAX",),
          ("LDA", "abs", T_HIB), ("AND", "imm16", 0x00FF), ("STA", "abs", T_HI2),
          ("SEP", "imm", 0x20),
          "sp:", ("LDA", "absx", BUF), ("ORA", "abs", T_MASK), ("STA", "absx", BUF),
          ("CPY", "imm16", 7), ("BNE", "two"),
          ("REP", "imm", 0x20), ("TXA",), ("CLC",), ("ADC", "imm16", 498), ("TAX",), ("SEP", "imm", 0x20),
          ("BRA", "nx"),
          "two:", ("INX",), ("INX",),
          "nx:", ("INY",), ("CPY", "abs", T_HI2), ("BCC", "sp"), ("BEQ", "sp"),
          ("LDA", "abs", T_Y), ("STA", "abs", T_PREV),
          ("INC", "abs", T_X), ("INC", "abs", T_X),            # every other sample, 2 pixels wide
          ("LDA", "abs", T_X), ("CMP", "imm", 64), ("BEQ", "nexts"), ("JMP", "abs", "col"),
          "nexts:", ("INC", "abs", T_S), ("LDA", "abs", T_S), ("CMP", "abs", T_END), ("BEQ", "pdone"),
          ("JMP", "abs", "ps"),
          "pdone:", ("RTS",)]
    # ---- the big scopes' version (A 8-bit, X/Y 16-bit): 32 heights (every other sample) to
    # VYARR, then per column store the scope's colour from the previous height to this one:
    # 8 bytes a row down a tile, 200 from row 7 to row 8 (the tile 4 on).
    vcol, vrow, vbase, vcolor = viz_tables()
    a += ["vps:", ("REP", "imm", 0x20), ("LDA", "abs", T_S), ("AND", "imm16", 0x00FF), ("TAX",),
          ("ASL A",), ("TAY",), ("SEP", "imm", 0x20),
          ("LDA", "longx", "t_hi"), ("STA", "abs", T_HI),
          ("LDA", "longx", "t_vcolor"), ("STA", "abs", T_COLOR),
          ("LDA", "longx", "t_port"),
          ("TYX",), ("REP", "imm", 0x20), ("AND", "imm16", 0x00FF), ("PHA",),
          ("LDA", "longx", "t_vbase"), ("STA", "abs", T_BASE),
          ("PLX",), ("SEP", "imm", 0x20), ("LDY", "imm16", 0x0000),
          ("LDA", "abs", T_HI), ("BEQ", "vunlo"),
          "vunhi:", ("LDA", "absx", SAMPLES), ("LSR A",), ("LSR A",), ("LSR A",), ("LSR A",),
          ("EOR", "imm", 0x0F), ("STA", "absy", VYARR)] + [("INX",)] * 6 + [("INY",),
          ("CPY", "imm16", 32), ("BNE", "vunhi"), ("BRA", "vcols"),
          "vunlo:", ("LDA", "absx", SAMPLES), ("AND", "imm", 0x0F),
          ("EOR", "imm", 0x0F), ("STA", "absy", VYARR)] + [("INX",)] * 6 + [("INY",),
          ("CPY", "imm16", 32), ("BNE", "vunlo"),
          "vcols:", ("STZ", "abs", T_X), ("LDA", "abs", VYARR), ("STA", "abs", T_PREV),
          "vcol:", ("REP", "imm", 0x20), ("LDA", "abs", T_X), ("AND", "imm16", 0x00FF), ("TAX",),
          ("SEP", "imm", 0x20), ("LDA", "absx", VYARR), ("STA", "abs", T_Y),
          ("CMP", "abs", T_PREV), ("BCC", "vlt"),
          ("LDA", "abs", T_PREV), ("STA", "abs", T_LO), ("LDA", "abs", T_Y), ("STA", "abs", T_HIB), ("BRA", "vspan"),
          "vlt:", ("STA", "abs", T_LO), ("LDA", "abs", T_PREV), ("STA", "abs", T_HIB),
          "vspan:", ("REP", "imm", 0x20), ("TXA",), ("ASL A",), ("TAX",), ("LDA", "longx", "t_vcol"),
          ("CLC",), ("ADC", "abs", T_BASE), ("STA", "abs", T_COL),
          ("LDA", "abs", T_LO), ("AND", "imm16", 0x00FF), ("TAY",), ("ASL A",), ("TAX",),
          ("LDA", "longx", "t_vrow"), ("CLC",), ("ADC", "abs", T_COL), ("TAX",),
          ("LDA", "abs", T_HIB), ("AND", "imm16", 0x00FF), ("STA", "abs", T_HI2),
          ("SEP", "imm", 0x20),
          "vsp:", ("LDA", "abs", T_COLOR), ("STA", "absx", BUF),
          ("REP", "imm", 0x20), ("TXA",),
          ("CPY", "imm16", 7), ("BNE", "v8"),
          ("CLC",), ("ADC", "imm16", 200), ("BRA", "vadd"),
          "v8:", ("CLC",), ("ADC", "imm16", 8),
          "vadd:", ("TAX",), ("SEP", "imm", 0x20),
          ("INY",), ("CPY", "abs", T_HI2), ("BCC", "vsp"), ("BEQ", "vsp"),
          ("LDA", "abs", T_Y), ("STA", "abs", T_PREV),
          ("INC", "abs", T_X), ("LDA", "abs", T_X), ("CMP", "imm", 32), ("BEQ", "vnexts"), ("JMP", "abs", "vcol"),
          "vnexts:", ("INC", "abs", T_S), ("LDA", "abs", T_S), ("CMP", "abs", T_END), ("BEQ", "vpdone"),
          ("JMP", "abs", "vps"),
          "vpdone:", ("RTS",)]
    a += ["ct_pal:", ("db", ctaxi_logo.palette()), "ct_oam:", ("db", ct_oam)]
    a += ["t_vcol:", ("db", vcol), "t_vrow:", ("db", vrow), "t_vbase:", ("db", vbase),
          "t_vcolor:", ("db", vcolor)]
    a += ["t_base:", ("db", base), "t_port:", ("db", port), "t_hi:", ("db", hi),
          "t_col:", ("db", coloff), "t_row:", ("db", rowoff), "t_mask:", ("db", mask),
          "t_x3:", ("db", x3), "oam:", ("db", oam), "zero:", ("db", b"\0")]
    # zero byte address for the DMA, resolved in two passes
    code, labels = st.assemble(a, ORG, BANK, extra={"zero_lo": lambda L: L["zero"] & 0xFF,
                                                    "zero_hi": lambda L: L["zero"] >> 8,
                                                    "lret_m1": lambda L: L["lret"] - 1})
    return code, labels


def nmi_stub(labels):
    target = BANK << 16 | labels["nmi"]
    return bytes([0x20, 0x70, 0x84,                 # JSR $8470 (what $8110 did)
                  0x22]) + target.to_bytes(3, "little") + bytes([0x60])   # JSL nmi / RTS


# ------------------------------------------------------------------ patching

def apply(rom, log=print):
    import build
    code, labels = program()
    off = st.lorom(BANK, ORG)
    assert all(b == 0xFF for b in rom[off:off + len(code)]), "bank $12 space for the visualizer isn't empty"
    rom[off:off + len(code)] = code
    stub = nmi_stub(labels)
    soff = st.lorom(0x00, NMI_STUB)
    assert all(b == 0xFF for b in rom[soff:soff + len(stub)])
    rom[soff:soff + len(stub)] = stub
    st._hook(rom, NMI_HOOK, bytes([0x20, NMI_STUB & 0xFF, NMI_STUB >> 8]))
    assert rom[st.lorom(0x00, RTL_00)] == 0x6B, "no RTL at $00:FFA9"
    lstub = bytes([0x22]) + (BANK << 16 | labels["lag"]).to_bytes(3, "little") + bytes([0x60])
    loff = st.lorom(0x00, LAG_STUB)
    assert loff + len(lstub) <= st.lorom(0x00, 0xFFC0) and all(b == 0xFF for b in rom[loff:loff + len(lstub)])
    rom[loff:loff + len(lstub)] = lstub
    st._hook(rom, LAG_HOOK, bytes([0x20, LAG_STUB & 0xFF, LAG_STUB >> 8]))
    ct_tiles, _, (w, h, x0) = ctaxi_logo.layout()
    coff = st.lorom(BANK, CT_TILES)
    assert all(b == 0xFF for b in rom[coff:coff + len(ct_tiles)]), "bank $12 space for C-TAXI isn't empty"
    rom[coff:coff + len(ct_tiles)] = ct_tiles
    # the sound driver patch: appended to the sound stream (later blocks overwrite earlier ones)
    blocks, jump = build.read_stream(rom, build.NEW_STREAM)
    image = bytearray(0x10000)
    for a_, d in blocks:
        image[a_:a_ + len(d)] = d
    assert bytes(image[IDLE_CALL:IDLE_CALL + 3]) == bytes([0x3F, 0x28, 0x17]), "unexpected driver code"
    assert bytes(image[PORT0_CALL - 2:PORT0_CALL + 3]) == bytes([0xCD, 0x00, 0x3F, 0x2F, 0x09]), "unexpected driver code"
    for a_, d in blocks:                    # nothing else may live where the patch goes
        assert a_ + len(d) <= SPC_CODE or a_ >= SPC_TMP + 1, f"ARAM ${a_:04X} overlaps"
    stream = build.write_stream(blocks + spc_code(), jump)
    assert build.NEW_STREAM + len(stream) <= getattr(build, "STREAM_END", 0x90000)
    rom[build.NEW_STREAM:build.NEW_STREAM + len(stream)] = stream
    log(f"sound test: live scopes, {len(code)} bytes at ${BANK:02X}:{ORG:04X}, "
        f"{sum(len(d) for _, d in spc_code())} bytes of driver patch")
    log(f"title: C-TAXI under F-ZERO, {w} x {h} at ({x0}, {ctaxi_logo.TOP}), {len(ct_tiles)} bytes of tiles at ${BANK:02X}:{CT_TILES:04X}")
